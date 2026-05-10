from __future__ import annotations

from datetime import date
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from utils.date_utils import parse_date


class InvoiceModel(BaseModel):
    """Invoice schema with validation rules."""

    model_config = ConfigDict(extra="ignore")

    invoice_number: str = Field(..., min_length=1)
    client_name: str = Field(..., min_length=1)
    amount_due: float = Field(..., ge=0)
    due_date: date
    contact_email: str = Field(..., min_length=3)
    followup_count: int = Field(0, ge=0)
    payment_link: str = Field(..., min_length=5)
    notes: Optional[str] = None

    @field_validator("due_date", mode="before")
    @classmethod
    def _parse_due_date(cls, value):
        parsed = parse_date(value)
        if parsed is None:
            raise ValueError("due_date must be a valid date")
        return parsed

    @field_validator("contact_email")
    @classmethod
    def _validate_email(cls, value: str) -> str:
        if "@" not in value:
            raise ValueError("contact_email must be a valid email")
        return value

    @field_validator("payment_link")
    @classmethod
    def _validate_payment_link(cls, value: str) -> str:
        if not value.startswith("http"):
            raise ValueError("payment_link must start with http")
        return value
