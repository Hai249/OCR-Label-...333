# OCR-Label

OCR-Label là hệ thống web hỗ trợ nhận dạng và trích xuất thông tin từ ảnh nhãn sản phẩm. Người dùng có thể tải ảnh lên, hệ thống xử lý OCR, trích xuất các trường thông tin sản phẩm, lưu dữ liệu để tìm kiếm và dùng AI Assistant để hỏi đáp hoặc phân tích thêm.

## Chức năng chính

- Tải ảnh nhãn sản phẩm lên từ giao diện web.
- Tiền xử lý ảnh để tăng chất lượng OCR.
- Nhận dạng chữ bằng Tesseract OCR, có tùy chọn PaddleOCR.
- Trích xuất thông tin sản phẩm như tên sản phẩm, thương hiệu, loại sản phẩm, mã vạch, ngày sản xuất, hạn sử dụng, thành phần, hướng dẫn sử dụng, lưu ý.
- Tích hợp Gemini AI/Gemini Vision để phân tích ảnh và trích xuất thông tin đầy đủ hơn nếu có API key.
- Lưu kết quả OCR vào database.
- Tìm kiếm sản phẩm đã OCR.
- Chat AI Assistant dựa trên dữ liệu OCR đã lưu.

## Công nghệ sử dụng

### Frontend

- Next.js 14
- React 18
- TypeScript
- Tailwind CSS
- Axios
- react-dropzone

### Backend

- Python 3.10+
- FastAPI
- Uvicorn
- SQLAlchemy
- Pydantic
- SQLite hoặc PostgreSQL

### OCR và AI

- Tesseract OCR
- pytesseract
- OpenCV
- Pillow
- PaddleOCR/PaddlePaddle, tùy chọn
- pyzbar để đọc mã vạch
- Google Gemini qua `google-genai`, tùy chọn

## Cấu trúc dự án

```text
OCR-Label/
├── backend/              # FastAPI backend, OCR, AI, database, search
├── frontend/             # Next.js frontend
├── datasets/             # Metadata, thư mục dữ liệu mẫu
├── docs/                 # Tài liệu kiến trúc, ai-memory, ảnh báo cáo
├── scripts/              # Script hỗ trợ xử lý dữ liệu
├── storage/              # Nơi lưu ảnh/kết quả khi chạy local
├── docker-compose.yml
├── .env.example
└── README.md
```

## Cách chạy nhanh bằng Docker

Đây là cách khuyến nghị cho máy mới vì Docker tự dựng backend, frontend và PostgreSQL.

### 1. Yêu cầu cài trước

- Git
- Docker Desktop

Kiểm tra:

```bash
git --version
docker --version
docker compose version
```

### 2. Clone dự án

```bash
git clone https://github.com/XuanHoa1310/OCR-Label.git
cd OCR-Label
```

### 3. Chạy toàn bộ hệ thống

```bash
docker compose up --build
```

Nếu máy dùng lệnh Docker Compose kiểu cũ:

```bash
docker-compose up --build
```

### 4. Truy cập ứng dụng

- Frontend: `http://localhost:3000`
- API docs Swagger: `http://localhost:8000/docs`
- Backend health: `http://localhost:8000/health`

### 5. Dừng hệ thống

```bash
docker compose down
```

Nếu muốn xóa cả volume database PostgreSQL:

```bash
docker compose down -v
```

## Cách chạy thủ công không dùng Docker

### 1. Yêu cầu cài trước

- Python 3.10 trở lên
- Node.js 20 trở lên
- Tesseract OCR
- Git

Với Windows, cần cài Tesseract OCR và đảm bảo có dữ liệu ngôn ngữ tiếng Việt/tiếng Anh. Nếu Tesseract không nằm trong PATH, cấu hình biến `TESSERACT_CMD` trong `.env`.

### 2. Clone dự án

```bash
git clone https://github.com/XuanHoa1310/OCR-Label.git
cd OCR-Label
```

### 3. Tạo file môi trường

```bash
copy .env.example .env
copy frontend\.env.example frontend\.env.local
```

Trên macOS/Linux:

```bash
cp .env.example .env
cp frontend/.env.example frontend/.env.local
```

Nếu muốn dùng Gemini AI, mở `.env` và điền:

```env
GEMINI_API_KEY=your_gemini_api_key
ENABLE_GEMINI_LABELER=true
```

Nếu chưa có Gemini API key, có thể để trống. Hệ thống vẫn chạy OCR local, nhưng kết quả trích xuất có thể không đầy đủ bằng khi dùng Gemini Vision.

### 4. Chạy backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Trên macOS/Linux:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Backend chạy tại:

```text
http://127.0.0.1:8000
```

### 5. Chạy frontend

Mở terminal mới:

```bash
cd frontend
npm install
npm run dev
```

Frontend chạy tại:

```text
http://localhost:3000
```

## Kiểm thử dự án

### Backend

```bash
cd backend
python -m pytest
```

### Frontend

```bash
cd frontend
npm run lint
npm run build
```

## Database

Khi chạy thủ công, backend mặc định dùng SQLite:

```text
backend/ocr_labels.db
```

Khi chạy Docker Compose, hệ thống dùng PostgreSQL container:

```text
postgresql://ocruser:ocrpassword@db:5432/ocr_labels
```

Database có 2 bảng chính:

- `ocr_records`: lưu kết quả OCR, field trích xuất, confidence, searchable text, embedding.
- `chat_messages`: lưu lịch sử chat AI Assistant.

## Tài liệu dự án

Các tài liệu tổng hợp cho báo cáo hoặc cho AI khác đọc nằm trong:

```text
docs/ai-memory/
```

Các file hình/nguồn sơ đồ cho báo cáo nằm trong:

```text
docs/report-images/
```

## Lưu ý về dữ liệu ảnh

Repository không commit ảnh upload, ảnh raw lớn, database local, file log, `node_modules`, `.next`, `.venv` để tránh nặng repo và tránh lộ dữ liệu cá nhân.

Khi clone về máy mới, bạn có thể tự upload ảnh qua giao diện để hệ thống tạo dữ liệu mới.

## Lỗi thường gặp

### Frontend không gọi được backend

Kiểm tra file `frontend/.env.local`:

```env
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
```

Sau khi sửa env, restart frontend.

### OCR không đọc được tiếng Việt

Kiểm tra Tesseract đã cài tiếng Việt chưa. Biến môi trường mặc định:

```env
TESSERACT_LANG=vie+eng
```

### Kết quả trích xuất chưa đầy đủ

OCR local chỉ đọc chữ, không hiểu ngữ cảnh tốt như AI Vision. Với ảnh nhãn nhỏ, nghiêng, chữ trắng trên nền màu hoặc bảng nhiều cột, nên cấu hình Gemini API key để Gemini Vision hỗ trợ đọc ảnh và trích xuất thông tin đầy đủ hơn.

### Docker build frontend lỗi

Thử xóa build cache:

```bash
docker compose build --no-cache frontend
docker compose up
```

### Docker build backend lâu

Backend cài nhiều thư viện OCR/AI như OpenCV, PaddleOCR, PaddlePaddle nên lần build đầu tiên có thể lâu. Các lần sau sẽ nhanh hơn nhờ cache.

