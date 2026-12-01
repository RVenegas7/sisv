# Módulos `catalogos`, `territorio` y `legacy`

## `catalogos` (CIE-10 / CIE-11)

- `CIE10`: código alfanumérico de 4 dígitos con punto OMS (`A00.0`).
- `CIE11`: jerarquía self-referential (capítulo → bloque → categoría → subgrupo) y
  `requiere_subgrupo`.
- `MapeoCIE`: cross-walk CIE-10 ↔ CIE-11 con tipo EXA / PAR / INE.
- Corte por versión en `2022-01-01` (`version_cie_por_fecha`): eventos ≥ corte → CIE-11, anteriores
  → CIE-10. **La data histórica CIE-10 se preserva intacta.**
- Endpoint `/api/catalogos/mapeos/?cie10=<codigo>`.

### Estado de carga (13/09/2026)

- **CIE-10 en español:** 14.208 códigos (21 capítulos, 2.034 de 3 dígitos + 12.174 de 4), cobertura
  12.026/12.221 del catálogo OMS 2019 (98,4 %). Fuente: dataset jerarquizado español de
  `verasativa/CIE-10` (scrape de `icd.who.int/browse10/2019/es` + catálogo Chile MINSAL/DEIS),
  `backend/catalogos/data/cie10_es_oms_icdcodeinfo.csv`; normalizado a formato OMS.
  Comando: `manage.py importar_cie --cie10-es <csv>`.
- **CIE-11:** 37.211 registros (28 capítulos, 1.360 bloques, 19.884 categorías, 15.939 subgrupos),
  release `2026-01` en español vía contenedor `servicio-cie11` (`whoicd/icd-api`, `localhost:8080`).
  Comando `manage.py importar_cie11_oms` (requiere el contenedor activo; los nodos de agrupación sin
  código clínico usan el ID interno de WHO).
- **Mapeos:** 11.879 equivalencias (5.008 EXA / 773 PAR / 6.098 INE) desde el `mapping.zip` oficial
  de la OMS (release 2025-01). Comando `manage.py importar_mapeos <zip> --solo-categorias`.
  Los tipos se derivan por round-trip: EXA si `c10→c11` y `c11→c10` coinciden, PAR si hay
  postcoordinación `&…` o destinos múltiples, INE en el resto.
- **Nota OMS:** el CDN y la ICD-API solo publican CIE-10 en **inglés** (`…es…`/`spa` → 404) y ya no
  ofrecen `DBCIE.db`; la traducción oficial OPS/OMS solo existe en PDF.
- **Nota ICD-API local:** las URLs devueltas apuntan a `http://id.who.int`; el comando las reescribe
  a `localhost:8080`. La API exige headers `API-Version: v2`, `Accept-Language: es` y `Accept: */*`
  (sin `Accept` devuelve 412).
- `cargar_eventos_eno` extrae códigos CIE-11 con prefijo numérico (`1A00`, `1B10-1B1Z`, …); antes
  los truncaba por el regex. `enriquecer_eno_cie` deduplica `codigos_cie11` y deriva `codigos_cie10`
  con el cross-walk expandiendo rangos (98 eventos actualizados, 63 con CIE-10 derivado; 49 sin
  mapeo, p. ej. dengue porque el mapeo apunta a `A97.x`, no cubierto por el scrape español).

## `territorio`

- `DivisionTerritorial`: self-referential, niveles ESTADO → MUNICIPIO → PARROQUIA → COMUNIDAD.
- `ASIC`: parroquia sede (FK), dirección, responsable, teléfono, email,
  `establecimientos_adscritos` (consultorios/CDI/CRI/ambulatorios) y M2M `comunidades`
  (`asics_territoriales`, nivel COMUNIDAD).
- La org (centro de salud) se vincula con `Organizacion.asic` y expone `parroquia`; cada centro queda
  asociado a **ASIC + parroquia + municipio + estado** (derivado del ASIC).
- Endpoints `/api/territorio/asic/` (GET filtrable por estado/municipio/parroquia/q + POST) y
  `/api/territorio/asic/<id>/` (GET/PATCH/DELETE). Crear/editar/eliminar requiere
  `puede_configurar` (DIRECTOR/superusuario). El serializador expone `comunidades`/`comunidad_count`
  y POST/PATCH aceptan `comunidades` (ids o CSV) validando nivel COMUNIDAD.
- Frontend `/asic` (`Asic.jsx`): formulario + cascada estado→municipio→parroquia + checkboxes de
  comunidades + tabla.

### Fuente oficial: API de la APN

- `apisegen.apn.gob.ve` (División Político Territorial y de Población, proyección 2023). Requiere
  **token de desarrollador**: registro en `https://apisegen.apn.gob.ve/registroUsuario/`, luego
  `POST /api/v1/login` (usuario/clave form-urlencoded) devuelve `token`; los GET
  (`listadoEntidad`, `listadoMunicipio?codEntidad=`, `listadoParroquia?...`,
  `listadoComunidad?...`) lo reciben por query. Swagger en
  `https://apisegen.apn.gob.ve/api/v1/api-doc/`.
- Comando: `manage.py descargar_territorio_apn --usuario <dev> --clave <clave>` (o env
  `APN_USUARIO`/`APN_CLAVE`); siembra con códigos INE; `--borrar` vacía y `--sin-comunidades` omite
  el nivel fino.
- **Cargado completo el 23/09/2026** con credenciales de desarrollador de `venegas` (**no
  commitearlas**): la API entrega 24 entidades → **24 estados / 335 municipios / 1.125 parroquias /
  74.631 comunidades**. Las 28 comunidades «faltantes» son duplicados del INE deduplicados por la
  restricción única `(nivel, nombre, padre)`.
- **BD auxiliar `territorio_apn`** en `sis_postgres_dev` (5436), propietario `sis_user`, con
  `estados`(2)/`municipios`(4)/`parroquias`(6)/`comunidades`(17) y la vista `division_geografica`.
  La puebla `manage.py exportar_territorio_pg` (idempotente, TRUNCATE+insert; parámetros por CLI o
  env `APN_PG_*`). Acceso local:
  `docker exec sis_postgres_dev psql -U sis_user -d territorio_apn`.

## `legacy`

- `models_legacy.py` **generado** (`managed=False`, solo lectura) para las 430 tablas/vistas de
  `sismai`/`inbdlar1`/`legacy`/`historico`; regenerar con `manage.py mapear_legacy`.
- Inventario priorizado en `legancy/analisis/PRIORIDADES_LEGACY.md` (P1 dominio 32, P2 operativo 185,
  P3 213).
- Modelos de ejemplo: `Establecimiento` (fuente de `seguridad.Organizacion`), `Usuarios`
  (ESTATUS 2=activo, 1=deshabilitado — ojo: inverso al de los certificados), `OrgGeografica`,
  `CasosMmi`.
- Pruebas `legacy/tests.py` (5, con `DJANGO_DB_ENGINE=sqlite`).

## Modelo de organizaciones y permisos

Ver `../arquitectura.md` (§ estructura de apps) y `PENDIENTES.md` §9/§12 para el detalle de
`alcance_registros` y `permisos_de`.
