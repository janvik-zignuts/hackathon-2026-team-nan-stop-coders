"""Sums up the answers of one candidate as a suggestion for the recruiter."""

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select

from src.ai import service as ai_service
from src.ai.config import ai_settings
from src.ai.constants import AIErrorCode
from src.attempts.utils import mentions_honesty
from src.background_jobs.exceptions import JobFailedError
from src.background_jobs.models import BackgroundJob
from src.campaigns.constants import SkillNeed
from src.candidates.models import Application
from src.database import async_session_factory
from src.interviews.utils import is_personal
from src.reports import service
from src.reports.constants import (
    EXPLORE_BELOW,
    MAX_NEXT_QUESTIONS,
    MAX_REASONS,
    MIN_ANSWERS_FOR_CONFIDENCE,
    RECOMMENDATION_FEATURE,
    RECOMMENDATION_INSTRUCTIONS,
    RECOMMENDATION_PROMPT_VERSION,
    STRENGTH_FROM,
    Confidence,
    ReasonKind,
    RecommendationLabel,
)
from src.reports.models import Recommendation
from src.reports.schemas import SuggestedReason, SuggestedRecommendation
from src.reports.service import Evidence
from src.rounds.utils import clean, clean_list

MAX_HEADLINE_LENGTH = 160
MAX_REASON_LENGTH = 500
MAX_QUESTION_LENGTH = 300


async def recommend(job: BackgroundJob) -> None:
    """Replace the suggestion for one application. Its stage never changes here."""
    async with async_session_factory() as session:
        application = await session.scalar(
            select(Application).where(
                Application.id == job.subject_id,
                Application.organisation_id == job.organisation_id,
                Application.deleted_at.is_(None),
                Application.withdrawn_at.is_(None),
            )
        )
        if application is None:
            return
        # Before the marks are read, so a mark that changes now makes it outdated
        based_on_at = datetime.now(UTC)
        evidence = await service.load_evidence(session, application)
    if not evidence.answers:
        return

    is_simulated = ai_settings.AI_PROVIDER == "demo"
    if is_simulated:
        answer = _prepare_example(evidence)
    else:
        answer = await ai_service.generate_checked(
            SuggestedRecommendation,
            find_problems=lambda answer: _find_problems(answer, evidence),
            instructions=RECOMMENDATION_INSTRUCTIONS,
            content=_describe(evidence),
            feature=RECOMMENDATION_FEATURE,
            prompt_version=RECOMMENDATION_PROMPT_VERSION,
            organisation_id=job.organisation_id,
        )
    reasons = _keep_valid_reasons(answer.reasons, evidence)
    if not reasons:
        # Without an answer behind it, nobody could check it
        raise JobFailedError(AIErrorCode.ANSWER_NOT_VALID, can_retry=not is_simulated)
    headline = clean(answer.headline, MAX_HEADLINE_LENGTH)
    summary = clean(answer.summary)
    next_questions = clean_list(
        [row for row in answer.next_questions if not _is_not_allowed(row)],
        limit=MAX_NEXT_QUESTIONS,
        length=MAX_QUESTION_LENGTH,
    )

    async with async_session_factory() as session:
        application = await session.scalar(
            select(Application)
            .where(
                Application.id == job.subject_id,
                Application.deleted_at.is_(None),
                # The person could have asked to delete their data in the meantime
                Application.withdrawn_at.is_(None),
            )
            .with_for_update()
        )
        if application is None:
            return
        old = await service.find_recommendation(session, application.id)
        if old is not None:
            old.mark_deleted(None)
            # Only one can be active
            await session.flush()
        session.add(
            Recommendation(
                organisation_id=application.organisation_id,
                application_id=application.id,
                label=answer.label,
                confidence=_limit_confidence(answer.confidence, evidence),
                headline="" if _is_not_allowed(headline) else headline,
                summary="" if _is_not_allowed(summary) else summary,
                reasons=reasons,
                next_questions=next_questions,
                skill_ids_not_covered=[skill.id for skill in evidence.not_covered],
                based_on_at=based_on_at,
                is_simulated=is_simulated,
            )
        )
        await session.commit()


def _describe(evidence: Evidence) -> dict[str, object]:
    """What the AI reads. Never the name, the resume or what the browser noticed."""
    return {
        "job_title": evidence.job_title,
        "skills": [
            {"name": skill.name, "need": skill.need, "weight": skill.weight}
            for skill in evidence.skills
        ],
        "total_score": evidence.total,
        "rounds_below_pass_mark": evidence.below_pass_mark,
        "skills_without_answers": [skill.name for skill in evidence.not_covered],
        "answers": [
            {
                "number": number,
                "round": answer.kind,
                "skill": answer.skill,
                "question": answer.question,
                "score": answer.score,
                "reason": answer.reason,
                "quote": answer.quote,
                "covered_points": answer.covered_points or [],
                "missed_points": answer.missed_points or [],
            }
            for number, answer in enumerate(evidence.answers, start=1)
        ],
    }


def _is_not_allowed(text: str) -> bool:
    return mentions_honesty(text) or is_personal(text)


def _find_problems(answer: SuggestedRecommendation, evidence: Evidence) -> list[str]:
    problems: list[str] = []
    if not _keep_valid_reasons(answer.reasons, evidence):
        problems.append("Give reasons, each with the `number` of an answer.")
    if any(not 1 <= row.answer <= len(evidence.answers) for row in answer.reasons):
        problems.append("`answer` must be the `number` of an answer in the list.")
    if not answer.headline.strip():
        problems.append("Give a `headline`.")
    texts = [
        answer.headline,
        answer.summary,
        *(row.text for row in answer.reasons),
        *answer.next_questions,
    ]
    if any(_is_not_allowed(text) for text in texts):
        problems.append("Write only about skills. Nothing about honesty or the person.")
    return problems


def _keep_valid_reasons(
    suggested: Sequence[SuggestedReason], evidence: Evidence
) -> list[dict[str, Any]]:
    kept = []
    for reason in suggested:
        text = clean(reason.text, MAX_REASON_LENGTH)
        if (
            not text
            or not 1 <= reason.answer <= len(evidence.answers)
            or _is_not_allowed(text)
        ):
            continue
        answer = evidence.answers[reason.answer - 1]
        kept.append(
            {
                "kind": reason.kind,
                "text": text,
                "attempt_id": answer.attempt_id,
                "question_id": answer.question_id,
                "turn_id": answer.turn_id,
                "criterion": answer.criterion,
            }
        )
    return kept[:MAX_REASONS]


def _limit_confidence(suggested: Confidence, evidence: Evidence) -> Confidence:
    """Missing answers or marks lower it, whatever the AI says."""
    marked = sum(answer.score is not None for answer in evidence.answers)
    if marked < MIN_ANSWERS_FOR_CONFIDENCE:
        return Confidence.LOW
    is_incomplete = marked < len(evidence.answers) or any(
        skill.need == SkillNeed.REQUIRED for skill in evidence.not_covered
    )
    if is_incomplete and suggested == Confidence.HIGH:
        return Confidence.MEDIUM
    return suggested


def _prepare_example(evidence: Evidence) -> SuggestedRecommendation:
    """For AI_PROVIDER=demo: only from the scores."""
    if evidence.total is None:
        label = RecommendationLabel.REVIEW_FURTHER
    elif evidence.total >= STRENGTH_FROM and not evidence.below_pass_mark:
        label = RecommendationLabel.RECOMMEND_ADVANCE
    elif evidence.total < EXPLORE_BELOW:
        label = RecommendationLabel.NOT_RECOMMENDED
    else:
        label = RecommendationLabel.REVIEW_FURTHER
    numbered = [
        (number, answer)
        for number, answer in enumerate(evidence.answers, start=1)
        if answer.score is not None
    ] or list(enumerate(evidence.answers, start=1))
    by_score = sorted(numbered, key=lambda row: row[1].score or 0)
    # The lowest and the highest, once each
    chosen = dict([by_score[0], by_score[-1]])
    open_skills = [skill.name for skill in evidence.not_covered] or [
        by_score[0][1].skill
    ]
    return SuggestedRecommendation(
        label=label,
        confidence=Confidence.LOW,
        headline="Prepared example from the scores",
        summary="A prepared example, made only from the scores. No AI was used.",
        reasons=[
            SuggestedReason(
                answer=number,
                kind=ReasonKind.STRENGTH
                if answer.score is not None and answer.score >= EXPLORE_BELOW
                else ReasonKind.EXPLORE,
                text=f"{answer.skill}: this answer has {answer.score} of 100."
                if answer.score is not None
                else f"{answer.skill}: this answer has no mark yet.",
            )
            for number, answer in chosen.items()
        ],
        next_questions=[
            f"Can you tell us about work where you used {skill}?"
            for skill in open_skills[:MAX_NEXT_QUESTIONS]
        ],
    )
