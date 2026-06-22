# OCR-Label

Hệ thống cho phép người dùng tải ảnh nhãn sản phẩm lên, sử dụng OCR để trích xuất thông tin dưới dạng văn bản, lưu kết quả để tìm kiếm sản phẩm và tích hợp AI Assistant để hỗ trợ tra cứu, phân tích thêm các thông tin chưa có.

## Cấu trúc dự án

- `backend/`: FastAPI backend, xử lý OCR, trích xuất trường thông tin, tìm kiếm và chat AI.
- `frontend/`: Next.js + React + TypeScript frontend.
- `storage/`: Thư mục lưu ảnh và kết quả xử lý khi chạy local.
- `datasets/`: Dữ liệu mẫu, metadata và ground truth.
- `docs/`: Tài liệu kiến trúc dự án.

## Khởi động nhanh

```bash
cp .env.example .env
docker-compose up --build
```

Sau khi server chạy, truy cập:

- Frontend: `http://localhost:3000`
- API docs: `http://localhost:8000/docs`

## Ghi chú

- Không commit `.env`, database local, `node_modules`, `.next`, ảnh upload và file kết quả sinh ra trong quá trình chạy.
- Nếu có Gemini API Key, hệ thống có thể phân tích ảnh nhãn sản phẩm tốt hơn và trích xuất thông tin đầy đủ hơn.
