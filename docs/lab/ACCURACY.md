# Đánh giá độ chính xác — Rust Lab Plan B

- **Ngày:** 2026-12-06
- **Model:** `hsv_logreg_rice`, `hog_logreg_rice`
- **Dữ liệu in-domain:** Rice Leaf Disease Images, 5.932 ảnh, 4 lớp bệnh, 29 nhóm chụp gốc
- **Chia hold-out:** grouped 80/20, seed 0 — test 1.338 ảnh, 6 nhóm chụp **chưa thấy**
- **Ngoài miền:** 53 ảnh lúa Việt Nam (3 lớp bệnh; loại ảnh khỏe vì model chưa có lớp này)

## 1. Kết quả chính

| Model | Split | n test | Accuracy | Macro-F1 | Balanced acc |
|---|---|---:|---:|---:|---:|
| `hsv_logreg_rice` | grouped 80/20 | 1.338 | **0,9993** | 0,9993 | 0,9995 |
| `hsv_logreg_rice` | random 80/20 | 1.187 | 1,0000 | 1,0000 | 1,0000 |
| `hog_logreg_rice` | grouped 80/20 | 1.338 | **0,6659** | 0,6634 | 0,7844 |
| `hog_logreg_rice` | random 80/20 | 1.187 | 0,9410 | 0,9413 | 0,9416 |
| `hsv_logreg_rice` | external VN | 53 | **0,4151** | 0,3015 | 0,3936 |
| `hog_logreg_rice` | external VN | 53 | **0,2830** | 0,2307 | 0,2679 |

Wilson 95% CI:

- HSV external 22/53: **29,3–54,9%**.
- HOG external 15/53: **18,0–41,6%**.
- HSV grouped 1.338: **99,58–99,99%**.
- HOG grouped 1.338: **64,02–69,07%**.

## 2. Per-class

### HOG grouped 80/20

| Lớp | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Bacterial blight | 0,659 | 0,981 | 0,788 | 264 |
| Blast | 0,741 | 0,975 | 0,842 | 320 |
| Brown spot | 0,488 | 0,945 | 0,644 | 200 |
| Tungro | 0,956 | **0,236** | 0,379 | 554 |

HOG nhận tốt Bacterial blight/Blast/Brown spot nhưng **bỏ sót phần lớn Tungro** (recall 23,6%). Confusion matrix:

```text
              pred BB  Blast  Brown  Tungro
true BB          259      1      2       2
true Blast         1    312      5       2
true Brown         6      3    189       2
true Tungro      127    105    191     131
```

### HSV external VN (53 ảnh, 3 lớp)

| Lớp | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Bacterial blight | 0,389 | 0,350 | 0,368 | 20 |
| Blast | 0,462 | 0,600 | 0,522 | 20 |
| Brown spot | 0,500 | 0,231 | 0,316 | 13 |

Lưu ý: model có 4 lớp, nên một số ảnh VN bị dự đoán thành `tungro` dù tập test không có lớp này; các ảnh đó tính là sai.

### HOG external VN

| Lớp | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Bacterial blight | 0,571 | 0,400 | 0,471 | 20 |
| Blast | 0,333 | 0,250 | 0,286 | 20 |
| Brown spot | 0,182 | 0,154 | 0,167 | 13 |

HOG ngoài miền **thấp hơn ngẫu nhiên** (28,3% so với chance 33,3%), cho thấy model không chuyển được sang ảnh Việt Nam.

## 3. Thí nghiệm shortcut (probe)

`research/scripts/experiment_shortcut.py` — cùng split grouped 80/20 (seed 0),
cùng huấn luyện logistic SGD, chỉ đổi biểu diễn đầu vào:

| Probe | Chiều | Accuracy | Ghi chú |
|---|---:|---:|---|
| full (baseline HSV) | 521 | **99,93%** | |
| hist_only | 512 | **99,93%** | bỏ 9 moment, giữ histogram |
| border15 (chỉ viền 15% khung, bỏ vết bệnh) | 521 | **99,93%** | không cần nhìn thấy vết bệnh |
| center50 (chỉ giữa, bỏ khung) | 521 | **99,63%** | |
| grid4 (lưới màu 4×4) | 96 | **78,92%** | > HOG toàn khung 66,59% |
| shuffle (xáo trộn pixel) | 521 | trùng khớp | khác biệt max \|Δhist\| = 0,00 trên 238 ảnh |

Khác:

- **Ảnh khỏe mạnh:** 21/21 ảnh lá khoẻ (dsvn_dl/04) bị gán vào 1 trong 4 bệnh;
  confidence TB 99,996% (HSV) / 95,79% (HOG), thấp nhất 99,91% / 55,38%.
- **ECE (15 bin):** grouped HSV 0,001, HOG 0,328; ngoài miền HSV 0,581, HOG 0,709 —
  confidence ~99% nhưng accuracy 28–42%.
- **McNemar:** grouped HSV vs HOG p ≈ 1,1×10⁻¹³⁴; ngoài miền p = 0,248 (khác biệt
  không ý nghĩa — cả hai đều kém).
- **Theo nhóm test:** HSV 99,6–100% ở cả 6 nhóm; HOG sụp ở TUNGRO2 20,6%, TUNGRO4 26,7%.
- **Attribution:** `docs/lab/figures/attribution.png` — đóng góp rải đều toàn khung.

Output: `research/outputs/metrics/shortcut_experiments.json`.

```bash
python3 research/scripts/experiment_shortcut.py
```

## 4. Đọc kết quả

- **HSV grouped 99,93% không phải kết quả tốt để khoe.** HSV học màu/nền rất mạnh; trên bộ này màu gần như là “chữ ký” của lớp/nhóm chụp. Đây là shortcut, không phải hiểu bệnh.
- **HOG grouped 66,59% là baseline trung thực hơn.** Random split 94,10% cao hơn hẳn vì các bản augment của cùng ảnh gốc nằm cả train/test; không dùng random split làm kết quả chính.
- **Ngoài miền 41,51% (HSV) và 28,30% (HOG) là chưa ok cho triển khai.** Khoảng cách in-domain/out-domain quá lớn; model không ổn định khi đổi vùng chụp.
- **Kết luận:** pipeline và app đã chạy đúng; **độ chính xác chưa đủ để coi là sản phẩm**. Đây là baseline để làm tiếp domain adaptation/background analysis, đúng tinh thần đề tài 15.

## 5. Cách tái lập

```bash
cd /home/ngoctan/Downloads/AgriScanLab
python3 research/scripts/evaluate_holdout.py
# output: research/outputs/metrics/holdout_eval.json
```

Test qua Rust API (53 ảnh VN):

```bash
# API đang chạy ở 8890
python3 - <<'PY'
# dùng cùng logic trong evaluate_holdout.py, gửi /api/lab/predict
PY
```

Kết quả Rust API khớp Python: HSV 22/53 (41,51%), HOG 15/53 (28,30%).

## 6. Việc cần làm để cải thiện

1. **Dữ liệu vườn thật:** 2–3 vườn, 3 bệnh + khỏe, 600–1.200 ảnh; chia leave-one-orchard-out.
2. **Thêm lớp `healthy`:** Paddy Doctor `Normal` hoặc ảnh vườn; train lại 5 lớp.
3. **Giảm shortcut nền:** mask lá (background/foreground-only đúng nghĩa), background randomization, color normalization.
4. **CNN MobileNetV3 fine-tune:** linear probe trước, fine-tune sau; so với HOG; thêm Grad-CAM + r_in.
5. **Cân bằng lớp:** Tungro recall thấp; dùng class weight/oversampling.
6. **Calibration:** ECE/temperature scaling; confidence hiện chưa đáng tin ngoài miền (ECE 0,58–0,71).
7. **OOD lớn hơn:** Paddy Doctor hoặc ảnh vườn thật; 53 ảnh VN chỉ là case study.
