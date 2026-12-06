#!/usr/bin/env bash
# Migrate the existing PHP-lab PostgreSQL database (agriscan_lab) into the
# Rust-lab PostgreSQL container.  This is destructive for the Rust DB: pg_dump
# uses --clean, so tables in the Rust DB are dropped and recreated.
#
# Usage:
#   ./scripts/migrate-db-to-rust.sh
#
# Requirements: the old compose file (docker-compose.lab.yml) and the new
# compose file (rust_lab/docker-compose.rust.yml) are both present.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

DUMP="${DUMP:-/tmp/agriscan_lab_old.sql}"
OLD_PG="agriscan-lab-postgres"
NEW_PG="agriscan-rust-postgres"

echo "[1/5] start old postgres (data volume must already exist)"
docker compose -p agriscan-lab -f docker-compose.lab.yml up -d postgres
for _ in $(seq 1 30); do
  if docker exec "$OLD_PG" pg_isready -U postgres -d agriscan_lab >/dev/null 2>&1; then break; fi
  sleep 1
done

echo "[2/5] dump old database -> $DUMP"
docker exec "$OLD_PG" pg_dump -U postgres -d agriscan_lab \
  --clean --if-exists --no-owner --no-acl > "$DUMP"
ls -lh "$DUMP"

echo "[3/5] stop Rust API during restore"
docker compose -p agriscan-rust -f rust_lab/docker-compose.rust.yml stop api || true

echo "[4/5] restore into Rust postgres"
docker exec -i "$NEW_PG" psql -U postgres -d agriscan_lab -v ON_ERROR_STOP=1 < "$DUMP" >/tmp/agriscan_lab_restore.log
tail -5 /tmp/agriscan_lab_restore.log

echo "[5/5] start Rust API + stop old postgres"
docker compose -p agriscan-rust -f rust_lab/docker-compose.rust.yml start api
docker compose -p agriscan-lab -f docker-compose.lab.yml stop postgres

sleep 3
docker exec "$NEW_PG" psql -U postgres -d agriscan_lab -c \
  "SELECT 'captures' AS t, count(*) FROM lab_captures
   UNION ALL SELECT 'predictions', count(*) FROM lab_predictions
   UNION ALL SELECT 'scans', count(*) FROM scans
   UNION ALL SELECT 'users', count(*) FROM users;"
echo "Migrated. Rust Lab: http://localhost:8890/lab/"
