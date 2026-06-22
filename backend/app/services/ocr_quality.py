from typing import Dict, List


def evaluate_ocr_quality(raw_text: str, boxes: List[dict]) -> Dict[str, object]:
    text = " ".join((raw_text or "").split())
    chars = [char for char in text if not char.isspace()]

    confidences = [float(box.get("conf", 0)) for box in boxes if float(box.get("conf", 0)) >= 0]
    avg_confidence = round(sum(confidences) / len(confidences), 2) if confidences else 0.0

    letters_digits = sum(1 for char in chars if char.isalnum())
    readable_ratio = round(letters_digits / max(len(chars), 1), 3)

    useful_tokens = len([token for token in text.split() if len(token) >= 2])
    status = "good"

    if avg_confidence < 45 or readable_ratio < 0.55 or useful_tokens < 4:
        status = "poor"
    elif avg_confidence < 68 or readable_ratio < 0.70:
        status = "fair"

    return {
        "status": status,
        "avg_confidence": avg_confidence,
        "readable_ratio": readable_ratio,
        "useful_tokens": useful_tokens,
    }
