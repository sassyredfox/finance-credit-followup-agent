from __future__ import annotations

from typing import Dict, List

STAGE_LABELS: Dict[int, str] = {
    0: "Current",
    1: "Stage 1",
    2: "Stage 2",
    3: "Stage 3",
    4: "Stage 4",
    5: "Escalated",
}

STATUS_LABELS: Dict[str, str] = {
    "GENERATED": "Generated",
    "APPROVED": "Approved",
    "REJECTED": "Rejected",
    "DRY_RUN_SUCCESS": "Dry Run Success",
    "SMTP_SENT": "SMTP Sent",
    "SMTP_FAILED": "SMTP Failed",
    "RETRY_PENDING": "Retry Pending",
    "RETRYING": "Retrying",
    "FAILED_FINAL": "Failed Final",
    "ESCALATED": "Escalated",
}

STATUS_COLORS: Dict[str, str] = {
    "GENERATED": "#0f3d3e",
    "APPROVED": "#206f44",
    "REJECTED": "#b23b3b",
    "DRY_RUN_SUCCESS": "#52796f",
    "SMTP_SENT": "#0b6e4f",
    "SMTP_FAILED": "#9c2f2f",
    "RETRY_PENDING": "#cf6a2b",
    "RETRYING": "#b48c1d",
    "FAILED_FINAL": "#5b1f1f",
    "ESCALATED": "#5b1f1f",
}

CONFIDENCE_COLORS: Dict[str, str] = {
    "High Confidence": "#206f44",
    "Needs Review": "#b48c1d",
    "Validation Warning": "#b23b3b",
}

DELIVERY_MODES: Dict[str, str] = {
    "DRY_RUN": "Dry Run",
    "LIVE_SMTP": "Live SMTP",
}

DASHBOARD_PAGES: List[str] = [
    "Upload Center",
    "Invoice Analysis",
    "AI Email Preview",
    "Delivery Center",
    "Sending Center",
    "Audit Logs",
    "Escalation Dashboard",
]
