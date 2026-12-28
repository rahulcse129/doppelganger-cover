"""Bounded single-page image/PDF ingestion. Never performs OCR or text extraction."""

from dataclasses import dataclass
import io
import math
from pathlib import Path
import warnings

from PIL import Image

from src.phase1 import SetupError, digest


@dataclass(frozen=True)
class IngestedDocument:
    original_sha256: str
    image_sha256: str
    image_path: Path
    source_format: str
    width: int
    height: int


def ingest_document(path, output_dir, max_bytes=20 * 1024**2, max_pixels=20_000_000):
    path, output_dir = Path(path), Path(output_dir)
    try:
        with path.open("rb") as stream:
            data = stream.read(max_bytes + 1)
    except OSError:
        raise SetupError("INVALID_FILE", "Cannot read input file") from None
    if not data or len(data) > max_bytes:
        raise SetupError("INVALID_FILE", "Empty input or input exceeds byte limit")
    source_sha = digest(data)
    try:
        if data.startswith(b"%PDF-"):
            try:
                import pymupdf as fitz
            except ImportError:
                raise SetupError("PDF_SUPPORT_MISSING", "Install requirements-pdf.txt for PDF rasterization") from None
            with fitz.open(stream=data, filetype="pdf") as document:
                if document.needs_pass or document.page_count != 1:
                    raise SetupError("INVALID_FILE", "PDF must be unencrypted and exactly one page")
                page = document[0]
                scale = 150 / 72
                width, height = math.ceil(page.rect.width * scale), math.ceil(page.rect.height * scale)
                if width <= 0 or height <= 0 or width * height > max_pixels:
                    raise SetupError("INVALID_FILE", "PDF raster exceeds pixel limit")
                pixmap = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
                data = pixmap.tobytes("png")
                width, height = pixmap.width, pixmap.height
            source_format, suffix = "PDF", ".png"
        else:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(io.BytesIO(data)) as image:
                    source_format = image.format
                    width, height = image.size
                    if source_format not in {"PNG", "JPEG"} or getattr(image, "n_frames", 1) != 1:
                        raise SetupError("INVALID_FILE", "Only single-frame PNG/JPEG and single-page PDF are supported")
                    if width * height > max_pixels:
                        raise SetupError("INVALID_FILE", "Image exceeds pixel limit")
                    image.verify()
                # Verify compressed pixel data as well as container structure.
                with Image.open(io.BytesIO(data)) as image:
                    image.load()
            suffix = ".png" if source_format == "PNG" else ".jpg"
    except SetupError:
        raise
    except Exception:
        raise SetupError("INVALID_FILE", "Invalid or unsupported image/PDF data") from None
    if width * height > max_pixels:
        raise SetupError("INVALID_FILE", "Rendered image exceeds pixel limit")
    output_dir.mkdir(parents=True, exist_ok=True)
    image_sha = digest(data)
    destination = output_dir / (image_sha + suffix)
    if destination.exists() and destination.read_bytes() != data:
        raise SetupError("INVALID_FILE", "Immutable input copy changed")
    if not destination.exists():
        destination.write_bytes(data)
    return IngestedDocument(source_sha, image_sha, destination, source_format, width, height)
