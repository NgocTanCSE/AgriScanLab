# rust_lab

Plan B: Rust full-stack cho AgriScan Lab.

- `api/` — Axum + SQLx + model inference + static serving.
- `web/` — Dioxus 0.6 WASM UI (Trunk).
- `models/` — JSON model files exported from `research/scripts/export_rust_models.py`.
- `API_SPEC.md` — contract API.
- `MODEL_SPEC.md` — format model JSON.

## Chạy Docker (khuyến nghị)

```bash
cd /home/ngoctan/Downloads/AgriScanLab

# Build UI một lần (hoặc sau khi sửa UI)
cd rust_lab/web
trunk build --release
cd ../..

docker compose -p agriscan-rust -f rust_lab/docker-compose.rust.yml up --build -d
docker compose -p agriscan-rust -f rust_lab/docker-compose.rust.yml ps
./scripts/rust-smoke.sh
```

Mở `http://localhost:8890/lab/`.

Migrate DB từ stack PHP cũ (một lần; destructive với DB Rust):

```bash
cd /home/ngoctan/Downloads/AgriScanLab
./scripts/migrate-db-to-rust.sh
```


Rust API + UI + inference + Postgres; độc lập stack PHP/Python `8887`.

## Chạy dev API trên host

```bash
cd rust_lab
cp .env.rust.example .env.rust   # nếu cần
DATABASE_URL='postgres://postgres:postgres@127.0.0.1:15434/agriscan_lab' \
PORT=8890 STATIC_DIR=web/dist MODEL_DIR=models UPLOAD_DIR=uploads/lab \
cargo run -p agriscan-lab-api
```

## Build UI

```bash
cd rust_lab/web
trunk build --release
# dist/index.html + wasm/js/css
```

## Test

```bash
cd rust_lab
cargo test -p agriscan-lab-api
cargo clippy -p agriscan-lab-api
cargo check -p agriscan-lab-web --target wasm32-unknown-unknown
```

## Model JSON

- `models/hsv_logreg_rice.json` — HSV 521 + logistic, grouped 99.93%.
- `models/hog_logreg_rice.json` — HOG 8100 + logistic, grouped 66.59%.
- Parity Rust vs Python: 200/200 top-1 cho cả hai.
- Chi tiết: `MODEL_SPEC.md`; fixture: `../research/data/parity/README.md`.
