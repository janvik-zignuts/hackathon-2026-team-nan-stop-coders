"""Scores a group discussion in the worker. It runs apart from the call."""

import asyncio
import json
import logging
import re
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from sqlalchemy import select

from src.ai.config import ai_settings
from src.ai.constants import AIErrorCode
from src.ai.service import generate
from src.attempts import tasks as attempt_tasks
from src.attempts.utils import is_quote_in, mentions_honesty
from src.background_jobs.exceptions import JobFailedError
from src.background_jobs.models import BackgroundJob
from src.candidates.models import Application
from src.database import async_session_factory
from src.exceptions import ExternalServiceError
from src.gd_evaluations import service, utils
from src.gd_evaluations.constants import (
    FEATURE,
    HIDDEN_FROM_AI,
    INSTRUCTIONS,
    MAX_EVIDENCE,
    MAX_MOMENTS,
    MAX_QUOTE_WORDS,
    MAX_REMARKS,
    PROMPT_VERSION,
    Competency,
    Confidence,
    Coverage,
    EvaluationStatus,
    Flag,
)
from src.gd_evaluations.models import (
    CompetencyScore,
    DiscussionEvaluation,
    DiscussionMetric,
    DiscussionRubric,
)
from src.gd_evaluations.schemas import (
    CheckedCompetency,
    CheckedEvidence,
    CheckedMoment,
    CheckedPass,
    SuggestedAssessment,
    SuggestedCompetency,
    SuggestedEvidence,
)
from src.gd_evaluations.utils import CANDIDATE, Discussion, Measured
from src.interviews.utils import is_personal
from src.models import generate_id
from src.voice_interviews.models import VoiceSession

logger = logging.getLogger(__name__)

PASSES = 2
_NEVER_SCORED = re.compile(
    r"\b(accent|pronunciation|stammer\w*|stutter\w*|native speaker|mother tongue"
    r"|filler words?|speaking speed)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Task:
    """One discussion, as the AI gets it."""

    content: dict[str, Any]
    # By the short number that stands for the line in the content
    lines: Mapping[str, utils.Line]
    organisation_id: str | None
    model: str


async def evaluate_discussion(job: BackgroundJob) -> None:
    try:
        await _evaluate(job)
    except (ExternalServiceError, JobFailedError) as exc:
        if not exc.can_retry or job.attempts >= job.max_attempts:
            await _set_failed(job.subject_id)
        raise
    except (Exception, asyncio.CancelledError):
        # Also when the time of the job is over
        if job.attempts >= job.max_attempts:
            await _set_failed(job.subject_id)
        raise


async def _set_failed(evaluation_id: str) -> None:
    async with async_session_factory() as session:
        attempt_id, organisation_id = await service.set_failed(session, evaluation_id)
        await session.commit()
    if attempt_id is not None:
        # It waited for this score, and now there will be none
        await attempt_tasks.queue_recommendation(attempt_id, organisation_id)


async def _evaluate(job: BackgroundJob) -> None:
    async with async_session_factory() as session:
        row = (
            await session.execute(
                select(DiscussionEvaluation, DiscussionRubric, VoiceSession)
                .join(
                    DiscussionRubric,
                    DiscussionRubric.id == DiscussionEvaluation.rubric_id,
                )
                .join(VoiceSession, VoiceSession.id == DiscussionEvaluation.session_id)
                .join(Application, Application.id == VoiceSession.application_id)
                .where(
                    DiscussionEvaluation.id == job.subject_id,
                    DiscussionEvaluation.status == EvaluationStatus.PROCESSING,
                    DiscussionEvaluation.deleted_at.is_(None),
                    VoiceSession.deleted_at.is_(None),
                    Application.deleted_at.is_(None),
                    Application.withdrawn_at.is_(None),
                )
            )
        ).one_or_none()
        if row is None:
            return
        evaluation, rubric, voice = row
        discussion = await service.load_discussion(session, voice)
        is_abusive = await service.has_abuse(session, voice)

    facts = utils.measure(discussion)
    has_finished = bool((voice.discussion_summary or {}).get("has_finished"))
    limits, is_enough = utils.find_limits(
        discussion,
        has_finished=has_finished,
        is_abusive=is_abusive and not has_finished,
    )
    flags = [Flag.ABUSIVE] if is_abusive else []
    passes: list[CheckedPass] = []
    if is_enough:
        if ai_settings.AI_PROVIDER == "demo":
            # A score is never made up
            raise JobFailedError(AIErrorCode.NOT_CONFIGURED)
        task = Task(
            content=describe(discussion, facts, rubric, voice.plan),
            lines=number_lines(discussion),
            organisation_id=job.organisation_id,
            model=evaluation.model,
        )
        saved = [CheckedPass.model_validate(one) for one in evaluation.passes]
        passes = await run_passes(task, evaluation.id, saved)
    is_saved = await _save(
        evaluation.id, rubric, facts, limits, flags, passes, is_enough=is_enough
    )
    if is_saved:
        await attempt_tasks.queue_recommendation(voice.attempt_id, job.organisation_id)


# What the AI reads


def number_lines(discussion: Discussion) -> dict[str, utils.Line]:
    """Short numbers instead of IDs, because the AI copies them without mistakes."""
    return {f"t{number}": line for number, line in enumerate(discussion.lines, 1)}


def describe(
    discussion: Discussion,
    facts: Sequence[Measured],
    rubric: DiscussionRubric,
    plan: Mapping[str, Any],
) -> dict[str, Any]:
    """Of the candidate only the first name. Never how fast or fluently they spoke."""
    round_ = next(r for r in plan["rounds"] if r["type"] == "group_discussion")
    start = discussion.lines[0].started_at
    return {
        "topic": round_["topic"],
        "background": round_.get("brief", ""),
        "candidate": discussion.names[CANDIDATE],
        "candidate_side": round_.get("candidate_stance", "free"),
        "rubric": [
            {
                "competency": one["code"],
                "name": one["name"],
                "description": one["description"],
                "levels": one["anchors"],
            }
            for one in rubric.competencies
        ],
        "never_scored": rubric.not_scored,
        "facts": [
            {"fact": fact.name, "value": float(fact.value), "unit": fact.unit}
            for fact in facts
            if fact.value is not None and fact.name not in HIDDEN_FROM_AI
        ],
        "turns": [
            {
                "turn": number,
                "at": utils.format_offset((line.started_at - start).total_seconds()),
                "by": discussion.names.get(line.speaker_id, line.name),
                "role": (
                    "candidate"
                    if line.speaker_id == CANDIDATE
                    else "moderator"
                    if line.is_moderator
                    else "participant"
                ),
                "text": line.text,
                "typed": line.is_typed,
                "cut_off": line.interrupted_by is not None,
            }
            for number, line in number_lines(discussion).items()
        ],
    }


# The passes


async def run_passes(
    task: Task, evaluation_id: str, saved: Sequence[CheckedPass]
) -> list[CheckedPass]:
    """Two independent passes, and a third for what they disagree on.

    Each one is saved at once. A new try of the job pays only for what is missing.
    """
    passes = [one for one in saved if not one.is_third][:PASSES]
    third = next((one for one in saved if one.is_third), None)
    missing = PASSES - len(passes)
    if missing > 0:
        results = await asyncio.gather(
            *(_run_pass(task, evaluation_id, list(Competency)) for _ in range(missing)),
            return_exceptions=True,
        )
        errors = [one for one in results if isinstance(one, BaseException)]
        if errors:
            raise errors[0]
        passes += [one for one in results if isinstance(one, CheckedPass)]
    disputed = [
        competency
        for competency in Competency
        if utils.is_far_apart([one.competencies[competency].score for one in passes])
    ]
    if disputed:
        if third is None:
            third = await _run_pass(task, evaluation_id, disputed, is_third=True)
        passes.append(third)
    return passes


async def _run_pass(
    task: Task,
    evaluation_id: str,
    wanted: Sequence[Competency],
    *,
    is_third: bool = False,
) -> CheckedPass:
    checked = check_pass(await _ask(task, wanted), task.lines, wanted)
    unproven = [
        code
        for code in wanted
        if code not in checked.competencies or not checked.competencies[code].evidence
    ]
    if unproven:
        # Once more, only for these. Then a person has to look at them
        again = check_pass(await _ask(task, unproven), task.lines, unproven)
        for code, one in again.competencies.items():
            if one.evidence or code not in checked.competencies:
                checked.competencies[code] = one
    if set(checked.competencies) != set(wanted):
        raise JobFailedError(AIErrorCode.ANSWER_NOT_VALID, can_retry=True)
    checked.is_third = is_third
    async with async_session_factory() as session:
        await service.save_pass(session, evaluation_id, checked)
        await session.commit()
    return checked


async def _ask(task: Task, wanted: Sequence[Competency]) -> SuggestedAssessment:
    content = task.content
    if len(wanted) < len(Competency):
        content = {**content, "assess_only": list(wanted)}
    return await generate(
        SuggestedAssessment,
        instructions=INSTRUCTIONS,
        content=json.dumps(content, ensure_ascii=False),
        feature=FEATURE,
        prompt_version=PROMPT_VERSION,
        organisation_id=task.organisation_id,
        model=task.model,
    )


def check_pass(
    answer: SuggestedAssessment,
    lines: Mapping[str, utils.Line],
    wanted: Collection[Competency],
) -> CheckedPass:
    """Keep only what the transcript proves."""
    found: dict[Competency, CheckedCompetency] = {}
    for one in answer.competencies:
        if one.competency in wanted and one.competency not in found:
            found[one.competency] = _check_competency(one, lines)
    return CheckedPass(
        competencies=found,
        strengths=_keep_remarks(answer.strengths),
        improvements=_keep_remarks(answer.improvements),
        notable_moments=[
            CheckedMoment(
                line_id=lines[moment.turn].id,
                title=moment.title.strip()[:100],
                why=moment.why.strip()[:300],
            )
            for moment in answer.notable_moments
            if moment.turn in lines and _is_allowed(moment.title, moment.why)
        ][:MAX_MOMENTS],
    )


def _check_competency(
    one: SuggestedCompetency, lines: Mapping[str, utils.Line]
) -> CheckedCompetency:
    evidence = [
        checked
        for item in one.evidence
        if (checked := _check_evidence(item, lines)) is not None
    ]
    rationale = " ".join(
        re.split(r"(?<=[.!?])\s+", " ".join(one.rationale.split()))[:2]
    )
    return CheckedCompetency(
        score=one.score,
        anchor=one.anchor,
        evidence=evidence[:MAX_EVIDENCE],
        rationale=rationale if _is_allowed(rationale) else "",
    )


def _check_evidence(
    item: SuggestedEvidence, lines: Mapping[str, utils.Line]
) -> CheckedEvidence | None:
    """Only words the candidate really said in that turn."""
    line = lines.get(item.turn)
    if line is None or line.speaker_id != CANDIDATE:
        return None
    quote = " ".join(item.quote.split()[:MAX_QUOTE_WORDS]).strip("\"'“”‘’ ")
    if not is_quote_in(quote, [line.text]):
        return None
    why = item.why.strip()[:300]
    return CheckedEvidence(
        line_id=line.id, quote=quote, why=why if _is_allowed(why) else ""
    )


def _is_allowed(*texts: str) -> bool:
    return not (
        is_personal(*texts)
        or any(mentions_honesty(text) or _NEVER_SCORED.search(text) for text in texts)
    )


def _keep_remarks(remarks: Sequence[str]) -> list[str]:
    cleaned = [" ".join(remark.split())[:300] for remark in remarks]
    return [text for text in cleaned if text and _is_allowed(text)][:MAX_REMARKS]


# The result


def join_competency(
    code: Competency,
    passes: Sequence[CheckedPass],
    metric_score: Decimal | None,
    weight: int,
    anchors: Mapping[str, str],
) -> CompetencyScore:
    """One score from all passes and from what was measured."""
    answers = [one.competencies[code] for one in passes if code in one.competencies]
    scores = [one.score for one in answers]
    ai_score = utils.join_passes(scores)
    # The words of the pass that is closest to the result explain it best
    answers.sort(key=lambda one: (abs(one.score - ai_score), not one.evidence))
    evidence: list[CheckedEvidence] = []
    for answer in answers:
        for item in answer.evidence:
            if not any(utils.is_same_text(item.quote, kept.quote) for kept in evidence):
                evidence.append(item)
    confidence = utils.rate_confidence(scores, len(evidence))
    return CompetencyScore(
        competency=code,
        weight=weight,
        ai_scores=scores,
        ai_score=ai_score,
        metric_score=metric_score,
        score=utils.combine(ai_score, metric_score),
        anchor=anchors.get(str(answers[0].anchor), ""),
        confidence=confidence,
        needs_review=not evidence or utils.is_far_apart(scores),
        evidence=[item.model_dump() for item in evidence[:MAX_EVIDENCE]],
        rationale=answers[0].rationale,
    )


async def _save(
    evaluation_id: str,
    rubric: DiscussionRubric,
    facts: Sequence[Measured],
    limits: Sequence[Coverage],
    flags: list[Flag],
    passes: Sequence[CheckedPass],
    *,
    is_enough: bool,
) -> bool:
    async with async_session_factory() as session:
        evaluation = await service.lock_evaluation(session, evaluation_id)
        if evaluation is None or evaluation.status != EvaluationStatus.PROCESSING:
            # The person's data was deleted in the meantime
            return False
        for fact in facts:
            session.add(
                DiscussionMetric(
                    id=generate_id(),
                    evaluation_id=evaluation_id,
                    name=fact.name,
                    value=fact.value,
                    unit=fact.unit,
                    opportunities=fact.opportunities,
                    competency=fact.competency,
                    score=fact.score,
                )
            )
        evaluation.coverage = list(limits)
        evaluation.status = EvaluationStatus.INSUFFICIENT
        if is_enough:
            measured = utils.score_metrics(facts)
            anchors = {one["code"]: one["anchors"] for one in rubric.competencies}
            rows = [
                join_competency(
                    code,
                    passes,
                    measured.get(code),
                    evaluation.weights[code],
                    anchors.get(code, {}),
                )
                for code in Competency
            ]
            for row in rows:
                row.id = generate_id()
                row.evaluation_id = evaluation_id
                session.add(row)
            overall = utils.average((row.score, row.weight) for row in rows)
            evaluation.status = EvaluationStatus.READY
            evaluation.overall = overall
            evaluation.band = utils.find_band(overall)
            confidence = utils.rate_overall_confidence(
                [Confidence(row.confidence) for row in rows], limits
            )
            evaluation.confidence = confidence
            if any(utils.is_far_apart(row.ai_scores) for row in rows):
                flags.append(Flag.AI_DISAGREED)
            if any(not row.evidence for row in rows):
                flags.append(Flag.NO_EVIDENCE)
            if confidence is Confidence.LOW:
                flags.append(Flag.LOW_CONFIDENCE)
            evaluation.strengths = passes[0].strengths
            evaluation.improvements = passes[0].improvements
            evaluation.notable_moments = [
                moment.model_dump() for moment in passes[0].notable_moments
            ]
        evaluation.flags = list(flags)
        evaluation.mark_updated(None)
        await session.commit()
        return True
