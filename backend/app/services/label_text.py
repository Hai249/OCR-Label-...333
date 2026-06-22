import re
from typing import Iterable, List


NOISE_ONLY = re.compile(r"^[^\wÀ-ỹ]{1,}$", re.UNICODE)
HEADING_REPAIRS = {
    "cong dung": "Công dụng",
    "công dung": "Công dụng",
    "thanh phan": "Thành phần",
    "thành phan": "Thành phần",
    "bao quan": "Bảo quản",
    "bao quán": "Bảo quản",
    "canh bao": "Cảnh báo",
    "cảnh bao": "Cảnh báo",
    "huong dan su dung": "Hướng dẫn sử dụng",
    "xuat xu": "Xuất xứ",
    "san xuat tai": "Sản xuất tại",
    "nha san xuat": "Nhà sản xuất",
}
COMMON_VI_REPAIRS = {
    r"\bCong dung\b": "Công dụng",
    r"\bCach dung\b": "Cách dùng",
    r"\bThanh phan\b": "Thành phần",
    r"\bBao quan\b": "Bảo quản",
    r"\bCanh bao\b": "Cảnh báo",
    r"\bXuat xu\b": "Xuất xứ",
    r"\bSan xuat tai\b": "Sản xuất tại",
    r"\bNha san xuat\b": "Nhà sản xuất",
    r"\bDon vi san xuat\b": "Đơn vị sản xuất",
    r"\bDia chi\b": "Địa chỉ",
    r"\bViet Nam\b": "Việt Nam",
    r"\bIndonesia\b": "Indonesia",
    r"\bKhong\b": "Không",
    r"\bnhap khau\b": "nhập khẩu",
    r"\btrach nhiem\b": "trách nhiệm",
}


def build_printable_label_text(raw_text: str) -> str:
    """
    Build a readable transcript for users who want to inspect/copy label text.
    Structured extraction still uses its own validator and confidence scoring.
    """
    if not raw_text:
        return ""

    lines = [_clean_line(line) for line in raw_text.splitlines()]
    lines = _drop_noise(lines)
    lines = _merge_broken_lines(lines)
    lines = [_repair_common_vietnamese(_repair_common_headings(line)) for line in lines]

    return "\n".join(lines).strip()


def _clean_line(line: str) -> str:
    line = re.sub(r"\s+", " ", line or "").strip()
    line = line.strip("`'\"|_~")
    return line


def _drop_noise(lines: Iterable[str]) -> List[str]:
    cleaned: List[str] = []

    for line in lines:
        if not line:
            continue

        compact = line.replace(" ", "")
        if len(compact) <= 2:
            continue

        if NOISE_ONLY.match(compact):
            continue

        letters_digits = sum(1 for char in compact if char.isalnum())
        readable_ratio = letters_digits / max(len(compact), 1)
        if readable_ratio < 0.45:
            continue

        cleaned.append(line)

    return cleaned


def _merge_broken_lines(lines: List[str]) -> List[str]:
    if not lines:
        return []

    merged: List[str] = []

    for line in lines:
        if merged and _looks_like_continuation(line) and len(merged[-1]) + len(line) < 180:
            merged[-1] = f"{merged[-1]} {line}"
        else:
            merged.append(line)

    return merged


def _looks_like_continuation(line: str) -> bool:
    if not line:
        return False

    first = line[0]
    if first.islower():
        return True

    common_starts = (
        "va ",
        "và ",
        "de ",
        "để ",
        "cho ",
        "hoac ",
        "hoặc ",
        "voi ",
        "với ",
        "neu ",
        "nếu ",
    )
    return line.lower().startswith(common_starts)


def _repair_common_headings(line: str) -> str:
    normalized = re.sub(r"[^a-zA-ZÀ-ỹ ]+", " ", line).lower()
    normalized = re.sub(r"\s+", " ", normalized).strip()

    for broken, fixed in HEADING_REPAIRS.items():
        if normalized == broken:
            return fixed
        if normalized.startswith(f"{broken} "):
            return f"{fixed}: {line[len(broken):].lstrip(' :-')}"

    return line


def _repair_common_vietnamese(line: str) -> str:
    for pattern, replacement in COMMON_VI_REPAIRS.items():
        line = re.sub(pattern, replacement, line, flags=re.IGNORECASE)
    return line
