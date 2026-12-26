from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from src.attempts.constants import (
    AttemptMode,
    AttemptState,
    MarkedBy,
    SubmittedBy,
    WarningReview,
    WarningType,
)
from src.background_jobs import schemas as job_schemas
from src.campaigns.constants import CampaignStatus, StepKind
from src.candidate_portal.constants import HelpStatus, HelpType
from src.candidates.constants import (
    CandidateSource,
    CandidateType,
    RuleResult,
    Stage,
)
from src.code_runs.schemas import CodeResult, ProblemResult
from src.interviews.constants import TurnKind
from src.jobs.schemas import JobBrief
from src.proctoring.schemas import InterviewCameraChecks
from src.projects.schemas import ProjectResult
from src.questions.constants import InterviewerRole, QuestionType
from src.reports.constants import (
    ActionCode,
    ActionOwner,
    AnswerSource,
    CheckSource,
    Confidence,
    ReasonKind,
    RecommendationLabel,
    ReportState,
    RequestKind,
    ScoreStatus,
    SkillGroup,
)
from src.reviews.constants import DecisionOutcome
from src.work_tasks.schemas import WorkRead

MARKS_HIDDEN = (
    "True for an interviewer who has not rated yet: show `Rate first, then see the AI "
    "scores`"
)

APPLICATION_TYPE = "`CAMPAIGN`: applied inside a campaign. `NORMAL`: without one"
APPLICATION_SOURCE = "Where this application came from"
CANDIDATE_TYPE = "How the person was first added. Later applications do not change it"
CANDIDATE_SOURCE = "Where the person first came from. It does not change either"


class StepRef(BaseModel):
    id: str
    kind: StepKind
    name: str = Field(description="A job can have several rounds of the same kind")


class ScoreParts(BaseModel):
    """Only older interviews that had a discussion inside: what the score is made of."""

    interview: int | None = Field(description="0 to 100, without the discussion")
    discussion: int | None = Field(
        description="0 to 100. Null while it is scored, or when that failed"
    )
    discussion_weight: int = Field(description="Percent of the score of the round")


class StepScore(BaseModel):
    step_id: str
    kind: StepKind
    name: str
    score: int | None = Field(
        description="0 to 100. Null while the step is not finished or needs a mark"
    )
    below_pass_mark: bool = Field(description="Only a label; it never moves anyone")
    not_asked: int = Field(
        default=0,
        description="Must-ask questions that were never asked, because the time was over "
        "or the candidate ended early. Above 0 there is no score: it is not a zero",
    )
    parts: ScoreParts | None = Field(
        default=None,
        description="Only when a group discussion counts in this interview round",
    )


class SkillScore(BaseModel):
    skill_id: str
    name: str
    score: int | None = Field(
        description="0 to 100. Null without answers, or while one needs a mark"
    )


class ScoreSummary(BaseModel):
    status: ScoreStatus = Field(
        description="`incomplete`: a step is not finished or an answer has no mark"
    )
    total: int | None = Field(description="0 to 100, only when `status` is `complete`")
    steps: list[StepScore] = Field(description="Without the steps that were left out")
    skills: list[SkillScore]
    below_pass_mark: list[str] = Field(
        description="Kinds of the steps below their pass mark, such as `test`"
    )


class NextAction(BaseModel):
    code: ActionCode
    text: str = Field(description="Ready to show, such as `Check 2 warnings`")
    who: ActionOwner = Field(description="Who has to act")


class ApplicationItem(BaseModel):
    id: str
    name: str
    email: str
    job: JobBrief = Field(description="The job they applied for")
    applied_at: datetime
    type: CandidateType = Field(description=APPLICATION_TYPE)
    source: CandidateSource = Field(description=APPLICATION_SOURCE)
    candidate_type: CandidateType = Field(description=CANDIDATE_TYPE)
    candidate_source: CandidateSource = Field(description=CANDIDATE_SOURCE)
    stage: Stage = Field(description="Has the name of the kind of round they are in")
    current_step: StepRef | None = Field(
        description="The round they are in now. Null before the first one and after the "
        "decision"
    )
    on_hold: bool
    version: int = Field(description="Send it back with a decision")
    rule_result: RuleResult
    withdrawn: bool = Field(description="Personal data was removed on request")
    has_resume: bool
    resume_match_score: int | None = Field(
        description="0 to 100, not part of the score. Always null for interviewers"
    )
    score: ScoreSummary | None = Field(description="Null when `marks_hidden` is true")
    marks_hidden: bool = Field(description=MARKS_HIDDEN)
    warnings_to_check: int
    next_action: NextAction


class BoardColumn(BaseModel):
    stage: Stage
    total: int = Field(description="Everyone in this stage")
    items: list[ApplicationItem] = Field(description="The newest, at most 200")


class Board(BaseModel):
    columns: list[BoardColumn] = Field(
        description="In order, one for each kind of round. `current_step` of a person says "
        "which round of that kind"
    )


class RuleRead(BaseModel):
    result: RuleResult
    reasons: list[dict[str, Any]] = Field(
        description="`{rule, result, expected, actual}` for rules not met or unknown"
    )
    override_reason: str | None = Field(
        description="Why a person accepted them anyway; null when nobody did"
    )
    override_by: str | None = Field(description="Name of that person")


class Support(BaseModel):
    extra_time: bool = Field(description="Minutes x 1.5")
    text_only: bool = Field(description="No voice")
    camera_off: bool = Field(description="No camera checks")


class StepResult(BaseModel):
    """One line of `Why this score`."""

    step_id: str
    kind: StepKind
    name: str
    minutes: int
    weight: int = Field(description="Share of the overall score in percent")
    pass_mark: int
    score: int | None = Field(description="Null when hidden, not finished or unmarked")
    below_pass_mark: bool = Field(description="False while marks are hidden")
    parts: ScoreParts | None = Field(
        default=None,
        description="Only when a group discussion counts in this interview round. "
        "Null while marks are hidden",
    )
    finished: bool
    answers_to_mark: int = Field(description="Answers of the counted try without mark")
    not_asked: int = Field(
        description="Must-ask questions of the counted interview that were never asked. "
        "Above 0: show `Not asked, the time ran out` instead of a score"
    )
    left_out: bool = Field(description="True: this step does not count")
    left_out_reason: str | None = Field(description="Null for interviewers")
    left_out_by: str | None
    left_out_at: datetime | None


class SkillFinding(BaseModel):
    skill_id: str
    name: str
    weight: int
    score: int | None
    group: SkillGroup | None = Field(
        description="`strength`: 80 or more. `worth_exploring`: below 60, or a step is "
        "finished and there is no answer for this skill"
    )
    no_evidence: bool = Field(description="No answer for this skill counts yet")
    quote: str | None = Field(description="Best exact words from an answer")
    reason: str | None = Field(description="Why the answer of the quote got its mark")
    attempt_id: str | None = Field(description="Where the quote comes from")
    question_id: str | None = Field(description="Test question of the quote")
    turn_id: str | None = Field(description="Interview question of the quote")
    criterion: int | None = Field(
        description="Line of the scoring guide of the quote, from 0"
    )
    question: str | None = Field(description="Text of that question")


class AttemptRead(BaseModel):
    id: str
    step_id: str
    step_kind: StepKind
    number: int = Field(description="1 for the first try")
    state: AttemptState
    mode: AttemptMode
    started_at: datetime
    deadline_at: datetime
    submitted_at: datetime | None
    submitted_by: SubmittedBy | None
    counted: bool = Field(description="The latest finished try, used for the score")


class TeamRequest(BaseModel):
    kind: RequestKind
    id: str | None = Field(
        description="ID of the help request, attempt or deletion request to act on. "
        "Null for the two about the interview time"
    )
    is_open: bool = Field(description="False: already answered, shown for reference")
    created_at: datetime
    help_type: HelpType | None = None
    help_status: HelpStatus | None = None
    note: str = Field(default="", description="The candidate's words")
    reply: str = Field(default="", description="The team's answer")
    meeting_url: str | None = None
    step_kind: StepKind | None = None


class WindowRead(BaseModel):
    step_id: str | None = Field(description="The interview round it is for")
    starts_at: datetime
    ends_at: datetime
    time_zone: str
    missed: bool = Field(description="The time passed without the interview")


class SecondTryRead(BaseModel):
    step_id: str
    step_kind: StepKind
    offered_by: str | None = Field(description="Name")
    offered_at: datetime


class AllowedActions(BaseModel):
    can_decide: bool = Field(description="Move, hold, select or reject")
    can_rate: bool = Field(
        description="Assigned, a step is finished, not rated yet and nobody decided"
    )
    can_change_marks: bool
    can_update: bool = Field(
        description="Set a time, leave a step out, offer a second try, answer requests"
    )
    can_complete_deletion: bool = Field(description="Owner, with an open request")
    next_step: StepRef | None = Field(
        description="What `move_forward` opens; null when no step is left"
    )


class SkillRef(BaseModel):
    skill_id: str
    name: str


class RecommendationReason(BaseModel):
    """One reason, with the answer it is about."""

    kind: ReasonKind | None = Field(
        default=None, description="Null in recommendations from before this field"
    )
    text: str
    attempt_id: str
    question_id: str | None = Field(description="Test question, or null")
    turn_id: str | None = Field(description="Interview question, or null")
    criterion: int | None = Field(
        default=None, description="Line of the scoring guide, from 0, or null"
    )


class RecommendationRead(BaseModel):
    """What AI suggests. What a person decided is in the decisions."""

    label: RecommendationLabel
    label_text: str = Field(description="Ready to show, such as `Review further`")
    confidence: Confidence
    headline: str = Field(description="Title of the report. Can be empty")
    summary: str = Field(description="Can be empty")
    reasons: list[RecommendationReason]
    next_questions: list[str] = Field(description="What a person could ask next")
    skills_not_covered: list[SkillRef] = Field(
        description="No answer for them, so AI knows nothing about them"
    )
    note: str = Field(description="Always show it next to the label")
    is_outdated: bool = Field(
        description="A mark or a round changed since. Offer to ask again"
    )
    is_simulated: bool = Field(description="Made from the scores, without AI")
    created_at: datetime


class ApplicationDetail(BaseModel):
    id: str
    campaign_id: str
    campaign_name: str
    campaign_status: CampaignStatus
    job: JobBrief = Field(description="The job they applied for")
    name: str
    email: str
    phone: str
    degree: str
    graduation_year: int | None
    marks_percent: float | None
    experience_years: float | None
    location: str
    type: CandidateType = Field(description=APPLICATION_TYPE)
    source: CandidateSource = Field(description=APPLICATION_SOURCE)
    candidate_type: CandidateType = Field(description=CANDIDATE_TYPE)
    candidate_source: CandidateSource = Field(description=CANDIDATE_SOURCE)
    applied_at: datetime
    data_notice_accepted_at: datetime | None = Field(
        description="Null for an uploaded person who has not accepted it yet"
    )
    withdrawn_at: datetime | None = Field(description="Personal data was removed")
    stage: Stage = Field(description="Has the name of the kind of round they are in")
    current_step: StepRef | None = Field(description="The round they are in now")
    on_hold: bool
    version: int = Field(description="Send it back with a decision")
    rule: RuleRead
    support: Support | None = Field(description="Approved help. Null for interviewers")
    next_action: NextAction
    marks_hidden: bool = Field(description=MARKS_HIDDEN)
    score: ScoreSummary | None = Field(description="Null when `marks_hidden` is true")
    steps: list[StepResult] = Field(description="`Why this score`, also left-out steps")
    skills: list[SkillFinding] = Field(description="Empty when `marks_hidden` is true")
    recommendation: RecommendationRead | None = Field(
        description="Null when `marks_hidden` is true, or while there is none"
    )
    recommendation_job: job_schemas.JobRead | None = Field(
        description="The latest request to AI, or null. Always null for interviewers"
    )
    warnings_to_check: int
    reviewed_at: datetime | None = Field(
        description="When a teammate marked the report as read. Not a decision"
    )
    reviewed_by: str | None = Field(description="Name of that teammate")
    attempts: list[AttemptRead] = Field(description="Every try, oldest first")
    requests: list[TeamRequest] = Field(
        description="For the top of the page, open ones first. Empty for interviewers"
    )
    window: WindowRead | None = Field(description="When they can join the interview")
    second_tries: list[SecondTryRead] = Field(description="Offered and not used yet")
    allowed: AllowedActions
    previous_id: str | None = Field(description="The next newer candidate")
    next_id: str | None = Field(description="The next older candidate")


class MarkRead(BaseModel):
    id: str
    score: int | None = Field(description="Null: a person must mark this answer")
    marked_by: MarkedBy
    is_ai_suggestion: bool
    reason: str
    quote: str = Field(description="Exact words from the answer")
    covered_points: list[str] | None = Field(
        description="Expected points the answer covers, from AI. Null when not checked"
    )
    missed_points: list[str] | None = Field(
        description="Expected points that are missing, from AI. Null when not checked"
    )
    first_score: int | None = Field(description="Value before a person changed it")
    first_marked_by: MarkedBy | None
    changed_by: str | None = Field(description="Name")
    changed_at: datetime | None


class TestAnswerRead(BaseModel):
    __test__ = False

    question_id: str
    type: QuestionType
    skill_id: str
    body: str
    shown_number: int = Field(
        description="Which question it was for this person, from 1. Everyone gets their "
        "own order, so `Question 3` in a warning is the one with `shown_number` 3"
    )
    marks: int = Field(description="Weight inside the test")
    options: list[str]
    correct_option: int | None = Field(
        description="Index in `options`. Null when `marks_hidden` is true"
    )
    expected_points: list[str]
    answer: dict[str, Any] | None = Field(
        description='`{"option": 1}`, `{"text": ""}` or `{"language": "", "code": ""}`;'
        " null when left empty"
    )
    saved_at: datetime | None
    mark: MarkRead | None = Field(description="Null when hidden or not finished")
    code_result: CodeResult | None = Field(
        description="Only for older `code` answers: the hidden tests. Code of a test is no "
        "longer run, so it is null for new ones: `mark` has the reason and the quote of AI"
    )


class TurnRead(BaseModel):
    id: str
    position: int
    asked_by: InterviewerRole
    kind: TurnKind
    source: AnswerSource = Field(description="Where the question came from")
    source_text: str = Field(description="Ready to show, such as `Resume`")
    parent_id: str | None = Field(description="follow_up: the question it belongs to")
    test_question_id: str | None = Field(
        description="own_answer: the test question it is about"
    )
    skill_id: str
    body: str
    expected_points: list[str]
    answer: str = Field(description="Empty when skipped")
    asked_at: datetime
    answered_at: datetime | None
    mark: MarkRead | None = Field(
        description="Null when hidden or not finished. A follow-up never has one: it is "
        "marked together with its question"
    )


class NotAskedQuestion(BaseModel):
    question_id: str
    skill_id: str
    asked_by: InterviewerRole
    body: str


class CriterionRead(BaseModel):
    """One line of the scoring guide of a round without questions."""

    criterion: int = Field(description="From 0")
    skill_id: str
    text: str
    marks: int = Field(description="Weight. All lines together make 100")
    mark: MarkRead | None = Field(description="Null when hidden or not finished")


class AttemptAnswers(BaseModel):
    attempt: AttemptRead
    test_answers: list[TestAnswerRead] = Field(description="Empty for an interview")
    turns: list[TurnRead] = Field(description="Empty for a test")
    skills_not_reached: list[SkillRef] = Field(
        description="Interview: skills of this round without an answer. Empty for a "
        "test, and until it is finished"
    )
    not_asked: list[NotAskedQuestion] = Field(
        description="Must-ask questions of an ended interview that were never asked. "
        "Show `Not asked`, never a zero"
    )
    criteria: list[CriterionRead] = Field(
        description="Only for a work task. Empty for a test and an interview"
    )
    work: WorkRead | None = Field(
        description="Work task: what was handed in. Open a file with "
        "`GET /applications/{application_id}/work-files/{file_id}/link`"
    )
    code_results: list[ProblemResult] = Field(
        description="Work task with code: the hidden tests of each problem. Empty before "
        "they ran, without hidden tests, or while marks are hidden"
    )
    project_result: ProjectResult | None = Field(
        description="Work task with a project: the hidden tests. Null before they ran, "
        "without hidden tests, or while marks are hidden. Open the program with `POST "
        "/applications/{application_id}/attempts/{attempt_id}/project/preview`"
    )


class ApplicationAnswers(BaseModel):
    marks_hidden: bool = Field(description=MARKS_HIDDEN)
    attempts: list[AttemptAnswers] = Field(description="Every try, oldest first")


class WarningRead(BaseModel):
    id: str
    attempt_id: str
    attempt_number: int
    step_kind: StepKind
    type: WarningType
    happened_at: datetime
    seconds: int | None = Field(description="How long, when known")
    characters: int | None = Field(description="How many were copied or pasted")
    place: str = Field(description="Such as `Question 3`")
    explanation: str | None = Field(description="The candidate's words")
    review: WarningReview | None = Field(description="Null until someone checked it")
    review_note: str | None
    reviewed_by: str | None = Field(description="Name")
    reviewed_at: datetime | None


class WarningList(BaseModel):
    items: list[WarningRead] = Field(description="Oldest first, from every try")
    to_check: int


class SkillLevel(BaseModel):
    skill_id: str
    name: str
    ai_score: int | None = Field(description="0 to 100. Null when `marks_hidden`")
    ai_level: int | None = Field(
        description="`ai_score` / 20 rounded, 1 to 5, to compare with the ratings"
    )


class SkillRating(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    skill_id: str
    value: int = Field(description="1 to 5")
    note: str


class PersonRatings(BaseModel):
    user_id: str
    name: str | None = Field(description="Null when the person left the platform")
    rated_at: datetime
    ratings: list[SkillRating]


class ApplicationRatings(BaseModel):
    marks_hidden: bool = Field(description=MARKS_HIDDEN)
    has_rated: bool = Field(description="Whether the signed-in person has rated")
    can_rate: bool
    skills: list[SkillLevel]
    people: list[PersonRatings] = Field(
        description="Empty for an interviewer who has not rated yet"
    )


class NoteRead(BaseModel):
    id: str
    body: str
    author_id: str
    author: str | None = Field(description="Name")
    created_at: datetime


class DecisionRead(BaseModel):
    id: str
    outcome: DecisionOutcome
    reason: str = Field(description="Never shown to the candidate")
    from_stage: Stage
    to_stage: Stage
    step_id: str | None = Field(description="move_forward: the round it opened")
    unchecked_warnings: int = Field(description="Open warnings at that moment")
    decided_by: str | None = Field(description="Name")
    created_at: datetime


class HistoryItem(BaseModel):
    id: str
    action: str = Field(description="Code, such as `application.answers_opened`")
    label: str = Field(description="Ready to show, such as `Answers opened`")
    actor: str = Field(description="Name at the time, or `system` / `candidate`")
    created_at: datetime
    before: dict[str, Any] | None = Field(description="Old values, when saved")
    after: dict[str, Any] | None = Field(description="New values, when saved")


class CampaignExport(BaseModel):
    filename: str
    content: str = Field(
        description="CSV text. Save it as a UTF-8 file in the browser. Cells that a "
        "spreadsheet could run as a formula start with `'`"
    )
    rows: int
    truncated: bool = Field(description="True: only the newest 5,000 are included")


class HomeAction(BaseModel):
    application_id: str
    campaign_id: str
    campaign_name: str
    job_title: str
    name: str
    stage: Stage
    on_hold: bool
    applied_at: datetime
    next_action: NextAction


class HomeActions(BaseModel):
    items: list[HomeAction] = Field(
        description="At most 50, the most urgent kind first, then the oldest"
    )
    total: int = Field(description="Everyone who needs this person")


# The report


class ReportText(BaseModel):
    """What AI wrote. The label of the recommendation is left out on purpose."""

    headline: str = Field(description="Can be empty. Then show only the summary")
    summary: str = Field(description="Can be empty")
    strengths: list[RecommendationReason] = Field(
        description="Each points to the answer it is about"
    )
    to_explore: list[RecommendationReason] = Field(
        description="Each points to the answer it is about"
    )
    skills_not_covered: list[SkillRef] = Field(
        description="Not asked or not answered. Show `Not tested`, never as a weakness"
    )
    next_questions: list[str]
    note: str = Field(description="Always show it with the text")
    is_outdated: bool = Field(
        description="Marks or rounds changed since. Offer to make the report again"
    )
    is_simulated: bool = Field(description="Made from the scores, without AI")
    created_at: datetime


class ReportSkill(SkillFinding):
    level: int | None = Field(description="1 to 5, from the score. Null without one")
    level_text: str = Field(
        description="Ready to show, such as `Solid`, `Not tested` or `Not marked yet`"
    )


class ReportRound(BaseModel):
    step_id: str
    kind: StepKind
    name: str
    finished: bool
    left_out: bool = Field(description="True: it does not count, and has no share")
    share: float = Field(
        description="Percent of the total, after the shares of left-out rounds were "
        "given to the others"
    )
    score: int | None = Field(description="Null when hidden, not finished or unmarked")
    points: float | None = Field(
        description="`score` x `share`. Null while there is no total"
    )
    parts: ScoreParts | None = Field(
        description="Only when a group discussion counts in this interview round"
    )
    pass_mark: int
    below_pass_mark: bool = Field(description="Only a label; it never moves anyone")
    minutes: int | None = Field(
        description="From start to end, with pauses. Null until it is finished"
    )
    answers_to_mark: int = Field(description="Answers that a person must mark")
    not_asked: int = Field(description="Above 0: there is no score, and it is no zero")


class ReportCheck(BaseModel):
    """Something noticed during a round. It is not proof and changes no mark."""

    id: str
    source: CheckSource = Field(
        description="`warning`: review it with `POST /warnings/{id}/review`. "
        "`voice_event`: with `PUT /voice-interviews/{session_id}/events/{id}/review`"
    )
    session_id: str | None = Field(description="Voice interview, or null")
    code: str = Field(
        description="A warning type such as `left_screen`, or a voice event such as "
        "`page_hidden` or `possible_other_voice`"
    )
    detail: str = Field(description="Place or short explanation. Can be empty")
    seconds: int | None = Field(description="How long, when known")
    explanation: str | None = Field(description="The candidate's words")
    happened_at: datetime
    review: WarningReview | None = Field(description="Null until someone checked it")
    review_note: str | None


class ApplicationReport(BaseModel):
    id: str
    campaign_id: str
    name: str
    job: JobBrief
    type: CandidateType = Field(description=APPLICATION_TYPE)
    stage: Stage
    on_hold: bool
    version: int = Field(description="Send it back with a decision")
    state: ReportState = Field(
        description="`preparing`: load it again every few seconds. `needs_team`: a round "
        "stopped and waits for the team. `failed`: offer to try again when "
        "`can_make_again`. `no_answers`: nothing to report. `removed`: the candidate's "
        "data was deleted"
    )
    is_updating: bool = Field(
        description="A newer report is being made. Load it again every few seconds"
    )
    error_code: str | None = Field(
        description="Why it failed, when known. Always null for interviewers"
    )
    can_make_again: bool = Field(
        description="Offer `POST /applications/{id}/recommendation`"
    )
    marks_hidden: bool = Field(description=MARKS_HIDDEN)
    text: ReportText | None = Field(
        description="Null when `marks_hidden`, or while there is none"
    )
    finished_at: datetime | None = Field(description="End of the latest counted round")
    questions_answered: int
    questions_total: int = Field(
        description="Questions of the counted tests and interviews, with those that were "
        "never asked. A work task has none"
    )
    score: ScoreSummary | None = Field(description="Null when `marks_hidden` is true")
    skills: list[ReportSkill] = Field(description="Empty when `marks_hidden` is true")
    rounds: list[ReportRound]
    limitations: list[str] = Field(
        description="What AI could not judge in a voice interview"
    )
    hints_used: int = Field(description="Hints in voice interviews. Not a fault")
    checks: list[ReportCheck] = Field(description="Oldest first, from every try")
    checks_to_review: int
    camera_checks: list[InterviewCameraChecks] = Field(
        description="One for each voice interview with camera checks, the oldest first. "
        "They are not in `checks` or `checks_to_review`, because they have their own "
        "timeline with pictures. They change no mark"
    )
    next_steps: list[str] = Field(description="Ready to show, in this order")
    next_action: NextAction
    reviewed_at: datetime | None = Field(
        description="When a teammate marked the report as read. Not a decision"
    )
    reviewed_by: str | None = Field(description="Name of that teammate")
    allowed: AllowedActions


# Side by side


class ReviewedUpdate(BaseModel):
    reviewed: bool = Field(description="False takes the label away again")


class ReviewedRead(BaseModel):
    reviewed_at: datetime | None
    reviewed_by: str | None = Field(description="Name")


class ComparedStep(BaseModel):
    step_id: str
    kind: StepKind
    name: str
    weight: int = Field(description="Share of the overall score in percent")
    pass_mark: int


class ComparedSkill(BaseModel):
    skill_id: str
    name: str
    weight: int


class TeamRating(BaseModel):
    skill_id: str
    average: float = Field(description="1 to 5")
    people: int


class ComparedCandidate(BaseModel):
    application: ApplicationItem
    experience_years: float | None
    location: str
    skills: list[SkillFinding] = Field(
        description="Same order as `skills` of the answer, with the best quote"
    )
    recommendation: RecommendationRead | None
    ratings: list[TeamRating] = Field(description="Only skills that someone rated")


class Comparison(BaseModel):
    job: JobBrief
    steps: list[ComparedStep]
    skills: list[ComparedSkill]
    candidates: list[ComparedCandidate] = Field(description="In the order you asked")


# What the AI returns. OpenAI needs every field to be required


class SuggestedReason(BaseModel):
    answer: int = Field(description="`number` of the answer it is about")
    kind: ReasonKind
    text: str


class SuggestedRecommendation(BaseModel):
    label: RecommendationLabel
    confidence: Confidence
    headline: str
    summary: str
    reasons: list[SuggestedReason]
    next_questions: list[str]
