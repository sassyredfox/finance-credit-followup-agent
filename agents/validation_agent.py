from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

from utils.validators import validate_email_content


@dataclass
class ValidationResult:
    is_valid: bool
    issues: List[str]


class ValidationAgent:
    def validate(self, email_subject: str, email_body: str, input_payload: Dict[str, str], stage: int) -> ValidationResult:
        issues = validate_email_content(email_subject, email_body, input_payload, stage)
        return ValidationResult(is_valid=len(issues) == 0, issues=issues)
