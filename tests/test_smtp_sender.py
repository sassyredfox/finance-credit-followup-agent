from __future__ import annotations

from pathlib import Path

from agents.audit_agent import AuditLogger
from core.delivery_workflow import prepare_send_queue, summarize_delivery, update_record_status
from core.smtp_sender import PreparedEmail, SmtpConfig, SmtpSender
from utils.validators import validate_delivery_readiness


class FakeSMTP:
    fail_sends = 0
    instances = []

    def __init__(self, host: str, port: int, timeout: int):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.logged_in = False
        self.started_tls = False
        self.send_calls = 0
        self.quit_called = False
        FakeSMTP.instances.append(self)

    def ehlo(self) -> None:
        return None

    def starttls(self, context=None) -> None:
        self.started_tls = True

    def login(self, username: str, password: str) -> None:
        self.logged_in = bool(username and password)

    def noop(self) -> None:
        return None

    def sendmail(self, from_email: str, recipients: list[str], payload: str) -> None:
        self.send_calls += 1
        if FakeSMTP.fail_sends > 0:
            FakeSMTP.fail_sends -= 1
            raise TimeoutError("timeout")

    def quit(self) -> None:
        self.quit_called = True

    def close(self) -> None:
        self.quit_called = True


def sample_record() -> dict[str, object]:
    return {
        "invoice_number": "INV-7001",
        "client_name": "Delta Finance",
        "contact_email": "ap@deltafinance.com",
        "stage": 2,
        "subject": "Payment Follow-Up Required - Invoice INV-7001",
        "body": (
            "Hello Delta Finance,\n\n"
            "Invoice INV-7001 for 1200.00 was due on 2026-05-01 and is 8 days overdue.\n"
            "Please confirm your expected payment date.\n"
            "https://pay.example.com/inv/INV-7001"
        ),
        "cta": "Please confirm your expected payment date.",
        "payment_link": "https://pay.example.com/inv/INV-7001",
        "amount_due": "1200.00",
        "due_date": "2026-05-01",
        "days_overdue": "8",
        "delivery_status": "APPROVED",
        "validation_passed": True,
    }


def build_sender(dry_run: bool = True) -> SmtpSender:
    config = SmtpConfig(
        host="smtp.example.com",
        port=587,
        username="finance@example.com",
        password="secret",
        from_email="finance@example.com",
        retry_attempts=3,
        max_batch_size=10,
    )
    return SmtpSender(config=config, dry_run=dry_run, allowed_domain="example.com")


def test_dry_run_mode_returns_success() -> None:
    sender = build_sender(dry_run=True)
    result = sender.send_email(
        PreparedEmail(
            invoice_number="INV-7001",
            recipient="ap@deltafinance.com",
            subject="Reminder",
            plain_body="Body",
            html_body="<p>Body</p>",
            stage=1,
        )
    )
    assert result.status == "DRY_RUN_SUCCESS"


def test_invalid_recipient_rejected_before_live_send() -> None:
    sender = build_sender(dry_run=False)
    result = sender.send_email(
        PreparedEmail(
            invoice_number="INV-7001",
            recipient="not-an-email",
            subject="Reminder",
            plain_body="Body",
            html_body="<p>Body</p>",
            stage=1,
        )
    )
    assert result.status == "SMTP_FAILED"
    assert "Recipient email format is invalid." in result.detail


def test_retry_logic_succeeds_after_transient_failure(monkeypatch) -> None:
    FakeSMTP.fail_sends = 1
    FakeSMTP.instances.clear()
    monkeypatch.setattr("core.smtp_sender.smtplib.SMTP", FakeSMTP)
    monkeypatch.setattr("core.smtp_sender.time.sleep", lambda _: None)
    sender = build_sender(dry_run=False)
    result = sender.send_email(
        PreparedEmail(
            invoice_number="INV-7001",
            recipient="ap@deltafinance.com",
            subject="Reminder",
            plain_body="Body",
            html_body="<p>Body</p>",
            stage=1,
        )
    )
    assert result.status == "SMTP_SENT"
    assert result.retry_count == 1


def test_smtp_connection_diagnostics(monkeypatch) -> None:
    FakeSMTP.fail_sends = 0
    FakeSMTP.instances.clear()
    monkeypatch.setattr("core.smtp_sender.smtplib.SMTP", FakeSMTP)
    sender = build_sender(dry_run=False)
    diagnostics = sender.test_connection()
    assert diagnostics.success is True
    assert diagnostics.tls_enabled is True


def test_approval_workflow_and_status_transitions() -> None:
    records = [sample_record(), {**sample_record(), "invoice_number": "INV-7002", "delivery_status": "GENERATED"}]
    updated = update_record_status(records, ["INV-7002"], "APPROVED")
    summary = summarize_delivery(updated)
    queue = prepare_send_queue(updated, max_batch_size=10)
    assert summary["APPROVED"] == 2
    assert len(queue) == 2


def test_validation_failure_detected_for_missing_cta() -> None:
    record = sample_record()
    record["body"] = "Invoice INV-7001 for 1200.00 was due on 2026-05-01."
    issues = validate_delivery_readiness(record)
    assert any("CTA" in issue for issue in issues)


def test_delivery_readiness_accepts_numeric_amount_with_formatted_currency() -> None:
    record = sample_record()
    record["amount_due"] = 1480.0
    record["invoice_number"] = "INV-7003"
    record["body"] = (
        "Hello Delta Finance,\n\n"
        "Invoice INV-7003 for $1,480.00 was due on 2026-05-01 and is 8 days overdue.\n"
        "Please confirm your expected payment date.\n"
        "https://pay.example.com/inv/INV-7001"
    )
    issues = validate_delivery_readiness(record)
    assert "Missing required field in email: amount_due" not in issues
    assert "Unexpected currency amount detected." not in issues


def test_audit_logger_writes_enhanced_fields(tmp_path: Path) -> None:
    db_path = tmp_path / "logs.db"
    log_dir = tmp_path / "logs"
    audit = AuditLogger(db_path=str(db_path), json_dir=str(log_dir))
    audit.log_email_action(
        invoice_number="INV-7001",
        client_name="Delta Finance",
        contact_email="ap@deltafinance.com",
        stage=2,
        tone="Polite but Firm",
        key_message="Payment still pending",
        cta="Please confirm your expected payment date.",
        escalation_rule_used="8-14 days overdue",
        email_subject="Payment Follow-Up Required - Invoice INV-7001",
        email_body="Body",
        send_status="SMTP_SENT",
        approval_status="APPROVED",
        escalation_status="none",
        delivery_mode="LIVE_SMTP",
        smtp_provider="smtp.example.com:587",
        response_message="SMTP accepted the message.",
        retry_count=1,
        execution_time_ms=300,
        validation_result="valid",
        cache_hit_or_miss="miss",
        prompt_template_version="stage2_v1",
        llm_model_version="gemini-1.5-flash",
        user_session_id="session-1",
    )
    logs = audit.load_logs()
    assert not logs.empty
    assert "event_id" in logs.columns
    assert logs.iloc[0]["delivery_mode"] == "LIVE_SMTP"
