from pathlib import Path


def _sample_image() -> Path:
    raw_dir = Path(__file__).resolve().parents[2] / "datasets" / "raw"
    preferred = raw_dir / "bang_ve_sinh.jpg"
    if preferred.exists():
        return preferred

    images = sorted(raw_dir.glob("*.jpg"))
    assert images, f"No sample images found in {raw_dir}"
    return images[0]


def test_sample_ocr_print():
    """Run OCR on a sample image and print results (for manual inspection)."""
    from app.services.ocr_engine import run_ocr

    img = _sample_image()

    text, boxes = run_ocr(str(img))

    print("---RAW TEXT---")
    print(text[:2000])
    print("---BOXES SAMPLE---")
    print(boxes[:10])

    assert isinstance(text, str)
    assert isinstance(boxes, list)
