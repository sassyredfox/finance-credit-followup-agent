from __future__ import annotations

from typing import Dict, Optional

from pydantic import BaseModel, ConfigDict, Field

DEFAULT_MODELS: Dict[str, str] = {
    "gemini": "gemini-1.5-flash",
    "openai": "gpt-4o-mini",
    "groq": "llama3-70b-8192",
}

MODEL_TOKEN_LIMITS: Dict[str, int] = {
    "gemini-1.5-flash": 8192,
    "gpt-4o-mini": 4096,
    "llama3-70b-8192": 8192,
}


class LLMConfig(BaseModel):
    """Resolved LLM configuration used by the email agent."""

    model_config = ConfigDict(extra="ignore")

    provider: str = Field(...)
    model: str = Field(...)
    temperature: float = Field(default=0.2)
    max_tokens: int = Field(default=4096)


def resolve_llm_config(provider: str, model_override: Optional[str], temperature: float) -> LLMConfig:
    """Resolve the model and limits for a provider with fallback logic."""
    normalized = (provider or "gemini").lower()
    model = model_override or DEFAULT_MODELS.get(normalized, DEFAULT_MODELS["gemini"])
    max_tokens = MODEL_TOKEN_LIMITS.get(model, 4096)
    return LLMConfig(provider=normalized, model=model, temperature=temperature, max_tokens=max_tokens)
