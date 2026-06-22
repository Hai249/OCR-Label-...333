import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_PATH = PROJECT_ROOT / ".env"
ENV_LOCAL_PATH = PROJECT_ROOT / ".env.local"
DEFAULT_STORAGE_PATH = BACKEND_ROOT / "storage"


def get_storage_path() -> str:
    return os.getenv("STORAGE_PATH", str(DEFAULT_STORAGE_PATH))


def load_project_env() -> Optional[Path]:
    """Load project env before importing modules that read os.environ."""
    for env_path in (ENV_PATH, ENV_LOCAL_PATH):
        if env_path.is_file():
            load_dotenv(env_path)
            return env_path
    return None


ENV_LOADED_PATH = load_project_env()

from app.api.chat import router as chat_router  # noqa: E402
from app.api.ocr import router as ocr_router  # noqa: E402
from app.api.search import router as search_router  # noqa: E402
from app.models.database import create_tables  # noqa: E402


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()

    storage_path = get_storage_path()
    os.makedirs(os.path.join(storage_path, "originals"), exist_ok=True)
    os.makedirs(os.path.join(storage_path, "preprocessed"), exist_ok=True)
    os.makedirs(os.path.join(storage_path, "results"), exist_ok=True)

    print("OCR Label API startup completed")
    print(f"Project root: {PROJECT_ROOT}")
    print(f"Env loaded from: {ENV_LOADED_PATH or 'not found'}")

    yield

    print("OCR Label API shutdown")


app = FastAPI(
    title="OCR Label API",
    description="OCR, auto-label, search, and chat API for product labels",
    version="2.0.0",
    lifespan=lifespan,
)


origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
origins = [origin.strip() for origin in origins if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

storage_path = get_storage_path()
app.mount("/storage", StaticFiles(directory=storage_path, check_dir=False), name="storage")

app.include_router(
    ocr_router,
    prefix="/api/v1/ocr",
    tags=["OCR"],
)

app.include_router(
    search_router,
    prefix="/api/v1/search",
    tags=["Search"],
)

app.include_router(
    chat_router,
    prefix="/api/v1/chat",
    tags=["Chatbox"],
)


@app.get("/")
def root():
    return {
        "service": "OCR Label API",
        "version": "2.0.0",
        "status": "running",
        "docs": "/docs",
        "health": "/health",
        "modules": {
            "ocr": "/api/v1/ocr",
            "search": "/api/v1/search",
            "chatbox": "/api/v1/chat",
        },
    }


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "service": "OCR Label API",
        "version": "2.0.0",
        "project_root": str(PROJECT_ROOT),
        "env_file_exists": bool(ENV_LOADED_PATH),
        "env_loaded_from": str(ENV_LOADED_PATH) if ENV_LOADED_PATH else None,
        "gemini_enabled": os.getenv("ENABLE_GEMINI_LABELER", "false"),
        "gemini_key_configured": bool(os.getenv("GEMINI_API_KEY")),
    }


if __name__ == "__main__":
    import uvicorn

    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("app.main:app", host=host, port=port, reload=False)
