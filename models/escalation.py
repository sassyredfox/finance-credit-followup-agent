from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class EscalationMetadata(BaseModel):
    """Escalation metadata for stage handling."""

    model_config = ConfigDict(extra="ignore")

    stage: int = Field(..., ge=0, le=5)
    tone: str
    key_message: str
    cta: str
    response_deadline: Optional[str] = None
    escalation_rule: str

    @field_validator("cta")
    @classmethod
    def _validate_cta(cls, value: str) -> str:
        if not value:
            raise ValueError("cta must not be empty")
        return value
