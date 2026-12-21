#!/usr/bin/env python3
"""Extrae el contenido de las T_* del sobre real (esquema ENVxx del Oracle local) a CSV
pipe-delimited con las fechas en formato ISO, para compararlo campo a campo con lo que
genera SISV. Salida: /tmp/opencode/iso_<OWNER>_<TABLA>.csv

Uso: python3 extraer_contenido_iso.py ENV14
Genera /tmp/opencode/extra_iso_<OWNER>.sql, que hay que ejecutar con sqlplus en el
contenedor y luego copiar los CSV.
"""
import json
import sys

SPEC = "backend/registros/data/rutarala_spec.json"

# Columnas de tipo DATE del legado (se emiten con TO_CHAR ISO). La lista cubre
# todas las columnas DATE de las tablas del spec/esquema real.
FECHAS = {
    "FECHA", "FECHAABUSO", "FECHACERTIFICADO", "FECHACONIZACION", "FECHACREACION",
    "FECHACRIOCIRUGIA", "FECHADEFUNCION", "FECHADOC", "FECHAEGRESO",
    "FECHAELABORACION", "FECHAEVOLUCION", "FECHAEXPE", "FECHAFIN",
    "FECHAHISTRADICAL", "FECHAHISTTOTAL", "FECHAINICIO", "FECHAINICIOTRA",
    "FECHALECTURA", "FECHAMUESTRA", "FECHANACIMIENTO", "FECHANOTIFICACION",
    "FECHAOCURRENCIA", "FECHAOPERACION", "FECHAPERMISO", "FECHARADIOTERAPIA",
    "FECHAREGCIVIL", "FECHAREGISTRO", "FECHAREINGRESO", "FECHAREPARA",
    "FECHARESULTADO", "FECHARESULTADOSERO", "FECHATRA", "FECHATRANSFERENCIA",
    "FECHAULTREGLA", "FECHA_ANALISIS", "FECHA_ANULADO", "FECHA_INGRESO",
    "FECHA_INTERV", "FECHA_M", "FECHA_MV", "FECHA_N", "FECHA_OC", "FECHA_OPE",
    "FECHA_OPERACION", "FECHA_RESULT", "FECHA_RESULT_SEG", "FECHA_SALIDA",
    "FECHA_SEG", "FECHA_TOMA", "FECHA_TRANF", "FECH_INIT_FIEBRE", "FEC_CREA",
    "FEC_ENT", "MESBIOPSIA", "MESCITOLOGIA", "PFECHANACIMIENTO",
}


def _partir_select(expresiones, resto, limite=1800):
    """Parte un SELECT largo en varias líneas para respetar el límite de
    SQL*Plus (SP2-0027: >2499 caracteres). Los cortes van antes de ``||``."""
    lineas, actual = [], "SELECT " + expresiones[0]
    for expr in expresiones[1:]:
        sufijo = "||'|'||" + expr
        if len(actual) + len(sufijo) > limite:
            lineas.append(actual + " ||")
            actual = "'|'||" + expr
        else:
            actual += sufijo
    lineas.append(actual + resto)
    return lineas


def main():
    owner = sys.argv[1]
    columnas = json.load(open(SPEC))["columnas"]
    sql = ["SET PAGES 0 FEED OFF LINES 32767 TRIMSPOOL ON"]
    for t, cols in sorted(columnas.items()):
        if t == "T_EVENTOS":
            continue  # T_EVENTOS no está en el spec
        partes = [
            f"NVL(TO_CHAR(\"{c}\",'YYYY-MM-DD HH24:MI:SS'),'')" if c in FECHAS
            else f"NVL(TO_CHAR(\"{c}\"),'')"
            for c in cols
        ]
        sql.append(f"SPOOL /tmp/iso_{owner}_{t}.csv")
        sql.extend(_partir_select(
            partes,
            f' FROM {owner}."{t}" ORDER BY "ID";',
        ))
        sql.append("SPOOL OFF")
    sql.append("EXIT")
    ruta = f"/tmp/opencode/extra_iso_{owner}.sql"
    open(ruta, "w").write("\n".join(sql) + "\n")
    print(f"escrito {ruta} — ejecutar con sqlplus y copiar /tmp/iso_{owner}_*.csv")


if __name__ == "__main__":
    main()
