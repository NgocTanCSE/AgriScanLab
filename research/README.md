# AgriScan Lab — research pipeline

Bản lab của AgriScan AI, phục vụ đề tài:

> **Nhận biết bệnh trên lá, kiểm chứng chéo giữa các vườn: mô hình có học đặc điểm bệnh hay chỉ học chỗ chụp?**

Repo gốc `DetectPLanet` **không bị sửa**. Mọi thay đổi nằm trong repo này
(`AgriScanLab`, nhánh `lab/topic-15`).

## Trạng thái

- [x] Tách repo, tạo nhánh lab.
- [x] Kế hoạch chi tiết: `tasks/lab-plan.md`.
- [ ] P1 — manifest + splits.
- [ ] P2 — baseline HSV/HOG + SVM.
- [ ] P3 — MobileNetV3 linear probe / fine-tune.
- [ ] P4 — background-only, Grad-CAM, thống kê.
- [ ] P5 — model service.
- [ ] P6 — Lab app.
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

## Lệnh dự kiến

```bash
cd research
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt

# Tải dữ liệu (cần ~/.kaggle/kaggle.json)
python scripts/download_data.py --config configs/data.yaml

# Manifest + split
python scripts/build_manifest.py --config configs/data.yaml
python scripts/make_splits.py --config configs/splits.yaml

# Baseline
python scripts/train_classical.py --config configs/models.yaml --model hsv_svm
python scripts/train_classical.py --config configs/models.yaml --model hog_svm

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

## Liên kết

- Kế hoạch đầy đủ: [`../tasks/lab-plan.md`](../tasks/lab-plan.md)
- App gốc (không sửa): `/home/ngoctan/Downloads/DetectPLanet`
