from agents.validation_agent import ValidationAgent


def test_validation_rejects_missing_cta() -> None:
    agent = ValidationAgent()
    payload = {
        "invoice_number": "INV-4001",
        "client_name": "Delta Co",
        "amount_due": "100.00",
        "due_date": "2026-05-01",
        "days_overdue": "7",
        "payment_link": "https://pay.example.com/4",
        "cta": "Please confirm your expected payment date.",
    }
    result = agent.validate("Reminder", "Body without CTA", payload, stage=2)
    assert not result.is_valid


def test_validation_rejects_prohibited_terms() -> None:
    agent = ValidationAgent()
    payload = {
        "invoice_number": "INV-4002",
        "client_name": "Echo Co",
        "amount_due": "200.00",
        "due_date": "2026-05-01",
        "days_overdue": "10",
        "payment_link": "https://pay.example.com/5",
        "cta": "Please confirm your expected payment date.",
    }
    result = agent.validate("Notice", "This will go to court", payload, stage=2)
    assert not result.is_valid
