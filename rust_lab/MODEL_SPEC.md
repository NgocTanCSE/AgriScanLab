# Model JSON spec (Rust inference)

Mỗi model là một file JSON trong `rust_lab/models/`. Rust scan `*.json`, parse,
và dùng trực tiếp. Không cần Python runtime.

## Ví dụ

```json
{
  "name": "hsv_logreg_rice",
  "version": "0.1.0",
  "kind": "hsv_logreg",
  "crop": "rice",
  "input_size": 128,
  "feature": "hsv",
  "classes": ["bacterial_blight", "blast", "brown_spot", "tungro"],
  "display_labels": {
    "bacterial_blight": "Bệnh bạc lá",
    "blast": "Bệnh đạo ôn",
    "brown_spot": "Bệnh đốm nâu",
    "tungro": "Bệnh vàng lùn"
  },
  "scientific_names": {
    "bacterial_blight": "Xanthomonas oryzae pv. oryzae",
    "blast": "Magnaporthe oryzae",
    "brown_spot": "Bipolaris oryzae",
    "tungro": "Rice tungro bacilliform virus"
  },
  "recommendations": {
    "bacterial_blight": "...",
    "blast": "...",
    "brown_spot": "...",
    "tungro": "..."
  },
  "severity": {
    "bacterial_blight": "danger",
    "blast": "danger",
    "brown_spot": "warning",
    "tungro": "danger"
  },
  "scaler_mean": [0.0, 0.0, "..."],
  "scaler_scale": [1.0, 1.0, "..."],
  "coef": [
    [0.1, -0.2, "..."],
    [0.0, 0.3, "..."],
    [0.2, 0.1, "..."],
    [-0.1, 0.0, "..."]
  ],
  "intercept": [0.0, 0.0, 0.0, 0.0],
  "metrics": {
    "grouped_80_20": {"accuracy": 0.99, "macro_f1": 0.99, "n_test": 1338},
    "random_80_20": {"accuracy": 1.0, "macro_f1": 1.0, "n_test": 1187}
  },
  "trained_at": "2026-12-05T..."
}
```

## Quy ước

- `coef` shape: `n_classes x n_features`; `intercept` dài `n_classes`.
- `scaler_mean` có thể `null`; nếu có, Rust tính `(x - mean) / scale`.
- `scaler_scale` bắt buộc nếu có scaler; tránh chia 0 (Python dùng 1.0).
- `feature`:
  - `"hsv"`: 521 features (8×8×8 histogram + 9 color moments).
  - `"hog"`: 8100 features (128×128, cell 8×8, block 2×2, 9 bins).
- `input_size`: 128 cho cả hai.
- `kind`: `hsv_logreg` or `hog_logreg`.
- `classes` thứ tự cố định; `coef`/`intercept` theo đúng thứ tự này.
- `confidence` = softmax(logits) * 100; top-k lấy 4 lớp.
- Không cần `probability` calibration; score là softmax của logits.

## Parity

Cần test:

1. Cùng 20–50 ảnh, Python `hsv_features` và Rust `hsv_features` lệch tuyệt đối trung bình < 1e-4.
2. Cùng model, top-1 khớp 100% trên 200 ảnh.
3. HOG: lệch tuyệt đối trung bình < 1e-4; top-1 khớp 100%.

Nếu lệch, ghi rõ ảnh và feature index để sửa.
