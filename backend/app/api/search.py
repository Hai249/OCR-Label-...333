from typing import Optional

from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session

from app.models.database import get_db, OCRRecord
from app.services.search_service import hybrid_search


router = APIRouter()


def build_image_url(path: str | None) -> str | None:
    if not path:
        return None
    filename = path.replace("\\", "/").split("/")[-1]
    return f"/storage/originals/{filename}" if filename else None


@router.get("")
def search_labels(
    q: str = Query(..., description="Từ khóa hoặc câu hỏi cần tìm"),
    file_id: Optional[str] = Query(None, description="Tìm trong một file OCR cụ thể"),
    limit: int = Query(5, ge=1, le=50, description="Số kết quả trả về"),
    db: Session = Depends(get_db),
):
    query = q.strip()

    if not query:
        raise HTTPException(status_code=400, detail="Thiếu từ khóa tìm kiếm")

    results = hybrid_search(
        db=db,
        query=query,
        file_id=file_id,
        limit=limit,
    )

    return {
        "success": True,
        "query": query,
        "file_id": file_id,
        "total": len(results),
        "items": results,
    }


@router.get("/records")
def list_searchable_records(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    records = (
        db.query(OCRRecord)
        .order_by(OCRRecord.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )

    total = db.query(OCRRecord).count()

    return {
        "success": True,
        "total": total,
        "items": [
            {
                "file_id": record.file_id,
                "original_filename": record.original_filename,
                "image_url": build_image_url(record.original_path),
                "confidence_score": record.confidence_score,
                "status": record.status,
                "raw_text_preview": (record.raw_text or "")[:300],
                "fields": record.fields_json or {},
                "created_at": record.created_at.isoformat() if record.created_at else None,
            }
            for record in records
        ],
    }


@router.get("/{file_id}")
def get_searchable_record(
    file_id: str,
    db: Session = Depends(get_db),
):
    record = db.query(OCRRecord).filter(OCRRecord.file_id == file_id).first()

    if not record:
        raise HTTPException(status_code=404, detail="Không tìm thấy file_id này")

    return {
        "success": True,
        "data": {
            "file_id": record.file_id,
            "original_filename": record.original_filename,
            "original_path": record.original_path,
            "image_url": build_image_url(record.original_path),
            "preprocessed_path": record.preprocessed_path,
            "raw_text": record.raw_text,
            "bounding_boxes": record.bounding_boxes_json or [],
            "fields": record.fields_json or {},
            "confidence_score": record.confidence_score,
            "status": record.status,
            "searchable_text": record.searchable_text,
            "has_embedding": bool(record.embedding_json),
            "created_at": record.created_at.isoformat() if record.created_at else None,
        },
    }
