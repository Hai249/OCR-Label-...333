import re
from typing import Any, Dict, List


def read_barcodes(image_paths: List[str], ocr_text: str = "") -> List[Dict[str, Any]]:
    barcodes: List[Dict[str, Any]] = []

    for path in image_paths:
        barcodes.extend(_read_with_pyzbar(path))

    for value in re.findall(r"\b\d{8,14}\b", ocr_text or ""):
        barcodes.append({"value": value, "type": "ocr_regex", "source": "ocr_text", "confidence": 0.55})

    return _dedupe_barcodes(barcodes)


def _read_with_pyzbar(image_path: str) -> List[Dict[str, Any]]:
    try:
        from PIL import Image
        from pyzbar.pyzbar import decode
    except Exception:
        return []

    try:
        image = Image.open(image_path)
        decoded = decode(image)
    except Exception:
        return []

    results = []
    for item in decoded:
        try:
            value = item.data.decode("utf-8").strip()
        except Exception:
            value = str(item.data or "").strip()

        if not value:
            continue

        results.append(
            {
                "value": value,
                "type": item.type,
                "source": "pyzbar",
                "confidence": 0.95,
            }
        )

    return results


def _dedupe_barcodes(barcodes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    by_value: Dict[str, Dict[str, Any]] = {}

    for barcode in barcodes:
        value = str(barcode.get("value") or "").strip()
        if not value:
            continue
        current = by_value.get(value)
        if not current or float(barcode.get("confidence") or 0) > float(current.get("confidence") or 0):
            by_value[value] = barcode

    return sorted(by_value.values(), key=lambda item: -float(item.get("confidence") or 0))
