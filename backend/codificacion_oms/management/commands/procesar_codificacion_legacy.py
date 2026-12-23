"""Procesa la codificación automatizada OMS sobre el espejo local del legacy.

Lee los registros operativos ya espejados en PostgreSQL (`registros_*` / `sismai.*`)
**sin modificar el dato original**: los códigos crudos, textos, `cie10`/`cie11` y
cualquier otro campo operativo quedan intactos. Todo el resultado se guarda en las
tablas nuevas de `codificacion_oms`:

- `LoteCodificacionOMS`: auditoría de la corrida y contadores.
- `ResultadoCodificacionOMS`: un resultado por registro/lote (con `es_vigente`).
- `CodigoCIE11NoResuelto`: catálogo acumulado de códigos/textos que no resolvieron.

Uso
---
    manage.py procesar_codificacion_legacy --dry-run --limite=50
    manage.py procesar_codificacion_legacy --modelo defuncion --limite=50
    manage.py procesar_codificacion_legacy --modelo ficha --solo-pendientes
    manage.py procesar_codificacion_legacy --modelo nacimiento --lote 12

En `--dry-run` se consulta la API OMS y se calcula todo, pero **no se escribe nada**
en la base de datos (ni lote, ni resultados, ni códigos no resueltos).
"""

from __future__ import annotations

import json
import traceback
from collections import Counter

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from codificacion_oms.models import (
    CodigoCIE11NoResuelto,
    LoteCodificacionOMS,
    ResultadoCodificacionOMS,
)
from codificacion_oms.sanitizador_cie import (
    CIE10_DETECTADO,
    CIE11_CORREGIDO_SINTAXIS,
    CIE11_VALIDO,
    INVALIDO_REQUIERE_REVISION_HUMANA,
    TEXTO_LIBRE,
    sanitizar_codigo,
)
from codificacion_oms.services.oms_icd_service import (
    OmsError,
    OmsIcdService,
)
from registros.models import Defuncion, FichaVigilancia, Nacimiento

MODELOS = {
    "defuncion": {
        "modelo": Defuncion,
        "etiqueta": "defunción",
        "plural": "defunciones",
        "modulo": ResultadoCodificacionOMS.MODULO_DEFUNCION,
        "tipo_lote": LoteCodificacionOMS.TIPO_MORTALIDAD,
    },
    "ficha": {
        "modelo": FichaVigilancia,
        "etiqueta": "ficha",
        "plural": "fichas",
        "modulo": ResultadoCodificacionOMS.MODULO_FICHA,
        "tipo_lote": LoteCodificacionOMS.TIPO_MORBILIDAD,
    },
    "nacimiento": {
        "modelo": Nacimiento,
        "etiqueta": "nacimiento",
        "plural": "nacimientos",
        "modulo": ResultadoCodificacionOMS.MODULO_NACIMIENTO,
        "tipo_lote": LoteCodificacionOMS.TIPO_MORBILIDAD,
    },
}

CAMPOS_RESULTADO = [
    "codigo_original_legacy",
    "datos_origen_json",
    "codigo_normalizado_pre_api",
    "clasificacion_sanitizacion",
    "codigo_cie11_doris",
    "titulo_cie11_doris",
    "causa_basica_doris",
    "causa_basica_titulo",
    "reglas_aplicadas_json",
    "respuesta_api_json",
    "estado_validacion",
    "discrepancia",
    "discrepancia_detalle",
    "log_errores_transcripcion",
    "es_vigente",
    "origen_dato",
    "procesado_en",
]


def _texto(valor) -> str:
    if valor is None:
        return ""
    return str(valor).strip()


def _truncar(valor, largo: int = 120) -> str:
    return _texto(valor)[:largo]


def _codigos_coinciden(a: str, b: str) -> bool:
    """Compara dos códigos CIE-11 normalizando mayúsculas/espacios."""
    na = _texto(a).upper()
    nb = _texto(b).upper()
    return bool(na and nb and na == nb)


class Command(BaseCommand):
    help = (
        "Procesa la codificación automatizada OMS (DORIS/autocode) sobre el espejo "
        "local sin modificar los datos originales del legacy."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--lote",
            type=int,
            default=None,
            help=(
                "ID de un LoteCodificacionOMS existente. Si se omite, al ejecutar se "
                "crea uno nuevo; con --dry-run nunca se crea ni modifica."
            ),
        )
        parser.add_argument(
            "--modelo",
            default="defuncion",
            choices=["defuncion", "ficha", "nacimiento", "todos"],
            help="Qué registros procesar (def. defuncion).",
        )
        parser.add_argument(
            "--limite",
            type=int,
            default=0,
            help="Procesa como máximo N registros en total (0 = todos).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Consulta la API y muestra el resumen sin escribir en la base de datos.",
        )
        parser.add_argument(
            "--solo-pendientes",
            action="store_true",
            help="Procesa solo registros con codificacion_pendiente=True.",
        )

    # ------------------------------------------------------------------ entrada
    def _inicializar_estado(
        self, *, dry_run: bool, solo_pendientes: bool, lote=None, service=None
    ):
        """Deja el comando listo para procesar (también se usa al reprocesar)."""
        self.dry_run = bool(dry_run)
        self.solo_pendientes = bool(solo_pendientes)
        self.service = service or OmsIcdService()
        self.lote = lote
        self.estadisticas = {
            "total": 0,
            "procesados": 0,
            "corregidos": 0,
            "invalidos": 0,
            "discrepancias": 0,
            "errores": 0,
            "ok": 0,
            "sin_codigo": 0,
            "manual_cie11": 0,
            "manual_cie10_mapeado": 0,
            "transcripcion": 0,
            "clasificaciones": Counter(),
            "estados": Counter(),
        }
        self.por_modelo = Counter()
        self.no_resueltos: dict[str, dict] = {}
        self.ejemplos_cie11: list[dict] = []
        self.ejemplos_transcripcion: list[dict] = []
        self.ejemplos_discrepancia: list[dict] = []
        self.errores_api_ejemplos: list[dict] = []

    def handle(self, *args, **opts):
        self._inicializar_estado(
            dry_run=bool(opts["dry_run"]),
            solo_pendientes=bool(opts["solo_pendientes"]),
        )

        modelos = (
            list(MODELOS)
            if opts["modelo"] == "todos"
            else [opts["modelo"]]
        )
        parametros = {
            "modelo": opts["modelo"],
            "limite": opts["limite"],
            "dry_run": self.dry_run,
            "solo_pendientes": self.solo_pendientes,
        }

        if self.dry_run:
            if opts["lote"]:
                try:
                    self.lote = LoteCodificacionOMS.objects.get(pk=opts["lote"])
                except LoteCodificacionOMS.DoesNotExist as exc:
                    raise CommandError(
                        f"No existe el lote #{opts['lote']}."
                    ) from exc
            self.stdout.write(
                self.style.WARNING(
                    "DRY-RUN: se consulta la API OMS, pero no se escribe en la base de datos.\n"
                )
            )
        else:
            self.lote = self._preparar_lote(opts, parametros)

        restante = opts["limite"] if opts["limite"] and opts["limite"] > 0 else None
        for nombre in modelos:
            if restante is not None and restante <= 0:
                break
            self._procesar_modelo(nombre, restante)
            if restante is not None:
                restante -= self.por_modelo[nombre]

        if not self.dry_run:
            self._guardar_no_resueltos()
            self._finalizar_lote(parametros)

        self._imprimir_resumen()
        if self.dry_run:
            self.stdout.write(
                self.style.WARNING(
                    "Dry-run finalizado: no se creó lote, ni resultados, ni códigos no resueltos."
                )
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(
                    f"Lote #{self.lote.pk} guardado. Datos originales del legacy intactos."
                )
            )

    # ------------------------------------------------------------------- lote
    def _preparar_lote(self, opts, parametros):
        ahora = timezone.now()
        if opts["lote"]:
            try:
                lote = LoteCodificacionOMS.objects.get(pk=opts["lote"])
            except LoteCodificacionOMS.DoesNotExist as exc:
                raise CommandError(f"No existe el lote #{opts['lote']}.") from exc
            lote.estado = LoteCodificacionOMS.ESTADO_EN_PROCESO
            lote.dry_run = False
            lote.parametros_json = parametros
            lote.total = 0
            lote.procesados = 0
            lote.corregidos = 0
            lote.invalidos = 0
            lote.discrepancias = 0
            lote.errores = 0
            lote.iniciado_en = ahora
            lote.terminado_en = None
            lote.save()
            return lote

        tipos = {
            MODELOS[n]["tipo_lote"]
            for n in (
                list(MODELOS)
                if opts["modelo"] == "todos"
                else [opts["modelo"]]
            )
        }
        if len(tipos) == 1:
            tipo = next(iter(tipos))
        else:
            tipo = LoteCodificacionOMS.TIPO_MIXTO
        return LoteCodificacionOMS.objects.create(
            tipo=tipo,
            origen_datos=LoteCodificacionOMS.ORIGEN_ESPEJO,
            estado=LoteCodificacionOMS.ESTADO_EN_PROCESO,
            dry_run=False,
            parametros_json=parametros,
            iniciado_en=ahora,
        )

    def _finalizar_lote(self, parametros):
        e = self.estadisticas
        self.lote.total = e["total"]
        self.lote.procesados = e["procesados"]
        self.lote.corregidos = e["corregidos"]
        self.lote.invalidos = e["invalidos"]
        self.lote.discrepancias = e["discrepancias"]
        self.lote.errores = e["errores"]
        self.lote.estado = LoteCodificacionOMS.ESTADO_COMPLETADO
        self.lote.terminado_en = timezone.now()
        self.lote.log = json.dumps(
            {
                "parametros": parametros,
                "estadisticas": {
                    k: (dict(v) if isinstance(v, Counter) else v)
                    for k, v in e.items()
                },
                "por_modelo": dict(self.por_modelo),
                "no_resueltos_unicos": len(self.no_resueltos),
            },
            ensure_ascii=False,
            indent=2,
        )
        self.lote.save()

    # ---------------------------------------------------------------- consulta
    def _queryset(self, nombre: str):
        info = MODELOS[nombre]
        modelo = info["modelo"]
        qs = modelo.objects.all()
        if self.solo_pendientes:
            qs = qs.filter(codificacion_pendiente=True)

        if nombre == "defuncion":
            qs = qs.filter(
                Q(causas_detalle__isnull=False)
                | Q(causa_directa__gt="")
                | Q(causa_descrita_medico__gt="")
                | Q(causa_primera_parte__gt="")
                | Q(causa_segunda_parte__gt="")
                | Q(causa_antecedentes__gt="")
                | Q(otros_estados_patologicos__gt="")
                | Q(cie10_legacy__gt="")
                | Q(cie11__isnull=False)
            ).distinct()
            qs = qs.select_related("cie10", "cie11").prefetch_related(
                "causas_detalle"
            )
        elif nombre == "ficha":
            qs = qs.filter(
                Q(nombre_evento__gt="")
                | Q(sintomas__gt="")
                | Q(nota__gt="")
                | Q(cie10_legacy__gt="")
                | Q(cie11__isnull=False)
            ).select_related("cie10", "cie11")
        elif nombre == "nacimiento":
            # Un nacimiento sin código legacy/CIE no tiene insumo para morbilidad:
            # no se inventa diagnóstico a partir de nombres del recién nacido/madre.
            qs = qs.filter(
                Q(cie10_legacy__gt="")
                | Q(cie11__isnull=False)
                | Q(cie10__isnull=False)
            ).select_related("cie10", "cie11")
        return qs.order_by("-id")

    def _procesar_modelo(self, nombre: str, limite: int | None):
        info = MODELOS[nombre]
        qs = self._queryset(nombre)
        if limite is not None:
            qs = qs[:limite]
        total_modelo = qs.count()
        self.stdout.write(
            f"\n=== {info['plural']} === (candidatos seleccionados: {total_modelo})"
        )
        vistos = 0
        for registro in qs.iterator(chunk_size=100):
            vistos += 1
            try:
                if nombre == "defuncion":
                    resultado = self._procesar_defuncion(registro)
                elif nombre == "ficha":
                    resultado = self._procesar_ficha(registro)
                else:
                    resultado = self._procesar_nacimiento(registro)
            except OmsError as exc:
                resultado = self._resultado_error_inesperado(
                    registro, nombre, exc
                )
            except Exception as exc:  # noqa: BLE001 - un registro no detiene el lote
                self.stderr.write(
                    f"Error inesperado en {nombre}:{registro.pk}: {exc}"
                )
                self.stderr.write(traceback.format_exc())
                resultado = self._resultado_error_inesperado(registro, nombre, exc)
            self._registrar_resultado(resultado, nombre)
            if vistos <= 3 and self.dry_run:
                self.stdout.write(
                    f"  {resultado.objeto_clave}: "
                    f"{resultado.codigo_cie11_doris or '—'} "
                    f"[{resultado.estado_validacion}]"
                )
        self.stdout.write(
            f"  procesados: {self.por_modelo[nombre]}"
        )

    # ------------------------------------------------------------- mortalidad
    def _procesar_defuncion(self, d: Defuncion) -> ResultadoCodificacionOMS:
        causas = list(d.causas_detalle.all())
        codigo_override = _texto(getattr(d, "_codigo_override", ""))
        if codigo_override and causas:
            # Corrección manual para reprocesar sin tocar el registro original:
            # se sustituye solo en memoria el código de la causa básica/principal.
            objetivo = next((c for c in causas if c.es_causa_basica), None)
            if objetivo is None:
                objetivo = next(
                    (c for c in causas if c.parte == "I" and c.linea == "a"),
                    causas[0],
                )
            objetivo.codigo_cluster = codigo_override
        causa_principal = (
            next((c for c in causas if c.es_causa_basica), None)
            or next(
                (c for c in causas if c.parte == "I" and c.linea == "a"),
                None,
            )
            or (causas[0] if causas else None)
        )
        codigo_representativo = ""
        if causa_principal is not None:
            codigo_representativo = _texto(causa_principal.codigo_cluster)
        if not codigo_representativo:
            codigo_representativo = (
                _texto(d.causa_basica_cluster)
                or _texto(d.cie10_legacy)
                or (d.cie11.codigo if d.cie11_id else "")
                or (d.cie10.codigo if d.cie10_id else "")
            )
        if codigo_override:
            codigo_representativo = codigo_override
        sanit_rep = (
            sanitizar_codigo(codigo_representativo)
            if codigo_representativo
            else None
        )
        clasificacion = (
            sanit_rep.clasificacion if sanit_rep else TEXTO_LIBRE
        )
        codigo_normalizado_pre = (
            sanit_rep.codigo_normalizado if sanit_rep else ""
        )

        parte_i: dict[str, list[dict]] = {"a": [], "b": [], "c": [], "d": []}
        parte_ii: list[dict] = []
        resoluciones: list[dict] = []
        log_transcripcion: list[dict] = []
        no_resueltos: list[dict] = []
        poscoordinados: list[str] = []

        if causas:
            for c in causas:
                self._agregar_causa_a_doris(
                    codigo_crudo=_texto(c.codigo_cluster),
                    texto_crudo=_texto(c.texto_medico),
                    parte=c.parte,
                    linea=c.linea,
                    orden=c.orden_en_linea,
                    parte_i=parte_i,
                    parte_ii=parte_ii,
                    resoluciones=resoluciones,
                    log_transcripcion=log_transcripcion,
                    no_resueltos=no_resueltos,
                    poscoordinados=poscoordinados,
                    registro_clave=f"defuncion:{d.id}",
                    registro_numero=d.registro_numero,
                )
        elif codigo_override:
            self._agregar_causa_a_doris(
                codigo_crudo=codigo_override,
                texto_crudo=_texto(d.causa_descrita_medico),
                parte="I",
                linea="a",
                orden=1,
                parte_i=parte_i,
                parte_ii=parte_ii,
                resoluciones=resoluciones,
                log_transcripcion=log_transcripcion,
                no_resueltos=no_resueltos,
                poscoordinados=poscoordinados,
                registro_clave=f"defuncion:{d.id}",
                registro_numero=d.registro_numero,
            )
        else:
            # Fallback a los campos de texto/cabecera del EV-14 cuando el legacy
            # no trajo filas de `DefuncionCausa`.
            fallback_i = self._lineas_fallback_parte_i(d)
            for linea, texto in fallback_i.items():
                if texto:
                    self._agregar_causa_a_doris(
                        codigo_crudo="",
                        texto_crudo=texto,
                        parte="I",
                        linea=linea,
                        orden=1,
                        parte_i=parte_i,
                        parte_ii=parte_ii,
                        resoluciones=resoluciones,
                        log_transcripcion=log_transcripcion,
                        no_resueltos=no_resueltos,
                        poscoordinados=poscoordinados,
                        registro_clave=f"defuncion:{d.id}",
                        registro_numero=d.registro_numero,
                    )
            for idx, texto in enumerate(self._lineas_fallback_parte_ii(d), start=1):
                if texto:
                    self._agregar_causa_a_doris(
                        codigo_crudo="",
                        texto_crudo=texto,
                        parte="II",
                        linea=str(min(idx, 4)),
                        orden=1,
                        parte_i=parte_i,
                        parte_ii=parte_ii,
                        resoluciones=resoluciones,
                        log_transcripcion=log_transcripcion,
                        no_resueltos=no_resueltos,
                        poscoordinados=poscoordinados,
                        registro_clave=f"defuncion:{d.id}",
                        registro_numero=d.registro_numero,
                    )

        # El código legacy de cabecera también puede traer errores de transcripción
        # aunque la causa ya esté codificada en CIE-11 (p. ej. `C20.X` con causa
        # `2B92.Z`): se registra aparte para no perder la evidencia original.
        legacy_crudo = _texto(d.cie10_legacy)
        if legacy_crudo:
            san_legacy = sanitizar_codigo(legacy_crudo)
            ya_registrado = any(
                _texto(e.get("codigo_crudo")) == legacy_crudo
                for e in log_transcripcion
            )
            if san_legacy.errores and not ya_registrado:
                log_transcripcion.append(
                    {
                        "parte": "LEGACY",
                        "linea": "cie10_legacy",
                        "orden": 0,
                        "codigo_crudo": legacy_crudo,
                        "codigo_sanitizado": san_legacy.codigo_normalizado,
                        "clasificacion": san_legacy.clasificacion,
                        "errores": list(san_legacy.errores),
                        "resuelto": "",
                        "fuente": "",
                    }
                )

        manual_codigo, manual_detalle = self._manual_codigo(d)
        manual_fuente = manual_detalle.get("fuente", "")

        snapshot = {
            "id": d.id,
            "registro_numero": d.registro_numero,
            "sexo": d.sexo,
            "edad": d.edad,
            "edad_unidad": d.edad_unidad,
            "fecha_nacimiento": d.fecha_nacimiento.isoformat()
            if d.fecha_nacimiento
            else "",
            "fecha_evento": d.fecha_evento.isoformat() if d.fecha_evento else "",
            "version_cie": d.version_cie,
            "cie10_legacy": d.cie10_legacy,
            "cie10": d.cie10.codigo if d.cie10_id else "",
            "cie11": d.cie11.codigo if d.cie11_id else "",
            "causa_basica_cluster": d.causa_basica_cluster,
            "codificacion_pendiente": d.codificacion_pendiente,
            "causa_directa": d.causa_directa,
            "causa_primera_parte": d.causa_primera_parte,
            "causa_segunda_parte": d.causa_segunda_parte,
            "causa_antecedentes": d.causa_antecedentes,
            "otros_estados_patologicos": d.otros_estados_patologicos,
            "causa_descrita_medico": d.causa_descrita_medico,
            "causas": [
                {
                    "parte": c.parte,
                    "linea": c.linea,
                    "orden": c.orden_en_linea,
                    "sistema_cie": c.sistema_cie,
                    "codigo_cluster": c.codigo_cluster,
                    "texto_medico": c.texto_medico,
                    "es_causa_basica": c.es_causa_basica,
                }
                for c in causas
            ],
            "manual": manual_detalle,
        }

        base = {
            "lote": self.lote,
            "modulo": ResultadoCodificacionOMS.MODULO_DEFUNCION,
            "objeto_clave": f"defuncion:{d.id}",
            "defuncion": d,
            "codigo_original_legacy": (
                _texto(d.cie10_legacy)
                or _texto(d.causa_basica_cluster)
                or codigo_representativo
            ),
            "datos_origen_json": snapshot,
            "codigo_normalizado_pre_api": _truncar(codigo_normalizado_pre),
            "clasificacion_sanitizacion": clasificacion,
            "log_errores_transcripcion": log_transcripcion,
            "origen_dato": ResultadoCodificacionOMS.ORIGEN_ESPEJO,
            "procesado_en": timezone.now(),
        }

        # Si todas las condiciones quedaron sin código ni texto, no hay nada que
        # DORIS pueda evaluar; se deja para revisión humana sin llamada inútil.
        hay_contenido = any(parte_i.values()) or bool(parte_ii)
        if not hay_contenido:
            res = ResultadoCodificacionOMS(
                **base,
                estado_validacion=ResultadoCodificacionOMS.ESTADO_REVISION,
                discrepancia=bool(manual_codigo),
                discrepancia_detalle={
                    "manual_codigo": manual_codigo,
                    "manual_fuente": manual_fuente,
                    "doris_codigo": "",
                    "coincide": False,
                    "motivo": "Sin causas ni texto para DORIS",
                },
            )
            res._no_resueltos = no_resueltos
            res._corregido = False
            res._manual_codigo = manual_codigo
            res._manual_fuente = manual_fuente
            res._tiene_errores_transcripcion = self._tiene_errores(log_transcripcion)
            return res

        try:
            doris = self.service.procesar_doris(
                clave=d.registro_numero or f"defuncion-{d.id}",
                parte_i=parte_i,
                parte_ii=parte_ii,
                sexo=d.sexo,
                edad=d.edad,
                unidad_edad=d.edad_unidad,
                fecha_nacimiento=d.fecha_nacimiento,
                fecha_evento=d.fecha_evento,
            )
        except OmsError as exc:
            return self._resultado_error_api(
                base,
                exc,
                manual_codigo,
                manual_fuente,
                no_resueltos,
                log_transcripcion,
                resoluciones,
                poscoordinados,
                doris=False,
            )

        codigo_doris = _texto(
            doris.get("causa_basica_codigo")
            or doris.get("causa_basica_tallo")
        )
        titulo_doris = self._titulo_cie11(codigo_doris) or next(
            (
                r.get("titulo", "")
                for r in resoluciones
                if _codigos_coinciden(r.get("codigo", ""), codigo_doris)
            ),
            "",
        )
        discrepancia = False
        coincide = None
        if manual_codigo:
            coincide = _codigos_coinciden(codigo_doris, manual_codigo)
            discrepancia = not coincide
        if not doris.get("ok"):
            estado = ResultadoCodificacionOMS.ESTADO_REVISION
            if manual_codigo:
                discrepancia = True
        elif discrepancia:
            estado = ResultadoCodificacionOMS.ESTADO_DISCREPANCIA
        elif no_resueltos:
            estado = ResultadoCodificacionOMS.ESTADO_REVISION
        else:
            estado = ResultadoCodificacionOMS.ESTADO_VALIDADO

        respuesta = {
            "doris": self._compactar_doris(doris),
            "resoluciones": [self._compactar_resolucion(r) for r in resoluciones],
            "manual": manual_detalle,
            "poscoordinados": poscoordinados,
        }
        res = ResultadoCodificacionOMS(
            **base,
            codigo_cie11_doris=_truncar(codigo_doris),
            titulo_cie11_doris=_truncar(titulo_doris, 500),
            causa_basica_doris=_truncar(codigo_doris),
            causa_basica_titulo=_truncar(titulo_doris, 500),
            reglas_aplicadas_json=doris.get("reglas_sp_m") or [],
            respuesta_api_json=respuesta,
            estado_validacion=estado,
            discrepancia=discrepancia,
            discrepancia_detalle={
                "manual_codigo": manual_codigo,
                "manual_fuente": manual_fuente,
                "doris_codigo": codigo_doris,
                "coincide": coincide,
                "doris_rechazado": bool(doris.get("rechazado")),
                "doris_error": doris.get("error", ""),
            },
        )
        res._no_resueltos = no_resueltos
        res._corregido = bool(
            clasificacion == CIE11_CORREGIDO_SINTAXIS
            or any(
                r.get("fuente") in {"MAPEO_CIE10", "AUTOCODE"}
                and r.get("codigo")
                for r in resoluciones
            )
        )
        res._manual_codigo = manual_codigo
        res._manual_fuente = manual_fuente
        res._tiene_errores_transcripcion = self._tiene_errores(log_transcripcion)
        return res

    def _agregar_causa_a_doris(
        self,
        *,
        codigo_crudo: str,
        texto_crudo: str,
        parte: str,
        linea: str,
        orden: int,
        parte_i: dict[str, list[dict]],
        parte_ii: list[dict],
        resoluciones: list[dict],
        log_transcripcion: list[dict],
        no_resueltos: list[dict],
        poscoordinados: list[str],
        registro_clave: str,
        registro_numero: str,
    ):
        meta = {
            "parte": parte,
            "linea": linea,
            "orden": orden,
            "registro_clave": registro_clave,
            "registro_numero": registro_numero,
        }
        condiciones, detalles = self._resolver_causa(
            codigo_crudo, texto_crudo, meta, no_resueltos, poscoordinados
        )
        resoluciones.extend(detalles)
        log_transcripcion.extend(self._entradas_transcripcion(detalles, meta))

        if parte == "II":
            parte_ii.extend(condiciones)
        else:
            destino = linea if linea in {"a", "b", "c", "d"} else "a"
            parte_i[destino].extend(condiciones)

    def _resolver_causa(
        self,
        codigo_crudo: str,
        texto_crudo: str,
        meta: dict,
        no_resueltos: list[dict],
        poscoordinados: list[str],
    ) -> tuple[list[dict], list[dict]]:
        """Resuelve una causa y devuelve condiciones DORIS + detalle de auditoría."""
        # Clúster poscoordinado (`/` y `&`): se valida pieza a pieza para DORIS y se
        # conserva el clúster original en la evidencia de auditoría.
        if codigo_crudo and ("/" in codigo_crudo or "&" in codigo_crudo):
            san = sanitizar_codigo(codigo_crudo)
            if (
                san.clasificacion in {CIE11_VALIDO, CIE11_CORREGIDO_SINTAXIS}
                and len(san.piezas) > 1
            ):
                poscoordinados.append(codigo_crudo)
                condiciones: list[dict] = []
                detalles: list[dict] = []
                for pieza in san.piezas:
                    resol = self.service.resolver_morbilidad(
                        codigo=pieza["codigo"],
                        texto=texto_crudo if not condiciones else "",
                    )
                    detalle = {
                        "codigo_crudo": pieza["codigo"],
                        "codigo_cluster_original": codigo_crudo,
                        "texto": texto_crudo if not condiciones else "",
                        "meta": meta,
                        **self._resumen_resolucion(resol),
                    }
                    detalles.append(detalle)
                    if resol.get("no_resuelto"):
                        self._agregar_no_resuelto(
                            resol, meta, registro_numero=meta.get("registro_numero", "")
                        )
                        no_resueltos.append(
                            {"meta": meta, "no_resuelto": resol["no_resuelto"]}
                        )
                    if resol.get("codigo"):
                        condiciones.append(
                            {
                                "codigo": resol["codigo"],
                                "texto": texto_crudo
                                if not condiciones
                                else (resol.get("titulo") or ""),
                            }
                        )
                    elif texto_crudo and not condiciones:
                        condiciones.append({"texto": texto_crudo})
                return condiciones, detalles

        resol = self.service.resolver_morbilidad(
            codigo=codigo_crudo, texto=texto_crudo
        )
        detalle = {
            "codigo_crudo": codigo_crudo,
            "texto": texto_crudo,
            "meta": meta,
            **self._resumen_resolucion(resol),
        }
        if resol.get("no_resuelto"):
            self._agregar_no_resuelto(
                resol, meta, registro_numero=meta.get("registro_numero", "")
            )
            no_resueltos.append(
                {"meta": meta, "no_resuelto": resol["no_resuelto"]}
            )
        condicion: dict = {}
        if resol.get("codigo"):
            condicion["codigo"] = resol["codigo"]
            condicion["texto"] = texto_crudo or resol.get("titulo") or ""
        elif texto_crudo:
            condicion["texto"] = texto_crudo
        return ([condicion] if condicion else []), [detalle]

    @staticmethod
    def _resumen_resolucion(resol: dict) -> dict:
        mapeo = resol.get("mapeo") or {}
        auto = resol.get("autocode") or {}
        validacion = resol.get("validacion")
        return {
            "codigo": resol.get("codigo", ""),
            "titulo": resol.get("titulo", ""),
            "fuente": resol.get("fuente", ""),
            "codigo_sanitizado": resol.get("codigo_sanitizado", ""),
            "clasificacion_sanitizacion": resol.get(
                "clasificacion_sanitizacion", ""
            ),
            "errores_sanitizacion": resol.get("errores_sanitizacion", []),
            "mapeo": {
                "codigo": mapeo.get("codigo", ""),
                "tipo": mapeo.get("tipo", ""),
                "codigo_catalogo_cie10": mapeo.get(
                    "codigo_catalogo_cie10", ""
                ),
            }
            if mapeo
            else None,
            "autocode": {
                "codigo": auto.get("codigo", ""),
                "match_score": auto.get("match_score"),
                "match_level": auto.get("match_level"),
            }
            if auto
            else None,
            "validacion_ok": (
                bool(validacion.get("valido"))
                if isinstance(validacion, dict)
                else None
            ),
            "piezas": resol.get("piezas") or [],
            "no_resuelto": resol.get("no_resuelto"),
        }

    @staticmethod
    def _compactar_doris(doris: dict) -> dict:
        return {
            "ok": doris.get("ok", False),
            "rechazado": doris.get("rechazado", False),
            "causa_basica_codigo": doris.get("causa_basica_codigo", ""),
            "causa_basica_tallo": doris.get("causa_basica_tallo", ""),
            "causa_basica_uri": doris.get("causa_basica_uri", ""),
            "error": doris.get("error", ""),
            "warning": doris.get("warning", ""),
            "reporte": doris.get("reporte", ""),
            "reporte_tabular": doris.get("reporte_tabular", ""),
            "respuesta_cruda": doris.get("respuesta_cruda", {}),
            "certificado_enviado": doris.get("certificado_enviado", {}),
        }

    @staticmethod
    def _compactar_resolucion(detalle: dict) -> dict:
        return {
            "codigo_crudo": detalle.get("codigo_crudo", ""),
            "codigo_cluster_original": detalle.get(
                "codigo_cluster_original", ""
            ),
            "texto": detalle.get("texto", ""),
            "meta": detalle.get("meta", {}),
            "codigo": detalle.get("codigo", ""),
            "titulo": detalle.get("titulo", ""),
            "fuente": detalle.get("fuente", ""),
            "codigo_sanitizado": detalle.get("codigo_sanitizado", ""),
            "clasificacion_sanitizacion": detalle.get(
                "clasificacion_sanitizacion", ""
            ),
            "errores_sanitizacion": detalle.get(
                "errores_sanitizacion", []
            ),
            "mapeo": detalle.get("mapeo"),
            "autocode": detalle.get("autocode"),
            "validacion_ok": detalle.get("validacion_ok"),
            "piezas": detalle.get("piezas", []),
            "no_resuelto": detalle.get("no_resuelto"),
        }

    def _entradas_transcripcion(self, detalles: list[dict], meta: dict) -> list[dict]:
        entradas = []
        for d in detalles:
            errores = d.get("errores_sanitizacion") or []
            clasificacion = d.get("clasificacion_sanitizacion", "")
            if not errores and clasificacion in {
                CIE11_VALIDO,
                CIE10_DETECTADO,
                TEXTO_LIBRE,
                "",
            }:
                continue
            entradas.append(
                {
                    "parte": meta.get("parte"),
                    "linea": meta.get("linea"),
                    "orden": meta.get("orden"),
                    "codigo_crudo": d.get("codigo_crudo", ""),
                    "codigo_sanitizado": d.get("codigo_sanitizado", ""),
                    "clasificacion": clasificacion,
                    "errores": errores,
                    "resuelto": d.get("codigo", ""),
                    "fuente": d.get("fuente", ""),
                }
            )
        return entradas

    @staticmethod
    def _tiene_errores(log_transcripcion: list[dict]) -> bool:
        return any(bool(e.get("errores")) for e in (log_transcripcion or []))

    @staticmethod
    def _lineas_fallback_parte_i(d: Defuncion) -> dict[str, str]:
        lineas = {"a": "", "b": "", "c": "", "d": ""}
        textos: list[str] = []
        for campo in ("causa_primera_parte",):
            valor = _texto(getattr(d, campo, ""))
            if valor:
                textos.extend(
                    [t.strip() for t in valor.replace("\r", "\n").split("\n") if t.strip()]
                )
        if not textos:
            directa = _texto(d.causa_directa)
            if directa:
                textos.append(directa)
        if not textos:
            descrita = _texto(d.causa_descrita_medico)
            if descrita:
                textos.append(descrita)
        antecedentes = _texto(d.causa_antecedentes)
        if antecedentes:
            textos.append(antecedentes)
        for linea, texto in zip(("a", "b", "c", "d"), textos):
            lineas[linea] = texto
        return lineas

    @staticmethod
    def _lineas_fallback_parte_ii(d: Defuncion) -> list[str]:
        textos: list[str] = []
        for campo in ("causa_segunda_parte", "otros_estados_patologicos"):
            valor = _texto(getattr(d, campo, ""))
            if not valor:
                continue
            partes = [
                t.strip()
                for t in valor.replace(";", "\n").replace("\r", "\n").split("\n")
                if t.strip()
            ]
            textos.extend(partes)
        return textos

    # ------------------------------------------------------------- morbilidad
    def _procesar_ficha(self, f: FichaVigilancia) -> ResultadoCodificacionOMS:
        codigo = (
            _texto(getattr(f, "_codigo_override", ""))
            or _texto(f.cie10_legacy)
            or (f.cie11.codigo if f.cie11_id else "")
            or (f.cie10.codigo if f.cie10_id else "")
        )
        texto = " . ".join(
            x
            for x in (
                _texto(f.nombre_evento),
                _texto(f.sintomas),
                _texto(f.nota),
            )
            if x
        )
        snapshot = {
            "id": f.id,
            "codigo_notificacion": f.codigo_notificacion,
            "nombre_evento": f.nombre_evento,
            "sintomas": f.sintomas,
            "nota": f.nota,
            "subtipo_legacy": f.subtipo_legacy,
            "sexo": f.sexo,
            "edad": f.edad,
            "fecha_evento": f.fecha_evento.isoformat() if f.fecha_evento else "",
            "cie10_legacy": f.cie10_legacy,
            "cie10": f.cie10.codigo if f.cie10_id else "",
            "cie11": f.cie11.codigo if f.cie11_id else "",
            "codificacion_pendiente": f.codificacion_pendiente,
        }
        return self._procesar_morbilidad(
            registro=f,
            modulo=ResultadoCodificacionOMS.MODULO_FICHA,
            objeto_clave=f"ficha:{f.id}",
            codigo=codigo,
            texto=texto,
            snapshot=snapshot,
        )

    def _procesar_nacimiento(self, n: Nacimiento) -> ResultadoCodificacionOMS:
        codigo = (
            _texto(getattr(n, "_codigo_override", ""))
            or _texto(n.cie10_legacy)
            or (n.cie11.codigo if n.cie11_id else "")
            or (n.cie10.codigo if n.cie10_id else "")
        )
        snapshot = {
            "id": n.id,
            "registro_numero": n.registro_numero,
            "fecha_evento": n.fecha_evento.isoformat() if n.fecha_evento else "",
            "sexo": n.sexo,
            "cie10_legacy": n.cie10_legacy,
            "cie10": n.cie10.codigo if n.cie10_id else "",
            "cie11": n.cie11.codigo if n.cie11_id else "",
            "sugerencia_codigo": n.sugerencia_codigo,
            "codificacion_pendiente": n.codificacion_pendiente,
        }
        return self._procesar_morbilidad(
            registro=n,
            modulo=ResultadoCodificacionOMS.MODULO_NACIMIENTO,
            objeto_clave=f"nacimiento:{n.id}",
            codigo=codigo,
            texto="",
            snapshot=snapshot,
        )

    def _procesar_morbilidad(
        self,
        *,
        registro,
        modulo: str,
        objeto_clave: str,
        codigo: str,
        texto: str,
        snapshot: dict,
    ) -> ResultadoCodificacionOMS:
        manual_codigo, manual_detalle = self._manual_codigo(registro)
        manual_fuente = manual_detalle.get("fuente", "")
        base = {
            "lote": self.lote,
            "modulo": modulo,
            "objeto_clave": objeto_clave,
            "codigo_original_legacy": _texto(codigo),
            "datos_origen_json": snapshot,
            "origen_dato": ResultadoCodificacionOMS.ORIGEN_ESPEJO,
            "procesado_en": timezone.now(),
        }
        if modulo == ResultadoCodificacionOMS.MODULO_FICHA:
            base["ficha"] = registro
        elif modulo == ResultadoCodificacionOMS.MODULO_NACIMIENTO:
            base["nacimiento"] = registro
        else:
            base["defuncion"] = registro

        try:
            resol = self.service.resolver_morbilidad(codigo=codigo, texto=texto)
        except OmsError as exc:
            base.update(
                {
                    "codigo_normalizado_pre_api": "",
                    "clasificacion_sanitizacion": TEXTO_LIBRE
                    if not codigo
                    else INVALIDO_REQUIERE_REVISION_HUMANA,
                    "log_errores_transcripcion": [],
                }
            )
            return self._resultado_error_api(
                base,
                exc,
                manual_codigo,
                manual_fuente,
                [],
                [],
                [],
                [],
                doris=False,
            )

        clasificacion = resol.get("clasificacion_sanitizacion") or TEXTO_LIBRE
        codigo_norm_pre = resol.get("codigo_sanitizado", "") or ""
        codigo_resuelto = _texto(resol.get("codigo"))
        titulo = _texto(resol.get("titulo"))
        log_transcripcion = []
        if codigo:
            log_transcripcion = self._entradas_transcripcion(
                [
                    {
                        "codigo_crudo": codigo,
                        "codigo_sanitizado": codigo_norm_pre,
                        "clasificacion_sanitizacion": clasificacion,
                        "errores_sanitizacion": resol.get(
                            "errores_sanitizacion", []
                        ),
                        "codigo": codigo_resuelto,
                        "fuente": resol.get("fuente", ""),
                    }
                ],
                {"parte": "", "linea": "", "orden": 0},
            )

        no_resueltos: list[dict] = []
        if resol.get("no_resuelto"):
            meta = {
                "parte": "",
                "linea": "",
                "orden": 0,
                "registro_clave": objeto_clave,
                "registro_numero": snapshot.get(
                    "registro_numero", snapshot.get("codigo_notificacion", "")
                ),
            }
            self._agregar_no_resuelto(
                resol, meta, registro_numero=meta["registro_numero"]
            )
            no_resueltos.append(
                {"meta": meta, "no_resuelto": resol["no_resuelto"]}
            )

        discrepancia = False
        coincide = None
        if manual_codigo:
            coincide = _codigos_coinciden(codigo_resuelto, manual_codigo)
            discrepancia = not coincide
            if discrepancia:
                estado = ResultadoCodificacionOMS.ESTADO_DISCREPANCIA
            else:
                estado = ResultadoCodificacionOMS.ESTADO_VALIDADO
        elif codigo_resuelto:
            estado = ResultadoCodificacionOMS.ESTADO_VALIDADO
        else:
            estado = ResultadoCodificacionOMS.ESTADO_REVISION

        res = ResultadoCodificacionOMS(
            **base,
            codigo_normalizado_pre_api=_truncar(codigo_norm_pre),
            clasificacion_sanitizacion=clasificacion,
            codigo_cie11_doris=_truncar(codigo_resuelto),
            titulo_cie11_doris=_truncar(titulo, 500),
            respuesta_api_json={
                "resolucion": self._compactar_resolucion(
                    {
                        "codigo_crudo": codigo,
                        "texto": texto,
                        "meta": {
                            "modulo": modulo,
                            "objeto_clave": objeto_clave,
                        },
                        **self._resumen_resolucion(resol),
                    }
                ),
                "manual": manual_detalle,
            },
            estado_validacion=estado,
            discrepancia=discrepancia,
            discrepancia_detalle={
                "manual_codigo": manual_codigo,
                "manual_fuente": manual_fuente,
                "resuelto_codigo": codigo_resuelto,
                "coincide": coincide,
            },
            log_errores_transcripcion=log_transcripcion,
        )
        res._no_resueltos = no_resueltos
        res._corregido = bool(
            clasificacion == CIE11_CORREGIDO_SINTAXIS
            or (
                codigo_resuelto
                and resol.get("fuente") in {"MAPEO_CIE10", "AUTOCODE"}
            )
        )
        res._manual_codigo = manual_codigo
        res._manual_fuente = manual_fuente
        res._tiene_errores_transcripcion = self._tiene_errores(log_transcripcion)
        return res

    # ------------------------------------------------------ codificación manual
    def _manual_codigo(self, registro) -> tuple[str, dict]:
        if getattr(registro, "cie11_id", None):
            codigo = registro.cie11.codigo
            return codigo, {"fuente": "cie11", "codigo_cie11": codigo}
        if getattr(registro, "cie10_id", None):
            c10 = registro.cie10.codigo
            mapeo = self.service.mapear_cie10(c10)
            if mapeo:
                return mapeo["codigo"], {
                    "fuente": "cie10_mapeado",
                    "codigo_cie10": c10,
                    "codigo_cie11": mapeo["codigo"],
                    "tipo": mapeo.get("tipo", ""),
                }
            return "", {"fuente": "cie10_sin_mapeo", "codigo_cie10": c10}
        return "", {"fuente": "", "codigo": ""}

    # --------------------------------------------------------------- errores
    def _resultado_error_api(
        self,
        base: dict,
        exc: Exception,
        manual_codigo: str,
        manual_fuente: str,
        no_resueltos: list[dict],
        log_transcripcion: list[dict],
        resoluciones: list[dict],
        poscoordinados: list[str],
        *,
        doris: bool,
    ) -> ResultadoCodificacionOMS:
        detalle = {
            "manual_codigo": manual_codigo,
            "manual_fuente": manual_fuente,
            "error_api": str(exc),
            "tipo_error": type(exc).__name__,
        }
        res = ResultadoCodificacionOMS(
            **{
                **base,
                "estado_validacion": ResultadoCodificacionOMS.ESTADO_ERROR_API,
                "discrepancia": False,
                "discrepancia_detalle": detalle,
                "respuesta_api_json": {
                    "error_api": str(exc),
                    "tipo_error": type(exc).__name__,
                    "doris": doris,
                    "resoluciones": [
                        self._compactar_resolucion(r) for r in resoluciones
                    ],
                    "poscoordinados": poscoordinados,
                },
                "log_errores_transcripcion": log_transcripcion or base.get(
                    "log_errores_transcripcion", []
                ),
            }
        )
        res._no_resueltos = no_resueltos
        res._corregido = False
        res._manual_codigo = manual_codigo
        res._manual_fuente = manual_fuente
        res._tiene_errores_transcripcion = self._tiene_errores(
            log_transcripcion
        )
        return res

    def _resultado_error_inesperado(self, registro, nombre: str, exc: Exception):
        info = MODELOS[nombre]
        base = {
            "lote": self.lote,
            "modulo": info["modulo"],
            "objeto_clave": f"{nombre}:{registro.pk}",
            "codigo_original_legacy": _texto(
                getattr(registro, "cie10_legacy", "")
            ),
            "datos_origen_json": {"id": registro.pk},
            "codigo_normalizado_pre_api": "",
            "clasificacion_sanitizacion": TEXTO_LIBRE,
            "log_errores_transcripcion": [],
            "origen_dato": ResultadoCodificacionOMS.ORIGEN_ESPEJO,
            "procesado_en": timezone.now(),
        }
        if nombre == "defuncion":
            base["defuncion"] = registro
        elif nombre == "ficha":
            base["ficha"] = registro
        else:
            base["nacimiento"] = registro
        return self._resultado_error_api(
            base,
            exc,
            "",
            "",
            [],
            [],
            [],
            [],
            doris=False,
        )

    # ------------------------------------------------------------- no resueltos
    def _agregar_no_resuelto(
        self, resol: dict, meta: dict, *, registro_numero: str = ""
    ):
        nr = resol.get("no_resuelto") or {}
        crudo = _truncar(
            nr.get("codigo_crudo") or resol.get("codigo_crudo") or ""
        )
        norm = _truncar(
            nr.get("codigo_normalizado")
            or crudo
            or nr.get("texto")
            or "(sin código)",
            120,
        )
        entry = self.no_resueltos.setdefault(
            norm,
            {
                "codigo_crudo": crudo or norm,
                "codigo_normalizado": norm,
                "frecuencia": 0,
                "ejemplos": [],
                "errores": nr.get("errores") or [],
                "clasificacion": nr.get("clasificacion", ""),
                "texto": _truncar(nr.get("texto", ""), 500),
            },
        )
        entry["frecuencia"] += 1
        if len(entry["ejemplos"]) < 5:
            entry["ejemplos"].append(
                {
                    "clave": meta.get("registro_clave", ""),
                    "registro": registro_numero,
                    "parte": meta.get("parte", ""),
                    "linea": meta.get("linea", ""),
                    "texto": _truncar(nr.get("texto", ""), 200),
                }
            )

    def _guardar_no_resueltos(self):
        for norm, data in self.no_resueltos.items():
            with transaction.atomic():
                obj, creado = CodigoCIE11NoResuelto.objects.get_or_create(
                    codigo_normalizado=norm,
                    defaults={
                        "lote": self.lote,
                        "codigo_crudo": _truncar(
                            data.get("codigo_crudo") or norm
                        ),
                        "frecuencia": data["frecuencia"],
                        "ejemplos_json": data["ejemplos"],
                        "estado": CodigoCIE11NoResuelto.ESTADO_PENDIENTE,
                    },
                )
                if not creado:
                    obj.frecuencia = (obj.frecuencia or 0) + data["frecuencia"]
                    if not obj.codigo_crudo:
                        obj.codigo_crudo = _truncar(
                            data.get("codigo_crudo") or norm
                        )
                    ejemplos = list(obj.ejemplos_json or [])
                    existentes = {
                        json.dumps(e, sort_keys=True, ensure_ascii=False)
                        for e in ejemplos
                    }
                    for ejemplo in data["ejemplos"]:
                        clave = json.dumps(
                            ejemplo, sort_keys=True, ensure_ascii=False
                        )
                        if clave not in existentes and len(ejemplos) < 20:
                            ejemplos.append(ejemplo)
                            existentes.add(clave)
                    obj.ejemplos_json = ejemplos
                    obj.lote = self.lote
                    obj.save(
                        update_fields=[
                            "frecuencia",
                            "codigo_crudo",
                            "ejemplos_json",
                            "lote",
                            "actualizado_en",
                        ]
                    )

    # ---------------------------------------------------------------- guardar
    def _registrar_resultado(self, res: ResultadoCodificacionOMS, nombre: str):
        e = self.estadisticas
        e["total"] += 1
        e["procesados"] += 1
        self.por_modelo[nombre] += 1
        e["clasificaciones"][res.clasificacion_sanitizacion] += 1
        e["estados"][res.estado_validacion] += 1
        if res.estado_validacion == ResultadoCodificacionOMS.ESTADO_ERROR_API:
            e["errores"] += 1
            if len(self.errores_api_ejemplos) < 10:
                self.errores_api_ejemplos.append(
                    {
                        "clave": res.objeto_clave,
                        "error": (res.discrepancia_detalle or {}).get(
                            "error_api", ""
                        ),
                    }
                )
        if res.estado_validacion == ResultadoCodificacionOMS.ESTADO_REVISION:
            e["invalidos"] += 1
            e["sin_codigo"] += 1
        if res.estado_validacion == ResultadoCodificacionOMS.ESTADO_VALIDADO:
            e["ok"] += 1
        if res.discrepancia:
            e["discrepancias"] += 1
            if len(self.ejemplos_discrepancia) < 10:
                self.ejemplos_discrepancia.append(
                    {
                        "clave": res.objeto_clave,
                        "manual": (res.discrepancia_detalle or {}).get(
                            "manual_codigo", ""
                        ),
                        "resultado": res.codigo_cie11_doris,
                    }
                )
        if getattr(res, "_corregido", False):
            e["corregidos"] += 1
        manual_fuente = getattr(res, "_manual_fuente", "")
        if manual_fuente == "cie11":
            e["manual_cie11"] += 1
            if len(self.ejemplos_cie11) < 10:
                self.ejemplos_cie11.append(
                    {
                        "clave": res.objeto_clave,
                        "manual": getattr(res, "_manual_codigo", ""),
                        "resultado": res.codigo_cie11_doris,
                        "estado": res.estado_validacion,
                    }
                )
        elif manual_fuente == "cie10_mapeado":
            e["manual_cie10_mapeado"] += 1
        if getattr(res, "_tiene_errores_transcripcion", False):
            e["transcripcion"] += 1
            if len(self.ejemplos_transcripcion) < 10:
                self.ejemplos_transcripcion.append(
                    {
                        "clave": res.objeto_clave,
                        "codigo": res.codigo_original_legacy,
                        "clasificacion": res.clasificacion_sanitizacion,
                        "resultado": res.codigo_cie11_doris,
                        "errores": res.log_errores_transcripcion,
                    }
                )
        # Los no resueltos se acumulan en el diccionario global; aquí solo se
        # conserva el resumen del resultado.
        _ = res._no_resueltos if hasattr(res, "_no_resueltos") else []

        if not self.dry_run:
            self._guardar_resultado(res)

    def _guardar_resultado(self, res: ResultadoCodificacionOMS):
        with transaction.atomic():
            existente = ResultadoCodificacionOMS.objects.filter(
                lote=self.lote,
                modulo=res.modulo,
                objeto_clave=res.objeto_clave,
            ).first()
            if existente:
                for campo in CAMPOS_RESULTADO:
                    setattr(existente, campo, getattr(res, campo))
                # Las FKs del objeto origen son la misma clave; se refrescan por
                # si el registro se recreó, pero se conserva el pk del resultado.
                existente.defuncion = res.defuncion
                existente.ficha = res.ficha
                existente.nacimiento = res.nacimiento
                guardado = existente
            else:
                guardado = res
            # Desactivar cualquier resultado vigente previo de otro lote antes de
            # guardar el nuevo vigente (restricción única parcial).
            ResultadoCodificacionOMS.objects.filter(
                modulo=res.modulo,
                objeto_clave=res.objeto_clave,
                es_vigente=True,
            ).exclude(pk=guardado.pk or -1).update(es_vigente=False)
            guardado.es_vigente = True
            guardado.save()

    # ---------------------------------------------------------------- resumen
    def _imprimir_resumen(self):
        e = self.estadisticas
        self.stdout.write("\n=== RESUMEN ===")
        self.stdout.write(
            f"Total: {e['total']} · procesados: {e['procesados']} · "
            f"validados: {e['ok']} · corregidos: {e['corregidos']} · "
            f"requieren revisión: {e['invalidos']} · "
            f"discrepancias: {e['discrepancias']} · errores API: {e['errores']}"
        )
        self.stdout.write(
            f"Manual CIE-11 existente: {e['manual_cie11']} · "
            f"manual CIE-10 mapeado: {e['manual_cie10_mapeado']} · "
            f"con errores de transcripción: {e['transcripcion']}"
        )
        self.stdout.write(
            "Clasificaciones: "
            + json.dumps(dict(e["clasificaciones"]), ensure_ascii=False)
        )
        self.stdout.write(
            "Estados: " + json.dumps(dict(e["estados"]), ensure_ascii=False)
        )
        if self.no_resueltos:
            total_apariciones = sum(
                x["frecuencia"] for x in self.no_resueltos.values()
            )
            self.stdout.write(
                f"No resueltos: {len(self.no_resueltos)} códigos/textos únicos, "
                f"{total_apariciones} apariciones"
            )
            top = sorted(
                self.no_resueltos.values(),
                key=lambda x: (-x["frecuencia"], x["codigo_normalizado"]),
            )[:10]
            for item in top:
                self.stdout.write(
                    f"  {item['codigo_normalizado']} ({item['frecuencia']})"
                )
        else:
            self.stdout.write("No resueltos: 0")

        if self.ejemplos_cie11:
            self.stdout.write(
                f"Casos con CIE-11 manual existente (muestra {len(self.ejemplos_cie11)}):"
            )
            for x in self.ejemplos_cie11:
                self.stdout.write(
                    f"  {x['clave']} manual={x['manual']} → "
                    f"resultado={x['resultado'] or '—'} [{x['estado']}]"
                )
        if self.ejemplos_transcripcion:
            self.stdout.write(
                f"Casos con errores de transcripción/legacy (muestra {len(self.ejemplos_transcripcion)}):"
            )
            for x in self.ejemplos_transcripcion:
                errores = sorted(
                    {
                        err
                        for entrada in x["errores"]
                        for err in (entrada.get("errores") or [])
                    }
                )
                self.stdout.write(
                    f"  {x['clave']} codigo={x['codigo'] or '—'} "
                    f"clasificación={x['clasificacion']} "
                    f"errores={errores} → resultado={x['resultado'] or '—'}"
                )
        if self.ejemplos_discrepancia:
            self.stdout.write(
                f"Discrepancias con codificación manual (muestra {len(self.ejemplos_discrepancia)}):"
            )
            for x in self.ejemplos_discrepancia:
                self.stdout.write(
                    f"  {x['clave']} manual={x['manual'] or '—'} → "
                    f"resultado={x['resultado'] or '—'}"
                )
        if self.errores_api_ejemplos:
            self.stdout.write(
                f"Errores API (muestra {len(self.errores_api_ejemplos)}):"
            )
            for x in self.errores_api_ejemplos:
                self.stdout.write(f"  {x['clave']}: {x['error']}")

    # ------------------------------------------------------------- utilidades
    def _titulo_cie11(self, codigo: str) -> str:
        if not codigo:
            return ""
        return self.service._titulo_local_cie11(codigo) or ""
