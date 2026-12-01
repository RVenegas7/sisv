# Módulo `vigilancia`

Consolidado Semanal de ENO (SIS-04/EPI-12 y EPI-14) y EPI-15 mensual.

## Modelos

- `EventoENO`: catálogo de 123 eventos con `en_epi12`/`en_epi14` y orden oficial.
- `ConsolidadoSemanal`: `anio`, `semana`, `tipo` MORBILIDAD|MORTALIDAD, estado
  BORRADOR|ENVIADO|CERRADO, origen PROPIO|CONSOLIDADO_SUPERIOR; único por
  org+año+semana+tipo.
- `FilaConsolidado`: 13 grupos etarios × 2 sexos. **Regla «edad ignorada» → columna Hombres**
  (M siempre 0).
- `SituacionEspecial`, `AlertaEpidemia`.
- `ConsolidadoEpi15` / `FilaEpi15`: EPI-15 **mensual** con matriz primeras/subsiguientes/X.

## Endpoints `/api/vigilancia/`

| Endpoint | Qué hace |
|---|---|
| `eventos-eno` | GET con filtros grupo/en_epi12/en_epi14/q |
| `consolidados/` | GET lista; POST crea y siembra filas del catálogo. Si ya existe org+año+semana+tipo devuelve **el existente con 200** («existente (abierto)») en vez de duplicar |
| `consolidados/<id>/` | GET/PATCH/DELETE con reemplazo total de filas/situaciones/alertas |
| `consolidados/exportar/` | CSV con BOM, respeta alcance y filtros |
| `consolidados/resumen/?anio=` | Agregado por semana (casos de morbilidad/mortalidad, establecimientos y nº de consolidados), **sin filas anidadas**: responde en <0,3 s donde la lista sin filtro devolvía 24 MB |
| `epi15/resumen/?anio=` | Agregado del EPI-15 **por mes** (solo lectura) |

**El EPI-15 es MENSUAL, no semanal (13/10/2026):** su periodo va de 1 a 12 y sale de
`DOCUMENTO.PERIODO` con `TIPO=2`, así que el campo es `mes` (migración `vigilancia/0003_epi15_mensual`)
y el filtro es `?mes=`; el frontend rotula «Mes N (nombre del mes)». La semana 1-53 es del
EPI-12/EPI-14 (`ConsolidadoSemanal`). Compararlos por número de periodo es un error.

## Permisos

Crear/editar: TRANSCRIPTOR/CODIFICADOR/DIRECTOR; eliminar: DIRECTOR/superusuario; EPIDEMIÓLOGO,
lectura (igual que `permisos_de`). El org en POST se fuerza desde `organizacion_por_defecto`
(CENTRO) o del payload (niveles superiores eligen centro destino).

## Utilidades

`vigilancia/services.py`: `semana_epidemiologica`, `rango_semana`, `organizaciones_descendientes`,
`sembrar_filas`.

## Frontend

- `/vigilancia`: resumen por semana del año; «Ver detalle» abre la semana con vista por centro
  (matriz editable 13×2) o por evento con totales H/M; pestañas de situaciones/alertas y estados;
  exportar CSV.
- `/vigilancia/epi15`: resumen por **mes** y detalle con la matriz primeras/subsiguientes/X.
- `/vigilancia/fichas` conserva la carga individual heredada (`CargaFichasVigilancia.jsx`).

## Relación con `registros` y `conciliacion`

- Las fichas `LEGACY-MMI` y `LEGACY-VIOLENTA` se crean desde el ETL de vigilancia (ver
  `../operacion/espejo-etl.md`), con **UPSERT** por `codigo_notificacion` para que el refresco sea
  idempotente.
- La auditoría de lo crudo contra SISV está en `conciliacion.md`; el ETL es fiel (diferencia 0 en
  2009–2026) y lo que queda fuera son pseudo-TOTAL y enfermedades sin equivalente ENO.
- El renglón MORTALIDAD del ENO nunca se usó: `RENGLONTELE` suma 3.618 muertes en 18 años contra
  173.533 certificados. La mortalidad real vive en `registros.Defuncion`.

## Pruebas

`vigilancia/tests.py` (32): semana 9, eventos 2, consolidados 9, resumen 3, EPI-15 mensual 5,
mapeo legacy 4.
