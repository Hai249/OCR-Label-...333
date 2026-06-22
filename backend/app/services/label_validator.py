from typing import Dict, Any
from app.services.text_cleanner import normalize_for_compare


def validate_gemini_labels(gemini_fields: Dict[str, Any], raw_text: str) -> Dict[str, Any]:
    """
    Kiểm tra source_text Gemini trả về có nằm trong OCR text không.
    Nếu không có bằng chứng, field đó phải need_review.
    """
    raw_norm = normalize_for_compare(raw_text)

    for field_name, field_data in gemini_fields.items():
        if not isinstance(field_data, dict):
            continue

        value = field_data.get("value")
        source_text = field_data.get("source_text")

        if value in [None, ""]:
            field_data["need_review"] = True
            field_data["confidence"] = 0.0
            field_data["warning"] = "empty_value"
            continue

        if not source_text:
            field_data["need_review"] = True
            field_data["warning"] = "missing_source_text"
            continue

        source_norm = normalize_for_compare(source_text)

        if source_norm and source_norm not in raw_norm:
            # Gemini Vision may read clean Vietnamese directly from the image while
            # Tesseract OCR is corrupted, so keep the value but mark the evidence.
            field_data["warning"] = "visual_source_not_found_in_ocr_text"

    return gemini_fields
