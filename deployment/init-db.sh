#!/bin/sh
# Runs once when PostgreSQL initializes an empty volume.
set -eu
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
\getenv app_password APP_DB_PASSWORD
CREATE ROLE egarage_user LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD :'app_password';
ALTER DATABASE egarage_project_db OWNER TO egarage_user;
ALTER SCHEMA public OWNER TO egarage_user;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
SQL
