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
