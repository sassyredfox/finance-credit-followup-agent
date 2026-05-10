from __future__ import annotations

import os
from functools import lru_cache
from typing import Optional

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field


class AppSettings(BaseModel):
    """Application configuration loaded from environment variables."""

    model_config = ConfigDict(extra="ignore")

    gemini_api_key: Optional[str] = Field(default=None, alias="GEMINI_API_KEY")
    google_api_key: Optional[str] = Field(default=None, alias="GOOGLE_API_KEY")
    openai_api_key: Optional[str] = Field(default=None, alias="OPENAI_API_KEY")
    groq_api_key: Optional[str] = Field(default=None, alias="GROQ_API_KEY")
    default_llm_provider: str = Field(default="gemini", alias="DEFAULT_LLM_PROVIDER")

    langchain_tracing_v2: Optional[str] = Field(default=None, alias="LANGCHAIN_TRACING_V2")
    langchain_api_key: Optional[str] = Field(default=None, alias="LANGCHAIN_API_KEY")
    langchain_project: str = Field(default="finance-followup-agent", alias="LANGCHAIN_PROJECT")

    smtp_host: str = Field(default="smtp.gmail.com", alias="SMTP_HOST")
    smtp_port: int = Field(default=587, alias="SMTP_PORT")
    smtp_user: Optional[str] = Field(default=None, alias="SMTP_USER")
    smtp_password: Optional[str] = Field(default=None, alias="SMTP_PASSWORD")
    smtp_from: str = Field(default="finance@example.com", alias="SMTP_FROM")
    allowed_sender_domain: Optional[str] = Field(default=None, alias="ALLOWED_SENDER_DOMAIN")
    smtp_timeout_seconds: int = Field(default=20, alias="SMTP_TIMEOUT_SECONDS")
    smtp_retry_attempts: int = Field(default=3, alias="SMTP_RETRY_ATTEMPTS")
    smtp_throttle_seconds: float = Field(default=1.0, alias="SMTP_THROTTLE_SECONDS")
    smtp_max_batch_size: int = Field(default=25, alias="SMTP_MAX_BATCH_SIZE")
    smtp_recipient_whitelist: Optional[str] = Field(default=None, alias="SMTP_RECIPIENT_WHITELIST")

    app_username: Optional[str] = Field(default=None, alias="APP_USERNAME")
    app_password: Optional[str] = Field(default=None, alias="APP_PASSWORD")


@lru_cache
def get_settings() -> AppSettings:
    """Load settings from environment with dotenv support."""
    load_dotenv()
    return AppSettings(**os.environ)
