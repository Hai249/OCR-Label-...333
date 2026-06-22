# 01 Architecture

## Kiến trúc tổng quan

```mermaid
flowchart LR
    User[Người dùng] --> FE[Frontend Next.js]
    FE -->|POST /api/v1/ocr/upload| API[FastAPI Backend]
    FE -->|GET /api/v1/search| SearchAPI[Search Router]
    FE -->|POST /api/v1/chat| ChatAPI[Chat Router]

    API --> Storage[(Storage)]
    API --> OCR[OCR Pipeline]
    OCR --> Extract[Rule Extractor]
    OCR --> AI[Gemini Pipeline]
    Extract --> Merge[Merge + Validate]
    AI --> Merge
    Merge --> DB[(SQLite/PostgreSQL)]

    SearchAPI --> DB
    SearchAPI --> Hybrid[Hybrid Search]
    ChatAPI --> Hybrid
    ChatAPI --> GeminiChat[Gemini Chat]
    GeminiChat --> FE
```

## Thành phần chính

### Frontend

Frontend nằm trong `frontend/`, dùng Next.js Pages Router. Trang chính là `frontend/src/pages/index.tsx`.

Vai trò:

- Upload ảnh qua drag-and-drop.
- Gửi ảnh tới backend bằng `uploadLabel`.
- Hiển thị ảnh preview và kết quả OCR.
- Hiển thị field đã trích xuất.
- Gửi câu hỏi tới AI Assistant.
- Tìm kiếm sản phẩm trong kho dữ liệu OCR.
- Lưu Gemini API key ở `localStorage` và gửi kèm khi upload/analyze/chat.

### Backend

Backend nằm trong `backend/app/`, dùng FastAPI.

Entrypoint:

- `backend/app/main.py`

Router:

- `app.api.ocr`: upload ảnh, phân tích ảnh, lấy kết quả OCR, list record.
- `app.api.search`: search record OCR.
- `app.api.chat`: chat AI dựa trên dữ liệu OCR/search.

Service:

- `image_preprocess`: tạo biến thể ảnh.
- `ocr_engine`: chạy Tesseract.
- `multi_ocr`: chạy nhiều biến thể/engine và chọn candidate tốt nhất.
- `extractor`: rule/regex extraction.
- `barcode_reader`: đọc barcode.
- `gemini_labeler`: Gemini Vision/text auto-label.
- `label_validator`: kiểm chứng source_text Gemini.
- `label_merger`: merge rule + Gemini.
- `confidence`: confidence/status.
- `search_text_builder`: tạo searchable text.
- `embedding_service`: Gemini embedding.
- `search_service`: hybrid keyword + semantic search.
- `gemini_chat`: AI Assistant.

## Luồng request chính

```mermaid
sequenceDiagram
    participant U as User
    participant FE as Frontend
    participant API as FastAPI OCR Router
    participant OCR as OCR Services
    participant AI as Gemini Services
    participant DB as Database

    U->>FE: Chọn/tải ảnh nhãn sản phẩm
    FE->>API: POST /api/v1/ocr/upload (multipart)
    API->>API: Validate content type
    API->>API: Lưu ảnh vào storage/originals
    API->>AI: Gemini transcribe image nếu có key
    API->>OCR: Tạo ảnh tiền xử lý
    API->>OCR: Chạy multi OCR
    API->>OCR: Đọc barcode
    API->>OCR: Rule extractor
    API->>AI: Gemini structured auto-label nếu có key
    API->>API: Validate + merge + confidence
    API->>DB: Lưu OCRRecord
    API-->>FE: OCRResponse
    FE-->>U: Hiển thị bảng thông tin
```

## Cách backend khởi động

`app.main`:

1. Load `.env` hoặc `.env.local` từ project root.
2. Tạo FastAPI app.
3. Cấu hình CORS theo `ALLOWED_ORIGINS`.
4. Mount `/storage` từ `STORAGE_PATH`.
5. Include routers:
   - `/api/v1/ocr`
   - `/api/v1/search`
   - `/api/v1/chat`
6. Trong lifespan:
   - `create_tables()`
   - tạo thư mục `originals`, `preprocessed`, `results`.

## Sơ đồ module backend

```mermaid
flowchart TB
    Main[app/main.py] --> OCRRouter[api/ocr.py]
    Main --> SearchRouter[api/search.py]
    Main --> ChatRouter[api/chat.py]
    Main --> DB[models/database.py]

    OCRRouter --> Preprocess[services/image_preprocess.py]
    OCRRouter --> MultiOCR[services/multi_ocr.py]
    MultiOCR --> Tesseract[services/ocr_engine.py]
    OCRRouter --> Barcode[services/barcode_reader.py]
    OCRRouter --> Extractor[services/extractor.py]
    OCRRouter --> GeminiLabeler[services/gemini_labeler.py]
    OCRRouter --> Validator[services/label_validator.py]
    OCRRouter --> Merger[services/label_merger.py]
    OCRRouter --> Confidence[services/confidence.py]
    OCRRouter --> SearchText[services/search_text_builder.py]
    OCRRouter --> Embedding[services/embedding_service.py]

    SearchRouter --> SearchService[services/search_service.py]
    ChatRouter --> SearchService
    ChatRouter --> GeminiChat[services/gemini_chat.py]
```

