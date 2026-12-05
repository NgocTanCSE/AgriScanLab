# Kế hoạch: Clone AgriScan AI thành bản Lab cho đề tài 15

- **Trạng thái:** kế hoạch đã chốt cấu trúc, chưa viết code nghiệp vụ.
- **Ngày lập:** 2026-12-05
- **Chủ đề:** Nhận biết bệnh trên lá, kiểm chứng chéo giữa các vườn — mô hình học đặc điểm bệnh hay chỉ học chỗ chụp?
- **Repo gốc (KHÔNG ĐƯỢC SỬA):** `/home/ngoctan/Downloads/DetectPLanet`
- **Repo lab:** `/home/ngoctan/Downloads/AgriScanLab`
- **Nhánh lab:** `lab/topic-15`
- **Commit gốc khi clone:** `a7d1de2cc0cce79015f0ec868ae07147b742b78f`

---

## 0. Mục tiêu

Tạo một bản **AgriScan Lab** độc lập, phục vụ đúng đề tài 15:

1. Thu thập ảnh lá có metadata vườn/nhóm chụp.
2. Huấn luyện và so sánh mô hình cổ điển (HSV/HOG + SVM) với CNN nhẹ.
3. Đo **accuracy trong vườn** và **accuracy ngoài vườn**.
4. Chứng minh mô hình học bệnh hay học nền/nơi chụp bằng:
   - chia nhóm theo vườn (group split / leave-one-orchard-out),
   - background-only / foreground-only,
   - Grad-CAM,
   - background randomization,
   - chuẩn hoá màu.
5. Có demo app chạy được với model thật, nhưng **không phá app gốc**.

**Không làm trong plan này:**

- Không sửa repo gốc.
- Không train CNN từ đầu trên CPU.
- Không dùng nhãn do LLM sinh làm ground truth.
- Không commit dataset, checkpoint, ảnh chụp.
- Không làm TFLite on-device trong 5 tuần (để future work).

---

## 1. Nguyên tắc bất di bất dịch

| Quy tắc | Cách thực hiện |
|---|---|
| Repo gốc không đổi | Mọi thay đổi chỉ trong `/home/ngoctan/Downloads/AgriScanLab` |
| Không push nhầm về repo gốc | Đổi `origin` cũ thành `upstream`, chặn push; thêm remote mới nếu cần |
| Không lẫn dữ liệu | `.research_data/`, `research/data/raw|interim|processed`, `research/outputs/` đều gitignore |
| Không lẫn app | Đổi `applicationId`/flavor lab, app name “AgriScan Lab” |
| Không lẫn backend | Docker compose project `agriscan-lab`, DB `agriscan_lab`, port riêng |
| Tái lập | Mọi split/model đều có seed, config YAML, metrics JSON |
| Trung thực khoa học | Public data phải gọi đúng là cross-field/cross-region nếu không có mã vườn |

---

## 2. Clone và cô lập môi trường

### 2.1 Lệnh đã chạy

```bash
cd /home/ngoctan/Downloads
git clone /home/ngoctan/Downloads/DetectPLanet AgriScanLab
cd AgriScanLab
git switch -c lab/topic-15
```

### 2.2 Việc phải làm ngay sau clone

```bash
cd /home/ngoctan/Downloads/AgriScanLab

# Đổi tên remote cũ để không push nhầm về repo gốc
git remote rename origin upstream
git remote set-url --push upstream DISABLED

# Nếu có repo GitHub riêng cho lab:
# git remote add origin git@github.com:<user>/AgriScanLab.git
# git push -u origin lab/topic-15

# Kiểm tra repo gốc vẫn sạch
git -C /home/ngoctan/Downloads/DetectPLanet status --porcelain
git -C /home/ngoctan/Downloads/DetectPLanet rev-parse HEAD
```

**Điều kiện đạt:** repo gốc in ra rỗng ở `status --porcelain` và HEAD vẫn là `a7d1de2...`.

### 2.3 Cô lập app Android

- Thêm **product flavor `lab`** trong `android/app/build.gradle`:
  ```gradle
  flavorDimensions "edition"
  productFlavors {
      prod { dimension "edition"; applicationIdSuffix ""; resValue "string", "app_name", "AgriScan AI" }
      lab  { dimension "edition"; applicationIdSuffix ".lab"; resValue "string", "app_name", "AgriScan Lab" }
  }
  ```
- Không cần đổi package Kotlin `com.agriscan.ai`; `applicationId` khác là đủ để cài song song.
- Nếu flavor phức tạp với RN CLI, phương án B: đổi `applicationId` thành `com.agriscan.lab` và `strings.xml` thành “AgriScan Lab”; đây là bản lab riêng, không cần build prod nữa.
- Metro port riêng: `npm start -- --port 8082`; `adb reverse tcp:8082 tcp:8082`.
- API port riêng: `8887` (xem 2.4).

### 2.4 Cô lập backend

Tạo `docker-compose.lab.yml` (override, không sửa file gốc nếu không cần):

```yaml
services:
  postgres:
    container_name: agriscan-lab-postgres
    environment:
      POSTGRES_DB: agriscan_lab
    ports:
      - "15433:5432"
    volumes:
      - lab_pgdata:/var/lib/postgresql/data

  api:
    container_name: agriscan-lab-api
    ports:
      - "8887:80"
      - "1888:80"     # OAuth relay riêng nếu cần
    environment:
      DB_NAME: agriscan_lab
      LAB_MODE: "1"
      AI_ENDPOINT: http://lab-model:8000/predict
      LAB_MODEL_NAME: mobilenetv3_small_rice
      LAB_MODEL_VERSION: "0.1.0"

  lab-model:
    build:
      context: ./model_service
      dockerfile: Dockerfile
    container_name: agriscan-lab-model
    ports:
      - "8000:8000"
    volumes:
      - ./research/outputs/models:/models:ro

volumes:
  lab_pgdata:
```

Chạy:

```bash
cd /home/ngoctan/Downloads/AgriScanLab
docker compose -p agriscan-lab -f docker-compose.yml -f docker-compose.lab.yml up --build -d
```

**Không chạy chung project name `detectplanet`** để tránh đụng container/volume với app gốc.

---

## 3. Kiến trúc bản lab

```
┌─────────────────────────────────────────────────────────────┐
│  AgriScan Lab app (React Native CLI, flavor lab)            │
│  Camera → Lab Capture → Scan → Result → History → Lab Home   │
└──────────────────────────┬──────────────────────────────────┘
                           │ HTTP :8887
┌──────────────────────────▼──────────────────────────────────┐
│  PHP API (giữ nguyên route cũ, thêm route /lab/*)            │
│  - /analyze        → lab model hoặc Cloudflare fallback      │
│  - /lab/captures   → lưu ảnh + metadata vườn                 │
│  - /lab/predict    → gọi model service, trả top-k            │
│  - /lab/metrics    → đọc metrics JSON của thực nghiệm        │
└───────────────┬──────────────────────────────┬──────────────┘
                │                              │
┌───────────────▼─────────────┐  ┌─────────────▼──────────────┐
│ PostgreSQL `agriscan_lab`   │  │ Python model service :8000  │
│ scans, lab_captures,        │  │ /health /models /predict    │
│ lab_models, lab_predictions │  │ MobileNetV3 / HSV-SVM / HOG │
└─────────────────────────────┘  └─────────────┬──────────────┘
                                                │
                                   ┌────────────▼─────────────┐
                                   │ research/ (offline)      │
                                   │ data → splits → train →  │
                                   │ eval → Grad-CAM → report │
                                   └──────────────────────────┘
```

---

## 4. Thay đổi so với app gốc

### 4.1 Giữ nguyên

- `frontend/screens/CameraScreen.js` — chụp ảnh.
- `frontend/screens/ScanScreen.js` — gọi `/analyze`, hiển thị pipeline.
- `frontend/screens/ResultScreen.js` — hiển thị kết quả; bổ sung top-k.
- `frontend/screens/HistoryScreen.js` — lịch sử.
- `api/controllers/ScanController.php` — giữ luồng cũ; thêm nhánh lab.
- `api/services/ai.php` — giữ Cloudflare fallback.
- `db/agriscan_schema_postgres.sql` — giữ nguyên; thêm migration lab riêng.
- `frontend_admin/` — giữ; chỉ thêm trang lab nếu cần.

### 4.2 Sửa nhỏ

| File/khu vực | Thay đổi | Lý do |
|---|---|---|
| `android/app/build.gradle` | flavor `lab`, `applicationIdSuffix ".lab"` | Cài song song app gốc |
| `android/app/src/main/res/values/strings.xml` | app name “AgriScan Lab” | Phân biệt trên launcher |
| `app.json` | `displayName` “AgriScan Lab” | Hiển thị |
| `frontend/utils/crops.js` | thêm `durian` nếu chọn sầu riêng | Model theo cây |
| `frontend/screens/ResultScreen.js` | card Top-k, badge model | Hiển thị model thật |
| `frontend/screens/ScanScreen.js` | hiển thị model name/latency | Demo lab |
| `frontend/App.js` | thêm tab “Lab” khi `LAB_MODE=1` | Tách luồng nghiên cứu |
| `api/services/ai.php` | thêm `crop` vào payload `AI_ENDPOINT` | Model theo cây |
| `api/controllers/ScanController.php` | nếu `LAB_MODE=1`, gọi `labPredict()` | Dùng model lab |
| `db/` | thêm `db/lab_schema.sql` | Không sửa schema gốc |

### 4.3 Thêm mới

- `research/` — pipeline offline.
- `model_service/` — FastAPI serving.
- `docker-compose.lab.yml` — override.
- `frontend/screens/LabCaptureScreen.js` — chụp + metadata vườn.
- `frontend/screens/LabHomeScreen.js` — dashboard lab.
- `frontend/screens/LabCompareScreen.js` — so sánh model trên cùng ảnh.
- `api/controllers/LabController.php` — endpoint lab.
- `api/services/lab_ai.php` — client gọi model service.
- `db/lab_schema.sql` — bảng lab.

### 4.4 Ẩn/giảm trong lab mode

Không xoá code, chỉ ẩn khi `LAB_MODE=1`:

- Cảnh báo thời tiết / tin chính thức / báo cáo cộng đồng.
- Chat AI.
- Thông báo.
- Các màn không liên quan đến thu thập/đánh giá.

Giữ lại nếu muốn demo sản phẩm; nhưng lab home nên tập trung vào:
**Capture → Predict → Compare → Export → Metrics**.

---

## 5. Cấu trúc thư mục lab

```text
AgriScanLab/
├── research/
│   ├── README.md
│   ├── requirements.txt
│   ├── configs/
│   │   ├── data.yaml
│   │   ├── splits.yaml
│   │   └── models.yaml
│   ├── data/
│   │   ├── manifests/          # CSV nhỏ, track được
│   │   ├── splits/             # JSON/CSV nhỏ, track được
│   │   ├── raw/                # gitignore
│   │   ├── interim/            # gitignore
│   │   └── processed/          # gitignore
│   ├── src/
│   │   ├── datasets.py
│   │   ├── features.py
│   │   ├── models.py
│   │   ├── metrics.py
│   │   ├── masks.py
│   │   ├── gradcam.py
│   │   └── viz.py
│   ├── scripts/
│   │   ├── download_data.py
│   │   ├── build_manifest.py
│   │   ├── make_splits.py
│   │   ├── extract_features.py
│   │   ├── train_classical.py
│   │   ├── train_cnn.py
│   │   ├── evaluate.py
│   │   ├── background_analysis.py
│   │   ├── run_gradcam.py
│   │   ├── stats_tests.py
│   │   └── make_report_figures.py
│   └── outputs/                # gitignore
├── model_service/
│   ├── app.py
│   ├── schemas.py
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/screens/Lab*.js
├── api/controllers/LabController.php
├── api/services/lab_ai.php
├── db/lab_schema.sql
├── docker-compose.lab.yml
└── tasks/lab-plan.md
```

---

## 6. Các phase triển khai

### P0 — Setup & cô lập (0,5 ngày)

- [ ] Đổi remote, chặn push về repo gốc.
- [ ] Thêm `.gitignore` lab (đã có).
- [ ] Tạo `research/`, `model_service/`, `db/lab_schema.sql`.
- [ ] Tạo `.env.lab` từ `.env.example`; đổi `API_URL=http://10.0.2.2:8887`.
- [ ] `docker compose -p agriscan-lab ... up` chạy được.
- [ ] App lab build/cài được song song app gốc.
- [ ] Kiểm tra repo gốc vẫn `git status` sạch.

**Điều kiện đạt:** app gốc vẫn mở bình thường; app lab cài cạnh; backend lab không đụng DB gốc.

### P1 — Research data pipeline (2–3 ngày)

- [ ] `download_data.py`: tải Rice Leaf Disease Images, Paddy Doctor, bộ 74 ảnh Việt Nam (Kaggle API).
- [ ] `build_manifest.py`: quét ảnh, kiểm tra hỏng, sinh `image_id`, `sha256`, `label`, `group_id`, `source`.
- [ ] Dedup: SHA256 + pHash; gắn `near_duplicate_group`.
- [ ] `make_splits.py`: random, group 80/20, GroupKFold 5, LOGO (nếu có `orchard_id`), cross-domain.
- [ ] Lưu split JSON kèm seed; không commit ảnh.
- [ ] Vẽ phân bố lớp/nhóm/miền.

**Điều kiện đạt:** có manifest + ít nhất 3 kiểu split; tái lập bằng seed; biết chính xác ảnh nào thuộc nhóm nào.

### P2 — Baseline cổ điển (2–3 ngày)

- [ ] HSV histogram (8×8×8) + color moments + RBF SVM.
- [ ] HOG (128×128, 8×8 cell, 2×2 block, 9 bin) + linear SVM.
- [ ] LBP/GLCM (tuỳ chọn) + SVM.
- [ ] Grid search nhỏ: `C`, `gamma`; lưu best params.
- [ ] Đánh giá random vs grouped vs GroupKFold.
- [ ] Lưu metrics JSON + confusion matrix + model `.joblib`.

**Điều kiện đạt:** bảng baseline đầy đủ; giải thích được vì sao HSV có thể “quá cao”.

### P3 — CNN và transfer learning (3–5 ngày)

- [ ] `train_cnn.py`: MobileNetV3-Small, ImageNet pretrain.
- [ ] Chế độ A: frozen backbone + linear classifier (chạy CPU).
- [ ] Chế độ B: fine-tune 1–2 block cuối (Kaggle GPU).
- [ ] Augmentation: random resized crop, flip, color jitter nhẹ, rotation nhỏ.
- [ ] Lưu checkpoint, config, metrics, log.
- [ ] So sánh với baseline cổ điển.

**Điều kiện đạt:** có model MobileNetV3 linear probe + fine-tune; kết quả in-domain/out-domain; checkpoint tái sử dụng được cho model service.

### P4 — Phân tích shortcut “học bệnh hay học chỗ chụp” (3–4 ngày)

- [ ] `masks.py`: GrabCut/HSV leaf mask; kiểm tra trực quan 20 ảnh.
- [ ] Background-only: train trên vùng nền; test trên vùng nền.
- [ ] Foreground-only: train trên vùng lá; test trên vùng lá.
- [ ] Lesion-only/non-lesion: dùng RiceSeg-5932 nếu tải được.
- [ ] Background randomization: ghép lá lên nền ngẫu nhiên; train lại; test OOD.
- [ ] Color normalization: gray-world/CLAHE; so gap.
- [ ] Grad-CAM: `r_in` trong/ngoài mask; lưu ảnh overlay.
- [ ] Group-level color classifier: LOGO trên mean HSV của nhóm.
- [ ] Thống kê: bootstrap CI, McNemar, ECE.

**Điều kiện đạt:** mỗi kết luận có ít nhất 2 loại bằng chứng; không kết luận chỉ từ một ảnh Grad-CAM.

### P5 — Model service (2–3 ngày)

- [ ] `model_service/app.py`: FastAPI, `/health`, `/models`, `/predict`.
- [ ] Load model từ `research/outputs/models/`; class map từ config.
- [ ] Trả đúng contract `normalizePrediction()`: `crop`, `disease`, `disease_label`, `confidence`, `severity`, `topk`, `model_name`, `model_version`, `latency_ms`.
- [ ] `Dockerfile`; chạy port 8000.
- [ ] Test bằng `curl` với ảnh mẫu.
- [ ] Fallback: nếu service lỗi, PHP gọi Cloudflare LLM.

**Điều kiện đạt:** `curl /predict` trả JSON hợp lệ; app gọi được; latency CPU chấp nhận (< 500 ms/ảnh).

### P6 — Lab app UX (3–4 ngày)

- [ ] `LabCaptureScreen`: camera + form `orchard_id`, `plant_id`, `leaf_id`, `label`, `severity`, `notes`.
- [ ] `LabHomeScreen`: số ảnh theo vườn/lớp; model đang dùng; nút Capture/Compare/Export.
- [ ] `LabCompareScreen`: cùng một ảnh, chạy 2–3 model, hiển thị top-k cạnh nhau.
- [ ] `ResultScreen`: thêm card Top-k + badge model + metadata vườn.
- [ ] `HistoryScreen`: lọc theo vườn/model; nút export CSV.
- [ ] `Settings`: API URL, model service URL, lab mode.
- [ ] Ẩn các màn không liên quan khi `LAB_MODE=1`.

**Điều kiện đạt:** demo được luồng Capture → Predict → Compare → Export; app không crash; `npm run validate` pass.

### P7 — Đánh giá và báo cáo (5–7 ngày)

- [ ] `evaluate.py`: metrics tổng hợp, per-class, confusion matrix.
- [ ] `stats_tests.py`: bootstrap CI, McNemar, ECE, kappa.
- [ ] `make_report_figures.py`: 8–10 hình, 6–8 bảng.
- [ ] Viết báo cáo theo khung 9 chương.
- [ ] Chèn công thức, dẫn nguồn, đánh số hình/bảng.
- [ ] Proofread chính tả; kiểm tra format.
- [ ] Slide 12–15 phút; tập trình bày.

**Điều kiện đạt:** báo cáo 20–25 trang, 25–35 tài liệu, 8–10 hình, 6–8 bảng; số liệu khớp với `research/outputs/metrics/`.

### P8 — QA & bàn giao (1–2 ngày)

- [ ] `npm run validate` pass.
- [ ] `npm run web:bundle` pass.
- [ ] `docker compose -p agriscan-lab ps` healthy.
- [ ] API test: `/health`, `/lab/predict`, `/analyze`.
- [ ] Repo gốc `git status` sạch, HEAD không đổi.
- [ ] README lab: cách chạy app, service, thực nghiệm.
- [ ] Tag `lab-v0.1` sau khi hoàn tất.

---

## 7. Ma trận thí nghiệm

| Mã | Câu hỏi | Dữ liệu | Chia | Model | Metric | Output |
|---|---|---|---|---|---|---|
| E1 | In-domain accuracy | Rice source | Random 80/20 | HSV, HOG, CNN | Acc, macro-F1 | Bảng 1 |
| E2 | Grouped accuracy | Rice source | GroupKFold 5 | HSV, HOG, CNN | Acc ± std | Bảng 2 |
| E3 | Cross-domain gap | Rice → Paddy Doctor/VN | Train source, test target | HSV, HOG, CNN | Acc, gap | Bảng 3, heatmap |
| E4 | Background-only | Rice source | GroupKFold | HSV, HOG, CNN | Acc vs 1/K | Bảng 4 |
| E5 | Foreground-only | Rice source | GroupKFold | HSV, HOG, CNN | Acc | Bảng 4 |
| E6 | Background randomization | Rice source | GroupKFold | CNN | Acc in/out | Bảng 5 |
| E7 | Color normalization | Rice source | GroupKFold | HSV, CNN | ΔAcc | Bảng 5 |
| E8 | Grad-CAM inside/outside | Rice + VN | — | CNN | `r_in` | Hình 6 |
| E9 | Calibration | Rice + VN | — | CNN, SVM | ECE | Hình 7 |
| E10 | Model comparison | cùng test set | — | SVM vs CNN vs LLM | McNemar | Bảng 6 |

**Giả thuyết:**

- H1: Acc_grouped < Acc_random (do leakage nhóm chụp).
- H2: Acc_OOD < Acc_in (domain shift).
- H3: Background-only > 1/K (shortcut nền).
- H4: Background randomization giảm gap OOD.
- H5: CNN có `r_in` cao hơn HSV/HOG nếu học bệnh thật; nếu `r_in` thấp, CNN cũng học nền.

---

## 8. Kế hoạch dữ liệu

### 8.1 Phương án A — tự chụp vườn (ưu tiên)

- 3 vườn, cách nhau ≥ 5 km hoặc khác huyện.
- Cây: **lúa** (hợp app) hoặc **sầu riêng** (đúng “vườn”).
- 3 bệnh + khỏe; 50–100 ảnh/lớp/vườn; tổng 600–1.200.
- Mỗi lá: 1 ảnh cận cảnh + 1 ảnh toàn cây (có nền).
- Metadata: `orchard_id`, `plant_id`, `leaf_id`, `date`, `time`, `weather`, `device`, `label`, `severity`, `annotator`, `gps_rounded`.
- Chuyên gia xác nhận; double-label 10–20%; Cohen's kappa.
- Không chụp mặt người; có sự đồng ý; không phát hành ảnh nếu chưa được phép.

### 8.2 Phương án B — dữ liệu công khai (dự phòng)

- **Nguồn:** Rice Leaf Disease Images (5.932 ảnh, 4 lớp, 29 nhóm chụp).
- **OOD 1:** Paddy Doctor, map 4 lớp: Blast, Brown spot, Bacterial leaf blight, Normal.
- **OOD 2:** 74 ảnh lúa Việt Nam (70 unique) — chỉ định tính.
- **Tùy chọn:** CropDG (PlantVillage + CCMT → PlantDoc) cho cà chua/ngô.
- Gọi đúng: **cross-field/cross-region**, không gọi cross-orchard nếu không có mã vườn.
- Ghi rõ hạn chế trong Limitations.

### 8.3 Quy ước nhãn

```text
bacterial_blight  → Bệnh bạc lá
blast             → Bệnh đạo ôn
brown_spot        → Bệnh đốm nâu
tungro            → Bệnh vàng lùn
healthy           → Khỏe
```

- Không gộp nhãn mơ hồ.
- Ảnh không rõ bệnh → `uncertain`, loại khỏi test hoặc báo riêng.
- Lưu `label_source`: `expert`, `field_guide`, `web`, `llm` (LLM không dùng làm ground truth).

---

## 9. Kế hoạch model

### 9.1 Classical

- HSV histogram 8×8×8 + color moments (mean/std/skew) + RBF SVM.
- HOG 128×128, cell 8×8, block 2×2, 9 bin + linear SVM.
- LBP/GLCM + SVM (tuỳ chọn).
- Grid search nhỏ: `C ∈ {0.1, 1, 10}`, `gamma ∈ {scale, 0.001, 0.01}`.
- Chuẩn hoá feature; cân nhắc class weight.

### 9.2 CNN

- MobileNetV3-Small (ImageNet), input 224×224.
- Linear probe: frozen backbone, logistic regression/linear SVM.
- Fine-tune: mở 1–2 block cuối, LR 1e-4, batch 32, 10–15 epoch, early stopping.
- Augmentation: RandomResizedCrop(0.7–1.0), horizontal flip, color jitter nhẹ, rotation ±15°.
- Không dùng vertical flip (lá có hướng).
- Lưu checkpoint + config + class map.

### 9.3 Compute

| Việc | Máy | Thời gian ước tính |
|---|---|---|
| HSV/HOG feature + SVM | CPU | 10–30 phút |
| MobileNetV3 linear probe | CPU | 20–40 phút |
| Fine-tune MobileNetV3 | Kaggle T4 | 30–90 phút |
| Grad-CAM 200 ảnh | CPU | 5–10 phút |
| Bootstrap/McNemar | CPU | < 5 phút |

---

## 10. Kế hoạch đánh giá

### 10.1 Metrics

- Accuracy, macro-F1, balanced accuracy.
- Per-class precision/recall/F1.
- Confusion matrix.
- Top-k accuracy (k=2,3).
- ECE + reliability diagram.
- OOD gap = Acc_in − Acc_out; relative drop = gap / Acc_in.

### 10.2 Thống kê

- Bootstrap 1.000 lần, CI 95% (percentile).
- McNemar test cho hai model trên cùng test set.
- Cohen's kappa cho đồng thuận nhãn.
- Mean ± std qua 3–5 seed.

### 10.3 Hình/bảng

1. Sơ đồ pipeline.
2. Ảnh mẫu theo vườn/miền.
3. Phân bố lớp × vườn.
4. Ma trận accuracy train × test.
5. Random vs grouped bar chart.
6. Full vs background-only vs foreground-only.
7. Grad-CAM đúng/sai + mask.
8. Confusion matrix in/out.
9. Reliability diagram.
10. Bảng ablation.

---

## 11. Thay đổi API/DB cụ thể

### 11.1 DB lab

`db/lab_schema.sql` (idempotent):

```sql
CREATE TABLE IF NOT EXISTS lab_captures (
  id            VARCHAR(32) PRIMARY KEY,
  image         VARCHAR(255) NOT NULL,
  crop          VARCHAR(32)  NOT NULL,
  orchard_id    VARCHAR(64)  NOT NULL,
  plant_id      VARCHAR(64)  NOT NULL DEFAULT '',
  leaf_id       VARCHAR(64)  NOT NULL DEFAULT '',
  label         VARCHAR(64)  NOT NULL,
  severity      VARCHAR(32)  NOT NULL DEFAULT 'unknown',
  notes         TEXT,
  gps_lat       NUMERIC(9,6),
  gps_lon       NUMERIC(9,6),
  captured_at   TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  device        VARCHAR(128) NOT NULL DEFAULT '',
  annotator     VARCHAR(64)  NOT NULL DEFAULT '',
  label_source  VARCHAR(32)  NOT NULL DEFAULT 'expert',
  split_group   VARCHAR(64)  NOT NULL DEFAULT '',
  created_at    TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS lab_models (
  name        VARCHAR(64) PRIMARY KEY,
  version     VARCHAR(32) NOT NULL,
  kind        VARCHAR(32) NOT NULL,  -- hsv_svm, hog_svm, cnn
  metrics     JSONB,
  config      JSONB,
  created_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS lab_predictions (
  id          VARCHAR(32) PRIMARY KEY,
  capture_id  VARCHAR(32) REFERENCES lab_captures(id) ON DELETE CASCADE,
  model_name  VARCHAR(64) NOT NULL,
  version     VARCHAR(32) NOT NULL,
  label       VARCHAR(64) NOT NULL,
  confidence  NUMERIC(5,2) NOT NULL,
  topk        JSONB,
  latency_ms  INTEGER,
  created_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

### 11.2 Endpoint lab

| Method | Path | Chức năng |
|---|---|---|
| POST | `/lab/captures` | Lưu ảnh + metadata |
| GET | `/lab/captures` | Danh sách, lọc theo vườn/lớp |
| POST | `/lab/predict` | Gọi model service, trả top-k |
| GET | `/lab/models` | Danh sách model/version/metrics |
| GET | `/lab/metrics` | Metrics JSON của thực nghiệm |
| GET | `/lab/export.csv` | Export metadata + nhãn + dự đoán |

### 11.3 Tích hợp `/analyze`

- Nếu `LAB_MODE=1` và `AI_ENDPOINT` có giá trị:
  - Gọi `labPredict()` thay vì `aiDiagnose()`.
  - Nếu lỗi/timeout → fallback Cloudflare.
- Nếu `LAB_MODE=0`: giữ nguyên hành vi app gốc.
- Thêm `crop` vào payload gửi model service.
- Thêm `model_name`/`model_version` vào response và pipeline step.

---

## 12. Khung báo cáo

**Tên đề tài:** Nhận biết bệnh trên lá lúa và kiểm chứng chéo giữa các vườn: mô hình học đặc điểm bệnh hay đặc điểm nơi chụp?

1. **Mở đầu** — lý do, câu hỏi, đóng góp, ba câu input/output/metric.
2. **Cơ sở lý thuyết** — Ch2 màu/HSV; Ch3 histogram; Ch4 HOG/LBP/SIFT; Ch5 SVM/CNN/transfer learning.
3. **Dữ liệu** — nguồn, quy mô, nhãn, miền, nhóm chụp, ethics.
4. **Phương pháp** — pipeline, split, model, shortcut tests, metrics.
5. **Thiết lập thực nghiệm** — hyperparameters, seed, compute.
6. **Kết quả** — in-domain, grouped, OOD, background, Grad-CAM, calibration.
7. **Thảo luận** — vì sao gap; model học gì; ý nghĩa cho app.
8. **Hạn chế** — dữ liệu, nhãn, domain proxy, sample size.
9. **Kết luận & hướng phát triển** — app integration, on-device, active learning.
10. **Tài liệu tham khảo** — 25–35 mục.

**Công thức phải có:**

- Grouped split/LOGO.
- HSV histogram, intersection/chi-square/Bhattacharyya.
- HOG.
- SVM primal/dual/RBF.
- CNN convolution, BatchNorm, softmax, cross-entropy.
- Transfer learning/linear probe.
- Grad-CAM.
- Accuracy/macro-F1/balanced accuracy.
- Bootstrap CI, McNemar, ECE, Cohen's kappa.
- Domain gap bound (tuỳ chọn).

---

## 13. Timeline 5 tuần

| Tuần | Ngày | Việc | Mốc |
|---|---|---|---|
| 1 | 05–11/12 | P0 + P1: clone, cô lập, tải data, manifest, split | App lab chạy; split xong |
| 2 | 12–18/12 | P2 + P3: baseline HSV/HOG, CNN linear probe | Bảng baseline + CNN đầu tiên |
| 3 | 19–25/12 | P4: OOD, background, Grad-CAM, stats | Bảng/hình kết quả chính |
| 4 | 26/12–01/01 | P5 + P6: model service, lab app, demo | Demo Capture → Predict |
| 5 | 02–08/01 | P7 + P8: báo cáo, slide, QA | Bản cuối + slide |
| Nộp | 09/01 | Nộp/trình bày | — |

**Milestone cứng:**

- 12/12: có manifest + 3 split + baseline HSV/HOG.
- 19/12: có CNN linear probe + kết quả grouped/OOD.
- 26/12: có background/Grad-CAM + draft phương pháp.
- 02/01: có demo app + báo cáo 70%.
- 08/01: khóa bản cuối.

---

## 14. Definition of Done

- [ ] Repo gốc: `git status --porcelain` rỗng; HEAD `a7d1de2...`.
- [ ] Repo lab: branch `lab/topic-15`; app build/cài được; `npm run validate` pass.
- [ ] Backend lab: `docker compose -p agriscan-lab ps` healthy; API `/health` OK.
- [ ] Model service: `/predict` trả top-k; latency < 500 ms/ảnh CPU.
- [ ] Research: manifest + split + metrics JSON tái lập bằng seed.
- [ ] Kết quả: ít nhất 6 bảng, 8 hình; có CI và test thống kê.
- [ ] Báo cáo: 20–25 trang, 25–35 tài liệu, không lỗi chính tả.
- [ ] Slide: 12–15 phút; demo app lab.
- [ ] Không commit data/checkpoint; `.gitignore` đúng.

---

## 15. Rủi ro và giảm thiểu

| Rủi ro | Mức | Giảm thiểu |
|---|---|---|
| Không có ảnh nhiều vườn | Cao | Tự chụp 2–3 vườn; nếu không, dùng public + gọi cross-field |
| Nhãn sai | Cao | Chuyên gia; double-label; loại `uncertain` |
| Ảnh augment gần trùng | Cao | pHash + group split; không random split |
| HSV quá cao gây ngộ nhận | Cao | Background-only, mask lá, Grad-CAM, báo cáo như confound |
| Không GPU | TB | Linear probe CPU; fine-tune Kaggle |
| LLM không tái lập | TB | Không dùng làm model chính |
| OOD Việt Nam quá nhỏ | TB | Định tính + CI; thêm Paddy Doctor |
| App lab đụng app gốc | TB | Flavor `.lab`, port riêng, DB riêng, compose project riêng |
| Quá thời gian | Cao | Ưu tiên E1–E4; E6–E10 làm sau nếu còn |
| Báo cáo lan man | TB | Khung 9 chương; mỗi mục gắn RQ |

---

## 16. Những điều không được làm

- Không `git commit`/`push` trong repo gốc.
- Không sửa `.env` gốc; dùng `.env.lab`.
- Không dùng chung container/volume/DB với app gốc.
- Không commit `research/data/raw`, `research/outputs`, checkpoint, ảnh chụp.
- Không dùng nhãn LLM làm ground truth.
- Không báo accuracy random split làm kết quả chính.
- Không gọi “cross-orchard” nếu không có `orchard_id` thật.
- Không train CNN từ đầu trên CPU.
- Không xoá tính năng app gốc; chỉ ẩn bằng `LAB_MODE`.

---

## 17. Quyết định còn mở

1. **Cây trồng:** lúa (hợp app, có data) hay sầu riêng (đúng “vườn”, gần Đồng Nai).
2. **Dữ liệu:** tự chụp 2–3 vườn hay public + cross-field.
3. **Mức tích hợp app:** chỉ demo `/analyze` + top-k, hay thêm Lab Capture/Compare/Export.
4. **Deadline/format:** số trang, mẫu báo cáo, ngôn ngữ.
5. **Compute:** dùng Kaggle Notebook hay Colab.

---

## 18. Lệnh tham khảo

```bash
# Repo gốc — chỉ kiểm tra, không sửa
git -C /home/ngoctan/Downloads/DetectPLanet status --porcelain
git -C /home/ngoctan/Downloads/DetectPLanet rev-parse HEAD

# Repo lab
cd /home/ngoctan/Downloads/AgriScanLab
git status
git branch --show-current

# App lab
npm install
npm start -- --port 8082
npm run android:reverse
npm run validate

# Backend lab
docker compose -p agriscan-lab -f docker-compose.yml -f docker-compose.lab.yml up --build -d
docker compose -p agriscan-lab ps
curl -s http://localhost:8887/health

# Model service
cd model_service
uvicorn app:app --host 0.0.0.0 --port 8000
curl -s http://localhost:8000/health
curl -s -X POST http://localhost:8000/predict \
  -H 'Content-Type: application/json' \
  -d '{"image":"data:image/jpeg;base64,...","crop":"rice"}'
```

---

## 19. Kết quả pilot đã có (dùng để định hướng, không phải kết quả cuối)

- HSV + RBF SVM: random 100%, grouped 99,9%, background-only 100%, foreground-only 100%.
- Phân loại mức nhóm chụp bằng mean HSV: LOGO 100%; khoảng cách trong lớp 0,0014 vs giữa lớp 0,1315.
- HOG + linear SVM: random 68–72,5%, grouped 46–60% → giảm 12–26 điểm.
- HSV + SVM trên 53 ảnh lúa Việt Nam: 37,7% (20/53), chance 33,3%, Wilson 95% CI 25,9–51,2%.

**Diễn giải:** dữ liệu public có confound màu/nền rất mạnh; random split thổi phồng accuracy; mô hình không chuyển được sang ảnh Việt Nam. Đây là động lực cho đề tài, nhưng kết quả cuối phải làm lại với mask lá chuẩn, CNN và OOD lớn hơn.

---

## 20. Backlog chi tiết

### P0 — Setup

| ID | Việc | File | Ước lượng | Phụ thuộc | Đạt khi |
|---|---|---|---|---|---|
| P0-01 | Đổi remote, chặn push gốc | — | 10 phút | — | `git remote -v` không trỏ push về repo gốc |
| P0-02 | Tạo `.env.lab` | `.env.lab` | 20 phút | — | `API_URL=http://10.0.2.2:8887` |
| P0-03 | Flavor lab | `android/app/build.gradle`, `strings.xml` | 1 giờ | — | Cài song song app gốc |
| P0-04 | Compose lab | `docker-compose.lab.yml` | 1 giờ | — | `docker compose -p agriscan-lab ps` healthy |
| P0-05 | Script kiểm tra gốc | `scripts/verify-original.sh` | 15 phút | — | In ra `ORIGINAL CLEAN` |
| P0-06 | Scaffold research | `research/` | 30 phút | — | `research/README.md` + config chạy được |

### P1 — Data

| ID | Việc | File | Ước lượng | Phụ thuộc | Đạt khi |
|---|---|---|---|---|---|
| P1-01 | Download Kaggle | `research/scripts/download_data.py` | 2 giờ | P0-06 | 3 bộ dữ liệu giải nén đúng |
| P1-02 | Manifest + SHA256 | `research/scripts/build_manifest.py` | 3 giờ | P1-01 | `manifest.csv` có `image_id,label,group_id,sha256` |
| P1-03 | Dedup pHash | `research/src/datasets.py` | 3 giờ | P1-02 | Báo cáo số ảnh trùng/không trùng |
| P1-04 | Split random/group/kfold | `research/scripts/make_splits.py` | 3 giờ | P1-02 | 3 file split JSON + seed |
| P1-05 | Kiểm tra phân bố | `research/scripts/make_splits.py` | 2 giờ | P1-04 | Bảng lớp × nhóm × miền |

### P2 — Classical

| ID | Việc | File | Ước lượng | Phụ thuộc | Đạt khi |
|---|---|---|---|---|---|
| P2-01 | HSV + color moments | `research/src/features.py` | 3 giờ | P1-02 | Feature shape đúng, unit test nhỏ |
| P2-02 | HOG | `research/src/features.py` | 4 giờ | P1-02 | So khớp `skimage.feature.hog` trên 1 ảnh |
| P2-03 | Train SVM | `research/scripts/train_classical.py` | 4 giờ | P2-01/02 | Metrics JSON + model `.joblib` |
| P2-04 | Grid search | `research/scripts/train_classical.py` | 3 giờ | P2-03 | Bảng best params |
| P2-05 | Confusion + CI | `research/scripts/evaluate.py` | 3 giờ | P2-03 | Hình + CSV |

### P3 — CNN

| ID | Việc | File | Ước lượng | Phụ thuộc | Đạt khi |
|---|---|---|---|---|---|
| P3-01 | Dataset/transform | `research/src/datasets.py` | 3 giờ | P1-04 | DataLoader chạy |
| P3-02 | Linear probe | `research/scripts/train_cnn.py` | 4 giờ | P3-01 | Checkpoint + metrics |
| P3-03 | Fine-tune | `research/scripts/train_cnn.py` | 4 giờ | P3-02 | Checkpoint + log |
| P3-04 | Export ONNX | `research/scripts/train_cnn.py` | 2 giờ | P3-02 | `model.onnx` load được |
| P3-05 | So sánh model | `research/scripts/evaluate.py` | 3 giờ | P2/P3 | Bảng SVM vs CNN |

### P4 — Shortcut analysis

| ID | Việc | File | Ước lượng | Phụ thuộc | Đạt khi |
|---|---|---|---|---|---|
| P4-01 | Leaf mask | `research/src/masks.py` | 4 giờ | P1-02 | 20 ảnh kiểm tra trực quan |
| P4-02 | Background-only | `research/scripts/background_analysis.py` | 4 giờ | P4-01 | Acc nền vs 1/K |
| P4-03 | Foreground-only | `research/scripts/background_analysis.py` | 2 giờ | P4-01 | Acc lá |
| P4-04 | Background randomization | `research/scripts/background_analysis.py` | 4 giờ | P4-01 | Bảng ΔAcc |
| P4-05 | Color normalization | `research/scripts/background_analysis.py` | 3 giờ | P2 | Bảng ΔAcc |
| P4-06 | Grad-CAM | `research/src/gradcam.py` | 4 giờ | P3 | Ảnh overlay + `r_in` |
| P4-07 | Stats | `research/scripts/stats_tests.py` | 4 giờ | P2/P3 | Bootstrap, McNemar, ECE |

### P5 — Model service

| ID | Việc | File | Ước lượng | Phụ thuộc | Đạt khi |
|---|---|---|---|---|---|
| P5-01 | FastAPI | `model_service/app.py` | 4 giờ | P3-04 | `/health`, `/models`, `/predict` |
| P5-02 | Docker | `model_service/Dockerfile` | 2 giờ | P5-01 | Container chạy |
| P5-03 | Client PHP | `api/services/lab_ai.php` | 3 giờ | P5-01 | Timeout/fallback |
| P5-04 | Route lab | `api/controllers/LabController.php`, `api/router.php` | 4 giờ | P5-03 | `curl /lab/predict` OK |

### P6 — Lab app

| ID | Việc | File | Ước lượng | Phụ thuộc | Đạt khi |
|---|---|---|---|---|---|
| P6-01 | `LAB_MODE` config | `frontend/utils/lab.js`, `App.js` | 2 giờ | P0-03 | Ẩn/hiện đúng |
| P6-02 | Lab Capture | `frontend/screens/LabCaptureScreen.js` | 5 giờ | P5-04 | Lưu ảnh + metadata |
| P6-03 | Lab Home | `frontend/screens/LabHomeScreen.js` | 4 giờ | P6-02 | Thống kê theo vườn |
| P6-04 | Compare | `frontend/screens/LabCompareScreen.js` | 4 giờ | P5-04 | 2–3 model trên 1 ảnh |
| P6-05 | Top-k + badge | `frontend/screens/ResultScreen.js` | 3 giờ | P5-04 | Hiển thị top-k/model |
| P6-06 | Export CSV | `frontend/screens/HistoryScreen.js`, API | 3 giờ | P6-02 | File CSV tải được |
| P6-07 | Validate | — | 1 giờ | P6-01..06 | `npm run validate` pass |

---

## 21. Chi tiết chuyển đổi app

### 21.1 `LAB_MODE`

Tạo `frontend/utils/lab.js`:

```js
// Đọc từ react-native-config; mặc định tắt để app gốc giữ nguyên hành vi.
let Config = {};
try { Config = require('react-native-config'); } catch {}
export const LAB_MODE = Config?.LAB_MODE === '1';
export const LAB_MODEL_NAME = Config?.LAB_MODEL_NAME || 'mobilenetv3_small_rice';
export const LAB_MODEL_VERSION = Config?.LAB_MODEL_VERSION || '0.1.0';
```

`frontend/App.js`:

- Nếu `LAB_MODE`:
  - Tab đầu là `lab-home`.
  - Ẩn `alerts`, `chat`, `notifications`, `reports` khỏi bottom nav.
  - Giữ `camera`, `history`, `settings`.
- Nếu không: giữ nguyên app gốc.

### 21.2 `ScanController` branch

```php
$labMode = getenv('LAB_MODE') === '1';
if ($labMode && ($AI['endpoint'] ?? '') !== '') {
    $diag = labPredict('data:image/jpeg;base64,' . $rawBase64, $cropHint);
} else {
    $diag = aiDiagnose('data:image/jpeg;base64,' . $rawBase64, $cropHint);
}
```

- `labPredict()` trong `api/services/lab_ai.php`:
  - POST `AI_ENDPOINT` với `{image, crop}`.
  - Timeout 30 s.
  - Trả `ok`, `prediction`, `error`.
  - Nếu lỗi → `aiDiagnose()` fallback.

### 21.3 Metadata lab

`POST /lab/captures` nhận:

```json
{
  "image": "data:image/jpeg;base64,...",
  "crop": "rice",
  "orchard_id": "DongNai-A",
  "plant_id": "P-012",
  "leaf_id": "L-03",
  "label": "blast",
  "severity": "warning",
  "notes": "",
  "gps_lat": 10.95,
  "gps_lon": 106.82,
  "captured_at": "2026-12-10T08:30:00+07:00",
  "device": "Pixel 7",
  "annotator": "expert-01",
  "label_source": "expert"
}
```

- Lưu ảnh vào `api/uploads/lab/`.
- Trả `id`, `image`, `split_group`.
- `split_group = orchard_id` nếu có; nếu không `orchard_id` thì `unknown`.

### 21.4 Top-k UI

`ResultScreen.js` thêm card:

```jsx
<Card padding={16}>
  <SectionHeader title="Top dự đoán" />
  {(report.topk || []).map((t) => (
    <View key={t.label} style={{ flexDirection: 'row', justifyContent: 'space-between' }}>
      <Text>{t.display_label || t.label}</Text>
      <Text>{Number(t.score).toFixed(1)}%</Text>
    </View>
  ))}
</Card>
```

- `dto.js` bổ sung `topk: []`, `modelName`, `modelVersion`.
- `api.js` giữ nguyên response; chỉ cần map.

### 21.5 Ẩn tính năng không liên quan

- Không xoá file; chỉ return `null` hoặc bỏ khỏi `BOTTOM_TABS` khi `LAB_MODE`.
- Giữ code app gốc nguyên vẹn để có thể build prod từ cùng repo.

---

## 22. Hành động tiếp theo

1. Chốt **cây trồng** và **phương án dữ liệu** (mục 17).
2. Nếu tự chụp: lập lịch 3 vườn trong tuần 1–2; in checklist metadata; xin phép chủ vườn.
3. Nếu public: tải Paddy Doctor; build manifest; chạy `make_splits.py`.
4. Tạo `research/README.md` + `requirements.txt` + config.
5. Bắt đầu P1/P2 ngay; không chờ app lab hoàn chỉnh.
