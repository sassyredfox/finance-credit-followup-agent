# Security Mitigations

This project uses lightweight but deliberate safeguards appropriate for an internship-scale AI workflow platform. The goal is not to simulate enterprise IAM or cloud security infrastructure, but to demonstrate that risky workflow automation can still be built with clear protective layers.

## Delivery Safety Defaults

- Dry-run mode is the default operating mode.
- No invoice is sent immediately after upload or generation.
- Live SMTP requires manual approval plus an explicit confirmation step.
- Stage 5 invoices are excluded from automated delivery and routed to human review.

## Prompt Injection

Mitigations:

- input sanitization strips control characters and prompt-injection markers
- prompts are built from a fixed structured payload instead of raw free-form user text
- LangChain structured output parsing constrains the response shape
- Pydantic schemas and post-generation validation catch malformed outputs

Why it matters:
- invoice notes or uploaded fields should not be able to override the prompt contract
- finance operators need reviewable, deterministic drafts rather than prompt-sensitive free-form output

## Data Privacy / PII

Mitigations:

- recipient emails are masked in audit logs
- logs avoid storing SMTP passwords or full raw credential material
- only invoice-safe fields are sent to the model
- sample data and sample output assets use synthetic finance records

Local processing posture:
- the Streamlit app runs locally by default
- SQLite and JSONL logs remain on the local filesystem
- this reduces accidental external exposure for internship demos

## API Key Exposure

Mitigations:

- secrets are loaded from `.env` via `python-dotenv`
- `.env.example` contains placeholders only
- `.gitignore` excludes `.env`
- no hardcoded API keys or SMTP credentials are required in source files

Repository hygiene:
- database files, logs, and exports are ignored in `.gitignore`
- sample assets are stored separately in `sample_outputs/`

## Hallucination Risk

Mitigations:

- Pydantic validation for invoice records and structured LLM outputs
- stage-specific prompts with explicit CTA and escalation guidance
- validation checks for invoice number, amount, due date, CTA, and payment link
- quality score and confidence indicators in the review UI
- approval workflow before any SMTP dispatch
- human review panel for escalated accounts

Why approval is part of the hallucination strategy:
- an AI draft can be syntactically valid but still operationally inappropriate
- the approval layer gives a finance operator a final checkpoint before delivery

## Unauthorized Access

Lightweight protections implemented:

- optional username/password gate through `APP_USERNAME` and `APP_PASSWORD`
- session validation through Streamlit session state after sign-in
- send approval workflow blocks unaudited one-click dispatch
- batch-size limits reduce misuse of the SMTP workflow
- throttle controls reduce rapid-fire bulk sending

Demo protections:
- the app warns when the access gate is not configured
- public demos should stay in dry-run mode
- live SMTP without a whitelist triggers a safety notice

## Email Spoofing

Mitigations:

- verified sender-domain check through `ALLOWED_SENDER_DOMAIN`
- Gmail App Password support for legitimate mailbox authentication
- TLS encryption with `STARTTLS`
- dry-run default to avoid accidental public-email dispatch

Domain-authentication concepts:

- SPF: authorizes sending servers for the domain
- DKIM: signs outgoing messages to verify integrity
- DMARC: tells receivers how to handle unauthenticated mail

These are deployment-layer controls rather than app-layer controls, but they matter for any real finance-email workflow.

## SMTP Credential Protection

- SMTP credentials are loaded from environment variables only
- the UI never prints the stored SMTP password
- audit records store SMTP provider and response messages, not secrets
- safe error messages are shown instead of raw stack traces

## TLS Encryption

- live SMTP uses Python's default SSL context with `STARTTLS`
- the SMTP test action verifies connection, TLS handshake, and login
- timeout settings prevent hung sessions
- retry settings give controlled recovery from transient failures

## Sender Verification and Whitelist Protection

- `ALLOWED_SENDER_DOMAIN` restricts the sender address for live dispatch
- recipient whitelisting can limit live sends to known evaluator-safe addresses
- malformed sender or recipient addresses are rejected before SMTP send attempts

## Rate Limiting and Batch Controls

Implemented controls:

- configurable maximum emails per batch
- configurable throttle between sends
- retry count limits
- retry queue instead of unbounded resend loops

Why this matters:
- prevents accidental spam-like behavior
- reduces the blast radius of misconfiguration
- demonstrates operational discipline in a portfolio workflow

## Audit Integrity

- SQLite provides structured audit storage
- JSONL provides append-only audit history
- audit records include event IDs, delivery mode, approval state, retry count, and validation result
- masked recipient values allow traceability without exposing full addresses

## Public Demo Safety Mode

Recommended public deployment posture:

- keep dry-run enabled by default
- configure `APP_USERNAME` and `APP_PASSWORD`
- disable live SMTP unless explicitly testing with supervision
- use a recipient whitelist for any public evaluator exercise
- keep batch size small and throttle enabled

This project is intentionally designed so a public evaluator can complete the entire workflow without ever needing real email delivery.

## Gmail App Password Setup

1. Enable 2-Step Verification on the Gmail account.
2. Create a Google App Password for Mail.
3. Configure:
   - `SMTP_HOST=smtp.gmail.com`
   - `SMTP_PORT=587`
   - `SMTP_USER=<gmail address>`
   - `SMTP_FROM=<approved sender address>`
   - `SMTP_PASSWORD=<app password>`
4. Start with a recipient whitelist and a single approved invoice.

## Safe Testing Guidance

- keep `Dry run mode` enabled for normal demos
- use live SMTP only after a successful SMTP connection test
- whitelist your own email address for first-pass validation
- send one approved invoice before sending a larger batch
- review `Delivery Center` and `Audit Logs` after every test
