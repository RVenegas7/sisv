# Estado actual del proyecto (22/12/2026)

## Envío al central — **operativo**

- El sobre sale con **5 archivos** (incluye `replLAR1.log`) y **`T_CERTNACI`** desde el 17/11/2026;
  verificado en los sobres del 17/11 y 24/11 (83 tablas, 0 de las 5 en el del 10/11).
- El defecto de 4 archivos (08/09 → 10/11) quedó cerrado: dos erratas en los `.sql` del cliente
  Windows (`IDOLD` → `ID_OLD` y `SPOOL T:` → `C:\RoutLar1`). Detalle en `operacion/envio-central.md`.
- Servidor nuevo (VM `sismai-lara`, Oracle 10.1.0.3.0): estructura idéntica — SISMAI 350, INBDLAR1
  83, HISTORICO 10, **TEMP 83** (ya con `T_CERTNACI`).
- Sobres verificados: **15/12** (23/23 selección exacta, 82/82 columnas, contenido idéntico) y
  **22/12** (24/24 selección exacta, 82/82 columnas; se añadió el mapeo faltante
  `RENGLON_CASOSMM → T_RCASOSMM`). **Pendiente:** verificación documentada de los sobres del
  **01/12** y **08/12** y cuadrar sus conteos contra el espejo (§38).

## Datos

- **Espejo local (oficina) al 22/12/2026**: refresco con `WORK=/var/tmp/espejo_20261222`,
  `imp SHOW=Y` OK y verificación **349/349 tablas sin diferencias**; `SMP_JOB_HISTORY_U`
  **2.307.925** filas, `CASOS_MMI` **10.878**, `CERTNACIMIENTO` **443.247**. ETL completo:
  nacimientos **442.934** (+186), defunciones **194.234** (+105), fichas **23.287** (MI 10.125 /
  MM 751 / violenta 12.409), consolidados ENO **93.199** (+236), EPI-15 **22.129** (+127),
  registradores **3.978** (+4), organizaciones **995** (sin cambios), CIE-10 **14.362**.
- **Dump para casa:** `descarga/sis_salud_db_2026-12-22.dump` (269 MB, SHA256
  `60a6862b382b45f5c7f0bd0bbbe76fd1c9360c4720f6de3426b03b8a4864060d`) + `descarga/SHA256SUMS`;
  respaldo previo de la BD de la oficina `respaldo/pre_refresco_20261222.dump` (269 MB).
- **Sobre del 22/12** (`routlar1_22122026_1235.ZIP`): validado en `ENV2212` → **24/24** tablas con
  selección exacta y **82/82** columnas exactas. Se añadió el mapeo faltante
  `RENGLON_CASOSMM → T_RCASOSMM` en `rutarala_spec.json` (el sobre traía 4 eventos y 2 filas de
  `T_RCASOSMM`).
- **Muertes fetales:** mapeadas a `Defuncion.es_muerte_fetal` (3.351 en el legacy, 3.641 marcadas
  en la app); la semana 4 de 2026 pasa de 0 a 6 nacidos muertos (§54).
- **Lote 2019-2020:** recuperado el 06/12/2026 desde `sis_salud_db_oficina` (17.371 filas, sin `id`
  para no chocar con los ids ya usados; `lara_2019_2020.xlsx` no está en el equipo). La base local
  cuadra con la oficina en defunciones.
- **Consolidados ENO/EPI-15:** los de la oficina tienen más filas porque su base tiene 991
  organizaciones CENTRO frente a las 421 oficiales de casa; los conteos por organización coinciden
  y el ETL de casa no crea filas nuevas.
- **Codificación OMS (DORIS) — Fase 4 implementada (22/12/2026):** tablas nuevas
  `codificacion_oms_lotecodificacionoms`, `codificacion_oms_resultadocodificacionoms` y
  `codificacion_oms_codigocie11noresuelto`; API DRF en `/api/codificacion-oms/` (`resumen`, `lotes`,
  `resultados`, `resultados/{id}/reprocesar`, `no-resueltos`) y pantalla aislada
  `/codificacion/auditoria-oms`. Corrida piloto real con 200 defunciones (Lote #1): **200
  procesados, 194 validados automáticos, 3 discrepancias, 3 requieren revisión humana, 0 errores
  API, 4 con errores de transcripción corregidos y 3 códigos no resueltos** (`J18.9, J96.0`,
  `J22, J96.0, J80`, `J96.0`). Detalle en `PENDIENTES.md` §61.

## Pendientes por dueño

### Casa / servidor

| Tema | Qué falta |
|---|---|
| Codificación OMS Fase 4 | Implementada y probada (piloto de 200 defunciones); falta revisar los 3 códigos no resueltos con el codificador y ampliar la corrida más allá de 200. Sin commit/push por instrucción |
| Importar la CIE-11 del legacy | Respuestas de oficina recibidas (§60): básica por reglas OMS SP1–SP6 y M1–M12; falta implementar la selección sobre la cadena, soportar `/` y `&` en la confirmación y listar los códigos con dígito faltante para corregir con el codificador. `importar_codificacion_legacy --ejecutar` aún no se ha corrido |
| Sugerencias de codificación | `proponer_codificacion` sobre lo que quede pendiente (la última corrida es del 11/11; ~1-2 h en segundo plano) |
| Base temporal | `sis_salud_db_oficina` quedó del último `aplicar_dump_oficina.sh`; borrarla cuando no se use (`--limpiar`) |
| Refresco semanal | Mantener el ciclo martes/miércoles (`oficina_refrescar_y_exportar.sh` + `aplicar_dump_oficina.sh`) |

### Oficina / servidor legacy

| Tema | Qué falta |
|---|---|
| Sobre del 22/12 | Validado (24/24 selección, 82/82 columnas); los sobres del 01/12 y 08/12 siguen sin verificación documentada |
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

- Backend: **566 pruebas OK** (suite completa 565 + prueba nueva de `RENGLON_CASOSMM` validada
  aparte; `DJANGO_DB_ENGINE=sqlite DJANGO_SECRET_KEY=test-key manage.py test` desde `backend/`).
- Frontend: **58 pruebas OK** (`npm test`) y `npm run build` OK.
- `manage.py check` OK y `makemigrations --check --dry-run` sin cambios.
- Contenedor `sisv_app` sano en `:8020`; `sisv_icd_api` activo en `127.0.0.1:8090`.
