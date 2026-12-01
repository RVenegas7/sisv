# Módulos `despacho` y `registradores`

Control de talonarios de certificados y de quién firmaba en cada registro civil.

## `despacho`

El legacy **no guardó nunca el despacho** (`sismai.NUMERO_BD` y `sismai.HISTORICO_IDS` están
vacías), así que se captura desde cero.

### Modelos

- `Talonario`: tipo NACIMIENTO|DEFUNCION, centro, `fecha_entrega`, `serie_desde`/`serie_hasta`,
  `cantidad` calculada, responsables y observaciones. El alta pide **serie desde + cantidad** y
  deriva `serie_hasta = desde + cantidad − 1` (también acepta `serie_hasta` directo).
- `NovedadCertificado`: excepción por certificado (DANADO|EN_TRANSITO|DEVUELTO) con justificación
  y datos del tránsito; único por talonario+numero.

### Uso y faltantes

El **uso** se deduce cruzando el **sufijo numérico** de `registro_numero` (`DEF-2026-000003` → 3)
contra la serie, dentro del subárbol del centro (`organizaciones_descendientes`); un
`registro_numero` sin dígitos finales se ignora.
`faltante` = rango − usados − dañados − devueltos − en tránsito.

### Endpoints `/api/despacho/`

`talonarios/` (GET/POST), `talonarios/<id>/` (GET/PATCH/DELETE), `talonarios/<id>/certificados/`
(por certificado + resumen), `novedades/` y `novedades/<id>/`, `reportes/certificados/` (nº,
nombres, apellidos, fecha, centro; CSV) y `reportes/pendientes/` (entregados no
retornados/justificados; CSV), todos con `alcance_registros`.

- **Reporte 1** acepta **`?agrupado=1`**: consolidado por centro
  (`centro_id`/`centro`/`cantidad`, solo con organización) en vez del listado plano, y con
  `formato=csv` exporta ese consolidado. En `/despacho` la tabla consolidada tiene «Ver detalle»
  por centro.
- El reporte de nacimientos usa el nombre del **recién nacido** (`nino_nombres`/`nino_apellidos`,
  rotulado `persona: "Recién nacido"`) y cae al de la **madre** (`persona: "Madre"`) cuando el
  registro no lo trae; el CSV lleva columna **Persona**.
- **Reporte `reportes/centros/`** (JSON/CSV): entregados vs regresados por centro y tipo.

### Roles y alcance

- Rol nuevo **`JEFE_UNIDAD` («Jefe de Unidad»)** en `seguridad.Perfil` y permiso
  `puede_despachar` (superusuario / JEFE_UNIDAD / DIRECTOR) para crear/editar/eliminar. Leer y
  reportes: cualquier autenticado.
- El **centro es obligatorio** en el alta (400 «Debe indicar el centro…») y se **fuerza al del
  usuario CENTRO**; niveles superiores eligen uno dentro de su alcance
  (`organizacion_destino_valida`).
- Sin organización se trata como **multicentro** en `CentroSelector.jsx` y `Despacho.jsx`
  (`esMulticentro = !org || [REGIONAL, GOBERNACION, MINISTERIO].includes(org.nivel)`), así que el
  superusuario elige entre los 421 centros y ve los filtros de centro. Afecta igual a
  `/nacimientos`, `/defunciones` y `/vigilancia/fichas`.
- Los detalles respetan el alcance (404 si está fuera); la **lectura** tolera talonarios
  entregados a un ancestro (el cruce usa el subárbol), la **escritura** es estricta.

### Deducir talonarios desde la BD (§36)

El número impreso es un **serial compartido**: el bloque de 1000 es el «libro» (lo retiene la
regional) y dentro de él cada centro ocupa un sub-rango contiguo.

- `despacho/services.py::series_deducidas` toma los números **impresos** (no el sufijo de
  `registro_numero`) por centro, los parte en corridas con hueco ≤ `tolerancia` (def. 10) y
  descarta series con menos de `min_usados` (def. 3) o densidad < 0,5.
- Endpoint solo-lectura
  `GET /api/despacho/reportes/series-deducidas/?tipo=&centro=&anio=&tolerancia=&min_usados=&densidad=&redondeo=`
  (`formato=csv`) con el centro explícito en cada candidata (`ya_registrado` si un talonario ya
  cubre el rango).
- Comando `manage.py deducir_talonarios [--ejecutar]` (dry-run; crea los `Talonario` opt-in, omite
  los ya cubiertos).
- Sección «Deducir talonarios desde la base de datos» en `/despacho` (botón «Registrar talonario»
  por fila si `puede_despachar`). Es una **inferencia revisable**, no autopoblado.
- **Redondeo al corte de decena (`redondeo=0..9`, apagado por defecto):** las asignaciones de libro
  van de «múltiplo de 10 + 1» a «múltiplo de 10» (`601–650`, `81–100`, `101–500`), así que el rango
  observado suele quedarse corto; cada extremo se estira como máximo `N` números y **nunca** sobre
  un número ya usado por otro centro. La densidad sigue midiendo el rango observado; `extension`/
  `densidad` reportadas son del rango redondeado y el observado viaja en
  `serie_desde/hasta_observada` (+`redondeado`). Con `redondeo=5` se redondean 1.206/8.302
  nacimientos y 728/3.616 defunciones.

### Fuente del número físico

`CERTIFICADO."NUMEROMSDS"` (defunciones, 100 %) y `CERTNACIMIENTO."NROPLANILLA"` (nacimientos,
99,9 %). `CONSECUTIVO` (`000013-1032867`) es el **lote de imprenta global** (único por fila,
compartido por decenas de centros) → **no** sirve para series por centro. El espejo no tiene
columnas `MPPS`/`NUMNAC` (son rótulos de la oficina).

## `registradores`

App propia porque el dominio (quién firma) no es el de los talonarios.

### Modelos

- `RegistroCivil`: oficina, `organizacion` opcional, `activo`.
- `RegistradorCivil`: persona (nacionalidad V/E/P/I/O, cédula, nombres, contacto); **no** es
  `auth.User`; único por `(nacionalidad, cedula)`.
- `DesignacionRegistrador`: registro civil + registrador, cargo TITULAR|SUPLENTE|ENCARGADO,
  `desde`, `hasta` nulo = vigente, toma de posesión, acta.

### «¿Quién firmaba?» retroactivo

`services.py::vigentes_en(registro_civil, fecha)` y
`GET /api/registradores/quien-firmaba/?registro_civil=&fecha=`. **El solape se permite** (titular y
suplente a la vez), por eso la consulta devuelve todos los vigentes.

### Endpoints y permisos

`/api/registradores/`: `registros-civiles/` y `/<id>/`, `registradores/` y `/<id>/`,
`designaciones/` y `/<id>/` (filtros `registro_civil`, `registrador`, `cargo`, `vigente=1`).
Escribe quien `puede_despachar`; leer, cualquier autenticado; alcance igual al despacho. Las vistas
de detalle verifican el alcance (404 si está fuera). Borrado protegido (`PROTECT` → 400) con
designaciones.

### Catálogo sembrado del legacy

`manage.py sembrar_registradores_legacy [--ejecutar] [--limite N] [--origen defunciones|nacimientos]`
(dry-run, idempotente):

- `--origen defunciones` (defecto) lee `CERTIFICADO.NOMREGISTRADOR`/`CIREGISTRADOR`/`NACREGISTRADOR`
  (167.447 filas, 12.713 variantes) → **3.857 registradores** (3.845 V + 12 E; 11.184 sin cédula
  descartados).
- `--origen nacimientos` lee `CERTNACIMIENTO.JEFECIVIL`/`JEFECIVILCI` + `FECHAREGCIVIL` (110.848
  filas, 400 cédulas) → **233 más** (14/10/2026) → catálogo de **4.090**.

Agrupa por cédula y elige el nombre más frecuente; desde la cédula sola en nacimientos (ese legacy
no guarda nacionalidad) y descarta cédulas de menos de 5 dígitos (`MIN_DIGITOS_CEDULA`).
**Periodo observado** (`firmo_desde`/`firmo_hasta`, migración `0003`): primera y última fecha en que
aparece firmando; **no es una designación** (columna «Firmó entre» en `/registradores`). **No** crea
registros civiles ni designaciones: el legacy no los modela.

### Frontend y pendiente

`/registradores` (`Registradores.jsx`) muestra nº de registradores (distintos), el registrador
vigente (o «—») y «Ver registradores», que agrupa *en funciones* vs *cesantes (historial)*.
**La tabla está vacía en la base local** (0 registros civiles, 0 designaciones), así que la página
avisa del vacío con el conteo real.

**Falta la lista oficial de registros civiles** que debe entregar la oficina: el requerimiento está
en `docs/requerimiento-registros-civiles.md` (plantilla de 3 hojas en
`docs/plantillas/registros_civiles_plantilla.xlsx`) y el importador está por escribir.

## Pruebas

`despacho/tests.py` (49) y `registradores/tests.py` (26).
