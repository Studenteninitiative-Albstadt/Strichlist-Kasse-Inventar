#!/usr/bin/env bash
# Backend container entrypoint:
#   1. wait for Postgres to accept connections
#   2. apply the committed migrations (schema changes ship as committed
#      migration files — never auto-generated at boot)
#   3. collectstatic in production
#   4. exec the given command (runserver in dev, gunicorn in prod)
set -euo pipefail

DB_HOST="${POSTGRES_HOST:-db}"
DB_PORT="${POSTGRES_PORT:-5432}"
DB_USER="${POSTGRES_USER:-sia}"

echo "[entrypoint] Waiting for Postgres at ${DB_HOST}:${DB_PORT} ..."
until pg_isready -h "${DB_HOST}" -p "${DB_PORT}" -U "${DB_USER}" >/dev/null 2>&1; do
    sleep 1
done
echo "[entrypoint] Postgres is ready."

echo "[entrypoint] Applying migrations ..."
python manage.py migrate --noinput

if [ "${DJANGO_SETTINGS_MODULE:-}" = "config.settings.prod" ]; then
    echo "[entrypoint] Collecting static files ..."
    python manage.py collectstatic --noinput
fi

echo "[entrypoint] Starting: $*"
exec "$@"
