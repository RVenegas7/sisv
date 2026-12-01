# Arquitectura y operación del entorno

> Este documento absorbe el detalle que antes vivía en `AGENTS.md`. `AGENTS.md` queda como
> índice y reglas; aquí está el «cómo».

## Stack

- **Backend:** Django + Django REST Framework (driver `psycopg` v3).
- **Frontend:** React + Vite, consumo de API con Axios.
- **BD destino:** PostgreSQL **18.6** vía Docker.
- **BD origen:** Oracle 10g en el servidor legacy (ver `operacion/legacy-oracle.md`).
- **Contenedor de aplicación:** gunicorn + WhiteNoise, un solo contenedor (`sisv_app`).

MariaDB 10.11 quedó fuera de uso (migración a PostgreSQL completada en junio de 2026).

## Base de datos local (PostgreSQL 18.6 vía Docker)

- Contenedor `sis_postgres_dev` (`postgres:18.6-alpine`, puerto **5436:5432**), `--restart always`,
  volumen `sis_postgres_data`.
- BD `sis_salud_db`, usuario `sis_user` / `sis_password` (sin superusuario `postgres` por defecto).
- **PostgreSQL 18 cambió el punto de montaje oficial**: el volumen va en `/var/lib/postgresql`
  (antes `/var/lib/postgresql/data`); el `PGDATA` real de la imagen es `/var/lib/postgresql/18/docker`.
- El puerto 5436 es de SISV porque el 5432 lo ocupa `tryton-postgres`; otros contenedores usan
  5433 (`farmacia_pg`), 5434 (`banco-sangre-db`) y 5435 (`rrhh_postgres`).
- Verificar: `docker exec sis_postgres_dev psql -U sis_user -d sis_salud_db -c "SELECT version()"`.
- **En sesiones de OpenCode:** el usuario `rafael` está en el grupo `docker`, pero el shell
  persistente hereda grupos antiguos → ejecutar docker con `newgrp docker -c "..."` (o `sudo`).
  Cualquier `docker run`/`pull` que tarde >120 s cuelga la sesión.
- El contenedor `sis_mariadb_dev` quedó detenido; su volumen `mariadb_data` se conserva por si se
  requiere un rollback. El MariaDB del sistema sigue deshabilitado.
- Proxmox 9.2 (producción futura): PostgreSQL nativo, sin Docker; se exporta con `pg_dump`.
- El `docker-compose.yml` se mantiene como documentación/despliegue alternativo en otros equipos.

### Almacén de Docker y de la VM movidos a `Documentos` (18/11/2026)

La raíz `/` estaba al 97 % (3,2 GB libres) y el refresco del espejo no cabía. Se movió:

- `data-root` de Docker a `/home/program/Documentos/docker-data` (12 GB), con
  `RequiresMountsFor=/home` en `/etc/systemd/system/docker.service.d/override.conf` para que el
  demonio no arranque con un `data-root` vacío si `/home` no está montado.
- *Pool* `default` de libvirt a `/home/program/Documentos/vm-images` (54 GB, VM `win10`), con regla
  de AppArmor en `/etc/apparmor.d/local/abstractions/libvirt-qemu`.

Resultado: `/` pasó a 30 GB usados / 58 GB libres. El almacén viejo queda en `/var/lib/docker.viejo`
como red de seguridad (`sudo rm -rf /var/lib/docker.viejo` cuando se confirme).

⚠ Todo está en el **mismo disco HDD** (`sda`): el traslado mejora espacio, no velocidad. Una copia
grande en `/home` satura el disco y frena el tablero; usar `ionice -c3` / `nice 19` para trabajos
pesados en segundo plano. Script usado: `/home/program/Documentos/mover_docker_y_vm.sh` (fuera del repo).

## Backend y frontend en desarrollo

- Virtualenv en `.venv/`. Instalar: `./.venv/bin/pip install -r backend/requirements.txt`.
- BD de Django: PostgreSQL por defecto; `DJANGO_DB_ENGINE=sqlite` para pruebas aisladas.
- Arrancar backend:
  `DJANGO_DEBUG=1 ./.venv/bin/python backend/manage.py runserver 127.0.0.1:8000`.
  **`DJANGO_DEBUG=1` es obligatorio en local**: sin él `settings.py` aborta por el `SECRET_KEY` de
  desarrollo y las cookies de sesión salen con `Secure`, así que el login por HTTP falla.
- El puerto 8000 puede estar ocupado por `banco_sangre-app-1` (otro proyecto) → usar 8001 y
  `VITE_API_PROXY=http://127.0.0.1:8001`.
- Frontend: `npm run dev` dentro de `frontend/` (proxy `/api` → `VITE_API_PROXY` o 8000; puerto 5173).
- `vite.config.js` sondea 8000–8003 si no viene `VITE_API_PROXY`; `npm test` y `npm run build` no sondean.

### Acceso desde la red local (casa/oficina)

- `./iniciar_lan.sh` levanta Django y Vite con `--host 0.0.0.0` **detectando el primer puerto libre**
  (8000/5173; en este equipo cae a 8001/5174). Arranca con `DJANGO_DEBUG=1`, exporta
  `VITE_API_PROXY` y añade los orígenes a `DJANGO_CSRF_TRUSTED_ORIGINS`.
- `settings.py` detecta la IP local y la añade a `CSRF_TRUSTED_ORIGINS`/`CORS_ALLOWED_ORIGINS`
  (por eso el login funciona desde el celular); también se puede fijar con
  `DJANGO_CSRF_TRUSTED_ORIGINS`.
- Oficina: IP fija `192.168.5.202`; casa: DHCP.

## Docker: imagen única que sirve API y frontend (`./docker/levantar.sh`)

Un solo contenedor `sisv_app` con **gunicorn + WhiteNoise**: sirve el API y el frontend compilado en
el mismo origen (sin CORS, sin nginx). Se publica en el **puerto 8020** del host (`8020:8000`), con
`--restart always`. La BD es `sis_postgres_dev` (5436), alcanzada por
`host.docker.internal:host-gateway`.

- `Dockerfile` multi-stage (`node:22-alpine` compila `frontend/` → `python:3.13-slim` corre Django),
  usuario sin privilegios `sisv`, `HEALTHCHECK` contra `/api/`.
- `docker/entrypoint.sh` espera a PostgreSQL (hasta 120 s), aplica migraciones, corre
  `collectstatic` y arranca gunicorn.
- `docker/sisv.env` (ignorado por git; plantilla en `docker/sisv.env.example`) lleva
  `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS=*`, `DJANGO_CSRF_TRUSTED_ORIGINS` con la IP y
  **`DJANGO_COOKIE_SECURE=0`** (sin eso la cookie de sesión no viaja por HTTP y el login falla).
  La imagen deja `DJANGO_SECRET_KEY` vacía a propósito: sin `--env-file` el arranque falla claro.
- `docker-compose.yml` define **solo** el servicio `app` (definir la BD chocaría con
  `sis_postgres_dev` y podría recrearla con un volumen vacío). Este equipo no tiene el plugin
  `docker compose`: la vía real es `./docker/levantar.sh` (`newgrp docker -c "./docker/levantar.sh"`).
- `settings.py` sirve el frontend compilado desde `FRONTEND_DIST` (`backend/frontend_dist`, o
  `SISV_FRONTEND_DIST`) y monta WhiteNoise solo si esa carpeta o `staticfiles` existen; el catch-all
  de `sisv_backend/urls.py` devuelve `index.html` para las rutas del React Router (recargar
  `/productividad` funciona) excluyendo `/api`, `/admin`, `/static` y `/assets`.

## Mensajes en español (también los errores)

`frontend/src/api/axios.js` exporta `mensajeDeError()`, que traduce lo que axios entrega en inglés
(«Network Error», «timeout … exceeded», «Request failed with status code …»), respeta el mensaje del
servidor si ya viene en español y descarta el HTML de error de Django. El interceptor normaliza el
rechazo (`__normalizado`) para no traducir dos veces y reintenta una vez tras un 403 de CSRF rotado.
Del lado del servidor, `sisv_backend/views.py` define `handler404`/`handler500` con JSON en español
para `/api/…` y plantillas `backend/templates/404.html` y `500.html` para el resto.
Pruebas: `frontend/src/api/axios.test.js` (8).

## Estructura de apps (backend/)

| App | Contenido |
|---|---|
| `catalogos` | `CIE10`, `CIE11` (jerárquico), `MapeoCIE` y comandos de importación OMS. |
| `registros` | `Nacimiento` (EV-25), `Defuncion` (EV-14), `FichaVigilancia`, `ConfiguracionGeneral`, tablero, reportes, productividad, calidad y backfills. |
| `vigilancia` | ENO (EPI-12/EPI-14) y EPI-15 mensual, consolidados, situaciones, alertas. |
| `despacho` | Talonarios, novedades, series deducidas, reportes de certificados. |
| `registradores` | Registros civiles, registradores y designaciones con vigencia. |
| `conciliacion` | Auditoría ENO/neonatal/materna contra el crudo legacy. |
| `territorio` | `DivisionTerritorial` (estado→comunidad), `ASIC`, export a `territorio_apn`. |
| `seguridad` | `Organizacion` jerárquica, `Perfil` con rol, auth por sesión, alcance y permisos. |
| `legacy` | `models_legacy.py` generado (`managed=False`) para las 430 tablas del legado. |

## Seguridad

- **API con sesión por defecto** (`IsAuthenticated` global); públicos solo `/api/auth/login|logout|me|csrf`
  y `/api/`.
- **Rate limiting del login** en `seguridad/throttle.py`: 5 intentos/5 min → 429 con bloqueo 15 min.
- **CSRF** obligatorio; el frontend envía `X-CSRFToken` (interceptor de axios).
- Sesiones: `SESSION_COOKIE_HTTPONLY`, `SAMESITE=Lax`, `SECURE_CONTENT_TYPE_NOSNIFF`,
  `SECURE_REFERRER_POLICY=same-origin`, `X_FRAME_OPTIONS=DENY`, HSTS con `DEBUG=False`.
- Dependencias auditadas (`pip-audit`, `npm audit`) sin vulnerabilidades.
- **Pendiente consciente:** CSP no activado (Vite inyecta estilos); se revisaría en producción.
  Secretos de BD/sesiones vía `.env` (dotenv ya cargado).

## Despliegue en producción (Proxmox 9.2) — pendiente de decidir

Cuando el sistema pase al servidor de producción: VM con Proxmox 9.2, PostgreSQL **nativo** (sin
Docker) y traslado de la BD con `pg_dump`. Se descarta por ahora mientras el proyecto siga en
desarrollo local. Detalle histórico en `PENDIENTES.md` §11.
