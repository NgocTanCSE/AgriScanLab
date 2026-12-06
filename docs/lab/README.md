# AgriScan Lab — chạy bằng Docker (không cần Android)

Bản lab nằm ở `/home/ngoctan/Downloads/AgriScanLab`. App gốc
`/home/ngoctan/Downloads/DetectPLanet` **không bị sửa**.

## 1. Chạy nhanh

### Plan B — Rust full-stack (khuyến nghị)

```bash
cd /home/ngoctan/Downloads/AgriScanLab

# Build UI + chạy Rust API + UI + inference + PostgreSQL
./scripts/rust-up.sh

# Test
./scripts/rust-smoke.sh
```

Hoặc chạy tay:

```bash
cd rust_lab/web && trunk build --release && cd ../..
docker compose -p agriscan-rust -f rust_lab/docker-compose.rust.yml up --build -d
```

Mở:

- **Rust Lab UI:** http://localhost:8890/lab/
- API health: http://localhost:8890/api/lab/health
- PostgreSQL: `localhost:15434` (db `agriscan_lab`)

Rust image ~**144 MB**, API RAM ~**5 MB**; không cần PHP/Apache/Python runtime.

Migrate DB cũ sang Rust (một lần; destructive với DB Rust):

```bash
./scripts/migrate-db-to-rust.sh
# dump cũ -> /tmp/agriscan_lab_old.sql
# restore vào agriscan-rust-postgres
```

Đã migrate bản hiện tại: **200 scans, 1 user, 0 lab_captures** từ stack cũ
sang Rust Postgres `15434`. Ảnh upload lab cũ (`db/api/uploads/lab/`) nếu có
thì copy tay sang `rust_lab/uploads/lab/`.

### Plan A — PHP/Python (bản cũ, để đối chiếu)

```bash
cd /home/ngoctan/Downloads/AgriScanLab
chmod -R 777 db/api/uploads
docker compose -p agriscan-lab -f docker-compose.lab.yml up --build -d
```

Mở:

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

### Plan B — Rust

| Thành phần | Container | Host port | Vai trò |
|---|---|---|---|
| Rust API + UI + inference | `agriscan-rust-api` | `8890` | `/api/lab/*`, `/lab/`, `/uploads/lab/*` |
| PostgreSQL | `agriscan-rust-postgres` | `15434` | DB `agriscan_lab` |

Compose project `agriscan-rust`; độc lập với stack PHP/Python `agriscan-lab`
và app gốc.

## 3. Luồng sử dụng

1. **Thu thập:** tab `Thu thập`, chọn ảnh, nhập `orchard_id` (mã vườn),
   `plant_id`, `leaf_id`, nhãn chuyên gia, severity, ghi chú → `Lưu mẫu`.
2. **Dự đoán:** tab `Dự đoán`, chọn ảnh, model, nhập mã vườn + nhãn →
   `Dự đoán & lưu`. Hệ thống lưu mẫu, gọi model service, lưu top-k và
   confidence, hiển thị đúng/sai so với nhãn.
3. **So sánh:** tab `So sánh`, chọn ảnh, chạy tất cả model đang có.
4. **Dữ liệu:** tab `Dữ liệu`, lọc theo vườn/nhãn, xoá mẫu, xuất CSV.
5. **Mô hình:** tab `Mô hình`, xem model/version/metrics.

Ảnh upload:

- Plan A: `db/api/uploads/lab/` (host) → `/var/www/html/uploads/lab/` (container).
- Plan B: `rust_lab/uploads/lab/` (host) → `/app/uploads/lab/` (container).

## 4. Model đang có

| Model | Kiểu | Grouped 80/20 | Random 80/20 | Ghi chú |
|---|---|---|---|---|
| `hsv_svm_rice` | HSV 8×8×8 + color moments + RBF SVM | ~99,9% | 100% | Baseline Ch3; rất dễ bị confound màu/nền |
| `hog_svm_rice` | HOG 128×128 + SGD logistic | ~64,9% | ~93,3% | Baseline Ch4/Ch5; grouped giảm mạnh |

Hai model được train từ bộ `Rice Leaf Disease Images` (5.932 ảnh, 4 lớp bệnh,
29 nhóm chụp gốc). Metrics lưu trong `research/outputs/models/*/meta.json`.

### Plan B — model JSON cho Rust

| Model | Kiểu | Grouped 80/20 | Random 80/20 |
|---|---|---|---|
| `hsv_logreg_rice` | HSV 521 + logistic | **99,93%** | 100% |
| `hog_logreg_rice` | HOG 8.100 + logistic | **66,59%** | 94,10% |

File: `rust_lab/models/*.json`; format: `rust_lab/MODEL_SPEC.md`. Parity top-1
Rust vs Python: **200/200** cho cả hai model.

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
# Plan B — Rust
docker compose -p agriscan-rust -f rust_lab/docker-compose.rust.yml down
docker compose -p agriscan-rust -f rust_lab/docker-compose.rust.yml down -v
docker compose -p agriscan-rust -f rust_lab/docker-compose.rust.yml logs -f api

# Plan A — PHP/Python
docker compose -p agriscan-lab -f docker-compose.lab.yml down
docker compose -p agriscan-lab -f docker-compose.lab.yml down -v
docker compose -p agriscan-lab -f docker-compose.lab.yml logs -f api
```

## 8. Vì sao chọn cách này là nhẹ nhất?

- Không cần Android SDK/emulator/APK.
- Không cần Metro, không cần `react-native-web` (app RN dùng nhiều native module
  như image-picker, encrypted-storage, device-info — port web sẽ tốn công).
- **Plan B** là một binary Rust duy nhất: API + inference + static UI; image
  runtime ~**144 MB**, API RAM ~**5 MB**, chỉ 2 container (Rust + Postgres).
- **Plan A** cũ dùng PHP/Apache + Python FastAPI: image ~**751 MB + 1.12 GB**,
  3 container; chỉ giữ để đối chiếu.
- Model inference CPU ~1–5 ms/ảnh; UI WASM ~672 KB.

## 9. Lỗi thường gặp

**Plan B: `/lab/` trả 503**
- Chưa build UI: `cd rust_lab/web && trunk build --release`.
- Rebuild image: `docker compose -p agriscan-rust -f rust_lab/docker-compose.rust.yml up -d --build`.

**Plan B: upload lỗi quyền**
- Compose chạy UID/GID 1000. Nếu UID khác:
  ```bash
  LAB_UID=$(id -u) LAB_GID=$(id -g) \
    docker compose -p agriscan-rust -f rust_lab/docker-compose.rust.yml up -d --build
  ```

**Plan B: port bị chiếm**
- `8890` (Rust API), `15434` (Postgres).
- Đổi trong `rust_lab/docker-compose.rust.yml`.

**Plan A: `upload_failed` / không ghi được uploads/lab**
```bash
chmod -R 777 db/api/uploads
docker compose -p agriscan-lab -f docker-compose.lab.yml restart api
```
Entrypoint của API cũng tự chmod thư mục uploads khi container khởi động.

**Plan A: `model service lỗi` / `/models` rỗng**
- Kiểm tra `research/outputs/models/*/model.joblib` và `meta.json` có tồn tại.
- `docker compose ... restart lab-model`.
- `curl http://localhost:18000/health`.

**Port Plan A**
- `8887` (API), `18000` (model), `15433` (Postgres).

**Postgres lỗi schema**
- Xem log `docker compose ... logs postgres`.
- Reset `down -v` rồi `up --build -d` để chạy lại init scripts.

## 10. Việc còn lại cho đề tài

- [x] Manifest + split theo `orchard_id`/nhóm chụp (`research/scripts/`).
- [x] Rust Plan B: API + WASM UI + model JSON + parity 200/200.
- [x] Đánh giá hold-out + external VN: `docs/lab/ACCURACY.md` (HSV 99,93% grouped / 41,51% VN; HOG 66,59% / 28,30%).
- [x] Bốn probe shortcut + ảnh khỏe mạnh + ECE + McNemar: `research/scripts/experiment_shortcut.py`
      (viền 15% vẫn 99,93%; lưới 4×4 78,92%; 21/21 ảnh khỏe bị gán bệnh; ECE ngoài miền 0,58–0,71).
- [x] Công thức trong báo cáo Word chuyển sang Word Equation object (OMML, sửa được bằng editor).
- [ ] CNN MobileNetV3 linear probe/fine-tune + Grad-CAM.
- [ ] Background-only/foreground-only bằng mask phân đoạn, background randomization.
- [ ] Thu dữ liệu vườn thật (2–3 vườn, lớp healthy) → leave-one-orchard-out.
- [ ] In-text citation theo mẫu của giảng viên + format bìa/mục lục theo template trường.

Bản Word trả lời công thức/đề tài: **`docs/lab/TieuLuan_DeTai15_AgriScanLab.docx`**.

Giải thích công thức (cùng 33 công thức, viết rời để trả lời khi bảo vệ):

- `docs/lab/GIAI_THICH_CONG_THUC.md` — bản nguồn, sửa nội dung ở đây.
- `docs/lab/GIAI_THICH_CONG_THUC.docx` — sinh từ file `.md` ở trên.
- Phụ lục D trong báo cáo là bản rút gọn của cùng nội dung.

Sinh lại (cần `latex2mathml` + `mathml2omml` để có equation object; nếu thiếu,
script tự động fallback sang chữ thuần):

```bash
python3 -m venv --system-site-packages /tmp/venv-report
/tmp/venv-report/bin/pip install latex2mathml mathml2omml
/tmp/venv-report/bin/python docs/lab/make_figures.py        # hình đen trắng
/tmp/venv-report/bin/python docs/lab/make_formula_notes_docx.py
/tmp/venv-report/bin/python docs/lab/make_report_docx.py
# preview (tùy chọn): soffice --headless --convert-to pdf docs/lab/*.docx
```

Kế hoạch đầy đủ: `tasks/lab-plan.md` và `tasks/rust-plan-b.md`.
