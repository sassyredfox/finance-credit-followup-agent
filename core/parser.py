from __future__ import annotations

from dataclasses import dataclass
from typing import List
import io

import pandas as pd

from .security import sanitize_text
from utils.validators import validate_invoice_dataframe

REQUIRED_FIELDS = [
    "invoice_number",
    "client_name",
    "amount_due",
    "due_date",
    "contact_email",
    "followup_count",
    "payment_link",
]

COLUMN_ALIASES = {
    "invoice number": "invoice_number",
    "invoice": "invoice_number",
    "client": "client_name",
    "client name": "client_name",
    "amount": "amount_due",
    "amount due": "amount_due",
    "due": "due_date",
    "due date": "due_date",
    "email": "contact_email",
    "contact email": "contact_email",
    "followup": "followup_count",
    "followup count": "followup_count",
    "payment link": "payment_link",
    "payment_url": "payment_link",
}


@dataclass
class ParseResult:
    data: pd.DataFrame
    errors: List[str]
    warnings: List[str]


class InvoiceParser:
    def parse_bytes(self, file_name: str, file_bytes: bytes) -> ParseResult:
        if not file_name:
            raise ValueError("File name is required.")

        extension = file_name.lower().split(".")[-1]
        buffer = io.BytesIO(file_bytes)

        if extension == "csv":
            df = pd.read_csv(buffer)
        elif extension in {"xlsx", "xls"}:
            df = pd.read_excel(buffer, engine="openpyxl")
        else:
            raise ValueError("Unsupported file type. Use CSV or Excel.")

        df = self._normalize_columns(df)
        errors: List[str] = []
        warnings: List[str] = []

        missing = [field for field in REQUIRED_FIELDS if field not in df.columns]
        for field in missing:
            df[field] = None
            errors.append(f"Missing required field '{field}', filled with empty values.")

        df = df.copy()

        df["invoice_number"] = df["invoice_number"].apply(lambda v: sanitize_text(v))
        df["client_name"] = df["client_name"].apply(lambda v: sanitize_text(v))
        df["contact_email"] = df["contact_email"].apply(lambda v: sanitize_text(v))
        df["payment_link"] = df["payment_link"].apply(lambda v: sanitize_text(v, max_length=800))

        df["amount_due"] = pd.to_numeric(df["amount_due"], errors="coerce")
        invalid_amounts = df["amount_due"].isna()
        if invalid_amounts.any():
            errors.append("Invalid amount_due values detected; set to null.")

        negative_amounts = df["amount_due"] < 0
        if negative_amounts.any():
            errors.append("Negative amount_due values detected.")

        df["followup_count"] = pd.to_numeric(df["followup_count"], errors="coerce").fillna(0).astype(int)

        df["due_date"] = pd.to_datetime(df["due_date"], errors="coerce").dt.date
        invalid_dates = df["due_date"].isna()
        if invalid_dates.any():
            errors.append("Invalid due_date values detected; set to null.")

        duplicate_mask = df["invoice_number"].duplicated(keep=False)
        df["is_duplicate"] = duplicate_mask
        if duplicate_mask.any():
            duplicate_values = df.loc[duplicate_mask, "invoice_number"].unique().tolist()
            warnings.append(f"Duplicate invoice_number values detected: {duplicate_values}")

        schema_errors = validate_invoice_dataframe(df)
        errors.extend(schema_errors)

        return ParseResult(data=df, errors=errors, warnings=warnings)

    def _normalize_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        cleaned = {}
        for col in df.columns:
            normalized = sanitize_text(col).lower()
            normalized = " ".join(normalized.split())
            cleaned[col] = COLUMN_ALIASES.get(normalized, normalized.replace(" ", "_"))
        return df.rename(columns=cleaned)
