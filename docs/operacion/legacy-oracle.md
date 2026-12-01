# Servidor legacy (Oracle 10g) y cliente Windows

> Producción: `192.168.5.200`, Oracle 10.1.0.3.0, SID `lar1`, base `bdlar1`, host `sismai-lara`
> (VM). **No modificar sin autorización expresa.**

## Acceso

- **Solo lectura:** `ssh respaldo@192.168.5.200` + `export ORACLE_HOME=/opt/oracle ORACLE_SID=lar1`
  + `sqlplus -s respaldo/respaldo`.
- **Conexión:** solo funciona **Easy Connect con el servicio `bdlar1`**:
  `sqlplus -s respaldo/respaldo@//192.168.5.200:1521/bdlar1`.
  - usuario/clave a secas → `ORA-12162`.
  - `@lar1` → `ORA-12154` (no hay alias TNS).
  - `@//host:1521/lar1` → `ORA-12514` (`lar1` es el SID; el servicio se llama `bdlar1`).
  - `@//localhost:1521/bdlar1` → `ORA-12541`: el listener solo escucha en `192.168.5.200`.
- **DBA:** la única cuenta con DBA es la del SO `oracle` (`sqlplus / as sysdba`). El usuario facilitó
  su clave el 09/10/2026; se guarda en `legancy_conf/credenciales.env`
  (`SISV_SSH_USUARIO_DBA`/`SISV_SSH_CLAVE_DBA`) y **solo** se usa para lo autorizado (§22.3). El
  usuario `respaldo` sirve para `exp`/`imp` (`USERID=respaldo/respaldo`) pero no compila objetos
  ajenos.
- **`NLS_LANG`:** sin definirlo, `sqlplus` falla con *Error 6 initializing SQL* / *sp1\<lang\>.msb
  not found* (parece de permisos y no lo es). La base es `WE8ISO8859P1`; forzar `AL32UTF8`.
- `legancy_conf/credenciales.env` (ignorado por git) tiene host, usuarios y `NLS_LANG`; los scripts
  de `migracion/` lo leen solos.

## Alcance de `respaldo`

Lee 443 de las 525 tablas del legacy: **SISMAI 350 / INBDLAR1 83 / HISTORICO 10**. **No ve `TEMP`**
(83 tablas `T_*`): no aparece en `ALL_TABLES` y cualquier consulta da `ORA-00942`. Tampoco puede
escribir en `TEMP` (0 privilegios verificados el 01/12/2026).

`respaldo` tiene `EXP_FULL_DATABASE`: puede `exp owner=TEMP` sin DBA si se le concede lectura.

## Estructura y frescura (01/12/2026)

- `SISMAI.EVENTOS` es la **cola viva** y se alimenta a diario (máximo del día a las 08:14).
- `SISMAI.EVENTOS_SINC` es la **cola vieja**: congelada desde el 21/09/2026 09:08 (DROP+recreate),
  16.741 filas de solo 3 tablas. No es la que corre.
- `HISTORICO.ERRORES_SINC` sin filas.
- La fase `repl` arma `TEMP.T_*` desde `SISMAI.EVENTOS` cada martes; luego el cliente Windows
  empaqueta el `.dmp` con `exp`.
- El colapso de captura 2019-2021 es **real en el origen** (defunciones ~1.000/mes → 11-95;
  nacimientos ~2.800/mes → 5-398 y sin recuperarse). PostgreSQL cuadra mes a mes con Oracle:
  **no hay nada que reextraer**. Para descartar el origen está
  `migracion/diagnostico_hueco_2019_2021.sh` (solo lectura).

## Respaldo

- `migracion/respaldo_total.sh` produjo los 4 `.dmp` (SISMAI 1.023 MB / HISTORICO 91 MB / INBDLAR1
  2,9 MB / TEMP 16 KB) con `imp SHOW=Y FROMUSER=` confirmando que se leen.
- El parfile lleva `OWNER=` **sin** `FULL=Y` (son excluyentes: `EXP-00026`) y la espera del export se
  hace por la **línea de fin del log**, no por PID (`exp` fork-ea y `kill -0` miente).
- En el servidor nuevo, `~/respaldo` guarda `BDSISMAI.DMP` + `BDSISMAI.LOG` diarios y
  `bkdlar1_<DDMMAA>.tgz` (≈198 MB/día). No guarda sobres `routlar1`.

## Cliente Windows (`SistemaTransferencia.exe`)

- Vive en el share `\\SRVSIS\Salud\SISMAI\` (y en el disco del PC que lo ejecuta). Es el que arma el
  sobre: corre la fase `repl` (`SincFich/*/cr_repli*.sql`) y el `exp` de `TEMP`.
- Los `.sql` **no están en este repositorio**; la copia corregida está en
  `migracion/cliente_windows/`.
- El quinto archivo (`replLAR1.log`) lo produce el `SPOOL` de `sqlplus` en el **disco del Windows**
  (`C:\RoutLar1`), no en el Linux: por eso no hay ningún cron en el servidor que lo genere.
- Guía oficial en el share: `SISMAI/GUIAS/Guia_Transferencia_Y_Sincronizaciones_Win.pdf` (y
  `NEW_CLIENT/Guia_Transferencia_Y_Sincronizaciones_Win.pdf`).
- En la prueba del 11/11/2026 con un Windows 10 de 32 bits instalado desde cero se reprodujo el
  defecto de 4 archivos, lo que descartó la VM, el respaldo y la instalación: era el paquete/guía.
  La causa raíz quedó en las dos erratas de arriba.

## Diferencias de datos que hay que recordar

- `CERTIFICADO.STATUS` es **0/1, nunca `NULL`**.
- `CERTIFICADO.HPRESENCIAEMBARAZO IN (1,2)` = muerte materna (aviso del certificador, subcuenta).
- El filtro de nacimientos es por `NAC_RNACIDO.FECHANACIMIENTO`, **no** por
  `CERTNACIMIENTO.FECHACERTIFICADO` (los certificados tardíos abundan: 1.499 desde agosto frente a
  23 con nacimiento en el periodo).
- `DOCUMENTO.TIPO = 23` en los documentos MMI (no 1).
- `DOCUMENTO.PERIODO` no es una semana: es un número de formulario con rangos solapados.
- `SISMAI.EVENTOS_SINC` no tiene restricciones ni índices: una reejecución duplica en silencio.

## Seguridad pendiente de autorización

- `SISMAI` y `TEMP` tienen el rol `DBA` siendo cuentas de aplicación.
- `System.cfg` tiene la clave en texto plano con permisos `-rw-r--r--`.
- El `REVOKE` y la rotación de claves **no se han ejecutado**.
