from typing import Dict
from app.schemas.product_label import LabelField


def build_searchable_text(raw_text: str, fields: Dict[str, LabelField]) -> str:
    parts = []

    for key, field in fields.items():
        if field.value:
            parts.append(f"{key}: {field.value}")

    if raw_text:
        parts.append("RAW OCR:")
        parts.append(raw_text)

    return "\n".join(parts)