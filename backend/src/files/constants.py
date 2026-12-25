from enum import StrEnum

MAX_FILE_SIZE = 10 * 1024 * 1024
FILENAME_MAX_LENGTH = 200


class FileKind(StrEnum):
    JOB_DESCRIPTION = "job_description"
    RESUME = "resume"


class FileExtension(StrEnum):
    PDF = ".pdf"
    DOCX = ".docx"


MIME_TYPES = {
    FileExtension.PDF: "application/pdf",
    FileExtension.DOCX: (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    ),
}

# Any one of these is enough
UPLOAD_PERMISSIONS = {
    FileKind.JOB_DESCRIPTION: {"campaigns.create", "campaigns.update"},
    FileKind.RESUME: {"candidates.create", "candidates.update"},
}
READ_PERMISSIONS = {
    FileKind.JOB_DESCRIPTION: "campaigns.read",
    FileKind.RESUME: "candidates.read",
}


class AuditAction(StrEnum):
    FILE_UPLOADED = "file.uploaded"


class FileMessage:
    UPLOADED = "File uploaded successfully."
    LINK_CREATED = "Download link created successfully."

    TOO_LARGE = "The file is too large. The limit is 10 MB."
    NOT_SUPPORTED = "Only PDF and DOCX files can be uploaded."
