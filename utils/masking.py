from __future__ import annotations

import re
from typing import Dict, Optional

EMAIL_RE = re.compile(r"([A-Za-z0-9._%+-]+)@([A-Za-z0-9.-]+\.[A-Za-z]{2,})")
INVOICE_RE = re.compile(r"\b([A-Za-z]{2,5}-?\d{3,})\b")


def mask_email(email: str) -> str:
    """Mask email addresses while keeping the domain visible."""
    match = EMAIL_RE.search(email or "")
    if not match:
        return email
    local, domain = match.groups()
    if len(local) <= 2:
        masked_local = "*" * len(local)
    else:
        masked_local = f"{local[0]}{'*' * (len(local) - 2)}{local[-1]}"
    return f"{masked_local}@{domain}"


def mask_invoice_number(invoice_number: str, visible: int = 4) -> str:
    """Mask invoice numbers, revealing the last characters."""
    value = invoice_number or ""
    if len(value) <= visible:
        return "*" * len(value)
    return f"{'*' * (len(value) - visible)}{value[-visible:]}"


def redact_pii_in_text(text: str) -> str:
    """Redact PII such as email addresses in text."""
    return EMAIL_RE.sub(lambda match: mask_email(match.group(0)), text or "")


def mask_record(record: Dict[str, Optional[str]]) -> Dict[str, Optional[str]]:
    """Return a masked copy of a record for safe logging."""
    copy = dict(record)
    if "contact_email" in copy:
        copy["contact_email"] = mask_email(str(copy["contact_email"]))
    if "invoice_number" in copy:
        copy["invoice_number"] = mask_invoice_number(str(copy["invoice_number"]))
    return copy
