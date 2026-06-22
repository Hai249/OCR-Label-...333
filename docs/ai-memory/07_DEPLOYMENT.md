# Deployment và Operations

## 1. Local development

### Backend

Yêu cầu: Python 3.10+, Tesseract với language data Vietnamese/English; pyzbar có thể cần native ZBar. Từ `backend/`:

```powershell
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Backend mặc định dùng SQLite tại `backend/ocr_labels.db` nếu không có `DATABASE_URL`. Startup tự tạo table và storage directories.

### Frontend

Từ `frontend/`:

```powershell
npm install
npm run dev
```

Đặt `NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1` khi API không ở default. UI chạy ở `http://localhost:3000`.

## 2. Docker hiện tại

```mermaid
flowchart LR
    Browser -->|3000| Frontend["frontend service"]
    Frontend -->|8000| Backend["backend service"]
    Backend -->|5432| DB[("postgres:15-alpine")]
    Backend --> Storage["./storage:/app/storage"]
    Backend --> Dataset["./datasets:/app/datasets"]
    DB --> PG["pgdata volume"]
```

`docker-compose.yml` định nghĩa:

- backend build `./backend`, port 8000, env `.env.local`, PostgreSQL URL, volume storage/datasets;
- frontend build `./frontend`, port 3000, env `frontend/.env.local`;
- PostgreSQL 15 Alpine, port 5432 và named volume `pgdata`.

### Blocker đã xác nhận từ repo

`frontend/` không có `Dockerfile`, nên `docker compose up --build` không thể build đầy đủ như README mô tả. Cần bổ sung Dockerfile Next.js (và thường `.dockerignore`) hoặc đổi Compose sang image/command phù hợp.

Backend Dockerfile cài Tesseract `vie`/`eng` và một số thư viện OpenCV, nhưng:

- dùng `--reload` trong CMD, không phù hợp production;
- không cài package native ZBar (`libzbar0`), nên pyzbar có thể fallback rỗng;
- PaddleOCR/PaddlePaddle làm image nặng dù feature mặc định tắt;
- chưa có healthcheck.

## 3. Environment variables

| Biến | Default/code | Được dùng ở đâu |
|---|---|---|
| `DATABASE_URL` | SQLite backend DB | SQLAlchemy; Compose override PostgreSQL |
| `STORAGE_PATH` | `backend/storage` theo app | static + OCR files; Compose `/app/storage` |
| `ALLOWED_ORIGINS` | localhost/127.0.0.1:3000 | CORS |
| `HOST`, `PORT` | 127.0.0.1, 8000 | chỉ khi chạy `python app/main.py` |
| `TESSERACT_CMD` | auto-detect | path executable |
| `TESSERACT_LANG` | `vie+eng` | OCR/crop OCR |
| `TESSERACT_CONFIGS` | PSM 6 và 11 | multi-config Tesseract |
| `OCR_VARIANTS` | `original,enhanced` | preprocess + multi-OCR |
| `ENABLE_PADDLEOCR` | false | optional engine |
| `ENABLE_GEMINI_LABELER` | true trong service | vision/label extraction |
| `GEMINI_API_KEY` | none | Gemini toàn hệ thống |
| `GEMINI_MODEL` | `gemini-2.5-flash` | label/chat |
| `GEMINI_VISION_MODEL` | fallback `GEMINI_MODEL` | image tasks |
| `GEMINI_FALLBACK_MODELS` | none + built-in fallback | labeler retry chain |
| `GEMINI_TIMEOUT_SECONDS` | 45 labeler; 12 embedding fallback | Gemini timeout |
| `ENABLE_GEMINI_EMBEDDING` | false | embedding/search semantic |
| `GEMINI_EMBEDDING_MODEL` | `gemini-embedding-001` | embeddings |
| `AUTO_APPROVE_THRESHOLD` | 0.90 | status |
| `NEED_REVIEW_THRESHOLD` | 0.70 | status |
| `NEXT_PUBLIC_API_URL` | localhost API v1 | frontend Axios |

Biến có trong `.env.example` nhưng chưa được code dùng: `APP_ENV`, `SECRET_KEY`, `MAX_FILE_SIZE_MB`, `OCR_ENGINE`, `OCR_CONFIDENCE_THRESHOLD`. Biến code dùng nhưng mẫu chưa nêu: `ENABLE_PADDLEOCR`, `ENABLE_GEMINI_EMBEDDING`, `GEMINI_VISION_MODEL`, `GEMINI_FALLBACK_MODELS`, `GEMINI_TIMEOUT_SECONDS`, `HOST`, `PORT`, `NEXT_PUBLIC_API_URL` (nằm ở frontend env riêng).

## 4. Storage paths

- App default: `backend/storage`.
- Root repo cũng có `storage/`, được Compose mount vào `/app/storage`.
- Batch script default: `backend/storage`.
- `.env.example`: `./backend/storage`, phụ thuộc working directory.

Do có hai storage roots khả dĩ, local script và Docker có thể không nhìn thấy cùng ảnh/DB. Nên chuẩn hóa bằng absolute `STORAGE_PATH` hoặc một convention duy nhất.

`storage/results` được startup tạo nhưng online pipeline chỉ ghi DB, không ghi JSON result. Dataset auto-label dùng thư mục khác dưới `datasets/`.

## 5. Database deployment

- Dev SQLite: tự create table + compatibility ALTER columns.
- Compose PostgreSQL: `create_all` chỉ tạo bảng chưa tồn tại; không upgrade bảng cũ.
- Không có Alembic revision dù dependency đã cài.
- Credentials PostgreSQL đang hard-code trong Compose, chỉ phù hợp local.

Trước production cần tạo migration baseline, đưa credentials vào secrets, bỏ publish DB port nếu không cần và cấu hình backup/retention.

## 6. Verification commands

```powershell
# Backend unit tests (từ backend/)
python -m pytest tests/test_ocr.py

# OCR smoke test: cần ảnh datasets/raw và Tesseract
python -m pytest tests/test_sample_ocr.py -s

# Frontend
npm run lint
npm run build

# API sau khi chạy
Invoke-RestMethod http://localhost:8000/health
```

Test hiện rất mỏng: không có API integration test, DB test, Gemini mock, search/chat test hay frontend test.

## 7. Production readiness checklist

- Bổ sung frontend Dockerfile và bỏ backend `--reload`.
- Thêm auth/authorization, rate limit, upload size/magic-byte validation.
- Không để browser giữ BYO API key nếu mô hình bảo mật không cho phép.
- Dùng queue/worker cho OCR/AI dài; thêm timeout, retry policy và idempotency.
- Transaction/cleanup đồng bộ DB + file; hạn chế public static storage hoặc dùng signed URL.
- Alembic migrations và DB healthcheck.
- Cài/kiểm tra ZBar nếu cần barcode trực tiếp.
- Centralized structured logging/metrics/tracing; hiện phần lớn lỗi Gemini bị print hoặc biến thành answer.
- Pin version `google-genai` (hiện không pin) và cân nhắc image riêng khi PaddleOCR bật.
- Dùng vector/full-text index khi vượt quy mô scan 300 record.
- Sửa mojibake trong source/docs/data CSV cũ và thống nhất UTF-8.
- Thêm CI cho pytest, lint/build và contract/API tests.

## 8. Quick start thực tế

README ghi `cp .env.example .env` rồi `docker-compose up --build`, nhưng trên trạng thái repo hiện tại cách chắc chắn nhất là chạy backend/frontend riêng như mục 1. Docker Compose chỉ dùng được sau khi bổ sung frontend Dockerfile và env files phù hợp.

