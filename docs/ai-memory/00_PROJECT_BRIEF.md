# 00 Project Brief

## Mục tiêu dự án

OCR-Label là hệ thống web cho phép người dùng tải ảnh nhãn sản phẩm lên, nhận dạng văn bản bằng OCR, trích xuất các trường thông tin sản phẩm, lưu vào cơ sở dữ liệu, tìm kiếm lại sản phẩm và hỏi AI Assistant về dữ liệu đã OCR.

Hệ thống được thiết kế cho bài toán nhãn sản phẩm thực tế: ảnh có thể nghiêng, chữ nhỏ, chữ trắng trên nền màu, bảng thông tin dinh dưỡng, mã vạch, hạn sử dụng và nhiều bố cục không chuẩn.

## Chức năng chính

- Upload ảnh nhãn sản phẩm từ giao diện web.
- Tiền xử lý ảnh để tăng khả năng OCR.
- Chạy OCR bằng Tesseract, tùy chọn PaddleOCR.
- Trích xuất trường sản phẩm bằng rule/regex.
- Đọc mã vạch bằng pyzbar và fallback regex.
- Tùy chọn dùng Gemini Vision để đọc ảnh và trích xuất JSON có cấu trúc.
- Gộp kết quả rule và Gemini thành field_details có confidence/need_review/source.
- Tính confidence tổng và trạng thái record.
- Lưu kết quả OCR vào database.
- Tìm kiếm sản phẩm theo keyword và tùy chọn semantic embedding.
- Chat AI Assistant dựa trên dữ liệu OCR/search context.

## Công nghệ sử dụng

### Frontend

- Next.js 14.2.3
- React 18.3.1
- TypeScript 5.4.5
- Tailwind CSS 3.4.3
- Axios
- react-dropzone
- react-hook-form
- ESLint + eslint-config-next

### Backend

- Python 3.10+
- FastAPI 0.111.0
- Uvicorn
- SQLAlchemy 2.0.30
- Pydantic 2.7.1
- python-dotenv
- python-multipart
- httpx
- pytest, pytest-asyncio

### OCR/Image Processing

- Tesseract OCR qua pytesseract
- PaddleOCR/PaddlePaddle, bật bằng `ENABLE_PADDLEOCR=true`
- OpenCV headless
- Pillow
- NumPy
- pyzbar để đọc barcode

### AI

- Google Gemini qua `google-genai`
- Gemini text generation cho chat
- Gemini Vision cho image transcription và structured auto-label
- Gemini Embedding, bật bằng `ENABLE_GEMINI_EMBEDDING=true`

### Database/Deployment

- SQLite mặc định khi chạy local
- PostgreSQL trong Docker Compose
- Docker + docker-compose
- Static file serving qua FastAPI `/storage`

## Biến môi trường quan trọng

- `DATABASE_URL`: connection string database. Nếu không có, backend dùng SQLite `backend/ocr_labels.db`.
- `STORAGE_PATH`: thư mục lưu ảnh gốc, ảnh tiền xử lý, kết quả.
- `ALLOWED_ORIGINS`: danh sách origin frontend được CORS.
- `GEMINI_API_KEY`: API key cho Gemini.
- `ENABLE_GEMINI_LABELER`: bật/tắt auto-label Gemini, mặc định `true`.
- `GEMINI_MODEL`: model Gemini text/structured extraction, mặc định `gemini-2.5-flash`.
- `GEMINI_VISION_MODEL`: model Gemini Vision, fallback theo `GEMINI_MODEL`.
- `GEMINI_FALLBACK_MODELS`: danh sách model fallback, phân tách bằng dấu phẩy.
- `GEMINI_TIMEOUT_SECONDS`: timeout Gemini.
- `ENABLE_GEMINI_EMBEDDING`: bật/tắt embedding, mặc định `false`.
- `GEMINI_EMBEDDING_MODEL`: mặc định `gemini-embedding-001`.
- `TESSERACT_CMD`: đường dẫn tesseract executable nếu cần.
- `TESSERACT_LANG`: ngôn ngữ Tesseract, mặc định `vie+eng`.
- `TESSERACT_CONFIGS`: danh sách config Tesseract, phân tách bằng `|`.
- `OCR_VARIANTS`: các biến thể ảnh OCR, mặc định `original,enhanced`.
- `ENABLE_PADDLEOCR`: bật/tắt PaddleOCR, mặc định `false`.
- `AUTO_APPROVE_THRESHOLD`: ngưỡng auto approve, mặc định `0.90`.
- `NEED_REVIEW_THRESHOLD`: ngưỡng cần review, mặc định `0.70`.

## Tóm tắt dành cho AI khác

Đây là app OCR nhãn sản phẩm full-stack. Frontend Next.js upload ảnh, hiển thị preview, kết quả OCR, bảng field, tìm kiếm và chat. Backend FastAPI nhận ảnh, lưu file, tiền xử lý OpenCV, OCR bằng Tesseract/PaddleOCR, tùy chọn Gemini Vision để đọc ảnh và trích xuất field, merge field rule + AI, lưu `OCRRecord` vào database, hỗ trợ search và chat RAG qua Gemini. Database có hai bảng chính: `ocr_records` và `chat_messages`.

