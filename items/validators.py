from datetime import timedelta

from django.core.exceptions import ValidationError
from django.utils import timezone
from PIL import Image

MAX_DAYS_AGO = 365


def validate_item_date(value):
    """The date an item was lost or found: not in the future, at most 365 days ago."""
    today = timezone.localdate()
    if value > today:
        raise ValidationError("The date can't be in the future.", code="future_date")
    if value < today - timedelta(days=MAX_DAYS_AGO):
        raise ValidationError(
            f"The date can't be more than {MAX_DAYS_AGO} days ago.", code="date_too_old"
        )


MAX_PHOTO_BYTES = 5 * 1024 * 1024
ALLOWED_PHOTO_FORMATS = {"JPEG", "PNG", "GIF", "WEBP"}


def validate_item_photo(value):
    """Photos: JPEG, PNG, GIF or WebP, at most 5 MB."""
    # Only check new uploads; a photo already in storage passed when it was uploaded.
    if getattr(value, "_committed", True):
        return
    if value.size > MAX_PHOTO_BYTES:
        raise ValidationError("The photo must be 5 MB or smaller.", code="photo_too_large")
    # forms.ImageField has already opened the upload with Pillow and kept the image on it.
    image = getattr(value.file, "image", None)
    if image is None:
        position = value.tell()
        try:
            image = Image.open(value)
        except Exception:
            image = None
        value.seek(position)
    if image is None or image.format not in ALLOWED_PHOTO_FORMATS:
        raise ValidationError(
            "The photo must be a JPEG, PNG, GIF or WebP image.", code="photo_bad_type"
        )
