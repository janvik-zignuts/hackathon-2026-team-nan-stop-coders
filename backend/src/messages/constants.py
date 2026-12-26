from datetime import timedelta
from enum import StrEnum

# Replaced with a new personal link when the email is sent. The link itself is never
# saved, so a copy of the database does not open anyone's page
LINK_PLACEHOLDER = "{{personal_link}}"
# The same for a voice interview: worked out from the invitation when the email is sent
INTERVIEW_LINK_PLACEHOLDER = "{{interview_link}}"
INTERVIEW_CODE_PLACEHOLDER = "{{interview_code}}"


class MessageTemplate(StrEnum):
    APPLICATION_RECEIVED = "application_received"
    ADDED_BY_COMPANY = "added_by_company"
    # Without a campaign
    ADDED_DIRECT = "added_direct"
    NEW_LINK = "new_link"
    TEST_OPEN = "test_open"
    INTERVIEW_INVITE = "interview_invite"
    WORK_TASK_OPEN = "work_task_open"
    DISCUSSION_NEXT = "discussion_next"
    NEW_TIME = "new_time"
    VOICE_INTERVIEW_VIRTUAL = "voice_interview_virtual"
    VOICE_INTERVIEW_IN_PERSON = "voice_interview_in_person"
    # A voice interview ended early, by the candidate or because they left the page
    INTERVIEW_ENDED = "interview_ended"
    SECOND_TRY = "second_try"
    HELP_REPLY = "help_reply"
    CAMPAIGN_OPEN_AGAIN = "campaign_open_again"
    SELECTED = "selected"
    NOT_SELECTED = "not_selected"
    DATA_DELETED = "data_deleted"


class MessageStatus(StrEnum):
    QUEUED = "queued"
    SENT = "sent"
    FAILED = "failed"
    # Email is not set up, so nothing was sent
    SIMULATED = "simulated"


# What people see in place of the link. The team may send it back in an edited message
LINK_LABEL = "[personal link]"
# Each placeholder with what people see in its place
LABELS = {
    LINK_PLACEHOLDER: LINK_LABEL,
    INTERVIEW_LINK_PLACEHOLDER: "[interview link]",
    INTERVIEW_CODE_PLACEHOLDER: "[interview code]",
}
LINK_MIN_LIFETIME = timedelta(days=7)
SUBJECT_MAX_LENGTH = 300

SEND_MESSAGE_JOB = "send_message"
# A small email plan can need some days for a message to many people. After this the team
# sees it as failed, and can send it again
GIVE_UP_SENDING_AFTER = timedelta(days=3)

# An email can be sent again only when it did not go out. `queued` too: its job can end
# without an answer, for example when the worker stops. A waiting job is not added twice
RESENDABLE_STATUSES = frozenset(
    {MessageStatus.QUEUED, MessageStatus.FAILED, MessageStatus.SIMULATED}
)


class AuditAction(StrEnum):
    MESSAGE_RESENT = "message.resent"
    PERSONAL_LINK_CREATED = "personal_link.created"


class MessageErrorCode(StrEnum):
    """Why a `send_message` job failed. Holds no personal data."""

    NOT_FOUND = "message_not_found"
    NOT_SENT = "email_not_sent"
    # The provider accepts no more emails right now. It is sent later
    WAITING = "email_waits"
    INVITATION_WITHDRAWN = "invitation_withdrawn"
    INTERVIEW_LINK_MISSING = "interview_link_missing"


class MessageText:
    NO_CAMPAIGN = (
        "This person was added without a campaign, so they have no personal page. "
        "Choose a message without a personal link."
    )
    LISTED = "Messages fetched successfully."
    RESEND_STARTED = "The message will be sent again."
    LINK_CREATED = "Personal link created. Share it only with this person."
    PREVIEWED = "Message preview created successfully."

    WITHDRAWN = "This person's data was deleted, so they cannot be contacted."
    NOT_RESENDABLE = "Only a message that was not sent can be sent again."
    BEING_SENT = "This message is being sent right now. Please check again shortly."


# Used when a time is not chosen yet, in a preview
TIME_NOT_SET = "[time not set]"
MINUTES_NOT_SET = "[minutes not set]"
ADDRESS_NOT_SET = "[address not set]"
NO_NAME = "there"

LINK_PARAGRAPH = "\n\nOpen your personal page here:\n{link}"
MEETING_PARAGRAPH = "\n\nJoin the meeting here:\n{meeting_url}"
TIMES_PARAGRAPH = "\n\nFrom: {starts_at}\nUntil: {ends_at}"
APPOINTMENT_PARAGRAPH = "\n\nWhen: {starts_at}\nWhere: {address}"
ROOM_LINE = "\nRoom: {room_name}"
INTERVIEW_PARAGRAPH = (
    f"\n\nOpen your interview here:\n{INTERVIEW_LINK_PLACEHOLDER}\n\n"
    f"If you are asked for a code, type: {INTERVIEW_CODE_PLACEHOLDER}"
)

_HELLO = "Hello {first_name},\n\n"
_GOODBYE = "\n\nKind regards,\n{organisation}"
# Lines that start with "- " get a small icon in the email, and two or more lines such as
# "From: ..." become a box
_KEEP_PRIVATE = "\n\n- The link is only for you, so please do not share it."

# Subject and body. Never a score, a reason, or that someone is on hold.
# `link`, `times`, `meeting`, `appointment` and `interview` are whole paragraphs, or empty
TEMPLATES: dict[MessageTemplate, tuple[str, str]] = {
    MessageTemplate.APPLICATION_RECEIVED: (
        "We have your application for {campaign}",
        _HELLO
        + "Thank you for applying for {campaign} at {organisation}. Your personal "
        "page shows what happens next.{link}" + _KEEP_PRIVATE + _GOODBYE,
    ),
    MessageTemplate.ADDED_BY_COMPANY: (
        "{organisation} invites you to {campaign}",
        _HELLO
        + "{organisation} added you as a candidate for {campaign}. Your personal "
        "page shows what happens next.{link}" + _KEEP_PRIVATE + "\n"
        "- {organisation} uses your data only for hiring.\n"
        "- Before you start, your page explains how your data is used and asks you to "
        "accept it. You can also ask there to have your data deleted." + _GOODBYE,
    ),
    MessageTemplate.ADDED_DIRECT: (
        "{organisation} is considering you for {campaign}",
        _HELLO
        + "{organisation} added you as a candidate for {campaign} and will send you the "
        "details of your interview. You do not need to do anything now.\n\n"
        "{organisation} uses your details only for hiring. If you did not agree to "
        "this, please tell them." + _GOODBYE,
    ),
    MessageTemplate.NEW_LINK: (
        "Your personal link for {campaign}",
        _HELLO
        + "Here is a new link to your application for {campaign}.{link}"
        + _KEEP_PRIVATE
        + "\n- If you did not ask for it, you can ignore this email."
        + _GOODBYE,
    ),
    MessageTemplate.TEST_OPEN: (
        "Your online test for {campaign} is open",
        _HELLO + "Your next step for {campaign} is an online test. Your page explains "
        "everything before the test starts.{link}\n\n"
        "- Choose a quiet time, so you can focus.\n"
        "- Use a computer with a good internet connection." + _GOODBYE,
    ),
    MessageTemplate.INTERVIEW_INVITE: (
        "Your interview for {campaign}",
        _HELLO
        + "Your next step for {campaign} is an interview with an AI interviewer, "
        "not a person. You can join at any moment in this time:{times}\n"
        "How long: About {minutes} minutes{link}\n\n"
        "- You start it from your personal page.\n"
        "- Use a computer with a camera and a microphone.\n"
        "- Your camera and voice are recorded, unless you agreed with the company to "
        "answer in writing.\n"
        "- If the time does not suit you, ask for another one on your page." + _GOODBYE,
    ),
    MessageTemplate.WORK_TASK_OPEN: (
        "Your work task for {campaign} is open",
        _HELLO + "Your next step for {campaign} is a short work task. You read what is "
        "needed and hand in your result.{link}\n\n"
        "- The time starts when you open the task, so choose a quiet moment."
        + _GOODBYE,
    ),
    MessageTemplate.DISCUSSION_NEXT: (
        "Your group discussion for {campaign}",
        _HELLO
        + "Your next step for {campaign} is a group discussion. You discuss a topic "
        "with AI participants, not with people. You can join at any moment in this "
        "time:{times}\n"
        "How long: About {minutes} minutes{link}\n\n"
        "- You start it from your personal page.\n"
        "- Use a computer with a camera and a microphone.\n"
        "- Your camera and voice are recorded.\n"
        "- If the time does not suit you, ask for another one on your page." + _GOODBYE,
    ),
    MessageTemplate.NEW_TIME: (
        "A new time for {campaign}",
        _HELLO
        + "You have a new time for your next step for {campaign}. You can join at any "
        "moment in this time:{times}{link}" + _GOODBYE,
    ),
    MessageTemplate.VOICE_INTERVIEW_VIRTUAL: (
        "Your online interview for {campaign}",
        _HELLO
        + "Your interview for {campaign} is online, with AI interviewers, not people. "
        "It takes about {minutes} minutes. Use a computer with a microphone and a good "
        "internet connection, and join at any moment in this time:{times}{interview}"
        "\n\nThe link and the code are only for you, so please do not share them."
        + _GOODBYE,
    ),
    # Never a code or a link: only the team uses them, on the computers in the room
    MessageTemplate.VOICE_INTERVIEW_IN_PERSON: (
        "Your interview for {campaign} at our office",
        _HELLO
        + "Please come to us for your interview for {campaign}. AI interviewers, not "
        "people, talk with you through computers that are ready in the room. It takes "
        "about {minutes} minutes.{appointment}\n\n"
        "You do not need to bring a phone, a laptop or any other device. When you "
        "arrive, someone from the team shows you the room." + _GOODBYE,
    ),
    # Also when the page ended it, because the person left the page too often. So it never
    # says that they asked for it
    MessageTemplate.INTERVIEW_ENDED: (
        "Your interview for {campaign} has ended",
        _HELLO
        + "Thank you for your time. Your interview for {campaign} ended early. What you "
        "said until then is saved.\n\n"
        "A person at {organisation} looks at it and decides what happens next. If you "
        "did not want the interview to end, please tell them." + _GOODBYE,
    ),
    MessageTemplate.SECOND_TRY: (
        "You can take a step for {campaign} again",
        _HELLO
        + "We would like to give you a second try at one step of your application "
        "for {campaign}. This is not a mark against you.{times}{link}" + _GOODBYE,
    ),
    MessageTemplate.HELP_REPLY: (
        "An answer to your request about {campaign}",
        _HELLO + "{reply}{meeting}" + _GOODBYE,
    ),
    MessageTemplate.CAMPAIGN_OPEN_AGAIN: (
        "You can continue your application for {campaign}",
        _HELLO + "{campaign} was paused for a while and is open again. Thank you for "
        "waiting. You can continue with your next step now.{link}" + _GOODBYE,
    ),
    MessageTemplate.SELECTED: (
        "Good news about {campaign}",
        _HELLO
        + "Congratulations! You are selected for {campaign}. {organisation} will "
        "contact you about what happens next." + _GOODBYE,
    ),
    MessageTemplate.NOT_SELECTED: (
        "Your application for {campaign}",
        _HELLO
        + "Thank you for your time and interest in {campaign}. This time we will "
        "not continue with your application.\n\nWe know how much effort it takes, and "
        "we wish you all the best." + _GOODBYE,
    ),
    # Without a name, because it stays after the personal data is gone
    MessageTemplate.DATA_DELETED: (
        "Your data was deleted",
        "Hello,\n\nAs you asked, we deleted your personal data from your application "
        "for {campaign}. Your personal page no longer works, and you do not need to do "
        "anything." + _GOODBYE,
    ),
}

# The big line of the email, after its greeting: "Hello Sana, ...". It holds no details,
# because the team can edit the text below it
HEADINGS: dict[MessageTemplate, str] = {
    MessageTemplate.APPLICATION_RECEIVED: "we have your application",
    MessageTemplate.ADDED_BY_COMPANY: "you are invited to apply",
    MessageTemplate.ADDED_DIRECT: "you are a candidate",
    MessageTemplate.NEW_LINK: "here is your personal link",
    MessageTemplate.TEST_OPEN: "your online test is open",
    MessageTemplate.INTERVIEW_INVITE: "your interview is next",
    MessageTemplate.WORK_TASK_OPEN: "your work task is open",
    MessageTemplate.DISCUSSION_NEXT: "a group discussion is next",
    MessageTemplate.NEW_TIME: "you have a new time",
    MessageTemplate.VOICE_INTERVIEW_VIRTUAL: "your online interview",
    MessageTemplate.VOICE_INTERVIEW_IN_PERSON: "your interview at our office",
    MessageTemplate.INTERVIEW_ENDED: "your interview has ended",
    MessageTemplate.SECOND_TRY: "you can try again",
    MessageTemplate.HELP_REPLY: "here is our answer",
    MessageTemplate.CAMPAIGN_OPEN_AGAIN: "you can continue now",
    MessageTemplate.SELECTED: "we have good news",
    MessageTemplate.NOT_SELECTED: "thank you for applying",
    MessageTemplate.DATA_DELETED: "your data was deleted",
}

LINK_TEMPLATES = frozenset(
    template for template, (_, body) in TEMPLATES.items() if "{link}" in body
)
# They ask the candidate to join on their personal page
JOIN_ONLINE_TEMPLATES = frozenset(
    {
        MessageTemplate.INTERVIEW_INVITE,
        MessageTemplate.DISCUSSION_NEXT,
        MessageTemplate.NEW_TIME,
    }
)
INVITATION_TEMPLATES = frozenset(
    {
        MessageTemplate.VOICE_INTERVIEW_VIRTUAL,
        MessageTemplate.VOICE_INTERVIEW_IN_PERSON,
    }
)
TIME_TEMPLATES = JOIN_ONLINE_TEMPLATES | INVITATION_TEMPLATES
