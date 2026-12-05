#!/usr/bin/env bash
# Build the Dioxus/WASM UI and (re)start the Rust lab stack.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

echo "[1/3] trunk build --release"
(cd rust_lab/web && trunk build --release)

echo "[2/3] docker compose up --build"
docker compose -p agriscan-rust -f rust_lab/docker-compose.rust.yml up --build -d

echo "[3/3] health"
for _ in $(seq 1 20); do
  if curl -fsS http://localhost:8890/api/lab/health >/dev/null 2>&1; then
    curl -s http://localhost:8890/api/lab/health | python3 -m json.tool | head -20
    echo "Rust Lab: http://localhost:8890/lab/"
    exit 0
  fi
  sleep 1
done
echo "API chưa sẵn sàng; xem: docker compose -p agriscan-rust -f rust_lab/docker-compose.rust.yml logs api" >&2
exit 1
