from pydantic import BaseModel


class SpokenWord(BaseModel):
    start: float
    end: float
    speaker: int
    speaker_confidence: float = 0.0
