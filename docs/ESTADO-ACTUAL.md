# Estado actual del proyecto (06/12/2026)

## Envío al central — **operativo**

- El sobre sale con **5 archivos** (incluye `replLAR1.log`) y **`T_CERTNACI`** desde el 17/11/2026;
  verificado en los sobres del 17/11 y 24/11 (83 tablas, 0 de las 5 en el del 10/11).
- El defecto de 4 archivos (08/09 → 10/11) quedó cerrado: dos erratas en los `.sql` del cliente
  Windows (`IDOLD` → `ID_OLD` y `SPOOL T:` → `C:\RoutLar1`). Detalle en `operacion/envio-central.md`.
- Servidor nuevo (VM `sismai-lara`, Oracle 10.1.0.3.0): estructura idéntica — SISMAI 350, INBDLAR1
  83, HISTORICO 10, **TEMP 83** (ya con `T_CERTNACI`).
- **Pendiente:** no consta la verificación del sobre del **01/12**; el próximo sale el **martes 08/12**
  (la réplica corre hacia el mediodía; los anteriores salieron ~13:07).

## Datos

- Espejo local refrescado al **02/12/2026** (`descarga/sis_salud_db_2026-12-02.dump`, 227 MB, con
  `SHA256SUMS`); ETL aplicado en casa el 02/12 23:03.
- Nacimientos **441.976**, defunciones **193.679**, fichas de vigilancia **23.268**, consolidados ENO
  **75.500**, consolidados EPI-15 **17.011**, registradores **4.189**, CIE-10 en catálogo **14.362**,
  organizaciones **425** (421 centros).
- **El lote 2019-2020 se recuperó el 06/12/2026** copiando sus 17.371 filas desde la base de la
  oficina del mismo dump (`sis_salud_db_oficina`), con el catálogo CIE idéntico: se añadieron sin `id`
  para no chocar con los 3.911 ids ya usados. Con eso la base local cuadra con la oficina
  (193.679 = 193.679) y no quedó ningún CIE huérfano. **El `lara_2019_2020.xlsx` no está en el
  equipo** (nunca se versionó y no aparece en ninguna carpeta), así que ese lote ya no se puede
  recargar con `cargar_lara_2019_2020`; si la oficina lo envía, el comando no duplicará nada
  (idempotente por `legacy_id`).
- Codificación CIE: **141.491** codificadas / **52.188** pendientes (16.957 y 414 de ellas, de
  2019-2020).
- Backfills al día: `completar_numero_certificado` 100 % (193.679/193.679) y `numero_planilla`
  441.546/441.976 (las 430 sin planilla vienen así del legacy, por confirmar).
- **Sugerencias de codificación**: la última corrida es del **11/11**, anterior al refresco y al
  lote 2019-2020, así que las 52.188 pendientes no tienen propuesta (`proponer_codificacion` hay que
  repetirlo).
- **La CIE-11 de 2022-2026 está codificada en el legacy** (en `CAUSA_MMEDICO.CAUSA2/CAUSA3`, no en el
  catálogo `CIE10`): 50.931 de los 51.939 certificados (98,1 %) tienen código, y el 97,5 % de los
  valores resuelven contra `catalogos_cie11` tras normalizar el punto/espacio. **SISV no lo importa**
  porque el ETL solo lee `CAUSA_M`/`HCAUSABASICA`: ahí está el grueso de los 52.188 pendientes.
  Detalle y **verificación pendiente en la oficina** en `PENDIENTES.md` §52.
- **Los consolidados ENO/EPI-15 de casa no son «menos» que los de la oficina**: la base de la
  oficina tiene **991 organizaciones CENTRO** (creadas por versiones anteriores del ETL) frente a las
  **421 oficiales** de casa, así que agrupa en más filas. Los conteos por organización coinciden
  (`HOSP. LA CARUCIEÑA` 1.065 = 1.065 consolidados; `AMB. LA PAZ` 196 = 196 EPI-15) y volver a correr
  el ETL no creó nada nuevo (0 consolidados, 0 filas).

## Pendientes por dueño

### Casa / servidor

| Tema | Qué falta |
|---|---|
| Importar la CIE-11 del legacy | Leer `CAUSA_MMEDICO.CAUSA2/CAUSA3` en el ETL con normalizador (punto/espacio, tecleo) y decidir la causa básica: bajaría los 52.188 pendientes a ~1.250 |
| Sugerencias de codificación | `proponer_codificacion` sobre lo que quede pendiente (la última corrida es del 11/11; ~1-2 h en segundo plano) |
| Base temporal | `sis_salud_db_oficina` quedó del último `aplicar_dump_oficina.sh`; borrarla cuando no se use (`--limpiar`) |
| Refresco semanal | Mantener el ciclo martes/miércoles (`oficina_refrescar_y_exportar.sh` + `aplicar_dump_oficina.sh`) |

### Oficina / servidor legacy

| Tema | Qué falta |
|---|---|
| Sobre del 01/12 | Verificar que salió con los 5 archivos y `T_CERTNACI`; revisar el del 08/12 |
| Comparación del sobre | Cuadrar los conteos del `routlar1` contra el espejo tras el refresco (§38) |
| Rol por módulo §46 | Revisar en oficina la atribución de los usuarios legacy |
| Sobre SISV (§39.6) | Autorizar `INSERT` en `TEMP` (hoy `respaldo` tiene 0) o usar la cuenta de `TEMP` |
| Seguridad legacy | `REVOKE` del rol `DBA` a `SISMAI`/`TEMP` y rotar claves de `System.cfg` |

### Usuario

| Tema | Qué falta |
|---|---|
| Registradores civiles | Enviar el requerimiento (`docs/requerimiento-registros-civiles.md`) y entregar la lista oficial; falta el importador |
| Talonarios de despacho | Decidir el §24.4 (serie vs `registro_numero`) y empezar a capturar entregas: la tabla está en 0 y el legacy no las tiene |
| PAI (§30) | Definir qué debe registrar el programa de inmunizaciones |
| Datos 2019-2021 (§22.9) | Ubicar la información que el nivel central habría cargado en otro formato |
| Producción (§11) | Decidir el despliegue en Proxmox 9.2 |

## Verificación

- Backend: **441 pruebas OK** (`DJANGO_DB_ENGINE=sqlite DJANGO_SECRET_KEY=test-key manage.py test`
  desde `backend/`).
- Frontend: **28 pruebas OK** (`npm test`) y `npm run build`.
- Contenedor `sisv_app` sano en `:8020`.
