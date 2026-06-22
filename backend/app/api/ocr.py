import os
import uuid
import shutil
from pathlib import Path

from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends
from sqlalchemy.orm import Session

from app.models.database import get_db, OCRRecord
from app.schemas.product_label import OCRResult, OCRResponse

from app.services.image_preprocess import create_preprocess_variants
from app.services.ocr_quality import evaluate_ocr_quality
from app.services.extractor import extract_fields
from app.services.label_text import build_printable_label_text
from app.services.multi_ocr import build_ocr_transcript, run_multi_ocr
from app.services.barcode_reader import read_barcodes
from app.services.gemini_labeler import (
    auto_label_image_with_gemini,
    auto_label_multioocr_with_gemini,
    auto_label_with_gemini,
    is_gemini_available,
    transcribe_label_image_with_gemini,
)
from app.services.label_validator import validate_gemini_labels
from app.services.label_merger import clean_field_value, merge_rule_and_gemini_fields, to_simple_fields
from app.services.confidence import calculate_final_confidence, decide_status
from app.services.search_text_builder import build_searchable_text
from app.services.embedding_service import create_embedding


router = APIRouter()

BACKEND_ROOT = Path(__file__).resolve().parents[2]
STORAGE_PATH = os.getenv("STORAGE_PATH", str(BACKEND_ROOT / "storage"))


def build_image_url(path: str | None) -> str | None:
    if not path:
        return None
    filename = os.path.basename(path)
    return f"/storage/originals/{filename}" if filename else None


def sanitize_saved_field_details(fields: dict) -> dict:
    sanitized = {}

    for key, value in (fields or {}).items():
        if isinstance(value, dict):
            clean_value = clean_field_value(key, value.get("value"))
            if clean_value:
                item = dict(value)
                item["value"] = clean_value
                sanitized[key] = item
        else:
            clean_value = clean_field_value(key, value)
            if clean_value:
                sanitized[key] = {"value": clean_value}

    return sanitized


def _validate_image(file: UploadFile):
    allowed = {"image/jpeg", "image/png", "image/webp", "image/tiff"}

    if file.content_type not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Định dạng không hỗ trợ: {file.content_type}",
        )


@router.post("/upload", response_model=OCRResponse)
async def upload_and_ocr(
    file: UploadFile = File(...),
    gemini_api_key: str | None = Form(None),
    db: Session = Depends(get_db),
):
    _validate_image(file)

    file_id = str(uuid.uuid4())
    ext = file.filename.split(".")[-1].lower()

    orig_path = os.path.join(STORAGE_PATH, "originals", f"{file_id}.{ext}")
    prep_path = os.path.join(STORAGE_PATH, "preprocessed", f"{file_id}.png")
    preprocess_prefix = os.path.join(STORAGE_PATH, "preprocessed", file_id)

    os.makedirs(os.path.dirname(orig_path), exist_ok=True)
    os.makedirs(os.path.dirname(prep_path), exist_ok=True)

    with open(orig_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    # 1. Gemini Vision reads the image first. This becomes the primary text
    # for Vietnamese labels when available; OCR engines remain fallback/context.
    gemini_available = is_gemini_available(gemini_api_key)
    visual_transcript = transcribe_label_image_with_gemini(orig_path, "", gemini_api_key)

    # 2. Preprocess
    preprocess_paths = create_preprocess_variants(orig_path, preprocess_prefix)
    prep_path = preprocess_paths.get("preprocessed") or orig_path
    enhanced_path = preprocess_paths.get("enhanced")
    white_text_path = preprocess_paths.get("white_text")

    # 3. Multi-engine OCR
    multi_ocr = run_multi_ocr(orig_path, prep_path, enhanced_path, white_text_path)
    raw_text = multi_ocr["text"]
    boxes = multi_ocr["boxes"]
    ocr_lines = multi_ocr["lines"]
    label_text = visual_transcript or build_printable_label_text(raw_text)
    ocr_quality = evaluate_ocr_quality(raw_text, boxes)
    ocr_quality["source"] = multi_ocr["best_source"]
    ocr_quality["engines"] = multi_ocr["engines"]
    ocr_quality["gemini_vision"] = bool(visual_transcript)
    ocr_quality["gemini_available"] = gemini_available
    ocr_quality["gemini_transcript_chars"] = len(visual_transcript or "")
    ocr_transcript = build_ocr_transcript(ocr_lines)
    if not visual_transcript:
        clean_transcript = transcribe_label_image_with_gemini(orig_path, ocr_transcript, gemini_api_key)
    else:
        clean_transcript = ""
    if clean_transcript:
        label_text = clean_transcript
    extraction_text = label_text if label_text and label_text != raw_text else raw_text

    combined_transcript = _build_combined_transcript(
        visual_text=label_text if label_text != raw_text else "",
        ocr_transcript=ocr_transcript,
        raw_text=raw_text,
    )

    # 4. Barcode reader uses a dedicated decoder before regex fallback.
    barcode_paths = [path for path in [orig_path, enhanced_path, prep_path, white_text_path] if path]
    barcodes = read_barcodes(barcode_paths, extraction_text)

    # 5. Regex/rule extractor
    rule_fields = extract_fields(extraction_text)
    if barcodes and not rule_fields.get("barcode"):
        rule_fields["barcode"] = barcodes[0]["value"]

    # 6. Gemini auto-label. Prefer Gemini transcript + image, then fall back.
    gemini_fields = auto_label_multioocr_with_gemini(combined_transcript, orig_path, gemini_api_key)
    if not gemini_fields:
        gemini_fields = auto_label_image_with_gemini(orig_path, extraction_text, gemini_api_key)
    if not gemini_fields:
        gemini_fields = auto_label_with_gemini(extraction_text, gemini_api_key)

    # 7. Validate Gemini output
    gemini_fields = validate_gemini_labels(gemini_fields, extraction_text)

    # 8. Merge rule + Gemini
    field_details = merge_rule_and_gemini_fields(
        rule_fields=rule_fields,
        gemini_fields=gemini_fields,
    )

    simple_fields = to_simple_fields(field_details)

    # 9. Confidence + status
    confidence = calculate_final_confidence(field_details, extraction_text)
    status = decide_status(field_details, confidence)

    # 10. Searchable text + embedding
    searchable_text = build_searchable_text(extraction_text, field_details)
    embedding = create_embedding(searchable_text)

    # 11. Save DB
    record = OCRRecord(
        file_id=file_id,
        original_filename=file.filename,
        original_path=orig_path,
        preprocessed_path=prep_path,
        raw_text=raw_text,
        label_text=label_text,
        bounding_boxes_json=boxes,
        ocr_lines_json=ocr_lines,
        fields_json={k: v.model_dump() for k, v in field_details.items()},
        confidence_score=confidence,
        status=status,
        searchable_text=searchable_text,
        embedding_json=embedding,
    )

    db.add(record)
    db.commit()

    result = OCRResult(
        file_id=file_id,
        raw_text=raw_text,
        label_text=label_text,
        bounding_boxes=boxes,
        ocr_lines=ocr_lines,
        fields=simple_fields,
        field_details=field_details,
        confidence_score=confidence,
        status=status,
        ocr_quality=ocr_quality,
    )

    return OCRResponse(success=True, data=result)


@router.post("/analyze/{file_id}", response_model=OCRResponse)
async def analyze_existing_image(
    file_id: str,
    gemini_api_key: str | None = Form(None),
    db: Session = Depends(get_db),
):
    record = db.query(OCRRecord).filter(OCRRecord.file_id == file_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Không tìm thấy ảnh trong kho dữ liệu")

    orig_path = record.original_path
    if not orig_path or not os.path.exists(orig_path):
        raise HTTPException(status_code=404, detail="Không tìm thấy file ảnh gốc để phân tích")

    preprocess_prefix = os.path.join(STORAGE_PATH, "preprocessed", file_id)

    # 1. Gemini Vision is intentionally called only here for indexed images.
    gemini_available = is_gemini_available(gemini_api_key)
    visual_transcript = transcribe_label_image_with_gemini(orig_path, "", gemini_api_key)

    # 2. Local OCR still runs as fallback/reference.
    preprocess_paths = create_preprocess_variants(orig_path, preprocess_prefix)
    prep_path = preprocess_paths.get("preprocessed") or orig_path
    enhanced_path = preprocess_paths.get("enhanced")
    white_text_path = preprocess_paths.get("white_text")

    multi_ocr = run_multi_ocr(orig_path, prep_path, enhanced_path, white_text_path)
    raw_text = multi_ocr["text"]
    boxes = multi_ocr["boxes"]
    ocr_lines = multi_ocr["lines"]
    label_text = visual_transcript or build_printable_label_text(raw_text)
    ocr_quality = evaluate_ocr_quality(raw_text, boxes)
    ocr_quality["source"] = multi_ocr["best_source"]
    ocr_quality["engines"] = multi_ocr["engines"]
    ocr_quality["gemini_vision"] = bool(visual_transcript)
    ocr_quality["gemini_available"] = gemini_available
    ocr_quality["gemini_transcript_chars"] = len(visual_transcript or "")

    ocr_transcript = build_ocr_transcript(ocr_lines)
    if not visual_transcript:
        clean_transcript = transcribe_label_image_with_gemini(orig_path, ocr_transcript, gemini_api_key)
    else:
        clean_transcript = ""
    if clean_transcript:
        label_text = clean_transcript
    extraction_text = label_text if label_text and label_text != raw_text else raw_text

    combined_transcript = _build_combined_transcript(
        visual_text=label_text if label_text != raw_text else "",
        ocr_transcript=ocr_transcript,
        raw_text=raw_text,
    )

    barcode_paths = [path for path in [orig_path, enhanced_path, prep_path, white_text_path] if path]
    barcodes = read_barcodes(barcode_paths, extraction_text)

    rule_fields = extract_fields(extraction_text)
    if barcodes and not rule_fields.get("barcode"):
        rule_fields["barcode"] = barcodes[0]["value"]

    gemini_fields = auto_label_multioocr_with_gemini(combined_transcript, orig_path, gemini_api_key)
    if not gemini_fields:
        gemini_fields = auto_label_image_with_gemini(orig_path, extraction_text, gemini_api_key)
    if not gemini_fields:
        gemini_fields = auto_label_with_gemini(extraction_text, gemini_api_key)

    gemini_fields = validate_gemini_labels(gemini_fields, extraction_text)
    field_details = merge_rule_and_gemini_fields(
        rule_fields=rule_fields,
        gemini_fields=gemini_fields,
    )
    simple_fields = to_simple_fields(field_details)
    confidence = calculate_final_confidence(field_details, extraction_text)
    status = decide_status(field_details, confidence)
    searchable_text = build_searchable_text(extraction_text, field_details)
    embedding = create_embedding(searchable_text)

    record.preprocessed_path = prep_path
    record.raw_text = raw_text
    record.label_text = label_text
    record.bounding_boxes_json = boxes
    record.ocr_lines_json = ocr_lines
    record.fields_json = {k: v.model_dump() for k, v in field_details.items()}
    record.confidence_score = confidence
    record.status = status
    record.searchable_text = searchable_text
    record.embedding_json = embedding
    db.commit()

    result = OCRResult(
        file_id=file_id,
        raw_text=raw_text,
        label_text=label_text,
        bounding_boxes=boxes,
        ocr_lines=ocr_lines,
        fields=simple_fields,
        field_details=field_details,
        confidence_score=confidence,
        status=status,
        ocr_quality=ocr_quality,
    )

    return OCRResponse(success=True, data=result)


def _build_combined_transcript(visual_text: str, ocr_transcript: str, raw_text: str) -> str:
    parts = []
    if visual_text.strip():
        parts.append("GEMINI_IMAGE_TRANSCRIPT:\n" + visual_text.strip())
    if ocr_transcript.strip():
        parts.append("OCR_TRANSCRIPT_FOR_REFERENCE:\n" + ocr_transcript.strip())
    elif raw_text.strip():
        parts.append("RAW_OCR_FOR_REFERENCE:\n" + raw_text.strip())
    return "\n\n".join(parts)


@router.get("/results/{file_id}", response_model=OCRResponse)
def get_result(file_id: str, db: Session = Depends(get_db)):
    record = db.query(OCRRecord).filter(OCRRecord.file_id == file_id).first()

    if not record:
        raise HTTPException(status_code=404, detail="Không tìm thấy kết quả OCR")

    field_details = sanitize_saved_field_details(record.fields_json or {})
    simple_fields = {
        key: value.get("value")
        for key, value in field_details.items()
        if isinstance(value, dict)
    }
    saved_ocr_quality = evaluate_ocr_quality(record.raw_text or "", record.bounding_boxes_json or [])
    saved_ocr_quality["gemini_vision"] = bool(record.label_text and record.label_text != record.raw_text)

    result = OCRResult(
        file_id=record.file_id,
        raw_text=record.raw_text or "",
        label_text=record.label_text or build_printable_label_text(record.raw_text or ""),
        bounding_boxes=record.bounding_boxes_json or [],
        ocr_lines=record.ocr_lines_json or [],
        fields=simple_fields,
        field_details=field_details,
        confidence_score=record.confidence_score or 0.0,
        status=record.status or "need_review",
        ocr_quality=saved_ocr_quality,
    )

    return OCRResponse(success=True, data=result)


@router.get("/list")
def list_results(
    skip: int = 0,
    limit: int = 20,
    db: Session = Depends(get_db),
):
    records = (
        db.query(OCRRecord)
        .order_by(OCRRecord.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )

    return {
        "items": [
            {
                "file_id": r.file_id,
                "original_filename": r.original_filename,
                "image_url": build_image_url(r.original_path),
                "confidence_score": r.confidence_score,
                "status": r.status,
                "fields": r.fields_json,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in records
        ],
        "total": db.query(OCRRecord).count(),
    }
