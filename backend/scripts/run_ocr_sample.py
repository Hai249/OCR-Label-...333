from pathlib import Path
import json
import sys

from app.services.ocr_engine import run_ocr


def main():
    # When run from backend/ folder, project root is parent of backend.
    raw_dir = Path.cwd().parent / "datasets" / "raw"
    img = Path(sys.argv[1]) if len(sys.argv) > 1 else raw_dir / "bang_ve_sinh.jpg"

    if not img.exists():
        print("Image not found:", img)
        sys.exit(1)

    text, boxes = run_ocr(str(img))

    print("---RAW TEXT---")
    print(text)
    print("---BOXES SAMPLE (first 10)---")
    print(json.dumps(boxes[:10], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
