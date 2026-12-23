# Envío al nivel central (el sobre `routlar1`)

> **Estado 01/12/2026: operativo.** Los sobres del 17/11 y 24/11 salieron con **5 archivos**, 83
> tablas y `T_CERTNACI`. Se sigue enviando cada martes desde el cliente Windows.

## Qué es el sobre

ZIP `routlar1_<fecha>_<id>.ZIP` con 5 archivos:

| Archivo | Origen | Peso |
|---|---|---|
| `routlar1.dmp` | `exp` de Oracle 10.1 sobre el esquema `TEMP` | 99,5 % del sobre |
| `routlar1.log` | log del propio `exp` | ~12 KB |
| `bloqlar1.log` | log del motor legacy | ~100 B |
| `copyhistlar1.log` | log del motor legacy | ~165 B |
| **`replLAR1.log`** | *spool* de `sqlplus` de la fase `repl` (arma `TEMP.T_*`) | ~24 KB |

⚠ El quinto archivo se llama **`replLAR1.log`** (con `LAR1` en mayúsculas), no `repllar1.log`.

El central espera el `.dmp` binario de `exp`; importado como `TEMP` → usuario `LEGACY`. Su SQL está
en claro (82 → **83** `CREATE TABLE`, 85 `CREATE INDEX`), así que la barrera es el **envoltorio**,
no el contenido.

## Historia y cierre del defecto de 4 archivos (§34)

Entre el **08/09/2026** y el **10/11/2026** el sobre viajó con **4 archivos y sin `T_CERTNACI`**.
El motivo no era la VM, el respaldo, el Oracle ni el empaquetado, sino **dos erratas en los `.sql`
de la fase `repl`** del cliente Windows:

| Script | Decía | Debía decir | Consecuencia |
|---|---|---|---|
| `cr_repli.sql` (maestro) y `cr_naccer.sql` (natalidad) | `IDOLD` | **`ID_OLD`** | `ORA-00904` al crear `TEMP.T_CERTNACI`; el cliente no aborta y sigue con las otras 82 tablas |
| ambos | `SPOOL T:/…` | **`C:\RoutLar1\…`** | `T:` no existe o no se puede escribir → `SP2-0606` (no es error SQL) y el `replLAR1.log` nunca se escribe |

**Corrección aplicada (13/11/2026):** en el servidor
`/home/salud/Aplicaciones/Dbadoc/replica/scripts/cr_repli.sql` (línea 1:
`SPOOL C:\RoutLar1\replLAR1.log;`, `T_CERTNACI` en línea 127, 83 `CREATE TABLE`) y `r_naccer.sql`
con `ID_OLD`; y en el computador desde donde corre `SistemaTransferencia.exe` (ruta
`C:\RoutLar1`). Respaldos: `cr_repli.sql.bak_20261113_spool` y
`r_naccer.sql.bak_20261113_idold`. Una copia versionada vive en `migracion/cliente_windows/`.

**Verificación (01/12/2026):**

| Sobre | Archivos | `T_CERTNACI` | Tablas en el `.dmp` |
|---|---|---|---|
| `routlar1_10112026_1541.ZIP` | 4 | no | 82 |
| `routlar1_17112026_1228.ZIP` | **5** | **sí** | **83** |
| `routlar1_24112026_136.ZIP` | **5** | **sí** | **83** |

Los ZIP se archivan en `/home/informatica/Documentos/puente/` de la estación de oficina.

## Servidor nuevo (VM `sismai-lara`) — estructura verificada 01/12/2026

Oracle 10.1.0.3.0, instancia `lar1`, listener solo en `192.168.5.200:1521` (conectar a
`//192.168.5.200:1521/bdlar1`; `localhost` da `ORA-12541`).

| Esquema | Tablas |
|---|---|
| `SISMAI` | 350 |
| `INBDLAR1` | 83 |
| `HISTORICO` | 10 |
| `TEMP` | **83** (antes 82; ya incluye `T_CERTNACI`) |

- Última réplica: tablas `TEMP` creadas **24/11 12:37**; ventana de `T_EVENTOS`
  17/11 14:26 → 24/11 12:23.
- Contenido: `T_EVENTOS` 9.320 · `T_CERTNACI` 353 · `T_CERTMORT` 260 ·
  `T_MADRNACI`/`T_RNACNACI` 353.
- `SISMAI.EVENTOS` sigue capturando (máximo del día a las 08:14).
- **El envío del martes 01/12 estaba pendiente al cierre de esta revisión** (la réplica corre hacia
  el mediodía; los sobres anteriores salieron ~13:07). Verificar: 5 archivos, `replLAR1.log` con
  contenido y `T_CERTNACI` presente.

## Contrato de selección (validado §38, 20/10/2026)

Comparando los sobres reales del 14/10 y 20/10 con `manage.py exportar_rutalara`:

- **Regla de selección exacta:** 22/22 tablas event-driven, 0 diferencias de IDs. Viaja el estado
  consolidado de cada fila cuyo **último evento en la ventana es INSERT(1)/UPDATE(2)**; DELETE no
  viaja. `T_EVENTOS` del `.dmp` es el manifiesto exacto.
- **Estructura de columnas:** 81/82 exactas en esa fecha; ahora el sobre trae `T_CERTNACI`, así que
  la referencia es **82/83**.
- **Contenido:** sin discrepancias de lógica; lo que difiere es frescura del espejo y artefactos de
  formato de fecha.
- Herramientas reutilizables en `migracion/simulacion/` (`preparar_entorno_validacion.sh`,
  `validar_sobre.py`, `extraer_contenido_iso.py`, `comparar_contenido.py`). Corregidas el
  21/12/2026: `imp` usa `FROMUSER=TEMP`, los IDs del manifiesto se recortan y la extracción de
  contenido parte los `SELECT` largos y cubre todas las columnas `DATE`.
- **Verificación 21/12/2026 (sobre del 15/12):** 23/23 tablas con selección exacta, **82/82**
  estructuras de columnas exactas, 81 tablas de contenido sin diferencias lógicas (`T_ORGGEOG`
  está vacía y sin `ID`), `T_EVENTOS`
  9.713 filas idénticas en sus 6 columnas, `T_CERTNACI` 496 filas idénticas en sus 32 columnas y
  **`T_AUDITORIA` 9.634 filas idénticas en sus 10 columnas** (desde `SISMAI.SMP_JOB_HISTORY_U`,
  filtro `STATUS IS NULL` y año ≥ 2019; ver §59 de `PENDIENTES.md`). Sin brechas de datos ni
  estructura en el sobre del 15/12.
- **Verificación 22/12/2026 (sobre del 22/12, `routlar1_22122026_1235.ZIP`):** **24/24** tablas con
  selección exacta y **82/82** columnas exactas en `ENV2212`. El sobre trajo 4 eventos de
  `RENGLON_CASOSMM` (2 filas en `T_RCASOSMM`); faltaba ese mapeo en `rutarala_spec.json` y se
  añadió `RENGLON_CASOSMM → T_RCASOSMM` con su prueba (ver §61 de `PENDIENTES.md`).

## Lado SISV: producir el sobre propio (pendiente, no bloqueante)

SISV **produce CSV, no el `.dmp`**. La vía decidida (§39.6) es usar el Oracle 10g intermedio:
`exportar_rutalara` (CSV) → `generar_ctl_sqlldr.py` (`.ctl`) → `cargar_temp_sqlldr.sh` (`sqlldr` +
`replLAR1.log`) → `exp` sobre `TEMP`.

- El software existe y produce un `.log` de carga que sirve de quinto archivo.
- **Bloqueo:** la cuenta `respaldo` tiene **0 privilegios sobre `TEMP`** (verificado 01/12/2026:
  `all_tab_privs` sin filas para `table_schema='TEMP'`). Para que SISV empaquete hace falta
  autorización de `INSERT` (o la cuenta de `TEMP`).
- `generar_ctl_sqlldr.py` **ya no salta `T_CERTNACI`**: la tabla existe en el DDL del espejo y en el
  sobre real desde el 17/11.
- **Estructura completa (21/12/2026):** `exportar_rutalara` emite `T_EVENTOS.csv` con sus 6
  columnas (`TABLA|EVENTO|FECHA|ID|STATUS|AMS`, tomando `STATUS`/`AMS` de `sismai.EVENTOS`) y
  `T_CERTNACI.csv` con sus 32 columnas (incluye `VALIDADO` e `ID_OLD`). `generar_ctl_sqlldr.py`
  carga las 6 columnas de `T_EVENTOS` y las 32 de `T_CERTNACI` sin columnas NULL implícitas.
- **`T_AUDITORIA` (21/12/2026):** `exportar_rutalara` la emite completa (9.634 filas en el sobre
  del 15/12) desde `sismai."SMP_JOB_HISTORY_U"`, con el filtro legacy `STATUS IS NULL` y
  `TO_CHAR(FECHA_OPE,'YYYY') >= '2019'`; la tabla se crea con
  `migracion/espejo_agregar_smp_job_history_u.sql` y el pipeline la incluye en el espejo
  (2.299.488 filas; 349 tablas). `generar_ctl_sqlldr.py` genera su `.ctl` de 10 columnas.
- Los logs `bloqlar1`/`copyhistlar1` **no se reproducen** (son del motor legacy); el sobre ya viaja
  con ellos desde siempre y el central no ha objetado.
- En el repo **no existe importador del sobre** (solo `exportar_rutalara`); leer el `routlar1` se
  hizo con `imp` de Oracle.

## Archivos del cliente Windows (versionados)

`migracion/cliente_windows/` guarda `cr_repli.sql` y `r_naccer.sql` corregidos, con un `LEEME.md`
que explica el origen y el diff. **Los `.sql` originales viven en el share y en el disco del
cliente; el repo conserva la copia para no volver a perder la corrección.**

## Seguridad de la sincronización (legacy)

- `SISMAI.EVENTOS` es la **cola viva**; `EVENTOS_SINC` es la vieja (congelada desde el 21/09/2026).
- `EVENTOS_SINC` no tiene restricciones ni índices: sin clave `(TABLA,ID)` una reejecución duplica
  en silencio.
- Natalidad: falta el **encolado**, no el exportador (`cr_repli_nata.sql` solo arma `TEMP.*` desde
  eventos ya encolados). Los `pl*` originales son defectuosos; usar
  `migracion/encolar_natalidad_legacy.sql` (1.295.152 eventos, ~45 min, modo seguro por defecto,
  **nunca** junto a `crear.sql`).
- `SISMAI` y `TEMP` tienen el rol `DBA` siendo cuentas de aplicación y `System.cfg` tiene la clave en
  texto plano: el `REVOKE` y la rotación están **pendientes de autorización**.
