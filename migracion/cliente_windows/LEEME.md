# Cliente Windows del legacy — scripts corregidos (13/11/2026)

Copia versionada de los `.sql` que arman `TEMP.T_*` en la fase `repl` del cliente Windows
(`SistemaTransferencia.exe`). **El original vive en el share `\\SRVSIS\Salud\SISMAI\` y en el disco
del PC que ejecuta la transferencia**; aquí se conserva la copia corregida para no volver a perder la
corrección.

Origen de la copia: `/home/salud/Aplicaciones/Dbadoc/replica/scripts/` del servidor legacy
(`192.168.5.200`), tomada el 01/12/2026. No se modificó nada al copiarla: son los archivos que están
en producción desde el 13/11/2026.

## Por qué existen estos archivos

Entre el 08/09/2026 y el 10/11/2026 el sobre `routlar1` viajó con **4 archivos** y sin
`TEMP.T_CERTNACI`. La causa fueron dos erratas en estos scripts:

| Script | Antes (roto) | Ahora (corregido) | Consecuencia del error |
|---|---|---|---|
| `cr_repli.sql` | `SPOOL T:\rout<SID>\replLAR1.log;` | `SPOOL C:\RoutLar1\replLAR1.log;` | `T:` no existe o no es escribible → `SP2-0606`; el quinto archivo del sobre (`replLAR1.log`) nunca se generaba |
| `cr_repli.sql` (línea 129) | `...VALIDADO,IDOLD` | `...VALIDADO,ID_OLD` | `ORA-00904` al crear `TEMP.T_CERTNACI`; el cliente no aborta y sigue con las otras 82 tablas |
| `r_naccer.sql` (rama de natalidad, líneas 74 y 91) | `DOC_RECORD.IDOLD` | `DOC_RECORD.ID_OLD` | `ORA-00904` en el `INSERT`/`UPDATE` de `T_CERTNACI` de natalidad |

`replLAR1.log` lleva **`LAR1` en mayúsculas** (no `repllar1.log`). El `SPOOL` lo escribe en el disco
del Windows (`C:\RoutLar1`), no en el Linux: por eso ningún cron del servidor lo genera.

## Diferencias exactas respecto al original (2021)

```
cr_repli.sql (38085 bytes, 83 CREATE TABLE):
  1:    SPOOL T:\rout<SID>\replLAR1.log;  ->  SPOOL C:\RoutLar1\replLAR1.log;
  129:  ...,VALIDADO,IDOLD               ->  ...,VALIDADO,ID_OLD

r_naccer.sql (4351 bytes):
  74:   ID_OLD = DOC_RECORD.IDOLD       ->  ID_OLD = DOC_RECORD.ID_OLD
  91:   ...,DOC_RECORD.IDOLD);           ->  ...,DOC_RECORD.ID_OLD);
```

Respaldos que dejó la corrección en el servidor: `cr_repli.sql.bak_20261113_spool`,
`cr_repli.sql.bak_20261112` y `r_naccer.sql.bak_20261113_idold`.

## Evidencia de que funciona

Los sobres del **17/11** y **24/11/2026** salieron con **5 archivos**, `replLAR1.log` y **83 tablas**
(incluida `T_CERTNACI`), frente a las 4/82 del 10/11. Detalle en `docs/operacion/envio-central.md`
y `PENDIENTES.md` §34.3/§50.

## Al desplegar en un Windows nuevo

1. Copiar `cr_repli.sql` y `r_naccer.sql` sobre los del share o del disco del cliente.
2. Crear `C:\RoutLar1\` y dar escritura al usuario que corre la tarea programada.
3. Comprobar que el `.bat` recoge `replLAR1.log` de ese directorio (si lo copiaba de `T:`, corregir la
   ruta).
