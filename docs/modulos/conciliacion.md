# Módulo `conciliacion`

Auditoría del crudo legacy contra SISV. Es app propia: **no altera** `vigilancia` ni `registros`.

## ENO (SIS-04/EPI-12)

- Modelos `ConciliacionENO` (año, semana, tipo, organización, enfermedad legacy, crudo/SISV/
  diferencia, estado, resolución) y `ConciliacionENOCentro` (detalle por establecimiento legacy +
  `legado_documento` + `transcrito_por`).
- Comando `manage.py conciliar_eno --desde 2009 [--anio N] [--ejecutar] [--csv ruta]
  [--todo-pais] [--limite N]`.
- **Resultado 2009–2026: `diferencia = 0` en los 18 años.** 530.827 filas, 615.135 detalles,
  8.740.569 casos en 270 organizaciones. El ETL `importar_legacy_vigilancia` es fiel.
- Lo que queda fuera, **por diseño**: 31.534 filas pseudo-TOTAL (33.375.675 casos) y 16.658 filas
  de 34 enfermedades sin equivalente ENO (603.625 casos; legacy 1126717818 «TOTAL DE PACIENTES
  ATENDIDOS» y 1126717832 «TOTAL DE PACIENTES HOSPITALIZADOS»). En 2026 el 98 % de lo no conciliado
  es el código 041 «SÍNDROME VIRAL (B34)».
- **Pseudo-TOTAL ≠ enfermedad.** `es_pseudo_total()` detecta nombres que empiezan por TOTAL;
  `1126717832` **sí** tiene equivalente (se conserva) y `1126717818` no (se excluye).
- 16.748 filas / 1.824.303 casos cuadran contra `LEGACY-LARA` («Legacy regional (histórico)»): 263
  establecimientos legacy sin organización propia. **Cifra correcta, centro perdido**; el detalle
  los conserva con `colision=si`.
- **Atribución de transcripción:** `HISTDOC.INSTANCIA` es la estación de trabajo, no una cuenta
  (`USUARIO` vacío en las 58.596 filas). Solo registra `EVENTO='Creado'` y arranca el 05/08/2019:
  atribución completa desde 2020, parcial en 2019 y **ninguna antes**.
- `--csv` respeta `--anio`/`--desde` y escribe además `<ruta>_centros.csv` con el detalle y la
  estación.

## Neonatal

- Modelo `ConciliacionNeonatal` (migración `0003`), grano **(año, semana, organización)**.
- Lado legacy = `sismai."CASOS_MMI"` (10.754 casos 2009–2026): neonatos por edad en **horas**
  (≤720) o **días ≤30**, centro desde `HDOCUMENTO` → `DOCUMENTO.HORIGEN`.
- Lado SISV = `Defuncion` con **la edad declarada** (`edad`/`edad_unidad`) y las fechas solo como
  respaldo, 0-30 días, con la misma regla que el tablero (`registros.services.dias_de_vida`).
- Comando `manage.py conciliar_neonatal` (dry-run, `--csv` con BOM). 10 pruebas.
- ⚠ **`DOCUMENTO."PERIODO"` NO es una semana**: es un número de formulario del centro y sus rangos
  se solapan (en 2019 el periodo 29 va del 2 de enero al 12 de septiembre; 20.446 pares solapados).
  La semana se calcula en cada lado desde la fecha real con `vigilancia.services.semana_epidemiologica`.
- ⚠ **`DOCUMENTO."TIPO"` = 23** en los 10.754 documentos MMI, no 1 (1 = ENO de mortalidad,
  `RENGLONTELE`). Filtrar por 1 deja el legacy vacío en silencio.
- **Resultado:** coinciden casi exacto en 2023-2026 (2023 +2 %, 2024 +1 %, 2025 -1 %, 2026 +7 %),
  lo que valida la regla de 0-30 días y el importador. 2009-2018 sale -10 % a -30 % (el formulario
  MMI se rellenaba menos que el certificado). Solo 2019-2020 se invierte (+53 % y +1464 %) por la
  caída de captura.

## Materna

- Modelo `ConciliacionMaterna` (migración `0004`), grano **(año, semana, organización)**.
- Lado legacy = `RENGLON_CASOSMM` enlazado a `CASOS_MMI` por `HCASOSMMI` (748 de 749 enlazan;
  `count(DISTINCT "HCASOSMMI")` porque el grano es (persona, causa)).
- Lado SISV = `Defuncion` con `embarazo_o_puerperio`.
- Comando `manage.py conciliar_mm` (dry-run, `--csv` con BOM). 8 pruebas.
- **Resultado 2009–2026:** 748 del registro contra **191 certificados** (post-`corregir_mm_legacy`,
  1+2). 88 CUADRA / 31 DIFERENCIA / 406 solo en el registro / **42 solo en el certificado**.
  Ninguna fuente es completa; el indicador es el del registro.
- Los certificados **sin organización no se filtran**: van al agregado (si se filtraran, se daría
  un falso «el certificado no registró ninguna muerte materna»).
- `DOCUMENTO."TIPO"` = 23 aquí también.

## Cómo correr

Siempre dry-run primero; `--ejecutar` para aplicar; `--csv` para el acta. Los resultados se archivan
en `auditoria/` (ignorada por git).

## Pruebas

`conciliacion/tests.py` (34): ENO 16, neonatal 10, materna 8.
