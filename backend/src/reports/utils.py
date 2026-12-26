import csv
import io
import re
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime

from src.attempts.constants import AttemptState
from src.background_jobs.constants import JobStatus
from src.campaigns.constants import (
    CALL_KINDS,
    StepKind,
)
from src.campaigns.models import CampaignSkill, CampaignStep
from src.candidates.constants import FINAL_STAGES, ROUND_STAGES, Stage
from src.candidates.models import Application
from src.reports.constants import (
    STEP_NAMES,
    ActionCode,
    ActionOwner,
    ReportState,
    ScoreStatus,
)
from src.reports.schemas import (
    ApplicationDetail,
    NextAction,
    ReportText,
    ScoreParts,
    ScoreSummary,
    SkillScore,
    StepScore,
)
from src.rounds.utils import read_interview_setup

RUNNING_STATES = frozenset({AttemptState.OPEN, AttemptState.DROPPED})
WORKING = frozenset({JobStatus.QUEUED, JobStatus.RUNNING})
FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r")


@dataclass
class SkillTally:
    """The marks of one try for one skill, added up."""

    skill_id: str
    answers: int
    marked: int
    # Sums over the marked answers. The weight is the marks of a test question, or the
    # share of the skill in an interview
    weighted_sum: int
    weight: int
    plain_sum: int
    # The interviewer. Empty for a test
    asked_by: str = ""


@dataclass(frozen=True)
class DiscussionFact:
    """The group discussion of one try, when it counts in the score of the round."""

    weight: int
    # 0 to 100. Empty while it is scored, or when that failed
    mark: int | None
    has_failed: bool = False


@dataclass
class AttemptFacts:
    id: str
    step_id: str
    number: int
    state: str


@dataclass
class ApplicationFacts:
    """Everything the score and the next action of one application depend on."""

    # Oldest first
    attempts: list[AttemptFacts] = field(default_factory=list)
    # By attempt, finished ones only
    tallies: dict[str, list[SkillTally]] = field(default_factory=dict)
    warnings_to_check: int = 0
    help_waiting: int = 0
    window_ends_at: datetime | None = None
    window_step_id: str | None = None
    new_time_requested: bool = False
    second_tries: set[str] = field(default_factory=set)
    left_out: set[str] = field(default_factory=set)
    # By attempt: must-ask questions of an ended interview that were never asked
    not_asked: dict[str, int] = field(default_factory=dict)
    # By attempt, only those that count
    discussions: dict[str, DiscussionFact] = field(default_factory=dict)
    # By attempt: the hiring team took the discussion out of the score
    excluded_discussions: set[str] = field(default_factory=set)

    def counted(self, step_id: str) -> AttemptFacts | None:
        """The latest finished try of a step."""
        finished = [
            attempt
            for attempt in self.attempts
            if attempt.step_id == step_id and attempt.state == AttemptState.SUBMITTED
        ]
        return max(finished, key=lambda attempt: attempt.number, default=None)

    def is_running(self, step_id: str) -> bool:
        return any(
            attempt.step_id == step_id and attempt.state in RUNNING_STATES
            for attempt in self.attempts
        )

    @property
    def has_finished_step(self) -> bool:
        return any(attempt.state == AttemptState.SUBMITTED for attempt in self.attempts)

    def answers_to_mark(self, step_id: str) -> int:
        attempt = self.counted(step_id)
        if attempt is None:
            return 0
        return sum(t.answers - t.marked for t in self.tallies.get(attempt.id, []))


@dataclass
class ApplicationOverview:
    score: ScoreSummary
    warnings_to_check: int
    next_action: NextAction
    next_step: CampaignStep | None
    current_step: CampaignStep | None
    # The same without help requests, which are private between the candidate and HR
    interviewer_action: NextAction
    facts: ApplicationFacts


# Scores


def round_ratio(numerator: int, denominator: int) -> int:
    """Divide and round to a whole number, half up, without floating point errors."""
    return (2 * numerator + denominator) // (2 * denominator)


def weighted_average(pairs: Iterable[tuple[int, int]]) -> int | None:
    """Average of (value, weight). A plain average when every weight is 0."""
    values = list(pairs)
    if not values:
        return None
    weight = sum(share for _, share in values)
    if weight == 0:
        return round_ratio(sum(value for value, _ in values), len(values))
    return round_ratio(sum(value * share for value, share in values), weight)


def average_tallies(tallies: Sequence[SkillTally]) -> int | None:
    """Average mark, or None without answers or while one has no mark."""
    answers = sum(tally.answers for tally in tallies)
    if answers == 0 or any(tally.marked < tally.answers for tally in tallies):
        return None
    weight = sum(tally.weight for tally in tallies)
    if weight == 0:
        return round_ratio(sum(tally.plain_sum for tally in tallies), answers)
    return round_ratio(sum(tally.weighted_sum for tally in tallies), weight)


def score_attempt(step: CampaignStep, tallies: Sequence[SkillTally]) -> int | None:
    """The score of one try. HR can give each part of an interview its own weight."""
    weights: dict[str, int] = {}
    if step.kind == StepKind.INTERVIEW:
        weights = {
            lead.role: lead.weight
            for lead in read_interview_setup(step).interviewers
            if lead.weight is not None
        }
    if not weights:
        return average_tallies(tallies)
    parts: list[tuple[int, int]] = []
    for role in dict.fromkeys(tally.asked_by for tally in tallies):
        score = average_tallies([row for row in tallies if row.asked_by == role])
        if score is None:
            return None
        parts.append((score, weights.get(role, 0)))
    return weighted_average(parts)


def add_discussion(score: int | None, discussion: DiscussionFact) -> int | None:
    """The score of an interview round. Never a part of it alone."""
    if score is None or discussion.mark is None:
        return None
    return weighted_average(
        [(score, 100 - discussion.weight), (discussion.mark, discussion.weight)]
    )


def calculate_score(
    facts: ApplicationFacts,
    steps: Sequence[CampaignStep],
    skills: Sequence[CampaignSkill],
) -> ScoreSummary:
    active = [step for step in steps if step.id not in facts.left_out]
    excluded: set[str] = set()
    results: list[StepScore] = []
    counted_tallies: list[SkillTally] = []
    has_started = False
    for step in active:
        attempt = facts.counted(step.id)
        score = None
        not_asked = 0
        parts = None
        if attempt is not None:
            has_started = True
            tallies = facts.tallies.get(attempt.id, [])
            counted_tallies.extend(tallies)
            not_asked = facts.not_asked.get(attempt.id, 0)
            # The others answered more questions, so a number would not be fair
            score = None if not_asked else score_attempt(step, tallies)
            discussion = facts.discussions.get(attempt.id)
            if step.kind == StepKind.GROUP_DISCUSSION:
                score = discussion.mark if discussion is not None else None
                if attempt.id in facts.excluded_discussions:
                    excluded.add(step.id)
            elif discussion is not None:
                parts = ScoreParts(
                    interview=score,
                    discussion=discussion.mark,
                    discussion_weight=discussion.weight,
                )
                score = add_discussion(score, discussion)
        results.append(
            StepScore(
                step_id=step.id,
                kind=StepKind(step.kind),
                name=step.name,
                score=score,
                below_pass_mark=score is not None and score < step.pass_mark,
                not_asked=not_asked,
                parts=parts,
            )
        )

    scored = [
        (result.score, step.weight)
        for result, step in zip(results, active, strict=True)
        if result.score is not None
    ]
    if not has_started:
        status, total = ScoreStatus.NOT_STARTED, None
    elif not scored or len(scored) < len(active) - len(excluded):
        # Never a partial total
        status, total = ScoreStatus.INCOMPLETE, None
    else:
        status, total = ScoreStatus.COMPLETE, weighted_average(scored)

    return ScoreSummary(
        status=status,
        total=total,
        steps=results,
        skills=[
            SkillScore(
                skill_id=skill.id,
                name=skill.name,
                score=average_tallies(
                    [tally for tally in counted_tallies if tally.skill_id == skill.id]
                ),
            )
            for skill in skills
        ],
        below_pass_mark=list(
            dict.fromkeys(
                result.kind.value for result in results if result.below_pass_mark
            )
        ),
    )


def to_level(score: int | None) -> int | None:
    """A score on the 1 to 5 scale of the teammates' ratings."""
    if score is None:
        return None
    return min(5, max(1, round_ratio(score, 20)))


def tally_criteria(
    step: CampaignStep, scores: dict[int, int | None]
) -> list[SkillTally]:
    """The marks for the scoring guide of a round, added up for each skill."""
    tallies: dict[str, SkillTally] = {}
    for number, line in enumerate(step.content.get("criteria", [])):
        skill_id, share = line["skill_id"], line["marks"]
        tally = tallies.setdefault(skill_id, SkillTally(skill_id, 0, 0, 0, 0, 0))
        tally.answers += 1
        score = scores.get(number)
        if score is not None:
            tally.marked += 1
            tally.weighted_sum += score * share
            tally.weight += share
            tally.plain_sum += score
    return list(tallies.values())


# The report


def find_report_state(
    detail: ApplicationDetail,
    *,
    has_text: bool,
    is_scoring: bool,
    marking: Collection[str],
    writing: str | None,
) -> ReportState:
    """The first line that is true decides.

    `is_scoring`: a group discussion gets its score. `marking`: status of the marking job
    of each counted try. `writing`: status of the job that writes the report.
    """
    if detail.withdrawn_at is not None:
        return ReportState.REMOVED
    if has_text:
        return ReportState.READY
    active = {step.step_id: step for step in detail.steps if not step.left_out}
    attempts = [row for row in detail.attempts if row.step_id in active]
    if not attempts:
        return ReportState.NOT_STARTED
    is_finished = all(step.finished for step in active.values())
    is_marking = is_scoring or not WORKING.isdisjoint(marking)
    if writing in WORKING or (is_finished and is_marking):
        return ReportState.PREPARING
    if any(row.state == AttemptState.NEEDS_TEAM for row in attempts):
        return ReportState.NEEDS_TEAM
    if not is_finished:
        return ReportState.IN_PROGRESS
    if writing == JobStatus.DONE and JobStatus.FAILED not in marking:
        # The job saves nothing when there is no answer to write about
        return ReportState.NO_ANSWERS
    # Also rounds that ended before reports were made by themselves
    return ReportState.FAILED


def list_shares(weights: Sequence[int]) -> list[float]:
    """Percent of each round that counts. Equal parts when every weight is 0."""
    total = sum(weights)
    if total == 0:
        return [round(100 / len(weights), 1) for _ in weights]
    return [round(100 * weight / total, 1) for weight in weights]


def list_next_steps(
    detail: ApplicationDetail,
    text: ReportText,
    *,
    checks_to_review: int,
    is_scoring: bool,
) -> list[str]:
    """What to do before deciding. From the data, not from AI."""
    active = [step for step in detail.steps if not step.left_out]
    steps = []
    if text.is_outdated:
        steps.append("Make the report again, because something changed since.")
    if checks_to_review:
        steps.append(
            f"Look at {_count(checks_to_review, 'moment')} noted during the rounds."
        )
    if to_mark := sum(step.answers_to_mark for step in active):
        steps.append(f"Mark {_count(to_mark, 'answer')}.")
    if not is_scoring and any(
        step.parts is not None and step.parts.discussion is None for step in active
    ):
        steps.append(
            "Score the group discussion again, or leave it out of the round's score."
        )
    if text.skills_not_covered:
        names = ", ".join(skill.name for skill in text.skills_not_covered)
        steps.append(f"Talk about what was not tested: {names}.")
    steps.append("Read the answers behind any score you are unsure about.")
    if detail.allowed.can_decide:
        steps.append("Then record your decision.")
    return steps


def has_answer(value: Mapping[str, object]) -> bool:
    """Whether a saved test answer is more than an empty field."""
    return value.get("option") is not None or any(
        str(value.get(name) or "").strip() for name in ("text", "code")
    )


# Next action


def find_current_step(
    application: Application, steps: Sequence[CampaignStep]
) -> CampaignStep | None:
    """The round they are in now. None before the first one and after the decision."""
    if application.stage not in ROUND_STAGES:
        return None
    return next(
        (step for step in steps if step.id == application.current_step_id), None
    )


def name_step(step: CampaignStep, steps: Sequence[CampaignStep]) -> str:
    """`online test`, or its own name when the job has several of this kind."""
    is_only = sum(other.kind == step.kind for other in steps) == 1
    return STEP_NAMES[step.kind] if is_only or not step.name else f"“{step.name}”"


def find_next_step(
    application: Application, facts: ApplicationFacts, steps: Sequence[CampaignStep]
) -> CampaignStep | None:
    """The step that moving forward opens: not finished and not left out."""
    if application.stage in FINAL_STAGES:
        return None
    current = find_current_step(application, steps)
    if current is None and application.stage != Stage.APPLIED:
        return None
    return next(
        (
            step
            for step in sorted(steps, key=lambda step: step.position)
            if (current is None or step.position > current.position)
            and step.id not in facts.left_out
            and facts.counted(step.id) is None
        ),
        None,
    )


def find_interview_to_join(
    application: Application, facts: ApplicationFacts, steps: Sequence[CampaignStep]
) -> CampaignStep | None:
    """The interview the candidate still has to join, so its time matters."""
    if application.stage in FINAL_STAGES or application.withdrawn_at is not None:
        return None
    current = find_current_step(application, steps)
    for step in steps:
        if (
            step.kind in CALL_KINDS
            and step.id not in facts.left_out
            and not facts.is_running(step.id)
            and (
                step.id in facts.second_tries
                or (step is current and facts.counted(step.id) is None)
            )
        ):
            return step
    return None


def has_window_for(facts: ApplicationFacts, step: CampaignStep) -> bool:
    """Whether the saved time is for this interview, and not for an earlier one."""
    return facts.window_ends_at is not None and facts.window_step_id in (None, step.id)


def is_time_missed(
    application: Application,
    facts: ApplicationFacts,
    steps: Sequence[CampaignStep],
    now: datetime,
) -> bool:
    step = find_interview_to_join(application, facts, steps)
    if step is None or facts.window_ends_at is None or not has_window_for(facts, step):
        return False
    # They did join, and the team chooses how to go on
    has_stopped = any(
        attempt.step_id == step.id and attempt.state == AttemptState.NEEDS_TEAM
        for attempt in facts.attempts
    )
    return facts.window_ends_at < now and not has_stopped


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}" if number == 1 else f"{number} {noun}s"


def choose_next_action(
    application: Application,
    facts: ApplicationFacts,
    steps: Sequence[CampaignStep],
    now: datetime,
    *,
    with_help_requests: bool = True,
) -> NextAction:
    """The first line that is true decides. The order is part of the rules."""
    active = [step for step in steps if step.id not in facts.left_out]
    active_ids = {step.id for step in active}
    current = find_current_step(application, active)

    def team(code: ActionCode, text: str) -> NextAction:
        return NextAction(code=code, text=text, who=ActionOwner.TEAM)

    def candidate(code: ActionCode, text: str) -> NextAction:
        return NextAction(code=code, text=text, who=ActionOwner.CANDIDATE)

    if application.withdrawn_at is not None:
        return NextAction(
            code=ActionCode.WITHDRAWN,
            text="Personal data removed",
            who=ActionOwner.NOBODY,
        )
    if application.stage in FINAL_STAGES:
        return NextAction(
            code=ActionCode.DECIDED, text="Decided", who=ActionOwner.NOBODY
        )
    if with_help_requests and facts.help_waiting:
        return team(ActionCode.ANSWER_REQUEST, "Answer a request")
    if any(
        attempt.state == AttemptState.NEEDS_TEAM and attempt.step_id in active_ids
        for attempt in facts.attempts
    ):
        return team(ActionCode.SESSION_STOPPED, "Session stopped. Choose what happens")
    to_join = find_interview_to_join(application, facts, steps)
    # A request from before a finished interview needs no answer any more
    if (
        facts.new_time_requested
        and to_join is not None
        and has_window_for(facts, to_join)
    ):
        return team(ActionCode.NEW_TIME_REQUESTED, "Asked for another time")
    for step in active:
        if step.id in facts.second_tries:
            return candidate(
                ActionCode.SECOND_TRY_OPEN,
                f"Waiting for the {name_step(step, steps)} (second try)",
            )
    if application.stage == Stage.APPLIED:
        return team(ActionCode.REVIEW_APPLICATION, "Review and move forward")
    if is_time_missed(application, facts, steps, now):
        return team(ActionCode.MISSED_TIME, "Missed the time. Offer a new one")
    if to_join is not None and not has_window_for(facts, to_join):
        return team(
            ActionCode.SET_INTERVIEW_TIME,
            f"Set a time for the {name_step(to_join, steps)}",
        )
    if current is not None:
        name = name_step(current, steps)
        if facts.is_running(current.id):
            return candidate(ActionCode.STEP_RUNNING, f"Taking the {name}")
        if facts.counted(current.id) is None:
            return candidate(ActionCode.STEP_WAITING, f"Waiting for the {name}")
    if facts.warnings_to_check:
        return team(
            ActionCode.CHECK_WARNINGS,
            f"Check {_count(facts.warnings_to_check, 'warning')}",
        )
    to_mark = sum(facts.answers_to_mark(step.id) for step in active)
    if to_mark:
        return team(ActionCode.MARK_ANSWERS, f"Mark {_count(to_mark, 'answer')}")
    if any(
        (attempt := facts.counted(step.id)) is not None
        and (found := facts.discussions.get(attempt.id)) is not None
        and found.has_failed
        for step in active
    ):
        return team(ActionCode.MARK_ANSWERS, "Score the group discussion again")
    if find_next_step(application, facts, steps) is not None:
        return team(ActionCode.NEXT_STEP, "Decide on the next step")
    return team(ActionCode.FINAL_DECISION, "Make the final decision")


# Text


def label_action(action: str) -> str:
    """`application.answers_opened` becomes `Answers opened`."""
    return action.rpartition(".")[2].replace("_", " ").capitalize()


def _safe_cell(value: object) -> str:
    text = "" if value is None else str(value)
    return f"'{text}" if text.startswith(FORMULA_STARTS) else text


def write_csv(columns: Sequence[str], rows: Iterable[Sequence[object]]) -> str:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([_safe_cell(column) for column in columns])
    writer.writerows([_safe_cell(value) for value in row] for row in rows)
    return output.getvalue()


def export_filename(campaign_name: str, day: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", campaign_name.lower()).strip("-") or "campaign"
    return f"{slug[:60]}-results-{day}.csv"
