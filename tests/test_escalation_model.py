from __future__ import annotations

from datetime import date

import pytest
from pydantic import ValidationError

from core.stage_engine import STAGE_CONFIG, StageEngine
from models.escalation import EscalationMetadata


def test_escalation_metadata_creation() -> None:
    meta = EscalationMetadata(
        stage=3,
        tone="Formal & Serious",
        key_message="Escalating concern; mention impact",
        cta="Please respond within 48 hours.",
        response_deadline="48 hours",
        escalation_rule="15-21 days overdue",
    )
    assert meta.stage == 3
    assert meta.response_deadline == "48 hours"
    assert meta.escalation_rule == "15-21 days overdue"


def test_escalation_metadata_optional_response_deadline() -> None:
    meta = EscalationMetadata(
        stage=1,
        tone="Warm & Friendly",
        key_message="Gentle reminder, assume oversight",
        cta="Pay now using the payment link or bank details provided below.",
        escalation_rule="1-7 days overdue",
    )
    assert meta.response_deadline is None


def test_escalation_metadata_serialization() -> None:
    meta = EscalationMetadata(
        stage=2,
        tone="Polite but Firm",
        key_message="Payment still pending; request confirmation",
        cta="Please confirm your expected payment date.",
        escalation_rule="8-14 days overdue",
    )
    dumped = meta.model_dump()
    assert dumped["stage"] == 2
    assert dumped["tone"] == "Polite but Firm"
    assert dumped["response_deadline"] is None
    assert set(dumped.keys()) == {"stage", "tone", "key_message", "cta", "response_deadline", "escalation_rule"}


def test_stage_engine_get_metadata_returns_typed_model() -> None:
    engine = StageEngine(today=date(2026, 5, 8))
    for stage in range(1, 6):
        meta = engine.get_metadata(stage)
        assert meta is not None
        assert isinstance(meta, EscalationMetadata)
        assert meta.stage == stage


def test_stage_engine_get_metadata_stage_zero_is_none() -> None:
    engine = StageEngine()
    assert engine.get_metadata(0) is None


def test_stage_engine_metadata_matches_stage_config() -> None:
    engine = StageEngine()
    for stage in range(1, 6):
        meta = engine.get_metadata(stage)
        config = STAGE_CONFIG[stage]
        assert meta is not None
        assert meta.tone == config["tone"]
        assert meta.cta == config["cta"]
        assert meta.key_message == config["key_message"]
        assert meta.response_deadline == config.get("response_deadline")


def test_stage_engine_metadata_escalation_rule_matches_method() -> None:
    engine = StageEngine()
    for stage in range(1, 6):
        meta = engine.get_metadata(stage)
        assert meta is not None
        assert meta.escalation_rule == engine.escalation_rule_used(stage)


def test_escalation_metadata_rejects_empty_cta() -> None:
    with pytest.raises(ValidationError):
        EscalationMetadata(
            stage=1,
            tone="Warm & Friendly",
            key_message="Test",
            cta="",
            escalation_rule="1-7 days overdue",
        )


def test_escalation_metadata_rejects_stage_out_of_range() -> None:
    with pytest.raises(ValidationError):
        EscalationMetadata(
            stage=6,
            tone="Unknown",
            key_message="Test",
            cta="Test CTA",
            escalation_rule="unknown",
        )


def test_escalation_metadata_rejects_negative_stage() -> None:
    with pytest.raises(ValidationError):
        EscalationMetadata(
            stage=-1,
            tone="Unknown",
            key_message="Test",
            cta="Test CTA",
            escalation_rule="unknown",
        )
