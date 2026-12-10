# Módulo `registros`

Tablas de hechos (nacimientos, defunciones, fichas), tablero, reportes, productividad y calidad.
El detalle de la app vecina está en `vigilancia.md`.

## Modelos y certificados

- `Nacimiento`, `Defuncion` y `FichaVigilancia` heredan `RegistroConCIE`, que enlaza
  `seguridad.Organizacion` y guarda `transcrito_por` / `transcrito_en` (solo se llenan en el POST;
  el PATCH no los toca) y `Nacimiento.transcrito_legacy` (login de `SISMAI.CERTNACIMIENTO.USUARIO`).
- `ConfiguracionGeneral` (GET/PUT `/api/registros/configuracion/`).
- Los serializers decoran cada registro con `organizacion`, `organizacion_id`, `organizacion_nombre`
  y `organizacion_nivel`. El PATCH parcial valida CIE solo si se tocan campos CIE.

### Certificado de nacimiento = EV-25 oficial (migración `0006_nacimiento_ev25`)

24 campos opcionales agrupados por secciones: del recién nacido; madre y padre (nacionalidad
`V/E/P/I/O`, pasaporte, residencia `V/E/I`, parroquia/comunidad como FK a
`territorio.DivisionTerritorial`); registro civil existente; responsable
(`certificador_*`, `director_establecimiento`); cabecera (`fecha_emision`, `numero_planilla`,
`tipo_numero_certificado` COMPLETO|HISTORICO). El sexo `I` se rotula **«Hermafrodita»** y se añadió
`N` = «Sin información» (115 filas históricas con `I`). `clean()` y el serializer validan que los FKs
de residencia sean PARROQUIA/COMUNIDAD; el serializer expone `madre_residencia_territorio` /
`padre_residencia_territorio` (4 niveles) para `SelectTerritorial`.

Complemento de la migración `0010`: `persona_atendio_parto`, `nombre_persona_atendio`,
`madre_ocupacion`/`padre_ocupacion`, `fecha_registro`, `registro_civil_nombre`,
`registrador_civil_nombres`/`_cedula`.

Reglas: **nada nuevo es obligatorio** y el ETL no se toca. El formulario (`CargaNacimientos.jsx`)
preselecciona Nacionalidad «Venezolana», Residencia «Venezuela» y Estado «Lara», deduce la
nacionalidad del prefijo de la cédula y rotula «Sin información» los campos vacíos de la Sección I.

#### Estado, borrador y cierre del EV-25 (08/12/2026)

- `Nacimiento.estado_registro` (`BORRADOR|COMPLETO|EN_CODIFICACION|CODIFICADO`, migración `0018`) y
  `completitud_ev25` con 5 controles: identificación, nacimiento, madre, ocurrencia y certificación.
  La migración `0019` deja el histórico en `COMPLETO` (o `CODIFICADO`/`EN_CODIFICACION` si tenía
  `codificado_en`/`codificacion_pendiente`) para no reabrir 438k certificados.
- `validar_nacimiento_ev25` (`services.py`): el borrador es laxo; al **cerrar/enviar a codificación**
  exige la identificación mínima (registro, fecha, sexo, madre con nombres/apellidos/cédula/edad).
  Valida rangos (peso 200-8000 g, talla 20-70 cm, semanas 20-44, Apgar 0-10, madre 10-60, folio/acta
  > 0), que `fecha_registro`/`fecha_emision` no sean anteriores al nacimiento y la regla de **parto
  múltiple** (único sin gemelar; gemelar/triple/múltiple con número 2-4). Solo revisa los campos que
  vienen en la petición, así editar un registro legacy no lo rechaza por valores viejos.
- **El CIE del recién nacido no es causa de muerte**: es la condición/morbilidad del RN y sigue la
  regla general del catálogo según la fecha. No cuenta en la completitud ni se agrega como exigencia
  de causa al cierre.
- Búsqueda `q` ampliada a planilla/registro, historia clínica, cédulas y nombres de madre, padre y
  niño; filtro por `estado_registro`.
- UI: dos botones (**Guardar borrador** / **Guardar y enviar a codificación**), badge de estado,
  barra de completitud, buscador y filtro por estado, columna Estado, `padre_no_declarado`,
  `certificador_cargo` y Apgar solo cuando nació vivo.
- Pruebas: `registros/tests_nacimiento_ev25_estado.py` (15) y `frontend/src/utils/nacimiento.test.js`
  (10).

**Backfill:** `manage.py completar_nacimiento_legacy` (dry-run; `--ejecutar`;
`--solo nombres|residencia|fecha_emision`) recupera `NAC_RNACIDO."NOMBRES"` (438.518),
`NAC_MADRE."HRESIDENCIA"` (416.706, por nombre dentro del árbol) y
`CERTNACIMIENTO."FECHACERTIFICADO"` → `fecha_emision` (438.832 ejecutados el 14/10/2026). Solo
campos vacíos e idempotente. Pruebas: `registros/tests_completar_nacimiento.py`.

### Certificado de defunción = EV-14 oficial (migración `0005_defuncion_ev14`)

50 campos opcionales por secciones del EV-14: **I** identificación (nacionalidad, segundo
apellido/nombre, `edad_ignorada`, lugar de nacimiento, estado civil, profesión, residencia,
asistencia médica); **II** menor de un año / muerte fetal / madre (`es_muerte_fetal`,
`peso_nacer_gramos`, `edad_gestacional_semanas`, `tipo_embarazo`, `tipo_parto`, `madre_*`,
`madre_fecha_ultima_gesta`, `madre_embarazada`, `madre_puerperio`); **V** muerte violenta
(`manera_de_morir`, fechas, descripción); **VI** certificación médica (causas, intervalos,
diagnósticos de «confirmado por», cirugía, `correo_contacto`, `matricula_mpps`); **VII** registro
civil (acta, folio, fecha, declarante, registrador, gaceta, resolución).

Reglas: nada nuevo es obligatorio y **`embarazo_o_puerperio` no se toca** (lo leen el tablero y
`conciliar_mm`; el bloque de la madre es respaldo, no reemplazo). `CargaDefunciones.jsx` está
reorganizado con esos rótulos. Pruebas: `DefuncionEV14Tests`.

#### Líneas de causa, estado y borrador (Fases A-F, 07-08/12/2026)

- `DefuncionCausa` guarda la **Parte I (a-d)** y la **Parte II (1-4)** por línea, con el código
  normalizado/clúster (`codigo_cluster`) y el tallo del catálogo (`cie10_tallo`/`cie11_tallo`).
  La cabecera conserva además `causa_basica_cluster` y `causa_basica_linea` (una sola causa básica
  por defunción, constraint `uniq_causa_basica_por_defuncion`).
- `Defuncion.estado_registro` (`BORRADOR|COMPLETO|EN_CODIFICACION|CODIFICADO`) y `completitud`
  (5 controles: identificación, fallecido, ocurrencia, causa, certificador). En **borrador** la
  validación es laxa; al **enviar a codificación/cerrar** se exigen los campos clave y la causa I-a
  (`validar_defuncion_ev14`), tanto en serializer como en UI (`utils/defuncion.js`).
- La UI (`CargaDefunciones.jsx`) tiene editor de las 8 líneas, búsqueda rápida por impreso,
  correlativo, cédula o nombres, filtro por estado, indicador de completitud y dos botones
  («Guardar borrador» / «Guardar y enviar a codificación»). Las secciones se activan por contexto:
  menores de un año/fetal, edad fértil (mujeres 10-49) y muerte violenta.
- La cabecera plana (`causa_directa`, `causa_antecedentes`, `otros_estados_patologicos`) se
  sincroniza desde las líneas para no romper reportes. Si el certificado solo traía texto legacy,
  se vuelca en la fila I-a/I-b/II-1 y **nunca se borra** por guardar sin líneas.
- **Cabecera (10/12/2026):** «Nº de la planilla impresa» es `numero_certificado` (el número del
  certificado físico) y va primero. «Nº correlativo» es `registro_numero`: **el transcriptor no lo
  digita**; el backend lo asigna al crear con `siguiente_registro_numero` (`DEF-AAAA-NNNNNN`, año
  de `fecha_evento`) y la UI lo muestra como dato fijo. Al cerrar se exige la planilla impresa, no
  el correlativo. Establecimiento ocupa el ancho completo y se retiró «Lote de carga (opcional)»
  del formulario (la columna `lote_id` y sus datos se conservan).
- Editar un certificado no degrada la causa básica confirmada: su fila no se borra y conserva
  clúster y marca; solo se reemplazan las líneas no confirmadas.
- Pruebas: `registros/tests_defuncion_causas.py` (11) y `utils/defuncion.test.js` (16).

**`edad`/`edad_unidad` son la fuente primaria de la edad del fallecido:** el ETL las lee de
`CERTIFICADO."EDAD"`/`"TIPOEDAD"` (`A/M/D/H`) y `edad_unidad` admite `HORAS` (migración `0013`). El
histórico se rellena con `manage.py completar_edad_defuncion [--ejecutar]` (solo `edad IS NULL`,
idempotente, en `etl_comandos.sh`). Mandan sobre `fecha_nacimiento` en todas las cuentas de
mortalidad infantil porque hay certificados con la fecha mal (el 4957244 la trae un año antes).

## Muerte materna (MM)

- **El indicador sale de `sismai."RENGLON_CASOSMM"` enlazado a `sismai."CASOS_MMI"`**
  (`HCASOSMMI` → `CASOS_MMI."ID"`, 748 de 749 enlazan): registro de investigación caso por caso.
  Da **18 en 2026**, exactamente lo que reporta la oficina.
- La fecha de la muerte está en `CASOS_MMI."FECHAOCURRENCIA"`, **no** en `PERIODOOCURRENCIA`
  (viene `NULL` en las 749). `HCASOSMMI` es el ID de la persona, no un contador.
- El MM **sí es atribuible a un centro** por `CASOS_MMI."HDOCUMENTO"` → `DOCUMENTO."HORIGEN"`
  (19 establecimientos, todos de Lara), así que respeta el alcance. Con alcance acotado y cero MM
  atribuidas se cae al certificado en vez de mostrar 0.
- `Defuncion.embarazo_o_puerperio` es solo un aviso opcional (`CERTIFICADO.HPRESENCIAEMBARAZO`
  1=embarazo, 2=puerperio) y estaba mal leído (solo el código 1 → 89 casos); con 1+2 marca 191 en
  2009-2026. **Subcuenta**, por eso el indicador es el del registro.
- El tablero expone `mm_certificadas`, `mm_codificadas`, `mm_pendientes` y `mm_fuente`.
- `manage.py conciliar_mm [--anio N] [--ejecutar] [--csv ruta]`: 567 filas con la BD corregida
  (88 CUADRA / 31 DIFERENCIA / 406 solo en el registro / 42 solo en el certificado). Ninguna fuente
  es completa. Ver `conciliacion.md`.
- `manage.py corregir_mm_legacy` sigue existiendo para el campo del certificado.

## MN / MI y el módulo MM / MI

- **MN** = defunción de **0 a 30 días inclusive**. La regla era 0-27 hasta el 23/10/2026; a los 31
  días ya no es neonatal. Aplicada en `registros/views.py` (`_neonatales_por_semana`,
  `contar_neonatales`, `_grupo_edad_anexo`, `_edad_unidad_anexo`), en `conciliar_neonatal` y en
  `cargar_mm_mn_roto`.
- **MI** = menores de 1 año (0–364 días), con desglose neonatal (0–30) y post-neonatal (31–364),
  contados por el mes de la defunción.
- Pantallas `/registros/mm` y `/registros/mi` (`RegistroMMMN.jsx`; `/registros/mn` es alias
  heredado) sobre un solo endpoint
  **`GET /api/registros/reportes/mm-mi-mensual/?anio=`** (`ReportesMMMNView`, alias
  `mm-mn-mensual/`): devuelve los doce meses con ceros y, dentro de cada mes, la cascada de
  semanas epidemiológicas que **tocan** ese mes, contando en cada fila solo los días de ese mes
  (la semana va de domingo a sábado y puede cruzar el cambio de mes: la del 28/06 al 04/07 se
  lista en junio con el 28, 29 y 30 y en julio con el 1 al 4). Así la suma de las semanas de cada
  mes es **exactamente** el total mensual, y cada fila trae `detalle_desde`/`detalle_hasta` (el
  rango recortado, `parcial: true`) que es el que usa «Ver certificados (N)» para cuadrar 1:1.
- **Muertes violentas:** las fichas `LEGACY-VIOLENTA` (`M_VIOLENTA`, 12.409 casos, 87 % hombres) van
  en columna aparte (`mv`) y se suman en `mm_mv` («Total MM + violentas»). Definición elegida:
  todas las del registro legacy, no solo mujeres ni edad fértil. Límites que la pantalla avisa: el
  legacy dejó de alimentar `M_VIOLENTA` el 26/01/2022 (2022+ sale 0, y eso no significa que no
  hubiera) y 8.683 de las 12.409 fichas no traen establecimiento.
- **Detalle de la semana (§48):** cada fila de la cascada tiene «Ver certificados (N)», que llama a
  **`GET /api/registros/reportes/mm-mi-detalle/?desde=&hasta=[&tipo=MI|MM|MV]`**
  (`ReportesMMMNDetalleView`) y lista, con las mismas reglas y alcance que el contador, número
  impreso, nombres, apellidos, cédula, fecha, centro e `id`; clic abre el certificado completo en
  solo lectura. Los casos de `CASOS_MMI` no traen número y se marcan `sin_certificado`.
- Pruebas: `ReportesMMMNTests` (15).

## Reportes

- **Reporte semanal MM/MN (`ReporteSemanalMMIView`):**
  `GET /api/registros/reportes/semanal-mmi/?anio=&semana=[&formato=csv]`. Por establecimiento y
  semana: nacidos vivos/muertos desde `Nacimiento.nacido_vivo` **más las muertes fetales**
  (`Defuncion.es_muerte_fetal`, mapeadas de `CERTIFICADO.MFETAL`; se listan en `detalle_fetal`),
  MM (`services.muerte_materna_detalle`, `mm_fuente` `REGISTRO_INVESTIGACION`/`CERTIFICADO` más
  `mm_certificadas`), MN (0-30 d), infantil <1 año y 1-4 años. **`partos` y `abortos` no se
  generan** (el certificado es por recién nacido; SISV no captura abortos). CSV con BOM de cuatro
  secciones (RESUMEN, MATERNA, INFANTIL y FETAL). Helper `vigilancia.services.rango_semana`.
  Sección en `/reportes`. Pruebas `ReporteSemanalMMITests` (11).
- **Comparativo anual:** `/registros/reportes/comparativo/?anio1=&anio2=` por semana ISO 1–53 con
  series nacimientos, muertes, muertes_maternas y `mmi` (fichas `LEGACY-MMI`/`LEGACY-VIOLENTA`),
  respetando alcance; se dibuja con `GraficoLineas` (SVG propio).
- **Exportar:** `/reportes/exportar/` descarga CSV (UTF-8 BOM) respetando alcance y filtros
  (módulo/desde/hasta/estado).
- **Año epidemiológico:** domingo–sábado; 2025 tiene 53 semanas y 2026 tiene 52. El filtro por año
  es un rango de fechas (`_filtro_anio`), no `fecha_evento__year`. `exportar_rutalara --semana`
  acepta `AAAA-N`.

## Productividad por usuario (§45/§46)

`RegistroConCIE.transcrito_por` + `transcrito_en` se llenan en el POST y son read-only.
Backfills idempotentes (dry-run por defecto, en `etl_comandos.sh`):

- `completar_transcritor_nacimiento` ← `NAC_RNACIDO."HCERTIFICADO"` → `CERTNACIMIENTO`
  (`transcrito_en` ← `FECHACERTIFICADO`): **439.282** ejecutados.
- `completar_transcritor_defuncion` ← `CERTIFICADO."LOGIN"`: **175.259**; 17.371 quedan sin
  certificado en el espejo (vienen de `lara_2019_2020`).
- `completar_transcritor_ficha` ← `CASOS_MMI."USUARIO"` (10.798) + `M_VIOLENTA."LOGIN"` (12.409):
  **23.207**, y clasifica `subtipo_legacy` (MM 749 / MI 10.047 / VIOLENTA 12.409 / SIN_CLASIFICAR 2).

⚠ `HISTDOC."USUARIO"` está vacío en las 58.596 filas (solo hay `INSTANCIA`, la estación); la
atribución de ENO antes de 2019 no existe y no se inventa.

**Endpoint:** `GET /api/registros/productividad/?desde=&hasta=&modulo=&usuario=&agrupar=dia|semana|mes[&formato=csv]`
(`ProductividadView`): por **origen** SISV/LEGACY, persona, módulo y periodo, con «transcritos»
(alta) y «codificados» (`codificado_por`) en columnas separadas, pendientes de CIE, días trabajados
y promedio/día; respeta `alcance_registros`; CSV con BOM; `sin_atribuir` se informa en vez de un
cero. Pantalla `/productividad` (menú Registros, solo lectura).

`ESTATUS` del legacy: **1 = vigente/activa, 2 = cesante** (confirmado 16/11/2026; el endpoint lo
publica en `estado_fuente` con `confirmado: True`). La pantalla muestra el resumen por usuario y
módulo, filtro «Solo usuarios activos» y dos exportaciones CSV (detalle y `resumen=1`).
«Anulaciones» va aparte y no suma a «transcritos».

## Consulta de certificados (§49)

`GET /api/registros/consulta/` busca en este orden:

1. **Nº impreso** (`numero_certificado` en defunciones / `numero_planilla` en nacimientos),
   tolerando puntos, guiones y espacios (`7.449.2` = `74492`).
2. `registro_numero` **completo** (`LEG-CERT-998706314`).
3. Su **final numérico** (`998706314`), solo con **≥ 8 dígitos** y exigiendo que antes no haya otro
   dígito (regex portable `(^|[^0-9])<digitos>$`), para no confundir `998706314` con `1998706314`.

`numero_origen` puede ser `numero_fisico`, `registro`, `registro_sufijo` o `id`; si hay varios
registros avisa y lista `candidatos` (se elige el evento más reciente). Fichas siguen por
`codigo_notificacion`. Pantalla `/consulta` (`ConsultaCertificados.jsx`, menú Certificados, solo
lectura, respeta alcance) con `DetalleCertificado`. En `/codificacion` el rótulo es «Nº impreso
(MSDS/planilla) o Nº de registro». Pruebas `ConsultaPorSufijoRegistroTests` (9).

## Codificación y calidad

- **Propuesta en lote (§41):** el motor (`registros/sugerencia.py`) calcula la propuesta al abrir el
  certificado y no la persiste. `manage.py proponer_codificacion` (`--modelo`, `--ejecutar`,
  `--todo`, `--rehacer`, `--limite`) llena solo `sugerencia_*` y **nunca** `codificado_en`/
  `codificado_por` ni `cie10`/`cie11`/`codificacion_pendiente`: la confirmación sigue siendo humana.
  Por defecto propone solo las fuentes fiables `CROSSWALK` y `CIE10-LEGACY` (score 999); la propuesta
  por texto se omite porque tiene errores clínicos graves comprobados (`E43.X` «Desnutrición severa»
  → `XS7N` «Angustia severa»; `W74.0` «Ahogamiento mortal» → `NF08.1` «no mortal»). Con `--todo`
  se incluye marcada `CATALOGO`. `ORIGEN_SUGERENCIA` incluye `LEGACY` (migración `0012`).
  `/codificacion` rotula «Fiable» (verde) o «Revisar» (ámbar). ⏱ 9 consultas por registro: 5.000
  ≈ 6m48s → ~124.700 con `cie10_legacy` ≈ **2h50m** (correr en segundo plano, en la oficina).
- **Calidad (§35):** `registros/calidad.py` detecta números no numéricos y nombres con dígitos;
  `manage.py auditar_certificados` (`--modulo`, `--csv`, `--limite`; solo lectura, CSV con BOM) y
  filtro `?sospechosos=1` en nacimientos/defunciones con casilla «Solo con datos sospechosos».
- **Backfill de campos compuestos:** `manage.py dividir_nombres_nacimiento` (`--ejecutar`,
  `--solo madre|padre|nino`, `--limite`) separa «APELLIDOS + NOMBRES» → 439.470 nacimientos;
  heurística `services.dividir_nombre_compuesto` (coma = inequívoco; 2-3 palabras → 1 apellido;
  4+ → 2 apellidos; ⚠ 3 palabras es ambiguo), solo apellidos vacíos, idempotente.
- **Bandeja de codificación:** `?pendientes=1` en `/api/registros/defunciones/` y casilla en
  `/defunciones`.

## Cobertura y datos del legacy

- **Banner de datos incompletos:** `DashboardView._cobertura` expone `cobertura.meses_sin_datos` y
  `cobertura.atraso_dias`. El mes en curso nunca se marca. `meses_sin_datos` es código muerto en la
  práctica (entre 2009-01 y 2026-08 no hay ningún mes con cero filas).
- **Meses degradados (02/10/2026):** `_meses_degradados` marca un mes terminado si queda por debajo
  de `factor_mes_degradado` (0,40) × la mediana de los últimos `min_meses_historia` (12) meses
  normales, anclando la base al último nivel sano. Exige 12 meses normales, ignora el mes en curso,
  se puede desactivar y solo reporta el año que se mira. Los 3 parámetros viven en
  `ConfiguracionGeneral`; el banner lo muestra en `cobertura.meses_degradados`.
- **Limpieza fuera de Lara:** `manage.py limpiar_legacy_no_lara` (centro Lara + domicilio Lara;
  dry-run, `--ejecutar`). Ejecutado: Nacimientos 438.577, Defunciones 171.115, Fichas 0.
- **Establecimiento perdido (corregido 28/09/2026):** `importar_legacy_registros` leía solo
  `CERTIFICADO."HESTABLECIMIENTO_OCUR"` (nulo en 87.203 de 173.533) y no `"HESTABLECIMIENTO"`
  (siempre presente). Ahora usa `_OCUR` o, si es nulo, `HESTABLECIMIENTO`; para lo ya importado
  está `manage.py recuperar_establecimiento_defuncion [--ejecutar]` (solo campos vacíos,
  idempotente). Aplicado: 87.203 recuperadas + 87.240 asignadas con
  `asignar_organizacion_legacy --ejecutar` (que además asignó 14.460 fichas huérfanas). Quedan 70
  defunciones de 39 establecimientos fuera del árbol Lara, sin centro a propósito.

## Número físico del certificado y talonarios

- `Defuncion.numero_certificado` ← `CERTIFICADO."NUMEROMSDS"` (migración `0011`) y
  `Nacimiento.numero_planilla` ← `CERTNACIMIENTO."NROPLANILLA"`. El `registro_numero` legacy es la
  PK de Oracle, no la serie física.
- Backfill: `manage.py completar_numero_certificado [--ejecutar] [--solo defunciones|nacimientos]`
  (dry-run, solo campos vacíos, idempotente).
- En las tablas de `/nacimientos`, `/defunciones` y el detalle del Reporte 1 de `/despacho` se
  muestra el número impreso y, debajo en gris, el `registro_numero`
  (`frontend/src/utils/numero.js`).
- Ver `despacho-registradores.md`.
