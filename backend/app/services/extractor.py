import re
import string
import unicodedata
from typing import Dict, Optional


SHORT_FIELD_MAX_LENGTH = 120
LONG_FIELD_MAX_LENGTH = 1400
PRODUCT_KEYWORDS = [
    "dung dich",
    "ve sinh",
    "phu nu",
    "san pham",
    "sua",
    "kem",
    "nuoc",
    "dau goi",
    "sua tam",
    "banh",
    "keo",
    "coffee",
    "milk",
    "cleanser",
    "solution",
]


def extract_fields(text: str) -> Dict[str, Optional[str]]:
    return {
        "product_name": _guess_product_name(text),
        "brand": _guess_brand(text),
        "model": _regex(text, r"(?:Model|Ma san pham|Ma SP|SKU|Item No|Mã sản phẩm|Mã SP)[:\s#]+([A-Z0-9\-\/\.]+)"),
        "barcode": _regex(text, r"\b(\d{8,14})\b", strict_noise=False),
        "manufacturing_date": _extract_mfg_date(text),
        "expiry_date": _extract_exp_date(text),
        "batch_number": _extract_batch_number(text),
        "net_weight": _regex(
            text,
            r"(?:Khoi luong tinh|Khoi luong|Khối lượng tịnh|Khối lượng|KL|Net weight|Trong luong|Trọng lượng)[:\s]*([\d.,]+\s*(?:x\s*)?[\d.,]*\s*(?:g|kg|ml|l|oz|G|KG|ML|L))",
            strict_noise=False,
        ),
        "origin": _regex(text, r"(?:Xuat xu|Xuất xứ|Made in|Origin)[:\s]+([^\n]+)"),
        "manufacturer": _regex(text, r"(?:Don vi san xuat|Pon vi san xuat|Nha san xuat|Đơn vị sản xuất|Nhà sản xuất|Manufacturer)[:\s]+([^\n]+)"),
        "distributor": _regex(text, r"(?:Nha phan phoi|Nhà phân phối|Distributor)[:\s]+([^\n]+)"),
        "usage": _extract_section(text, "usage") or _regex(
            text,
            r"(?:Cong dung|Cach dung|Công dụng|Cách dùng|Uses?|Usage)[:\s]+(.+?)(?:\n[A-ZÀ-Ỹa-zà-ỹ ]{3,}:|\Z)",
            dotall=True,
        ),
        "ingredients": _extract_section(text, "ingredients") or _regex(
            text,
            r"(?:Thanh phan|Thành phần|Ingredients?)[:\s]+(.+?)(?:\n[A-ZÀ-Ỹa-zà-ỹ ]{3,}:|\Z)",
            dotall=True,
        ),
        "warning": _extract_section(text, "warning") or _regex(
            text,
            r"(?:Thong tin canh bao|Canh bao|Thông tin cảnh báo|Cảnh báo|Warning)[:\s]+(.+?)(?:\n[A-ZÀ-Ỹa-zà-ỹ ]{3,}:|\Z)",
            dotall=True,
        ),
        "storage_conditions": _extract_section(text, "storage_conditions") or _regex(
            text,
            r"(?:Huong dan bao quan|Bao quan|Hướng dẫn bảo quản|Bảo quản|Storage)[:\s]+(.+?)(?:\n[A-ZÀ-Ỹa-zà-ỹ ]{3,}:|\Z)",
            dotall=True,
        ),
    }


def _guess_product_name(text: str) -> Optional[str]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    candidates = []

    for index, line in enumerate(lines[:30]):
        normalized = _normalize_ascii(line)
        if not any(keyword in normalized for keyword in PRODUCT_KEYWORDS):
            continue

        parts = [line]
        if _product_keyword_score(line) < 2 and index + 1 < len(lines):
            next_line = lines[index + 1].strip()
            if _looks_like_product_continuation(next_line):
                parts.append(next_line)

        value = _sanitize_value(" ".join(parts), strict_noise=True)
        if value and _looks_like_name(value):
            candidates.append(value)

    if not candidates:
        return None

    candidates.sort(key=lambda item: (_product_keyword_score(item), -abs(len(item) - 36)), reverse=True)
    return candidates[0]


def _guess_brand(text: str) -> Optional[str]:
    common_brands = ["Dạ Hương", "Da Huong", "DaHuong", "Raid", "TAITEC", "KOISU", "Vinamilk"]

    lower = text.lower()
    for brand in common_brands:
        normalized_brand = brand.lower()
        if normalized_brand in lower or normalized_brand.replace(" ", "") in lower.replace(" ", ""):
            if brand in {"Da Huong", "DaHuong"}:
                return "Dạ Hương"
            return brand

    return None


def _normalize_ascii(value: str) -> str:
    value = unicodedata.normalize("NFKD", value.lower())
    value = "".join(char for char in value if not unicodedata.combining(char))
    replacements = {
        "á": "a", "à": "a", "ả": "a", "ã": "a", "ạ": "a", "ă": "a", "ắ": "a", "ằ": "a", "ẳ": "a", "ẵ": "a", "ặ": "a", "â": "a", "ấ": "a", "ầ": "a", "ẩ": "a", "ẫ": "a", "ậ": "a",
        "đ": "d",
        "é": "e", "è": "e", "ẻ": "e", "ẽ": "e", "ẹ": "e", "ê": "e", "ế": "e", "ề": "e", "ể": "e", "ễ": "e", "ệ": "e",
        "í": "i", "ì": "i", "ỉ": "i", "ĩ": "i", "ị": "i",
        "ó": "o", "ò": "o", "ỏ": "o", "õ": "o", "ọ": "o", "ô": "o", "ố": "o", "ồ": "o", "ổ": "o", "ỗ": "o", "ộ": "o", "ơ": "o", "ớ": "o", "ờ": "o", "ở": "o", "ỡ": "o", "ợ": "o",
        "ú": "u", "ù": "u", "ủ": "u", "ũ": "u", "ụ": "u", "ư": "u", "ứ": "u", "ừ": "u", "ử": "u", "ữ": "u", "ự": "u",
        "ý": "y", "ỳ": "y", "ỷ": "y", "ỹ": "y", "ỵ": "y",
    }
    for src, dst in replacements.items():
        value = value.replace(src, dst)
    return re.sub(r"\s+", " ", value)


def _product_keyword_score(value: str) -> int:
    normalized = _normalize_ascii(value)
    return sum(1 for keyword in PRODUCT_KEYWORDS if keyword in normalized)


SECTION_ALIASES = {
    "usage": ("cong dung", "ceng dung", "cach dung", "huong dan su dung", "hudeng dan si dung"),
    "ingredients": ("thanh phan", "thanh phan day du", "ingredients"),
    "storage_conditions": ("bao quan", "huong dan bao quan", "hudeng dan bao quan"),
    "warning": ("canh bao", "thong tin canh", "ve sinh an toan", "suc khoe", "stic khde"),
}


def _extract_section(text: str, section_name: str) -> Optional[str]:
    aliases = SECTION_ALIASES[section_name]
    all_aliases = tuple(alias for group in SECTION_ALIASES.values() for alias in group)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    collected = []
    active = False

    for line in lines:
        normalized = _normalize_ascii(line).strip(" :-")
        is_target = _starts_with_any(normalized, aliases)
        is_other_heading = _starts_with_any(normalized, all_aliases) and not is_target

        if is_target:
            active = True
            remainder = _remove_heading_prefix(line, normalized, aliases)
            if remainder:
                collected.append(remainder)
            continue

        if active and (is_other_heading or _looks_like_section_boundary(normalized)):
            break

        if active:
            collected.append(line)

    value = " ".join(collected)
    return _sanitize_value(value, long_text=True, strict_noise=False)


def _starts_with_any(value: str, prefixes: tuple[str, ...]) -> bool:
    return any(value.startswith(prefix) for prefix in prefixes)


def _remove_heading_prefix(original: str, normalized: str, aliases: tuple[str, ...]) -> str:
    for alias in aliases:
        if normalized.startswith(alias):
            return original[len(alias):].strip(" :-")
    return original


def _looks_like_section_boundary(normalized: str) -> bool:
    boundary_prefixes = (
        "xuat xu",
        "xuat xt",
        "don vi san xuat",
        "pon vi san xuat",
        "dia chi",
        "so dk",
        "nsx",
        "hsd",
        "khoi luong",
        "khdilugng",
    )
    return _starts_with_any(normalized, boundary_prefixes)


def _looks_like_product_continuation(value: str) -> bool:
    value = _sanitize_value(value)
    if not value:
        return False
    if len(value) > 70:
        return False
    return _letter_ratio(value) >= 0.45 and _symbol_ratio(value) <= 0.18


def _extract_mfg_date(text: str) -> Optional[str]:
    patterns = [
        r"(?:NSX|Ngay san xuat|Ngày sản xuất|MFG|MFD)[:\s]+([0-9]{6,8}(?:\s+\d{1,2}:\d{2})?)",
        r"(?:NSX|Ngay san xuat|Ngày sản xuất|MFG|MFD)[:\s]+(\d{1,2}[\/\-.]\d{1,2}[\/\-.]\d{2,4})",
    ]

    for pattern in patterns:
        value = _regex(text, pattern, strict_noise=False)
        if value:
            return value

    return None


def _extract_exp_date(text: str) -> Optional[str]:
    patterns = [
        r"(?:HSD|Han su dung|Hạn sử dụng|EXP|Best before)[:\s]+([0-9]{6,8}(?:\s+\d{1,2}:\d{2})?)",
        r"(?:HSD|Han su dung|Hạn sử dụng|EXP|Best before)[:\s]+(\d{1,2}[\/\-.]\d{1,2}[\/\-.]\d{2,4})",
    ]

    for pattern in patterns:
        value = _regex(text, pattern, strict_noise=False)
        if value:
            return value

    return None


def _extract_batch_number(text: str) -> Optional[str]:
    value = _regex(text, r"(?:Lo|So lo|Lô|Số lô|Batch|Lot)[:\s#]+([A-Z0-9\-]+)", strict_noise=False)
    if value:
        return value

    value = _regex(text, r"NSX[:\s]+[0-9]{6,8}\s+([A-Z0-9\-]+)", strict_noise=False)
    if value:
        return value

    return None


def _regex(text: str, pattern: str, dotall: bool = False, strict_noise: bool = True) -> Optional[str]:
    flags = re.IGNORECASE | (re.DOTALL if dotall else 0)
    match = re.search(pattern, text, flags)
    if not match:
        return None

    value = match.group(1).strip()
    value = re.sub(r"\s+", " ", value)
    return _sanitize_value(value, long_text=dotall, strict_noise=strict_noise)


def _sanitize_value(value: Optional[str], long_text: bool = False, strict_noise: bool = True) -> Optional[str]:
    if not value:
        return None

    value = re.sub(r"\s+", " ", value).strip(" :-–—,.;")
    if not value:
        return None

    max_length = LONG_FIELD_MAX_LENGTH if long_text else SHORT_FIELD_MAX_LENGTH
    if len(value) > max_length:
        return None

    if strict_noise and _is_noisy_text(value, long_text=long_text):
        return None

    return value


def _looks_like_name(value: str) -> bool:
    value = _sanitize_value(value)
    if not value:
        return False

    if len(value) < 4 or len(value) > 90:
        return False

    if re.fullmatch(r"[\d\s:\/\-.]+", value):
        return False

    return _letter_ratio(value) >= 0.45 and _symbol_ratio(value) <= 0.25


def _looks_like_brand(value: str) -> bool:
    value = _sanitize_value(value)
    if not value:
        return False

    if len(value) < 3 or len(value) > 45:
        return False

    if value.upper() == value and len(value) <= 3:
        return False

    return _letter_ratio(value) >= 0.6 and _symbol_ratio(value) <= 0.15


def _is_noisy_text(value: str, long_text: bool = False) -> bool:
    if not value:
        return True

    if _symbol_ratio(value) > (0.35 if long_text else 0.22):
        return True

    tokens = value.split()
    if tokens:
        short_tokens = sum(1 for token in tokens if len(token.strip(string.punctuation)) <= 1)
        if short_tokens / len(tokens) > 0.35:
            return True

        noisy_tokens = sum(1 for token in tokens if re.search(r"[<>{}@$*_~=]{2,}", token))
        if noisy_tokens / len(tokens) > 0.12:
            return True

    if _letter_ratio(value) < (0.30 if long_text else 0.38):
        return True

    return False


def _letter_ratio(value: str) -> float:
    chars = [char for char in value if not char.isspace()]
    if not chars:
        return 0.0
    return sum(1 for char in chars if char.isalpha()) / len(chars)


def _symbol_ratio(value: str) -> float:
    chars = [char for char in value if not char.isspace()]
    if not chars:
        return 0.0
    allowed = set("/-.,:%()")
    symbols = sum(1 for char in chars if not char.isalnum() and char not in allowed)
    return symbols / len(chars)
