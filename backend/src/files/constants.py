from enum import StrEnum

MAX_FILE_SIZE = 10 * 1024 * 1024
FILENAME_MAX_LENGTH = 200


class FileKind(StrEnum):
    JOB_DESCRIPTION = "job_description"
    RESUME = "resume"
    # Handed in by a candidate. Never uploaded with `POST /files`
    SUBMISSION = "submission"
    # HR gives it to the candidates of a work task
    TASK_FILE = "task_file"


class FileExtension(StrEnum):
    PDF = ".pdf"
    DOCX = ".docx"


MIME_TYPES = {
    FileExtension.PDF: "application/pdf",
    FileExtension.DOCX: (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    ),
}

# Everything that a work task can use, with its type
WORK_MIME_TYPES: dict[str, str] = {
    **{extension.value: mime_type for extension, mime_type in MIME_TYPES.items()},
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".csv": "text/csv",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}

# Any one of these is enough
UPLOAD_PERMISSIONS: dict[FileKind, set[str]] = {
    FileKind.JOB_DESCRIPTION: {"campaigns.create", "campaigns.update"},
    FileKind.RESUME: {"candidates.create", "candidates.update"},
    FileKind.SUBMISSION: set(),
    FileKind.TASK_FILE: {"campaigns.create", "campaigns.update"},
}
READ_PERMISSIONS = {
    FileKind.JOB_DESCRIPTION: "campaigns.read",
    FileKind.RESUME: "candidates.read",
    FileKind.SUBMISSION: "candidates.read",
    FileKind.TASK_FILE: "campaigns.read",
}


class AuditAction(StrEnum):
    FILE_UPLOADED = "file.uploaded"


class FileMessage:
    UPLOADED = "File uploaded successfully."
    LINK_CREATED = "Download link created successfully."

    TOO_LARGE = "The file is too large. The limit is 10 MB."
    NOT_SUPPORTED = "Only PDF and DOCX files can be uploaded."
    TASK_FILE_NOT_SUPPORTED = (
        "Please add a PDF, Word (DOCX), Excel (XLSX), CSV, PNG, JPG or WEBP file."
    )
