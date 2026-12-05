# Kế hoạch Plan B — Rust full-stack cho AgriScan Lab

- **Trạng thái:** ✅ hoàn tất MVP (API + WASM UI + model JSON + Docker + parity 200/200).
- **Ngày:** 2026-12-05
- **Repo:** `/home/ngoctan/Downloads/AgriScanLab`
- **Nhánh:** `lab/topic-15`
- **App gốc:** `/home/ngoctan/Downloads/DetectPLanet` — không sửa.

## 1. Mục tiêu

Thay stack lab hiện tại:

```text
PHP API + Python FastAPI + HTML/JS
```

bằng:

```text
Rust Axum API + Rust inference + Dioxus/WASM UI
```

Giữ:

- PostgreSQL và schema `lab_captures`, `lab_predictions`.
- Python cho research/training (không port training sang Rust).
- Stack PHP/Python cũ chạy song song ở `8887` để đối chiếu.

## 2. Kiến trúc

```text
Trình duyệt
  ├── /lab/          → Dioxus WASM (web/dist)
  ├── /api/lab/*     → Rust Axum
  └── /uploads/lab/* → ảnh
        │
        ├── PostgreSQL (sqlx)
        └── model JSON (HSV/HOG logistic)
                ↑
Python research/ (offline)
  train → export JSON → rust_lab/models/
```

Port dev:

| Thành phần | Port |
|---|---|
| Rust API + UI | `8890` |
| PostgreSQL Rust lab | `15434` |
| Stack cũ (đối chiếu) | `8887` |

## 3. Phân công subagent

### A — Rust backend
- `rust_lab/api/**`
- `rust_lab/Dockerfile.rust`
- `rust_lab/docker-compose.rust.yml`
- Axum + SQLx + `image` + inference HSV/HOG.
- Endpoints theo `rust_lab/API_SPEC.md`.
- Test `cargo check`, chạy với Postgres `15433`, curl health/captures.

### B — Rust WASM UI
- `rust_lab/web/**`
- Dioxus 0.6 + Trunk.
- 6 tab: Tổng quan, Thu thập, Dự đoán, So sánh, Dữ liệu, Mô hình.
- Gọi `/api/lab/*`.
- Test `cargo check --target wasm32-unknown-unknown`, `trunk build --release`.

### C — Model export
- `research/scripts/export_rust_models.py`
- `rust_lab/models/*.json`
- `research/data/parity/**`
- Train logistic HSV/HOG, export JSON theo `MODEL_SPEC.md`.
- Tạo parity fixtures để backend đối chiếu top-1.

### D — Integration (mình)
- Nối API + UI + model.
- Docker compose, smoke test, docs.
- Kiểm tra app gốc vẫn sạch.

## 4. Hợp đồng

- API: `rust_lab/API_SPEC.md`
- Model JSON: `rust_lab/MODEL_SPEC.md`
- UI dùng đúng field snake_case.
- Không đổi schema DB.
- Không gọi Cloudflare trong Rust lab.

## 5. Thứ tự tích hợp

1. C export model JSON.
2. A `cargo check` + chạy API, test `/api/lab/models`, `/predict`.
3. B `trunk build --release` → `web/dist`.
4. A copy/serve `web/dist`; test `/lab/`.
5. Docker `docker compose -p agriscan-rust -f rust_lab/docker-compose.rust.yml up --build -d`.
6. Smoke test:
   - health
   - models = 2
   - predict HSV/HOG
   - capture + delete
   - CSV
   - UI 200
7. So sánh top-1 Rust vs Python trên parity fixtures; yêu cầu khớp 100% trên 200 ảnh.
8. Commit.

## 6. Acceptance criteria

- [x] `cargo check -p agriscan-lab-api` pass.
- [x] `cargo test -p agriscan-lab-api` — 4/4 pass; `cargo clippy` clean.
- [x] `cargo check -p agriscan-lab-web --target wasm32-unknown-unknown` pass.
- [x] `trunk build --release` tạo `web/dist/index.html` + wasm/js/css.
- [x] Rust API `/api/lab/health` trả DB true, 2 model.
- [x] `/api/lab/predict` top-1 khớp Python trên 200 ảnh (HSV và HOG).
- [x] Capture + delete + CSV hoạt động.
- [x] UI `/lab/` load và 6 tab hoạt động.
- [x] Docker stack `agriscan-rust` healthy, host `8890`; image 144 MB.
- [x] Stack cũ `8887` vẫn chạy.
- [x] App gốc `DetectPLanet` vẫn `git status` sạch.

## 9. Kết quả

- Rust image: **144 MB** (vs PHP 751 MB + Python 1.12 GB).
- Rust API RAM: **~5 MB**; Postgres ~14 MB.
- Inference CPU: **1–5 ms/ảnh**.
- Parity: HSV/HOG top-1 **200/200**; HSV feature mean abs < 2e-6; HOG < 3e-7.
- Caveat: JPEG decoder `image`/zune-jpeg khác OpenCV ở mức pixel, làm HSV confidence lệch nhỏ trên 5/200 ảnh (top-1 vẫn đúng). Muốn parity tuyệt đối cần libjpeg-turbo-compatible decoder.
- Hold-out grouped: HSV 99,93%, HOG 66,59%. External VN 53 ảnh: HSV 41,51%, HOG 28,30%. Chi tiết: `docs/lab/ACCURACY.md`.

## 7. Rủi ro

| Rủi ro | Giảm thiểu |
|---|---|
| Dioxus 0.6 API khó | Dùng pattern từ `QL_NhanVien_Hackathon/apps/rust-web`; tối giản UI nếu cần |
| Rust HSV/HOG lệch Python | Parity fixture + test top-1 200 ảnh |
| SQLx type JSONB/NUMERIC/TIMESTAMP | Query runtime, test từng endpoint |
| Build Rust/WASM lâu | Multi-stage Docker, cache Cargo, `opt-level="s"` |
| `web/dist` chưa có khi build API | API vẫn chạy; UI build sau; Docker build web stage |
| Port 8890/15434 bận | Đổi trong compose |
| 2 stack cùng DB | Rust dùng DB `agriscan_lab`, volume riêng `15434`; stack cũ giữ `15433` |

## 8. Ghi chú

- Không port research/training sang Rust; Python vẫn là nơi train.
- Model Rust là logistic softmax, không phải SVM RBF; mục tiêu là inference nhẹ, parity top-1 với Python logistic.
- Nếu sau này cần CNN, export ONNX và dùng `ort`; chưa làm trong MVP.
