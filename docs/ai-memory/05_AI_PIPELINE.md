# AI Pipeline

## 1. Các vai trò của Gemini

| Tính năng | Service | Model mặc định | Điều kiện |
|---|---|---|---|
| Đọc transcript trực tiếp từ ảnh | `transcribe_label_image_with_gemini` | `GEMINI_VISION_MODEL` hoặc `gemini-2.5-flash` | labeler bật + key + SDK |
| Structured label từ ảnh + multi-OCR | `auto_label_multioocr_with_gemini` | vision model | như trên, transcript không rỗng |
| Structured label từ ảnh | `auto_label_image_with_gemini` | vision model | fallback |
| Structured label từ text | `auto_label_with_gemini` | `GEMINI_MODEL` | fallback cuối |
| Embedding | `create_embedding` | `gemini-embedding-001` | `ENABLE_GEMINI_EMBEDDING=true` |
| Chat | `ask_gemini_with_context` | `gemini-2.5-flash` | key + SDK |

API key precedence: request override (`gemini_api_key`) trước, rồi `GEMINI_API_KEY`. Key override không được lưu DB nhưng frontend lưu key trong browser `localStorage`.

## 2. Vision + auto-label chain

```mermaid
flowchart TD
    I["Ảnh gốc"] --> V["Gemini image transcription"]
    V -->|"thành công"| T["label_text / extraction_text"]
    V -->|"rỗng/lỗi"| L["Local OCR transcript"]
    L --> V2["Gemini transcription có OCR tham khảo"]
    V2 --> T
    L -->|"Gemini vẫn rỗng"| T
    T --> C["Combined transcript: visual + OCR reference"]
    I --> M["Gemini structured image + multi-OCR"]
    C --> M
    M -->|"{}"| F1["Gemini image + extraction text"]
    F1 -->|"{}"| F2["Gemini text-only"]
    M --> J["JSON fields"]
    F1 --> J
    F2 --> J
    J --> X["Evidence validation"]
    X --> R["Merge with regex fields"]
```

Structured output schema yêu cầu mỗi field có `value`, `source_text`, `confidence`, `need_review`. Toàn bộ field là optional ở object cấp cao.

## 3. Model fallback/retry

Labeler thử theo thứ tự duy nhất:

1. primary model;
2. các model trong `GEMINI_FALLBACK_MODELS`;
3. `gemini-2.5-flash-lite`;
4. `gemini-2.0-flash`.

Mỗi model thử tối đa 2 lần cho lỗi có dấu hiệu 503/unavailable/high demand/429/resource exhausted, sleep 1.5 giây giữa hai lần. Lỗi khác dừng chain. Timeout labeler tối thiểu 45 giây dù env đặt thấp hơn. Chat không dùng fallback/timeout helper này; embedding dùng timeout mặc định env 12 giây.

## 4. Validation và hallucination controls

Prompt yêu cầu không bịa, giữ nguyên barcode/date/lot/model và đưa `source_text`. Sau model:

- value rỗng → confidence 0, `need_review=true`, warning `empty_value`;
- thiếu source text → `need_review=true`, warning `missing_source_text`;
- source không nằm trong normalized extraction text → warning `visual_source_not_found_in_ocr_text` nhưng **không tự đặt need_review**, vì Gemini có thể đọc ảnh đúng hơn OCR local.

Sau đó `clean_field_value()` loại barcode sai format, date không có số, field quá dài, text noisy/corrupt. Rule thắng Gemini ở các field cần độ chính xác ký tự.

## 5. Search và embedding

Corpus online gồm field đã merge rồi `RAW OCR:` + extraction text. Batch corpus giàu hơn, có filename, relative path, normalized tokens và metadata CSV.

```mermaid
flowchart LR
    Q["Query"] --> K["Keyword score"]
    Q -. "embedding enabled" .-> QE["Query embedding"]
    R["Record corpus"] --> K
    R -.-> RE["Stored embedding"]
    QE --> CS["Cosine similarity"]
    RE --> CS
    K --> F["Final score"]
    CS --> F
```

Scoring:

- exact phrase = 1;
- token exact/partial tạo content score;
- filename score chỉ exact all-token và được ưu tiên;
- `keyword_score = max(filename_score, content_score * 0.55)`;
- có cả hai embedding: `final = keyword * 0.75 + semantic * 0.25`;
- thiếu embedding: final = keyword;
- nếu bất kỳ kết quả nào match filename, kết quả không match filename bị loại hoàn toàn.

Search lấy tối đa 300 record mới nhất rồi sort trong memory. Khi scope `file_id`, record được trả kể cả score <= 0.

## 6. Chat/RAG-lite

```mermaid
sequenceDiagram
    participant UI
    participant ChatAPI
    participant Search
    participant Gemini
    participant DB
    UI->>ChatAPI: question, optional file_id, allow_external
    ChatAPI->>Search: hybrid_search(limit=5)
    Search-->>ChatAPI: ranked sources
    ChatAPI->>ChatAPI: bỏ source <0.2 nếu không scope file
    alt có source hoặc allow_external
      ChatAPI->>Gemini: prompt + fields + OCR snippets
      Gemini-->>ChatAPI: answer
    else không có source
      ChatAPI->>ChatAPI: fixed no-data answer
    end
    ChatAPI->>DB: save ChatMessage + sources snapshot
    ChatAPI-->>UI: answer, sources
```

Context mỗi source gồm file ID, filename, score, formatted fields và tối đa 2.500 ký tự source text. Prompt mặc định chỉ cho trả lời từ OCR. Chế độ external cho phép kiến thức chung nhưng yêu cầu mở đầu bằng thông báo khi không có OCR phù hợp. Frontend trang chính luôn gọi `allow_external=true`.

## 7. AI-disabled behavior

- Không key/SDK/flag: transcript và Gemini fields rỗng; local OCR/rule vẫn lưu được record.
- Embedding flag mặc định false: keyword search.
- Chat không key: trả thông báo cấu hình thay vì exception.
- Batch index cưỡng chế tắt labeler và embedding để không dùng quota.

## 8. Lưu ý bảo mật/vận hành

- API nhận raw Gemini key từ multipart/JSON và không mask/log chủ động; tránh log body ở reverse proxy/APM.
- `localStorage` dễ bị đọc nếu có XSS; production nên dùng credential server-side hoặc secret proxy.
- Không có quota/rate limit; một upload có thể gọi Gemini nhiều lần và upload cùng file lên Gemini nhiều lần.
- File được upload qua Gemini Files API nhưng code không xóa remote file sau xử lý.
- Chat external không có citation web; `sources` chỉ là record OCR nội bộ.

