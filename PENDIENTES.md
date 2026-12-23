# Pendientes — SISV (Sistema Integral de Salud)

## 1. [COMPLETADO] Firma «Desarrollado por Rafael Venegas» en toda la aplicación

- **Estado:** completado (19/09/2026).
- **Descripción:** firma **«Desarrollado por Rafael Venegas»** en toda la aplicación.
- **Alcance implementado:**
  - Frontend: pie de página (`footer.firma-app`) al final del contenido de la app y pantalla de
    login (`footer.login-firma`, ya existente, ahora con estilo fijo abajo a la derecha).
  - Backend: `/api/` (ApiRoot) incluye `desarrollado_por: "Rafael Venegas"` en la respuesta.
- **Fecha de registro:** 12/09/2026. Fecha de cierre: 19/09/2026.

## 2. [COMPLETADO] Carga de catálogos reales CIE-10 y CIE-11 (ambos en español)

- **Estado:** ambos catálogos **cargados y en español** (13/09/2026) y operativos de punta a punta.
- **CIE-11** (release `2026-01` en español vía contenedor `servicio-cie11`):
  37.211 registros en `catalogos_cie11` (28 capítulos, 1.360 bloques, 19.884 categorías, 15.939 subgrupos),
  jerarquía capítulo→bloque→categoría→subgrupo completa, `requiere_subgrupo` marcado (2.736). Comando:
  `manage.py importar_cie11_oms` (recorre la API local de `whoicd/icd-api`; requiere el contenedor levantado).
- **CIE-10 en español** (13/09/2026): 14.208 códigos en `catalogos_cie10` (21 capítulos, 2.034 de 3 dígitos +
  12.174 de 4 dígitos). Fuente: dataset jerarquizado español de `verasativa/CIE-10` (scrape de la página oficial
  OMS `icd.who.int/browse10/2019/es` + catálogo Chile MINSAL/DEIS), `backend/catalogos/data/cie10_es_oms_icdcodeinfo.csv`,
  normalizado a formato OMS con punto (`A000`→`A00.0`). Cobertura 12.026/12.221 del catálogo OMS 2019 (98,4%).
  Comando: `manage.py importar_cie --cie10-es <csv>`.
- **Nota OMS:** el CDN `icdcdn.who.int` y la ICD-API solo sirven CIE-10 en **inglés** (`…es…`/`spa` → 404) y ya no
  ofrecen `DBCIE.db` (archive.org: 0 resultados). La traducción española oficial (OPS/OMS Vol. 1, hecha por el
  Centro Venezolano de Clasificación) solo existe en PDF.
- **Fechas:** el corte por versión sigue en `2022-01-01` (`version_cie_por_fecha`): eventos ≥ corte → CIE-11,
  anteriores → CIE-10. La **data legacy CIE-10 en español ya se puede registrar** (POST de FichaVigilancia con
  `J18.9` «Neumonía, no especificada» y `version_cie=CIE10` verificado: 201).
- **Fix (13/09/2026):** `cargar_eventos_eno` ahora extrae correctamente los códigos CIE-11 con prefijo numérico
  (`1A00`, `1B10-1B1Z`, `1C60-1C62.3`, …) — antes se truncan sin el dígito inicial por el regex de `extraer_codigos`.
  123 eventos actualizados (112 con códigos CIE-11).
- **Enriquecido (13/09/2026):** cómo `cargar_eventos_eno` duplicaba los códigos (`1A00 / 1A00`) se corrigió con el comando
  `enriquecer_eno_cie`: deduplica `codigos_cie11` y deriva `codigos_cie10` de cada evento usando el cross-walk
  (`MapeoCIE`), expandiendo rangos (ej. `1B10-1B1Z`→A15-A19, `5A10-5A14`→E10-E12). Resultado: **98 eventos
  actualizados, 63 con CIE-10 derivado** (49 sin mapeo, ej. dengue: el mapeo OMS 11→10 apunta a `A97.x` no cubierto
  por el scrape español). El frontend de `/vigilancia` muestra ambos (CIE-11 y CIE-10).

## 3. [COMPLETADO] Carga de mapeos / cross-walk CIE-10 ↔ CIE-11

- **Estado:** **importado** (13/09/2026) — `catalogos_mapeocie` con **11.879 equivalencias**.
- Fuente: **`mapping.zip` oficial de la OMS** (release 2025-01, descargado de
  `icdcdn.who.int/static/releasefiles/2025-01/mapping.zip`): contiene `10To11MapToOneCategory.txt`,
  `10To11MapToMultipleCategories.txt`, `11To10MapToOneCategory.txt`, etc.
- Comando: `manage.py importar_mapeos <ruta-a-mapping.zip> --solo-categorias [--borrar]`. El importador:
  - normaliza códigos CIE-10 (con/sin punto), toma la base de CIE-11 descartando postcoordinación `&…`;
  - ignora rangos/bloques y solo guarda categorías con código real en **ambos** catálogos en español;
  - clasifica el **tipo** por round-trip con el archivo `11To10MapToOneCategory.txt`:
    `EXA` (exacto, 5.008) si `c10→c11` y `c11→c10` son idénticos, `PAR` (parcial, 773) si hay
    postcoordinación o destinos múltiples, `INE` (inexacto, 6.098) en el resto.
- Verificado: 341 omitidos son CIE-10 no cubiertos por el scrape español (ej. `A09.0`, `A92.5`, `A97`, `B18.00`).
  Endpoint `/api/catalogos/mapeos/?cie10=<codigo>` devuelve equivalencias con título CIE-11 en español.

## 4. [COMPLETADO] Territorio (estados, municipios, parroquias, comunidades) y ASIC

- **Estado:** **completado** (24/09/2026) — territorio real descargado de la APN y base auxiliar `territorio_apn` creada.
- **Completado:**
  - Modelo `ASIC` (parroquia sede, dirección, responsable, teléfono, email, establecimientos_adscritos,
    observaciones) con endpoints `/api/territorio/asic/` (GET filtrable + POST) y `/api/territorio/asic/<id>/`
    (GET/PATCH/DELETE; borrado bloqueado si hay centros asociados). CRUD restringido a `puede_configurar`.
  - `Organizacion` vinculada a ASIC (`Organizacion.asic` + `parroquia`); cada centro queda asociado a
    ASIC + parroquia + municipio + estado (derivado del ASIC). El perfil `/auth/me/` expone
    `organizacion.asic_id`/`asic_nombre`. `sembrar_demo` crea el ASIC demo y lo vincula al Hospital
    Central de Barquisimeto.
  - Comando `manage.py descargar_territorio_apn` (login + descarga Estado→Municipio→Parroquia→Comunidad
    desde la API de la APN; arg `--usuario/--clave` o env `APN_USUARIO/APN_CLAVE`, `--borrar`,
    `--sin-comunidades`).
- **Hecho (24/09/2026):** territorio completo cargado vía APN (credenciales de desarrollador `venegas`):
  `./.venv/bin/python backend/manage.py descargar_territorio_apn --usuario <dev> --clave <clave>` → en BD
  **24 estados / 335 municipios / 1.125 parroquias / 74.631 comunidades** (la API solo entrega 24 entidades;
  el 25/1.138 es teoría). Base auxiliar `territorio_apn` en `sis_postgres_dev` (5436) poblada con
  `manage.py exportar_territorio_pg` (estados/municipios/parroquias/comunidades normalizados + vista).

## 5. [COMPLETADO] Migración Oracle 10g → PostgreSQL (datos del sistema legado)

- **Estado:** **estructura y datos migrados** (16/09/2026) desde un Oracle XE 11.2 temporal
  (`sis_oracle_legacy`, puerto 1529) hacia `sis_postgres_dev`.
- Alcance: esquemas `sismai` (258 tablas), `inbdlar1` (83), `legacy` (82) y `historico` (10)
  en PostgreSQL → **14.067.720 filas** cargadas por `COPY` CSV. **Reconciliación final: 0 discrepancias
  Oracle vs PostgreSQL en las 433 tablas.**
- **Limpieza de colas de replicación (18/09/2026):** el diagnóstico en vivo (SIS/LAR1)
  confirmó que `EVENTOS_SINC` (3.372.065, detenida desde 27-08), `EVENTOS_DBLINK` (2.326.848)
  y `HISTORICO.EVENTOS_RESP` (1.927.311) eran **colas de sincronización nunca procesadas**
  (≈54 % de las filas migradas, sin valor operativo). Se eliminaron de PostgreSQL:
  quedan **430 tablas / ~6.441.496 filas** de datos reales (se conserva `historico."EVENTOS"`
  15.281, único log de eventos completados). Fuente del hallazgo:
  `legancy/Informe_BD_SIS_LAR1_2026-09-18.md`. No usar `EVENTOS_SINC/*` en ETL ni reportes
  (riesgo de doble conteo: la recarga masiva del 27-08 replica toda la vigilancia).
  En futuros re-dumps del servidor, **excluir/filtrar `EVENTOS_SINC`, `EVENTOS_DBLINK`,
  `EVENTOS_RESP`** (crecen ~33.281/mes).
- Detalle completo en `legancy/analisis/INFORME_MIGRACION_LEGACY.md`.
- **CIE:** el CIE-10 legacy (`sismai."CIE10"`, `"VALIDARCIE10"`, `"CODIF_CIE10"`, `"CATEGORIA_CIE10"`)
  se migró **separado** de los catálogos nuevos (`catalogos_cie10`/`cie11`/`mapeocie`), sin fusión.
- **ETL a `registros`:** comando `importar_legacy_registros` cargó **438.596 nacimientos** y
  **173.391 defunciones**, preservando el CIE-10 original en `cie10_legacy`, resolviendo el catálogo
  nuevo (154 códigos legacy importados con `origen=LEGACY`) y dejando **49.162 defunciones** en
  `codificacion_pendiente` para el codificador (CIE-11 post-corte / causa solo en texto).
- **ETL a `vigilancia` (23/09/2026):** decisiones tomadas con el usuario y comando
  `importar_legacy_vigilancia` implementado (--modelo todos|epi12|epi15|mmi|violenta, --borrar,
  --limite, --desde, --todo-pais). **Alcance: solo el árbol de establecimientos de Lara**
  (raíces DES LARA=67754 y DPS LARA=3441583108 → **1.022 establecimientos**, cubre 575/577
  HORIGEN y 105.732/105.734 documentos tipo 1 ≈ todo el EPI-12 real):
  - **RENGLONTELE** (SIS-04/EPI-12) → `ConsolidadoSemanal` MORBILIDAD y MORTALIDAD con
    `FilaConsolidado` (matriz 13×2); los grupos `EDADES` legacy con HCATEGORIA=1 son los 13
    oficiales; los desbordes históricos ("Menor de 7 Días", "7 a 28 Días", "Menor de 2 años") se
    suman a su grupo y "MENORES DE 25 AÑOS" va a `edad_ignorada_h` (regla oficial Hombres).
    Mapeo curado **98 enfermedades legacy → EventoENO** en `vigilancia/legacy_mapeo.py`
    (`LEGACY_ENFERMEDAD_EVENTO`/`LEGACY_ENFERMEDAD_NOMBRE`/`GRUPO_EDAD_LEGACY`). Sin equivalente
    (se reportan como «no importados»): SÍNDROME VIRAL (70.979 filas), EMPONZOÑAMIENTO OFÍDICO,
    ONCOCERCOSIS, LEPRA, ACULIADURA DE ALACRÁN, URETRITIS NO GONOCÓCCICA y el código header 67972.
  - **RENGLON_EPI15** → nuevos modelos `ConsolidadoEpi15` + `FilaEpi15` (sin matriz de edad;
    `evento` nullable conserva el `nombre_legacy`). Infraestructura/modelos/migraciones nuevas.
  - **CASOS_MMI y M_VIOLENTA** → `FichaVigilancia` con `lote_id` LEGACY-MMI/LEGACY-VIOLENTA y
    `legacy_tabla`; geo por `ORG_GEOGRAFICA` + establecimiento por `DOCUMENTO.HORIGEN` / `CERTIFICADO`.
  - Organización destino: por nombre normalizado del establecimiento contra las `Organizacion`
    activas; si no aparece, se consolida en **«Legacy regional (histórico)»** (`codigo=LEGACY-LARA`,
    nivel REGIONAL) creada al vuelo. Consolidados con traza `legacy_tabla`/`legacy_documento`;
    re-carga sin `--borrar` es idempotente (los existentes se reusan). Pruebas sqlite-safe añadidas
    (77 totales backend).
- **Pendiente:** decidir el destino de los catálogos CIE legacy (`sismai."CIE10"` y asociados).
  Ver `legancy/analisis/INFORME_MIGRACION_LEGACY.md` §8-9.
- **EPI-15 visible en la app (24/09/2026):** añadido `GET /api/vigilancia/epi15/`,
  `GET /api/vigilancia/epi15/<id>/` y `GET /api/vigilancia/epi15/exportar/` (lista/detalle/CSV,
  respetan alcance, solo lectura — datos del legado `RENGLON_EPI15`). Frontend: menú
  **Registros → «Consolidado EPI-15»** (`/vigilancia/epi15`, página `Epi15.jsx`): filtros
  año/semana, lista de consolidados, detalle con eventos (primeras consultas / subsiguientes /
  columna X / totales) y exportar CSV. Verificado con el cliente de pruebas de Django: 15.855
  consolidados (2026-S8 AMB. AUYAMAL), `manage.py check` OK, `npm run build` OK.

## 6. [COMPLETADO] Módulo de Vigilancia (modernización de ventanas legacy)

- **Estado:** **implementado** (13/09/2026) — spec aprobada por el guardián del dominio (12/09/2026), backend (app `vigilancia`) y frontend (`Vigilancia.jsx`) operativos.
- Normativa del MPPS obtenida y archivada en `docs/normativa/` (formularios oficiales SIS-04/EPI-12 morbilidad y SIS-04/EPI-14 mortalidad, y Manual de Normas SIVIGILA/Muerte Materna-Infantil), **especificación funcional aprobada** en `docs/especificacion-modulo-vigilancia.md`.
- La captura de referencia corresponde al **Consolidado Semanal de ENO (SIS-04/EPI-12)**; el módulo cubre: notificación individual (FichaVigilancia ya existente), **consolidado semanal agregado** (nuevo) y situaciones especiales/alertas/epidemias (nuevo).
- **Decisiones validadas (12/09/2026):** grupos etarios = los del formulario (13, <1 … 65+, Edad Ignorada); regla «edad ignorada» → columna Hombres confirmada; **consolidación editable por nivel superior** (municipio/región precargan la suma de sus establecimientos y la ratifican/editan, flujo SIVIGILA local→municipal→regional→nacional).
- **Prioridad de diseño:** la base de referencia es la **norma internacional** (OMS/RSPI 2005, CIE) y las **normas y leyes venezolanas** vigentes (MPPS/SIE, LEO 36.579, Manual SIVIGILA). Las capturas sirven de referencia; no son la fuente normativa principal.
- **Implementado:** 5 modelos (`EventoENO`, `ConsolidadoSemanal`, `FilaConsolidado`, `SituacionEspecial`, `AlertaEpidemia`), comando `cargar_eventos_eno` (123 eventos desde EPI-12/EPI-14), `sembrar_demo` (consolidado demo de vigilancia), API `/api/vigilancia/` (eventos-eno, consolidados CRUD, exportar CSV), página `/vigilancia` (matriz 13 grupos × 2 sexos, situaciones especiales, alertas/epidemias, estados BORRADOR/ENVIADO/CERRADO), `/vigilancia/fichas` conserva la carga individual. Todos los endpoints verificados con el cliente de pruebas de Django.

## 7. [COMPLETADO] Configuración del sistema legado (`legancy_conf`)

- **Estado:** completado (19/09/2026) — carpeta `legancy_conf/` creada con plantillas.
- Contenido: `README_legancy_conf.md` (guía y reglas de conexión al Oracle 10g),
  `credenciales.env.ejemplo` (→ `credenciales.env`, no versionado), `tnsnames.ora.ejemplo`
  (→ `tnsnames.ora`, no versionado) y `conectar_legacy.sh` (prueba de conexión con `sqlplus`).
- Seguridad: `.gitignore` raíz ignora `legancy_conf/*.env` y `legancy_conf/tnsnames.ora`.

## 8. [COMPLETADO] Mapa de modelos legados (`models_legacy.py`)

- **Estado:** completado (21/09/2026).
- **App** `legacy` en `backend/` con la generación automática y pruebas:
  - `manage.py mapear_legacy` → genera **`backend/legacy/models_legacy.py`** con un modelo
    `managed=False` por cada una de las **430 tablas/vistas** de `sismai`/`inbdlar1`/`legacy`/`historico`
    (equivalente a `inspectdb` pero con `db_table` calificado por esquema: `"sismai"."ESTABLECIMIENTO"`
    y columna `db_column` en original, porque el nombre de campo va en minúsculas). Todos verificados
    consultables por ORM (`objects.count()` sin errores en las 430).
  - Las clases duplicadas entre esquemas se distinguen con prefijo del esquema (ej. `TUsuarios` (inbdlar1)
    vs `LegacyTUsuarios`). Las tablas sin PK (casi todas en el legacy) reciben **PK nominal** en la primera
    columna, marcada en comentario, para permitir el ORM en solo lectura.
  - Genera también **`legancy/analisis/PRIORIDADES_LEGACY.md`**: inventario priorizado de las 430 tablas
    por tier: **P1 = 32** (dominio/negocio: ESTABLECIMIENTO, USUARIOS, territorio, CIE legacy y las fuentes
    de vigilancia por integrar como RENGLONTELE/CASOS_MMI/M_VIOLENTA/INFORME_EPI), **P2 = 185**
    (operativo/registro y espejos T_*), **P3 = 213** (catálogos/colas/config). Cada P1 con conteo exacto.
  - **Pruebas** `legacy/tests.py` (5, todas pasan): esquemas y total 430, centro 130659 (STATUS='I'),
    YASMINMORB ESTATUS=2, el mapa coincide 1:1 con el catálogo real, y **lectura/escritura en un esquema
    temporal** `zz_test_legacy` que se crea y elimina en la propia prueba (no altera el flujo del sistema;
    correr con `DJANGO_DB_ENGINE=sqlite` para evitar crear base de pruebas en PostgreSQL).
- **Uso previsto:** lectura/auditoría del legado migrado y trampolín del ETL hacia los modelos nuevos
  (`registros`/`vigilancia`/`seguridad`). Los catálogos P1 son la fuente directa para poblar
  `seguridad.Organizacion` (centros) y `territorio.DivisionTerritorial`.

## 9. [COMPLETADO] Lint y pruebas automatizadas

- **Estado:** completado (23/09/2026).
- Backend (Django/DRF) usando `DJANGO_DB_ENGINE=sqlite manage.py test`:
  `./.venv/bin/python backend/manage.py test registros seguridad vigilancia territorio catalogos legacy`
  → **77 pruebas, todas pasan** (72 nuevas + 5 de legacy, 24/09/2026).
  - Base compartida en `backend/tests_sisv.py` (territorio, orgs, usuarios demo, CIE y eventos ENO con
    `setUpTestData`). Para descubrir las pruebas fue necesario añadir `__init__.py` a las apps
    `registros`, `seguridad`, `territorio` y `catalogos` (eran paquetes namespace).
  - `seguridad/tests.py`: login/logout/me, **throttle 429** del login, permisos org/usuarios.
  - `registros/tests.py`: CRUD nacimientos/defunciones/fichas, alcance CENTRO/REGIONAL/todos,
    validación CIE por `FECHA_CORTE_CIE11`, obligación de subgrupo, dashboard por `anio`(todos/particular),
    export CSV con BOM, permisos de configuración.
  - `vigilancia/tests.py`: `eventos-eno`, creación de consolidado que siembra filas, org forzada en
    CENTRO, elección de destino en REGIONAL, org obligatoria en niveles superiores, alcance, permisos,
    export CSV.
  - `territorio/tests.py`: árbol, ruta territorial y permisos CRUD de ASIC.
  - `catalogos/tests.py`: búsquedas CIE-10/CIE-11 y mapeos.
- Frontend (Vitest): `npm test` en `frontend/` → **13 pruebas pasan** (2 archivos).
  - `frontend/src/utils/cie.test.js`: `validarCIE` (CIE-10 obligatorio en históricos, subgrupo
    obligatorio), `versionParaFecha` y `seleccionDesdeRegistro` (con `vi.mock` de la API).
  - `frontend/src/api/sisv.test.js`: `iniciarSesion` (setea CSRF), `listarNacimientos`,
    `exportarReportes` (blob) con `./axios` mockeado.
  - Nada de lint configurado aún (no aplica en este repo); verificación manual sigue siendo
    `manage.py check` y `npm run build` (ambos OK tras los cambios).

## 10. [COMPLETADO] Repositorio Git

- **Estado:** completado (19/09/2026) — repositorio inicializado y publicado.
- Remoto: `git@github.com:RVenegas7/sisv.git`, rama `main`. Llave SSH dedicada `~/.ssh/sisv_github` (registrada en la cuenta RVenegas7; entrada `github.com` en `~/.ssh/config`).
- Commit inicial `bbfe9e0` (backend + frontend + catálogos + vigilancia + migración legacy).
- No versionados (`.gitignore`): `.venv`, `node_modules`, dumps/backups legacy (`legancy/*.DMP|tgz|zip`), `legancy_conf/*.env` y `tnsnames.ora`, `borrar/`.

## 11. [PENDIENTE - REVISAR] Despliegue en producción (Proxmox 9.2)

- **Estado:** pendiente **revisar y explicar mejor**; el usuario no lo entiende por ahora.
- Qué significa (para decidir más adelante): cuando el sistema esté listo, pasará del equipo de desarrollo a un **servidor de producción**, que en este caso sería una máquina virtual con **Proxmox 9.2**. Allí PostgreSQL se instala **nativo** (sin Docker) y la base se exporta/importa con `pg_dump` (no con `mysqldump` como se planeaba antes).
- Se descarta por ahora mientras el proyecto siga en desarrollo local.

## 12. [COMPLETADO] Revisión de seguridad contra ataques

- **Estado:** completado (23/09/2026). Resumen de lo aplicado:
  - **Autenticación global en la API:** `REST_FRAMEWORK.DEFAULT_PERMISSION_CLASSES` =
    `IsAuthenticated`; solo `LoginView`, `LogoutView`, `MeView`, `CsrfView` y `ApiRoot` quedan
    públicos (`AllowAny`). Sin sesión, cualquier dato devuelve `403` (verificado en vivo con curl).
  - **Rate limiting en `/api/auth/login/`:** `seguridad/throttle.py` — 5 intentos/5 min por IP+usuario,
    bloqueo de 15 min → `429`. Probado en unittest.
  - **CSRF:** se quitó `csrf_exempt` de login/logout; el frontend ya envía `X-CSRFToken`
    (interceptor de axios). Verificado el flujo completo login→datos vía curl (cookie + CSRF + Origin).
  - **Sesiones y cabeceras:** `SESSION_COOKIE_HTTPONLY`, `SESSION_COOKIE_SAMESITE="Lax"`,
    `CSRF_COOKIE_SAMESITE="Lax"`, `SECURE_CONTENT_TYPE_NOSNIFF`, `SECURE_REFERRER_POLICY="same-origin"`,
    `X_FRAME_OPTIONS="DENY"`, HSTS cuando `DEBUG=False`.
  - **Permisos finos ya operativos:** crear/editar → TRANSCRIPTOR/CODIFICADOR/DIRECTOR/super;
    eliminar/configurar → DIRECTOR/super; EPIDEMIÓLOGO solo lectura (también en consolidados y ASIC).
    Todo cubierto por las pruebas de §9.
  - **Dependencias auditadas:** `pip-audit` → `sqlparse>=0.6.0` en `requirements.txt` (**0 vulnerabilidades**);
    `npm audit` → `vite ^8.3.0`, `@vitejs/plugin-react ^6.1.1`, `react-router-dom ^7.18.4`
    (**0 vulnerabilidades**). Frontend sin `dangerouslySetInnerHTML` (grep verificado).
  - **Pendiente consciente:** CSP no activado (Vite inyecta estilos; se revisaría en producción Proxmox,
    sección 11). Secretos de BD/sesiones siguen vía `.env` (dotenv ya cargado).

## 13. [COMPLETADO] Responsive (celular / tablet / computador)

- **Estado:** completado (19/09/2026).
- `meta viewport` ya existía en `index.html`. Breakpoints en `styles.css`:
  - **≤1100px (tablet apaisado):** panel lateral reducido a 220px y `main` con menos padding.
  - **≤820px (tablet vertical / celular):** layout de una columna; el `aside.panel-lateral` pasa a
    **drawer deslizable** (`transform: translateX`) con **botón hamburguesa** `menu-boton` fijo y
    `menu-backdrop` para cerrar al tocar fuera; los enlaces de navegación cierran el menú al hacer clic.
    Las tablas (registros, reportes, matriz 13×2, tabla-grupos, tabla-mensual) toman `min-width: max-content`
    dentro de contenedores con **scroll horizontal** (`overflow-x: auto`). Inputs/selects/textareas a
    **16px** (evita el zoom automático de iOS), `.btn-mini` con área táctil mínima y `.pie-form` en columna
    (botones a ancho completo).
  - **≤480px (celular):** `.grid` y `.filtros` a una columna (formularios de carga), tarjetas apiladas,
    stats a ancho completo, jerarquía tipográfica del título y acciones de jerarquía sin flotar.
- Verificación: `npm run build` (vite) sin errores.

## 14. [COMPLETADO] Trabajo del 24/09/2026 — codificación pendiente, solo-Lara y sin demo

> **Cierre (02/10/2026):** todo lo de esta tanda está en el código. Lo que aquí figuraba como
> «pendiente (próxima sesión)» lo cerraron §15 (ASIC↔comunidades y comparativo anual), §17
> (diagnóstico del servidor) y las secciones siguientes. Solo queda el paso manual de actualizar
> el repositorio, que no es trabajo de esta lista.

- **Roles nuevos:** `ROL_VIGILANCIA` (escribe: crear/editar registros, como
  TRANSCRIPTOR/CODIFICADOR/DIRECTOR) y `ROL_SECRETARIA` (solo lectura, no escribe/edita/elimina/configura)
  agregados a `Perfil.ROL_CHOICES` (`backend/seguridad/models.py`), `permisos_de` actualizado y migración
  `0003_alter_perfil_rol` aplicada. `Seguridad.jsx` muestra las descripciones de los roles.
- **Solo datos del estado Lara + sin data demo (guardado):**
  - Criterio acordado: **Centro Lara + domicilio Lara** — eliminar solo los registros cuyo centro de salud
    **no** es del árbol de Lara (raíces DES LARA=67754 y DPS LARA=3441583108) y los de residencia ≠ Lara;
    las defunciones en domicilio con residencia Lara (84.893) se conservan. `estado` en los legacy es la
    **residencia** (madre/fallecido), no el centro.
  - Comando: `backend/registros/management/commands/limpiar_legacy_no_lara.py` (dry-run por defecto;
    `--ejecutar` aplica). **Ejecutado.** Conteos finales: **Nacimientos 438.577, Defunciones 171.115,
    Fichas 0, Consolidados 0**. Se eliminaron los lotes `LOTE-*`, las fichas demo y el consolidado sin
    `legacy_tabla`; **usuarios y organizaciones demo se conservan** (admin, laraepid, hbcentral,
    codificadora, epi, dir, tester_legacy).
- **Bandeja de codificación (`codificacion_pendiente`):** las **49.162 defunciones** pendientes de
  CIE se ven en **`/defunciones` (CargaDefunciones.jsx)** con el filtro **«Solo pendientes de
  codificación»** (checkbox sobre la tabla) y en el nuevo módulo dedicado **`/codificacion`**
  (**Codificacion.jsx**, menú **Registros → Codificación**). Backend: endpoint de defunciones acepta
  `?pendientes=1` (filtra `codificacion_pendiente=True`); **`GET /api/registros/codificacion/`**
  (`CodificacionView`) devuelve `resumen` de pendientes por módulo (defunciones/nacimientos/fichas,
  respetando alcance) más la lista filtrable del módulo (`?modulo=&q=&anio=&pagina=&por_pagina=`,
  paginado). El serializer de `Defuncion` expone `codificacion_pendiente`, `cie10_legacy` y ahora
  `cie11_sugerido` + `cie11_sugerido_detalle` (cross-walk). La bandeja abre cada registro con la
  `SeccionCIE` reutilizable (versión por fecha del evento + `CIESearch`), muestra el CIE legacy y la
  sugerencia, y **edita solo los campos CIE** (PATCH parcial de `version_cie`/`cie10`/`cie11`); al
  guardar, `validar_seleccion_cie` marca `codificacion_pendiente=False`. Se corrigió `_validar_cie`
  para PATCHes parciales sin `fecha_evento` en el payload: ahora usa la `fecha_evento` de la instancia
  para decidir la versión exigida.
- **Exportar BDs a la oficina (24/09/2026):** `dumps/sis_salud_db_20260924.dump` (176M) y
  `dumps/territorio_apn_20260924.dump` (594K) generados con `docker exec sis_postgres_dev pg_dump -U
  sis_user -Fc` + `docker cp` a `dumps/`.
- **Pendiente (próxima sesión):**
  - Módulo CRUD de **ASIC ↔ comunidades del territorio**: asociar a cada ASIC sus comunidades
    (`DivisionTerritorial` nivel COMUNIDAD bajo la parroquia sede), endpoint + UI.
  - Reporte **comparativo entre dos años por semana epidemiológica** con gráfico: series **MMI**
    (fichas materno-infantil de lotes LEGACY-MMI/VIOLENTA), **M** (muertes maternas,
    `embarazo_o_puerperio=True`), **Nacimientos** y **Muertes** (defunciones).
  - Actualizar el repositorio (git add/commit/push) al cerrar esta tanda.

## 15. [COMPLETADO] ASIC ↔ comunidades del territorio y reporte comparativo anual

- **ASIC ↔ comunidades (completado 24/09/2026):**
  - Modelo: M2M `ASIC.comunidades` → `DivisionTerritorial` (nivel COMUNIDAD) relacionada como
    `asics_territoriales`; migración `territorio/0003_asic_comunidades` aplicada.
  - API: `_serializar_asic` expone `comunidades` (id/nombre/codigo) y `comunidad_count` (con
    `prefetch_related`); POST y PATCH de `/api/territorio/asic/` aceptan `comunidades` (lista de ids o
    CSV), validando que sean nivel COMUNIDAD (400 con mensaje si no). `activo` y `centros` se conservan.
  - Frontend: página **`/asic`** (`Asic.jsx`, grupo Sistema) con formulario de creación/edición
    (código, nombre, parroquia sede por cascada estado→municipio→parroquia, establecimientos, director,
    teléfono/email, activo), **checkbox de comunidades** de la parroquia seleccionada y tabla de ASIC con
    ubicación, nº de comunidades y centros. Edición precarga el árbol territorial según la sede.
  - Permisos: administrar ASIC sigue siendo solo `puede_configurar` (DIRECTOR/superusuario).
  - Pruebas: `territorio/tests.py` ampliado (11 pruebas) — asociar comunidades, rechazo de ids de otro
    nivel, limpieza con lista vacía.
- **Reporte comparativo anual por semana (completado 24/09/2026):**
  - Endpoint **`/api/registros/reportes/comparativo/?anio1=&anio2=`** (`ReporteComparativoView`):
    series **nacimientos**, **muertes** (defunciones), **muertes_maternas** (M, `embarazo_o_puerperio=True`)
    y **mmi** (fichas de lotes `LEGACY-MMI`/`LEGACY-VIOLENTA`), por semana epidemiológica (ISO, 1–53),
    respetando el alcance del usuario. Devuelve también totales por año y lista de series listas para el gráfico.
  - Frontend: sección **«Comparativo anual por semana epidemiológica»** en `/reportes` (Reportes.jsx):
    selector de dos años, y por cada serie un `<details>` con resumen (rotulo + totales por año) y un
    **gráfico de líneas SVG** (`GraficoLineas`, sin dependencias): `anio1` línea sólida, `anio2` punteada,
    ejes S semana y leyenda de años. Los 0 se rellenan para las 53 semanas.
  - Nota: la serie **MMI aparece en 0** porque las fichas `LEGACY-MMI`/`LEGACY-VIOLENTA` aún no se cargan
    (el ETL de `CASOS_MMI`/`M_VIOLENTA` → `FichaVigilancia` no se ha ejecutado en producción de datos;
    ver §5); la infraestructura del reporte ya la contempla.
  - Prueba backend `test_reporte_comparativo` (año1=2023 con un nacimiento, series y totales correctos).
- **Estado global del día:** bandeja de codificación (checklist en `/defunciones`), solo Lara + sin demo,
  roles VIGILANCIA/SECRETARIA, exportación de BDs, ASIC↔comunidades y reporte comparativo ya están en el
  código; pendiente solo **actualizar el repositorio** y (opcional) la corrida completa del ETL de vigilancia.

## 16. [SUPERADO POR §17 Y §22] Punto crítico EVENTOS_SINC y verificación MM/MN (24/09/2026)

> ⚠ **DATO DESACTUALIZADO (25/09/2026):** el «espejo `SISMAI.EVENTOS_SINC` con 3.372.065 filas
> estancadas desde 27/08» de este punto ya **no describe la cola viva**. Verificado en el servidor
> real: la tabla fue **DROP y recreada el 21/09 09:08:37** y hoy tiene **16.741 filas**; en
> PostgreSQL la tabla `sismai.EVENTOS_SINC` **ya no existe**. El backlog de 3,37 M solo consta en
> los dumps de los ZIP. Ver **§17** (diagnóstico en vivo del 25/09/2026).

- **Punto crítico EVENTOS_SINC → NO RESUELTO por el envío del 22/09:**
  - El último envío semanal (`routlar1_2292026_1238.ZIP`, 22/09/2026 12:38) fue importado a
    `sis_postgres_dev` (82/82 tablas `legacy`, 27.472 filas) y verificado: consolida **PERIODO=37/2026**
    (T_RESUMEN 10 filas), pero **NO contiene el backlog** — `T_RENGTELE` 5.520 renglones (no millones) y
    `T_EVENTOS` cubre solo 2026-09-16→22 (9.496 filas). El espejo `SISMAI.EVENTOS_SINC` sigue con
    **3.372.065 filas estancadas desde 2026-08-27 12:53:50** (3.359.781 del 27/08 con STATUS NULL);
    `EVENTOS_DBLINK` 2.326.848 y `HISTORICO.EVENTOS_RESP` 1.927.311, ambos 100% STATUS=0.
  - **Scripts de diagnóstico (solo lectura; NO corrigen):** `migracion/verificar_sinc_eventos_sinc.sql`
    (8 secciones: cola, DBLINK/RESP, bitácoras, errores, sobres TEMP, veredicto) y
    `migracion/verificar_sinc_live.sh` (conexión SSH a 192.168.5.200 con sshpass/expect/manual). Validados
    contra el espejo Oracle XE; **pendiente ejecutarlos en vivo** en el servidor (requiere red de
    oficina / VPN y herramienta de contraseña).
  - **Scripts de corrección (24/09/2026, listos para el servidor):**
    `migracion/corregir_sinc_eventos_sinc.sql` + `migracion/corregir_sinc_live.sh`. El SQL hace en
    orden: [A] **respaldo puntual idempotente** de la cola (`EVENTOS_SINC_BK_<AAAA-MM-DD>`, verifica la
    fecha del servidor con `SYSDATE`, no duplica si ya existe y contrasta el conteo contra `EVENTOS_SINC`);
    [B] recompila el esquema `SISMAI` (`DBMS_UTILITY.COMPILE_SCHEMA`) y lista inválidos antes/después
    (referencia: 16 objetos); [C] indicadores de remediación (cola →0 y `TEMP.*` con semanas 29-36);
    [D] **purga comentada** (`TRUNCATE EVENTOS_SINC DROP STORAGE`) que se habilita SOLO manualmente cuando
    el sitio central confirme que la carga del 27-08 llegó por otra vía. Validado el flujo [A]/[B] contra
    el espejo Oracle XE (`sis_oracle_legacy`), respaldo de prueba eliminado después. Ejecutar en vivo con
    `./migracion/corregir_sinc_live.sh` (sshpass/expect/manual), mejor como usuario DBA `oracle`.
  - **Checklist para el día del acceso (oficina/VPN):** 1) `verificar_sinc_live.sh` (estado actual);
    2) si procede, `corregir_sinc_live.sh` (respaldo + recompilar + indicadores); 3) confirmar con el
    sitio central el «último martes bueno» y si llegó el `DOCUMENTO_DENGUE` del 27-08; 4) restaurar el
    componente consumidor (`RoutLar1`/`SincFich`/`plcer1.sql`, `/home/salud/bin`) o el cron, antes de
    descomentar [D]; 5) verificar el envío del martes 29/09 (que lleve el backlog en `TEMP.T_*`).
  - **Pendiente: revisar la generación de los 5 archivos del ZIP del martes** (`routlar1_*.ZIP`):
    `bloqlar1.log`, `copyhistlar1.log`, `repllar1.log`, `routlar1.log` y `routlar1.dmp` (los 5 presentes
    en todos los ZIP de `enviados/`). Verificar en el servidor que el proceso que los produce
    (`RoutLar1`/scripts de `/home/salud/bin`, mtime 2020 según informe §5.1) sigue generándolos
    correctamente el día del envío y que `routlar1.dmp` no crece con el backlog.
  - **Pendiente: revisar los scripts de sincronización en `192.168.5.200` y el archivo que generan
    (mañana en la oficina):** el nivel central indica que **desde legacy hay que correr la sincronización**
    y que **esta genera un archivo**; revisar ese archivo generado. El paso de esa sincronización que
    **falló fue «nacimientos»**: no consiguió el script/archivo que **orquesta los demás** (falta el
    componente que ejecuta todo lo demás, tipo `RoutLar1`/`plcer1.sql` según informe §5.1/§6.1).
  - **Pendiente: definir dónde queda el respaldo de la cola (espacio por red):** la copia de los ~3,37 M
    filas de `EVENTOS_SINC` (≥ ~1-2 GB) se haría **en el equipo local donde corremos los scripts**
    (115 GB libres en `/home`), transfiriéndola **por red desde el servidor** (SSH/scp, el server está en
    `192.168.5.200`); no hay share SMB/NFS actualmente. Confirmar mañana si el servidor permite `scp`
    de la tabla exportada (por ejemplo `exp ... tables=EVENTOS_SINC file=colon_28.X.dmp` y traerla por
    SSH) o si el acceso por red es viable en oficina.
  - **Riesgos de la corrección en vivo (y sus mitigaciones, 24/09/2026):** el script **nunca toca** el
    esquema `TEMP.*` (lo que se exporta al central) ni modifica la cola original (solo la lee y copia);
    la única operación destructiva ([D] TRUNCATE) queda comentada y manual. Los tres riesgos residuales
    reales son: (a) **espacio/undo del respaldo** — copiar 3.37M de filas consume tablespace; mitigado con
    el pre-check `A.0` (listado de tablespaces con <2 GB libres: si no hay espacio, el CTAS falla limpio y
    se detiene, no rompe la app); (b) **`COMPILE_SCHEMA` bloquea objetos en uso** — mitigado con
    advertencia de ejecutar en **ventana de mantenimiento** (fuera de operación y del `exp` diario de las
    13:00); (c) **colisión con el respaldo lógico diario de las 13:00** (`exp respaldo/respaldo`, ~1.2 GB
    y undo_retention=900 s con riesgo ORA-01555) — mitigado ejecutando la corrección en madrugada o lunes
    tarde. En todos los casos el peor escenario es un error controlado (ORA-0165x/ORA-1555) que **no
    daña** el sistema ni el envío; los objetos que sigan inválidos tras [B] quedan igual que ahora.
  - **Pendiente (seguimiento 29/09/2026):** el envío automático del martes 29/09 **solo llevará lo que esté
    en `TEMP.T_*`** (lo nuevo desde el último ruteo); **sin intervención manual en el servidor (reprocesar
    `EVENTOS_SINC` / migración Fase 0 del PLAN_CORTE) el backlog NO llegará** al nivel central.
- **Verificación MM/MN con la Lcda (24/09/2026):** reporta **MM=0 y MN=228** acumulado 2026→semana 37.
  - Hallazgo: **la BD SISV tiene defunciones solo hasta el 27/08/2026** (`sismai.CERTIFICADO`: max
    `FECHAOPERACION` 16/09, max `FECHA_M` 27/08) — el mismo corte del punto crítico. Semanas 36-37 sin datos.
  - Con la data existente a 2026→SE35: MM (flag `embarazo_o_puerperio`) = **7** (todas pendientes de
    codificación, 6 Lara + 1 Portuguesa), MN (edad 0-27 días con `fecha_nacimiento`) = **213**. No cuadra
    con MM=0/MN=228: faltan las semanas 36-37 (~400 defunciones) y ~15 defunciones neonatales no
    clasificables (sin fecha de nacimiento ni CIE, `codificacion_pendiente=t`).
  - **Pendiente:** el tablero/reportes no exponen **MN**. Adicionar serie **`muertes_neonatales`** (edad
    0-27 días) a `ReporteComparativoView`/dashboard y considerar MM=**codificadas/confirmadas** (hoy el
    reporte usa el flag bruto del certificado, que incluye puerperio/pendientes). Reconciliar con la Lcda
    qué fuente oficial usar (ENO semanal vs certificados).
- **MM/MN implementado (24/09/2026):** serie `muertes_neonatales` (MN, 0-27 días) + MM restringida a
  **codificadas** (`codificacion_pendiente=False`) en `ReporteComparativoView`/`DashboardView`; tarjetas
  «MM codificadas»/«MN (0-27 días)» en `Tablero.jsx`; ayuda y `details` en `Reportes.jsx`. Auditoría
  `auditoria/*.csv` (6 pendientes + 1 codificada + 213 MN) con regenerador `auditoria/exportar_auditoria_mm_mn.py`.
  **Descuadra con la Lcda (MM=0/MN=228)** por el corte 27/08 (faltan SE36-37). Verificado: 77/77 tests + build.
- **Organizaciones asignadas a legacy (24/09/2026):** comando `asignar_organizacion_legacy [--ejecutar]` crea
  org CENTRO bajo Dir. Epidemiología Lara por cada establecimiento del árbol Lara presente en los registros
  (414 creadas, 182 reutilizadas/deduplicadas por nombre normalizado) y asigna `organizacion_id` a
  **nacimientos 438.577 / defunciones 86.223** (fichas legacy no traen centro); las 84.892 defunciones de
  domicilio quedan sin org y agrupan por residencia (Lara). El dashboard/reportes ahora agrupan
  `por_estado` por **`organizacion__estado`** (evento) con fallback al estado del registro
  (helper `_por_estado_evento`, COALESCE) → todo Lara; `por_centro` muestra los centros reales. Backend
  reiniciado (pid 34702). Verificado: 77/77 tests + build + dashboard 2026 `{'Lara': 15629}`.
- **Reporte «residentes de otros estados» (24/09/2026):** endpoint `GET /api/registros/reportes/residentes/`
  (`desde`/`hasta`) + vista `ResidentesOtrosEstadosView` (helper `_residentes_otros_estados`) que agrupa
  nacidos/fallecidos ocurridos en el estado predeterminado (Lara, derive del alcance del usuario) **con
  residencia en otro estado**, por estado de residencia **mayor→menor**. En `Reportes.jsx` checkbox
  «Residentes de otros estados (evento en Lara)» (usa `desde`/`hasta` del filtro, respeta alcance).
  2026 en BD: nac 139 residentes externos (Yaracuy 95, Portuguesa 28…) y def 155 (Portuguesa 77,
  Yaracuy 21…). Nota: en nacimientos `estado` hereda la residencia de la madre solo cuando no hay
  localidad de ocurrencia, por eso el granular de «residencia» es aproximado.
- **`repllar1.log` ausente en envíos post-corte (24/09/2026):** en `enviados/` TODOS los ZIP pre-críticos
  (15/10/2025…04/08/2026, 10 archivos) traen **5 archivos**; el contenido de `repllar1.log` (24.237 B) es la
  bitácora de la fase de **replicación/poblado de `TEMP.T_*`** (crea tablas + conteo por sobre que coincide
  exacto con los `filas exportadas` de `routlar1.log`). Los envíos del **08/09, 16/09 y 22/09** solo traen
  **4 archivos (sin `repllar1.log`)** y `routlar1.log`/`bloqlar1.log` pasan a español (cambió NLS_LANG).
  → **SÍ se relaciona con el hallazgo crítico:** la desaparición del log coincide con el corte del motor de
  sincronización (27/08/2026): esa fase ya no se ejecuta ni deja bitácora en el envío. **Monitorizar en el
  próximo envío:** el ZIP debe llevar los 5 archivos; si falta `repllar1.log`, la replicación no corrió.
- **Línea base pre-crítica validada → contrato del sobre DETERMINADO (24/09/2026, tarea 3):** importada
  `enviados/routlar1_482026_1526.ZIP` (**04/08/2026, SE-32**, último envío completo pre-corte) en Oracle XE
  (`gvenzl/oracle-xe:11.2.0.2`, contenedor `sis_oracle_legacy`, esquema `IMPORT29`: 82 tablas `T_*`) y
  contrastada con espejo `sis_postgres_dev`. **Hallazgo clave:** el sobre NO se arma por fecha del
  certificado; replica **el estado consolidado de las filas que tuvieron ≥1 evento en `EVENTOS_SINC`
  durante la ventana del ruteo** — `T_EVENTOS` del propio ZIP es el manifiesto exacto de lo que viaja
  (columnas `TABLA`+`ID`+`EVENTO` 1=INSERT/2=UPDATE+`FECHA`, ventana 29/07→04/08; también 3=DELETE,
  `STATUS`, `AMS`). **Regla validada al 100%:** «viaja la fila si su **último** evento en la ventana es
  INSERT(1) o UPDATE(2); si el último es DELETE(3) no viaja» → reproduce EXACTO los conteos del
  `routlar1.log`: `CERTIFICADO` 398, `CERTNACIMIENTO` 422, `DOCUMENTO` 413 (2 deletes excluidos),
  `RENGLONTELE` 5746 (32 deletes excluidos), `CAUSA_M`/`RENGLON_EPI15`/`CASOSMMI` 198/429/24,
  `MONITOR_BASEDEDATOS` 49, etc. (23 tablas con filas; `T_AUDITORIA` 9118 viaja completa sin eventos).
  El sobre del 04/08 incluye además pendientes acumulados previos (5 certificados con último evento fuera
  de la ventana RESP) → usa la cola **completa** (`EVENTOS_SINC`), no solo la ventana RESP. Todos los IDs
  existen en PG (`CERTNACIMIENTO` 438.910 / `CERTIFICADO` 173.391): 422/422 y 398/398. **Comando
  construido:** `manage.py exportar_rutalara --semana 2026-W32` (o `--desde/--hasta`; sin rango = cola
  completa; `--eventos <schema.tabla>`, default `sismai.EVENTOS`; `--salida DIR`; `--solo-eventos`).
  Emite ZIP con `T_EVENTOS.csv` + CSV por tabla `T_*` (columnas del spec
  `backend/registros/data/rutarala_spec.json`, de `schema_routlar1.sql`) + `_conteos.txt`. Validado con el
  manifiesto del sobre cargado en `sismai.eventos_se32` (9.862 eventos): 9531 filas viajeras, conteos
  idénticos al sobre salvo `RENGLONTELE` 5741 vs 5746 (5 renglones eliminados después del cierre del
  sobre, verificados con evento 1+3 del 04/08 en `EVENTOS_RESP`). El generador T_* de SISV debe emitir por
  eventos de modificación (INSERT/UPDATE + fechas), no por `FECHAOPERACION`/`FECHADEFUNCION`, y enlaza
  directamente con el punto crítico (la cola `EVENTOS_SINC` estancada es la fuente de verdad del sobre).
  Los ZIP del 08/09/16/09 y 22/09 (4 archivos) son posteriores al corte y **no** deben usarse como
  referencia.
- **Validación automática `exportar_rutalara --comparar` (24/09/2026):** el comando acepta
  `--comparar <routlar1_*.ZIP>` y parsea su `routlar1.log` para comparar conteos por tabla. Contra el ZIP
  SE-32 con el manifiesto completo (`sismai.eventos_se32`, 9.862 eventos): **81/83 tablas coinciden
  EXACTO** (T_EVENTOS 9862, CERTIFICADO 398, NACIMIENTOS 422, RESUMEN 9, USUARIOS 7, etc.). Dos DIF
  esperados y explicados: (1) `T_AUDITORIA` 9118 vs 0 — viaja **completa** sin eventos (bitácora), la
  fuente `AUDITORIA` no está espejada en `sismai` (falta por mapear/copiar en SISV); (2) `T_RENGTELE`
  5746 vs 5741 — 5 renglones con evento 1+3 del 04/08 (borrados justo después del corte; el sobre refleja
  el estado a 15:26 y el espejo PG el estado actual). El contrato queda **cerrado**: la regla «último
  evento 1/2 en el período = viaja» es la correcta. `T_EVENTOS` del generador lleva TODOS los eventos del
  período (1/2/3), como el manifiesto real.

---

## 17. [DIAGNÓSTICO CERRADO — el seguimiento vive en §22] Diagnóstico en vivo del servidor SISMAI (25/09/2026)

Trabajo realizado **en el servidor real** `192.168.5.200` (Oracle 10.1.0.3.0, SID `lar1`), con
acceso SSH de solo lectura. **No se ejecutó ningún DDL ni DML en producción.** Continúa y
**corrige** lo registrado en §16.

### 17.1 La cola viva ya NO tiene el backlog — fue destruida

- `SISMAI.EVENTOS_SINC` tiene **16.741 filas**, todas con `FECHA = 2026-09-21 09:08:37`
  (`REG_VACUNACION` 9.876, `PACIENTE_FICHA_EPI` 5.226, `PACIENTE_COND_ESPE` 1.639; `STATUS` NULL).
- El objeto (y `HISTORICO.ERRORES_SINC`) fue **creado** el `2026-09-21 09:08:37` → coincide con
  `SincFich/crear.sql`, que hace `DROP TABLE` y recrea. **No fue un TRUNCATE ni un drenaje.**
  Los 3,37 M de §16 **ya no existen en la cola viva**; el único soporte local son los ZIP.
- `SISMAI.EVENTOS_SINC` **no tiene ninguna restricción ni índice** (`USER_CONSTRAINTS` y
  `USER_INDEXES` vacíos): sin clave única `(TABLA,ID)`, cualquier reejecución duplica en silencio.
- Sin eventos posteriores al 21/09: el motor sigue sin programación visible en el servidor Linux.
- Espejo en PostgreSQL (verificado 25/09): `sismai."EVENTOS"` **0**, `legacy."T_EVENTOS"` 7.802,
  `inbdlar1."T_EVENTOS"` 18.680 → **PG no contiene el backlog**; no sirve como sustituto.
  (Nota de nombres: el esquema es legacy con mayúsculas, requiere comillas dobles en psql.)

### 17.2 Los ZIP del 21/09 capturaron el backlog, pero no prueban su recepción

| ZIP | hora | contenido relevante |
|---|---|---|
| `routlar1_2192026_854_sincdoc.ZIP` | 09:02 | `T_EVENTOS=3.391.421` |
| `routlar1_2192026_854_sincnata.ZIP` | 09:05 | `T_EVENTOS=3.391.421`, tablas de natalidad = **0** |
| `routlar1_2192026_854_sincmort.ZIP` | 09:07 | `T_EVENTOS=665.254`, `T_CERTMORT=136.210` |

Los tres son **exportaciones, no mecanismos de ejecución**. Secuencia: 09:02–09:05 capturan
3.391.421 eventos, y la cola se recrea a las **09:08:37** → consistente con una captura del
backlog, pero **no demuestra que el nivel central lo recibiera**. `sincmort` terminó con
`ORA-01408` no fatal.

> **Contexto del usuario (25/09/2026):** el nivel central **sí ha recibido los comprimidos de los
> martes**. La instrucción fue «correr la sincronización desde el menú»; eso se ejecutó el
> **lunes 21/09** y lo que falló fue **solo la sincronización de natalidad**, por no encontrar el
> orquestador. → **La carga del backlog no es el problema pendiente**; el pendiente es natalidad y
> el motor. Queda por confirmar si el central recibió además el sobre del lunes 21/09.


### 17.3 Natalidad: falta el paso de encolado, no el exportador

- No existe `routnata.sql`; la guía oficial indica que la sincronización se dispara desde el menú
  Windows de `SistemaTransferencia.exe`. `cr_repli_nata.sql` solo crea `TEMP.*` desde eventos
  **ya encolados** → el fallo fue el encolado previo.
- Alcance del encolado (calculado en vivo, solo lectura): `CERTNACIMIENTO` 429.577,
  `NAC_MADRE` 429.594, `NAC_RNACIDO` 429.583, `NAC_ANULADOS` 6.398 → **1.295.152 eventos**.
  Hay **320 certificados** 2010+ sin madre o sin recién nacido que el criterio original no envía
  (decisión funcional, no se tocó).
- Defectos de los scripts originales `plcna1/plnma1/plnrn1/plnan1`: sin guarda de duplicados,
  `V_I NUMBER(3)` sin inicializar (nunca hay commit → 1,3 M de filas en una transacción),
  `plcna1` incrementa `V_I` dos veces, y `EXCEPTION...GOTO M_MODIFICA` reintenta en bucle infinito.
- **Candidato no destructivo creado y validado: `migracion/encolar_natalidad_legacy.sql`**
  (modo seguro por defecto `V_EJECUTAR:=0`; dedup por `MINUS`; lote 5.000; sin `GOTO`).
  **NO ejecutado contra `SISMAI.EVENTOS_SINC`.** Validado solo contra tablas de prueba del usuario
  `RESPALDO`: dry-run 0 escrituras → 1ª corrida 29.683 → 2ª y 3ª corrida **0** (dedup probada),
  0 duplicados. Trampa medida: `NOT EXISTS` correlacionado sin índice = O(n·m) (>10 min);
  con `MINUS` el mismo conteo baja a **0,95 s**. Ritmo: ~480 filas/s → el lote completo ~**45 min**.

### 17.4 Respaldo verificado

`/home/informatica/Documentos/puente/sincronizado/respaldo_20260925/` — **10 archivos, 10/10
SHA-256 verificados** tras la copia: los 3 ZIP, `eventos_sinc_20260925.csv` (las 16.741 filas
actuales, volcado con `SPOOL` en solo lectura), el script candidato, la evidencia de validación,
el diagnóstico, los SQL, la guía oficial, el informe y el manifiesto. **No es un dump completo de
la BD**: cubre los artefactos de sincronización, no las 430 tablas del legado.

### 17.5 ⚠ Hallazgo de seguridad: cuentas de aplicación con rol DBA

`SISMAI` y `TEMP` tienen el **rol `DBA`** concedido (`dba_role_privs`, verificado 25/09). Son
cuentas de aplicación, no administrativas. Agravantes:
- `System.cfg` guarda la clave **en texto plano** con permisos `-rw-r--r--` (legible por
  cualquier usuario del servidor, incluido `respaldo`).
- Ese `System.cfg` es una **copia de abril de 2020** y su clave ya **no valida**
  (`ORA-01017`); la app real corre en el cliente Windows `DESKTOP-2UMA2G6` con su copia local.
  La clave vigente de `SISMAI` se desconoce (probablemente rotada sin actualizar el archivo).
- 5 intentos fallidos con la clave de 2020 **no bloqueaban** las cuentas (`SISMAI`/`TEMP` OPEN;
  `FAILED_LOGIN_ATTEMPTS` del profile, a revisar).
- **PENDIENTE DE AUTORIZACIÓN (no ejecutado):** `REVOKE DBA FROM SISMAI, TEMP` sustituyéndolo por
  los privileges mínimos que la app use; rotar las claves de `SISMAI`, `TEMP` y `oracle` (las
  tres pasaron en claro por la sesión); `chmod 600` en `System.cfg` o mover las credenciales al
  cliente Windows; restringir el acceso SSH de `respaldo` a `/home/salud`.
- **Cómo actuar como DBA en ese servidor:** solo la cuenta de SO **`oracle`** (uid 1002, único
  miembro del grupo `dba`) → `sqlplus / as sysdba`. `salud` y `respaldo` solo están en `users`,
  y `respaldo` no tiene `sudo` (el binario no existe). El SID por defecto de `lar1` es `lar1`
  (`@lar1` da `ORA-12154`, no hay alias TNS).

### 17.6 Pendientes de esta sesión (requieren autorización)

1. Confirmar si el nivel central recibió además el sobre del **lunes 21/09** (además de los de
   los martes, que según el usuario sí llegaron). Si no lo recibió, decidir si se recarga desde
   el respaldo **antes** de encolar natalidad.
2. Encolar los 1.295.152 eventos de natalidad (usuario de aplicación, ~45 min, ventana de
   mantenimiento, cola respaldada, **nunca** junto a `crear.sql`).
3. Índice único `(TABLA, ID)` sobre `EVENTOS_SINC` (DDL, evita duplicados silenciosos).
4. Revisión de privileges de `SISMAI`/`TEMP` y rotación de credenciales expuestas.
5. Importación de los `.dmp` a PostgreSQL: sigue **sin herramienta** (`oracledb` falla en modo
   Thin por cifrado obsoleto; no hay `imp`/`exp`/Instant Client). PostGIS + staging ya resueltos.

### 17.7 Plan para el lunes 28/09 — encolar natalidad y qué avala el martes 29/09

**Antes de encolar, verificar esto (es lo que decide si el martes funciona):**

- ⚠ **`repllar1.log` ausente desde el 08/09** (§16). Ese log es la bitácora de la fase que
  **copia la cola a `TEMP.T_*`**, y los envíos del 08/09, 16/09 y 22/09 traen 4 archivos en vez de
  5. **Si esa fase no corre, encolar el lunes no sirve de nada**: los 1.295.152 eventos quedan en
  `EVENTOS_SINC` y el martes no viajan. Hay que confirmar si `repllar1` (componente en
  `/home/salud/bin`, cron, o el paso equivalente de `SincFich/plcer1.sql`) se está ejecutando, y
  revisar el ZIP del **próximo martes anterior (22/09)** para ver si repone el quinto archivo.
- Verificar que el nivel central sigue esperando los **5 archivos** del sobre (los mismos que
  dejó de traer `repllar1.log`); el usuario pregunta si el nivel superior sigue bien: hoy
  **no está verificado**, y la evidencia de §16 apunta a que viene incompleto desde el 08/09.
- Encolar **antes** del corte del martes. Ideal: lunes.

**Ejecución del encolado (con el sistema en uso):**

- Se puede con los usuarios trabajando: son `INSERT` en una tabla **sin índices ni
  restricciones**, no bloquea a nadie.
- **Riesgo de rendimiento:** con solo 429.500 filas de prueba la base ya mostró esperas por
  `log buffer space`. Con 1,3 M puede degradar el servicio → hacerlo **en la tarde, fuera de las
  horas de carga**, con el `exp` diario de las 13:00 en mente (colisión de recursos).
- **Se puede abortar sin consecuencias graves:** confirma por lotes de 5.000 y deduplica por
  `MINUS`, así que relanzar continúa donde se quedó sin duplicar. Aun así, un corte deja natalidad
  **parcial** en la cola, que el martes enviaría incompleta.
- Secuencia: 1) guardar la salida del dry-run; 2) confirmar que el respaldo de la cola está
  intacto (`respaldo_20260925/eventos_sinc_20260925.csv`, 10/10 SHA-256); 3) ejecutar con el
  usuario de aplicación; 4) verificar que `TABLA+ID` no tiene duplicados y que el conteo final
  cuadró con lo anunciado.

**Qué espera el nivel central:** el sobre del **martes 29/09** llevará lo que esté en
`TEMP.T_*` ese día. El encolado del lunes es lo que hace que natalidad aparezca ahí — **solo si
`repllar1` corre**.

### 17.8 Respaldo total Oracle → PostgreSQL

- **Bloqueado por herramienta, no por datos.** `oracledb` falla en modo Thin (protocolos de
  cifrado obsoletos en Oracle 10g); no hay `imp`/`exp` ni Instant Client en el equipo. Sigue la
  regla de AGENTS.md: Thick con Instant Client antiguo, o pedirle al DBA que exporte.
- Ya está en PostgreSQL lo esencial: **nacimientos 438.577, defunciones 171.115** y el espejo de
  las 430 tablas legacy mapeadas. Falta **completar el espejo** de lo que no se importó.
- Camino más limpio si se quiere el total: el DBA corre `exp` por esquemas y se traen los `.dmp`
  (los de los ZIP son solo `TEMP.T_*`, no la base entera). Alternativa sin Oracle: que el DBA
  exporte CSV por tabla y usar el ETL ya construido.


### 17.9 Limpieza de la prueba (hecho)

- Sesión `sqlplus` huérfana en el servidor (SID 92, `SERIAL#` 36010) por un `INSERT` de prueba
  que sobrevivió al aborto del cliente: eliminada con `ALTER SYSTEM KILL SESSION` y
  `RESPALDO.TMP_ES` borrada. `EVENTOS_SINC` verificada intacta (16.741 filas).

### 17.10 Quién genera `repllar1.log` (26/09/2026) y guion de reconocimiento

**Qué es el archivo (analizado sobre `enviados/routlar1_482026_1526.ZIP`, el último sobre completo):**
`repllar1.log` es el *spool* de `sqlplus` de la **fase de replicación**: 83 `CREATE TABLE` + 86
`CREATE INDEX` (las `TEMP.T_*`) y, al final, los conteos por tabla que coinciden **exactamente** con
las «filas exportadas» de `routlar1.log` (`T_CERTMORT` 398, `T_CAUMMEDI` 769, `T_CERTNACI` 422,
`T_AUDITORIA` 9118). Es decir: **es el paso que arma `TEMP.T_*` desde `SISMAI.EVENTOS_SINC`**. El
sobre solo *recoge* los logs que existen, por eso desde el 08/09 vienen 4 archivos y los datos
viajan degradados (`T_CERTMORT` 398→159, `T_CAUMMEDI` 769→456 entre el 04/08 y el 08/09).

**Quién lo corre — no es el servidor Linux:**
- El cron de `srvsis` solo tiene el respaldo de las 13:00; `/home/salud/bin` está vacío y
  `SincFich/*` / `RoutLar1/*` están sin ejecutar (mtime 2020-04-04) → el motor no está instalado
  ni programado en el Linux.
- La guía oficial (y el fallo del 21/09) apunta al **cliente Windows de la sede**:
  `SistemaTransferencia.exe`, cuyo «menú → correr la sincronización» dispara los scripts
  `SincFich` (`plcer1.sql`, `cr_repli_*.sql`) y luego `RoutLar1` (exp de `TEMP.T_*` + ZIP de los
  5 archivos). Pistas de que el arranque es externo: `expbdsismai.bat` con `pscp -pw` y el share
  Samba `Salud` → `/home/salud/Aplicaciones` (readonly, user `salud`).

**¿Se puede correr a mano sin riesgo? No, no a ciegas:**
1. **No tenemos el script**: vive en el cliente Windows / en el share `Salud`. Hay que leerlo
   (`grep -nE "TRUNCATE|DELETE|DROP|spool"`) antes de tocar nada.
2. **El ciclo trunca la cola** (§5.1: exporta → envía al central → trunca). Si el `TRUNCATE` está
   dentro del paso `repl` y el central no ha confirmado el sobre del 21/09, se pierden las 16.741
   filas. No está verificado en qué paso está.
3. **El envío al central lo hace la app, no el script**: un `repl` manual llena `T_*` pero no
   entrega nada; y si luego corre la app, podría mandar un sobre duplicado o incompleto.
4. Rendimiento: con 429.500 filas de prueba ya hubo espera por *log buffer space*.

**Ruta segura (oficina, con autorización expresa):** (a) copiar el script en solo lectura y revisarlo;
(b) correr **solo los SELECT** de conteo; (c) si hay que producir `T_*`, con el truncate comentado y
la cola ya respaldada (`respaldo_20260925/eventos_sinc_20260925.csv`, 10/10 SHA-256); (d) mejor que
lo lance `SistemaTransferencia.exe`, que es lo que el central espera, y verificar que el ZIP traiga
los **5** archivos.

**Guion de reconocimiento listo (solo lectura, sin riesgo con el sistema en uso):**
- `migracion/recon_repllar1.sh` → wrapper SSH (usa `sshpass`; sin él imprime las órdenes manuales).
  Reporte en `auditoria/recon_repllar1_<AAAAMMDD>.txt` (ignorado por git: puede traer usuarios
  legacy y rastros de comandos con credenciales).
- `migracion/recon_repllar1_remoto.sh` → en `srvsis`: rutas del orquestador, cron/at/init, dónde y
  de qué fecha están los 5 logs del sobre, procesos, `.bash_history`, Samba, disco.
- `migracion/recon_repllar1.sql` → 9 secciones de solo lectura: huella de `repl` en `TEMP.T_*`
  (`LAST_DDL_TIME` y conteos por día), conteo real de cada `T_*`, ventana de `T_EVENTOS`, si el
  motor (objetos con `%SINC%`/`%REPLI%`/`%PLCER%`/`%TRANSF%`) existe y está `INVALID`, y quién
  tiene privilegios sobre `TEMP`.
- **Las tres respuestas a buscar:** (1) qué archivo menciona `repllar1` y quién lo lanza;
  (2) si `TEMP.T_*` no se recrean desde el 08/09 → `repl` no corre → encolar natalidad el lunes no
  serviría; (3) si el motor está inválido, nadie podrá correrlo ni queriendo.
- Validado el `.sql` contra el espejo `sis_oracle_legacy` como DBA y como usuario sin privilegios
  (corregidos 6 errores reales: `ALL_TABLES` no tiene `LAST_DDL_TIME`, `SYS_CONTEXT(...,'SERIAL')`
  no existe en 10g, `ALL_JOBS.JOB_NAME` y `ALL_TAB_PRIVS.TABLE_OWNER` inválidos → `TABLE_SCHEMA`).
  Espejo restaurado y contenedor detenido. **Pendiente de ejecutarlo en vivo en la oficina.**

### 17.11 Orden del lunes 28/09: qué corrige qué

**Los scripts por sí solos NO corrigen la situación: son diagnóstico (solo lectura).** Su valor es
quitar la incógnita de §17.7 **antes** de tocar la cola, para no encolar 1,3 M de eventos que no
van a viajar. La corrección en sí la hace el componente faltante (el `.exe` de Windows o el cron),
no estos archivos.

**Orden (regla: no pasar al paso 3 sin respuesta del paso 1):**

1. **Reconocimiento** — `./migracion/recon_repllar1.sh` (no cambia nada, se puede con el sistema en
   uso, incluso con usuarios capturando). Responde: ¿corre la fase `repl`?, ¿quién la lanza?,
   ¿el motor está inválido?
2. **Decidir según el resultado:**
   - `TEMP.T_*` recreadas en la última corrida → `repl` funciona y el problema es el **arranque**:
     restaurarlo (cron o `SistemaTransferencia.exe` del cliente Windows) → seguir al paso 3.
   - No se recrean **y** el motor está `INVALID` → el DBA recompila; sin eso no hay sincronización.
   - No se recrean **y** el script no está en el servidor → traerlo del share `Salud`, **leerlo**
     (`grep -nE "TRUNCATE|DELETE|DROP|spool"`) y decidir: correrlo tal cual con la cola respaldada,
     o escribir un equivalente controlado sin `TRUNCATE`.
   - El archivo que menciona `repllar1` **no existe en el Linux** → el motor vive solo en el PC de
     la sede: la sincronización se dispara **desde el cliente Windows**, no desde el servidor.
3. **Encolar natalidad** (1.295.152 eventos) solo con el paso 2 resuelto y la cola respaldada
   verificada (`respaldo_20260925/eventos_sinc_20260925.csv`, 10/10 SHA-256), en la tarde y fuera
   de las horas de carga.
4. **Verificar el sobre del 29/09:** 5 archivos, `repllar1.log` presente y `T_EVENTOS` con la
   natalidad. Si el nivel central lo rechaza o no lo recibe, **escalar al soporte SIS/Centura**:
   ningún componente local puede forzar la recepción del sobre.

**Expectativas realistas:** con los pasos 1 y 2 el martes 29/09 debería volver a salir un sobre
completo (5 archivos). Si el generador resulta ser el `.exe` de Windows y no está disponible en la
sede, el plan B es escribir un script propio que arme `TEMP.T_*` desde la cola — se puede, pero
**sin `TRUNCATE` y con revisión del DBA**; no antes.

---

### 17.12 Plan B: `replicar_controlado.sql` (26/09/2026) — listo, NO ejecutado

**Estado: el script existe y está probado; nunca se ha ejecutado contra `192.168.5.200`.** Es el
plan B de §17.11: reconstruir el contenido de `TEMP.T_*` desde `SISMAI.EVENTOS_SINC` porque la fase
original (`plcer1.sql` / `cr_repli_*.sql`) no está disponible y es justamente la que se perdió el
08/09/2026.

- `migracion/replicar_controlado.sql` — el bloque PL/SQL (un solo archivo, sin dependencias).
- `migracion/replicar_controlado_live.sh` — wrapper SSH. Es la **única puerta de entrada**: exige
  las tres condiciones y la frase `AUTORIZAR_PLAN_B_REPLICA_LARA`.

**Regla replicada** (la única verificada al 100 % contra el sobre del 04/08/2026,
`enviados/routlar1_482026_1526.ZIP`, y la línea base de §17.2): viaja la fila si su **último** evento
en la cola es `INSERT(1)` o `UPDATE(2)`; si el último es `DELETE(3)` no viaja. Se replica el **estado
consolidado actual** de la fila de origen, y el manifiesto se arma con la **cola completa** (no solo
la ventana de la semana). Comprobado en el sobre: las 5 filas de `T_CERTMORT` del 04/08 tienen
`ID 20-24`, inserted el 04/08 — días y semanas después del rango del sobre.

**Alcance real (23 de 83 tablas).** Cubre los 23 mapeos `TABLA → origen → T_*` de
`backend/registros/data/rutarala_spec.json`. **No** cubre las ~60 `T_*` restantes (las que llenaba
`copyhist`, p. ej. `T_AUDITORIA`, que en el 04/08 viajaron enteras y sin eventos), **no** las crea (el
DDL de `legancy/analisis/schema_routlar1.sql` está truncado: recrearlas sería inventar estructura) y
**no** trunca la cola. Por eso el sobre que arme este plan B **no es equivalente** al original: es
una recuperación parcial, y así hay que decirlo al reportar.

**Garantías del script:**
- No escribe nada en `SISMAI.*`: solo `SELECT` sobre las tablas de origen. La cola queda **intacta**
  (es el único soporte que queda de los 3,37 M del 27/08, con SHA-256 verificado).
- Sin DDL, sin `TRUNCATE`, sin envío al central (eso lo hace la aplicación).
- **Idempotente:** borra de `TEMP.T_*` solo los IDs que va a insertar y los reinserta; las filas de
  `TEMP` que no están en la cola **no se tocan**. Probado: con un ID previo en `T_CERTMORT` y una fila
  previa en `T_EVENTOS`, la reejecución los conservó y no duplicó nada.
- `COMMIT` por tabla: si se interrumpe, quedan las ya confirmadas y se relanza. Error en una tabla →
  `ROLLBACK` de esa tabla y sigue; el wrapper aborta si la salida trae `ERROR`.
- Modo seguro por defecto (`V_EJECUTAR := 0` = solo informe). El archivo del repositorio **siempre**
  queda en 0; la copia temporal es la única que va a 1.
- **El manifiesto `T_EVENTOS` es una copia de TODA la cola** de las 23 `TABLA` del mapeo (borra esas
  filas y reinserta todas), no solo de las claves que viajan. No es una decisión de diseño: es lo que
  hacía la fase original, que recreaba la tabla en cada corrida. Verificado contra el sobre del
  04/08/2026: sus 9.862 eventos incluyen los de los **34 IDs cuyo último evento es `DELETE(3)`**
  (57 de `RENGLONTELE`, 3 de `DOCUMENTO`) — 60 eventos que no viajan a ninguna `T_` pero cuya
  historia tiene que ver el nivel central. Por eso se quitó el parámetro `V_RELLENAR_T_EVENTOS`
  (antes en 0 = refresco parcial, que dejaba filas de corridas anteriores que volverían a viajar en
  el sobre; en 1 = recarga completa): hacer siempre lo segundo era lo correcto.

**Por qué una sola pasada analítica y no `NOT EXISTS`:** `EVENTOS_SINC` no tiene ningún índice
(§17.2), así que un `NOT EXISTS` correlacionado sobre `(TABLA, ID)` es cuadrático sobre 1,3 M de
eventos (mismo aviso que en `encolar_natalidad_legacy.sql`). El lote se resuelve con
`ROW_NUMBER() OVER (PARTITION BY ID ORDER BY FECHA DESC NULLS LAST, ROWID DESC)`.

**Salvedades que el DBA tiene que confirmar antes de ejecutar:**
1. Los 3 valores de `TABLA` sin mapeo que hay hoy en la cola —`REG_VACUNACION`,
   `PACIENTE_FICHA_EPI`, `PACIENTE_COND_ESPE` (16.741 filas)— **no se replican**. La sección [5] del
   informe propone candidatos por coincidencia de columnas, pero qué `T_` corresponde a qué `TABLA`
   es una decisión **funcional**: la tiene que dar el soporte SIS/Centura, no se deduce de la BD.
2. Si una tabla se salta por «exige NOT NULL sin origen», **no se fuerce**: significa que ese mapeo no
   es 1:1 y la lógica original hacía transformaciones, no copia.
3. `T_EVENTOS` se asume con las columnas `TABLA, ID, EVENTO, FECHA, STATUS, AMS`. **Verificado el
   26/09 contra la tabla real** (el dump del 04/08, en `IMPORT29` del espejo): son exactamente esas
   6, en el orden `TABLA, EVENTO, FECHA, ID, STATUS, AMS`, con `AMS VARCHAR2(12)` nullable. Queda por
   confirmar solo la estructura de `SISMAI.EVENTOS_SINC` en el servidor, que en el espejo es sintética.
4. El **costo**: sin índices en la cola, la primera pasada puede tardar. Correr primero el `informe` y
   medir; si la cola llega a 1,3 M (post-encolado de natalidad), repetir el cálculo en el servidor.

**Orden de ejecución (oficina/VPN):**

```bash
# 1) INFORME: cero escrituras, no pide autorización. Guardar la evidencia.
./migracion/replicar_controlado_live.sh informe
#    -> auditoria/replicar_controlado_informe_<AAAAMMDD_HHMMSS>.txt

# 2) ESCRITURA: solo con las 3 condiciones + la frase exacta.
#    Y con DBA: el usuario `respaldo` no tiene INSERT ANY TABLE (§17.5).
USUARIO=oracle CLAVE=<la de oracle> \
BACKUP_COLA_OK=SI BACKUP_TEMP_OK=SI CENTRAL_OK=SI \
  ./migracion/replicar_controlado_live.sh ejecutar
AUTORIZAR_PLAN_B_REPLICA_LARA
```

3. **Armar el sobre con la aplicación** (`RoutLar1` / `SistemaTransferencia.exe`): el script no envía
   nada. Verificar los 5 archivos con `repllar1.log` presente.
4. **Anular** si algo salió mal, sin tocar la cola, con la fecha `LOTE_INICIO` máxima que imprime la
   salida: `DELETE FROM TEMP.T_<TABLA> WHERE ID IN (...)` + `DELETE FROM TEMP.T_EVENTOS WHERE
   TABLA = '<TABLA>'` + `COMMIT`.

**Cómo se validó** (espejo `sis_oracle_legacy`, Oracle XE 11.2, nunca contra producción): esquema
sintético `SISMAI`/`TEMP` con `EVENTOS_SINC` de 13 eventos que cubren `INSERT`, `UPDATE`×2, `DELETE`
final, `DELETE` seguido de `INSERT` y empate de `FECHA`. Comprobado que (a) el dry-run no escribe nada,
(b) viajan los 3 IDs correctos y no el `DELETE` final, (c) la reejecución reemplaza y no duplica,
(d) una fila previa fuera de la cola sobrevive, (e) el mapeo no 1:1 se salta, (f) una desalineación de
esquema produce `ERROR` + `ROLLBACK` de esa tabla y el wrapper aborta, (g) la cola queda con las
mismas 13 filas. Además se corrigieron tres incompatibilidades de PL/SQL que-compilan solo en
versiones nuevas: el constructor de `record` en la colección (`PLS-00222`), `DBA_FREE_SPACE.USED_BYTES`
(no existe; es solo `BYTES`) y `COMMIT` poniendo `SQL%ROWCOUNT` a 0 (el conteo del `INSERT` se
captura antes). A partir de aquí la validación pasó de 13 eventos sintéticos al **paquete real
completo**: ver §17.13.

**Pendiente para cerrarlo:**
- [ ] Correr el `informe` en `192.168.5.200` y revisar las secciones [3] y [5] con el DBA.
- [ ] Confirmar con soporte SIS/Centura el mapeo de `REG_VACUNACION`, `PACIENTE_FICHA_EPI` y
      `PACIENTE_COND_ESPE`.
- [ ] Verificar la estructura real de `SISMAI.EVENTOS_SINC` y `TEMP.T_EVENTOS` (columna `AMS`).
- [ ] Respaldar `TEMP.T_*` (no está en `respaldo_20260925/`, que son los ZIP y el CSV de la cola).
- [ ] Solo con esas 4 cosas resueltas: pedir la autorización y ejecutar.

---

### 17.13 Simulación del paquete en el espejo: el plan B reproduce el envío del 04/08 (26/09/2026)

**Qué resuelve.** §17.12 validaba el plan B con 13 eventos sintéticos: demostraba que la lógica del
lote funciona, no que el sobre que arma sea el mismo que envió el legacy. Esta simulación lo corre
contra la **referencia real**: el paquete `enviados/routlar1_482026_1526.ZIP` (04/08/2026, 5 archivos)
que sí llegó a enviarse, cuyo `exp` está íntegro en el esquema `IMPORT29` del espejo
`legancy/BDSISMAI.DMP`. Se reconstruye el escenario y se compara **fila por fila** con `MINUS` en
ambos sentidos.

**Cómo correrla** (nunca toca `192.168.5.200`; todo en el espejo local):

```bash
./migracion/simulacion/ejecutar_simulacion.sh              # las 6 etapas
./migracion/simulacion/04_pruebas_negativas.sh             # solo las contrapruebas
```

| Archivo | Qué hace |
|---|---|
| `00_ddl_temp_04082026.sql` | El DDL real de la fase: 83 `CREATE TABLE` + 86 `CREATE INDEX` de `TEMP.T_*`, extraído del paquete. |
| `01_preparar_escenario.sql` | `SISMAI.EVENTOS_SINC ← IMPORT29.T_EVENTOS` (9.862 eventos) y las 23 fuentes `SISMAI.*` como proyección de su `T_*`. |
| `02_comparar.sql` | `MINUS` en ambos sentidos por tabla + veredicto `SIMULACION CORRECTA`. |
| `03_generar_paquete.sh` | `exp` real del usuario `TEMP` + los 5 archivos del ZIP, y comparación de conteos con el paquete real. |
| `04_pruebas_negativas.sh` | Contrapruebas A–E (ver abajo). |
| `ejecutar_simulacion.sh` | Orquestador: escenario → DDL → replicar → comparar → ZIP → idempotencia. |

**Resultado (26/09/2026, evidencia en `auditoria/simulacion_completa.txt`):**

- **23 de 23 tablas del mapeo idénticas** a la referencia: 9.531 filas, cero diferencias.
- **Manifiesto `T_EVENTOS` idéntico**: 9.862 eventos, 0 sobrantes, 0 faltantes.
- **Idempotente**: la segunda corrida borra 9.531 e inserta 9.531 y deja el mismo resultado.
- **Contrapruebas 12/12** (`auditoria/pruebas_negativas.txt`): A, un `DELETE(3)` al final del
  historial saca la fila de la `T_` y **se queda en el manifiesto**; B, un `INSERT(1)` de un ID que no
 Viajaba aparece en el manifiesto; C, quitar 2 columnas del origen deja la `T_` igual (copia menos,
  no más); D, una `TABLA` sin mapeo no entra y se reporta en `[5]`; E, dos corridas seguidas no cambian
  nada.

**Lo que la simulación cambió del script.** El manifiesto dejó de refrescarse solo para las claves
replicadas: ahora es **copia de toda la cola** de las 23 `TABLA` del mapeo. Lo decidió el paquete
real — sus 9.862 eventos incluyen 60 eventos de 34 IDs cuyo último evento es `DELETE(3)`, que no
viajan a ninguna `T_` pero cuya historia necesita ver el central. Se quitó `V_RELLENAR_T_EVENTOS`
(ver §17.12).

**Lo que la simulación NO demuestra** (say it when reporting):
1. `T_AUDITORIA` (9.118 filas en el real) y las otras ~60 `T_*` no se replican: es el alcance
   conocido del plan B, no un defecto de la simulación.
2. Los orígenes `SISMAI.*` del espejo son **proyecciones** de las `T_*`, no las tablas fuente reales:
   la proyección copia valores tal cual, así que la **transformación** real origen → `T_` no se
   prueba. Solo la lógica de lote, columnas, idempotencia y manifiesto.
3. `copyhistlar1.log` y `bloqlar1.log` del ZIP simulado son **STUB**: esas dos fases no están
   reconstruidas. El ZIP sirve para medir tamaño y estructura (260 K contra 273 K del `dmp` real),
   no para simular su contenido.
4. Corre contra Oracle XE 11.2, no contra 10.1.0.3.0. Es la misma versión mayor del PL/SQL soportado,
   pero el volumen es 9.862 eventos, no 1,3 M: el costo real está sin medir (ver salvedad 4 de §17.12).

---

*Registro creado el 12/09/2026.*

### 17.14 `generar_paquete_live.sh`: armar el sobre real (26/09/2026)

**Qué resuelve.** §17.13 probó el sobre en el espejo, pero contra producción el `exp` del usuario
`TEMP` sigue siendo un paso manual, y nada impedía armar un ZIP con 5 archivos y 2 de ellos falsos
sin avisar. Este guion hace las dos cosas: **preflight de solo lectura** y **armado con
confirmaciones**.

```bash
./migracion/generar_paquete_live.sh preflight        # solo lee, se puede con el sistema en uso
./migracion/generar_paquete_live.sh armar            # exp + ZIP; se niega a inventar los 2 logs
./migracion/generar_paquete_live.sh armar --con-stub  # incluye los 2 STUB, con doble confirmación
```

**El preflight BLOQUEA si:**

1. el manifiesto `TEMP.T_EVENTOS` está vacío o no se puede leer (sin manifiesto el sobre no sirve);
2. el usuario de `exp` no tiene `EXP_FULL_DATABASE` ni `SELECT ANY TABLE` (el `exp` de `owner=TEMP`
   no puede funcionar; por defecto `respaldo` no lo puede → hay que ir con `USUARIO=oracle`);
3. **hay filas en tablas `T_` que el plan B no controla** (~60). El `exp` se lleva *todo* `TEMP`, así
   que en el paquete del 04/08 iban todas en 0 y ahora se colarían sin que nadie las haya revisado;
   vaciarlas es operación del DBA con autorización, el plan B no las toca;
4. hay menos de 256 MB libres en el directorio del servidor;
5. no existe un log de `replicar_controlado_live.sh ejecutar` para usar de `repllar1.log` (avisa si
   es de ayer).

**Qué es real y qué no en el sobre armado:** `routlar1.dmp` y `routlar1.log` son el `exp` real de
`TEMP`; `repllar1.log` es la salida de la corrida del día; `copyhistlar1.log` y `bloqlar1.log` son
**STUB con marcador**. Falta el contenido de `T_AUDITORIA` (9.118 filas). El guion no envía nada,
no trunca la cola y no escribe en la base (un `exp` solo lee); pone los SHA-256 **fuera** del ZIP
(`SHA256SUMS.txt`) porque el sobre tiene que llevar exactamente 5 archivos, y verifica que sean 5
antes de terminar.

**Alcance de la validación:** `bash -n` y revisión del flujo; el `preflight` **no se ha ejecutado
contra `192.168.5.200`** porque no hay autorización para tocar el servidor. La primera corrida real
debe ser un `preflight`, que es inofensivo, y comparar sus conteos con los de la simulación.

**Bug encontrado y corregido al agregar la contraprueba F (§17.15):** el guardado de columnas
"que faltan" usaba `NVL(V_LIST, '')` esperando convertir el vacío en cadena, pero **en Oracle la
cadena vacía ES NULL**, así que devolvía NULL igual y la tabla con `NOT NULL` sin origen se replicaba
en lugar de saltarse. El contrato correcto es NULL = "no falta ninguna" y el comparador `IS NOT NULL`.
Lo detectó la contraprueba F, no la simulación del caso normal (§17.13 no quitaba columnas).

### 17.15 Contraprueba F: `NVL(lista,'')` no arregla nada (26/09/2026)

La simulación del caso normal (§17.13) no detectaba el fallo porque nunca quita columnas al origen.
La contraprueba F sí: borra del origen la columna `HESTABLECIMIENTO`, que en `TEMP.T_CERTMORT` es
`NOT NULL` sin equivalente en `SISMAI.CERTIFICADO`. El `INSERT` entonces omite esa columna y
`ORA-01400` — o sea, el lote se cae a mitad de la carga, no "salta la tabla".

**El bug.** `FALTAN_NOT_NULL`.armaba la lista con un loop (sustituyendo el `LISTAGG`, que no existe
en 10.1) y devolvía `NVL(V_LIST, '')`. En Oracle **la cadena vacía ES NULL**, así que
`NVL(NULL, '')` devuelve NULL: la función devolvía NULL tanto cuando faltaba una columna como cuando
no faltaba ninguna, y el `IF V_FALTAN IS NOT NULL AND V_FALTAN <> ''` del llamador nunca se cumplía.

**Cómo se rastreó** (el bloque completo se negaba a saltar la tabla, y no hab*a* error visible): tres
pasos con un `PL/SQL` de depuración sobre el mismo escenario — (1) la consulta directa de columnas
faltantes devolvía 1; (2) la función aislada devolvía `HESTABLECIMIENTO` correctamente; (3) un
`CASE WHEN V_FALTAN IS NULL` dentro de `PROCESAR` marco que para `CERTIFICADO` era NO y para
`CERTNACIMIENTO` SI, cuando el loop no había encontrado nada. Imposible con `NVL(...,'')` en el
código ⇒ el bug estaba en el "arreglo", no en el `IF`.

**Contrato final:** la función devuelve NULL = "no falta ninguna", la lista si falta alguna, y `'?'`
si hubo error al consultar el diccionario (esa tabla se salta y se reporta, que es lo seguro).
Llamador: `IF V_FALTAN IS NOT NULL THEN`. Idempotencia no afectada.

**Resultado de las contrapruebas: 14 correctas, 0 con falla** (`auditoria/pruebas_negativas.txt`),
con `T_CERTMORT` en 0 filas, las otras 22 tablas copian normal y el escenario base restaurado al final.

### 17.16 El central recibe todos los martes y no reclama (26/09/2026)

Dato del usuario: el nivel superior **ha recibido la información procesada y enviada todos los
martes y no se ha quejado**, y **no tiene soporte** — es una persona que a veces puede ayudar.

**Qué cambia en la evaluación de riesgo:**

- El riesgo de que el central rechace el sobre por los 2 logs STUB o el `T_AUDITORIA` vacío
  (§17.14) es **bajo**: nadie audita el contenido del sobre semanalmente.
- El riesgo real **no es el rechazo**, es el **silencio**: que el central acepte un sobre incompleto
  y eso no se detecte nunca. La defensa no es técnica, es de proceso: una vez al mes, o cuando se
  tenga una señal de falla, comparar contra el paquete de referencia y usar a esa persona del
  central como confirmación informal de recepción.
- Por lo tanto **el plan B + `generar_paquete_live.sh --con-stub` es viable como procedimiento
  semanal**, y el `exp` de las 13:00 + el legacy se pueden ir retirando en la práctica aunque no
  haya migración de la BD (§17.9) resuelta.
- Queda **sin resolver** la falta de soporte: si el central algún día cambia de interlocutor o
  empieza a validar, el sobre parcial deja de servir. Por eso el guion no envía nada y exige
  confirmación explícita, y por eso los dos STUB están marcados como tales: si alguien los lee, se
  sabe que no son los originales.

**Rutina semanal que queda (a confirmar):** lunes `preflight` + `replicar_controlado_live.sh ejecutar`
(sin el `exp` de las 13:00) → martes `generar_paquete_live.sh armar --con-stub` y entrega por el
canal de siempre, con un mensaje al contacto del central confirmando el número de eventos enviados.

### 17.17 Ventana del martes 29/09 después de las 13:00: extraer el Oracle a PostgreSQL

Contexto: el **martes 29/09 se envía la semana 38** y **después de las 13:00 nadie trabaja en el
sistema** (fin de jornada de captura). Esa ventana libre es la oportunidad para traer la base del
servidor en vivo y trabajar en casa sobre un entorno controlado. El usuario tiene la cuenta SO
**`oracle`** (grupo `dba`, `sqlplus / as sysdba`) — la única con DBA del servidor (§17).

**Objetivo de la mañana (no negociable, va antes que todo lo demás):** confirmar que el sobre de la
semana 38 salió con **5 archivos**. Si sale con 4, se aplica el plan B (§17.11, §17.14) y el resto
del día se dedica a eso. La extracción solo empieza con el sobre verificado.

#### Orden dentro de la ventana

| # | Fase | Tiempo | Peso en el servidor |
|---|---|---|---|
| 0 | Verificar que el respaldo de las 13:00 terminó bien | 5 min | nulo |
| 1 | **Subconjunto crítico** → PostgreSQL → verificar MM/MN | 20–30 min | bajo |
| 2 | Extracción total por esquemas (CSV) | 2–4 h | **alto** |
| 3 | Carga en PostgreSQL (`COPY`) + verificación | 30–45 min | nulo (es local) |

La fase 1 va primero a propósito: son 20 minutos y ya deja resoluble la pregunta de MM/MN. Si la
fase 2 se corta o falla, no se pierde el resultado que importa.

#### Fase 1 — el subconjunto que responde la pregunta de MM/MN (~1,2 M filas, no 6,4 M)

| Tabla | Filas aprox. | Para qué |
|---|---|---|
| `SISMAI.CERTIFICADO` (semanas 32–37) | ~1.200 | el hueco de MM/MN que falta en PostgreSQL |
| `SISMAI.RENGLON_CASOSMM` | 749 | **registro caso por caso de muerte materna** |
| `SISMAI.RENGLON_CASOSMI` | 9.993 | registro de mortalidad neonatal |
| `SISMAI.CAUSA_M` + `CAUSA_MMEDICO` | 543.595 | reclasificar MM/MN por causa |
| `SISMAI.ORGANIZACION`, `PERSONALSALUD`, `ORG_GEOGRAFICA` | ~166.000 | resolver establecimiento y profesional |

Se deja fuera a propósito **`RENGLONTELE` (2.663.432 filas, el 41% del volumen)** y las ~423 tablas
pequeñas. Saltar `RENGLONTELE` baja la carga de 6,4 M a ~1,2 M filas: **la cuarta parte del tiempo y
la décima parte del riesgo** sobre producción.

#### Reglas de la ventana (no negociables)

- **Solo lectura.** Todo `SELECT`/`SPOOL`. Ni un `INSERT`, ni un `TRUNCATE`, ni un `DROP`.
- **No tocar `SISMAI.EVENTOS_SINC`** (§17: ya fue dropeada y recreada el 21/09; se perdieron 3,37 M de
  eventos). Ninguna consulta que la bloquee, ninguna sesión que la modifique.
- **No ejecutar la fase `repl` ni `replicar_controlado_live.sh`.** Mañana se envía el sobre; no se
  cambia el estado de la cola el mismo día del envío.
- **Todo por `NOHUP`/`screen` y con bitácora de salida**, para poder recuperar el trabajo: si se
  corta la sesión, el
  proceso sigue y se puede recuperar sin relanzar desde cero.
- **Volcado de control primero**: antes de la fase 2, un `SELECT COUNT(*)` por tabla a CSV. Son
  430 consultas de un segundo y dan el contraste de filas para validar la carga después.
- **Si algo falla, se detiene y se anota.** No se reintenta a ciegas ni se "acomoda" con `UPDATE`.
- **SHA-256 de cada CSV** al terminar, para comparar contra el original si hay dudas.
- Las credenciales van por `legancy_conf/*.env` (ya en `.gitignore`, línea 16), **nunca** en el
  repositorio ni en la línea de comandos compartida.

#### Orden técnico de la extracción

`exp` **no sirve aquí**: un `.dmp` es binario de Oracle y **PostgreSQL no lo puede leer** (§17.8). La
ruta es **CSV por `sqlplus` + `COPY`**, que es la que ya existe en `migracion/extraer_datos_csv.sh`.
Los `.dmp` solo sirven como respaldo del DBA, no para el entorno de casa.

Por tabla: `ALTER SESSION` de NLS, `SPOOL` con `COL ... SEPARATOR ','` y el `SELECT`. Ojo con el
`encoding`: el origen es `WE8MSWIN1252` según AGENTS.md y los CSV deben salir en `AL32UTF8` o
`WE8MSWIN1252` para que `COPY` no los rechace en PostgreSQL (que es UTF-8).

#### Lo que sale de esta ventana

- Un `sis_salud_db_<fecha>.dump` nuevo, que **reemplaza** al del 24/09 (183 MB) y sirve de entorno
  de trabajo en casa.
- La respuesta definitiva de MM/MN 2026 y la corrección del **bug de mapeo de `RENGLON_CASOSMM`**
  (§17.18), cuyas columnas están desfasadas en el espejo actual.

#### Fase 2 en segundo plano, opcional

Si sobra tiempo después de la fase 3, se puede dejar la extracción de las 423 tablas pequeñas
corriendo con `NOHUP` para otro día. **No vale la pena meterlas mañana**: no aportan a MM/MN y
compiten con el mismo servidor.

### 17.18 MM/MN 2026: el registro de MM existe y estaba desencontrado (28/09/2026)

La responsable de MM/MN de la Dirección de Epidemiología Lara reporta para 2026, semanas 1 a 37:
**MM 17 + 1 violenta = 18** y **MN 228**. Contra eso, PostgreSQL da **7 MM** y **213 MN**. El
respaldo del §17.17 (traer el vivo) no es la causa: el dato del registro de MM **ya estaba en
PostgreSQL**, solo que en la tabla equivocada.

**El error de búsqueda:** la primera comprobación fue sobre `legacy."T_RCASOSMM"` y
`legacy."T_RCASOSMI"`, que están **vacías (0 y 6 filas)** — de ahí la conclusión equivocada de que
"el registro oficial de casos MMI está vacío y no hay fuente". La tabla buena es
**`sismai."RENGLON_CASOSMM"`, con 749 filas**, un registro **caso por caso** (no agregado por semana).

| Fuente | MM 2026 |
|---|---|
| Certificados de defunción (`HPRESENCIAEMBARAZO=1`) | 7 |
| **`sismai."RENGLON_CASOSMM"` (registro de investigación)** | **21** |
| Reportado por la responsable | 17 + 1 violenta = 18 |

> ⚠ **La primera fila estaba mal y la segunda es una vía distinta.** `HPRESENCIAEMBARAZO=1` no es
> "la muerte materna en 2026" sino solo el embarazo; el puerperio es el código 2. Con los dos,
> los certificados dan **16**, que es el dato correcto. Ver §17.20.

Los 21 casos van de 2026-02-03 a 2026-08-14, en las semanas 1 a 33. Los 18 reportados son de este
registro, no de los certificados: la campo `HPRESENCIAEMBARAZO` solo lo marca 7 veces en todo 2026.
( ALSO CORREGIDO en §17.20: el campo marca 17 veces en 2026, 16 de las cuales son muerte materna.)

**❌ NO era un bug de mapeo (corregido el 29/09/2026, ver §21):** aquí se afirmó que las
columnas de `RENGLON_CASOSMM` estaban desfasadas y que había que corregir `models_legacy.py`. **No
era eso.** `HCASOSMMI` es simplemente el **ID de la persona** (enlaza con `CASOS_MMI."ID"`: 748 de
749 filas casan) y por eso `SUM(HCASOSMMI)` da 658.439.440.845 — no es un conteo que se pueda sumar.
`PERIODOOCURRENCIA` viene `NULL` en las 749 porque **no es la fecha**: la fecha de la muerte está en
`CASOS_MMI."FECHAOCURRENCIA"`. **No hay nada que corregir en el mapeo**, y la comparación de
`ALL_TAB_COLUMNS` que se pensaba hacer al extraer el vivo no hace falta para esta tabla. Los valores
que sí son legibles en el renglón (establecimiento, CIE de causa, edad gestacional, forma de parto)
más los que trae `CASOS_MMI` (nombre, edad, sexo, fecha) dan el registro completo.

**El hueco de las semanas 32–37 sí es real y sí viene del origen.** Las defunciones en PostgreSQL
se desploman desde el 1 de agosto de 2026:

| Semanas | Defunciones/semana |
|---|---|
| 1–30 | ~205 (estable) |
| 31 | 127 |
| 32 | 8 |
| 33 | 8 |
| 34 | 2 |
| 35 | 3 |
| 36–37 | 0 |

Son ~780 defunciones de menos frente a la tendencia, y el ritmo de MN (6,2/semana) × 2 semanas ≈ 12
explica la diferencia de MN (213 → 228, que es lo que reporta la responsable). **Como el servidor en
vivo sí tiene hasta la semana 37, el faltante es de nuestro extracto y no de la captura** — por eso
el §17.17 lo resuelve.

**El retardo de 4 semanas no está en la elaboración del certificado.** Medido con
`FECHA_M − FECHAELABORACION` sobre las 6.246 de 2026: 81,6% el mismo día, 15,7% al día siguiente,
7,4% con más de un día (máximo 120). El retardo real es que **las muertes desde el 1 de agosto no se
están capturando**, no que los certificados lleguen tarde. La distribución de la Elaboración sirve,
entonces, para fecha de diagnóstico, no para modelar el retardo de llegada.

**No se puede reclasificar MM/MN por causa.** Solo **54 de 6.247** defunciones 2026 están codificadas
en PostgreSQL (0,9%), y en el origen el **97,5% de los certificados de 2026 tiene `HCAUSABASICA` NULL**.
Cualquier cifra de MM/MN que se intente sacar del CIE sale incompleta mientras no se codifique.

**Segundo bug, independiente del anterior y ya corregible en casa:** `ReporteComparativoView`
(`registros/views.py:621`) filtra por **año civil** (`fecha_evento__year=anio`) pero agrupa por
**semana ISO**. En la frontera de año eso descarta los certificados que llegan con retardo: **92
defunciones ocurridas en diciembre 2025 pertenecen a la semana 1 de 2026** y hoy no aparecen en el
reporte de 2026. La semana 1 de 2026 debe mostrar **241**, no 149. Es exactamente el caso que
describe la responsable ("llegan certificados de semanas anteriores hasta con 4 semanas de retardo y
deben agregarse a las semanas respectivas"), y el resto de semanas sí está bien porque el sistema
agrupa por la fecha del evento y no por la de ingreso.

### 17.19 ⚠ La semana epidemiológica no es ISO: 2025 tiene 53 y 2026 tiene 52 (28/09/2026)

Dato de la oficina: **2025 tuvo 53 semanas epidemiológica y 2026 tendrá 52**, y **la semana 53 de
2025 va del 28-12-2025 al 03-01-2026**. Es el dato que faltaba para cerrar el §17.18, y resulta que
**el código usa la convención equivocada**.

#### Por qué 2025 tiene 53 semanas y esa semana se mete a enero

- La semana epidemiológica venezolana es de **domingo a sábado** (7 días justos).
- El **año `Y` empieza en el domingo de la semana que contiene el 4 de enero de `Y`**, y acaba
  el sábado justo antes de ese domingo del año siguiente. El ancla es el **4 de enero, no el 1**:
  el 1 de enero cae a mitad de semana, y anclar en él daría un número de semanas equivocado.
- **2025:** el 4 de enero de 2025 fue sábado → la semana 1 arranca el **domingo 29-12-2024**.
  El año siguiente arranca el domingo 04-01-2026. Entre ambos hay 371 días = **53 semanas**.
- **2026:** el 4 de enero de 2026 fue domingo → la semana 1 arranca el **domingo 04-01-2026** y
  el 31-12-2026 cierra con **52 semanas** (la 52 es del 27-12-2026 al 02-01-2027).
- Por eso el **1, 2 y 3 de enero de 2026** (la semana que abre el 04) son la **semana 53 de 2025**:
  la semana no se parte al cambiar de año.

Lo que hace extraño a la "semana 53 de 2025" es simplemente que **una semana siempre dura 7 días y no
se parte al cambiar de año**. No es un error del calendario, es la definición.

> Nota: la regla se implementó como una cadena contigua — `inicio(Y) = domingo_de(4 de enero de Y)`
> y `fin(Y) = inicio(Y+1) − 7 días` — porque calcular el fin de cada año por separado
> (`domingo_de(31 de diciembre)`) **solapaba 2024 y 2025 en la semana del 29-12-2024** y esa fecha
> se etiquetaba dos veces (2024/53 y 2025/1). Con la cadena cada fecha pertenece a un único año
> (verificado sin solapes de 2023 a 2028).

#### El problema: el código usa ISO 8601, que da exactamente lo contrario

`vigilancia/services.py:6 semana_epidemiologica()` usa `fecha.isocalendar()`, y PostgreSQL
`EXTRACT(WEEK ...)` también es ISO. La ISO corre de **lunes a domingo**:

| Año | ISO (lo que hace el código) | Epidemiológico venezolano (lo que pide la oficina) |
|---|---|---|
| 2024 | 52 | — |
| 2025 | **52** | **53** |
| 2026 | **53** | **52** |
| 2027 | 52 | — |

**Están invertidos.** Verificado en PostgreSQL 18: `COUNT(DISTINCT EXTRACT(WEEK ...))` da 52 para
2025 y **53 para 2026**.

Además, ISO ubica las fechas de la frontera de otra manera:

| Fecha | ISO | Epidemiológico venezolano |
|---|---|---|
| 28-12-2025 (domingo) | semana **52** de 2025 | semana **53** de 2025 |
| 01-01-2026 (jueves) | semana **1** de 2026 | semana **53** de 2025 |
| 03-01-2026 (sábado) | semana **1** de 2026 | semana **53** de 2025 |
| 04-01-2026 (domingo) | semana **1** de 2026 | semana **1** de 2026 |

#### Impacto medido (con el código ya corregido)

Lo que cambia de verdad no es el número de la semana, sino **qué año se le asigna a cada fecha**.
Con el filtro civil (`fecha_evento__year`) estos registros se contaban en el año equivocado:

| Frontera | Registros | Van a | Antes contaban en |
|---|---|---|---|
| 29-12-2024 a 31-12-2024 | 76 defunciones / 120 nacimientos | 2025 (semana 1) | 2024 |
| 01-01-2026 a 03-01-2026 | 116 defunciones / 116 nacimientos | 2025 (semana 53) | 2026 |

Son **192 defunciones y 236 nacimientos** que el filtro civil colocaba en un año que no les
correspondía. Por eso el §17.18 medía 92 registros de diciembre 2025 "perdidos": no se perdían,
estaban mal clasificados.

Totales por año después del cambio (año epidemiológico, no civil):

| Año | Defunciones | Nacimientos | Semanas |
|---|---|---|---|
| 2025 | **11.084** | 17.128 | 53 |
| 2026 | **6.272** | 9.296 | 52 (datos solo hasta la semana 35) |

Serie 2026 de defunciones, semana a semana, con la convención venezolana:

| Semana | Rango | Defunciones | MN |
|---|---|---|---|
| 1 | 04-01 a 10-01 | 216 | 14 |
| 2 | 11-01 a 17-01 | 198 | 1 |
| … | … | ~180-250 | 3-14 |
| 29 | 20-07 a 26-07 | 198 | 6 |
| 30 | 27-07 a 01-08 | 167 | 8 |
| 31 | 02-08 a 08-08 | **37** | 3 |
| 32 | 09-08 a 15-08 | **39** | 7 |
| 33 | 16-08 a 22-08 | **42** | 8 |
| 34 | 23-08 a 29-08 | **25** | 3 |
| 35 | 30-08 a 05-09 | **2** | 0 |

**El desplome de la captura empieza en la semana 31 (del 2 al 8 de agosto)**, que es justo la semana
siguiente a la que cerró el sábado 01-08 y se envió el martes 04-08. Hasta la 30 el ritmo es normal
(~200/semana) y la MM más reciente es de junio; desde la 31 solo llega residuo. Detalle del análisis
en §17.21.

#### Qué se aplicó (28/09, en casa)

1. **`vigilancia/services.py`** — `semana_epidemiologica()`, `inicio/fin/rango_anio_epidemiologico()`
   y `semanas_en_anio()` reescritas con la cadena contigua del 4 de enero. Ya no se usa
   `isocalendar()` en ninguna parte.
2. **`registros/views.py`** — `_filtro_anio()` para tablero, comparativo y listados, en vez de
   `fecha_evento__year`; `_por_semana()` y `_neonatales_por_semana()` agrupan por fecha y etiquetan
   en Python (SQL no puede expresar domingo→sábado). Se eliminó `ExtractWeek` (era ISO).
3. **`exportar_rutalara.py`** — `--semana` pasó de ISO `AAAA-WNN` a **`AAAA-N`**
   (ej. `2026-31`) y valida que la semana exista en ese año (2026 no tiene 53).
4. **Pruebas** — 9 de `SemanaEpidemiologicaTests` (53/52, fronteras, no-solape, casos del legacy) y
   3 de `AnioEpidemiologicoTests` (regresión del bug de año civil). Suite: **91 pruebas OK**.

#### ✅ Confirmado con la oficina (28/09): el central usa la convención venezolana

**El nivel superior numera las semanas epidemiológicas, no ISO** (§17.24). Entonces este cambio es
una **corrección**, no una incompatibilidad: se puede enviar con la numeración venezolana. El plan
B de "no tocar hasta confirmar" queda sin objeto.

El `ConsolidadoSemanal` **no se reetiquetó**: los 70.975 registros importados toman `ANNO`/`PERIODO`
del propio legacy (`sismai."DOCUMENTO"`), que ya usa la convención venezolana (2025 = 1..53,
2026 = 1..37). Confirmado contra el legacy: el periodo 37 se consolidó el 21-22/09, sobre la semana
que cerró el sábado 19-09, que es la 37 y no la 38 ISO. **No hay nada que migrar**; si se hiciera,
se rompería el histórico.

Nada queda abierto de cara al central: la numeración es la venezolana, que es la que ya usan el
legacy y la oficina.

### 17.20 ✅ Corregida la muerte materna: el ETL solo leía un código de dos (28/09/2026, en casa)

Cerrada la diferencia "oficina 17+1 / PostgreSQL 7" del §17.18 sin tocar el Oracle. **La causa era
nuestro ETL, no el dato.**

#### El origen: el campo tiene cinco códigos y el ETL leía uno

`sismai.PRESENCIAEMBARAZO` es el catálogo del campo, y está en el espejo:

| Código | Significado | ¿MM? |
|---|---|---|
| 01 | AL MOMENTO DE LA MUERTE | **sí** |
| 02 | EN LOS ULTIMOS 12 MESES (puerperio) | **sí** |
| 03 | NO | no |
| 04 | IGNORADO | no |
| 05 | SIN INFORMACION | no |

`importar_legacy_registros.py` mapeaba `embarazo_o_puerperio = (embarazo == 1)`: **descartaba el
puerperio**. Con 1+2, los certificados de 2026 dan **16** y no 7. Que el número fuera 7 y no otra
cosa es lo que hizo pasar el bug desapercibido: 7 es un valor plausible para un año.

#### Segundo error, en el conteo: la MM no depende de la CIE

`views.py` contaba `embarazo_o_puerperio=True, codificacion_pendiente=False`, es decir **solo las
muertes maternas ya codificadas**. Como el **97,5% de los certificados de 2026 tiene `HCAUSABASICA`
NULL**, esa regla borraba casi todas: en 2024 el tablero mostraba **0** MM siendo que hay 21, y de las
16 de 2026 solo 2 tenían CIE. Que la causa esté o no codificada no cambia que la muerte fue materna;
lo que indica es si la muerta está en la lista de las que hay que codificar. **Regla aplicada: `mm`
cuenta todas, y el desglose con/sin CIE se informa aparte** (`mm_codificadas`, `mm_pendientes`).

#### Qué se cambió

- `importar_legacy_registros.py`: constante `CODIGOS_MM = {1, 2}` con el catálogo citado, y el mapeo
  usa `in CODIGOS_MM`.
- `registros/views.py`: el tablero y el comparativo cuentan la MM entera; se agrega `mm_codificadas`
  al tablero y se corrigen los rótulos ("Muertes maternas codificadas (MM)" → "Muertes maternas (MM)").
- `auditoria/exportar_auditoria_mm_mn.py`: el resumen imprime el total de MM, no solo las codificadas.
- `Tablero.jsx` / `Reportes.jsx`: rótulos.
- **Nuevo** `manage.py corregir_mm_legacy` (dry-run por defecto, `--ejecutar` aplica): el ETL es
  idempotente por `legacy_id` y no volvía a tocar las filas existentes, así que corregir el comando de
  importación **no reparaba lo ya cargado**; este comando sí, enlazando por `legacy_id` ↔
  `sismai."CERTIFICADO"."ID"`, y además **desmarca** las que el legacy tiene en 3/4/5 o NULL.
- Pruebas: `registros/tests.py::MuerteMaternaTests` (2 casos) — que el tablero y el comparativo
  cuenten la MM sin CIE. **79 pruebas backend** (antes 77), 13 frontend, `npm run build` OK.

#### Resultado y cuadre con la oficina

Ejecutado sobre las 173.533 defunciones del lote `LEGACY-CERTIFICADO`: **102 marcadas, 0
desmarcadas** (no había falsos positivos que limpiar), **191 MM** en todo el histórico. Idempotente.

| Año | Antes (tablero) | Ahora | Espejo directo | Oficina |
|---|---|---|---|---|
| 2024 | 0 | **21** | 21 | — |
| 2025 | 23 | **41** | 41 | — |
| 2026 | 7 | **16** | 16 | 17 + 1 violenta |

Los tres años cuadran exactamente con `sismai."CERTIFICADO"`, o sea que **nuestra cifra ya no tiene
bug de mapeo**: la de la oficina es 17 (+1 violenta) y la nuestra 16. Queda un residuo de 1, que es
justamente lo que hay que explicarle:

- **MN 2026:** la app da **221**, el espejo por `TIPOEDAD`/`EDAD` da **222** y la oficina **228**. La
  diferencia con 228 sigue siendo la del colapso de captura del 1 de agosto (~6,2 MN/semana × 2
  semanas ≈ 12), no un bug: los dos métodos locales coinciden entre sí.
- **El "+1 violenta" no es derivable de los certificados:** 15 de las 17 filled no tienen
  `HCAUSABASICA`, así que la causa externa (V00–Y99) no está. Sale de cruzar el registro de
  investigación `RENGLON_CASOSMM` (21 casos en 2026, el último el 14/08) contra los certificados, y
  ese cruce está **bloqueado por el bug de `HCASOSMMI`/`ID−2`**: en las 749 filas
  `HCASOSMMI = ID − 2` exactamente, o sea que es una **FK desalineada por el mapeo**, no un conteo
  (confirma lo del §17.18). El conteo correcto de esa tabla es `COUNT(*)`, y `HCASOSMMI` sirve para
  encontrar el certificado, cuando se corrija el mapeo.
- **La última MM capturada es del 11/08/2026** (y el último caso de investigación, del 14/08): la
  oficina tampoco tiene Mortality Materna de agosto en adelante en su propio sistema.

### 17.21 ✅ La captura se cortó el 01/08/2026: la semana 31 quedó a medias (28/09/2026)

Con la convención venezolana ya aplicada (§17.19), el desplome de natalidad y mortalidad tiene una
**fecha exacta de corte**. Antes, con la numeración ISO, parecía empezar en la semana 32.

#### La serie

| Semana | Rango (domingo→sábado) | Defunciones | Nacimientos |
|---|---|---|---|
| 28 | 13-07 a 19-07 | 197 | 241 |
| 29 | 20-07 a 26-07 | 198 | 288 |
| **30** | **27-07 a 01-08** | **167** | **165** |
| 31 | 02-08 a 08-08 | **37** | **18** |
| 32 | 09-08 a 15-08 | 39 | **0** |
| 33 | 16-08 a 22-08 | 42 | **0** |
| 34 | 23-08 a 29-08 | 25 | **0** |
| 35 | 30-08 a 05-09 | **2** | **0** |
| 36+ | — | 0 | 0 |

**El último día con captura completa es el sábado 01/08/2026** (135 defunciones y 143 nacimientos
en esa semana, con el pico del viernes 31/07). A partir del **domingo 02/08** la natalidad se cae a
18 y de la semana 32 en adelante **no llega ningún nacimiento**. La mortalidad no llega a cero porque
hay rezago: los últimos registros son del 31/08 (semana 35) y son pocos.

#### No es un centro: se quedaron callados todos a la vez

| Establecimiento | Def. antes 02/08 | Def. desde 02/08 | Nac. antes | Nac. desde |
|---|---|---|---|---|
| Hosp. Central Univ. Dr. Antonio María | 1.300 | 12 | 3.353 | 0 |
| Hosp. Dr. Pastor Orozco | 1.028 | 2 | 2.612 | 0 |
| Hosp. Dr. Luis Gómez López | 153 | 0 | — | — |
| Hosp. Dr. Baudilio Lara | 83 | 0 | 176 | 0 |
| Hosp. Esp. Ped. Agustín Zubillaga | 73 | 5 | — | — |
| Hosp. La Caruciña | — | — | 627 | 10 |
| Los 20+ establecimientos restantes | | 0 | | 0 |

**Ningún centro explains el corte**: los dos grandes (Central y Pastor Orozco, ~85% del volumen) y
todos los demás panduan simultaneous. Eso descarta un problema de una sala o de un hospital y
apunta a algo **central**: el proceso de sincronización o el envío del sobre.

#### La cola de eventos confirma la fecha

`sismai."EVENTOS"` (la cola del legacy) tiene eventos de `CERTIFICADO` y `CERTNACIMIENTO` solo hasta
el **04/08/2026**:

| Día | Eventos de certificado/nacimiento |
|---|---|
| 29/07 | 198 |
| 30/07 | 195 |
| 31/07 | 192 |
| **01/08** | (día del envío) |
| 03/08 | 207 |
| **04/08** | 134 |

Los últimos eventos son del **04/08**, que es el sobre de la semana 30 (cerrada el sábado 01/08):
la oficina **sí envió** esa semana. Lo que no hay es ningún evento posterior, ni una fila de
diagnóstico. La última MM capturada es del 11/08 y el último caso de investigación del 14/08
(§17.20), así que tampoco es que los centros dejaran de emitir: **dejaron de llegar al espejo**.

#### Conclusión

El corte es del **domingo 02/08/2026**, en la semana 31, después del envío correcto de la semana 30
del martes 04/08. Como afecta a todos los establecimientos a la vez y la cola no registra ni un
evento de diagnóstico posterior, la hipótesis más probable es una **interrupción del proceso de
sincronización** (o del envío) el 02/08, no un problema de captura en los centros.

**Confirmado por la oficina el 28/09:** los sobres **se emiten y se envían todos los martes**. Es
decir, los centros **sí siguieron capturando**: los datos de las semanas 31+ existen en el sistema y
no nos llegaron. **El hueco es recuperable** extrayéndolos del Oracle vivo (§17.24 y la fase 1 del
§17.17), y las cifras de agosto-septiembre que muestra el tablero son del extracto parcial, no las
de la oficina.

### 17.22 ❌ `HCASOSMMI` NO estaba desalineado: es una FK válida a `CASOS_MMI` (28/09/2026)

Corrige la hipótesis del §17.20. `HCASOSMMI` es **exactamente `ID − 2` en las 749 filas**, lo que
hacía pensar en un mapeo corrido. **No es así:** la desalineación es con la secuencia de la propia
tabla, y el campo es una llave foránea correcta.

| Prueba | Resultado |
|---|---|
| `RENGLON_CASOSMM.HCASOSMMI` → `sismai."CERTIFICADO"."ID"` | **0 de 749** |
| `RENGLON_CASOSMM.HCASOSMMI` → `sismai."CASOS_MMI"."ID"` | **748 de 749** |
| Renglones por caso (`HCASOSMMI` repetido) | ninguno: **1 renglón por caso**, 749 casos |
| El único huérfano | `ID_RENGLON 2912174605`, de **03/08/2018** (fuera de alcance) |

Es decir: `CASOS_MMI` es la **cabecera de la investigación** (nombre, sexo, edad, fecha de
ocurrencia) y `RENGLON_CASOSMM` es su **detalle obstétrico** (forma de parto, edad gestacional, control
prenatal, hijos). La relación es 1 a 1 y está bien. **El modelo `legacy/models_legacy.py` no necesita
corrección**; lo que hay que corregir es la conclusión del §17.20: el conteo de la tabla es
`COUNT(*)` (749) y `HCASOSMMI` sirve para encontrar la investigación, no el certificado.

#### Las 18 investigaciones de 2026 contra las 16 MM certificadas

Las 18 investigación de 2026 (por `FECHAOCURRENCIA`) contra los 16 certificados con
`HPRESENCIAEMBARAZO` IN (1,2):

| | Casos |
|---|---|
| MM certificadas (`HPRESENCIAEMBARAZO` 1 o 2) | **16** |
| Investigaciones de muerte materna en 2026 | **18** |
| MM **sin** investigación | 1 (27/01/2026) |
| Investigación **sin** MM certificada | **4** |

Sobre esas 4: son las fechas 07/04, 01/06, 04/06 y 07/07. En esas fechas **sí hay certificados de
fallecimiento de mujer** (10, 19, 19 y 8 respectivamente), pero **ninguno tiene el campo
`HPRESENCIAEMBARAZO` lleno**: están como `NULL`. O sea, las 4 muertes maternas que epidemiology sí
investigó **no se pueden ver en el tablero**, porque el certificado se emitió sin marcar
embarazo/puerperio. Es el mismo hueco de calidad de dato del §17.20, no un bug de conteo.

⚠ Nota sobre el sexo: los códigos **no son los mismos entre tablas**. En `CERTIFICADO`, `SEXO = 1` es
femenino; en `CASOS_MMI`, `HSEXO = 2` es femenino. Al cruzar por `SEXO` equivocadamente no aparece
ningún match, lo que reinforces la confusión. El cruce correcto de investigations con certificados
es por **fecha** (y `SEXO = 1` en el certificado), no por `HSEXO`.

**Conclusión de F:** no hay bug de mapeo que arreglar. La diferencia entre las 16 MM del tablero y
las 18 investigaciones (más la +1 violenta de la oficina) es **calidad del dato en origen**:
certificados maternos emitidos sin `HPRESENCIAEMBARAZO`. La acción correcta es pedir a la oficina
que complete ese campo (acción 4 del acta de conciliación), no tocar el código de mapeo.

### 17.23 La cola del sobre es una ventana móvil, no una semana (28/09/2026)

Al documentar el corte de captura (§17.21) se aclara una cosa del contrato de la cola que cambia
cómo se interpreta `T_EVENTOS`: **no es "la semana"**, es "todo lo que se movió desde el último envío".

#### Lo que muestra el sobre del 22/09

El `routlar1_2292026_1238.ZIP` (22/09/2026 12:38) trae `T_EVENTOS` con **9.496 filas**, de FECHA entre
el **16/09 13:01** y el **22/09 12:33**. Repartidas:

| Día | Eventos | Tablas distintas |
|---|---|---|
| 16/09 | 13 | 3 |
| 17/09 | 1.262 | 12 |
| 18/09 | 1.088 | 11 |
| 19/09 | 8 | 2 |
| 20/09 | 8 | 2 |
| 21/09 | 3.314 | 10 |
| 22/09 | 3.803 | 13 |

La cola **cruza dos martes** (15/09 y 22/09) y arranca el 16/09, que es el día siguiente al envío
anterior (`routlar1_1692026_1245.ZIP`, 16/09 12:45). O sea, arranca **16 minutos después del
sobre anterior**, no un lunes. Por tabla, lo que más viaja es `RENGLONTELE` (5.520),
`RENGLON_EPI15` (1.472), `DOCUMENTO` (501), `CAUSA_MMEDICO` (469) y los tres de natalidad
(`CERTNACIMIENTO`/`NAC_RNACIDO`/`NAC_MADRE`, 360 c/u) — más `CERTIFICADO` con 154.

#### Qué implica

1. **No se puede pedir "la semana 37" como ventana de reenvío.** Hay que pedir "desde el último
   envío", porque el sobre del 22/09 ya se llevó lo del 16-21/09 aunque la semana 37 Closing el
   19/09. Cualquier plan que pida "reenviar semanas 31 a 37" va a duplicar lo que ya se envió el
   17 y el 22, y `EVENTOS_SINC` no tiene clave única (§17.4) para que la deduplicación sea gratis.
2. **La etiqueta `SE-NN` del exportador es una conveniencia local**, no un campo del protocolo: el
   sobre real no nombra la semana, solo manda filas. El `PERIODO` viaja dentro de `DOCUMENTO`.
3. **Por eso el corte del 02/08 (§17.21) no se nota como "semana faltante" en la cola**: la cola
   seguiría enviando lo que haya, aunque sean pocos eventos. El 04/08 hay 134 eventos de
   certificado/nacimiento, y del 05/08 en adelante, ninguno. Los sobres del 15/09 y del 22/09
   existen, pero llegan vacíos de lo que importa.
4. **Al reintentar la sincronización (martes 29/09) hay que decidir la ventana antes de exportar**:
   `desde = último FECHA realmente enviado` (el 22/09 12:33 si se confirma ese sobre), no "lunes".

**Respuesta de la oficina (28/09): nadie conoce el criterio del TRUNCATE**, lo hace el sistema de
envío del legacy sin documentación. Por eso la ventana **no se puede calcular a priori**: se deriva
de lo observado (el corte es el último `FECHA` enviado, con ~16 min de margen) y se usa
`desde = último envío`. Ver §17.24.

### 17.24 ✅ Respuestas de la oficina (28/09/2026): el central usa semana epidemiológica

Las 4 preguntas abiertas quedan respondidas. Las dos primeras **desbloquean la extracción** y
corrigen el plan del §17.17.

**1. El central (nivel superior) numera las semanas epidemiológicas, no ISO.** Por lo tanto el cambio de §17.19 **no es una incompatibilidad de formato: es una corrección**, y el plan B de "no cambiar hasta confirmar" queda sin objeto. Se puede enviar con la numeración venezolana sin riesgo. Sigue siendo legítimo reenviar el histórico con la convención corregida, porque el legacy (`sismai."DOCUMENTO"."PERIODO"`) ya venía así y el central ya lo venía recibiendo.

**2. El corte del 02/08 es del envío semanal, no de la captura en los centros.** La oficina confirma que **los sobres se emiten y se envían todos los martes**. Eso cambia la interpretación del §17.21 en lo importante: **los datos de las semanas 31+ existen en el sistema del centro**, se emiten, y lo que falló es que no nos llegaran. Por lo tanto:

- El hueco **es recuperable**: la fase 1 del §17.17 los baja del Oracle vivo, en vez de resignarse a trabajar con el espejo truncado.
- No hace falta "pasar a nivel superior" a buscar los datos: están en el mismo servidor, en `SISMAI."CERTIFICADO"` y `SISMAI."NAC_RNACIDO"`.
- Las cifras de agosto-septiembre que hoy muestra el tablero no son definitivas: son las del extracto parcial, no las de la oficina.

**3. El desfase de 10 MN (218 vs 228) son faltantes.** Queda registrado como faltante del nivel Lara, **se revisa después y se escala a nivel superior** (acción 5 del acta). No bloquea nada más.

**4. Nadie conoce el criterio del TRUNCATE** de la cola: lo hace el sistema de envío del legacy, sin documentación. Por lo tanto **no se puede calcular la ventana a priori** y hay que derivarla de lo observado (§17.23): el corte observado es el del último envío (22/09 12:33), con 16 minutos de margen respecto al sobre anterior. Para la ventana del 29/09 se usa `desde = último FECHA realmente enviado` y se deja un margen de seguridad, aceptando que se repitan algunos eventos (que el central deduplica por `TABLA`/`ID`).

#### Script de la fase 1 (listo para el 29/09)

`migracion/extraer_mm_mn_roto.sh` (driver) + `migracion/extraer_mm_mn_roto.sql` (consultas).
Solo lectura: `SELECT` + `SPOOL`, nunca toca `EVENTOS_SINC`. Trae el periodo `>= 01/08/2026`
(semana 31, el día del solape sirve de control) de defunciones, nacimientos, los casos de muerte
materna y neonatal, y el catálogo de establecimientos. Genera un `manifiesto.txt` con el conteo de
filas por archivo y una bitácora. Ajustable con `DESDE=`, `SALIDA=`, `HOST=`.

Todo validado contra el espejo PostgreSQL: las 9 consultas ejecutan y las 89 columnas existen.
Dos errores se detectaron **antes** de tocar el servidor y se corrigieron:

- `CERTIFICADO."STATUS"` **no es NULL nunca** (es 1/0, 173.533/173.533), así que el filtro
  `STATUS IS NULL` devolvía **cero defunciones**: se eliminó.
- El filtro de nacimientos va por **`NAC_RNACIDO."FECHANACIMIENTO"`**, no por
  `CERTNACIMIENTO."FECHACERTIFICADO"`. En el espejo hay **1.522 certificados emitidos desde el
  01/08 que corresponden a nascimientos de junio y julio** (registro tardío): filtrar por el
  certificado traía datos que ya teníamos y perdía el periodo real. El importador usa la misma
  regla (`FECHANACIMIENTO` y, si falta, `FECHACERTIFICADO`). Los tardíos salen aparte en
  `nacimiento_tardio.csv` solo para conciliarlos.
- Los renglones de MM/MN se filtran por **`CASOS_MMI."FECHAOCURRENCIA"`** (la fecha de la muerte),
  no por `FECHAOPERACION` del renglón, que es la fecha en que se cargó la fila.

Sobre el espejo, la fase 1 rinde: 152 defunciones, 23 nacimientos de agosto, 1.499 registros
tardíos, 56 casos de investigación, 85 renglones de MN y 1 de MM. También se detectó que de los
29 recién nacidos de agosto **6 no tienen certificado** todavía, lo cual es normal (son recientes) y
queda anotado para el control de calidad de la carga.

### 17.25 ⚠ MN de las semanas 36 y 37, y el `repllar1.log` que falta (28/09/2026)

Dos datos de hoy que cambian el plan de la ventana del 29/09.

#### 1. La oficina cargó MN de las semanas 36 y 37 (28/09/2026)

Avisaron que **el lunes 28/09 cargaron muertes neonatales de las semanas 36 y 37** y que **mañana
(29/09) confirman la cantidad**. Qué se sabe y qué no:

- **No se conoce la cifra todavía.** No se escribe ningún número en el acta: hasta que la oficina
  lo confirme, poner uno sería inventarlo.
- **Cambia la base de comparación del desfase de 10 MN** (acción 3 del acta, 218 vs 228). Ese
  desfase se había medido contra un espejo congelado. Con MN de las semanas 36–37 recién cargados
  en el centro, **el número de control hay que rehacerlo**: la diferencia anterior puede ser
  completamente distinta. El 218/228 queda como registro histórico, no como conclusión vigente.
- **El rango de la extracción ya cubre esas semanas**: `DESDE=01/08/2026` (inicio del hueco) cubre
  la 31 en adelante, y las semanas 36 y 37 caen de sobra. No hay que ampliar nada por este motivo.
- **Ojo con las definiciones:** el MN del tablero y del acta sale de `Defuncion` (0–27 días entre
  `FECHA_M` y `FECHA_N`), no de `RENGLON_CASOSMI`. Si la cifra de la oficina viene de los renglones
  MMI, **no es comparable** con la nuestra y habría que pedir el criterio. Queda como pregunta para
  el 29/09 junto con la cantidad.

#### 2. El sobre semanal ya no trae 5 archivos desde el 08/09 (regresión)

`migracion/preflight_ventana.sh` compara el `routlar1_*.ZIP` más reciente con los 5 archivos que
debería traer. Resultado sobre `enviados/`:

| Sobre | Fecha | Archivos | Falta |
| --- | --- | --- | --- |
| `routlar1_242026_1552.ZIP` | 24/08/2026 | 5 | — |
| `routlar1_1732026_1532.ZIP` | 17/08/2026 | 5 | — |
| `routlar1_2652026_1648.ZIP` | 26/08/2026 | 5 | — |
| `routlar1_3062026_1551.ZIP` | 30/08/2026 | 5 | — |
| `routlar1_892026_1357.ZIP` | 08/09/2026 | **4** | `repllar1.log` |
| `routlar1_1692026_1245.ZIP` | 16/09/2026 | **4** | `repllar1.log` |

**`repllar1.log` desapareció del paquete a partir del 08/09/2026.** Es el log de replicación, no un
dato: `routlar1.dmp` sigue viniendo con contenido, así que **los sobres siguen llevando los
registros**. Lo que se perdió es la traza de replicación, que es justo lo que serviría para saber
qué se procesó y qué no.

Esto confirma el pendiente que ya estaba anotado en §17 («revisar la generación de los 5 archivos del
ZIP del martes»): el proceso que los produce (`RoutLar1`/scripts de `/home/salud/bin`) dejó de
escribir ese log. **A revisar en el servidor el 29/09**, junto con lo demás. No bloquea la
recuperación de MM/MN (que lee de `CERTIFICADO`/`NAC_RNACIDO`, no del sobre), pero sí debilita la
auditoría de los envíos semanales.

#### 3. Estado del código al 28/09

- `manage.py cargar_mm_mn_roto` listo y probado (20 pruebas): idempotente, no pisa trabajo humano,
  resuelve organización por nombre dentro del árbol Lara, y **aborta** si el catálogo de
  establecimientos no trae las raíces Lara en vez de adivinar.
- `migracion/preflight_ventana.sh` listo; sobre el estado actual da **FALLO** (correcto: hoy no hay
  respaldo ni es día de envío). Calcula `DESDE` desde lo último cargado (última defunción
  31/08/2026, último nacimiento 08/08/2026).
- El tablero ya avisa cuando la serie está incompleta (`cobertura` en `/api/registros/dashboard/`):
  hoy reporta **nacimientos 51 días atrasado** y **defunciones 28 días**, que son los números que
  justifican no publicar totales de agosto-septiembre como definitivos.

---

## 18. [COMPLETADO] Conciliación SIS-04/EPI-12 crudo vs SISV, 2009–2026 (28/09/2026)

App `conciliacion` (propia; no toca `vigilancia`) + `manage.py conciliar_eno`. Compara, por
**año + semana + organización + evento**, la transcripción legacy (`DOCUMENTO` → `RENGLONTELE` →
`CODIFICADOR`, filtrando árbol Lara y `TIPO=1`) contra lo que realmente guardó SISV.

**Resultado: `diferencia = 0` en los 18 años.** 530.827 celdas, 615.135 detalles por centro,
8.740.569 casos de enfermedad, todos cuadrados. **El ETL es fiel: no hay datos que recuperar.**

Lo que queda fuera está explicado y es por diseño, no pérdida:

| Qué | Filas | Casos | Por qué |
| --- | --- | --- | --- |
| Cuadra contra SISV | 482.635 | 8.740.569 | — |
| Pseudo-TOTAL excluido | 31.534 | 33.375.675 | no son enfermedades (78,9% del volumen) |
| 34 enfermedades sin equivalente ENO | 16.658 | 603.625 | no existe evento ENO que las reciba |
| **Cifra correcta, centro perdido** (fallback `LEGACY-LARA`) | 16.748 | 1.824.303 | 263 establecimientos legacy sin organización propia |

Avisos que evitan conclusiones equivocadas:

- **Pseudo-TOTAL no es enfermedad.** `1126717818` «TOTAL DE PACIENTES ATENDIDOS» (802.539 casos solo
  en 2026) se excluye; `1126717832` «TOTAL DE PACIENTES HOSPITALIZADOS» **sí** tiene equivalente ENO
  y se conserva. Tratarlos igual produce cifras absurdas.
- **Lo no conciliado de 2026 son 25.634 casos, el 98% código 041 «SÍNDROME VIRAL (B34)»**, no un
  fallo de carga. El histórico de esas 34 enfermedades son 375.913 casos de código 225
  (infecciones respiratorias, que la oficina dejó de llenar) y 220.273 de código 041.
- **Atribución de quién transcribió: parcial y no es una cuenta de persona.** `HISTDOC.INSTANCIA` es
  la **estación de trabajo** (`USUARIO` está vacío en las 58.596 filas), solo registra
  `EVENTO='Creado'` —no cada edición— y arranca el **05/08/2019**. Completa desde 2020, parcial en
  2019, ninguna antes; antes de esa fecha el campo queda vacío a propósito.

Decisión de diseño que conviene no deshacer: cuando varios establecimientos legacy caen en la misma
organización, el detalle deja `sisv_h/sisv_m` en `NULL` y marca `colision`, porque SISV guarda la
**suma** y repartirla entre centros sería inventar.

---

## 19. [COMPLETADO] Fase B — muertes ENO vs CERTIFICADO y el establecimiento perdido (28/09/2026)

**El renglón MORTALIDAD del ENO nunca se usó.** `RENGLONTELE."MUERTESHOM"/"MUERTESMUJ"`
suman **3.618 muertes en todo 2009–2026** frente a **173.533 certificados de defunción**:
el 2%. Por eso la conciliación de la fase A marcaría `MORTALIDAD` como `CUADRA` sobre
ceros. No es un defecto de la migración: las oficinas nunca transcribieron muertes al
EPI-12. La mortalidad real de SISV vive en `registros.Defuncion`.

**`CERTIFICADO` → `Defuncion` está completo: 173.533 = 173.533.** Pero la mitad estaba
inutilizable por falta de centro, y la causa era un bug real del importador:

- `importar_legacy_registros._defunciones` leía solo `CERTIFICADO."HESTABLECIMIENTO_OCUR"`.
- Ese campo viene **nulo en 87.203 de los 173.533 certificados**, mientras
  `"HESTABLECIMIENTO"` **siempre está** (en 87.203 de 87.203; cero casos con ambos nulos).
- Resultado: 87.203 muertes importadas sin nombre de establecimiento y, por tanto, con
  `organizacion_id IS NULL` — el 50,3% del histórico de defunciones, invisible para
  cualquier usuario con alcance de centro.

Corregido en dos pasos:

1. `importar_legacy_registros` ahora usa `_OCUR` **y, si es nulo, `HESTABLECIMIENTO`**
   (misma precedencia que ya usaba `cargar_mm_mn_roto`). Evita que se repita.
2. `manage.py recuperar_establecimiento_defuncion [--ejecutar]` rellena el nombre en lo ya
   importado. Un solo `UPDATE ... FROM` en transacción, **solo sobre campos vacíos**:
   nunca pisa un establecimiento ya escrito. Idempotente.

Aplicado sobre la BD: **87.203 defunciones recuperadas** y, con
`asignar_organizacion_legacy --ejecutar`, **87.240** asignadas a su centro (se crearon 4
organizaciones y se reutilizaron 711). Quedan **70 defunciones sin centro**, de 39
establecimientos que no están en el árbol Lara («DES PORTUGUESA», hospitales de otros
estados): es correcto que no se inventen centros.

Efecto colateral útil: el mismo comando asignó **14.460 fichas de vigilancia** que también
estaban huérfanas. Las 8.703 que siguen sin centro son fichas individuales sin
establecimiento (se agrupan por residencia), lo cual es lo esperado.

Con esto la mortalidad por año queda atribuida al 100% en 2009–2026 (de 4 centros en 2009
a 100–140 por año). 6 pruebas nuevas; suite completa **137 OK**.

---

## 20. [COMPLETADO] Fase C — MM/MN por semana, y dos caídas de captura que nadie había visto (28/09/2026)

Al contrastar el MN de SISV (`Defuncion`, 0–27 días entre `fecha_nacimiento` y `fecha_evento`)
contra el registro materno-infantil de la oficina (`sismai."CASOS_MMI"`, 10.737 casos 2009-2026,
con `EDAD` en horas/días/meses/años y enlace `HDOCUMENTO` → `DOCUMENTO` → centro + semana):

**El MN de SISV sigue bien al registro de la oficina** en los años con captura normal
(2015-2026 difieren en el orden del 5-15%). Eso valida la definición de 0 a 27 días que ya
usa el tablero. Los neonatos de `CASOS_MMI` son las filas en horas (1.912) y días ≤27 (5.251).

**Pero hay dos caídas de captura de meses que ninguna pantalla detecta:**

| Serie | Normal | Colapsada | Recuperada |
| --- | --- | --- | --- |
| Defunciones | ~1.000/mes | **2019-06 → 2021-07** (11-90/mes) | 2021-08 |
| Nacimientos | ~900/mes | **2019-10 → 2021-11** (5-45/mes) | 2021-12 |

En las 21 meses de 2019-06 a 2021-02 hay **3.083 certificados frente a 22.779** en los 21
meses previos: faltan ~19.700. Las defunciones de 2019 (5.291) y 2020 (427) no son un
cambio epidemiológico, es que el sistema dejó de capturar.

**Y la información sí se registró en otro lado:** el registro MMI de la oficina tiene **455
casos en 2019 y 334 en 2020**, con 264 y 165 neonatos, mientras el sistema de certificados
tenía 167 y 5. O sea: durante la caída se registró la mortalidad materno-infantil en un
sitio y no en el otro. Es la misma lógica del hueco MM/MN de agosto-septiembre 2026 (§16), dos
años antes, y nadie lo había detectado.

Por qué el tablero no lo avisa: `_cobertura` marca meses **vacíos**, no meses **degradados**.
Comprobado: entre 2009-01 y 2026-08 **no hay ni un solo mes con cero filas** en nacimientos,
defunciones ni fichas, así que `meses_sin_datos` no se dispara nunca y el banner solo funciona
por `atraso_dias` (días sin registrar). Es un control de "voy al día", no de "este período está
completo". Detectar una caída exige umbrales, y un umbral mal puesto inventa huecos falsos; por
eso **no se cambió nada sin decidir** (ya resuelto, ver §20.2).

Para responder si esos certificados existen en el Oracle de origen (que es lo que decide si la
pérdida es recuperable o definitiva) está `migracion/diagnostico_hueco_2019_2021.sh`: solo
lectura, conteo mensual de `CERTIFICADO.FECHA_M` y `NAC_RNACIDO.FECHANACIMIENTO` en 2018-2022,
local o por ssh (`HOST=192.168.5.200`, `SIMULAR=1` para ver qué haría sin correr). **No se ha
podido ejecutar**: `192.168.5.200` no responde desde la red de trabajo actual. En el espejo los
números del colapso son los mismos en `sismai."CERTIFICADO"` que en `registros_defuncion`
(51/36/83/34...), o sea que el importador es fiel: si falta, falta en el origen.

> ⚠ **Superado por §21 (CERRADO 29/09/2026):** la definición quedó resuelta sin preguntar a la
> oficina — la muerte materna son las filas que enlazan con `RENGLON_CASOSMM`, y el indicador del
> tablero ya sale de ahí. Lo que sigue es el registro de la duda original, a modo de historial.

**MM sigue bloqueado por una definición, no por un bug:** `CASOS_MMI` no distingue la muerte
materna de la infantil. En el grupo de edad «años» hay 708 personas de 12-50 años con
`HSEXO=2`, lo que sugiere que **aquí 2 = F**, al revés que en `RENGLONTELE` (donde 1 = F y
2 = M, verificado con nombres). Con las dos convenciones mezcladas, cualquier cifra de MM
salida de ahí sería una suposición. Hace falta que la oficina diga qué filas de `CASOS_MMI`
son maternas.

### 20.1 Conciliación neonatal semanal (cerrado) — `manage.py conciliar_neonatal`

El MN quedó conciliado de verdad, por semana y centro: modelo `conciliacion.ConciliacionNeonatal`
(migración `0003`) y comando homónimo, con `--desde/--anio/--ejecutar/--csv/--todo-pais/--alerta`.
Dry-run por defecto, CSV con BOM, 9 pruebas nuevas; suite completa **146 OK**.

| Año | Legacy | SISV | Dif. | % |
| --- | --- | --- | --- | --- |
| 2018 | 452 | 516 | -64 | -12 % |
| 2019 | 262 | 171 | **+91** | **+53 %** |
| 2020 | 172 | 11 | **+161** | **+1464 %** |
| 2021 | 242 | 412 | -170 | -41 % |
| 2022 | 564 | 627 | -63 | -10 % |
| 2023 | 793 | 776 | +17 | **+2 %** |
| 2024 | 583 | 580 | +3 | **+1 %** |
| 2025 | 384 | 389 | -5 | **-1 %** |
| 2026 | 234 | 218 | +16 | **+7 %** |

Dos sistemas independientes (el registro MMI de la oficina y los certificados de SISV) **coinciden
casi exacto en 2023-2026**. Eso valida a la vez la definición de 0-27 días del tablero y el
importador. 2009-2018 sale -10 % a -30 % (SISV por encima): el formulario MMI se rellenaba menos
que el certificado, no al revés. Solo 2019-2020 se invierte, y es la caída de captura.

Dos trampas del legacy que hubo que esquivar:

- **`DOCUMENTO."PERIODO"` no es una semana**, es un número de formulario del centro: en 2019 el
  periodo 29 va del 2 de enero al 12 de septiembre, y hay **20.446 pares de periodos solapados**.
  La semana se calcula **en los dos lados desde la fecha real del evento** con
  `vigilancia.services.semana_epidemiologica`.
- **`DOCUMENTO."TIPO"` = 23** en los 10.754 documentos de `CASOS_MMI`, no 1 (1 es el ENO de
  mortalidad, `RENGLONTELE`). Filtrar por 1 deja el lado legacy vacío **en silencio**: la primera
  corrida dio 0 sin avisar. Hay una prueba que fija el 23.

⚠ El lado SISV solo cuenta defunciones **con fecha de nacimiento** (104 sin ella en 2026): es un
mínimo, y las que no la tienen pueden ser neonatos que se quedan fuera.

### 20.2 Detección de meses degradados (HECHO 02/10/2026)

Lo que el §20 dejó pendiente («no se cambió nada sin decidir») ya está hecho. `ConfiguracionGeneral`
ganó tres campos (migración `registros.0007`): `detectar_meses_degradados` (bool, por defecto
`True`), `factor_mes_degradado` (float, `0.40`) y `min_meses_historia` (entero, `12`), expuestos
por `GET/PUT /api/registros/configuracion/` (escribe quien `puede_configurar`) y persistidos en la
BD; no hay UI de configuración.

`DashboardView._meses_degradados(series, cfg, rango)` recorre los meses terminados de cada serie
(en alcance) y marca un mes cuando su total cae por debajo de `factor × mediana` de los últimos
`min_meses_historia` meses **normales** (los no marcados). La base se ancla así al último nivel
sano: con una mediana móvil corriente, a los 12 meses de caída la referencia ya estaría tan baja
como la caída y dejaría de avisar. Es conservador: exige 12 meses normales antes de marcar,
ignora el mes en curso (a mitad de mes siempre está a medias) y se puede desactivar. El rango
solo filtra lo **reportado**, no la base: mirando 2026 no avisa de la caída 2019-2021; mirando
2019/2020/2021 sí. `_cobertura` lo entrega como `meses_degradados` y `completo` pasa a ser falso
si hay alguno; `AvisoCobertura` (Tablero.jsx) lo muestra bajo «Meses muy por debajo de lo
habitual».

Verificado contra la BD real: con `factor` 0,40 y 12 meses de historia, 2020 marca **14 meses de
nacimientos** (dic 2019–ene 2021) y **13 de defunciones** (dic 2019–dic 2020), justo las caídas
descritas arriba; 2026 marca **1** en cada serie (agosto de 2026, el corte del 02/08). 5 pruebas
nuevas (`MesesDegradadosTableroTests`), suite **227 OK**.

---

## 21. [CERRADO 29/09/2026] La muerte materna: el registro de investigación manda sobre el certificado

**No hubo que preguntar nada a la oficina.** La pista de §21.1 funcionó tal cual y además corrigió
el indicador del tablero, que estaba mal desde siempre. Resumen de lo verificado y aplicado:

- `sismai."RENGLON_CASOSMM"` tiene **749 filas** y `sismai."RENGLON_CASOSMI"` **9.993**; `CASOS_MMI`
  tiene 10.742. `HCASOSMMI` **es una llave válida a `CASOS_MMI."ID"`**: 748 de las 749 filas de MM
  enlazan y traen `FECHAOCURRENCIA`. El grano es (persona, causa), pero en la práctica hay **748
  personas distintas en 748 renglones**, así que en MM contar renglones sí es contar muertes.
- **El "bug de mapeo" de §17.18 no existía.** `HCASOSMMI` no está desfasado: es el ID de la persona
  (997186319 y compañía), y por eso `SUM(HCASOSMMI)` da 658.439.440.845. `PERIODOOCURRENCIA` viene
  `NULL` en las 749 porque **no es la fecha**: la fecha de la muerte está en
  `CASOS_MMI."FECHAOCURRENCIA"`. No hay que corregir `models_legacy.py` ni el orden de columnas.
- **El MM sí es atribuible a un centro**, igual que el MN: sale por `CASOS_MMI."HDOCUMENTO"` →
  `DOCUMENTO."HORIGEN"`, y se reparte en **19 establecimientos**, todos del árbol Lara (502 en el
  central, 118 en `DES LARA`, 81 en Pastor Oropezá IVSS...). No hizo falta el agregado sin
  organización para nada.
- `DOCUMENTO."TIPO"` es **23** en los formularios MMI, no 1, igual que en la conciliación neonatal.

### 21.1 El hallazgo: el indicador de MM del tablero estaba subcontando

El tablero contaba MM como `Defuncion.embarazo_o_puerperio`, que viene de
`CERTIFICADO.HPRESENCIAEMBARAZO IN (1, 2)`. **Ese campo es un aviso opcional del certificador, no un
registro**: el certificado de defunción se diligencia en el hospital y describe a la mujer que
murió; el embarazo o puerperio es un dato adicional que el certificador marca **si se le ocurre**.
Lo hace en una fracción de los casos:

| Año | MM en el registro de investigación | MM en el certificado | Marcado |
| --- | --- | --- | --- |
| 2016 | 65 | 1 | 2 % |
| 2017 | 78 | 3 | 4 % |
| 2019 | 40 | 0 | 0 % |
| 2022 | 70 | 4 | 6 % |
| 2023 | 65 | 12 | 18 % |
| 2025 | 39 | 23 | 59 % |
| **2026** | **18** | **7** | **39 %** |
| Total 2009–2026 | 748 | 89 | 11,9 % |

> La columna «MM en el certificado» está tomada del estado **previo** a `corregir_mm_legacy`
> (§17.20), cuando el `embarazo_o_puerperio` del certificado solo marcaba el código 1
> (89 total / 7 en 2026). Con la corrección 1+2 el certificado marca **191** en el histórico y
> **16 en 2026** — que es lo que el espejo directo de `sismai."CERTIFICADO"` da. La tabla ilustra el
> subconteo original, no la cifra vigente.

**El registro da 18 para 2026, que es exactamente los 17 + 1 violenta que reportó la responsable de
Lara.** Con el indicador anterior el tablero decía 7.

La prueba de que no es un problema de captura sino de diligenciamiento: en 10 de las fechas de MM de
2026 hay defunciones femeninas en PostgreSQL ese mismo día, con el campo sin marcar. La muerte se
capturó; lo que no se llenó fue el aviso.

### 21.2 Lo que se aplicó

- **El tablero** (`registros/views.py::_mortalidad_materno_infantil`) cuenta MM desde
  `RENGLON_CASOSMM`+`CASOS_MMI` y expone `mm_certificadas` / `mm_codificadas` / `mm_pendientes` al
  lado, con `mm_fuente` para saber de dónde salió el número. `/reportes` usa la misma fuente.
- **Recorta por alcance** como el MN, porque el registro trae establecimiento. Con alcance de centro
  y **cero MM atribuidas a ese centro** se cae al certificado en vez de mostrar 0: un 0 ahí
  significaría "este centro no tuvo muertes maternas", que es justo lo que no se sabe. En el mirror
  de desarrollo todos los establecimientos caen al agregado porque `Organizacion` solo tiene las 6
  demo; con `asignar_organizacion_legacy` aplicado resuelve.
- **`manage.py conciliar_mm`** (gemelo de `conciliar_neonatal`, grano año/semana/organización): 567
  filas con la BD corregida (HPRESENCIAEMBARAZO 1+2, §17.20), 748 del registro contra **191
  certificados**, **88 semanas CUADRA, 31 DIFERENCIA, 406 solo en el registro y 42 solo en el
  certificado**. (Las cifras de la primera versión — 460 filas, 89 certificados, 33/36/382/9 — eran
  del estado previo a `corregir_mm_legacy`, cuando el certificado solo marcaba el código 1.) La
  diferencia **es** el hallazgo y el comando la reporta como tal en vez de esconderla.
- Modelo `conciliacion.ConciliacionMaterna`, migración `0004`, 8 pruebas nuevas; las de MM del
  tablero fijan el caso real (18 del registro contra 1 certificado) y que un registro vacío **no** es
  un cero. Suite: **156 pruebas** (antes 146).

### 21.3 Las 42 semanas «solo en el certificado»: ninguna fuente es completa

Al revés de lo temido, hay **42** semanas (post-corrección 1+2) con muerte materna **en el
certificado y no en el registro de investigación**, y no son ruido: las causas son *síndrome HELLP*,
*otras inercias uterinas*, *choque hipovolémico* y *trabajo de parto prematuro espontáneo*, más **una
violenta** (*agresión con disparo*, 2012), que es el «+1» que la responsable separó del resto. (Con
el certificado en su estado previo — solo código 1, 89 filas — eran 9 semanas; §21.2.) O sea: el
registro de investigación tampoco capturó todas. **El indicador es el del registro (es el que la
oficina usa y reporta) y el certificado se reporta aparte**, no se suman.

### 21.4 Las preguntas de §21.3 que ya no hacen falta

1. ~~¿Qué filas de `CASOS_MMI` son muerte materna?~~ **Resuelto**: las que enlazan con
   `RENGLON_CASOSMM`. No hace falta que la oficina defina nada.
2. ~~¿Qué significa `HSEXO` en `CASOS_MMI`?~~ **Resuelto por los datos**: las 18 MM de 2026 tienen
   `HSEXO=2` con edades de 16 a 38, o sea **2 = F** en esta tabla, al revés que `RENGLONTELE`
   (1 = F). Confirmado por 748 casos coherentes, no por 3 ejemplos.
3. ~~¿`CASOS_MMI` es acumulado o notificación por envío?~~ **No hace falta**: `RENGLON_CASOSMM` es
   una investigación por muerte, con una fila por persona, y su propia fecha.

Lo que **queda abierto** y sí conviene preguntar en algún momento, pero ya no bloquea nada:
por qué 10.111 de 10.742 filas de `CASOS_MMI` no tienen `CEDULA` y por qué hay cédulas repetidas
entre personas distintas; y qué son las 703 filas sin `UNIDAD_EDAD`. Sin identidad confiable no se
puede cruzar `CASOS_MMI` con `CERTIFICADO` uno a uno, pero **para contar MM no hace falta**: el
conteo no requiere cruzar identidades.

**Unidad de edad sucia (02/12/2026).** `UNIDAD_EDAD` tampoco es fiable en `RENGLON_CASOSMM`: 49 de
749 casos traen `D`/`M`/`H` con edades de 15 a 49 (p. ej. «21 D» para una mujer de 21 años). Todo
caso de esa tabla es una mujer en edad reproductiva, así que `muerte_materna_detalle` informa
siempre `unidad_edad = "A"` y la API la rotula «ANIOS». Sin eso, el detalle semanal mostraba «21 D»
y parecía un caso de mortalidad infantil.

### 21.5 Lo que se descartó

La idea de reclasificar MM/MN **por causa CIE** (§20) sigue descartada y ahora se sabe por qué además:
en 2026 el 97,5 % de los certificados tiene `HCAUSABASICA` nula y solo 54 de 6.247 defunciones están
codificadas. El registro de investigación tampoco salva esto: su `HCAUSA_CIE10` viene sin catálogo
resuelto. La MM no se puede sacar del CIE mientras la codificación siga así.

---

## 22. [EJECUTADO 02/10/2026 — paso 1 cerrado y verificado] Respaldo total del Oracle y, aunque la sincronización sigue rota

> **El 02/10, en la oficina, el paso 1 se ejecutó y se verificó** (§22.7). Sigue pendiente lo demás: recompilar los 16 objetos (§22.3), que salgan 5 archivos (§22.4) y reevaluar (§22.5).

**Lo que pidió el usuario el 30/09:** respaldar la base de producción, corregir lo que impide que la
sincronización produzca los 5 archivos, y reevaluar los hallazgos después de que corra. **Alcance de esta
sección: dejar anotado el plan. Nada de lo de abajo se ha ejecutado todavía** (salvo los dos scripts
nuevos, que están escritos pero sin validar).

### 22.1 Lo que se encontró (30/09, solo lectura)

El paquete de la semana **`routlar1_2992026_137.ZIP` (29/09) trae 4 archivos, no 5**: `bloqlar1.log`,
`copyhistlar1.log`, `routlar1.log`, `routlar1.dmp`. Falta el quinto, que es el de replicación
(`repllar1.log` / `repllar1_mort.log` / `replla1_nata.log`).

Dos cosas que **no** son culpa del paquete:

- **`T_CERTNACI` no existe.** En `TEMP` hay 82 tablas, todas creadas el 29/09 a las 13:07, y sí están
  `T_CERTMORT`, `T_MADRNACI`, `T_RNACNACI` y `T_RNACANUL` — o sea que **el `CREATE` de natalidad corrió a
  medias**: la primera tabla falló y las demás se crearon igual.
- **`SISMAI.EVENTOS_SINC` está congelada.** 16.741 filas, **todas del 21/09 09:08** (la fecha del DROP+
  recreada), y solo de `PACIENTE_COND_ESPE`, `PACIENTE_FICHA_EPI` y `REG_VACUNACION`. **Ni un solo evento
  de `CERTIFICADO` ni de `CERTNACIMIENTO`.** Mientras no se encole, la sincronización no tiene materia
  prima aunque el paquete salga bien.

Además hay **16 objetos inválidos** (1 función `FIDPADRE`, 4 procedimientos `SPDOC`/`SPREGDSP`/
`SPREGEPI`/`SPREGTEL`, 11 vistas), siendo `NATALIDAD` laDependent de `T_CERTNACI`. Que estos objetos
inválidos **causen** la cola vacía es **una hipótesis razonable, no una causa probada**: el orden es
`CREATE T_CERTNACI` → vistas → **encolar** → `cr_repli_nata.sql`, y si todo el bloque falló en la primera
tabla, los eventos nunca llegaron a encolarse.

### 22.2 Pendiente 1 — Respaldo (lo primero, antes de tocar nada)

**Regla: ningún DDL en producción hasta que exista un respaldo verificado.**

- `migracion/respaldo_total.sh` (nuevo) — `exp` por esquemas `SISMAI TEMP HISTORICO INBDLAR1`.
  **Corregido el 30/09 (en casa):**
  1. **Credencial de base.** `exp` pide usuario/contraseña de Oracle, y la clave que abre el SSH del SO
     pero en la base da `ORA-01017` (probado el 30/09: `EXP-00056` → `ORA-01017` → `EXP-00030` →
     `EXP-00000`). Ahora el script **aborta sin `CLAVE_ORACLE`** (leída de `legancy_conf/credenciales.env`
     o del entorno, nunca en duro) y usa **`USUARIO_DB`** (configurable; por defecto el mismo del SO),
     porque la cuenta que exporta en la base puede ser distinta del usuario SSH (p. ej. `respaldo`).
     Sigue haciendo falta que el usuario dé la clave. Las claves de `SISMAI`/`TEMP`/`HISTORICO` están en
     `SaludCor/ActualizaS/System.cfg` del share pero **ofuscadas**, y no es seguro descifrar credenciales
     de producción para armar un respaldo: **el usuario debe dar una clave válida o autorizar crear un
     usuario de export.**
  2. `INDEXES=Y`/`CONSTRAINTS=Y`/`GRANTS=Y` → el `.dmp` ya es un respaldo **íntegro**.
  3. La contraseña ya **no queda en un parfile legible**: el parfile se escribe con `chmod 600` dentro
     del servidor y se **borra al terminar** cada esquema.
  4. Los esquemas corren **secuencialmente** (una exp espera a la anterior antes de arrancar), no los 4
     a la vez (el UNDO es de 1 GB, §17.7). Quitado el `FULL=Y` que hacía que `exp` ignorara `OWNER` y
     exportara la base completa 4 veces.
- `migracion/espejo_csv.sh` (nuevo) — respaldo por CSV con `sqlplus / as sysdba`, que **no necesita clave
  de base** y que PostgreSQL **sí** puede leer (un `.dmp` es binario de Oracle y no se puede importar,
  §17.8). **Lo que ya quedó verificado el 30/09** (simulación + prueba real, no solo escrito):
  - El conteo de control sale con **525 tablas** de los 4 esquemas y la estructura trae
    **exactamente 525 `CREATE TABLE`**: el contraste es el criterio de éxito, no "salió sin error".
  - Extracción real de `SISMAI.ACTIVIDAD`: **6.542 líneas de 13 campos**, con acentos correctos
    (`Niños y Adolescentes Abandonados`). Un renglón por fila, que es lo que exige el `COPY`.
  - `TEMPS.T_USUARIOS`: 5 filas, 21 campos.
  - La clave **ya no está en el repo**: se lee de `legancy_conf/credenciales.env` (ignorado por git) o
    de la variable `CLAVE`; sin ella el script se detiene con mensaje claro.
  **Lo que falta:** correrlo de verdad (2-4 h) y cargar a PostgreSQL. Los ajustes de sqlplus que lo
  hacen funcionar están comentados en el script porque no son evidentes: `SET WRAP OFF`/`TAB OFF` (sin
  ellos una fila larga se parte en varias y el `COPY` no cuadra columnas), `SET TRIMSPOOL ON`,
  `SET COLSEP ','` y `SET NUMWIDTH 20`. La base es **`WE8ISO8859P1`**, no `WE8MSWIN1252` como dice
  `AGENTS.md`; por eso `NLS_LANG` va en el entorno del proceso (en 10.1 `ALTER SESSION SET NLS_LANG` no
  existe) y hay que forzar `AMERICAN_AMERICA.AL32UTF8`. El DDL se saca con `GET_DDL` en un `SELECT`
  pelado porque el buffer de `DBMS_OUTPUT` es acumulativo y está capado a 32 KB: por PL/SQL abortaba en
  la tercera tabla.
- Destino: `/home/oracle` (59 GB libres). **Los dumps/CSV no van al repositorio** (datos sensibles) y
  deben quedar con permisos restringidos.

### 22.3 Pendiente 2 — Recompilar los 16 objetos (solo tras verificar el respaldo)

**Escrito el 30/09 (en casa):** `migracion/recompilar_16_objetos.sql` (lanzable con `sqlplus / as sysdba`
o con `migracion/recompilar_16_live.sh`, que hace el `ssh`/`sshpass` y pide confirmación), con la lista
exacta del §22.1 y **sin importar el `crear.sql` del share**. No se ha ejecutado: **cambia objetos del
sistema en producción, la autorización del usuario es explícita y solo cubre estos 16.** Comportamiento:

- Primero comprueba que existe `TEMP.T_CERTNACI` y **aborta antes de tocar nada** si no está: como
  `NATALIDAD` depende de ella, recompilarla sin la tabla la dejaría igual de inválida y no habría
  servido (la vista H_DEPEN, en cambio, no se toca por omisión de tabla: está en la lista y se
  recompila normal).
- Recompila **solo** los 16 (función `FIDPADRE`, procedimientos `SPDOC`/`SPREGDSP`/`SPREGEPI`/`SPREGTEL`
  y las 11 vistas). Un `ALTER ... COMPILE` que falle **no aborta el bloque**: se anota `SQLERRM` y se
  sigue con el resto.
- Al final cuenta inválidos **antes y después** con `ALL_OBJECTS` (en el esquema `SISMAI`) y muestra
  `ALL_ERRORS` de lo que siga roto: número, no impresión.
- Si `T_CERTNACI` no existe porque su `CREATE` falló, hay que crearla antes (el DDL del share
  `crear.sql` **no se usa**: borra `EVENTOS_SINC`).

### 22.4 Pendiente 3 — Que salgan 5 archivos

- `migracion/preflight_ventana.sh` ya se ajustó para aceptar los tres nombres posibles del log y para
  **exigir** `T_CERTNACI`/`T_CERTMORT`, así que hoy detectaría el paquete de 4. **Pero validar ≠ generar:**
  el quinto archivo lo produce el cliente Windows, y **no hay acceso a esa máquina**.
- Los scripts del share (`SincFich`, `cr_repli_*`, `bloqueob.sql`) son de ~2020 y **no incluyen el
  orquestador semanal actual**; tampoco hay log de replicación del 29/09 que diga por qué no se creó
  `T_CERTNACI`. Hay que ubiquitous el cliente (`SistemaTransferencia.exe`) o su `.bat` Weekly.
- **Nunca** correr `crear.sql` (hace DROP+CREATE de `SISMAI.EVENTOS_SINC`) ni `bloqueob.sql` (mata
  sesiones) para «resolver» esto.

### 22.5 Pendiente 4 — Reevaluar los hallazgos

Solo tiene sentido **después** de que la sincronización corra y traiga eventos. Entonces se repite el
diagnóstico (`migracion/diagnostico_certnaci.sql`, salida de referencia en
`auditoria/diagnostico_certnaci_20260930.txt`) para comprobar: (a) que la cola `EVENTOS_SINC` volvió a
crecer con eventos de `CERTIFICADO`/`CERTNACIMIENTO`, (b) que el ZIP trae 5 archivos, (c) que
`T_CERTNACI` existe y (d) cuántos objetos siguen inválidos. Hasta entonces, **la concordancia
EN/ISO de §17 y las conciliaciones de §18–21 no se tocan**: describen el histórico ya cargado.

### 22.6 Lo que se necesita del usuario para el 01/10

1. **Clave de una cuenta Oracle con permisos de lectura** (o permiso para crear una de export) y la
   **cuenta de base** (`USUARIO_DB`, puede ser distinta del SSH). Sin esto el `.dmp` clásico no sale; la
   vía CSV con `sysdba` funciona igual y es la que ya está encaminada. El `respaldo_total.sh` aborta con
   mensaje claro si falten `CLAVE`/`CLAVE_ORACLE`, y `SIMULAR=1` muestra lo que haría.
2. **Autorización explícita** para el `ALTER … COMPILE` de los 16 objetos (ya la dio el 30/09, pero
   conviene recordarla al ejecutar). Correr solo tras **verificar el respaldo** (que los 4 `.dmp` pesen
   y el `.log` diga «terminado correctamente»).
3. **Acceso al cliente Windows** que arma el paquete, o el `.bat` Weekly actual, para cerrar el punto del
   quinto archivo.

#### Checklist del 01/10 (orden de ejecución)

| # | Paso | Verificación de éxito |
| --- | --- | --- |
| 1 | `migracion/preflight_ventana.sh` (el respaldo de hoy >13:00 ya existe) | 5 salidas verdes, `DESDE` calculado |
| 2 | `SIMULAR=1 ./migracion/respaldo_total.sh` | Imprime los 4 comandos `exp`, no ejecuta |
| 3 | `./migracion/respaldo_total.sh` con `CLAVE`+`CLAVE_ORACLE` (`--` SECUENCIAL) | 4 `.dmp` + 4 `.log` en `respaldo_<fecha>_<hora>`; cada log con «terminado correctamente»; SHA-256 en pantalla |
| 4 | Respaldar también por CSV con `migracion/espejo_csv.sh` (2-4 h, se puede dejar corriendo) | Conteo de control 525 tablas = 525 `CREATE TABLE`, filas por tabla en los CSV |
| 5 | `manage.py cargar_mm_mn_roto --directorio salida_mm_mn_<fecha>` (dry-run) | Sin duplicados por `LEG-CERT-{id}`/`LEG-RN-{id}`; organizaciones resueltas en el árbol Lara |
| 6 | Ídem con `--ejecutar` | Conteo de registros nuevos; 0 pisados de CIE revisado |
| 7 | ¿Existe `TEMP.T_CERTNACI`? (comprobar con el diagnóstico) | «sí» → recompilar; «no» → pedir el DDL que falta o crearla según `cr_repli_nata.sql` |
| 8 | `migracion/recompilar_16_live.sh` (tras autorización reiterada) | «Inválidos: antes N → después 0» (o lista explícita de lo que queda + `ALL_ERRORS`) |
| 9 | Volver a mirar la sincronización (el cliente Windows / `.bat` Weekly) | el ZIP de la semana siguiente trae **5** archivos |
| 10 | `migracion/diagnostico_certnaci.sql` de nuevo (salida a `auditoria/`) | `EVENTOS_SINC` creciendo con `CERTIFICADO`/`CERTNACIMIENTO`, ZIP de 5, `T_CERTNACI` presente |
| 11 | Reevaluar §22.1-§22.4 con lo observado y actualizar esta sección | Conclusiones por escrito |

> Regla dorada del día: **ningún DDL** (ni `ALTER COMPILE` ni `CREATE T_CERTNACI`) hasta que el
> respaldo del paso 3 esté verificado. El script `respaldo_total.sh` ya no exporta `FULL=Y` ni en
> paralelo: una exp por esquema, la siguiente arranca cuando la anterior termina.

_Anotado el 30/09/2026 y actualizado esa misma tarde (scripts de respaldo y recompilación corregidos y
listos; el despliegue sigue pendiente de ejecución). Al ejecutar mañana, actualizar esta sección con el
resultado real y mover lo que quede a §22.5._

---

### 22.7 [HECHO 02/10/2026] El respaldo salió, se verificó con `imp`, y no hizo falta ninguna clave nueva

Ejecutado desde la oficina contra `192.168.5.200`. **Copia local en `/home/program/respaldos_sismai/`**
(permisos `600`, con `SHA256SUMS.txt`; los hashes coinciden 4/4 con los del servidor).

| Esquema | `.dmp` | Objetos que lee `imp SHOW=Y` |
| --- | --- | --- |
| SISMAI | 1.023 MB | 350 |
| HISTORICO | 91 MB | 10 |
| INBDLAR1 | 2,9 MB | 83 |
| TEMP | 16 KB | **0** |

- **TEMP sale vacío** porque `respaldo` no ve ese esquema. No es un `.dmp` roto: es que la cuenta no
  tiene permiso. Para respaldar TEMP hace falta otra cuenta.
- **La verificación que sí importa es `imp ... SHOW=Y FROMUSER=<esquema>`**: que el `.dmp` pese y el
  log diga «terminado» no prueba nada, porque un export cortado también pesa. `imp` recorre el archivo
  entero sin escribir nada y avisa si está truncado. Sin `FROMUSER` responde `IMP-00031`, y el `USERID`
  va en la línea de comandos porque si no, en segundo plano, cae a pedir el usuario por stdin.
- `respaldo_total.sh` quedó **fusionado** entre lo escrito desde casa (secuencial por esquema, parfile
  con `chmod 600` que se borra al final, `GRANTS`/`INDEXES`/`CONSTRAINTS=Y`) y lo corregido en la
  oficina. Tres cosas que solo se learn en la oficina: la cuenta por defecto es `respaldo` (`oracle`
  no tiene clave conocida), el destino va en `$HOME` (a `respaldo` no le escribe `/home/oracle`), y
  **la espera del export no puede ser por PID** porque `exp` hace fork: el proceso que devuelve
  `echo $!` muere mientras el hijo sigue escribiendo, y eso se midió como un `.dmp` de 351 MB de los
  1,02 GB finales. Ahora se espera la línea de fin del log, y el éxito se acepta en inglés y en
  español porque sale según `NLS_LANG` (buscar solo «terminado correctamente» marcó `[REVISAR]` un
  export que sí había terminado).
- **`espejo_csv.sh`** quedó adaptado a `respaldo` y validado (443 tablas, 443 `CREATE TABLE`), pero
  **sin extraer datos**: es la vía para PostgreSQL, no un respaldo.

**El quinto archivo tiene dueño:** el cliente Windows `192.168.5.133` tiene el cliente Oracle y
Centuria y ejecuta `SistemaTransferencia.exe`, que vive en el share del servidor
(`/home/salud/Aplicaciones/SISMAI/`). Desde el equipo de desarrollo responde SMB 139/445 y RPC 135,
pero **RDP 3389 está cerrado**: hace falta habilitarlo o ir a esa máquina.

### 22.8 ✅ El colapso de captura 2019-2021 es real en el ORIGEN: la pérdida es definitiva

`migracion/diagnostico_hueco_2019_2021.sh` **ejecutado contra `192.168.5.200`** el 02/10/2026, solo
lectura. Salida de referencia: `auditoria/diagnostico_hueco_2019_2021_20261002.txt`.

La pregunta era binaria — ¿los certificados están en el origen y no se extrajeron, o nunca se
capturaron? — y la respuesta es la mala: **el origen tampoco los tiene.**

| Serie | Normal | Colapso | Normal de nuevo |
| --- | --- | --- | --- |
| Defunciones | ~1.000/mes | **2019-06 → 2020-12** (11-95/mes) | 2021-01 (1.249) |
| Nacimientos | ~2.800/mes | **2019-09 → 2021-12** (5-398/mes) | **no se recuperó** |

**Contrastado mes a mes contra el espejo PostgreSQL: cuadran.** 48 meses de defunciones, diferencias
de 1 a 3 registros (2018-06: origen 1.165 vs espejo 1.162), que son los certificados con `FECHA_M`
nula que el filtro de mes no cuenta en uno de los dos lados. **El importador es fiel: no hay bug que
corregir y no hay nada que reextraer.**

**Corrige una afirmación anterior:** se decía que la natalidad «se recuperaba» en 2021-12. **No se
recuperó**: 2021-12 son **45 nacimientos**, el mes más bajo de toda la serie, después de 29 meses por
debajo de 400. Al publicar hay que decirlo así: entre 2019-09 y 2021-12 la serie de nacimientos no
es una caída, es un vacío de dos años y medio.

**Y el alcance del problema:** en el origen hay certificados hasta el **20/09/2026** y nacimientos
hasta el **11/09/2026**. O sea que el origen **sí sigue capturando**; lo que falta es que esos datos
lleguen a PostgreSQL, que es el problema de §22.4, no una pérdida histórica.

#### La conexión a `sqlplus` en ese servidor, y cuatro bugs del script

Solo funciona **Easy Connect con el servicio `bdlar1`**:
`sqlplus -s respaldo/respaldo@//localhost:1521/bdlar1`. Las otras tres fallan: usuario/clave a
secas → `ORA-12162`; `@lar1` → `ORA-12154` (no hay alias TNS); `@//host:1521/lar1` → `ORA-12514`,
porque **`lar1` es el SID y el servicio se llama `bdlar1`** (sale del `SID_LIST_LISTENER` del
`listener.ora`; el listener está sano y `lar1` está READY). Los scripts ya usan esa cadena.

Los otros tres fallos eran del script, no del servidor: `ORACLE_HOME` no viajaba al remoto (sin él
`sqlplus` da *Error 6 initializing SQL* / *sp1<lang>.msb not found*, que parece de permisos y es
otra cosa); el `ENV_ORACLE` iba sin `;` y bash intentaba exportar el comando entero; y **el resumen
salía vacío con los 48 meses ahí cargados**, porque el awk usaba `-F'|'` y sqlplus en `-S` alinea
los campos con tabulaciones (`MESES\t\t2018-01 \t\t    1172`). Con `[ \t]+` funciona. Ese
último es el peor tipo de fallo —aparenta que no hay datos cuando sí los hay— y era el único que
quedaba sin detectar, porque el script «terminaba bien».

### 22.9 [PENDIENTE] La información de 2019-2021 que el nivel central habría cargado en otro formato

> Anotado el 02/10/2026 a partir de lo que informa la oficina. **Matiza §22.8**, que dio la caída por
> pérdida definitiva *en el origen SISMAI*: puede existir una fuente paralela del nivel central.

Contexto aportado por el usuario:

- **El respaldo del 02/10/2026 está al día e incluye la semana epidemiológica 38 completa y parte de
  la 39.**
- En **2019-2020** (pandemia; el hueco llega hasta 2021) **el estado no usó el sistema**. El **nivel
  central cargó esa información** y, al parecer, **la pasó en otro formato** para que se pudiera
  ubicar la información del estado.

Qué queda por averiguar (no se ha hecho nada todavía):

1. **Ubicar** esos datos del nivel central (¿dónde están? ¿planillas, Excel, otro sistema, otro
   dump?).
2. **Revisar su estructura** y decidir si se pueden **incorporar a la base de datos sin perder**
   la información ya cargada (nacimientos/defunciones del periodo y las conciliaciones §18–§21).
3. Determinar el **alcance**: ¿son **solo certificados de defunción**, **solo nacimientos**, o
   ambos? ¿traen CIE, fechas y establecimiento suficientes para el ETL?
4. Si se incorporan, **reconciliar** contra el origen y documentar el alta como una fuente nueva
   (no como corrección del legacy).

Regla: **no cargar nada de esta fuente** hasta tener el archivo y su estructura a la vista; y si se
carga, hacerlo **aditivo** (nunca borrar ni pisar lo ya importado), igual que
`cargar_mm_mn_roto`.

## 23. [HECHO 02/10/2026] Los certificados oficiales: EV-14, EV-25 y el registro semanal MM/MN

El usuario aportó 8 capturas de los formularios reales (`capturas/certificado_nacimiento.jpg`,
`certificado_defuncion.jpg`, `pantalla1_mm.jpg` … `pantalla6_mm.jpg`; los números de certificado están
tachados por seguridad). La tarea era ajustar las pantallas ya diseñadas a los campos que pide cada
certificado. Este entorno **no puede ver imágenes**, así que se transcribieron con **RapidOCR**
(`rapidocr_onnxruntime` instalado en `.venv`; tesseract no está en el sistema). El OCR del certificado
impreso sale muy sucio ("Cerificado de Nacimiento EV25", "causaeas"), pero el de las **pantallas del
sistema** es bueno, y son las que mandan: los rótulos de sección se leen sin ambigüedad.

### 23.1 Lo que dice cada captura

| Captura | Documento | Contenido reconocido |
| --- | --- | --- |
| `certificado_nacimiento.jpg` | Certificado de Nacimiento EV-25 (impreso) | 1. Lugar de nacimiento, 2. Fecha de nacimiento, 3. Tipo de parto (único/gemelar), sección de la madre al nacer, dirección habitual de la madre, "distribución gratuita original madre o padre" |
| `certificado_defuncion.jpg` | Certificado de Defunción EV-14 (impreso, 82 campos) | Registro civil; identificación del fallecido (1-9); 30/39 edad; 31.a-c y 40.a-e gestas / última gesta / contribuyó a la muerte / puerperio / embarazada; 32/41 estado conyugal; 35/45 y 36/46 ocupación y residencia; 42 lee y escribe; 48.a-c cirugía (sí, fecha, descripción); 49 manera de morir; 50 fecha y hora del hecho violento; 53 descripción del hecho; 57 diagnóstico confirmado por; 60 correo; 61/65 médico y cargo; 68 destino del cadáver; 70-80 registro civil, acta, folio, gaceta, resolución; 81-82 firma y sello |
| `pantalla1_mm.jpg`, `pantalla2_mm.jpg` | **Certificado de Defunción — Modelo Nuevo** (el que se llena en pantalla) | Cabecera: consecutivo, año, partida, nº de certificado, NOMSIS, fecha de elaboración. Secciones **I** Identificación del fallecido (apellido, nombre, sexo, cédula, fecha y hora de muerte, edad, lugar de nacimiento, etnia, asistencia médica, sitio y lugar de ocurrencia, dirección, código comunidad, ubicación geográfica; nacionalidad V/E/P; datos de la partida de nacimiento: tomo, folio, libro, acta), **II** menores de un año / muerte fetal y datos de la madre, **III-IV** 1 año o más / muerte en mujeres en edad fértil, **V** muerte violenta, **VI** certificación médica (causa descrita por el médico, causa aplicando las reglas, causa primera parte, segunda parte — "separados por punto y coma" —, causa básica, antecedentes CIE-10, otros estados patológicos, "registrar cada causa en filas diferentes", diagnóstico confirmado por autopsia/examen del cadáver/examen de laboratorio/historia clínica/interrogatorio, médico firmante), **VII** responsable de la certificación |
| `pantalla3_mm.jpg` | **Certificado de Nacimiento — Modelo Nuevo** | Sección I datos del nacimiento (nombre, sexo **Masculino/Femenino/Hermafrodita**, fecha y hora, semana de gestación, peso, talla, nro de historia clínica), II datos de la madre, III datos del padre, IV registro civil, constancia de nacimiento, responsable de la certificación (nombre, cargo, director del establecimiento) |
| `pantalla4_mm.jpg` … `pantalla6_mm.jpg` | **Registro Semanal de la Mortalidad Materna y Mortalidad Infantil (Anexo del Telegrama)** | Código del establecimiento que reporta, año-periodo, semana, fecha, número, frecuencia semanal; nº de partos, nacidos vivos, nacidos muertos, abortos; **detalle de mortalidad materna** (tipo de identificación, cédula, edad, apellidos, nombres, fecha, residencia en Venezuela/fuera del país, ocurrencia); **mortalidad infantil y 1-4 años** (apellidos, nombres, fecha, sexo, edad, unidad, peso, control prenatal nº de consultas, edad gestacional, código de residencia, residencia, ocurrencia); informe/observaciones |

> Ojo con algo que cambia la lectura del tablero: el formulario nuevo **no** tiene un checkbox
> "defunción materna" suelto como el legacy. Lo que tiene es el bloque de la madre (secciones II/III-IV:
> nº de gestas, fecha de la última gesta, "contribuyó a la muerte", "en puerperio de", "estaba
> embarazada"). El campo `embarazo_o_puerperio` se conserva por compatibilidad y por el indicador de
> §21, pero **la forma de diligenciarlo en el EV-14 es esa**, no una marca suelta.

### 23.2 HECHO: el certificado de defunción ahora sigue el EV-14

Antes el formulario solo pedía 5 campos obligatorios y tres casillas; el EV-14 tiene 82. Se amplió
`registros.Defuncion` (migración `0005_defuncion_ev14`) con **50 campos nuevos**, todos opcionales, y el
frontend se reorganizó por secciones oficiales:

| Sección | Campos agregados |
| --- | --- |
| **I — Identificación** | `nacionalidad`, `segundo_apellido`, `segundo_nombre`, `edad_ignorada`, `lugar_nacimiento`, `nacimiento_exterior`, `estado_civil`, `profesion`, `ocupacion_lugar_trabajo`, `sabe_leer_escribir`, `residencia_habitual`, `asistencia_medica` |
| **II — Menor de un año / muerte fetal / madre** | `es_muerte_fetal`, `peso_nacer_gramos`, `edad_gestacional_semanas`, `tipo_embarazo`, `tipo_parto`, `asistencia_parto`, `madre_apellidos`, `madre_nombres`, `madre_cedula`, `madre_numero_gestas`, `madre_fecha_ultima_gesta`, `madre_embarazada`, `madre_puerperio` |
| **V — Muerte violenta** | `manera_de_morir`, `fecha_hecho_violento`, `hora_hecho_violento`, `descripcion_hecho_violento` |
| **VI — Certificación médica** | `causa_antecedentes`, `otros_estados_patologicos`, `diagnostico_examen_cadaver`, `diagnostico_examen_laboratorio`, `diagnostico_historia_clinica`, `diagnostico_interrogatorio_familiar`, `cirugia`, `fecha_ultima_cirugia`, `descripcion_cirugia`, `intervalo_enf_muerte`, `correo_contacto`, `matricula_mpps` |
| **VII — Registro civil** | `registro_civil_nombre`, `folio_defuncion`, `numero_acta_defuncion`, `fecha_registro`, `declarante_nombres`, `declarante_cedula`, `registrador_civil_nombres`, `registrador_civil_cedula`, `gaceta`, `resolucion` |

Decisiones que conviene no perder:

- **Nada se volvió obligatorio.** Los 50 campos son `null`/`blank`, así que los certificados ya cargados y
  los que produce el ETL siguen siendo válidos; el certificado mínimo sigue creándose (prueba
  `test_los_certificados_existentes_no_cambian`).
- **El territorio y el centro no se duplican en la sección I**: siguen viniendo del `SelectTerritorial` y
  del `CentroSelector` del bloque 1, que ya respetan el alcance del usuario.
- `embarazo_o_puerperio` **no se toca**. Es el campo que lee el tablero (§21) y el que usa
  `conciliar_mm`; el bloque de la madre es información de respaldo, no un reemplazo. La prueba
  `test_seccion_ii_muerte_fetal_y_datos_de_la_madre` fija que las dos cosas conviven.
- Las causas se manejan como **una línea por causa**, como dice el formulario nuevo ("registrar cada causa
  en filas diferentes"): `causa_directa` (línea a), `causa_antecedentes` (b, c, d) y
  `otros_estados_patologicos`, con la causa básica ya en el CIE de `SeccionCIE`.

Pruebas: `registros/tests.py::DefuncionEV14Tests` (7) — una por sección, una de que el mínimo no se rompió
y una de que una elección inválida se rechaza. **Suite completa 163 OK** (156 → 163), frontend 13 OK,
`npm run build` OK.

### 23.3 HECHO (02/10/2026): el certificado de nacimiento ahora sigue el EV-25

`CargaNacimientos.jsx` cubría tipo de parto, pesos, gemelar y padres, pero le faltaban los campos que
el certificado pide. Se amplió `registros.Nacimiento` (migración `0006_nacimiento_ev25`) con **24 campos
nuevos**, todos opcionales, y el frontend se reorganizó por secciones del EV-25:

| Sección | Campos agregados |
| --- | --- |
| **Cabecera** | `fecha_emision`, `numero_planilla`, `tipo_numero_certificado` (Completo / Histórico) |
| **I — Datos del nacimiento** | `nino_nombres`, `nino_apellidos`, `numero_historia_clinica` |
| **II — Madre** | `madre_nacionalidad`, `madre_pasaporte`, `madre_residencia`, `madre_residencia_pais`, `madre_residencia_direccion`, `madre_residencia_parroquia` (FK), `madre_residencia_comunidad` (FK) |
| **III — Padre** | `padre_nacionalidad`, `padre_pasaporte`, `padre_residencia`, `padre_residencia_pais`, `padre_residencia_direccion`, `padre_residencia_parroquia` (FK), `padre_residencia_comunidad` (FK) |
| **Responsable** | `certificador_nombres`, `certificador_cedula`, `certificador_matricula_mpps`, `director_establecimiento` |

Decisiones que conviene no perder:

- **Sexo `Hermafrodita`.** El modelo usaba `I = Indeterminado`; el certificado lo llama Hermafrodita. Se
  **cambió solo la etiqueta** (`I` → "Hermafrodita") y se añadió `N` = "Sin información" (el certificado
  tiene cuatro opciones: Sin Información / Masculino / Femenino / Hermafrodita, y M/F/I no alcanzaban).
  El **código `I` no se tocó**: hay 115 nacimientos con `I` de 438.477 (M 225.544, F 212.918) y el
  histórico no se reinterpreta. `Tablero.jsx` rotula `I` y `N` con el mismo texto.
- **Nada se volvió obligatorio**, igual que en §23.2: el certificado mínimo se sigue creando
  (`test_certificado_minimo_sigue_creandose`).
- **La residencia habitual se ancla al territorio del EV-25**, no al del establecimiento. Los cuatro FKs
  se validan en `Nacimiento.clean()` y en `NacimientoSerializer.validate()` (nivel PARROQUIA / COMUNIDAD);
  el serializer devuelve `madre_residencia_territorio` / `padre_residencia_territorio` con los cuatro
  niveles para que `SelectTerritorial` precargue la cascada (`destino` + `comunidadComoLista`).
- **El ETL no se toca.** `importar_legacy_registros` leía `NAC_RNACIDO."NOMBRES"` y
  `NAC_MADRE."HRESIDENCIA"` pero no había dónde guardarlos; los sigue ignorando.
- **Backfill (`manage.py completar_nacimiento_legacy`):** recupera lo que el ETL descartó. Rellena
  `nino_nombres` desde `NAC_RNACIDO."NOMBRES"` (438.518 recuperables) y `madre_residencia_parroquia`
  desde `NAC_MADRE."HRESIDENCIA"` → `ORG_GEOGRAFICA` → parroquia del árbol (416.706 recuperables; el
  nombre legacy no siempre coincide con el INE, por eso no son todas). Es un `UPDATE` por bloque,
  **solo campos vacíos**, idempotente y dry-run por defecto (`--ejecutar` aplica, `--solo nombres|residencia`
  limita). El nombre del padre ya lo importaba el ETL, así que no se toca.

Pruebas: `registros/tests.py::NacimientoEV25Tests` (6: mínimo intacto, cabecera/RN, sexo I/N, residencia
madre por parroquia, padre por comunidad, nivel inválido → 400) y
`registros/tests_completar_nacimiento.py` (6). **Suite backend 193 OK** (181 → 193), frontend 13 OK,
`npm run build` OK.

#### 23.3.1 [HECHO 10/10/2026] Complemento del EV-25: lo que el formato impreso pedía y el módulo no capturaba

Verificación del **formato impreso** (`capturas/certificado_nacimiento.jpg`, leído por OCR) contra el
modelo `Nacimiento` y la pantalla `/nacimientos`. Casi todo coincidía (secciones I–IV + responsable),
salvo tres cosas que el certificado sí pide y no había dónde guardarse. Se agregaron (migración
`0010_nacimiento_ev25_parto_ocupacion_registrocivil`), **todas opcionales**:

| Dónde en el EV-25 | Campos nuevos |
| --- | --- |
| Sección I (nacimiento) | `persona_atendio_parto` (Médico/Enfermera/Partera/Comadrona/Otro) y `nombre_persona_atendio` («apellidos y nombres del que atendió el parto») |
| Sección II (madre) | `madre_ocupacion` |
| Sección III (padre) | `padre_ocupacion` |
| Sección IV (registro civil) | `fecha_registro` («fecha de inscripción»), `registro_civil_nombre`, `registrador_civil_nombres`, `registrador_civil_cedula` |

- Se espejó el registro civil del EV-14 de defunción (`Defuncion.fecha_registro` / `registro_civil_nombre`
  / `registrador_civil_*`), que ya los tenía.
- Serializer, `presentacion.py::detalle_certificado` (el panel de consulta por número ahora los muestra
  en sus bloques «Recién nacido», «Madre», «Padre», «Registro civil») y `CargaNacimientos.jsx` quedaron
  actualizados. Nada nuevo es obligatorio y **el ETL no se toca**.
- Pruebas: `registros.tests.NacimientoEV25Tests` pasa de 6 a 9 (parto+ocupaciones, registro civil
  complemento y que el detalle de consulta incluya los campos). **Suite backend 248 OK** (245 → 248),
  `makemigrations --check` sin cambios, `npm run build` OK. Aplicada a PostgreSQL local.

### 23.3.2 HECHO (08/12/2026): flujo del EV-25 (estado, borrador, búsqueda y parto múltiple)

Auditoría contra las secciones del EV-25: el modelo ya cubría I–IV y el responsable. Faltaba el flujo
y dos campos opcionales del impreso. Se agregó:

| Cambio | Detalle |
| --- | --- |
| Modelo (`0018`) | `estado_registro` (BORRADOR/COMPLETO/EN_CODIFICACION/CODIFICADO), `certificador_cargo` y `padre_no_declarado` |
| Completitud | `completitud_ev25`: identificación, nacimiento, madre, ocurrencia, certificación (el CIE **no** cuenta) |
| Backfill (`0019`) | Histórico → `COMPLETO`; `CODIFICADO` si tenía `codificado_en`; `EN_CODIFICACION` si estaba pendiente |
| Validación | `validar_nacimiento_ev25`: rangos, fechas y parto múltiple; cierre exige identificación mínima; solo campos enviados |
| Búsqueda | cédulas y nombres de madre/padre/niño, apellidos del RN e historia clínica; filtro por estado |
| UI | dos botones, badge, completitud, buscador, filtro, columna Estado, padre no declarado, cargo del certificador y Apgar solo si nació vivo |

Decisiones: el nacimiento vivo **no** codifica causa de muerte (el CIE es la condición del RN y sigue
la regla general); el legado queda `COMPLETO`; el cierre no exige nada nuevo frente al certificado
mínimo salvo la coherencia; el parto múltiple se valida pero no se crea una entidad «parto».
Pruebas: `registros/tests_nacimiento_ev25_estado.py` (15) y `utils/nacimiento.test.js` (10).
Backend **489 OK**, frontend **54 OK**, `npm run build` OK, `makemigrations --check` sin cambios.

### 23.4 HECHO (02/10/2026): el Registro Semanal de Mortalidad Materna e Infantil, como reporte generado

El anexo del telegrama **no** es el consolidado semanal de ENO (`vigilancia.ConsolidadoSemanal`,
EPI-12/EPI-14) ni el EPI-15 de morbilidad (`Epi15.jsx`). Es otro formulario, con otro grano: **un registro
por establecimiento y por semana**, con conteos agregados y detalle caso por caso.

**No se construyó como formulario de captura sino como reporte generado** desde
`registros.Nacimiento`/`registros.Defuncion` y el registro de investigación de MM, que es lo que el usuario
necesita y además concilia. Se verificó antes qué casillas salen de la BD local y cuáles no:

| Casilla del anexo | Origen en SISV | ¿Se genera? |
| --- | --- | --- |
| Nacidos vivos | `Nacimiento.nacido_vivo=True` del centro y la semana | Sí |
| Nacidos muertos | `Nacimiento.nacido_vivo=False` | Sí |
| No. de partos | — | **No**: el certificado es por recién nacido, no por parto (un gemelar son dos filas); no se inventa |
| Abortos | — | **No**: SISV no captura abortos; no se inventa |
| Mortalidad materna | `sismai."RENGLON_CASOSMM"` → `CASOS_MMI` (respaldo: `Defuncion.embarazo_o_puerperio`) | Sí |
| Mortalidad infantil y 1-4 años | `Defuncion` con `fecha_nacimiento` (0-27 d = neonatal, <1 año = infantil, 1-4 años) | Sí |

Del detalle del anexo se genera el materno completo (identificación, cédula, edad, fecha, residencia y
ocurrencia). Del infantil se generan nombres, sexo, edad, fecha, residencia y ocurrencia; **peso, control
prenatal y edad gestacional no se generan** porque no están en `Defuncion` (quedan para cuando se capturen).

Implementación:

- `vigilancia/services.py::rango_semana(anio, semana)` → `(domingo, sábado)` de la semana epidemiológica.
- `registros/services.py::muerte_materna_detalle(desde, hasta, organizaciones)` → un caso de MM por
  persona (`DISTINCT ON c."ID"`, la misma dedupe que el conteo), con residencia por `ORG_GEOGRAFICA`.
- Endpoint `GET /api/registros/reportes/semanal-mmi/?anio=&semana=[&formato=csv]`: por centro dentro del
  alcance (`_organizaciones_del_alcance`), nacidos vivos/muertos, MM (`mm_fuente` =
  `REGISTRO_INVESTIGACION`/`CERTIFICADO`, más `mm_certificadas` para conciliar), MN, infantil <1 año,
  1-4 años y los dos detalles. Con `formato=csv` descarga un CSV con BOM de tres secciones
  (RESUMEN / MATERNA / INFANTIL). Con alcance de centro, su centro aparece en ceros aunque no tenga
  actividad.
- Frontend: sección **«Registro semanal de mortalidad materna e infantil»** en `/reportes`
  (`Reportes.jsx`) con año/semana, tabla por centro, detalles plegables y exportación CSV.
- Pruebas: `registros/tests.py::ReporteSemanalMMITests` (7) — resumen por centro, caída al certificado
  sin legacy, MM del registro de investigación, alcance de centro, centro sin datos, CSV y validación.

**Nota de alcance:** siguen existiendo fuentes distintas de MM/MN (§20, §21 y el consolidado ENO). Este
anexo no agrega un número nuevo que compita: es una vista semanal por establecimiento de las mismas
fuentes del tablero, y la marca `*` en el frontend avisa cuándo el MM de ese centro salió del certificado
porque el registro de investigación no estaba disponible.

### 23.5 HECHO (10/10/2026): segunda ampliación del EV-14 (campos que aún faltaban)

Revisando el certificado impreso (`capturas/certificado_defuncion.jpg`) y las pantallas «Modelo Nuevo»
(`capturas/pantalla1_mm.jpg`…`pantalla6_mm.jpg`) contra `CargaDefunciones.jsx` quedaron campos del EV-14 sin
capturar. Se amplió `registros.Defuncion` con **38 campos más** (migración
`0008_defuncion_area_ocurrencia_defuncion_cargo_medico_and_more`), todos opcionales:

| Sección | Campos agregados |
| --- | --- |
| **I — Identificación** | `etnia`, `edad` + `edad_unidad`, `nacimiento_entidad`, `nacimiento_pais`, `sitio_ocurrencia`, `area_ocurrencia`, `codigo_comunidad`, `ubicacion_geografica`, `partida_tomo`/`partida_folio`/`partida_libro`/`partida_acta` |
| **III-IV — Mujeres en edad fértil** | `fertil_numero_gestas`, `fertil_fecha_ultima_gesta`, `fertil_estaba_embarazada`, `fertil_puerperio`, `fertil_contribuyo_muerte`, `fertil_nacidos_vivos`, `fertil_nacidos_fallecidos`, `fertil_muertes_fetales`, `fertil_abortos` |
| **VI — Certificación médica** | `causa_descrita_medico`, `causa_aplicando_reglas`, `causa_primera_parte`, `causa_segunda_parte`, `diagnostico_otro`, `direccion_medico`, `telefono_medico`, `cargo_medico`, `tipo_certificacion`, `destino_cadaver`, `numero_permiso` |
| **VII — Registro civil** | `registro_civil_entidad`, `padre_fallecido_nombres`, `padre_fallecido_cedula`, `declarante_nacionalidad`, `registrador_civil_nacionalidad` |

Decisiones:

- **Solo sexo femenino.** Los campos obstétricos (`fertil_*`) y los datos de la madre (`madre_*`) se
  deshabilitan en el formulario cuando el sexo no es `F` (fieldset anidado `.subbloque` con
  `display: contents` para no romper el grid; `embarazo_o_puerperio` también se bloquea). Se conservan los
  valores ya cargados, solo quedan inhabilitados para edición.
- **Nada nuevo es obligatorio** y el ETL no se toca; el certificado mínimo sigue creándose.
- **Bug preexistente corregido:** el formulario envía `""` en los numéricos vacíos y DRF rechaza `""` en
  `IntegerField`/`DateField` (afectaba a `peso_nacer_gramos`, `edad_gestacional_semanas`, etc. al crear).
  Se agregó `serializers._VaciosANullMixin` (aplicado a Nacimiento/Defunción/Ficha) que convierte `""` a
  `None` **solo** en campos que declaran `allow_null`, sin enmascarar los obligatorios.
- Frontend `CargaDefunciones.jsx`: nuevos campos, `OPCIONES.EDAD_UNIDAD/AREA_OCURRENCIA/TIPO_CERTIFICACION/
  DESTINO_CADAVER`, helper `TextArea` en `components/ui.jsx` y regla CSS `.formulario fieldset.subbloque`.

Pruebas: `registros/tests.py::DefuncionEV14AmpliadoTests` (7) — identificación ampliada, bloque femenino,
causa/certificación/destino, registro civil, numéricos vacíos → `None`, elección inválida rechazada y
certificado mínimo con los nuevos campos opcionales. **Suite completa 234 OK** (227 → 234), frontend 13 OK,
`npm run build` OK.

---

## 24. [HECHO 02/10/2026] Despacho de certificados y registradores civiles: el legacy no los tiene, hay que construirlos

### 24.1 Pedido del usuario (1)

Módulo para controlar el **despacho de certificados de nacimiento y defunción**:

- Registrar **fecha de entrega**, **centro médico**, **serie desde–hasta** de los certificados entregados y
  la **cantidad** por centro.
- Registrar el **responsable que recibe**.
- **Reporte 1**: certificados de nacimiento y de defunción **por separado**, con nº de certificado,
  nombre, apellido y fecha, **por centro médico**.
- **Reporte 2**: los **entregados que aún no han sido retornados ni justificados**, con estatus:
  - **Sin asignar** (entregado, todavía sin usar),
  - **Dañado** (con acta de justificación: número y fecha),
  - **En tránsito** (nombre, apellido y fecha en que salió del centro).
- **Cruzar** contra la BD (Nacimientos/Defunciones ya cargados) para saber qué certificados están en uso.
- Revisar el **legacy** para reconstruir serie/cantidad por centro y mes/año si fuera posible.
- Mantener todo actualizado para que los reportes no mientan.

### 24.2 Pedido del usuario (2): registradores civiles [HECHO 02/10/2026]

> **Pedido original (01/10/2026):** llevar control de los **registradores civiles**. Por cada registro
> civil / centro hay que saber **quién está a cargo y desde qué fecha**, y al cambiar **dar de baja al
> anterior con fecha** e **ingresar el nuevo responsable con su fecha de toma de posesión**. El objetivo
> es responder «¿quién firmaba en esta fecha?» de forma **retroactiva**. Debe modelarse como **historial
> con vigencias** (desde/hasta), no como un campo suelto en la organización; un `Foreign` al usuario no
> alcanza porque el registrador civil **no tiene por qué ser usuario del sistema**.

**Implementado** como app propia `backend/registradores/` (no se metió en `despacho` porque el dominio
—quién firma— es distinto al de los talonarios —qué serie se entregó—, aunque se comparte el permiso):

| Modelo | Rol |
| --- | --- |
| `RegistroCivil` | La oficina (`nombre` único), `organizacion` opcional (centro), `estado`/`municipio`/`parroquia`, `activo`. |
| `RegistradorCivil` | La persona: `nacionalidad` (V/E/P/I/O), `cedula`, `nombres`, `apellidos`, contacto, `activo`. Único por `(nacionalidad, cedula)`. **No** es `auth.User`. |
| `DesignacionRegistrador` | La vigencia: FK a registro civil y registrador, `cargo` (TITULAR/SUPLENTE/ENCARGADO), `desde`, `hasta` (**nulo = vigente**), `fecha_toma_posesion`, `acta_nombramiento`. |

- **«¿Quién firmaba?» retroactivo:** `registradores/services.py::vigentes_en(registro_civil, fecha)` =
  `desde <= fecha` y (`hasta` nulo o `>= fecha`). Endpoint `GET /api/registradores/quien-firmaba/?registro_civil=&fecha=`.
- **Se permite el solape** (titular y suplente a la vez) a propósito, por eso no hay restricción de
  no-solape; la consulta devuelve **todos** los vigentes ordenados por cargo.
- **Endpoints** `/api/registradores/`: `registros-civiles/` y `/<id>/`, `registradores/` y `/<id>/`,
  `designaciones/` y `/<id>/` (filtros `registro_civil`, `registrador`, `cargo`, `vigente=1`),
  `quien-firmaba/`. Escribe quien `puede_despachar` (Jefe de Unidad / Director / superusuario); leer,
  cualquier autenticado. El alcance replica el del despacho (CENTRO ve su centro, REGIONAL su estado).
- **Borrado protegido:** no se elimina un registro civil ni un registrador con designaciones
  (`on_delete=PROTECT` → 400 con mensaje claro); se desactiva o se cierra la vigencia.
- **Frontend** `/registradores` (`Registradores.jsx`): tres formularios + tablas (registros civiles,
  registradores, historial de designaciones) y un bloque «¿Quién firmaba en una fecha?».
- **Pruebas** `registradores/tests.py` (22).

**Catálogo sembrado desde el legacy (02/10/2026):** `sismai.CERTIFICADO` guarda
`NOMREGISTRADOR`/`CIREGISTRADOR`/`NACREGISTRADOR` por certificado de defunción (**167.447 de 173.533**,
9.603 nombres distintos con muchas variantes de la misma cédula). Comando
`manage.py sembrar_registradores_legacy [--ejecutar] [--limite N]` (dry-run por defecto, idempotente):
agrupa por `(nacionalidad, cédula)`, elige el nombre más frecuente como canónico (a igualdad, el más
largo) y divide `nombres`/`apellidos` asumiendo que el legacy escribe **apellidos primero**.
- **Ejecutado: 3.857 registradores** (3.845 V + 12 E) a partir de 167.447 filas y 12.713 variantes.
  Se descartaron **11.184 certificados con nombre pero sin cédula** (no se pueden deduplicar); 0 con
  nombre inválido.
- **No crea `RegistroCivil` ni `DesignacionRegistrador`**: el legacy no modela la oficina ni la vigencia.
  Esas se cargan a mano.
- La división de nombres es **heurística** (el orden del legacy varía: `"ESPINOZA NELIDA"` domina a
  `"NELIDA ESPINOZA"`); el catálogo se corrige desde `/registradores`. `apellidos` quedó opcional
  (migración `0002`) para los pocos nombres de un solo token.


### 24.3 Hallazgo: el legacy no guarda el despacho (verificado en la BD local)

El usuario sospechaba que la entrega se podía reconstruir del legacy. **No se puede**, y quedó verificado
consultando el PostgreSQL local (`sis_salud_db`, la copia del Oracle 10g):

| Tabla legacy | Qué habría guardado | Estado real |
| --- | --- | --- |
| `sismai.NUMERO_BD` | rango de números por establecimiento (`NATA_IDS`, `MORT_IDS`, `IDESTABLE`) | **0 filas** |
| `sismai.HISTORICO_IDS` | consecutivo y nº de planilla (`CONSECUTIVO`, `NROPLANILLA_NUMEROMSDS`, `ANNO`, `BD`) | **0 filas** |
| `sismai.CERTIFICADO` | el certificado cargado, con `HESTABLECIMIENTO`, `ANNOCERTIFICADO`, `NUMEROMSDS` | 173.533 filas (datos, no entrega) |

Lo que sí tiene `sismai.CERTIFICADO`:

- `HESTABLECIMIENTO` = el centro, pero **no es fiable como centro real**: 173.500 de 173.533 certificados
  están bajo `67754` (el nivel central/regional). El centro verdadero se recupera por
  `DOCUMENTO.HORIGEN` (es el mismo problema del establecimiento perdido, §17 y §19).
- `ANNOCERTIFICADO` = año; `FECHA_M`/`FECHAELABORACION` = fechas. Sirven para agrupar **por mes/año**.
- `NUMEROMSDS` = número **casi único** (173.471 distintos de 173.533) pero es un **contador global**: en el
  centro 67754 va de 0 a **9.913.094.228**. **No se reinicia por centro ni por año**, así que **no define
  una serie por establecimiento**.
- `CERTIFICADO` y `NUMEROPARTIDA` = número de libro, pero **inservibles**: `CERTIFICADO` viene vacío en
  18.785 filas y en `0` en 1.124, con duplicados por todas partes.
- `CONSECUTIVO` (`000013-1031089`) = prefijo del **modelo de formulario** (161.728 comparten `000013`) +
  consecutivo; el prefijo **no es el centro**.

**Conclusión:** la entrega de talonarios (qué serie salió de la oficina, a qué centro, en qué fecha y a
quién) **nunca vivió en el SISMAI**; se llevó en papel. El sistema nuevo tiene que **capturarla desde
cero**. Lo único reconstruible del legacy es el **consumo** (certificados efectivamente llenados) por
centro y mes/año, que es justamente uno de los reportes pedidos y que en el sistema nuevo sale directo de
`registros.Nacimiento`/`registros.Defuncion`.

### 24.4 Lógica de cruce propuesta

- **Talonario entregado** (lo que se registra a mano): serie desde–hasta + cantidad + centro + fecha +
  responsable.
- **Consumo** (automático): contar los `Nacimiento`/`Defuncion` cuyo nº de certificado esté dentro de una
  serie entregada a ese centro. El actual `registro_numero` es texto libre (`DEF-YYYY-XXXXXX`); para el
  cruce hace falta que la serie y el `registro_numero` hablen el mismo idioma (número puro, o serie con
  prefijo). **Es la decisión de diseño más importante y hay que tomarla con el usuario.**
- **No retornado / sin justificar** = entregado − consumido − dañado − devuelto.

### 24.5 Implementación (01/10/2026): app `despacho`

Se construyó la app `backend/despacho/` (`Talonario`, `NovedadCertificado`; migración `0001_initial`).

- **Rol nuevo `JEFE_UNIDAD` («Jefe de Unidad»)** en `seguridad.Perfil` (migración `seguridad.0004_alter_perfil_rol`)
  y permiso `puede_despachar` en `seguridad/services.py::permisos_de` = superusuario o rol `JEFE_UNIDAD`/`DIRECTOR`.
  Crear/editar/eliminar talonarios y novedades exige `puede_despachar`; leer y reportes, cualquier autenticado.
- **`Talonario`**: tipo (NACIMIENTO/DEFUNCION), centro (FK `Organizacion`), `fecha_entrega`, `serie_desde`/`serie_hasta`,
  `cantidad` calculada en `save()`, `responsable_recibe`/`responsable_entrega`, `observaciones`, `creado_por`/`creado_en`.
  Restricciones: serie única por `(centro, tipo, desde, hasta)` y `serie_hasta >= serie_desde`.
- **`NovedadCertificado`** (excepción, no una fila por certificado): `DANADO` / `EN_TRANSITO` / `DEVUELTO`, con
  justificación (nº y fecha de acta) y datos del tránsito (nombres, apellidos, fecha de salida). Único por
  `(talonario, numero)`.
- **Cruce (`despacho/services.py`)**: se extrae el **sufijo numérico** del `registro_numero` (decisión del usuario:
  «el Nº incluye el consecutivo de la serie») y se compara contra la serie del talonario, dentro del subárbol del
  centro (`organizaciones_descendientes`). Un `registro_numero` sin dígitos finales se **ignora** (no cuenta ni como
  usado ni como faltante). Faltante = rango − usados − dañados − devueltos − en tránsito.
- **Endpoints** (`/api/despacho/`): `talonarios/` (GET/POST), `talonarios/<id>/` (GET/PATCH/DELETE),
  `talonarios/<id>/certificados/` (detalle certificado por certificado + resumen), `novedades/` (GET/POST),
  `novedades/<id>/` (PATCH/DELETE), `reportes/certificados/` (reporte 1, por centro y tipo; CSV) y
  `reportes/pendientes/` (reporte 2, no retornados/justificados; CSV). Todos respetan `alcance_registros`.
- **Nota (resuelta el 02/10/2026 con el EV-25, §23.3):** en nacimientos el reporte 1 usa el **nombre del
  recién nacido** (`nino_nombres`/`nino_apellidos`) y lo rotula `persona: "Recién nacido"`; si el registro
  no lo trae (los importados antes del EV-25 y aún sin backfill) cae al de la madre y lo rotula
  `persona: "Madre"`. El CSV del reporte 1 ahora lleva una columna **Persona** para que no se confundan.
- **Frontend** `/despacho` (`Despacho.jsx`): formulario de talonario (con `CentroSelector`), tabla con resumen
  (usados / sin asignar / dañados / en tránsito / devueltos), panel de detalle certificado por certificado con
  alta/baja de novedades, y los dos reportes con exportación CSV.
- **Pruebas**: `despacho/tests.py` (18) — permisos, cantidad calculada, serie inválida/duplicada, cruce
  (usado/faltante/otro centro/descendiente/sin dígitos), novedades (fuera de serie/duplicada), alcance
  (centro/regional) y reportes (JSON y CSV con BOM). Suite backend: **181 OK** (eran 163); frontend 13 OK;
  `npm run build` OK.

**Pendiente de este módulo:** el §24.1 pedía «revisar el legacy para reconstruir serie/cantidad por
centro y mes/año»; ya se verificó que **no es posible** (§24.3, tablas vacías), así que ese punto queda
cerrado como no viable. Los registradores civiles (§24.2) ya están **con su catálogo sembrado desde el
legacy** (3.857 personas), igual que el registro semanal MM/MN (§23.4) y el certificado de nacimiento
EV-25 (§23.3). Queda como paso manual cargar registros civiles y designaciones (el legacy no los tiene).

## 25. [HECHO 02/10/2026] Refresco offline del espejo legacy en PostgreSQL desde los `.dmp`

> El Oracle de la oficina (`192.168.5.200`) **no responde desde la red de casa** (§22 notas), así que el
> espejo `sismai`/`inbdlar1`/`historico` de `sis_salud_db` se actualizó **desde los respaldos** del
> 02/10/2026, sin tocar producción. El pipeline original (`/tmp/opencode/legacy`) se había perdido; se
> **reconstruyó** y quedó versionado en `migracion/`.

**Ruta offline (la que se usó):** `.dmp` (`exp` clásico) → Oracle local en Docker → CSV → PostgreSQL.

| Paso | Herramienta |
| --- | --- |
| Oracle local | contenedor `sis_oracle_legacy` (`gvenzl/oracle-xe:11.2.0.2`, host 1529→1521) |
| Cargar `.dmp` | `imp` clásico con `parfile` (`INDEXES=N CONSTRAINTS=N GRANTS=N IGNORE=Y`) |
| Exportar a CSV | `SYSTEM.SISV_EXPORTAR_CSV` (PL/SQL, `;`, comillas dobles, NULL vacío) |
| Cargar en PG | `COPY ... (FORMAT csv, DELIMITER ';', HEADER true, QUOTE '\"', NULL '')` |

**Scripts versionados (reconstruidos):**
- `migracion/actualizar_espejo_pg.sh` — orquesta los 8 pasos (contenedor → `imp` → export → `COPY` →
  verificación de conteos Oracle vs PG). Invocar con `newgrp docker -c "bash migracion/actualizar_espejo_pg.sh"`.
- `migracion/espejo_generar.py` — lee la lista de tablas del espejo PG y genera los `imp_*.par`, el
  driver de exportación y los `counts_*.sql`.
- `migracion/sisv_exportar_csv.sql` — procedimiento PL/SQL genérico de exportación.
- `migracion/cargar_espejo_pg.py` — `TRUNCATE` + `COPY` por tabla (idempotente, dry-run por defecto).
- `migracion/espejo_crear_usuarios.sql` — tablespaces `DATOS`/`DATOS2`/`INDICE` y usuarios del espejo.
- (La vía directa contra el Oracle vivo sigue siendo `migracion/espejo_csv.sh`, §22.7; solo sirve con
  la oficina accesible.)

**Resultado (verificado tabla por tabla):** 348 tablas = **sismai 256 + inbdlar1 83 + historico 9**,
conteo Oracle vs PostgreSQL **0 diferencias** (348/348). Fechas frescas:
`sismai."CERTIFICADO"` 173.976 (máx `FECHA_M` **2026-09-20**), `sismai."NAC_RNACIDO"` 439.332
(máx **2026-09-11**), `sismai."CERTNACIMIENTO"` 439.596 (máx **2026-10-02 12:25**),
`sismai."RENGLONTELE"` 2.674.452.

**El esquema `legacy` (82 tablas `T_*`) NO se refrescó:** no viene en `respaldos_sismai` (se originó en
`routlar1.dmp`, que no está en este respaldo). Queda intacto.

**Trampas aprendidas:**
- `/tmp` es **tmpfs de 3,8 GB**: los ~760 MB de CSV más copias la llenan. El staging por defecto es
  `/var/tmp/espejo` (disco raíz).
- `python-oracledb` en modo thin **no conecta a 11.2** (`DPY-3010`); la exportación se hace con PL/SQL.
- El procedimiento con buffer **`CLOB` era ~50× más lento** (concatena por celda); con `VARCHAR2(32767)`
  las 348 tablas salen en ~3,5 min. Solo hay 2 columnas `LONG` (`ACTIVIDAD.DESCRIPCION`,
  `ESTABLECIMIENTO.DESCRIPCION`), que caben en el buffer.
- La sesión fuerza `NLS_NUMERIC_CHARACTERS='.,'`; el `LONG` puede traer saltos de línea (van entre
  comillas y `COPY` los maneja).

**Siguiente paso (HECHO 02/10/2026):** correr los ETL de la app (`importar_legacy_registros`,
`importar_legacy_vigilancia`) para llevar las semanas nuevas del espejo a `registros`/`vigilancia`.
Ejecutado y verificado: ver §26.

## 26. [HECHO 02/10/2026] ETL de la app sobre el espejo refrescado, calidad de datos y reporte MM/MN

> Cerrado el paso que §25 dejaba abierto. El espejo ya estaba al día; aquí se llevan las semanas nuevas
> a `registros`/`vigilancia` y se deja constancia del control de calidad y del reporte semanal.

**Lo que se corrió (contra `sis_salud_db`, que contiene espejo y tablas de la app):**

- `manage.py importar_legacy_registros` (incremental por `legacy_id`, **sin** `--borrar`):
  nacimientos **438.577 → 439.282** (+705, máx `2026-09-11`), defunciones **173.533 → 173.976**
  (+443, máx `2026-09-20`). No duplica porque salta los `legacy_id` ya presentes.
- `manage.py importar_legacy_vigilancia --borrar`: recarga limpia de los lotes legacy.
  Fichas **LEGACY-MMI 10.756** + **LEGACY-VIOLENTA 12.409 = 23.165** (+2 MMI); `ConsolidadoSemanal`
  **73.515**, `FilaConsolidado` **508.121**, `FilaEpi15` **556.327**.
  `--borrar` solo elimina consolidados `legacy_tabla=RENGLONTELE/EPI-15` y fichas de lote MMI/VIOLENTA:
  no toca consolidados hechos por usuarios.
- `manage.py asignar_organizacion_legacy --ejecutar`: **+686** nacimientos, **+443** defunciones,
  **+14.462** fichas. Quedan sin organización 19 nacimientos (domicilio), 70 defunciones y las fichas
  violentas sin establecimiento (fuera del árbol Lara), igual que antes. La recarga de vigilancia
  resetea `organizacion` de **todas** las fichas, por eso hay que reasignar después.

**Por qué `--borrar` en vigilancia:** los cargadores de fichas MMI/violenta no deduplican y
`codigo_notificacion`/`registro_numero` son `UNIQUE`; sin borrar, la recarga falla por colisión. (Los
consolidados EPI-12/EPI-15 sí son incrementales, pero `--borrar` actúa sobre los cuatro a la vez.)

**Calidad de datos (verificada por SQL):**
- Sin caracteres de control, U+FFFD ni mojibake en `sismai.CERTIFICADO/NAC_RNACIDO/CERTNACIMIENTO/
  CASOS_MMI/ESTABLECIMIENTO` ni en `registros_nacimiento/defuncion/fichavigilancia`.
- Sin duplicados: todos los `ID` del espejo y `registro_numero`/`codigo_notificacion`/`legacy_id` de
  la app son únicos (`CERTIFICADO.CERTIFICADO` con 5.907 valores en 155.183 filas es un código, no el nº).

**Reporte Año/Semana** (semana epidemiológica domingo-sábado) en
`auditoria/REPORTE_ESPEJO_2026.md` (directorio ignorado por git):
- 2026: **MM_reg 18**, MM_cert 16, **MN_reg 233** (año epi) / 236 (calendario), MN_cert 232,
  nacimientos **9.988** por `FECHANACIMIENTO` frente a 12.914 por `FECHACERTIFICADO`, cert. defunción
  6.689, cert. nacimiento 12.914.
- Contraste con la oficina: **MM 18 coincide**; **MN ~258 no se reproduce** (brecha ~22-25 por el corte
  de captura del ~02/08, visible en la caída de `NAC_RNACIDO` y `MN_reg` desde la semana 31). El
  certificado de nacimiento sigue contando (certificados tardíos) mientras `NAC_RNACIDO` se atrasa.

**Test corregido:** `legacy.tests.test_usuarios_y_estatus_de_yasminmorb` fijaba `ESTATUS=2`, pero el
respaldo del 02/10 trae **1** (el usuario cambió de estado en producción). Ahora valida que exista y que
`ESTATUS ∈ {1,2}`, sin fijar el dato vivo. Suite: **227 OK**.

**Backfills (HECHO 02/10/2026):** `completar_nacimiento_legacy --ejecutar` rellenó **705** nombres de
recién nacido y **653** residencias maternas (parroquia) de los nacimientos nuevos; quedaron 439.223
nacimientos con `nino_nombres` y 417.358 con parroquia de residencia. `corregir_mm_legacy --ejecutar`:
1 marcada + 1 desmarcada; **MM totales del lote 191** (16 en 2026), consistente con la definición 1+2
del certificado.

## 27. [HECHO 05/10/2026] Recuperación del hueco MM/MN de agosto–septiembre de 2026

> Cierra el paso 2 y 3 de "Recuperación del hueco MM/MN" (§22). La captura se cortó el
> 02/08/2026: el centro siguió generando los sobres semanales, así que los datos **sí estaban
> en el Oracle** y faltaban en PostgreSQL. Recuperados, atribuidos a su centro y conciliados.

### 27.1 Preflight: se siguió adelante con 4 desviaciones

`migracion/preflight_ventana.sh` (solo lectura) reportó 4 fallos, todos evaluados:

| Preflight | Veredicto |
| --- | --- |
| No hay dump del 05/10 | No bloquea: la extracción es `SELECT`+`SPOOL` y **no había `exp`/`expdp` corriendo** (leer la base a medio respaldar es el error clásico, y no lo había). El respaldo del 02/10 está verificado (§27.5). |
| El ZIP trae 4 archivos, no 5 | No aplica: se extrajo del Oracle, no del sobre. El quinto archivo (`repllar1*.log`) es el orquestador del cliente Windows (§22.7). |
| `TEMP.T_CERTNACI` no existe | No bloquea el MM/MN (afecta a la vista `NATALIDAD`, no a los certificados). Sí bloquea el item 2 (§27.6). |
| No es martes | Irrelevante: el día de la semana solo importa para predecir el próximo sobre, no para leer datos ya presentes. |

Se conservó `DESDE=01/08/2026` (inicio del hueco) en vez del recomendado 20/08, para que la
carga sea reproducible y comparable con la caída de agosto.

### 27.2 Extracción (solo lectura) — `salida_mm_mn_20261005_1528`

`migracion/extraer_mm_mn_roto.sh` + `.sql` (ambos corregidos: credenciales desde
`legancy_conf/credenciales.env`, `ORACLE_HOME=/opt/oracle`, servicio `//localhost:1521/bdlar1`,
`DEFINE` con comillas preservadas, `HORAMUERTE` como `VARCHAR2` —trae `HHMMSS` y no es fecha—,
fuera `ESTABLECIMIENTO.DESCRIPCION` que es `LONG` y rompía el CSV, `WHENEVER SQLERROR EXIT`
para no dejar archivos truncados, y manifiesto con descartadas).

**12 CSV, 0 filas descartadas:** `muerte` 616, `nacimiento` 500, `nac_madre` 500,
`nac_rnacido` 500, `casosmmi` 67, `renglon_casosmi` 66, `renglon_casosmm` 1,
`establecimiento` 21.148, `cie10_legacy` 16.664, `org_geografica` 58.960,
`nacimiento_tardio` 1.811, `causa_m` **0**.

- `causa_m` sale vacía y **no es un fallo del script**: el último certificado con causa enlazada
  es de **2023-03-19** (§20.1). De las 616 defunciones, solo 3 traen `HCAUSABASICA`.
- Fechas máximas en el origen: defunción **2026-09-20**, nacimiento **2026-09-16**, MMI **2026-10-03**.

### 27.3 Carga en PostgreSQL — 594 defunciones y 477 nacimientos

`manage.py cargar_mm_mn_roto --directorio salida_mm_mn_20261005_1528 --ejecutar`

| | Nuevos | Actualizados | Pendientes de codificación |
| --- | --- | --- | --- |
| Defunciones | **594** | 22 | **594** |
| Nacimientos | **477** | 23 | — |

Del lote: **1 muerte materna** y **37 neonatales**. Segunda corrida en dry-run: 616 defunciones y
500 nacimientos `sin_cambio` → **idempotente**.

**Las 594 quedan con `codificacion_pendiente=True`** (cambio deliberado del cargador): en el
certificado sin causa no hay nada que codificar, y marcarlas como «ya revisadas» las sacaría de la
bandeja sin que nadie las viera. Con eso la cola de codificación quedó en **49.755**.

Semana a semana, el hueco se cerró (defunciones / nacimientos, semana domingo–sábado):

| Semana | 27/07 | 03/08 | 10/08 | 17/08 | 24/08 | 31/08 | 07/09 | 14/09 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Antes | 9 | 8 | 2 | 3 | 0 | 0 | 0 | 0 |
| Ahora | 162 | 147 | 148 | 151 | 98 | 26 | 6 | 5 |

### 27.4 La atribución por centro se había perdido (y por qué)

Al verificar los efectos secundarios apareció que **86.258 defunciones y 438.573 nacimientos tenían
`establecimiento` pero `organizacion = NULL`**: eran invisibles para cualquier usuario con alcance
de centro, y la columna «Centro» salía vacía.

**Causa raíz:** §25/§26 refrescaron el espejo y re-ejecutaron `importar_legacy_registros`. Ese
comando **nunca asigna `organizacion`** (solo carga datos), así que cualquier recarga con `--borrar`
borra la atribución y hay que reasignar después. §26 lo documentó para las fichas de vigilancia,
no para nacimientos/defunciones.

```bash
./.venv/bin/python backend/manage.py asignar_organizacion_legacy            # 438.554 + 86.203 por asignar
./.venv/bin/python backend/manage.py asignar_organizacion_legacy --ejecutar # 438.554 nac + 86.203 def
```

**Orgs creadas=0, reutilizadas=596**: los 991 centros `LEGCSV-*` que creó el cargador cuelgan del
regional Lara, así que la atribución los reutilizó por nombre normalizado y **no duplicó** centros.

**Pendiente de negocio:** los centros del legacy (`LEGCSV-*`) son organizaciones **distintas** de
las 6 demo (`LARA-HCB` = Hospital Central de Barquisimeto). Un usuario `CENTRO` con perfil sobre
una demo ve 2 registros, no el histórico; con perfil sobre un centro real sí lo ve. Fusionar
«HOSP. CENTRAL UNIV. DR. ANTONIO MARIA PINEDA» con «Hospital Central de Barquisimeto» es una
decisión de negocio (alias), no un ETL.

### 27.5 Conciliación (paso 3)

`manage.py conciliar_neonatal --anio 2026` (dry-run, no escribe):

```
Filas: 86 · legacy 231 · SISV 236 · diferencia -5   (-2,1 %)
  CUADRA=53 · DIFERENCIA=22 · SOLO_CRUDO=5 · SOLO_SISV=6
```

El registro de investigación (legacy) y `registros.Defuncion` coinciden en el **97,9 %** tras la
recuperación: los 29 neonatales de las semanas 31–35 ya salen de los sobres.

`manage.py conciliar_mm --anio 2026`: **registro 18 / certificados 7**. El registro coincide con
lo que reporta la oficina (18) y confirma §21: el certificado marca el embarazo en el 38,9 %.

**Restore point verificado** (condición previa a cualquier escritura en Oracle):
`/home/respaldo/respaldo_20261002_1408` — 4 `.dmp` (SISMAI 1.072.316.416 B), los 4 logs con
«terminated successfully», `imp SHOW=Y` lee 350 objetos de SISMAI, SHA-256 en
`/home/program/respaldos_sismai/SHA256SUMS.txt`.

### 27.6 Item 2 — recompilar los 16 objetos: **[HECHO 09/10/2026]**

> **Resuelto el 09/10/2026.** El usuario facilitó la clave del usuario de SO `oracle`
> (grupo `dba`), que entra por SSH y `sqlplus / as sysdba`. Se ejecutó el SQL corregido y
> **los 16 objetos quedaron `VALID`; SISMAI tiene 0 inválidos** (detalle y bug del script en
> §27.11). Se conserva el texto original de abajo como contexto.

Los 16 `INVALID` de SISMAI siguen ahí. Para recompilarlos hace falta `/ as sysdba`, y:

- `oracle` (uid 1002, grupo `dba`) no acepta nuestra llave: `Permission denied (publickey,keyboard-interactive)`,
  `/home/oracle/.ssh` no es accesible y no hay clave conocida.
- `respaldo` **sí entra**, pero sus únicos privilegios son `ALTER ANY INDEX`, `RESTRICTED SESSION`
  y `UNLIMITED TABLESPACE`: no puede recompilar objetos ajenos. Tampoco ve `ALL_ERRORS` de SISMAI,
  así que el diagnóstico por objeto solo lo puede hacer el DBA.

**Dejado listo** (`migracion/recompilar_16_live.sh` reescrito: no hardcodea claves, valida el
respaldo por logs antes de escribir, y por defecto **no escribe**):

```bash
./migracion/recompilar_16_live.sh --preparar     # verifica respaldo + sube el SQL  (ya corrido)
```

El SQL ya está en el servidor (`/home/respaldo/recompilar_16_objetos.sql`). En la **consola**,
como `oracle`:

```bash
su - oracle
export ORACLE_HOME=/opt/oracle ORACLE_SID=lar1 NLS_LANG=SPANISH_SPAIN.AL32UTF8
cp /home/respaldo/recompilar_16_objetos.sql /tmp/
/opt/oracle/bin/sqlplus -s / as sysdba @/tmp/recompilar_16_objetos.sql | tee ~/recompilar_16_$(date +%Y%m%d_%H%M).log
```

El veredicto es la sección `[5]` del log (**0 inválidos** = éxito). Corrección al alcance: el SQL
**no aborta** si falta `TEMP.T_CERTNACI`; avisa en `[1]`, recompila los otros 15 y deja `NATALIDAD`
inválida por dependencia — que es justo lo que hay que ver antes de ir a crear esa tabla.

### 27.7 Lo que sigue abierto

1. ~~**El origen se quedó sin datos desde el 20/09**: aunque se recuperó agosto, en el Oracle **no
   hay ni una defunción posterior al 20/09/2026** (ni nacimientos después del 16/09). El anexo del
   martes sigue llegando pero con fecha de-certified vieja, o la captura del centro se detuvo: hay
   que confirmarlo con la oficina antes de prometer el mes cerrado.~~ **RESUELTO 10/10/2026**: es
   logística de centros foráneos, no un problema de sistema ni de datos. Ver §27.14.
2. ~~**`TEMP.T_CERTNACI`**: sin ella `NATALIDAD` no recompila.~~ **Descartado el 09/10/2026**:
   `NATALIDAD` **no** usa `TEMP.T_CERTNACI` (depende de `SISMAI.CERTNACIMIENTO`, `NAC_MADRE`,
   `NAC_RNACIDO`, `ESTABLECIMIENTO` y `SISMAI.V_ORG_GEOGRAFICA`) y compiló `VALID` sin esa tabla.
   La hipótesis de §22.1/§27.3 era falsa. Sigue sin existir `TEMP.T_CERTNACI`, pero ya no bloquea
   nada de lo nuestro.
3. ~~**Item 2**: ejecutar el comando de §27.6 con acceso a la consola, o dar acceso (llave/clave) a
   una cuenta con DBA para poder correrlo remoto.~~ **HECHO 09/10/2026** (§27.11).
4. **Alias de centros** legacy↔demo (§27.4), si se quiere que los usuarios demo vean el histórico.

### 27.8 `lara_2019_2020.xlsx`: solo mortalidad — **[CARGADO 03/11/2026]**, aditivo

> **Estado actual:** las **17.371** defunciones que faltaban ya están en `registros.Defuncion` con
> `lote_id = LARA-2019-2020` (§27.8.1). Lo de abajo es el análisis previo, se conserva como
> antecedente.

Análisis delegado (cuando el archivo estaba en la raíz y **no** se había importado a la BD):

- 2 hojas de datos (**2019**: 11.810 filas, **2020**: 10.337) + `Diccionario` (EV-14 de 2012).
  220 columnas; fila 1 título, fila 2 encabezados, fila 3 en adelante.
- Es **persona por persona**, no agregado, y **no cubre 2021**.
- **Sin diagnóstico**: 418 casos en 2020 frente a 2 en 2019. El patrón (concentrado oct–dic 2020,
  componente respiratorio `J189`+`J960`) es **compatible con COVID, pero no lo demuestra**: hace
  falta la confirmación molecular o el código de la prueba en la fuente.
- **No trae establecimiento utilizable** (el campo viene vacío; solo localidad/municipio), así que
  **no se puede atribuir por centro** sin un cruce con el padrón.
- Contraste con SISV: 5.291 defunciones de 2019 y 427 de 2020, o sea que el archivo complementaría
  huecos. **No verificado** contra la BD antes de cualquier carga.

**Recomendación (histórica):** no cargarlo a ciegas. Antes: (a) confirmar con la oficina si trae el
código de COVID/neumonía, (b) decidir la fuente de verdad para 2019-2020 (¿el archivo pisa al
certificado?), (c) como no trae establecimiento, emparejar el centro por localidad solo para
construir un *mapa* de atribución, nunca como dato original.

#### 27.8.1 Carga aditiva (03/11/2026)

Comando **`manage.py cargar_lara_2019_2020`** (`backend/registros/management/commands/`), dry-run
por defecto, `--ejecutar`, `--limite N`, `--csv ruta` (UTF-8 con BOM). Lee el **Excel**
directamente (no la tabla cruda de §27.12) para aplicar el diccionario que el propio archivo trae.
Idempotente por `legacy_id = "<hoja>-<fila>"`; una segunda corrida inserta 0.

**Resultado:** 22.147 filas leídas → **17.371 cargadas** (los contadores del informe se solapan:
4.760 certificados ya existían, 95 duplicadas dentro del archivo, 16 sin fecha de defunción, 5 sin
número). Por año de la defunción: **2019 = 12.370 en total** (5.302 de antes + **7.068** del archivo)
y **2020 = 10.723 en total** (427 + **10.296**), más 6 inscripciones tardías de 2018 y una de 2000
que parece error de tecleo. **16.957 con CIE-10 enlazado, 414 pendientes** (sin causa o con código
fuera del catálogo) y **290 muertes fetales**. **Ninguna se atribuyó a un centro**: el xlsx no trae
establecimiento, así que las 17.371 quedan con `organizacion` nula (y `estado`/`municipio`/`parroquia`
de la **residencia**, igual que el ETL legacy, que también usa `HLOCARESIDENCIA`). El aporte se
concentra desde **jun-2019** (~1.000/mes), que es exactamente la ventana del colapso de captura
(§22.8). Segunda corrida el 04/11/2026: **0 a insertar** — idempotencia verificada.

Decisiones que hay que respetar si se rehace:

- **La hora no se carga.** Viene en reloj de 12 h y el marcador a.m./p.m. (`C9c`) es **aleatorio**
  (≈50/50 en todas las horas: 4.507 a.m. / 4.590 p.m.), así que guardarla inventaría la mitad.
- **Columnas mal rotuladas**, según el propio `Diccionario`: `39. tipo EDAD` trae la **edad** (el tipo
  está en `C39V`), `18 TIPO EDAD CUANTOS` trae la **cantidad** (la unidad en `C18A`) y `30. EDAD` es
  la edad de la **madre**, no del fallecido.
- **Residencia:** `37*` para feto/menor de un año (la de la familia) y `46*`/`47` para el fallecido
  de un año o más; si falta, se cae a `c_15_lugar_donde_ocurrio`.
- **El número impreso se reutiliza** (serial por libro/año): de los números del archivo, **4.866
  ya existían en la BD** (4.781 de la **misma** persona, 85 de **otra**) y **114 se repiten dentro
  del archivo**; solo **3 grupos** comparten número **y** fecha con nombres distintos. El dedup no
  puede ser por número: `_misma_persona` descarta la fila solo si coincide la **cédula**, o el
  **nombre por tokens**, o la **fecha junto con un nombre parecido** (una palabra exacta de 4+
  letras en común, p. ej. el mismo apellido con el nombre mal escrito); si ambos lados están sin
  nombre utilizable y la fecha coincide se toman como el mismo certificado. Se ignoran los rellenos
  `XXX`/`DESCONOCIDO`/`SIN NOMBRE`/`FETO`.
  Cuando no se puede descartar, se carga como certificado distinto (las **30 últimas** filas del
  archivo se verificaron una por una contra la BD: eran personas distintas con serial reusado).
  **Límite conocido:** si se relajara la regla a «cédula distinta ⇒ persona distinta» entrarían
  **109 filas más** (mismo número, mismo día y apellido compartido con la cédula tecleada distinto).
  Se conserva la regla estricta: lo más probable es que sea el **mismo certificado repetido** y
  cargarlo crearía un duplicado; sin el certificado en la mano no hay forma de distinguirlos.
- `fertil_*` solo en mujeres; `madre_*`/`es_muerte_fetal` solo en feto o menor de un año;
  `embarazo_o_puerperio` = `c_48` en 1 o 2 (solo **2** filas del archivo, coherente con el subregistro
  del certificado, §17.20).
- La causa viene como `O622 Otra inercia uterina`; se separa el código (`O62.2`) y se resuelve con
  los mismos fallbacks que el ETL (`.X`, sin subcategoría). **No se confirma nada**: si no resuelve,
  queda `codificacion_pendiente=True`.

**Efecto verificado:** el hueco de captura 2019-2021 (§22.8) queda cerrado **en defunciones**: el
tablero ya no marca meses degradados para defunciones en 2019, 2020 ni 2021, y la serie mensual pasa
a ~1.000/mes (antes 36–95 entre jun-2019 y dic-2020). Nacimientos y fichas 2020-2021 siguen
degradados: ese hueco **es real en el origen** y el archivo no los cubre. `/reportes/comparativo`,
`/reportes` y la bandeja `?pendientes=1` (50.831) responden bien y respetan el alcance.

**Cómo se ve según el rol:** `MINISTERIO`/superusuario y `REGIONAL` las ven (el filtro regional es por
`estado` = residencia → las ~550 con residencia fuera de Lara quedan fuera para el usuario de Lara,
igual que ya pasaba con el legacy); un usuario `CENTRO` **no** las ve, porque no hay centro que
atribuirles. Si la oficina consigue el establecimiento de origen, se puede rellenar después con un
`UPDATE ... FROM` sobre `legacy_id` (el `numero_certificado` no sirve de cruce: está reusado).

### 27.9 Refresco del espejo, resincronización y verificación de semanas 39-40 (06/10/2026)

**Delimitador del espejo: `\x01` (SOH), no coma.** Con coma, cualquier texto con coma embebida
parte el registro. El bug que costó entender: dentro de `sxs "..."`, el heredoc remoto del
generador tenía que ir `<<'GEN'` (entrecomillado); con `<<GEN` el shell remoto rehace la expansión
de `COLSEP_VAL` y **se come el byte `\x01`**, dejando `SET COLSEP` vacío → separador por defecto
(espacios). Con `HEADING OFF` no hay cabeceras, así que se carga con `--formato text
--sin-encabezado` (no hay línea que borrar). `HEADER` es solo de `FORMAT csv` en PostgreSQL.

**Espejo 100 % sincronizado con el origen** (12/12 tablas, contraconteo exacto), incluidas las 4 de
apoyo que estaban desfasadas (`CAUSA_M` +27, `CIE10` +37, `NAC_MADRE` +723, `ORG_GEOGRAFICA` +21):

```bash
./migracion/espejo_csv.sh                      # en el servidor, COLSEP_VAL=$'\x01'
./.venv/bin/python migracion/cargar_espejo_pg.py --directorio /var/tmp/espejo_20261006 \
    --esquema sismai --formato text --sin-encabezado --recortar-campos \
    --delimitador $'\x01' --ejecutar           # 11 tablas, 59 s
```

| Tabla | Origen | Espejo | | Tabla | Origen | Espejo |
|---|---:|---:|---|---|---:|---:|
| CERTIFICADO | 174.095 | 174.095 | | CAUSA_M | 211.285 | 211.285 |
| CERTNACIMIENTO | 439.790 | 439.790 | | CIE10 | 16.664 | 16.664 |
| NAC_RNACIDO | 439.476 | 439.476 | | ORG_GEOGRAFICA | 58.960 | 58.960 |
| NAC_MADRE | 439.809 | 439.809 | | ESTABLECIMIENTO | 21.148 | 21.148 |
| DOCUMENTO | 140.309 | 140.309 | | CASOS_MMI | 10.762 | 10.762 |
| RENGLON_CASOSMI | 10.011 | 10.011 | | RENGLON_CASOSMM | 749 | 749 |

**El origen sigue recibiendo certificados retroactivos**: de las filas que faltaban, 57 defunciones
y 41 nacimientos tienen `FECHAOPERACION = 06/10/2026`, y 305 nacimientos entraron en una tanda del
17-23/09 con fecha de nacimiento repartida por todo el año (por eso el ETL del hueco, que solo
miraba agosto en adelante, no los vio). **El espejo hay que refrescarlo periódicamente**, no una
vez: los certificados se cargan tarde con fecha vieja.

**Resincronización (2 registros perdidos en importaciones anteriores):**

| Comando | Resultado |
|---|---|
| `importar_legacy_registros` | **403 nacimientos + 110 defunciones** creados (84 quedaron `codificacion_pendiente`) |
| `recuperar_establecimiento_defuncion --ejecutar` | **87.111** defunciones recuperadas desde `CERTIFICADO` |
| `asignar_organizacion_legacy --ejecutar` | 403 + 110 + **87.096** asignados; 0 orgs creadas, 596 reutilizadas |

Tras esto SISV vuelve al estado documentado en §17: **70 defunciones y 19 nacimientos sin
organización** (establecimientos fuera del árbol Lara, a propósito) y **1 defunción sin
establecimiento**. Los 87.111 recuperados apuntan a `HESTABLECIMIENTO = 67754` = **DES LARA**
(en el árbol): el origen trae `HESTABLECIMIENTO_OCUR` nulo en 87.420 certificados y
`HESTABLECIMIENTO` **nunca** nulo (0 de 174.095), así que el fallback del importador es correcto y
lo que faltaba era el *backfill* de lo ya importado.

**`limpiar_legacy_no_lara` NO se ejecutó** (decisión del usuario, 06/10): preferimos no borrar.
El dry-run proponía 2.277 defunciones (56 por establecimiento fuera del árbol + 2.221 **sin
establecimiento** con residencia Yaracuy 483 / Portuguesa 406 / Zulia 156 / …). Ojo: el **orden**
cambia el resultado — si se recupera el establecimiento primero, esas 2.221 dejan de cumplir el
criterio «sin establecimiento y residencia ≠ Lara» y se conservan; solo se caerían 71.

**Verificación de semanas epidemiológicas (domingo–sábado; semana 1 de 2026 = dom 04/01/2026,
NO ISO — `vigilancia.services.semana_epidemiologica`):**

| Sem. | Rango | Def. espejo | Def. SISV | Nac. espejo | Nac. SISV | MM | MN |
|---|---|---:|---:|---:|---:|---:|---:|
| 36 | 06–12/09 | 7 | 7 | 18 | 16 | 0 | 4 |
| 37 | 13–19/09 | 4 | 4 | 1 | 1 | 0 | 3 |
| 38 | 20–26/09 | 1 | 1 | 0 | 0 | 0 | 0 |
| **39** | 27/09–03/10 | **0** | **0** | **0** | **0** | **0** | **0** |
| **40** | 04–10/10 | **0** | **0** | **0** | **0** | **0** | **0** |

**Las semanas 39 y 40 están vacías en los dos sistemas** y coinciden: no hay nada que conciliar.
Lo confirmado en §27.7.1 se mantiene — el origen no tiene defunciones después del 20/09 ni
nacimientos después del 16/09, aunque **sí** sigue llegando documentación con fecha vieja.

**Totales oficiales — MM cuadra, MN no y es de definición:**

| Fuente | MM 2026 | MN 2026 |
|---|---:|---:|
| **Oficina** | **18** | **235** |
| SISV tablero (año **epidemiológico** 2026 = 04/01/26–02/01/27) | **18** ✓ | **233** |
| SISV año **calendario** 2026 | 7 (certificados) | **236** |
| Legado `CASOS_MMI` (área Lara), epi / calendario | — | 236 / 239 |

- **MM = 18 ✓ exacto**: sale de `RENGLON_CASOSMM`→`CASOS_MMI` (registro de investigación), que es
  lo que reporta la oficina. El certificado (`embarazo_o_puerperio`) solo marca 7.
- **MN no calza con ninguna ventana**: el tablero da **233** (año epidemiológico, la definición que
  usa `_filtro_anio`) y el año calendario **236**; la oficina dice **235** y el legado da 236 (epi)
  o 239 (calendario). Las 3 muertes del 01–03/01/2026 caen en la semana 53 de 2025 y por eso
  separan 233 de 236. **Hay que preguntar a la oficina con qué ventana cuentan** antes de dar un
  número por bueno; ninguna de las cuatro combinaciones da 235.
- Sin duplicados, sin `es_muerte_fetal`, sin fechas invertidas en los 236; el lado legacy tiene
  **+3** sobre SISV en *ambas* ventanas (7 SOLO_CRUDO / 3 SOLO_SISV por celda en
  `conciliar_neonatal --anio 2026`).

**Estado de la suite:** 227 tests OK (`DJANGO_DB_ENGINE=sqlite manage.py test` desde `backend/`).

### 27.10 Purga de la data demo de PostgreSQL (08/10/2026)

Se borró todo lo que había sembrado `sembrar_demo`. Estado **antes** → **después**:

| Qué | Antes | Después |
|---|---:|---:|
| Nacimientos (`lote LOTE-*`) | 439.479 | **439.476** (−3) |
| Defunciones (`lote LOTE-*`) | 174.097 | **174.095** (−2) |
| Fichas de vigilancia | 2 | **0** |
| Consolidados semanales (+112 filas hijas) | 1 | **0** |
| Organizaciones | 997 | **995** |
| Usuarios | 7 | **1** (`admin`) |

Lo que se borró: los 8 registros de `mock_data.py` (3 nacimientos + 2 defunciones + 2 fichas con
códigos `FV-2026-00345`/`FV-2001-00012` + 1 consolidado sin `legacy_tabla`), las 2 organizaciones
centro demo (**`LARA-HCB`** y **`LARA-CAB`**, sin hijos y sin ningún registro real) y los usuarios
`laraepid`, `hbcentral`, `codificadora`, `epi`, `dir` y `tester_legacy`.

**Lo que NO se borró, y por qué:**

- **`MPPS` → `LARA-GOB` → `LARA-EPI`** parecen demo (las creó `sembrar_demo`), pero **`LARA-EPI`
  es la raíz de los 993 centros reales** que creó `asignar_organizacion_legacy`. Borrarlas
  orphanaría todo el árbol de atribución. No son demo: son la estructura jerárquica real
  (ministerio→gobernación→regional→centros). Si algún día hay que rehacerlas, hay que
  **reparentar los 993 centros** antes, no después.
- **`LEGACY-LARA`**: es el fallback «Legacy regional (histórico)» para los 263 establecimientos
  legacy sin centro propio (§17.21). Tampoco es demo.
- **`admin`**: es el único superusuario y la única forma de entrar a `/admin` y a la API. Se
  conserva siempre; la clave de demo es `Sisv.2026!` y **hay que cambiarla en producción**.

Consecuencias prácticas: ya no se puede probar el alcance multicentro (no hay usuarios con rol
ni con organización), y `/vigilancia` empieza vacío. Para restaurarlos:
`./.venv/bin/python backend/manage.py sembrar_demo` (idempotente, `--sin-usuarios` omite usuarios).

Tras la purga, SISV quedó con **exactamente los 174.095 certificados de defunción del origen**
(`sismai."CERTIFICADO"`) y los **70 defunciones / 19 nacimientos sin organización** documentados en
§17 (establecimientos fuera del árbol Lara, a propósito). Suite: **227 tests OK**.

### 27.11 [HECHO 09/10/2026] Recompilación de los 16 objetos Oracle: `SISMAI` con 0 inválidos

Con la clave del usuario de SO **`oracle`** (grupo `dba`, guardada en
`legancy_conf/credenciales.env` como `SISV_SSH_USUARIO_DBA`/`SISV_SSH_CLAVE_DBA`) se entra por SSH
al servidor y `sqlplus / as sysdba` responde (antes era `ORA-01031`). **Resultado: los 16 objetos
pasaron de `INVALID` a `VALID` y `ALL_OBJECTS` no deja ningún inválido en `SISMAI`.**

**Dos cosas que estaban mal en el plan original de §27.6:**

1. **El SQL tenía un bug de PL/SQL.** Declaraba un `RECORD` y lo instanciaba con
   `t_objeto('VIEW','X')`; **PL/SQL no admite constructores de `RECORD`** y en Oracle 10g eso da
   `PLS-00320: la declaración de tipo de esta expresión está incompleta o tiene un formato
   incorrecto` (el `ALTER` nunca llegaba a ejecutarse). Corregido en
   `migracion/recompilar_16_objetos.sql`: la lista es ahora una tabla asociativa de `VARCHAR2`
   con formato `'TIPO|NOMBRE'` separado en runtime. No hubo que tocar nada del servidor.
2. **El orden de compilación importa.** Los 4 procedimientos (`SPDOC`, `SPREGDSP`, `SPREGEPI`,
   `SPREGTEL`) referencian la función `FIDPADRE`, que estaba en la **posición 16** — o sea, se
   compilaba *después* que ellos. Por eso en la primera pasada quedaron `INVALID` **sin error de
   sintaxis** (`DBA_ERRORS`/`ALL_ERRORS` salían vacíos: es invalidez *por dependencia*, no error
   de código). Con las vistas y `FIDPADRE` ya válidos, **una segunda pasada** sobre los 4 los
   cerró. (`FIDDOC` y `FNUMDOC`, las otras dos funciones referenciadas, ya estaban válidas.)

**Verificación final:**

| Objeto | Antes | Después |
|---|---|---|
| 11 vistas (`C_INFORMES`, `C_INFORMES1`, `NATALIDAD`, `V_REGISTROCIRUGIA`, `V_FICHAEPI13`, `C_ESTABLECIMIENTO`, `V_ESTABLE_DIREC`, `V_ORG_SANITARIA`, `V_PACIENTEVACUNACION`, `V_PACIENTECIRUGIA`, `H_DEPEN`) | INVALID | **VALID** |
| `FUNCTION FIDPADRE` | INVALID | **VALID** |
| `PROCEDURE SPDOC`, `SPREGDSP`, `SPREGEPI`, `SPREGTEL` | INVALID | **VALID** |
| `COUNT(*) INVALID` en `SISMAI` | 16 | **0** |

**`TEMP.T_CERTNACI` no era el problema.** `NATALIDAD` compiló `VALID` sin ella porque **no la
usa** (depende de `SISMAI.CERTNACIMIENTO`/`NAC_MADRE`/`NAC_RNACIDO`/`ESTABLECIMIENTO` y de
`SISMAI.V_ORG_GEOGRAFICA`). La hipótesis de §22.1/§27.3 queda descartada; ya no hace falta pedir
ese DDL.

**No se tocó** nada más: ni `EVENTOS_SINC`, ni el esquema `TEMP`, ni objetos fuera de los 16
(alcance §22.3). Resto de inválidos en la base (fuera de alcance, preexistentes y de `SYS`):
12 `PACKAGE BODY` y 34 `VIEW` de `SYS`, y 2 `VIEW` de `SYSTEM` — ajenos a SISMAI.

Log del servidor: `/tmp/recompilar_16_20261009_0954.log` (primera pasada) y salida de la segunda
pasada capturada en la sesión de OpenCode del 09/10/2026.

### 27.12 [HECHO 09/10/2026] `lara_2019_2020.xlsx` cargado como tabla cruda del espejo

**Respuesta a la pregunta del usuario:** el archivo **no estaba** en PostgreSQL. Se cargó el
09/10/2026, **en crudo**, sin tocarlo ni conciliarlo.

**La clave `PLANILLA` = `sismai."CERTIFICADO"."NUMEROMSDS"`.** Verificado intersectando los
22.029 valores `PLANILLA` distintos del xlsx contra las columnas del espejo: coinciden **4.848**
(22 %). La otra candidata, `No. DE CERTIFICADO` (número pequeño, p. ej. `1`, `28`, `35`), reproduce
`CERTIFICADO.CERTIFICADO`, no aporta enlace útil. El usuario tenía razón en que `PLANILLA` es el
número del certificado; en el legacy ese número vive en `NUMEROMSDS`.

**Destino (decisión del usuario):** tabla cruda en un esquema aparte, **NO** en `sismai` (que debe
reflejar Oracle tal cual) y **NO** en `registros.Defuncion`. Esquema nuevo
**`espejo_extra.lara_2019_2020`**: 223 columnas TEXT (las 220 del EV-14 + `_hoja`, `_fila`,
`_planilla`), índice por `_planilla`; `DROP`+`CREATE`+`COPY` (idempotente).

```bash
./.venv/bin/python migracion/cargar_lara_2019_2020_pg.py            # dry-run
./.venv/bin/python migracion/cargar_lara_2019_2020_pg.py --ejecutar # 22.147 filas
```

| Hoja | Filas |
|---|---:|
| 2019 | 11.810 |
| 2020 | 10.337 |
| **Total** | **22.147** |

**Cobertura frente al espejo (2019-2020):** de los **5.729** certificados SISMAI de esos años,
**4.803 (84 %) tienen fila en el xlsx** y **926 no**. O sea, el xlsx **no es un superconjunto**: es
una fuente paralela que solapa en su mayoría pero le faltan 926 y le sobran ~17.300.

**Lo que sigue siendo una decisión aparte (no hecha):** conciliar estas filas dentro de
`registros.Defuncion`. El xlsx **no trae establecimiento** (solo `municipio`/`parroquia`/localidad),
así que la atribución por centro exige un mapa, y hay que decidir el dedup contra los 4.803 que ya
están como certificado. Mientras no se decida, el xlsx queda **consultable y enlazable** por
`_planilla`, sin alterar las tablas de hechos. Lo de §27.8 (sin diagnóstico, patrón compatible con
COVID) se mantiene.

### 27.13 [OBSERVACIÓN 09/10/2026] La semana del certificado **no** es la semana del nacimiento

Observación que hay que tener presente en **toda evaluación futura** del sistema.

**Origen del hallazgo.** Al pedir «los certificados de nacimiento de la semana 38 de 2026», se
listaron **312** certificados agrupados por `CERTNACIMIENTO.FECHACERTIFICADO` (fecha de emisión) en
el rango dom 20/09–sáb 26/09/2026. Pero al añadir la **fecha de nacimiento**
(`NAC_RNACIDO.FECHANACIMIENTO`, enlace `NAC_RNACIDO.HCERTIFICADO = CERTNACIMIENTO.ID`) esos 312
certificados corresponden a **nacimientos de las semanas 02 a 36**, ninguno de la semana 38:

| Semana del nacimiento | Rango | Certificados |
|---|---|---:|
| 2026-S02 | 11–17 ene | 1 |
| 2026-S23 | 07–13 jun | 1 |
| 2026-S26 | 28 jun–04 jul | 4 |
| 2026-S27 | 05–11 jul | 58 |
| 2026-S28 | 12–18 jul | 48 |
| 2026-S29 | 19–25 jul | 4 |
| 2026-S30 | 26 jul–01 ago | 56 |
| 2026-S31 | 02–08 ago | 36 |
| 2026-S32 | 09–15 ago | 46 |
| 2026-S33 | 16–22 ago | 14 |
| 2026-S34 | 23–29 ago | 15 |
| 2026-S35 | 30 ago–05 sep | 16 |
| 2026-S36 | 06–12 sep | 13 |

Atraso certificación−nacimiento: **promedio 54 días**, mínimo 14, máximo 252.

**Lo que esto significa (y lo que NO):**
- **No es un error de la base de datos ni del ETL.** El certificado se emite/transcribe semanas
  después del nacimiento; la información simplemente **todavía no ha llegado de los otros centros
  para su transcripción**. Es el mismo fenómeno ya visto: §27.7 (el origen sin nacimientos por
  `fecha_evento` tras el 16/09), §27.9 (cargas retroactivas del 17-23/09 con fecha repartida por
  todo el año) y §20 (la caída de captura).
- **La información agrupada por `FECHACERTIFICADO` NO corresponde a la semana epidemiológica** de
  nacimiento. Filtrar por fecha de emisión mide **carga administrativa y atraso**, no natalidad de
  la semana.
- Para la **natalidad de una semana epidemiológica** hay que filtrar por la **fecha de nacimiento**
  (`Nacimiento.fecha_evento` / `NAC_RNACIDO.FECHANACIMIENTO`), nunca por `FECHACERTIFICADO`. En la
  semana 38/2026 eso da **0** nacimientos (el máximo de `fecha_evento` es el 16/09), precisamente
  porque lo capturado hasta ahora son emisiones rezagadas de semanas anteriores.

**Consecuencia para evaluaciones futuras:** cualquier tablero/consulta de «natalidad semanal» debe
usar la fecha del evento como criterio de semana; la fecha de emisión solo sirve para medir el
retraso de remisión entre centros y central.

### 27.14 [RESUELTO 10/10/2026] §27.7.1 — la «caída» es logística de centros foráneos, no un problema de sistema

**Respuesta de la oficina** (Lara): los certificados de nacimiento y defunción **llegan con retardo
de los centros foráneos**; en algunos casos son de semanas epidemiológicas **de la 2 a la 31** y, a
medida que van llegando, se cargan en la semana epidemiológica pendiente. Están organizando un
**operativo para ponerse al día** (se prevé que lleguen también semanas **39 y 40**, sobre todo
certificados de **defunción** por ser de menor volumen de movimiento).

**Interpretación:** no es un problema de sistema ni de datos — es **logística con los centros
foráneos**. Encaja con lo ya observado: §27.7 (sin defunciones del origen tras el 20/09), §27.9
(cargas retroactivas del 17-23/09 con fecha repartida por todo el año) y §27.13 (la emisión del
certificado va semanas por detrás del nacimiento). El origen **sí** sigue recibiendo; lo que no
llega en fecha son los certificados de algunos centros.

**Consecuencia práctica:**
- Las semanas recientes del tablero son **mínimos**, no totales: lo que falta no se perdió, está en
  tránsito desde los centros. No prometer el mes cerrado hasta que el operativo se complete.
- Cuando lleguen las semanas 39-40, el espejo hay que **refrescarlo** (§27.9) y volver a correr
  `importar_legacy_registros` + `asignar_organizacion_legacy`, que es donde entran los retroactivos.
- El banner de cobertura (§20.2, `AvisoCobertura`) ya avisa de atraso; no hay que cambiar lógica.

**Registrado el 10/10/2026 desde casa**, sin acceso al SISMAI ni a la BD actualizada.

### 27.15 [HALLAZGO 10/10/2026] El legacy sí tiene código único por centro; el ETL usa el nombre (que NO es único)

> Validado con el espejo local (`sismai."ESTABLECIMIENTO"` / `ORG_GEOGRAFICA`), sin SISMAI. Motiva el
> cambio de `asignar_organizacion_legacy` y da cierre al «alias» de §27.7.4: la clave correcta es el
> **código**, no el nombre.

**1. `ESTABLECIMIENTO."CODIGO"` es único y sirve de clave.** 21.148 filas, **21.148 códigos distintos**,
ninguno vacío, todos numéricos. Jerárquico: **2 dígitos = estado** (Lara = `13`), **6 dígitos =
establecimiento**. Ejemplos: DES LARA `13`, DPS LARA `130369`, HOSP. CENTRAL `130021`.

**2. El nombre NO es único, y es lo que hoy usamos de punta a punta.**
- `importar_legacy_registros` guarda `establecimiento` como **nombre** (resuelve `HESTABLECIMIENTO` id→nombre
  en `importar_legacy_registros.py:253`) y **descarta el código**.
- `asignar_organizacion_legacy` deduplica organizaciones por **nombre normalizado** e inventa
  `LEG-CENTRO-nnn` (`asignar_organizacion_legacy.py:109`), y `cargar_mm_mn_roto` inventa `LEGCSV-nnnn`.

**3. Consecuencia medida:** en el árbol Lara hay **25 nombres compartidos por 54 centros distintos**
(991 nombres exactos para 1.020 establecimientos). El ETL los **fusiona en una sola organización** y
pierde el código oficial. Las peores: `AMB. SAN MIGUEL` (`130005`/`130281`, 110 nac + 18 def),
`AMB. PUEBLO NUEVO` ×3, `AMB. LAS VERAS` ×3, `DPS SAN MIGUEL (LAR)` (`130346`/`130376`).

**Caso confirmado por la oficina (10/10/2026):** `HOSP. DR. PASTOR OROPEZA` (`130090`) está en **Carora**
— municipio **Torres**, parroquia Trinidad Samuel, comunidad CARORA — y `HOSP. DR. PASTOR OROPEZA (IVSS)`
(`130148`) en **Barquisimeto** — municipio **Iribarren**, parroquia Juan de Villegas, comunidad Andrés
Eloy Blanco. Son **dos centros distintos** y el normalizador los junta porque `normalizar()` **borra el
paréntesis** (`re.sub(r"\([^)]*\)", "", …)` en `asignar_organizacion_legacy.py:32`): **`(IVSS)` no es
ruido, es parte del nombre oficial**. Corregir esa limpieza es parte del cambio de §27.15.6.

**4. Entregables para la oficina** (script nuevo `migracion/exportar_centros_legacy.py`, solo lectura):
- `auditoria/centros_duplicados_<fecha>.csv` — 54 centros (25 nombres) del árbol Lara con `nombre`,
  `codigo`, **estado/municipio/parroquia/comunidad** (del árbol `ORG_GEOGRAFICA`), `status`,
  `funcionamiento`, `en_registros_sisv` y los conteos por nombre. Para que la oficina asigne cada
  código a su centro físico.
- `auditoria/centros_establecimientos_<fecha>.csv` — los **21.148** establecimientos del catálogo, con
  geografía, `status`, `en_arbol_lara`/`en_registros_sisv`. El catálogo es **nacional**: solo **1.020**
  son de Lara (el `ESTABLECIMIENTO` de SISMAI lista todo el país aunque los datos sean de Lara).
- La geografía sale de `ESTABLECIMIENTO."HLOCALIDAD"` → `ORG_GEOGRAFICA` (categorías 20 estado / 30
  municipio / 40 parroquia / 50 comunidad); 12 establecimientos no enlazan y salen sin geografía.

**5. Campo de «activo»:** `ESTABLECIMIENTO."STATUS"` (char(1)) — `A` activo (16.776), `I` inactivo
(4.153), `B` inactivo sin funcionamiento (219, todos `FUNCIONAMIENTO='N'`). Se exporta el `STATUS` crudo
más `FUNCIONAMIENTO` (S/N).

**6. Recomendación (pendiente de aplicar con la BD buena):** usar `CODIGO` como clave de atribución —
guardar el código en los registros y en `Organizacion.codigo`; que `asignar_organizacion_legacy` cree y
deduplique **por código** (el nombre pasa a ser etiqueta) y **deje de borrar los paréntesis** en
`normalizar()` (el `(IVSS)` distingue dos centros); y **backfill** de los registros ya cargados
reconstruyendo el código por nombre cuando sea unívoco, marcando los 25 ambivalentes para revisión.

### 27.16 [HALLAZGO 10/10/2026] El `registro_numero` legacy es la PK de Oracle, no el número del certificado

> Pregunta del usuario: ¿tenemos identificado el campo del código del certificado de nacimiento y de
> defunción? El operario ve `LEG-CERT-…`/`LEG-RN-…` con números que **no** coinciden con el físico.

**1. Qué muestra SISV hoy.** `registro_numero` = `LEG-CERT-{ID}` (defunción) y `LEG-RN-{ID}`
(nacimiento), donde `{ID}` es la **clave interna de Oracle**, no el número del certificado:
- Defunción: `importar_legacy_registros.py:328` → `legacy_id = CERTIFICADO."ID"`.
- Nacimiento: `importar_legacy_registros.py:239` → `legacy_id = NAC_RNACIDO."ID"` (el recién nacido; su
  `HCERTIFICADO` apunta a `CERTNACIMIENTO`).

Ejemplo real: `LEG-CERT-999473093` (SISV) ↔ `NUMEROMSDS = 5143453` (físico, muerte del 20/09/2026).

**2. Campos reales del número del certificado en el espejo.** El ETL **nunca** los guardó.
- **Defunción** → `sismai."CERTIFICADO"."NUMEROMSDS"` (nunca vacío; 173.914 distintos de 173.976).
  `"NUMEROPARTIDA"` es otro dato (nº de partida) y viene vacío en 164.736 de 173.976. El campo
  `"CERTIFICADO"` es un **código interno** (5.907 valores), no el número.
- **Nacimiento** → `sismai."CERTNACIMIENTO"."NROPLANILLA"` (nº de la planilla impresa; 438.821
  distintos de 439.596) y `"CONSECUTIVO"` (único, 439.596/439.596, con prefijo estado/establecimiento:
  `000013-NNNNNNN`). El modelo ya tiene `numero_planilla` (EV-25) sin poblar.

**3. Impacto en `despacho`.** `despacho/services.py::numero_de_registro` toma **los dígitos finales** de
`registro_numero` y los compara con la serie del talonario: con `LEG-CERT-{ID}` usa el **ID de Oracle**
(p. ej. `999473093`), fuera de cualquier serie física → **no cuenta como usado** y el «faltante» queda
mal. Es la causa directa de «los números no coinciden».

**4. Entregable para la verificación física** (script nuevo
`migracion/exportar_numeros_certificado.py`, solo lectura): CSV en `auditoria/` con `registro_numero_sisv`,
`legacy_id`, **`numero_certificado`** (NUMEROMSDS), `numero_planilla`/`consecutivo`, `numero_partida`,
año, fecha, nombre, establecimiento y estado. Generado para **2026**: `numeros_certificado_2026_<fecha>.csv`
(6.805 defunciones + 10.101 nacimientos).

**5. Cautelas de calidad:** `NUMEROMSDS` no es perfecto — hay valores que parecen fecha (p. ej.
`05032026`), y 62 repetidos; `NROPLANILLA` tiene longitudes mixtas (7-8 dígitos). Antes de reemplazar el
`registro_numero` hay que decidir cuál es el número oficial y **verificarlo contra los físicos** (es
justo el operativo que la oficina va a hacer).

**6. Recomendación:** guardar el número real (campo propio p. ej. `numero_certificado`, o poblar el
`numero_planilla`/`numero_acta` que ya existen) desde `NUMEROMSDS`/`NROPLANILLA`, y cambiar
`despacho/services.py` para cruzar la serie contra **ese** número, no contra el sufijo de
`registro_numero`. `legacy_id` ya se conserva por separado, así que no se pierde el enlace al Oracle.

**7. Export completo para verificación física** (`migracion/exportar_certificados_completos.py`, solo
lectura): vuelca **todas las columnas** de `registros_nacimiento`/`registros_defuncion` (para revisar el
certificado completo), más `numero_certificado_real` (NUMEROMSDS) / `numero_planilla_real`+`consecutivo_real`
y `organizacion_nombre` al final. Filtra por año del certificado (default) o del evento (`--criterio evento`).
Generado para **2026**, separado por tipo:
- `auditoria/defunciones_certificados_2026_<fecha>.csv` — **6.805** filas × 86 columnas (2,6 MB).
- `auditoria/nacimientos_certificados_2026_<fecha>.csv` — **10.101** filas × 69 columnas (4,4 MB).
Sin `--anio` exporta el histórico completo (archivos grandes).

## 28. [HECHO 10/10/2026] Consulta de certificado por número y confirmación de codificación CIE (rol Codificador)

> Petición del usuario: al consultar un certificado por su número debe mostrarse **toda la
> información ya registrada**; el rol **Codificador** la ve **sin editar** y solo **confirma la
> codificación** (CIE-10 o CIE-11). La codificación la **sugiere** el sistema — se pidió «I/A», pero
> el usuario decidió el motor **offline por catálogo** (sin LLM, funciona sin internet). La
> confirmación la autoriza el codificador logueado y **queda auditada**.

**Decisiones tomadas con el usuario (10/10/2026):** (a) motor de sugerencia = **catálogo local**
(no IA externa); (b) alcance = **los tres módulos** (defunciones, nacimientos, fichas); (c) el rol
**se queda «Codificador»** (no se renombra); (d) **sí con auditoría** — se guarda quién confirmó,
cuándo, qué se sugirió (código + JSON completo) y qué se confirmó.

### 28.1 Qué se construyó

**Backend**

- **Modelo (`RegistroConCIE` abstracto, migración `0009`):** `sugerencia_codigo`, `sugerencia_titulo`,
  `sugerencia_origen` (`CATALOGO`|`IA`|`MANUAL`), `sugerencia_json` (detalle persistido), `sugerencia_en`,
  `codificado_por` (FK `auth.User`) y `codificado_en`. Método `confirmar_codificacion(usuario)`.
  Aplicada a Postgres local (`manage.py migrate registros`).
- **`registros/sugerencia.py` (nuevo):** sugerencia **sin IA**. Tokeniza el texto de causa/evento
  (`texto_de_causa` por módulo: defunción → `causa_*`/`otros_estados_patologicos`; ficha →
  `nombre_evento`+`sintomas`+`nota`; nacimiento → sin texto), lo cruza con el catálogo CIE activo
  (CIE-11 niveles 3-4, o CIE-10) puntuando por coincidencia ponderada por longitud de token, y
  **apuesta fuerte** por el cross-walk: si hay `cie10_legacy`, traduce por `MapeoCIE`. Devuelve
  `{texto, version, origen, causa_basica, candidatos}` con la forma de `codificador.md`, sin aplicar
  las reglas nosológicas de la OMS (decide la persona).
- **`registros/presentacion.py` (nuevo):** detalle agrupado de todo lo registrado, con
  `verbose_name` y valor formateado (opciones, sí/no, fechas) en bloques que siguen las secciones
  del certificado (Identificación, Certificación médica, Registro civil…).
- **Endpoints** (`/api/registros/`):
  - `GET consulta/?modulo=&numero=` → `{registro, detalle, sugerencia, puede_codificar}`. Número =
    `registro_numero` (nac/def) o `codigo_notificacion` (fichas), **exacto** y respetando el alcance.
    Si no está confirmado, (re)calcula y persiste la sugerencia (queda constancia de qué se propuso).
  - `POST consulta/confirmar/` `{modulo, numero, codigo, version_cie}` → valida contra el catálogo y
    contra la fecha del evento (`validar_seleccion_cie`), fija `cie10`/`cie11` y llama a
    `confirmar_codificacion`. Requiere un permiso nuevo.
- **Permisos** (`seguridad/services.py::permisos_de`): se añade **`puede_codificar`**
  (CODIFICADOR + DIRECTOR + superusuario) y **se quita CODIFICADOR de `puede_escribir`/`puede_editar`**:
  el codificador ya no edita el certificado, solo lo confirma. Se actualizó `test_codificador_edita` →
  `test_codificador_no_edita_solo_confirma`.

**Frontend** (`/codificacion`, `Codificacion.jsx`)

- Nuevo bloque **«Consultar certificado por número»** (con el módulo activo): muestra el panel de
  lectura con el detalle **agrupado y solo lectura**, la sugerencia y sus candidatos («Usar»), el
  buscador CIE opcional para corregir el código y el botón **«Confirmar codificación CIE»** (solo si
  `puede_codificar`). Tras confirmar se recarga y muestra «Confirmado por X el …».
- Roles sin `puede_codificar` ven el detalle deshabilitado («Solo lectura»).
- `api/sisv.js`: `consultarCertificado`, `confirmarCodificacion`.

### 28.2 Verificación

- Suite backend **245 tests OK** (antes 234) con los nuevos `SugerenciaCatalogoTests` (3) y
  `ConsultaYConfirmacionTests` (8); frontend **13 OK**; `npm run build` OK;
  `makemigrations --check --dry-run` sin cambios.
- **Prueba real en la BD local:** consulta de `LEG-CERT-999463261` → la sugerencia por catálogo
  resolvió `JB64.5` («Enfermedades del aparato respiratorio que complican el embarazo…») por
  **CROSSWALK** desde el `cie10_legacy`; el detalle devuelve 5 bloques con todos los campos no vacíos.

### 28.3 Notas

- La sugerencia es una **propuesta determinista**, no las reglas de Selección de Causa Básica de la
  OMS: la valida quien codifica.
- Para registrar la confirmación **basta la consulta por número**: la bandeja antigua (lista de
  pendientes + PATCH) se conserva para los roles que editan (transcriptor/director).
- ~~El número real del certificado (`NUMEROMSDS`/`NROPLANILLA`, §27.16) todavía no se usa~~ →
  **resuelto el 13/10/2026 (§31)**: `numero_certificado`/`numero_planilla` ya se pueblan del
  espejo y el cruce de `despacho` los usa. Queda como mejora posible que la consulta por número
  (§28) también acepte el número físico.

## 29. [HECHO 11/10/2026] El consolidado semanal ahora muestra lo que YA está cargado (resumen por semana)

### 29.1 El problema

`/vigilancia` (EPI-12/14) y `/vigilancia/epi15` (EPI-15) listaban **todas** las cabeceras con sus
filas anidadas:

- `/api/vigilancia/consolidados/` sin filtro **se colgaba** (>180 s) y con `?anio=2026` tardaba ~15 s
  y devolvía **24 MB** (el serializer anida las 26 columnas × evento de cada fila).
- El **selector de Año solo afectaba al formulario de crear/abrir**, nunca a la lista.
- El botón **«Crear / abrir consolidado»** siempre hacía POST: si ya existía chocaba con la
  restricción única (`org+año+semana+tipo`) en vez de abrirlo.

### 29.2 Lo que se construyó

- **Endpoints de resumen** (agregados en SQL, sin anidar filas), respetando `_por_alcance_qs`:
  - `GET /api/vigilancia/consolidados/resumen/?anio=` → por semana: `morbilidad` (casos),
    `mortalidad` (casos), `establecimientos` (orgs distintas) y `consolidados` (cabeceras, ambos tipos).
  - `GET /api/vigilancia/epi15/resumen/?anio=` → por semana: `casos`, `establecimientos`, `consolidados`.
- **POST de consolidado con «crear / abrir»**: si ya existe la cabecera se devuelve el existente
  (200 con mensaje «… existente (abierto)») en vez de duplicar. La búsqueda se hace **antes** de
  `is_valid()` porque el `UniqueTogetherValidator` rechazaba el duplicado (400
  `non_field_errors`) antes de poder abrirlo.
- **Frontend** `Vigilancia.jsx` y `Epi15.jsx`: la pantalla principal es el **resumen por semana del
  año** (`nuevo.anio`, recargado al cambiarlo). Al pulsar «Ver detalle» se abre la semana:
  - EPI-12/14: vista **por centro** (Abrir → matriz completa) o **por evento** (suma H/M/total por
    evento agregada en el cliente con `totalesFila`).
  - EPI-15: detalle por centro (Abrir → matriz de primeras/subsiguientes/X).
- `api/sisv.js`: `resumenConsolidados` y `resumenEpi15`.

### 29.3 Verificación

- Suite backend **253 tests OK** (nuevos `ConsolidadoResumenTests` 3 y `Epi15ResumenTests` 2);
  `manage.py check` sin issues; `makemigrations --check --dry-run` sin cambios; `npm run build` OK.
- **Prueba real en la BD local (PG 18.6):** `consolidados/resumen/?anio=2026` → 200, 38 semanas,
  0,28 s (S38: 7.291 casos morbilidad / 2 mortalidad / 147 cabeceras / 146 establecimientos);
  `epi15/resumen/?anio=2026` → 200, 8 semanas, 0,08 s; POST de la S38 existente → 200 con el mismo
  `id` y `count` de morbilidad S38 sin cambiar (146).

## 30. [PENDIENTE — preguntar al usuario] PAI: ¿qué debe registrar el programa de inmunizaciones?

Durante los **controles epidemiológicos** se realiza el PAI (Programa Ampliado de
Inmunizaciones). Antes de modelar nada hay que preguntar al usuario **qué debe registrar
SISV del PAI**. Hipótesis a confirmar:

- ¿Dosis aplicadas por biológico (BCG, hepatitis B, pentavalente, SRP, DPT, polio, amarilica…)
  con esquema (primera/segunda/refuerzo) y grupo etario?
- ¿A nivel individual (vacunatorio por niño, con historia) o solo **consolidado semanal/mensual**
  por establecimiento, estilo EPI-12/EPI-15?
- ¿Coberturas, población diana, vacunas vencidas/perdidas, cadena de frío?
- ¿Con qué instrumento papel oficial se reporta hoy y quién lo consolida (centro → ASIC →
  regional)?

## 31. [HECHO 13/10/2026 — backfill probado aquí; **repetir en la oficina tras el próximo refresco del espejo**] Número físico del certificado (§27.16 cerrado)

> Petición del usuario: el despacho de talonarios debe cruzar contra el número real ya
> identificado en el espejo, no rehacer el trabajo ni cargar talonarios históricos inventados.

**Implementado:**

- Modelo: `registros.Defuncion.numero_certificado` (migración `0011`); nacimiento usa el
  `numero_planilla` que ya existía (EV-25). Serializer y consulta por número los exponen;
  `CargaDefunciones.jsx` tiene el campo «Nº del certificado físico (MSDS)».
- ETL (`importar_legacy_registros`): las importaciones futuras ya traen
  `NUMEROMSDS` (defunción) y `NROPLANILLA` (nacimiento).
- Backfill: `manage.py completar_numero_certificado [--ejecutar] [--solo defunciones|nacimientos]`
  — dry-run por defecto, un UPDATE por bloque, **solo campos vacíos**, idempotente, reporta las
  anomalías conocidas (NUMEROMSDS repetidos / los que parecen fecha).
- Despacho: `despacho/services.py::numero_en_serie` cruza la serie del talonario contra el
  número físico real; si no está cargado (capturas manuales nuevas), cae a los dígitos finales
  del `registro_numero`. Nuevo reporte `GET /api/despacho/reportes/centros/` (también CSV):
  **entregados vs regresados (procesados) por centro y tipo**, respetando alcance.

**Verificación aquí (espejo local):** backfill ejecutado — defunciones 173.976 (todas),
nacimientos 438.852; ejemplo real §27.16 `LEG-CERT-999473093` → `5143453` confirma el join.
Suite backend **263 pruebas OK**, frontend 13 OK, build OK.

**⚠ Pendiente en la oficina** (el espejo de casa no está al día): después del próximo
refresco del espejo, correr `./.venv/bin/python backend/manage.py completar_numero_certificado --ejecutar`
en el equipo de la oficina para recuperar los números de los certificados cargados después.
Es idempotente: seguro correrlo las veces que haga falta (también vale incorporarlo al flujo
del refresco del espejo).

**✅ HECHO 29/10/2026 — la búsqueda principal es por el número impreso (§31.1):** antes
`/api/registros/consulta/?numero=` solo entendía el `registro_numero` legacy (`LEG-CERT-…`), que
el operario no conoce. Ver §31.1 para lo implementado y §31.2 para la decisión ya tomada de que el
número impreso sea además la **referencia visible** en `/nacimientos`, `/defunciones` y el despacho.

### 31.1 Búsqueda por el número físico del certificado (29/10/2026)

- **Orden de búsqueda** (`registros/views.py::_buscar_certificado`): 1) **número impreso**
  (`numero_certificado` en defunciones, `numero_planilla` en nacimientos), 2) el mismo número
  **escrito con otros separadores** (puntos, guiones, espacios: el legacy tiene `.223487`,
  `7.449.2`, `047 07745`; se comparan solo los dígitos y se toleran separadores también en los
  extremos), 3) **respaldo** al `registro_numero`/`codigo_notificacion` de siempre. Las fichas
  siguen consultándose por su `codigo_notificacion`.
- **El número físico no es único** (61 defunciones distintas duplicadas/123 filas y 343 planillas
  distintas/695 filas al 29/10/2026): se devuelve el **evento más reciente** y la respuesta trae
  `coincidencias`, `aviso` («Hay N certificados con ese número…») y `candidatos` (fecha y centro)
  para que quien codifica compruebe el papel. **`numero` sigue siendo el `registro_numero`**, que
  es único, así que la confirmación (`/consulta/confirmar/`) no puede caer en otra fila.
- **La respuesta** añade `numero_fisico`, `numero_buscado`, `numero_origen`
  (`fisico`/`registro`), `coincidencias`, `aviso` y `candidatos`.
- **Listados:** `?q=` en `/api/registros/defunciones/`, `/api/registros/nacimientos/` y en la
  bandeja `/api/registros/codificacion/` ya busca también por el número impreso.
- **Frontend `/codificacion`:** el buscador dice «número impreso o de registro», el encabezado
  muestra el nº impreso y el de registro, el aviso de duplicados lista los candidatos con fecha y
  centro, y la tabla de pendientes tiene columna **«Nº impreso»**.
- **Pruebas:** `registros/tests.py::ConsultaPorNumeroFisicoTests` (10) — físico en defunción y
  nacimiento, respaldo al legacy, separadores, duplicados (aviso + candidatos + más reciente),
  fuera de alcance, confirmación por número impreso, listados y ficha. **Suite backend 324 OK**,
  `npm test` 13 OK, `npm run build` OK.
- **Verificado sobre la BD real (174.095 defunciones):** `5143453` → `LEG-CERT-999473093`;
  `LEG-CERT-999473093` sigue funcionando; `1655448` → 3 coincidencias con aviso; `.223487`,
  `7.449.2` y `047 07745` se encuentran tecleados sin separadores.
- **Queda por decidir (usuario):** si el número impreso pasa a ser la **referencia visible** en las
  tablas de `/nacimientos`, `/defunciones` y despacho (hoy se muestra el `registro_numero`).

### 31.2 El número impreso es la referencia visible (29/10/2026)

Decidido e implementado: en las tablas el «Nº» es el **impreso** (`numero_certificado` /
`numero_planilla`) y el `registro_numero` legacy (**LEG-CERT-…**) queda debajo como referencia
secundaria, en gris y más pequeño. Si el registro no trae número impreso (capturas manuales o
importados antes del backfill de §31) se muestra el de registro, así que **ninguna fila queda vacía**.

- **Utilidad única** `frontend/src/utils/numero.js`: `numeroImpreso`, `numeroRegistro`,
  `numeroVisible` y `tieneAmbosNumeros` (evita repetir el número cuando ambos coinciden).
- **`/nacimientos`** (`CargaNacimientos.jsx`): columna «Nº planilla»; el aviso de borrado y el mensaje
  de alta usan el número impreso.
- **`/defunciones`** (`CargaDefunciones.jsx`): columna «Nº certificado», mismo criterio.
- **`/codificacion`** ya lo mostraba (`Nº impreso`, §31.1) y no cambia.
- **Despacho, Reporte 1 (detalle):** la API agrega **`numero_fisico`** a cada fila y **`numero` sigue
  siendo el de registro** (único e inmutable, el que se usa para cruzar y para las novedades). El
  número impreso viaja **tal cual se tecleó** (`despacho/services.py::numero_impreso`, nuevo: la
  planilla `0072` se muestra `0072`, no `72`; el cruce sigue usando el entero de `numero_fisico`).
  La tabla muestra el impreso con el de registro debajo; el **CSV** gana la columna **«No Registro»**
  y «No Certificado» pasa a llevar el impreso (con respaldo al de registro si falta).
- **No se tocó el contrato del cruce**: `despacho/services.py::numero_en_serie` y las series
  deducidas siguen exactamente igual; esto es solo presentación + una columna informativa.
- **Pruebas:** backend `DespachoReportesTests::test_reporte_certificados_expone_numero_impreso`,
  `::test_reporte_certificados_csv_usa_numero_impreso` y
  `::test_reporte_certificados_conserva_ceros_de_la_planilla` (3), frontend `src/utils/numero.test.js` (5).
  **Suite backend 327 OK**, `npm test` 18 OK, `npm run build` OK.
- **Verificado sobre la BD real:** defunciones con número impreso **173.976** (`LEG-CERT-999473093` →
  `5143453`) y nacimientos **438.852** (`LEG-RN-999761189` → `12327831`): la tabla mostrará el
  número del papel en prácticamente todas las filas.

## 32. [HECHO 13/10/2026] Flujo semanal oficina→casa con dos scripts, y separación de los dos «PASTOR OROPEZA»

Contexto: la transición del sistema legacy al nuevo será **semanal y repetitiva** hasta el corte
controlado. Se definió un flujo de dos pasos, cada uno con su script, para no tener que recordar
qué traer cada vez.

### 32.1 El flujo (opción A: el ETL corre en casa)

| Paso | Dónde | Script | Qué hace |
| --- | --- | --- | --- |
| 1 | **oficina** | `migracion/oficina_refrescar_y_exportar.sh` | Oracle vivo → espejo crudo en PG + `espejo_extra` → `pg_dump` para llevar a casa |
| 2 | **casa** | `migracion/aplicar_dump_oficina.sh` | Toma el dump, refresca el espejo crudo local y **corre el ETL aquí** (aditivo) |

- **Script 1** (opcional `HACER_RESPALDO=1` para exportar el Oracle con `respaldo_total.sh`):
  refresca el espejo con `migracion/actualizar_espejo_pg.sh`, carga `espejo_extra` con
  `migracion/cargar_lara_2019_2020_pg.py` si está el `.xlsx`, y hace `pg_dump -Fc` del app DB
  a `descarga/` con su `SHA256SUMS`. **No corre ETL ni toca la app.**
- **Script 2** (dry-run por defecto, `--ejecutar` aplica): verifica SHA256, restaura el dump en
  la base temporal `sis_salud_db_oficina`, **guarda contra regresión** (si el espejo de la
  oficina trae menos filas que el local en tablas clave, aborta salvo `--forzar`), **reemplaza
  el espejo crudo local** (`sismai`/`inbdlar1`/`historico`; el esquema `legacy` se conserva
  porque no viene del Oracle vivo y el local va por delante), copia `espejo_extra` y corre el
  ETL: `importar_legacy_registros`, `importar_legacy_vigilancia`,
  `recuperar_establecimiento_defuncion --ejecutar`, `asignar_organizacion_legacy --ejecutar`,
  `completar_numero_certificado --ejecutar`, `completar_nacimiento_legacy --ejecutar` y
  `sembrar_registradores_legacy --ejecutar`. Modo rápido `--solo-certificados` (fusiona
  certificados sin tocar el espejo, con `migracion/aplicar_dump_oficina.py`).

**Lista negra (nunca se trae):** la base de distribución geográfica `territorio_apn` (estática,
va en otro dump y se reproduce con `exportar_territorio_pg`); el esquema `legacy`; y nada de la
app (fichas, consolidados, conciliaciones, registradores, despacho, usuarios/perfiles, ASIC,
territorio). Estos se **conservan** en casa; por eso el refresco es aditivo y no un reemplazo.

**Por qué aditivo:** casa tiene tablas que la oficina no, todas **derivadas** o de trabajo
local: fichas (100 % legacy), consolidados ENO/EPI-15 (100 % legacy, `creado_por = 0`),
conciliaciones (auditoría), registradores (sembrado), y sobre todo **124.500 defunciones ya
codificadas** (49.840 pendientes) más la configuración. Un reemplazo las perdería.

### 32.2 Los dos «HOSP. DR. PASTOR OROPEZA» (IVSS/Barquisimeto vs Carora)

No son el mismo centro: el **IVSS está en Barquisimeto (Iribarren)** y el otro en **Carora
(Torres)**. El certificado los distingue en el campo `establecimiento`, pero la organización los
tenía juntos (la oficina en su org 800 y casa en la org 22, con los mismos totales 19.061 def /
110.383 nac). Se **separaron** por `establecimiento`:

| Org | Nombre | Def | Nac |
| --- | --- | --- | --- |
| 22 | HOSP. DR. PASTOR OROPEZA (Carora) | 5.461 | 26.987 |
| 426 | HOSP. DR. PASTOR OROPEZA (IVSS) (Barquisimeto) | 13.600 | 83.396 |

Causa raíz del error original: `asignar_organizacion_legacy.normalizar()` **borra el contenido
entre paréntesis** (`re.sub(r"\([^)]*\)", "", …)`), así que `…OROPEZA (IVSS)` y `…OROPEZA`
colapsaban en una sola organización. **Corregido**: la resolución de centro ahora prioriza el
**nombre exacto** sobre el normalizado, y registra el nombre exacto al crear. Sin esto, cada
refresco volvería a juntarlos.

### 32.3 Hallazgos del refresco

- La oficina trae `espejo_extra.lara_2019_2020` (22.147 filas): la data cruda de defunciones
  Lara 2019-2020 que pasó el **nivel central** (§22.9). Casa no la tenía; el script 2 la trae.
  Casa tiene `ref.eventos_se32` (9.862 filas, derivada) que la oficina no tiene.
- **⚠ El `sismai.RENGLONTELE` de la oficina viene 11.020 filas ATRÁS del de casa**
  (2.663.432 vs 2.674.452); el resto de tablas clave van adelante (CERTIFICADO +119,
  NAC_RNACIDO +144, CERTNACIMIENTO +194, DOCUMENTO +356, CASOS_MMI +6). La guardia del script 2
  lo detecta y no reemplaza el espejo hasta que la oficina refresque de verdad desde el Oracle.
  **Verificar en la oficina** por qué su `RENGLONTELE` quedó corto (posible carga parcial del CSV).

## 33. [HECHO 13/10/2026] El EPI-15 es un consolidado MENSUAL, no semanal

El usuario lo señaló al ver la pantalla: dice «Consolidado semanal EPI-15» y el EPI-15 no es semanal.
Se verificó contra los datos y **tenía razón**: en `vigilancia_consolidadoepi15` el periodo va de **1 a 12**
(12 valores distintos en todos los años completos), mientras que el EPI-12/EPI-14 (`vigilancia_consolidadosemanal`)
llega a **53** (semana epidemiológica). El origen lo confirma: el ETL saca el periodo de
`DOCUMENTO."PERIODO"` filtrando `TIPO = 2` (el EPI-15), y ahí `PERIODO` es el **mes**.

- **Modelo:** `ConsolidadoEpi15.semana` → **`mes`** (`PositiveSmallIntegerField("Mes (1-12)")`), con
  `clean()` de 1 a 12 (antes 1-53), `verbose_name` «Consolidado mensual EPI-15», `ordering` por `-mes` y
  el `UniqueConstraint` `uq_consolidado_epi15` sobre `(organizacion, anio, mes)`. Migración
  `vigilancia/0003_epi15_mensual` (RenameField + AlterField + Remove/AddConstraint + AlterModelOptions),
  aplicada a PostgreSQL: **16.500 consolidados intactos**, la columna pasó de `semana` a `mes`.
- **API:** el filtro del listado/CSV y la clave del resumen pasan de `semana` a **`mes`**
  (`/api/vigilancia/epi15/?anio=&mes=`, `/epi15/exportar/?mes=`, `resumen` devuelve `{"mes": N, ...}`, cabecera
  del CSV `…,anio,mes,…`). El serializer expone `mes`.
- **ETL:** `importar_legacy_vigilancia._epi15/_claves_epi15/_filas_epi15` renombran la variable y validan
  **1-12** (antes 1-53); el docstring aclara que el periodo es el mes y que `TIPO=2`.
- **Frontend** (`/vigilancia/epi15`, `Epi15.jsx`): título «Consolidado mensual EPI-15», descripción
  «consolidados mensuales», filtro **«Mes (1-12, opcional)»** con los 12 meses, columna «Mes» y las celdas
  «Mes N (nombre del mes)» (enero…diciembre), resumen «por mes», «Sin consolidados para este mes». **No se
  tocó el EPI-12/EPI-14**, que sí es semanal (menú `/vigilancia` → «Consolidado semanal»).
- **No cambia la data**: solo el rótulo y el nombre del campo; el `VALOR` 1-12 es el mismo mes que ya estaba.
- Verificado con el cliente de pruebas de Django sobre la BD real: `resumen 2026` devuelve `mes` 1-8,
  `?anio=2026&mes=8` da 165 consolidados y el CSV sale con cabecera `mes`. Suite **263 pruebas OK**,
  `makemigrations --check` sin cambios, `npm test` 13 OK y `npm run build` OK.

## 34. [HECHO 01/12/2026; causa raíz 13/11/2026, §34.2; verificación §34.3] Por qué el sobre al central salía con 4 archivos y no 5

Se ejecutó el reconocimiento de solo lectura `migracion/recon_repllar1.sh` contra `192.168.5.200`
(reporte en `auditoria/recon_repllar1_20261014.txt`) y el diagnóstico
`migracion/diagnostico_certnaci.sql` (`auditoria/diagnostico_certnaci_20261014.txt`). **Hallazgos:**

- **El orquestador NO está en el Linux.** El único cron del servidor es el `exp` del respaldo a las
  13:00 (`/home/respaldo/bin/expbdsismai.bat`). No hay cron/`at`/`init` que lance la fase `repl`, y
  `/home/salud/bin` está vacío. El sobre lo arma **`SistemaTransferencia.exe`** (share
  `\\SRVSIS\Salud\SISMAI\`) desde el **cliente Windows `192.168.5.133`**; los `cr_repli_*.sql`
  escriben sus logs en unidades **`T:\`/`C:\`** de ese Windows (p. ej. `cr_repli.sql` → `T:\routlar1\repllar1.log`,
  `cr_repli_nata.sql` → `C:\sincfich\nata\replla1_nata.log`). Por eso `repllar1.log` no aparece en Linux.
  Guía oficial en el share: `SISMAI/GUIAS/Guia_Transferencia_Y_Sincronizaciones_Win.pdf`.
- **`TEMP.T_*` SÍ se recrearon completos el 06/10/2026 13:20:19-22** (40 tablas; es el estado de la última
  replicación). **Pero falta `TEMP.T_CERTNACI`**: existen `T_MADRNACI` (241), `T_RNACNACI` (241),
  `T_RNACANUL`, `T_CERTMORT`, `T_CAUMMEDI`, `T_EVENTOS`. Se verificó que **ninguna columna** de la lista
  de `T_CERTNACI` falta en `SISMAI.CERTNACIMIENTO` (no es un `ORA-00904`): queda por explicar por qué el
  paso de natalidad no dejó esa tabla (¿el `CREATE` se saltó o falló en el cliente?).
- **Hay DOS colas y la viva es `SISMAI.EVENTOS`, no `EVENTOS_SINC`** (14/10/2026):
  - `SISMAI.EVENTOS` **sí se alimenta a diario**: `CERTIFICADO` 431, `CERTNACIMIENTO` 228, `NAC_MADRE` 228,
    `NAC_RNACIDO` 228, `RENGLONTELE` 6.115, … con fecha **hasta el 2026-10-14 10:57 (hoy)**. Es la que usa
    el **`cr_repli.sql` maestro** (`CREATE TABLE TEMP.T_EVENTOS AS SELECT * FROM SISMAI.EVENTOS WHERE STATUS=0`).
    Su mínimo es **2026-10-06 14:48** → la cola se vació/reconstruyó el 06/10 (tras un repl), lo normal si se
    purga al enviar.
  - `SISMAI.EVENTOS_SINC` es la **cola vieja**: congelada desde el **21/09/2026 09:08** (el DROP+recreate de
    §16), 16.741 filas de solo 3 tablas (`PACIENTE_COND_ESPE`, `PACIENTE_FICHA_EPI`, `REG_VACUNACION`). Es la
    que usaría `cr_repli_nata.sql`, que es la **variante obsoleta** (usa `EVENTOS_SINC`). **No es la que corre.**
  - **Consecuencia:** la captura **sí** está encolando natalidad/mortalidad nueva (en `SISMAI.EVENTOS`);
    el problema no es "no se encola", sino que **no se arma/envía el sobre semanal**.
- `HISTORICO.ERRORES_SINC` **sin filas** → el motor no dejó bitácora del fallo.
- El origen sí tiene datos: **439.942** certificados de nacimiento, **10.400 en 2026** con fecha hasta el
  **2026-10-14**. Se captura todos los días; lo que falta es que viaje.

**Qué falta para que salgan los 5 archivos (trabajo de oficina):**

1. **Ejecutar la fase `repl` que arma `TEMP.T_*`** (desde `SISMAI.EVENTOS`, la cola viva). Hoy `TEMP.T_*`
   existe (creado el 06/10) pero **le falta `T_CERTNACI`** y está desfasado. El `repl` lo lanza el cliente
   Windows (`SistemaTransferencia.exe`) con los `SincFich/*/cr_repli*.sql`; el `exp` de `TEMP` + armado del
   ZIP de 5 es el paso siguiente.
2. **Restaurar el orquestador en el cliente Windows `192.168.5.133`** (RDP 3389 cerrado → habilitarlo o
   ir al equipo): abrir `SistemaTransferencia.exe`, revisar la unidad `T:` (`T:\routlar1\`), el paso `repl`
   y la tarea programada semanal; con la guía oficial `Guia_Transferencia_Y_Sincronizaciones_Win.pdf`.
3. **Reparar `TEMP.T_CERTNACI`**: se verificó que **todas sus columnas existen** en `SISMAI.CERTNACIMIENTO`
   (no es `ORA-00904`), así que el `CREATE` falló por otra razón o el paso no corrió. Correr el `repl` de
   natalidad y **capturar el ORA real** (el cliente no aborta: sigue con el resto de tablas).
4. **Verificar el próximo martes:** ZIP con **5 archivos**, `repllar1.log` presente y con contenido,
   `T_CERTNACI` existente. Si el central no lo recibe, escalar a soporte SIS/Centura.
5. **Backfill del hueco** (si se decide): los eventos nuevos entran a `SISMAI.EVENTOS`; lo anterior al
   06/10 ya no está en la cola. Si hace falta reenviar ese tramo, el candidato preparado es
   `migracion/encolar_natalidad_legacy.sql` (dry-run por defecto, requiere usuario de aplicación/DBA y
   respaldo de la cola), pero hoy **no es el cuello de botella**: la cola viva funciona.

### 34.1 Prueba en la VM con el sistema legacy (11/11/2026): el defecto se reproduce y no es del servidor

Se instaló **Proxmox en otro disco** y se creó una **VM con el sistema legacy** con un **respaldo
actualizado de producción**. En un **computador con Windows 10 de 32 bits instalado desde cero** se
instalaron **desde cero y siguiendo las guías** el **cliente SISMAI** y el **cliente de transferencia**,
y se apuntó al servidor nuevo (la VM); al generar el sobre **salieron 4 archivos de 5, igual que en
producción**. Eso **descarta la VM, el respaldo, el Oracle y una instalación sucia del cliente**: una
máquina limpia con el software recién instalado según la guía se comporta igual, así que el defecto
está en **la versión del paquete/guía de instalación o en un paso que la guía no cubre**, no en el
estado del equipo. **Mañana se revisa a fondo**, incluida la **ejecución de la generación del envío
desde Windows con el proceso monitoreado**, para ver exactamente qué hace el paso `repl` (si lanza
`sqlplus`, con qué script, qué escribe en `T:` y por qué no queda el log). Todo eso se hace **mañana
en la oficina**, que es donde está el acceso al servidor y al cliente.

**Evidencia en los 14 sobres guardados en `enviados/`** (se abrió cada ZIP y se leyó su
`routlar1.log`):

| Sobres | Archivos | `routlar1.log` | Tablas exportadas | `T_CERTNACI` | `repllar1.log` |
| --- | --- | --- | --- | --- | --- |
| 12/11/2025, 15/10/2025, 06/01/2026, 20/01/2026, 24/02/2026, 17/03/2026, 26/05/2026, 30/06/2026, 07/07/2026, **04/08/2026** (10) | **5** | inglés | **83** | **sí** | **24.237 B** |
| **08/09/2026**, **16/09/2026**, **14/10/2026**, **20/10/2026** (4) | **4** | español | **82** | **no** | **falta** |

- **No es que la tabla venga vacía: no viaja.** `exp` exporta también las tablas sin filas
  (`. . exporting table … 0 rows exported`), así que la única forma de que `T_CERTNACI` no aparezca en
  el `.dmp` es que **no exista en `TEMP`**, que es justo lo que confirmó el reconocimiento del 06/10
  (arriba). **Las tablas dependientes sí viajan:** en el sobre del 08/09 van `T_MADRNACI` (277 filas) y
  `T_RNACNACI` (277); en el del 14/10, 197/197; en el del 20/10, 186/186. Es decir, el central recibe
  **madre y recién nacido sin la cabecera del certificado**, huérfanos. El último sobre bueno
  (04/08/2026) llevaba `T_CERTNACI` con **422 filas**.
- **Los dos síntomas nacieron juntos.** El `routlar1.log` **cambió de inglés a español** en ese mismo
  corte, lo que delata que **el cliente Windows (su `NLS_LANG`/instalación) se tocó o reinstaló entre
  el 04/08 y el 08/09/2026**. En el mismo cambio, el paso `repl` dejó de **copiar su log al sobre** y
  dejó de **crear `TEMP.T_CERTNACI`**. No son dos fallos independientes: es un solo cambio de
  orquestador con dos consecuencias.
- **`repllar1.log` es la salida de `sqlplus`, no del `exp`.** Los logs de los sobres buenos cierran con
  el **conteo de cada `TEMP.T_*`** (`T_AUDITORIA` 9.118, `T_CASOSMM` 8, `T_CERTMORT` 398,
  **`T_CERTNACI` 422**, `T_MADRNACI` 422, `T_RNACNACI` 422, …) y traen 83 `Table created.` Es la
  evidencia de que quien lo genera es la fase de replicación, y por eso su ausencia apunta
  directamente a esa fase y no al empaquetado.
- **El cliente no aborta:** `cr_repli.sql` no usa `WHENEVER SQLERROR EXIT`, así que si el `CREATE` de
  una tabla falla sigue con las demás, termina "bien" y el sobre sale incompleto sin avisar. El
  `TEMP.T_*` del 06/10 se recreó (40 tablas), pero **sin `T_CERTNACI`**: el fallo es de una rama, no de
  la fase entera.

**Plan de mañana (oficina), en este orden y empezando por la VM (es desechable):**

1. **Estado de `TEMP` en la VM** (solo lectura):
   `SELECT object_name, created, last_ddl_time FROM all_objects WHERE owner='TEMP' AND object_type='TABLE' ORDER BY object_name;`
   y `SELECT COUNT(*) FROM TEMP.T_CERTNACI;` → debe dar **ORA-00942** (no existe). Confirmar también
   `TEMP.T_EVENTOS` y las colas (`SISMAI.EVENTOS` viva, `EVENTOS_SINC` congelada).
2. **Leer el SQL de natalidad** en el share (`SincFich/*/cr_repli*.sql`, `cr_repli_nata.sql`) y ubicar
   el `CREATE TABLE TEMP.T_CERTNACI AS SELECT … FROM SISMAI.CERTNACIMIENTO …`. Compararlo con la copia
   que corresponda al sobre del **04/08/2026** (el último bueno) para ver qué se cambió.
3. **Correr ese `repl` a mano en la VM** con `sqlplus` y **capturar el ORA real** (añadiendo
   `WHENEVER SQLERROR EXIT SQL.SQLCODE` en la prueba, no en producción). Como ya se verificó que
   **ninguna columna** de la lista falta en `SISMAI.CERTNACIMIENTO` (§34), la sospecha se desplaza a
   permisos, `TABLESPACE`, una tabla/índice preexistente o una sentencia que se saltó.
4. **Rehacer el `exp` de `TEMP`** en la VM y comprobar que `routlar1.log` vuelve a listar **83 tablas**
   con `T_CERTNACI` y sus filas. Después, generar el sobre desde el Windows contra la VM y contar
   **5 archivos**.
5. **En el cliente Windows (el de la oficina y el Windows 10 de 32 bits de la prueba):** buscar
   `T:\routlar1\repllar1.log` y `C:\sincfich\nata\replla1_nata.log`, revisar el `.bat`/tarea
   programada que arma el ZIP (¿sigue redirigiendo la salida y copiándola?, ¿qué unidad `T:` mapea?)
   y contrastarlo con la guía `SISMAI/GUIAS/Guia_Transferencia_Y_Sincronizaciones_Win.pdf`. Es el
   único sitio donde puede estar la copia del log que falta.
6. **Monitorear la generación del sobre desde Windows** (lo que se hará mañana): lanzar
   `SistemaTransferencia.exe` con **Process Monitor** (`procmon`, filtrado por el proceso y por
   `T:\routlar1\`) y/o desde una consola, y observar **si invoca `sqlplus`/`sqlplusw`, qué `.sql`
   abre, si se crea `repllar1.log` y qué código de salida recibe**. Repetir contra la VM y contra
   producción: la diferencia entre ambas dice si el paso `repl` no corre, corre y falla, o corre y su
   salida no se copia al ZIP. Revisar también el visor de eventos de Windows y la tarea programada.
7. **Reconocimiento de solo lectura contra producción** (sin tocar nada):
   `./migracion/recon_repllar1.sh` + `migracion/diagnostico_certnaci.sql`; comparar `LAST_DDL_TIME`,
   la lista de `TEMP.T_*` y el pulso de la cola viva.

**Criterio de aceptación:** sobre con **5 archivos**, `repllar1.log` no vacío y cerrando con los
conteos, `T_CERTNACI` presente en `TEMP` y en `routlar1.log` (83 tablas) con filas, y el `.dmp`
importable con `imp SHOW=Y`. **Nada de esto se aplica en producción hasta reproducirlo en la VM.**

> La ruta de SISV (`migracion/generar_ctl_sqlldr.py` + `cargar_temp_sqlldr.sh`) ya produce un
> `repllar1.log` real y un `TEMP` completo, pero es para **su** sobre (CSV → `sqlldr` → `exp`), no
> arregla el del legacy. Sirve como prueba de que el quinto archivo es solo la salida de `sqlplus`.

**Datos por confirmar del usuario (mañana):** nombres exactos de los 4 archivos que salieron en la
prueba de la VM (¿son `routlar1.dmp`, `routlar1.log`, `bloqlar1.log`, `copyhistlar1.log`?), si la VM es
accesible desde la oficina y si `SistemaTransferencia.exe` mostró algún error (hasta ahora no aborta ni
avisa).

**Repetir tras la actualización del servidor** (mismo reconocimiento, solo lectura):
`./migracion/recon_repllar1.sh` y `diagnostico_certnaci.sql`; comparar `LAST_DDL_TIME` de `TEMP.T_*`,
si aparece `T_CERTNACI`, y el pulso de la cola viva `SISMAI.EVENTOS` (debe crecer a diario con
`CERTIFICADO`/`CERTNACIMIENTO`).

### 34.2 [CAUSA RAÍZ IDENTIFICADA 13/11/2026] Dos erratas en los scripts del cliente: `IDOLD` por `ID_OLD` y `SPOOL T:/…`

**Confirmado por el usuario en la oficina (13/11/2026).** El sobre sale con 4 archivos y sin
`T_CERTNACI` por **dos defectos de escritura en los `.sql` de la fase `repl`** que corre el cliente
Windows, no por la VM, el respaldo, el Oracle ni el empaquetado:

| Script | Dice hoy | Debe decir | Consecuencia del error |
| --- | --- | --- | --- |
| `cr_repli.sql` (maestro) y `cr_nacimi.sql` (natalidad) | `IDOLD` | **`ID_OLD`** | `ORA-00904: "IDOLD": invalid identifier` en el `CREATE TABLE TEMP.T_CERTNACI AS SELECT … FROM SISMAI.CERTNACIMIENTO`. El cliente **no aborta** (no hay `WHENEVER SQLERROR EXIT`), sigue con las otras 82 tablas y deja el sobre incompleto. |
| ambos | `SPOOL T:/rout<id>` | **`C:\RoutLar1\…`** | La unidad `T:` no existe en el cliente. `SPOOL` falla con `SP2-0606: Cannot create SPOOL file` — **no es error SQL**, así que tampoco aborta: `repllar1.log` nunca se escribe y por eso el sobre viaja con 4 archivos. |

**Por qué esto cierra §34 y §34.1 (y por qué la verificación anterior no lo vio):**

- La revisión del §34 comprobó que **todas las columnas de la lista existen** en
  `SISMAI.CERTNACIMIENTO`, y es cierto: `ID_OLD` **sí** está (`backend/legacy/models_legacy.py`,
  `Certnacimiento.id_old` → `db_column='ID_OLD'`). El `ORA-00904` no venía de una columna de la lista
  sino **del nombre mal escrito en el `WHERE`/`SELECT`**, que esa comprobación no cubría. De ahí la
  sospecha errada de «permisos, `TABLESPACE` o sentencia saltada» de §34.1 paso 3.
  Comprobado en el espejo (`sis_postgres_dev`): `sismai.CERTNACIMIENTO` tiene **`ID_OLD`** y
  **`ANNO_IDOLD`**, y **ninguna** columna llamada `IDOLD` existe en el esquema `sismai`.
- **Los dos síntomas nacieron juntos el 08/09/2026** (§34.1): el cliente se reinstaló/actualizó con
  estos `.sql` ya tocados, y de una sola edición salieron las dos consecuencias — la rama de
  natalidad no crea la cabecera (`T_CERTNACI`) y la fase `repl` no deja su log (`repllar1.log`).
- **`T_MADRNACI`/`T_RNACNACI` sí viajan** porque su `CREATE` no depende de la columna mal escrita:
  madre y recién nacido llegan huérfanos, sin cabecera del certificado, exactamente lo observado.

**Arreglo (oficina, primero en la VM):**

1. Localizar **todos** los `.sql` de la fase `repl` que usen la variable —el `cr_repli.sql` maestro,
   `cr_nacimi.sql`/`cr_repli_nata.sql` y cualquier copia en `SincFich\*\`— y sustituir
   `IDOLD` → `ID_OLD`. **Cuidado: `ANNO_IDOLD` es una columna real que lleva la «O» pegada; no se
   toca.** Conviene buscar `IDOLD` y revisar cada aparición a mano, o con Git Bash en el cliente:
   ```bash
   grep -rn "IDOLD" /c/ruta/al/SincFich /c/ruta/al/RoutLar1
   sed -i 's/\bIDOLD\b/ID_OLD/g' archivo.sql   # solo tras revisar el diff
   ```
2. Sustituir la ruta del `SPOOL`: `T:/rout<id>` → `C:\RoutLar1\routlar1_<id>.log` (o el nombre que
   use el `.bat` para recogerlo). **Crear `C:\RoutLar1\`** y dar permiso de escritura al usuario que
   corre la tarea programada; si el `.bat` copia el log al ZIP desde `T:`, corregir también esa ruta.
3. **Recomendado** (no obligatorio para el envío): añadir `WHENEVER SQLERROR EXIT SQL.SQLCODE` al
   inicio de cada `CREATE`, para que un fallo de una rama **no se pierda en silencio** otra vez. Si el
   `.bat` captura el código de salida, que avise.
4. Repetir el `repl` en la VM y verificar antes de tocar producción:
   `SELECT COUNT(*) FROM TEMP.T_CERTNACI;` (deja de dar `ORA-00942`), `TEMP.T_CERTNACI` en
   `routlar1.log` (**83 tablas**) y `repllar1.log` creado y cerrando con los conteos de cada `T_*`.
5. Generar el sobre desde Windows y contar **5 archivos**. Criterio de aceptación de §34.1 sin cambios.

> Los `.sql` **no viven en este repositorio** (están en el share `\\SRVSIS\Salud\SISMAI\` y en el
> disco del cliente), así que no hay cambio de código que commitear: la corrección es en el cliente.
> Una copia corregida quedó versionada en `migracion/cliente_windows/` (ver §34.3).

### 34.3 [CERRADO 01/12/2026] Verificación: el sobre sale con 5 archivos y `T_CERTNACI`

**Confirmado por el usuario y verificado en los sobres reales.** El servidor de producción fue
reemplazado por una VM nueva (`sismai-lara`, mismo `192.168.5.200`) y la corrección se aplicó en los
dos lados: los `.sql` del share del servidor y el equipo Windows desde donde corre
`SistemaTransferencia.exe`. La unidad `T:` no existía o estaba bloqueada para escritura; ahora el
`SPOOL` escribe en el disco del Windows (`C:\RoutLar1`) y el log sí se genera.

**Scripts corregidos (servidor):**

- `/home/salud/Aplicaciones/Dbadoc/replica/scripts/cr_repli.sql` — línea 1
  `SPOOL C:\RoutLar1\replLAR1.log;`, `ID_OLD` en línea 129, `CREATE TABLE TEMP.T_CERTNACI` en línea
  127 y **83 `CREATE TABLE`** en total.
- `r_naccer.sql` — usa `ID_OLD` en el `INSERT` y en el `UPDATE`.
- Respaldos de la corrección: `cr_repli.sql.bak_20261113_spool` y
  `r_naccer.sql.bak_20261113_idold`.
- Copia versionada en el repo: `migracion/cliente_windows/` (+ `LEEME.md` con el diff).

**Evidencia en los sobres** (archivados en `/home/informatica/Documentos/puente/`):

| Sobre | Archivos | `T_CERTNACI` | Tablas en `routlar1.dmp` |
|---|---|---|---|
| `routlar1_10112026_1541.ZIP` | 4 | no | 82 |
| `routlar1_17112026_1228.ZIP` | **5** | **sí** | **83** |
| `routlar1_24112026_136.ZIP` | **5** | **sí** | **83** |

⚠ El quinto archivo se llama **`replLAR1.log`** (con `LAR1` en mayúsculas), no `repllar1.log`.

**Servidor nuevo (misma estructura, verificado 01/12/2026):** Oracle 10.1.0.3.0, instancia `lar1`;
`SISMAI` 350 tablas, `INBDLAR1` 83, `HISTORICO` 10 y `TEMP` **83** (antes 82: ya está `T_CERTNACI`).
Última réplica: tablas `TEMP` creadas el **24/11 12:37**, ventana de `T_EVENTOS` 17/11 14:26 →
24/11 12:23, con `T_CERTNACI` 353, `T_CERTMORT` 260 y `T_EVENTOS` 9.320. `SISMAI.EVENTOS` sigue
capturando (máximo del 01/12 a las 08:14). El listener solo escucha en `192.168.5.200`: conectar a
`//192.168.5.200:1521/bdlar1` (`localhost` da `ORA-12541`).

**Envío:** los martes se han enviado los sobres; el del **martes 01/12 estaba pendiente** al cierre
de esta verificación (la réplica corre hacia el mediodía; los anteriores salieron ~13:07).

**Lo que NO cambia:** SISV sigue produciendo CSV, no el `.dmp`. Para que SISV empaquete su propio
sobre sigue haciendo falta poder cargar `TEMP` (ver §39.6.7).

## 35. [HECHO 14/10/2026 — informe de calidad] Duplicados, transcripción y caracteres raros en el número real del certificado

Auditoría pedida sobre el **campo real del certificado** de nacimiento y defunción. Reporte completo y
evidencia fila por fila en `auditoria/reporte_certificados_20261014/` (carpeta **ignorada por git**;
el resumen es este §35). Consultas en `reporte_*.sql`, salidas en `reporte_*.txt`, CSVs
`dup_defunciones.csv`, `dup_nacimientos.csv`, `nombres_raros_defunciones.csv`,
`nombres_raros_nacimientos.csv`, `numeros_raros.csv`.

**Antecedente — el campo estaba VACÍO:** en la BD local `numero_certificado` (defunción, ←
`CERTIFICADO.NUMEROMSDS`) y `numero_planilla` (nacimiento, ← `CERTNACIMIENTO.NROPLANILLA`) estaban en
blanco en el **100 %** de las filas (0/174.095 y 0/439.476): el backfill de §31 nunca se había corrido
aquí. **Se ejecutó `manage.py completar_numero_certificado --ejecutar`** (acción 5 pendiente):
**174.095 defunciones** y **439.046 nacimientos** ya tienen su número físico; quedan **430 nacimientos**
sin número recuperable (el espejo no lo trae). *Repetir en la oficina tras el próximo refresco del
espejo, igual que el resto del flujo de §32.*

**1. Duplicados por el número real.**

| Tabla | Total | Con número | Distintos | Nº repetidos | Filas excedentes | Mismo año |
| --- | --- | --- | --- | --- | --- | --- |
| Defunciones | 174.095 | 174.095 | 174.033 | **61** | 62 | 56 |
| Nacimientos | 439.476 | 439.046 | 438.694 | **343** | 352 | 337 |

- Defunciones: casi todos de **2009** (algunos 2010-2011), mismo centro. El nº `1655448` aparece en
  **3 certificados de personas distintas**; `1416389` en dos neonatos distintos con la misma fecha;
  `1650803` en **2 establecimientos**.
- Nacimientos: concentrados en **2009 (124) y 2010 (200)**, mismo centro (`2548223`, `3367012`,
  `4058419` se repiten 3 veces).
- No es fallo de SISV: **el número físico no era único en el legacy** (se reutilizaba).

**2. Errores de transcripción en nombres/apellidos** (el legacy los tecleó a mano sin validación):

- **Dígitos incrustados en letras** (~50 en nacimientos): `0CTAVIA`, `C0LMENAREZ`, `3PERAZA`,
  `DIAZ MOZ0`, `RI8VERO`, `JOSE4`, `BETTY CELEST5E`, `DARGUIN ROJAS3`.
- **Cédula pegada al nombre**: `SANCHEZ ADRIANA JOSEFINA15776495`,
  `LOPEZ VASQUEZ GEDY MARIA 14245310`, `MAYELA COROMOTO MALVACIA 13345765`.
- **Símbolos en lugar de letras**: `SANCHE<` (→SANCHEZ), `COLMENAREZ<`, `YANEZ<`, `GI¡UTIERREZ`
  (→GUTIERREZ), `SA¡INDY`, `OVIEDO KATHERINW¡E`, `MARIANNT¡Y`, `MARLE¨S`, `|CARMEN AMERICA`,
  `JOSLEY JESUS}`.
- **`certificador_nombres` (defunciones, 644 registros)** con datos que no son nombre: `2`, `R2`,
  `MEDICO 2`, `PATOLOGO0`, `RESIDENTE CR6`, `CPT3 LUIS RAMON REYES REYES`, `NO MEDICO(ENFERMERA)`,
  `ESPECIALISTA MEDICINA FAMILIAR(MGi)`, `MEDICO INTEGRAL/UNEFM`.
- **Campos compuestos sin dividir (modelo/ETL)**: en nacimientos `madre_nombres` guarda
  «APELLIDOS, NOMBRES» completo y **`madre_apellidos` está vacío en los 439.476**; igual
  `padre_apellidos` y **`nino_nombres`/`nino_apellidos` (439.476 vacío)**. `padre_nombres` vacío en
  **66.703**; `fallecido_apellidos` vacío en **11** defunciones.

**3. Caracteres raros:** `¡` (10), `<` (6), `¿` (1), `}` (1), `)` (2), `(` (2), `¨` (1), `|` (1),
tabulador (1), todos en nombres de nacimientos (en defunciones, en apellidos). **No hay mojibake**
(`Ã`/`Â`/`�`): el UTF-8 está correcto. Las 4.056 comas de `madre_nombres` son **falso positivo**
(formato «APELLIDOS, NOMBRES»); el «carácter 0» contado 66.703 veces es el **campo vacío**, no un
carácter.

**4. Números de certificado mal formados.**

| Tabla | «Parecen fecha» | Coinciden EXACTO con la fecha del evento | No numéricos |
| --- | --- | --- | --- |
| Defunciones | 30 | **16** | 5 |
| Nacimientos | 819 | 2 | 19 |

- Defunciones: **16 con la fecha del evento escrita en el número** (`16032021` en la del 2021-03-16,
  `08012023`, `05092023`, `24082023`, `09062024`, `25052024`, `03032025`, `05032026`…). No numéricos:
  `.141409`, `.223487`, `11/10/2`, `7.449.2` y **`C85.9` = ¡un código CIE-10 en el campo del número!**.
- Nacimientos: los 819 son casi todos **falso positivo** (planillas de 8 dígitos que empiezan por 0-3);
  solo 2 coinciden con la fecha. No numéricos: `.4061847`, `.766617`, `01-05-60`, `042625.08`,
  `047 07745`, `3.931400`, `3765252º`, `38/73944`, `4004162º`, `421294+9`, `ABRAHAM JESUS`, `H`, `H`,
  `HY`, `Q`, `gh4211897`, `q`, `º3600145`, `º3765445`.

**Conclusión:** todo es dato histórico del **legacy Oracle**, no de SISV (que lo refleja fielmente),
concentrado en **2009-2011**. La mayoría de los «raros» viene de captura manual con teclado hispano/OCR
y sin validación. **Decisión pendiente del usuario:** si se quiere un filtro en la app para detectarlos
y/o corregirlos.

### 35.1 Implementado (14/10/2026): informe + filtro + backfill de los campos compuestos

La decisión del usuario fue **ambos**: un informe/comando y un filtro en las listas, más **corregir los
datos** de los campos compuestos (no los caracteres raros, que son dato del legacy y quedan a revisión
manual).

**Informe y filtro (no destructivo):**

- `manage.py auditar_certificados [--modulo defunciones|nacimientos|todos] [--csv DIR] [--limite N]` —
  **solo lectura**, CSV con BOM. Redacta duplicados por el número real, números no numéricos (marcando
  los que son la fecha del evento) y nombres con dígitos. Corrido aquí: *defunciones* 61 duplicados /
  5 no numéricos / 10 nombres con dígitos; *nacimientos* 343 duplicados / 19 no numéricos / 108 nombres.
- **Filtro `?sospechosos=1`** en `/api/registros/nacimientos/` y `/api/registros/defunciones/`
  (`registros/calidad.py::q_sospechosos`, **portable** PostgreSQL/SQLite — usa `__regex`, el campo vacío
  no cuenta). Casilla «Solo con datos sospechosos» en `/nacimientos` (`CargaNacimientos.jsx`) y
  `/defunciones` (`CargaDefunciones.jsx`).
- El legacy **no tiene el número en el 100 %** de las filas: el informe solo ve las que lo traen.

**Backfill ejecutado aquí (corrige la inversión Nombres/Apellidos y la fecha en blanco):**

- `manage.py dividir_nombres_nacimiento [--ejecutar] [--solo madre|padre|nino] [--limite N]` — separa
  «APELLIDOS + NOMBRES» (el legacy lo guardaba junto) → **439.470 nacimientos** actualizados
  (madre 438.906, padre 372.941, recién nacido 433.410). Heurística
  `registros/services.py::dividir_nombre_compuesto`: con coma es inequívoco (`«APELLIDOS, NOMBRES»`);
  2-3 palabras → 1 apellido; 4 o más → 2 apellidos. **Solo rellena apellidos vacíos**, idempotente,
  nunca borra. ⚠ La división de un nombre de **3 palabras es ambigua** (2 apellidos + 1 nombre vs
  1 apellido + 2 nombres); los de 4+ sí se resuelven bien.
- `manage.py completar_nacimiento_legacy` se extendió con **`fecha_emision`** ←
  `CERTNACIMIENTO."FECHACERTIFICADO"` (se llega por `NAC_RNACIDO."HCERTIFICADO"`). Aquí estaba en blanco
  en el **100 %**: **438.832** recuperadas (ejecutado). Solo campos vacíos e idempotente.
  *(Bug corregido: el filtro del `UPDATE` iba sin el `AND` de enlace; las pruebas no lo detectaban
  porque usan un cursor falso — se validó el SQL contra PostgreSQL real.)*

Pruebas: `registros/tests_calidad.py` (helpers + filtro + comando) y `registros/tests_dividir_nombres.py`
(división + idempotencia). Suite backend **283 OK**.

**Frontend (correcciones de `Por_correir.md`, 14/10/2026):** `/nacimientos` preselecciona Nacionalidad
«Venezolana», Residencia «Venezuela» y Estado «Lara», deduce la nacionalidad del prefijo de la cédula
(V/E/P) y rotula «Sin información» los campos vacíos de la Sección I; en `/registradores` la tabla de
registros civiles muestra **nº de registradores, el vigente y un detalle con los cesantes**; el
**Reporte 1** de `/despacho` pasó a **consolidado por centro** (`?agrupado=1`, con «Ver detalle» y CSV).

### 35.2 Implementado (15/10/2026): el número de certificado en TODO CSV de auditoría + cédula en duplicados

Pedido del usuario: «es importante mostrar el número de certificado, que es lo que el personal usa para
buscar tanto físico como en sistema, para validar y corregir; aplica a **todos** los reportes CSV
generados en auditoría». Dos precisiones: el número físico son `numero_certificado` ← `NUMEROMSDS`
(defunción) y `numero_planilla` ← `NROPLANILLA` (nacimiento), **no** `registro_numero` (`LEG-CERT-{ID}`,
que es la clave interna de Oracle); y el duplicado se verifica por número **y** cédula.

- **`auditar_certificados`**: el CSV de nombres raros (`nombres_raros_*.csv`) **no traía el número** y
  ahora lo trae; los tres reportes por módulo suman la columna `Cedula`:
  - `dup_*.csv` → `Numero,Veces,ID,Registro,Cedula,Persona,Fecha,Centro` (Persona = fallecido, o
    recién nacido y si no la madre). El consolidado consola **separa** los duplicados: el mismo número
    con **la misma cédula** (registro repetido) de los que tienen **cédulas distintas** (número
    reutilizado en personas diferentes). Corrido en la BD real (15/10/2026): defunciones 61 repetidos
    (**15** misma cédula / **39** cédulas distintas / 7 sin cédula); nacimientos 343 (**164 /
    176 / 3**).
  - `numeros_raros_*.csv` → suma `Cedula`.
  - `nombres_raros_*.csv` → encabezado `Numero,ID,Registro,Cedula,Fecha,Centro,*nombres`.
- **`auditoria/exportar_auditoria_mm_mn.py`** (MM/MN): `CAMPOS` ahora incluye `numero_certificado`.
- **`migracion/exportar_certificados_completos.py`** y **`exportar_numeros_certificado.py`** ya traían el
  número; ahora ambos traen **además la cédula explícita de la persona del certificado** para el cruce:
  `exportar_numeros_certificado.py` suma la columna `cedula`; `exportar_certificados_completos.py` suma
  `cedula_real` (defunción ← `CERTIFICADO."CEDULA"`) y `cedula_madre_real` (nacimiento ←
  `sismai.NAC_MADRE."CEDULA"`, por `DISTINCT ON ("HCERTIFICADO")`). Verificado en 2026:
  `cedula_real` = `fallecido_cedula` y `cedula_madre_real` = `madre_cedula` fila por fila.
- Los CSV de `conciliacion` son **agregados** por (año, semana, organización): no llevan un
  número único por diseño.
- ⚠ **Cédula correcta y el aviso de «médicos como madres»:** en nacimientos la cédula/nombre de la madre
  salen de **`NAC_MADRE`** (`madre_cedula`/`madre_nombres`), nunca de `CERTNACIMIENTO."CEDULA"`/
  `"NOMBRES"`. Esa columna del certificado trae al **personal que llenó la planilla** (p. ej.
  `ANIBAL COLMENAREZ` ×1.050, `ANYA PUENTES` ×939; 29.897 cédulas distintas para 371.593 filas), **no
  madres**. Comprobado que `registros_nacimiento.madre_nombres` **no** contiene esos nombres (0
  coincidencias) y que los campos de personal (`certificador_nombres`, `director_establecimiento`,
  `nombre_persona_atendio`) están vacíos en los 439.476 nacimientos. El `ETL` es correcto; el aviso
  aplica a informes manuales que pudieran leer `CERTNACIMIENTO.NOMBRES` creyéndolo la madre.
- Pruebas: `registros/tests_calidad.py::AuditarCertificadosTests` (nuevas
  `test_dup_csv_trae_numero_y_cedula` y `test_nombres_raros_csv_trae_numero`). Suite backend **308 OK**.

## 36. [HECHO 14/10/2026] Deducir los talonarios desde la BD (rango de serie por centro)

Cierra la parte que quedaba abierta del ítem 3 de `Por_correir.md` («se debe poblar la información de
los talonarios según la data registrada en la base de datos… y el rango de la serie (evaluar si es
posible esto)»). **Respuesta: es posible de forma parcial, y se implementó como inferencia revisable,
no como dato automático.**

**Qué se descubrió al mirar los números impresos** (`registros.Defuncion.numero_certificado` ←
`sismai.CERTIFICADO."NUMEROMSDS"` y `Nacimiento.numero_planilla` ← `CERTNACIMIENTO."NROPLANILLA"`,
§31):

- El número es un **serial compartido**, no un consecutivo por centro: el mismo bloque de 1000 lo usan
  decenas de centros (en un bloque típico, 20-45 organizaciones). El bloque es el «libro» y lo retiene
  la **regional** (p. ej. `DES LARA`, org 87) que lo sub-asigna.
- Dentro de un bloque, **cada centro ocupa un sub-rango contiguo** (p. ej. bloque `4860`: Baudilio
  Lara pos. 504-537, Pastor Oropeza 571-650, PASTOR OROPEZA (IVSS) 652-700, Manuel Felipe Ponte
  720-934). Ahí sí hay estructura explotable.
- Los huecos entre consecutivos de un mismo centro son pequeños (medido en la org 22: el 76 % de los
  huecos es 1; hasta 5 cubre el 92 %). Los huecos grandes separan asignaciones distintas.
- ⚠ Los años de bajo volumen (2019-2026, §20) dejan series **pequeñas y fragmentadas** (3-18 usados);
  en años de alto volumen (2009-2018) las series son más grandes y limpias. La inferencia es mejor
  cuanto más certificados hay.

**Cómo se deduce** (`despacho/services.py::series_deducidas`):

1. Solo participan los certificados con **número impreso** (`numero_fisico`); el sufijo de
   `registro_numero` (`LEG-CERT-<PK de Oracle>`) **no** se usa, ensuciaría la deducción.
2. Por **centro**, se ordenan los números y se parten en corridas donde el hueco entre consecutivos
   ≤ `tolerancia` (def. 10). Cada corrida es una **serie candidata** `[min, max]`.
3. Se descartan las series con menos de `min_usados` (def. 3) o con **densidad** (usados/extensión) por
   debajo de `densidad_minima` (def. 0,5): un rango salpicado es ruido de captura histórica, no un
   talonario. (Con densidad 0 salen todas, para inspección.)
4. El **centro** (el «centro médico a quien se le asigna el talonario») queda explícito en cada
   candidata y en el `Talonario` que se cree de ella.

**Superficie añadida:**

- `GET /api/despacho/reportes/series-deducidas/?tipo=&centro=&anio=&tolerancia=&min_usados=&densidad=&redondeo=`
  (`formato=csv` con BOM). Devuelve `centro_id`, `centro`, `serie_desde/hasta`, `usados`, `extension`,
  `densidad`, `serie_desde/hasta_observada`, `densidad_observada`, `redondeado`, `fecha_desde/hasta` y `ya_registrado` (cierto
  si un talonario ya cubre el rango). Respeta el alcance (`alcance_registros`) y **solo lee**: no crea
  nada. Toda la BD en ~4 s (usa `values_list`; con instancias de modelo tardaba ~50 s, y consultar
  `exists()` por candidata ~32 s).
- `manage.py deducir_talonarios [--ejecutar] [--tipo todos|NACIMIENTO|DEFUNCION] [--centro] [--anio]
  [--tolerancia] [--min-usados] [--densidad] [--redondeo] [--responsable-recibe] [--responsable-entrega]`
  — **dry-run por defecto**; con `--ejecutar` crea los `Talonario` (serie = min-max observado,
  `fecha_entrega` = fecha del certificado más antiguo de la corrida —cota superior—, `observaciones`
  deja constancia de que es deducción automática) y **omite** las series ya cubiertas (reejecutable).
- Frontend `/despacho` (`Despacho.jsx`): sección «Deducir talonarios desde la base de datos» con
  filtros (tipo, año —por defecto el año en curso—, hueco, densidad, redondeo), tabla de series
  propuestas (marca «redondeado (a–b)» cuando el rango se estiró) y, si
  el usuario puede despachar, botón «Registrar talonario» por fila (pide el responsable que recibe).

**Redondeo al corte de decena (`redondeo=0..9` / `--redondeo`, opt-in, apagado por defecto):** las
asignaciones de libro se reparten en **decenas** —los sub-rangos van de «múltiplo de 10 + 1» a
«múltiplo de 10» (`601–650`, `81–100`, `101–500`)—, así que el rango *observado* suele quedarse corto
por arriba (el centro no agotó su talonario). Con `redondeo=N` cada extremo se estira hacia ese corte
como máximo `N` números y **nunca** sobre un número que ya sepamos usado (por otro centro o por otra
corrida): si el corte pertenece al vecino, el estirón se cancela (`_redondear_extremos`). El filtro de
densidad sigue midiéndose sobre el **observado** (para que redondear no descarte series); la
`extension`/`densidad` informadas son las del rango ya redondeado, y las observadas viajan aparte
(`serie_desde/hasta_observada`, `densidad_observada`). Criterio medido en la BD real: en nacimientos el **50 %** de los topes de sub-rango caen en múltiplo de
10 (10 % sería azar puro) y en defunciones el 26 %. Con `redondeo=5` se redondean **1.206 de 8.302**
series de nacimientos (14 %) y **728 de 3.616** de defunciones (20 %), ampliando el rango total en
+2.737 y +1.485 certificados: una corrección **conservadora**, no un inflado.

**Fuente confirmada con el usuario (14/10/2026):** el número impreso que la oficina anota en el
certificado se corresponde con estas dos columnas, así que la deducción va sobre el campo correcto:
defunciones → `sismai."CERTIFICADO"."NUMEROMSDS"` (7 dígitos, **100 %** lleno; p. ej. `2224295`) =
`Defuncion.numero_certificado`; nacimientos → `sismai."CERTNACIMIENTO"."NROPLANILLA"` (7 dígitos,
**99,9 %**; p. ej. `5643010`) = `Nacimiento.numero_planilla`. **No** se usan, y conviene no confundirlos:
`CONSECUTIVO` (formato `000013-1032867`) es un **serial global único** —173.976/173.976 distintos en
defunciones y 439.596/439.596 en nacimientos, con el mismo prefijo usado a la vez por decenas de
establecimientos— o sea el **lote de imprenta**, no el libro del centro, así que **no** sirve para series
por centro; `NUMEROPERMISO` («Nº Permiso» del EV-14) solo está lleno en el **20 %**; `NUMEROPARTIDA` en
el 5 %; `TOMO`/`FOLIO`/`LIBRO` vacíos. En el EV-14 lo único «MPPS» es la **matrícula MPPS del médico**
(`matricula_mpps`), que no es un número de certificado. El espejo **no** tiene columnas llamadas
literalmente `MPPS` ni `NUMNAC` (son los rótulos de la oficina).

**Caveats:** es una **inferencia**, no un dato del legacy (que nunca guardó el despacho). El rango
deducido es el **observado** (lo que el centro efectivamente usó): si un centro usó solo parte de su
asignación, la serie sale corta; los huecos internos aparecerán luego como «sin asignar» en el
`resumen` del talonario. Por eso la creación es **opt-in** (dry-run / clic por fila) y no se
autopuebla. Ejemplo de esta casa (dry-run): 8.302 series NACIMIENTO + 3.616 DEFUNCION en todo el
histórico; 302 de defunciones en 2015.

Pruebas: `despacho/tests.py::DespachoSeriesDeducidasTests` (11: detección por número físico, se ignora
el `registro_numero`, filtro por densidad, separación por huecos, alcance, fuera de alcance, ya
registrado, nacimientos por `numero_planilla`, CSV con BOM, comando dry-run y `--ejecutar`) y
`DespachoRedondeoSeriesTests` (7: apagado por defecto, estirón al corte de decena, margen corto no
estira, no pisa números del vecino, el filtro de densidad usa el rango observado, el comando crea el
talonario redondeado y el CSV trae el observado).
Suite backend **301 OK**.


## 37. [HECHO 14/10/2026] El alta de talonario no pedía el centro (superusuario sin organización) y el catálogo de registradores se amplía con los jefes civiles

Dos reclamos del usuario, con la misma raíz que `§24.2`: **lo que no está en el legacy no
existe, y la interfaz no debe callarlo.**

### 37.1 «En *Registrar entrega de talonario* no está pidiendo el centro médico»

El campo del centro **sí estaba implementado** (`despacho/views.py`: el POST sin `centro` devuelve
400 «Debe indicar el centro de salud al que se asigna el talonario»), pero el formulario no lo
mostraba para el usuario con el que se probó: **`admin` es superusuario y no tiene organización**.

- `CentroSelector.jsx` calculaba `esMulticentro = ["REGIONAL","GOBERNACION","MINISTERIO"].includes(org?.nivel)`
  y luego `if (!esMulticentro || !org) return null`: con `organizacion = null` (superusuario) el
  selector **desaparecía**, y el POST fallaba con un 400 que el usuario no podía resolver.
- Igual pasaba con `esMulticentro` de `Despacho.jsx` (también gobernaba el filtro de centro de los
  reportes) y, por el mismo componente, en `/nacimientos`, `/defunciones` y `/vigilancia/fichas`.
- **Corrección:** sin organización se trata como **multicentro** (ve todos los centros, igual que
  ya hacía `Vigilancia.jsx` para el caso `!orgUsuario`): en `CentroSelector.jsx` y en `Despacho.jsx`
  `esMulticentro = !org || [REGIONAL, GOBERNACION, MINISTERIO].includes(org.nivel)`. En esta base son
  **421 centros** los que aparecen en el selector del superusuario.
- Prueba que fija el contrato del backend:
  `despacho/tests.py::DespachoTalonarioTests::test_superusuario_sin_organizacion_debe_elegir_centro`
  (400 sin `centro`, 201 con él).
- **⚠ El backend corría con `--noreload`**: los cambios de Python no se ven hasta reiniciar
  (`pkill -f "runserver 0.0.0.0:8001"` + relanzar); el frontend sí recarga solo (Vite).

### 37.2 «En Registradores Civiles no se ven los cambios»

Los cambios **estaban en el código y se servían** (el módulo servido por Vite traía
`Ver registradores`, `En funciones`, `Cesantes (historial)`), pero la base tenía
**0 registros civiles y 0 designaciones** con **3.857 registradores**: la tabla que agrupa por
oficina no tenía ni una fila y el componente, con `registros.length === 0`, ocultaba la tabla entera.
Y las oficinas **no se pueden sacar del legacy**: no existe ninguna columna con la oficina de
registro civil (buscado en `sismai`/`inbdlar1`/`historico`/`legacy`: ni juzgado, ni notaría, ni
municipio de la oficina; solo la **persona** que firmaba).

Lo que sí había, y no se había usado, es el **jefe civil de los nacimientos**:
`sismai.CERTNACIMIENTO.JEFECIVIL`/`JEFECIVILCI` (+ `FECHAREGCIVIL`): **110.848 filas, 1.572 nombres,
400 cédulas**. Se amplió el comando con `--origen`:

| `--origen` | Fuente | Filas | Resultado |
| --- | --- | --- | --- |
| `defunciones` (defecto) | `CERTIFICADO.NOMREGISTRADOR`/`CIREGISTRADOR`/`NACREGISTRADOR` | 167.447 | 3.857 (02/10/2026) |
| `nacimientos` | `CERTNACIMIENTO.JEFECIVIL`/`JEFECIVILCI`/`FECHAREGCIVIL` | 110.848 | **233 nuevos** (166 cédulas ya estaban) |

- **Ejecutado:** el catálogo pasa de 3.857 a **4.090** registradores. Descartados: 31.912 sin cédula
  y 1 con cédula inválida (`<5` dígitos, constante `MIN_DIGITOS_CEDULA`).
- La deduplicación es **por cédula sola** (no por `(nacionalidad, cédula)`): el legacy de nacimientos
  no guarda la nacionalidad del jefe civil, así que una misma persona con `V` en un lado y `E` en el
  otro no debe duplicarse.
- **Periodo observado (migración `registradores/0003`):** dos campos nuevos, `firmo_desde`/`firmo_hasta`,
  con la primera y última fecha en que esa persona aparece firmando (`FECHAREGCIVIL`). **No es una
  designación**: es lo único que el legacy dice de su vigencia, y sirve para fechar la designación a
  mano. `consolidar_registradores` acepta ahora filas de 4 elementos `(nac, cédula, nombre, fecha)` y
  los 3 antiguos siguen funcionando. La tabla de `/registradores` muestra la columna «Firmó entre».
- **La oficina sigue sin existir**: el comando **no** inventa `RegistroCivil` ni `DesignacionRegistrador`.
  En su lugar la página explica el vacío (`aviso aviso-info` con el conteo real de registradores y
  designaciones) y dice cómo cargarlos. **Pendiente real del usuario:** enviar el requerimiento y
  entregar la lista oficial de registros civiles para importarla; ahí sí se podrán crear también las
  designaciones.
  - **Requerimiento (15/10/2026):** `docs/requerimiento-registros-civiles.md` — por qué se pide, las
    columnas exactas de las 3 hojas, reglas de llenado, qué se hará con la lista (§5, el contrato del
    importador futuro) y el **mensaje listo para enviar** (§8). Plantilla para la oficina:
    `docs/plantillas/registros_civiles_plantilla.xlsx` (hojas `Instrucciones`, `1-Registros civiles`,
    `2-Registradores`, `3-Designaciones`, con listas desplegables de nacionalidad/cargo/Sí-No),
    regenerable con `./.venv/bin/python migracion/plantilla_registros_civiles.py` (solo librería
    estándar; validada abriéndola con LibreOffice). Alcance esperado: **9 municipios / 57 parroquias**
    de Lara → ≈57 oficinas como mínimo.
- **Calidad del dato heredado:** entre las cédulas que se descartan y las que entran hay basura
  típica del legacy (cédulas que en realidad son fechas: `09072017`, `01052024`; y erratas que crean
  la misma persona dos veces: `V-1004584` / `V-10044584`). Se conserva tal cual (editable a mano);
  una pasada de calidad sobre este catálogo, al estilo de `registros/calidad.py` (§35), queda como
  pendiente.

Pruebas: `registradores/tests.py` pasa a **26** (periodo observado en la consolidación, cédulas
inválidas, `--origen nacimientos` sin espejo y exposición del periodo en la API).
Suite backend **306 OK**; `npm test` 13 OK; `npm run build` OK.




## 38. [HECHO 20/10/2026] El sobre al central: SISV reproduce el contrato del `routlar1` (validado contra dos sobres reales)

La pregunta de fondo era si **SISV puede sustituir el `exp` del legado** sin romper lo que el
central espera recibir. Para responderla no se leyó documentación: se tomaron los **dos sobres
ya enviados** (14/10 y 20/10/2026), se importaron sus `.dmp` en un Oracle local y se compararon,
tabla por tabla y campo por campo, contra lo que genera
`manage.py exportar_rutalara --eventos <cola>`.

### 38.1 Método (reproducible)

1. **`migracion/simulacion/preparar_entorno_validacion.sh <ZIP> <ESQUEMA>`** — importa el
   `routlar1.dmp` del sobre real en un esquema `ENVxx` del Oracle local `sis_oracle_legacy`
   (puerto 1529, `imp` clásico `INDEXES=N CONSTRAINTS=N GRANTS=N IGNORE=Y`), y extrae a
   `/tmp/opencode/` los tres artefactos que consume el validador: `ids_<env>.csv` (IDs de cada
   `T_*` del dmp), `cols_<env>.csv` (columnas del dmp) y `manifiesto_<env>.txt` (el `T_EVENTOS`
   del sobre, que **es el manifiesto exacto** de lo que viajó). Carga además el manifiesto como
   `simulacion.eventos_<env>` en PostgreSQL.
2. **`manage.py exportar_rutalara --eventos simulacion.eventos_<env> --salida … [--comparar <ZIP>]`**
   — genera el sobre equivalente desde el espejo local `sismai.*`.
3. **`migracion/simulacion/validar_sobre.py <env>`** — valida los dos ejes duros: la **regla de
   selección** (IDs que viajan) y la **estructura de columnas** (nombre y orden).
4. **`migracion/simulacion/extraer_contenido_iso.py` + `comparar_contenido.py`** — comparación de
   **contenido campo a campo** en las filas presentes en ambos lados, con clasificación de
   diferencias (frescura del espejo vs. bug).

### 38.2 Resultado

| Eje | Resultado |
| --- | --- |
| **Regla de selección** (IDs que viajan) | **EQUIVALENTE**: 22/22 tablas event-driven con **0 diferencias de IDs** en ambos sobres. La regla queda confirmada: viaja el **estado consolidado actual** de cada fila cuyo **último evento en la ventana es INSERT(1)/UPDATE(2)**; las de DELETE(3) no viajan. El `T_EVENTOS` del `.dmp` es el manifiesto exacto. |
| **Estructura de columnas** | **81/82 exactas** (nombre + orden). Solo queda `T_CERTNACI`, que el sobre real **no trae** (defecto del legado, §34). |
| **Contenido campo a campo** | ENV14: 31 filas comparables; ENV20: 16 filas comparables. En ambos **0 discrepancias de lógica** (42 y 20 diferencias de campo respectivamente), todas trazables a **frescura del espejo** (filas tocadas tras el congelamiento del 02/10) o a **artefactos de formato** (fechas `DATE` con/sin hora). |
| **Conteos por tabla** | Las diferencias de conteo se explican **enteras** por el espejo congelado al 02/10 contra ventanas del 06/10→20/10. Verificado: todas las tablas fuente existen en el espejo y los IDs que faltan son capturas posteriores al 02/10. |

### 38.3 Lo que se corrigió en el camino

- **`rutarala_spec.json` estaba desactualizado** respecto al sobre real (no al revés: el espejo
  `sismai.*` **sí** tenía las columnas). Se agregaron las que faltaban, en su posición real:
  - `T_CERTMORT`: `VALSEXO`, `VALCAUSABASICA` (posiciones 97-98).
  - `T_RCASOSMM`: `NUM_PARTOS`, `HIJOS_NACVIVOS`, `HIJOS_NACMUERTOS`, `HIJOS_NACABORTOS` (15-18).
  - `T_SEGDIABE`: `EVALUACION2` (36) y, de paso, se corrigió el orden `USUARIO`/`FLUORO`
    (el real es `… HCARGO, USUARIO, FECHAOPERACION, FLUORO, EVALUACION, HESPECIALIDAD, EVALUACION2`).
- **`exportar_rutalara.py --comparar` estaba roto**: su parser solo entendía el log de `exp` en
  inglés (`exporting table` / `rows exported`) y la oficina ahora lo emite en español
  (`exportando la tabla` / `filas exportadas`). Ahora acepta ambos.

### 38.4 Limitaciones conocidas (no son fallos de SISV)

- **`T_AUDITORIA`**: el sobre real la viaja **completa** (9.969 / 7.844 filas), pero **no es
  event-driven** y `sismai` local no tiene tabla `AUDITORIA` → SISV genera 0 (ya documentado, §16).
- **`T_CERTNACI`**: SISV selecciona los IDs de `CERTNACIMIENTO`, pero el sobre real **no incluye**
  esa tabla (defecto del legado de 4 archivos, §34).
- **`USUARIO` vacío en `RENGLONTELE`/`RENGLON_EPI15`**: verificado contra el **origen** (ENV14):
  también es 100 % nulo allí. Es del legacy, no de la tubería.
- **Conteos**: solo se igualarán cuando el espejo local esté refrescado con el flujo semanal (§32).

### 38.5 Conclusión

**SISV reproduce el contrato del sobre**: misma regla de selección (IDs exactos), misma estructura
de columnas y mismo contenido. Las únicas diferencias son de **frescura de datos** (espejo local
congelado) y dos huecos conocidos del propio legado. Con el espejo refrescado (§32/§37) la
comparación de conteos debe quedar en cero; **ese es el último paso antes de plantear retirar el
`exp` del legado.**

Herramientas nuevas (reutilizables, en `migracion/simulacion/`): `preparar_entorno_validacion.sh`,
`validar_sobre.py`, `extraer_contenido_iso.py`, `comparar_contenido.py`. Suite backend **308 OK**
(no se tocó ninguna prueba existente; el `spec` es dato, no código).

## 39. [ANÁLISIS 20/10/2026] ¿Puede SISV enviar el sobre al central? — qué falta de verdad es el empaquetado, no el dato

§38 probó que **el dato** de SISV es equivalente al del sobre real (regla de selección, columnas,
contenido). Eso responde «¿exportamos lo correcto?», pero **no** responde «¿podemos enviar?».
Revisado el sobre real pieza por pieza, la respuesta es: **el contenido sí, el empaquetado todavía no.**

### 39.1 El sobre real son 5 archivos (hoy 4: viaja degradado), y casi todos son del motor legacy

De los **14 sobres** en `enviados/` (verificados uno por uno con `unzip -Z1`):

| Archivo | Presente | Qué es | ¿Lo produce SISV? |
| --- | --- | --- | --- |
| `routlar1.dmp` | **14/14** | Volcado binario `exp` clásico (`EXPORT:V10.01.00`, Oracle 10.1.0.3.0), esquema **`TEMP` → usuario `LEGACY`** del central, 82 `T_*`, charset `WE8ISO8859P1`. **Es lo que viaja de verdad.** | **No** (SISV emite CSV de texto) |
| `routlar1.log` | **14/14** | Log del `exp`: lista cada tabla y sus `N filas exportadas`. | Parcial (`_conteos.txt` tiene los conteos, pero no el formato del log) |
| `bloqlar1.log` | **14/14** | Log del bloqueo de tablas (`Sistema modificado.`) durante el export. | **No** (es del motor legacy) |
| `copyhistlar1.log` | **14/14** | Log de la copia al histórico (`N filas actualizadas.` / `Validación terminada.`). | **No** (es del motor legacy) |
| `repllar1.log` | **11/14** | *Spool* de la **fase de replicación**: 83 `CREATE TABLE` + 86 `CREATE INDEX` de `TEMP.T_*` y los conteos finales. Es el paso que arma `TEMP.T_*`. | **No** (lo genera `SistemaTransferencia.exe` en el Windows del legado) |

**Cuáles traen 4 y cuáles 5** (`unzip -Z1` sobre los 14): los **3 sin `repllar1.log`** son
`routlar1_892026_1357` (08/09), `routlar1_14102026_1244` (14/10) y `routlar1_20102026_1327`
(20/10) — justo los posteriores al corte del **08/09**, y los dos últimos son los patrones de §38.
Los otros **11 traen los 5**: el corte coincide exactamente con la desaparición del `repllar1.log`,
lo que confirma que el `exp` sigue corriendo pero la **fase `repl` que arma `TEMP.T_*` no**
(§34: viajan degradados).

### 39.2 Lo que SISV genera hoy

`exportar_rutalara` produce un ZIP con **un CSV de texto por tabla** (`T_EVENTOS.csv` + 82 `T_*.csv`)
y un `_conteos.txt`. Es decir:

- **El dato sí**: las 82 tablas, la misma selección de filas, el mismo manifiesto `T_EVENTOS`.
- **El contenedor no**: no hay `.dmp`, ni `routlar1.log`, ni `bloqlar/copyhistlar/repllar1.log`.

### 39.3 Por qué el `.dmp` es la barrera real

El central **importa** el `.dmp` con `imp` (esquema `TEMP` → `LEGACY`). Un `.dmp` es un formato
**binario propietario de Oracle**: cabecera `EXPORT:V10.01.00`, `FILE=` con `C:\routlar1\routlar1.dmp`
(export corrido en **Windows**), charset `WE8ISO8859P1` y bytes NUL intercalados (~375.900 en el
sobre del 14/10). **No es texto y no se puede «escribir a mano».**

**Pero conviene precisarlo, porque el dato cambió tras inspeccionarlo** (`strings` sobre el `.dmp`
del 14/10): el contenido SQL **sí está en claro** dentro del binario —
**1 `CONNECT` + 82 `CREATE TABLE` + 85 `CREATE INDEX` + 82 `INSERT INTO`**. Es decir, el `exp`
empaqueta en registros binarios el mismo SQL que `imp` ejecutará después. Lo propietario es el
**envoltorio de registros**, no el SQL.

De ahí salen **cuatro** opciones, de más a menos dependiente del legacy:

1. **Oracle intermedio + `exp`** — cargar el contenido SISV en un `TEMP` y correr `exp`. ⚠ **No basta
   con cualquier Oracle**: el `exp` de 10g genera el DDL desde la tabla real, con su
   `PCTFREE/INITRANS/STORAGE(...) TABLESPACE "DATOS2"` e índices `INF_IDnn TABLESPACE "INDICE2"`
   (exactamente lo que se ve en el `.dmp` y en `schema_routlar1.sql`), así que los bytes **no
   coinciden** con los del legacy salvo que se repliquen los almacenamientos. Funciona para el
   `imp` del central (que solo necesita un `.dmp` válido), pero no es «reproducir el sobre».
2. **Envolver el SQL en un `.dmp` propio** — reconstruir el contenedor de registros de `exp`.
   Técnicamente posible (formato observable, SQL documentado) pero **frágil y sin soporte**; solo
   tiene sentido si el central exige el `.dmp` y rechaza un `.sql`. **No recomendado como primera vía.**
3. **Emitir un script `imp`-compatible en texto** — `CONNECT` + `CREATE TABLE` + `INSERT` (lo que el
   `.dmp` ya lleva en claro). `imp` no lo consume, pero `sqlplus` sí: en destino es un
   «cargue el `.sql`» en vez de un `imp`. **Es la vía intermedia razonable** si el central acepta
   ejecutar un script en lugar de un `imp`.
4. **Cambiar el receptor central a un formato abierto (CSV/SQL/JSON)** — SISV ya produce el CSV; hay
   que pactarlo con el central y adaptar el importador de destino. Es la vía limpia a futuro, pero
   **depende de terceros (soporte SIS/Centura)**.

### 39.4 Qué falta, en orden

1. **Decidir el formato de entrega con el central** — §39.3 opción 1 (Oracle intermedio + `exp`),
   3 (script `imp`-compatible desde SISV) o 4 (formato abierto). Sin esta decisión, el resto es
   trabajo perdido: cada vía es un trabajo distinto.
2. **Averiguar si el central usa los logs** (`routlar1.log`, `bloqlar1.log`, `copyhistlar1.log`,
   `repllar1.log`) o solo el `.dmp`. Si solo usa el `.dmp`, los logs son ruido operativo del legacy
   y no hay que reproducirlos. **`repllar1.log` es la bitácora de la replicación** (arma `TEMP.T_*`);
   si el central cambia al modelo SISV, ese paso desaparece por diseño.
3. **Definir el «sobre SISV»**: ZIP con el contenido en el formato acordado + un log equivalente
   (los conteos por tabla ya existen como `_conteos.txt`).
4. **Refrescar el espejo (§32) y repetir §38** para que los conteos cuadren a cero.

### 39.5 Conclusión

- **¿Se puede enviar HOY desde SISV? No, tal cual**: falta reproducir el **contenedor** (`.dmp` +
  logs), no los datos. Y falta también el lado **receptor**: en el repo **no existe ningún importador
  del sobre** (solo `exportar_rutalara`); el `routlar1` lo leímos con `imp` de Oracle, no con código propio.
- **¿El dato es correcto? Sí, probado** (§38): misma selección, mismas columnas, mismo contenido,
  mismo manifiesto `T_EVENTOS`.
- **El bloqueo no es técnico-de-datos, es de contrato de entrega**: el central espera un `.dmp`
  binario. Pero inspeccionado el `.dmp`, **el SQL que contiene está en claro** (82 `CREATE TABLE` +
  85 `CREATE INDEX` + 82 `INSERT INTO`), así que la barrera es el **envoltorio binario**, no el
  contenido. Eso abre la puerta intermedia (§39.3 opción 3: script `imp`-compatible en texto) sin
  necesidad de un Oracle de empaquetado.
- **Trabajo inmediato**: confirmar con el central (1) si el `.dmp` es imprescindible o acepta un
  **script SQL/CSV**, y (2) si usa los 4 logs. Eso decide entre «Oracle intermedio para el `exp`»,
  «script `imp`-compatible desde SISV» o «formato abierto pactado».

### 39.6 [DECISIÓN 04/11/2026] El central exige lo que genera Oracle: la vía es el `exp` de un **Oracle 10g**, y ese Oracle ya existe al lado del legado

**Pregunta del §39.4, punto 1 (¿el `.dmp` es imprescindible?) — respuesta del usuario, 04/11/2026:** el
nivel central **exige que los archivos sean los que genera Oracle**. No es una preferencia: es el
requisito. Y hay un dato de campo que lo confirma por el lado negativo: lleva **casi un mes o más
recibiendo solo los 4 archivos** (los sobres posteriores al 08/09, sin `repllar1.log`, §39.1) y **no
ha respondido ni parece estar revisando**. Es decir:

- **No hay realimentación**: esperar una confirmación escrita del central para decidir el formato es
  esperar indefinidamente. Se diseña para el `.dmp`.
- Pero el silencio **sí tolera** el sobre de 4 archivos: un mes de envíos degradados sin objeción es
  la única evidencia disponible de que los logs no son lo que bloquea (evidencia débil, no
  confirmación: ver §39.6.4).

Eso cierra §39.3 a **una sola vía**: la 1 (**Oracle 10g intermedio + `exp`**). La 3 (script
`imp`-compatible en texto) y la 4 (formato abierto) dejan de ser camino principal; la 2 (reconstruir
el `.dmp` a mano) sigue descartada.

#### 39.6.1 El espejo local **no sirve** para empaquetar (verificado hoy, tres hechos)

| Hecho | Cómo se comprobó (04/11/2026) | Consecuencia |
| --- | --- | --- |
| El `exp` del contenedor `sis_oracle_legacy` (`gvenzl/oracle-xe:11.2.0.2`) es **Release 11.2.0.2.0** | `exp help=y` dentro del contenedor | — |
| Ese `exp` **no acepta** `version=`: `LRM-00101: unknown parameter name 'version'` | `exp … tables=T_NOVER … version=10.1.0` | El `exp` clásico **no tiene** `VERSION` (solo `expdp`); **no hay forma de pedirle un dump 10g** |
| Su `.dmp` sale con cabecera **`EXPORT:V11.02.00`**, mientras el sobre real es **`EXPORT:V10.01.00`** | `strings` sobre un `exp` de prueba (`T_PRUEBA_EXP`, 2 filas) vs `strings` del `routlar1.dmp` de `routlar1_2992026_137.ZIP` | El `imp` 10.1 del central **no lee un export de una release posterior** → un dump del espejo 11.2 **sería rechazado** |

No se pudo probar el rechazo con un `imp` 10.1 real (no hay uno local): se apoya en la cabecera de
versión y en la regla documentada de Oracle de que `imp` no lee exports de releases posteriores.

#### 39.6.2 El Oracle 10g que hace falta **ya está instalado**: el de la oficina

Verificado por SSH de **solo lectura** a `192.168.5.200` (sin tocar datos):

| Comprobación | Resultado |
| --- | --- |
| `exp help=y` / `imp help=y` en `/opt/oracle` | **Release 10.1.0.3.0** — el mismo binario que produce hoy el sobre aceptado (y por tanto `EXPORT:V10.01.00`) |
| Esquema `TEMP` | existe, con **82 tablas `T_%`** — exactamente las 82 que viajan en el `.dmp` |
| Roles de `respaldo` | `CONNECT` + **`EXP_FULL_DATABASE`** + **`IMP_FULL_DATABASE`** → puede `exp owner=TEMP` **sin cuenta DBA** |
| `sqlldr` en ese servidor | **Release 10.1.0.3.0** instalado → hay cómo cargar CSV en `TEMP` |
| Privilegios de `respaldo` sobre `TEMP` | **0** `INSERT` sobre las tablas `TEMP` (82 tablas, 0 concesiones) |

Conclusión: **empaquetar no necesita infraestructura nueva**. Se carga `TEMP` en el servidor de la
oficina (que ya tiene el DDL real, los `TABLESPACE DATOS2/INDICE2` y el `exp` correcto) y se corre
`exp owner=TEMP file=routlar1.dmp log=routlar1.log` — la misma invocación de
`migracion/simulacion/03_generar_paquete.sh`. El dump queda formalmente idéntico al del legacy
**por construcción**, no por imitación.

**Lo único bloqueado ahí es la carga**, y es un tema de permiso, no de técnica: `respaldo` no puede
insertar en `TEMP`. Dos salidas, ambas con autorización explícita de quien administra el servidor:

1. **Mínima y reversible**: un DBA concede `INSERT` sobre las 82 tablas `TEMP` a `respaldo`. No se
   toca estructura ni datos, y la carga y el `exp` quedan bajo la cuenta de solo lectura.
2. Crear un esquema de empaque aparte. ⚠ **No sirve** si el central importa con `FROMUSER=TEMP`
   fijo: el `owner` del dump tiene que ser `TEMP`. Habría que confirmarlo con el central, que no
   responde → **preferir la opción 1**.

La alternativa «Oracle 10.2 XE local» queda como plan B: solo existe el RPM **32-bit 10.2.0.1** de
Oracle, y habría que recrear `DATOS2`/`INDICE2` y los `STORAGE(…)` para que el dump se parezca al
real. Mucho más trabajo para un resultado *parecido*, cuando el servidor de la oficina da uno
*idéntico*.

#### 39.6.3 Lo que falta de verdad: el cargador **SISV → `TEMP`** (no existe)

Es la única pieza nueva. Piezas que ya están:

| Pieza | Dónde |
| --- | --- |
| El contenido (**83 CSV**: los 82 destinos del `spec` —que incluye `T_CERTNACI`, sin tabla en `TEMP`— + `T_EVENTOS.csv`, + `_conteos.txt`) | `manage.py exportar_rutalara` (§38) |
| El DDL de `TEMP` (84 `CREATE TABLE`, remapeado a `USERS` porque es el del espejo) | `migracion/simulacion/00_ddl_temp_04082026.sql` — **en el servidor de la oficina no se usa: `TEMP` ya existe** |
| El `exp` + armado del ZIP | `migracion/simulacion/03_generar_paquete.sh` |
| La comparación contra el sobre real | `migracion/simulacion/` (§38) |

Lo que hay que escribir es un generador de **control files de SQL*Loader** a partir del DDL y de los
CSV de `exportar_rutalara`. Los CSV son **`|`-separados, con fila de cabecera, sin comillas**, NULL
como campo vacío y fechas `AAAA-MM-DD HH:MM:SS`
(`backend/registros/management/commands/exportar_rutalara.py:216`), así que cada `.ctl` es
`FIELDS TERMINATED BY '|' … SKIP=1` + `NULLIF col = BLANKS` para los opcionales, con las columnas
en el orden del CSV. Dos avisos de diseño:

- Un `|` dentro de un texto rompe la carga (no hay escapado en el CSV). Hay que **fallar fuerte** si
  aparece, no cargar torcido.
- Tablas con **solo cabecera** (0 filas) son normales (§38) y deben cargar 0 filas sin error.

**Estado de `TEMP` hoy (verificado, solo lectura):**

- Las 82 tablas están en **`TABLESPACE DATOS2`** (los índices, en `INDICE2`): el dump saldrá con los
  mismos `STORAGE`/`TABLESPACE` que el del legacy.
- **No está vacío**: `TEMP.T_EVENTOS` tiene **10.150 filas** (la última replicación del legacy), así
  que la carga es **`TRUNCATE` + carga**, no un añadido. Es el área de trabajo del legacy: hay que
  hacerlo en una ventana acordada, aunque la fase `repl` lleve rota desde el 08/09 (§34).
- **`T_CERTNACI` no existe en `TEMP`** y el sobre real tampoco la trae (§34): el `routlar1.log` del
  sobre del 29/09 lista **82 tablas** y ninguna es `T_CERTNACI`. El `spec` de SISV sí la emite (82
  destinos + `T_EVENTOS`) ⇒ el cargador **debe saltarla**; si no, el `sqlldr` falla buscando una
  tabla que el legacy nunca tuvo. `T_EVENTOS` sí existe y es el manifiesto: se carga también.

#### 39.6.4 Los 4 logs, y el charset

- `routlar1.log` **sale gratis**: es el log del propio `exp` en el servidor de la oficina.
- `bloqlar1.log`, `copyhistlar1.log` y `repllar1.log` son del **motor legacy**
  (`SistemaTransferencia.exe` + la fase `repl` que arma `TEMP.T_*`). **No se reproducen**: si SISV
  arma `TEMP`, esa fase desaparece por diseño. El sobre actual ya viaja **con 4** desde el 08/09 y el
  central no ha objetado (§39.6, arriba).
- **Charset**: el `.dmp` real sale en **`WE8ISO8859P1`** (lo dice su propio `routlar1.log`:
  «Exportación realizada en el juego de caracteres WE8ISO8859P1»), mientras el `exp` del espejo 11.2
  sale en `AL32UTF8`. En el servidor de la oficina hay que correr el `exp` con
  **`NLS_LANG=AMERICAN_AMERICA.WE8ISO8859P1`**, no con el `AL32UTF8` que usan los scripts de
  migración, para que el dump salga igual que el del legacy.

#### 39.6.5 Qué queda abierto con el central (ya no bloquea el diseño)

1. **¿El `.dmp` es imprescindible?** → **Sí**, por exigencia explícita (§39.6).
2. **¿Usa los 4 logs?** → sin respuesta; la evidencia de un mes con 4 archivos dice que no son el
   filtro. No hay que producirlos.
3. **¿Le importa que los bytes del DDL/`STORAGE` no sean idénticos?** → no aplica por la vía elegida:
   el `exp` corre en el mismo `TEMP` del mismo servidor, así que el DDL es el real.
4. **La prueba definitiva es reenviar un sobre** armado por esta vía. Mientras no haya respuesta, el
   único juez es el propio envío; no hay que esperar permiso para *construirlo*, solo para **escribir
   en `TEMP`** del servidor de la oficina.

**Siguiente paso concreto** (sin tocar producción): escribir el generador de `.ctl` + el script de
carga y validarlo **en frío** contra el DDL real y contra los CSV del último `exportar_rutalara`
(que las columnas y los tipos cuadren, que las tablas vacías den 0 filas). Después, pedir la
autorización mínima del §39.6.2 opción 1 y hacer **un** envío de prueba.

#### 39.6.6 [HECHO 11/11/2026] El cargador SISV → TEMP ya existe, y el `|` en texto quedó saneado

Cerrado el «siguiente paso concreto» de §39.6.5 (escribir el generador de `.ctl` + el script de carga
y validarlo en frío). Se construyó y se validó contra los CSV reales del `exportar_rutalara` local:

- **`migracion/generar_ctl_sqlldr.py`** — genera un `.ctl` por cada CSV (**82**: todas las `T_*` menos
  `T_CERTNACI` + `T_EVENTOS`), leyendo el DDL real (`00_ddl_temp_04082026.sql`) y el `rutarala_spec.json`.
  Reglas aplicadas: `FIELDS TERMINATED BY '|'` + `SKIP`, `NULLIF col = BLANKS` en opcionales, máscara
  `DATE` deducida de los datos (`YYYY-MM-DD` o `YYYY-MM-DD HH24:MI:SS`), `CHARACTERSET UTF8` y
  `--modo truncate|replace`. Casos especiales resueltos: **`T_CERTNACI` se salta** (no está en `TEMP`);
  **`T_EVENTOS` sin cabecera** y con solo 4 de sus 6 columnas (`STATUS`/`AMS` quedan NULL); columnas del
  CSV sin destino en `TEMP` se descartan con **FILLER** (`T_CERTMORT.VALSEXO/VALCAUSABASICA`,
  `T_RCASOSMM.NUM_PARTOS/HIJOS_NACVIVOS/HIJOS_NACMUERTOS/HIJOS_NACABORTOS`, `T_SEGDIABE.EVALUACION2`).
- **`migracion/cargar_temp_sqlldr.sh`** — carga `TEMP` con `sqlldr` (en el servidor de la oficina),
  concatena los logs en **`repllar1.log`** (el que va al sobre) y falla si hay `ORA-*` o `.bad` con
  filas rechazadas. Nota de permisos: `TRUNCATE` pide `DROP ANY TABLE`; `--modo replace` (DELETE+INSERT)
  basta con `DELETE`+`INSERT`, que es la opción mínima y reversible del §39.6.2 opción 1.

**Hallazgo de la validación en frío:** la data legacy trae **`|` dentro de campos de texto** — 72 en
`CERTIFICADO.DIRECRESIDENCIA`, 23 en `CERTIFICADO.DIRECOCURRENCIA`, 4 en `CAUSA_MMEDICO.CAUSA1`, 1 en
`CAUSA_MMEDICO.CAUSA2` y 1 en `CERTIFICADO.NOMBRE` (p. ej. `CAUSA2 = "|"` o una dirección
`"...AVENIDA 4 N| 175"`). Como el delimitador del CSV es `|` sin escapado, esas filas partían la línea
y el generador fallaba fuerte (correcto). **Fix aplicado en el productor**
(`exportar_rutalara.py::_sanear`): reemplaza `|` → espacio al escribir; son artefactos de transcripción,
no dato. Con eso los CSV salen limpios (0 líneas malas) y el generador corre completo.

Pruebas: `migracion/tests_generar_ctl.py` (14, lógica pura del generador) y
`registros/tests.py::ExportarRutalaraSanearTests` (3). Validado contra el `exportar_rutalara` local:
**82 `.ctl`, 4.593 filas, `T_CERTNACI` saltada**.

El sobre de 5 archivos se arma con: `exportar_rutalara` (CSV) → `generar_ctl_sqlldr.py` (`.ctl`) →
`cargar_temp_sqlldr.sh` (`TEMP` + `repllar1.log`) → `generar_paquete_live.sh armar --con-stub`
(`routlar1.dmp` + `routlar1.log` del `exp` + `repllar1.log` + 2 logs stub). El `repllar1.log` de esta
vía es la salida real de `sqlldr` (más fiel que el del plan B), así que de los 3 logs «no reproducibles»
de §39.6.4 quedan solo 2 (`copyhistlar1.log` y `bloqlar1.log`).

#### 39.6.7 [ESTADO 01/12/2026] El envío ya no depende de esta vía; el permiso sobre `TEMP` sigue pendiente

Verificado contra el servidor nuevo:

- **`TEMP` ya tiene 83 tablas**, incluida `T_CERTNACI` (el sobre real la trae desde el 17/11). El
  generador de `.ctl` **ya no la salta**: se quitó `TABLA_SALTADA` en `migracion/generar_ctl_sqlldr.py`
  y la tabla se trata como cualquier otra (el DDL del espejo y el `rutarala_spec.json` la incluyen).
- **Sigue bloqueado el permiso:** la cuenta `respaldo` tiene **0 privilegios sobre `TEMP`**
  (`all_tab_privs` sin filas para `table_schema='TEMP'` el 01/12/2026). `sqlldr` y `exp` 10.1 están
  instalados, pero no puede cargar.
- **El envío semanal ya funciona sin esta vía:** el sobre lo produce el cliente Windows del legacy
  (§34.3). Esta ruta queda como opcional para que SISV genere su propio `.dmp`, y requiere
  autorización de `INSERT` sobre `TEMP` (o la cuenta de `TEMP`).
- No verificable con `respaldo`: si otra cuenta (p. ej. `SISMAI`) tiene esos privilegios. Confirmarlo
  con la cuenta DBA si se retoma la vía.

## 40. [PENDIENTE OFICINA 20/10/2026] La oficina ve ceros porque el ETL solo corre en casa

**Síntoma reportado por el usuario:** en casa la aplicación muestra cifras reales y en la oficina
**faltan datos** (ej. el EPI-15 sale en **cero**). Su lectura intuitiva era «faltan scripts o
versiones mejoradas»: es correcta en el fondo, pero la causa exacta es otra.

### 40.1 Causa raíz: el desfase está en el diseño del flujo §32, no en un bug

| | Oficina (script 1) | Casa (script 2) |
| --- | --- | --- |
| Espejo crudo `sismai.*` (desde el Oracle vivo) | **fresco** | viejo (lo recibe del dump) |
| ETL → tablas de la app (`registros`, `vigilancia`) | **NO corre** | **sí corre** |

- `migracion/oficina_refrescar_y_exportar.sh` lo dice en su cabecera: *«NO corre el ETL ni toca la
  app: en casa (script 2) se refresca el espejo y se corre el ETL»*.
- `migracion/actualizar_espejo_pg.sh` **tampoco** corre el ETL (verificado: 0 llamadas a `manage.py`).
- **Consecuencia:** la oficina tiene **datos frescos pero crudos**; casa tiene **datos viejos pero
  procesados**. Por eso casa «muestra más», aunque su espejo está congelado al 02/10.

**Caso concreto del EPI-15 en cero:** se lee de `vigilancia.ConsolidadoEpi15`, que llena
`manage.py importar_legacy_vigilancia` (modelo `epi15`, desde `sismai.RENGLON_EPI15`, período = mes
con `DOCUMENTO.TIPO=2`). Ese comando **nunca corrió en la oficina** → los consolidados están vacíos
y la vista muestra cero. Igual pasa con EPI-12/ENO y con MM/MN.

### 40.2 Procedimiento para dejar la oficina igual que casa (orden importa)

1. `git pull origin main` (trae el `rutarala_spec.json` corregido y §38–§40).
2. Levantar PG y **revisar la estructura**: `manage.py check`, `manage.py migrate --plan`,
   `manage.py migrate`. Hay 12 migraciones en `registros` + `vigilancia/0003_epi15_mensual` +
   `despacho/0001` + `registradores/0003` + `territorio/0003_asic_comunidades`; si quedó atrás, el
   **EPI-15 mensual** y el **número de certificado** no existirían como campos.
3. Refrescar desde `192.168.5.200`: `HACER_RESPALDO=1 migracion/oficina_refrescar_y_exportar.sh`
   → copiar los `.dmp` a `respaldo/respaldos_sismai/` → correrlo otra vez sin esa variable.
   (Va con `newgrp docker -c "..."` por el problema de grupos.)
4. **Correr el ETL allí mismo — el paso que faltaba:**
   `importar_legacy_registros`, **`importar_legacy_vigilancia`**, `recuperar_establecimiento_defuncion
   --ejecutar`, `asignar_organizacion_legacy --ejecutar`, `completar_numero_certificado --ejecutar`,
   `completar_nacimiento_legacy --ejecutar`, `sembrar_registradores_legacy --ejecutar`.
   Todos idempotentes y aditivos (misma lista que el bloque 6 de `aplicar_dump_oficina.sh`).
5. `manage.py exportar_territorio_pg` (la base `territorio_apn` **no viene en el dump**: es estática).
6. Verificar con datos y **no** con la UI vacía: `GET /api/registros/reportes/semanal-mmi/?anio=&semana=`
   y, para el EPI-15, el resumen mensual del año.

**Propuesta de mejora:** mover la lista de comandos del paso 4 a **un script compartido**
(`migracion/etl_comandos.sh`) que invoquen los dos lados, o añadir `HACER_ETL=1` al script 1, para
que «correr el ETL en la oficina» no vuelva a olvidarse. Hoy la causa del síntoma es exactamente esa.

### 40.3 Mañana en la oficina: comparar MM y MMI con lo que lleva la encargada

Petición del usuario: **verificar cuántas MM y MMI reporta SISV contra el registro de la encargada
de la oficina.** Recordatorios de definición (§21) para que la comparación sea válida:

- **El indicador MM sale del registro de investigación** (`sismai.RENGLON_CASOSMM` enlazado a
  `CASOS_MMI`), **no** del certificado: `Defuncion.embarazo_o_puerperio` solo marca el embarazo en
  ~12 % de las muertes maternas (con la corrección 1+2, 191 certificados vs 748 del registro).
  Si la cifra de SISV parece alta/baja según de dónde salga, revisar `mm_fuente` en el tablero.
- **La fecha de la muerte es `CASOS_MMI."FECHAOCURRENCIA"`**, no `PERIODOOCURRENCIA` (viene NULL).
- **`HCASOSMMI` es el ID de la persona, no un contador** (un `SUM` da cifras absurdas).
- **MN** = 0–27 días con fecha de nacimiento conocida; ese indicador ya cuadra
  (`conciliar_neonatal` 213 = 213 en 2026) y no debe tocarse. ⚠ **Superado el 23/10/2026:** la
  definición vigente es **0-30 días inclusive** (ver §42).
- Para auditar el desfase: `manage.py conciliar_mm [--anio N] [--csv ruta]` (grano año/semana/org;
  567 filas con la BD corregida: 88 CUADRA / 31 DIFERENCIA / 406 solo registro / 42 solo certificado).

## 41. [HECHO 20/10/2026] La propuesta de codificación en lote: fiable solo si sale del código, y siempre pendiente de confirmación humana

Petición del usuario: la propuesta de codificación CIE-11 que describe `codificador.md` **no estaba
cargada** y debía dejarse **esperando confirmación caso por caso** de la encargada de codificar. Se
implementó la propuesta **en lote** para las fuentes fiables, sin confirmar nada.

### 41.1 Estado inicial: la propuesta no existía en la base

Al 20/10/2026, en las **174.095 defunciones**:

| Campo | Filas |
| --- | --- |
| `sugerencia_codigo` con texto | **0** |
| `sugerencia_en` | **1** (una prueba suelta de §27.16, `LEG-CERT-999473093`) |
| `codificado_en` / `codificado_por` (confirmado) | **0** |
| `codificacion_pendiente` | **49.840** |
| `cie11_sugerido` | 225 (vienen del cross-walk del **ETL**, no del motor) |

El motor (`registros/sugerencia.py`) **calcula la propuesta en el momento** cuando el codificador abre
un certificado por su número, pero **no la persiste**. En 174.000 registros eso significa que **nadie
tiene propuesta hasta que la abre**: el trabajo se repetía certificado a certificado.

### 41.2 Hallazgo de calidad: cuando el motor cae al texto, se equivoca en lo grave

Muestra de 300 certificados: **283 (94 %)** resuelven por **cross-walk exacto** (score 999). El 6 %
restante **cae a la coincidencia de texto** y ahí hay errores clínicos comprobados:

| Causa escrita | Propuesta del motor por texto |
| --- | --- |
| `E43.X` «Desnutrición proteicocalórica severa» | `XS7N` «**Angustia** severa» |
| `E86.X` «Depleción del volumen» | `XM99E9` «Volumen **catártico**» |
| `W74.0` «Ahogamiento **mortal** en vivienda» | `NF08.1` «Ahogamiento **no mortal**» |

Son diagnósticos que **no tienen mapeo en el cross-walk de la OMS**; el motor elige por parecido de
palabras y puede invertir el sentido (mortal → no mortal). **Por eso la propuesta por texto no se
carga por defecto**: la decide la persona, no el motor (regla de `codificador.md`: las reglas de
selección de causa básica de la OMS no se automatizan).

### 41.3 Las dos fuentes fiables (score 999, ambas del código ya registrado)

- **`CROSSWALK`** — traducción CIE-10 → CIE-11 del `MapeoCIE` de la OMS (evento posterior al corte).
- **`CIE10-LEGACY`** — el evento es anterior a `FECHA_CORTE_CIE11` (2022-01-01) y se propone **el
  propio CIE-10** del certificado. Aparecía mezclado con el anterior y al principio se filtró mal
  (solo `CROSSWALK` → 300/300 «omitidos por texto», corrijo: ahora son ambas).

⚠ **Sesgo de orden:** `order_by("id")` devuelve primero los certificados históricos (todos CIE-10), así
que una muestra «por id» mide casi solo `CIE10-LEGACY`; una muestra «por defecto» mezcla ambos. No es
una inconsistencia del motor.

### 41.4 Lo implementado

- **Comando `manage.py proponer_codificacion`** (`registros/management/commands/proponer_codificacion.py`):
  recorre los registros y escribe **solo** `sugerencia_codigo` / `sugerencia_titulo` /
  `sugerencia_origen` / `sugerencia_json` / `sugerencia_en`. **Nunca** toca `codificado_en`,
  `codificado_por` ni `cie10`/`cie11`/`codificacion_pendiente`.
  - Flags: `--modelo defunciones|fichas|todas`, `--ejecutar` (def. dry-run), `--todo` (incluye la
    propuesta por texto, marcada `CATALOGO`), `--rehacer` (**refresca la ficha completa aunque el
    código no cambie**, para recomputar metainformación como el `origen`), `--limite N`. Idempotente
    por registro: sin `--rehacer` no reescribe lo ya propuesto.
  - Por defecto **solo propone `CROSSWALK` y `CIE10-LEGACY`**; el resto queda sin propuesta para
    codificarse a mano. Un registro sin texto ni código legacy no puede proponer nada y se excluye.
- **`sugerencia.py`:** el `origen` ahora refleja la fuente real (`LEGACY` si cross-walk/CIE-10, si no
  `CATALOGO`) en vez de forzar `CATALOGO` siempre: la UI necesita distinguir lo fiable de lo arriesgado.
- **`registros.ORIGEN_SUGERENCIA`:** añadido `LEGACY` («Código legacy (fiable)»); migración
  `registros/0012_alter_defuncion_sugerencia_origen_and_more.py`.
- **Frontend `/codificacion`** (`Codificacion.jsx`): etiqueta **«Fiable»** (verde) o **«Revisar»**
  (ámbar) sobre la propuesta, y `✓` / `?` en cada candidato; el texto de «Revisar» avisa «compárela
  con la causa escrita». CSS en `styles.css` (`.etiqueta.fiable` / `.etiqueta.revisar`).

### 41.5 Prueba real (muestra, 20/10/2026)

`proponer_codificacion --limite 50 --ejecutar` → **42 propuestas guardadas, 0 confirmadas**;
`codificado_en` intacto y **49.840 siguen pendientes**. Es exactamente el contrato pedido: la
propuesta es un aviso para el codificador, no una codificación. Pruebas: `ProponerCodificacionTests`
(4) + 2 nuevas en `SugerenciaCatalogoTests`. **Suite backend 313 OK** (+7), `npm test` 13 OK,
`npm run build` limpio.

### 41.6 Pendiente de decisión del usuario

- **Decidido (20/10/2026): la carga total se corre en la oficina**, no en casa: allí el espejo queda
  fresco tras el refresco (§40) y no se gasta una carga larga sobre la BD de casa congelada al 02/10.
  ⏱ **Costo medido:** `sugerir()` hace **9 consultas por registro** (probado con `CaptureQueriesContext`),
  así que es un trabajo ligado a la BD: una pasada de **5.000 registros tarda ~6m48s** → los ~124.700
  con `cie10_legacy` son **~2h50m**. Correr preferiblemente en segundo plano.
- Solo las pendientes **con `cie10_legacy`** tienen propuesta fiable; las **49.595 sin texto ni código**
  se codifican a mano (el motor no tiene de dónde inferir).
- Para reclassificar propuestas viejas sin recalcular de más: `--rehacer`.
- Índice del cambio: `AGENTS.md` actualizado con el comando y el criterio fiable/revisar (§41.4).

## 42. [HECHO 23/10/2026] MNI 2026 semana a semana: la definición cambia a 0-30 días y el 255 de la especialista no sale de esa regla

Petición del usuario (en la oficina, con el espejo al día): la **serie de MNI 2026 por semana
epidemiológica** con la regla **0-30 días inclusive**, conciliada contra la lista semanal de la
especialista y su total de **255**, y contrastada con el **EPI-12** y el **EPI-14**.

### 42.1 El cambio de definición: 0-27 → 0-30 inclusive

La regla del tablero era 0-27 días (a los 28 ya no era neonatal). El usuario confirmó que la oficina
cuenta **0-30 inclusive**. Se cambió en **los cuatro sitios de cálculo**, no solo en la vista:

| Archivo | Qué cambió |
| --- | --- |
| `registros/views.py` | `_neonatales_por_semana` y `contar_neonatales` (`<= 30`), `_grupo_edad_anexo` (`dias <= 30` → neonatal, el resto 31-364 infantil), `_edad_unidad_anexo` |
| `conciliacion/management/commands/conciliar_neonatal.py` | `HORAS_NEONATAL = 30 * 24`, SQL legacy `EDAD <= 30` y SQL SISV `BETWEEN 0 AND 30`, docstrings |
| `registros/management/commands/cargar_mm_mn_roto.py` | conteo `mn` del acta y texto del reporte |
| `conciliacion/models.py`, `conciliacion/tests.py` | docstrings de la definición |

Frontend: **`Reportes.jsx`** («MN (0-30 d)» y la ayuda del comparativo) y **`Tablero.jsx`**
(«MN (0–30 días)»). Pruebas: `registros/tests.py::test_muerte_neonatal_0_a_30_dias_inclusive`
(1/30 días cuentan, 31 no) y `ReporteSemanalMMITests::test_corte_neonatal_0_a_30_dias_inclusive`
(30 d neonatal, 31 d infantil). **Suite backend 315 OK**, `npm test` 13 OK, `npm run build` limpio.

Consecuencia: el indicador **ya no es 213 = 213** (ese era el corte de septiembre con 0-27). Con el
espejo actual (certificados con `FECHA_M` hasta el **30/09/2026**) `conciliar_neonatal --anio 2026`
da **251 del registro MMI contra 243 del certificado** (62 CUADRA / 20 DIFERENCIA / 9 SOLO_CRUDO /
3 SOLO_SISV). El certificado pierde porque el espejo no tiene octubre; el registro MMI llega al 17/10.

### 42.2 Serie 2026 por semana (0-30), y la lista de la especialista

`SISV` = certificados (`Defuncion` con `fecha_nacimiento`, semana epidemiológica venezolana domingo-sábado).
`MMI per.` = `sismai."CASOS_MMI"` agregado por `DOCUMENTO."PERIODO"` (el número de formulario que ella usa).
`MMI sem.` = el mismo registro por semana epidémica calculada desde `FECHAOCURRENCIA`.

| SE | SISV 0-30 | MMI 0-30 (per.) | MMI 0-30 (sem.) | Lista especialista |
|---:|---:|---:|---:|---:|
| 1 | 14 | 15 | 15 | 15 |
| 2 | 1 | 1 | 1 | 1 |
| 3 | 8 | 8 | 8 | 8 |
| 4 | 6 | 8 | 8 | 7 |
| 5 | 6 | 6 | 6 | 6 |
| 6 | 5 | 5 | 5 | — |
| 7 | 4 | 4 | 4 | 4 |
| 8 | 8 | 10 | 10 | 10 |
| 9 | 9 | 8 | 9 | 8 |
| 10 | 5 | 5 | 5 | 5 |
| 11 | 6 | 5 | 5 | 5 |
| 12 | 6 | 5 | 5 | 5 |
| 13 | 6 | 4 | 3 | 4 |
| 14 | 3 | 3 | 3 | 3 |
| 15 | 5 | 2 | 2 | 2 |
| 16 | 8 | 7 | 7 | 7 |
| 17 | 7 | 6 | 7 | 6 |
| 18 | 4 | 4 | 4 | 4 |
| 19 | 6 | 6 | 6 | 6 |
| 20 | 4 | 5 | 5 | 5 |
| 21 | 8 | 8 | 8 | 8 |
| 22 | 4 | 5 | 5 | 5 |
| 23 | 8 | 8 | 8 | 8 |
| 24 | 9 | 9 | 9 | 9 |
| 25 | 8 | 7 | 7 | 7 |
| 26 | 5 | 6 | 5 | 6 |
| 27 | 10 | 10 | 10 | 10 |
| 28 | 10 | 10 | 10 | 10 |
| 29 | 6 | 6 | 6 | 6 |
| 30 | 8 | 7 | 8 | 7 |
| 31 | 5 | 5 | 5 | 4 |
| 32 | 10 | 12 | 13 | 11 |
| 33 | 8 | 8 | 8 | 8 |
| 34 | 4 | 4 | 4 | 4 |
| 35 | 7 | 7 | 6 | 5 |
| 36 | 5 | 5 | 5 | 4 |
| 37 | 3 | 5 | 4 | 3 |
| 38 | 1 | 3 | 3 | 3 |
| 39 | 3 | 3 | 3 | 5 |
| 40 | 0 | 4 | 4 | 8 |
| 41 | 0 | 2 | 2 | 5 |
| **Total** | **243** (S1-39) | **251** | **251** | **247** |

Totales del registro con las otras variantes: 0-27 por período **247**, 0-30 con año civil 2026
**254**, deduplicado por número impreso **253**.

**La lista de la especialista se reproduce con el `PERIODO` del formulario, no con la semana ISO:**
33 de 41 semanas coinciden exacto agregando por `PERIODO`, contra 29 de 41 por semana calculada. Es
el número que ella anota en el sobre, así que para hablar con ella hay que usar esa columna.

### 42.3 El 255: sale con 0-27, no con 0-30

**255 = 247 (su lista) + 5 (la semana 6, que a ella le falta) + 3 (los casos del 1 al 3 de enero).**
Los tres de enero están en el formulario **2025 período 53** aunque la muerte ocurrió en 2026:

| Fecha | Edad | Caso | Centro |
| --- | --- | --- | --- |
| 01/01/2026 | 1 h | ALESSIA VICTORIA GUTIERREZ CORONEL | Hosp. Dr. Pastor Oropeza (IVSS) |
| 02/01/2026 | 3 d | ANYELO GABRIEL GONZALEZ CORDERO | Hosp. Esp. Ped. Agustín Zubillaga |
| 03/01/2026 | 5 h | LIAM ALEJANDRO RODRIGUEZ GUTIERREZ | Hosp. Central Univ. Dr. Antonio María Pineda |

Con la regla **0-30** la misma construcción daría **259** (251 + 5 + 3), o **254** sumando solo enero
a los 251. Es decir: **la lista de la especialista cuadra con 0-27**, que es justo la definición que
ella declara no usar. La diferencia de 4 son los casos de 28 a 30 días:

| Fecha | Edad | Caso | Centro | Período |
| --- | --- | --- | --- | --- |
| 04/08/2026 | 28 d | THIAGO DE LOS ÁNGELES VERDE RUIZ | Hosp. Central Univ. | 31 |
| 13/08/2026 | 28 d | YORSHUA NAEL TORREALBA GUTIERREZ | Pastor Oropeza | 32 **y 37 (duplicado)** |
| 30/08/2026 | 30 d | IAM MATEO DOMINGUEZ PETIT | Hosp. Central Univ. | 35 |

⚠ **Duplicado real:** YORSHUA aparece dos veces con la misma fecha y el mismo número impreso
(`NUMEROMSDS` **5142181**), en los períodos 32 y 37, con el nombre escrito distinto (con y sin espacio
final). Si se deduplica por número, el registro 0-30 baja a **253** y por período a **250**.

### 42.4 EPI-12 y EPI-14 no sirven de contraste: el ENO no registra neonatos

Se revisó el bloque de mortalidad del ENO (`RENGLONTELE`, `DOCUMENTO.TIPO=1`, árbol Lara) 2018-2026:
**no existe ni una fila** en los grupos neonatales **`68080` «Menor de 7 Días»**, **`68081` «De 7 a
28 Días»** ni en el legacy `388652806` «De 0 a 28 Dias». Las únicas muertes de 2026 están en `68076`
(25-44), `68078` (65+) y los grupos nuevos `3411427334` (7-9), `3411427344` (45-59) y `3411427346`
(60-64), todas de adultos. Por tanto **el MNI del EPI-12/EPI-14 es 0**, y el único contraste válido
contra la oficina es el **registro MMI** (§21), no el ENO.

### 42.5 Lo que no se puede cerrar con este espejo

- Los certificados no tienen muertes posteriores al **30/09/2026** (`CERTIFICADO."FECHA_M"` máximo;
  818 certificados creados en octubre son transcripción tardía). Por eso **SISV da 0 en las semanas
  40-41**.
- El registro MMI llega al **17/10/2026** (período 41), con lo que las semanas 40-41 quedan cortas
  (4 y 2 contra 8 y 5 de la lista) y **la 42 no existe todavía**.
- Hasta refrescar el espejo (`migracion/aplicar_dump_oficina.sh`, o `etl_comandos.sh` en la oficina)
  el desfase de las últimas semanas **no es un error de SISV**: es dato que aún no llegó.

### 42.6 Reproducible

```bash
# serie y conciliación (solo lectura sin --ejecutar)
./.venv/bin/python backend/manage.py conciliar_neonatal --anio 2026
./.venv/bin/python backend/manage.py conciliar_neonatal --anio 2026 --ejecutar --csv auditoria/neonatal_2026.csv
```

El CSV con los **251 casos** del registro 0-30 (semana, período, edad, centro, nº de certificado y
marca de duplicado / 28-30 días) queda en `auditoria/mn_2026_casos_mmi_0_30.csv` (ignorado por git).

---

## 43. [HECHO 05/11/2026] Refresco del espejo en la oficina: `imp` perdía filas en silencio y el ETL no era repetible

Primer refresco completo desde la oficina con el pipeline documentado (`exp` → Oracle XE local →
CSV → PostgreSQL), y salieron dos fallos que hasta hoy nadie había visto porque **ninguno de los
dos se queja con un error**: los dos terminan «OK».

### 43.1 `imp` pierde las filas que llegan al límite de la columna (194 filas)

El `.dmp` del `exp` trae las columnas como las tenía el origen, **`VARCHAR2(n BYTE)`**, e `imp` las
recrea con esa semántica: **ignora `NLS_LENGTH_SEMANTICS` del cliente y del servidor** (comprobado:
instancia en `CHAR`, variable de entorno en `CHAR`, y las tablas seguían saliendo BYTE; un
`ALTER ... VARCHAR2(100 CHAR)` + reimport sí funciona). En una base `AL32UTF8` un texto con acentos
ocupa 2 bytes por carácter, así que la fila que llega justo al límite se rechaza con
`IMP-00019`/`ORA-12899`, **`imp` avisa, sigue y termina «successfully with warnings»**.

Medido en el refresco: **194 filas** perdidas — `CERTNACIMIENTO` 50, `NAC_MADRE` 35, `CIE10` 37,
`VALIDARCIE10` 36, `ORG_GEOGRAFICA` 21, `CASOS_MMI` 2, y el resto repartido. Entre ellas había
certificados de nacimiento y madres que el ETL necesita para armar el recién nacido. Y lo peor:
**la verificación de conteos del pipeline no lo detecta**, porque compara el Oracle local (ya
importado, ya mutilado) contra PostgreSQL, no contra el origen.

Arreglo, ya integrado en `migracion/actualizar_espejo_pg.sh` (paso 4b):
**`migracion/espejo_reparar_rechazos.py`** lee los `imp_*.log`, saca las columnas rechazadas, las
pasa a `VARCHAR2(n CHAR)` con el `maximum` que reporta el propio error, hace `TRUNCATE` y reimporta
**solo esas tablas** con un parfile propio e `IGNORE=Y`. Tres detalles que costaron una corrida cada
uno:

- Al cambiar una columna, **los triggers del esquema quedan `INVALID`** y bloquean el `INSERT` del
  reimport con `ORA-04098`. En un espejo de solo lectura no aportan nada: el SQL los deshabilita
  antes de tocar las tablas.
- **Un registro puede chocar con varias columnas**: al ensanchar la primera, el rechazo se muda a
  la siguiente (`CIE10.DES_CLASIFICACIO2` solo apareció en la segunda vuelta). Por eso el reparador
  **itera** hasta que la bitácora del reimport no trae ni un `ORA-12899`.
- `--ejecutar` es obligatorio; sin él deja escritos el SQL y los parfiles y no toca nada.

Resultado: **348/348 tablas sin diferencias** y los conteos del origen otra vez completos —
`CERTNACIMIENTO` **440.833**, `NAC_MADRE` **440.850**, `CASOS_MMI` **10.798**.

### 43.2 El ETL de fichas no era idempotente: reventaba en la segunda corrida

`importar_legacy_vigilancia` hacía `bulk_create` de las fichas `LEGACY-MMI`/`LEGACY-VIOLENTA` sin
mirar qué había. La primera vez funcionó; la segunda murió con
`UniqueViolation: codigo_notificacion = LEG-MMI-125315586` y **dejó el resto del ETL sin correr**
(`--ejecutar` con `set -e` corta ahí: ni recuperación de establecimiento, ni asignación de
organización, ni números de certificado, ni backfill de nacimientos, ni registradores). Es decir, el
refresco semanal podía terminar «a medias» sin que nada lo dijera.

`_cargar_fichas_masivas` ahora hace **UPSERT** (`bulk_create(..., update_conflicts=True,
unique_fields=["codigo_notificacion"], update_fields=CAMPOS_FICHA)`): la ficha legacy es un reflejo
de `CASOS_MMI`/`M_VIOLENTA`, así que el refresco la actualiza en vez de duplicarla. Segunda corrida
del día: `MMI: fichas creadas=10798`, `Violenta: fichas creadas=12409`, sin un solo conflicto.

### 43.3 Estado del espejo y del ETL al 05/11/2026

`exp` del Oracle vivo el 04/11 (SISMAI 1.084 MB, HISTORICO 97 MB, INBDLAR1 3 MB, SHA-256
coincidente con el servidor). Se importó con `MONTAR=1` porque la raíz del equipo estaba al 100 % y
los `.dmp` (1,2 GB) + CSV (0,7 GB) dentro del contenedor no cabían.

| Tabla | Antes (base) | Ahora | Δ |
| --- | --- | --- | --- |
| Nacimientos | 439.859 | **440.520** | +661 |
| Defunciones | 192.044 | **192.631** | +587 |
| Consolidados ENO | 90.925 | **91.464** | +539 |
| Filas de consolidado | 560.752 | **563.486** | +2.734 |
| Consolidados EPI-15 | 21.356 | **21.558** | +202 |
| Fichas de vigilancia | 22.185 | **23.207** | MMI 10.798 + violenta 12.409 |
| CIE codificadas / pendientes | 141.213 / 50.831 | **141.214 / 51.417** | +1 / +586 |

Cortes del origen: `CERTIFICADO."FECHA_M"` **2026-10-25**; `CERTNACIMIENTO."FECHACERTIFICADO"`
**2026-11-04**; `DOCUMENTO."FECHA"` **2026-11-04**; `CASOS_MMI` **2026-10-27**; y
`NAC_RNACIDO."FECHANACIMIENTO"` máx **2026-09-30** — este último es **atraso de replicación de
natalidad del centro, no del espejo**: el certificado de nacimiento está al 04/11 pero el recién
nacido llega un mes tarde.

Semanas: la **43** (25–31 oct) entra completa con **267 consolidados de morbilidad + 1 de
mortalidad**; el origen tiene **353 documentos ENO con fecha en esa semana** (el ETL agrupa por
organización —varios establecimientos caen en la misma org o en el fallback `LEGACY-LARA`— y solo
crea consolidado si el documento trae alguna enfermedad con equivalente ENO; la conciliación de §29
sigue en diferencia 0). La **44** (1–7 nov) **no está consolidada todavía**: el último documento es
del 04/11 y el cierre semanal lo hace el centro.

Dump para casa: `descarga/sis_salud_db_20261105.dump` + `SHA256SUMS`; se aplica con
`migracion/aplicar_dump_oficina.sh` (§32).

### 43.4 Módulo nuevo «Registros → MM / MN» (cantidad por mes)

Dos pantallas, `/registros/mm` y `/registros/mn`, sobre un solo endpoint
**`GET /api/registros/reportes/mm-mn-mensual/?anio=`** (`ReportesMMMNView`), que devuelve los doce
meses del año epidemiológico con ceros para que la tabla no cambie de forma.

- **MM** sale del registro de investigación (`RENGLON_CASOSMM` → `CASOS_MMI`), con la misma regla
  del tablero: si la fuente legacy no responde, o el alcance es acotado y no resuelve ningún
  establecimiento, cae al certificado y lo declara (`mm_fuente`). 2026: **18** (lo que reporta la
  oficina), con **8 certificados** que traen la marca de embarazo/puerperio.
- **Violentas**: las del registro MMI de muertes violentas del legacy (`M_VIOLENTA` → fichas
  `LEGACY-VIOLENTA`), **12.409 casos, 87 % hombres**. Se muestran aparte y se suman en
  «Total MM + violentas», porque la oficina reporta el indicador como «17 + 1 violenta». Dos avisos
  que la pantalla da y hay que tener presentes: **el legacy dejó de alimentar ese registro el
  26/01/2022** (desde 2022 sale 0 y eso no significa que no haya habido muertes violentas, solo que
  no se registran en el sistema viejo) y **8.683 de las 12.409 fichas no traen establecimiento**, así
  que un usuario de centro solo ve las que tienen centro identificado.
- **MN**: 0–30 días inclusive (§42), contado por el mes de la defunción. 2026: **269** (con datos
  hasta octubre).

Pruebas: `registros/tests.py::ReportesMMMNTests` (7: MM por mes, 0–30 días, doce meses, alcance de
centro, violentas aparte y en el total, violentas con alcance, sesión obligatoria).

**Actualizado el 11/11/2026 (§44):** la pantalla pasó a **MM / MI** (menores de 1 año, 0–364 días) y
ganó la **cascada mes → semana epidemiológica**; el campo `mn` de la API es ahora `mi`, con
`mi_neonatal`/`mi_postneonatal`. Lo de abajo se conserva como registro de la primera versión.

## 44. [HECHO 11/11/2026] MM/MI por semana y la edad declarada del fallecido: el 4957244 no tenía 1 año, tenía 20 minutos

**Pedido del analista (05/11/2026, transcripción en `quedo_pendiente.md`):** rotular el menú como
«Muerte Materna (MM)» y «Muerte Infantil (MI)»; además del mes, mostrar la **semana epidemiológica en
cascada** (dependiente del mes); y que MI tome de **0 a 364 días** conservando el desglose neonatal.

### 44.1 Lo implementado

- **Menú y rutas:** `Registros → Muerte Materna (MM)` y `Registros → Muerte Infantil (MI)`; las
  pantallas quedan en `/registros/mm` y `/registros/mi`. `/registros/mn` se conserva como **alias
  heredado** (marcadores viejos) y el componente acepta `tipo="MN"` como sinónimo de MI.
- **`ReportesMMMNView`** (`GET /api/registros/reportes/mm-mn-mensual/?anio=`): el campo del mes pasó de
  `mn` a **`mi`**, con **`mi_neonatal`** (0–30 días inclusive, regla de §42) y **`mi_postneonatal`**
  (31–364 días); el total anual expone los tres. El endpoint atiende en
  **`reportes/mm-mi-mensual/`** y conserva **`reportes/mm-mn-mensual/`** como alias por compatibilidad
  con los clientes desplegados (misma vista, misma respuesta).
- **Cascada semanal:** cada mes trae `semanas[]` con `anio`, `semana`, `desde`, `hasta`, `mm`, `mv`,
  `mm_mv`, `mi`, `mi_neonatal` y `mi_postneonatal`. La semana epidemiológica va de **domingo a sábado**
  y se asigna al **mes de su domingo**, para que un caso de la frontera no se cuente dos veces. Las
  semanas se generan del calendario (no solo las que tienen casos) y se cortan en la última que ya
  empezó, para no mostrar como «0» una semana futura. Como la semana puede cruzar el cambio de mes, la
  suma de las semanas de un mes puede diferir en unos pocos casos del total mensual (que es calendario);
  el año completo sí cuadra, y la pantalla lo advierte.
- **Frontend** (`RegistroMMMN.jsx`): tabla mensual (MM/violentas/total/certificados, o MI/neonatal/
  post-neonatal), columna «Semanas» que selecciona la fila (`.fila-activa`), selector de mes y tabla de
  detalle por semana con su periodo (dd/mm–dd/mm).

### 44.2 El caso 4957244: la fecha de nacimiento del legacy está mal

El analista reportó (`revision_analista.md`) que el certificado **4957244** (Jacob Alexander Cantillo
Castillo, Hospital Central Antonio María Pineda) murió a los **20 minutos** el **10/01/2026** y SISV lo
mostraba como de **1 año**. Verificado contra el espejo:

| campo legacy | valor |
| --- | --- |
| `CERTIFICADO."FECHA_M"` | `2026-01-10` |
| `CERTIFICADO."FECHA_N"` | **`2025-01-10`** (un año antes) |
| `CERTIFICADO."EDAD"` + `"TIPOEDAD"` | **`0` + `H`** (0 horas; el legacy admite mínimo 1 hora) |
| `EDAD2` + `TIPOEDAD2` | `0` + `D` |

No es un error del importador: **el origen trae la fecha mal**. El dato bueno está en la **edad
declarada**. Por eso la regla cambió:

- `registros/views.py::_dias_de_vida(edad, unidad, fecha_evento, fecha_nacimiento)` es ahora la
  **única** regla de edad: usa `edad`/`edad_unidad` cuando existen (HORAS → días truncando, DIAS,
  MESES × 30, ANIOS × 365) y solo cae a `fecha_evento − fecha_nacimiento` como respaldo.
- La usan la MI del módulo, el **MN del tablero** (`contar_neonatales`, `_neonatales_por_semana`), el
  **anexo semanal** (`_grupo_edad_anexo`, `_edad_unidad_anexo`) y la columna **Edad** del anexo, que
  ahora puede salir en horas («0 H») y se rotula en `/reportes` (horas/días/meses/años).
- `Defuncion.edad`/`edad_unidad` ya existían desde el EV-14, pero **el ETL no las llenaba** y
  `EDAD_UNIDAD` no contemplaba horas: **migración `registros/0013_defuncion_edad_horas`** agrega
  `HORAS`.
- `importar_legacy_registros` lee ahora `c."EDAD"`/`c."TIPOEDAD"` y los mapea (`A/M/D/H` →
  `ANIOS/MESES/DIAS/HORAS`) para las defunciones **nuevas**.
- **`manage.py completar_edad_defuncion [--ejecutar]`** (dry-run por defecto, solo `edad IS NULL`,
  idempotente, `UPDATE … FROM sismai."CERTIFICADO"`) rellena el histórico. Ejecutado en casa el
  11/11/2026: **171.865** defunciones. Reporta además los certificados con edad en horas/días y
  `FECHA_N` que no cuadra (**6** en el espejo local).

### 44.3 Efecto en los datos

`CERTIFICADO."TIPOEDAD"` en el espejo local: **A** 161.562, **D** 6.056, **M** 2.471, **H** 1.783,
nulo 3.388. Tras el backfill, `Defuncion.edad_unidad`: ANIOS 177.530, DIAS 6.776, MESES 2.815,
HORAS 1.779.

Defunciones trasladadas a `edad`/`edad_unidad` y recalculadas: **171.865**. El cambio de definición
(antes MN 0–30, ahora MI <1 año) mueve el total anual, como era de esperar; el desglose conserva la
regla neonatal de §42:

| año | MI (<1 año) | neonatal (0–30 d) | post-neonatal (31–364 d) |
| --- | --- | --- | --- |
| 2025 | 474 | 422 | 52 |
| 2026 (al 11/11) | 330 | 290 | 40 |

Un solo caso de 2026 se rescata **solo** por la edad declarada: el 4957244. Las cifras «MN 2026 = 269»
de §43.4 y §42 eran con datos hasta octubre y con la definición 0–30 estricta.

**Cerrado el 11/11/2026.** La conciliación neonatal tenía su propia copia de la regla (SQL con
`fecha_nacimiento IS NOT NULL` y `fecha_evento - fecha_nacimiento BETWEEN 0 AND 30`), así que era un
**mínimo** y dejaba fuera a los certificados con `FECHA_N` mal. Ahora `_sisv` usa la regla única
`registros.services.dias_de_vida` (la misma del tablero y del módulo MM/MI): la edad declarada manda y
las fechas son respaldo. Dos efectos deliberados:

- El 4957244 vuelve a entrar a la conciliación (antes quedaba como «1 año»).
- Un certificado **con edad declarada y sin `fecha_nacimiento`** ahora cuenta; antes no entraba nunca.
  Por eso el lado SISV puede subir unos pocos casos frente a las cifras históricas de esta sección.

La regla vive en un solo lugar (`registros/services.py::dias_de_vida`) y la importan el tablero, el
anexo, el módulo MM/MI y este comando: no hay dos criterios que se puedan separar otra vez.

Comprobado con el espejo local (datos hasta el 20/09/2026): `conciliar_neonatal --anio 2026` da
**SISV 253**, exactamente el mismo `mi_neonatal` de la pantalla MM/MI. Es la comprobación que faltaba:
la auditoría neonatal y el indicador de pantalla ya salen de la misma regla y no pueden discrepar.

### 44.4 Pruebas

- `registros/tests.py::ReportesMMMNTests` (**11**): MI 0–364 con desglose neonatal, **edad declarada
  sobre `FECHA_N`** (regresión del 4957244), doce meses con su forma, semanas por mes con el corte del
  domingo (el 01/03/2023 cae en la semana de febrero y el 31/03 en la de marzo; 2023 tiene 52 semanas),
  semanas futuras excluidas, violentas y alcance, **alias `mm-mi-mensual/` = `mm-mn-mensual/`** y sesión
  obligatoria.
- `registros/tests.py::ReporteSemanalMMITests` (**8**): el anexo semanal clasifica como neonatal un
  certificado de 0 horas y muestra la edad en horas.
- `registros/tests_completar_edad_defuncion.py` (**3**): el `UPDATE` solo toca edades vacías, acepta
  solo las cuatro unidades y el dry-run no modifica nada.
- `conciliacion/tests.py::test_la_edad_declarada_manda_sobre_la_fecha_de_nacimiento` (**1**, 11/11/2026):
  el lado SISV de `conciliar_neonatal` cuenta el caso de 0 horas con `FECHA_N` un año antes, cuenta un
  certificado sin fecha de nacimiento pero con edad declarada y **no** cuenta uno con un año declarado
  aunque las fechas digan dos días.
- `openpyxl==3.1.5` se declaró en `backend/requirements.txt`: `cargar_lara_2019_2020` lo importa al
  cargar el módulo, así que sin él la suite entera fallaba en un clon limpio (se perdían los 35 tests de
  `tests_cargar_lara`).
- Suite backend **382 OK** (`Ran 382 tests in 179 s`, corrida completa desde `backend/`);
  `npm test` (18) y `npm run build` sin errores.

## 45. [HECHO 13/11/2026] Productividad por usuario: el legacy ya la guarda para natalidad; SISV no la capturaba

**Pedido:** un reporte de **transcripciones por usuario** («algo así como productividad»): cuántos
certificados cargó cada persona al sistema. En el legacy **ese reporte ya existe** y su dato está en
la misma tabla del certificado; lo que no existe es en SISV.

**El legacy sí lo tiene (esto corrige lo que se creía).** `sismai."CERTNACIMIENTO"."USUARIO"` guarda el
**login del transcriptor** y está lleno en **el 100 %** de las filas:

| Tabla legacy | Columna | Filas | Con usuario | Logins distintos |
| --- | --- | --- | --- | --- |
| `CERTNACIMIENTO` (cabecera del certificado de nacimiento) | `USUARIO` | 439.596 | **439.596 (100 %)** | **311** |
| `NAC_RNACIDO` / `NAC_MADRE` | `USUARIO` | 439.332 / 439.628 | 100 % | 313 / 318 |
| `CERTIFICADO` (defunciones) | — | 173.976 | **no existe la columna** | — |
| `HISTDOC` (bitácora de documentos) | `USUARIO` / `INSTANCIA` | 59.603 | **0** | — |
| `FICHAS_EPIDEMIOLOGICAS` / `FICHAEPI13` | `USUARIO` | **0 en el espejo** | — | — |
| `R_TRANSFERENCIA` | `USUARIO` | 0 | — | — |
| `MOR_ANULADOS` (anulaciones de defunción) | `USUARIO` | 12.630 | 12.630 (100 %) | 34 |

- **Natalidad es el único módulo con atribución real y completa** (2004–2026). El reporte que la
  oficina ya usa es, en el fondo, `CERTNACIMIENTO GROUP BY USUARIO` (con `USUARIOS` para el nombre).
- **Defunciones no se pueden medir así**: `CERTIFICADO` no tiene usuario y `HISTDOC.USUARIO` está
  **vacío en las 59.603 filas**; lo único que hay es `INSTANCIA`, la **estación de trabajo**, y solo
  desde el 05/08/2019 (§17). No es una cuenta. La única atribución del módulo es
  `MOR_ANULADOS.USUARIO` (12.630 anulaciones, 34 logins), que dice **quién anuló**, no quién transcribió.
- **Fichas**: las dos tablas tienen la columna, pero en el espejo vienen **vacías** (0 filas). Hay que
  confirmar en producción si es que no se extrajeron o si de verdad no se usan.

**Lo que el reporte da hoy (2026, con el espejo local):**

| Login | Certificados | Nombre (catálogo `USUARIOS`) | Cargo |
| --- | --- | --- | --- |
| MARINAT | 5.325 | MARIANNIS SILVA | OPERADOR ADMINISTRATIVO BACHILLER I |
| ISISCNAT | 2.632 | ISIS CEDILLO | TRANSCRIPTORA MUNICIPIO 1 |
| DELIANAT | 1.337 | DELIA MARIANA SANCHEZ | TRANSCRIPTORA MUNICIPIO 1 |
| YOLISINAT | 340 | YOLIMAR SIRA | TRANSCRIPCIÓN NATALIDAD |
| JUANANAT | 246 | JUANA E. ALVAREZ BELLO | PROFESIONAL 1 |
| THANIANAT | 92 | THANIA COLMENAREZ | APOYO TRANSCRIPCIÓN NATALIDAD |
| MILDRENAT | 66 | MILDREHT LISEHT BALZA | TRANSCRIPCIÓN NATALIDAD |
| YASMINNAT | 63 | YASMIN HERNANDEZ | MIC |

Total 2026: **10.101 certificados** con **8 logins** (2025: 16.896/13; 2024: 17.521/18; 2023:
19.927/21; 2022: 22.108/26).

**Se puede hacer hoy mismo, sin campo nuevo,** cruzando SISV con el legacy:
`registros_nacimiento.legacy_id` → `sismai."NAC_RNACIDO"."ID"` → `"HCERTIFICADO"` →
`sismai."CERTNACIMIENTO"."ID"` → `"USUARIO"`. Comprobado: **439.282 de 439.476** nacimientos unen
(50 tienen madre/recién nacido pero no certificado; ~144 no encuentran `NAC_RNACIDO`, a revisar si son
de `cargar_lara_2019_2020`/`cargar_mm_mn_roto`).

**Cuidados al construir el reporte:**

- **El catálogo `USUARIOS` tiene logins repetidos** (`MARIANAT` 9 veces, `MARIAMOR` 7, `MARIAN` 6…):
  hay que **deduplicar por `LOGIN`** (quedarse con el de `ESTATUS` no nulo / `CREADO` más reciente) o
  el conteo se duplica. El join ingenuo devolvía 5.325 dos veces para MARINAT.
- `USUARIOS` trae `NOMBRE`, `CARGO`, `ESTATUS` y `HESTABLECIMIENTO`: sirve para mostrar **quién es** y
  **dónde** trabaja, no solo el login.
- **Fecha del indicador:** `FECHACERTIFICADO` es la del certificado y es la que usa el reporte;
  `FECHAOPERACION` difiere en **44.301 de 439.596 filas (10 %)**. Usar `FECHACERTIFICADO` por defecto y
  decirlo, porque el mes de productividad es el de la certificación, **no** el del nacimiento.
- `STATUS` es **0 en las 439.596** (no sirve para filtrar anulados; las anulaciones van a
  `NAC_ANULADOS`).

**Lo que hay que construir en SISV (para el reporte unificado):**

1. **`transcrito_por`** (FK a `auth.User`, `null`, `SET_NULL`) en `RegistroConCIE`, llenado en el
   **POST** desde `request.user`; **no** en el `PATCH` (la transcripción es el alta). Aplica a
   nacimientos, defunciones y fichas nuevas.
2. **`transcrito_legacy`** (`CharField(20)`) en `Nacimiento`: el login de `CERTNACIMIENTO.USUARIO`,
   porque los logins legacy (`JUANANAT`) no son cuentas de SISV (`laraepid`) y no se deben mezclar.
3. **Backfill** `manage.py completar_transcritor_nacimiento [--ejecutar] [--limite N]`: idempotente,
   solo campos vacíos, por el cruce de arriba; informa de los que no unen. Va a `etl_comandos.sh`.
4. **Endpoint** `GET /api/registros/productividad/` con `?desde=&hasta=&modulo=&usuario=&agrupar=dia|semana|mes`:
   por persona y por **origen** (`SISV` / `LEGACY`), con certificados transcritos, codificados
   (`codificado_por`), pendientes de CIE y promedio por día trabajado; respeta `alcance_registros` y
   exporta CSV con BOM.
5. **Pantalla `/productividad`** (menú Registros), solo lectura para todos los roles.
6. **Defunciones**: hasta que exista `transcrito_por` en SISV, la pantalla debe mostrar **«Sin
   atribuir»** con el total, no un cero que parezca «no trabajó».

**Decisión (resuelta el 13/11/2026):** se implementó **consolidado en SISV** (campo + backfill), no
leyendo el legacy en vivo, y la productividad mide **las dos cosas en columnas separadas**: «transcritos»
(alta) y «codificados» (confirmación del CIE), porque son roles distintos y pueden ser personas distintas.
Lo que se construyó está en §45.1.

**Acuerdo (11/11/2026): queda anotado y NO se implementa todavía.** El usuario pidió hacerlo **después
de cerrar la prueba del sobre** (§34.1), que es lo urgente. Cuando se retome, el orden es: migración
(`transcrito_por` + `transcrito_legacy`) → backfill → endpoint → pantalla → pruebas.

### 45.1 Implementación (13/11/2026)

**Modelo (migración `registros/0014`).** En `RegistroConCIE` (nacimientos, defunciones y fichas):

- `transcrito_por` — FK a `auth.User`, `null`, `SET_NULL`, `related_name="+"`. Quién **dio de alta** el
  certificado.
- `transcrito_en` — `DateTimeField` nulo e indexado (**no estaba en el plan original**, se añadió porque
  hacía falta un campo de fecha único para agrupar: `creado_en` es del ETL/alta técnica, no del hecho).
  En SISV es el momento del alta; en el histórico, la **fecha del certificado**.
- En `Nacimiento`, además, `transcrito_legacy` — `CharField(20)` indexado: el login de
  `sismai."CERTNACIMIENTO"."USUARIO"`.

Los tres son **read-only en los serializers**: la autoría la pone el servidor, nunca el cliente. El
`POST` de `_RegistroAPI` graba `transcrito_por=request.user` y `transcrito_en=timezone.now()`; el
`PATCH`/`PUT` **no los toca** (la transcripción es el alta, no la edición). Los serializers exponen
también `transcrito_por_nombre` (nombre completo o login, igual que `codificado_por_nombre`).

**Backfill `manage.py completar_transcritor_nacimiento [--ejecutar] [--limite N]`.** Cruce
`registros_nacimiento.legacy_id` → `sismai."NAC_RNACIDO"."ID"` → `"HCERTIFICADO"` →
`CERTNACIMIENTO."ID"` → `"USUARIO"`; copia el login y, en `transcrito_en`, `FECHACERTIFICADO` (con
`COALESCE` a `creado_en`). Dry-run por defecto, **un solo `UPDATE … FROM`**, solo campos vacíos,
idempotente; informa de los que no unen por separado (`sin NAC_RNACIDO` / `sin certificado enlazado`).
Añadido a las **dos listas** de `migracion/etl_comandos.sh` (completa y `--solo-certificados`).
Ejecutado aquí el 13/11/2026 sobre el espejo de casa: **439.282 nacimientos** actualizados, **144** sin
`NAC_RNACIDO` y **50** sin certificado enlazado (los mismos que ya decía el análisis); la segunda
corrida informa `0` pendientes y `439.282` ya completos.

**Endpoint `GET /api/registros/productividad/`** (`ProductividadView`, registrado en `registros/urls.py`):
`?desde=&hasta=&modulo=nacimientos|defunciones|fichas&usuario=&agrupar=dia|semana|mes[&formato=csv]`.

- Una fila por **(origen, persona, módulo, periodo)** con `transcritos`, `codificados`, `pendientes`
  (transcritos por esa persona que siguen con `codificacion_pendiente`), `dias_trabajados` (días
  distintos con al menos un alta) y `promedio_dia` (transcritos ÷ días trabajados del periodo).
- **Origen `SISV`** = cuentas de `auth.User` (`transcrito_por` / `codificado_por`), con nombre y rol.
  **Origen `LEGACY`** = logins de Oracle (`transcrito_legacy`), **nunca se mezclan ni se suman**; el
  nombre y el cargo salen de `sismai."USUARIOS"` deduplicado por `LOGIN` (`DISTINCT ON`, porque el
  catálogo repite logins), y si el espejo no está (sqlite/tests) devuelve vacío en vez de romper.
- **Codificados se miden por `codificado_en`**, no por la fecha de alta: es otro rol y otra fecha. En la
  base local dan **0** hasta que se confirmen codificaciones en SISV (el histórico importado no tiene
  autor); la pantalla lo explica en las notas en vez de fingir que nadie codificó.
- **`sin_atribuir`** (por módulo: `total`, `atribuidos`, `sin_atribuir`, `base_fecha="fecha_evento"`)
  informa lo que no se puede atribuir con su total. Se cuenta por **fecha del evento**, que es el único
  campo de fecha que tienen todos los registros, así que **puede no coincidir** con las filas de arriba
  (que van por fecha de transcripción/certificado); el endpoint lo dice en `notas` y la pantalla lo
  advierte bajo la tabla.
- Respeta `alcance_registros` (se aplica a las tres consultas, incluida la de sin atribuir) y exporta
  **CSV con BOM** (`Content-Disposition` con las fechas). `?agrupar=` inválido → 400 con el motivo.

**Pantalla `/productividad`** (`frontend/src/pages/Productividad.jsx`, entrada «Productividad por
usuario» en el menú **Registros**, ruta en `App.jsx`): filtros desde/hasta/módulo/agrupar/usuario,
tabla por persona con las dos métricas, etiqueta `SISV`/`Legacy`, tabla de «Registros sin atribuir»
con su aviso, notas del propio endpoint y exportación CSV. **Solo lectura para todos los roles** (no
llama a ningún permiso de escritura).

**Verificación con datos reales (13/11/2026, PostgreSQL de casa):** 2026, nacimientos, por mes → 200 en
~0,5 s (el mismo reporte para los tres módulos, ~0,42 s); **13.364 transcritos**, encabezando MARINAT
con 906 en mayo (18 días, 50,33/día) y nombre/cargo del catálogo legacy («MARIANNIS SILVA — OPERADOR
ADMINISTRATIVO BACHILLER I»); `sin_atribuir` nacimientos **147 de 10.248** (cuenta por fecha del evento,
por eso el total no es 13.364), defunciones **6.923 de 6.923** y fichas **338 de 338**. Los 0 de
`codificados` son reales: `codificado_por_id` está vacío en las tres tablas de la base local.

**Pruebas.** `registros/tests.py::ProductividadTests` (11: alta atribuida, el PATCH no la cambia, agrupación
por mes/día/semana, promedio y días, codificados aparte, login legacy sin mezclar, defunciones sin
atribuir, alcance de centro, filtro por usuario, CSV con BOM, `agrupar` inválido) y
`registros/tests_completar_transcritor.py` (7: tres de la forma del SQL —solo campos vacíos, `--limite`,
mismo cruce en el `count`— y cuatro del comando: dry-run sin `UPDATE`, aplicación, `--limite` en el
`UPDATE` e informe de los que no unen). Suite backend **400 OK**; `registros` sola, **226 OK**. Frontend
`npm test` **20 OK** (2 nuevas de `productividad`/`exportarProductividad`) y `npm run build` sin errores.

**Al desplegar en la oficina:** la migración corre con el `migrate` normal y el backfill va **después del
refresco del espejo**, ya incluido en `etl_comandos.sh` (no hay que recordarlo). El campo del alta
(`transcrito_por`) solo empieza a llenarse con los certificados **nuevos** que se carguen en SISV; el
histórico queda con el login legacy.

## 46. [HECHO 17/11/2026] Rol por módulo de cada usuario legacy en la importación

Cada usuario del legacy tiene un **rol por módulo**: **natalidad**, **mortalidad**,
**vigilancia (fichas)**, **MM** (muerte materna) y **MI** (muerte infantil). La atribución de
productividad (§45) solo recuperaba el login de **natalidad** (`CERTNACIMIENTO.USUARIO`) y quedaba
pendiente averiguar de dónde sale el autor de los demás módulos.

**Resultado: no hace falta ninguna tabla de permisos por módulo.** El autor está en la propia fila
del hecho, así que la atribución se resolvió leyendo tres columnas distintas y un backfill por módulo:

| Módulo | Origen del autor | Backfill | Resultado |
| --- | --- | --- | --- |
| Natalidad | `sismai."CERTNACIMIENTO"."USUARIO"` | `completar_transcritor_nacimiento --ejecutar` | **439.282** |
| Mortalidad | `sismai."CERTIFICADO"."LOGIN"` | `completar_transcritor_defuncion --ejecutar` | **175.259** |
| Fichas MM/MI | `sismai."CASOS_MMI"."USUARIO"` | `completar_transcritor_ficha --ejecutar` | **10.798** |
| Fichas violentas | `sismai."M_VIOLENTA"."LOGIN"` | ídem | **12.409** |

Lo que queda fuera y por qué:

- **17.371 defunciones sin certificado en el espejo**: vienen del respaldo `lara_2019_2020`, que no
  está en `sismai."CERTIFICADO"`. No es un fallo del cruce; el dato no existe en el origen montado.
- **2 fichas sin renglón**: no están ni en `RENGLON_CASOSMM` ni en `RENGLON_CASOSMI`, quedan con
  `subtipo_legacy=""` («sin clasificar») y su autor sí se recuperó de `CASOS_MMI.USUARIO`.
- **Antes de 2019-08 no hay `HISTDOC`**: `"INSTANCIA"` es la estación de trabajo y `"USUARIO"` está
  vacío en las 58.596 filas, así que ese campo no sirve para atribuir. La columna falsa de la nota
  anterior («`CERTIFICADO` sin usuario») se corrigió: **`"LOGIN"` sí está** y cubre el 100 % de los
  certificados del espejo.

Otros dos puntos que se cerraron con evidencia:

- **`sismai.USUARIOS."ESTATUS"`: `1` = vigente/activa, `2` = cesante** (confirmado con la oficina el
  16/11/2026: YOLISIMORT y THANIAMORB, en funciones, traen 1; YOLISINAT, cuenta vieja de natalidad,
  trae 2). El endpoint lo publica en `estado_fuente` con `confirmado: True`.
- **No existe una tabla aparte de permisos por módulo**: el rol funcional se deduce de lo que la
  persona transcribió (`CARGO` en `USUARIOS` es descriptivo, p. ej. «APOYO TRANSCRIPTORA MORTALIDAD»),
  y eso es justo lo que mide el reporte.

Efecto medido: `sin_atribuir` pasa de **8.084 a 0** en defunciones y de **378 a 0** en fichas (queda 1
nacimiento sin certificado), y el resumen trae **59 personas** con **40.950 transcritos** en 2026.
Pruebas: 6 nuevas en `ProductividadTests`, 8 en `tests_completar_transcritor_defuncion.py` y 8 en
`tests_completar_transcritor_ficha.py` (suite backend **422 OK**).

Queda como tarea de oficina, no de código, **revisar el rol declarado** de algún usuario dudoso contra
la persona real si aparece una discrepancia en el reporte.

Puntos que quedaron verificados en la oficina (con el Oracle / `respaldo` de solo lectura):

- `sismai.USUARIOS` (`ESTATUS`, `CARGO`, `HESTABLECIMIENTO`) **no** tiene una tabla de permisos por
  módulo: el rol funcional se deduce de lo que la persona transcribió y `CARGO` es descriptivo.
- El autor se marca en la propia fila del hecho, no en el catálogo de usuarios (ver tabla arriba).
- Esas columnas ya viajan en el espejo, así que la atribución se rehace en cada refresco con los
  backfills de `etl_comandos.sh` y no se pierde.

Relación: §45 (productividad por usuario) y §24 (registradores/roles). De aquí salió el reporte de
productividad **por módulo** y la distinción de usuarios **activos vs. cesantes** (`USUARIOS.ESTATUS`,
1 = activo, 2 = cesante).

## 47. [HECHO 17/11/2026] Despliegue en un solo contenedor y mensajes de la aplicación en español

Dos cosas que faltaban para que el sistema se pueda entregar sin depender de una sesión de
desarrollo abierta y sin que el usuario vea texto en inglés.

**Despliegue.** El requisito era una **sola imagen** que arranque con Docker y quede disponible al
iniciar el equipo. La solución es una imagen multi-stage: `node:22-alpine` compila el frontend y
`python:3.13-slim` corre Django con **gunicorn**, sirviendo el `dist` con **WhiteNoise**. Así el API y
la interfaz comparten origen y desaparecen el proxy de Vite y el CORS.

- **Un contenedor** `sisv_app` (`--restart always`) en el puerto **8020** del host, más el
  `sis_postgres_dev` de siempre (5436, `--restart always`) alcanzado por `host.docker.internal`.
  Al iniciar el daemon de Docker suben los dos: **no hay que levantar nada a mano**.
- `docker/entrypoint.sh` espera a PostgreSQL, aplica migraciones, recolecta estáticos y arranca
  gunicorn; el `HEALTHCHECK` consulta `/api/`.
- La clave de Django **no viaja en la imagen**: se pasa con `--env-file docker/sisv.env` (ignorado
  por git, plantilla en `docker/sisv.env.example`) y la imagen deja `DJANGO_SECRET_KEY` vacía a
  propósito para que un arranque sin entorno falle con un mensaje claro.
- **`DJANGO_COOKIE_SECURE=0` es obligatorio** en este despliegue: sin él la cookie de sesión sale con
  `Secure` y el login por HTTP de la red local no funciona.
- `docker-compose.yml` queda como documentación **solo del servicio `app`**: volver a declarar la BD
  ahí podría recrear el contenedor y arrancarlo con un volumen vacío (se perdería la copia de la data
  viva y del espejo). Este equipo no tiene el plugin `docker compose`; la vía real es
  `./docker/levantar.sh`.
- Revés del camino: el catch-all de la SPA en `sisv_backend/urls.py` (para que recargar
  `/productividad` no dé 404) y `FRONTEND_DIST`/WhiteNoise condicional en `settings.py`, que en
  desarrollo no se activa porque esa carpeta no existe.

Verificado: contenedor arriba con `gunicorn 23.0.0`, `/api/` 200, `/productividad` 200 sirviendo el
`index.html`, `/api/nada/` 404 **en español**, login y `/api/registros/productividad/` respondiendo con
los datos reales (40.950 transcritos, 59 personas).

**Mensajes en español.** El usuario reportó «Network Error» en pantalla. Ese texto lo genera axios,
no la aplicación. `frontend/src/api/axios.js` ahora exporta `mensajeDeError()`, que resuelve el mensaje
por prioridad: **texto del servidor** (si viene en español) → **mensaje por código HTTP**
(400/401/403/404/409/413/429/500/502/503/504) → **conexión/tiempo agotado**. Hay dos detalles que
importan:

- El HTML de error de Django (`<!DOCTYPE html>…<title>Not Found</title>`) **no se muestra**: se
  descarta y cae al texto del código.
- El interceptor marca el rechazo con `__normalizado` para no traducir dos veces lo ya traducido, y
  sigue reintentando una vez cuando el 403 es por CSRF rotado.

Del lado del servidor se añadieron `handler404`/`handler500`: JSON en español para `/api/…` y
plantillas `backend/templates/404.html` y `500.html` (con `lang="es"`) para el resto.

Pruebas: `frontend/src/api/axios.test.js` (8, incluidos «Network Error», timeout y que no se filtre el
HTML). Frontend **28 OK**; backend **422 OK**.

## 48. [HECHO 18/11/2026] Detalle de la semana MM / MI: qué certificados la componen

La oficina pidió poder **cotejar el número de la tabla contra los soportes físicos**: ver qué
certificados están detrás de cada semana del «Detalle por semana epidemiológica», con su **número
impreso**, nombres y apellidos, y abrir el certificado completo al hacer clic. También corregir el
rótulo «MI (<1 año)» por **«MI (Muerte Infantil)»**.

**Endpoint nuevo** `GET /api/registros/reportes/mm-mi-detalle/?desde=&hasta=[&tipo=MI|MM|MV]`
(`ReportesMMMNDetalleView`). Recibe el domingo–sábado que ya devuelve la semana en el reporte, así
que **el listado cae en la misma clave que el contador**: usa `dias_de_vida` para MI,
`muerte_materna_detalle`/`embarazo_o_puerperio` para MM, `LEGACY-VIOLENTA` para las violentas y el
alcance del usuario. Si un día la lista no cuadra con el número de la tabla, es un defecto, no una
diferencia de criterio; la prueba lo fija.

- Cada fila trae `tipo` (`MI_NEONATAL`, `MI_POSTNEONATAL`, `MM`, `VIOLENTA`), `id`, `modulo`,
  `numero_certificado` (impreso), `numero` (registro), nombres, apellidos, cédula, fecha, edad/días,
  centro y **`consultable`**.
- **Los casos del registro de investigación no identifican certificado** (`CASOS_MMI` no guarda el
  número): se marcan `sin_certificado: true` y `consultable: false` y viaja la nota para que la
  pantalla no prometa un papel que el legacy no enlaza. Las violentas son fichas `M_VIOLENTA`
  (`consultable` abre la ficha).
- `tipo` filtra la lista como la pantalla: `MI` (neonatal + post-neonatal), `MM` (maternas y
  violentas, como las reporta la oficina) y `MV`. Los totales vuelven siempre completos.

**Consulta por `id`.** `GET /api/registros/consulta/` acepta ahora `&id=` además de `&numero=` y
abre **ese** registro, no «el más reciente con ese número»: el número impreso se repite en el
histórico (61 defunciones y 343 planillas al 29/10/2026) y el detalle semanal tiene que mostrar el
certificado que se está cotejando.

**Pantalla** (`RegistroMMMN.jsx`): columna «Certificados» con «Ver certificados (N)» por semana; al
abrir, sub-tabla con tipo, número, nombres, apellidos, cédula, fecha y centro, y un botón que abre
**la ventana de solo lectura con el certificado completo** (mismo `DetalleCertificado` de la
codificación, extraído a `components/DetalleCertificado.jsx`), sin salir del reporte. La ventana se
cierra con Escape o al hacer clic fuera. Rótulos corregidos a **«MI (Muerte Infantil)»** en las dos
tablas.

Pruebas: `ReportesMMMNTests` +4 (el listado cuadra con el contador, respeta alcance, semana vacía y
parámetros inválidos) y `ConsultaYConfirmacionTests` +2 (consulta por `id` y alcance). Backend
**429 OK**; frontend 28 OK; `npm run build` correcto.

## 49. [HECHO 18/11/2026] Buscar un certificado por su Nº impreso o por el final del Nº de registro, en nacimientos y defunciones

La oficina busca certificados para **validar la información contra el papel**. El operario tiene dos
números a mano y ninguno es el que el sistema usaba como llave:

- el **Nº impreso del certificado**, que la oficina llama **MSDS** en defunciones
  (`CERTIFICADO."NUMEROMSDS"` → `numero_certificado`) y **Nº de planilla** en nacimientos
  (`CERTNACIMIENTO."NROPLANILLA"` → `numero_planilla`);
- el **Nº de registro** del legacy, que se lee completo en el sistema (`LEG-CERT-998706314`,
  `LEG-RN-999772242`) pero que se teclea **solo con su parte numérica** (`998706314`).

Antes, `GET /api/registros/consulta/?modulo=&numero=` encontraba el Nº impreso y el `registro_numero`
**exacto**, pero `998706314` devolvía 404 aunque el registro existiera. El filtro `?q=` de las listas
sí lo encontraba porque usa `icontains`, pero eso es una lista, no el certificado completo.

**Qué cambió.** `registros/views.py::_buscar_certificado` busca ahora en tres pasos, en este orden:

1. **Nº impreso** (`numero_certificado` / `numero_planilla`), tolerando puntos, guiones y espacios
   (§31). Tiene prioridad: si el número tecleado está impreso en un papel, se abre ese certificado.
2. **`registro_numero` completo** (`LEG-CERT-998706314`, `DEF-2026-000003`), sin distinguir mayúsculas.
3. **Sufijo numérico del `registro_numero`** (`998706314`), con dos guardas:
   - **mínimo 8 dígitos**: los ids de Oracle son de 9–10 y los Nº impresos de 7–8, así que por debajo
     de 8 el riesgo de falsos positivos es real (`MIN_DIGITOS_SUFIJO`);
   - el carácter anterior al sufijo **no puede ser un dígito**, con regex portable
     `(^|[^0-9])<dígitos>$`, para que `998706314` **no** encuentre `1998706314`.

`numero_origen` gana el valor **`registro_sufijo`**; si hay más de un registro que termina en esos
dígitos se devuelve el más reciente con `coincidencias`, `aviso` y `candidatos` (abribles por `id`).
El campo `numero` de la respuesta sigue siendo el **Nº de registro completo**, que es la clave con la
que se confirma la codificación. El 404 ahora orienta: «Busque por el Nº impreso (MSDS) o por el Nº de
registro, completo o su final numérico».

**Aplica a los dos módulos.** Nacimientos (`LEG-RN-…`) y defunciones (`LEG-CERT-…`) usan el mismo
endpoint y la misma regla; las fichas de vigilancia siguen consultándose por `codigo_notificacion`
(no tienen número impreso).

**Pantalla nueva `/consulta` — «Consulta de certificados»** (`frontend/src/pages/ConsultaCertificados.jsx`,
menú *Certificados*). Es de **solo lectura para todos los roles** y respeta `alcance_registros`:
selector Defunciones/Nacimientos, un único campo que acepta el Nº impreso, el Nº de registro completo o
su final numérico, y el **certificado completo** con `DetalleCertificado` (el mismo componente del
detalle semanal MM/MI y de la codificación). Si el número está repetido o el sufijo es ambiguo, muestra
el aviso y los candidatos como botones que abren ese registro exacto por `id`.

En `/codificacion` el rótulo pasa a **«Nº impreso (MSDS/planilla) o Nº de registro»**, el placeholder
muestra los dos ejemplos y los candidatos también son clicables.

**Verificación con datos reales (PostgreSQL, 18/11/2026):**

| Módulo | Tecleado | Resultado |
|---|---|---|
| Defunciones | `998706314` | `LEG-CERT-998706314` · MSDS `4959776010` · origen `registro_sufijo` |
| Defunciones | `LEG-CERT-998706314` | mismo registro · origen `registro` |
| Nacimientos | `999772242` | `LEG-RN-999772242` · planilla `12330398` · origen `registro_sufijo` |
| Defunciones | `8706314` (7 dígitos) | 404, no inventa coincidencias |

Pruebas `registros/tests.py::ConsultaPorSufijoRegistroTests` (**9**): sufijo en defunciones y en
nacimientos, mínimo de 8 dígitos, no confunde con un dígito previo, sufijo ambiguo con candidatos,
prioridad del Nº impreso, el registro completo sigue funcionando, alcance y filtro `?q=` del listado.
Frontend 28 OK y `npm run build` correcto; contenedor `sisv_app` reconstruido y sirviendo el bundle
nuevo en `:8020`.

## 50. [HECHO 01/12/2026] Servidor nuevo y cierre del sobre: 5 archivos con `T_CERTNACI`

**Contexto:** el servidor legacy fue reemplazado por una VM nueva y el envío semanal al central quedó
funcionando con los 5 archivos. Se documenta la verificación completa para no volver a diagnosticar lo
mismo.

### 50.1 Servidor nuevo (`sismai-lara`) — misma estructura

- Oracle **10.1.0.3.0**, SID `lar1`, servicio `bdlar1`, `192.168.5.200`.
- Tablas: `SISMAI` **350**, `INBDLAR1` **83**, `HISTORICO` **10**, `TEMP` **83** (antes 82).
- **`TEMP.T_CERTNACI` ya existe** (era la tabla que faltaba desde el 08/09).
- El listener solo escucha en `192.168.5.200`: conectar a `//192.168.5.200:1521/bdlar1`;
  `@//localhost:1521/bdlar1` da `ORA-12541`.
- `SISMAI.EVENTOS` sigue siendo la cola viva (máximo del 01/12 a las 08:14). `EVENTOS_SINC` sigue
  congelada desde el 21/09.
- Respaldos diarios en `~/respaldo`: `BDSISMAI.DMP` + `BDSISMAI.LOG` y `bkdlar1_<DDMMAA>.tgz`.

### 50.2 Última réplica y contenido

- Tablas `TEMP` creadas el **24/11/2026 12:37**; ventana de `T_EVENTOS` 17/11 14:26 → 24/11 12:23.
- `T_EVENTOS` 9.320 · `T_CERTNACI` 353 · `T_CERTMORT` 260 · `T_MADRNACI` 353 · `T_RNACNACI` 353.
- El envío del **martes 01/12 estaba pendiente** al cierre (la réplica corre hacia el mediodía; los
  sobres anteriores salieron ~13:07).

### 50.3 Sobres verificados

Archivados en la estación de oficina, `/home/informatica/Documentos/puente/`:

| Sobre | Archivos | `T_CERTNACI` | Tablas del `.dmp` |
|---|---|---|---|
| `routlar1_10112026_1541.ZIP` | 4 | no | 82 |
| `routlar1_17112026_1228.ZIP` | **5** | **sí** | **83** |
| `routlar1_24112026_136.ZIP` | **5** | **sí** | **83** |

- El quinto archivo es **`replLAR1.log`** (mayúsculas), no `repllar1.log`.
- La corrección se aplicó en los `.sql` del share y en el equipo Windows; los scripts corregidos se
  versionaron en `migracion/cliente_windows/`.

### 50.4 Lo que sigue pendiente

- **Refresco del espejo en casa:** el último aplicado es el del 05/11
  (`descarga/sis_salud_db_20261105.dump`); hoy es martes y toca (§32).
- **Comparación del sobre tras el refresco** para que los conteos cuadren a cero (§38).
- **Backfills** tras el refresco: `completar_numero_certificado`, `completar_edad_defuncion`,
  `completar_nacimiento_legacy`, `sembrar_registradores_legacy`.
- **Codificación en lote** en la oficina (§41.6), ~2h50m.
- **Rol por módulo** de los usuarios legacy en la oficina (§46).
- **Sobre propio de SISV:** sigue bloqueado por el permiso de `INSERT` sobre `TEMP` (§39.6.7); no es
  bloqueante porque el envío ya lo produce el legacy.
- **Seguridad del legacy:** `REVOKE` del rol `DBA` y rotación de claves, pendientes de autorización.

## 51. [HECHO 03/12/2026] MM/MI: el mes y sus semanas cuadran; y qué guarda el Oracle de las fechas

### 51.1 El total del mes no cuadraba con la suma de sus semanas

**Síntoma reportado en la oficina:** junio de 2026 mostraba **5** MM en el listado de meses y **3**
al abrir el detalle de las semanas; mayo mostraba 2 en el mes y sus semanas sumaban 4.

**Causa:** la cascada semanal contaba la semana **completa** y la colgaba del mes de su domingo. Los
5 MM de junio son el 1, 4, 27, 28 y 30; los dos primeros caen en la semana del **31/05 al 06/06**, que
se listaba entera bajo mayo. El año cuadraba (18), pero una fila de mayo afirmaba «2 MM» ocurridos en
junio. MI tenía el mismo defecto (junio: 40 en el mes, 35 en las semanas).

**Corrección (`ReportesMMMNView`):** los contadores semanales pasan a estar indexados por
`(mes, domingo)` y cada mes lista **las semanas que lo tocan** (incluida la que empieza en el mes
anterior), contando **solo los días de ese mes**. Cada fila devuelve además
`detalle_desde`/`detalle_hasta` (rango recortado) y `parcial`; el frontend usa ese rango en
«Ver certificados (N)», así que el listado cuadra **1:1** con el número de la tabla. La misma semana
aparece en los dos meses que toca, cada uno con su parte (junio: 2; mayo: 0 en la semana del 31/05).

**Resultado con la base del 02/12/2026:** los doce meses suman exacto en MM y en MI (junio MM 5 = 2+0+0+1+2;
junio MI 40 = 7+8+10+11+4), los totales del año no cambian (MM 18, MI 371) y el detalle del 01–06/06
devuelve los 2 casos de esa parte de la semana. Se actualizaron `ReportesMMMNTests` (nuevo
`test_mes_cuenta_solo_sus_dias_y_el_detalle_cuadra`, el corte del domingo pasa a comprobar el recorte)
y los textos de `/registros/mm` y `/registros/mi`. Suite backend **441 OK**, frontend **28 OK**.

### 51.2 «28/92/026»: el Oracle guarda bien la fecha; el defecto es la máscara del cliente legacy

La oficina ve en el legacy la fecha **28/09/2026** como **28/92/026**. Verificado en el espejo (copia
`imp` fiel del Oracle):

- **Todas** las columnas de fecha de `sismai`, `inbdlar1`, `historico` y `legacy` son `DATE`/`TIMESTAMP`;
  no hay ninguna columna de texto con fechas (solo `TEXTO_FECHA` de las tablas de monitoreo).
- El 28/09/2026 se guarda como `2026-09-28 00:00:00`; `to_char(…,'DD/MM/YYYY')` da `28/09/2026`.
- El texto `28/92/026` es exactamente lo que produce una **máscara de 9 caracteres con año de 3
  dígitos** (`00/00/000`) al recibir la cadena **sin ceros** `28/9/2026`: el separador de más se
  descarta y los dígitos se corren. Es presentación/captura del cliente, no almacenamiento.

**Hallazgo real en los datos:** esa misma lógica de año de 3 dígitos sí corrompió al capturar unos
pocos certificados, y quedaron así en el Oracle:

| Tabla.columna | Filas | Valores |
|---|---|---|
| `CERTIFICADO."FECHA_N"` | 31 | años `0912`–`0988` con edades declaradas de 102–109 (perdieron el «1»: 1912→0912) y un `1890` con edad 9 |
| `CERTIFICADO."FECHAEXPE"` | 7 | años `2099`, `2201`, `2209` |
| `CERTIFICADO."FECHA_M"` | 7 | `1900-01-01` (placeholder) |
| `CERTNACIMIENTO."FECHACERTIFICADO"` | 4 | anteriores a 1900 |
| `NAC_RNACIDO`, `CASOS_MMI` | 0 | limpios |

SISV no se ve afectado en la clasificación porque **la edad declarada manda sobre `FECHA_N`** (§44);
los 31 certificados se pueden depurar cuando la oficina confirme que esos nacimientos son de 1912-1988.

## 52. [ANÁLISIS 06/12/2026 — verificar en la oficina 07/12] La CIE-11 del legacy: dónde está, cómo está escrita y qué falta

La oficina informó que, por acuerdo con el nivel central, la CIE-11 se está **codificando en el mismo
campo que la CIE-10** porque el legacy no tiene CIE-11. Se revisó contra el espejo del 02/12/2026 y
contra el catálogo `catalogos_cie11` de SISV (37.211 códigos, release 2026-01).

### 52.1 Dónde vive el código

- **`sismai.CAUSA_MMEDICO.CAUSA2` / `CAUSA3`**: texto libre con el código CIE-11 de cada línea de la
  cadena (a, b, c, d; en algunos certificados 1, 2, 3). `CAUSA1` sigue siendo la descripción y a
  veces lleva el código pegado al final.
- El catálogo `sismai.CIE10` **solo tiene CIE-10** (16.664 filas, ninguna con forma CIE-11) y
  `CERTIFICADO.HCAUSABASICA` **deja de llenarse en 2022** (158 certificados en 2026, 159 en 2025, un
  puñado en 2022-2024): desde 2022 la básica ya no se marca aparte.
- **Implementación: enero de 2022.** Primer certificado codificado el `2022-01`; solo 3 casos sueltos
  en nov-dic 2021 y 8.743 certificados de 2021 sin CIE-11. Coincide con `fecha_corte_cie11` de SISV
  (`2022-01-01`). Antes de 2022 la codificación está en CIE-10 por `CAUSA_M`/`HCAUSABASICA` (21.901
  causas en 2021) y **no hace falta convertirla**.

### 52.2 Cómo está escrita (y qué hay que normalizar)

| Forma | Significado | Apariciones |
|---|---|---|
| `5C70 0` / `8B00 Z` | punto tecleado como espacio → `5C70.0` / `8B00.Z` | 101.336 |
| `2B70Z` | código exacto | 70.846 |
| `CB410Z`, `5C700` | punto perdido → `CB41.0Z`, `5C70.0` | 795 |
| `1G4I`, `8BIZ`, `BA0O` | confusión O/0, I/1, S/5 | 2.769 |
| `8B00 Z/8B22 Y`, `3A9Z&XS25` | postcoordinación CIE-11 (`/` = con, `&` = extensión): **válida** | — |
| `1 MES`, `2 AÑOS`, `MH16`, `8E4Y`, `6A90` | no resuelven contra el catálogo cargado | 3.201 (2,0 %) |

Validación sobre 159.546 apariciones (9.785 formas distintas): **97,5 % resuelven** (33,5 % exactos,
62,3 % normalizando punto/espacio, 1,7 % corrigiendo tecleo), 2,0 % no resuelven y 0,1 % son códigos
CIE-10 sueltos. El defecto dominante **no es el código, es el formato** (espacio en vez de punto).
`MH16` (513 veces) es el que más aparece sin resolver: hay que confirmar si viene de una MMS más nueva
que la cargada o es un error de tecleo.

### 52.3 Cobertura por año

| Año | Certificados | Con CIE-11 | % | Sin código |
|---|---|---|---|---|
| 2022 | 10.998 | 10.419 | 94,7 % | 579 (transición) |
| 2023 | 10.714 | 10.627 | 99,2 % | 87 |
| 2024 | 10.232 | 10.193 | 99,6 % | 39 |
| 2025 | 10.893 | 10.798 | 99,1 % | 95 |
| 2026 | 9.102 | 8.894 | 97,7 % | 208 |

**No falta ningún año**: 2022-2026 están codificados y el faltante son **1.008 certificados (1,9 %)**
repartidos en los cinco años (2022 por arranque y 2026 con ~2-3 % mensual, probablemente reciente).
El 80 % de los certificados tiene **todas** sus líneas codificadas, el 18 % solo algunas y el 1,9 %
ninguna.

### 52.4 Implicación para SISV

`importar_legacy_registros` lee solo `CAUSA_M`/`HCAUSABASICA`, por eso los **52.188 pendientes** de la
app son casi todos estos certificados que **ya están codificados en CIE-11 en el legacy**. Importarlos
con un normalizador los bajaría a ~1.250. Falta decidir la **causa básica**, porque en el legacy ya no
se marca: hoy lo único que hay es la cadena a/b/c/d.

### 52.5 Qué verificar en la oficina (07/12/2026)

Preguntas para las **codificadoras**:

1. ¿Qué línea de la cadena usan como **causa principal/básica** y cuál como **causa directa** y
   **antecedentes**? (la cadena se escribe a/b/c/d y a veces 1/2/3).
2. Cuando la cadena trae 3-4 líneas, ¿cómo deciden la básica? ¿Se aplica alguna regla o es criterio
   del codificador?
3. ¿Por qué escriben el código con espacio (`5C70 0`) y no con punto? ¿Se puede homogeneizar en la
   captura para no depender del normalizador?
4. ¿De qué fuente/versión sacan los códigos? `MH16`, `8E4Y`, `6A90`, `5B72` y `8D1Z` **no están** en
   el catálogo CIE-11 cargado en SISV (release 2026-01): ¿son de una versión más nueva o de otra
   lista?
5. Postcoordinación (`/` para «con», `&` para extensiones tipo `XS25`): ¿la usan a diario y hace falta
   conservarla en los reportes, o basta el código principal?
6. ¿Están de acuerdo con que el sistema **proponga la causa principal** comparando la cadena y
   aplicando las reglas normadas por la OMS (criterios de selección de la causa básica)? *Nombre
   exacto de la norma por confirmar* (se buscará el 07/12).

Verificar además:

- Si los **579 certificados de 2022** sin código están concentrados en un centro o en unos meses
  (aquí salieron uniformes, ~5 % mensual).
- Si los **208 de 2026** siguen pendientes por ser recientes o porque se quedaron sin codificar.
- Si el sobre al central (`T_CERTMORT`) lleva la causa en CIE-10 o ya en CIE-11: afecta lo que el
  nivel central espera recibir.

**Decisión pendiente con el usuario:** si el importador toma la **última línea de la cadena** como
básica (criterio provisional) y si SISV empieza a **sugerir** la básica aplicando las reglas de la OMS.

> **Respondido por la oficina el 22/12/2026:** ver §60 (básica = normalmente la última, por regla;
> espacio→punto es error de transcripción; códigos no resueltos = error de un dígito; `/` y `&` se
> usan; reglas OMS SP1–SP6 y M1–M12).

### 52.6 Importación como sugerencia (implementado 07/12/2026)

Comando `registros/management/commands/importar_codificacion_legacy.py` (dry-run por defecto,
`--ejecutar`, `--modelo defunciones|fichas|todas`, `--limite`, `--csv`). **No se ha ejecutado
`--ejecutar`**; la revisión va en `auditoria/codificacion_legacy_2026-12-07_v3/` (paquete
regenerable con `migracion/generar_paquete_codificacion.py`).

- **Nunca confirma:** solo escribe `sugerencia_*` (origen `LEGACY`) y, en fichas, corrige
  `version_cie`/`cie10_legacy`/`codificacion_pendiente`. No toca `codificado_por`/`codificado_en`.
- **Defunciones CIE-11:** lee `CAUSA_MMEDICO` y propone la causa que la oficina dejó en el
  `INTERVALO` de la fila `a` (51.561 certificados lo tienen; solo coincide con un `CAUSA3` en
  ~19,9 %, por eso se trata como **convención de captura**, no como regla OMS). Si esa básica no
  resuelve, el certificado queda en `sin_causa_basica` (sin inventar otra línea).
- **Defunciones CIE-10 (≤2021):** completa desde `CERTIFICADO.HCAUSABASICA` / `CAUSA_M.HCIE10`.
- **Normalización:** espacio→punto y se conservan clusters con `/` y `&` (nomenclatura CIE-11);
  no se recorta al primer código. El tallo se usa solo como respaldo de resolución/confirmación.
- **Consulta:** `ConsultaCertificadoView` no pisa sugerencias `LEGACY` y expone `sugerencia.version`.
- **Guard:** `proponer_codificacion` no pisa sugerencias `LEGACY` ni con `--rehacer`.

**Dry-run (07/12, espejo local):** defunciones 52.434 → 50.905 sugerencias (50.723 CIE-11 por
`INTERVALO` de `a` + 19 CIE-10 + 163 recuperadas por normalización) y 1.529 sin código (884
`sin_causa_basica`, 184 CIE-11, 210 CIE-10, 414 `lara_2019_2020` no están en `sismai`). Fichas
23.268 → 10.439 sugerencias (7.286 CIE-10 por renglón + 3.153 CIE-11 por cross-walk), 19.694
`version_cie` corregidas, 418 sin mapeo CIE-11, 2 sin renglón, 12.409 violentas sin código legacy.

**Fichas MM/MI (diagnóstico):** 23.268 fichas (10.859 MM/MI + 12.409 violentas), 0 con CIE y 0
pendientes en SISV; 10.857 con renglón, 9.886 con causa básica CIE-10 (9.282 resuelven contra
`catalogos_cie10`; 604 quedan en `cie10_legacy` por catálogo menor 14.362 vs 16.664). 19.694 son
anteriores al corte 2022 pero estaban con `version_cie=CIE11` por defecto. Las violentas no tienen
código en el legacy: solo se marcan pendientes con `--marcar-violentas` (decisión de oficina).

### 52.7 Corrección por feedback de la codificadora (07/12/2026)

- **No se reduce un cluster al primer código.** `5A11/BA41.Z`, `CA40 Z & XK9J` se conservan
  completos (`/` y `&` son nomenclatura CIE-11 válida). El importador normaliza espacio→punto y
  conserva el cluster; el tallo de catálogo se usa solo como respaldo de resolución/confirmación.
- **Punto vs espacio:** el legacy reemplaza `.` por espacio al teclear; la forma correcta es con punto.
- **Norma de referencia:** existe manual de normas y procedimientos para clasificar las causas,
  avalado por OMS/OPS y normas nacionales (Venezuela). La selección de la causa básica debe regirse
  por ese manual (no por “última línea” ni por heurística). Pendiente incorporar la regla formal
  cuando se confirme con la oficina.
- **Limitación actual:** SISV confirma un código de catálogo (FK). Para un cluster, la sugerencia
  muestra el cluster completo pero la confirmación guarda el tallo resoluble; el cluster queda
  preservado en `sugerencia_json`/CSV hasta soportar postcoordinación.

### 52.8 Fases E y F del EV-14 cerradas (08/12/2026)

- **Frontend (E):** `CargaDefunciones.jsx` edita la Parte I (a-d) y la Parte II (1-4) como líneas
  (`causas_detalle`), con búsqueda rápida (impreso, correlativo, cédula, nombres), filtro por
  `estado_registro`, indicador de completitud y botones **Guardar borrador** / **Guardar y enviar a
  codificación**. `utils/defuncion.js` concentra reglas puras (completitud, validación de cierre,
  secciones condicionales, mapeo de líneas) para poder probarlas. `Codificacion.jsx` muestra estado
  y clúster confirmado; la consulta ya los veía vía `presentacion.detalle_certificado`.
- **Backend:** el POST re-serializa tras guardar las líneas (antes devolvía `causas_detalle` vacío
  aunque las hubiera guardado). El cierre valida `causas_detalle` contra el cuerpo original (DRF lo
  trata como solo lectura) y la estructura de las líneas (parte/línea/orden/duplicados).
  `_guardar_causas_detalle` ya no degrada la causa básica confirmada ni borra su fila.
- **Corrección de arrastre:** la Fase A-D había aplicado por error los campos y la validación de
  defunciones a `FichaVigilanciaSerializer` (campos inexistentes en el modelo). Se restauró; la
  suite completa volvió a pasar.
- **Pruebas (F):** `registros/tests_defuncion_causas.py` (10 casos) y `utils/defuncion.test.js`
  (16 casos). Backend **474 pruebas OK**; frontend **44 OK** y `npm run build` OK.

## 53. [HECHO 09/12/2026] Refresco del espejo de la oficina con la data del envío del 08/12

- **Origen:** `exp` del 09/12 09:36 (SISMAI 1,1 GB · HISTORICO 96 MB · INBDLAR1 y TEMP 3 MB). Los 4
  `.dmp` se validaron en el servidor con `imp SHOW=Y` (350/83/10/83 objetos) y sus SHA256 coinciden
  con los copiados a `respaldo/respaldos_sismai/20261209/` (renombrados a `SISMAI.dmp`…).
- **Importación:** `DUMPDIR=respaldo/respaldos_sismai/20261209` y `WORK` nuevo. Los rechazos por
  semántica BYTE (`IMP-00019`/`ORA-12899`) se repararon en **2 vueltas** (22 columnas en 14 tablas) y
  la verificación cerró **348/348 tablas sin diferencias**.
- **Espejo:** `CERTNACIMIENTO` **442.590** (último certificado 09/12 09:28), `CASOS_MMI` **10.860**.
- **ETL completo** (dos pasadas, la segunda con **0 altas**): nacimientos **442.277** (+301),
  defunciones **193.939** (+260), fichas **23.269** (MI 10.109 / MM 749 / violenta 12.409),
  consolidados ENO **92.715** (+256), EPI-15 **21.983** (+28), registradores **3.966** (+8),
  organizaciones **995** (sin cambios), CIE pendientes **52.694** (+260); `max(fecha_emision)` =
  09/12/2026.
- **Incidente:** la primera corrida abortó con `IMP-00030` porque el `WORK` reutilizado volvió a
  copiar los `imp_*.log` del host (otro uid) y `imp`, que corre como `oracle`, no podía
  sobrescribirlos. Se limpió `/tmp/dmp` y se usó `WORK=/var/tmp/espejo_20261209`.
  **Corregido en `migracion/actualizar_espejo_pg.sh`**: antes de importar limpia
  `imp_*.log`/`counts_*.txt` de `/tmp/dmp` y hace `chown -R oracle:dba`.
- **Salidas:** `descarga/sis_salud_db_2026-12-09.dump` (221 MB) + `SHA256SUMS_2026-12-09.txt` para
  casa; respaldo previo de la BD de la oficina en `respaldo/pre_refresco_20261209.dump` (221 MB).
- **Pendiente:** aplicar el dump en casa (`aplicar_dump_oficina.sh`) y verificar el sobre del 08/12
  contra el espejo (§38).

## 54. [HECHO 09/12/2026] Muertes fetales: `MFETAL` → `es_muerte_fetal` y anexo semanal

- **Síntoma:** el certificado **4957971** (muerte del 29/01/2026, semana 4) no aparecía en el anexo
  semanal MMI. En el legacy es **`MFETAL=1`** (muerte fetal, Mateo David Cedeño Yépez, HOSP. LA
  CARUCIEÑA) y no trae `EDAD` ni `FECHA_N`.
- **Causa:** el anexo contaba «nacidos muertos» solo con `Nacimiento.nacido_vivo=False` y el detalle
  infantil exige edad o fecha de nacimiento (`dias_de_vida`); el feto no genera `Nacimiento` y no
  tiene ninguna de las dos, así que se descartaba. Además el importador **no mapeaba `MFETAL`**
  (solo `cargar_lara_2019_2020`), así que `es_muerte_fetal` quedaba en `false` y no había forma de
  distinguirla. En la semana 4 había **231** defunciones, **225** con edad y **6 fetales invisibles**
  (4957791, 4957935, 4957971, 4958186, 4958209 y 4959169); «nacidos muertos» daba 0.
- **Arreglo:** `importar_legacy_registros` mapea `como_entero(MFETAL) == 1`; el comando nuevo
  **`marcar_muertes_fetales`** (dry-run por defecto, incluido en `migracion/etl_comandos.sh`)
  sincroniza el histórico del lote `LEGACY-CERTIFICADO`; el anexo suma los fetales a
  **nacidos muertos** y los lista en **`detalle_fetal`** (tabla «Muertes fetales» en `/reportes` y
  sección `FETAL` del CSV), sin contarlos como neonatales aunque tengan edad.
- **Datos:** **3.348** certificados fetales en el espejo (**128** en 2026); backfill ejecutado:
  **3.348** marcadas y **0** desmarcadas (3.638 en total con las 290 del lote lara 2019-2020), y la
  segunda corrida quedó en 0 cambios.
- **Verificación:** semana 4 de 2026 → `nacidos_muertos` **6**, `detalle_fetal` **6** (4957971 en
  HOSP. LA CARUCIEÑA) y las columnas neonatal/infantil/1-4 sin cambios. Pruebas nuevas en
  `ReporteSemanalMMITests` (2) y extensión de la del CSV.
- **Nota:** las dos fuentes de «nacidos muertos» (`Nacimiento.nacido_vivo=False` y el certificado
  fetal) se solapan en el histórico en **2** casos de 2009-2010 con la misma fecha y centro; no se
  deduplican porque son registros distintos y el solape es anecdótico (los 73 nacimientos con
  `nacido_vivo=False` son solo de 2009-2010).

## 55. [ANÁLISIS 10/12/2026 — decidir con la encargada] En la pantalla MM / MI la semana se ve vacía cuando solo hubo una muerte fetal

- **Origen:** pregunta del 10/12/2026 por el certificado de defunción **4957971** («¿está con semana
  en blanco?»). Es el mismo caso del §54: `MFETAL=1` en el legacy, fecha 29/01/2026 → **SE 04-2026**
  (domingo 25 al sábado 31/01), sin `EDAD` ni `FECHA_N`, HOSP. LA CARUCIEÑA (org. 802).
- **Verificación (espejo del 10/12/2026):** la semana del certificado **sí está calculada** (SE 04).
  El problema no es la semana, es dónde se muestra:
  - **Anexo del telegrama (`/reportes` → Registro semanal MM/MI):** entra bien desde el §54 — suma a
    «Nac. muertos» y aparece en «Muertes fetales (detalle)» y en la sección `FETAL` del CSV.
  - **Registros → MM/MI (`/registros/mm-mi`):** no aparece. La tabla solo tiene MM, violentas y MI
    (menores de 1 año nacidos vivos); el botón «Ver certificados» se habilita con casos > 0, y en esa
    semana/centro hay 1 defunción (la fetal), 0 con edad y 0 nacimientos, así que la fila queda en
    cero y el detalle deshabilitado. En la semana 04/2026 hay **6** fetales que no se ven en esa
    pantalla (4957791, 4957935, 4957971, 4958186, 4958209 y 4959169).
- **Opciones a decidir con la encargada:**
  1. Agregar **«Fetales»** como columna y fila propia en la tabla semanal, con su listado en el
     detalle de la semana (paralelo a MM/MI).
  2. Incluir los fetales **dentro del detalle de MI**, marcados como `FETAL`, **sin sumarlos** a MI.
  3. Dejarlo como está: los mortinatos solo en el anexo.
- **Si se implementa:** no debe alterar los conteos actuales de MM/MI ni la regla de que la suma de
  las semanas del mes cuadra con el total mensual; tocar `ReportesMMMNView` (backend) y
  `RegistroMMMN.jsx` (frontend), con pruebas en `ReportesMMMNViewTests` y el test de la página.


## 56. [HECHO 16/12/2026] Refresco del espejo de la oficina con la data del 16/12

- **Origen:** `exp` del 16/12 11:15 desde `192.168.5.200` → `/home/respaldo/respaldo_20261216_1115`
  (SISMAI 1,1 GB · HISTORICO 96 MB · INBDLAR1 y TEMP 3 MB). `imp SHOW=Y` OK en los 4 esquemas
  (350/83/10/83 objetos) y SHA256 verificados tras copiarlos a
  `respaldo/respaldos_sismai/20261216/` (renombrados a `SISMAI.dmp`…).
- **Importación:** `DUMPDIR=respaldo/respaldos_sismai/20261216`, `WORK=/var/tmp/espejo_20261216`
  (nuevo, sin reutilizar el del 09/12). Rechazos BYTE reparados y verificación **348/348 tablas sin
  diferencias**.
- **ETL completo** (con `lara_2019_2020.xlsx` de la raíz): nacimientos **442.748** (+471),
  defunciones **194.129** (+190), fichas **23.280** (MI 10.871 / violenta 12.409), consolidados
  ENO **92.963** (+248), EPI-15 **22.002** (+19), registradores **3.974** (+8), organizaciones
  **995** (sin cambios), CIE-10 **14.362**. `CASOS_MMI` **10.871** (+11).
- **Salidas:** `descarga/sis_salud_db_2026-12-16.dump` (220 MB, SHA256
  `0a7eccb265f70b7ef9781dc8c980bdfebe69d7e390c22f80cb0c90ff3a7b5e41`) + `descarga/SHA256SUMS`;
  respaldo previo de la BD de la oficina `respaldo/pre_refresco_20261216.dump` (220 MB).
- **Pendrive:** copia en `/media/program/Ventoy/sisv_2026-12-16/` (dump + `SHA256SUMS.txt` +
  `LEEME.txt`), hash verificado sobre el pendrive. Queda al 100 % (107 MB libres).
- **Pendiente:** aplicar el dump en casa (`aplicar_dump_oficina.sh`) y verificar el sobre del 08/12
  y 15/12 contra el espejo (§38).

## 57. [ANÁLISIS 16/12/2026 — decidir con la encargada] Casos MMI sin certificado: no aparecen en MI

- **Pregunta:** validaron los certificados **5146401, 5146396, 5146408 y 5146406** y no salen en la
  **semana 47 MI** (22–28/11/2026).
- **Diagnóstico:** los 4 existen en `sismai."CASOS_MMI"` (no en `sismai."CERTIFICADO"`), con
  ocurrencia 23-24/11, `EDAD` 1-17 D, centro HOSP. CENTRAL UNIV. DR. ANTONIO MARIA PINEDA y MSDS en
  la nota; se cargaron al legacy el 14-15/12 (YASMINMORB). El refresco del 16/12 ya los trajo a
  SISV como fichas `LEGACY-MMI` (ids 197144–197147). **MI se cuenta desde `Defuncion`
  (certificados, `views.py:1817`)**, no desde `CASOS_MMI`: en la semana 47 hay 43 defunciones y
  ninguna con edad <1 año, por eso MI = 0. En 5146390–5146415 `CERTIFICADO` solo tiene 5146404,
  5146405, 5146407, 5146410, 5146414 y 5146415, todos adultos.
- **Barrido (10.871 CASOS_MMI vs CERTIFICADO, 16/12/2026):** 3.352 coinciden por nº MSDS+año,
  1.983 por nombre+fecha, 24 con nº solo en certificado de otro año y **5.512 sin certificado**
  (2009-2015 concentra la mayor parte; `NUMEROMSDS` está vacío antes de 2022). Por año reciente:
  **2024: 12** (10 MI + 2 MM), **2025: 4** (MI), **2026: 14** (13 MI + 1 MM), de los cuales 8
  `CASOS_MMI` son de la semana 47 (7 <1 año). Parte del "sin certificado" reciente tiene
  certificado con **typo** de número, año o nombre (p. ej. cert 4965585 vs MMI 4965583; cert
  4832280 vs 4862280; cert 9555732 vs 4955732; cert 4861616 sin número en MMI): ver detalle en el
  informe.
- **Informe:** `auditoria/informe_mmi_sin_certificado_2026-12-16.md` (metodología, cuadro por año,
  los 33 casos 2024-2026 y propuesta).
- **Propuesta (no se ha cambiado código ni definiciones):**
  1. Crear `conciliar_mmi` (dry-run, `--ejecutar`, `--csv` BOM, tests) con clasificación
     `CUADRA` / `DIFERENCIA` / `SOLO_MMI` por año-semana-centro (`DOCUMENTO.TIPO = 23`), acta en
     `auditoria/` y documentación en `conciliacion.md`.
  2. Entregar a la oficina el listado `SOLO_MMI` 2024-2026 para que confirmen si existen los
     certificados y los registren en `CERTIFICADO` (o en SISV Carga de defunciones). No escribir en
     Oracle.
  3. Si hay MI sin certificado que nunca lo tendrán: decisión explícita. Recomendado: MI oficial
     sigue desde certificados y los `CASOS_MMI` sin certificado se muestran en columna/aviso
     separado «sin certificado» (no suman al total), como MM. Ampliar la fuente de MI requeriría
     decisión documentada en `definiciones-datos.md`.
  4. Semana 47: pedir constancia de los 7 certificados MMI <1 año y cargarlos.

## 58. [HECHO 21/12/2026] Sobre legacy: `T_EVENTOS` con `STATUS`/`AMS`, `T_CERTNACI` con `VALIDADO`/`ID_OLD` y validadores corregidos

Cierra las brechas de datos/estructura de la comparación del sobre real del **15/12/2026**
(`routlar1_15122026_1253.ZIP`) contra el generador SISV:

- **`exportar_rutalara.py`**: `T_EVENTOS.csv` ahora lleva las **6 columnas** del DDL real
  (`TABLA|EVENTO|FECHA|ID|STATUS|AMS`), leyendo `STATUS` y `AMS` de `sismai.EVENTOS`; los valores
  nulos se emiten vacíos. `_valor_csv` centraliza el formato de fechas/números. **No se tocó la
  selección de filas** (último evento INSERT/UPDATE en la ventana).
- **`rutarala_spec.json` y `00_ddl_temp_04082026.sql`**: `T_CERTNACI` incorpora al final
  `VALIDADO` (`NUMBER(1,0)`) e `ID_OLD` (`NUMBER`), total **32 columnas**.
- **`generar_ctl_sqlldr.py`**: `T_EVENTOS_COLUMNAS` pasa a las 6 columnas; el `.ctl` de
  `T_EVENTOS` carga `STATUS` y `AMS` (con `NULLIF`, sin FILLER). `T_CERTNACI` ya generaba `.ctl`
  con 32 columnas.
- **Validadores en `migracion/simulacion/`**:
  - `preparar_entorno_validacion.sh`: `imp` usa `FROMUSER=${FROMUSER:-TEMP}` (los sobres se
    exportan con `owner=TEMP`; antes usaba el esquema de validación y fallaba).
  - `validar_sobre.py`: recorta cada campo del manifiesto `T_EVENTOS` (SQL*Plus rellena los IDs
    con espacios) antes de comparar; `comparar_contenido.py` hace lo mismo para `tocados`.
  - `extraer_contenido_iso.py`: lista `FECHAS` completa (todas las columnas DATE reales), parte
    los `SELECT` en líneas ≤1800 caracteres (evita `SP2-0027` en `T_CERTMORT`) e incluye
    `T_CERTNACI` en la extracción.
- **Pruebas:** `migracion/tests_generar_ctl.py` (17 pruebas: DDL real de `T_CERTNACI`/`T_EVENTOS`,
  `.ctl` de 6 columnas y columnas nullable omitidas) y backend
  `ExportarRutalaraSanearTests`/`ExportarRutalaraSpecTests` (7 pruebas: línea de evento con
  `STATUS`/`AMS`, nulos, formato de valores y 32 columnas de `T_CERTNACI`).
- **Verificación contra el sobre real del 15/12** (entorno `ENV1512` en Oracle local + espejo):
  `validar_sobre.py` → sel. **23/23** exacta, columnas **82/82** exactas; `T_EVENTOS` **9.713**
  filas idénticas en 6 campos (0/20261250 8.973; 0/20261249 740); `T_CERTNACI` **496** filas
  idénticas en 32 campos (con `VALIDADO`/`ID_OLD` vacíos); `generar_ctl_sqlldr.py` → 83 `.ctl`,
  **18.653** filas, `T_EVENTOS.ctl` con 6 columnas y `T_CERTNACI.ctl` con 32; `extraer_contenido_iso.py`
  sin `SP2-0027` ni errores salvo el `ORA-00904 "ID"` esperado de `T_ORGGEOG` (tabla vacía sin `ID`).
- **Pendientes que permanecen:** reproducción exacta de los logs
  `replLAR1.log`/`copyhistlar1.log`/`bloqlar1.log` y generación del `.dmp` con el `exp` 10g de
  oficina (bloqueo de permisos sobre `TEMP`, §39.6.7). `T_AUDITORIA` quedó cerrada en §59.

## 59. [HECHO 21/12/2026] `T_AUDITORIA` completa: `SMP_JOB_HISTORY_U` en el espejo y exportada por SISV

Cierra la última brecha de datos del sobre real del **15/12/2026** (`routlar1_15122026_1253.ZIP`,
continuación de §58):

- **Contrato legacy (`migracion/cliente_windows/cr_repli.sql`):** `TEMP.T_AUDITORIA` se arma con
  `SELECT ID,NOMBREFORMA,NOMBRETABLA,EVENTO,NOMBREREGISTRO,IDREGISTRO,PC,HUSUARIO,FECHA_OPE,STATUS
  FROM SISMAI.SMP_JOB_HISTORY_U WHERE STATUS IS NULL AND TO_CHAR(FECHA_OPE,'YYYY') >= '2019'`.
  Viaja completa en cada sobre y no depende de `EVENTOS`.
- **Espejo:** `SMP_JOB_HISTORY_U` se había excluido del espejo inicial por el filtro de ruido
  `SMP_*`. Se añade explícitamente sin cambiar la exclusión general de `SMP_*`:
  `migracion/espejo_agregar_smp_job_history_u.sql` crea `"sismai"."SMP_JOB_HISTORY_U"` de forma
  idempotente y `migracion/actualizar_espejo_pg.sh` lo ejecuta antes de `espejo_generar.py`, para
  que `imp`, `export.sql`, los conteos y la carga a PostgreSQL la incluyan (**349/349** tablas del
  espejo; SISMAI **257**; `SMP_JOB_HISTORY_U` **2.299.488** filas). Se regeneró
  `backend/legacy/models_legacy.py` (`manage.py mapear_legacy`): **431** tablas en los 4 esquemas
  del mapa (sismai/inbdlar1/legacy/historico), y `legacy/tests.py` refleja el nuevo total.
- **Generador:** `exportar_rutalara.py` (`_sql_auditoria`) emite `T_AUDITORIA.csv` con las 10
  columnas del spec leyendo `sismai."SMP_JOB_HISTORY_U"` con el filtro legacy (`STATUS IS NULL`,
  `TO_CHAR(FECHA_OPE,'YYYY') >= '2019'`, `ORDER BY ID`). Si falta la tabla falla con un mensaje
  claro que indica aplicar el SQL y refrescar el espejo.
- **Validadores:** `migracion/simulacion/extraer_contenido_iso.py` ya no salta `T_AUDITORIA`
  (solo `T_EVENTOS`); `migracion/simulacion/validar_sobre.py` actualiza el mensaje.
- **Pruebas:** backend `ExportarRutalaraSpecTests.test_t_auditoria_se_exporta_completa_sin_eventos`
  y `migracion/tests_generar_ctl.py` (`test_ddl_real_t_auditoria_tiene_diez_columnas`; total **18**).
- **Verificación contra el sobre real del 15/12 (`ENV1512`):**
  - `T_AUDITORIA` **9.634** filas idénticas campo a campo (10 columnas) al CSV real extraído del
    sobre, incluidos `PC`, `HUSUARIO`, `FECHA_OPE` y `STATUS` vacío.
  - `generar_ctl_sqlldr.py` genera los **83** `.ctl` (**28.287** filas en la simulación: 9.713 de
    `T_EVENTOS`, 9.634 de `T_AUDITORIA` y 8.940 de las tablas event-driven); `T_AUDITORIA.ctl`
    lleva `SKIP=1`, las 10 columnas y `FECHA_OPE DATE "YYYY-MM-DD HH24:MI:SS"`.
  - En el dump del 16/12 esas 9.634 filas ya tienen `STATUS=1`; para reproducir la ventana se
    simuló temporalmente `STATUS=NULL` en el espejo y se restauró a los valores originales,
    comprobado contra Oracle local: **76** filas filtradas originales, **329** `STATUS IS NULL`
    y **2.299.488** filas totales.
- **Pendientes que permanecen:** reproducción exacta de los logs
  `replLAR1.log`/`copyhistlar1.log`/`bloqlar1.log` y generación del `.dmp` con el `exp` 10g de
  oficina (bloqueo de permisos sobre `TEMP`, §39.6.7).


## 60. [RESPUESTAS OFICINA 22/12/2026] CIE-11 del legacy: causa básica por reglas OMS (SP1–SP6, M1–M12) y normalización

Respuestas de las codificadoras a las seis preguntas del §52.5:

| # | Pregunta (§52.5) | Respuesta de la oficina |
|---|---|---|
| R1 | Qué línea de la cadena es la causa principal/básica | **Normalmente la última** de la cadena (a/b/c/d); las anteriores son directa y antecedentes. |
| R2 | Cómo deciden la básica con 3–4 líneas | **Por regla** (no por criterio libre). |
| R3 | Por qué escriben el punto como espacio (`5C70 0`) | **Error de transcripción**: debe ser `.`. El normalizador espacio→punto es correcto; la captura debería homogeneizarse. |
| R4 | Códigos que no están en el catálogo CIE-11 (`MH16`, `8E4Y`, `6A90`, `5B72`, `8D1Z`) | **Son errores**: les falta un dígito. No son de una versión más nueva. Hay que **ubicarlos y corregirlos con el codificador**. |
| R5 | Uso de postcoordinación `/` y `&` | **Se usan** a diario; hay que **conservarla** en la sugerencia, el reporte y la confirmación. |
| R6 | ¿SISV puede sugerir la básica aplicando reglas OMS? | **Sí**; los nombres de las reglas son **SP1–SP6** (selección) y **M1–M12** (modificación). |

**Implicaciones y pendientes que quedan abiertos:**

- **Selección de la básica (R1, R2, R6):** `importar_codificacion_legacy.elegir_basica` hoy toma la
  convención `INTERVALO` de la fila `a` (`INTERVALO_A`), no la cadena ni las reglas. Debe pasar a
  proponer la básica aplicando **SP1–SP6** y luego **M1–M12** sobre las líneas del certificado,
  usando «última línea» solo como punto de partida general. Falta conseguir el texto/tablas
  oficiales de las reglas (manual OMS/OPS) y las agrupaciones de códigos que usan las M; no están
  en el repo. Mientras tanto `INTERVALO_A` queda como aproximación provisional y hay que
  contrastarla contra la regla.
- **Códigos sin resolver (R4):** generar el listado de códigos CIE-11 que no resuelven
  (`~3.201` apariciones, `2,0 %`; los más frecuentes `MH16`, `8E4Y`, `6A90`, `5B72`, `8D1Z`) con
  frecuencia y certificados, para ubicar el dígito faltante con el codificador. No adivinar el
  código ni tratarlos como versión más nueva.
- **Postcoordinación (R5):** la confirmación hoy guarda solo el tallo de catálogo (FK); falta
  soportar el cluster completo (`/` y `&`) en la confirmación, reportes y exportación, no solo en
  `sugerencia_json`/`codigo_cluster`.
- **Normalización (R3):** el normalizador ya convierte espacio→punto; falta verificar que no queden
  espacios residuales y que la captura nueva use `.`.
- **Estado de la importación:** `importar_codificacion_legacy --ejecutar` sigue **sin ejecutarse**;
  se mantiene que SISV solo sugiere y la confirmación es humana (§52.6).

**Fase 3 implementada (22/12/2026):** cliente `codificacion_oms/services/oms_icd_service.py`
(`urllib`, DORIS, `codeinfo`, `autocode`, mapeo CIE-10 y validación de entidades) y comando
`procesar_codificacion_legacy` (`--modelo defuncion|ficha|nacimiento|todos`, `--limite`, `--lote`,
`--dry-run`, `--solo-pendientes`). Escribe solo en las tablas nuevas de `codificacion_oms`
(lote, resultado vigente y `CodigoCIE11NoResuelto`); no toca `registros_*` ni Oracle. La prueba
`--dry-run --limite=50` sobre mortalidad real consultó 50 certificados (49 validados, 1 discrepancia
por regla M1 de DORIS, 2 con CIE-11 manual y 3 con sufijo legacy `.X`) sin escribir en la BD.
Antes de una corrida real hay que aplicar la migración de `codificacion_oms` en el espejo local.

## 61. [HECHO 22/12/2026] Refresco del espejo del 22/12 y codificación OMS Fase 4 (API + auditoría)

### Refresco del espejo (22/12/2026)

- **Origen:** `respaldo_total.sh` del 22/12; 4 dumps copiados a
  `respaldo/respaldos_sismai/20261222/` con SHA256 verificado (`SISMAI.dmp` 1,1 GB,
  `HISTORICO.dmp` 97 MB, `INBDLAR1.dmp` 3,0 MB, `TEMP.dmp` 2,2 MB).
- **Importación:** `WORK=/var/tmp/espejo_20261222` (nuevo), `imp SHOW=Y` OK, rechazos BYTE reparados
  y verificación **349/349 tablas sin diferencias** (`tablas: oracle=349 pg=349 diferencias=0`).
  `SMP_JOB_HISTORY_U` **2.307.925** filas, `CASOS_MMI` **10.878**, `CERTNACIMIENTO` **443.247**.
- **ETL completo** (`bash migracion/etl_comandos.sh --ejecutar`, log
  `/tmp/opencode/etl_20261222.log`): nacimientos **442.934** (+186), defunciones **194.234**
  (+105), fichas **23.287** (+7; MI 10.125 / MM 751 / violenta 12.409), consolidados ENO
  **93.199** (+236), EPI-15 **22.129** (+127), registradores civiles **3.978** (+4),
  organizaciones **995** (sin cambios), CIE-10 **14.362**.
- **Salidas:** `descarga/sis_salud_db_2026-12-22.dump` (269 MB, SHA256
  `60a6862b382b45f5c7f0bd0bbbe76fd1c9360c4720f6de3426b03b8a4864060d`) + `descarga/SHA256SUMS`;
  respaldo previo de la BD de la oficina `respaldo/pre_refresco_20261222.dump` (269 MB).
- **Sobre del 22/12** (`routlar1_22122026_1235.ZIP`): validado en `ENV2212` con
  `validar_sobre.py` → **24/24** tablas con selección exacta y **82/82** columnas exactas. El sobre
  traía 4 eventos de `RENGLON_CASOSMM` (2 filas en `T_RCASOSMM`) y ese mapeo faltaba en
  `rutarala_spec.json`; se añadió `RENGLON_CASOSMM → T_RCASOSMM` con prueba en
  `ExportarRutalaraSpecTests`. También se separaron `CREATE USER` y `GRANT` en
  `migracion/simulacion/preparar_entorno_validacion.sh` (juntos daban `ORA-00911` en el Oracle local).

### Codificación OMS Fase 4 (22/12/2026)

- **Migración:** aplicada `codificacion_oms.0001_initial` en PostgreSQL real; solo creó
  `codificacion_oms_lotecodificacionoms`, `codificacion_oms_resultadocodificacionoms` y
  `codificacion_oms_codigocie11noresuelto`. No se tocaron tablas ni datos del legacy.
- **API DRF** (`backend/codificacion_oms/api/`): permisos `puede_codificar` o `puede_configurar` y
  alcance por organización (CENTRO por `organizacion_id`, REGIONAL por `estado`):
  - `GET /api/codificacion-oms/resumen/` — KPIs globales y último lote.
  - `GET /api/codificacion-oms/lotes/` — historial de lotes.
  - `GET /api/codificacion-oms/resultados/` — paginado y filtrable por `estado_validacion`,
    `clasificacion_sanitizacion`, `modulo`, búsqueda (`q`), discrepancias y errores de
    transcripción; por defecto solo `es_vigente=True` (`?historicos=1` o `?vigente=0` incluye
    históricos). Devuelve comparación lado a lado, errores de transcripción y reglas SP1–SP8/M1–M12.
  - `POST /api/codificacion-oms/resultados/{id}/reprocesar/` — reevalúa un registro individual
    contra `sisv_icd_api`; crea lote nuevo, marca el resultado anterior como no vigente y acepta
    `codigo` opcional como override en memoria sin tocar el registro original.
  - `GET /api/codificacion-oms/no-resueltos/` y `PATCH /api/codificacion-oms/no-resueltos/{id}/` —
    revisión y corrección manual de `CodigoCIE11NoResuelto`.
- **Frontend:** ruta aislada `/codificacion/auditoria-oms` con enlace «Auditoría OMS»; KPIs,
  filtros rápidos (discrepancias, errores de transcripción, revisión humana), tabla y modal lado a
  lado *Manual Legacy* vs *DORIS*, errores tipográficos, reglas SP/M, reproceso y sección de no
  resueltos.
- **Pruebas:** `codificacion_oms` **68 pruebas OK**; `manage.py check` OK y
  `makemigrations --check --dry-run` sin cambios; frontend **58 pruebas OK** y `npm run build` OK.
  Suite backend completa: **565 pruebas OK** (`EXIT=0`, log `/tmp/opencode/suite_backend_fase4.log`);
  la prueba nueva de `RENGLON_CASOSMM` se ejecutó aparte (`ExportarRutalaraSpecTests` 3/3 OK; total
  **566**).
- **Piloto real:** `ICD_API_URL=http://127.0.0.1:8090 ./.venv/bin/python backend/manage.py
  procesar_codificacion_legacy --modelo defuncion --limite=200` → EXIT=0, **Lote #1**
  `MORTALIDAD COMPLETADO`: **200 procesados, 194 validados automáticos, 3 discrepancias, 3
  requieren revisión humana, 0 errores API, 4 con errores de transcripción corregidos y 3 códigos
  no resueltos** (`J18.9, J96.0`, `J22, J96.0, J80`, `J96.0`). Verificación de endpoints contra
  PostgreSQL real con `admin`: `/resumen/`, `/lotes/`, `/resultados/` (paginación, filtros,
  discrepancias y errores de transcripción) y `/no-resueltos/` responden 200 con los datos
  esperados.
- **Pendiente:** revisar los 3 códigos no resueltos con el codificador, ampliar la corrida piloto y
  hacer commit/push cuando se autorice (los cambios de Fase 4 y documentación están sin commit).
