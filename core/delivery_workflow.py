from __future__ import annotations

from typing import Any, Dict, Iterable, List, Sequence


def update_record_status(
    records: List[Dict[str, Any]],
    invoice_numbers: Sequence[str],
    new_status: str,
    note: str = "",
) -> List[Dict[str, Any]]:
    selected = {str(item) for item in invoice_numbers}
    updated: List[Dict[str, Any]] = []
    for record in records:
        copy = dict(record)
        if str(copy.get("invoice_number", "")) in selected:
            copy["delivery_status"] = new_status
            if note:
                copy["review_note"] = note
        updated.append(copy)
    return updated


def summarize_delivery(records: Iterable[Dict[str, Any]]) -> Dict[str, int]:
    summary: Dict[str, int] = {}
    for record in records:
        status = str(record.get("delivery_status", "UNKNOWN"))
        summary[status] = summary.get(status, 0) + 1
    return summary


def prepare_send_queue(
    records: Iterable[Dict[str, Any]],
    max_batch_size: int,
) -> List[Dict[str, Any]]:
    approved = [dict(record) for record in records if record.get("delivery_status") == "APPROVED"]
    if len(approved) > max_batch_size:
        raise ValueError(
            f"Approved emails exceed the configured batch limit of {max_batch_size}."
        )
    return approved


def contains_duplicate_invoice(records: Iterable[Dict[str, Any]], invoice_number: str) -> bool:
    return sum(1 for record in records if str(record.get("invoice_number", "")) == str(invoice_number)) > 1
