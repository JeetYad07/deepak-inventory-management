#!/usr/bin/env bash
# Builds the production image, starts it with an empty PostgreSQL, signs in, and restarts it.
# Usage: scripts/check_image.sh [image-tag]   With a tag, the image is kept afterwards.
set -euo pipefail
cd "$(dirname "$0")/.."

name="factory-register-check-$$"
image="${1:-$name}"
password="check-$(openssl rand -hex 16)"

cleanup() {
  status=$?
  if [ "$status" -ne 0 ]; then docker logs --tail 50 "$name-app" || true; fi
  docker rm -f "$name-app" "$name-db" >/dev/null 2>&1 || true
  docker network rm "$name" >/dev/null 2>&1 || true
  if [ "$image" = "$name" ]; then docker image rm "$image" >/dev/null 2>&1 || true; fi
}
trap cleanup EXIT

docker build --tag "$image" .
docker network create "$name" >/dev/null
docker run -d --name "$name-db" --network "$name" -e POSTGRES_PASSWORD="$password" postgres:16-alpine >/dev/null
for _ in $(seq 60); do
  docker exec "$name-db" pg_isready -q -h 127.0.0.1 -U postgres && break
  sleep 1
done

# PORT is set because hosts choose their own
docker run -d --name "$name-app" --network "$name" -p 127.0.0.1::10000 \
  -e PORT=10000 \
  -e ENVIRONMENT=production \
  -e CORS_ORIGINS='[]' \
  -e SECRET_KEY="$(openssl rand -base64 32)" \
  -e DATABASE_URL="postgresql://postgres:$password@$name-db:5432/postgres" \
  -e FIRST_SUPERUSER_EMAIL=owner@example.com \
  -e FIRST_SUPERUSER_PASSWORD="$password" \
  -e FIRST_SUPERVISOR_EMAIL=supervisor@example.com \
  -e FIRST_SUPERVISOR_PASSWORD="$password" \
  "$image" >/dev/null

check() {
  url="http://$(docker port "$name-app" 10000/tcp | head -1)"
  for _ in $(seq 60); do
    curl -sf "$url/health" >/dev/null && break
    sleep 1
  done
  page=$(curl -sf "$url/")
  grep -q "Factory register" <<<"$page"
  script=$(grep -o '/assets/[^"]*\.js' <<<"$page" | head -1)
  curl -sf -o /dev/null "$url$script"
  curl -sf "$url/api/v1/auth/login" -H 'Content-Type: application/json' \
    -d "{\"email\": \"supervisor@example.com\", \"password\": \"$password\"}" | grep -q access_token
}

check
echo "First start: page, script and sign-in work."
docker restart "$name-app" >/dev/null
check
docker logs "$name-app" 2>&1 | grep "nothing seeded"
echo "Restart: works, and nothing was seeded again."
