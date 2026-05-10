from io import BytesIO

import pandas as pd

from core.parser import InvoiceParser


def test_csv_parsing_and_duplicates() -> None:
    csv_data = (
        "invoice_number,client_name,amount_due,due_date,contact_email,followup_count,payment_link\n"
        "INV-1001,Alpha Co,100.00,2026-05-01,ap@alpha.com,0,https://pay.example.com/1\n"
        "INV-1001,Alpha Co,100.00,2026-05-01,ap@alpha.com,0,https://pay.example.com/1\n"
    )
    parser = InvoiceParser()
    result = parser.parse_bytes("invoices.csv", csv_data.encode("utf-8"))
    assert result.data["is_duplicate"].any()
    assert any("Duplicate" in warning for warning in result.warnings)


def test_excel_parsing() -> None:
    df = pd.DataFrame(
        [
            {
                "invoice_number": "INV-2001",
                "client_name": "Beta Co",
                "amount_due": 250.0,
                "due_date": "2026-04-30",
                "contact_email": "ap@beta.com",
                "followup_count": 1,
                "payment_link": "https://pay.example.com/2",
            }
        ]
    )
    buffer = BytesIO()
    df.to_excel(buffer, index=False)
    parser = InvoiceParser()
    result = parser.parse_bytes("invoices.xlsx", buffer.getvalue())
    assert len(result.data) == 1


def test_missing_required_fields() -> None:
    csv_data = "invoice_number,client_name\nINV-3001,Gamma Co\n"
    parser = InvoiceParser()
    result = parser.parse_bytes("invoices.csv", csv_data.encode("utf-8"))
    assert result.errors
