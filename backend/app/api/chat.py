import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.models.database import ChatMessage, get_db
from app.schemas.product_label import ChatRequest, ChatResponse
from app.services.gemini_chat import ask_gemini_with_context
from app.services.search_service import hybrid_search


router = APIRouter()


def filter_relevant_sources(sources: list[dict], file_id: Optional[str]) -> list[dict]:
    if file_id:
        return sources

    relevant_sources = []
    for source in sources:
        try:
            score = float(source.get("score") or 0)
        except (TypeError, ValueError):
            score = 0

        if score >= 0.2:
            relevant_sources.append(source)

    return relevant_sources


@router.post("", response_model=ChatResponse)
def chat_with_ocr_data(
    request: ChatRequest,
    db: Session = Depends(get_db),
):
    question = request.question.strip()

    if not question:
        raise HTTPException(status_code=400, detail="Câu hỏi không được để trống")

    sources = hybrid_search(
        db=db,
        query=question,
        file_id=request.file_id,
        limit=5,
    )
    sources = filter_relevant_sources(sources, request.file_id)

    if sources or request.allow_external:
        answer = ask_gemini_with_context(
            question=question,
            sources=sources,
            api_key_override=request.gemini_api_key,
            allow_external=request.allow_external,
        )
    else:
        answer = (
            "Tôi chưa tìm thấy thông tin này trong dữ liệu nhãn sản phẩm đã OCR. "
            "Nếu muốn hỏi kiến thức ngoài, hãy bật chế độ trả lời ngoài OCR."
        )

    message = ChatMessage(
        id=str(uuid.uuid4()),
        file_id=request.file_id,
        question=question,
        answer=answer,
        sources_json=sources,
    )

    db.add(message)
    db.commit()

    return ChatResponse(
        answer=answer,
        sources=sources,
    )


@router.get("/history")
def get_chat_history(
    file_id: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(ChatMessage)

    if file_id:
        query = query.filter(ChatMessage.file_id == file_id)

    messages = (
        query.order_by(ChatMessage.created_at.desc())
        .limit(limit)
        .all()
    )

    return {
        "success": True,
        "items": [
            {
                "id": message.id,
                "file_id": message.file_id,
                "question": message.question,
                "answer": message.answer,
                "sources": message.sources_json or [],
                "created_at": message.created_at.isoformat() if message.created_at else None,
            }
            for message in messages
        ],
    }
