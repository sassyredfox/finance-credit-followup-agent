CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    invoice_number TEXT NOT NULL,
    client_name TEXT NOT NULL,
    recipient TEXT,
    contact_email_masked TEXT,
    stage INTEGER NOT NULL,
    tone TEXT,
    key_message TEXT,
    cta TEXT,
    escalation_rule_used TEXT,
    email_subject TEXT,
    email_body TEXT,
    send_status TEXT,
    approval_status TEXT,
    escalation_status TEXT,
    delivery_mode TEXT,
    smtp_provider TEXT,
    response_message TEXT,
    retry_count INTEGER DEFAULT 0,
    execution_time_ms INTEGER DEFAULT 0,
    validation_result TEXT,
    cache_hit_or_miss TEXT,
    prompt_template_version TEXT,
    llm_model_version TEXT,
    user_session_id TEXT,
    request_id TEXT
);

CREATE INDEX IF NOT EXISTS idx_audit_logs_timestamp ON audit_logs(timestamp);
CREATE INDEX IF NOT EXISTS idx_audit_logs_invoice_number ON audit_logs(invoice_number);
CREATE INDEX IF NOT EXISTS idx_audit_logs_send_status ON audit_logs(send_status);
