import os
from typing import List

try:
    from google import genai
except Exception:
    genai = None


def create_embedding(text: str) -> List[float]:
    """
    Tạo embedding bằng Gemini.
    Nếu chưa có GEMINI_API_KEY hoặc chưa cài google-genai,
    trả [] để hệ thống vẫn chạy keyword search.
    """

    enabled = os.getenv("ENABLE_GEMINI_EMBEDDING", "false").lower() == "true"
    api_key = os.getenv("GEMINI_API_KEY")

    if not enabled or not api_key or not genai or not text.strip():
        return []

    try:
        timeout_ms = int(float(os.getenv("GEMINI_TIMEOUT_SECONDS", "12")) * 1000)
        client = genai.Client(api_key=api_key, http_options={"timeout": timeout_ms})
        model = os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001")

        response = client.models.embed_content(
            model=model,
            contents=text[:8000],
        )

        if not response.embeddings:
            return []

        return list(response.embeddings[0].values)

    except Exception:
        return []


def cosine_similarity(a: List[float], b: List[float]) -> float:
    if not a or not b:
        return 0.0

    if len(a) != len(b):
        return 0.0

    dot = sum(x * y for x, y in zip(a, b))
    norm_a = sum(x * x for x in a) ** 0.5
    norm_b = sum(y * y for y in b) ** 0.5

    if norm_a == 0 or norm_b == 0:
        return 0.0

    return dot / (norm_a * norm_b)
