from src.rounds.constants import FileType

MAX_FILES = 5
MAX_LINK_LENGTH = 2000

# Of an Excel file that AI reads
MAX_SHEET_UNPACKED = 50 * 1024 * 1024
MAX_SHEET_ROWS = 2000
MAX_SHEET_COLUMNS = 50
# Of a picture that AI looks at
MAX_PICTURE_PIXELS = 50_000_000
PICTURE_SIDE = 2000

# The extensions of each file type that HR can allow
EXTENSIONS = {
    FileType.PDF: (".pdf",),
    FileType.DOCUMENT: (".docx",),
    FileType.SHEET: (".xlsx", ".csv"),
    FileType.IMAGE: (".png", ".jpg", ".jpeg", ".webp"),
}


class WorkTaskMessage:
    FETCHED = "Work task fetched successfully."
    SAVED = "Your work is saved."
    FILE_ADDED = "File uploaded successfully."
    FILE_REMOVED = "File removed successfully."
    LINK_CREATED = "Download link created successfully."

    NOT_A_WORK_TASK = "This is only possible in a work task."
    NOT_ACCEPTED = "This task does not accept this kind of answer."
    PROBLEM_UNKNOWN = "This task does not have this problem."
    PROBLEM_TWICE = "Send one answer for each problem."
    LANGUAGE_NOT_OFFERED = "This task does not offer this language."
    LINK_NOT_VALID = "Please enter a full web address that starts with https://."
    TOO_MANY_FILES = f"You can add {MAX_FILES} files at most. Remove one first."
    TOO_LARGE = "The file is too large. The limit is 10 MB."
    FILE_NOT_ACCEPTED = (
        "This file cannot be used here. Please add one of these: {types}."
    )
