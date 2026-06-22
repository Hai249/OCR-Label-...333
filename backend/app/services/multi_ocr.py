import re
import os
import importlib.util
from importlib import import_module
from typing import Any, TypeAlias, cast

from PIL import Image
import pytesseract

from app.services.ocr_engine import run_ocr
from app.services.text_cleanner import clean_ocr_text


OCRLine: TypeAlias = dict[str, Any]
OCRCandidate: TypeAlias = dict[str, Any]
OCRResult: TypeAlias = dict[str, Any]

_PADDLE_OCR: Any | None = None


def run_multi_ocr(
    original_path: str,
    preprocessed_path: str,
    enhanced_path: str | None = None,
    white_text_path: str | None = None,
) -> OCRResult:
    candidates: list[OCRCandidate] = []
    enabled_variants = {
        item.strip()
        for item in os.getenv("OCR_VARIANTS", "original,enhanced").split(",")
        if item.strip()
    }
    source_paths = []
    if "original" in enabled_variants:
        source_paths.append(("original", original_path))
    if "preprocessed" in enabled_variants:
        source_paths.append(("preprocessed", preprocessed_path))
    if "enhanced" in enabled_variants and enhanced_path:
        source_paths.append(("enhanced", enhanced_path))
    if "white_text" in enabled_variants and white_text_path:
        source_paths.append(("white_text", white_text_path))

    for image_source, path in source_paths:
        text, boxes = run_ocr(path)
        text = clean_ocr_text(text)
        candidates.append(
            {
                "engine": "tesseract",
                "image_source": image_source,
                "text": text,
                "boxes": boxes,
                "lines": _lines_from_tesseract_boxes(boxes, image_source),
            }
        )

    if os.getenv("ENABLE_PADDLEOCR", "false").lower() == "true":
        text_regions: list[OCRLine] = []
        for image_source, path in (("original", original_path),):
            paddle_lines = _run_paddleocr(path, image_source)
            if paddle_lines:
                text_regions.extend({"image_source": image_source, **line} for line in paddle_lines)
                candidates.append(
                    {
                        "engine": "paddleocr",
                        "image_source": image_source,
                        "text": "\n".join(line["text"] for line in paddle_lines),
                        "boxes": _boxes_from_lines(paddle_lines),
                        "lines": paddle_lines,
                    }
                )

        crop_lines = _ocr_text_regions(original_path, text_regions)
        if crop_lines:
            candidates.append(
                {
                    "engine": "tesseract_crop",
                    "image_source": "original",
                    "text": "\n".join(line["text"] for line in crop_lines),
                    "boxes": _boxes_from_lines(crop_lines),
                    "lines": crop_lines,
                }
            )

    best_candidate = max(candidates, key=_candidate_score) if candidates else None
    primary_lines = best_candidate["lines"] if best_candidate else []
    primary_text = "\n".join(line["text"] for line in primary_lines)
    if best_candidate and not primary_text.strip():
        primary_text = str(best_candidate.get("text") or "")

    return {
        "text": clean_ocr_text(primary_text),
        "boxes": _boxes_from_lines(primary_lines),
        "lines": primary_lines,
        "engines": sorted({candidate["engine"] for candidate in candidates}),
        "best_source": (
            f"{best_candidate['engine']}:{best_candidate['image_source']}"
            if best_candidate
            else "unknown"
        ),
    }


def _ocr_text_regions(image_path: str, regions: list[OCRLine]) -> list[OCRLine]:
    if not regions:
        return []

    image = Image.open(image_path)
    image_width, image_height = image.size
    selected = _select_regions_for_crop(regions, image_width, image_height)
    lines: list[OCRLine] = []

    for region in selected:
        x1 = max(int(region.get("x", 0)) - 8, 0)
        y1 = max(int(region.get("y", 0)) - 6, 0)
        x2 = min(x1 + int(region.get("w", 0)) + 16, image_width)
        y2 = min(y1 + int(region.get("h", 0)) + 12, image_height)
        if x2 <= x1 or y2 <= y1:
            continue

        crop = image.crop((x1, y1, x2, y2))
        scale = 2 if crop.width < 900 else 1
        if scale > 1:
            crop = crop.resize((crop.width * scale, crop.height * scale), Image.Resampling.LANCZOS)

        config = "--oem 3 --psm 7 -c preserve_interword_spaces=1"
        text = pytesseract.image_to_string(crop, lang=os.getenv("TESSERACT_LANG", "vie+eng"), config=config)
        text = re.sub(r"\s+", " ", text).strip()
        if not _looks_useful(text):
            continue

        lines.append(
            {
                "text": text,
                "x": x1,
                "y": y1,
                "w": x2 - x1,
                "h": y2 - y1,
                "conf": 60.0,
                "source": "tesseract_crop:psm7",
            }
        )

    return sorted(lines, key=lambda item: (item["y"], item["x"]))


def _select_regions_for_crop(regions: list[OCRLine], image_width: int, image_height: int) -> list[OCRLine]:
    selected: list[OCRLine] = []
    for region in sorted(regions, key=lambda item: -float(item.get("conf") or 0)):
        width = int(region.get("w") or 0)
        height = int(region.get("h") or 0)
        if width < 24 or height < 8:
            continue
        if width > image_width * 0.85 or height > image_height * 0.18:
            continue
        selected.append(region)
        if len(selected) >= 40:
            break
    return selected


def build_ocr_transcript(ocr_lines: list[OCRLine], max_chars: int = 12000) -> str:
    transcript_lines: list[str] = []

    for index, line in enumerate(ocr_lines, start=1):
        text = line.get("text", "").strip()
        if not text:
            continue
        source = line.get("source", "ocr")
        confidence = line.get("conf", 0)
        transcript_lines.append(f"[{index:03d}] ({source}, {confidence:.0f}) {text}")

    return "\n".join(transcript_lines)[:max_chars]


def _lines_from_tesseract_boxes(boxes: list[dict[str, Any]], image_source: str) -> list[OCRLine]:
    rows: dict[int, list[dict[str, Any]]] = {}

    for box in boxes:
        text = str(box.get("text") or "").strip()
        if not text:
            continue
        y = int(box.get("y") or 0)
        h = max(int(box.get("h") or 1), 1)
        row_key = round(y / max(h * 0.75, 12))
        rows.setdefault(row_key, []).append(box)

    lines: list[OCRLine] = []
    for row_boxes in rows.values():
        row_boxes.sort(key=lambda item: int(item.get("x") or 0))
        text = " ".join(str(item.get("text") or "").strip() for item in row_boxes).strip()
        if not _looks_useful(text):
            continue

        x1 = min(int(item.get("x") or 0) for item in row_boxes)
        y1 = min(int(item.get("y") or 0) for item in row_boxes)
        x2 = max(int(item.get("x") or 0) + int(item.get("w") or 0) for item in row_boxes)
        y2 = max(int(item.get("y") or 0) + int(item.get("h") or 0) for item in row_boxes)
        confidences = [float(item.get("conf") or 0) for item in row_boxes if float(item.get("conf") or 0) >= 0]
        conf = sum(confidences) / len(confidences) if confidences else 0.0

        lines.append(
            {
                "text": text,
                "x": x1,
                "y": y1,
                "w": x2 - x1,
                "h": y2 - y1,
                "conf": conf,
                "source": f"tesseract:{image_source}",
            }
        )

    return sorted(lines, key=lambda item: (item["y"], item["x"]))


def _run_paddleocr(image_path: str, image_source: str) -> list[OCRLine]:
    os.environ.setdefault("FLAGS_enable_pir_api", "0")
    os.environ.setdefault("FLAGS_use_onednn", "0")

    if importlib.util.find_spec("paddleocr") is None:
        return []

    try:
        ocr = _get_paddleocr()
        if hasattr(ocr, "predict"):
            result = ocr.predict(image_path)
            return _parse_paddleocr_v3_result(result, image_source)
        result = ocr.ocr(image_path, cls=True)
    except Exception:
        return []

    lines: list[OCRLine] = []
    for page in result or []:
        for item in page or []:
            try:
                points, payload = item
                text, confidence = payload
                xs = [int(point[0]) for point in points]
                ys = [int(point[1]) for point in points]
            except Exception:
                continue

            text = str(text or "").strip()
            if not _looks_useful(text):
                continue

            x1, x2 = min(xs), max(xs)
            y1, y2 = min(ys), max(ys)
            lines.append(
                {
                    "text": text,
                    "x": x1,
                    "y": y1,
                    "w": x2 - x1,
                    "h": y2 - y1,
                    "conf": float(confidence) * 100,
                    "source": f"paddleocr:{image_source}",
                }
            )

    return sorted(lines, key=lambda item: (item["y"], item["x"]))


def _parse_paddleocr_v3_result(result: Any, image_source: str) -> list[OCRLine]:
    lines: list[OCRLine] = []

    for page in result or []:
        try:
            texts = page["rec_texts"]
            scores = page["rec_scores"]
            boxes = page["rec_boxes"]
        except Exception:
            continue

        for text, score, box in zip(texts, scores, boxes):
            text = str(text or "").strip()
            if not _looks_useful(text):
                continue

            try:
                x1, y1, x2, y2 = [int(value) for value in box.tolist()]
            except Exception:
                continue

            lines.append(
                {
                    "text": text,
                    "x": x1,
                    "y": y1,
                    "w": max(x2 - x1, 0),
                    "h": max(y2 - y1, 0),
                    "conf": float(score) * 100,
                    "source": f"paddleocr:{image_source}",
                }
            )

    return sorted(lines, key=lambda item: (item["y"], item["x"]))


def _get_paddleocr() -> Any:
    global _PADDLE_OCR
    if _PADDLE_OCR is not None:
        return cast(Any, _PADDLE_OCR)

    paddleocr_module = import_module("paddleocr")
    paddle_ocr_class = cast(Any, getattr(paddleocr_module, "PaddleOCR"))

    try:
        _PADDLE_OCR = paddle_ocr_class(use_textline_orientation=True, lang="vi")
    except TypeError:
        _PADDLE_OCR = paddle_ocr_class(use_angle_cls=True, lang="vi")
    return cast(Any, _PADDLE_OCR)


def _merge_lines(lines: list[OCRLine]) -> list[OCRLine]:
    merged: list[OCRLine] = []
    seen_keys: set[str] = set()

    for line in sorted(lines, key=lambda item: (-float(item.get("conf") or 0), item.get("y", 0), item.get("x", 0))):
        text = str(line.get("text") or "").strip()
        key = _normalize_for_merge(text)
        if not key or key in seen_keys:
            continue
        seen_keys.add(key)
        merged.append(line)

    return sorted(merged, key=lambda item: (item.get("y", 0), item.get("x", 0)))


def _normalize_for_merge(value: str) -> str:
    value = value.lower()
    value = re.sub(r"\W+", "", value, flags=re.UNICODE)
    return value[:120]


def _looks_useful(value: str) -> bool:
    compact = re.sub(r"\s+", "", value or "")
    if len(compact) < 3:
        return False
    readable = sum(1 for char in compact if char.isalnum()) / max(len(compact), 1)
    return readable >= 0.45


def _boxes_from_lines(lines: list[OCRLine]) -> list[dict[str, Any]]:
    return [
        {
            "text": line["text"],
            "x": int(line.get("x") or 0),
            "y": int(line.get("y") or 0),
            "w": int(line.get("w") or 0),
            "h": int(line.get("h") or 0),
            "conf": float(line.get("conf") or 0),
        }
        for line in lines
    ]


def _candidate_score(candidate: OCRCandidate) -> float:
    text = " ".join(str(candidate.get("text") or "").split())
    lines = candidate.get("lines") or []
    confidences = [float(line.get("conf") or 0) for line in lines]
    avg_conf = sum(confidences) / len(confidences) if confidences else 0.0
    useful_tokens = len([token for token in text.split() if len(token) >= 2])
    heading_hits = sum(
        1
        for pattern in (
            r"c.ng d.ng|cong dung",
            r"thanh phan",
            r"bao quan",
            r"canh bao|thong tin",
            r"xuat x.|xuat xu",
            r"nsx|hsd",
        )
        if re.search(pattern, text.lower())
    )
    engine_bonus = 10 if candidate.get("engine") == "paddleocr" else 0
    return avg_conf + min(useful_tokens, 500) * 0.02 + heading_hits * 3 + engine_bonus
