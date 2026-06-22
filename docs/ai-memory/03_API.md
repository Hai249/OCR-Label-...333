# 03 API

Base URL mặc định:

```text
http://localhost:8000
```

Frontend gọi API qua:

```text
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
```

## Health và root

### `GET /`

Trả thông tin service, version, trạng thái, đường dẫn docs/health/modules.

### `GET /health`

Trả:

- `status`
- `service`
- `version`
- `project_root`
- `env_file_exists`
- `env_loaded_from`
- `gemini_enabled`
- `gemini_key_configured`

## OCR endpoints

Router prefix: `/api/v1/ocr`

### `POST /api/v1/ocr/upload`

Upload ảnh mới và chạy toàn bộ pipeline OCR/AI.

Content type:

```text
multipart/form-data
```

Form fields:

| Field | Kiểu | Bắt buộc | Mô tả |
|---|---|---:|---|
| `file` | UploadFile | Yes | Ảnh nhãn sản phẩm. Hỗ trợ jpeg/png/webp/tiff. |
| `gemini_api_key` | string | No | Key Gemini gửi từ frontend để dùng Vision/AI. |

Response: `OCRResponse`

```json
{
  "success": true,
  "data": {
    "file_id": "uuid",
    "raw_text": "...",
    "label_text": "...",
    "bounding_boxes": [],
    "ocr_lines": [],
    "fields": {},
    "field_details": {},
    "confidence_score": 0.75,
    "status": "need_review",
    "ocr_quality": {}
  },
  "error": null
}
```

### `POST /api/v1/ocr/analyze/{file_id}`

Phân tích lại ảnh đã lưu trong database/storage, thường dùng khi người dùng muốn phân tích sâu bằng Gemini.

Path params:

| Param | Mô tả |
|---|---|
| `file_id` | UUID record OCR đã tồn tại. |

Form fields:

| Field | Kiểu | Bắt buộc | Mô tả |
|---|---|---:|---|
| `gemini_api_key` | string | No | Key Gemini. |

Response: `OCRResponse`.

Lỗi:

- `404` nếu không tìm thấy `file_id`.
- `404` nếu không còn file ảnh gốc.

### `GET /api/v1/ocr/results/{file_id}`

Lấy kết quả OCR đã lưu.

Response: `OCRResponse`.

Lỗi:

- `404` nếu không tìm thấy kết quả.

### `GET /api/v1/ocr/list`

Liệt kê các OCR records mới nhất.

Query:

| Param | Mặc định | Mô tả |
|---|---:|---|
| `skip` | 0 | Offset. |
| `limit` | 20 | Số record trả về. |

Response:

```json
{
  "items": [
    {
      "file_id": "...",
      "original_filename": "...",
      "image_url": "/storage/originals/...",
      "confidence_score": 0.8,
      "status": "need_review",
      "fields": {},
      "created_at": "..."
    }
  ],
  "total": 10
}
```

## Search endpoints

Router prefix: `/api/v1/search`

### `GET /api/v1/search`

Tìm kiếm OCR records bằng keyword và tùy chọn semantic score.

Query:

| Param | Bắt buộc | Mặc định | Mô tả |
|---|---:|---:|---|
| `q` | Yes | - | Từ khóa/câu hỏi cần tìm. |
| `file_id` | No | null | Giới hạn tìm trong một record. |
| `limit` | No | 5 | 1-50. |

Response:

```json
{
  "success": true,
  "query": "nescafe",
  "file_id": null,
  "total": 1,
  "items": [
    {
      "file_id": "...",
      "image_url": "/storage/originals/...",
      "score": 1.0,
      "keyword_score": 1.0,
      "filename_score": 0.0,
      "content_score": 1.0,
      "semantic_score": 0.0,
      "original_filename": "image.jpg",
      "confidence_score": 0.7,
      "status": "need_review",
      "product_name": "...",
      "brand": "...",
      "barcode": "...",
      "fields": {},
      "raw_text_preview": "...",
      "source_text": "...",
      "created_at": "..."
    }
  ]
}
```

### `GET /api/v1/search/records`

Liệt kê record có thể search.

Query:

| Param | Mặc định | Mô tả |
|---|---:|---|
| `skip` | 0 | Offset. |
| `limit` | 20 | 1-100. |

### `GET /api/v1/search/{file_id}`

Lấy chi tiết record phục vụ search/detail view.

Response chứa:

- `file_id`
- `original_filename`
- `original_path`
- `image_url`
- `preprocessed_path`
- `raw_text`
- `bounding_boxes`
- `fields`
- `confidence_score`
- `status`
- `searchable_text`
- `has_embedding`
- `created_at`

## Chat endpoints

Router prefix: `/api/v1/chat`

### `POST /api/v1/chat`

AI Assistant trả lời câu hỏi dựa trên dữ liệu OCR/search context.

Body:

```json
{
  "question": "Sản phẩm này là gì?",
  "file_id": "optional-uuid",
  "gemini_api_key": "optional-key",
  "allow_external": false
}
```

Logic:

1. Search context bằng `hybrid_search`.
2. Nếu có source hoặc `allow_external=true`, gọi Gemini.
3. Nếu không có source và không cho external, trả câu fallback.
4. Lưu vào `chat_messages`.

Response:

```json
{
  "answer": "...",
  "sources": []
}
```

### `GET /api/v1/chat/history`

Lấy lịch sử chat.

Query:

| Param | Mặc định | Mô tả |
|---|---:|---|
| `file_id` | null | Lọc theo file OCR. |
| `limit` | 20 | 1-100. |

## Sơ đồ API

```mermaid
flowchart TB
    FE[Frontend] --> Root[GET /]
    FE --> Health[GET /health]
    FE --> Upload[POST /api/v1/ocr/upload]
    FE --> Analyze[POST /api/v1/ocr/analyze/{file_id}]
    FE --> Result[GET /api/v1/ocr/results/{file_id}]
    FE --> OCRList[GET /api/v1/ocr/list]
    FE --> Search[GET /api/v1/search]
    FE --> Records[GET /api/v1/search/records]
    FE --> Record[GET /api/v1/search/{file_id}]
    FE --> Chat[POST /api/v1/chat]
    FE --> History[GET /api/v1/chat/history]
```

