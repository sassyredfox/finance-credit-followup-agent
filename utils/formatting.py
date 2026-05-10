from __future__ import annotations

from datetime import date
import html
from typing import Any, Dict, Optional

from config.constants import CONFIDENCE_COLORS, STAGE_LABELS, STATUS_COLORS, STATUS_LABELS
from utils.date_utils import format_date, parse_date


def format_currency(amount: Optional[float], symbol: str = "$", fallback: str = "-") -> str:
    """Format a currency amount with grouping."""
    if amount is None:
        return fallback
    try:
        value = float(amount)
    except (TypeError, ValueError):
        return fallback
    return f"{symbol}{value:,.2f}"


def format_stage_badge(stage: int, label: Optional[str] = None) -> str:
    """Return HTML for a stage badge."""
    badge_label = label or STAGE_LABELS.get(stage, f"Stage {stage}")
    return f"<span class='badge stage-{stage}'>{html.escape(badge_label)}</span>"


def format_status_badge(status: str) -> str:
    label = STATUS_LABELS.get(status, status.replace("_", " ").title())
    color = STATUS_COLORS.get(status, "#6c7a89")
    return (
        f"<span class='status-badge' style='background:{color};'>"
        f"{html.escape(label)}</span>"
    )


def format_confidence_badge(label: str) -> str:
    color = CONFIDENCE_COLORS.get(label, "#6c7a89")
    return (
        f"<span class='status-badge' style='background:{color};'>"
        f"{html.escape(label)}</span>"
    )


def format_email_preview(body: str) -> str:
    """Format email preview content for Streamlit HTML rendering."""
    safe = html.escape(body or "")
    return safe.replace("\n", "<br>")


def format_due_date(value: Optional[date]) -> str:
    parsed = parse_date(value)
    if not parsed:
        return "-"
    return format_date(parsed, fmt="%b %d, %Y")


def build_finance_email_html(record: Dict[str, Any], sender_email: str) -> str:
    stage = int(record.get("stage", 0) or 0)
    stage_color = {
        1: "#3e8f4f",
        2: "#b48c1d",
        3: "#cf6a2b",
        4: "#b23b3b",
    }.get(stage, "#0f3d3e")
    escalation_note = ""
    if stage >= 4:
        escalation_note = (
            "<div style='margin-top:16px;padding:12px 14px;border-radius:10px;"
            "background:#fff0eb;color:#7a271a;font-size:13px;'>"
            "This invoice is nearing manual escalation. Immediate action is recommended."
            "</div>"
        )

    return f"""
    <html>
      <body style="margin:0;padding:0;background:#f6f4ef;font-family:Arial,sans-serif;color:#1c222b;">
        <div style="max-width:680px;margin:0 auto;padding:24px 16px;">
          <div style="background:#ffffff;border-radius:16px;border:1px solid #d8d4ca;overflow:hidden;">
            <div style="padding:18px 22px;background:#0f3d3e;color:#ffffff;">
              <div style="font-size:18px;font-weight:700;">Finance Collections Desk</div>
              <div style="font-size:12px;opacity:0.88;margin-top:4px;">Automated receivables follow-up</div>
            </div>
            <div style="padding:22px;">
              <div style="display:inline-block;background:{stage_color};color:#ffffff;padding:6px 10px;border-radius:999px;font-size:12px;font-weight:700;">
                {html.escape(STAGE_LABELS.get(stage, f"Stage {stage}"))}
              </div>
              <p style="margin:18px 0 0 0;white-space:pre-line;line-height:1.6;">{html.escape(record.get("body", ""))}</p>
              <div style="margin-top:20px;border:1px solid #ece7db;border-radius:12px;padding:16px;background:#fbfaf7;">
                <div style="font-size:13px;color:#586175;font-weight:700;margin-bottom:10px;">Invoice summary</div>
                <table style="width:100%;border-collapse:collapse;font-size:14px;">
                  <tr><td style="padding:6px 0;color:#586175;">Invoice</td><td style="padding:6px 0;text-align:right;">{html.escape(str(record.get("invoice_number", "")))}</td></tr>
                  <tr><td style="padding:6px 0;color:#586175;">Amount due</td><td style="padding:6px 0;text-align:right;">{html.escape(format_currency(record.get("amount_due")))}</td></tr>
                  <tr><td style="padding:6px 0;color:#586175;">Due date</td><td style="padding:6px 0;text-align:right;">{html.escape(format_due_date(record.get("due_date")))}</td></tr>
                  <tr><td style="padding:6px 0;color:#586175;">Days overdue</td><td style="padding:6px 0;text-align:right;">{html.escape(str(record.get("days_overdue", "-")))}</td></tr>
                </table>
              </div>
              <div style="margin-top:22px;">
                <a href="{html.escape(str(record.get("payment_link", "#")))}" style="display:inline-block;background:#c55f2d;color:#ffffff;text-decoration:none;padding:12px 18px;border-radius:10px;font-weight:700;">
                  Review Payment Options
                </a>
              </div>
              <div style="margin-top:12px;font-size:13px;color:#586175;">{html.escape(str(record.get("cta", "")))}</div>
              {escalation_note}
            </div>
            <div style="padding:18px 22px;border-top:1px solid #ece7db;background:#fbfaf7;font-size:12px;color:#586175;">
              Sent from {html.escape(sender_email)}. Please contact the finance team if remittance has already been scheduled.
            </div>
          </div>
        </div>
      </body>
    </html>
    """
