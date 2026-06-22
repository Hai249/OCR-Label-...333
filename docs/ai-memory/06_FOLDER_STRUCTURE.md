# Folder Structure và Module Map

## 1. Cây repo có ý nghĩa

```text
ocr-label-project/
├── .env.example                 # Mẫu cấu hình (không chứa secret thật)
├── docker-compose.yml           # backend + frontend + PostgreSQL
├── README.md                    # Giới thiệu/quick start ngắn
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── pyproject.toml
│   ├── app/
│   │   ├── main.py              # FastAPI bootstrap
│   │   ├── api/                 # HTTP routers
│   │   ├── models/              # SQLAlchemy DB
│   │   ├── schemas/             # Pydantic contracts
│   │   ├── services/            # OCR, AI, extraction, search
│   │   └── utils/               # Hiện chỉ có __init__.py
│   ├── scripts/run_ocr_sample.py
│   └── tests/                   # Extractor/confidence + OCR smoke test
├── frontend/
│   ├── package.json
│   ├── src/pages/               # Next.js Pages Router
│   ├── src/services/ocrApi.ts   # API client/types
│   ├── src/components/          # Component thử nghiệm/legacy
│   ├── src/styles/globals.css
│   └── public/ocr-icon.svg
├── scripts/
│   ├── batch_index_local_ocr.py # Batch DB index, local-only
│   └── auto_label_dataset.py    # Offline JSON auto-label pipeline
├── datasets/
│   ├── raw/                     # Ảnh nguồn, git-ignore trừ .gitkeep
│   ├── metadata/products.csv    # Metadata filename-based
│   ├── ground_truth/            # Placeholder
│   └── test_cases/              # Placeholder
├── storage/
│   ├── originals/
│   ├── preprocessed/
│   └── results/                 # Được tạo nhưng online pipeline chưa ghi result file
└── docs/
    ├── architecture.md          # Tài liệu cũ, giản lược
    └── ai-memory/               # Bộ tài liệu hiện tại
```

Ngoài file tracked, runtime local có thể tạo `.venv`, `node_modules`, `.next`, SQLite DB, log, ảnh và backend-local storage; chúng không phải source.

## 2. API modules

- `main.py`: env loading, CORS, static mount, router, startup DB/storage, root/health.
- `api/ocr.py`: module orchestration lớn nhất; chứa hai pipeline gần như lặp lại cho upload/analyze, getters và helper sanitize/image URL.
- `api/search.py`: wrapper quanh `hybrid_search`, list/search detail.
- `api/chat.py`: search source, threshold 0.2, Gemini answer, history persistence.

## 3. OCR/extraction modules

- `image_preprocess.py`: đọc/ghi path Unicode an toàn bằng NumPy + OpenCV encode/decode; sinh variant.
- `ocr_engine.py`: Tesseract executable/config/language và chọn config.
- `multi_ocr.py`: chọn image sources, optional Paddle, crop OCR, line reconstruction và candidate scoring.
- `ocr_quality.py`: metric chất lượng local OCR.
- `text_cleanner.py`: whitespace cleanup và normalize comparison.
- `label_text.py`: transcript dễ đọc cho UI.
- `barcode_reader.py`: pyzbar + regex fallback.
- `extractor.py`: regex/heuristic fields, section parser và noise filter.
- `label_merger.py`: rule priority, sanitize, `LabelField` construction.
- `confidence.py`: confidence aggregate và approval status.

## 4. AI/retrieval modules

- `gemini_labeler.py`: API client, timeout, fallback model, vision transcript và 3 đường auto-label.
- `label_validator.py`: evidence warnings.
- `embedding_service.py`: optional embedding/cosine.
- `search_text_builder.py`: corpus đơn giản.
- `search_service.py`: normalize tiếng Việt không dấu, keyword/semantic scoring, response source.
- `gemini_chat.py`: context formatting, grounded/external prompt và generation.

## 5. Schema/model modules

- `models/database.py`: `OCRRecord`, `ChatMessage`, engine/session/create/migrate/get_db.
- `schemas/product_label.py`: `BoundingBox`, `OCRLine`, `LabelField`, `OCRResult`, `OCRResponse`, `ChatRequest`, `ChatResponse`, `SearchResponseItem`.
- `SearchResponseItem` hiện không được gắn làm response model trong router.

## 6. Frontend modules

- `pages/index.tsx`: UI production hiện tại; toàn bộ state/action/display/grouping/icon trong một file ~1.960 dòng.
- `pages/_app.tsx`: nạp global CSS.
- `services/ocrApi.ts`: Axios base URL, DTO TypeScript, upload/search/analyze/chat methods.
- `styles/globals.css`: Tailwind layers, Google font import, dark global theme.

Các component độc lập hiện là dead/legacy code đối với trang chính:

- `UploadSection.tsx`, `UploadLabel.tsx`: hai dropzone design cũ.
- `SearchSection.tsx`: mock filter/image grid, chỉ phát text query.
- `OCRResultForm.tsx`: display form và callback save (không có backend save endpoint).
- `ImageBoundingBoxViewer.tsx`: canvas overlay/click box.
- `ChatBot.tsx`: mock response bằng `setTimeout`, không gọi backend.

## 7. Script và test

- `batch_index_local_ocr.py`: script hiện đại để seed kho search; metadata có header `filename,display_name,brand,product_type,category,keywords`.
- `auto_label_dataset.py`: workflow sinh label JSON cũ hơn.
- `backend/scripts/run_ocr_sample.py`: CLI print raw OCR/10 boxes.
- `test_ocr.py`: kiểm tra expiry, batch, barcode, confidence từ sample text.
- `test_sample_ocr.py`: integration/smoke test cần ít nhất một JPG trong `datasets/raw` và Tesseract cài sẵn.

## 8. Nơi thay đổi theo mục tiêu

| Muốn thay đổi | Nơi chính |
|---|---|
| Thêm field sản phẩm | Gemini schema + extractor + labels/order/groups frontend + docs/DB JSON description |
| Đổi thuật toán OCR | `ocr_engine.py`, `multi_ocr.py`, `image_preprocess.py` |
| Đổi merge/confidence | `label_merger.py`, `confidence.py` |
| Đổi API contract | schema + router + `ocrApi.ts` + frontend adapters |
| Đổi search ranking | `search_service.py`; batch corpus ở script index |
| Đổi chat policy | `gemini_chat.py`, `api/chat.py`, frontend `allowExternal` |
| Đổi DB schema | `models/database.py` và nên bổ sung Alembic migration |
| Tách UI | refactor `pages/index.tsx` sang components/hooks |

