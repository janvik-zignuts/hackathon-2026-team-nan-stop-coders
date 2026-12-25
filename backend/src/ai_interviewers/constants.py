from enum import StrEnum


class Voice(StrEnum):
    """How the interviewer sounds. The voice interview will map it to a real voice."""

    WARM = "warm"
    CLEAR = "clear"
    CALM = "calm"
    LIVELY = "lively"


class Language(StrEnum):
    ENGLISH_INDIA = "en-IN"
    HINDI = "hi-IN"


class AuditAction(StrEnum):
    CREATED = "ai_interviewer.created"
    UPDATED = "ai_interviewer.updated"
    PUBLISHED = "ai_interviewer.published"
    DELETED = "ai_interviewer.deleted"


# Used by scripts/seed.py: (name, role, voice, instructions). Added once and published
STARTER_INTERVIEWERS = (
    (
        "Asha",
        "hr",
        Voice.WARM,
        (
            "Be friendly and encouraging. Ask about motivation, teamwork and communication. "
            "Ask one question at a time and give the candidate time to think."
        ),
    ),
    (
        "Vikram",
        "domain",
        Voice.CLEAR,
        (
            "Be precise and neutral. Ask how the candidate solved real problems, and ask for "
            "an example when an answer stays general."
        ),
    ),
    (
        "Meera",
        "manager",
        Voice.CALM,
        (
            "Be calm and professional. Ask about ownership, priorities and decisions, and "
            "what the candidate would do differently now."
        ),
    ),
)


class InterviewerMessage:
    LISTED = "AI interviewers fetched successfully."
    CREATED = "AI interviewer saved as a draft."
    UPDATED = "Draft saved. Publish it to use the changes."
    PUBLISHED = "AI interviewer published."
    DELETED = "AI interviewer deleted."

    NOTHING_TO_PUBLISH = "There are no changes to publish."
