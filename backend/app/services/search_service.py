import re
import unicodedata
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session

from app.models.database import OCRRecord
from app.services.label_merger import clean_field_value

try:
    from app.services.embedding_service import create_embedding, cosine_similarity
except Exception:
    # Nếu embedding_service lỗi hoặc chưa cấu hình Gemini,
    # search vẫn chạy bằng keyword bình thường.
    def create_embedding(text: str) -> List[float]:
        return []

    def cosine_similarity(a: List[float], b: List[float]) -> float:
        return 0.0


def hybrid_search(
    db: Session,
    query: str,
    file_id: Optional[str] = None,
    limit: int = 5,
) -> List[Dict[str, Any]]:
    """
    Search kết hợp:
    1. Keyword search: tìm theo chữ trong OCR text, barcode, brand, product name...
    2. Semantic search: nếu có embedding thì tính cosine similarity
    3. Gộp điểm và trả về danh sách kết quả liên quan nhất
    """

    query = (query or "").strip()

    if not query:
        return []

    db_query = db.query(OCRRecord)

    if file_id:
        db_query = db_query.filter(OCRRecord.file_id == file_id)

    records = (
        db_query
        .order_by(OCRRecord.created_at.desc())
        .limit(300)
        .all()
    )

    query_embedding = create_embedding(query)

    results: List[Dict[str, Any]] = []

    for record in records:
        raw_text = getattr(record, "raw_text", "") or ""
        fields = getattr(record, "fields_json", None) or {}

        searchable_text = getattr(record, "searchable_text", None)
        if not searchable_text:
            searchable_text = build_fallback_searchable_text(raw_text, fields)

        original_filename = getattr(record, "original_filename", None) or ""
        filename_corpus = build_filename_search_text(original_filename)
        search_corpus = "\n".join(
            part for part in [filename_corpus, searchable_text] if part
        )

        filename_score = calculate_keyword_score(query, filename_corpus, allow_partial=False)
        content_score = calculate_keyword_score(query, searchable_text)
        keyword_score = max(filename_score, content_score * 0.55)

        semantic_score = 0.0
        record_embedding = getattr(record, "embedding_json", None)

        if query_embedding and record_embedding:
            semantic_score = cosine_similarity(query_embedding, record_embedding)

        if query_embedding and record_embedding:
            final_score = keyword_score * 0.75 + semantic_score * 0.25
        else:
            final_score = keyword_score

        # Nếu tìm trong một file cụ thể thì vẫn trả kết quả,
        # dù score thấp, để chatbox có context.
        if final_score <= 0 and not file_id:
            continue

        item = {
            "file_id": record.file_id,
            "image_url": build_image_url(getattr(record, "original_path", None)),
            "score": round(final_score, 4),
            "keyword_score": round(keyword_score, 4),
            "filename_score": round(filename_score, 4),
            "content_score": round(content_score, 4),
            "semantic_score": round(semantic_score, 4),
            "original_filename": original_filename,
            "confidence_score": getattr(record, "confidence_score", 0.0),
            "status": getattr(record, "status", None),
            "product_name": extract_field_value(fields, "product_name"),
            "brand": extract_field_value(fields, "brand"),
            "barcode": extract_field_value(fields, "barcode"),
            "fields": fields,
            "raw_text_preview": raw_text[:500],
            "source_text": search_corpus[:2500],
            "created_at": record.created_at.isoformat() if getattr(record, "created_at", None) else None,
        }

        results.append(item)

    if not file_id and any(item.get("filename_score", 0) > 0 for item in results):
        results = [
            item for item in results
            if item.get("filename_score", 0) > 0
        ]

    results.sort(key=lambda x: x["score"], reverse=True)

    return results[:limit]


def build_image_url(path: Optional[str]) -> Optional[str]:
    if not path:
        return None
    filename = path.replace("\\", "/").split("/")[-1]
    return f"/storage/originals/{filename}" if filename else None


def build_filename_search_text(filename: str) -> str:
    stem = (filename or "").rsplit(".", 1)[0]
    keyword_text = normalize_text(stem)
    return "\n".join(
        part for part in [
            f"filename: {filename}",
            f"filename_keywords: {keyword_text}",
        ]
        if part.strip()
    )


def calculate_keyword_score(query: str, text: str, allow_partial: bool = True) -> float:
    """
    Tính điểm keyword đơn giản.
    Ưu tiên:
    - Query xuất hiện nguyên cụm trong text
    - Các token của query xuất hiện trong text
    """

    query_norm = normalize_text(query)
    text_norm = normalize_text(text)

    if not query_norm or not text_norm:
        return 0.0

    if f" {query_norm} " in f" {text_norm} ":
        return 1.0

    tokens = [
        token for token in query_norm.split()
        if len(token) >= 2
    ]

    if not tokens:
        return 0.0

    text_tokens = set(text_norm.split())
    if not allow_partial:
        return 1.0 if all(token in text_tokens for token in tokens) else 0.0

    matched_exact = sum(1 for token in tokens if token in text_tokens)
    matched_partial = 0
    if allow_partial:
        matched_partial = sum(
            1 for token in tokens
            if token not in text_tokens and token in text_norm
        )

    score = (matched_exact + matched_partial * 0.6) / len(tokens)
    return min(score, 1.0)


def build_fallback_searchable_text(raw_text: str, fields: Dict[str, Any]) -> str:
    """
    Nếu record chưa có searchable_text thì tự build tạm từ fields + raw_text.
    """

    parts: List[str] = []

    if fields:
        for key, value in fields.items():
            if isinstance(value, dict):
                field_value = value.get("value")
                if field_value:
                    parts.append(f"{key}: {field_value}")
            elif value:
                parts.append(f"{key}: {value}")

    if raw_text:
        parts.append("RAW OCR:")
        parts.append(raw_text)

    return "\n".join(parts)


def extract_field_value(fields: Dict[str, Any], field_name: str) -> Optional[str]:
    """
    Lấy value từ fields_json.
    Hỗ trợ cả 2 dạng:
    - {"brand": "Raid"}
    - {"brand": {"value": "Raid", "confidence": 0.9}}
    """

    if not fields:
        return None

    value = fields.get(field_name)

    if isinstance(value, dict):
            return clean_field_value(field_name, value.get("value"))

    if isinstance(value, str):
        return clean_field_value(field_name, value)

    return None


def normalize_text(text: str) -> str:
    """
    Chuẩn hóa text để search đơn giản hơn.
    """

    if not text:
        return ""

    text = text.lower().strip()
    text = unicodedata.normalize("NFD", text)
    text = "".join(char for char in text if unicodedata.category(char) != "Mn")
    text = text.replace("đ", "d")
    text = re.sub(r"(?<=[a-z])(?=\d)|(?<=\d)(?=[a-z])", " ", text)
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())
