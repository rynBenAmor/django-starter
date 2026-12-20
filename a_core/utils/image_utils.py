import logging

from django.core.exceptions import ValidationError
from django.core.files import File
from django.core.files.uploadedfile import InMemoryUploadedFile
from PIL import Image, ImageOps

logger = logging.getLogger(__name__)


def _suggest_dimensions(
    aspect_ratio: float,
    number_of_suggestions: int = 2,
    base_size: int = 400,
    ratio_type: str = "width/height",
) -> list[str]:
    suggestions = []
    for i in range(1, number_of_suggestions + 1):
        if ratio_type == "width/height":
            width = int(base_size * i)
            height = max(1, int(width / aspect_ratio))
        else:
            height = int(base_size * i)
            width = max(1, int(height / aspect_ratio))
        suggestions.append(f"{width}x{height}")
    return suggestions


def validate_image_aspectratio(
    image_field: File | InMemoryUploadedFile,
    min_ratio: float = 1.3,
    max_ratio: float = 1.6,
    label: str = "L'image",
    portrait_required: bool = False,
    landscape_required: bool = False,
    ratio_type: str = "width/height",
):
    """
    Validate that an uploaded image matches orientation and aspect-ratio bounds.
    Resets the file pointer via ``seek(0)`` after inspection so downstream saves work.
    """
    if not image_field:
        return None

    try:
        with Image.open(image_field) as img:
            transposed = ImageOps.exif_transpose(img)
            width, height = transposed.size
            aspect_ratio = round(
                (width / height) if ratio_type == "width/height" else (height / width),
                3,
            )
    except Exception as exc:
        logger.warning("Failed to open image for validation: %s", exc)
        raise ValidationError(f"{label} est invalide ou corrompue.")
    finally:
        if hasattr(image_field, "seek"):
            try:
                image_field.seek(0)
            except Exception:
                pass

    if portrait_required and height <= width:
        raise ValidationError(f"{label} doit être verticale (hauteur > largeur).")
    if landscape_required and width <= height:
        raise ValidationError(f"{label} doit être horizontale (largeur > hauteur).")

    if not (min_ratio <= aspect_ratio <= max_ratio):
        target_ratio = (min_ratio + max_ratio) / 2
        ratio_label = "largeur/hauteur" if ratio_type == "width/height" else "hauteur/largeur"
        suggestions = ", ".join(_suggest_dimensions(target_ratio, 3, 800, ratio_type))
        raise ValidationError(
            f"{label} doit avoir un ratio {ratio_label} compris entre {min_ratio} et {max_ratio}. "
            f"Ratio actuel : {aspect_ratio}. "
            f"Suggestions de dimensions : {suggestions}."
        )

    return aspect_ratio
