from pydantic import BaseModel

from voice_agent import contract as live_contract


class RecordResult(BaseModel):
    outcomes: list[live_contract.RecordOutcome]


class RecordingState(BaseModel):
    recording: str
