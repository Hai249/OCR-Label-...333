-- OCR-Label database ERD source for Visual Paradigm
-- Import this DDL into Visual Paradigm to generate the ERD.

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
    confidence_score FLOAT DEFAULT 0.0,
    status VARCHAR(50) DEFAULT 'need_review',
    searchable_text TEXT,
    embedding_json JSON,
    created_at TIMESTAMP
);

CREATE TABLE chat_messages (
    id VARCHAR(255) PRIMARY KEY,
    file_id VARCHAR(255),
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    sources_json JSON,
    created_at TIMESTAMP,
    CONSTRAINT fk_chat_messages_ocr_records
        FOREIGN KEY (file_id)
        REFERENCES ocr_records(file_id)
        ON DELETE SET NULL
);

CREATE INDEX ix_ocr_records_file_id ON ocr_records(file_id);
CREATE INDEX ix_chat_messages_id ON chat_messages(id);
CREATE INDEX ix_chat_messages_file_id ON chat_messages(file_id);
