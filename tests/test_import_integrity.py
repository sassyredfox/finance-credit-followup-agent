from __future__ import annotations

import importlib


def test_agents_all_import() -> None:
    from agents.audit_agent import AuditLogger, AuditRecord
    from agents.email_agent import EmailAgent, EmailResult
    from agents.escalation_agent import EscalationAgent, EscalationReport
    from agents.validation_agent import ValidationAgent, ValidationResult

    assert AuditLogger
    assert AuditRecord
    assert EmailAgent
    assert EmailResult
    assert EscalationAgent
    assert EscalationReport
    assert ValidationAgent
    assert ValidationResult


def test_models_all_import() -> None:
    from models.email_log import EmailLogModel
    from models.escalation import EscalationMetadata
    from models.invoice import InvoiceModel
    from models.llm_response import LLMResponseModel

    assert EmailLogModel
    assert EscalationMetadata
    assert InvoiceModel
    assert LLMResponseModel


def test_models_package_exports() -> None:
    import models

    assert hasattr(models, "EmailLogModel")
    assert hasattr(models, "EscalationMetadata")
    assert hasattr(models, "InvoiceModel")
    assert hasattr(models, "LLMResponseModel")


def test_core_all_import() -> None:
    from core.delivery_workflow import prepare_send_queue, summarize_delivery, update_record_status
    from core.parser import InvoiceParser
    from core.security import sanitize_for_prompt, sanitize_text, verify_credentials
    from core.smtp_sender import PreparedEmail, SmtpConfig, SmtpSender
    from core.stage_engine import STAGE_CONFIG, StageEngine

    assert InvoiceParser
    assert StageEngine
    assert STAGE_CONFIG
    assert SmtpSender
    assert SmtpConfig
    assert PreparedEmail
    assert prepare_send_queue
    assert summarize_delivery
    assert update_record_status
    assert sanitize_text
    assert sanitize_for_prompt
    assert verify_credentials


def test_utils_all_import() -> None:
    from utils.date_utils import calculate_days_overdue, format_date, parse_date
    from utils.formatting import format_currency, format_stage_badge
    from utils.logger import get_logger
    from utils.masking import mask_email, mask_invoice_number
    from utils.validators import assess_quality, validate_email_content

    assert calculate_days_overdue
    assert parse_date
    assert format_date
    assert format_currency
    assert format_stage_badge
    assert get_logger
    assert mask_email
    assert mask_invoice_number
    assert validate_email_content
    assert assess_quality


def test_config_all_import() -> None:
    from config.constants import DASHBOARD_PAGES, DELIVERY_MODES, STATUS_LABELS
    from config.llm_config import LLMConfig, resolve_llm_config

    assert DASHBOARD_PAGES
    assert DELIVERY_MODES
    assert STATUS_LABELS
    assert LLMConfig
    assert resolve_llm_config


def test_scheduler_module_is_removed() -> None:
    try:
        importlib.import_module("core.scheduler")
        raise AssertionError("core.scheduler should not exist — it was removed as dead code")
    except ModuleNotFoundError:
        pass


def test_escalation_metadata_used_by_stage_engine() -> None:
    from core.stage_engine import StageEngine
    from models.escalation import EscalationMetadata

    engine = StageEngine()
    for stage in range(1, 6):
        meta = engine.get_metadata(stage)
        assert isinstance(meta, EscalationMetadata), f"Stage {stage} did not return EscalationMetadata"


def test_escalation_metadata_used_by_escalation_agent() -> None:
    import pandas as pd
    from agents.escalation_agent import EscalationAgent
    from models.escalation import EscalationMetadata

    agent = EscalationAgent()
    row = pd.Series({
        "stage": 5,
        "tone": "Escalation",
        "key_message": "Human review required",
        "cta": "Assign to finance manager",
        "response_deadline": None,
        "escalation_rule_used": "30+ days overdue",
    })
    meta = agent.to_escalation_metadata(row)
    assert isinstance(meta, EscalationMetadata)
    assert meta.stage == 5


def test_audit_logger_email_log_model_validates() -> None:
    from models.email_log import EmailLogModel

    payload = {
        "event_id": "evt-test",
        "timestamp": "2026-05-08T09:00:00+00:00",
        "invoice_number": "INV-9001",
        "client_name": "Test Co",
        "stage": 2,
        "send_status": "generated",
    }
    model = EmailLogModel.model_validate(payload)
    assert model.invoice_number == "INV-9001"
