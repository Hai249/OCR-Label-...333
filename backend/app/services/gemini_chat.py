import os
from typing import Any, Dict, List

try:
    from google import genai
except Exception:
    genai = None


def ask_gemini_with_context(
    question: str,
    sources: List[Dict[str, Any]],
    api_key_override: str | None = None,
    allow_external: bool = False,
) -> str:
    """
    Default mode answers only from OCR/search context.
    External mode may use Gemini general knowledge when the OCR context is missing.
    """

    question = question.strip()
    if not question:
        return "Bạn chưa nhập câu hỏi."

    has_sources = bool(sources)
    if not has_sources and not allow_external:
        return (
            "Tôi chưa tìm thấy thông tin này trong dữ liệu nhãn sản phẩm đã OCR. "
            "Nếu muốn hỏi kiến thức ngoài, hãy bật chế độ trả lời ngoài OCR."
        )

    api_key = api_key_override or os.getenv("GEMINI_API_KEY")
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    if not api_key:
        if allow_external and not has_sources:
            return (
                "Tôi không tìm thấy dữ liệu phù hợp trong kho OCR. "
                "Backend chưa có Gemini API Key nên chưa thể tra cứu bằng kiến thức ngoài."
            )
        return "Backend chưa cấu hình GEMINI_API_KEY nên chưa thể gọi Gemini để trả lời."

    if genai is None:
        return (
            "Backend chưa cài thư viện google-genai. "
            "Hãy chạy: python -m pip install google-genai"
        )

    context = build_context_from_sources(sources) if has_sources else ""
    prompt = build_prompt(
        question=question,
        context=context,
        has_sources=has_sources,
        allow_external=allow_external,
    )

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model,
            contents=prompt,
        )
        answer = getattr(response, "text", None)

        if not answer:
            return "Gemini không trả về nội dung trả lời."

        return answer.strip()

    except Exception as error:
        return f"Lỗi khi gọi Gemini: {str(error)}"


def build_prompt(question: str, context: str, has_sources: bool, allow_external: bool) -> str:
    if allow_external:
        mode_rules = """
CHE DO TRA LOI:
- Uu tien tra loi dua tren CONTEXT OCR neu context co lien quan.
- Neu CONTEXT OCR khong co thong tin phu hop, ban duoc phep tra loi bang kien thuc chung cua ban.
- Khi dung kien thuc chung ngoai OCR, bat buoc mo dau bang cau: "Toi khong tim thay du lieu phu hop trong kho OCR, nen toi tra loi theo kien thuc chung:"
- Khong bia cac thong tin cu the cua mot san pham neu anh/OCR khong cung cap.
"""
    else:
        mode_rules = """
CHE DO TRA LOI:
- Chi tra loi dua tren CONTEXT OCR duoc cung cap.
- Khong tu bia thong tin neu CONTEXT khong co.
- Neu khong tim thay thong tin, tra loi: "Toi chua tim thay thong tin nay trong nhan san pham da OCR."
"""

    source_note = "Co context OCR lien quan." if has_sources else "Khong co context OCR lien quan."
    context_text = context if context else "Khong co context OCR phu hop."

    return f"""
Ban la tro ly AI cho he thong OCR nhan san pham.

{mode_rules}

QUY TAC CHUNG:
1. Tra loi bang tieng Viet, ngan gon, ro rang.
2. Neu du lieu OCR co ve sai hoac thieu, nhac nguoi dung kiem tra anh goc.
3. Voi barcode, model, so lo, ngay san xuat, han su dung: giu nguyen ky tu theo CONTEXT, khong tu sua.
4. Khong dua ra loi khuyen y te/phap ly/tai chinh chac chan; chi goi y tham khao khi can.

TRANG THAI CONTEXT: {source_note}

CONTEXT OCR:
{context_text}

CAU HOI:
{question}

Hay tra loi theo dung che do o tren.
"""


def build_context_from_sources(sources: List[Dict[str, Any]]) -> str:
    context_parts = []

    for index, item in enumerate(sources, start=1):
        file_id = item.get("file_id")
        score = item.get("score")
        original_filename = item.get("original_filename")

        fields = item.get("fields") or {}
        source_text = (
            item.get("source_text")
            or item.get("raw_text_preview")
            or ""
        )

        context_parts.append(f"[Nguon {index}]")
        context_parts.append(f"file_id: {file_id}")
        context_parts.append(f"filename: {original_filename}")
        context_parts.append(f"score: {score}")
        context_parts.append("FIELDS:")
        context_parts.append(format_fields(fields))
        context_parts.append("OCR_TEXT:")
        context_parts.append(str(source_text)[:2500])
        context_parts.append("")

    return "\n".join(context_parts)


def format_fields(fields: Dict[str, Any]) -> str:
    if not fields:
        return "Khong co field da trich xuat."

    lines = []

    for key, value in fields.items():
        if isinstance(value, dict):
            field_value = value.get("value")
            confidence = value.get("confidence")
            need_review = value.get("need_review")
            source = value.get("source")

            if field_value:
                lines.append(
                    f"- {key}: {field_value} "
                    f"(confidence={confidence}, need_review={need_review}, source={source})"
                )
        elif value:
            lines.append(f"- {key}: {value}")

    return "\n".join(lines) if lines else "Khong co field hop le."
