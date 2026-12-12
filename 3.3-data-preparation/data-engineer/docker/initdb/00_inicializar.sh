#!/bin/bash
# Inicialización del volumen (solo la PRIMERA vez que el volumen está vacío; docker-entrypoint-initdb.d).
#   BTS_INIT_MODO=ddl          crea el esquema completo desde sql/ddl (01..10) + marcador de instancia Docker.
#   BTS_INIT_MODO=restauracion base vacía: los objetos llegan con pg_restore y el marcador se fija después
#                              (manual técnico, restauración). Evita conflictos entre DDL y respaldo.
set -euo pipefail
MODO="${BTS_INIT_MODO:-ddl}"
echo "[bts] modo de inicialización: ${MODO}"
psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "CREATE EXTENSION IF NOT EXISTS btree_gist;"
if [ "$MODO" = "ddl" ]; then
  for f in /bts/sql/ddl/0*.sql /bts/sql/ddl/10_*.sql; do
    case "$f" in *09_publica_fijo.sql) continue ;; esac     # fragmento incluido en 09_publica.sql
    echo "[bts] aplicando $f"
    psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f "$f"
  done
  psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /bts/sql/ddl/90_marcador_docker.sql
fi
psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d postgres -c "CREATE DATABASE bts_pruebas OWNER \"$POSTGRES_USER\";" || true
