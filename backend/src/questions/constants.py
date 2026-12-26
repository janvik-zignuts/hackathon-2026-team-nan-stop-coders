from enum import StrEnum


class QuestionType(StrEnum):
    CHOICE = "choice"
    WRITTEN = "written"
    CASE = "case"
    CODE = "code"


class QuestionSource(StrEnum):
    AI = "ai"
    PERSON = "person"
    BANK = "bank"


class InterviewerRole(StrEnum):
    HR = "hr"
    DOMAIN = "domain"
    MANAGER = "manager"
    TECHNICAL = "technical"
    CULTURE = "culture"


# For every prompt that writes interview questions
ROLE_RULE = """\
- The question fits the role in `asked_by`:
  - `technical`: how things work, and technical choices.
  - `domain`: practical knowledge of the field, and how the work is done.
  - `manager`: ownership, decisions, priorities, deadlines, results and working with others.
  - `hr`: motivation, communication and what the person wants from the job.
  - `culture`: teamwork, feedback and change.
  Only `technical` and `domain` ask how a tool, programming language, code or other
  technology works. The others never do, even when the skill is technical: they ask about
  that skill from their own side. For example, about Python a `manager` asks how the person
  planned or decided something in a Python project, not how Python works."""


class CodeLanguage(StrEnum):
    PYTHON = "python"
    JAVASCRIPT = "javascript"
    JAVA = "java"
    CPP = "cpp"


LANGUAGE_NAMES: dict[CodeLanguage, str] = {
    CodeLanguage.PYTHON: "Python",
    CodeLanguage.JAVASCRIPT: "JavaScript",
    CodeLanguage.JAVA: "Java",
    CodeLanguage.CPP: "C++",
}


# In one round
MAX_TEST_QUESTIONS = 50
MAX_INTERVIEW_QUESTIONS = 50
MIN_OPTIONS = 2
MAX_OPTIONS = 6
MAX_EXPECTED_POINTS = 10
MAX_SAMPLE_TESTS = 5
MAX_HIDDEN_TESTS = 20
DEFAULT_FOLLOW_UP = "Can you give one example?"


class AuditAction(StrEnum):
    TEST_QUESTION_ADDED = "test_question.added"
    TEST_QUESTION_UPDATED = "test_question.updated"
    TEST_QUESTION_APPROVED = "test_question.approved"
    TEST_QUESTION_REMOVED = "test_question.removed"
    INTERVIEW_QUESTION_ADDED = "interview_question.added"
    INTERVIEW_QUESTION_UPDATED = "interview_question.updated"
    INTERVIEW_QUESTION_REMOVED = "interview_question.removed"
    SUGGESTIONS_SAVED = "campaign.suggestions_saved"


class QuestionMessage:
    FETCHED = "Questions fetched successfully."
    ADDED = "Question added successfully."
    UPDATED = "Question saved successfully."
    APPROVED = "Question approved successfully."
    APPROVED_ALL = "Questions approved successfully."
    REMOVED = "Question removed successfully."
    ORDERED = "Order saved successfully."
    SAVED_FETCHED = "Saved questions fetched successfully."
    SAVED = "Question saved for later."
    SAVED_REMOVED = "Saved question removed successfully."
    SAVED_ADDED = "Saved questions added successfully."

    LIST_CHANGED = "The questions have changed. Load them again and try once more."
    LIMIT = "This round has too many questions. Remove some first."
    CHOOSE_ROUND = "Choose a round of this job for the question."
    LAST_QUESTION = (
        "A published campaign needs at least one question in each round. Add another "
        "question first."
    )


class Difficulty(StrEnum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


MIN_ANSWER_SECONDS = 30
MAX_ANSWER_SECONDS = 300
