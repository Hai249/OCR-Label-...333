# Kiến trúc hệ thống

## Luồng xử lý
```
[User] → Upload ảnh → [Frontend]
                           ↓ POST /api/v1/ocr/upload
                      [Backend FastAPI]
                           ↓
          image_preprocess → ocr_engine → extractor → confidence
                           ↓
                      JSON Response → [Frontend]
```

## Stack
| Layer    | Tech                      |
|----------|---------------------------|
| Frontend | Next.js 14, React 18, TS  |
| Backend  | FastAPI, Python 3.11      |
| OCR      | Tesseract 5 (vie+eng)     |
| DB       | SQLite (dev) / PostgreSQL |
| Container| Docker + docker-compose   |
