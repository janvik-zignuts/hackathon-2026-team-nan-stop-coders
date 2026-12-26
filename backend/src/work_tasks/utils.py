"""Checks and text of files that candidates hand in."""

import io
import logging
import zipfile
from collections.abc import Collection
from typing import Any

from openpyxl import load_workbook
from PIL import Image, ImageOps

from src.candidates.utils import extract_text
from src.files.utils import detect_work_extension
from src.rounds.constants import FileType
from src.work_tasks.constants import (
    EXTENSIONS,
    MAX_PICTURE_PIXELS,
    MAX_SHEET_COLUMNS,
    MAX_SHEET_ROWS,
    MAX_SHEET_UNPACKED,
    PICTURE_SIDE,
)
from src.work_tasks.models import WorkSubmission

logger = logging.getLogger(__name__)

# A longer text is cut, so one file cannot fill the whole AI request
MAX_TEXT = 30_000


def list_code_answers(saved: WorkSubmission) -> list[dict[str, Any]]:
    """`{problem, language, code}` for each problem with code, in order."""
    if saved.code_answers:
        return sorted(saved.code_answers, key=lambda row: row["problem"])
    # Saved when a task could have only one problem
    if saved.code.strip():
        return [{"problem": 1, "language": saved.language, "code": saved.code}]
    return []


def list_extensions(types: Collection[str]) -> list[str]:
    return [
        extension
        for kind, extensions in EXTENSIONS.items()
        if kind in types
        for extension in extensions
    ]


def find_extension(
    filename: str, content: bytes, types: Collection[FileType]
) -> str | None:
    """The type when it is allowed, and the name and the content agree."""
    extension = detect_work_extension(filename, content)
    return extension if extension in list_extensions(types) else None


def read_text(content: bytes, extension: str) -> str:
    """The text for the AI, or empty. Slow and blocking, so run it in a thread."""
    if extension == ".csv":
        text = content.decode("utf-8-sig", errors="replace")
    elif extension in (".pdf", ".docx"):
        text = extract_text(content, extension)
    elif extension == ".xlsx":
        text = read_sheets(content)
    else:
        return ""
    return text.replace("\x00", "")[:MAX_TEXT]


def read_sheets(content: bytes) -> str:
    """Every filled cell of an Excel file with its place, and its formula if it has one.

    Empty when it has none or cannot be read. Stops at the limit.
    """
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            if sum(part.file_size for part in archive.infolist()) > MAX_SHEET_UNPACKED:
                logger.warning("An Excel file was not read: it unpacks to a large file")
                return ""
        return _join_cells(content)
    except Exception as exc:
        # A broken file can fail in many ways. The message could hold its text
        logger.warning("An Excel file could not be read: %s", type(exc).__name__)
        return ""


def _join_cells(content: bytes) -> str:
    # Excel saves a formula and its last result apart, so the file is opened twice
    values = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    formulas = load_workbook(io.BytesIO(content), read_only=True)
    lines: list[str] = []
    size = 0
    has_cells = False
    try:
        for sheet, formula_sheet in zip(
            values.worksheets, formulas.worksheets, strict=True
        ):
            lines.append(f"Sheet: {sheet.title}")
            for row, formula_row in zip(
                sheet.iter_rows(max_row=MAX_SHEET_ROWS, max_col=MAX_SHEET_COLUMNS),
                formula_sheet.iter_rows(
                    max_row=MAX_SHEET_ROWS, max_col=MAX_SHEET_COLUMNS
                ),
                strict=False,
            ):
                cells = [
                    _describe_cell(formula.coordinate, cell.value, formula.value)
                    for cell, formula in zip(row, formula_row, strict=False)
                    if formula.value is not None
                ]
                if not cells:
                    continue
                has_cells = True
                lines.append(" | ".join(cells))
                size += len(lines[-1])
                if size >= MAX_TEXT:
                    return "\n".join(lines)
    finally:
        values.close()
        formulas.close()
    return "\n".join(lines) if has_cells else ""


def _describe_cell(place: str, value: object, formula: object) -> str:
    # Some formulas are objects that hold their text
    formula = getattr(formula, "text", formula)
    is_formula = isinstance(formula, str) and formula.startswith("=")
    if not is_formula or value is None:
        return f"{place}: {formula}"
    return f"{place}: {value} ({formula})"


def prepare_picture(content: bytes) -> bytes | None:
    """A smaller JPEG for the AI, or None when it cannot be opened.

    Slow and blocking, so run it in a thread. Hidden data, such as where a photo was
    taken, is left out.
    """
    try:
        with Image.open(io.BytesIO(content), formats=("PNG", "JPEG", "WEBP")) as opened:
            # From the header, before the pixels fill the memory
            if opened.width * opened.height > MAX_PICTURE_PIXELS:
                return None
            picture = ImageOps.exif_transpose(opened).convert("RGBA")
        picture.thumbnail((PICTURE_SIDE, PICTURE_SIDE))
        flat = Image.new("RGB", picture.size, "white")
        flat.paste(picture, mask=picture.getchannel("A"))
        target = io.BytesIO()
        flat.save(target, "JPEG", quality=85)
        return target.getvalue()
    except Exception as exc:
        logger.warning("A picture could not be read: %s", type(exc).__name__)
        return None
