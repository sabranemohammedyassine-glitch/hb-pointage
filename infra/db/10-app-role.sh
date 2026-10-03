#!/bin/sh
# Runs once, on first start of the db container (docker-entrypoint-initdb.d).
# Creates the least-privileged login used by the API. Its table privileges come from
# the `app_rw` group role, which the Alembic migrations create and grant (DE-SEC-06).
set -eu

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-SQL
  DO \$\$
  BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'app_rw') THEN
      CREATE ROLE app_rw NOLOGIN;
    END IF;
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = '${APP_DB_USER}') THEN
      CREATE ROLE "${APP_DB_USER}" LOGIN PASSWORD '${APP_DB_PASSWORD}' IN ROLE app_rw;
    END IF;
  END
  \$\$;
SQL
