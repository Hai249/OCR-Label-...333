import re
import string
from typing import Dict, Any, Optional
from app.schemas.product_label import LabelField


RULE_PRIORITY_FIELDS = {
    "barcode",
    "manufacturing_date",
    "expiry_date",
    "batch_number",
    "model",
    "net_weight",
}

LONG_FIELDS = {"usage", "ingredients", "warning", "storage_conditions"}


def merge_rule_and_gemini_fields(
    rule_fields: Dict[str, Optional[str]],
    gemini_fields: Dict[str, Any],
) -> Dict[str, LabelField]:
    """
    Gộp kết quả:
    - Field cần chính xác từng ký tự: ưu tiên regex/rule.
    - Field mô tả dài/category/usage: ưu tiên Gemini.
    """
    final: Dict[str, LabelField] = {}

    all_keys = set(rule_fields.keys()) | set(gemini_fields.keys())

    for key in all_keys:
        rule_value = rule_fields.get(key)
        gemini_obj = gemini_fields.get(key)
        rule_value = clean_field_value(key, rule_value)

        if key in RULE_PRIORITY_FIELDS and rule_value:
            final[key] = LabelField(
                value=rule_value,
                source_text=rule_value,
                confidence=0.90,
                need_review=False,
                source="regex_rule",
            )
            continue

        if isinstance(gemini_obj, dict) and gemini_obj.get("value"):
            gemini_value = clean_field_value(key, gemini_obj.get("value"))
            if not gemini_value:
                continue

            final[key] = LabelField(
                value=gemini_value,
                source_text=gemini_obj.get("source_text"),
                confidence=float(gemini_obj.get("confidence", 0.7)),
                need_review=bool(gemini_obj.get("need_review", True)),
                source="gemini",
                warning=gemini_obj.get("warning"),
            )
            continue

        if rule_value:
            confidence = _rule_confidence(key, rule_value)
            final[key] = LabelField(
                value=rule_value,
                source_text=rule_value,
                confidence=confidence,
                need_review=True,
                source="regex_rule",
                warning=_field_warning(key, rule_value),
            )

    return final


def to_simple_fields(field_details: Dict[str, LabelField]) -> Dict[str, Optional[str]]:
    """
    Chuyển field chi tiết sang dạng đơn giản cho frontend cũ:
    { "brand": "Raid", "barcode": "893..." }
    """
    return {
        key: field.value
        for key, field in field_details.items()
    }


def clean_field_value(field_name: str, value: Optional[str]) -> Optional[str]:
    if not value:
        return None

    value = re.sub(r"\s+", " ", str(value)).strip(" :-–—,.;")
    if not value:
        return None

    max_length = 1400 if field_name in LONG_FIELDS else 120
    if len(value) > max_length:
        return None

    if field_name in LONG_FIELDS and _looks_corrupted_long_text(value):
        return None

    if field_name in {"barcode"}:
        return value if re.fullmatch(r"\d{8,14}", value) else None

    if field_name in {"manufacturing_date", "expiry_date"}:
        return value if re.search(r"\d", value) else None

    if _is_noisy_text(value, long_text=field_name in LONG_FIELDS):
        return None

    if field_name == "brand" and value.upper() == value and len(value) <= 3:
        return None

    return value


def _rule_confidence(field_name: str, value: str) -> float:
    if field_name in LONG_FIELDS:
        return 0.45 if _looks_corrupted_long_text(value) else 0.62
    return 0.75


def _field_warning(field_name: str, value: str) -> Optional[str]:
    if field_name in LONG_FIELDS and _looks_corrupted_long_text(value):
        return "ocr_text_corrupted"
    return None


def _looks_corrupted_long_text(value: str) -> bool:
    tokens = value.split()
    if len(tokens) < 4:
        return False

    compact = [token.strip(string.punctuation) for token in tokens if token.strip(string.punctuation)]
    if not compact:
        return True

    weird_tokens = sum(
        1
        for token in compact
        if re.search(r"[{}\[\]$¢|~_=]", token)
        or re.search(r"[bcdfghjklmnpqrstvwxyz]{5,}", token.lower())
        or len(token) == 1
    )
    short_tokens = sum(1 for token in compact if len(token) <= 2)
    digit_symbol_mix = sum(1 for token in compact if re.search(r"\d", token) and re.search(r"[A-Za-z]", token))

    weird_ratio = weird_tokens / len(compact)
    short_ratio = short_tokens / len(compact)
    mix_ratio = digit_symbol_mix / len(compact)
    starts_with_fragment = bool(re.match(r"^[\d%.,/\\-]+(?:\s+\w{1,3}){0,2}\b", value.strip()))
    return (
        weird_ratio > 0.20
        or short_ratio > 0.24
        or mix_ratio > 0.08
        or (starts_with_fragment and len(compact) >= 12)
    )


def _is_noisy_text(value: str, long_text: bool = False) -> bool:
    chars = [char for char in value if not char.isspace()]
    if not chars:
        return True

    allowed = set("/-.,:%()")
    symbol_ratio = sum(1 for char in chars if not char.isalnum() and char not in allowed) / len(chars)
    if symbol_ratio > (0.35 if long_text else 0.22):
        return True

    letter_ratio = sum(1 for char in chars if char.isalpha()) / len(chars)
    if letter_ratio < (0.30 if long_text else 0.38):
        return True

    tokens = value.split()
    if tokens:
        short_tokens = sum(1 for token in tokens if len(token.strip(string.punctuation)) <= 1)
        if short_tokens / len(tokens) > 0.35:
            return True

        noisy_tokens = sum(1 for token in tokens if re.search(r"[<>{}@$*_~=]{2,}", token))
        if noisy_tokens / len(tokens) > 0.12:
            return True

    return False
