# OCR-Label

He thong cho phep nguoi dung tai anh nhan san pham len, su dung OCR de trich xuat thong tin dang van ban, luu ket qua de tim kiem san pham va tich hop AI Assistant de ho tro tra cuu, phan tich them cac thong tin chua co.

## Cau truc du an

- `backend/`: FastAPI backend, xu ly OCR, trich xuat truong thong tin, tim kiem va chat AI.
- `frontend/`: Next.js + React + TypeScript frontend.
- `storage/`: Thu muc luu anh va ket qua xu ly khi chay local.
- `datasets/`: Du lieu mau, metadata va ground truth.
- `docs/`: Tai lieu kien truc du an.

## Khoi dong nhanh

```bash
cp .env.example .env
docker-compose up --build
```

Sau khi server chay, truy cap:

- Frontend: `http://localhost:3000`
- API docs: `http://localhost:8000/docs`

## Ghi chu

- Khong commit `.env`, database local, `node_modules`, `.next`, anh upload va file ket qua sinh ra trong qua trinh chay.
- Neu co Gemini API Key, he thong co the phan tich anh nhan san pham tot hon va trich xuat thong tin day du hon.
