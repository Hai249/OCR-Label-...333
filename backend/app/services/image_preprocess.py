import os
from pathlib import Path

import cv2
import numpy as np


def preprocess_image(input_path: str, output_path: str) -> str:
    img = _read_image(input_path)
    img = _resize_for_ocr(img, scale=2.0, min_width=2400, max_width=3400)
    gray = _to_contrast_gray(img)
    denoised = cv2.fastNlMeansDenoising(gray, h=8)
    sharpened = _sharpen_gray(denoised)
    binarized = _adaptive_binarize(sharpened)
    deskewed = _deskew(binarized, foreground_dark=True)
    _write_image(output_path, deskewed)
    return output_path


def enhance_image(input_path: str, output_path: str) -> str:
    img = _read_image(input_path)
    img = _resize_for_ocr(img, scale=2.5, min_width=2600, max_width=4200)
    enhanced = _increase_color_contrast(img)
    denoised = cv2.fastNlMeansDenoisingColored(enhanced, None, 4, 4, 7, 21)
    sharpened = _unsharp_mask(denoised, amount=1.65, sigma=1.1)
    _write_image(output_path, sharpened)
    return output_path


def preprocess_white_text_image(input_path: str, output_path: str) -> str:
    img = _read_image(input_path)
    img = _resize_for_ocr(img, scale=3.0, min_width=2800, max_width=4600)
    enhanced = _increase_color_contrast(img)
    hsv = cv2.cvtColor(enhanced, cv2.COLOR_BGR2HSV)
    _, _, value = cv2.split(hsv)

    bright_mask = cv2.inRange(value, 165, 255)
    bright_mask = cv2.morphologyEx(bright_mask, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    bright_mask = cv2.dilate(bright_mask, np.ones((2, 2), np.uint8), iterations=1)

    white_canvas = np.full_like(value, 255)
    white_canvas[bright_mask > 0] = 0
    deskewed = _deskew(white_canvas, foreground_dark=True)

    _write_image(output_path, deskewed)
    return output_path


def create_preprocess_variants(input_path: str, output_prefix: str) -> dict[str, str]:
    enabled_variants = {
        item.strip()
        for item in os.getenv("OCR_VARIANTS", "original,enhanced").split(",")
        if item.strip()
    }
    paths = {
        "preprocessed": f"{output_prefix}.binary.png",
        "enhanced": f"{output_prefix}.enhanced.png",
        "white_text": f"{output_prefix}.white_text.png",
    }
    created_paths = {}

    if "preprocessed" in enabled_variants:
        preprocess_image(input_path, paths["preprocessed"])
        created_paths["preprocessed"] = paths["preprocessed"]

    if "enhanced" in enabled_variants:
        enhance_image(input_path, paths["enhanced"])
        created_paths["enhanced"] = paths["enhanced"]

    if "white_text" in enabled_variants:
        preprocess_white_text_image(input_path, paths["white_text"])
        created_paths["white_text"] = paths["white_text"]

    return created_paths


def _read_image(input_path: str) -> np.ndarray:
    path = Path(input_path)
    data = np.fromfile(path, dtype=np.uint8)
    img = cv2.imdecode(data, cv2.IMREAD_COLOR) if data.size else None
    if img is None:
        raise ValueError(f"Cannot read image: {input_path}")
    return img


def _write_image(output_path: str, img: np.ndarray) -> None:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    suffix = path.suffix or ".png"
    ok, encoded = cv2.imencode(suffix, img)
    if not ok:
        raise ValueError(f"Cannot encode image: {output_path}")
    encoded.tofile(path)


def _resize_for_ocr(img: np.ndarray, scale: float = 2.0, min_width: int = 2400, max_width: int = 4200) -> np.ndarray:
    h, w = img.shape[:2]
    target_w = int(w * scale)
    target_w = max(target_w, min_width)
    target_w = min(target_w, max_width)
    if target_w == w:
        return img

    ratio = target_w / w
    interpolation = cv2.INTER_CUBIC if ratio > 1 else cv2.INTER_AREA
    return cv2.resize(img, (target_w, int(h * ratio)), interpolation=interpolation)


def _increase_color_contrast(img: np.ndarray) -> np.ndarray:
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    l_channel, a_channel, b_channel = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.4, tileGridSize=(8, 8))
    enhanced_l = clahe.apply(l_channel)
    enhanced = cv2.merge((enhanced_l, a_channel, b_channel))
    return cv2.cvtColor(enhanced, cv2.COLOR_LAB2BGR)


def _to_contrast_gray(img: np.ndarray) -> np.ndarray:
    enhanced = _increase_color_contrast(img)
    gray = cv2.cvtColor(enhanced, cv2.COLOR_BGR2GRAY)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    return clahe.apply(gray)


def _sharpen_gray(gray: np.ndarray) -> np.ndarray:
    blurred = cv2.GaussianBlur(gray, (0, 0), 1.0)
    return cv2.addWeighted(gray, 1.7, blurred, -0.7, 0)


def _unsharp_mask(img: np.ndarray, amount: float = 1.5, sigma: float = 1.0) -> np.ndarray:
    blurred = cv2.GaussianBlur(img, (0, 0), sigma)
    return cv2.addWeighted(img, amount, blurred, 1.0 - amount, 0)


def _adaptive_binarize(gray: np.ndarray) -> np.ndarray:
    return cv2.adaptiveThreshold(
        gray,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        35,
        11,
    )


def _deskew(img: np.ndarray, foreground_dark: bool = False) -> np.ndarray:
    foreground = img < 245 if foreground_dark else img > 0
    coords = np.column_stack(np.where(foreground))
    if len(coords) == 0:
        return img

    angle = cv2.minAreaRect(coords)[-1]
    angle = -(90 + angle) if angle < -45 else -angle

    if abs(angle) > 12:
        return img

    h, w = img.shape[:2]
    matrix = cv2.getRotationMatrix2D((w // 2, h // 2), angle, 1.0)
    return cv2.warpAffine(
        img,
        matrix,
        (w, h),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE,
    )
