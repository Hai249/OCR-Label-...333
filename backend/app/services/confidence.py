import os
from typing import Any, Dict
from app.schemas.product_label import LabelField


def calculate_final_confidence(fields: Dict[str, LabelField], raw_text: str) -> float:
    if not fields:
        return 0.0

    values = [f for f in fields.values() if f.value]
    if not values:
        return 0.0

    score = sum(f.confidence for f in values) / len(values)

    # Bonus nhẹ nếu raw text dài, chứng tỏ OCR lấy được nhiều thông tin
    if len(raw_text.split()) > 50:
        score = min(score + 0.03, 1.0)

    return round(score, 4)


def decide_status(fields: Dict[str, LabelField], confidence: float) -> str:
    auto_threshold = float(os.getenv("AUTO_APPROVE_THRESHOLD", "0.90"))
    review_threshold = float(os.getenv("NEED_REVIEW_THRESHOLD", "0.70"))

    if not fields:
        return "rejected"

    review_count = sum(1 for f in fields.values() if f.need_review)

    if confidence >= auto_threshold and review_count == 0:
        return "auto_approved"

    if confidence >= review_threshold:
        return "need_review"

    return "rejected"


def calculate_confidence(fields: Dict[str, Any], raw_text: str) -> float:
    """Backward compatible confidence for simple extractor fields or LabelField details."""
    if not fields:
        return 0.0

    first_value = next(iter(fields.values()), None)
    if isinstance(first_value, LabelField):
        return calculate_final_confidence(fields, raw_text)

    filled = sum(1 for value in fields.values() if value)
    score = filled / max(len(fields), 1)

    if len(raw_text.split()) > 50:
        score = min(score + 0.03, 1.0)

    return round(score, 4)
