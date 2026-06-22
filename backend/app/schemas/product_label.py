from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Literal, Any


class BoundingBox(BaseModel):
    text: str
    x: int
    y: int
    w: int
    h: int
    conf: float


class OCRLine(BaseModel):
    text: str
    x: int = 0
    y: int = 0
    w: int = 0
    h: int = 0
    conf: float = 0.0
    source: str = "unknown"


class LabelField(BaseModel):
    value: Optional[str] = None
    source_text: Optional[str] = None
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    need_review: bool = True
    source: str = "unknown"
    warning: Optional[str] = None


class OCRResult(BaseModel):
    file_id: str
    raw_text: str
    label_text: str = ""
    bounding_boxes: List[BoundingBox] = []
    ocr_lines: List[OCRLine] = []

    # Dạng đơn giản để frontend cũ vẫn dùng được
    fields: Dict[str, Optional[str]] = {}

    # Dạng chi tiết cho auto-label
    field_details: Dict[str, LabelField] = {}

    confidence_score: float = Field(ge=0.0, le=1.0)
    status: Literal["auto_approved", "need_review", "rejected"] = "need_review"
    ocr_quality: Dict[str, Any] = {}


class OCRResponse(BaseModel):
    success: bool
    data: Optional[OCRResult] = None
    error: Optional[str] = None


class ChatRequest(BaseModel):
    question: str
    file_id: Optional[str] = None
    gemini_api_key: Optional[str] = None
    allow_external: bool = False


class ChatResponse(BaseModel):
    answer: str
    sources: List[Dict[str, Any]] = []


class SearchResponseItem(BaseModel):
    file_id: str
    score: float
    product_name: Optional[str] = None
    brand: Optional[str] = None
    barcode: Optional[str] = None
    raw_text_preview: str
    fields: Dict[str, Any] = {}
