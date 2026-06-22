from __future__ import annotations

import argparse
import csv
import os
import shutil
import sys
import uuid
from pathlib import Path
from typing import Iterable


PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_ROOT = PROJECT_ROOT / "backend"

if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

# This script is for search indexing only. Never spend Gemini quota here.
os.environ["ENABLE_GEMINI_LABELER"] = "false"
os.environ["ENABLE_GEMINI_EMBEDDING"] = "false"
os.environ.setdefault("OCR_VARIANTS", "original")

from app.models.database import OCRRecord, SessionLocal, create_tables  # noqa: E402
from app.schemas.product_label import LabelField  # noqa: E402
from app.services.barcode_reader import read_barcodes  # noqa: E402
from app.services.extractor import extract_fields  # noqa: E402
from app.services.image_preprocess import create_preprocess_variants  # noqa: E402
from app.services.label_merger import merge_rule_and_gemini_fields  # noqa: E402
from app.services.label_text import build_printable_label_text  # noqa: E402
from app.services.multi_ocr import run_multi_ocr  # noqa: E402
from app.services.ocr_quality import evaluate_ocr_quality  # noqa: E402
from app.services.search_text_builder import build_searchable_text  # noqa: E402
from app.services.search_service import normalize_text  # noqa: E402


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".bmp"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Index datasets/raw images into the OCR database using local OCR only.",
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=PROJECT_ROOT / "datasets" / "raw",
        help="Directory containing raw product images.",
    )
    parser.add_argument(
        "--storage-dir",
        type=Path,
        default=BACKEND_ROOT / "storage",
        help="Backend storage directory used by the web app.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="Maximum number of new images to index. 0 means no limit.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-index images even if their original filename already exists in DB.",
    )
    parser.add_argument(
        "--preprocess",
        action="store_true",
        help="Create enhanced/preprocessed variants before OCR. Slower, sometimes better.",
    )
    parser.add_argument(
        "--metadata",
        type=Path,
        default=PROJECT_ROOT / "datasets" / "metadata" / "products.csv",
        help="Optional product metadata CSV with filename, display_name, brand, product_type, category, keywords.",
    )
    return parser.parse_args()


def iter_images(raw_dir: Path) -> Iterable[Path]:
    for path in sorted(raw_dir.rglob("*")):
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS:
            yield path


def make_file_id(source_path: Path, raw_dir: Path) -> str:
    relative = source_path.relative_to(raw_dir).as_posix()
    stat = source_path.stat()
    fingerprint = f"{relative}:{stat.st_size}:{stat.st_mtime_ns}"
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"ocr-label-local-index:{fingerprint}"))


def copy_original(source_path: Path, storage_dir: Path, file_id: str) -> Path:
    original_dir = storage_dir / "originals"
    original_dir.mkdir(parents=True, exist_ok=True)
    target_path = original_dir / f"{file_id}{source_path.suffix.lower()}"
    if not target_path.exists():
        shutil.copy2(source_path, target_path)
    return target_path


def build_index_searchable_text(
    raw_text: str,
    field_details: dict[str, LabelField],
    source_path: Path,
    raw_dir: Path,
    metadata: dict[str, str] | None = None,
) -> str:
    relative = source_path.relative_to(raw_dir).as_posix()
    filename_text = source_path.stem.replace("_", " ").replace("-", " ")
    filename_keywords = normalize_text(source_path.stem)
    parts = [
        f"filename: {source_path.name}",
        f"relative_path: {relative}",
        f"filename_keywords: {filename_text}",
        f"filename_keywords_normalized: {filename_keywords}",
        f"product_name_from_filename: {build_product_name_from_filename(source_path)}",
    ]
    if metadata:
        for key in ["display_name", "brand", "product_type", "category", "keywords"]:
            value = (metadata.get(key) or "").strip()
            if value:
                parts.append(f"{key}: {value}")
    searchable = build_searchable_text(raw_text, field_details)
    if searchable:
        parts.append(searchable)
    return "\n".join(parts)


def build_product_name_from_filename(source_path: Path) -> str:
    name = normalize_text(source_path.stem)
    name = " ".join(token for token in name.split() if not token.isdigit())
    return name or source_path.stem


def existing_original_filenames(db) -> set[str]:
    rows = db.query(OCRRecord.original_filename).filter(OCRRecord.original_filename.isnot(None)).all()
    return {str(row[0]) for row in rows if row[0]}


def load_metadata(metadata_path: Path) -> dict[str, dict[str, str]]:
    if not metadata_path.is_file():
        return {}

    with metadata_path.open("r", encoding="utf-8-sig", newline="") as csv_file:
        rows = csv.DictReader(csv_file)
        return {
            (row.get("filename") or "").strip(): {
                key: (value or "").strip()
                for key, value in row.items()
                if key
            }
            for row in rows
            if (row.get("filename") or "").strip()
        }


def metadata_field(value: str, source: str) -> LabelField:
    return LabelField(
        value=value,
        source_text=source,
        confidence=1.0,
        need_review=False,
        source="metadata",
    )


def index_one_image(
    source_path: Path,
    raw_dir: Path,
    storage_dir: Path,
    use_preprocess: bool,
    metadata_map: dict[str, dict[str, str]],
) -> OCRRecord:
    file_id = make_file_id(source_path, raw_dir)
    original_path = copy_original(source_path, storage_dir, file_id)

    preprocessed_path = str(original_path)
    enhanced_path = None
    white_text_path = None

    if use_preprocess:
        preprocess_prefix = storage_dir / "preprocessed" / file_id
        preprocess_paths = create_preprocess_variants(str(original_path), str(preprocess_prefix))
        preprocessed_path = preprocess_paths.get("preprocessed") or str(original_path)
        enhanced_path = preprocess_paths.get("enhanced")
        white_text_path = preprocess_paths.get("white_text")

    multi_ocr = run_multi_ocr(
        original_path=str(original_path),
        preprocessed_path=preprocessed_path,
        enhanced_path=enhanced_path,
        white_text_path=white_text_path,
    )

    raw_text = multi_ocr["text"]
    boxes = multi_ocr["boxes"]
    lines = multi_ocr["lines"]

    barcode_paths = [str(original_path)]
    if enhanced_path:
        barcode_paths.append(enhanced_path)
    barcodes = read_barcodes(barcode_paths, raw_text)

    rule_fields = extract_fields(raw_text)
    if barcodes and not rule_fields.get("barcode"):
        rule_fields["barcode"] = barcodes[0]["value"]

    field_details = merge_rule_and_gemini_fields(rule_fields, {})
    metadata = metadata_map.get(source_path.name, {})
    display_name = metadata.get("display_name") or build_product_name_from_filename(source_path)
    field_details["product_name"] = metadata_field(display_name, source_path.name)
    for field_key, metadata_key in [
        ("brand", "brand"),
        ("product_type", "product_type"),
        ("category", "category"),
        ("keywords", "keywords"),
    ]:
        value = metadata.get(metadata_key)
        if value:
            field_details[field_key] = metadata_field(value, source_path.name)
    quality = evaluate_ocr_quality(raw_text, boxes)
    confidence = min(max(float(quality.get("avg_confidence") or 0) / 100, 0), 1)
    searchable_text = build_index_searchable_text(raw_text, field_details, source_path, raw_dir, metadata)

    return OCRRecord(
        file_id=file_id,
        original_filename=source_path.name,
        original_path=str(original_path),
        preprocessed_path=preprocessed_path,
        raw_text=raw_text,
        label_text=build_printable_label_text(raw_text),
        bounding_boxes_json=boxes,
        ocr_lines_json=lines,
        fields_json={key: value.model_dump() for key, value in field_details.items()},
        confidence_score=confidence,
        status="indexed",
        searchable_text=searchable_text,
        embedding_json=[],
    )


def main() -> int:
    args = parse_args()
    raw_dir = args.raw_dir.resolve()
    storage_dir = args.storage_dir.resolve()

    if not raw_dir.is_dir():
        print(f"Raw directory does not exist: {raw_dir}")
        return 1

    create_tables()
    db = SessionLocal()

    total_seen = 0
    indexed = 0
    skipped = 0
    failed = 0
    existing_names = existing_original_filenames(db) if not args.force else set()
    metadata_map = load_metadata(args.metadata)

    try:
        for source_path in iter_images(raw_dir):
            total_seen += 1
            if args.limit and indexed >= args.limit:
                break

            if not args.force and source_path.name in existing_names:
                skipped += 1
                continue

            try:
                record = index_one_image(source_path, raw_dir, storage_dir, args.preprocess, metadata_map)
                if args.force:
                    db.merge(record)
                else:
                    db.add(record)
                db.commit()
                indexed += 1
                existing_names.add(source_path.name)
                print(f"[OK] {indexed} indexed: {source_path.name}")
            except Exception as error:
                db.rollback()
                failed += 1
                print(f"[ERR] {source_path.name}: {type(error).__name__}: {error}")

    finally:
        db.close()

    print("")
    print("Batch local OCR indexing finished")
    print(f"Seen: {total_seen}")
    print(f"Indexed: {indexed}")
    print(f"Skipped existing: {skipped}")
    print(f"Failed: {failed}")
    print(f"Metadata rows: {len(metadata_map)}")
    print("Gemini: disabled")
    return 0 if failed == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
