from __future__ import annotations

import pytest
from pydantic import ValidationError

from models.email_log import EmailLogModel


def _valid_payload(**overrides: object) -> dict:
    base: dict = {
        "event_id": "evt-1234-abcd",
        "timestamp": "2026-05-08T09:00:00+00:00",
        "invoice_number": "INV-1001",
        "client_name": "Bluejay Imports",
        "stage": 1,
        "send_status": "generated",
    }
    base.update(overrides)
    return base


def test_email_log_model_valid_minimal() -> None:
    model = EmailLogModel.model_validate(_valid_payload())
    assert model.invoice_number == "INV-1001"
    assert model.stage == 1
    assert model.retry_count == 0
    assert model.execution_time_ms == 0
    assert model.request_id is None


def test_email_log_model_optional_fields_default_to_empty() -> None:
    model = EmailLogModel.model_validate(_valid_payload())
    assert model.tone == ""
    assert model.email_subject == ""
    assert model.delivery_mode == ""
    assert model.smtp_provider == ""
    assert model.approval_status == ""
    assert model.escalation_status == ""


def test_email_log_model_stage_coercion_from_string() -> None:
    model = EmailLogModel.model_validate(_valid_payload(stage="3"))
    assert model.stage == 3


def test_email_log_model_retry_count_coercion_from_string() -> None:
    model = EmailLogModel.model_validate(_valid_payload(retry_count="2"))
    assert model.retry_count == 2


def test_email_log_model_int_fields_default_to_zero_on_bad_input() -> None:
    model = EmailLogModel.model_validate(_valid_payload(retry_count=None, execution_time_ms=None))
    assert model.retry_count == 0
    assert model.execution_time_ms == 0


def test_email_log_model_full_record() -> None:
    model = EmailLogModel.model_validate(
        _valid_payload(
            recipient="a***s@bluejay.com",
            contact_email_masked="a***s@bluejay.com",
            tone="Warm & Friendly",
            key_message="Gentle reminder, assume oversight",
            cta="Pay now using the payment link or bank details provided below.",
            escalation_rule_used="1-7 days overdue",
            email_subject="Friendly reminder: Invoice INV-1001 overdue",
            email_body="Hi Bluejay Imports, ...",
            send_status="SMTP_SENT",
            approval_status="APPROVED",
            escalation_status="none",
            delivery_mode="LIVE_SMTP",
            smtp_provider="smtp.example.com:587",
            response_message="SMTP accepted the message.",
            retry_count=0,
            execution_time_ms=312,
            validation_result="valid",
            cache_hit_or_miss="miss",
            prompt_template_version="stage1_v1",
            llm_model_version="gemini-1.5-flash",
            user_session_id="session-abc-123",
        )
    )
    assert model.send_status == "SMTP_SENT"
    assert model.execution_time_ms == 312
    assert model.tone == "Warm & Friendly"
    assert model.user_session_id == "session-abc-123"


def test_email_log_model_accepts_request_id() -> None:
    model = EmailLogModel.model_validate(_valid_payload(request_id="req-xyz"))
    assert model.request_id == "req-xyz"


def test_email_log_model_rejects_missing_event_id() -> None:
    payload = _valid_payload()
    del payload["event_id"]
    with pytest.raises(ValidationError):
        EmailLogModel.model_validate(payload)


def test_email_log_model_rejects_missing_invoice_number() -> None:
    payload = _valid_payload()
    del payload["invoice_number"]
    with pytest.raises(ValidationError):
        EmailLogModel.model_validate(payload)


def test_email_log_model_rejects_stage_out_of_range() -> None:
    with pytest.raises(ValidationError):
        EmailLogModel.model_validate(_valid_payload(stage=6))


def test_email_log_model_rejects_negative_stage() -> None:
    with pytest.raises(ValidationError):
        EmailLogModel.model_validate(_valid_payload(stage=-1))


def test_email_log_model_extra_fields_ignored() -> None:
    model = EmailLogModel.model_validate(_valid_payload(unknown_field="should_be_ignored"))
    assert not hasattr(model, "unknown_field")
