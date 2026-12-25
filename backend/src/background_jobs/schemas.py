from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from src.background_jobs.constants import JobStatus


class JobQueued(BaseModel):
    """`data` of every 202 answer that starts a background job."""

    job_id: str
    status: JobStatus


class JobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    kind: str = Field(description="Type of work, such as `resume_match`")
    subject_type: str = Field(description="What `subject_id` is, such as `campaign`")
    subject_id: str
    status: JobStatus = Field(
        description="`done` and `failed` are final. After a failed try that can be "
        "repeated, it goes back to `queued`"
    )
    error_code: str = Field(description="Why the latest try failed, or empty")
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
