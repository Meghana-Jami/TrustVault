
import os
import warnings

from django.core.exceptions import ValidationError
from PIL import Image, ImageSequence
from pypdf import PdfReader


MAX_FILE_SIZE = 10 * 1024 * 1024

# Image safety limits
MAX_IMAGE_PIXELS = 20_000_000
MAX_TOTAL_IMAGE_PIXELS = 40_000_000

ALLOWED_FORMATS = {
    ".pdf": "PDF",
    ".jpg": "JPEG",
    ".jpeg": "JPEG",
    ".png": "PNG",
    ".gif": "GIF",
    ".webp": "WEBP",
}


def validate_document_file(uploaded_file):
    if not uploaded_file:
        raise ValidationError("A file is required.")

    if uploaded_file.size == 0:
        raise ValidationError("Empty files are not allowed.")

    if uploaded_file.size > MAX_FILE_SIZE:
        raise ValidationError("File size must not exceed 10 MB.")

    extension = os.path.splitext(uploaded_file.name)[1].lower()
    expected_format = ALLOWED_FORMATS.get(extension)

    if not expected_format:
        raise ValidationError("Unsupported file type.")

    try:
        uploaded_file.seek(0)

        if expected_format == "PDF":
            reader = PdfReader(uploaded_file, strict=True)

            if reader.is_encrypted:
                raise ValidationError(
                    "Encrypted PDF files are not allowed."
                )

            # Force page-tree parsing to detect malformed PDFs.
            len(reader.pages)

        else:
            # First pass: verify image structure and format.
            with warnings.catch_warnings():
                warnings.simplefilter(
                    "error",
                    Image.DecompressionBombWarning,
                )

                with Image.open(uploaded_file) as image:
                    if image.format != expected_format:
                        raise ValidationError(
                            "File extension does not match its content."
                        )

                    image.verify()

            # Second pass: decode every frame and enforce pixel limits.
            uploaded_file.seek(0)

            total_pixels = 0

            with warnings.catch_warnings():
                warnings.simplefilter(
                    "error",
                    Image.DecompressionBombWarning,
                )

                with Image.open(uploaded_file) as image:
                    if image.format != expected_format:
                        raise ValidationError(
                            "File extension does not match its content."
                        )

                    for frame in ImageSequence.Iterator(image):
                        frame_pixels = frame.width * frame.height

                        if frame_pixels > MAX_IMAGE_PIXELS:
                            raise ValidationError(
                                "Image dimensions exceed the allowed limit."
                            )

                        total_pixels += frame_pixels

                        if total_pixels > MAX_TOTAL_IMAGE_PIXELS:
                            raise ValidationError(
                                "Total image dimensions exceed the allowed limit."
                            )

                        frame.load()

    except ValidationError:
        raise

    except Exception as exc:
        raise ValidationError(
            "Invalid or corrupted document file."
        ) from exc

    finally:
        uploaded_file.seek(0)

    return uploaded_file
