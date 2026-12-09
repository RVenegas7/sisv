# Definiciones de datos (no cambiar sin decisión explícita)

Estas reglas están implementadas en código y en reportes. Cambiarlas cambia cifras oficiales.

## Muerte materna (MM)

- **Fuente del indicador:** `sismai."RENGLON_CASOSMM"` enlazado a `CASOS_MMI` por `HCASOSMMI`
  (registro de investigación, caso por caso). No es la CIE ni el certificado.
- `Defuncion.embarazo_o_puerperio` (`CERTIFICADO.HPRESENCIAEMBARAZO` 1=embarazo, 2=puerperio) es un
  **aviso opcional** que subcuenta: 191 certificados frente a 748 del registro (2009–2026). Se
  conserva y se reporta como `mm_certificadas`, pero **no manda**.
- **Muertes violentas:** todas las fichas `LEGACY-VIOLENTA` del registro legacy (12.409, 87 %
  hombres), no solo mujeres ni edad fértil; se muestran aparte y se suman como «MM + violentas». El
  legacy dejó de alimentarlas el 26/01/2022.

## Neonatal (MN) e infantil (MI)

- **MN:** defunción de **0 a 30 días inclusive**. A los 31 días ya no es neonatal. (Era 0-27 hasta
  el 23/10/2026; la oficina confirmó 0-30.)
- **MI:** menor de 1 año (0–364 días), con desglose **neonatal** (0–30) y **post-neonatal** (31–364).
- **La edad declarada manda:** `edad`/`edad_unidad` del certificado (`A/M/D/H`; `HORAS` desde la
  migración `0013`) salen del ETL de `CERTIFICADO."EDAD"`/`"TIPOEDAD"` y del backfill
  `completar_edad_defuncion`. `fecha_nacimiento` es solo respaldo: hay certificados con la fecha mal
  (el 4957244, 20 minutos de vida, la trae un año antes y se mostraba como «1 año»).
- Regla compartida entre tablero y conciliación: `registros.services.dias_de_vida`.

## Muerte fetal (mortinato)

- **`CERTIFICADO."MFETAL"=1` → `Defuncion.es_muerte_fetal`** (importador y backfill
  `marcar_muertes_fetales`, en `etl_comandos.sh`). Son 3.348 en el espejo (128 en 2026).
- **No es neonatal ni infantil:** el certificado fetal no trae `EDAD` ni `FECHA_N` y no genera
  `Nacimiento`, así que antes quedaba fuera de todas las columnas del anexo semanal.
- En el **anexo MMI** se cuenta como **nacido muerto** (además de `Nacimiento.nacido_vivo=False`) y
  se lista en `detalle_fetal`, sin pasar por las columnas neonatales.

## Semana epidemiológica

- Va de **domingo a sábado**; el número **no coincide con el ISO** que usa el central.
- 2025 tiene **53** semanas; 2026 tiene **52**.
- El filtro por año es un **rango de fechas** (`registros/views.py::_filtro_anio`), no
  `fecha_evento__year`. `exportar_rutalara --semana` acepta `AAAA-N`.
- En los reportes mensuales, la semana **se recorta al mes**: cada mes lista las semanas que lo
  tocan y cada fila cuenta solo los días de ese mes (por eso la suma de semanas es exactamente el
  total del mes, que es por fecha del caso; un caso de la frontera no se cuenta dos veces).
- `vigilancia.services.semana_epidemiologica` y `rango_semana` son las funciones de referencia.

## Cobertura y datos incompletos

- El tablero avisa con un banner cuando hay atraso o meses degradados. **El mes en curso nunca se
  marca** (a mitad de mes siempre está a medias).
- `meses_sin_datos` es código muerto en la práctica: entre 2009-01 y 2026-08 no hay ningún mes con
  cero filas.
- **Mes degradado:** queda por debajo de `factor_mes_degradado` (0,40) × la mediana de los últimos
  `min_meses_historia` (12) meses normales, anclada al último nivel sano. Se puede desactivar y solo
  reporta el año que se mira.

## Conciliación

- **MM:** las dos fuentes no son la misma definición; la diferencia es el resultado. Ninguna es
  completa.
- **Neonatal:** el lado legacy usa edad en horas (≤720) o días ≤30; el lado SISV usa la edad
  declarada. Los dos coinciden en 2023–2026.
- **ENO:** `diferencia = 0` en 2009–2026. Lo excluido son pseudo-TOTAL y enfermedades sin equivalente
  ENO, por diseño.
- `HISTDOC.INSTANCIA` es la estación de trabajo, no la persona: no hay atribución antes de
  agosto de 2019 y no se inventa.

## Reglas del certificado

- **Nada nuevo del EV-14/EV-25 es obligatorio**; el certificado mínimo se sigue creando.
- `embarazo_o_puerperio` no se toca (lo leen el tablero y `conciliar_mm`).
- La data histórica CIE-10 se preserva intacta según el año del registro (corte `2022-01-01`).
- El **número impreso** es la referencia visible y la que cruza el despacho; el `registro_numero`
  legacy es la PK de Oracle.

## Codificación CIE-11 dentro del legacy (verificado 06/12/2026)

El legacy **no tiene catálogo ni campo CIE-11**. Por acuerdo con el nivel central la oficina codifica
la CIE-11 **en los mismos campos de texto de las causas**: `sismai.CAUSA_MMEDICO.CAUSA2` y `CAUSA3`
(la `CAUSA1` sigue siendo la descripción; a veces el código queda pegado al final del texto). El
catálogo `sismai.CIE10` sigue siendo solo CIE-10 y `CERTIFICADO.HCAUSABASICA` deja de llenarse para
2022 en adelante. La **fecha de implementación es enero de 2022** (primer certificado codificado
`2022-01`; solo 3 casos sueltos en nov-dic 2021; coincide con `fecha_corte_cie11 = 2022-01-01`).

**Cómo se escribe el código** (y qué hay que normalizar al importar):

| Forma en el legacy | Significado | Apariciones |
|---|---|---|
| `5C70 0` / `8B00 Z` | el punto se tecleó como espacio → `5C70.0`, `8B00.Z` | 101.336 |
| `2B70Z` | código exacto | 70.846 |
| `CB410Z`, `5C700` | punto perdido → `CB41.0Z`, `5C70.0` | 795 |
| `1G4I`, `8BIZ`, `BA0O` | confusión O/0, I/1, S/5 | 2.769 |
| `8B00 Z/8B22 Y`, `3A9Z&XS25` | postcoordinación CIE-11 (`/` = con, `&` = extensión): válida, no es error | — |
| `1 MES`, `2 AÑOS`, `MH16`, `8E4Y`, `6A90` | no resuelven contra el catálogo cargado | 3.201 (2,0 %) |

**Validación contra `catalogos_cie11`** (37.211 registros, release 2026-01): **97,5 %** de los valores
resuelven (33,5 % exactos, 62,3 % con normalización punto/espacio, 1,7 % corrigiendo tecleo); 2,0 %
no resuelven y 0,1 % son códigos CIE-10 sueltos. De los que no resuelven, `MH16` (513 veces) es el más
frecuente: hay que confirmar si es de una MMS más nueva o un error de tecleo.

**Cobertura por año** (certificados de defunción con al menos una causa en CIE-11, solo `CAUSA2/CAUSA3`):

| Año | Certificados | Con CIE-11 | % | Sin código |
|---|---|---|---|---|
| 2022 | 10.998 | 10.419 | 94,7 % | 579 (transición) |
| 2023 | 10.714 | 10.627 | 99,2 % | 87 |
| 2024 | 10.232 | 10.193 | 99,6 % | 39 |
| 2025 | 10.893 | 10.798 | 99,1 % | 95 |
| 2026 | 9.102 | 8.894 | 97,7 % | 208 |

Antes de 2022 no hay CIE-11 y **no hace falta**: esos años están codificados en CIE-10 por
`CAUSA_M`/`HCAUSABASICA` (21.901 causas en 2021). El 80 % de los certificados de 2022-2026 tiene
**todas** sus líneas codificadas, el 18 % solo algunas y el 1,9 % ninguna.

**Implicación para SISV:** el ETL (`importar_legacy_registros`) lee solo `CAUSA_M`/`HCAUSABASICA`, así
que los 52.188 pendientes de codificación de la app son casi todos estos certificados de 2022-2026
que **sí están codificados en CIE-11 en el legacy**. Importarlos exige normalizar los códigos
(punto/espacio, tecleo) y decidir qué línea es la causa básica: en el legacy la básica ya no se marca
y la cadena se escribe como a/b/c/d.
