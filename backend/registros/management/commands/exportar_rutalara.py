import datetime as dt
import io
import json
import os
import re
import zipfile

import psycopg

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from vigilancia.services import rango_anio_epidemiologico, semanas_en_anio

SPEC_JSON = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data", "rutarala_spec.json")

# `exp` escribe su log en el idioma del NLS_LANG del cliente: en la oficina el sobre
# sale en español («exportando la tabla … N filas exportadas»), no en inglés.
EXPORT_TABLE_RE = re.compile(r"(?:exporting table|exportando la tabla)\s+([A-Za-z0-9_\.]+)")
EXPORTED_ROWS_RE = re.compile(r"(\d+)\s+(?:rows? exported|filas? exportadas)")


def _sanear(valor) -> str:
    """Un `|` dentro de un texto partiría la línea del CSV (el separador es `|`
    y no hay escapado). La data legacy trae `|` sueltos en direcciones/causas
    (p. ej. `CAUSA2 = "|"` o `DIRECRESIDENCIA = "...4 N| 175"`): son artefactos
    de transcripción, no dato, así que se reemplazan por un espacio para que el
    CSV se pueda volver a cargar con SQL*Loader. Ver PENDIENTES.md §39.6.3."""
    return str(valor).replace("|", " ")


def _valor_csv(valor) -> str:
    """Formatea un valor de columna para el CSV pipe-delimited de SISV."""
    if valor is None:
        return ""
    if isinstance(valor, dt.datetime):
        return valor.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(valor, dt.date):
        return valor.isoformat()
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    return _sanear(valor)


def _linea_evento(tabla, evento, fecha, id_, status, ams) -> str:
    """Línea de `T_EVENTOS.csv` con las 6 columnas del DDL real de TEMP."""
    return "|".join((
        _sanear(tabla),
        _sanear(evento),
        _sanear(fecha),
        str(id_),
        _valor_csv(status),
        _valor_csv(ams),
    ))


def _sql_auditoria(columnas) -> str:
    """SELECT completo de T_AUDITORIA con el filtro del legacy (`cr_repli.sql`).

    El legacy copia todas las filas de SISMAI.SMP_JOB_HISTORY_U con STATUS nulo y
    año de FECHA_OPE >= 2019; no depende de eventos y viaja completa en cada sobre.
    """
    cols = ", ".join(f'"{c}"' for c in columnas)
    return (
        f'SELECT {cols} FROM sismai."SMP_JOB_HISTORY_U" '
        'WHERE "STATUS" IS NULL AND TO_CHAR("FECHA_OPE", \'YYYY\') >= \'2019\' '
        'ORDER BY "ID"'
    )


def _rango_semana(anio: int, semana: int) -> tuple[dt.date, dt.date]:
    """(inicio, fin+1) de la semana epidemiológica venezolana `semana` de `anio` (domingo→sábado).

    No es ISO: la semana 53 de 2025 es la del 28-12-2025 al 03-01-2026 y la 1 de 2026 arranca
    el 04-01-2026. La semana 53 solo existe en los años que tienen 53.
    """
    desde, hasta = rango_anio_epidemiologico(anio)
    if 1 <= semana <= semanas_en_anio(anio):
        return desde + dt.timedelta(days=7 * (semana - 1)), desde + dt.timedelta(days=7 * semana)
    raise CommandError(
        f"La semana {semana} no existe en {anio} (ese año tiene "
        f"{semanas_en_anio(anio)} semanas epidemiológicas)."
    )


def _extraer_conteos_referencia(ruta_zip: str) -> dict[str, int]:
    """Extrae {T_TABLA: filas} leyendo routlar1.log de un ZIP de referencia (envío real)."""
    nombre = os.path.basename(ruta_zip).lower()
    with zipfile.ZipFile(ruta_zip) as z:
        # rutlar1.log / routlar1.log (NLS variante) el que exista
        candidatos = [n for n in z.namelist() if "routlar1.log" in n.lower() or "rutlar1.log" in n.lower()]
        if not candidatos:
            raise CommandError(f"No se encontró routlar1.log dentro de {ruta_zip}.")
        log = z.read(candidatos[0]).decode("latin-1", errors="replace")
    conteos: dict[str, int] = {}
    tabla_actual = None
    for linea in log.splitlines():
        m = EXPORT_TABLE_RE.search(linea.rstrip())
        if m:
            tabla_actual = m.group(1).rsplit(".", 1)[-1]
            continue
        if tabla_actual:
            mf = EXPORTED_ROWS_RE.search(linea.rstrip())
            if mf:
                conteos[tabla_actual] = int(mf.group(1))
                tabla_actual = None
    if not conteos:
        raise CommandError(f"No se pudieron parsear conteos de {nombre}.")
    return conteos


class Command(BaseCommand):
    help = (
        "Genera el sobre semanal de rutas (esquema TEMP.T_*) desde la BD local replicando el contrato "
        "del ruteo Oracle: viaja el ESTADO CONSOLIDADO ACTUAL de toda fila cuyo último evento en "
        "EVENTOS_SINC dentro de la ventana es INSERT(1) o UPDATE(2). Las filas con último evento "
        "DELETE(3) no viajan. Fuente de eventos: sismai.EVENTOS (espejo). "
        "Salida: ZIP con CSV por tabla T_*, T_EVENTOS.csv (6 columnas, incluidas STATUS/AMS) "
        "y resumen de conteos estilo replLAR1.log. "
        "Referencia del contrato: enviados/routlar1_482026_1526.ZIP (04/08/2026 = SE-31, la semana del 02 al 08/08) y legancy/analisis/schema_routlar1.sql."
    )

    def add_arguments(self, parser):
        parser.add_argument("--semana", help="Semana epidemiológica AAAA-N (ej. 2026-31; domingo→sábado, no ISO).")
        parser.add_argument("--desde", help="Inicio ventana YYYY-MM-DD (inclusive).")
        parser.add_argument("--hasta", help="Fin ventana YYYY-MM-DD (exclusivo).")
        parser.add_argument("--eventos", default="sismai.EVENTOS", help="Tabla origen de eventos (sismai.EVENTOS).")
        parser.add_argument("--salida", default="enviados", help="Directorio de salida del ZIP.")
        parser.add_argument("--comparar", help="ZIP de referencia (envío real) cuyo routlar1.log validar.")
        parser.add_argument(
            "--solo-eventos", action="store_true",
            help="Solo emite T_EVENTOS.csv (sin materializar el resto de las tablas T_*).",
        )

    def handle(self, *args, **opts):
        if (opts["desde"] or opts["hasta"]) and opts["semana"]:
            raise CommandError("Indique --semana O --desde/--hasta, no ambos.")
        if opts["semana"]:
            try:
                anio, semana = (int(x) for x in opts["semana"].split("-"))
            except (ValueError, TypeError):
                raise CommandError("Formato de --semana inválido: use AAAA-N (ej. 2026-31).")
            desde, hasta = _rango_semana(anio, semana)
            # Sin "/" ni separadores: la etiqueta termina en el nombre del archivo.
            etiqueta = f"{anio}SE{semana}"
        elif opts["desde"] and opts["hasta"]:
            desde = dt.date.fromisoformat(opts["desde"])
            hasta = dt.date.fromisoformat(opts["hasta"])
            etiqueta = f"{desde}->{hasta}"
        elif opts["desde"] or opts["hasta"]:
            raise CommandError("--desde y --hasta deben indicarse juntos.")
        else:
            desde = hasta = None
            etiqueta = "full"
        if desde and hasta <= desde:
            raise CommandError("--hasta debe ser posterior a --desde.")

        with open(SPEC_JSON, encoding="utf-8") as f:
            spec = json.load(f)
        mapeo = spec["mapeo"]
        columnas = spec["columnas"]

        db = settings.DATABASES["default"]
        conn = psycopg.connect(
            host=db.get("HOST", "127.0.0.1"),
            port=db.get("PORT", 5432),
            dbname=db.get("NAME"),
            user=db.get("USER"),
            password=db.get("PASSWORD"),
        )

        schema, tabla = opts["eventos"].split(".")
        if opts["desde"] or opts["semana"]:
            sql_ev = (
                f'SELECT "FECHA", "TABLA", "EVENTO", "ID", "STATUS", "AMS" FROM {schema}."{tabla}" '
                f'WHERE "FECHA" >= %s AND "FECHA" < %s ORDER BY "TABLA", "ID", "FECHA" DESC'
            )
            params = (desde, hasta)
            self.stdout.write(f"Leyendo cola de eventos {opts['eventos']} [{desde} → {hasta}) …")
        else:
            sql_ev = (
                f'SELECT "FECHA", "TABLA", "EVENTO", "ID", "STATUS", "AMS" FROM {schema}."{tabla}" '
                f'ORDER BY "TABLA", "ID", "FECHA" DESC'
            )
            params = ()
            self.stdout.write(f"Leyendo cola de eventos completa {opts['eventos']} …")
        ultimo_evento = {}
        fechas = {}
        eventos_completos = []
        with conn.cursor() as cur:
            cur.execute(sql_ev, params)
            for fecha, t, e, i, status, ams in cur:
                eventos_completos.append((t, e, fecha, int(i), status, ams))
                key = (t, int(i))
                if key not in ultimo_evento:
                    ultimo_evento[key] = e
                    fechas[key] = fecha
        self.stdout.write(f"  eventos leídos:  {len(eventos_completos)} eventos / {len(ultimo_evento)} filas candidatas")

        viajan = {(t, i): e for (t, i), e in ultimo_evento.items() if e in ("1", "2")}
        self.stdout.write(f"  filas que viajan (último evento INSERT/UPDATE): {len(viajan)}")

        por_tabla = {}
        for (t, i) in viajan:
            por_tabla.setdefault(t, []).append(i)
        for t, lista in por_tabla.items():
            por_tabla[t] = sorted(set(lista))

        os.makedirs(opts["salida"], exist_ok=True)
        nombre_zip = f"generado_{dt.date.today():%Y%m%d}_{etiqueta}.zip"
        ruta_zip = os.path.join(opts["salida"], nombre_zip)
        conteos = {}
        with zipfile.ZipFile(ruta_zip, "w", zipfile.ZIP_DEFLATED) as z:
            tev_filas = sorted(
                (
                    (t, e, fecha.isoformat(sep=" "), i, status, ams)
                    for t, e, fecha, i, status, ams in eventos_completos
                ),
                key=lambda r: (r[0], r[2], r[3]),
            )
            z.writestr(
                "T_EVENTOS.csv",
                "\n".join(_linea_evento(*fila) for fila in tev_filas) + "\n",
            )
            conteos["T_EVENTOS"] = len(tev_filas)

            if not opts["solo_eventos"]:
                for destino, cols in sorted(columnas.items()):
                    if destino == "T_EVENTOS":
                        continue
                    if destino == "T_AUDITORIA":
                        try:
                            with conn.cursor() as cur:
                                cur.execute(_sql_auditoria(cols))
                                lineas = [
                                    "|".join(_valor_csv(v) for v in row) for row in cur
                                ]
                        except psycopg.Error as exc:
                            raise CommandError(
                                "No se pudo leer sismai.\"SMP_JOB_HISTORY_U\" para "
                                f"T_AUDITORIA ({exc}). Aplique "
                                "migracion/espejo_agregar_smp_job_history_u.sql y "
                                "refresque el espejo."
                            ) from exc
                        conteos[destino] = len(lineas)
                        self.stdout.write(
                            f"  {destino}: {len(lineas)} filas desde "
                            "sismai.SMP_JOB_HISTORY_U (STATUS IS NULL, año >= 2019)"
                        )
                        z.writestr(
                            f"{destino}.csv",
                            "|".join(cols) + "\n" + "\n".join(lineas) + "\n",
                        )
                        continue
                    fuente = None
                    for tabla_evento, (src, dst) in mapeo.items():
                        if dst == destino:
                            fuente = (tabla_evento, src)
                            break
                    if fuente is None or not cols:
                        conteos[destino] = 0
                        cabecera = "|".join(cols) + "\n" if cols else "\n"
                        z.writestr(f"{destino}.csv", cabecera)
                        continue
                    tabla_evento, src = fuente
                    ids = por_tabla.get(tabla_evento, [])
                    if not ids:
                        conteos[destino] = 0
                        z.writestr(f"{destino}.csv", "|".join(cols) + "\n")
                        continue
                    cols_sql = ", ".join(f'"{c}"' for c in cols)
                    sql = (
                        f'SELECT {cols_sql} FROM sismai."{src}" '
                        f'WHERE "ID" = ANY(%s::double precision[]) ORDER BY "ID"'
                    )
                    lineas = []
                    with conn.cursor() as cur:
                        cur.execute(sql, (ids,))
                        for row in cur:
                            lineas.append("|".join(_valor_csv(v) for v in row))
                    conteos[destino] = len(lineas)
                    self.stdout.write(f"  {destino}: {len(lineas)} filas desde {src}")
                    z.writestr(f"{destino}.csv", "|".join(cols) + "\n" + "\n".join(lineas) + "\n")

        resumen = "\n".join(
            f"{t}: {conteos.get(t, 0)} filas" for t in sorted(columnas) if t != "T_EVENTOS"
        )
        ruta_conteos = os.path.join(opts["salida"], nombre_zip.replace(".zip", "_conteos.txt"))
        with open(ruta_conteos, "w", encoding="utf-8") as f:
            f.write(resumen + "\n")

        self.stdout.write(self.style.SUCCESS(f"Generado {ruta_zip} ({len(viajan)} filas viajeras)."))
        self.stdout.write(self.style.NOTICE(f"Conteos por tabla: {ruta_conteos}"))

        if opts["comparar"]:
            ref = _extraer_conteos_referencia(opts["comparar"])
            dims = set(ref) | set(conteos)
            diffs = []
            ok = True
            for t in sorted(dims):
                r = ref.get(t, 0)
                g = conteos.get(t, 0)
                estado = "OK" if r == g else "DIF"
                if estado == "DIF":
                    ok = False
                    diffs.append(t)
                self.stdout.write(f"  [{estado}] {t}: referencia {r} / generado {g}")
            self.stdout.write("")
            self.stdout.write(
                self.style.ERROR("COMPARACIÓN CON DIFERENCIAS: " + ", ".join(diffs))
                if diffs
                else self.style.SUCCESS("COMPARACIÓN EXACTA CONTRA EL ENVÍO REAL")
            )
        conn.close()