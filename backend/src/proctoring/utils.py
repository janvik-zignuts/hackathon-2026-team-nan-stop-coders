from dataclasses import dataclass
from typing import Any

from proctor_worker.contract import ProctoringSettings, SessionState
from src.campaigns.schemas import Notice, NoticeSection
from src.candidates.models import Application
from src.proctoring.config import proctoring_settings
from src.proctoring.schemas import ProctoringSetup
from src.redis import client as redis_client
from src.voice_interviews.models import InterviewInvitation
from voice_agent.contract import Mode


@dataclass(frozen=True)
class CameraChecks:
    """What happens in an interview whose box "Enable proctoring" is ticked."""

    settings: ProctoringSettings
    # What the interview would start with now. Only `waiting` lets a proctor in
    state: SessionState
    # Whether the candidate can be asked to agree
    can_ask: bool


def is_available() -> bool:
    return redis_client.is_configured()


def choose_setup(
    choice: ProctoringSetup | None, of_round: ProctoringSetup | None
) -> ProctoringSetup:
    """The fixed copy for an invitation. The box decides; the round has the details."""
    source = of_round or choice
    settings = (source.settings if source else None) or ProctoringSettings()
    decides = choice or of_round
    return ProctoringSetup(
        is_enabled=decides is not None and decides.is_enabled, settings=settings
    )


def read_setup(invitation: InterviewInvitation) -> ProctoringSetup | None:
    """None for an invitation from before this existed, which means off."""
    if invitation.proctoring is None:
        return None
    return ProctoringSetup.model_validate(invitation.proctoring)


def is_ticked_in_round(interview_setup: dict[str, Any] | None) -> bool:
    """Whether candidates of a round will normally be asked about camera checks."""
    saved = (interview_setup or {}).get("proctoring")
    return (
        saved is not None
        and is_available()
        and ProctoringSetup.model_validate(saved).is_enabled
    )


def find_setup(
    invitation: InterviewInvitation,
    application: Application,
    mode: str = Mode.HIRING,
) -> CameraChecks | None:
    """Every step of proctoring asks this first. None: the box is not ticked."""
    setup = read_setup(invitation)
    if setup is None or not setup.is_enabled:
        return None
    settings = setup.settings or ProctoringSettings()
    if application.camera_off:
        # Approved help always wins
        return CameraChecks(settings, SessionState.EXCUSED, can_ask=False)
    is_mode_allowed = (
        mode == Mode.HIRING or not proctoring_settings.PROCTORING_HIRING_ONLY
    )
    if not is_available() or not is_mode_allowed:
        return CameraChecks(settings, SessionState.UNAVAILABLE, can_ask=False)
    state = {
        True: SessionState.WAITING,
        False: SessionState.NOT_AGREED,
        # Nobody asked them, so there is no agreement to rely on
        None: SessionState.UNAVAILABLE,
    }[invitation.consent_proctoring]
    return CameraChecks(settings, state, can_ask=True)


def build_camera_notice(
    settings: ProctoringSettings, *, retention_days: int, version: int
) -> Notice:
    """What a candidate says yes or no to, apart from the interview itself."""
    detectors = settings.detectors
    checked = [
        text
        for is_on, text in (
            (detectors.multiple_people, "More than one person in the picture."),
            (detectors.phones, "A phone in the picture."),
            (detectors.laptops, "A second laptop in the picture."),
            (detectors.no_face, "Nobody in the picture."),
            (
                detectors.face_not_visible or detectors.head_turn,
                "Your face turned away for several seconds.",
            ),
            (detectors.gaze, "Looking away from the screen for several seconds."),
            (detectors.low_light, "A room that is too dark to see you."),
            (settings.is_camera_required, "The camera being off."),
        )
        if is_on
    ]
    how = [
        (
            "Your camera is on during the interview. Software looks at the picture on our "
            "servers."
        ),
        "It does not recognise who you are and does not judge your emotions.",
    ]
    if settings.is_scan_required:
        how.append(
            "Before the interview, you show your room with the camera for "
            f"{settings.scan_seconds} seconds."
        )
    saved = ["A picture at the start, and one whenever something is noticed."]
    if settings.snapshot_seconds:
        saved.append(f"Also a picture every {settings.snapshot_seconds} seconds.")
    saved.append(f"These pictures are deleted after {_count_days(retention_days)}.")
    return Notice(
        title="Camera checks",
        version=version,
        sections=[
            NoticeSection(heading="How it works", items=how),
            NoticeSection(heading="What is noticed", items=checked),
            NoticeSection(heading="What is saved", items=saved),
            NoticeSection(
                heading="What it means for you",
                items=[
                    (
                        "A note never changes a mark and never rejects you. A person at the "
                        "company looks at it."
                    ),
                    (
                        "You can say no. The interview is the same without camera checks, "
                        "and the company sees that you did not agree."
                    ),
                ],
            ),
        ],
    )


def _count_days(days: int) -> str:
    return "1 day" if days == 1 else f"{days} days"
