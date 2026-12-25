from src.ai_interviewers.constants import Voice
from src.campaigns.constants import InterviewerVoice
from src.questions.constants import InterviewerRole

# Deepgram Flux voices for the voices a platform admin can choose
VOICES = {
    Voice.WARM: "flux-priya-en",
    Voice.CLEAR: "flux-rohan-en",
    Voice.CALM: "flux-florence-en",
    # Lively has no voice of its own yet, so it sounds like warm
    Voice.LIVELY: "flux-priya-en",
}

# The voices HR can choose for a section
SECTION_VOICES = {
    InterviewerVoice.PRIYA: "flux-priya-en",
    InterviewerVoice.ROHAN: "flux-rohan-en",
    InterviewerVoice.FLORENCE: "flux-florence-en",
}

# Without a campaign, the screens of the interview always show the panel in this order
PANEL_ORDER = (InterviewerRole.HR, InterviewerRole.DOMAIN, InterviewerRole.MANAGER)
TONES = {
    InterviewerRole.HR: "friendly",
    InterviewerRole.DOMAIN: "neutral",
    InterviewerRole.MANAGER: "formal",
    InterviewerRole.TECHNICAL: "neutral",
    InterviewerRole.CULTURE: "friendly",
}

ROUND_NAME = "Panel interview"
MIN_SECTION_SECONDS = 60
# Of the whole time: questions, then the candidate's own questions
CLOSING_SHARE = 0.1
MIN_CLOSING_SECONDS = 60
MAX_CLOSING_SECONDS = 180
ANSWER_LIMIT_SECONDS = 240
# Roughly what one question with its follow-up takes, to know how many fit
SECONDS_PER_QUESTION = 150
MAX_FOLLOW_UPS = 2
MAX_JOB_TEXT = 1500
MAX_SKILLS = 12

NEXT_STEPS = (
    "A person on the hiring team reads the answers and decides. The team will contact "
    "you about the next step."
)
COMPANY_BLURB = "{name} works in {industry}."

# Questions for someone without a campaign. They say nothing the resume does not say
CLAIMED_SKILL_QUESTION = (
    "Your resume mentions {skill}. Can you walk me through one piece of work where you "
    "used it, and what your own part was?"
)
NEEDED_SKILL_QUESTION = (
    "This role needs {skill}. Have you worked with it, and if not, how would you "
    "approach learning and using it here?"
)
INTRODUCTION_QUESTION = (
    "Could you briefly introduce yourself and tell us what interests you about the "
    "{job} role?"
)
OWNERSHIP_QUESTION = (
    "Tell me about a decision at work that you owned from start to end. What would you "
    "do differently now?"
)
GENERAL_SKILL = "Communication"
OWNERSHIP_SKILL = "Ownership"
