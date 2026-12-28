"""Bounded validation and atomic storage for owner-uploaded campaign media."""
from __future__ import annotations

import fcntl
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import uuid
import warnings
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from PIL import Image, ImageFile, ImageSequence
from pypdf import PdfReader

ALLOWED_UPLOADS = {
    "image/jpeg": ("jpg", "image"),
    "image/png": ("png", "image"),
    "image/webp": ("webp", "image"),
    "image/gif": ("gif", "image"),
    "video/mp4": ("mp4", "video"),
    "video/webm": ("webm", "video"),
    "application/pdf": ("pdf", "file"),
}
MAX_UPLOAD_BYTES = int(os.getenv("JUICED_AD_MEDIA_MAX_FILE_BYTES", str(50 * 1024 * 1024)))
TOTAL_STORAGE_BYTES = int(os.getenv("JUICED_AD_MEDIA_TOTAL_BYTES", str(500 * 1024 * 1024)))
MAX_IMAGE_DIMENSION = int(os.getenv("JUICED_AD_MEDIA_MAX_IMAGE_DIMENSION", "8192"))
MAX_IMAGE_PIXELS = int(os.getenv("JUICED_AD_MEDIA_MAX_IMAGE_PIXELS", "20000000"))
MAX_GIF_FRAMES = int(os.getenv("JUICED_AD_MEDIA_MAX_GIF_FRAMES", "100"))
MAX_PDF_PAGES = int(os.getenv("JUICED_AD_MEDIA_MAX_PDF_PAGES", "200"))
MAX_VIDEO_PIXELS = int(os.getenv("JUICED_AD_MEDIA_MAX_VIDEO_PIXELS", "20000000"))
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
ImageFile.LOAD_TRUNCATED_IMAGES = False


class MediaValidationError(ValueError):
    """The uploaded bytes are malformed, unsafe, or do not match the declared type."""


class MediaValidationUnavailable(RuntimeError):
    """A required media inspection tool is not installed."""


class MediaQuotaExceeded(ValueError):
    """The configured media storage quota would be exceeded."""


def _reject_trailing_image_payload(raw: bytes, mime: str) -> None:
    # Reject bytes appended after the actual image container.
    if mime == "image/jpeg" and not raw.endswith(b"\xff\xd9"):
        raise MediaValidationError("JPEG must end at its EOI marker")
    if mime == "image/gif" and not raw.endswith(b";"):
        raise MediaValidationError("GIF must end at its trailer marker")
    if mime == "image/webp":
        if len(raw) < 12 or raw[:4] != b"RIFF" or raw[8:12] != b"WEBP":
            raise MediaValidationError("Invalid WebP container")
        if int.from_bytes(raw[4:8], "little") + 8 != len(raw):
            raise MediaValidationError("WebP contains trailing or truncated data")
    if mime == "image/png":
        offset = 8
        while offset + 12 <= len(raw):
            chunk_length = int.from_bytes(raw[offset:offset + 4], "big")
            chunk_type = raw[offset + 4:offset + 8]
            chunk_end = offset + 12 + chunk_length
            if chunk_end > len(raw):
                raise MediaValidationError("PNG chunk is truncated")
            if chunk_type == b"IEND":
                if chunk_length != 0 or chunk_end != len(raw):
                    raise MediaValidationError("PNG contains trailing or malformed data")
                return
            offset = chunk_end
        raise MediaValidationError("PNG is missing its IEND marker")


@contextmanager
def media_storage_lock(folder: Path):
    folder = Path(folder)
    if folder.is_symlink():
        raise MediaValidationError("Media storage directory must not be a symlink")
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(folder, 0o700)
    lock_fd = os.open(folder / ".upload.lock", os.O_CREAT | os.O_RDWR, 0o600)
    try:
        os.fchmod(lock_fd, 0o600)
        fcntl.flock(lock_fd, fcntl.LOCK_EX)
        yield
    finally:
        fcntl.flock(lock_fd, fcntl.LOCK_UN)
        os.close(lock_fd)


def _validate_image(raw: bytes, mime: str) -> dict:
    expected = {"image/jpeg": "JPEG", "image/png": "PNG", "image/webp": "WEBP", "image/gif": "GIF"}[mime]
    try:
        _reject_trailing_image_payload(raw, mime)
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as image:
                if image.format != expected:
                    raise MediaValidationError("Image content does not match its declared type")
                width, height = image.size
                frames = int(getattr(image, "n_frames", 1))
                if width < 1 or height < 1 or max(width, height) > MAX_IMAGE_DIMENSION:
                    raise MediaValidationError("Image dimensions exceed the allowed limit")
                if width * height > MAX_IMAGE_PIXELS:
                    raise MediaValidationError("Image pixel count exceeds the allowed limit")
                if frames > MAX_GIF_FRAMES:
                    raise MediaValidationError("Animated image contains too many frames")
                image.verify()
            # Reopen and decode every frame. verify() checks container integrity,
            # while load() forces decompression of pixel data before storage.
            with Image.open(io.BytesIO(raw)) as image:
                total_pixels = 0
                for frame in ImageSequence.Iterator(image):
                    total_pixels += frame.width * frame.height
                    if total_pixels > MAX_IMAGE_PIXELS * 5:
                        raise MediaValidationError("Animated image exceeds the decoded pixel budget")
                    frame.load()
        return {"width": width, "height": height, "frame_count": frames}
    except MediaValidationError:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning, OSError, ValueError) as exc:
        raise MediaValidationError("Image file is malformed or exceeds safe decode limits") from exc


def _validate_pdf(raw: bytes) -> dict:
    if not raw.startswith(b"%PDF-") or not raw.rstrip().endswith(b"%%EOF"):
        raise MediaValidationError("PDF header or EOF marker is invalid")
    try:
        reader = PdfReader(io.BytesIO(raw), strict=True)
        if reader.is_encrypted:
            raise MediaValidationError("Encrypted PDF files are not accepted")
        page_count = len(reader.pages)
        if page_count < 1 or page_count > MAX_PDF_PAGES:
            raise MediaValidationError("PDF page count exceeds the allowed limit")
        # Force page-tree access so truncated or malformed cross-reference data
        # is rejected before the file is made available to kiosks.
        for page in reader.pages:
            _ = page.mediabox
        return {"page_count": page_count}
    except MediaValidationError:
        raise
    except Exception as exc:
        raise MediaValidationError("PDF file is malformed or incomplete") from exc


def _validate_video(raw: bytes, mime: str) -> dict:
    ffprobe = shutil.which(os.getenv("JUICED_FFPROBE_PATH", "ffprobe"))
    if not ffprobe:
        raise MediaValidationUnavailable("Video uploads require ffprobe to be installed on the server")
    suffix = ".mp4" if mime == "video/mp4" else ".webm"
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(prefix="juiced-media-", suffix=suffix, delete=False) as temp:
            temp.write(raw)
            temp.flush()
            temp_path = temp.name
        result = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries",
             "format=format_name:stream=codec_type,width,height", "-of", "json", temp_path],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, timeout=8, check=False,
        )
        if result.returncode != 0:
            raise MediaValidationError("Video container is malformed or incomplete")
        parsed = json.loads(result.stdout)
        formats = set(parsed.get("format", {}).get("format_name", "").split(","))
        expected = {"mp4", "mov"} if mime == "video/mp4" else {"webm", "matroska"}
        if not formats.intersection(expected):
            raise MediaValidationError("Video container does not match its declared type")
        streams = [s for s in parsed.get("streams", []) if s.get("codec_type") == "video"]
        if not streams:
            raise MediaValidationError("Video file has no video stream")
        for stream in streams:
            width, height = int(stream.get("width") or 0), int(stream.get("height") or 0)
            if width < 1 or height < 1 or width * height > MAX_VIDEO_PIXELS:
                raise MediaValidationError("Video dimensions exceed the allowed limit")
        return {"video_stream_count": len(streams)}
    except subprocess.TimeoutExpired as exc:
        raise MediaValidationError("Video inspection exceeded its time limit") from exc
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        if isinstance(exc, MediaValidationError):
            raise
        raise MediaValidationError("Video container could not be inspected") from exc
    finally:
        if temp_path:
            try:
                os.unlink(temp_path)
            except FileNotFoundError:
                pass


def validate_media(raw: bytes, mime: str) -> dict:
    if not isinstance(raw, bytes) or not raw:
        raise MediaValidationError("Uploaded file is empty")
    if len(raw) > MAX_UPLOAD_BYTES:
        raise MediaQuotaExceeded("File exceeds the configured per-file limit")
    if mime not in ALLOWED_UPLOADS:
        raise MediaValidationError("Unsupported media type")
    if mime.startswith("image/"):
        details = _validate_image(raw, mime)
    elif mime == "application/pdf":
        details = _validate_pdf(raw)
    else:
        details = _validate_video(raw, mime)
    extension, media_type = ALLOWED_UPLOADS[mime]
    return {
        "content_type": mime,
        "media_type": media_type,
        "extension": extension,
        "size_bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "validated_at": datetime.now(timezone.utc).isoformat(),
        **details,
    }


def _atomic_write(path: Path, data: bytes) -> None:
    fd, temp_name = tempfile.mkstemp(prefix=".juiced-upload-", dir=path.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_name, path)
    except Exception:
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass
        raise


def save_media_upload(raw: bytes, mime: str, folder: Path,
                      total_limit: int = TOTAL_STORAGE_BYTES) -> tuple[str, dict]:
    metadata = validate_media(raw, mime)
    folder = Path(folder)
    with media_storage_lock(folder):
        current_bytes = sum(
            p.stat().st_size for p in folder.iterdir()
            if p.is_file() and not p.is_symlink()
            and p.suffix.lower() in {".jpg", ".png", ".webp", ".gif", ".mp4", ".webm", ".pdf"}
        )
        if current_bytes + len(raw) > total_limit:
            raise MediaQuotaExceeded("Campaign media storage quota would be exceeded")
        filename = uuid.uuid4().hex + "." + metadata["extension"]
        media_path = folder / filename
        metadata_path = media_path.with_suffix(".json")
        metadata["filename"] = filename
        try:
            _atomic_write(media_path, raw)
            _atomic_write(metadata_path, (json.dumps(metadata, sort_keys=True) + "\n").encode())
        except Exception:
            for path in (media_path, metadata_path):
                try:
                    path.unlink()
                except FileNotFoundError:
                    pass
            raise
        return filename, metadata


def load_media_metadata(media_path: Path, content: bytes | None = None) -> dict | None:
    metadata_path = media_path.with_suffix(".json")
    if not metadata_path.exists():
        return None
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        expected = ALLOWED_UPLOADS.get(metadata.get("content_type"))
        if not expected or expected[0] != media_path.suffix.lstrip(".").lower():
            raise MediaValidationError("Media metadata is invalid")
        if metadata.get("size_bytes") != media_path.stat().st_size:
            raise MediaValidationError("Media metadata size does not match the stored file")
        if content is None:
            content = media_path.read_bytes()
        if hashlib.sha256(content).hexdigest() != metadata.get("sha256"):
            raise MediaValidationError("Media checksum does not match its metadata")
        return metadata
    except MediaValidationError:
        raise
    except Exception as exc:
        raise MediaValidationError("Media metadata is missing or invalid") from exc

def cleanup_orphaned_media(folder: Path, referenced_urls: set[str],
                           older_than_seconds: int, *, apply: bool = False,
                           now_timestamp: float | None = None) -> list[dict]:
    if older_than_seconds < 0:
        raise ValueError("older_than_seconds must be non-negative")
    folder = Path(folder)
    if not folder.exists():
        return []
    now_value = datetime.now(timezone.utc).timestamp() if now_timestamp is None else now_timestamp
    candidates = []
    allowed_suffixes = {".jpg", ".png", ".webp", ".gif", ".mp4", ".webm", ".pdf"}
    with media_storage_lock(folder):
        if callable(referenced_urls):
            referenced_urls = referenced_urls()
        referenced_names = {
            Path(urlparse(value).path).name for value in referenced_urls
            if urlparse(value).path.startswith("/uploads/ads/")
        }
        for media_path in folder.iterdir():
            if media_path.is_symlink() or not media_path.is_file():
                continue
            if media_path.suffix.lower() not in allowed_suffixes:
                continue
            if not re.fullmatch(r"[0-9a-f]{32}\.(jpg|png|webp|gif|mp4|webm|pdf)", media_path.name):
                continue
            if media_path.name in referenced_names:
                continue
            age_seconds = now_value - media_path.stat().st_mtime
            if age_seconds < older_than_seconds:
                continue
            record = {"filename": media_path.name, "size_bytes": media_path.stat().st_size}
            candidates.append(record)
            if apply:
                media_path.with_suffix(".json").unlink(missing_ok=True)
                media_path.unlink(missing_ok=True)
    return candidates

