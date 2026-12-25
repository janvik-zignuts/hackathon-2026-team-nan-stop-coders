import io
import zipfile
from pathlib import PurePosixPath

from src.files.constants import FILENAME_MAX_LENGTH, FileExtension

# A PDF may have a few other bytes before its marker
PDF_MARKER = b"%PDF-"
PDF_MARKER_RANGE = 1024
DOCX_MAIN_PART = "word/document.xml"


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


def clean_filename(filename: str, extension: FileExtension) -> str:
    """Drop folders and control characters, and shorten the name to fit its column."""
    name = filename.replace("\\", "/").rsplit("/", 1)[-1]
    name = "".join(char for char in name if char.isprintable())
    stem = name[: -len(extension)].strip()[: FILENAME_MAX_LENGTH - len(extension)]
    return f"{stem or 'file'}{extension}"
