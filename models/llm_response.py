from __future__ import annotations

from typing import List

from pydantic import BaseModel, ConfigDict, Field, model_validator


class LLMResponseModel(BaseModel):
    """Structured LLM response with hallucination tracking fields."""

    model_config = ConfigDict(extra="ignore")

    subject: str = Field(..., min_length=1)
    body: str = Field(..., min_length=1)
    missing_fields: List[str] = Field(default_factory=list)
    prohibited_terms: List[str] = Field(default_factory=list)
    hallucination_flags: List[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _ensure_content(self) -> "LLMResponseModel":
        if not self.subject.strip() or not self.body.strip():
            raise ValueError("subject and body must not be empty")
        return self
