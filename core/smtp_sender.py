from __future__ import annotations

from dataclasses import dataclass, field
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Iterable, List, Optional, Sequence
import smtplib
import ssl
import time

from .security import validate_sender_domain
from utils.validators import is_valid_email_address


SAFE_ERROR_MESSAGES = {
    smtplib.SMTPAuthenticationError: "SMTP authentication failed. Verify the username, password, and app password settings.",
    smtplib.SMTPConnectError: "SMTP connection could not be established.",
    smtplib.SMTPRecipientsRefused: "The SMTP server rejected at least one recipient address.",
    TimeoutError: "SMTP connection timed out.",
}


@dataclass
class SmtpConfig:
    host: str
    port: int
    username: str
    password: str
    from_email: str
    use_tls: bool = True
    timeout_seconds: int = 20
    retry_attempts: int = 3
    throttle_seconds: float = 1.0
    max_batch_size: int = 25
    recipient_whitelist: Sequence[str] = field(default_factory=tuple)


@dataclass
class PreparedEmail:
    invoice_number: str
    recipient: str
    subject: str
    plain_body: str
    html_body: str
    stage: int


@dataclass
class SmtpDiagnostics:
    success: bool
    status: str
    message: str
    provider: str
    tls_enabled: bool


@dataclass
class SmtpSendResult:
    invoice_number: str
    recipient: str
    status: str
    detail: str
    response_message: str
    delivery_mode: str
    retry_count: int
    execution_time_ms: int
    provider: str

    @property
    def ok(self) -> bool:
        return self.status in {"DRY_RUN_SUCCESS", "SMTP_SENT"}


class SmtpSender:
    def __init__(
        self,
        config: SmtpConfig,
        dry_run: bool = True,
        allowed_domain: Optional[str] = None,
    ) -> None:
        self.config = config
        self.dry_run = dry_run
        self.allowed_domain = allowed_domain
        self._smtp: Optional[smtplib.SMTP] = None
        self._ssl_context = ssl.create_default_context()

    @property
    def provider_name(self) -> str:
        return f"{self.config.host}:{self.config.port}"

    def _safe_error_message(self, exc: Exception) -> str:
        for exc_type, message in SAFE_ERROR_MESSAGES.items():
            if isinstance(exc, exc_type):
                return message
        return "SMTP delivery failed. Review the server settings and try again."

    def _validate_live_send(self, recipient: str) -> Optional[str]:
        if not validate_sender_domain(self.config.from_email, self.allowed_domain):
            return "Sender domain is not allowed."
        if not is_valid_email_address(recipient):
            return "Recipient email format is invalid."
        if self.config.recipient_whitelist and recipient.lower() not in {
            item.strip().lower() for item in self.config.recipient_whitelist if item.strip()
        }:
            return "Recipient is not on the live-send whitelist."
        if not self.config.host or not self.config.from_email:
            return "SMTP configuration is incomplete."
        return None

    def _validate_sender_config(self) -> Optional[str]:
        if not validate_sender_domain(self.config.from_email, self.allowed_domain):
            return "Sender domain is not allowed."
        if not is_valid_email_address(self.config.from_email):
            return "Sender email format is invalid."
        if not self.config.host or not self.config.from_email:
            return "SMTP configuration is incomplete."
        return None

    def _connect(self) -> smtplib.SMTP:
        smtp = smtplib.SMTP(self.config.host, self.config.port, timeout=self.config.timeout_seconds)
        smtp.ehlo()
        if self.config.use_tls:
            smtp.starttls(context=self._ssl_context)
            smtp.ehlo()
        if self.config.username:
            smtp.login(self.config.username, self.config.password)
        return smtp

    def open_connection(self) -> Optional[smtplib.SMTP]:
        if self.dry_run:
            return None
        if self._smtp is None:
            self._smtp = self._connect()
        return self._smtp

    def close(self) -> None:
        if self._smtp is not None:
            try:
                self._smtp.quit()
            except Exception:  # noqa: BLE001
                self._smtp.close()
            finally:
                self._smtp = None

    def test_connection(self) -> SmtpDiagnostics:
        if self.dry_run:
            return SmtpDiagnostics(
                success=True,
                status="DRY_RUN_SUCCESS",
                message="Dry-run mode is active. Live SMTP was not contacted.",
                provider=self.provider_name,
                tls_enabled=self.config.use_tls,
            )

        validation_error = self._validate_sender_config()
        if validation_error:
            return SmtpDiagnostics(
                success=False,
                status="SMTP_FAILED",
                message=validation_error,
                provider=self.provider_name,
                tls_enabled=self.config.use_tls,
            )

        try:
            smtp = self._connect()
        except Exception as exc:  # noqa: BLE001
            return SmtpDiagnostics(
                success=False,
                status="SMTP_FAILED",
                message=self._safe_error_message(exc),
                provider=self.provider_name,
                tls_enabled=self.config.use_tls,
            )

        try:
            smtp.noop()
        finally:
            try:
                smtp.quit()
            except Exception:  # noqa: BLE001
                smtp.close()

        return SmtpDiagnostics(
            success=True,
            status="SMTP_SENT",
            message="SMTP connection, TLS handshake, and login all succeeded.",
            provider=self.provider_name,
            tls_enabled=self.config.use_tls,
        )

    def _build_message(self, email: PreparedEmail) -> MIMEMultipart:
        message = MIMEMultipart("alternative")
        message["From"] = self.config.from_email
        message["To"] = email.recipient
        message["Subject"] = email.subject
        message.attach(MIMEText(email.plain_body, "plain", "utf-8"))
        message.attach(MIMEText(email.html_body, "html", "utf-8"))
        return message

    def send_email(self, email: PreparedEmail) -> SmtpSendResult:
        start_time = time.perf_counter()

        if self.dry_run:
            return SmtpSendResult(
                invoice_number=email.invoice_number,
                recipient=email.recipient,
                status="DRY_RUN_SUCCESS",
                detail="Dry-run mode enabled; no email was delivered.",
                response_message="Simulated send completed.",
                delivery_mode="DRY_RUN",
                retry_count=0,
                execution_time_ms=int((time.perf_counter() - start_time) * 1000),
                provider=self.provider_name,
            )

        validation_error = self._validate_live_send(email.recipient)
        if validation_error:
            return SmtpSendResult(
                invoice_number=email.invoice_number,
                recipient=email.recipient,
                status="SMTP_FAILED",
                detail=validation_error,
                response_message=validation_error,
                delivery_mode="LIVE_SMTP",
                retry_count=0,
                execution_time_ms=int((time.perf_counter() - start_time) * 1000),
                provider=self.provider_name,
            )

        retry_count = 0
        last_message = ""
        for attempt in range(1, max(1, self.config.retry_attempts) + 1):
            try:
                smtp = self.open_connection()
                assert smtp is not None
                smtp.sendmail(
                    self.config.from_email,
                    [email.recipient],
                    self._build_message(email).as_string(),
                )
                return SmtpSendResult(
                    invoice_number=email.invoice_number,
                    recipient=email.recipient,
                    status="SMTP_SENT",
                    detail=f"Delivered on attempt {attempt}.",
                    response_message="SMTP accepted the message.",
                    delivery_mode="LIVE_SMTP",
                    retry_count=retry_count,
                    execution_time_ms=int((time.perf_counter() - start_time) * 1000),
                    provider=self.provider_name,
                )
            except Exception as exc:  # noqa: BLE001
                retry_count = attempt
                last_message = self._safe_error_message(exc)
                self.close()
                if attempt < max(1, self.config.retry_attempts):
                    time.sleep(min(2 ** (attempt - 1), 8))

        return SmtpSendResult(
            invoice_number=email.invoice_number,
            recipient=email.recipient,
            status="SMTP_FAILED",
            detail=last_message or "SMTP delivery failed.",
            response_message=last_message or "SMTP delivery failed.",
            delivery_mode="LIVE_SMTP",
            retry_count=retry_count,
            execution_time_ms=int((time.perf_counter() - start_time) * 1000),
            provider=self.provider_name,
        )

    def send_batch(self, emails: Iterable[PreparedEmail]) -> List[SmtpSendResult]:
        prepared = list(emails)
        if len(prepared) > max(1, self.config.max_batch_size):
            raise ValueError(
                f"Batch size {len(prepared)} exceeds the configured maximum of {self.config.max_batch_size}."
            )

        results: List[SmtpSendResult] = []
        try:
            if not self.dry_run:
                self.open_connection()
            for index, email in enumerate(prepared):
                results.append(self.send_email(email))
                if not self.dry_run and index < len(prepared) - 1 and self.config.throttle_seconds > 0:
                    time.sleep(self.config.throttle_seconds)
        finally:
            self.close()
        return results
