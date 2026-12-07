#!/usr/bin/env python3
"""Arma el paquete de revisión del dry-run de `importar_codificacion_legacy` (§52).

Lee los CSV que genera el comando (`defunciones.csv` y `fichas.csv`, uno por modelo) y
deja en el mismo directorio:

- `sugerencias.csv` / `sin_codigo.csv`: solo las filas con propuesta / sin código.
- `codificacion_legacy_revision.xlsx`: hojas Defunciones, Fichas y Muestra (30 filas por
  grupo, para revisar rápido) con columnas `Revisado` y `Observación`.
- `resumen.md`: conteos y qué mirar.

Este script **no toca la base**: solo lee los CSV del dry-run. Se versiona para que el
paquete se pueda regenerar tal cual (la primera versión se armó a mano y no se pudo
repetir).

Uso::

    .venv/bin/python migracion/generar_paquete_codificacion.py auditoria/<carpeta>

"""

import csv
import sys
from collections import Counter, OrderedDict
from pathlib import Path

CABECERA = [
    "Módulo", "ID", "Registro", "Fecha", "Versión", "Código legacy",
    "Código propuesto", "Título", "Fuente", "Acción", "Motivo", "Texto de la causa",
    "Revisado", "Observación",
]
CAMPOS = [
    "modulo", "id", "registro", "fecha", "version", "codigo_legacy",
    "codigo_propuesto", "titulo", "fuente", "accion", "motivo", "texto",
]
MUESTRA_POR_GRUPO = 30


def leer(ruta):
    with open(ruta, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def escribir_csv(ruta, filas):
    with open(ruta, "w", encoding="utf-8-sig", newline="") as fh:
        escritor = csv.DictWriter(fh, fieldnames=CAMPOS)
        escritor.writeheader()
        escritor.writerows(filas)


def muestra(filas):
    """Hasta N filas por (módulo, acción, fuente/motivo), en orden de id.

    Es una muestra **estratificada**, no aleatoria: garantiza ver todas las fuentes y
    todos los motivos de "sin código", que es donde están los casos límite.
    """
    grupos = OrderedDict()
    for fila in sorted(filas, key=lambda f: (f["modulo"], f["accion"], f["id"])):
        clave = (fila["modulo"], fila["accion"], fila["fuente"] or fila["motivo"])
        grupos.setdefault(clave, []).append(fila)
    salida = []
    for clave, filas_grupo in grupos.items():
        salida.extend(filas_grupo[:MUESTRA_POR_GRUPO])
    return salida


def resumen(filas):
    por_modelo = OrderedDict()
    for fila in filas:
        clave = (fila["version"], fila["accion"], fila["motivo"] or fila["fuente"])
        por_modelo.setdefault(fila["modulo"], Counter())[clave] += 1
    return por_modelo


def escribir_hoja(wb, titulo, filas, con_borde=True):
    from openpyxl.styles import Alignment, Font, PatternFill

    hoja = wb.create_sheet(titulo)
    hoja.append(CABECERA)
    for celda in hoja[1]:
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor="305496")
        celda.alignment = Alignment(vertical="center", wrap_text=True)
    for fila in filas:
        hoja.append([fila[campo] for campo in CAMPOS] + ["", ""])
    hoja.freeze_panes = "A2"
    hoja.auto_filter.ref = hoja.dimensions
    anchos = {"A": 11, "B": 8, "C": 20, "D": 11, "E": 8, "F": 16, "G": 16,
              "H": 48, "I": 18, "J": 11, "K": 20, "L": 70, "M": 10, "N": 30}
    for columna, ancho in anchos.items():
        hoja.column_dimensions[columna].width = ancho
    return hoja


def escribir_xlsx(ruta, defunciones, fichas, muestra_filas, conteos):
    from openpyxl import Workbook
    from openpyxl.styles import Font

    wb = Workbook()
    hoja = wb.active
    hoja.title = "Resumen"
    hoja["A1"] = "Codificación legacy: listado para revisar"
    hoja["A1"].font = Font(bold=True, size=14)
    fila = 3
    for modulo, contador in conteos.items():
        hoja.cell(row=fila, column=1, value=modulo.capitalize()).font = Font(bold=True)
        fila += 1
        hoja.cell(row=fila, column=1, value="Versión")
        hoja.cell(row=fila, column=2, value="Acción")
        hoja.cell(row=fila, column=3, value="Motivo / fuente")
        hoja.cell(row=fila, column=4, value="Casos")
        for celda in ("A", "B", "C", "D"):
            hoja[f"{celda}{fila}"].font = Font(bold=True)
        fila += 1
        for (version, accion, motivo), total in sorted(contador.items()):
            hoja.cell(row=fila, column=1, value=version)
            hoja.cell(row=fila, column=2, value=accion)
            hoja.cell(row=fila, column=3, value=motivo)
            hoja.cell(row=fila, column=4, value=total)
            fila += 1
        fila += 1
    hoja.column_dimensions["A"].width = 12
    hoja.column_dimensions["B"].width = 14
    hoja.column_dimensions["C"].width = 28
    hoja.column_dimensions["D"].width = 10

    escribir_hoja(wb, "Defunciones", defunciones)
    escribir_hoja(wb, "Fichas", fichas)
    escribir_hoja(wb, "Muestra", muestra_filas)
    wb.save(ruta)


def escribir_resumen(ruta, conteos, totales):
    lineas = [
        "# Codificación legacy: listado para revisar",
        "",
        "Dry-run, **sin aplicar nada**. La confirmación sigue siendo humana.",
        "",
        "## Archivos",
        "",
        "- `codificacion_legacy_revision.xlsx`: hojas `Defunciones`, `Fichas` y `Muestra`,",
        "  con filtros y columnas `Revisado` / `Observación`.",
        "- `sugerencias.csv`: solo las filas con propuesta.",
        "- `sin_codigo.csv`: las que quedan para codificación manual.",
        "- `defunciones.csv` y `fichas.csv`: los CSV completos del dry-run.",
        "- `defunciones.log` y `fichas.log`: salida del comando.",
        "",
        "## Conteos",
        "",
    ]
    for modulo, contador in conteos.items():
        lineas += [
            f"### {modulo.capitalize()} ({totales[modulo]})",
            "",
            "| Versión | Acción | Motivo / fuente | Casos |",
            "|---|---|---|---|",
        ]
        for (version, accion, motivo), total in sorted(contador.items()):
            lineas.append(f"| {version} | {accion} | {motivo} | {total} |")
        lineas.append("")
    lineas += [
        "## Qué mirar",
        "",
        "- **sugerir**: comparar `Código legacy` con `Código propuesto` y `Título` con el",
        "  texto de la causa. En defunciones el legacy escribe la causa básica en el",
        "  `INTERVALO` de la fila `a`, a veces compuesta (`5A11/BD54`: el primero es la",
        "  básica); en fichas, en el renglón MM/MI.",
        "- **sin_causa_basica**: el certificado tiene causas codificadas pero no una",
        "  básica resoluble; no se propone nada para no inventarla.",
        "- **sin_mapeo_cie11** (fichas post-2022): el CIE-10 del renglón no tiene",
        "  equivalencia en el cross-walk; quedan para codificación manual.",
        "- **no_esta_en_sismai**: certificados de `lara_2019_2020` que no están en el",
        "  espejo.",
        "- **sin_codigo_legacy**: fichas de muerte violenta; el legacy no las codifica.",
        "",
        "Marque `Revisado`/`Observación` en el XLSX. Las correcciones se incorporan antes",
        "de correr `--ejecutar`, que solo guarda `sugerencia_*` (no confirma).",
        "",
    ]
    Path(ruta).write_text("\n".join(lineas), encoding="utf-8")


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    carpeta = Path(sys.argv[1])
    defunciones = leer(carpeta / "defunciones.csv")
    fichas = leer(carpeta / "fichas.csv")
    todas = defunciones + fichas

    escribir_csv(carpeta / "sugerencias.csv",
                 [f for f in todas if f["accion"] == "sugerir"])
    escribir_csv(carpeta / "sin_codigo.csv",
                 [f for f in todas if f["accion"] == "sin_codigo"])

    conteos = resumen(todas)
    totales = {"defunciones": len(defunciones), "fichas": len(fichas)}
    escribir_xlsx(carpeta / "codificacion_legacy_revision.xlsx",
                  defunciones, fichas, muestra(todas), conteos)
    escribir_resumen(carpeta / "resumen.md", conteos, totales)

    print(f"paquete en {carpeta}")
    for modulo, contador in conteos.items():
        print(f"  {modulo}: {sum(contador.values())} filas")
    print(f"  muestra: {len(muestra(todas))} filas")
    print(f"  sugerencias: {sum(1 for f in todas if f['accion'] == 'sugerir')}")
    print(f"  sin código: {sum(1 for f in todas if f['accion'] == 'sin_codigo')}")


if __name__ == "__main__":
    main()
