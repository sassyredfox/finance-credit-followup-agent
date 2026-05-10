from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Dict, Optional

import pandas as pd

from models.escalation import EscalationMetadata
from utils.date_utils import calculate_days_overdue

STAGE_CONFIG = {
    1: {
        "tone": "Warm & Friendly",
        "key_message": "Gentle reminder, assume oversight",
        "cta": "Pay now using the payment link or bank details provided below.",
        "response_deadline": None,
    },
    2: {
        "tone": "Polite but Firm",
        "key_message": "Payment still pending; request confirmation",
        "cta": "Please confirm your expected payment date.",
        "response_deadline": None,
    },
    3: {
        "tone": "Formal & Serious",
        "key_message": "Escalating concern; mention impact",
        "cta": "Please respond within 48 hours.",
        "response_deadline": "48 hours",
    },
    4: {
        "tone": "Stern & Urgent",
        "key_message": "Final reminder before escalation",
        "cta": "Pay immediately or contact our finance team.",
        "response_deadline": "24 hours",
    },
    5: {
        "tone": "Escalation",
        "key_message": "Human review required",
        "cta": "Assign to finance manager",
        "response_deadline": None,
    },
}


@dataclass
class StageResult:
    stage: int
    days_overdue: Optional[int]
    escalation_rule_used: str
    metadata: Optional[EscalationMetadata]


class StageEngine:
    def __init__(self, today: Optional[date] = None) -> None:
        self.today = today or date.today()

    def calculate_days_overdue(self, due_date: Optional[date]) -> Optional[int]:
        if due_date is None or pd.isna(due_date):
            return None
        if isinstance(due_date, datetime):
            due_date = due_date.date()
        return calculate_days_overdue(due_date, today=self.today)

    def determine_stage(self, days_overdue: Optional[int]) -> int:
        if days_overdue is None or days_overdue <= 0:
            return 0
        if days_overdue >= 30:
            return 5
        if days_overdue >= 22:
            return 4
        if days_overdue >= 15:
            return 3
        if days_overdue >= 8:
            return 2
        return 1

    def escalation_rule_used(self, stage: int) -> str:
        return {
            1: "1-7 days overdue",
            2: "8-14 days overdue",
            3: "15-21 days overdue",
            4: "22-29 days overdue",
            5: "30+ days overdue",
        }.get(stage, "not overdue")

    def get_metadata(self, stage: int) -> Optional[EscalationMetadata]:
        """Return typed escalation metadata for the given stage, or None for stage 0."""
        config = STAGE_CONFIG.get(stage)
        if config is None:
            return None
        return EscalationMetadata(
            stage=stage,
            tone=config["tone"],
            key_message=config["key_message"],
            cta=config["cta"],
            response_deadline=config.get("response_deadline"),
            escalation_rule=self.escalation_rule_used(stage),
        )

    def risk_score(self, days_overdue: Optional[int], amount_due: Optional[float], followup_count: int) -> float:
        if days_overdue is None or days_overdue <= 0:
            return 0.0
        amount_factor = min(30.0, (amount_due or 0.0) / 1000.0 * 10.0)
        followup_factor = min(20.0, followup_count * 5.0)
        day_factor = min(50.0, days_overdue * 2.0)
        score = min(100.0, day_factor + amount_factor + followup_factor)
        return round(score, 1)

    def _get_metadata_field(self, stage: int, field: str) -> Optional[str]:
        meta = self.get_metadata(stage)
        return getattr(meta, field, None) if meta is not None else None

    def apply_to_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        enriched = df.copy()
        enriched["days_overdue"] = enriched["due_date"].apply(self.calculate_days_overdue)
        enriched["stage"] = enriched["days_overdue"].apply(self.determine_stage)

        enriched["tone"] = enriched["stage"].apply(lambda s: self._get_metadata_field(s, "tone"))
        enriched["key_message"] = enriched["stage"].apply(lambda s: self._get_metadata_field(s, "key_message"))
        enriched["cta"] = enriched["stage"].apply(lambda s: self._get_metadata_field(s, "cta"))
        enriched["response_deadline"] = enriched["stage"].apply(lambda s: self._get_metadata_field(s, "response_deadline"))
        enriched["escalation_rule_used"] = enriched["stage"].apply(self.escalation_rule_used)
        enriched["risk_score"] = enriched.apply(
            lambda row: self.risk_score(row.get("days_overdue"), row.get("amount_due"), row.get("followup_count", 0)),
            axis=1,
        )
        enriched["is_escalated"] = enriched["stage"] >= 5
        return enriched

    def analyze_record(self, record: Dict[str, Any]) -> StageResult:
        days = self.calculate_days_overdue(record.get("due_date"))
        stage = self.determine_stage(days)
        return StageResult(
            stage=stage,
            days_overdue=days,
            escalation_rule_used=self.escalation_rule_used(stage),
            metadata=self.get_metadata(stage),
        )
