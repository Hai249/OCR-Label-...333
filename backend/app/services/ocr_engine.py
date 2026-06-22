import os
import re
import shutil
from typing import Tuple, List
from PIL import Image
import pytesseract
from pytesseract import TesseractError

DEFAULT_TESSERACT_CMD = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
CUSTOM_TESSERACT_CMD = os.getenv("TESSERACT_CMD")

if CUSTOM_TESSERACT_CMD:
    pytesseract.pytesseract.tesseract_cmd = CUSTOM_TESSERACT_CMD
elif shutil.which("tesseract"):
    pytesseract.pytesseract.tesseract_cmd = shutil.which("tesseract")
elif os.path.exists(DEFAULT_TESSERACT_CMD):
    pytesseract.pytesseract.tesseract_cmd = DEFAULT_TESSERACT_CMD

LANG = os.getenv("TESSERACT_LANG", "vie+eng")


def _get_configs() -> list[str]:
    value = os.getenv("TESSERACT_CONFIGS")
    if value:
        configs = [item.strip() for item in value.split("|") if item.strip()]
        if configs:
            return configs

    return [
        "--oem 3 --psm 6 -c preserve_interword_spaces=1",
        "--oem 3 --psm 11 -c preserve_interword_spaces=1",
    ]


def run_ocr(image_path: str) -> Tuple[str, List[dict]]:
    """
    Chạy OCR bằng Tesseract.
    Trả về:
    - raw_text
    - bounding boxes từng token
    """
    img = Image.open(image_path)

    best_text = ""
    best_boxes: List[dict] = []
    best_score = -1.0

    for config in _get_configs():
        raw_text = pytesseract.image_to_string(
            img,
            lang=LANG,
            config=config,
        )
        boxes = _get_bounding_boxes(img, config)
        score = _score_ocr(raw_text, boxes)

        if score > best_score:
            best_text = raw_text
            best_boxes = boxes
            best_score = score

    return best_text.strip(), best_boxes


def _get_bounding_boxes(img: Image.Image, config: str) -> List[dict]:
    data = pytesseract.image_to_data(
        img,
        lang=LANG,
        config=config,
        output_type=pytesseract.Output.DICT,
    )

    boxes = []

    for i, text in enumerate(data["text"]):
        text = text.strip()
        if not text:
            continue

        try:
            conf = float(data["conf"][i])
        except Exception:
            conf = 0.0

        boxes.append(
            {
                "text": text,
                "x": int(data["left"][i]),
                "y": int(data["top"][i]),
                "w": int(data["width"][i]),
                "h": int(data["height"][i]),
                "conf": conf,
            }
        )

    return boxes


def _score_ocr(text: str, boxes: List[dict]) -> float:
    cleaned = " ".join((text or "").split())
    if not cleaned:
        return 0.0

    confidences = [box["conf"] for box in boxes if box.get("conf", -1) >= 0]
    avg_conf = (sum(confidences) / len(confidences)) if confidences else 0.0

    chars = [char for char in cleaned if not char.isspace()]
    letters = sum(1 for char in chars if char.isalpha())
    digits = sum(1 for char in chars if char.isdigit())
    symbols = sum(1 for char in chars if not char.isalnum() and char not in "/-.,:%()")
    readable_ratio = (letters + digits) / max(len(chars), 1)
    symbol_penalty = symbols / max(len(chars), 1)

    useful_tokens = len([token for token in re.split(r"\s+", cleaned) if len(token) >= 2])

    return (avg_conf / 100.0) * 0.55 + readable_ratio * 0.35 + min(useful_tokens / 80, 1.0) * 0.10 - symbol_penalty * 0.35
