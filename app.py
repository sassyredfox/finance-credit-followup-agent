from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Sequence
import json
import uuid

import pandas as pd
import plotly.express as px
import streamlit as st

from agents.audit_agent import AuditLogger
from agents.email_agent import EmailAgent
from agents.escalation_agent import EscalationAgent
from agents.validation_agent import ValidationAgent
from config.constants import DASHBOARD_PAGES, DELIVERY_MODES, STATUS_LABELS
from config.settings import AppSettings, get_settings
from core.cache import init_cache
from core.delivery_workflow import prepare_send_queue, summarize_delivery, update_record_status
from core.parser import InvoiceParser
from core.security import verify_credentials
from core.smtp_sender import PreparedEmail, SmtpConfig, SmtpDiagnostics, SmtpSender
from core.stage_engine import STAGE_CONFIG, StageEngine
from utils.formatting import (
    build_finance_email_html,
    format_confidence_badge,
    format_currency,
    format_due_date,
    format_email_preview,
    format_stage_badge,
    format_status_badge,
)
from utils.validators import (
    assess_quality,
    find_duplicate_payment_links,
    validate_delivery_readiness,
    validate_payment_link,
)


init_cache()


def apply_branding() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;600;700&family=Space+Grotesk:wght@500;700&display=swap');

        .stButton > button {
            background: #0f172a !important;
            color: #ffffff !important;
            border: 1px solid #ef4444 !important;
            border-radius: 10px !important;
            font-weight: 600 !important;
            padding: 0.55rem 1rem !important;
        }

        .stButton > button:hover {
            background: #1e293b !important;
            color: #ffffff !important;
            border-color: #f87171 !important;
        }

        :root {
            --bg: #f8fafc;
            --card: #ffffff;
            --text: #111827;
            --muted: #374151;
            --accent: #0f172a;
            --accent-2: #0f172a;
            --stage-1: #3e8f4f;
            --stage-2: #b48c1d;
            --stage-3: #cf6a2b;
            --stage-4: #b23b3b;
            --stage-5: #5b1f1f;
            --warning: #7a271a;
            --warning-bg: #fff0eb;
            --border: rgba(15, 61, 62, 0.12);
        }

        [data-testid="stAlert"] {
            background: #dcfce7 !important;
            border: 1px solid #86efac !important;
            color: #166534 !important;
            border-radius: 12px !important;
            font-weight: 600 !important;
        }

        [data-testid="stAlert"] p {
            color: #166534 !important;
            font-weight: 600 !important;
            font-size: 0.95rem !important;
        }

        [data-testid="stAlert"] svg {
            color: #166534 !important;
        }

        html, body, .stApp {
            background: radial-gradient(circle at top left, #ffffff 0%, #f6f4ef 45%, #f0eee8 100%);
            color: var(--text);
            font-family: 'IBM Plex Sans', sans-serif;
        }

        h1, h2, h3, .stMarkdown h1, .stMarkdown h2, .stMarkdown h3 {
            font-family: 'Space Grotesk', sans-serif;
            color: var(--accent);
            letter-spacing: 0;
        }

        .card {
            background: var(--card);
            border-radius: 12px;
            padding: 16px 18px;
            box-shadow: 0 6px 16px rgba(16, 24, 40, 0.08);
            border: 1px solid var(--border);
        }

        .banner {
            border-radius: 12px;
            padding: 16px 18px;
            margin: 8px 0 18px 0;
            border: 1px solid rgba(34, 197, 94, 0.25);
            background: #dcfce7;
            color: #166534;
            font-weight: 600;
        }

        .soft-band {
            border-radius: 12px;
            padding: 14px 16px;
            border: 1px solid var(--border);
            background: rgba(255, 255, 255, 0.82);
        }

        .badge, .status-badge {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            padding: 4px 10px;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 700;
            color: white;
            margin-right: 6px;
            margin-bottom: 6px;
        }

        .badge.stage-1 { background: var(--stage-1); }
        .badge.stage-2 { background: var(--stage-2); }
        .badge.stage-3 { background: var(--stage-3); }
        .badge.stage-4 { background: var(--stage-4); }
        .badge.stage-5 { background: var(--stage-5); }
        .badge.stage-0 { background: #6c7a89; }

        .metric-title {
            font-size: 0.9rem;
            color: var(--muted);
            margin-bottom: 6px;
        }

        .metric-value {
            font-size: 1.45rem;
            font-weight: 700;
        }

        .preview-shell {
            border: 1px solid rgba(15, 61, 62, 0.12);
            border-radius: 12px;
            overflow: hidden;
            background: #fff;
        }

        .preview-header {
            background: #0f3d3e;
            color: white;
            padding: 14px 18px;
            font-weight: 700;
        }

        .preview-body {
            padding: 16px 18px;
            background: #ffffff;
            line-height: 1.6;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_metric(title: str, value: str, delta: str = "") -> None:
    delta_html = f"<div class='metric-title'>{delta}</div>" if delta else ""
    st.markdown(
        f"""
        <div class="card">
            <div class="metric-title">{title}</div>
            <div class="metric-value">{value}</div>
            {delta_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_badge(stage: int) -> str:
    return format_stage_badge(stage)


def render_live_banner(settings: Dict[str, Any], recipient_count: int) -> None:
    if settings["dry_run"]:
        return
    st.markdown(
        f"""
        <div class="banner">
            <strong>LIVE SMTP MODE ENABLED — REAL EMAILS WILL BE SENT</strong><br>
            Recipient count: {recipient_count} |
            Batch size limit: {settings['max_batch_size']} |
            SMTP provider: {settings['smtp_host']}:{settings['smtp_port']} |
            Sender: {settings['smtp_from']}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_demo_safety_banner(app_settings: AppSettings, settings: Dict[str, Any]) -> None:
    notices: List[str] = []
    if not app_settings.app_username or not app_settings.app_password:
        notices.append("Access gate is disabled. Configure APP_USERNAME and APP_PASSWORD before sharing a public demo.")
    if settings["dry_run"]:
        notices.append("Public Demo Safety Mode is active. Delivery remains in dry-run until you explicitly disable it.")
    if not settings["dry_run"] and not settings["recipient_whitelist"]:
        notices.append("Live SMTP is enabled without a recipient whitelist. Use a whitelist for evaluator demos and first-pass testing.")

    if notices:
        st.markdown(
            "<div class='banner'><strong>Demo Safety Notice</strong><br>" + "<br>".join(notices) + "</div>",
            unsafe_allow_html=True,
        )


def ensure_login(settings: AppSettings) -> bool:
    expected_user = settings.app_username
    expected_pass = settings.app_password

    if not expected_user or not expected_pass:
        st.session_state["authenticated"] = True
        return True

    if st.session_state.get("authenticated"):
        return True

    with st.sidebar.form("login_form"):
        st.markdown("### Secure Access")
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Sign in")

    if submitted:
        if verify_credentials(username, password, expected_user, expected_pass):
            st.session_state["authenticated"] = True
            st.success("Authenticated.")
            return True
        st.error("Invalid credentials.")
    return False


def get_sidebar_settings(settings: AppSettings) -> Dict[str, Any]:
    st.sidebar.header("Controls")
    provider_options = ["gemini", "openai", "groq"]
    default_provider = settings.default_llm_provider.lower()
    default_index = provider_options.index(default_provider) if default_provider in provider_options else 0
    provider = st.sidebar.selectbox("LLM Provider", provider_options, index=default_index)
    model_override = st.sidebar.text_input("Model override", value="")
    temperature = st.sidebar.slider("Temperature", min_value=0.0, max_value=1.0, value=0.2, step=0.1)
    dry_run = st.sidebar.toggle("Dry run mode", value=True)

    st.sidebar.markdown("---")
    st.sidebar.subheader("SMTP Settings")
    smtp_host = st.sidebar.text_input("SMTP host", value=settings.smtp_host)
    smtp_port = int(st.sidebar.number_input("SMTP port", value=int(settings.smtp_port), step=1))
    smtp_user = st.sidebar.text_input("SMTP username", value=settings.smtp_user or "")
    smtp_pass = st.sidebar.text_input("SMTP password", value=settings.smtp_password or "", type="password")
    smtp_from = st.sidebar.text_input("From email", value=settings.smtp_from)
    sender_domain = st.sidebar.text_input("Allowed sender domain", value=settings.allowed_sender_domain or "")

    st.sidebar.markdown("---")
    st.sidebar.subheader("Safety Controls")
    retry_attempts = int(
        st.sidebar.number_input("Retry attempts", min_value=1, max_value=5, value=int(settings.smtp_retry_attempts))
    )
    max_batch_size = int(
        st.sidebar.number_input("Max emails per batch", min_value=1, max_value=100, value=int(settings.smtp_max_batch_size))
    )
    throttle_seconds = float(
        st.sidebar.slider("Delay between emails (seconds)", min_value=0.0, max_value=10.0, value=float(settings.smtp_throttle_seconds), step=0.5)
    )
    timeout_seconds = int(
        st.sidebar.number_input("SMTP timeout (seconds)", min_value=5, max_value=60, value=int(settings.smtp_timeout_seconds))
    )
    whitelist_value = st.sidebar.text_area(
        "Recipient whitelist",
        value=settings.smtp_recipient_whitelist or "",
        help="Optional comma-separated list of allowed live-send recipients.",
        height=80,
    )

    whitelist = [item.strip() for item in whitelist_value.split(",") if item.strip()]

    return {
        "provider": provider,
        "model_override": model_override,
        "temperature": temperature,
        "dry_run": dry_run,
        "smtp_host": smtp_host,
        "smtp_port": smtp_port,
        "smtp_user": smtp_user,
        "smtp_pass": smtp_pass,
        "smtp_from": smtp_from,
        "sender_domain": sender_domain,
        "retry_attempts": retry_attempts,
        "max_batch_size": max_batch_size,
        "throttle_seconds": throttle_seconds,
        "timeout_seconds": timeout_seconds,
        "recipient_whitelist": whitelist,
    }


def build_prompt_payload(row: pd.Series) -> Dict[str, str]:
    due_date = row.get("due_date")
    if pd.notna(due_date):
        due_date = str(due_date)
    return {
        "client_name": str(row.get("client_name", "")),
        "invoice_number": str(row.get("invoice_number", "")),
        "amount_due": f"{float(row.get('amount_due', 0.0)):.2f}",
        "due_date": str(due_date or ""),
        "days_overdue": str(row.get("days_overdue", "")),
        "tone": str(row.get("tone", "")),
        "key_message": str(row.get("key_message", "")),
        "cta": str(row.get("cta", "")),
        "response_deadline": str(row.get("response_deadline") or ""),
        "payment_link": str(row.get("payment_link", "")),
    }


def get_email_agent(settings: Dict[str, Any]) -> EmailAgent:
    model = settings["model_override"].strip() or None
    return EmailAgent(provider=settings["provider"], model=model, temperature=settings["temperature"])


def initialize_state() -> None:
    st.session_state.setdefault("raw_df", None)
    st.session_state.setdefault("analysis_df", None)
    st.session_state.setdefault("email_results", [])
    st.session_state.setdefault("validation_errors", {})
    st.session_state.setdefault("smtp_test_result", None)
    st.session_state.setdefault("escalation_reviews", {})
    st.session_state.setdefault("dispatch_requested", False)
    st.session_state.setdefault("preview_batch", [])
    st.session_state.setdefault("user_session_id", str(uuid.uuid4()))


def reset_pipeline_state() -> None:
    st.session_state["email_results"] = []
    st.session_state["validation_errors"] = {}
    st.session_state["dispatch_requested"] = False
    st.session_state["preview_batch"] = []


def build_smtp_config(settings: Dict[str, Any]) -> SmtpConfig:
    return SmtpConfig(
        host=settings["smtp_host"],
        port=int(settings["smtp_port"]),
        username=settings["smtp_user"],
        password=settings["smtp_pass"],
        from_email=settings["smtp_from"],
        timeout_seconds=int(settings["timeout_seconds"]),
        retry_attempts=int(settings["retry_attempts"]),
        throttle_seconds=float(settings["throttle_seconds"]),
        max_batch_size=int(settings["max_batch_size"]),
        recipient_whitelist=tuple(settings["recipient_whitelist"]),
    )


def sender_from_settings(settings: Dict[str, Any]) -> SmtpSender:
    return SmtpSender(
        config=build_smtp_config(settings),
        dry_run=settings["dry_run"],
        allowed_domain=settings["sender_domain"] or None,
    )


def build_email_record(
    row: pd.Series,
    result: Any,
    validation_is_valid: bool,
    validation_issues: List[str],
    sender_email: str,
) -> Dict[str, Any]:
    quality = assess_quality(validation_issues, result.error)
    status = "GENERATED" if validation_is_valid else "REJECTED"
    payment_ok, payment_message = validate_payment_link(str(row.get("payment_link", "")))
    issues = list(validation_issues)
    if not payment_ok and payment_message not in issues:
        issues.append(payment_message)
        status = "REJECTED"

    record = {
        **result.to_dict(),
        "client_name": str(row.get("client_name", "")),
        "contact_email": str(row.get("contact_email", "")),
        "amount_due": row.get("amount_due"),
        "due_date": row.get("due_date"),
        "days_overdue": row.get("days_overdue"),
        "key_message": str(row.get("key_message", "")),
        "response_deadline": str(row.get("response_deadline") or ""),
        "payment_link": str(row.get("payment_link", "")),
        "escalation_rule_used": str(row.get("escalation_rule_used", "")),
        "risk_score": row.get("risk_score", 0.0),
        "validation_passed": validation_is_valid and payment_ok,
        "validation_issues": issues,
        "delivery_status": status,
        "selected": bool(validation_is_valid and payment_ok),
        "review_note": "",
        "manual_retry_count": 0,
        "send_attempts": 0,
        "response_message": "",
        "last_delivery_mode": "DRY_RUN" if not result.error else "",
        "quality_score": quality["quality_score"],
        "confidence_label": quality["confidence_label"],
        "hallucination_risk": quality["hallucination_risk"],
        "html_body": "",
    }
    record["html_body"] = build_finance_email_html(record, sender_email)
    return record


def render_generation_log(
    audit_logger: AuditLogger,
    record: Dict[str, Any],
    user_session_id: str,
    send_status: str,
    response_message: str = "",
) -> None:
    audit_logger.log_email_action(
        invoice_number=record["invoice_number"],
        client_name=record["client_name"],
        contact_email=record["contact_email"],
        stage=int(record["stage"]),
        tone=record.get("tone", ""),
        key_message=record.get("key_message", ""),
        cta=record.get("cta", ""),
        escalation_rule_used=record.get("escalation_rule_used", ""),
        email_subject=record.get("subject", ""),
        email_body=record.get("body", ""),
        send_status=send_status,
        approval_status=record.get("delivery_status", ""),
        escalation_status="manual_review" if send_status == "ESCALATED" else "none",
        delivery_mode="AI_GENERATION",
        smtp_provider="",
        response_message=response_message,
        retry_count=int(record.get("manual_retry_count", 0)),
        execution_time_ms=0,
        validation_result="valid" if record.get("validation_passed") else "invalid",
        cache_hit_or_miss=record.get("cache_hit_or_miss", ""),
        prompt_template_version=record.get("prompt_version", ""),
        llm_model_version=record.get("model_version", ""),
        user_session_id=user_session_id,
    )


def sync_editor_selection(results: List[Dict[str, Any]], selected_invoices: Sequence[str]) -> None:
    selected = {str(invoice) for invoice in selected_invoices}
    for record in results:
        if record["delivery_status"] in {"DRY_RUN_SUCCESS", "SMTP_SENT", "ESCALATED"}:
            record["selected"] = False
        else:
            record["selected"] = str(record["invoice_number"]) in selected


def selected_invoice_numbers(results: Sequence[Dict[str, Any]]) -> List[str]:
    return [str(record["invoice_number"]) for record in results if record.get("selected")]


def apply_status_change(
    results: List[Dict[str, Any]],
    invoices: Sequence[str],
    new_status: str,
    audit_logger: AuditLogger,
    user_session_id: str,
    note: str = "",
) -> None:
    st.session_state["email_results"] = update_record_status(results, invoices, new_status, note=note)
    for record in st.session_state["email_results"]:
        if str(record.get("invoice_number")) in {str(item) for item in invoices}:
            if new_status in {"APPROVED", "REJECTED"}:
                record["selected"] = False
            render_generation_log(
                audit_logger,
                record,
                user_session_id=user_session_id,
                send_status=new_status,
                response_message=note or f"Status updated to {new_status}.",
            )


def build_review_dataframe(results: List[Dict[str, Any]]) -> pd.DataFrame:
    rows = []
    for record in results:
        rows.append(
            {
                "select": bool(record.get("selected")),
                "invoice_number": record.get("invoice_number"),
                "client_name": record.get("client_name"),
                "stage": int(record.get("stage", 0)),
                "days_overdue": record.get("days_overdue"),
                "status": STATUS_LABELS.get(record.get("delivery_status", ""), record.get("delivery_status", "")),
                "recipient": record.get("contact_email"),
                "confidence": record.get("confidence_label"),
                "quality_score": record.get("quality_score"),
            }
        )
    return pd.DataFrame(rows)


def export_delivery_reports(
    results: List[Dict[str, Any]],
    analysis_df: pd.DataFrame | None,
    audit_logger: AuditLogger,
    escalation_reviews: Dict[str, Any],
) -> Dict[str, Path]:
    export_dir = Path("exports")
    export_dir.mkdir(parents=True, exist_ok=True)

    sent_records = [record for record in results if record.get("delivery_status") in {"DRY_RUN_SUCCESS", "SMTP_SENT"}]
    failed_records = [record for record in results if record.get("delivery_status") in {"REJECTED", "RETRY_PENDING", "FAILED_FINAL"}]
    audit_df = audit_logger.load_logs(limit=2000)
    summary_rows = [
        {"status": status, "count": count}
        for status, count in summarize_delivery(results).items()
    ]

    sent_path = export_dir / "sent_emails.json"
    failed_path = export_dir / "failed_emails.json"
    audit_path = export_dir / "smtp_audit.csv"
    summary_path = export_dir / "delivery_summary.csv"
    escalation_path = export_dir / "escalation_report.csv"

    sent_path.write_text(json.dumps(sent_records, default=str, indent=2), encoding="utf-8")
    failed_path.write_text(json.dumps(failed_records, default=str, indent=2), encoding="utf-8")
    audit_df.to_csv(audit_path, index=False)
    pd.DataFrame(summary_rows).to_csv(summary_path, index=False)

    if analysis_df is not None:
        escalations = analysis_df[analysis_df["stage"] >= 5].copy()
        if not escalations.empty:
            escalations["review_action"] = escalations["invoice_number"].astype(str).map(
                lambda value: escalation_reviews.get(value, {}).get("action", "")
            )
            escalations["review_notes"] = escalations["invoice_number"].astype(str).map(
                lambda value: escalation_reviews.get(value, {}).get("notes", "")
            )
        escalations.to_csv(escalation_path, index=False)
    else:
        pd.DataFrame().to_csv(escalation_path, index=False)

    return {
        "sent_emails.json": sent_path,
        "failed_emails.json": failed_path,
        "smtp_audit.csv": audit_path,
        "delivery_summary.csv": summary_path,
        "escalation_report.csv": escalation_path,
    }


def render_preview_card(record: Dict[str, Any]) -> None:
    st.markdown(
        f"{format_stage_badge(int(record['stage']))} "
        f"{format_status_badge(record['delivery_status'])} "
        f"{format_confidence_badge(record['confidence_label'])}",
        unsafe_allow_html=True,
    )
    st.markdown(
        f"""
        <div class="soft-band">
            <strong>{record['client_name']}</strong><br>
            {record['invoice_number']} | {record['contact_email']} | {format_currency(record['amount_due'])}<br>
            Due {format_due_date(record['due_date'])} | {record['days_overdue']} days overdue | Risk {record['hallucination_risk']}
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown(f"**Subject:** {record['subject']}")
    st.markdown(
        f"""
        <div class="preview-shell">
            <div class="preview-header">Email Preview</div>
            <div class="preview-body">{format_email_preview(record['body'])}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if record.get("validation_issues"):
        st.warning("; ".join(record["validation_issues"]))
    if record.get("response_message"):
        st.caption(record["response_message"])


def approved_records(results: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [record for record in results if record.get("delivery_status") == "APPROVED"]


def retry_records(results: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [record for record in results if record.get("delivery_status") == "RETRY_PENDING"]


def run_send_batch(
    settings: Dict[str, Any],
    audit_logger: AuditLogger,
    batch: Sequence[Dict[str, Any]],
    user_session_id: str,
    retry_mode: bool = False,
) -> Dict[str, int]:
    sender = sender_from_settings(settings)
    queue = prepare_send_queue(batch if not retry_mode else retry_records(batch), settings["max_batch_size"])
    prepared: List[PreparedEmail] = []
    blocked: Dict[str, List[str]] = {}

    duplicates = find_duplicate_payment_links(queue)
    for record in queue:
        issues = validate_delivery_readiness(record)
        if duplicates and record.get("payment_link") in duplicates:
            issues.append("Payment link is duplicated across invoices in this batch.")
        if issues:
            blocked[str(record["invoice_number"])] = sorted(set(issues))
            continue
        prepared.append(
            PreparedEmail(
                invoice_number=str(record["invoice_number"]),
                recipient=str(record["contact_email"]),
                subject=str(record["subject"]),
                plain_body=str(record["body"]),
                html_body=str(record["html_body"]),
                stage=int(record["stage"]),
            )
        )

    if blocked:
        for record in st.session_state["email_results"]:
            invoice = str(record["invoice_number"])
            if invoice in blocked:
                record["delivery_status"] = "REJECTED"
                record["validation_issues"] = blocked[invoice]
                record["response_message"] = "; ".join(blocked[invoice])
                render_generation_log(
                    audit_logger,
                    record,
                    user_session_id=user_session_id,
                    send_status="REJECTED",
                    response_message=record["response_message"],
                )

    if not prepared:
        return {"success": 0, "failed": len(blocked), "retry": 0}

    progress = st.progress(0)
    send_results = sender.send_batch(prepared)
    progress.progress(100)

    success_count = 0
    failed_count = 0
    retry_count = 0

    for send_result in send_results:
        for record in st.session_state["email_results"]:
            if str(record["invoice_number"]) != send_result.invoice_number:
                continue
            record["send_attempts"] = int(record.get("send_attempts", 0)) + 1
            record["last_delivery_mode"] = send_result.delivery_mode
            record["response_message"] = send_result.response_message
            record["last_transport_status"] = send_result.status
            if send_result.ok:
                record["delivery_status"] = send_result.status
                success_count += 1
            else:
                record["manual_retry_count"] = int(record.get("manual_retry_count", 0)) + 1
                if record["manual_retry_count"] < settings["retry_attempts"]:
                    record["delivery_status"] = "RETRY_PENDING"
                    retry_count += 1
                else:
                    record["delivery_status"] = "FAILED_FINAL"
                    failed_count += 1

            audit_logger.log_email_action(
                invoice_number=record["invoice_number"],
                client_name=record["client_name"],
                contact_email=record["contact_email"],
                stage=int(record["stage"]),
                tone=record.get("tone", ""),
                key_message=record.get("key_message", ""),
                cta=record.get("cta", ""),
                escalation_rule_used=record.get("escalation_rule_used", ""),
                email_subject=record.get("subject", ""),
                email_body=record.get("body", ""),
                send_status=send_result.status,
                approval_status=record.get("delivery_status", ""),
                escalation_status="none",
                delivery_mode=send_result.delivery_mode,
                smtp_provider=send_result.provider,
                response_message=send_result.response_message,
                retry_count=send_result.retry_count,
                execution_time_ms=send_result.execution_time_ms,
                validation_result="valid" if record.get("validation_passed") else "invalid",
                cache_hit_or_miss=record.get("cache_hit_or_miss", ""),
                prompt_template_version=record.get("prompt_version", ""),
                llm_model_version=record.get("model_version", ""),
                user_session_id=user_session_id,
            )
            break

    return {"success": success_count, "failed": failed_count + len(blocked), "retry": retry_count}


if hasattr(st, "dialog"):
    @st.dialog("Send Preview")
    def show_send_preview_dialog(settings: Dict[str, Any]) -> None:
        batch = st.session_state.get("preview_batch", [])
        if not batch:
            st.info("No approved emails are queued for preview.")
            return
        st.write(
            f"Mode: {DELIVERY_MODES['DRY_RUN' if settings['dry_run'] else 'LIVE_SMTP']} | "
            f"Recipients: {len(batch)}"
        )
        consent = st.checkbox(
            "I have reviewed this batch and want to continue.",
            key="send_preview_consent",
        )
        for record in batch:
            with st.expander(f"{record['invoice_number']} - {record['client_name']}"):
                st.write(
                    f"Recipient: {record['contact_email']} | Stage {record['stage']} | "
                    f"{record['days_overdue']} days overdue"
                )
                st.write(f"Subject: {record['subject']}")
                st.markdown(format_email_preview(record["body"]), unsafe_allow_html=True)
        col1, col2 = st.columns(2)
        if col1.button(
            "Confirm Live Send" if not settings["dry_run"] else "Confirm Dry Run",
            key="dialog_confirm_send",
        ):
            if consent:
                st.session_state["dispatch_requested"] = True
                st.session_state["preview_batch"] = []
                st.rerun()
            st.warning("Please confirm that the batch has been reviewed.")
        if col2.button("Cancel Send", key="dialog_cancel_send"):
            st.session_state["dispatch_requested"] = False
            st.session_state["preview_batch"] = []
            st.rerun()


def main() -> None:
    st.set_page_config(page_title="AI Finance Credit Follow-Up Agent", layout="wide")
    apply_branding()
    initialize_state()

    app_settings = get_settings()

    if not ensure_login(app_settings):
        st.stop()

    settings = get_sidebar_settings(app_settings)

    st.title("AI Finance Credit Follow-Up Email Agent")
    st.markdown("Enterprise-grade accounts receivable automation with safe AI follow-ups, approval controls, and delivery tracking.")
    render_demo_safety_banner(app_settings, settings)

    page = st.sidebar.radio("Navigation", DASHBOARD_PAGES)

    parser = InvoiceParser()
    stage_engine = StageEngine()
    audit_logger = AuditLogger()
    escalation_agent = EscalationAgent()
    user_session_id = st.session_state["user_session_id"]

    if page == "Upload Center":
        st.subheader("Upload Center")
        col1, col2 = st.columns([2, 1])
        with col1:
            uploaded = st.file_uploader("Upload CSV or Excel", type=["csv", "xlsx", "xls"])
        with col2:
            if st.button("Load sample data"):
                sample_path = Path("sample_data") / "demo_invoices.csv"
                if sample_path.exists():
                    sample_bytes = sample_path.read_bytes()
                    result = parser.parse_bytes(sample_path.name, sample_bytes)
                    st.session_state["raw_df"] = result.data
                    st.session_state["analysis_df"] = stage_engine.apply_to_dataframe(result.data)
                    reset_pipeline_state()
                    st.success("Sample data loaded.")

        if uploaded is not None:
            result = parser.parse_bytes(uploaded.name, uploaded.getvalue())
            if result.errors:
                st.error("\n".join(result.errors))
            if result.warnings:
                st.warning("\n".join(result.warnings))

            st.session_state["raw_df"] = result.data
            st.session_state["analysis_df"] = stage_engine.apply_to_dataframe(result.data)
            reset_pipeline_state()

        if st.session_state["raw_df"] is not None:
            st.markdown("#### Preview")
            st.dataframe(st.session_state["raw_df"], use_container_width=True)

    if page == "Invoice Analysis":
        st.subheader("Invoice Analysis")
        analysis_df = st.session_state.get("analysis_df")
        if analysis_df is None:
            st.info("Upload invoice data to see analysis.")
        else:
            total = len(analysis_df)
            overdue = analysis_df[analysis_df["days_overdue"] > 0]
            escalated = analysis_df[analysis_df["stage"] >= 5]

            col1, col2, col3 = st.columns(3)
            with col1:
                render_metric("Total invoices", str(total))
            with col2:
                render_metric("Overdue invoices", str(len(overdue)))
            with col3:
                render_metric("Escalated", str(len(escalated)))

            stage_counts = analysis_df["stage"].value_counts().sort_index()
            chart_df = pd.DataFrame({"stage": stage_counts.index, "count": stage_counts.values})
            fig = px.bar(chart_df, x="stage", y="count", color="stage", title="Stage Distribution")
            fig.update_layout(height=320, showlegend=False)
            st.plotly_chart(fig, use_container_width=True)

            badge_cols = st.columns(6)
            for idx, stage in enumerate([0, 1, 2, 3, 4, 5]):
                count = int(stage_counts.get(stage, 0))
                with badge_cols[idx]:
                    st.markdown(
                        f"{render_badge(stage)} <span class='metric-title'>{count} invoices</span>",
                        unsafe_allow_html=True,
                    )

            display_df = analysis_df.copy()
            display_df["tone"] = display_df["tone"].fillna("-")
            display_df["key_message"] = display_df["key_message"].fillna("-")
            display_df["cta"] = display_df["cta"].fillna("-")
            display_df["response_deadline"] = display_df["response_deadline"].fillna("-")
            display_df["escalation_rule_used"] = display_df["escalation_rule_used"].fillna("-")
            display_df["amount_due"] = display_df["amount_due"].apply(format_currency)
            display_df["due_date"] = display_df["due_date"].apply(format_due_date)

            st.dataframe(
                display_df[
                    [
                        "invoice_number",
                        "client_name",
                        "amount_due",
                        "due_date",
                        "days_overdue",
                        "stage",
                        "tone",
                        "key_message",
                        "cta",
                        "response_deadline",
                        "escalation_rule_used",
                        "risk_score",
                    ]
                ],
                use_container_width=True,
            )

            with st.expander("Stage metadata"):
                st.json(STAGE_CONFIG)

    if page == "AI Email Preview":
        st.subheader("AI Email Preview")
        analysis_df = st.session_state.get("analysis_df")
        if analysis_df is None:
            st.info("Upload invoice data to generate emails.")
        else:
            overdue = analysis_df[(analysis_df["stage"] > 0) & (analysis_df["stage"] < 5)]
            if overdue.empty:
                st.info("No overdue invoices eligible for email generation.")
            else:
                if st.button("Generate emails"):
                    email_agent = get_email_agent(settings)
                    validation_agent = ValidationAgent()
                    results: List[Dict[str, Any]] = []
                    validation_errors: Dict[str, List[str]] = {}

                    with st.spinner("Generating stage-aware finance emails..."):
                        for _, row in overdue.iterrows():
                            payload = build_prompt_payload(row)
                            result = email_agent.generate_email(int(row["stage"]), payload)
                            if result.error:
                                validation_issues = [result.error]
                                validation_is_valid = False
                            else:
                                validation = validation_agent.validate(
                                    result.subject,
                                    result.body,
                                    payload,
                                    int(row["stage"]),
                                )
                                validation_issues = validation.issues
                                validation_is_valid = validation.is_valid

                            record = build_email_record(
                                row,
                                result=result,
                                validation_is_valid=validation_is_valid,
                                validation_issues=validation_issues,
                                sender_email=settings["smtp_from"],
                            )
                            results.append(record)
                            if record["validation_issues"]:
                                validation_errors[str(row["invoice_number"])] = record["validation_issues"]
                            render_generation_log(
                                audit_logger,
                                record,
                                user_session_id=user_session_id,
                                send_status=record["delivery_status"],
                                response_message="Generated for review." if record["delivery_status"] == "GENERATED" else "; ".join(record["validation_issues"]),
                            )

                        duplicates = find_duplicate_payment_links(results)
                        if duplicates:
                            for record in results:
                                if record["payment_link"] in duplicates:
                                    record["delivery_status"] = "REJECTED"
                                    record["validation_passed"] = False
                                    record["validation_issues"] = sorted(set(record["validation_issues"] + ["Duplicate payment link detected across invoices."]))

                        escalations = analysis_df[analysis_df["stage"] >= 5]
                        for _, row in escalations.iterrows():
                            escalation_record = {
                                "invoice_number": str(row["invoice_number"]),
                                "client_name": str(row["client_name"]),
                                "contact_email": str(row["contact_email"]),
                                "stage": int(row["stage"]),
                                "tone": str(row.get("tone", "")),
                                "key_message": str(row.get("key_message", "")),
                                "cta": str(row.get("cta", "")),
                                "escalation_rule_used": str(row.get("escalation_rule_used", "")),
                                "subject": "",
                                "body": "",
                                "cache_hit_or_miss": "not_applicable",
                                "prompt_version": "stage5",
                                "model_version": "",
                                "delivery_status": "ESCALATED",
                                "validation_passed": False,
                                "validation_issues": ["Human review required."],
                                "amount_due": row.get("amount_due"),
                                "due_date": row.get("due_date"),
                                "days_overdue": row.get("days_overdue"),
                                "payment_link": str(row.get("payment_link", "")),
                                "risk_score": row.get("risk_score", 0.0),
                            }
                            render_generation_log(
                                audit_logger,
                                escalation_record,
                                user_session_id=user_session_id,
                                send_status="ESCALATED",
                                response_message="Invoice routed to human review.",
                            )

                    st.session_state["email_results"] = results
                    st.session_state["validation_errors"] = validation_errors
                    st.success("Email generation complete.")

                results = st.session_state.get("email_results", [])
                if results:
                    review_df = build_review_dataframe(results)
                    edited_df = st.data_editor(
                        review_df,
                        use_container_width=True,
                        hide_index=True,
                        disabled=["invoice_number", "client_name", "stage", "days_overdue", "status", "recipient", "confidence", "quality_score"],
                        column_config={
                            "select": st.column_config.CheckboxColumn("Select"),
                            "quality_score": st.column_config.ProgressColumn("Quality", min_value=0, max_value=100),
                        },
                    )
                    sync_editor_selection(results, edited_df[edited_df["select"]]["invoice_number"].astype(str).tolist())
                    selected = selected_invoice_numbers(results)

                    action_cols = st.columns(5)
                    if action_cols[0].button("Select all generated"):
                        for record in results:
                            record["selected"] = record["delivery_status"] == "GENERATED"
                    if action_cols[1].button("Clear selection"):
                        for record in results:
                            record["selected"] = False
                    if action_cols[2].button("Approve selected"):
                        apply_status_change(results, selected, "APPROVED", audit_logger, user_session_id)
                    if action_cols[3].button("Reject selected"):
                        apply_status_change(results, selected, "REJECTED", audit_logger, user_session_id, note="Rejected during review.")
                    if action_cols[4].button("Reset to generated"):
                        apply_status_change(results, selected, "GENERATED", audit_logger, user_session_id)

                    st.markdown("#### Individual previews")
                    for record in results:
                        header = f"{record['invoice_number']} - {record['client_name']}"
                        with st.expander(header):
                            render_preview_card(record)
                            approve_col, reject_col = st.columns(2)
                            if approve_col.button("Approve", key=f"approve_{record['invoice_number']}"):
                                apply_status_change(results, [record["invoice_number"]], "APPROVED", audit_logger, user_session_id)
                            if reject_col.button("Reject", key=f"reject_{record['invoice_number']}"):
                                apply_status_change(
                                    results,
                                    [record["invoice_number"]],
                                    "REJECTED",
                                    audit_logger,
                                    user_session_id,
                                    note="Rejected during manual review.",
                                )

    if page == "Delivery Center":
        st.subheader("Delivery Center")
        results = st.session_state.get("email_results", [])
        if not results:
            st.info("Generate emails to activate delivery analytics.")
        else:
            render_live_banner(settings, len(approved_records(results)))
            summary = summarize_delivery(results)
            success_statuses = {"DRY_RUN_SUCCESS", "SMTP_SENT"}
            sent_total = sum(summary.get(status, 0) for status in success_statuses)
            retry_total = summary.get("RETRY_PENDING", 0)
            failed_total = summary.get("FAILED_FINAL", 0) + summary.get("REJECTED", 0)
            approved_total = summary.get("APPROVED", 0)

            col1, col2, col3, col4 = st.columns(4)
            with col1:
                render_metric("Approved", str(approved_total))
            with col2:
                render_metric("Delivered / Simulated", str(sent_total))
            with col3:
                render_metric("Retry Queue", str(retry_total))
            with col4:
                render_metric("Failed / Rejected", str(failed_total))

            status_df = pd.DataFrame([{"status": key, "count": value} for key, value in summary.items()])
            if not status_df.empty:
                fig_status = px.bar(status_df, x="status", y="count", color="status", title="Delivery Status Distribution")
                st.plotly_chart(fig_status, use_container_width=True)

            chart_col1, chart_col2 = st.columns(2)
            with chart_col1:
                stage_df = pd.DataFrame(results)
                if not stage_df.empty:
                    fig_stage = px.histogram(stage_df, x="stage", color="delivery_status", title="Stage Distribution by Status")
                    st.plotly_chart(fig_stage, use_container_width=True)
            with chart_col2:
                stage_df = pd.DataFrame(results)
                if not stage_df.empty:
                    fig_overdue = px.histogram(stage_df, x="days_overdue", color="delivery_status", title="Overdue Distribution")
                    st.plotly_chart(fig_overdue, use_container_width=True)

            report_paths = export_delivery_reports(
                results,
                st.session_state.get("analysis_df"),
                audit_logger,
                st.session_state.get("escalation_reviews", {}),
            )
            for label, path in report_paths.items():
                st.caption(f"{label}: {path}")

            display_df = pd.DataFrame(results).copy()
            if not display_df.empty:
                display_df["amount_due"] = display_df["amount_due"].apply(format_currency)
                display_df["due_date"] = display_df["due_date"].apply(format_due_date)
                st.dataframe(
                    display_df[
                        [
                            "invoice_number",
                            "client_name",
                            "contact_email",
                            "stage",
                            "days_overdue",
                            "delivery_status",
                            "confidence_label",
                            "quality_score",
                            "manual_retry_count",
                            "response_message",
                        ]
                    ],
                    use_container_width=True,
                )

    if page == "Sending Center":
        st.subheader("Sending Center")
        results = st.session_state.get("email_results", [])
        if not results:
            st.info("Generate and approve emails before sending.")
        else:
            approved = approved_records(results)
            retry_queue = retry_records(results)
            render_live_banner(settings, len(approved))

            col1, col2, col3 = st.columns(3)
            with col1:
                render_metric("Approved queue", str(len(approved)))
            with col2:
                render_metric("Retry queue", str(len(retry_queue)))
            with col3:
                mode_label = DELIVERY_MODES["DRY_RUN" if settings["dry_run"] else "LIVE_SMTP"]
                render_metric("Active mode", mode_label)

            test_cols = st.columns([1, 3])
            with test_cols[0]:
                if st.button("Test SMTP Connection"):
                    st.session_state["smtp_test_result"] = sender_from_settings(settings).test_connection()
            diagnostics = st.session_state.get("smtp_test_result")
            with test_cols[1]:
                if isinstance(diagnostics, SmtpDiagnostics):
                    if diagnostics.success:
                        st.success(diagnostics.message)
                    else:
                        st.error(diagnostics.message)
                    st.caption(f"Provider: {diagnostics.provider} | TLS: {'Enabled' if diagnostics.tls_enabled else 'Disabled'}")

            st.markdown("#### Send confirmation summary")
            escalation_count = int((st.session_state.get("analysis_df")["stage"] >= 5).sum()) if st.session_state.get("analysis_df") is not None else 0
            st.markdown(
                f"""
                <div class="soft-band">
                    Recipient count: {len(approved)}<br>
                    Invoice count: {len(approved)}<br>
                    Send mode: {mode_label}<br>
                    Escalation warnings: {escalation_count}<br>
                    Approval summary: {len(approved)} approved / {len(retry_queue)} in retry queue
                </div>
                """,
                unsafe_allow_html=True,
            )

            preview_col, cancel_col, retry_col = st.columns(3)
            if preview_col.button("Open Send Preview", key="open_send_preview", disabled=not approved):
                st.session_state["preview_batch"] = approved
            if cancel_col.button("Cancel Send", key="page_cancel_send"):
                st.session_state["dispatch_requested"] = False
                st.session_state["preview_batch"] = []
                st.info("Send operation cancelled.")
            if retry_col.button("Retry Pending", key="retry_pending_queue", disabled=not retry_queue):
                for record in results:
                    if record["delivery_status"] == "RETRY_PENDING":
                        record["delivery_status"] = "APPROVED"
                st.success("Retry queue moved back to approved for resend.")

            if st.session_state.get("preview_batch") and hasattr(st, "dialog"):
                show_send_preview_dialog(settings)

            if st.session_state.get("dispatch_requested"):
                st.session_state["dispatch_requested"] = False
                with st.spinner("Dispatching approved emails..."):
                    metrics = run_send_batch(
                        settings=settings,
                        audit_logger=audit_logger,
                        batch=results,
                        user_session_id=user_session_id,
                    )
                st.success(
                    f"Delivery completed. Success: {metrics['success']} | Retry queued: {metrics['retry']} | Failed: {metrics['failed']}"
                )

            if approved:
                for record in approved:
                    with st.expander(f"{record['invoice_number']} - {record['client_name']}"):
                        st.write(
                            f"Recipient: {record['contact_email']} | "
                            f"Stage {record['stage']} | "
                            f"Mode {mode_label}"
                        )
                        st.write(f"Subject: {record['subject']}")
                        st.markdown(format_email_preview(record["body"]), unsafe_allow_html=True)
            else:
                st.info("No approved emails are queued for sending.")

    if page == "Audit Logs":
        st.subheader("Audit Logs")
        logs_df = audit_logger.load_logs(limit=2000)
        if logs_df.empty:
            st.info("No logs recorded yet.")
        else:
            filter_cols = st.columns(5)
            search = filter_cols[0].text_input("Recipient / invoice", value="")
            stage_filter = filter_cols[1].selectbox("Stage", ["All"] + sorted(logs_df["stage"].dropna().astype(str).unique().tolist()))
            status_filter = filter_cols[2].selectbox("Status", ["All"] + sorted(logs_df["send_status"].dropna().astype(str).unique().tolist()))
            mode_filter = filter_cols[3].selectbox("Delivery mode", ["All"] + sorted(logs_df["delivery_mode"].dropna().astype(str).unique().tolist()))
            date_filter = filter_cols[4].text_input("From date", value="", placeholder="YYYY-MM-DD")

            filtered_df = logs_df.copy()
            if search:
                filtered_df = filtered_df[
                    filtered_df["invoice_number"].astype(str).str.contains(search, case=False, na=False)
                    | filtered_df["client_name"].astype(str).str.contains(search, case=False, na=False)
                    | filtered_df["recipient"].astype(str).str.contains(search, case=False, na=False)
                ]
            if stage_filter != "All":
                filtered_df = filtered_df[filtered_df["stage"].astype(str) == stage_filter]
            if status_filter != "All":
                filtered_df = filtered_df[filtered_df["send_status"].astype(str) == status_filter]
            if mode_filter != "All":
                filtered_df = filtered_df[filtered_df["delivery_mode"].astype(str) == mode_filter]
            if date_filter:
                parsed_date = pd.to_datetime(date_filter, errors="coerce")
                if pd.notna(parsed_date):
                    filtered_df = filtered_df[pd.to_datetime(filtered_df["timestamp"]).dt.date >= parsed_date.date()]

            st.dataframe(filtered_df, use_container_width=True)
            st.download_button(
                "Download audit CSV",
                filtered_df.to_csv(index=False).encode("utf-8"),
                file_name="audit_logs.csv",
                mime="text/csv",
            )

    if page == "Escalation Dashboard":
        st.subheader("Escalation Dashboard")
        analysis_df = st.session_state.get("analysis_df")
        if analysis_df is None:
            st.info("Upload invoice data to view escalations.")
        else:
            escalations = escalation_agent.filter_escalations(analysis_df)
            if escalations.empty:
                st.info("No invoices require human review.")
            else:
                st.dataframe(escalations, use_container_width=True)
                st.markdown("#### Human review panel")
                reviews = st.session_state.get("escalation_reviews", {})
                for _, row in escalations.iterrows():
                    invoice_number = str(row["invoice_number"])
                    review = reviews.setdefault(invoice_number, {"notes": "", "action": "Pending"})
                    with st.expander(f"{invoice_number} - {row['client_name']}"):
                        st.markdown(
                            f"""
                            {format_stage_badge(int(row['stage']))}
                            <strong>Severity:</strong> {row['days_overdue']} days overdue<br>
                            <strong>Escalation reason:</strong> {row['escalation_rule_used']}<br>
                            <strong>AI recommendation:</strong> Manual finance review with payment confirmation outreach.<br>
                            <strong>Amount due:</strong> {format_currency(row['amount_due'])}
                            """,
                            unsafe_allow_html=True,
                        )
                        notes = st.text_area(
                            "Manual notes",
                            value=review.get("notes", ""),
                            key=f"notes_{invoice_number}",
                        )
                        review["notes"] = notes
                        action_cols = st.columns(3)
                        review_logged = False
                        if action_cols[0].button("Mark Reviewed", key=f"reviewed_{invoice_number}"):
                            review["action"] = "Reviewed"
                            review_logged = True
                        if action_cols[1].button("Assign to Finance Team", key=f"finance_{invoice_number}"):
                            review["action"] = "Assigned to Finance Team"
                            review_logged = True
                        if action_cols[2].button("Escalate to Legal", key=f"legal_{invoice_number}"):
                            review["action"] = "Escalate to Legal"
                            review_logged = True

                        if review.get("action") != "Pending":
                            st.success(f"Current action: {review['action']}")
                        if review_logged:
                            audit_logger.log_email_action(
                                invoice_number=invoice_number,
                                client_name=str(row["client_name"]),
                                contact_email=str(row["contact_email"]),
                                stage=int(row["stage"]),
                                tone=str(row.get("tone", "")),
                                key_message=str(row.get("key_message", "")),
                                cta=str(row.get("cta", "")),
                                escalation_rule_used=str(row.get("escalation_rule_used", "")),
                                email_subject="",
                                email_body="",
                                send_status="ESCALATED",
                                approval_status=review["action"],
                                escalation_status="manual_review",
                                delivery_mode="HUMAN_REVIEW",
                                smtp_provider="",
                                response_message=notes or review["action"],
                                retry_count=0,
                                execution_time_ms=0,
                                validation_result="manual_review",
                                cache_hit_or_miss="not_applicable",
                                prompt_template_version="stage5",
                                llm_model_version="",
                                user_session_id=user_session_id,
                            )

                export_path = Path("exports") / "escalation_report.csv"
                if st.button("Export escalation report"):
                    escalation_export = escalations.copy()
                    escalation_export["review_action"] = escalation_export["invoice_number"].astype(str).map(
                        lambda value: reviews.get(value, {}).get("action", "")
                    )
                    escalation_export["review_notes"] = escalation_export["invoice_number"].astype(str).map(
                        lambda value: reviews.get(value, {}).get("notes", "")
                    )
                    export_path.parent.mkdir(parents=True, exist_ok=True)
                    escalation_export.to_csv(export_path, index=False)
                    st.success(f"Exported to {export_path}")


if __name__ == "__main__":
    main()
