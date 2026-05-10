from __future__ import annotations

from email.utils import parseaddr
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, Iterable, List, Optional, Tuple
from urllib.parse import urlparse
import re

import pandas as pd
from pydantic import ValidationError

from core.security import sanitize_text
from models.invoice import InvoiceModel
from models.llm_response import LLMResponseModel
from utils.masking import redact_pii_in_text

REQUIRED_PROMPT_FIELDS = [
    "client_name",
    "invoice_number",
    "amount_due",
    "due_date",
    "days_overdue",
    "tone",
    "key_message",
    "cta",
    "response_deadline",
    "payment_link",
]

OPTIONAL_PROMPT_FIELDS = {"response_deadline"}

PROMPT_INJECTION_RE = re.compile(
    r"(?i)(system:|assistant:|developer:|ignore previous|act as|tool:|jailbreak)"
)
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

ALWAYS_PROHIBITED = [
    "discount",
    "waive",
    "penalty",
    "late fee",
    "lawsuit",
    "court",
    "attorney",
    "collection agency",
    "legal action",
]

PROHIBITED_BY_STAGE = {
    1: ["final notice", "urgent", "escalation"],
    2: ["final notice", "urgent", "escalation"],
    3: ["legal", "lawsuit", "court"],
}

CURRENCY_RE = re.compile(r"(?:\$|USD\s)?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{2})")


def _normalize_amount(value: str) -> Optional[Decimal]:
    text = (value or "").replace("USD", "").replace("$", "").replace(",", "").strip()
    if not text:
        return None
    try:
        return Decimal(text).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        return None


def _amount_present_in_text(amount_value: str, combined: str) -> bool:
    normalized = _normalize_amount(amount_value)
    if normalized is None:
        return False
    candidates = {
        f"{normalized:.2f}",
        f"${normalized:.2f}",
        f"{normalized:,.2f}",
        f"${normalized:,.2f}",
        f"USD {normalized:.2f}",
        f"USD {normalized:,.2f}",
    }
    return any(candidate in combined for candidate in candidates)


def validate_invoice_dataframe(df: pd.DataFrame) -> List[str]:
    """Validate invoice rows using the Pydantic schema."""
    errors: List[str] = []
    if df is None or df.empty:
        return errors
    for idx, row in df.iterrows():
        try:
            InvoiceModel.model_validate(row.to_dict())
        except ValidationError as exc:
            errors.append(f"Row {idx + 1}: {exc.errors()}")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"Row {idx + 1}: unexpected validation error - {exc}")
    return errors


def validate_prompt_payload(payload: Dict[str, Any]) -> List[str]:
    """Validate prompt payload for required fields and injection markers."""
    issues: List[str] = []
    for field in REQUIRED_PROMPT_FIELDS:
        if field in OPTIONAL_PROMPT_FIELDS:
            continue
        if not str(payload.get(field, "")).strip():
            issues.append(f"Missing prompt field: {field}")
    serialized = " ".join(sanitize_text(str(value)) for value in payload.values())
    if PROMPT_INJECTION_RE.search(serialized):
        issues.append("Prompt injection markers detected in payload.")
    return issues


def validate_llm_response(subject: str, body: str) -> Optional[LLMResponseModel]:
    """Validate structured LLM response fields."""
    try:
        return LLMResponseModel(subject=subject, body=body)
    except ValidationError:
        return None


def is_valid_email_address(value: str) -> bool:
    _, parsed = parseaddr(value or "")
    return bool(parsed and EMAIL_RE.match(parsed))


def validate_payment_link(url: str, require_https: bool = True) -> Tuple[bool, str]:
    text = (url or "").strip()
    if not text:
        return False, "Payment link is missing."
    parsed = urlparse(text)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return False, "Payment link is malformed."
    if require_https and parsed.scheme != "https":
        return False, "Payment link must use HTTPS."
    return True, ""


def find_duplicate_payment_links(records: Iterable[Dict[str, Any]]) -> List[str]:
    seen: Dict[str, str] = {}
    duplicates: List[str] = []
    for record in records:
        invoice_number = str(record.get("invoice_number", ""))
        link = str(record.get("payment_link", "")).strip()
        if not link:
            continue
        if link in seen and seen[link] != invoice_number:
            duplicates.append(link)
        else:
            seen[link] = invoice_number
    return sorted(set(duplicates))


def assess_quality(validation_issues: List[str], raw_error: Optional[str] = None) -> Dict[str, Any]:
    issue_count = len(validation_issues)
    score = 100 - (issue_count * 15) - (20 if raw_error else 0)
    score = max(0, min(100, score))
    if score >= 85:
        confidence = "High Confidence"
        risk = "Low"
    elif score >= 65:
        confidence = "Needs Review"
        risk = "Medium"
    else:
        confidence = "Validation Warning"
        risk = "High"
    return {
        "quality_score": score,
        "confidence_label": confidence,
        "hallucination_risk": risk,
    }


def validate_delivery_readiness(record: Dict[str, Any]) -> List[str]:
    issues: List[str] = []
    if not record.get("invoice_number"):
        issues.append("Invoice record is missing an invoice number.")
    if int(record.get("stage", 0) or 0) >= 5:
        issues.append("Escalated invoices require human review and cannot be auto-sent.")
    if not is_valid_email_address(str(record.get("contact_email", ""))):
        issues.append("Recipient email format is invalid.")
    subject = str(record.get("subject", "")).strip()
    body = str(record.get("body", "")).strip()
    if not subject:
        issues.append("Email subject is empty.")
    if not body:
        issues.append("Email body is empty.")
    link_ok, link_message = validate_payment_link(str(record.get("payment_link", "")))
    if not link_ok:
        issues.append(link_message)
    issues.extend(
        validate_email_content(
            subject,
            body,
            {
                "invoice_number": str(record.get("invoice_number", "")),
                "client_name": str(record.get("client_name", "")),
                "amount_due": str(record.get("amount_due", "")),
                "due_date": str(record.get("due_date", "")),
                "days_overdue": str(record.get("days_overdue", "")),
                "payment_link": str(record.get("payment_link", "")),
                "cta": str(record.get("cta", "")),
            },
            int(record.get("stage", 0) or 0),
        )
    )
    return sorted(set(issues))


def validate_email_content(subject: str, body: str, payload: Dict[str, str], stage: int) -> List[str]:
    """Validate generated email content for policy compliance."""
    issues: List[str] = []

    if stage >= 5:
        issues.append("Stage 5 should not generate emails.")
        return issues

    combined = f"{subject or ''}\n{body or ''}"

    for field in [
        "invoice_number",
        "client_name",
        "amount_due",
        "due_date",
        "days_overdue",
        "payment_link",
        "cta",
    ]:
        value = str(payload.get(field, "")).strip()
        if not value:
            continue
        if field == "amount_due":
            if not _amount_present_in_text(value, combined):
                issues.append("Missing required field in email: amount_due")
            continue
        if value not in combined:
            issues.append(f"Missing required field in email: {field}")

    if payload.get("cta") and payload["cta"] not in body:
        issues.append("CTA not present in email body.")

    if payload.get("payment_link") and payload["payment_link"] not in body:
        issues.append("Payment link not present in email body.")

    for term in ALWAYS_PROHIBITED:
        if term in combined.lower():
            issues.append(f"Prohibited phrase detected: {term}")

    for term in PROHIBITED_BY_STAGE.get(stage, []):
        if term in combined.lower():
            issues.append(f"Stage {stage} prohibited phrase detected: {term}")

    if stage == 3 and "48 hours" not in combined.lower():
        issues.append("Stage 3 requires a 48 hours response deadline.")

    if stage == 4 and "immediately" not in combined.lower() and "urgent" not in combined.lower():
        issues.append("Stage 4 requires urgent language.")

    currency_values = CURRENCY_RE.findall(combined)
    if currency_values:
        expected_amount = _normalize_amount(str(payload.get("amount_due", "")))
        for currency in currency_values:
            currency_amount = _normalize_amount(currency)
            if expected_amount is not None and currency_amount is not None and currency_amount != expected_amount:
                if currency not in str(payload.get("invoice_number", "")):
                    issues.append("Unexpected currency amount detected.")
                    break

    redacted = redact_pii_in_text(combined)
    if redacted != combined:
        issues.append("PII detected in email body beyond required fields.")

    return issues
