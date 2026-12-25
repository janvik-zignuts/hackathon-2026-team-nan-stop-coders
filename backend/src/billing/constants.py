from enum import StrEnum

# Every new organisation starts on this plan. scripts/seed.py creates it
FREE_PLAN_CODE = "free"


class PlanLimit(StrEnum):
    """Keys of `plan.limits`."""

    # Candidates who can start an interview. Another try of the same person is included
    INTERVIEWS = "interviews"


# Used by scripts/seed.py. Later changes are made on the plan in the database
FREE_PLAN_LIMITS = {PlanLimit.INTERVIEWS.value: 2}


class PlanStatus(StrEnum):
    ACTIVE = "active"
    EXPIRED = "expired"
    CANCELLED = "cancelled"
