"""The parts of one call: a group discussion first, when there is one, then the interview.

The room and the session know only the `CallRouter`. It passes everything on to the part
that runs now, and tells the next part what it has missed.
"""

from typing import Any

from voice_agent.discussion.runner import DiscussionRunner
from voice_agent.runner import InterviewRunner
from voice_agent.screen import ScreenReader


class CallRouter:
    def __init__(self, first: DiscussionRunner | InterviewRunner) -> None:
        self.active: DiscussionRunner | InterviewRunner = first
        self._is_microphone_on = True
        self._is_present = True
        self._is_sharing = False
        self._recording = "off"

    def go_to_interview(self, interview: InterviewRunner) -> None:
        self.active = interview
        interview.on_recording(self._recording)
        if not self._is_present:
            interview.on_candidate_left()
        if not self._is_microphone_on:
            interview.on_microphone(False)
        if self._is_sharing:
            interview.on_sharing(True)

    def abandon(self) -> None:
        self.active.abandon()

    @property
    def is_completed(self) -> bool:
        return self.active.is_completed

    @property
    def is_sharing(self) -> bool:
        return self.active.is_sharing

    @property
    def is_quiet(self) -> bool:
        """Nobody speaks or answers. In person there is no discussion."""
        return isinstance(self.active, InterviewRunner) and self.active.is_quiet

    @property
    def screen(self) -> ScreenReader | None:
        """Nobody looks at a screen during a discussion."""
        return getattr(self.active, "screen", None)

    # State that the next part has to know

    def on_microphone(self, is_on: bool, *, has_microphone: bool = True) -> None:
        self._is_microphone_on = is_on
        if isinstance(self.active, DiscussionRunner):
            self.active.on_microphone(is_on, has_microphone=has_microphone)
        else:
            self.active.on_microphone(is_on)

    def on_candidate_left(self) -> None:
        self._is_present = False
        self.active.on_candidate_left()

    def on_candidate_joined(self) -> None:
        self._is_present = True
        self.active.on_candidate_joined()

    def on_sharing(self, is_sharing: bool) -> None:
        self._is_sharing = is_sharing
        self.active.on_sharing(is_sharing)

    def on_recording(self, state: str) -> bool:
        self._recording = state
        return self.active.on_recording(state)

    def on_speaking_while_muted(self) -> None:
        # The interview has its own reminder
        if isinstance(self.active, DiscussionRunner):
            self.active.on_speaking_while_muted()

    # Passed on as it is

    def on_turn_started(self) -> None:
        self.active.on_turn_started()

    def on_early_end(self, text: str) -> None:
        self.active.on_early_end(text)

    def on_turn_resumed(self) -> None:
        self.active.on_turn_resumed()

    def on_turn_ended(self) -> None:
        self.active.on_turn_ended()

    def on_pause(self, reason: str) -> None:
        self.active.on_pause(reason)

    def __getattr__(self, name: str) -> Any:
        if not name.startswith("on_"):
            raise AttributeError(name)
        return getattr(self.active, name)
