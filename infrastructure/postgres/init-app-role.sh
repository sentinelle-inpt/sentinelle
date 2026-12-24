#!/bin/sh
# Runs once, when the database volume is created. The application connects as this role: it owns
# nothing and is not a superuser, so PostgreSQL row-level security always applies to it.
set -e
psql -v ON_ERROR_STOP=1 -v pw="$APP_DB_PASSWORD" -U "$POSTGRES_USER" -d "$POSTGRES_DB" <<'SQL'
CREATE ROLE sentinelle_app LOGIN PASSWORD :'pw' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
SQL
