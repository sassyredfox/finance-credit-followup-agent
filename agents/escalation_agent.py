from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import pandas as pd

from models.escalation import EscalationMetadata


@dataclass
class EscalationReport:
    dataframe: pd.DataFrame
    export_path: Optional[Path] = None


class EscalationAgent:
    def filter_escalations(self, dataframe: pd.DataFrame) -> pd.DataFrame:
        if dataframe is None or dataframe.empty:
            return pd.DataFrame()
        return dataframe[dataframe["stage"] >= 5].copy()

    def to_escalation_metadata(self, row: pd.Series) -> Optional[EscalationMetadata]:
        """Convert an enriched DataFrame row to a typed EscalationMetadata instance."""
        stage = int(row.get("stage", 0))
        if stage < 1:
            return None
        response_deadline = row.get("response_deadline")
        return EscalationMetadata(
            stage=stage,
            tone=str(row.get("tone") or ""),
            key_message=str(row.get("key_message") or ""),
            cta=str(row.get("cta") or ""),
            response_deadline=str(response_deadline) if pd.notna(response_deadline) else None,
            escalation_rule=str(row.get("escalation_rule_used") or ""),
        )

    def export_report(self, dataframe: pd.DataFrame, export_path: str) -> EscalationReport:
        report_path = Path(export_path)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        dataframe.to_csv(report_path, index=False)
        return EscalationReport(dataframe=dataframe, export_path=report_path)
