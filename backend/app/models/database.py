import os
from datetime import datetime
from pathlib import Path

from sqlalchemy import (
    create_engine,
    Column,
    String,
    Float,
    Text,
    DateTime,
    JSON,
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker


# =========================================================
# Database config
# =========================================================

BACKEND_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SQLITE_PATH = BACKEND_ROOT / "ocr_labels.db"


def _default_database_url() -> str:
    return f"sqlite:///{DEFAULT_SQLITE_PATH.as_posix()}"


DATABASE_URL = os.getenv("DATABASE_URL", _default_database_url())

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {},
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

Base = declarative_base()


# =========================================================
# OCR Record Table
# =========================================================

class OCRRecord(Base):
    __tablename__ = "ocr_records"

    file_id = Column(String, primary_key=True, index=True)

    original_filename = Column(String, nullable=True)
    original_path = Column(String, nullable=True)
    preprocessed_path = Column(String, nullable=True)

    raw_text = Column(Text, nullable=True)
    label_text = Column(Text, nullable=True)
    bounding_boxes_json = Column(JSON, nullable=True)
    ocr_lines_json = Column(JSON, nullable=True)

    fields_json = Column(JSON, nullable=True)
    confidence_score = Column(Float, default=0.0)
    status = Column(String, default="need_review")

    searchable_text = Column(Text, nullable=True)
    embedding_json = Column(JSON, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)


# =========================================================
# Chat Message Table
# =========================================================

class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(String, primary_key=True, index=True)

    file_id = Column(String, nullable=True, index=True)

    question = Column(Text, nullable=False)
    answer = Column(Text, nullable=False)

    sources_json = Column(JSON, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)


# =========================================================
# Database helpers
# =========================================================

def create_tables():
    Base.metadata.create_all(bind=engine)
    _migrate_sqlite_schema()


def _migrate_sqlite_schema():
    if not DATABASE_URL.startswith("sqlite"):
        return

    required_columns = {
        "original_path": "VARCHAR",
        "preprocessed_path": "VARCHAR",
        "label_text": "TEXT",
        "bounding_boxes_json": "JSON",
        "ocr_lines_json": "JSON",
        "fields_json": "JSON",
        "status": "VARCHAR DEFAULT 'need_review'",
        "searchable_text": "TEXT",
        "embedding_json": "JSON",
    }

    with engine.begin() as connection:
        existing = {
            row[1]
            for row in connection.exec_driver_sql("PRAGMA table_info(ocr_records)").fetchall()
        }

        for column_name, column_type in required_columns.items():
            if column_name not in existing:
                connection.exec_driver_sql(
                    f"ALTER TABLE ocr_records ADD COLUMN {column_name} {column_type}"
                )


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
