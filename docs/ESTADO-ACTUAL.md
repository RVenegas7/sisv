# Estado actual del proyecto (01/12/2026)

## Envío al central — **operativo**

- El sobre sale con **5 archivos** (incluye `replLAR1.log`) y **`T_CERTNACI`** desde el 17/11/2026;
  verificado en los sobres del 17/11 y 24/11 (83 tablas, 0 de las 5 en el del 10/11).
- El defecto de 4 archivos (08/09 → 10/11) quedó cerrado: dos erratas en los `.sql` del cliente
  Windows (`IDOLD` → `ID_OLD` y `SPOOL T:` → `C:\RoutLar1`). Detalle en `operacion/envio-central.md`.
- Servidor nuevo (VM `sismai-lara`, Oracle 10.1.0.3.0): estructura idéntica — SISMAI 350, INBDLAR1
  83, HISTORICO 10, **TEMP 83** (ya con `T_CERTNACI`).
- **Pendiente hoy:** verificar el sobre del martes 01/12 (la réplica corre hacia el mediodía; los
  anteriores salieron ~13:07).

## Datos

- Espejo local congelado al **05/11/2026** (`descarga/sis_salud_db_20261105.dump`): nacimientos
  440.520, defunciones 192.631, consolidados ENO 91.464, EPI-15 21.558, fichas 23.207, CIE
  codificadas 141.214 / pendientes 51.417.
- El refresco semanal §32 **no se ha vuelto a aplicar en casa**; hoy es martes y toca.
- La captura en el origen está viva (eventos hasta hoy 08:14).

## Pendientes por dueño

### Oficina / servidor

| Tema | Qué falta |
|---|---|
| Refresco semanal | Correr `oficina_refrescar_y_exportar.sh` + `etl_comandos.sh` y traer el dump |
| Backfills tras el refresco | `completar_numero_certificado`, `completar_edad_defuncion`, `completar_nacimiento_legacy`, `sembrar_registradores_legacy` |
| Codificación en lote | `proponer_codificacion` sobre ~124.700 con `cie10_legacy` ≈ 2h50m (segundo plano) |
| Rol por módulo §46 | Revisar en oficina la atribución de los usuarios legacy |
| Sobre SISV (§39.6) | Autorizar `INSERT` en `TEMP` (hoy `respaldo` tiene 0) o usar la cuenta de `TEMP` |
| Seguridad legacy | `REVOKE` del rol `DBA` a `SISMAI`/`TEMP` y rotar claves de `System.cfg` |

### Usuario

| Tema | Qué falta |
|---|---|
| Registradores civiles | Enviar el requerimiento (`docs/requerimiento-registros-civiles.md`) y entregar la lista oficial; falta el importador |
| PAI (§30) | Definir qué debe registrar el programa de inmunizaciones |
| Datos 2019-2021 (§22.9) | Ubicar la información que el nivel central habría cargado en otro formato |
| Producción (§11) | Decidir el despliegue en Proxmox 9.2 |

## Verificación

- Backend: **438 pruebas OK** (`DJANGO_DB_ENGINE=sqlite DJANGO_SECRET_KEY=test-key manage.py test`
  desde `backend/`).
- Frontend: **28 pruebas OK** (`npm test`) y `npm run build`.
- Contenedor `sisv_app` sano en `:8020`.
