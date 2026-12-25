"""add scores of group discussions, skipped recordings and recording retention

Revision ID: b8e5d2a9f473
Revises: a7d4c1f8e362
Create Date: 2026-12-26 18:00:00.000000

"""

import uuid

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "b8e5d2a9f473"
down_revision = "a7d4c1f8e362"
branch_labels = None
depends_on = None


def _competency(code, name, weight, description, low, middle, high):
    return {
        "code": code,
        "name": name,
        "weight": weight,
        "description": description,
        "anchors": {"1": low, "3": middle, "5": high},
    }


# Version 1. Never edit it: a change of the rubric is a new row with a new version
COMPETENCIES = [
    _competency(
        "content",
        "Content and knowledge",
        15,
        "What they bring to the topic: relevant facts, examples and angles.",
        "Stays with general statements, or repeats what others already said.",
        "Makes relevant points with some support, mostly on familiar ground.",
        "Brings several specific, relevant points with examples or facts, and an angle "
        "nobody else had raised.",
    ),
    _competency(
        "reasoning",
        "Logical reasoning and structure",
        15,
        "How they get from a claim to a conclusion.",
        "Makes claims without a reason, or contradicts themselves.",
        "Gives a reason for most claims, but leaves gaps or ignores the other side.",
        "Builds clear arguments with claim, reason and consequence, and weighs the "
        "other side.",
    ),
    _competency(
        "clarity",
        "Clarity of communication",
        15,
        "Whether the group can follow what they mean. Not how they sound.",
        "The point often cannot be understood, even with goodwill.",
        "The point is understandable, though sometimes long or indirect.",
        "Makes each point easy to follow, in few words, and says it differently when "
        "someone did not understand.",
    ),
    _competency(
        "listening",
        "Active listening",
        15,
        "Whether what they say builds on what others said.",
        "Speaks past the others, or misstates what they said.",
        "Sometimes refers to others, mostly to agree or disagree in general.",
        "Takes up specific points of others correctly, and answers or develops them.",
    ),
    _competency(
        "initiative",
        "Initiative and leadership",
        10,
        "Whether they move the discussion forward without being asked.",
        "Speaks only when asked, and leaves the direction to others.",
        "Joins by themselves and now and then opens a new aspect.",
        "Opens new aspects, brings the group back to the topic or a decision, and "
        "leaves others room.",
    ),
    _competency(
        "teamwork",
        "Teamwork and interpersonal behaviour",
        10,
        "How they treat the others, also when they disagree.",
        "Dismisses or talks over others, or attacks the person.",
        "Is polite and lets others finish, with little effort to include them.",
        "Disagrees with respect, credits others, and invites or connects their views.",
    ),
    _competency(
        "composure",
        "Confidence and composure",
        10,
        "How they hold a position under pressure. Not how fluent they are.",
        "Drops the point as soon as someone disagrees, or gets angry.",
        "Keeps to the point in calm moments, less so when challenged.",
        "Stays calm when interrupted or challenged, returns to the point, and changes "
        "their mind for a good reason.",
    ),
    _competency(
        "participation",
        "Balance of participation",
        10,
        "Whether they take a fair part: neither absent nor dominating.",
        "Hardly takes part when there is room, or leaves no room for others.",
        "Takes part regularly, with some long silences or long speeches.",
        "Takes part throughout, in turns of a sensible length, and leaves room.",
    ),
]
NOT_SCORED = [
    "Accent and pronunciation",
    "Grammar, unless the meaning is lost",
    "Voice, speaking speed, pauses, filler words and stammering",
    "Appearance, camera and surroundings",
    "Gender, age, origin, religion, disability, family and any other personal trait",
    "Which side of the topic they take",
    "Connection problems, and time on mute",
]

OLD_STATUS = "status IN ('starting', 'active', 'ending', 'complete', 'failed')"
NEW_STATUS = (
    "status IN ('starting', 'active', 'ending', 'complete', 'failed', 'skipped')"
)
OLD_PROCESSING = (
    "processing_status IN ('waiting', 'ready', 'original', 'failed', 'deleted')"
)
NEW_PROCESSING = (
    "processing_status IN "
    "('waiting', 'ready', 'original', 'failed', 'deleted', 'skipped')"
)
RECORDING_COMMENTS = (
    (
        "mode",
        10,
        "audio / video",
        "audio / video / off",
    ),
    (
        "status",
        20,
        "starting / active / ending / complete / failed",
        "starting / active / ending / complete / failed / skipped",
    ),
    (
        "processing_status",
        20,
        "waiting / ready / original / failed / deleted",
        "waiting / ready / original / failed / deleted / skipped",
    ),
)


def _json_list(name: str, comment: str) -> sa.Column:
    return sa.Column(
        name,
        postgresql.JSONB(astext_type=sa.Text()),
        server_default=sa.text("'[]'::jsonb"),
        nullable=False,
        comment=comment,
    )


def _audit_columns() -> list[sa.Column]:
    return [
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
    ]


def _evaluation_id() -> sa.Column:
    return sa.Column(
        "evaluation_id",
        sa.String(length=36),
        nullable=False,
        comment="Score it is part of",
    )


def upgrade() -> None:
    rubric = op.create_table(
        "gd_rubric",
        sa.Column(
            "version", sa.Integer(), nullable=False, comment="The highest one is used"
        ),
        sa.Column(
            "competencies",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            comment="[{code, name, description, weight, anchors: {1, 3, 5}}]",
        ),
        sa.Column(
            "not_scored",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            comment="What must never change a score",
        ),
        *_audit_columns(),
        sa.CheckConstraint("version > 0", name="ck_gd_rubric_version"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_gd_rubric")),
        sa.UniqueConstraint("version", name=op.f("uq_gd_rubric_version")),
        comment="Versions of the rubric for group discussions",
    )
    op.bulk_insert(
        rubric,
        [
            {
                "id": str(uuid.uuid4()),
                "version": 1,
                "competencies": COMPETENCIES,
                "not_scored": NOT_SCORED,
            }
        ],
    )

    op.create_table(
        "gd_evaluation",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Whose it is",
        ),
        sa.Column(
            "session_id", sa.String(length=36), nullable=False, comment="Interview"
        ),
        sa.Column("rubric_id", sa.String(length=36), nullable=False, comment="Rubric"),
        sa.Column(
            "version", sa.Integer(), nullable=False, comment="1 for the first score"
        ),
        sa.Column(
            "is_current",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
            comment="The version that is shown",
        ),
        sa.Column(
            "status",
            sa.String(length=30),
            server_default=sa.text("'processing'"),
            nullable=False,
            comment="processing / ready / insufficient_evidence / failed",
        ),
        sa.Column(
            "weights",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            comment="Percent of each competency, copied from the invitation",
        ),
        sa.Column(
            "round_weight",
            sa.Integer(),
            nullable=False,
            comment="Percent of the score of the interview round",
        ),
        sa.Column(
            "model",
            sa.String(length=100),
            server_default=sa.text("''"),
            nullable=False,
            comment="AI model that assessed it",
        ),
        sa.Column(
            "prompt_version",
            sa.String(length=20),
            nullable=False,
            comment="Version of the instructions",
        ),
        sa.Column(
            "overall",
            sa.Numeric(precision=2, scale=1),
            nullable=True,
            comment="1 to 5, with the changes of people",
        ),
        sa.Column(
            "band",
            sa.String(length=20),
            nullable=True,
            comment="strong / good / developing / needs_improvement",
        ),
        sa.Column(
            "confidence",
            sa.String(length=10),
            nullable=True,
            comment="high / medium / low",
        ),
        _json_list("coverage", "Codes of what limits the score"),
        _json_list("flags", "Codes of what a person should look at"),
        _json_list("strengths", "At most 3"),
        _json_list("improvements", "At most 3"),
        _json_list("notable_moments", "[{line_id, title, why}]"),
        _json_list(
            "passes", "Checked answers of the AI, so that a new try does not pay again"
        ),
        sa.Column(
            "is_counted",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
            comment="False: a person took it out of the score of the round",
        ),
        sa.Column(
            "counting_reason",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Why a person changed that",
        ),
        *_audit_columns(),
        sa.CheckConstraint(
            "status IN ('processing', 'ready', 'insufficient_evidence', 'failed')",
            name="ck_gd_evaluation_status_allowed",
        ),
        sa.CheckConstraint(
            "band IN ('strong', 'good', 'developing', 'needs_improvement')",
            name="ck_gd_evaluation_band_allowed",
        ),
        sa.CheckConstraint(
            "confidence IN ('high', 'medium', 'low')",
            name="ck_gd_evaluation_confidence_allowed",
        ),
        sa.CheckConstraint("overall BETWEEN 1 AND 5", name="ck_gd_evaluation_overall"),
        sa.CheckConstraint(
            "round_weight BETWEEN 0 AND 50", name="ck_gd_evaluation_round_weight"
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_gd_evaluation_organisation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["voice_session.id"],
            name=op.f("fk_gd_evaluation_session_id"),
        ),
        sa.ForeignKeyConstraint(
            ["rubric_id"], ["gd_rubric.id"], name=op.f("fk_gd_evaluation_rubric_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_gd_evaluation")),
        sa.UniqueConstraint("session_id", "version", name="uq_gd_evaluation_version"),
        comment="Scores of group discussions, all versions",
    )
    op.create_index(
        op.f("ix_gd_evaluation_organisation_id"), "gd_evaluation", ["organisation_id"]
    )
    op.create_index(op.f("ix_gd_evaluation_rubric_id"), "gd_evaluation", ["rubric_id"])
    op.create_index(
        "uq_gd_evaluation_session_id_current",
        "gd_evaluation",
        ["session_id"],
        unique=True,
        postgresql_where=sa.text("is_current AND deleted_at IS NULL"),
    )

    op.create_table(
        "gd_competency_score",
        _evaluation_id(),
        sa.Column(
            "competency",
            sa.String(length=20),
            nullable=False,
            comment="Code in the rubric",
        ),
        sa.Column(
            "weight",
            sa.Integer(),
            nullable=False,
            comment="Percent of the overall score",
        ),
        _json_list("ai_scores", "1 to 5 from each pass of the AI"),
        sa.Column(
            "ai_score",
            sa.Numeric(precision=2, scale=1),
            nullable=False,
            comment="Average of two passes, or the middle of three",
        ),
        sa.Column(
            "metric_score",
            sa.Numeric(precision=2, scale=1),
            nullable=True,
            comment="From measured facts. Empty: none for this one",
        ),
        sa.Column(
            "score",
            sa.Numeric(precision=2, scale=1),
            nullable=False,
            comment="Both together. Never changed afterwards",
        ),
        sa.Column(
            "anchor",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Behaviour of the rubric it matched",
        ),
        sa.Column(
            "confidence",
            sa.String(length=10),
            nullable=False,
            comment="high / medium / low",
        ),
        sa.Column(
            "needs_review",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="A person should check it",
        ),
        _json_list("evidence", "[{line_id, quote, why}]"),
        sa.Column(
            "rationale",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="At most two sentences",
        ),
        sa.Column(
            "override_score",
            sa.Numeric(precision=2, scale=1),
            nullable=True,
            comment="Score a person gave instead",
        ),
        sa.Column(
            "override_reason",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Why they changed it",
        ),
        sa.Column(
            "overridden_by",
            sa.String(length=36),
            nullable=True,
            comment="Who changed it",
        ),
        sa.Column(
            "overridden_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When they changed it",
        ),
        *_audit_columns(),
        sa.CheckConstraint(
            "score BETWEEN 1 AND 5 AND override_score BETWEEN 1 AND 5",
            name="ck_gd_competency_score_range",
        ),
        sa.CheckConstraint(
            "confidence IN ('high', 'medium', 'low')",
            name="ck_gd_competency_score_confidence_allowed",
        ),
        sa.CheckConstraint(
            "override_score IS NULL OR override_reason <> ''",
            name="ck_gd_competency_score_override_reason",
        ),
        sa.ForeignKeyConstraint(
            ["evaluation_id"],
            ["gd_evaluation.id"],
            name=op.f("fk_gd_competency_score_evaluation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["overridden_by"],
            ["app_user.id"],
            name=op.f("fk_gd_competency_score_overridden_by"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_gd_competency_score")),
        sa.UniqueConstraint(
            "evaluation_id", "competency", name="uq_gd_competency_score_competency"
        ),
        comment="Score of each competency, with its evidence",
    )

    op.create_table(
        "gd_metric",
        _evaluation_id(),
        sa.Column(
            "name", sa.String(length=40), nullable=False, comment="Code of the fact"
        ),
        sa.Column(
            "value",
            sa.Numeric(precision=10, scale=2),
            nullable=True,
            comment="Empty: could not be measured",
        ),
        sa.Column(
            "unit",
            sa.String(length=20),
            nullable=False,
            comment="count / seconds / percent / per_minute / words / yes_no",
        ),
        sa.Column(
            "opportunities",
            sa.Integer(),
            nullable=True,
            comment="How often it could have happened",
        ),
        sa.Column(
            "competency",
            sa.String(length=20),
            nullable=True,
            comment="What it counts for. Empty: only shown",
        ),
        sa.Column(
            "score",
            sa.Numeric(precision=2, scale=1),
            nullable=True,
            comment="1 to 5. Empty: not scored",
        ),
        *_audit_columns(),
        sa.CheckConstraint("score BETWEEN 1 AND 5", name="ck_gd_metric_score"),
        sa.ForeignKeyConstraint(
            ["evaluation_id"],
            ["gd_evaluation.id"],
            name=op.f("fk_gd_metric_evaluation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_gd_metric")),
        sa.UniqueConstraint("evaluation_id", "name", name="uq_gd_metric_name"),
        comment="Measured facts of group discussions",
    )

    op.add_column(
        "interview_transcript",
        sa.Column(
            "round_id",
            sa.String(length=36),
            nullable=True,
            comment="Round of the plan. Empty: saved before rounds were noted",
        ),
    )
    op.add_column(
        "interview_transcript",
        sa.Column(
            "phase",
            sa.String(length=20),
            nullable=True,
            comment="gd_opening / gd_discussion / gd_conclusion / interview",
        ),
    )
    op.add_column(
        "interview_transcript",
        sa.Column(
            "is_fixed_line",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="A set phrase, such as a time warning. Not an argument",
        ),
    )
    op.add_column(
        "interview_transcript",
        sa.Column(
            "longest_pause_ms",
            sa.Integer(),
            nullable=True,
            comment="Longest pause between two words. Empty: not measured",
        ),
    )
    op.add_column(
        "interview_transcript",
        sa.Column(
            "long_pauses",
            sa.Integer(),
            nullable=True,
            comment="Pauses of 2 seconds or more. Empty: not measured",
        ),
    )
    op.add_column(
        "voice_session",
        sa.Column(
            "discussion_ledger",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
            comment="Every point of the group discussion, who made it and who "
            "answered it",
        ),
    )
    op.add_column(
        "organisation_settings",
        sa.Column(
            "recording_retention_days",
            sa.Integer(),
            nullable=True,
            comment="Days until a recording is deleted. Empty: the standard",
        ),
    )
    op.create_check_constraint(
        op.f("ck_organisation_settings_recording_retention_days"),
        "organisation_settings",
        "recording_retention_days BETWEEN 1 AND 365",
    )

    _change_recordings("mode IN ('audio', 'video', 'off')", NEW_STATUS, NEW_PROCESSING)
    for name, length, old, new in RECORDING_COMMENTS:
        op.alter_column(
            "interview_recording",
            name,
            existing_type=sa.String(length=length),
            existing_nullable=False,
            comment=new,
            existing_comment=old,
        )


def _change_recordings(mode: str, status: str, processing: str) -> None:
    for name, rule in (
        ("ck_interview_recording_mode_allowed", mode),
        ("ck_interview_recording_status_allowed", status),
        ("ck_interview_recording_processing_status_allowed", processing),
    ):
        op.drop_constraint(op.f(name), "interview_recording", type_="check")
        op.create_check_constraint(op.f(name), "interview_recording", rule)


def downgrade() -> None:
    """Scores, their evidence and the notes about skipped recordings are lost."""
    # These rows have no file. The old rules do not allow them
    op.execute("DELETE FROM interview_recording WHERE status = 'skipped'")
    _change_recordings("mode IN ('audio', 'video')", OLD_STATUS, OLD_PROCESSING)
    for name, length, old, new in RECORDING_COMMENTS:
        op.alter_column(
            "interview_recording",
            name,
            existing_type=sa.String(length=length),
            existing_nullable=False,
            comment=old,
            existing_comment=new,
        )
    op.drop_constraint(
        op.f("ck_organisation_settings_recording_retention_days"),
        "organisation_settings",
        type_="check",
    )
    op.drop_column("organisation_settings", "recording_retention_days")
    op.drop_column("voice_session", "discussion_ledger")
    for name in (
        "long_pauses",
        "longest_pause_ms",
        "is_fixed_line",
        "phase",
        "round_id",
    ):
        op.drop_column("interview_transcript", name)
    op.drop_table("gd_metric")
    op.drop_table("gd_competency_score")
    op.drop_table("gd_evaluation")
    op.drop_table("gd_rubric")
