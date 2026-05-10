from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class EmailLogModel(BaseModel):
    """Typed audit log schema. Validates AuditRecord fields before persistence."""

    model_config = ConfigDict(extra="ignore")

    event_id: str = Field(..., min_length=1)
    timestamp: str = Field(..., min_length=1)
    invoice_number: str = Field(..., min_length=1)
    client_name: str = Field(..., min_length=1)
    recipient: str = Field(default="")
    contact_email_masked: str = Field(default="")
    stage: int = Field(..., ge=0, le=5)
    tone: str = Field(default="")
    key_message: str = Field(default="")
    cta: str = Field(default="")
    escalation_rule_used: str = Field(default="")
    email_subject: str = Field(default="")
    email_body: str = Field(default="")
    send_status: str = Field(..., min_length=1)
    approval_status: str = Field(default="")
    escalation_status: str = Field(default="")
    delivery_mode: str = Field(default="")
    smtp_provider: str = Field(default="")
    response_message: str = Field(default="")
    retry_count: int = Field(default=0, ge=0)
    execution_time_ms: int = Field(default=0, ge=0)
    validation_result: str = Field(default="")
    cache_hit_or_miss: str = Field(default="")
    prompt_template_version: str = Field(default="")
    llm_model_version: str = Field(default="")
    user_session_id: str = Field(default="")
    request_id: Optional[str] = None

    @field_validator("stage", mode="before")
    @classmethod
    def _coerce_stage(cls, value: object) -> int:
        try:
            return int(value)  # type: ignore[arg-type]
        except (TypeError, ValueError) as exc:
            raise ValueError(f"stage must be a valid integer, got {value!r}") from exc

    @field_validator("retry_count", "execution_time_ms", mode="before")
    @classmethod
    def _coerce_int(cls, value: object) -> int:
        try:
            return int(value)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return 0
