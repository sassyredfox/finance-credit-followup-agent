from __future__ import annotations

import re
import secrets
from typing import Optional

from utils.masking import mask_email, redact_pii_in_text

CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]")
PROMPT_INJECTION_RE = re.compile(
    r"(?i)(system:|assistant:|developer:|ignore previous|act as|tool:|jailbreak)"
)


def sanitize_text(value: Optional[str], max_length: int = 500) -> str:
    if value is None:
        return ""
    text = str(value)
    text = CONTROL_CHAR_RE.sub("", text)
    text = text.strip()
    if len(text) > max_length:
        text = text[:max_length]
    return text


def sanitize_for_prompt(value: Optional[str], max_length: int = 500) -> str:
    text = sanitize_text(value, max_length=max_length)
    text = PROMPT_INJECTION_RE.sub("", text)
    return text


def verify_credentials(
    username: str,
    password: str,
    expected_username: str,
    expected_password: str,
) -> bool:
    return secrets.compare_digest(username or "", expected_username or "") and secrets.compare_digest(
        password or "", expected_password or ""
    )


def validate_sender_domain(from_email: str, allowed_domain: Optional[str]) -> bool:
    if not allowed_domain:
        return True
    if not from_email or "@" not in from_email:
        return False
    domain = from_email.split("@")[-1].lower()
    return domain == allowed_domain.lower()
