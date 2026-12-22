#!/usr/bin/env bash
# Construye y levanta SISV en Docker, dejándolo con `--restart always`.
#
#   ./docker/levantar.sh              # build + (re)arranque
#   ./docker/levantar.sh --sin-build  # solo reinicia el contenedor existente
#   PUERTO=8021 ./docker/levantar.sh  # otro puerto en el host
#
# La base de datos NO se levanta aquí: es `sis_postgres_dev` (puerto 5436), que ya corre
# con `--restart always` y conserva los datos en el volumen `sis_postgres_data`.
#
# Este equipo no tiene el plugin `docker compose`; por eso se usa docker build/run.
# Equivale al servicio `app` de docker-compose.yml.
set -euo pipefail

cd "$(dirname "$0")/.."

IMAGEN="${IMAGEN:-sisv:latest}"
NOMBRE="${NOMBRE:-sisv_app}"
PUERTO="${PUERTO:-8020}"
ENVFILE="${ENVFILE:-docker/sisv.env}"

RED="${RED:-sisv_net}"
NOMBRE_ICD="${NOMBRE_ICD:-sisv_icd_api}"
IMAGEN_ICD="${IMAGEN_ICD:-whoicd/icd-api:latest}"
PUERTO_ICD="${PUERTO_ICD:-8090}"
ALIAS_ICD="${ALIAS_ICD:-icd-api}"

if ! docker info >/dev/null 2>&1; then
  echo "No se puede hablar con el daemon de Docker." >&2
  echo "Si el usuario pertenece al grupo docker pero la sesión es vieja, use:" >&2
  echo "  newgrp docker -c \"./docker/levantar.sh\"" >&2
  exit 1
fi

if [ ! -f "$ENVFILE" ]; then
  echo "Falta $ENVFILE." >&2
  echo "Créelo con: cp docker/sisv.env.example $ENVFILE   (y cambie DJANGO_SECRET_KEY)" >&2
  exit 1
fi

if ! docker network inspect "$RED" >/dev/null 2>&1; then
  echo "== Creando la red interna ${RED} =="
  docker network create "$RED" >/dev/null
fi

if ! docker image inspect "$IMAGEN_ICD" >/dev/null 2>&1; then
  echo "== Descargando la imagen OMS ${IMAGEN_ICD} =="
  docker pull "$IMAGEN_ICD"
fi

if docker ps -a --format '{{.Names}}' | grep -qx "$NOMBRE_ICD"; then
  echo "== Recreando el contenedor OMS ${NOMBRE_ICD} =="
  docker rm -f "$NOMBRE_ICD" >/dev/null
fi

# La imagen oficial expone el ICD-API en el puerto 80 (su entrypoint usa
# `--urls http://0.0.0.0:80`). Solo se publica en localhost para diagnóstico;
# SISV lo consume por la red interna con el alias `icd-api`.
echo "== Levantando ${NOMBRE_ICD} (OMS ICD-API) en 127.0.0.1:${PUERTO_ICD} =="
docker run -d \
  --name "$NOMBRE_ICD" \
  --restart always \
  --network "$RED" \
  --network-alias "$ALIAS_ICD" \
  -p "127.0.0.1:${PUERTO_ICD}:80" \
  -e acceptLicense=true \
  -e saveAnalytics=false \
  -e include=2024-01_es \
  -e enableDoris=true \
  "$IMAGEN_ICD" >/dev/null

if [ "${1:-}" != "--sin-build" ]; then
  echo "== Construyendo la imagen ${IMAGEN} (frontend + backend) =="
  docker build -t "$IMAGEN" .
fi

if docker ps -a --format '{{.Names}}' | grep -qx "$NOMBRE"; then
  echo "== Deteniendo el contenedor anterior ${NOMBRE} =="
  docker rm -f "$NOMBRE" >/dev/null
fi

echo "== Levantando ${NOMBRE} en el puerto ${PUERTO} =="
docker run -d \
  --name "$NOMBRE" \
  --restart always \
  --network "$RED" \
  -p "${PUERTO}:8000" \
  --env-file "$ENVFILE" \
  --add-host host.docker.internal:host-gateway \
  "$IMAGEN" >/dev/null

echo
echo "SISV levantado. Primeros segundos (migraciones y estáticos):"
echo "  docker logs -f ${NOMBRE}"
IP=$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{for (i = 1; i <= NF; i++) if ($i == "src") {print $(i + 1); exit}}')
echo
echo "  Local : http://localhost:${PUERTO}"
[ -n "$IP" ] && echo "  Red   : http://${IP}:${PUERTO}"
echo "  OMS   : http://127.0.0.1:${PUERTO_ICD} (contenedor ${NOMBRE_ICD}, red ${RED}, alias ${ALIAS_ICD})"
echo
echo "Queda con --restart always: al iniciar Docker, la aplicación sube sola."
echo "Para detenerla: docker stop ${NOMBRE} ${NOMBRE_ICD}"
