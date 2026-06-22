# OCR Label Project

Hệ thống OCR nhận diện và trích xuất thông tin từ nhãn sản phẩm.

## Cấu trúc
- `backend/`  – FastAPI backend, xử lý OCR
- `frontend/` – React + TypeScript frontend
- `storage/`  – Lưu trữ ảnh gốc, đã xử lý, kết quả
- `datasets/` – Dữ liệu thô và ground truth

## Khởi động nhanh
```bash
cp .env.example .env
docker-compose up --build
```

## API Docs
Truy cập `http://localhost:8000/docs` sau khi chạy server.
