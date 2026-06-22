import json
import os
import time
from pathlib import Path
from typing import Any, Dict

from dotenv import load_dotenv

try:
    from google import genai
except Exception:
    genai = None


PROJECT_ROOT = Path(__file__).resolve().parents[3]
if not os.getenv("GEMINI_API_KEY"):
    for env_path in (PROJECT_ROOT / ".env.local", PROJECT_ROOT / ".env"):
        if env_path.is_file():
            load_dotenv(env_path)
            break


def _get_timeout_ms() -> int:
    try:
        configured = int(float(os.getenv("GEMINI_TIMEOUT_SECONDS", "45")) * 1000)
        return max(configured, 45000)
    except ValueError:
        return 45000


def _get_api_key(api_key_override: str | None = None) -> str | None:
    if api_key_override and api_key_override.strip():
        return api_key_override.strip()

    return os.getenv("GEMINI_API_KEY")


def _make_client(api_key: str):
    return genai.Client(
        api_key=api_key,
        http_options={"timeout": _get_timeout_ms()},
    )


def _log_gemini_error(action: str, error: Exception) -> None:
    print(f"Gemini {action} failed: {type(error).__name__}: {error}")


def _model_candidates(primary_model: str) -> list[str]:
    configured = [
        item.strip()
        for item in os.getenv("GEMINI_FALLBACK_MODELS", "").split(",")
        if item.strip()
    ]
    defaults = ["gemini-2.5-flash-lite", "gemini-2.0-flash"]
    models = [primary_model, *configured, *defaults]
    unique: list[str] = []
    for model in models:
        if model and model not in unique:
            unique.append(model)
    return unique


def _is_retryable_gemini_error(error: Exception) -> bool:
    text = str(error).lower()
    return any(marker in text for marker in ("503", "unavailable", "high demand", "429", "resource_exhausted"))


def _generate_content_with_fallbacks(client: Any, primary_model: str, contents: Any, config: dict | None = None):
    last_error: Exception | None = None
    for model in _model_candidates(primary_model):
        attempts = 2
        for attempt in range(attempts):
            try:
                kwargs = {"model": model, "contents": contents}
                if config is not None:
                    kwargs["config"] = config
                return client.models.generate_content(**kwargs)
            except Exception as error:
                last_error = error
                if not _is_retryable_gemini_error(error):
                    raise
                if attempt + 1 < attempts:
                    time.sleep(1.5)
        print(f"Gemini model fallback after retryable error: {model}")
    if last_error:
        raise last_error
    raise RuntimeError("No Gemini model available")


FIELD_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "value": {"type": "STRING", "nullable": True},
        "source_text": {"type": "STRING", "nullable": True},
        "confidence": {"type": "NUMBER"},
        "need_review": {"type": "BOOLEAN"},
    },
    "required": ["value", "source_text", "confidence", "need_review"],
}


AUTO_LABEL_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "brand": FIELD_SCHEMA,
        "product_name": FIELD_SCHEMA,
        "category": FIELD_SCHEMA,
        "model": FIELD_SCHEMA,
        "barcode": FIELD_SCHEMA,
        "manufacturing_date": FIELD_SCHEMA,
        "expiry_date": FIELD_SCHEMA,
        "batch_number": FIELD_SCHEMA,
        "net_weight": FIELD_SCHEMA,
        "origin": FIELD_SCHEMA,
        "manufacturer": FIELD_SCHEMA,
        "distributor": FIELD_SCHEMA,
        "usage": FIELD_SCHEMA,
        "ingredients": FIELD_SCHEMA,
        "warning": FIELD_SCHEMA,
        "storage_conditions": FIELD_SCHEMA,
    },
}


def is_gemini_available(api_key_override: str | None = None) -> bool:
    return (
        os.getenv("ENABLE_GEMINI_LABELER", "true").lower() == "true"
        and bool(_get_api_key(api_key_override))
        and genai is not None
    )


def auto_label_with_gemini(ocr_text: str, api_key_override: str | None = None) -> Dict[str, Any]:
    if not is_gemini_available(api_key_override):
        return {}

    api_key = _get_api_key(api_key_override)
    client = _make_client(api_key)
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    prompt = f"""
Bạn là hệ thống auto-label dữ liệu nhãn sản phẩm từ OCR text.

NHIỆM VỤ:
Trích xuất thông tin sản phẩm từ OCR_TEXT và trả về JSON đúng schema.

QUY TẮC:
1. Chỉ lấy thông tin có trong OCR_TEXT.
2. Không tự bịa nếu không có bằng chứng.
3. Nếu không tìm thấy field, value = null.
4. Mỗi field phải có value, source_text, confidence, need_review.
5. Với barcode, NSX, HSD, số lô, model: giữ nguyên ký tự nếu chưa chắc.
6. Nếu OCR text có vẻ sai ký tự, đặt need_review = true.
7. Trả lời bằng JSON, không thêm giải thích.

OCR_TEXT:
{ocr_text}
"""

    try:
        response = _generate_content_with_fallbacks(
            client=client,
            primary_model=model,
            contents=prompt,
            config={
                "response_mime_type": "application/json",
                "response_schema": AUTO_LABEL_SCHEMA,
            },
        )
        return json.loads(response.text)
    except Exception as error:
        _log_gemini_error("text auto-label", error)
        return {}


def auto_label_multioocr_with_gemini(
    ocr_transcript: str,
    image_path: str = "",
    api_key_override: str | None = None,
) -> Dict[str, Any]:
    if not is_gemini_available(api_key_override) or not ocr_transcript:
        return {}

    api_key = _get_api_key(api_key_override)
    model = os.getenv("GEMINI_VISION_MODEL", os.getenv("GEMINI_MODEL", "gemini-2.5-flash"))

    prompt = f"""
Bạn là hệ thống trích xuất thông tin nhãn sản phẩm từ ảnh và transcript OCR.

NHIỆM VỤ:
Đọc ảnh trực tiếp nếu có, đối chiếu OCR_TRANSCRIPT, rồi trả JSON đúng schema.

QUY TẮC:
1. Ưu tiên chữ nhìn rõ trên ảnh hơn OCR nếu OCR bị mất dấu hoặc méo ký tự.
2. Không bịa thêm thông tin. Nếu không chắc, value = null hoặc need_review = true.
3. Với mỗi field, source_text là đoạn chữ dùng làm bằng chứng.
4. Với barcode, NSX, HSD, số lô, khối lượng: giữ ký tự thô nếu chưa chắc.
5. Trả về JSON, không giải thích.

OCR_TRANSCRIPT:
{ocr_transcript}
"""

    try:
        client = _make_client(api_key)
        contents: list[Any] = [prompt]
        if image_path:
            contents.append(client.files.upload(file=str(Path(image_path))))

        response = _generate_content_with_fallbacks(
            client=client,
            primary_model=model,
            contents=contents,
            config={
                "response_mime_type": "application/json",
                "response_schema": AUTO_LABEL_SCHEMA,
            },
        )
        return json.loads(response.text)
    except Exception as error:
        _log_gemini_error("multi-OCR auto-label", error)
        return {}


def transcribe_label_image_with_gemini(
    image_path: str,
    ocr_transcript: str = "",
    api_key_override: str | None = None,
) -> str:
    if not is_gemini_available(api_key_override):
        return ""

    api_key = _get_api_key(api_key_override)
    model = os.getenv("GEMINI_VISION_MODEL", os.getenv("GEMINI_MODEL", "gemini-2.5-flash"))
    prompt = f"""
Hãy đọc trực tiếp ảnh nhãn sản phẩm và tạo bản chép lại tiếng Việt dễ đọc.

YÊU CẦU:
1. Ưu tiên đọc từ ảnh gốc, không phụ thuộc vào OCR tham khảo.
2. Giữ đúng nội dung nhìn thấy trên ảnh, không tự bịa thông tin.
3. Sửa dấu tiếng Việt khi nhìn thấy rõ trên ảnh.
4. Giữ cấu trúc theo mục: tên sản phẩm, công dụng/cách dùng, thành phần, cảnh báo, bảo quản, xuất xứ, nhà sản xuất, mã vạch, NSX/HSD.
5. Nếu đoạn nào không đọc rõ, ghi "[không đọc rõ]" thay vì đoán.
6. Không giải thích, chỉ trả bản chép lại.

OCR tham khảo có thể sai:
{ocr_transcript[:5000]}
"""

    try:
        client = _make_client(api_key)
        uploaded_file = client.files.upload(file=str(Path(image_path)))
        response = _generate_content_with_fallbacks(
            client=client,
            primary_model=model,
            contents=[prompt, uploaded_file],
        )
        text = getattr(response, "text", "") or ""
        return text.strip()
    except Exception as error:
        _log_gemini_error("image transcription", error)
        return ""


def auto_label_image_with_gemini(
    image_path: str,
    ocr_text: str = "",
    api_key_override: str | None = None,
) -> Dict[str, Any]:
    if not is_gemini_available(api_key_override):
        return {}

    api_key = _get_api_key(api_key_override)
    model = os.getenv("GEMINI_VISION_MODEL", os.getenv("GEMINI_MODEL", "gemini-2.5-flash"))

    prompt = f"""
Bạn là hệ thống trích xuất thông tin nhãn sản phẩm từ ảnh.

Hãy đọc trực tiếp ảnh nhãn và trả về JSON đúng schema.

QUY TẮC:
1. Ưu tiên nội dung nhìn rõ trên ảnh hơn OCR_TEXT nếu OCR_TEXT bị sai dấu/méo ký tự.
2. Chỉ điền field khi nhìn thấy rõ trên ảnh hoặc có bằng chứng trong OCR_TEXT.
3. Không đoán tên sản phẩm, thương hiệu, nhà sản xuất nếu ảnh/text không rõ.
4. Với barcode, ngày NSX/HSD, số lô, model: giữ nguyên ký tự đọc được.
5. Nếu không chắc, value = null hoặc need_review = true.
6. source_text là đoạn chữ dùng làm bằng chứng.
7. Trả về JSON, không giải thích.

OCR_TEXT tham khảo, có thể bị sai:
{ocr_text[:4000]}
"""

    try:
        client = _make_client(api_key)
        uploaded_file = client.files.upload(file=str(Path(image_path)))
        response = _generate_content_with_fallbacks(
            client=client,
            primary_model=model,
            contents=[prompt, uploaded_file],
            config={
                "response_mime_type": "application/json",
                "response_schema": AUTO_LABEL_SCHEMA,
            },
        )
        return json.loads(response.text)
    except Exception as error:
        _log_gemini_error("image auto-label", error)
        return {}
