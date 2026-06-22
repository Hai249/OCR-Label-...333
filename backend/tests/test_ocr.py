import pytest
from app.services.extractor import extract_fields
from app.services.confidence import calculate_confidence

SAMPLE_TEXT = """
Sữa Tươi Tiệt Trùng Vinamilk
NSX: Vinamilk – 10 Tân Trào, Q.7, TP.HCM
Lô: VNM-2024-001
NSX: 01/03/2024
HSD: 01/03/2025
KL: 1000ml
Thành phần: Sữa bò tươi, Đường, Vitamin D3
Bảo quản: Nhiệt độ 2-6°C
8934588012345
"""

def test_extract_expiry_date():
    assert extract_fields(SAMPLE_TEXT)["expiry_date"] == "01/03/2025"

def test_extract_batch():
    assert extract_fields(SAMPLE_TEXT)["batch_number"] == "VNM-2024-001"

def test_extract_barcode():
    assert extract_fields(SAMPLE_TEXT)["barcode"] == "8934588012345"

def test_confidence_score():
    fields = extract_fields(SAMPLE_TEXT)
    score  = calculate_confidence(fields, SAMPLE_TEXT)
    assert 0.0 <= score <= 1.0
    assert score > 0.4
