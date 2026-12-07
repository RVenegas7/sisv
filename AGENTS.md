# AGENTS.md — SISV (Sistema Integral de Salud)

Idioma de trabajo: **responder y documentar en español**; el código y los commits siguen la
convención del proyecto.

## Premisa

SISV reemplaza al sistema legacy (SISMAI), pero **el nivel central no autoriza su uso**: la decisión
es autonomía del director local, con una sola condición: **no romper la data ya cargada ni lo que se
envía al central**. Por eso SISV clona la data y el formato de envío del legacy (`routlar1`).

Todo se construye **sobre la data que el legacy maneja a diario** (espejo en PostgreSQL). El espejo
se refresca **cada martes o miércoles** (ver `docs/operacion/espejo-etl.md`).

**El envío al central está operativo desde el 17/11/2026:** sobre de 5 archivos con `T_CERTNACI`.
Estado y pendientes: `docs/ESTADO-ACTUAL.md`.

## Stack

- **Backend:** Django + DRF. **Frontend:** React + Vite (Axios).
- **BD destino:** PostgreSQL **18.6** vía Docker (`sis_postgres_dev`, puerto **5436**).
- **BD origen:** Oracle 10g en `192.168.5.200` (SID `lar1`, servicio `bdlar1`).
- **App:** un contenedor `sisv_app` (gunicorn + WhiteNoise) en el puerto **8020**.

## Arranque rápido

```bash
# backend (DJANGO_DEBUG=1 es OBLIGATORIO en local: sin él el login por HTTP falla)
DJANGO_DEBUG=1 ./.venv/bin/python backend/manage.py runserver 127.0.0.1:8000
# si el 8000 está ocupado (banco_sangre-app-1) usar 8001 y VITE_API_PROXY

# frontend
cd frontend && npm run dev        # 5173, proxy /api -> VITE_API_PROXY o 8000

# red local (detecta puertos libres y CSRF de la IP)
./iniciar_lan.sh

# contenedor único (API + frontend compilado)
newgrp docker -c "./docker/levantar.sh"   # http://<ip>:8020

# pruebas backend (desde backend/, si no descubre 0 tests)
cd backend && DJANGO_DB_ENGINE=sqlite DJANGO_SECRET_KEY=test-key ../.venv/bin/python manage.py test
# pruebas frontend
cd frontend && npm test
```

En sesiones de OpenCode, ejecutar docker con `newgrp docker -c "..."` (grupos heredados). Un
`docker run`/`pull` de más de 120 s cuelga la sesión.

## Estructura del proyecto

```
backend/            Django (apps abajo)
frontend/           React + Vite
docker/             Dockerfile, entrypoint, sisv.env.example, levantar.sh
migracion/          scripts de espejo, ETL y sobre al central (+ cliente_windows/)
docs/               documentación (ver índice abajo)
PENDIENTES.md       historia y decisiones fechadas (no borrar)
legancy/            análisis del legacy, models_legacy, PRIORIDADES_LEGACY.md
legancy_conf/       credenciales del legacy (ignorado por git)
auditoria/          reportes y actas (ignorado por git)
```

### Apps (`backend/`)

- `catalogos` — CIE-10, CIE-11 jerárquico, cross-walk y comandos de importación OMS.
- `registros` — nacimientos (EV-25), defunciones (EV-14), fichas, tablero, reportes, MM/MI,
  productividad, calidad, consulta de certificados.
- `vigilancia` — ENO (EPI-12/EPI-14) y EPI-15 **mensual**.
- `despacho` — talonarios, novedades, series deducidas y reportes.
- `registradores` — registros civiles, registradores y designaciones con vigencia.
- `conciliacion` — auditoría ENO/neonatal/materna contra el crudo legacy.
- `territorio` — división político-territorial, ASIC y BD auxiliar `territorio_apn`.
- `seguridad` — organizaciones, perfiles/roles, auth por sesión, alcance y permisos.
- `legacy` — `models_legacy.py` generado (solo lectura) para las 430 tablas del legado.

## Reglas que no se rompen

1. **No escribir en Oracle.** El ETL es aditivo e idempotente; el refresco no toca el legacy.
2. **La BD se construye sobre el espejo**, no sobre datos inventados ni mocks.
3. **MM** sale del registro de investigación (`RENGLON_CASOSMM`), no de la CIE ni del certificado.
   **MN** = 0-30 días inclusive; **MI** = <1 año; la **edad declarada** manda sobre las fechas.
4. **Semana epidemiológica domingo–sábado**, distinta del ISO; el año se filtra por rango de fechas.
5. **Nada nuevo del EV-14/EV-25 es obligatorio** y `embarazo_o_puerperio` no se toca.
6. **`DJANGO_DEBUG=1` en local** y `DJANGO_COOKIE_SECURE=0` en el contenedor (si no, no hay login).
7. **No instalar dependencias, no ejecutar comandos destructivos ni `git push` sin confirmar.**

Detalle de las definiciones en `docs/definiciones-datos.md`. No cambiarlas sin decisión explícita.

## Pruebas y verificación

- Backend: **441 pruebas** (06/12/2026), correr desde `backend/`.
- Frontend: **28 pruebas** (`npm test`) y `npm run build`.
- Antes de entregar: `manage.py check`, `makemigrations --check` y la suite.

## Documentación

| Documento | Contenido |
|---|---|
| `docs/ESTADO-ACTUAL.md` | Estado al 06/12/2026 y pendientes por dueño |
| `docs/arquitectura.md` | Stack, PostgreSQL/Docker, arranque, despliegue, seguridad, apps |
| `docs/modulos/registros.md` | EV-25, EV-14, MM/MI/MN, reportes, productividad, calidad, consulta |
| `docs/modulos/vigilancia.md` | ENO, EPI-15 mensual, fichas |
| `docs/modulos/despacho-registradores.md` | Talonarios, series deducidas, registradores civiles |
| `docs/modulos/conciliacion.md` | Conciliación ENO, neonatal y materna |
| `docs/modulos/catalogos-territorio.md` | CIE-10/11, mapeos, territorio, ASIC, `legacy` |
| `docs/definiciones-datos.md` | MM/MN/MI, semana epidemiológica, cobertura, certificados |
| `docs/operacion/espejo-etl.md` | Flujo semanal oficina↔casa, `imp`, ETL idempotente, hueco MM/MN |
| `docs/operacion/envio-central.md` | Sobre `routlar1` de 5 archivos, contrato, `sqlldr`, estado |
| `docs/operacion/legacy-oracle.md` | Servidor Oracle, accesos, NLS, cliente Windows |
| `docs/requerimiento-registros-civiles.md` | Requerimiento y plantilla de registros civiles |

`PENDIENTES.md` es la bitácora: cada tema tiene su número (§) y muchas decisiones están fechadas y
justificadas ahí. Antes de cambiar algo de fondo, buscar la sección correspondiente.
