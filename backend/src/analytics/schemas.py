from datetime import datetime

from pydantic import BaseModel, Field

from src.attempts.constants import AttemptState
from src.campaigns.constants import StepKind
from src.campaigns.schemas import StageCounts
from src.reports.schemas import HomeActions


class RecentInterview(BaseModel):
    application_id: str
    campaign_id: str
    campaign_name: str
    job_title: str
    candidate_name: str
    state: AttemptState = Field(description="`submitted`: finished")
    started_at: datetime
    submitted_at: datetime | None


class Dashboard(BaseModel):
    has_campaigns: bool = Field(
        description="False: show `Create your first job` and not a page of zeros"
    )
    open_jobs: int = Field(description="Different jobs in published campaigns")
    open_campaigns: int = Field(description="Published campaigns")
    draft_campaigns: int
    candidates: int = Field(
        description="Applications. Someone who applied for two jobs counts twice"
    )
    on_hold: int = Field(description="On hold and not decided yet")
    stages: StageCounts = Field(description="Where people are now")
    recent_interviews: list[RecentInterview] = Field(
        description="The newest 5. Empty for people who cannot see candidates"
    )
    actions: HomeActions = Field(
        description="What needs this person now: the first 5, and the total. "
        "`GET /home/actions` has more. Filters do not change it"
    )
    credits_left: int | None = Field(
        description="Interview credits. Null for people who cannot see all candidates"
    )


class Funnel(BaseModel):
    applied: int
    invited: int = Field(description="Reached a test or interview")
    started: int = Field(description="Started at least one step")
    completed: int = Field(description="Finished every step they had to do")
    selected: int = Field(description="Selected by the team")


class StepNumbers(BaseModel):
    started: int
    finished: int = Field(description="The others stopped here or are still busy")
    average_score: int | None = Field(description="0 to 100; null when hidden or none")
    below_pass_mark: int | None = Field(description="Null when hidden")


class StepAnalytics(StepNumbers):
    """All rounds of one kind together, from every job."""

    kind: StepKind


class RoundAnalytics(StepNumbers):
    """One round of one job. A job can have several of the same kind."""

    step_id: str
    job_id: str
    kind: StepKind
    name: str
    position: int = Field(description="Order in its job, from 0")


class ScoreRange(BaseModel):
    lowest: int
    highest: int
    candidates: int


class CampaignAnalytics(BaseModel):
    campaign_id: str
    has_candidates: bool = Field(description="False: show an empty page")
    funnel: Funnel
    stages: StageCounts = Field(description="Where people are now")
    completion_rate: int | None = Field(
        description="Completed divided by invited, in percent. Null when nobody was "
        "invited"
    )
    steps: list[StepAnalytics] = Field(description="One for each kind of round")
    rounds: list[RoundAnalytics] = Field(description="Every round, job by job")
    marks_hidden: bool = Field(
        description="True for people who cannot see all candidates: an average could "
        "tell them the mark of one person"
    )
    scored: int | None = Field(description="Candidates with a complete score")
    average_score: int | None = Field(description="0 to 100, of the scored candidates")
    score_ranges: list[ScoreRange] = Field(description="Empty when marks are hidden")
    truncated: bool = Field(
        description="True: only the newest 5,000 candidates are included"
    )
