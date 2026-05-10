# AI Finance Credit Follow-Up Email Agent

AI-powered finance collections workflow built as a production-style Streamlit application. The platform ingests invoice files, calculates overdue stages, generates stage-aware follow-up emails with LLMs, validates drafts for hallucinations and policy violations, routes high-risk invoices to human review, and supports approval-gated SMTP delivery with full audit logging.

## Project Overview

This project is designed as a production-style prototype for accounts receivable automation rather than a one-off demo. It keeps the workflow visible and evaluator-friendly:

- invoices are uploaded through the UI
- overdue logic is deterministic and inspectable
- AI generation is stage-aware and validated
- no email is sent without approval
- dry-run mode is the default
- escalated invoices are blocked from auto-send
- every important action is written to SQLite and JSONL logs

## Dashboard Preview

![Dashboard](docs/screenshots/dashboard.png)

## Problem Statement

Accounts receivable teams often rely on manual reminder workflows, inconsistent escalation handling, spreadsheet-based tracking, and repetitive communication processes.

This project explores how AI-assisted workflow automation can improve:

- communication consistency
- operational visibility
- auditability
- escalation handling
- delivery safety
- workflow efficiency

while preserving human review for high-risk collections activity.

## Quick Start

```bash
git clone <your-repo-url>
cd <your-project-folder>

python -m venv .venv

# Windows
.venv\Scripts\activate

# Linux/macOS
source .venv/bin/activate

pip install -r requirements.txt

streamlit run app.py
```

## Features

| Area                | Current capability                                                                 |
| ------------------- | ---------------------------------------------------------------------------------- |
| Data ingestion      | CSV and Excel upload, schema normalization, duplicate detection                    |
| Collections logic   | Stage 1-5 overdue routing, risk score, typed escalation metadata                   |
| AI generation       | Gemini, OpenAI, and Groq support via LangChain                                     |
| Prompt controls     | Stage-specific prompt files with CTA and escalation consistency                    |
| Validation          | Pydantic schemas, content validation, hallucination checks, payment-link checks    |
| Approval workflow   | Bulk select, approve, reject, preview before dispatch                              |
| SMTP delivery       | Dry-run by default, live SMTP with TLS, retries, batch limits, throttle, whitelist |
| Escalation handling | Human review panel, manual notes, finance/legal routing actions                    |
| Observability       | LangChain cache, optional LangSmith tracing, SQLite logs, JSONL audit trail        |
| Reporting           | Delivery Center metrics, audit filtering, downloadable CSV and JSON artifacts      |

## Architecture Summary

The app preserves a modular pipeline instead of hiding business logic inside the UI:

- [app.py](app.py): Streamlit orchestration, dashboard pages, approval and delivery workflow
- [core/parser.py](core/parser.py): invoice ingestion and schema normalization via `InvoiceModel`
- [core/stage_engine.py](core/stage_engine.py): overdue computation, stage mapping, returns typed `EscalationMetadata`
- [core/delivery_workflow.py](core/delivery_workflow.py): status transitions and delivery queue helpers
- [core/smtp_sender.py](core/smtp_sender.py): SMTP test and delivery service with retries and throttle
- [core/security.py](core/security.py): input sanitization, credential checks, and sender-domain validation
- [core/cache.py](core/cache.py): LangChain SQLite caching initialised at app startup
- [agents/email_agent.py](agents/email_agent.py): LLM prompt execution and structured output parsing
- [agents/validation_agent.py](agents/validation_agent.py): output validation and hallucination guardrails
- [agents/audit_agent.py](agents/audit_agent.py): SQLite and JSONL audit logging; validates records via `EmailLogModel`
- [agents/escalation_agent.py](agents/escalation_agent.py): stage 5 routing; converts DataFrame rows to typed `EscalationMetadata`

### Domain Models

All domain types are Pydantic v2 models defined in [models/](models/):

| Model                  | File                                          | Purpose                                                        |
| ---------------------- | --------------------------------------------- | -------------------------------------------------------------- |
| `InvoiceModel`       | [models/invoice.py](models/invoice.py)           | Invoice row schema with field-level validation                 |
| `EscalationMetadata` | [models/escalation.py](models/escalation.py)     | Typed per-stage escalation config (stage, tone, cta, rule)     |
| `EmailLogModel`      | [models/email_log.py](models/email_log.py)       | Audit record schema; enforces log integrity before persistence |
| `LLMResponseModel`   | [models/llm_response.py](models/llm_response.py) | Structured LLM output with hallucination tracking fields       |

All four models are re-exported from `models/__init__.py` for clean cross-module imports.

## AI Workflow

1. Upload invoice data in `Upload Center`.
2. Normalize and validate rows against `InvoiceModel`.
3. Compute overdue days, stage, tone, CTA, and escalation rule; attach typed `EscalationMetadata`.
4. Build stage-specific prompt payloads.
5. Generate structured email drafts through LangChain.
6. Validate generated subject/body against invoice facts and policy rules.
7. Surface draft confidence, validation issues, and review actions in the UI.

## SMTP Workflow

1. Generate drafts in `AI Email Preview`.
2. Approve selected drafts.
3. Test SMTP connectivity in `Sending Center`.
4. Open the send preview modal.
5. Confirm dispatch in either `Dry Run` or `Live SMTP` mode.
6. Track outcomes in `Delivery Center` and `Audit Logs`.

Live SMTP remains optional. Public and evaluator demos should stay in dry-run unless a deliberate SMTP test is being performed.

## Escalation Logic

| Stage | Days overdue | Tone             | Behaviour                                        |
| ----- | ------------ | ---------------- | ------------------------------------------------ |
| 1     | 1-7 days     | Warm & Friendly  | Gentle reminder, assume oversight                |
| 2     | 8-14 days    | Polite but Firm  | Follow-up, request payment confirmation          |
| 3     | 15-21 days   | Formal & Serious | Escalating concern; 48-hour response expectation |
| 4     | 22-29 days   | Urgent & Direct  | Final notice before manual escalation            |
| 5     | 30+ days     | —               | No automated email; routed to human review       |

Stage 5 invoices appear in the `Escalation Dashboard`, where reviewers can add notes and mark items as reviewed, assigned to finance, or escalated to legal. `EscalationMetadata` carries the stage config as a typed Pydantic model through the full pipeline.

## Technical Stack & Decision Log

### LLM Choice

Primary model:

- Provider: Google / Gemini via `langchain-google-genai`
- Default model: `gemini-3.1-flash-lite`
- Why it was chosen:
  - free API access during development
  - fast inference suitable for batch finance-email workflows
  - solid structured-output behavior for short business emails
  - clean LangChain integration already supported by the local stack

Fallback and optional providers:

- OpenAI: `gpt-4o-mini`
- Groq: `llama3-70b-8192`

Why not rely on OpenAI alone:

- The project brief benefits from provider flexibility
- Gemini is a strong cost/performance default for short structured drafts
- Keeping OpenAI optional improves portability without making it the cost baseline

Fallback strategy:

- The app exposes provider selection in the sidebar
- Groq exists as a practical fallback for fast generation if Gemini is unavailable or quota-limited

### Agent Framework

- LangChain version: `0.2.17`
- Supporting packages:
  - `langchain-community==0.2.12`
  - `langchain-google-genai==1.0.8`
  - `langchain-openai==0.1.22`
  - `langchain-groq==0.1.9`

Why LangChain was used:

- structured prompt templating
- output parsing
- provider abstraction
- built-in SQLite cache integration
- modular orchestration that fits the project's staged workflow

Workflow architecture decisions:

- parsing, stage computation, generation, validation, SMTP, and logging are separate modules
- the approval layer sits between generation and dispatch
- the escalation layer branches stage 5 invoices out of the automated send path
- the audit system records generation, approval, retry, and delivery events in a consistent schema validated by `EmailLogModel`

### Prompt Design

Prompt architecture:

- stage-specific system prompts in `prompts/`
- structured output with `subject` and `body`
- strict CTA reuse from input payload
- payment-link reuse from input payload
- deterministic stage messaging from `core/stage_engine.py`

Why structured prompts were used:

- business emails need repeatable tone and consistent invoice facts
- structured fields make it easier to validate hallucinations
- stage-by-stage prompts are simpler to reason about than one overloaded universal prompt

Why Pydantic validation was added:

- invoice rows must be schema-valid before prompting
- structured LLM outputs need explicit shape guarantees
- logs and audit records are validated through `EmailLogModel` before persistence

How hallucinations were reduced:

- prompt payload is limited to required fields
- prompt injection markers are sanitized in `core/security.py`
- output is parsed into structured fields
- CTA and payment-link consistency are checked after generation
- amount, invoice number, due date, and overdue-day references are validated before approval

### Security Decisions

Key safety choices:

- dry-run mode is the default
- no automatic send after upload or generation
- approval is required before dispatch
- optional password gate protects shared demos
- recipient whitelist is available for evaluator-safe live tests
- sender-domain validation protects the SMTP path
- batch size and throttle controls reduce accidental blast radius
- audit logs mask email addresses and avoid storing SMTP secrets

## Prompt Design Strategy

Prompt strategy is documented in [docs/prompts.md](docs/prompts.md), including the iteration journey from early tone drift and CTA inconsistency to the final structured prompt approach.

## Security Mitigations

Security coverage is documented in [docs/security.md](docs/security.md). Highlights:

- prompt injection sanitization and structured parsing
- PII masking in audit logs
- placeholder-only `.env.example`
- approval workflow and human review for high-risk cases
- SMTP TLS, sender-domain restrictions, and Gmail App Password guidance
- public demo safety mode through dry-run default and access-gate guidance

## Testing & Validation

Current automated test status: **52 tests passing across 8 test files**

| Test file                          | Area covered                                                            |
| ---------------------------------- | ----------------------------------------------------------------------- |
| `tests/test_parser.py`           | CSV/Excel ingestion and schema normalization                            |
| `tests/test_stage_engine.py`     | Stage boundaries and overdue calculation                                |
| `tests/test_validation.py`       | Email content validation rules                                          |
| `tests/test_smtp_sender.py`      | SMTP dry-run, live-send safeguards, retries                             |
| `tests/test_email_generation.py` | Hallucination checks and amount formatting                              |
| `tests/test_escalation_model.py` | `EscalationMetadata` model validation and `StageEngine` integration |
| `tests/test_email_log_model.py`  | `EmailLogModel` field coercion, defaults, and rejection cases         |
| `tests/test_import_integrity.py` | Import health, package exports, and deleted-module assertion            |

Run the full suite with:

```bash
pytest
```

Or run a single file:

```bash
pytest tests/test_import_integrity.py -v
```

## Audit & Observability

Observability was included because AI workflow debugging is difficult without traceability:

- LangChain SQLite cache reduces repeated prompt cost
- optional LangSmith environment variables support prompt tracing
- SQLite audit logging supports filtering and reporting
- JSONL logs provide append-only audit history
- delivery status fields track approval, retries, failures, and final outcomes
- Delivery Center charts make send health visible for demos and debugging

## Storage Layout

| Path                              | Contents                                  |
| --------------------------------- | ----------------------------------------- |
| `database/logs.db`              | Structured audit log (SQLite)             |
| `database/langchain_cache.db`   | LLM response cache (SQLite)               |
| `logs/*.jsonl`                  | Append-only JSONL audit trail             |
| `sample_data/demo_invoices.csv` | 5-row synthetic invoice dataset for demos |

## Setup Instructions

1. Create and activate a virtual environment.
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Copy the template:
   ```bash
   copy .env.example .env
   ```
4. Add API keys and, if desired, SMTP credentials.
5. Launch the app:
   ```bash
   streamlit run app.py
   ```

## Environment Variables

| Variable                                                                      | Purpose                                         |
| ----------------------------------------------------------------------------- | ----------------------------------------------- |
| `GEMINI_API_KEY` / `GOOGLE_API_KEY`                                       | Gemini access                                   |
| `OPENAI_API_KEY`                                                            | Optional OpenAI provider                        |
| `GROQ_API_KEY`                                                              | Optional Groq fallback                          |
| `DEFAULT_LLM_PROVIDER`                                                      | Default provider in the sidebar                 |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | SMTP configuration                              |
| `ALLOWED_SENDER_DOMAIN`                                                     | Restrict live send to an approved sender domain |
| `SMTP_TIMEOUT_SECONDS`                                                      | SMTP timeout                                    |
| `SMTP_RETRY_ATTEMPTS`                                                       | Retry count                                     |
| `SMTP_THROTTLE_SECONDS`                                                     | Delay between batch sends                       |
| `SMTP_MAX_BATCH_SIZE`                                                       | Bulk send protection                            |
| `SMTP_RECIPIENT_WHITELIST`                                                  | Optional evaluator-safe recipient restriction   |
| `APP_USERNAME`, `APP_PASSWORD`                                            | Optional lightweight access gate                |
| `LANGCHAIN_TRACING_V2`, `LANGCHAIN_API_KEY`, `LANGCHAIN_PROJECT`        | Optional LangSmith tracing                      |

## Public Demo Safety Mode

Recommended public deployment settings:

- keep `Dry run mode` enabled by default
- configure `APP_USERNAME` and `APP_PASSWORD`
- leave live SMTP disabled for public demos
- use a recipient whitelist for any supervised live tests
- keep batch size low and throttle enabled

The app also surfaces demo-safety banners when:

- the password gate is not configured
- dry-run is active
- live SMTP is enabled without a whitelist

## Demo Workflow

An evaluator should be able to complete the end-to-end flow without touching internal code:

1. Clone the repository.
2. Install dependencies.
3. Add LLM keys to `.env`.
4. Start Streamlit.
5. Use the **Load sample data** button in `Upload Center`, or load `sample_data/demo_invoices.csv` directly.
6. Review `Invoice Analysis`.
7. Generate drafts in `AI Email Preview`.
8. Approve a subset of emails.
9. Simulate SMTP sending in dry-run mode.
10. Review `Delivery Center`, `Audit Logs`, and sample exports.

## Sample Outputs And ScreenShots

Submission-ready sample artifacts are included in [sample_outputs/](sample_outputs/):

- `sample_email_log.json`
- `sample_delivery_report.csv`
- `sample_escalation_report.csv`
- `sample_generated_email.html`
- `sample_generated_email.txt`

These are sanitized and use realistic but synthetic finance data.

Fully working project's UI and working screenshots are included in [docs/screenshots/](docs/screenshots/).

## Future Improvements

- **Background scheduling** — A job scheduler (e.g. APScheduler or Celery beat) could drive nightly batch runs, automatic follow-up retries, or SLA breach alerts without requiring a user to be in the Streamlit UI. This was scoped out of the current implementation because all processing is intentionally request-driven and human-approved, but the `core/stage_engine.py` + `core/smtp_sender.py` pipeline is already structured to support it.
- Role-based reviewer permissions for the Escalation Dashboard
- Richer approval comments and reviewer identity tracking in audit logs
- SMTP health history over time (delivery success rate charts)
- PDF delivery summaries for finance managers
- More explicit prompt-evaluation metrics and side-by-side prompt experiments
- Webhook or API endpoint to receive invoice data without the file-upload UI

## Documentation

- [Architecture](docs/architecture.md)
- [Security](docs/security.md)
- [Prompts](docs/prompts.md)
- [Setup Guide](docs/setup.md)
- [Deployment Guide](docs/deployment.md)
- [Troubleshooting](docs/troubleshooting.md)
