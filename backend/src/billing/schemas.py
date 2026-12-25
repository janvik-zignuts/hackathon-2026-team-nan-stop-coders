from pydantic import BaseModel, ConfigDict, Field


class PlanRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str = Field(description="Stable plan key", examples=["free"])
    name: str = Field(description="Label to show", examples=["Free"])
    limits: dict[str, int] = Field(
        description="Most the organisation can use in total, by key. A missing key means "
        "no limit. `interviews`: candidates who can start an interview",
        examples=[{"interviews": 2}],
    )
