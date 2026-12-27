import hashlib
import io
import secrets
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.utils import timezone
from PIL import Image, UnidentifiedImageError

from .models import Evidence

MAX_FILES = 5
MAX_BYTES = 10 * 1024 * 1024
EXTENSIONS = {"image/jpeg": ".jpg", "image/png": ".png", "application/pdf": ".pdf"}


class UploadError(ValueError):
    pass


@dataclass
class CleanFile:
    content: bytes
    mime_type: str
    sha256: str


def sniff_mime(head):
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if head.startswith(b"%PDF-"):
        return "application/pdf"
    return None


def _strip_image_metadata(content, mime_type, name):
    fmt = "JPEG" if mime_type == "image/jpeg" else "PNG"
    try:
        with Image.open(io.BytesIO(content)) as image:
            image.load()
            if fmt == "JPEG" and image.mode not in ("RGB", "L"):
                image = image.convert("RGB")
            out = io.BytesIO()
            options = {"quality": 92} if fmt == "JPEG" else {}
            image.save(out, format=fmt, **options)
    except (UnidentifiedImageError, OSError, SyntaxError) as exc:
        raise UploadError(f"Не удалось прочитать изображение «{name}».") from exc
    return out.getvalue()


def clean_upload(upload):
    if upload.size > MAX_BYTES:
        raise UploadError(f"Файл «{upload.name}» больше 10 МБ.")
    content = upload.read()
    if len(content) > MAX_BYTES:
        raise UploadError(f"Файл «{upload.name}» больше 10 МБ.")

    mime_type = sniff_mime(content[:16])
    if mime_type is None:
        raise UploadError(f"Файл «{upload.name}»: допустимы только JPEG, PNG и PDF.")
    if mime_type != "application/pdf":
        content = _strip_image_metadata(content, mime_type, upload.name)

    return CleanFile(content=content, mime_type=mime_type, sha256=hashlib.sha256(content).hexdigest())


def validate_uploads(uploads):
    if len(uploads) > MAX_FILES:
        return [], [f"Можно приложить не больше {MAX_FILES} файлов."]
    cleaned, errors = [], []
    for upload in uploads:
        try:
            cleaned.append(clean_upload(upload))
        except UploadError as error:
            errors.append(str(error))
    return cleaned, errors


def evidence_path(evidence):
    return Path(settings.PRIVATE_MEDIA_ROOT) / evidence.storage_key


def store_evidence(report, files):
    root = Path(settings.PRIVATE_MEDIA_ROOT)
    root.mkdir(parents=True, exist_ok=True)
    stored = []
    for clean in files:
        key = secrets.token_hex(24) + EXTENSIONS[clean.mime_type]
        (root / key).write_bytes(clean.content)
        stored.append(
            Evidence.objects.create(
                report=report,
                storage_key=key,
                mime_type=clean.mime_type,
                size_bytes=len(clean.content),
                sha256=clean.sha256,
                delete_after=timezone.now() + timedelta(days=settings.EVIDENCE_RETENTION_DAYS),
            )
        )
    return stored
