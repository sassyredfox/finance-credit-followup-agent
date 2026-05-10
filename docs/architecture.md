# Architecture

## Overview
The platform follows a modular, production-style architecture with clear service boundaries between ingestion, stage calculation, LLM generation, validation, and auditing. Each module exposes a narrow, typed interface to keep dependencies clean and make the system easy to extend.

## Diagrams
![System architecture](diagrams/system_architecture.png)
![Agent flow](diagrams/agent_flow.png)
![Escalation pipeline](diagrams/escalation_pipeline.png)

## Core Modules
- `core/parser.py`: CSV/Excel ingestion, schema normalization, and validation hooks
- `core/stage_engine.py`: Overdue calculation and typed escalation metadata via `EscalationMetadata`
- `core/cache.py`: LangChain SQLite caching during app startup
- `core/smtp_sender.py`: Dry-run and SMTP delivery with retries
- `core/security.py`: Input sanitization, credential checks, and sender domain validation

## Agent Modules
- `agents/email_agent.py`: LLM generation with structured output enforcement
- `agents/validation_agent.py`: Policy validation and hallucination checks
- `agents/audit_agent.py`: SQLite + JSONL logging with masked PII; validates records through `EmailLogModel`
- `agents/escalation_agent.py`: Stage 5 routing for manual review; converts DataFrame rows to typed `EscalationMetadata`

## Models
All domain types are defined as Pydantic models for consistent validation and serialization:

- `models/invoice.py` — `InvoiceModel`: invoice schema with field-level validation
- `models/escalation.py` — `EscalationMetadata`: typed escalation stage config (stage, tone, cta, rule)
- `models/email_log.py` — `EmailLogModel`: audit record schema; enforces log integrity before persistence
- `models/llm_response.py` — `LLMResponseModel`: structured LLM output with hallucination tracking fields

## Utility + Configuration
- `utils/`: shared helpers for dates, formatting, masking, validation, and logging
- `config/`: environment settings (`AppSettings`) and LLM provider defaults (`LLMConfig`)

## Data Flow
1. Upload invoice data in the Streamlit UI
2. Parser normalizes columns and validates schema via `InvoiceModel`
3. Stage engine attaches typed escalation metadata (`EscalationMetadata`) and risk scoring
4. Email agent builds prompt payloads and generates email drafts
5. Validation agent enforces policy and rejects violations
6. SMTP sender dispatches or simulates delivery
7. Audit logger validates records through `EmailLogModel` and writes to SQLite and JSONL
8. Escalation agent flags and routes stage 5 invoices for human review

## Storage
- `database/logs.db`: structured audit log storage
- `logs/*.jsonl`: append-only audit trail
- `database/langchain_cache.db`: LLM caching for cost control

## Extensibility
- New providers or token limits can be added in `config/llm_config.py`
- Alternate validation rules live in `utils/validators.py`
- Stage escalation logic and thresholds are centralized in `core/stage_engine.py`
- Additional dashboards can reuse `utils/formatting.py` and `config/constants.py`
