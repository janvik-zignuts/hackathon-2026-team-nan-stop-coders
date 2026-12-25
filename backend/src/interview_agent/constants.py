class AgentMessage:
    CLAIMED = "The interview is yours."
    ALIVE = "Noted."
    SAVED = "Records handled. See the status of each one."
    RECORDING = "Recording state."
    MICROPHONE = "Microphone checked."

    ENDED = "This interview has ended."
    TAKEN = "Another agent runs this interview."


class RefusedReason:
    REMOVED = "interview_removed"
    NOT_IN_PLAN = "agent_not_in_plan"
    NOT_VALID = "not_valid"
    QUESTION_MISSING = "question_missing"
