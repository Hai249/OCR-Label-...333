import sys
import os
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"

sys.path.insert(0, str(BACKEND_DIR))

from app.services.image_preprocess import preprocess_image
from app.services.ocr_engine import run_ocr
from app.services.text_cleanner import clean_ocr_text
from app.services.extractor import extract_fields
from app.services.gemini_labeler import auto_label_with_gemini
from app.services.label_validator import validate_gemini_labels
from app.services.label_merger import merge_rule_and_gemini_fields
from app.services.confidence import calculate_final_confidence, decide_status


ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "datasets" / "raw"
PREP_DIR = ROOT / "datasets" / "preprocessed"
AUTO_DIR = ROOT / "datasets" / "auto_labels"
REVIEW_DIR = ROOT / "datasets" / "review_queue"

PREP_DIR.mkdir(parents=True, exist_ok=True)
AUTO_DIR.mkdir(parents=True, exist_ok=True)
REVIEW_DIR.mkdir(parents=True, exist_ok=True)


def auto_label_image(image_path: Path):
    file_id = image_path.stem
    prep_path = PREP_DIR / f"{file_id}.png"

    preprocess_image(str(image_path), str(prep_path))

    raw_text, boxes = run_ocr(str(prep_path))
    raw_text = clean_ocr_text(raw_text)

    rule_fields = extract_fields(raw_text)

    gemini_fields = auto_label_with_gemini(raw_text)
    gemini_fields = validate_gemini_labels(gemini_fields, raw_text)

    field_details = merge_rule_and_gemini_fields(rule_fields, gemini_fields)

    confidence = calculate_final_confidence(field_details, raw_text)
    status = decide_status(field_details, confidence)

    output = {
        "image": image_path.name,
        "file_id": file_id,
        "raw_text": raw_text,
        "bounding_boxes": boxes,
        "fields": {k: v.model_dump() for k, v in field_details.items()},
        "confidence_score": confidence,
        "status": status,
    }

    if status == "auto_approved":
        out_path = AUTO_DIR / f"{file_id}.auto.json"
    else:
        out_path = REVIEW_DIR / f"{file_id}.review.json"

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"✅ {image_path.name} → {status} → {out_path}")


def main():
    images = []
    for ext in ["*.jpg", "*.jpeg", "*.png", "*.webp", "*.tiff"]:
        images.extend(RAW_DIR.glob(ext))

    if not images:
        print("Không có ảnh trong datasets/raw")
        return

    for image_path in images:
        try:
            auto_label_image(image_path)
        except Exception as e:
            print(f"❌ Lỗi {image_path.name}: {e}")


if __name__ == "__main__":
    main()