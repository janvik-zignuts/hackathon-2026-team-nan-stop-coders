import io
import zipfile
from pathlib import PurePosixPath

from src.files.constants import FILENAME_MAX_LENGTH, FileExtension

# A PDF may have a few other bytes before its marker
PDF_MARKER = b"%PDF-"
PDF_MARKER_RANGE = 1024
DOCX_MAIN_PART = "word/document.xml"
SHEET_MAIN_PART = "xl/workbook.xml"
IMAGE_MARKERS = {
    ".png": b"\x89PNG\r\n\x1a\n",
    ".jpg": b"\xff\xd8\xff",
    ".jpeg": b"\xff\xd8\xff",
}


def _is_docx(content: bytes) -> bool:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            return DOCX_MAIN_PART in archive.namelist()
    except zipfile.BadZipFile:
        return False


def detect_extension(filename: str, content: bytes) -> FileExtension | None:
    """Return the type when the name and the content agree, otherwise None."""
    suffix = PurePosixPath(filename.lower()).suffix
    if suffix == FileExtension.PDF and PDF_MARKER in content[:PDF_MARKER_RANGE]:
        return FileExtension.PDF
    if suffix == FileExtension.DOCX and _is_docx(content):
        return FileExtension.DOCX
    return None


def _is_sheet(content: bytes) -> bool:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            return SHEET_MAIN_PART in archive.namelist()
    except zipfile.BadZipFile:
        return False


def _is_text(content: bytes) -> bool:
    try:
        return "\x00" not in content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return False


def detect_work_extension(filename: str, content: bytes) -> str | None:
    """Like `detect_extension`, for every type that a work task can use."""
    suffix = PurePosixPath(filename.lower()).suffix
    if suffix == ".xlsx":
        is_right = _is_sheet(content)
    elif suffix == ".csv":
        is_right = _is_text(content)
    elif suffix == ".webp":
        is_right = content[:4] == b"RIFF" and content[8:12] == b"WEBP"
    elif suffix in IMAGE_MARKERS:
        is_right = content.startswith(IMAGE_MARKERS[suffix])
    else:
        return detect_extension(filename, content)
    return suffix if is_right else None


def clean_filename(filename: str, extension: str) -> str:
    """Drop folders and control characters, and shorten the name to fit its column."""
    name = filename.replace("\\", "/").rsplit("/", 1)[-1]
    name = "".join(char for char in name if char.isprintable())
    stem = name[: -len(extension)].strip()[: FILENAME_MAX_LENGTH - len(extension)]
    return f"{stem or 'file'}{extension}"
