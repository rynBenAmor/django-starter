import json
import logging
import os
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from django.core.files.uploadedfile import UploadedFile
from PIL import Image

logger = logging.getLogger(__name__)

_IMAGE_EXT_FORMATS = {
    ".jpg": {"JPEG"},
    ".jpeg": {"JPEG"},
    ".png": {"PNG"},
    ".webp": {"WEBP"},
    ".gif": {"GIF"},
}


def safe_to_decimal(value, max_digits=10, decimal_places=3) -> Decimal:
    """
    Safely convert any value to Decimal, clip to [0, max_value], and quantize.
    """
    try:
        max_digits = int(max_digits)
        decimal_places = int(decimal_places)
    except (ValueError, TypeError):
        raise ValueError("max_digits and decimal_places must be integers")

    if max_digits <= decimal_places:
        raise ValueError("max_digits must be greater than decimal_places")

    try:
        value = Decimal(str(value))
    except (ValueError, TypeError, InvalidOperation):
        value = Decimal("0")

    int_part = "9" * (max_digits - decimal_places)
    frac_part = "9" * decimal_places
    max_value = Decimal(f"{int_part}.{frac_part}")

    if value > max_value:
        value = max_value
    elif value < 0:
        value = Decimal("0")

    try:
        quantizer = Decimal(f"1e-{decimal_places}")
        value = value.quantize(quantizer, rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError):
        value = max_value

    return value


def safe_json_parse(data: str, default=None):
    """Safely parse a JSON string, returning ``default`` on failure."""
    try:
        return json.loads(data)
    except (ValueError, TypeError):
        return default


def is_valid_json(json_str: str) -> bool:
    try:
        json.loads(json_str)
        return True
    except (ValueError, TypeError):
        return False


def is_safe_upload(file: UploadedFile, max_size_mb: int = 10, allowed_types=None) -> bool:
    """
    Validates uploaded files by extension, MIME type, size limit, and real file content
    (Pillow format verification for images, ``%PDF-`` magic header for PDFs).
    """
    allowed_types = allowed_types or {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".pdf": "application/pdf",
    }

    ext = os.path.splitext(file.name)[1].lower()
    mime = file.content_type

    if ext not in allowed_types or mime != allowed_types[ext]:
        return False

    if file.size > max_size_mb * 1024 * 1024:
        return False

    if allowed_types[ext].startswith("image/"):
        try:
            with Image.open(file) as img:
                fmt = (img.format or "").upper()
                img.verify()
            expected_formats = _IMAGE_EXT_FORMATS.get(ext)
            if expected_formats and fmt not in expected_formats:
                return False
        except Exception:
            return False
        finally:
            file.seek(0)
    elif ext == ".pdf":
        try:
            header = file.read(5)
            if header != b"%PDF-":
                return False
        except Exception:
            return False
        finally:
            file.seek(0)

    return True
