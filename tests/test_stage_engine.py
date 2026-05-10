from datetime import date

from core.stage_engine import STAGE_CONFIG, StageEngine


def test_overdue_bucket_logic() -> None:
    engine = StageEngine(today=date(2026, 5, 8))
    assert engine.determine_stage(1) == 1
    assert engine.determine_stage(7) == 1
    assert engine.determine_stage(8) == 2
    assert engine.determine_stage(14) == 2
    assert engine.determine_stage(15) == 3
    assert engine.determine_stage(21) == 3
    assert engine.determine_stage(22) == 4
    assert engine.determine_stage(29) == 4
    assert engine.determine_stage(30) == 5


def test_calculate_days_overdue() -> None:
    engine = StageEngine(today=date(2026, 5, 8))
    assert engine.calculate_days_overdue(date(2026, 5, 7)) == 1
    assert engine.calculate_days_overdue(date(2026, 5, 9)) == 0


def test_cta_mapping() -> None:
    assert STAGE_CONFIG[3]["cta"] == "Please respond within 48 hours."
