# Plan B — Rust full-stack contract

## Mục tiêu

Một service Rust duy nhất thay PHP API + Python model service, phục vụ:

- API lab dưới `/api/lab/*`
- Browser app Dioxus/WASM tại `/lab/`
- Ảnh upload tại `/uploads/lab/*`
- PostgreSQL (giữ nguyên schema `lab_captures`, `lab_predictions`)

Port dev: `8890` để chạy song song stack cũ `8887`.

## API contract

### `GET /api/lab/health`

```json
{
  "status": "ok",
  "db": true,
  "captures": 0,
  "orchards": 0,
  "model_service": {"ok": true, "health": {"status": "ok", "models": ["hsv_logreg_rice"], "count": 1}},
  "models": [{"name": "hsv_logreg_rice", "version": "0.1.0", "kind": "hsv_logreg", "crop": "rice", "classes": ["..."], "metrics": {}}]
}
```

### `GET /api/lab/models`

```json
{"models": [{"name": "...", "version": "...", "kind": "...", "crop": "rice", "classes": ["..."], "metrics": {}, "trained_at": "..."}]}
```

### `GET /api/lab/stats`

```json
{
  "by_orchard": [{"orchard_id": "DongNai-A", "n": 2}],
  "by_label": [{"label": "blast", "n": 1}],
  "by_prediction": [{"model_name": "hsv_logreg_rice", "label": "blast", "n": 1}],
  "agreement": {"n": 1, "correct": 1, "accuracy": 1.0}
}
```

### `GET /api/lab/captures?limit=100&offset=0&orchard_id=&label=`

```json
{
  "captures": [{
    "id": "lab_...", "image": "/uploads/lab/lab_....jpg",
    "crop": "rice", "orchard_id": "DongNai-A", "plant_id": "P-001", "leaf_id": "L-001",
    "label": "blast", "severity": "warning", "notes": "",
    "gps_lat": null, "gps_lon": null, "captured_at": "2026-12-05T...",
    "device": "", "annotator": "expert-01", "label_source": "expert",
    "split_group": "DongNai-A", "created_at": "2026-12-05T...",
    "prediction": {"label": "blast", "confidence": 99.8, "model_name": "hsv_logreg_rice", "version": "0.1.0", "topk": [], "latency_ms": 20}
  }],
  "total": 1, "limit": 100, "offset": 0
}
```

### `POST /api/lab/captures`

Body:

```json
{
  "image": "data:image/jpeg;base64,...",
  "crop": "rice",
  "orchard_id": "DongNai-A",
  "plant_id": "P-001",
  "leaf_id": "L-001",
  "label": "blast",
  "severity": "warning",
  "notes": "",
  "gps_lat": 10.95,
  "gps_lon": 106.82,
  "captured_at": "2026-12-05T08:30:00+07:00",
  "device": "browser",
  "annotator": "expert-01",
  "label_source": "expert"
}
```

Response `201`:

```json
{"ok": true, "capture": { "...same capture shape..." }}
```

### `POST /api/lab/predict`

Body:

```json
{"image": "data:image/jpeg;base64,...", "crop": "rice", "model": "hsv_logreg_rice", "capture_id": "lab_..."}
```

Response:

```json
{
  "ok": true,
  "prediction": {
    "crop": "rice", "crop_label": "Lúa",
    "disease": "blast", "disease_label": "Bệnh đạo ôn",
    "pathogen": "Magnaporthe oryzae", "severity": "danger",
    "confidence": 99.8, "recommendation": "...", "regions": [],
    "topk": [{"label": "blast", "display_label": "Bệnh đạo ôn", "score": 99.8}],
    "model_name": "hsv_logreg_rice", "model_version": "0.1.0", "latency_ms": 20
  }
}
```

Nếu có `capture_id`, lưu vào `lab_predictions`.

### `GET /api/lab/export.csv`

CSV headers:

```text
id,orchard_id,plant_id,leaf_id,label,severity,crop,image,captured_at,annotator,label_source,pred_label,pred_confidence,pred_model,pred_version
```

UTF-8 BOM.

### `DELETE /api/lab/captures/{id}`

```json
{"ok": true, "deleted": 1}
```

Xoá row + file trong `uploads/lab/`.

## Static routes

| Route | Nội dung |
|---|---|
| `/lab/` | `web/dist/index.html` (Dioxus SPA, fallback index) |
| `/lab/*` | asset WASM/CSS/JS |
| `/uploads/lab/*` | ảnh đã lưu |
| `/health` | health API cơ bản |

## DB

Dùng đúng schema `db/lab_schema.sql`; không đổi tên bảng/cột.

## Ghi chú

- `LAB_MODE` không cần; Rust service là lab-only.
- Không gọi Cloudflare; model local.
- CORS: allow `*` cho dev.
- Không commit uploads.
