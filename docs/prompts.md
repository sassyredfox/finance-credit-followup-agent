# Prompt Engineering

## Prompt Files

- `prompts/stage1.txt`
- `prompts/stage2.txt`
- `prompts/stage3.txt`
- `prompts/stage4.txt`

Each prompt defines required tone, escalation posture, CTA handling, and prohibited language for its overdue stage.

## Final Prompt Architecture

The final design uses:

- stage-specific system prompts rather than one generic prompt
- structured output with `subject` and `body`
- a fixed input contract containing only invoice-safe fields
- post-generation validation for CTA, payment link, and hallucination checks

Why this architecture was chosen:

- collections emails have predictable business states
- stage-aware prompts are easier to validate than a single broad prompt
- structured outputs make it possible to reject malformed or risky drafts before approval

## Input Contract

Every prompt receives structured data:

```json
{
  "client_name": "...",
  "invoice_number": "...",
  "amount_due": "...",
  "due_date": "...",
  "days_overdue": "...",
  "tone": "...",
  "key_message": "...",
  "cta": "...",
  "response_deadline": "...",
  "payment_link": "..."
}
```

## Output Requirements

The LLM must return JSON with:

- `subject`
- `body`

The response is then checked for:

- required invoice fields
- exact CTA inclusion
- exact payment-link inclusion
- stage-specific tone and urgency
- unsupported legal or penalty language
- suspicious amount mismatches

## Prompt Iteration Journey

### Prompt v1

Early approach:
- single generic reminder prompt
- minimal formatting guidance
- free-form output

Problems observed:
- tone drift between polite and overly aggressive language
- missing CTA phrases
- inconsistent escalation wording
- verbose email bodies with weak structure

Example before prompt:

```text
Write a professional overdue invoice email using the invoice details.
```

Example before output issue:
- invoice facts were usually present
- CTA was often paraphrased
- urgency language was inconsistent from one run to another

### Prompt v2

Improvement:
- introduced stage-specific prompts
- added tone and escalation rules
- explicitly required the CTA

Problems still observed:
- outputs were cleaner but still free-form
- some drafts omitted exact payment-link text
- formatting varied too much for production-style review
- structured validation remained difficult

Example improved prompt idea:

```text
Write a polite but firm follow-up email for a stage 2 overdue invoice.
Use the CTA provided.
Do not use legal threats.
```

### Prompt v3

Improvement:
- adopted structured output requirements for `subject` and `body`
- added stronger restrictions on invention and unsupported promises
- made payment-link reuse explicit

Problems still observed:
- occasional amount formatting mismatches
- occasional missing stage-specific urgency phrases
- still needed a deterministic validation pass after generation

Example before/after output improvement:

Before:

```text
Hello, your invoice is overdue. Please clear it quickly.
```

After:

```json
{
  "subject": "Payment Follow-Up Required - Invoice INV-2002",
  "body": "Dear Harborline Freight,\n\nInvoice INV-2002 is overdue..."
}
```

### Final Prompt Design

Final design changes:

- stage-specific prompt files for stage 1-4
- LangChain structured output parsing
- deterministic CTA and payment-link enforcement
- prompt-injection sanitization on payload fields
- validation layer integrated after generation
- escalation consistency driven by the stage engine

Resulting benefits:

- cleaner business-email tone
- lower hallucination risk
- consistent escalation posture
- easier review and approval by a finance operator
- better compatibility with audit logging and SMTP workflow

## Validation Layer Integration

Prompt design is only one part of the safety story. The final system reduces bad outputs through layered controls:

1. sanitize the input payload
2. constrain the prompt to invoice-safe fields
3. parse structured output
4. validate subject/body against invoice facts
5. require approval before delivery

## Hallucination Guardrails

The project reduces hallucinations by combining prompt design with validation:

- exact CTA reuse
- exact payment-link reuse
- amount and invoice consistency checks
- prohibited language lists
- stage-specific urgency checks
- human review for escalated accounts

## Versioning

Prompt versions are tracked in [agents/email_agent.py](</c:/Study material/Travel_Task/agents/email_agent.py>) so audit logs can reference which template family was used during generation.
