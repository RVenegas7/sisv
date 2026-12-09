import csv
import io
import re
import unicodedata
from calendar import monthrange
from collections import Counter
from datetime import date, timedelta
from statistics import median

from django.contrib.auth import get_user_model
from django.db import connection
from django.db.models import Q, Count, Max
from django.db.models.functions import TruncMonth, ExtractYear, ExtractMonth
from django.db.models.functions import Coalesce
from django.http import HttpResponse, StreamingHttpResponse
from django.utils import timezone
from rest_framework.views import APIView

from sisv_backend.api import error, ok

from .models import ConfiguracionGeneral, Defuncion, FichaVigilancia, Nacimiento
from .calidad import q_sospechosos
from .presentacion import detalle_certificado
from .serializers import DefuncionSerializer, FichaVigilanciaSerializer, NacimientoSerializer
from .services import (
    dias_de_vida,
    muerte_materna_detalle,
    muerte_materna_por_organizacion,
    muerte_materna_por_semana,
    validar_seleccion_cie,
)
from .sugerencia import sugerir


def _int_param(valor, defecto=None):
    """int() tolerante."""
    try:
        return int(str(valor).strip())
    except (TypeError, ValueError):
        return defecto


from catalogos.models import CIE10, CIE11, MapeoCIE
from seguridad.models import Organizacion, Perfil
from vigilancia.models import ConsolidadoSemanal

MESES_ES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]
from vigilancia.services import (
    rango_anio_epidemiologico,
    rango_semana,
    semana_epidemiologica,
)
from seguridad.services import (
    alcance_registros,
    organizacion_destino_valida,
    organizacion_por_defecto,
    permisos_de,
)

NOMBRES_PERMISOS = {
    "puede_escribir": "crear registros",
    "puede_editar": "editar registros",
    "puede_eliminar": "eliminar registros",
    "puede_configurar": "acceder a la configuración general",
    "puede_codificar": "confirmar la codificación CIE",
}

MODELOS = {
    "nacimientos": Nacimiento,
    "defunciones": Defuncion,
    "fichas": FichaVigilancia,
}

SERIALIZADORES = {
    "nacimientos": NacimientoSerializer,
    "defunciones": DefuncionSerializer,
    "fichas": FichaVigilanciaSerializer,
}


def _denegar(permiso):
    return error(f"No tiene permiso para {NOMBRES_PERMISOS[permiso]}.", status=403)


def _por_alcance(qs, request):
    alc = alcance_registros(request.user)
    if not isinstance(alc, dict):
        return qs
    if alc["tipo"] == "CENTRO":
        return qs.filter(organizacion_id=alc["organizacion_id"])
    if alc["tipo"] == "REGIONAL" and alc.get("estado"):
        return qs.filter(estado=alc["estado"])
    return qs


def _consolidados_por_alcance(request):
    """Consolidados semanales de vigilancia según el alcance del usuario."""
    qs = ConsolidadoSemanal.objects.select_related("organizacion", "creado_por").prefetch_related("filas")
    alc = alcance_registros(request.user)
    if isinstance(alc, dict):
        if alc["tipo"] == "CENTRO":
            qs = qs.filter(organizacion_id=alc["organizacion_id"])
        elif alc["tipo"] == "REGIONAL" and alc.get("estado"):
            qs = qs.filter(organizacion__estado=alc["estado"])
    return qs


def _totales_consolidados(qs):
    """Agrega consolidados: total, por tipo/estado/origen y casos acumulados."""
    por_tipo = Counter()
    por_estado = Counter()
    por_origen = Counter()
    casos = 0
    for c in qs:
        por_tipo[c.tipo] += 1
        por_estado[c.estado] += 1
        por_origen[c.origen] += 1
        casos += sum(f.total for f in c.filas.all())
    return {
        "total": len(qs),
        "por_tipo": dict(por_tipo),
        "por_estado": dict(por_estado),
        "por_origen": dict(por_origen),
        "casos": casos,
    }


def _capitulo_cie11(r, mapa):
    if r.cie11_id:
        cap = r.cie11.capitulo
        return cap.titulo if cap else "CIE-11 sin capítulo"
    if r.cie10_id:
        m = mapa.get(r.cie10_id)
        if m is not None and m.cie11_id and m.cie11.capitulo:
            return m.cie11.capitulo.titulo
        return "CIE-10 sin equivalencia"
    return "Sin código"


def _filtros_fecha_estado(qs, desde, hasta, estado):
    if desde:
        qs = qs.filter(fecha_evento__gte=desde)
    if hasta:
        qs = qs.filter(fecha_evento__lte=hasta)
    if estado:
        qs = qs.filter(estado=estado)
    return qs


def _grupo_contar(qs, campo, sin_filtro="Sin dato"):
    """Agrupación {valor: cantidad} hecha en SQL (GROUP BY), no en Python."""
    return {
        (str(v) if v is not None else sin_filtro): n
        for v, n in qs.values(campo).annotate(n=Count("id")).values_list(campo, "n")
    }


def _por_estado_evento(qs):
    """Estado geográfico del registro: el del centro (organización), o el del
    evento cuando la org no está asignada (p. ej. defunciones de domicilio)."""
    return _grupo_contar(
        qs.annotate(estado_evento=Coalesce("organizacion__estado", "estado")), "estado_evento"
    )


def _residentes_otros_estados(qs, estado_evento):
    """Registros ocurridos en ``estado_evento`` con residencia en otro estado,
    agrupados por estado de residencia de mayor a menor."""
    return {
        str(est): n
        for est, n in qs.annotate(estado_evento=Coalesce("organizacion__estado", "estado"))
        .filter(estado_evento=estado_evento)
        .exclude(estado="")
        .exclude(Q(estado=estado_evento))
        .values("estado")
        .annotate(n=Count("id"))
        .order_by("-n")
        .values_list("estado", "n")
    }


def _fecha_param(valor):
    """date() tolerante a partir de `AAAA-MM-DD`; `None` si no se puede leer."""
    try:
        return date.fromisoformat(str(valor or "").strip())
    except ValueError:
        return None


def _filtro_anio(anio):
    """Filtro por **año epidemiológico**, no civil.

    El año epidemiológico no coincide con el calendario: la semana 1 de 2026 empieza el
    domingo 04-01-2026 y la 53 de 2025 (28-12-2025 a 03-01-2026) se lleva el 1, 2 y 3 de
    enero. Filtrar por ``fecha_evento__year`` metía en 2025 las ocurridas en la semana 1 de
    2026 y dejaba fuera las de 2026 que pertenecen a la 53 de 2025.
    """
    desde, hasta = rango_anio_epidemiologico(anio)
    return {"fecha_evento__gte": desde, "fecha_evento__lte": hasta}


def _rango_epidemiologico(anio):
    """`(desde, hasta)` del año epidemiológico, para las consultas que no son sobre
    `fecha_evento` sino sobre la fecha del legacy."""
    return rango_anio_epidemiologico(anio)


def _alcance_acotado(user):
    """¿El usuario solo ve parte de los datos (su centro o su estado)?"""
    return isinstance(alcance_registros(user), dict)


def _por_semana(qs):
    """Conteo por semana epidemiológica venezolana {SE: cantidad}.

    Se agrupa por fecha en SQL y la fecha se convierte a semana en Python: la convención
    (``vigilancia.services.semana_epidemiologica``) no es ISO y no se puede expresar con
    ``ExtractWeek``, que es ISO.
    """
    por_fecha = qs.values("fecha_evento").annotate(n=Count("id")).values_list("fecha_evento", "n")
    contador = Counter()
    for fecha_evento, n in por_fecha:
        if fecha_evento:
            contador[semana_epidemiologica(fecha_evento)[1]] += n
    return {int(se): n for se, n in contador.items()}


def _neonatales_por_semana(qs):
    """Muertes neonatales (0-30 días de vida, inclusive) por semana epidemiológica venezolana."""
    contador = Counter()
    for fecha_evento, fecha_nacimiento, edad, unidad in qs.values_list(
        "fecha_evento", "fecha_nacimiento", "edad", "edad_unidad"
    ):
        if not fecha_evento:
            continue
        dias = dias_de_vida(edad, unidad, fecha_evento, fecha_nacimiento)
        if dias is not None and dias <= 30:
            contador[semana_epidemiologica(fecha_evento)[1]] += 1
    return {int(se): n for se, n in contador.items()}


def contar_neonatales(qs):
    """Total de muertes neonatales (0-30 días de vida, inclusive) en el queryset."""
    total = 0
    for fecha_evento, fecha_nacimiento, edad, unidad in qs.values_list(
        "fecha_evento", "fecha_nacimiento", "edad", "edad_unidad"
    ):
        dias = dias_de_vida(edad, unidad, fecha_evento, fecha_nacimiento)
        if dias is not None and dias <= 30:
            total += 1
    return total


def _mortalidad_materno_infantil(request, qs_def, filtro):
    """MM y MN del tablero.

    **MM sale del registro de investigación de la oficina** (`RENGLON_CASOSMM`
    enlazado a `CASOS_MMI`), no de `Defuncion.embarazo_o_puerperio`. Ese campo del
    certificado es un aviso opcional del certificador y lo diligencia en 7 de las
    18 muertes maternas de 2026: contarlo da 7 donde el registro da 18, que es justo
    lo que reportó la responsable de Lara.

    El registro trae establecimiento (`CASOS_MMI."HDOCUMENTO"` → `DOCUMENTO."HORIGEN"`,
    19 centros, todos del árbol Lara), así que **el MM sí se recorta por alcance** igual
    que el MN y que las defunciones.

    El conteo de certificados no se pierde: pasa a `mm_certificadas` con cuántas siguen
    sin CIE, y así la diferencia entre ambos queda a la vista en vez de esconderse
    dentro de un total.
    """
    mm_certificadas = qs_def.filter(embarazo_o_puerperio=True)
    codificadas = mm_certificadas.filter(codificacion_pendiente=False).count()

    por_semana_registro = None
    if filtro:
        por_semana_registro = muerte_materna_por_semana(
            filtro.get("fecha_evento__gte"), filtro.get("fecha_evento__lte"),
            organizaciones=_organizaciones_del_alcance(request),
        )

    # `None` = no se pudo leer el registro legacy.
    # Un dict **vacío** con alcance acotado no es "cero muertes": es que los
    # establecimientos legacy no resolvieron a las organizaciones que el usuario ve
    # (los nombres del legacy, "HOSP. CENTRAL UNIV. DR. ANTONIO MARIA PINEDA", no son
    # los de `Organizacion`, "Hospital Central de Barquisimeto"). Mostrar 0 ahí sería
    # afirmar que el centro no tuvo muertes maternas, que es lo contrario de lo que se
    # sabe, así que en ese caso se cae al certificado, que sí es por centro.
    if por_semana_registro is None or (not por_semana_registro and _alcance_acotado(request.user)):
        mm = mm_certificadas.count()
        fuente = "CERTIFICADO"
    else:
        mm = sum(por_semana_registro.values())
        fuente = "REGISTRO_INVESTIGACION"

    return {
        "mm": mm,
        "mm_fuente": fuente,
        "mm_certificadas": mm_certificadas.count(),
        "mm_codificadas": codificadas,
        "mm_pendientes": mm_certificadas.count() - codificadas,
        "mn": contar_neonatales(qs_def),
    }


def _organizaciones_del_alcance(request):
    """IDs de organización que el usuario puede ver, o `None` si ve todas.

    `None` significa "sin filtro", que es lo que espera
    `muerte_materna_por_organizacion`. Con alcance de centro o regional se traduce el
    alcance a un conjunto de organizaciones para que el MM del registro respete la
    misma frontera que las defunciones.
    """
    alc = alcance_registros(request.user)
    if not isinstance(alc, dict):
        return None
    if alc["tipo"] == "CENTRO":
        return {alc["organizacion_id"]}
    if alc["tipo"] == "REGIONAL" and alc.get("estado"):
        return set(Organizacion.objects.filter(estado=alc["estado"]).values_list("id", flat=True))
    return None


def _fusionar(series):
    """Une series {clave: {modulo: n}} rellenando ceros para todas las claves y módulos."""
    resultado = {}
    claves = set()
    for _m, datos in series:
        claves.update(datos)
        for k, n in datos.items():
            resultado.setdefault(k, {})[_m] = n
    for k in claves:
        for m, _ in series:
            resultado[k].setdefault(m, 0)
    return resultado


def _ordenar_por_clave(series_con_suma):
    return dict(sorted(series_con_suma.items(), key=lambda kv: -sum(kv[1].values())))


def _mensual(qs):
    """Conteo mensual {YYYY-MM: cantidad} con truncamiento de mes en SQL."""
    return {
        f"{mes.year}-{mes.month:02d}": n
        for mes, n in qs.annotate(mes=TruncMonth("fecha_evento"))
        .values("mes")
        .annotate(n=Count("id"))
        .values_list("mes", "n")
        if mes
    }


def _capitulo_por_mapeo(qs):
    """Capítulo CIE-11 unificado (cross-walk) agrupado en SQL.

    - Registros CIE-11: por su capítulo directo.
    - Registros CIE-10: por el capítulo de su equivalencia o «CIE-10 sin equivalencia».
    - Sin código: «Sin código».
    """
    resultado = {}
    for titulo, n in (
        qs.exclude(cie11=None)
        .values("cie11__capitulo__titulo")
        .annotate(n=Count("id"))
        .values_list("cie11__capitulo__titulo", "n")
    ):
        clave = titulo or "CIE-11 sin capítulo"
        resultado[clave] = resultado.get(clave, 0) + n
    ids = list(qs.exclude(cie10=None).values_list("cie10_id", flat=True).distinct())
    mapa = {}
    for m in MapeoCIE.objects.filter(cie10_id__in=ids).select_related("cie11__capitulo"):
        mapa.setdefault(m.cie10_id, m)
    for c10_id, n in (
        qs.exclude(cie10=None).values("cie10_id").annotate(n=Count("id")).values_list("cie10_id", "n")
    ):
        m = mapa.get(c10_id)
        cap = None
        if m is not None and m.cie11_id and m.cie11.capitulo_id:
            cap = m.cie11.capitulo.titulo
        clave = cap or "CIE-10 sin equivalencia"
        resultado[clave] = resultado.get(clave, 0) + n
    sin_codigo = qs.filter(cie10=None, cie11=None).count()
    if sin_codigo:
        resultado["Sin código"] = resultado.get("Sin código", 0) + sin_codigo
    return resultado


class _RegistroAPI(APIView):
    modelo = None
    serializer = None
    etiqueta = "registro"
    buscar = []
    relaciones = ()

    def _qs(self, request):
        qs = self.modelo.objects.all()
        if self.relaciones:
            qs = qs.select_related(*self.relaciones)
        return _por_alcance(qs, request)

    def _obtener(self, request, pk):
        try:
            return self._qs(request).get(pk=pk)
        except self.modelo.DoesNotExist:
            return None

    def get(self, request, pk=None):
        if pk is not None:
            r = self._obtener(request, pk)
            if r is None:
                return error(f"{self.etiqueta.title()} no encontrado", status=404)
            return ok(self.serializer(r).data)

        qs = self._qs(request)
        q = request.query_params.get("q", "").strip()
        if q:
            cond = None
            for campo in self.buscar:
                c = Q(**{f"{campo}__icontains": q})
                cond = c if cond is None else cond | c
            if cond is not None:
                qs = qs.filter(cond)
        lote = request.query_params.get("lote", "").strip()
        if lote:
            qs = qs.filter(lote_id=lote)
        version = request.query_params.get("version", "").strip().upper()
        if version:
            qs = qs.filter(version_cie=version)
        estado_registro = request.query_params.get("estado_registro", "").strip().upper()
        if estado_registro and hasattr(self.modelo, "estado_registro"):
            qs = qs.filter(estado_registro=estado_registro)
        pendientes = request.query_params.get("pendientes", "").strip()
        if pendientes and pendientes.lower() in ("1", "true", "si"):
            qs = qs.filter(codificacion_pendiente=True)
        sospechosos = request.query_params.get("sospechosos", "").strip()
        campo_numero = getattr(self, "campo_numero", None)
        if sospechosos.lower() in ("1", "true", "si") and campo_numero:
            # §35: número no numérico o nombre con dígitos incrustados.
            qs = qs.filter(q_sospechosos(campo_numero, getattr(self, "campos_nombre", ())))
        anio = request.query_params.get("anio", "").strip()
        if anio and anio.lower() != "todos":
            try:
                qs = qs.filter(**_filtro_anio(int(anio)))
            except ValueError:
                pass
        qs = qs.order_by("-fecha_evento", "-creado_en")
        try:
            pagina = max(1, int(request.query_params.get("pagina", 1)))
            por_pagina = min(500, max(1, int(request.query_params.get("por_pagina", 100))))
        except (TypeError, ValueError):
            pagina, por_pagina = 1, 100
        total = qs.count()
        inicio = (pagina - 1) * por_pagina
        lote = list(qs[inicio : inicio + por_pagina])
        return ok(
            self.serializer(lote, many=True).data,
            count=total,
            pagination={
                "pagina": pagina,
                "por_pagina": por_pagina,
                "total": total,
                "paginas": (total + por_pagina - 1) // por_pagina,
            },
        )

    def post(self, request):
        if not permisos_de(request.user)["puede_escribir"]:
            return _denegar("puede_escribir")
        datos = request.data or {}
        s = self.serializer(data=datos)
        if not s.is_valid():
            return error("Datos inválidos", s.errors, 400)
        org_id = organizacion_por_defecto(request.user, datos)
        if org_id is not None and not organizacion_destino_valida(request.user, org_id):
            return error("La organización destino está fuera de su alcance geográfico.", status=403)
        # §45: la transcripción se atribuye en el alta, nunca en el PATCH. El autor es
        # siempre `request.user` (los serializers lo declaran read-only).
        obj = s.save(
            organizacion_id=org_id,
            transcrito_por=request.user if request.user.is_authenticated else None,
            transcrito_en=timezone.now(),
        )
        return ok(self.serializer(obj).data, message=f"{self.etiqueta.title()} creado", status=201)

    def put(self, request, pk):
        return self._actualizar(request, pk, parcial=False)

    def patch(self, request, pk):
        return self._actualizar(request, pk, parcial=True)

    def _actualizar(self, request, pk, parcial):
        if not permisos_de(request.user)["puede_editar"]:
            return _denegar("puede_editar")
        r = self._obtener(request, pk)
        if r is None:
            return error(f"{self.etiqueta.title()} no encontrado", status=404)
        datos = request.data or {}
        s = self.serializer(r, data=datos, partial=parcial)
        if not s.is_valid():
            return error("Datos inválidos", s.errors, 400)
        alc = alcance_registros(request.user)
        forzar_centro = isinstance(alc, dict) and alc["tipo"] == "CENTRO"
        if "organizacion" in datos or forzar_centro:
            org_id = organizacion_por_defecto(request.user, datos)
            if not organizacion_destino_valida(request.user, org_id):
                return error("La organización destino está fuera de su alcance geográfico.", status=403)
            s.save(organizacion_id=org_id)
        else:
            s.save()
        return ok(self.serializer(s.instance).data, message=f"{self.etiqueta.title()} actualizado")

    def delete(self, request, pk):
        if not permisos_de(request.user)["puede_eliminar"]:
            return _denegar("puede_eliminar")
        r = self._obtener(request, pk)
        if r is None:
            return error(f"{self.etiqueta.title()} no encontrado", status=404)
        r.delete()
        return ok(None, message=f"{self.etiqueta.title()} eliminado")


class CodificacionView(APIView):
    """Bandeja de codificación: resumen y lista de pendientes por módulo.

    GET /api/registros/codificacion/?modulo=defunciones&q=...&anio=...&pagina=...
    Devuelve {resumen: {defunciones, nacimientos, fichas}, count, items, pagination}.
    La edición del CIE se hace con los PATCH de cada módulo (validan versión por fecha).
    """

    def get(self, request):
        resumen = {}
        for clave, modelo in MODELOS.items():
            qs = _por_alcance(modelo.objects.filter(codificacion_pendiente=True), request)
            resumen[clave] = qs.count()

        modulo = (request.query_params.get("modulo", "defunciones") or "defunciones").strip().lower()
        if modulo not in MODELOS:
            return error(f"Módulo no válido: {modulo}", status=400)
        qs = MODELOS[modulo].objects.select_related("organizacion").filter(codificacion_pendiente=True)
        qs = _por_alcance(qs, request)
        q = request.query_params.get("q", "").strip()
        if q:
            condiciones = []
            if modulo == "defunciones":
                condiciones = [
                    Q(registro_numero__icontains=q),
                    Q(numero_certificado__icontains=q),
                    Q(fallecido_nombres__icontains=q),
                    Q(fallecido_apellidos__icontains=q),
                ]
            elif modulo == "nacimientos":
                condiciones = [
                    Q(registro_numero__icontains=q),
                    Q(numero_planilla__icontains=q),
                    Q(madre_nombres__icontains=q),
                    Q(madre_apellidos__icontains=q),
                ]
            else:
                condiciones = [
                    Q(codigo_notificacion__icontains=q),
                    Q(paciente_nombres__icontains=q),
                    Q(paciente_apellidos__icontains=q),
                ]
            cond = condiciones[0]
            for cc in condiciones[1:]:
                cond |= cc
            qs = qs.filter(cond)
        anio = request.query_params.get("anio", "").strip()
        if anio and anio.lower() != "todos":
            try:
                qs = qs.filter(**_filtro_anio(int(anio)))
            except ValueError:
                pass
        qs = qs.order_by("-fecha_evento", "-creado_en")
        try:
            pagina = max(1, int(request.query_params.get("pagina", 1)))
            por_pagina = min(200, max(1, int(request.query_params.get("por_pagina", 50))))
        except (TypeError, ValueError):
            pagina, por_pagina = 1, 50
        total = qs.count()
        inicio = (pagina - 1) * por_pagina
        lote = list(qs[inicio : inicio + por_pagina])
        serializer = SERIALIZADORES[modulo]
        return ok(
            serializer(lote, many=True).data,
            count=total,
            resumen=resumen,
            pagination={
                "pagina": pagina,
                "por_pagina": por_pagina,
                "total": total,
                "paginas": (total + por_pagina - 1) // por_pagina,
            },
        )


_CAMPO_NUMERO = {
    "defunciones": "registro_numero",
    "nacimientos": "registro_numero",
    "fichas": "codigo_notificacion",
}

# El número que la oficina anota es el **impreso en el papel** (§31), no el
# `registro_numero`, que es la clave de Oracle (`LEG-CERT-<id>`) y el operario no conoce.
_CAMPO_NUMERO_FISICO = {
    "defunciones": "numero_certificado",
    "nacimientos": "numero_planilla",
}


def _variantes_numero(numero):
    """Formas de teclear el mismo número impreso: tal cual y sin espacios ni puntos.

    El legacy trae números transcritos con separadores (`.223487`, `7.449.2`, `047 07745`);
    si el operario los teclea sin ellos sigue siendo el mismo número (§35).
    """
    base = (numero or "").strip()
    if not base:
        return []
    variantes = [base]
    compacto = re.sub(r"[\s.]", "", base)
    if compacto and compacto != base:
        variantes.append(compacto)
    return variantes


def _candidatos(qs, limite=10):
    """Resumen de los certificados que comparten el número físico (el dato no es único)."""
    return [
        {
            "id": r.pk,
            "registro_numero": getattr(r, "registro_numero", "") or getattr(r, "codigo_notificacion", ""),
            "fecha_evento": r.fecha_evento.isoformat() if r.fecha_evento else None,
            "organizacion_nombre": r.organizacion.nombre if r.organizacion_id else "",
        }
        for r in qs[:limite]
    ]


def _coincidencias_fisicas(qs, campo, variantes):
    """Certificados cuyo número impreso coincide con alguna variante tecleada.

    Primero el número tal cual; después el mismo número **escrito con otros separadores**
    (el legacy tiene `.223487`, `7.449.2`, `047 07745`): se comparan solo los dígitos y se
    toleran puntos, guiones y espacios entre ellos. Ordenados del evento más reciente.
    """
    for variante in variantes:
        encontrados = qs.filter(**{f"{campo}__iexact": variante}).order_by("-fecha_evento", "-id")
        if encontrados.exists():
            return encontrados
    for variante in variantes:
        compacto = re.sub(r"[\s.\-]", "", variante)
        if len(compacto) >= 3 and compacto.isdigit():
            # Tolerar separadores también en los extremos: el legacy guarda `.223487`.
            patron = r"^[.\s\-]*" + r"[.\s\-]*".join(compacto) + r"[.\s\-]*$"
            encontrados = qs.filter(**{f"{campo}__regex": patron}).order_by("-fecha_evento", "-id")
            if encontrados.exists():
                return encontrados
    return None


# Mínimo de dígitos para aceptar un sufijo del Nº de registro (§49). Los ids de Oracle
# tienen 9–10 dígitos y los números impresos 7–8: con menos de 8 el riesgo de confundir
# un Nº impreso no encontrado con el final de un registro ajeno es alto.
MIN_DIGITOS_SUFIJO = 8


def _coincidencias_sufijo(qs, campo, variantes):
    """Registros cuyo ``campo`` **termina** en los dígitos tecleados (§49).

    El operario conoce el Nº de registro completo (`LEG-CERT-998706314`) y teclea solo
    la parte numérica. Se exige que antes del sufijo **no haya otro dígito**, para que
    `998706314` no encuentre `1998706314`.
    """
    for variante in variantes:
        digitos = re.sub(r"[\s.\-]", "", variante)
        if len(digitos) < MIN_DIGITOS_SUFIJO or not digitos.isdigit():
            continue
        patron = r"(^|[^0-9])" + digitos + r"$"
        encontrados = qs.filter(**{f"{campo}__regex": patron}).order_by("-fecha_evento", "-id")
        if encontrados.exists():
            return encontrados
    return None


def _buscar_certificado(modulo, numero, request):
    """Busca un certificado por número respetando el alcance.

    Devuelve ``(registro, meta)`` o ``(None, respuesta_de_error)``.

    Se busca **primero por el número impreso** (§31): `numero_certificado` en las
    defunciones y `numero_planilla` en los nacimientos, que es el número del papel.
    Después por el `registro_numero`/`codigo_notificacion` completo (`LEG-CERT-…`) y,
    por último, por su **sufijo numérico** (§49): `998706314` encuentra
    `LEG-CERT-998706314`. El número completo sigue siendo la clave de la confirmación.

    El número físico **no es único** en el histórico (números repetidos y transcritos mal:
    61 defunciones y 343 planillas duplicadas al 29/10/2026), así que se devuelve el evento
    más reciente y el `aviso` dice cuántos coinciden con sus datos, para que quien codifica
    compruebe la fecha del papel antes de confirmar.
    """
    if modulo not in MODELOS:
        return None, error(f"Módulo no válido: {modulo}", status=400)
    variantes = _variantes_numero(numero)
    if not variantes:
        return None, error("Debe indicar el número del certificado.", status=400)
    qs = _por_alcance(
        MODELOS[modulo].objects.select_related("organizacion", "cie10", "cie11", "codificado_por"),
        request,
    )
    campo_fisico = _CAMPO_NUMERO_FISICO.get(modulo)
    if campo_fisico:
        encontrados = _coincidencias_fisicas(qs, campo_fisico, variantes)
        if encontrados is not None:
            total = encontrados.count()
            aviso = ""
            if total > 1:
                aviso = (
                    f"Hay {total} certificados con el número «{variantes[0]}»; se muestra el más reciente. "
                    "Compare la fecha y el centro con el papel antes de codificar."
                )
            return encontrados.first(), {
                "origen": "fisico",
                "numero_buscado": variantes[0],
                "coincidencias": total,
                "aviso": aviso,
                "candidatos": _candidatos(encontrados) if total > 1 else [],
            }

    campo_registro = _CAMPO_NUMERO[modulo]
    for variante in variantes:
        registro = qs.filter(**{f"{campo_registro}__iexact": variante}).order_by("-fecha_evento", "-id").first()
        if registro is not None:
            return registro, {
                "origen": "registro",
                "numero_buscado": variante,
                "coincidencias": 1,
                "aviso": "",
                "candidatos": [],
            }

    # §49: el número de registro completo (`LEG-CERT-998706314`) se teclea acortado.
    encontrados = _coincidencias_sufijo(qs, campo_registro, variantes)
    if encontrados is not None:
        total = encontrados.count()
        primero = encontrados.first()
        completo = getattr(primero, campo_registro)
        if total > 1:
            aviso = (
                f"Hay {total} registros cuyo Nº de registro termina en «{variantes[0]}»; "
                f"se muestra el más reciente ({completo}). Compare la fecha y el centro."
            )
        else:
            aviso = (
                f"Se interpretó «{variantes[0]}» como el final del Nº de registro {completo}."
            )
        return primero, {
            "origen": "registro_sufijo",
            "numero_buscado": variantes[0],
            "coincidencias": total,
            "aviso": aviso,
            "candidatos": _candidatos(encontrados) if total > 1 else [],
        }
    return None, error(
        f"Certificado no encontrado o fuera de su alcance: «{variantes[0]}». "
        "Busque por el Nº impreso (MSDS) o por el Nº de registro, completo o su final numérico.",
        status=404,
    )


def _resolver_certificado(modulo, numero, request):
    """Igual que `_buscar_certificado` con la firma clásica ``(registro, error)``."""
    registro, meta = _buscar_certificado(modulo, numero, request)
    if registro is None:
        return None, meta
    return registro, None


from registros.codificacion import cie_por_codigo as _cie_por_codigo


def _guardar_sugerencia(registro, resultado):
    """Persiste la sugerencia para dejar constancia de qué se propuso antes de confirmar."""
    basica = resultado.get("causa_basica") or {}
    registro.sugerencia_codigo = basica.get("codigo", "") or ""
    registro.sugerencia_titulo = (basica.get("titulo", "") or "")[:500]
    registro.sugerencia_origen = resultado.get("origen", "CATALOGO")
    registro.sugerencia_json = resultado
    registro.sugerencia_en = timezone.now()
    registro.save(update_fields=[
        "sugerencia_codigo", "sugerencia_titulo", "sugerencia_origen",
        "sugerencia_json", "sugerencia_en",
    ])


def _sugerencia_actual(registro):
    detalle = registro.sugerencia_json
    return {
        "codigo": registro.sugerencia_codigo,
        "titulo": registro.sugerencia_titulo,
        "version": detalle.get("version") if isinstance(detalle, dict) else None,
        "origen": registro.sugerencia_origen,
        "origen_label": registro.get_sugerencia_origen_display() if registro.sugerencia_origen else "",
        "en": registro.sugerencia_en,
        "detalle": detalle,
    }


class ConsultaCertificadoView(APIView):
    """Consulta un certificado por número: todo lo registrado + la sugerencia CIE.

    GET /api/registros/consulta/?modulo=defunciones&numero=5143453
    GET /api/registros/consulta/?modulo=defunciones&id=123456

    El número puede ser el **impreso en el certificado** (`numero_certificado` /
    `numero_planilla`, §31), el `registro_numero` legacy completo (`DEF-2026-000003`,
    `LEG-CERT-999473093`) o **su final numérico** (`999473093`, §49); se busca en ese
    orden. La respuesta trae `numero_origen` (`fisico`/`registro`/`registro_sufijo`),
    `numero_fisico`, `coincidencias` y `aviso` cuando el número físico está repetido en
    el histórico o cuando el sufijo coincide con más de un registro.

    ``id`` abre **ese** registro exacto, sin pasar por el número. Lo usa el detalle
    semanal de MM / MI, donde el número impreso no sirve como llave (hay certificados
    con el mismo número y filas del legacy sin número): buscar por id muestra el
    certificado que se está cotejando y no «el más reciente con ese número».

    Solo lectura: el detalle agrupado lo arma `presentacion.detalle_certificado`. Si el
    certificado aún no está confirmado, se (re)calcula la sugerencia con el catálogo
    local y se guarda, para que quede la constancia de qué se propuso al confirmar.
    Esa propuesta **no pisa** la que ya venga del código del legacy (`origen=LEGACY`,
    §52): esa es la que interesa y se confirmaría como está.
    """

    def get(self, request):
        modulo = (request.query_params.get("modulo", "defunciones") or "").strip().lower()
        if modulo not in MODELOS:
            return error(f"Módulo no válido: {modulo}", status=400)
        pk = _int_param(request.query_params.get("id"))
        if pk is not None:
            registro = _por_alcance(
                MODELOS[modulo].objects.select_related(
                    "organizacion", "cie10", "cie11", "codificado_por"
                ),
                request,
            ).filter(pk=pk).first()
            if registro is None:
                return error(
                    "Certificado no encontrado o fuera de su alcance.", status=404
                )
            meta = {
                "origen": "id",
                "numero_buscado": str(pk),
                "coincidencias": 1,
                "aviso": "",
                "candidatos": [],
            }
        else:
            registro, meta = _buscar_certificado(
                modulo, request.query_params.get("numero"), request
            )
            if registro is None:
                return meta
        if not registro.codificado_en and not (
            registro.sugerencia_origen == "LEGACY" and registro.sugerencia_codigo
        ):
            _guardar_sugerencia(registro, sugerir(registro))
        serializer = SERIALIZADORES[modulo]
        campo_fisico = _CAMPO_NUMERO_FISICO.get(modulo)
        return ok({
            "modulo": modulo,
            # `numero` sigue siendo el identificador con el que se confirma (único).
            "numero": getattr(registro, _CAMPO_NUMERO[modulo]),
            "numero_fisico": getattr(registro, campo_fisico, "") if campo_fisico else "",
            "numero_buscado": meta["numero_buscado"],
            "numero_origen": meta["origen"],
            "coincidencias": meta["coincidencias"],
            "aviso": meta["aviso"],
            "candidatos": meta["candidatos"],
            "registro": serializer(registro).data,
            "detalle": detalle_certificado(registro),
            "sugerencia": _sugerencia_actual(registro),
            "puede_codificar": permisos_de(request.user)["puede_codificar"],
        })


class ConfirmarCodificacionView(APIView):
    """Confirma la codificación CIE de un certificado (rol CODIFICADOR).

    POST /api/registros/consulta/confirmar/
    body: ``{"modulo": "defunciones", "numero": "...", "codigo": "...", "version_cie": "CIE11"}``

    El código debe existir en el catálogo y ser coherente con la fecha del evento
    (misma validación que la captura). Queda la auditoría de quién y cuándo confirmó.
    """

    def post(self, request):
        if not permisos_de(request.user)["puede_codificar"]:
            return _denegar("puede_codificar")
        datos = request.data or {}
        modulo = (datos.get("modulo", "") or "").strip().lower()
        registro, err = _resolver_certificado(modulo, datos.get("numero"), request)
        if err:
            return err

        version = (datos.get("version_cie") or registro.version_cie or "CIE11").strip().upper()
        if version not in ("CIE10", "CIE11"):
            return error("Versión CIE no válida.", status=400)

        if modulo == "defunciones":
            from registros.services import confirmar_causa_defuncion
            try:
                confirmar_causa_defuncion(
                    registro,
                    version=version,
                    codigo_input=datos.get("codigo"),
                    usuario=request.user,
                    parte=(datos.get("parte") or "I"),
                    linea=(datos.get("linea") or "a"),
                    orden_en_linea=int(datos.get("orden_en_linea") or 1),
                    texto_medico=datos.get("texto_medico") or (registro.causa_directa or ""),
                    origen="MANUAL",
                )
            except ValueError as exc:
                return error(str(exc), status=400)
            registro.refresh_from_db()
        else:
            cie_obj = _cie_por_codigo(version, datos.get("codigo"))
            if cie_obj is None:
                return error(f"Código {version} no encontrado en el catálogo: {datos.get('codigo')}", status=400)

            nuevo_cie10 = cie_obj if version == "CIE10" else None
            nuevo_cie11 = cie_obj if version == "CIE11" else None
            errores = validar_seleccion_cie(version, nuevo_cie10, nuevo_cie11, registro.fecha_evento)
            if errores:
                return error("No se puede confirmar esa codificación", errores, 400)

            registro.version_cie = version
            registro.cie10 = nuevo_cie10
            registro.cie11 = nuevo_cie11
            registro.confirmar_codificacion(request.user)
            registro.save()

        serializer = SERIALIZADORES[modulo]
        return ok(serializer(registro).data, message="Codificación confirmada")


class NacimientoView(_RegistroAPI):
    modelo = Nacimiento
    serializer = NacimientoSerializer
    etiqueta = "nacimiento"
    buscar = [
        "registro_numero", "numero_planilla", "numero_historia_clinica",
        "madre_nombres", "madre_apellidos", "madre_cedula",
        "padre_nombres", "padre_apellidos", "padre_cedula",
        "nino_nombres", "nino_apellidos",
    ]
    # §35: número físico y nombres para el filtro «solo con datos sospechosos».
    campo_numero = "numero_planilla"
    campos_nombre = ("nino_nombres", "madre_nombres", "padre_nombres")
    # La residencia habitual de la madre y del padre son cuatro FKs al árbol territorial
    # (EV-25 §23.3); sin esto el listado hace cuatro consultas más por fila.
    relaciones = (
        "organizacion",
        "madre_residencia_parroquia",
        "madre_residencia_comunidad",
        "padre_residencia_parroquia",
        "padre_residencia_comunidad",
    )


class DefuncionView(_RegistroAPI):
    modelo = Defuncion
    serializer = DefuncionSerializer
    etiqueta = "defunción"
    buscar = ["registro_numero", "numero_certificado", "fallecido_cedula", "fallecido_nombres", "fallecido_apellidos"]
    # §35: número físico y nombres para el filtro «solo con datos sospechosos».
    campo_numero = "numero_certificado"
    campos_nombre = ("fallecido_nombres", "madre_nombres")

    def _guardar_causas_detalle(self, defuncion, causas):
        """Reemplaza las líneas EV-14 sin tocar la causa básica ya confirmada.

        La fila marcada `es_causa_basica` nunca se borra y conserva su marca aunque
        el formulario vuelva a enviar la misma línea: el clúster confirmado es el
        que se envió al central y no puede degradarse al editar el certificado.
        """
        if causas is None or not isinstance(causas, list):
            return
        from registros.models import DefuncionCausa
        basica = DefuncionCausa.objects.filter(defuncion=defuncion, es_causa_basica=True).first()
        claves = set()
        for item in causas:
            if not isinstance(item, dict):
                continue
            parte = (item.get("parte") or "").strip().upper()
            linea = str(item.get("linea") or "").strip().lower()
            if not parte or not linea:
                continue
            try:
                orden = int(item.get("orden_en_linea") or 1)
            except (TypeError, ValueError):
                orden = 1
            claves.add((parte, linea, orden))
            es_basica = bool(
                basica
                and basica.parte == parte
                and basica.linea == linea
                and basica.orden_en_linea == orden
            )
            defaults = {
                "texto_medico": item.get("texto_medico") or "",
                "sistema_cie": (item.get("sistema_cie") or defuncion.version_cie or "CIE11").upper(),
                "cie10_tallo_id": item.get("cie10_tallo") or None,
                "cie11_tallo_id": item.get("cie11_tallo") or None,
                "codigo_cluster": (item.get("codigo_cluster") or "")[:120],
                "origen_dato": (item.get("origen_dato") or "MANUAL").upper(),
            }
            if es_basica:
                # No se degrada la básica; su clúster lo fija la confirmación.
                defaults.pop("codigo_cluster")
            DefuncionCausa.objects.update_or_create(
                defuncion=defuncion,
                parte=parte,
                linea=linea,
                orden_en_linea=orden,
                defaults={**defaults, "es_causa_basica": es_basica},
            )
        # Solo se eliminan las líneas no confirmadas que el formulario ya no trae.
        for causa in DefuncionCausa.objects.filter(defuncion=defuncion, es_causa_basica=False):
            if (causa.parte, causa.linea, causa.orden_en_linea) not in claves:
                causa.delete()

    def post(self, request):
        from django.db import transaction

        with transaction.atomic():
            resp = super().post(request)
            if resp.status_code not in (200, 201):
                return resp
            data = resp.data.get("data") or {}
            obj = Defuncion.objects.filter(pk=data.get("id")).first()
            if obj and isinstance(request.data, dict):
                self._guardar_causas_detalle(obj, request.data.get("causas_detalle"))
                # La respuesta del alta se re-serializa para incluir las líneas EV-14
                # que se acaban de guardar (el serializer de `super().post` es previo).
                return ok(
                    DefuncionSerializer(obj).data,
                    resp.data.get("message", "Defunción creada"),
                    status=resp.status_code,
                )
            return resp

    def patch(self, request, pk=None):
        causas = request.data.get("causas_detalle") if isinstance(request.data, dict) else None
        resp = super().patch(request, pk)
        if resp.status_code == 200 and causas is not None:
            obj = Defuncion.objects.filter(pk=pk).first()
            if obj:
                self._guardar_causas_detalle(obj, causas)
                return ok(DefuncionSerializer(obj).data, "Defunción actualizada")
        return resp

    def put(self, request, pk=None):
        causas = request.data.get("causas_detalle") if isinstance(request.data, dict) else None
        resp = super().put(request, pk)
        if resp.status_code == 200 and causas is not None:
            obj = Defuncion.objects.filter(pk=pk).first()
            if obj:
                self._guardar_causas_detalle(obj, causas)
                return ok(DefuncionSerializer(obj).data, "Defunción actualizada")
        return resp


class FichaVigilanciaView(_RegistroAPI):
    modelo = FichaVigilancia
    serializer = FichaVigilanciaSerializer
    etiqueta = "ficha de vigilancia"
    buscar = ["codigo_notificacion", "nombre_evento", "paciente_nombres", "paciente_apellidos"]


class DashboardView(APIView):
    @staticmethod
    def _cobertura(request, series, degradados=None):
        """Dice hasta donde llegan los datos y si falta algun mes.

        El tablero se lee como si la informacion fuera completa. Durante la
        recuperacion de la ventana de septiembre NO lo es: hay meses sin una sola
        fila en medio de la serie. Un grafico asi no avisa de nada, asi que se
        calcula el hueco y se devuelve para que el frontend lo muestre.

        Un mes "vacio" no siempre es un error: antes de que arrancara la captura no
        habia nada, y el mes en curso va atrasado por definicion. Por eso solo se
        marcan los meses YA TERMINADOS que quedan entre el primero y el ultimo mes
        con datos, que es donde un hueco significa de verdad que faltaron registros.
        """
        hoy = date.today()
        etiquetas = {"nacimientos": "Nacimientos", "defunciones": "Defunciones", "fichas": "Vigilancia"}
        por_modulo = {}
        # Un solo conjunto de meses para los tres modulos: un hueco en los tres a la
        # vez es un corte de captura, no que falte un tipo de registro.
        meses_con_datos = set()

        for clave, qs in series:
            ultima = qs.aggregate(m=Max("fecha_evento"))["m"]
            por_modulo[clave] = {
                "etiqueta": etiquetas[clave],
                "ultima_fecha": ultima.isoformat() if ultima else None,
                "atraso_dias": (hoy - ultima).days if ultima else None,
                "total": qs.count(),
            }
            for anio_m, mes_m in (
                qs.annotate(a=ExtractYear("fecha_evento"), m=ExtractMonth("fecha_evento"))
                  .values_list("a", "m").distinct()
            ):
                if anio_m and mes_m:
                    meses_con_datos.add((anio_m, mes_m))

        huecos = []
        if len(meses_con_datos) > 1:
            primero, ultimo = min(meses_con_datos), max(meses_con_datos)
            anio, m = primero
            while (anio, m) <= ultimo:
                # El mes en curso no se marca: a mitad de mes siempre esta a medias.
                if (anio, m) < (hoy.year, hoy.month) and (anio, m) not in meses_con_datos:
                    etiqueta_mes = MESES_ES[m - 1] if 1 <= m <= 12 else str(m)
                    huecos.append(f"{etiqueta_mes} de {anio}")
                m += 1
                if m > 12:
                    m = 1
                    anio += 1

        atrasos = {v["atraso_dias"] for v in por_modulo.values() if v["atraso_dias"] is not None}
        peor = max(atrasos) if atrasos else 0
        degradados = degradados or {"por_modulo": {}}
        return {
            "por_modulo": por_modulo,
            "meses_sin_datos": huecos,
            "meses_degradados": degradados,
            "atraso_dias": peor,
            "completo": not huecos and peor <= 45 and not degradados["por_modulo"],
        }

    @staticmethod
    def _en_rango(anio, mes, rango):
        """¿El mes cae dentro del rango (desde, hasta) que se está mirando?"""
        if not rango:
            return True
        desde, hasta = rango
        inicio = date(anio, mes, 1)
        fin = (date(anio + 1, 1, 1) if mes == 12 else date(anio, mes + 1, 1)) - timedelta(days=1)
        return not (fin < desde or inicio > hasta)

    @staticmethod
    def _meses_degradados(series, cfg, rango=None):
        """Marca los meses terminados que caen muy por debajo de lo normal.

        Compara cada mes contra la mediana de los ultimos ``min_meses_historia``
        meses *normales* (los que no cayeron bajo el umbral). Asi una caida
        sostenida no arrastra la referencia hacia abajo y deja de detectarse: la
        base queda anclada al ultimo nivel sano conocido. Un mes se marca como
        degradado si su total queda por debajo de ``factor`` veces esa mediana.

        La referencia se calcula con **toda** la historia en alcance, pero solo se
        reportan los meses que caen dentro de ``rango`` (el año que se esta
        mirando); igual que ``meses_sin_datos``. Es conservador: exige al menos
        ``min_meses_historia`` meses normales antes de marcar nada, ignora el mes
        en curso (siempre va a medias) y se puede desactivar desde
        ``ConfiguracionGeneral``.
        """
        activo = bool(cfg.detectar_meses_degradados)
        factor = float(cfg.factor_mes_degradado or 0.40)
        min_meses = int(cfg.min_meses_historia or 12)
        salida = {
            "activo": activo,
            "factor": factor,
            "min_meses": min_meses,
            "por_modulo": {},
        }
        if not activo:
            return salida

        hoy = date.today()
        for clave, etiqueta, qs in series:
            filas = (
                qs.annotate(a=ExtractYear("fecha_evento"), m=ExtractMonth("fecha_evento"))
                  .values("a", "m").annotate(c=Count("id"))
            )
            conteos = {(f["a"], f["m"]): f["c"] for f in filas if f["a"] and f["m"]}
            if not conteos:
                continue

            normales = []
            meses = []
            anio, mes = min(conteos)
            ultimo = max(conteos)
            while (anio, mes) <= ultimo:
                # El mes en curso no se marca: a mitad de mes siempre esta a medias.
                if (anio, mes) != (hoy.year, hoy.month):
                    total = conteos.get((anio, mes), 0)
                    if len(normales) >= min_meses and total < factor * median(normales[-min_meses:]):
                        if DashboardView._en_rango(anio, mes, rango):
                            etiqueta_mes = MESES_ES[mes - 1] if 1 <= mes <= 12 else str(mes)
                            meses.append(f"{etiqueta_mes} de {anio}")
                    else:
                        normales.append(total)
                mes += 1
                if mes > 12:
                    mes = 1
                    anio += 1

            if meses:
                salida["por_modulo"][clave] = {
                    "etiqueta": etiqueta,
                    "meses": meses,
                    "desde": meses[0],
                    "hasta": meses[-1],
                    "total": len(meses),
                }
        return salida

    def get(self, request):
        anio_raw = (request.query_params.get("anio") or "").strip()
        hoy = date.today()
        todos = anio_raw.lower() == "todos"
        anio_activo = hoy.year
        filtro = None
        if anio_raw and not todos:
            try:
                anio_activo = int(anio_raw)
            except ValueError:
                anio_activo = hoy.year
            filtro = _filtro_anio(anio_activo)
        elif not todos:
            filtro = _filtro_anio(hoy.year)

        def _qs(modelo):
            qs = _por_alcance(modelo.objects.all(), request)
            if filtro:
                qs = qs.filter(**filtro)
            return qs

        qs_nac = _qs(Nacimiento)
        qs_def = _qs(Defuncion)
        qs_fic = _qs(FichaVigilancia)

        totales = {
            "nacimientos": qs_nac.count(),
            "defunciones": qs_def.count(),
            "fichas": qs_fic.count(),
        }
        totales["total"] = sum(totales.values())

        por_estado = Counter()
        por_version = Counter()
        for qs in (qs_nac, qs_def, qs_fic):
            por_estado.update(_por_estado_evento(qs))
            por_version.update(_grupo_contar(qs, "version_cie"))
        por_estado = dict(sorted(por_estado.items(), key=lambda kv: -kv[1]))

        series = (
            ("nacimientos", qs_nac),
            ("defunciones", qs_def),
            ("fichas", qs_fic),
        )

        por_semana = {k: v for k, v in _fusionar((m, _por_semana(qs)) for m, qs in series).items()}
        por_centro = _fusionar(
            (m, _grupo_contar(qs, "organizacion__nombre", sin_filtro="Sin centro"))
            for m, qs in series
        )
        por_asic = _fusionar(
            (m, _grupo_contar(qs, "organizacion__asic__nombre", sin_filtro="Sin ASIC"))
            for m, qs in series
        )
        por_centro = _ordenar_por_clave(por_centro)
        por_asic = _ordenar_por_clave(por_asic)

        cons = _consolidados_por_alcance(request)
        if filtro:
            cons = cons.filter(anio=anio_activo)
        consolidados = _totales_consolidados(cons)

        anios = set()
        for qs_ref in (Nacimiento.objects.all(), Defuncion.objects.all(), FichaVigilancia.objects.all()):
            anios.update(
                a for a in qs_ref.annotate(y=ExtractYear("fecha_evento")).values_list("y", flat=True).distinct() if a
            )

        cfg = ConfiguracionGeneral.obtener()
        degradados = self._meses_degradados(
            (
                ("nacimientos", "Nacimientos", _por_alcance(Nacimiento.objects.all(), request)),
                ("defunciones", "Defunciones", _por_alcance(Defuncion.objects.all(), request)),
                ("fichas", "Vigilancia", _por_alcance(FichaVigilancia.objects.all(), request)),
            ),
            cfg,
            None if todos else _rango_epidemiologico(anio_activo),
        )
        cobertura = self._cobertura(
            request,
            (("nacimientos", qs_nac), ("defunciones", qs_def), ("fichas", qs_fic)),
            degradados,
        )

        return ok(
            {
                "anio": anio_activo,
                "todos_anios": todos,
                "anios_disponibles": sorted(anios, reverse=True),
                "cobertura": cobertura,
                "totales": totales,
                "por_estado": por_estado,
                "por_version": por_version,
                "mensual": {
                    "nacimientos": _mensual(qs_nac),
                    "defunciones": _mensual(qs_def),
                    "fichas": _mensual(qs_fic),
                },
                "emitidos": {
                    "certificado_vivo": qs_def.count(),
                    "nacimientos_defunciones": 0,
                },
                "mortalidad_materno_infantil": _mortalidad_materno_infantil(request, qs_def, filtro),
                "nacimientos_salud": {
                    "nacidos_vivos": qs_nac.filter(nacido_vivo=True).count(),
                    "por_sexo": _grupo_contar(qs_nac, "sexo"),
                    "por_tipo_parto": _grupo_contar(qs_nac, "tipo_parto"),
                },
                "vigilancia_salud": {
                    "por_clasificacion": _grupo_contar(qs_fic, "clasificacion"),
                },
                "consolidados_semanales": consolidados,
                "por_semana": dict(sorted(por_semana.items())),
                "por_centro": por_centro,
                "por_asic": por_asic,
            }
        )


class ReportesView(APIView):
    def get(self, request):
        modulo = request.query_params.get("modulo", "").strip()
        desde = request.query_params.get("desde", "").strip()
        hasta = request.query_params.get("hasta", "").strip()
        estado = request.query_params.get("estado", "").strip()

        consolidados = {}
        if not modulo or modulo == "consolidados":
            qs = _consolidados_por_alcance(request)
            if estado:
                qs = qs.filter(organizacion__estado=estado)
            consolidados = _totales_consolidados(qs)

        totales = {}
        por_estado = {}
        por_capitulo = {}
        for m, modelo in MODELOS.items():
            if modulo and m != modulo:
                continue
            qs = _filtros_fecha_estado(_por_alcance(modelo.objects.all(), request), desde, hasta, estado)
            totales[m] = qs.count()
            por_estado[m] = _por_estado_evento(qs)
            por_capitulo[m] = _capitulo_por_mapeo(qs)
        return ok(
            {
                "totales": totales,
                "por_estado": por_estado,
                "por_capitulo_cie11": por_capitulo,
                "consolidados_semanales": consolidados,
            }
        )


class ResidentesOtrosEstadosView(APIView):
    """Nacidos/fallecidos en el estado predeterminado con residencia en otro
    estado, agrupados por estado de residencia (mayor a menor)."""

    def get(self, request):
        desde = request.query_params.get("desde", "").strip()
        hasta = request.query_params.get("hasta", "").strip()
        alc = alcance_registros(request.user)
        estado_evento = (alc.get("estado") if isinstance(alc, dict) else "") or "Lara"
        data = {"estado_evento": estado_evento}
        for modulo, modelo in (("nacimientos", Nacimiento), ("defunciones", Defuncion)):
            qs = _filtros_fecha_estado(_por_alcance(modelo.objects.all(), request), desde, hasta, "")
            data[modulo] = _residentes_otros_estados(qs, estado_evento)
        return ok(data)


class ReporteComparativoView(APIView):
    SERIES = [
        ("nacimientos", "Nacimientos"),
        ("muertes", "Muertes"),
        ("muertes_maternas", "Muertes maternas (MM)"),
        ("muertes_neonatales", "Muertes neonatales (MN)"),
        ("mmi", "Vigilancia materno-infantil (MMI)"),
    ]
    LOTES_MMI = ["LEGACY-MMI", "LEGACY-VIOLENTA"]

    def get(self, request):
        anio1 = _int_param(request.query_params.get("anio1"), date.today().year)
        anio2 = _int_param(request.query_params.get("anio2"), date.today().year - 1)

        def _serie(anio):
            def contar(modelo, **extra):
                # Filtra por año epidemiológico, no civil: así la
                # semana 53 de 2025 (28-12-2025 a 03-01-2026) se queda en 2025 con el 1-3 de
                # enero adentro, y la semana 1 de 2026 arranca el 04-01.
                qs = _por_alcance(modelo.objects.filter(**_filtro_anio(anio), **extra), request)
                return _por_semana(qs)

            def mm_por_semana():
                """MM del registro de investigación, o del certificado si no se pudo leer.

                `None` es "la fuente legacy no está disponible"; un dict vacío es "ese
                año no hay muertes maternas registradas" y sí es una respuesta válida,
                así que no se puede usar `or` para confundir los dos casos.
                """
                desde, hasta = _rango_epidemiologico(anio)
                registro = muerte_materna_por_semana(
                    desde, hasta, organizaciones=_organizaciones_del_alcance(request))
                return registro if registro is not None else \
                    contar(Defuncion, embarazo_o_puerperio=True)

            return {
                "nacimientos": contar(Nacimiento),
                "muertes": contar(Defuncion),
                "muertes_maternas": mm_por_semana(),
                "muertes_neonatales": _neonatales_por_semana(
                    _por_alcance(Defuncion.objects.filter(**_filtro_anio(anio)), request)
                ),
                "mmi": contar(FichaVigilancia, lote_id__in=self.LOTES_MMI),
            }

        serie1 = _serie(anio1)
        serie2 = _serie(anio2)
        semanas = sorted({int(k) for s in (serie1, serie2) for v in s.values() for k in v})
        semanas = list(range(1, 54)) if semanas else []

        totales = {
            mod: {
                anio1: sum(serie1[mod].values()),
                anio2: sum(serie2[mod].values()),
            }
            for mod, _ in self.SERIES
        }

        return ok(
            {
                "anio1": anio1,
                "anio2": anio2,
                "series": [
                    {
                        "clave": mod,
                        "rotulo": rotulo,
                        "anio1": {sem: serie1[mod].get(sem, 0) for sem in semanas},
                        "anio2": {sem: serie2[mod].get(sem, 0) for sem in semanas},
                    }
                    for mod, rotulo in self.SERIES
                ],
                "semanas": semanas,
                "totales": totales,
            }
        )


def _grupo_edad_anexo(fecha_evento, fecha_nacimiento, edad=None, unidad=""):
    """Grupo del anexo para una defunción (neonatal, infantil, 1_4).

    La edad sale de la **declarada en el certificado** (`edad`/`edad_unidad`, que es la
    que trae horas para los recién nacidos) y, si no la hay, de
    `fecha_evento - fecha_nacimiento`. Los cortes son los del anexo: neonatal 0-30 días
    (inclusive), infantil 31-364 días (menor de un año) y 1 a 4 años. Fuera de eso
    devuelve `None` y la muerte no entra al registro.
    """
    dias = dias_de_vida(edad, unidad, fecha_evento, fecha_nacimiento)
    if dias is None:
        return None
    if dias <= 30:
        return "neonatal"
    if dias < 365:
        return "infantil"
    if dias < 5 * 365:
        return "1_4"
    return None


def _edad_unidad_anexo(fecha_evento, fecha_nacimiento, edad=None, unidad=""):
    """`(edad, unidad)` para la columna Edad del anexo: H=horas, D=días, M=meses, A=años.

    Si el certificado declara la edad, se muestra tal cual (un neonato sale «0 H» o
    «1 H», no «1 A»). Si no, se deriva de las fechas, que es el respaldo.
    """
    if edad is not None and edad >= 0:
        codigo = {"HORAS": "H", "DIAS": "D", "MESES": "M", "ANIOS": "A"}.get(unidad)
        if codigo:
            return edad, codigo
    dias = dias_de_vida(None, "", fecha_evento, fecha_nacimiento)
    if dias is None:
        return None, ""
    if dias <= 30:
        return dias, "D"
    if dias < 365:
        return max(dias // 30, 1), "M"
    return dias // 365, "A"


class ReporteSemanalMMIView(APIView):
    """Registro Semanal de Mortalidad Materna e Infantil (anexo del telegrama).

    Es un **reporte generado**, no un formulario: se arma solo con los certificados de
    nacimiento/defunción y con el registro de investigación de muerte materna. Las
    **muertes fetales** (``Defuncion.es_muerte_fetal``, mapeado de ``CERTIFICADO.MFETAL``)
    se cuentan como nacidos muertos y se listan en ``detalle_fetal``; no entran a las
    columnas neonatales porque no son nacidos vivos. ⚠ El SISV
    no captura el número de partos ni de abortos del servicio de obstetricia (el
    certificado de nacimiento es por recién nacido, no por parto): esas casillas del anexo
    quedan vacías en vez de inventarse.
    """

    NOTA_PARTOS_ABORTOS = (
        "El SISV no registra el número de partos ni de abortos del servicio de obstetricia "
        "(el certificado de nacimiento es por recién nacido, no por parto): esas casillas "
        "del anexo van vacías."
    )

    COLUMNAS = [
        "seccion", "establecimiento", "anio", "semana", "grupo",
        "cedula", "nombres", "apellidos", "edad", "unidad_edad", "sexo",
        "fecha", "residencia", "ocurrencia",
        "nacidos_vivos", "nacidos_muertos", "muertes_maternas",
        "muertes_neonatales", "muertes_infantiles", "muertes_1_4",
    ]

    def get(self, request):
        try:
            anio = int(request.query_params.get("anio") or date.today().year)
            semana = int(request.query_params.get("semana") or "")
        except (TypeError, ValueError):
            return error("Indique año y semana epidemiológica válidos.", status=400)
        if semana < 1:
            return error("Falta la semana epidemiológica.", status=400)

        desde, hasta = rango_semana(anio, semana)
        datos = self._construir(request, anio, semana, desde, hasta)
        if request.query_params.get("formato") == "csv":
            return self._csv(datos)
        return ok(datos)

    def _construir(self, request, anio, semana, desde, hasta):
        organizaciones = _organizaciones_del_alcance(request)
        nombres_org = dict(Organizacion.objects.values_list("id", "nombre"))
        filas = {}

        def fila(org_id):
            clave = org_id or 0
            return filas.setdefault(clave, {
                "organizacion_id": org_id or None,
                "organizacion_nombre": nombres_org.get(org_id, "Sin establecimiento identificado"),
                "nacimientos": 0, "nacidos_vivos": 0, "nacidos_muertos": 0,
                "muertes_maternas": 0, "mm_fuente": "REGISTRO_INVESTIGACION",
                "mm_certificadas": 0,
                "muertes_neonatales": 0, "muertes_infantiles": 0, "muertes_1_4": 0,
                "detalle_materna": [], "detalle_infantil": [], "detalle_fetal": [],
            })

        nac = _por_alcance(
            Nacimiento.objects.filter(fecha_evento__gte=desde, fecha_evento__lte=hasta), request)
        for org_id, total, vivos in (
            nac.values("organizacion_id")
            .annotate(total=Count("id"), vivos=Count("id", filter=Q(nacido_vivo=True)))
            .values_list("organizacion_id", "total", "vivos")
        ):
            f = fila(org_id)
            f["nacimientos"] += total
            f["nacidos_vivos"] += vivos
            f["nacidos_muertos"] += total - vivos

        defs = _por_alcance(
            Defuncion.objects.filter(fecha_evento__gte=desde, fecha_evento__lte=hasta), request)
        for d in defs.values(
            "organizacion_id", "fecha_evento", "fecha_nacimiento", "edad", "edad_unidad",
            "fallecido_nombres", "fallecido_apellidos", "sexo", "es_muerte_fetal",
            "estado", "municipio", "parroquia",
        ):
            if d["es_muerte_fetal"]:
                # Muerte fetal (mortinato, CERTIFICADO.MFETAL=1): no genera nacimiento,
                # así que «nacidos muertos» no la ve, y sin edad ni fecha de nacimiento
                # tampoco entra al detalle infantil (§54). Se cuenta como nacido muerto
                # y se lista aparte, sin clasificarla como neonatal.
                f = fila(d["organizacion_id"])
                f["nacidos_muertos"] += 1
                f["detalle_fetal"].append({
                    "nombres": (d["fallecido_nombres"] or "").strip(),
                    "apellidos": (d["fallecido_apellidos"] or "").strip(),
                    "sexo": d["sexo"],
                    "fecha": d["fecha_evento"].isoformat() if d["fecha_evento"] else "",
                    "residencia": ", ".join(
                        x for x in [d["parroquia"], d["municipio"], d["estado"]] if x),
                    "ocurrencia": f["organizacion_nombre"],
                })
                continue
            grupo = _grupo_edad_anexo(
                d["fecha_evento"], d["fecha_nacimiento"], d["edad"], d["edad_unidad"])
            if grupo is None:
                continue
            f = fila(d["organizacion_id"])
            if grupo == "neonatal":
                f["muertes_neonatales"] += 1
            if grupo in ("neonatal", "infantil"):
                f["muertes_infantiles"] += 1
            else:
                f["muertes_1_4"] += 1
            edad, unidad = _edad_unidad_anexo(
                d["fecha_evento"], d["fecha_nacimiento"], d["edad"], d["edad_unidad"])
            f["detalle_infantil"].append({
                "grupo": grupo,
                "nombres": (d["fallecido_nombres"] or "").strip(),
                "apellidos": (d["fallecido_apellidos"] or "").strip(),
                "fecha": d["fecha_evento"].isoformat() if d["fecha_evento"] else "",
                "sexo": d["sexo"],
                "edad": edad,
                "unidad_edad": unidad,
                "residencia": ", ".join(
                    x for x in [d["parroquia"], d["municipio"], d["estado"]] if x),
                "ocurrencia": f["organizacion_nombre"],
            })

        # MM del certificado, siempre: sirve para conciliar aunque el indicador salga del
        # registro de investigación.
        for org_id, n in (
            defs.filter(embarazo_o_puerperio=True)
            .values("organizacion_id").annotate(n=Count("id"))
            .values_list("organizacion_id", "n")
        ):
            fila(org_id)["mm_certificadas"] = n

        registro = muerte_materna_por_organizacion(desde, hasta, organizaciones)
        if registro is None:
            for f in filas.values():
                f["mm_fuente"] = "CERTIFICADO"
                f["muertes_maternas"] = f["mm_certificadas"]
        else:
            for org_id, por_semana in registro.items():
                cantidad = por_semana.get(semana, 0)
                if cantidad:
                    fila(org_id)["muertes_maternas"] = cantidad
            for caso in muerte_materna_detalle(desde, hasta, organizaciones) or []:
                f = fila(caso["organizacion_id"])
                f["detalle_materna"].append({
                    "nacionalidad": caso["nacionalidad"],
                    "cedula": caso["cedula"],
                    "nombres": caso["nombres"],
                    "apellidos": caso["apellidos"],
                    "edad": caso["edad"],
                    "unidad_edad": caso["unidad_edad"] or "A",
                    "fecha": caso["fecha"],
                    "residencia": caso["residencia"],
                    "residencia_ubicacion": caso["residencia_ubicacion"],
                    "residencia_pais": caso["residencia_pais"] or 0,
                    "ocurrencia": f["organizacion_nombre"],
                })

        alc = alcance_registros(request.user)
        if isinstance(alc, dict) and alc["tipo"] == "CENTRO":
            fila(alc["organizacion_id"])

        centros = sorted(
            filas.values(),
            key=lambda f: (f["organizacion_id"] is None, f["organizacion_nombre"]),
        )
        campos = ["nacimientos", "nacidos_vivos", "nacidos_muertos", "muertes_maternas",
                  "muertes_neonatales", "muertes_infantiles", "muertes_1_4"]
        totales = {campo: sum(c[campo] for c in centros) for campo in campos}
        totales["mm_certificadas"] = sum(c["mm_certificadas"] for c in centros)

        return {
            "anio": anio,
            "semana": semana,
            "desde": desde.isoformat(),
            "hasta": hasta.isoformat(),
            "nota_partos_abortos": self.NOTA_PARTOS_ABORTOS,
            "centros": centros,
            "totales": totales,
        }

    def _csv(self, datos):
        def generar():
            buffer = io.StringIO()
            escritor = csv.DictWriter(buffer, fieldnames=self.COLUMNAS)
            escritor.writeheader()
            yield "\ufeff" + buffer.getvalue()
            buffer.seek(0)
            buffer.truncate(0)
            resumen = {
                "seccion": "RESUMEN",
                "anio": datos["anio"], "semana": datos["semana"],
            }
            for c in datos["centros"]:
                escritor.writerow({
                    **resumen,
                    "establecimiento": c["organizacion_nombre"],
                    "nacidos_vivos": c["nacidos_vivos"],
                    "nacidos_muertos": c["nacidos_muertos"],
                    "muertes_maternas": c["muertes_maternas"],
                    "muertes_neonatales": c["muertes_neonatales"],
                    "muertes_infantiles": c["muertes_infantiles"],
                    "muertes_1_4": c["muertes_1_4"],
                })
            for c in datos["centros"]:
                for d in c["detalle_materna"]:
                    escritor.writerow({
                        **resumen, "seccion": "MATERNA",
                        "establecimiento": c["organizacion_nombre"],
                        "cedula": d["cedula"], "nombres": d["nombres"],
                        "apellidos": d["apellidos"], "edad": d["edad"],
                        "unidad_edad": d["unidad_edad"], "fecha": d["fecha"],
                        "residencia": d["residencia"], "ocurrencia": d["ocurrencia"],
                    })
            for c in datos["centros"]:
                for d in c["detalle_infantil"]:
                    escritor.writerow({
                        **resumen, "seccion": "INFANTIL",
                        "establecimiento": c["organizacion_nombre"],
                        "grupo": d["grupo"], "nombres": d["nombres"],
                        "apellidos": d["apellidos"], "edad": d["edad"],
                        "unidad_edad": d["unidad_edad"], "sexo": d["sexo"],
                        "fecha": d["fecha"], "residencia": d["residencia"],
                        "ocurrencia": d["ocurrencia"],
                    })
            for c in datos["centros"]:
                for d in c["detalle_fetal"]:
                    escritor.writerow({
                        **resumen, "seccion": "FETAL",
                        "establecimiento": c["organizacion_nombre"],
                        "nombres": d["nombres"], "apellidos": d["apellidos"],
                        "sexo": d["sexo"], "fecha": d["fecha"],
                        "residencia": d["residencia"], "ocurrencia": d["ocurrencia"],
                    })
            if buffer.tell():
                yield buffer.getvalue()

        nombre = f"anexo_mmi_{datos['anio']}_{datos['semana']}.csv"
        respuesta = StreamingHttpResponse(generar(), content_type="text/csv; charset=utf-8")
        respuesta["Content-Disposition"] = f'attachment; filename="{nombre}"'
        return respuesta


def _domingo_de(fecha):
    """Domingo (inicio) de la semana epidemiológica a la que pertenece `fecha`.

    La semana venezolana va de domingo a sábado, así que el domingo es su inicio y
    es el que sirve para decidir a qué mes pertenece (regla acordada: al mes donde
    **empieza** la semana, para que un caso de la frontera no se cuente dos veces).
    """
    return fecha - timedelta(days=(fecha.weekday() + 1) % 7)


def _semana_de(fecha):
    """`(año epidemiológico, semana, domingo, sábado)` de una fecha."""
    anio_epi, semana = semana_epidemiologica(fecha)
    inicio, fin = rango_semana(anio_epi, semana)
    return int(anio_epi), int(semana), inicio, fin


class ReportesMMMNView(APIView):
    """Muertes maternas (MM), violentas e infantiles (MI, <1 año) por mes y semana.

    Alimenta el módulo «Registros → MM / MI». Devuelve los doce meses del año
    epidemiológico, con ceros, para que la tabla no cambie de forma según los datos,
    y dentro de cada mes las semanas epidemiológicas que **empiezan** en él.

    **MM sale del registro de investigación** (`RENGLON_CASOSMM` → `CASOS_MMI`, ver
    `services.muerte_materna_detalle`), no de `Defuncion.embarazo_o_puerperio`: ese
    campo del certificado solo se diligencia en una parte de los casos (18 en el
    registro contra 7 certificados marcados en 2026). Si la fuente legacy no está
    disponible, o el alcance es acotado y no resuelve ningún establecimiento, se cae
    al certificado y se declara en `mm_fuente` — igual que el tablero, porque un 0 ahí
    afirmaría que el centro no tuvo muertes maternas.

    **Violentas** son las del registro MMI de muertes violentas del legacy
    (`M_VIOLENTA` → fichas `LEGACY-VIOLENTA`). Se cuentan aparte y también sumadas
    (`mm_mv`), porque la oficina reporta el indicador como «MM + violenta». El legacy
    dejó de alimentar esa tabla el 26/01/2022: de 2022 en adelante sale 0 y eso **no**
    significa que no haya habido muertes violentas, solo que no se están registrando
    en el sistema viejo. Además 8.683 de las 12.409 fichas no traen establecimiento,
    así que un usuario con alcance de centro solo ve las atribuidas.

    **MI son los menores de 1 año** (0 a 364 días de vida), contados por el mes de la
    defunción, y se desglosan en **neonatal** (0-30 días inclusive: a los 31 ya no es
    neonatal, regla del anexo §42) y **post-neonatal** (31-364 días). El total de MI es
    la suma de los dos. La edad sale de la declarada en el certificado
    (`edad`/`edad_unidad`, con horas para los recién nacidos) y solo si falta se deriva
    de `fecha_evento - fecha_nacimiento`: hay certificados con `FECHA_N` mal (el
    4957244, de 20 minutos de vida, la trae un año antes) que si no se perderían.

    **Semanas:** cada mes lista las semanas que **tocan** el mes y cada fila cuenta
    solo los días de ese mes. La semana va de domingo a sábado y puede cruzar el
    cambio de mes: la del 28/06 al 04/07 aparece en junio (28, 29 y 30) y en julio
    (1 a 4), con su parte en cada uno. Así la suma de las semanas de un mes es
    **exactamente** su total mensual —la oficina coteja las dos columnas— y cada fila
    devuelve en `detalle_desde`/`detalle_hasta` el rango recortado al mes, que es el
    que se le pasa al detalle para que el listado cuadre uno a uno.
    """

    def get(self, request):
        anio = _int_param(request.query_params.get("anio"), date.today().year)
        desde, hasta = _rango_epidemiologico(anio)

        qs_def = _por_alcance(Defuncion.objects.all(), request).filter(
            fecha_evento__gte=desde, fecha_evento__lte=hasta
        )

        # --- MI (<1 año), por mes calendario y por semana de su domingo ---
        # La clave de los contadores semanales es (mes, domingo): la fila de una semana
        # dentro de un mes cuenta solo los días de ese mes, para que la suma de las
        # semanas cuadre con el total mensual (ver el docstring de la clase).
        mi, mi_neo, mi_post = Counter(), Counter(), Counter()
        mi_sem, mi_neo_sem, mi_post_sem = Counter(), Counter(), Counter()
        for fecha_evento, fecha_nacimiento, edad, unidad in qs_def.values_list(
            "fecha_evento", "fecha_nacimiento", "edad", "edad_unidad"
        ):
            if not fecha_evento:
                continue
            dias = dias_de_vida(edad, unidad, fecha_evento, fecha_nacimiento)
            if dias is None or dias > 364:
                continue
            mes = fecha_evento.month
            clave = (mes, _domingo_de(fecha_evento))
            mi[mes] += 1
            mi_sem[clave] += 1
            if dias <= 30:
                mi_neo[mes] += 1
                mi_neo_sem[clave] += 1
            else:
                mi_post[mes] += 1
                mi_post_sem[clave] += 1

        # --- MM: registro de investigación, con el certificado como respaldo ---
        certificadas = [
            f
            for (f,) in qs_def.filter(embarazo_o_puerperio=True).values_list("fecha_evento")
            if f
        ]
        detalle = muerte_materna_detalle(desde, hasta, _organizaciones_del_alcance(request))
        if detalle is None or (not detalle and _alcance_acotado(request.user)):
            fechas_mm, fuente = certificadas, "CERTIFICADO"
        else:
            fechas_mm, fuente = [], "REGISTRO_INVESTIGACION"
            for caso in detalle:
                try:
                    fechas_mm.append(date.fromisoformat(str(caso.get("fecha") or "")[:10]))
                except ValueError:
                    continue

        mm, mm_sem = Counter(), Counter()
        for fecha in fechas_mm:
            mm[fecha.month] += 1
            mm_sem[(fecha.month, _domingo_de(fecha))] += 1

        # --- Violentas del registro MMI del legacy ---
        violentas, violentas_sem = Counter(), Counter()
        for (fecha_evento,) in (
            _por_alcance(FichaVigilancia.objects.all(), request)
            .filter(
                lote_id="LEGACY-VIOLENTA",
                fecha_evento__gte=desde,
                fecha_evento__lte=hasta,
            )
            .values_list("fecha_evento")
        ):
            if fecha_evento:
                violentas[fecha_evento.month] += 1
                violentas_sem[(fecha_evento.month, _domingo_de(fecha_evento))] += 1

        # Semanas del año: se generan del calendario (no solo las que tienen casos) y
        # se reparten al mes recortadas a sus días. Se cortan en la última que ya
        # empezó, para no mostrar como «0 casos» una semana que todavía no ha ocurrido.
        tope = min(hasta, date.today())

        def semanas_de(mes):
            filas = []
            primero = date(anio, mes, 1)
            ultimo = date(anio, mes, monthrange(anio, mes)[1])
            # El domingo de la semana que contiene el día 1: puede caer en el mes
            # anterior, y esa fila lleva solo los días del día 1 en adelante.
            domingo = _domingo_de(primero)
            while domingo <= ultimo:
                anio_epi, semana, inicio, fin = _semana_de(domingo)
                desde_mes = max(inicio, primero, desde)
                hasta_mes = min(fin, ultimo, hasta)
                clave = (mes, domingo)
                if desde_mes <= hasta_mes and desde_mes <= tope:
                    filas.append(
                        {
                            "anio": anio_epi,
                            "semana": semana,
                            "desde": inicio.isoformat(),
                            "hasta": fin.isoformat(),
                            "detalle_desde": desde_mes.isoformat(),
                            "detalle_hasta": hasta_mes.isoformat(),
                            "parcial": desde_mes != inicio or hasta_mes != fin,
                            "mm": mm_sem.get(clave, 0),
                            "mv": violentas_sem.get(clave, 0),
                            "mm_mv": mm_sem.get(clave, 0) + violentas_sem.get(clave, 0),
                            "mi": mi_sem.get(clave, 0),
                            "mi_neonatal": mi_neo_sem.get(clave, 0),
                            "mi_postneonatal": mi_post_sem.get(clave, 0),
                        }
                    )
                domingo += timedelta(days=7)
            return filas

        return ok(
            {
                "anio": anio,
                "desde": desde.isoformat(),
                "hasta": hasta.isoformat(),
                "mm_fuente": fuente,
                "total": {
                    "mm": sum(mm.values()),
                    "mv": sum(violentas.values()),
                    "mm_mv": sum(mm.values()) + sum(violentas.values()),
                    "mi": sum(mi.values()),
                    "mi_neonatal": sum(mi_neo.values()),
                    "mi_postneonatal": sum(mi_post.values()),
                    "mm_certificadas": len(certificadas),
                },
                "meses": [
                    {
                        "mes": m,
                        "nombre": MESES_ES[m - 1],
                        "mm": mm.get(m, 0),
                        "mv": violentas.get(m, 0),
                        "mm_mv": mm.get(m, 0) + violentas.get(m, 0),
                        "mi": mi.get(m, 0),
                        "mi_neonatal": mi_neo.get(m, 0),
                        "mi_postneonatal": mi_post.get(m, 0),
                        "mm_certificadas": sum(1 for f in certificadas if f.month == m),
                        "semanas": semanas_de(m),
                    }
                    for m in range(1, 13)
                ],
            }
        )


TIPOS_DETALLE = {
    "MI_NEONATAL": "MI neonatal (0–30 d)",
    "MI_POSTNEONATAL": "MI post-neonatal (31–364 d)",
    "MM": "Muerte materna",
    "VIOLENTA": "Muerte violenta",
}

_ORDEN_TIPO_DETALLE = {"MI_NEONATAL": 0, "MI_POSTNEONATAL": 1, "MM": 2, "VIOLENTA": 3}

# Códigos de unidad de edad del legacy → texto que muestra la pantalla.
_UNIDAD_EDAD_TEXTO = {"A": "ANIOS", "M": "MESES", "D": "DIAS", "H": "HORAS"}


class ReportesMMMNDetalleView(APIView):
    """Qué certificados (y casos) componen una semana del reporte MM / MI.

    ``GET /api/registros/reportes/mm-mi-detalle/?desde=AAAA-MM-DD&hasta=AAAA-MM-DD``
    ``[&tipo=MI|MM|MV]``

    Es el complemento del detalle semanal de ``ReportesMMMNView``: la persona de la
    oficina ve el número de casos de una semana y con esto **coteja contra los soportes
    físicos**, porque cada fila trae el **número impreso del certificado**, los nombres y
    apellidos, la fecha y el centro, más el `id` para abrir el certificado completo.

    Las reglas son **las mismas** que las del contador (``dias_de_vida`` para MI,
    ``muerte_materna_detalle``/`embarazo_o_puerperio` para MM, ``LEGACY-VIOLENTA`` para
    las violentas, y el alcance del usuario), y la semana que llega por parámetro es
    exactamente la que devolvió el reporte (domingo–sábado); por eso el listado tiene
    que cuadrar uno a uno con el número de la tabla. Si no cuadra es un defecto, no una
    diferencia de criterio.

    ``tipo`` filtra la lista: ``MI`` (neonatal + post-neonatal), ``MM`` (maternas y
    violentas, como las reporta la oficina) o ``MV`` (solo violentas). Los totales se
    devuelven siempre completos, para poder contrastarlos.

    Los casos del **registro de investigación** (`CASOS_MMI`) no traen número de
    certificado —ese registro no lo guarda— y se marcan con ``sin_certificado: true`` y
    ``consultable: false``: se muestran igual, porque son los que la oficina reporta,
    pero no se puede abrir un certificado que ese registro no identifica.
    """

    @staticmethod
    def _fila_certificado(registro, tipo, dias=None):
        """Fila de un certificado de defunción (MI, o MM cuando la fuente es el certificado)."""
        return {
            "tipo": tipo,
            "tipo_label": TIPOS_DETALLE[tipo],
            "modulo": "defunciones",
            "id": registro.id,
            "numero_certificado": registro.numero_certificado or "",
            "numero": registro.registro_numero,
            "nombres": registro.fallecido_nombres,
            "apellidos": registro.fallecido_apellidos,
            "cedula": registro.fallecido_cedula or "",
            "fecha_evento": registro.fecha_evento.isoformat() if registro.fecha_evento else "",
            "dias_vida": dias,
            "edad": registro.edad,
            "edad_unidad": registro.edad_unidad or "",
            "centro": registro.organizacion.nombre if registro.organizacion_id else "",
            "centro_id": registro.organizacion_id,
            "origen": "SISV",
            "consultable": True,
            "sin_certificado": False,
            "nota": "",
        }

    @staticmethod
    def _fila_caso_mm(caso, centro):
        """Fila de un caso del registro de investigación (no identifica certificado)."""
        return {
            "tipo": "MM",
            "tipo_label": TIPOS_DETALLE["MM"],
            "modulo": "casos_mmi",
            "id": caso["legacy_id"],
            "numero_certificado": "",
            "numero": "",
            "nombres": caso["nombres"],
            "apellidos": caso["apellidos"],
            "cedula": caso["cedula"],
            "fecha_evento": caso["fecha"],
            "dias_vida": None,
            "edad": caso["edad"],
            # El servicio ya normaliza a años («A»); el mapa cubre cualquier
            # fuente heredada que aún devuelva el código crudo del legacy.
            "edad_unidad": _UNIDAD_EDAD_TEXTO.get(
                (caso["unidad_edad"] or "").upper(), caso["unidad_edad"] or ""
            ),
            "centro": centro,
            "centro_id": caso["organizacion_id"],
            "origen": "REGISTRO_INVESTIGACION",
            "consultable": False,
            "sin_certificado": True,
            "nota": (
                "Caso del registro de investigación de la oficina (SISMAI). Ese registro "
                "no guarda el número del certificado."
            ),
        }

    @staticmethod
    def _fila_violenta(ficha):
        return {
            "tipo": "VIOLENTA",
            "tipo_label": TIPOS_DETALLE["VIOLENTA"],
            "modulo": "fichas",
            "id": ficha.id,
            "numero_certificado": "",
            "numero": ficha.codigo_notificacion,
            "nombres": ficha.paciente_nombres,
            "apellidos": ficha.paciente_apellidos,
            "cedula": ficha.paciente_cedula or "",
            "fecha_evento": ficha.fecha_evento.isoformat() if ficha.fecha_evento else "",
            "dias_vida": None,
            "edad": ficha.edad,
            "edad_unidad": "",
            "centro": ficha.organizacion.nombre if ficha.organizacion_id else "",
            "centro_id": ficha.organizacion_id,
            "origen": "LEGACY",
            "consultable": True,
            "sin_certificado": True,
            "nota": (
                "Ficha del registro legacy de muertes violentas (M_VIOLENTA); el certificado "
                "de defunción no guarda ese registro."
            ),
        }

    def get(self, request):
        desde = _fecha_param(request.query_params.get("desde"))
        hasta = _fecha_param(request.query_params.get("hasta"))
        if desde is None or hasta is None:
            return error("Indique el rango de la semana: desde y hasta (AAAA-MM-DD).", status=400)
        if desde > hasta:
            return error("La fecha «desde» no puede ser posterior a «hasta».", status=400)
        tipo = (request.query_params.get("tipo") or "").strip().upper()
        if tipo not in ("", "MI", "MM", "MV"):
            return error("Tipo no válido: use MI, MM o MV (o vacío para todos).", status=400)

        qs_def = _por_alcance(
            Defuncion.objects.select_related("organizacion"), request
        ).filter(fecha_evento__gte=desde, fecha_evento__lte=hasta)

        # --- MI (<1 año): misma regla de edad que el contador ---
        filas_mi = []
        for d in qs_def:
            dias = dias_de_vida(d.edad, d.edad_unidad, d.fecha_evento, d.fecha_nacimiento)
            if dias is None or dias > 364:
                continue
            filas_mi.append(
                self._fila_certificado(
                    d, "MI_NEONATAL" if dias <= 30 else "MI_POSTNEONATAL", dias=dias
                )
            )

        # --- MM: registro de investigación, con el certificado como respaldo ---
        certificadas = list(qs_def.filter(embarazo_o_puerperio=True))
        detalle = muerte_materna_detalle(desde, hasta, _organizaciones_del_alcance(request))
        if detalle is None or (not detalle and _alcance_acotado(request.user)):
            fuente = "CERTIFICADO"
            filas_mm = [self._fila_certificado(d, "MM") for d in certificadas]
        else:
            fuente = "REGISTRO_INVESTIGACION"
            ids = {c["organizacion_id"] for c in detalle if c["organizacion_id"]}
            centros = dict(Organizacion.objects.filter(id__in=ids).values_list("id", "nombre"))
            filas_mm = [self._fila_caso_mm(c, centros.get(c["organizacion_id"], "")) for c in detalle]

        # --- Violentas del registro MMI del legacy ---
        filas_mv = [
            self._fila_violenta(f)
            for f in _por_alcance(
                FichaVigilancia.objects.select_related("organizacion"), request
            ).filter(
                lote_id="LEGACY-VIOLENTA",
                fecha_evento__gte=desde,
                fecha_evento__lte=hasta,
            )
        ]

        total = {
            "mi": len(filas_mi),
            "mi_neonatal": sum(1 for f in filas_mi if f["tipo"] == "MI_NEONATAL"),
            "mi_postneonatal": sum(1 for f in filas_mi if f["tipo"] == "MI_POSTNEONATAL"),
            "mm": len(filas_mm),
            "mv": len(filas_mv),
            "mm_mv": len(filas_mm) + len(filas_mv),
            "mm_certificadas": len(certificadas),
        }

        filas = {
            "MI": filas_mi,
            "MM": filas_mm + filas_mv,
            "MV": filas_mv,
        }.get(tipo, filas_mi + filas_mm + filas_mv)
        filas.sort(
            key=lambda r: (
                _ORDEN_TIPO_DETALLE[r["tipo"]],
                r["fecha_evento"],
                (r["apellidos"] or "").casefold(),
                (r["nombres"] or "").casefold(),
            )
        )

        return ok({
            "desde": desde.isoformat(),
            "hasta": hasta.isoformat(),
            "tipo": tipo,
            "mm_fuente": fuente,
            "total": total,
            "filas": filas,
        })


class ProductividadView(APIView):
    """§45/§46 — Certificados transcritos y codificados por persona, módulo y periodo.

    ``GET /api/registros/productividad/?desde=&hasta=&modulo=&usuario=&agrupar=dia|semana|mes``
    (``formato=csv`` para el detalle y ``formato=csv&resumen=1`` para el resumen por usuario).

    **Qué mide.** Dos roles distintos, en columnas separadas:

    - **Transcritos**: quién dio de alta el registro (SISV: ``transcrito_por``; el histórico
      trae el login de Oracle en ``transcrito_legacy``).
    - **Codificados**: quién confirmó el CIE (``codificado_por``), que puede ser otra persona.
      ``pendientes`` son los transcritos por esa persona que siguen sin código.

    **Módulos y su fuente legacy** (§46):

    ==========  =========================================================  ================
    Módulo      Fuente                                                     Atribución
    ==========  =========================================================  ================
    nacimientos ``sismai."CERTNACIMIENTO"."USUARIO"``                     100 % (313 logins)
    defunciones ``sismai."CERTIFICADO"."LOGIN"``                          100 % (172 logins)
    MM / MI     ``sismai."CASOS_MMI"."USUARIO"`` + renglones MM/MI       100 % (38 logins)
    violentas   ``sismai."M_VIOLENTA"."LOGIN"``                           100 % (115 logins)
    vigilancia  ``sismai."DOCUMENTO"."USUARIO"`` (sin documentos MMI)     100 % (99 logins)
    vacunación  ``sismai."REG_VACUNACION"."USUARIO"``                     100 % (3 logins)
    anulaciones ``sismai."MOR_ANULADOS"`` / ``"NAC_ANULADOS"."USUARIO"``  100 % (36/48)
    ==========  =========================================================  ================

    Los tres primeros viven en tablas de SISV (con ``transcrito_legacy``); vigilancia,
    vacunación y anulaciones **no tienen modelo en SISV** y se leen del espejo en vivo, solo
    lectura. `DOCUMENTO` es la cabecera de varios formularios: se excluyen los tipos 22/23
    (MMI), que ya se cuentan como fichas, para no duplicar.

    **Estado del usuario.** ``sismai."USUARIOS"."ESTATUS"``: ``1`` = vigente/activa y
    ``2`` = cesante, **confirmado con la oficina el 16/11/2026** (las cuentas activas de
    transcripción de MM-MMI y mortalidad traen 1 y su cuenta vieja trae 2). La respuesta
    publica el mapa en ``estado_fuente``. ``cargo`` es el ``CARGO`` del catálogo, que en el
    legacy dice el módulo («TRANSCRIPCIÓN MM-MMI», «APOYO TRANSCIPCION NATALIDAD»).
    ``ultima_actividad`` es la fecha real más reciente de ese login en cualquier módulo, así
    que el reporte sirve aunque se revise el mapa.

    **Lo que no se puede atribuir se dice, no se inventa.** Queda en ``sin_atribuir`` con su
    total: las 17.371 defunciones de ``lara_2019_2020`` no existen en ``CERTIFICADO`` y por eso
    no tienen autor. Los logins legacy nunca se mezclan con las cuentas de SISV.
    """

    PERIODOS = ("dia", "semana", "mes")
    # Subtipo legacy de la ficha → nombre del módulo en el reporte.
    SUBTIPOS = {"MM": "mm", "MI": "mi", "VIOLENTA": "violentas"}
    MODULOS_LEGACY_VIVO = ("vigilancia", "vacunacion", "anulaciones")
    MODULOS_VALIDOS = ("nacimientos", "defunciones", "fichas", "mm", "mi", "violentas") + MODULOS_LEGACY_VIVO
    MODULOS_RESUMEN = [
        "nacimientos", "defunciones", "mm", "mi", "violentas", "fichas",
        "vigilancia", "vacunacion", "anulaciones",
    ]
    # Confirmado por la oficina el 16/11/2026: 1 = vigente/activa, 2 = cesante
    # (p. ej. THANIAMORB «TRANSCRIPCIÓN MM-MMI», THANIAMORT y YOLISIMORT tienen 1;
    # YOLISINAT, su cuenta vieja de natalidad, tiene 2).
    ESTATUS_LEGACY = {1: "ACTIVO", 2: "CESANTE"}
    ESTATUS_CONFIRMADO = True

    COLUMNAS = [
        "usuario", "nombre", "cargo", "estado", "origen", "modulo", "periodo",
        "transcritos", "codificados", "pendientes", "dias_trabajados", "promedio_dia",
        "ultima_actividad",
    ]
    COLUMNAS_RESUMEN = [
        "usuario", "nombre", "cargo", "estado", "origen", "ultima_actividad",
        "nacimientos", "defunciones", "mm", "mi", "violentas", "fichas", "vigilancia",
        "vacunacion", "anulaciones", "transcritos", "codificados", "pendientes",
        "dias_trabajados", "promedio_dia",
    ]

    @staticmethod
    def _fecha(valor, defecto):
        try:
            return date.fromisoformat(str(valor).strip())
        except (TypeError, ValueError):
            return defecto

    @staticmethod
    def _periodo(fecha, agrupar):
        if agrupar == "dia":
            return fecha.isoformat()
        if agrupar == "semana":
            anio, semana = semana_epidemiologica(fecha)
            return f"{anio}-S{semana:02d}"
        return f"{fecha.year:04d}-{fecha.month:02d}"

    @staticmethod
    def _nombre(first, last, username):
        nombre = f"{first or ''} {last or ''}".strip()
        return nombre or username or ""

    @staticmethod
    def _rol(rol):
        return dict(Perfil.ROL_CHOICES).get(rol, rol or "")

    # ------------------------------------------------------------------ catálogo legacy
    _SQL_ULTIMA_ACTIVIDAD = """
        SELECT login, max(fecha) FROM (
            SELECT btrim("USUARIO") AS login, max("FECHACERTIFICADO") AS fecha
              FROM sismai."CERTNACIMIENTO" GROUP BY 1
            UNION ALL
            SELECT btrim("LOGIN"), max("FECHAOPERACION") FROM sismai."CERTIFICADO" GROUP BY 1
            UNION ALL
            SELECT btrim("USUARIO"), max("FECHAOPERACION") FROM sismai."CASOS_MMI" GROUP BY 1
            UNION ALL
            SELECT btrim("LOGIN"), max("FECHAOPERACION") FROM sismai."M_VIOLENTA" GROUP BY 1
            UNION ALL
            SELECT btrim("USUARIO"), max("FECHA") FROM sismai."DOCUMENTO" GROUP BY 1
            UNION ALL
            SELECT btrim("USUARIO"), max("FECHA") FROM sismai."REG_VACUNACION" GROUP BY 1
            UNION ALL
            SELECT btrim("USUARIO"), max("FECHA_ANULADO") FROM sismai."MOR_ANULADOS" GROUP BY 1
            UNION ALL
            SELECT btrim("USUARIO"), max("FECHA_ANULADO") FROM sismai."NAC_ANULADOS" GROUP BY 1
        ) t WHERE login = ANY(%s) GROUP BY login
    """

    @classmethod
    def _catalogo_legacy(cls, logins):
        """Login legacy → nombre, cargo, estado y última actividad (catálogo `USUARIOS`).

        Deduplica por `LOGIN` (el catálogo repite logins) prefiriendo la fila con `ESTATUS`
        no nulo y la más reciente. Si el espejo no está (sqlite/tests), devuelve vacío en vez
        de romper el reporte: el login sigue siendo la atribución.
        """
        if not logins:
            return {}
        try:
            with connection.cursor() as cur:
                cur.execute(
                    'SELECT DISTINCT ON (btrim("LOGIN")) btrim("LOGIN"), btrim("NOMBRE"), '
                    'btrim("CARGO"), "ESTATUS" FROM sismai."USUARIOS" '
                    'WHERE btrim(COALESCE("LOGIN", \'\')) = ANY(%s) '
                    'ORDER BY btrim("LOGIN"), ("ESTATUS" IS NULL), "FEC_CREA" DESC NULLS LAST, '
                    '"CREADO" DESC NULLS LAST',
                    [sorted(logins)],
                )
                datos = {}
                for login, nombre, cargo, estatus in cur.fetchall():
                    try:
                        estado = cls.ESTATUS_LEGACY.get(int(estatus)) if estatus is not None else None
                    except (TypeError, ValueError):
                        estado = None
                    datos[login] = {
                        "nombre": nombre or "",
                        "cargo": cargo or "",
                        "estado": estado or "SIN_DATO",
                        "ultima_actividad": None,
                    }
                cur.execute(cls._SQL_ULTIMA_ACTIVIDAD, [sorted(logins)])
                for login, ultimo in cur.fetchall():
                    if login in datos and ultimo is not None:
                        datos[login]["ultima_actividad"] = ultimo.date().isoformat()
                return datos
        except Exception:  # noqa: BLE001 - el espejo legacy no existe en sqlite/tests
            return {}

    # ------------------------------------------------------------------ alcance legacy vivo
    @staticmethod
    def _establecimientos_alcance(request):
        """Filtro de establecimientos legacy para los módulos que se leen en vivo.

        - ``None`` → sin filtro (ve todo o es regional de Lara, el único estado del espejo).
        - ``[]`` → el alcance es de centro pero el nombre no cruza con el legacy: no se
          muestran datos ajenos.
        - lista de IDs → filtrar por ``HORIGEN``/``HESTABLECIMIENTO``.
        """
        alc = alcance_registros(request.user)
        if not isinstance(alc, dict):
            return None
        if alc["tipo"] == "REGIONAL":
            estado = (alc.get("estado") or "").strip()
            return None if not estado or estado.lower() == "lara" else []
        org = Organizacion.objects.filter(pk=alc["organizacion_id"]).only("nombre").first()
        if org is None:
            return []
        try:
            with connection.cursor() as cur:
                cur.execute(
                    'SELECT "ID" FROM sismai."ESTABLECIMIENTO" '
                    'WHERE upper(btrim("NOMBRE")) = upper(btrim(%s))',
                    [org.nombre],
                )
                return [int(r[0]) for r in cur.fetchall()]
        except Exception:  # noqa: BLE001
            return []

    @classmethod
    def _legacy_extra(cls, desde, hasta, modulo, establecimientos):
        """Filas (módulo, login, fecha, n) de los módulos que solo existen en el legacy."""
        if establecimientos == []:
            return []
        modulos = [
            m for m in cls.MODULOS_LEGACY_VIVO
            if not modulo or modulo == m
        ]
        if not modulos:
            return []
        filtro = ""
        params_extra = []
        if establecimientos:
            filtro = " AND {col} = ANY(%s)"
            params_extra = [establecimientos]

        def _sql(col):
            return filtro.replace("{col}", col)

        consultas = {
            "vigilancia": (
                'SELECT \'vigilancia\', btrim("USUARIO"), "FECHA"::date, count(*) '
                'FROM sismai."DOCUMENTO" WHERE "FECHA"::date BETWEEN %s AND %s '
                'AND ("TIPO" IS NULL OR "TIPO" NOT IN (22, 23))'
                + _sql('"HORIGEN"')
                + ' GROUP BY 1, 2, 3 HAVING btrim("USUARIO") <> \'\''
            ),
            "vacunacion": (
                'SELECT \'vacunacion\', btrim("USUARIO"), "FECHA"::date, count(*) '
                'FROM sismai."REG_VACUNACION" WHERE "FECHA"::date BETWEEN %s AND %s'
                + _sql('"HESTABLECIMIENTO"')
                + ' GROUP BY 1, 2, 3 HAVING btrim("USUARIO") <> \'\''
            ),
            "anulaciones": (
                'SELECT \'anulaciones\', btrim("USUARIO"), "FECHA_ANULADO"::date, count(*) '
                'FROM sismai."MOR_ANULADOS" WHERE "FECHA_ANULADO"::date BETWEEN %s AND %s'
                + _sql('"HESTABLECIMIENTO"')
                + ' GROUP BY 1, 2, 3 HAVING btrim("USUARIO") <> \'\' '
                'UNION ALL '
                'SELECT \'anulaciones\', btrim("USUARIO"), "FECHA_ANULADO"::date, count(*) '
                'FROM sismai."NAC_ANULADOS" WHERE "FECHA_ANULADO"::date BETWEEN %s AND %s'
                + _sql('"HESTABLECIMIENTO"')
                + ' GROUP BY 1, 2, 3 HAVING btrim("USUARIO") <> \'\''
            ),
        }
        salida = []
        try:
            with connection.cursor() as cur:
                for m in modulos:
                    sql = consultas[m]
                    n = sql.count("%s")
                    params = [desde, hasta] * (n // (2 + bool(establecimientos)))
                    if establecimientos:
                        params = []
                        for _ in range(n // 3):
                            params += [desde, hasta, establecimientos]
                    cur.execute(sql, params)
                    salida.extend(cur.fetchall())
        except Exception:  # noqa: BLE001 - sin espejo no hay módulos en vivo
            return []
        return salida

    # ------------------------------------------------------------------ detalle
    def _filas(self, request, desde, hasta, modulo, agrupar, establecimientos):
        acumulado = {}

        def fila_de(origen, usuario_id, usuario, modulo_, periodo):
            clave = (origen, usuario_id, usuario, modulo_, periodo)
            return acumulado.setdefault(clave, {
                "origen": origen, "usuario_id": usuario_id, "usuario": usuario,
                "nombre": "", "cargo": "", "estado": "", "modulo": modulo_, "periodo": periodo,
                "transcritos": 0, "codificados": 0, "pendientes": 0,
                "_fechas": set(), "ultima_actividad": None,
            })

        def _fecha_max(actual, nueva):
            iso = nueva.isoformat()
            return iso if actual is None or iso > actual else actual

        for clave, modelo in MODELOS.items():
            if modulo:
                if clave == "fichas":
                    if modulo not in ("fichas", "mm", "mi", "violentas"):
                        continue
                elif modulo != clave:
                    continue
            base = _por_alcance(modelo.objects.all(), request)
            es_ficha = clave == "fichas"
            if es_ficha and modulo in ("mm", "mi", "violentas"):
                base = base.filter(subtipo_legacy={v: k for k, v in self.SUBTIPOS.items()}[modulo])
            qs = base.filter(
                transcrito_en__isnull=False,
                transcrito_en__date__gte=desde,
                transcrito_en__date__lte=hasta,
            )
            extra = ["subtipo_legacy"] if es_ficha else []

            def _modulo_de(r):
                if not es_ficha:
                    return clave
                return self.SUBTIPOS.get(r.get("subtipo_legacy"), "fichas")

            # -- Altas atribuidas a una cuenta de SISV --
            for r in (
                qs.filter(transcrito_por__isnull=False)
                .values(
                    "transcrito_por_id", "transcrito_por__username",
                    "transcrito_por__first_name", "transcrito_por__last_name",
                    "transcrito_por__perfil__rol", "transcrito_en__date", *extra,
                )
                .annotate(n=Count("id"), pend=Count("id", filter=Q(codificacion_pendiente=True)))
            ):
                fecha = r["transcrito_en__date"]
                fila = fila_de(
                    "SISV", r["transcrito_por_id"], r["transcrito_por__username"],
                    _modulo_de(r), self._periodo(fecha, agrupar),
                )
                fila["nombre"] = self._nombre(
                    r["transcrito_por__first_name"], r["transcrito_por__last_name"],
                    r["transcrito_por__username"],
                )
                fila["cargo"] = self._rol(r["transcrito_por__perfil__rol"])
                fila["transcritos"] += r["n"]
                fila["pendientes"] += r["pend"]
                fila["_fechas"].add(fecha)
                fila["ultima_actividad"] = _fecha_max(fila["ultima_actividad"], fecha)

            # -- Altas del histórico: login de Oracle, no cuenta de SISV --
            if any(f.name == "transcrito_legacy" for f in modelo._meta.get_fields()):
                for r in (
                    qs.filter(transcrito_por__isnull=True, transcrito_legacy__gt="")
                    .values("transcrito_legacy", "transcrito_en__date", *extra)
                    .annotate(n=Count("id"), pend=Count("id", filter=Q(codificacion_pendiente=True)))
                ):
                    fecha = r["transcrito_en__date"]
                    fila = fila_de(
                        "LEGACY", None, r["transcrito_legacy"],
                        _modulo_de(r), self._periodo(fecha, agrupar),
                    )
                    fila["transcritos"] += r["n"]
                    fila["pendientes"] += r["pend"]
                    fila["_fechas"].add(fecha)
                    fila["ultima_actividad"] = _fecha_max(fila["ultima_actividad"], fecha)

            # -- Codificaciones confirmadas: otro rol, se mide por su propia fecha --
            for r in (
                base.filter(
                    codificado_por__isnull=False,
                    codificado_en__isnull=False,
                    codificado_en__date__gte=desde,
                    codificado_en__date__lte=hasta,
                )
                .values(
                    "codificado_por_id", "codificado_por__username",
                    "codificado_por__first_name", "codificado_por__last_name",
                    "codificado_por__perfil__rol", "codificado_en__date",
                )
                .annotate(n=Count("id"))
            ):
                fecha = r["codificado_en__date"]
                fila = fila_de(
                    "SISV", r["codificado_por_id"], r["codificado_por__username"],
                    clave, self._periodo(fecha, agrupar),
                )
                fila["nombre"] = self._nombre(
                    r["codificado_por__first_name"], r["codificado_por__last_name"],
                    r["codificado_por__username"],
                )
                fila["cargo"] = self._rol(r["codificado_por__perfil__rol"])
                fila["codificados"] += r["n"]
                fila["ultima_actividad"] = _fecha_max(fila["ultima_actividad"], fecha)

        # -- Módulos que solo existen en el legacy (vigilancia, vacunación, anulaciones) --
        for mod, login, fecha, n in self._legacy_extra(desde, hasta, modulo, establecimientos):
            fila = fila_de("LEGACY", None, login, mod, self._periodo(fecha, agrupar))
            fila["transcritos"] += n
            fila["_fechas"].add(fecha)
            fila["ultima_actividad"] = _fecha_max(fila["ultima_actividad"], fecha)

        logins = {f["usuario"] for f in acumulado.values() if f["origen"] == "LEGACY"}
        catalogo = self._catalogo_legacy(logins)
        ids_sisv = {f["usuario_id"] for f in acumulado.values()
                    if f["origen"] == "SISV" and f["usuario_id"]}
        activos = {}
        if ids_sisv:
            Usuario = get_user_model()
            activos = dict(Usuario.objects.filter(id__in=ids_sisv).values_list("id", "is_active"))

        filas = []
        for f in acumulado.values():
            if f["origen"] == "LEGACY":
                datos = catalogo.get(f["usuario"], {})
                f["nombre"] = f["nombre"] or datos.get("nombre", "")
                f["cargo"] = f["cargo"] or datos.get("cargo", "")
                f["estado"] = datos.get("estado", "SIN_DATO")
                if not f["ultima_actividad"]:
                    f["ultima_actividad"] = datos.get("ultima_actividad")
            else:
                f["estado"] = "ACTIVO" if activos.get(f["usuario_id"]) else "CESANTE"
            dias = len(f["_fechas"])
            f["dias_trabajados"] = dias
            f["promedio_dia"] = round(f["transcritos"] / dias, 2) if dias else 0.0
            if f["transcritos"] or f["codificados"] or f["pendientes"]:
                filas.append(f)
        filas.sort(key=lambda f: (-f["transcritos"], -f["codificados"], f["origen"], f["usuario"] or "",
                                  f["periodo"]))
        return filas

    # ------------------------------------------------------------------ resumen por usuario
    def _resumen(self, filas):
        """Una fila por persona con una columna por módulo (lo que se pidió en §46).

        ``transcritos`` suma los módulos de transcripción; **anulaciones va aparte** porque no
        es transcribir, es anular, y sumarla inflaría la productividad. ``dias_trabajados`` es
        el número de días **distintos** en que la persona trabajó en cualquier módulo (no la
        suma de los días de cada módulo, que contaría dos veces un día con dos módulos).

        El orden es el que pidió la oficina: **activos primero** y, dentro de cada grupo, **por
        persona en orden alfabético**. No se ordena por volumen para que la lista no se mueva
        cada vez que entra un certificado.
        """
        acumulado = {}
        for f in filas:
            clave = (f["origen"], f["usuario_id"], f["usuario"])
            r = acumulado.setdefault(clave, {
                "origen": f["origen"], "usuario_id": f["usuario_id"], "usuario": f["usuario"],
                "nombre": f["nombre"], "cargo": f["cargo"], "estado": f["estado"],
                "ultima_actividad": f["ultima_actividad"],
                **{m: 0 for m in self.MODULOS_RESUMEN},
                "transcritos": 0, "codificados": 0, "pendientes": 0,
                "dias_trabajados": 0, "_fechas": set(), "promedio_dia": 0.0,
            })
            if f["modulo"] in self.MODULOS_RESUMEN:
                r[f["modulo"]] += f["transcritos"]
            r["codificados"] += f["codificados"]
            r["pendientes"] += f["pendientes"]
            r["_fechas"] |= f.get("_fechas", set())
            if f["ultima_actividad"] and (
                r["ultima_actividad"] is None or f["ultima_actividad"] > r["ultima_actividad"]
            ):
                r["ultima_actividad"] = f["ultima_actividad"]

        salida = []
        for r in acumulado.values():
            r["dias_trabajados"] = len(r.pop("_fechas"))
            r["fichas"] = r["mm"] + r["mi"] + r["violentas"] + r["fichas"]
            r["transcritos"] = (
                r["nacimientos"] + r["defunciones"] + r["fichas"]
                + r["vigilancia"] + r["vacunacion"]
            )
            dias = r["dias_trabajados"]
            r["promedio_dia"] = round(r["transcritos"] / dias, 2) if dias else 0.0
            if r["transcritos"] or r["codificados"] or r["anulaciones"]:
                salida.append(r)
        salida.sort(key=self._clave_orden_persona)
        return salida

    # Activo primero, después cesante y al final los que no tienen estado conocido.
    ORDEN_ESTADO = {"ACTIVO": 0, "CESANTE": 1}

    @staticmethod
    def _sin_acentos(texto):
        """Minúsculas y sin tildes, para que «Ángel» quede junto a «Ana» y antes de «Berta»."""
        descompuesto = unicodedata.normalize("NFKD", str(texto or ""))
        return "".join(c for c in descompuesto if not unicodedata.combining(c)).casefold().strip()

    @classmethod
    def _clave_orden_persona(cls, r):
        """Activos primero y, dentro del grupo, por persona en orden alfabético.

        «Persona» es el nombre cuando se conoce (cuentas de SISV) y el login cuando no (usuarios
        del legacy); el login va como segundo criterio para desempatar homónimos.
        """
        nombre = r.get("nombre") or ""
        login = r.get("usuario") or ""
        return (
            cls.ORDEN_ESTADO.get(r.get("estado") or "", 2),
            cls._sin_acentos(nombre or login),
            cls._sin_acentos(login),
            r.get("origen") or "",
        )

    # ------------------------------------------------------------------ sin atribuir
    def _sin_atribuir(self, request, desde, hasta, modulo):
        """Registros del periodo que no se pueden atribuir (se informan, no se suman)."""
        salida = []
        for clave, modelo in MODELOS.items():
            if modulo and modulo != clave and not (clave == "fichas" and modulo in ("mm", "mi", "violentas")):
                continue
            qs = _por_alcance(
                modelo.objects.filter(fecha_evento__gte=desde, fecha_evento__lte=hasta), request
            )
            if modulo in ("mm", "mi", "violentas") and clave == "fichas":
                qs = qs.filter(subtipo_legacy={v: k for k, v in self.SUBTIPOS.items()}[modulo])
            atribuidos = qs.filter(transcrito_por__isnull=False)
            if any(f.name == "transcrito_legacy" for f in modelo._meta.get_fields()):
                atribuidos = qs.filter(Q(transcrito_por__isnull=False) | Q(transcrito_legacy__gt=""))
            total = qs.count()
            con_autor = atribuidos.count()
            salida.append({
                "modulo": clave, "total": total, "atribuidos": con_autor,
                "sin_atribuir": total - con_autor,
                # El único campo de fecha que tienen todos los registros, con o sin autor.
                "base_fecha": "fecha_evento",
            })
        return salida

    NOTAS = [
        "El periodo es el de la transcripción: en SISV, el alta real; en el histórico, la fecha "
        "de trabajo del legacy (certificado de nacimiento, FECHAOPERACION de la defunción y de la ficha).",
        "«Transcritos» (quién dio de alta) y «codificados» (quién confirmó el CIE) son roles "
        "distintos y pueden ser personas distintas. «Codificados» cuenta solo las confirmaciones "
        "hechas en SISV: la codificación histórica importada del legacy no tiene autor.",
        "Los logins del legacy (p. ej. YOLISIMORT) no son cuentas de SISV: se muestran aparte con "
        "origen LEGACY y no se suman con las cuentas del sistema nuevo.",
        "Atribución por módulo (§46): natalidad por CERTNACIMIENTO.USUARIO; defunciones por "
        "CERTIFICADO.LOGIN; fichas por CASOS_MMI.USUARIO y M_VIOLENTA.LOGIN; MM y MI se separan con "
        "los renglones del formulario (RENGLON_CASOSMM / RENGLON_CASOSMI), y 2 fichas que no están "
        "en ningún renglón quedan «sin clasificar». Las violentas son las 12.409 de M_VIOLENTA, "
        "que el legacy dejó de alimentar el 26/01/2022.",
        "Vigilancia, vacunación y anulaciones no tienen modelo en SISV y se leen del espejo en "
        "vivo (solo lectura). Vigilancia excluye los documentos MMI (tipos 22/23) porque ya se "
        "cuentan como fichas. Anulaciones no se suma al total: anular no es transcribir.",
        "Estado del usuario: sale de sismai.USUARIOS.ESTATUS con el mapa 1 = vigente/activa y "
        "2 = cesante, **confirmado con la oficina el 16/11/2026** (YOLISIMORT y THANIAMORB, "
        "activas, traen 1; YOLISINAT, cuenta vieja de natalidad, trae 2). «Última actividad» es "
        "la fecha real más reciente de ese login en cualquier módulo.",
        "«Sin atribuir» no es «no trabajó»: las 17.371 defunciones de lara_2019_2020 no existen en "
        "CERTIFICADO y no tienen autor. Se cuenta por fecha del evento, el único campo de fecha "
        "presente en todos los registros, así que sus totales pueden no coincidir con las filas.",
        "El resumen por usuario va con los **activos primero** y, dentro de cada grupo (activos, "
        "cesantes, sin dato), **por persona en orden alfabético**; el mismo orden se exporta en el "
        "CSV de resumen.",
    ]

    def get(self, request):
        hoy = date.today()
        defecto_desde = date(hoy.year, 1, 1)
        desde = self._fecha(request.query_params.get("desde"), defecto_desde)
        hasta = self._fecha(request.query_params.get("hasta"), hoy)
        if desde > hasta:
            desde, hasta = hasta, desde
        modulo = (request.query_params.get("modulo") or "").strip().lower()
        if modulo and modulo not in self.MODULOS_VALIDOS:
            return error(f"Módulo no válido: {modulo}", status=400)
        agrupar = (request.query_params.get("agrupar") or "mes").strip().lower()
        if agrupar not in self.PERIODOS:
            return error(f"Agrupación no válida: {agrupar} (use dia, semana o mes).", status=400)

        establecimientos = self._establecimientos_alcance(request)
        filas = self._filas(request, desde, hasta, modulo, agrupar, establecimientos)
        usuario = (request.query_params.get("usuario") or "").strip().lower()
        if usuario:
            filas = [
                f for f in filas
                if usuario in (f["usuario"] or "").lower() or usuario in (f["nombre"] or "").lower()
            ]
        resumen = self._resumen(filas)
        # `_fechas` es un set interno (días distintos) para el resumen; no viaja en la respuesta.
        for f in filas:
            f.pop("_fechas", None)

        totales = {
            "transcritos": sum(f["transcritos"] for f in filas),
            "codificados": sum(f["codificados"] for f in filas),
            "pendientes": sum(f["pendientes"] for f in filas),
            "anulaciones": sum(f["transcritos"] for f in filas if f["modulo"] == "anulaciones"),
        }
        sin_atribuir = self._sin_atribuir(request, desde, hasta, modulo)

        if (request.query_params.get("formato") or "").strip().lower() == "csv":
            if (request.query_params.get("resumen") or "").strip().lower() in ("1", "si", "sí", "true"):
                return self._csv(resumen, desde, hasta, self.COLUMNAS_RESUMEN, "resumen")
            return self._csv(filas, desde, hasta, self.COLUMNAS, "detalle")

        return ok({
            "desde": desde.isoformat(),
            "hasta": hasta.isoformat(),
            "agrupar": agrupar,
            "modulo": modulo or "todos",
            "total": totales,
            "filas": filas,
            "resumen_usuarios": resumen,
            "sin_atribuir": sin_atribuir,
            "estado_fuente": {
                "campo": "sismai.USUARIOS.ESTATUS",
                "confirmado": self.ESTATUS_CONFIRMADO,
                "mapa": {str(k): v for k, v in self.ESTATUS_LEGACY.items()},
            },
            "notas": self.NOTAS,
        })

    def _csv(self, filas, desde, hasta, columnas, sufijo):
        buffer = io.StringIO()
        escritor = csv.DictWriter(buffer, fieldnames=columnas)
        escritor.writeheader()
        for f in filas:
            escritor.writerow({c: f.get(c, "") for c in columnas})
        respuesta = HttpResponse(
            "\ufeff" + buffer.getvalue(), content_type="text/csv; charset=utf-8"
        )
        respuesta["Content-Disposition"] = (
            f'attachment; filename="productividad_{sufijo}_{desde.isoformat()}_{hasta.isoformat()}.csv"'
        )
        return respuesta

class ReportesExportView(APIView):
    COLUMNAS = [
        "modulo", "numero", "fecha_evento", "version_cie", "codigo_cie", "capitulo_cie11", "sexo",
        "estado", "municipio", "parroquia", "establecimiento", "organizacion",
    ]

    def get(self, request):
        modulo = request.query_params.get("modulo", "").strip()
        desde = request.query_params.get("desde", "").strip()
        hasta = request.query_params.get("hasta", "").strip()
        estado = request.query_params.get("estado", "").strip()

        def generar():
            buffer = io.StringIO()
            escritor = csv.DictWriter(buffer, fieldnames=self.COLUMNAS)
            escritor.writeheader()
            yield "\ufeff" + buffer.getvalue()
            buffer.seek(0)
            buffer.truncate(0)
            filas_desde = 0
            for m, modelo in MODELOS.items():
                if modulo and m != modulo:
                    continue
                qs = _filtros_fecha_estado(_por_alcance(modelo.objects.all(), request), desde, hasta, estado)
                qs = qs.select_related("cie10", "cie11__capitulo", "organizacion")
                ids = list(qs.exclude(cie10=None).values_list("cie10_id", flat=True).distinct())
                mapa = {}
                for mm in MapeoCIE.objects.filter(cie10_id__in=ids).select_related("cie11__capitulo"):
                    mapa.setdefault(mm.cie10_id, mm)
                for r in qs.iterator():
                    codigo = r.cie10.codigo if r.cie10 else (r.cie11.codigo if r.cie11 else "")
                    numero = getattr(r, "registro_numero", "") or getattr(r, "codigo_notificacion", "") or ""
                    escritor.writerow({
                        "modulo": m,
                        "numero": numero,
                        "fecha_evento": r.fecha_evento.isoformat() if r.fecha_evento else "",
                        "version_cie": r.version_cie,
                        "codigo_cie": codigo,
                        "capitulo_cie11": _capitulo_cie11(r, mapa),
                        "sexo": r.sexo,
                        "estado": r.estado,
                        "municipio": r.municipio,
                        "parroquia": r.parroquia,
                        "establecimiento": r.establecimiento,
                        "organizacion": r.organizacion.nombre if r.organizacion else "",
                    })
                    filas_desde += 1
                    if filas_desde % 5000 == 0:
                        yield buffer.getvalue()
                        buffer.seek(0)
                        buffer.truncate(0)
            if buffer.tell():
                yield buffer.getvalue()

        nombre = f"reporte_sisv_{date.today().isoformat()}.csv"
        respuesta = StreamingHttpResponse(generar(), content_type="text/csv; charset=utf-8")
        respuesta["Content-Disposition"] = f'attachment; filename="{nombre}"'
        return respuesta


class ConfiguracionView(APIView):
    def get(self, request):
        cfg = ConfiguracionGeneral.obtener()
        return ok(
            {
                "estado": cfg.estado,
                "municipio": cfg.municipio,
                "parroquia": cfg.parroquia,
                "establecimiento": cfg.establecimiento,
                "fecha_corte_cie11": cfg.fecha_corte_cie11.isoformat(),
                "organizacion_activa": cfg.organizacion_activa_id,
                "detectar_meses_degradados": cfg.detectar_meses_degradados,
                "factor_mes_degradado": cfg.factor_mes_degradado,
                "min_meses_historia": cfg.min_meses_historia,
                "actualizado_en": cfg.actualizado_en.isoformat() if cfg.actualizado_en else None,
            }
        )

    def put(self, request):
        if not permisos_de(request.user)["puede_configurar"]:
            return _denegar("puede_configurar")
        cfg = ConfiguracionGeneral.obtener()
        datos = request.data or {}
        for campo in ["estado", "municipio", "parroquia", "establecimiento"]:
            if campo in datos and datos[campo] is not None and str(datos[campo]).strip() != "":
                setattr(cfg, campo, datos[campo])
        if datos.get("fecha_corte_cie11") not in (None, ""):
            try:
                cfg.fecha_corte_cie11 = date.fromisoformat(str(datos["fecha_corte_cie11"])[:10])
            except ValueError:
                return error("fecha_corte_cie11 debe ser YYYY-MM-DD.", status=400)
        if datos.get("organizacion_activa") not in (None, ""):
            org_id = _int_param(datos["organizacion_activa"])
            if org_id is None:
                return error("organizacion_activa debe ser entero.", status=400)
            cfg.organizacion_activa_id = org_id
        if "detectar_meses_degradados" in datos and datos["detectar_meses_degradados"] is not None:
            cfg.detectar_meses_degradados = bool(datos["detectar_meses_degradados"])
        if datos.get("factor_mes_degradado") not in (None, ""):
            try:
                factor = float(datos["factor_mes_degradado"])
            except (TypeError, ValueError):
                return error("factor_mes_degradado debe ser un número", status=400)
            if not 0 < factor <= 1:
                return error("factor_mes_degradado debe estar entre 0 y 1", status=400)
            cfg.factor_mes_degradado = factor
        if datos.get("min_meses_historia") not in (None, ""):
            try:
                min_meses = int(datos["min_meses_historia"])
            except (TypeError, ValueError):
                return error("min_meses_historia debe ser un número entero", status=400)
            if min_meses < 3:
                return error("min_meses_historia debe ser al menos 3", status=400)
            cfg.min_meses_historia = min_meses
        cfg.save()
        return ok(
            {
                "estado": cfg.estado,
                "municipio": cfg.municipio,
                "parroquia": cfg.parroquia,
                "establecimiento": cfg.establecimiento,
                "fecha_corte_cie11": cfg.fecha_corte_cie11.isoformat(),
                "organizacion_activa": cfg.organizacion_activa_id,
                "detectar_meses_degradados": cfg.detectar_meses_degradados,
                "factor_mes_degradado": cfg.factor_mes_degradado,
                "min_meses_historia": cfg.min_meses_historia,
            },
            message="Configuración actualizada",
        )
