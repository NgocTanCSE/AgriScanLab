# AgriScan Lab — research pipeline

Bản lab của AgriScan AI, phục vụ đề tài:

> **Nhận biết bệnh trên lá, kiểm chứng chéo giữa các vườn: mô hình có học đặc điểm bệnh hay chỉ học chỗ chụp?**

Repo gốc `DetectPLanet` **không bị sửa**. Mọi thay đổi nằm trong repo này
(`AgriScanLab`, nhánh `lab/topic-15`).

## Trạng thái

- [x] Tách repo, tạo nhánh lab.
- [x] Kế hoạch chi tiết: `tasks/lab-plan.md`.
- [x] `lab_ml/` — feature HSV/HOG dùng chung.
- [x] `train_classical.py` — HSV+SVM, HOG+SVM; lưu model + meta + metrics.
- [x] `model_service/` — FastAPI `/health`, `/models`, `/predict`.
- [x] `lab_web/` — Lab Web Console (thu thập, dự đoán, so sánh, dữ liệu, model).
- [x] Backend `/lab/*` + bảng `lab_captures`, `lab_predictions`.
- [x] Docker Compose lab chạy được, không đụng app gốc.
- [x] `build_manifest.py` + `make_splits.py` — manifest, random/grouped/GroupKFold.
- [ ] P3 — MobileNetV3 linear probe / fine-tune.
- [ ] P4 — background-only, Grad-CAM, bootstrap/McNemar.
- [ ] P7 — báo cáo.

## Cấu trúc

```text
research/
├── configs/        # YAML: data, split, model
├── data/
│   ├── manifests/  # CSV nhỏ, có thể commit
│   ├── splits/     # JSON/CSV nhỏ, có thể commit
│   ├── raw/        # gitignore
│   ├── interim/    # gitignore
│   └── processed/  # gitignore
├── src/            # thư viện dùng chung
├── scripts/        # entry point CLI
└── outputs/        # gitignore: metrics, figures, checkpoints
```

## Nguyên tắc dữ liệu

- Không commit ảnh, dataset, checkpoint.
- Mỗi ảnh có `image_id`, `path`, `label`, `crop`, `source`, `group_id`,
  `sha256`, `label_source`.
- `group_id` là đơn vị chia train/test: mã vườn nếu tự chụp; prefix nhóm chụp
  nếu dùng bộ public (ví dụ `BLAST1`, `BROWNSPOT3`).
- Không dùng random split làm kết quả chính.
- Nếu không có `orchard_id` thật, báo cáo phải gọi là **cross-field/cross-region**,
  không gọi cross-orchard.

## Lệnh đã chạy được

```bash
cd /home/ngoctan/Downloads/AgriScanLab

# Baseline HSV + RBF SVM (nhẹ, chạy CPU ~20 s)
python3 research/scripts/train_classical.py \
  --data-dir ".research_data/benh_lua/Rice Leaf Disease Images" \
  --model hsv_svm --seed 0

# Baseline HOG + SGD logistic (~4–5 phút trên CPU)
python3 research/scripts/train_classical.py \
  --data-dir ".research_data/benh_lua/Rice Leaf Disease Images" \
  --model hog_svm --seed 0

# Model service đọc volume research/outputs/models
docker compose -p agriscan-lab -f docker-compose.lab.yml restart lab-model

# Manifest + split (đã chạy được)
python3 research/scripts/build_manifest.py \
  --data-dir ".research_data/benh_lua/Rice Leaf Disease Images" \
  --source rice_leaf --crop rice \
  --out research/data/manifests/rice_leaf.csv

python3 research/scripts/make_splits.py \
  --manifest research/data/manifests/rice_leaf.csv \
  --out-dir research/data/splits --group-key group_id
```

## Lệnh dự kiến (chưa viết)

```bash
# CNN (CPU: linear probe; GPU: fine-tune)
python scripts/train_cnn.py --config configs/models.yaml --mode linear_probe
python scripts/train_cnn.py --config configs/models.yaml --mode finetune

# Đánh giá + shortcut analysis
python scripts/evaluate.py --config configs/models.yaml
python scripts/background_analysis.py --config configs/models.yaml
python scripts/run_gradcam.py --config configs/models.yaml
python scripts/stats_tests.py --config configs/models.yaml
```

## Kết quả pilot (định hướng, không phải kết quả cuối)

| Thí nghiệm | Kết quả |
|---|---|
| HSV + RBF SVM, random | 100% |
| HSV + RBF SVM, grouped | 99,9% |
| HSV, background-only proxy | 100% |
| Phân loại mức nhóm chụp bằng mean HSV, LOGO | 100% |
| HOG + linear SVM, random | 68–72,5% |
| HOG + linear SVM, grouped | 46–60% |
| HSV + SVM, 53 ảnh lúa Việt Nam | 37,7% (chance 33,3%) |

Pilot cho thấy dữ liệu public có confound màu/nền mạnh; kết quả cuối cần mask lá
chuẩn, CNN và OOD lớn hơn.

## Export cho Rust Plan B

```bash
python3 research/scripts/export_rust_models.py
# hoặc chỉ kiểm tra:
python3 research/scripts/export_rust_models.py --check-only
```

Output:

- `rust_lab/models/hsv_logreg_rice.json` — 4×521, grouped 99,93%.
- `rust_lab/models/hog_logreg_rice.json` — 4×8100, grouped 66,59%.
- `research/data/parity/parity_images.json` — 10 ảnh, feature HSV/HOG.
- `research/data/parity/parity_predictions.json` — 200 ảnh, top-1/top-k Python.

Parity Rust vs Python: **200/200** top-1 cho cả hai model.

Kết quả hold-out + external VN: [`../docs/lab/ACCURACY.md`](../docs/lab/ACCURACY.md).

## Liên kết

- Kế hoạch đầy đủ: [`../tasks/lab-plan.md`](../tasks/lab-plan.md)
- Kế hoạch Rust: [`../tasks/rust-plan-b.md`](../tasks/rust-plan-b.md)
- App gốc (không sửa): `/home/ngoctan/Downloads/DetectPLanet`
