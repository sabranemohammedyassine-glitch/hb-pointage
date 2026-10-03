from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.modules.anomalies.schemas import OtValidationOut
from app.modules.attendance.schemas import AttendanceDayOut

Decision = Literal["APPROVE", "ADJUST", "REJECT"]


class OtDecisionIn(BaseModel):
    """A decision on a day's overtime (FR-VAL-02/03). `minutes` is required to ADJUST; a
    comment is required to ADJUST, to REJECT and to override the previous level."""

    decision: Decision
    minutes: int | None = Field(None, ge=0)
    comment: str | None = Field(None, max_length=500)

    @field_validator("comment")
    @classmethod
    def _strip(cls, v: str | None) -> str | None:
        return (v or "").strip() or None


class ValidationRow(BaseModel):
    """A day whose overtime waits for a decision at the requested level."""

    day: AttendanceDayOut
    validation_levels: int
    manager_decision: OtValidationOut | None = None
