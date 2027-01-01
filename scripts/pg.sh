#!/usr/bin/env bash
# Serveur PostgreSQL privé du projet : socket Unix seulement, aucun port réseau, aucun mot de passe stocké.
set -euo pipefail
RACINE="$(cd "$(dirname "$0")/.." && pwd)"
BASE="${CC_PG_DIR:-$RACINE/var/pg}"
SOCK="${CC_PG_SOCKET:-$RACINE/var/pgsock}"
BIN="$(ls -d /usr/lib/postgresql/*/bin 2>/dev/null | sort -V | tail -1 || true)"
[ -n "$BIN" ] || BIN="$(dirname "$(command -v initdb)")"
mkdir -p "$SOCK"; chmod 700 "$SOCK"
case "${1:-}" in
  init)
    [ -f "$BASE/PG_VERSION" ] || "$BIN/initdb" -D "$BASE" -E UTF8 --locale=C.UTF-8 --auth-local=peer --auth-host=reject -U coldcase_admin >/dev/null
    cat > "$BASE/pg_hba.conf" <<H
local all all peer map=cc
H
    cat > "$BASE/pg_ident.conf" <<H
cc $(id -un) coldcase_admin
cc $(id -un) coldcase
H
    cat > "$BASE/postgresql.auto.conf" <<H
listen_addresses = ''
unix_socket_directories = '$SOCK'
unix_socket_permissions = 0700
shared_buffers = '128MB'
max_connections = 80
log_statement = 'none'
log_min_error_statement = panic
H
    ;;
  start) "$BIN/pg_ctl" -D "$BASE" status >/dev/null 2>&1 || "$BIN/pg_ctl" -D "$BASE" -l "$RACINE/var/pg.log" -w start >/dev/null
    "$BIN/psql" -h "$SOCK" -U coldcase_admin -d postgres -qAt <<H
SELECT 'CREATE ROLE coldcase LOGIN CREATEDB' WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='coldcase')\gexec
SELECT 'CREATE DATABASE coldcase OWNER coldcase' WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname='coldcase')\gexec
H
    ;;
  stop) "$BIN/pg_ctl" -D "$BASE" -m fast stop ;;
  status) "$BIN/pg_ctl" -D "$BASE" status ;;
  *) echo "usage : pg.sh init|start|stop|status" >&2; exit 2 ;;
esac
