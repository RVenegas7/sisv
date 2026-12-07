"""Importa a SISV la codificación CIE que ya está guardada en el espejo del legacy (§52).

El ETL histórico (`importar_legacy_registros` / `importar_legacy_vigilancia`) solo leyó
`CERTIFICADO."HCAUSABASICA"` y el texto de `CAUSA_M`; dejó fuera los demás campos donde
el legacy sí guarda código:

- **Defunciones 2022+ (CIE-11):** `CAUSA_MMEDICO."CAUSA3"` (código por causa, con el
  punto escrito como espacio: `BA00 Z` = `BA00.Z`) y `CAUSA_MMEDICO."INTERVALO"` de la
  fila `a` (causa básica).
- **Defunciones ≤2021 (CIE-10):** `CERTIFICADO."HCAUSABASICA"` y `CAUSA_M."HCIE10"`.
- **Fichas MM/MI (CIE-10):** `RENGLON_CASOSMM` / `RENGLON_CASOSMI`
  (`HCAUSABAS_CIE10` y `HCAUSA_CIE10`).

El comando **no confirma codificaciones**: escribe únicamente `sugerencia_*` (y, en
fichas, corrige `version_cie`, conserva `cie10_legacy` y las marca pendientes para que
entren en la bandeja). `codificado_por`/`codificado_en` no se tocan nunca: la
confirmación sigue siendo humana (§28).

Por defecto es **dry-run** e informa; con `--csv` deja el detalle para revisarlo.
Para aplicar hay que pasar `--ejecutar`, y aun así solo se guardan propuestas.

Uso::

    manage.py importar_codificacion_legacy --limite 200 --csv /tmp/codificacion.csv
    manage.py importar_codificacion_legacy --modelo fichas --limite 50 --csv /tmp/fichas.csv
    manage.py importar_codificacion_legacy --ejecutar          # solo sugerencias
"""

import csv
import re

from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.utils import timezone

from catalogos.models import CIE10, CIE11, MapeoCIE
from registros.models import Defuncion, FichaVigilancia
from registros.services import version_cie_por_fecha

# Campos que este comando puede escribir. Nunca incluye cie10/cie11/codificado_*.
CAMPOS_SUGERENCIA = [
    "sugerencia_codigo", "sugerencia_titulo", "sugerencia_origen",
    "sugerencia_json", "sugerencia_en",
]
CAMPOS_FICHA = CAMPOS_SUGERENCIA + [
    "version_cie", "cie10_legacy", "codificacion_pendiente",
]

# Un código CIE: tallo de 2-4 alfanuméricos y, opcionalmente, un subcódigo de 1-2.
_RE_CODIGO = re.compile(r"^[A-Z0-9]{2,4}(\.[A-Z0-9]{1,2})?$")
# «1.HORA», «24.HORAS», «2.DIAS»…: el legacy usa INTERVALO para la duración y a veces
# la deja caer en el campo del código. No son códigos.
_RE_INTERVALO = re.compile(
    r"^[0-9]+\.(HORA|HORAS|DIA|DIAS|SEMANA|SEMANAS|MES|MESES|MINUTO|MINUTOS|ANO|ANOS|AÑO|AÑOS)$"
)


def normalizar_codigo_legacy(codigo):
    """Normaliza un código del catálogo CIE-10 legacy (sin marcas tipográficas)."""
    codigo = (codigo or "").strip().upper()
    for marca in ("\u0086", "†", "‡", "*"):
        codigo = codigo.replace(marca, "")
    return re.sub(r"[^A-Z0-9.]", "", codigo)


def _normalizar_pieza_codigo(parte):
    """Normaliza una pieza de código CIE-11 (o CIE-10) escrita por la oficina."""
    parte = (parte or "").strip().upper()
    # El punto se teclea como espacio. Se convierte cuando parece decimal
    # (BA00 Z / 2A60 31); si quedan espacios residuales se normalizan a punto.
    parte = re.sub(r"\s+", " ", parte).strip().replace(" ", ".")
    parte = re.sub(r"[^A-Z0-9.]", "", parte)
    parte = re.sub(r"\.{2,}", ".", parte).strip(".")
    # CIE-11 compacto: a veces se omite el punto (BA41Z -> BA41.Z).
    if "." not in parte and re.fullmatch(r"[A-Z0-9]{5}", parte):
        parte = f"{parte[:4]}.{parte[4]}"
    return parte


def normalizar_cluster_legacy(valor):
    """Normaliza un código/cluster CIE-11 tal como lo escribió la oficina.

    El legacy reemplaza el punto por espacio (`BA00 Z` -> `BA00.Z`). Los códigos
    combinados se conservan completos: `/` y `&` son válidos en la nomenclatura CIE-11
    (postcoordinación / códigos combinados) y no deben descartarse. Se normaliza cada
    pieza y se vuelve a unir.
    """
    texto = " ".join((valor or "").strip().upper().split())
    if not texto or _RE_INTERVALO.match(texto.replace(" ", ".")):
        return ""
    # Separa por los conectores válidos de CIE-11 manteniéndolos.
    piezas = re.split(r"([/&])", texto)
    salida = []
    for pieza in piezas:
        if pieza in ("/", "&"):
            if salida and salida[-1] not in ("/", "&"):
                salida.append(pieza)
            continue
        normalizada = _normalizar_pieza_codigo(pieza)
        if normalizada:
            salida.append(normalizada)
    # No terminar en conector.
    while salida and salida[-1] in ("/", "&"):
        salida.pop()
    # Si todas las piezas son idénticas (A09/A09), colapsa al código único.
    codigos = [p for p in salida if p not in ("/", "&")]
    if codigos and len(set(codigos)) == 1 and len(codigos) > 1:
        return codigos[0]
    return "".join(salida)


def candidatos_codigo(valor):
    """Devuelve los códigos utilizables de un campo del legacy, en orden.

    El primer candidato es el cluster completo normalizado (se conserva `/` y `&`).
    Si el cluster no resuelve como un solo código de catálogo, se exponen también las
    piezas individuales como candidatos de respaldo, para no perder la resolubilidad.
    """
    cluster = normalizar_cluster_legacy(valor)
    if not cluster:
        return []
    salida = [cluster]
    # Piezas individuales (respaldo para resolución en catálogo).
    for parte in re.split(r"[&/]", cluster):
        parte = parte.strip(".")
        if parte and _RE_CODIGO.match(parte) and parte not in salida:
            salida.append(parte)
    # Si el "cluster" era en realidad una sola pieza ya quedó como único elemento.
    return salida


def resolver_con_fallback(codigo, catalogo):
    """Resuelve un código exacto; si no está, prueba el tallo (sin subcódigo)."""
    if codigo in catalogo:
        return catalogo[codigo]
    if "." in codigo:
        return catalogo.get(codigo.split(".", 1)[0])
    return None


def intervalo_fila_a(filas):
    """Devuelve el `INTERVALO` crudo de la fila `a` tal como lo escribió la oficina.

    Es lo que se muestra en la columna «código legacy» del CSV para los certificados
    de 2022+ (ahí `cie10_legacy` de SISV está vacío). Puede traer el punto como
    espacio o varios códigos separados con `/`.
    """
    for fila in filas:
        if (fila.get("orden") or "").strip().lower() != "a":
            continue
        valor = " ".join((fila.get("intervalo") or "").split())
        if valor:
            return valor
    return ""


def elegir_basica(filas, resolver):
    """Elige la causa básica de las filas de `CAUSA_MMEDICO`.

    Solo vale el `INTERVALO` de la fila `a`: es donde el legacy guarda la causa básica
    CIE-11. El `CAUSA3` de esa fila y de las demás son causas inmediatas o antecedentes,
    que no sirven como básica. Devuelve `(causa_basica, candidatos, texto)`;
    `causa_basica` es `None` si esa causa no resuelve contra el catálogo.
    """
    candidatos = []
    vistos = set()
    textos = []
    for fila in filas:
        orden = (fila.get("orden") or "").strip().lower()
        texto = " ".join(
            t for t in (fila.get("causa1") or "", fila.get("causa2") or "") if t
        ).strip()
        if texto:
            textos.append(texto)
        for campo, fuente in (("causa3", "CAUSA3"), ("intervalo", "INTERVALO")):
            for codigo in candidatos_codigo(fila.get(campo)):
                resuelto = resolver(codigo)
                if not resuelto:
                    continue
                clave = (codigo, orden)
                if clave in vistos:
                    continue
                vistos.add(clave)
                item = {
                    "codigo": resuelto[0],
                    "titulo": resuelto[1],
                    "fuente": fuente,
                    "orden": orden or "?",
                }
                if codigo != resuelto[0] and any(sep in codigo for sep in ("/", "&")):
                    item["cluster"] = codigo
                candidatos.append(item)

    # Causa básica declarada por el legacy en INTERVALO de la fila a. Es la única que se
    # propone: las demás filas son causas inmediatas o antecedentes y proponerlas como
    # básica sería clínicamente erróneo (p. ej. «paro cardiorrespiratorio»). Si esa no
    # resuelve, el certificado queda para revisión manual y el CSV lo lista.
    for fila in filas:
        if (fila.get("orden") or "").strip().lower() != "a":
            continue
        candidatos_fila = candidatos_codigo(fila.get("intervalo"))
        cluster = candidatos_fila[0] if candidatos_fila else ""
        for codigo in candidatos_fila:
            resuelto = resolver(codigo)
            if resuelto:
                basica = {
                    "codigo": resuelto[0],
                    "titulo": resuelto[1],
                    "fuente": "INTERVALO_A",
                }
                # Conserva el cluster completo normalizado (la codificadora lo registra así;
                # '/' y '&' son parte de la nomenclatura CIE-11). La confirmación usa el
                # código de catálogo (tallo), pero el cluster no se pierde.
                if cluster and cluster != resuelto[0] and any(sep in cluster for sep in ("/", "&")):
                    basica["cluster"] = cluster
                    basica["codigo_catalogo"] = resuelto[0]
                return basica, candidatos, " | ".join(textos)
    return None, candidatos, " | ".join(textos)


class Command(BaseCommand):
    help = ("Importa la codificación CIE que ya está en el espejo sismai y la deja como "
            "SUGERENCIA (dry-run por defecto; no confirma codificaciones).")

    def add_arguments(self, parser):
        parser.add_argument(
            "--modelo", default="todas", choices=["defunciones", "fichas", "todas"],
            help="Qué registros procesar (def. todas).",
        )
        parser.add_argument(
            "--ejecutar", action="store_true",
            help="Guarda las sugerencias. Sin esto solo informa (dry-run).",
        )
        parser.add_argument(
            "--limite", type=int, default=0,
            help="Procesa como máximo N registros por modelo (0 = todos).",
        )
        parser.add_argument(
            "--rehacer", action="store_true",
            help="Recalcula también los registros que ya tienen sugerencia.",
        )
        parser.add_argument(
            "--csv", default="",
            help="Ruta del CSV con el detalle para revisar (UTF-8 con BOM).",
        )
        parser.add_argument(
            "--no-marcar-pendientes", dest="marcar_pendientes", action="store_false",
            help="En fichas, no las marca pendientes aunque reciban una sugerencia.",
        )
        parser.add_argument(
            "--marcar-violentas", action="store_true",
            help="Marca pendientes las fichas de M_VIOLENTA (no tienen código legacy).",
        )
        parser.set_defaults(marcar_pendientes=True)

    def handle(self, *args, **opts):
        if connection.vendor != "postgresql":
            raise CommandError(
                "Este comando necesita PostgreSQL con el espejo sismai; "
                f"la conexión actual es {connection.vendor}."
            )
        self.ejecutar = opts["ejecutar"]
        self.limite = opts["limite"]
        self.rehacer = opts["rehacer"]
        self.marcar_pendientes = opts["marcar_pendientes"]
        self.marcar_violentas = opts["marcar_violentas"]
        self.ahora = timezone.now()
        self._cargar_catalogos()

        self.csv = None
        self.csv_filas = 0
        if opts["csv"]:
            self.csv = open(opts["csv"], "w", newline="", encoding="utf-8-sig")
            self.csv_escritor = csv.writer(self.csv)
            self.csv_escritor.writerow([
                "modulo", "id", "registro", "fecha", "version",
                "codigo_legacy", "codigo_propuesto", "titulo", "fuente",
                "accion", "motivo", "texto",
            ])

        if not self.ejecutar:
            self.stdout.write(self.style.WARNING("DRY-RUN: nada se guarda.\n"))

        modelos = ["defunciones", "fichas"] if opts["modelo"] == "todas" else [opts["modelo"]]
        totales = {}
        try:
            for modelo in modelos:
                if modelo == "defunciones":
                    totales["defunciones"] = self._defunciones()
                else:
                    totales["fichas"] = self._fichas()
        finally:
            if self.csv:
                self.csv.close()

        self.stdout.write("")
        for modelo, c in totales.items():
            self.stdout.write(
                f"{modelo}: vistos={c['vistos']} · sugerencias={c['sugeridos']} · "
                f"ya tenían={c['ya']} · sin código={c['sin_codigo']} · "
                f"version_cie corregida={c.get('version', 0)}"
            )
        if self.csv:
            self.stdout.write(f"CSV: {opts['csv']} ({self.csv_filas} filas)")
        if not self.ejecutar:
            self.stdout.write(self.style.WARNING(
                "Vuelve a correrlo con --ejecutar para guardar las sugerencias."
            ))
        else:
            self.stdout.write(self.style.SUCCESS(
                "Sugerencias guardadas. Nada quedó confirmado: codificado_en/codificado_por "
                "siguen intactos y el codificador confirma en /codificacion."
            ))

    # ------------------------------------------------------------------
    # Catálogos
    # ------------------------------------------------------------------
    def _cargar_catalogos(self):
        # CIE-11: si un código existe como categoría y como subgrupo, gana el subgrupo.
        self.cie11 = {}
        for c in CIE11.objects.order_by("nivel").values_list("codigo", "titulo"):
            self.cie11[c[0].upper()] = (c[0], c[1])
        self.cie10 = {
            cod.upper(): (cod, des)
            for cod, des in CIE10.objects.values_list("codigo", "descripcion")
        }
        # CIE-10 legacy: el renglón guarda la PK (SEQ_ID_ACTUAL), no el código.
        self.legacy_cie10 = {}
        self.legacy_cie10_des = {}
        with connection.cursor() as cur:
            cur.execute(
                'SELECT "SEQ_ID_ACTUAL","COD_CLASIFICACION","DES_CLASIFICACIO1" '
                'FROM sismai."CIE10"'
            )
            for pk, cod, des in cur.fetchall():
                if pk is not None:
                    self.legacy_cie10[int(pk)] = normalizar_codigo_legacy(cod)
                    self.legacy_cie10_des[int(pk)] = (des or "").strip()
        # Cross-walk para las fichas posteriores al corte, que deben quedar en CIE-11.
        prioridad = {"EXA": 0, "PAR": 1, "INE": 2}
        self.mapeo = {}
        for m in MapeoCIE.objects.select_related("cie11").values(
            "cie10_id", "cie11__codigo", "cie11__titulo", "tipo"
        ):
            actual = self.mapeo.get(m["cie10_id"])
            if actual is None or prioridad.get(m["tipo"], 9) < prioridad.get(actual[2], 9):
                self.mapeo[m["cie10_id"]] = (
                    m["cie11__codigo"], m["cie11__titulo"], m["tipo"]
                )
        self.cie10_id = {
            cod.upper(): pk
            for pk, cod in CIE10.objects.values_list("id", "codigo")
        }

    def _resolver(self, codigo, version):
        tabla = self.cie11 if version == "CIE11" else self.cie10
        return resolver_con_fallback(codigo, tabla)

    # ------------------------------------------------------------------
    # Defunciones
    # ------------------------------------------------------------------
    def _defunciones(self):
        contador = {"vistos": 0, "sugeridos": 0, "ya": 0, "sin_codigo": 0, "version": 0}
        self.stdout.write("\n=== defunciones ===")
        self._defunciones_cie11(contador)
        self._defunciones_cie10(contador)
        return contador

    def _defunciones_cie11(self, contador):
        limite = f"LIMIT {int(self.limite)}" if self.limite else ""
        sql = f"""
            SELECT d.id, d.registro_numero, d.fecha_evento, d.cie10_legacy,
                   d.sugerencia_codigo, d.sugerencia_en,
                   c."ID", m."ORDENLISTA", m."CAUSA1", m."CAUSA2",
                   m."CAUSA3", m."INTERVALO"
            FROM registros_defuncion d
            LEFT JOIN sismai."CERTIFICADO" c
              ON d.legacy_id ~ '^[0-9]+$'
             AND c."ID" = CASE WHEN d.legacy_id ~ '^[0-9]+$' THEN d.legacy_id::float END
            LEFT JOIN sismai."CAUSA_MMEDICO" m ON m."HCERTIFICADO" = c."ID"
            WHERE d.codificacion_pendiente AND d.version_cie = 'CIE11'
              AND d.id IN (
                  SELECT id FROM registros_defuncion
                  WHERE codificacion_pendiente AND version_cie = 'CIE11'
                  ORDER BY id {limite}
              )
            ORDER BY d.id, m."ORDENLISTA", m."ID"
        """
        with connection.cursor() as cur:
            cur.execute(sql)
            for did, grupo in self._iter_grupos(cur):
                self._procesar_defuncion_cie11(did, grupo, contador)

    def _procesar_defuncion_cie11(self, did, grupo, contador):
        contador["vistos"] += 1
        primera = grupo[0]
        registro, fecha, legacy, sug_codigo, sug_en = primera[1], primera[2], primera[3], primera[4], primera[5]
        cid = primera[6]
        if cid is None:
            self._csv("defunciones", did, registro, fecha, "CIE11", legacy, "", "", "",
                      "sin_codigo", "no_esta_en_sismai")
            contador["sin_codigo"] += 1
            return
        filas = []
        for r in grupo:
            if r[6] is None:
                continue
            filas.append({
                "orden": r[7], "causa1": r[8], "causa2": r[9],
                "causa3": r[10], "intervalo": r[11], "version": "CIE11",
            })
        # El CSV debe mostrar el código crudo que se leyó del legacy (el `INTERVALO` de la
        # fila `a`), no `cie10_legacy` de SISV: para 2022+ ese campo está vacío y el
        # revisor no tendría con qué comparar la propuesta.
        legacy = intervalo_fila_a(filas) or legacy
        basica, candidatos, texto = elegir_basica(
            filas, lambda cod: self._resolver(cod, "CIE11")
        )
        if basica is None:
            motivo = "sin_causa_basica" if candidatos else "sin_codigo_cie11"
            self._csv("defunciones", did, registro, fecha, "CIE11", legacy, "", "", "",
                      "sin_codigo", motivo, texto)
            contador["sin_codigo"] += 1
            return
        codigo_propuesto = basica.get("cluster") or basica["codigo"]
        if not self.rehacer and sug_codigo and sug_en:
            self._csv("defunciones", did, registro, fecha, "CIE11", legacy,
                      codigo_propuesto, basica["titulo"], basica["fuente"],
                      "ya_tenia", "", texto)
            contador["ya"] += 1
            return
        self._csv("defunciones", did, registro, fecha, "CIE11", legacy,
                  codigo_propuesto, basica["titulo"], basica["fuente"],
                  "sugerir", "", texto)
        contador["sugeridos"] += 1
        if not self.ejecutar:
            return
        detalle = {
            "texto": texto,
            "version": "CIE11",
            "origen": "LEGACY",
            "causa_basica": basica,
            "candidatos": candidatos[:8],
        }
        # Se guarda el cluster completo normalizado cuando existe (la codificadora lo
        # registró así; '/' y '&' son nomenclatura CIE-11). La confirmación resuelve el
        # tallo en el catálogo; el cluster queda visible en la sugerencia y en el detalle.
        self._guardar(Defuncion, did, {
            "sugerencia_codigo": codigo_propuesto,
            "sugerencia_titulo": (basica["titulo"] or "")[:500],
            "sugerencia_origen": "LEGACY",
            "sugerencia_json": detalle,
            "sugerencia_en": self.ahora,
        }, CAMPOS_SUGERENCIA)
        self._guardar_causa_sugerida(did, "CIE11", codigo_propuesto, basica, texto)

    def _defunciones_cie10(self, contador):
        limite = f"LIMIT {int(self.limite)}" if self.limite else ""
        sql = f"""
            SELECT d.id, d.registro_numero, d.fecha_evento, d.cie10_legacy,
                   d.sugerencia_codigo, d.sugerencia_en,
                   c."ID", c."HCAUSABASICA", cm."ORDENLISTA", cm."HCIE10",
                   cm."DESENFERMEDAD"
            FROM registros_defuncion d
            LEFT JOIN sismai."CERTIFICADO" c
              ON d.legacy_id ~ '^[0-9]+$'
             AND c."ID" = CASE WHEN d.legacy_id ~ '^[0-9]+$' THEN d.legacy_id::float END
            LEFT JOIN sismai."CAUSA_M" cm ON cm."HCERTIFICADO" = c."ID"
            WHERE d.codificacion_pendiente AND d.version_cie = 'CIE10'
              AND d.id IN (
                  SELECT id FROM registros_defuncion
                  WHERE codificacion_pendiente AND version_cie = 'CIE10'
                  ORDER BY id {limite}
              )
            ORDER BY d.id, cm."ORDENLISTA", cm."ID"
        """
        with connection.cursor() as cur:
            cur.execute(sql)
            for did, grupo in self._iter_grupos(cur):
                self._procesar_defuncion_cie10(did, grupo, contador)

    def _procesar_defuncion_cie10(self, did, grupo, contador):
        contador["vistos"] += 1
        primera = grupo[0]
        registro, fecha, legacy, sug_codigo, sug_en = primera[1], primera[2], primera[3], primera[4], primera[5]
        cid, causabasica = primera[6], primera[7]
        if cid is None:
            self._csv("defunciones", did, registro, fecha, "CIE10", legacy, "", "", "",
                      "sin_codigo", "no_esta_en_sismai")
            contador["sin_codigo"] += 1
            return
        texto = " | ".join(t for t in (r[10] for r in grupo) if t)
        codigos = []
        if causabasica is not None:
            codigo = self.legacy_cie10.get(int(causabasica))
            if codigo:
                codigos.append((codigo, "HCAUSABASICA"))
        for r in grupo:
            if r[9] is None:
                continue
            codigo = self.legacy_cie10.get(int(r[9]))
            if codigo:
                codigos.append((codigo, "CAUSA_M"))
        # Único y en orden: primero la causa básica, luego los antecedentes.
        vistos, fuentes = [], {}
        for codigo, fuente in codigos:
            if codigo not in fuentes:
                fuentes[codigo] = fuente
                vistos.append(codigo)
        if not vistos:
            self._csv("defunciones", did, registro, fecha, "CIE10", legacy, "", "", "",
                      "sin_codigo", "sin_codigo_cie10", texto)
            contador["sin_codigo"] += 1
            return
        basica = None
        for codigo in vistos:
            resuelto = self._resolver(codigo, "CIE10")
            if resuelto:
                basica = {"codigo": resuelto[0], "titulo": resuelto[1],
                          "fuente": fuentes[codigo], "legacy": codigo}
                break
        if basica is None:
            self._csv("defunciones", did, registro, fecha, "CIE10", vistos[0], "", "",
                      "sin_codigo", "codigo_no_en_catalogo", texto)
            contador["sin_codigo"] += 1
            return
        if not self.rehacer and sug_codigo and sug_en:
            self._csv("defunciones", did, registro, fecha, "CIE10", basica["legacy"],
                      basica["codigo"], basica["titulo"], basica["fuente"],
                      "ya_tenia", "", texto)
            contador["ya"] += 1
            return
        self._csv("defunciones", did, registro, fecha, "CIE10", basica["legacy"],
                  basica["codigo"], basica["titulo"], basica["fuente"],
                  "sugerir", "", texto)
        contador["sugeridos"] += 1
        if not self.ejecutar:
            return
        detalle = {
            "texto": texto,
            "version": "CIE10",
            "origen": "LEGACY",
            "causa_basica": basica,
            "candidatos": [
                {"codigo": c, "titulo": (self._resolver(c, "CIE10") or ("", ""))[1],
                 "fuente": fuentes[c], "version": "CIE10"}
                for c in vistos
            ],
        }
        campos = list(CAMPOS_SUGERENCIA)
        datos = {
            "sugerencia_codigo": basica["codigo"],
            "sugerencia_titulo": (basica["titulo"] or "")[:500],
            "sugerencia_origen": "LEGACY",
            "sugerencia_json": detalle,
            "sugerencia_en": self.ahora,
        }
        # Se preserva el código CIE-10 original (el que estaba en el legacy) sin
        # convertirlo en codificación confirmada.
        if legacy or vistos[0]:
            datos["cie10_legacy"] = (legacy or vistos[0])[:20]
            campos.append("cie10_legacy")
        self._guardar(Defuncion, did, datos, campos)
        self._guardar_causa_sugerida(did, "CIE10", basica.get("legacy") or basica["codigo"], basica, texto)

    def _guardar_causa_sugerida(self, defuncion_id, sistema, codigo_cluster, basica, texto):
        """Guarda/actualiza la fila de causa sugerida (I/a/1) sin confirmar."""
        from registros.models import DefuncionCausa
        if DefuncionCausa.objects.filter(defuncion_id=defuncion_id, es_causa_basica=True).exists():
            return
        cie10_id = cie11_id = None
        codigo_catalogo = basica.get("codigo_catalogo") or basica.get("codigo") or ""
        if sistema == "CIE11":
            obj = self._resolver(codigo_catalogo, "CIE11")
            if obj:
                from catalogos.models import CIE11
                cie11_id = CIE11.objects.filter(codigo=obj[0]).values_list("id", flat=True).first()
        else:
            obj = self._resolver(codigo_catalogo, "CIE10")
            if obj:
                from catalogos.models import CIE10
                cie10_id = CIE10.objects.filter(codigo=obj[0]).values_list("id", flat=True).first()
        DefuncionCausa.objects.update_or_create(
            defuncion_id=defuncion_id, parte="I", linea="a", orden_en_linea=1,
            defaults={
                "texto_medico": (texto or "")[:5000],
                "sistema_cie": sistema,
                "cie10_tallo_id": cie10_id,
                "cie11_tallo_id": cie11_id,
                "codigo_cluster": (codigo_cluster or "")[:120],
                "es_causa_basica": False,
                "origen_dato": "LEGACY",
            },
        )

    # ------------------------------------------------------------------
    # Fichas
    # ------------------------------------------------------------------
    def _fichas(self):
        contador = {"vistos": 0, "sugeridos": 0, "ya": 0, "sin_codigo": 0, "version": 0}
        self.stdout.write("\n=== fichas ===")
        renglones = {}
        with connection.cursor() as cur:
            for tabla in ("RENGLON_CASOSMM", "RENGLON_CASOSMI"):
                cur.execute(
                    f'SELECT "HCASOSMMI","HCAUSABAS_CIE10","HCAUSA_CIE10" '
                    f'FROM sismai."{tabla}"'
                )
                for caso, cb, causa in cur.fetchall():
                    if caso is None:
                        continue
                    renglones[str(int(caso))] = (cb, causa, tabla)
        qs = FichaVigilancia.objects.order_by("id")
        if self.limite:
            qs = qs[: self.limite]
        pendientes = []
        for ficha in qs.iterator(chunk_size=500):
            self._procesar_ficha(ficha, renglones, contador)
            if self.ejecutar and getattr(ficha, "_cambios", None):
                pendientes.append(ficha)
                if len(pendientes) >= 1000:
                    FichaVigilancia.objects.bulk_update(pendientes, CAMPOS_FICHA)
                    pendientes = []
        if pendientes:
            FichaVigilancia.objects.bulk_update(pendientes, CAMPOS_FICHA)
        return contador

    def _procesar_ficha(self, ficha, renglones, contador):
        contador["vistos"] += 1
        esperada = version_cie_por_fecha(ficha.fecha_evento)
        if ficha.version_cie != esperada:
            contador["version"] += 1
            ficha.version_cie = esperada
            ficha._cambios = True
        if ficha.legacy_tabla == "M_VIOLENTA":
            motivo = "sin_codigo_legacy"
            if self.marcar_violentas:
                ficha.codificacion_pendiente = True
                ficha._cambios = True
                motivo = "marcada_pendiente_sin_codigo"
            self._csv("fichas", ficha.id, ficha.codigo_notificacion, ficha.fecha_evento,
                      esperada, "", "", "", "", "sin_codigo", motivo, ficha.nota)
            contador["sin_codigo"] += 1
            return
        cb, causa, tabla_renglon = renglones.get(
            ficha.legacy_id, (None, None, "RENGLON_CASOSMM")
        )
        codigo_legacy = ""
        pk_codigo = None
        if cb is not None:
            codigo_legacy = self.legacy_cie10.get(int(cb), "")
            if codigo_legacy:
                pk_codigo = int(cb)
        if not codigo_legacy and causa is not None:
            codigo_legacy = self.legacy_cie10.get(int(causa), "")
            if codigo_legacy:
                pk_codigo = int(causa)
        if not codigo_legacy:
            if self.marcar_pendientes and esperada == "CIE11":
                ficha.codificacion_pendiente = True
                ficha._cambios = True
            self._csv("fichas", ficha.id, ficha.codigo_notificacion, ficha.fecha_evento,
                      esperada, "", "", "", "", "sin_codigo", "sin_renglon", ficha.nota)
            contador["sin_codigo"] += 1
            return
        # El código del renglón es CIE-10. Para eventos post-corte se propone su
        # equivalencia CIE-11; para los históricos se propone el propio CIE-10.
        descripcion_legacy = self.legacy_cie10_des.get(pk_codigo, "")
        texto = " | ".join(t for t in (
            f"{codigo_legacy} {descripcion_legacy}".strip(),
            ficha.nombre_evento,
            ficha.nota,
        ) if t)
        if esperada == "CIE10":
            resuelto = self._resolver(codigo_legacy, "CIE10")
            version_sug = "CIE10"
            fuente = f"{tabla_renglon}"
        else:
            c10_id = self.cie10_id.get(codigo_legacy.upper())
            equivalencia = self.mapeo.get(c10_id) if c10_id else None
            resuelto = (equivalencia[0], equivalencia[1]) if equivalencia else None
            version_sug = "CIE11"
            fuente = f"CROSSWALK-{equivalencia[2]}" if equivalencia else "SIN_MAPEO"
        if resuelto is None:
            motivo = "codigo_no_en_catalogo" if esperada == "CIE10" else "sin_mapeo_cie11"
            if self.marcar_pendientes and esperada == "CIE11":
                ficha.codificacion_pendiente = True
                ficha._cambios = True
            self._csv("fichas", ficha.id, ficha.codigo_notificacion, ficha.fecha_evento,
                      esperada, codigo_legacy, "", "", "", "sin_codigo", motivo, texto)
            contador["sin_codigo"] += 1
            return
        if not self.rehacer and ficha.sugerencia_codigo and ficha.sugerencia_en:
            self._csv("fichas", ficha.id, ficha.codigo_notificacion, ficha.fecha_evento,
                      esperada, codigo_legacy, resuelto[0], resuelto[1], fuente,
                      "ya_tenia", "", texto)
            contador["ya"] += 1
            return
        self._csv("fichas", ficha.id, ficha.codigo_notificacion, ficha.fecha_evento,
                  esperada, codigo_legacy, resuelto[0], resuelto[1], fuente,
                  "sugerir", "", texto)
        contador["sugeridos"] += 1
        if not self.ejecutar:
            return
        ficha.sugerencia_codigo = resuelto[0]
        ficha.sugerencia_titulo = (resuelto[1] or "")[:500]
        ficha.sugerencia_origen = "LEGACY"
        ficha.sugerencia_json = {
            "texto": texto,
            "version": version_sug,
            "origen": "LEGACY",
            "causa_basica": {
                "codigo": resuelto[0], "titulo": resuelto[1], "fuente": fuente,
            },
            "candidatos": [],
        }
        ficha.sugerencia_en = self.ahora
        ficha.cie10_legacy = codigo_legacy[:20]
        if self.marcar_pendientes:
            ficha.codificacion_pendiente = True
        ficha._cambios = True

    # ------------------------------------------------------------------
    # Utilidades
    # ------------------------------------------------------------------
    def _iter_grupos(self, cur):
        """Agrupa las filas del cursor por `d.id` sin cargar todo el resultado."""
        actual, filas, vistos = None, [], 0
        while True:
            lote = cur.fetchmany(5000)
            if not lote:
                break
            for row in lote:
                if row[0] != actual:
                    if actual is not None:
                        yield actual, filas
                        vistos += 1
                        if self.limite and vistos >= self.limite:
                            return
                    actual, filas = row[0], []
                filas.append(row)
        if actual is not None:
            yield actual, filas

    def _guardar(self, modelo, pk, datos, campos):
        obj = modelo(id=pk, **datos)
        modelo.objects.bulk_update([obj], campos)

    def _csv(self, modulo, id_, registro, fecha, version, legacy, propuesto, titulo,
             fuente, accion, motivo, texto=""):
        if not self.csv:
            return
        self.csv_escritor.writerow([
            modulo, id_, registro or "",
            fecha.isoformat() if hasattr(fecha, "isoformat") else (fecha or ""),
            version, legacy or "", propuesto or "", titulo or "", fuente or "",
            accion, motivo, (texto or "")[:300],
        ])
        self.csv_filas += 1
