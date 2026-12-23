# Espejo del legacy y ETL

SISV no escribe en Oracle: clona la data del legacy en PostgreSQL y construye todo encima. El espejo
se refresca **cada martes o miércoles**.

## Flujo semanal oficina ↔ casa

Dos scripts, uno por lado, con lista negra explícita para no tener que recordar qué traer.

### 1. `migracion/oficina_refrescar_y_exportar.sh` (en la oficina)

Oracle vivo → espejo crudo en PostgreSQL + `espejo_extra` → `pg_dump -Fc` a `descarga/` con
`SHA256SUMS`.

- `HACER_RESPALDO=1` exporta además el Oracle con `respaldo_total.sh`.
- **No corre el ETL por defecto**; con `HACER_ETL=1` sí lo corre y con `HACER_TERRITORIO=1`
  regenera `territorio_apn`.
- `MONTAR=1` si la raíz del equipo está sin espacio.

### 2. `migracion/aplicar_dump_oficina.sh` (en casa)

`newgrp docker -c "..."`; **dry-run por defecto**, `--ejecutar` aplica.

1. Verifica SHA256.
2. Restaura en `sis_salud_db_oficina`.
3. **Guarda contra regresión**: aborta si el espejo de la oficina viene con menos filas (salvo
   `--forzar`).
4. Reemplaza el espejo crudo local (`sismai`/`inbdlar1`/`historico`; conserva `legacy`).
5. Copia `espejo_extra`.
6. **Corre el ETL en casa** (ver `etl_comandos.sh`).

`--solo-certificados` es el camino rápido aditivo (`aplicar_dump_oficina.py`, resuelve centro por
`establecimiento`). **Nunca trae** `territorio_apn` (estática) ni tablas de la app; el refresco es
aditivo y conserva la codificación CIE y la configuración.

### `migracion/etl_comandos.sh` (fuente única del ETL)

La lista de comandos del paso ETL vive aquí y la invocan los dos lados (paso 6 del script de casa y
el script de la oficina con `HACER_ETL=1`), para que «correr el ETL en la oficina» no se vuelva a
olvidar. Dry-run por defecto, `--ejecutar` aplica, `--solo-certificados` es el camino rápido.

Incluye: `importar_legacy_registros`, `marcar_muertes_fetales` (mapea `CERTIFICADO.MFETAL` en
las defunciones ya cargadas, §54), `importar_legacy_vigilancia`,
`recuperar_establecimiento_defuncion`, `asignar_organizacion_legacy`,
`completar_numero_certificado`, `completar_edad_defuncion`, `completar_nacimiento_legacy`,
`dividir_nombres_nacimiento` (separa «apellidos + nombres» del legacy en madre, padre y recién
nacido; §35), `completar_transcritor_nacimiento|defuncion|ficha`, `sembrar_registradores_legacy`.

## Dos fallos silenciosos del primer refresco completo (05/11/2026) — corregidos

### `imp` perdía 194 filas sin fallar

El `.dmp` de `exp` recrea las columnas como `VARCHAR2(n BYTE)` e `imp` **ignora
`NLS_LENGTH_SEMANTICS`** (del cliente y del servidor): en una base `AL32UTF8` un texto con acentos
ocupa 2 bytes por carácter y la fila que llega al límite se rechaza con `IMP-00019`/`ORA-12899`,
pero `imp` **sigue y termina «successfully with warnings»**. La verificación de conteos del pipeline
no lo detecta (compara el Oracle local ya mutilado contra PostgreSQL, no contra el origen).

Arreglo integrado como **paso 4b**: `migracion/espejo_reparar_rechazos.py` lee los `imp_*.log`,
pasa las columnas a `VARCHAR2(n CHAR)` con el `maximum` del propio error, **deshabilita los triggers
del esquema** (quedan `INVALID` y bloquean con `ORA-04098`), hace `TRUNCATE` + reimport por parfile
con `IGNORE=Y` e **itera**, porque un registro puede chocar con varias columnas.

Resultado del día: **348/348 tablas sin diferencias**, `CERTNACIMIENTO` 440.833 / `NAC_MADRE`
440.850 / `CASOS_MMI` 10.798.

### `importar_legacy_vigilancia` no era idempotente

El `bulk_create` de las fichas `LEGACY-MMI`/`LEGACY-VIOLENTA` reventaba en la segunda corrida
(`UniqueViolation` en `codigo_notificacion`) y, con `set -e`, dejaba el resto del ETL sin correr.
Ahora `_cargar_fichas_masivas` hace **UPSERT** (`update_conflicts=True`,
`unique_fields=["codigo_notificacion"]`, `update_fields=CAMPOS_FICHA`): el refresco actualiza la
ficha en vez de duplicarla.

## Estado del espejo al 05/11/2026 (refresco anterior)

`exp` del 04/11, `MONTAR=1` porque la raíz estaba al 100 %: nacimientos **440.520**, defunciones
**192.631**, consolidados ENO **91.464** (filas 563.486), EPI-15 **21.558**, fichas **23.207**
(MMI 10.798 + violenta 12.409), CIE codificadas **141.214** / pendientes **51.417**, registradores
**3.915**. Semana **43** completa (267 consolidados de morbilidad + 1 de mortalidad; el origen tiene
353 documentos ENO) y **44 sin consolidar** (el último documento es del 04/11).

Dump para casa: `descarga/sis_salud_db_20261105.dump` + `SHA256SUMS`.

## Estado del espejo al 02/12/2026 (último aplicado en casa)

Dump `descarga/sis_salud_db_2026-12-02.dump` (227 MB, con `SHA256SUMS`), aplicado con
`migracion/aplicar_dump_oficina.sh`; el ETL de casa corrió el **02/12 a las 23:03** y se repitió
completo el 06/12 (0 altas: estaba al día). Nacimientos **441.976**, defunciones **193.679**, fichas
de vigilancia **23.268**, consolidados ENO **75.500** (275 orgs), EPI-15 **17.011**, registradores
**4.189**, CIE-10 en catálogo **14.362**, organizaciones **425** (421 centros).

El dump trae además la base de la app de la oficina, que quedó restaurada en la base temporal
**`sis_salud_db_oficina`** (el script no se corrió con `--limpiar`). También es la referencia para
comparar, pero ojo: es una app distinta — **991 organizaciones CENTRO** frente a las 421 oficiales de
casa, 1 usuario y 3.958 registradores. Sirve para contar certificados, no para comparar agregados.

### El lote 2019-2020 y por qué los consolidados no coinciden (06/12/2026)

| Tema | Casa | Oficina | Diferencia | Por qué |
| --- | --- | --- | --- | --- |
| Defunciones | 176.308 → **193.679** | 193.679 | 0 | **Resuelto**: se copiaron las 17.371 de `lote_id = LARA-2019-2020` |
| Consolidados ENO | 75.500 | 92.459 | 16.959 | Granularidad de organizaciones |
| Consolidados EPI-15 | 17.011 | 21.955 | 4.944 | Granularidad de organizaciones |

- **`lara_2019_2020` recuperado sin el xlsx.** El cargador de §27.8 no está en `etl_comandos.sh` y
  el `lara_2019_2020.xlsx` **no está en el equipo** (nunca se versionó). Se recuperó copiando las
  17.371 filas desde la base de la oficina del mismo dump: catálogo CIE-10/CIE-11 idéntico (mismo
  hash), sin organización ni usuarios enlazados, y **sin `id`** porque 3.911 de esos ids ya estaban
  usados en casa. Resultado: 193.679 defunciones (= oficina), 141.491 codificadas / 52.188
  pendientes, 0 CIE huérfanos. Si la oficina manda el xlsx, `cargar_lara_2019_2020` no duplica
  (idempotente por `legacy_id`).
- **Los consolidados ENO/EPI-15 no son un hueco.** Se volvió a correr el ETL completo el 06/12
  (`etl_comandos.sh --ejecutar`) y creó **0 consolidados y 0 filas**: casa está al día. La diferencia
  con la oficina es que su base tiene **991 organizaciones CENTRO** (creadas por versiones anteriores
  del ETL) frente a las **421 oficiales** de casa, así que reparte los mismos casos en más filas. Los
  conteos por organización coinciden (`HOSP. LA CARUCIEÑA` 1.065 = 1.065; `AMB. LA PAZ` 196 = 196).

Lo demás del ETL quedó completo: `completar_numero_certificado` al 100 % (193.679) y `numero_planilla`
441.546/441.976 (las 430 restantes vienen sin planilla del legacy).

## Estado del espejo al 09/12/2026 (refresco en la oficina)

`exp` del 09/12 09:36 (SISMAI 1,1 GB · HISTORICO 96 MB · INBDLAR1 y TEMP 3 MB), importado con
`DUMPDIR=respaldo/respaldos_sismai/20261209` y un `WORK` nuevo; los rechazos por semántica BYTE se
repararon en **2 vueltas** (22 columnas / 14 tablas) y la verificación quedó **348/348 tablas sin
diferencias**.

- `CERTNACIMIENTO` **442.590** (último certificado 09/12 09:28), `CASOS_MMI` **10.860**.
- ETL completo y repetido (segunda pasada con **0 altas**): nacimientos **442.277** (+301),
  defunciones **193.939** (+260), fichas **23.269** (MI 10.109 / MM 749 / violenta 12.409),
  consolidados ENO **92.715** (+256), EPI-15 **21.983** (+28), registradores **3.966** (+8),
  organizaciones **995** (sin cambios), CIE pendientes **52.694** (+260).
- Dump para casa: `descarga/sis_salud_db_2026-12-09.dump` (221 MB) + `SHA256SUMS_2026-12-09.txt`.
- Respaldo previo de la BD de la oficina: `respaldo/pre_refresco_20261209.dump`.

### Tercer fallo (09/12/2026): `IMP-00030` al reutilizar `WORK`

`imp` escribe su log en el directorio actual (`/tmp/dmp`). Si se reutiliza el `WORK` de una corrida
anterior, el `docker cp "$WORK/."` vuelve a copiar los `imp_*.log` del host, que quedan con otro uid;
`imp` (usuario `oracle`) no puede sobrescribirlos y aborta con
`IMP-00030: failed to create file imp_SISMAI.log`. Se resolvió borrando `/tmp/dmp` y usando
`WORK=/var/tmp/espejo_<fecha>`. **Arreglo aplicado en `actualizar_espejo_pg.sh`**: antes de importar
se borran los `imp_*.log`/`counts_*.txt` viejos de `/tmp/dmp` y se ajusta el dueño a `oracle`.

## Estado del espejo al 16/12/2026 (refresco en la oficina)

`exp` del 16/12 11:15 (SISMAI 1,1 GB · HISTORICO 96 MB · INBDLAR1 y TEMP 3 MB), copiado a
`respaldo/respaldos_sismai/20261216/` con SHA256 verificado; `WORK=/var/tmp/espejo_20261216` y
`imp SHOW=Y` OK (350/83/10/83 objetos). Rechazos BYTE reparados y verificación **348/348 tablas sin
diferencias**. `CASOS_MMI` **10.871**.

- ETL completo (con `lara_2019_2020.xlsx`): nacimientos **442.748** (+471), defunciones
  **194.129** (+190), fichas **23.280** (MI 10.871 / violenta 12.409), consolidados ENO **92.963**
  (+248), EPI-15 **22.002** (+19), registradores **3.974** (+8), organizaciones **995** (sin
  cambios), CIE-10 **14.362**.
- Dump para casa: `descarga/sis_salud_db_2026-12-16.dump` (220 MB) + `descarga/SHA256SUMS`.
- Respaldo previo de la BD de la oficina: `respaldo/pre_refresco_20261216.dump` (220 MB).
- Copia en pendrive: `/media/program/Ventoy/sisv_2026-12-16/` (hash verificado; pendrive al 100 %).
- **`SMP_JOB_HISTORY_U` (21/12/2026):** tabla excluida antes por el filtro de ruido `SMP_*`, necesaria
  para `TEMP.T_AUDITORIA`. `migracion/espejo_agregar_smp_job_history_u.sql` la crea de forma
  idempotente y `actualizar_espejo_pg.sh` la aplica antes de `espejo_generar.py`; el espejo local
  quedó con **349 tablas** (SISMAI 257) y `SMP_JOB_HISTORY_U` **2.299.488** filas.

## Estado del espejo al 22/12/2026 (refresco en la oficina)

`respaldo_total.sh` del 22/12; los 4 dumps se copiaron a `respaldo/respaldos_sismai/20261222/` con
SHA256 verificado (`SISMAI.dmp` 1,1 GB, `HISTORICO.dmp` 97 MB, `INBDLAR1.dmp` 3,0 MB, `TEMP.dmp`
2,2 MB). Importación con `WORK=/var/tmp/espejo_20261222`, `imp SHOW=Y` OK, rechazos BYTE reparados y
verificación **349/349 tablas sin diferencias** (`tablas: oracle=349 pg=349 diferencias=0`;
`SMP_JOB_HISTORY_U` **2.307.925** filas, `CASOS_MMI` **10.878**, `CERTNACIMIENTO` **443.247**).

- ETL completo (`etl_comandos.sh --ejecutar`, log `/tmp/opencode/etl_20261222.log`): nacimientos
  **442.934** (+186), defunciones **194.234** (+105), fichas **23.287** (+7; MI 10.125 / MM 751 /
  violenta 12.409), consolidados ENO **93.199** (+236), EPI-15 **22.129** (+127), registradores
  civiles **3.978** (+4), organizaciones **995** (sin cambios), CIE-10 **14.362**.
- Dump para casa: `descarga/sis_salud_db_2026-12-22.dump` (269 MB, SHA256
  `60a6862b382b45f5c7f0bd0bbbe76fd1c9360c4720f6de3426b03b8a4864060d`) + `descarga/SHA256SUMS`.
- Respaldo previo de la BD de la oficina: `respaldo/pre_refresco_20261222.dump` (269 MB).
- **Sobre del 22/12 (`routlar1_22122026_1235.ZIP`):** validado en `ENV2212` con
  `validar_sobre.py`: **24/24** tablas con selección exacta y **82/82** columnas exactas. El sobre
  trajo 4 eventos de `RENGLON_CASOSMM` (2 filas en `T_RCASOSMM`); faltaba ese mapeo en
  `rutarala_spec.json` y se añadió (`RENGLON_CASOSMM → T_RCASOSMM`) con su prueba. También se
  separaron `CREATE USER` y `GRANT` en `preparar_entorno_validacion.sh` (juntos daban `ORA-00911`).

## Centros que la oficina agrupa y el certificado separa

Los dos `HOSP. DR. PASTOR OROPEZA` (IVSS/Barquisimeto vs Carora) comparten la org 800 de la oficina;
casa los separa por `establecimiento` (org 22 Carora / org 426 IVSS). `asignar_organizacion_legacy`
ahora prioriza el nombre **exacto** sobre el normalizado (su `normalizar()` borra los paréntesis y
colapsaba ambos centros en uno).

## Recuperación del hueco MM/MN (ventana del 29/09/2026)

La captura se cortó el 02/08/2026; el centro siguió generando sobres, así que los datos existen en
el sistema del centro y no llegaron a PostgreSQL. El orden importa: no se carga antes de extraer ni
se concilia antes de cargar.

| Paso | Qué | Cómo |
|---|---|---|
| 0 | Pre-vuelo | `migracion/preflight_ventana.sh` |
| 1 | Bajar del Oracle 10g | `migracion/extraer_mm_mn_roto.sh` + `.sql` |
| 2 | Cargar en PostgreSQL | `manage.py cargar_mm_mn_roto` |
| 3 | Conciliar | `/reportes` + acta en `auditoria/` |

- **`preflight_ventana.sh`** (sin red): comprueba que no haya un `exp`/`expdp` corriendo, que exista
  un dump de hoy posterior a las 13:00, que el `routlar1_*.ZIP` más reciente traiga sus 5 archivos y
  calcula el `DESDE` recomendado desde lo último cargado. Sale con código 1 si hay fallos.
  Variables: `DIR_RESPALDO`, `DIR_SOBRES`, `HORA_RESPALDO`, `SOLAPES`, `DESDE`, `RESPALDO=0`.
- **`extraer_mm_mn_roto.sh`**: **solo lectura** (`SELECT` + `SPOOL`); no toca `SISMAI.EVENTOS_SINC`
  ni la cola. Escribe 12 CSV con `;` en `salida_mm_mn_<fecha>/`. El encabezado lo pone el propio SQL
  (`SELECT 'ID;FECHA_M;...' FROM DUAL`), así que el orden de columnas se lee por nombre y, si falta
  una, aborta diciendo cuál. Modo local o remoto (`HOST=192.168.5.200`, `sshpass`/`expect`).
  `DESDE=01/08/2026` por defecto, `SIMULAR=1` para ver qué haría. `WHENEVER SQLERROR EXIT`: si una
  consulta falla, borra los CSV parciales. **El manifiesto cuenta líneas físicas** (cada total
  incluye su fila de encabezado).
- **`manage.py cargar_mm_mn_roto --directorio <dir> [--ejecutar] [--limite N]`**: sin `--ejecutar`
  solo informa.
  - **Idempotente** por `registro_numero` (`LEG-CERT-{id}` / `LEG-RN-{id}`).
  - **No pisa trabajo humano**: el CIE revisado y `codificacion_pendiente=False` se conservan, y un
    valor vacío nunca borra uno que ya había.
  - La organización se resuelve por **nombre de establecimiento** dentro del árbol Lara (raíces
    67754 / 3441583108). Si el catálogo no trae las raíces **aborta**. Las que falten se crean con
    código `LEGCSV-nnnn`.
  - `--limite` aplica a los **datos**, nunca a los catálogos.
  - **No se cargan** `nacimiento_tardio`, `casosmmi`, `renglon_casosmm` ni `renglon_casosmi`: no hay
    modelo en `registros`; quedan como evidencia.
  - El MN del tablero y del acta sale de `Defuncion`, no de `renglon_casosmi`.

## Notas de migración Oracle → PostgreSQL

- `oracledb` en modo Thin falla por cifrados obsoletos: usar `sqlplus`/`exp` nativos. Modo Thick
  con Instant Client antiguo solo si es imprescindible.
- openSUSE 11.4 no soporta sintaxis moderna: comandos tradicionales.
- Verificar `ORACLE_HOME` y `ORACLE_SID` antes de invocar `sqlplus`.
- Mapeo: `NUMBER`→INTEGER/DECIMAL, `VARCHAR2`→VARCHAR, `DATE`→TIMESTAMP/DATE.
- Encoding: la base es `WE8ISO8859P1`; forzar `NLS_LANG=...AL32UTF8` en `sqlplus`.
- No hay código fuente del sistema antiguo: todo se deduce de la BD.
