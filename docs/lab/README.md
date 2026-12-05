# AgriScan Lab — chạy bằng Docker (không cần Android)

Bản lab nằm ở `/home/ngoctan/Downloads/AgriScanLab`. App gốc
`/home/ngoctan/Downloads/DetectPLanet` **không bị sửa**.

## 1. Chạy nhanh

```bash
cd /home/ngoctan/Downloads/AgriScanLab

# Lần đầu: cấp quyền ghi cho thư mục uploads (bind mount từ host)
chmod -R 777 db/api/uploads

# Build + chạy toàn bộ stack lab
docker compose -p agriscan-lab -f docker-compose.lab.yml up --build -d

# Kiểm tra
docker compose -p agriscan-lab -f docker-compose.lab.yml ps
curl -s http://localhost:8887/lab/health | python3 -m json.tool
```

Mở trình duyệt:

- **Lab Web Console:** http://localhost:8887/lab/
- API health: http://localhost:8887/health
- Model service trực tiếp: http://localhost:18000/health
- PostgreSQL: `localhost:15433` (db `agriscan_lab`)

Smoke test tự động:

```bash
./scripts/lab-smoke.sh
```


## 2. Các port và thành phần

| Thành phần | Container | Host port | Vai trò |
|---|---|---|---|
| API PHP | `agriscan-lab-api` | `8887` | `/lab/*`, `/analyze`, `/health` |
| Model service | `agriscan-lab-model` | `18000` | FastAPI `/health`, `/models`, `/predict` |
| PostgreSQL | `agriscan-lab-postgres` | `15433` | DB `agriscan_lab` |
| Lab Web | (static trong API) | `8887/lab/` | HTML/JS thuần, không build |

Không dùng chung container/volume/DB với app gốc. Compose project là
`agriscan-lab`.

## 3. Luồng sử dụng

1. **Thu thập:** tab `Thu thập`, chọn ảnh, nhập `orchard_id` (mã vườn),
   `plant_id`, `leaf_id`, nhãn chuyên gia, severity, ghi chú → `Lưu mẫu`.
2. **Dự đoán:** tab `Dự đoán`, chọn ảnh, model, nhập mã vườn + nhãn →
   `Dự đoán & lưu`. Hệ thống lưu mẫu, gọi model service, lưu top-k và
   confidence, hiển thị đúng/sai so với nhãn.
3. **So sánh:** tab `So sánh`, chọn ảnh, chạy tất cả model đang có.
4. **Dữ liệu:** tab `Dữ liệu`, lọc theo vườn/nhãn, xoá mẫu, xuất CSV.
5. **Mô hình:** tab `Mô hình`, xem model/version/metrics.

Ảnh upload nằm trong `db/api/uploads/lab/` (host) và
`/var/www/html/uploads/lab/` (container).

## 4. Model đang có

| Model | Kiểu | Grouped 80/20 | Random 80/20 | Ghi chú |
|---|---|---|---|---|
| `hsv_svm_rice` | HSV 8×8×8 + color moments + RBF SVM | ~99,9% | 100% | Baseline Ch3; rất dễ bị confound màu/nền |
| `hog_svm_rice` | HOG 128×128 + SGD logistic | ~64,9% | ~93,3% | Baseline Ch4/Ch5; grouped giảm mạnh |

Hai model được train từ bộ `Rice Leaf Disease Images` (5.932 ảnh, 4 lớp bệnh,
29 nhóm chụp gốc). Metrics lưu trong `research/outputs/models/*/meta.json`.

**Giới hạn hiện tại:** model chỉ có 4 lớp bệnh, chưa có lớp `healthy`.
Nhãn “Lá khỏe” trong form vẫn lưu được để thu thập dữ liệu, nhưng model sẽ
dự đoán một trong 4 bệnh. Cần bổ sung dữ liệu khỏe (Paddy Doctor `Normal`
hoặc ảnh vườn thật) rồi train lại 5 lớp.

## 5. Train lại model

```bash
cd /home/ngoctan/Downloads/AgriScanLab

python3 research/scripts/train_classical.py \
  --data-dir ".research_data/benh_lua/Rice Leaf Disease Images" \
  --model hsv_svm --seed 0

python3 research/scripts/train_classical.py \
  --data-dir ".research_data/benh_lua/Rice Leaf Disease Images" \
  --model hog_svm --seed 0

# Model service đọc /models qua volume; restart để nạp meta mới
docker compose -p agriscan-lab -f docker-compose.lab.yml restart lab-model
```

Nếu chưa có dữ liệu, tải bộ lúa từ Kaggle:

```bash
mkdir -p .research_data
cd .research_data
# cần ~/.kaggle/kaggle.json
curl -L -u "$KAGGLE_USER:$KAGGLE_KEY" \
  -o benh_lua.zip \
  "https://www.kaggle.com/api/v1/datasets/download/hngpahn/benh-lua-mendeley"
unzip -q benh_lua.zip -d benh_lua
```

## 6. API lab

| Method | Path | Chức năng |
|---|---|---|
| GET | `/lab/health` | DB + model service + số mẫu |
| GET | `/lab/models` | Model/version/metrics |
| GET | `/lab/stats` | Phân bố vườn/nhãn/dự đoán |
| GET | `/lab/captures` | Danh sách mẫu, lọc `orchard_id`, `label` |
| POST | `/lab/captures` | Lưu ảnh + metadata |
| POST | `/lab/predict` | Dự đoán, lưu prediction nếu có `capture_id` |
| GET | `/lab/export.csv` | Xuất CSV |
| DELETE | `/lab/captures/{id}` | Xoá mẫu |

Ví dụ:

```bash
curl -s http://localhost:8887/lab/models | python3 -m json.tool

curl -s -X POST http://localhost:8887/lab/predict \
  -H 'Content-Type: application/json' \
  -d "$(python3 - <<'PY'
import base64, json
b = open('.research_data/benh_lua/Rice Leaf Disease Images/Blast/BLAST9_077.jpg','rb').read()
print(json.dumps({'image':'data:image/jpeg;base64,'+base64.b64encode(b).decode(),'crop':'rice','model':'hsv_svm_rice'}))
PY
)" | python3 -m json.tool
```

## 7. Dừng / reset

```bash
# Dừng, giữ dữ liệu
docker compose -p agriscan-lab -f docker-compose.lab.yml down

# Dừng + xoá volume DB (reset sạch)
docker compose -p agriscan-lab -f docker-compose.lab.yml down -v

# Xem log
docker compose -p agriscan-lab -f docker-compose.lab.yml logs -f api
docker compose -p agriscan-lab -f docker-compose.lab.yml logs -f lab-model
```

## 8. Vì sao chọn cách này là nhẹ nhất?

- Không cần Android SDK/emulator/APK.
- Không cần Metro, không cần `react-native-web` (app RN dùng nhiều native module
  như image-picker, encrypted-storage, device-info — port web sẽ tốn công).
- Lab Web là HTML/JS thuần, sửa xong chỉ cần refresh trình duyệt.
- Model service chạy CPU, model HSV 3 MB, inference ~2–200 ms.
- Toàn bộ stack chạy trong 3 container; máy chỉ cần Docker.

## 9. Lỗi thường gặp

**`upload_failed` / không ghi được uploads/lab**
```bash
chmod -R 777 db/api/uploads
docker compose -p agriscan-lab -f docker-compose.lab.yml restart api
```
Entrypoint của API cũng tự chmod thư mục uploads khi container khởi động.

**`model service lỗi` / `/models` rỗng**
- Kiểm tra `research/outputs/models/*/model.joblib` và `meta.json` có tồn tại.
- `docker compose ... restart lab-model`.
- `curl http://localhost:18000/health`.

**Port bị chiếm**
- `8887` (API), `18000` (model), `15433` (Postgres).
- Đổi trong `docker-compose.lab.yml` nếu cần.

**Postgres lỗi schema**
- Xem log `docker compose ... logs postgres`.
- Reset `down -v` rồi `up --build -d` để chạy lại init scripts.

## 10. Việc còn lại cho đề tài

- [ ] Manifest + split theo `orchard_id`/nhóm chụp (`research/scripts/`).
- [ ] CNN MobileNetV3 linear probe/fine-tune.
- [ ] Background-only/foreground-only, Grad-CAM, bootstrap/McNemar.
- [ ] Báo cáo và slide.

Kế hoạch đầy đủ: `tasks/lab-plan.md`.
