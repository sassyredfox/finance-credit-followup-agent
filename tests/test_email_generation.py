from utils.validators import validate_email_content


def test_stage_four_requires_urgency() -> None:
    payload = {
        "invoice_number": "INV-5001",
        "client_name": "Foxtrot Co",
        "amount_due": "500.00",
        "due_date": "2026-04-01",
        "days_overdue": "37",
        "payment_link": "https://pay.example.com/6",
        "cta": "Pay immediately or contact our finance team.",
    }
    issues = validate_email_content(
        "Final Notice",
        "Please pay using https://pay.example.com/6",
        payload,
        stage=4,
    )
    assert any("urgent" in issue.lower() for issue in issues)


def test_cta_presence_required() -> None:
    payload = {
        "invoice_number": "INV-5002",
        "client_name": "Gamma Co",
        "amount_due": "800.00",
        "due_date": "2026-04-10",
        "days_overdue": "28",
        "payment_link": "https://pay.example.com/7",
        "cta": "Pay immediately or contact our finance team.",
    }
    issues = validate_email_content("Reminder", "Body text only", payload, stage=4)
    assert any("CTA" in issue for issue in issues)


def test_formatted_currency_is_accepted() -> None:
    payload = {
        "invoice_number": "INV-5003",
        "client_name": "Harborline Freight",
        "amount_due": "1480.00",
        "due_date": "2026-04-28",
        "days_overdue": "11",
        "payment_link": "https://pay.example.com/inv/INV-5003",
        "cta": "Please confirm your expected payment date.",
    }
    body = (
        "Hello Harborline Freight,\n\n"
        "Invoice INV-5003 for $1,480.00 was due on 2026-04-28 and is now 11 days overdue.\n"
        "Please confirm your expected payment date.\n"
        "Payment link: https://pay.example.com/inv/INV-5003"
    )
    issues = validate_email_content(
        "Payment Follow-Up Required - Invoice INV-5003",
        body,
        payload,
        stage=2,
    )
    assert "Missing required field in email: amount_due" not in issues
    assert "Unexpected currency amount detected." not in issues


def test_ungrouped_four_digit_currency_is_accepted() -> None:
    payload = {
        "invoice_number": "INV-5004",
        "client_name": "Marble & Co Studio",
        "amount_due": "2350.25",
        "due_date": "2026-04-12",
        "days_overdue": "27",
        "payment_link": "https://pay.example.com/inv/INV-5004",
        "cta": "Pay immediately or contact our finance team.",
    }
    body = (
        "Dear Marble & Co Studio,\n\n"
        "Invoice INV-5004 is now 27 days overdue. The total amount of $2350.25 was due on 2026-04-12.\n"
        "Please settle the outstanding amount via our secure portal here: https://pay.example.com/inv/INV-5004\n\n"
        "Pay immediately or contact our finance team."
    )
    issues = validate_email_content(
        "Final Notice - Immediate Action Required for INV-5004",
        body,
        payload,
        stage=4,
    )
    assert "Missing required field in email: amount_due" not in issues
    assert "Unexpected currency amount detected." not in issues
