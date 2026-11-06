"""Checks uploaded photos and rebuilds them, so nothing but the picture itself is ever kept."""

from io import BytesIO
from uuid import uuid4

from django.core.files.base import ContentFile
from django.utils.translation import gettext as _
from PIL import Image, ImageOps, UnidentifiedImageError
from rest_framework import serializers

MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 40_000_000
MAX_SIDE = 1600
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}


def clean_photo(upload):
    """Return a new JPEG, free of location and other hidden data, or refuse the file."""
    if upload.size > MAX_BYTES:
        raise serializers.ValidationError(_("Choose a photo smaller than 5 MB."))
    refused = serializers.ValidationError(_("Choose a JPEG, PNG or WebP photo."))
    try:
        with Image.open(upload) as image:
            if image.format not in ALLOWED_FORMATS:
                raise refused
            if image.width * image.height > MAX_PIXELS:
                raise serializers.ValidationError(_("This photo's dimensions are too large."))
            # Rotate first, because the rotation is stored in the data about to be removed.
            rotated = ImageOps.exif_transpose(image)
            picture = rotated.convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        raise refused from None

    picture.thumbnail((MAX_SIDE, MAX_SIDE))
    # A brand-new image holds only its pixels, so no location or camera data can come across.
    clean = Image.new("RGB", picture.size)
    clean.paste(picture)
    output = BytesIO()
    clean.save(output, format="JPEG", quality=85, optimize=True)
    return ContentFile(output.getvalue(), name=f"{uuid4().hex}.jpg")
