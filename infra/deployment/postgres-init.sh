#!/bin/sh
# The official image sources a non-executable .sh initialization file.
(
  set -eu
  app_password="$(cat /run/secrets/database_password)"
  test_password="$(cat /run/secrets/test_database_password)"
  psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
    --set=ON_ERROR_STOP=1 \
    --set=app_password="$app_password" \
    --set=test_password="$test_password" <<'SQL'
CREATE ROLE agentshieldx_app WITH LOGIN PASSWORD :'app_password'
  NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE ROLE agentshieldx_test WITH LOGIN PASSWORD :'test_password'
  NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE DATABASE agentshieldx_test OWNER agentshieldx_test;
REVOKE ALL ON DATABASE agentshieldx FROM PUBLIC;
GRANT CONNECT ON DATABASE agentshieldx TO agentshieldx_app;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO agentshieldx_app;
REVOKE ALL ON DATABASE agentshieldx_test FROM PUBLIC;
GRANT CONNECT ON DATABASE agentshieldx_test TO agentshieldx_test;
\connect agentshieldx_test
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
SQL
)
