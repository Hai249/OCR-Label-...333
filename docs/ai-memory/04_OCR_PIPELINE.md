# OCR Pipeline

## 1. Pipeline online (`/ocr/upload`, `/ocr/analyze/{file_id}`)

Hai endpoint dùng cùng một chuỗi xử lý; upload tạo record mới, analyze update record cũ.

```mermaid
flowchart TD
    A["Ảnh gốc"] --> B["Lưu storage/originals"]
    B --> C{"Gemini Vision khả dụng?"}
    C -->|"Có"| D["Transcript trực tiếp từ ảnh"]
    C -->|"Không/lỗi"| E["Chưa có visual transcript"]
    B --> F["Tạo preprocess variants"]
    F --> G["Tesseract trên từng variant"]
    F -. "ENABLE_PADDLEOCR" .-> H["PaddleOCR trên ảnh gốc"]
    H -.-> I["Tesseract crop theo vùng Paddle"]
    G --> J["Chấm điểm và chọn candidate tốt nhất"]
    H --> J
    I --> J
    J --> K["raw_text + boxes + lines"]
    D --> L["label_text"]
    E --> M["Gemini transcript với OCR tham khảo hoặc local cleanup"]
    K --> M
    M --> L
    K --> N["OCR quality"]
    L --> O["extraction_text"]
    O --> P["Barcode + regex fields"]
    O --> Q["Gemini structured fields"]
    P --> R["Validate + merge fields"]
    Q --> R
    R --> S["Confidence + status"]
    R --> T["Searchable text + embedding"]
    K --> U["Persist OCRRecord"]
    L --> U
    S --> U
    T --> U
```

## 2. Nhận file và lưu ảnh

- MIME cho phép: `image/jpeg`, `image/png`, `image/webp`, `image/tiff`.
- `file_id`: UUID v4.
- Extension lấy từ tên file client, không được sanitize/validate độc lập.
- Ảnh gốc: `{STORAGE_PATH}/originals/{file_id}.{ext}`.
- Variant: `{STORAGE_PATH}/preprocessed/{file_id}.*.png`.

Code chưa enforce `MAX_FILE_SIZE_MB`, chưa kiểm tra magic bytes và chưa cleanup file khi bước sau lỗi.

## 3. Gemini Vision transcript đi trước

`transcribe_label_image_with_gemini(orig_path, "", key)` được gọi ngay sau khi lưu ảnh. Khi thành công, transcript này trở thành `label_text` và text để rule extraction. Khi không thành công, pipeline vẫn chạy OCR local và có thể gọi Gemini lần nữa với transcript OCR làm tham khảo. Chi tiết AI nằm ở [05_AI_PIPELINE.md](05_AI_PIPELINE.md).

## 4. Image preprocessing

`OCR_VARIANTS` mặc định là `original,enhanced`.

| Variant | Được tạo khi | Xử lý |
|---|---|---|
| `original` | luôn là nguồn nếu flag có tên này | Không sửa ảnh |
| `preprocessed` (`.binary.png`) | flag `preprocessed` | Resize, LAB/CLAHE grayscale, denoise, sharpen, adaptive threshold, deskew |
| `enhanced` (`.enhanced.png`) | flag `enhanced` | Resize lớn hơn, tăng contrast màu, color denoise, unsharp mask |
| `white_text` (`.white_text.png`) | flag `white_text` | Resize, HSV value mask vùng sáng, đổi chữ sáng thành foreground đen, deskew |

Resize giữ tỉ lệ và ép width vào khoảng cấu hình từng variant. Deskew bỏ qua nếu không có foreground hoặc góc tuyệt đối > 12°.

Một chi tiết quan trọng: mặc định không tạo `preprocessed` binary dù biến local `prep_path` có tên như vậy; với mặc định, `prep_path` fallback về ảnh gốc và chỉ `enhanced` được tạo.

## 5. Tesseract engine

`ocr_engine.run_ocr(path)`:

1. tìm executable theo `TESSERACT_CMD`, PATH, rồi Windows default;
2. dùng `TESSERACT_LANG=vie+eng` mặc định;
3. chạy mỗi config trong `TESSERACT_CONFIGS`, mặc định PSM 6 và PSM 11;
4. với mỗi config gọi `image_to_string` và `image_to_data`;
5. tính score từ average box confidence, readable ratio, useful tokens và symbol penalty;
6. trả text/boxes của config tốt nhất.

## 6. Multi-engine selection

`multi_ocr.run_multi_ocr` chạy Tesseract trên các source variant đang bật. Nếu `ENABLE_PADDLEOCR=true`:

- PaddleOCR chạy trên ảnh gốc;
- line Paddle tạo thêm một candidate;
- tối đa 40 vùng hợp lệ/confidence cao được crop và Tesseract PSM 7 đọc lại;
- candidate crop cũng tham gia chọn.

Candidate score:

- average line confidence;
- cộng nhẹ theo số token hữu dụng;
- cộng 3 điểm cho mỗi nhóm heading như công dụng, thành phần, bảo quản, cảnh báo, xuất xứ, NSX/HSD;
- PaddleOCR được bonus 10.

Candidate cao nhất là nguồn duy nhất cho `raw_text`, boxes và lines. Hàm `_merge_lines` tồn tại nhưng hiện không được gọi, nên pipeline **không hợp nhất text từ nhiều candidate**; “multi OCR” ở đây chủ yếu là chạy nhiều candidate rồi chọn một.

## 7. Transcript và OCR quality

- Tesseract token boxes được gom thành line theo bucket `y / max(h*0.75,12)`.
- Line có readable ratio chữ/số < 0.45 hoặc dưới 3 ký tự compact bị bỏ.
- `build_ocr_transcript()` thêm số thứ tự, source và confidence, giới hạn 12.000 ký tự để gửi AI.
- `label_text` local được làm sạch: whitespace, dòng noise, nối continuation, sửa một số heading/từ tiếng Việt phổ biến.

Quality gồm:

- `avg_confidence` của boxes;
- `readable_ratio`;
- `useful_tokens`;
- status: poor nếu confidence <45, readable <0.55 hoặc <4 token; fair nếu confidence <68 hoặc readable <0.70; còn lại good;
- endpoint bổ sung best source, engine list và trạng thái Gemini Vision.

## 8. Barcode và rule extraction

Barcode được đọc trên ảnh gốc và các variant có mặt:

1. `pyzbar` confidence quy ước 0.95;
2. regex `8..14` chữ số trong extraction text, confidence 0.55;
3. dedupe theo value, giữ candidate confidence cao hơn.

Rule extractor trả các field:

- heuristic: `product_name`, `brand` (brand list hard-code);
- regex: `model`, `barcode`, `manufacturing_date`, `expiry_date`, `batch_number`, `net_weight`, `origin`, `manufacturer`, `distributor`;
- section/regex dài: `usage`, `ingredients`, `warning`, `storage_conditions`.

Extractor có giới hạn 120 ký tự cho field ngắn, 1.400 cho field dài và nhiều heuristic loại text nhiều symbol/ít chữ.

## 9. Merge, confidence và status

Field ưu tiên rule vì cần đúng từng ký tự: barcode, NSX, HSD, số lô, model, khối lượng. Nếu rule có value hợp lệ, confidence = 0.90, không cần review. Các field khác ưu tiên Gemini, rồi fallback rule với confidence 0.75 (hoặc 0.62 cho long text) và cần review.

Confidence tổng là trung bình confidence của field có value, cộng tối đa 0.03 khi extraction text >50 từ.

```mermaid
flowchart LR
    F["Field details"] --> C["Mean confidence"]
    C --> A{"confidence >= AUTO_APPROVE_THRESHOLD 0.90 và 0 review?"}
    A -->|Có| OK["auto_approved"]
    A -->|Không| R{"confidence >= NEED_REVIEW_THRESHOLD 0.70?"}
    R -->|Có| NR["need_review"]
    R -->|Không| X["rejected"]
```

## 10. Offline pipelines

### `scripts/batch_index_local_ocr.py`

- Cố ý set Gemini labeler/embedding false và mặc định chỉ variant original.
- Scan đệ quy ảnh trong `datasets/raw` (có thêm BMP).
- Sinh UUID v5 từ relative path + size + mtime.
- Copy vào `backend/storage` mặc định (khác root `storage` của Compose).
- OCR/rule/barcode, bổ sung metadata CSV và tên sản phẩm từ filename.
- `status="indexed"`, embedding `[]`.

### `scripts/auto_label_dataset.py`

Pipeline legacy đơn giản: preprocess binary → Tesseract → rule → Gemini text auto-label → validate/merge → confidence. Ghi JSON `auto_labels` nếu auto-approved, còn lại `review_queue`. Không dùng multi-OCR, Gemini Vision, barcode decoder, DB hay search text.

