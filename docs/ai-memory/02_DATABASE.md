# 02 Database

## Database engine

Ứng dụng dùng SQLAlchemy ORM.

- Local mặc định: SQLite tại `backend/ocr_labels.db`.
- Docker Compose: PostgreSQL 15 Alpine.
- `DATABASE_URL` quyết định engine thực tế.

Nếu `DATABASE_URL` không được cấu hình, backend dùng:

```text
sqlite:///backend/ocr_labels.db
```

## Bảng `ocr_records`

Model: `app.models.database.OCRRecord`

Mục đích: lưu kết quả OCR/AI extraction của từng ảnh nhãn sản phẩm.

| Cột | Kiểu | Nullable | Mô tả |
|---|---:|---:|---|
| `file_id` | String | No | Khóa chính, UUID của ảnh. |
| `original_filename` | String | Yes | Tên file người dùng upload. |
| `original_path` | String | Yes | Đường dẫn ảnh gốc trong storage. |
| `preprocessed_path` | String | Yes | Đường dẫn ảnh tiền xử lý chính. |
| `raw_text` | Text | Yes | Text OCR thô từ engine được chọn. |
| `label_text` | Text | Yes | Text đã làm sạch hoặc transcript Gemini Vision. |
| `bounding_boxes_json` | JSON | Yes | Danh sách token/line bounding boxes. |
| `ocr_lines_json` | JSON | Yes | Danh sách OCRLine gồm text, bbox, conf, source. |
| `fields_json` | JSON | Yes | Field details sau merge rule + Gemini. |
| `confidence_score` | Float | Yes | Điểm tin cậy tổng, mặc định 0.0. |
| `status` | String | Yes | `auto_approved`, `need_review`, `rejected`. |
| `searchable_text` | Text | Yes | Text ghép từ OCR + fields để search. |
| `embedding_json` | JSON | Yes | Vector embedding nếu bật Gemini embedding. |
| `created_at` | DateTime | Yes | Thời điểm tạo record. |

## Bảng `chat_messages`

Model: `app.models.database.ChatMessage`

Mục đích: lưu lịch sử chat AI Assistant.

| Cột | Kiểu | Nullable | Mô tả |
|---|---:|---:|---|
| `id` | String | No | Khóa chính, UUID message. |
| `file_id` | String | Yes | File OCR liên quan nếu chat theo ảnh cụ thể. |
| `question` | Text | No | Câu hỏi người dùng. |
| `answer` | Text | No | Câu trả lời AI. |
| `sources_json` | JSON | Yes | Danh sách nguồn search được dùng làm context. |
| `created_at` | DateTime | Yes | Thời điểm tạo message. |

## JSON shape quan trọng

### `bounding_boxes_json`

```json
[
  {
    "text": "NESCAFE",
    "x": 100,
    "y": 120,
    "w": 80,
    "h": 22,
    "conf": 88.5
  }
]
```

### `ocr_lines_json`

```json
[
  {
    "text": "CA PHE HOA TAN NESCAFE",
    "x": 100,
    "y": 120,
    "w": 240,
    "h": 32,
    "conf": 82.1,
    "source": "tesseract:enhanced"
  }
]
```

### `fields_json`

```json
{
  "product_name": {
    "value": "CA PHE HOA TAN NESCAFE VI RANG DAM",
    "source_text": "CA PHE HOA TAN NESCAFE VI RANG DAM",
    "confidence": 0.86,
    "need_review": true,
    "source": "gemini",
    "warning": null
  },
  "barcode": {
    "value": "893...",
    "source_text": "893...",
    "confidence": 0.9,
    "need_review": false,
    "source": "regex_rule"
  }
}
```

## Migration SQLite

`create_tables()` gọi `Base.metadata.create_all()` rồi chạy `_migrate_sqlite_schema()`.

SQLite migration tự thêm các cột còn thiếu:

- `original_path`
- `preprocessed_path`
- `label_text`
- `bounding_boxes_json`
- `ocr_lines_json`
- `fields_json`
- `status`
- `searchable_text`
- `embedding_json`

## ERD

```mermaid
erDiagram
    OCR_RECORDS {
        string file_id PK
        string original_filename
        string original_path
        string preprocessed_path
        text raw_text
        text label_text
        json bounding_boxes_json
        json ocr_lines_json
        json fields_json
        float confidence_score
        string status
        text searchable_text
        json embedding_json
        datetime created_at
    }

    CHAT_MESSAGES {
        string id PK
        string file_id
        text question
        text answer
        json sources_json
        datetime created_at
    }

    OCR_RECORDS ||--o{ CHAT_MESSAGES : "file_id optional context"
```

