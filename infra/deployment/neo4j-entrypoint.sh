#!/bin/sh
set -eu
NEO4J_AUTH="neo4j/$(cat /run/secrets/neo4j_password)"
export NEO4J_AUTH
exec /startup/docker-entrypoint.sh neo4j
