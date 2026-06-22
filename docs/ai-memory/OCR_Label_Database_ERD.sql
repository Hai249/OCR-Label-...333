-- Source for the Visual Paradigm ERD project.
-- PostgreSQL-oriented representation of backend/app/models/database.py.
--
-- IMPORTANT: The SQLAlchemy source currently does not declare a ForeignKey
-- between chat_messages.file_id and ocr_records.file_id. The constraint below
-- exists only to visualize the logical relationship in the ERD.

CREATE TABLE ocr_records (
    file_id VARCHAR(255) PRIMARY KEY,
    original_filename VARCHAR(255),
    original_path VARCHAR(1024),
    preprocessed_path VARCHAR(1024),
    raw_text TEXT,
    label_text TEXT,
    bounding_boxes_json JSON,
    ocr_lines_json JSON,
    fields_json JSON,
    confidence_score DOUBLE PRECISION DEFAULT 0.0,
    status VARCHAR(64) DEFAULT 'need_review',
    searchable_text TEXT,
    embedding_json JSON,
    created_at TIMESTAMP WITHOUT TIME ZONE
);

CREATE INDEX ix_ocr_records_file_id ON ocr_records (file_id);

CREATE TABLE chat_messages (
    id VARCHAR(255) PRIMARY KEY,
    file_id VARCHAR(255),
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    sources_json JSON,
    created_at TIMESTAMP WITHOUT TIME ZONE,
    CONSTRAINT fk_chat_messages_ocr_record_logical
        FOREIGN KEY (file_id)
        REFERENCES ocr_records (file_id)
        ON DELETE SET NULL
);

CREATE INDEX ix_chat_messages_id ON chat_messages (id);
CREATE INDEX ix_chat_messages_file_id ON chat_messages (file_id);

