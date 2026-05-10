from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional
import json
import sqlite3
import uuid

import pandas as pd

from models.email_log import EmailLogModel
from utils.masking import mask_email
from utils.logger import get_logger


EXPECTED_COLUMNS = {
    "event_id": "TEXT",
    "timestamp": "TEXT NOT NULL",
    "invoice_number": "TEXT NOT NULL",
    "client_name": "TEXT NOT NULL",
    "recipient": "TEXT",
    "contact_email_masked": "TEXT",
    "stage": "INTEGER NOT NULL",
    "tone": "TEXT",
    "key_message": "TEXT",
    "cta": "TEXT",
    "escalation_rule_used": "TEXT",
    "email_subject": "TEXT",
    "email_body": "TEXT",
    "send_status": "TEXT",
    "approval_status": "TEXT",
    "escalation_status": "TEXT",
    "delivery_mode": "TEXT",
    "smtp_provider": "TEXT",
    "response_message": "TEXT",
    "retry_count": "INTEGER DEFAULT 0",
    "execution_time_ms": "INTEGER DEFAULT 0",
    "validation_result": "TEXT",
    "cache_hit_or_miss": "TEXT",
    "prompt_template_version": "TEXT",
    "llm_model_version": "TEXT",
    "user_session_id": "TEXT",
    "request_id": "TEXT",
}


@dataclass
class AuditRecord:
    event_id: str
    timestamp: str
    invoice_number: str
    client_name: str
    recipient: str
    contact_email_masked: str
    stage: int
    tone: str
    key_message: str
    cta: str
    escalation_rule_used: str
    email_subject: str
    email_body: str
    send_status: str
    approval_status: str
    escalation_status: str
    delivery_mode: str
    smtp_provider: str
    response_message: str
    retry_count: int
    execution_time_ms: int
    validation_result: str
    cache_hit_or_miss: str
    prompt_template_version: str
    llm_model_version: str
    user_session_id: str
    request_id: Optional[str] = None

    def to_dict(self) -> Dict[str, str]:
        return self.__dict__.copy()


class AuditLogger:
    def __init__(self, db_path: str = "database/logs.db", json_dir: str = "logs") -> None:
        self.db_path = db_path
        self.json_dir = Path(json_dir)
        self.json_dir.mkdir(parents=True, exist_ok=True)
        self.logger = get_logger(__name__)
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        schema_path = Path("database") / "schema.sql"
        sql = schema_path.read_text(encoding="utf-8") if schema_path.exists() else ""
        with sqlite3.connect(self.db_path) as connection:
            if sql:
                connection.executescript(sql)
            self._ensure_columns(connection)

    def _ensure_columns(self, connection: sqlite3.Connection) -> None:
        existing = {
            row[1]
            for row in connection.execute("PRAGMA table_info(audit_logs)").fetchall()
        }
        for column, ddl in EXPECTED_COLUMNS.items():
            if column not in existing:
                connection.execute(f"ALTER TABLE audit_logs ADD COLUMN {column} {ddl}")
        connection.commit()

    def log_email_action(
        self,
        invoice_number: str,
        client_name: str,
        contact_email: str,
        stage: int,
        tone: str,
        key_message: str,
        cta: str,
        escalation_rule_used: str,
        email_subject: str,
        email_body: str,
        send_status: str,
        escalation_status: str,
        cache_hit_or_miss: str,
        prompt_template_version: str,
        llm_model_version: str,
        approval_status: str = "",
        delivery_mode: str = "",
        smtp_provider: str = "",
        response_message: str = "",
        retry_count: int = 0,
        execution_time_ms: int = 0,
        validation_result: str = "",
        user_session_id: str = "",
        request_id: Optional[str] = None,
    ) -> AuditRecord:
        timestamp = datetime.now(timezone.utc).isoformat()
        masked_email = mask_email(str(contact_email))
        record = AuditRecord(
            event_id=str(uuid.uuid4()),
            timestamp=timestamp,
            invoice_number=str(invoice_number),
            client_name=str(client_name),
            recipient=masked_email,
            contact_email_masked=masked_email,
            stage=int(stage),
            tone=str(tone),
            key_message=str(key_message),
            cta=str(cta),
            escalation_rule_used=str(escalation_rule_used),
            email_subject=str(email_subject),
            email_body=str(email_body),
            send_status=str(send_status),
            approval_status=str(approval_status),
            escalation_status=str(escalation_status),
            delivery_mode=str(delivery_mode),
            smtp_provider=str(smtp_provider),
            response_message=str(response_message),
            retry_count=int(retry_count),
            execution_time_ms=int(execution_time_ms),
            validation_result=str(validation_result),
            cache_hit_or_miss=str(cache_hit_or_miss),
            prompt_template_version=str(prompt_template_version),
            llm_model_version=str(llm_model_version),
            user_session_id=str(user_session_id),
            request_id=request_id,
        )
        self._validate_record(record)
        self._write_sql(record)
        self._write_json(record)
        return record

    def _validate_record(self, record: AuditRecord) -> None:
        try:
            EmailLogModel.model_validate(record.to_dict())
        except Exception as exc:  # noqa: BLE001
            self.logger.warning("Audit record failed validation: %s", exc)

    def _write_sql(self, record: AuditRecord) -> None:
        with sqlite3.connect(self.db_path) as connection:
            connection.execute(
                """
                INSERT INTO audit_logs (
                    event_id, timestamp, invoice_number, client_name, recipient,
                    contact_email_masked, stage, tone, key_message, cta,
                    escalation_rule_used, email_subject, email_body, send_status,
                    approval_status, escalation_status, delivery_mode, smtp_provider,
                    response_message, retry_count, execution_time_ms, validation_result,
                    cache_hit_or_miss, prompt_template_version, llm_model_version,
                    user_session_id, request_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.event_id,
                    record.timestamp,
                    record.invoice_number,
                    record.client_name,
                    record.recipient,
                    record.contact_email_masked,
                    record.stage,
                    record.tone,
                    record.key_message,
                    record.cta,
                    record.escalation_rule_used,
                    record.email_subject,
                    record.email_body,
                    record.send_status,
                    record.approval_status,
                    record.escalation_status,
                    record.delivery_mode,
                    record.smtp_provider,
                    record.response_message,
                    record.retry_count,
                    record.execution_time_ms,
                    record.validation_result,
                    record.cache_hit_or_miss,
                    record.prompt_template_version,
                    record.llm_model_version,
                    record.user_session_id,
                    record.request_id,
                ),
            )
            connection.commit()

    def _write_json(self, record: AuditRecord) -> None:
        file_path = self.json_dir / f"audit_{datetime.now(timezone.utc).strftime('%Y%m%d')}.jsonl"
        with file_path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(record.to_dict(), ensure_ascii=True) + "\n")

    def load_logs(
        self,
        limit: Optional[int] = None,
        filters: Optional[Dict[str, str]] = None,
    ) -> pd.DataFrame:
        query = "SELECT * FROM audit_logs"
        params = []
        filters = filters or {}
        clauses = []
        for field, value in filters.items():
            if value:
                clauses.append(f"{field} = ?")
                params.append(value)
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY timestamp DESC"
        if limit:
            query += f" LIMIT {int(limit)}"
        with sqlite3.connect(self.db_path) as connection:
            return pd.read_sql_query(query, connection, params=params)
