from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional
import json

from langchain.output_parsers import ResponseSchema, StructuredOutputParser
from langchain.prompts import ChatPromptTemplate
from langchain.globals import get_llm_cache

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI
from langchain_groq import ChatGroq

from config.llm_config import resolve_llm_config
from config.settings import get_settings
from core.security import sanitize_for_prompt
from utils.validators import validate_llm_response, validate_prompt_payload

PROMPT_VERSIONS = {
    1: "stage1_v1",
    2: "stage2_v1",
    3: "stage3_v1",
    4: "stage4_v1",
}

@dataclass
class EmailResult:
    invoice_number: str
    subject: str
    body: str
    stage: int
    tone: str
    cta: str
    prompt_version: str
    model_version: str
    cache_hit_or_miss: str
    error: Optional[str] = None
    raw_response: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "invoice_number": self.invoice_number,
            "subject": self.subject,
            "body": self.body,
            "stage": self.stage,
            "tone": self.tone,
            "cta": self.cta,
            "prompt_version": self.prompt_version,
            "model_version": self.model_version,
            "cache_hit_or_miss": self.cache_hit_or_miss,
            "error": self.error,
            "raw_response": self.raw_response,
        }


class EmailAgent:
    def __init__(
        self,
        provider: str = "gemini",
        model: Optional[str] = None,
        temperature: float = 0.2,
    ) -> None:
        llm_config = resolve_llm_config(provider, model, temperature)
        self.provider = llm_config.provider
        self.model = llm_config.model
        self.temperature = llm_config.temperature
        self.max_tokens = llm_config.max_tokens
        self.llm = self._init_llm()
        self.output_parser = self._init_parser()

    def _init_llm(self):
        settings = get_settings()
        if self.provider == "gemini":
            api_key = settings.gemini_api_key or settings.google_api_key
            if not api_key:
                raise ValueError("GEMINI_API_KEY is not set.")
            return ChatGoogleGenerativeAI(model=self.model, temperature=self.temperature, google_api_key=api_key)
        if self.provider == "openai":
            api_key = settings.openai_api_key
            if not api_key:
                raise ValueError("OPENAI_API_KEY is not set.")
            return ChatOpenAI(model=self.model, temperature=self.temperature, api_key=api_key)
        if self.provider == "groq":
            api_key = settings.groq_api_key
            if not api_key:
                raise ValueError("GROQ_API_KEY is not set.")
            return ChatGroq(model=self.model, temperature=self.temperature, api_key=api_key)
        raise ValueError(f"Unsupported provider: {self.provider}")

    def _init_parser(self) -> StructuredOutputParser:
        response_schemas = [
            ResponseSchema(name="subject", description="Email subject line"),
            ResponseSchema(name="body", description="Email body with greeting and sign-off"),
        ]
        return StructuredOutputParser.from_response_schemas(response_schemas)

    def _load_prompt(self, stage: int) -> str:
        prompt_path = Path("prompts") / f"stage{stage}.txt"
        if not prompt_path.exists():
            raise FileNotFoundError(f"Prompt template not found: {prompt_path}")
        return prompt_path.read_text(encoding="utf-8")

    def _check_cache(self, prompt_string: str) -> str:
        cache = get_llm_cache()
        if cache is None:
            return "cache_disabled"
        try:
            llm_string = self.llm._get_llm_string()  # pylint: disable=protected-access
        except Exception:  # noqa: BLE001
            llm_string = str(getattr(self.llm, "_identifying_params", {}))
        cached = cache.lookup(prompt_string, llm_string)
        return "hit" if cached else "miss"

    def _build_prompt(self, stage: int, input_payload: Dict[str, Any]) -> ChatPromptTemplate:
        stage_prompt = self._load_prompt(stage)
        format_instructions = self.output_parser.get_format_instructions()

        system_prompt = (
            "{stage_prompt}\n\n"
            "Output format requirements:\n"
            "{format_instructions}\n\n"
            "Rules:\n"
            "- Use only the provided input fields.\n"
            "- Do not invent data, promises, or penalties.\n"
            "- Use the CTA exactly as provided in the input.\n"
            "- Include the payment link exactly as provided.\n"
            "- Keep the tone aligned with the stage instructions.\n"
        )

        human_prompt = "Input JSON:\n{input_json}"
        prompt = ChatPromptTemplate.from_messages([("system", system_prompt), ("human", human_prompt)])
        return prompt.partial(stage_prompt=stage_prompt, format_instructions=format_instructions)

    def generate_email(self, stage: int, input_payload: Dict[str, Any]) -> EmailResult:
        if stage >= 5:
            return EmailResult(
                invoice_number=str(input_payload.get("invoice_number", "")),
                subject="",
                body="",
                stage=stage,
                tone=str(input_payload.get("tone", "")),
                cta=str(input_payload.get("cta", "")),
                prompt_version=PROMPT_VERSIONS.get(stage, "stage5"),
                model_version=self.model,
                cache_hit_or_miss="not_applicable",
                error="Stage 5 requires human review; no email generated.",
            )

        prompt_issues = validate_prompt_payload(input_payload)
        if prompt_issues:
            return EmailResult(
                invoice_number=str(input_payload.get("invoice_number", "")),
                subject="",
                body="",
                stage=stage,
                tone=str(input_payload.get("tone", "")),
                cta=str(input_payload.get("cta", "")),
                prompt_version=PROMPT_VERSIONS.get(stage, "unknown"),
                model_version=self.model,
                cache_hit_or_miss="cache_disabled",
                error="; ".join(prompt_issues),
            )

        payload = {key: sanitize_for_prompt(value) for key, value in input_payload.items()}
        payload_json = json.dumps(payload, ensure_ascii=True)

        prompt = self._build_prompt(stage, payload)
        prompt_value = prompt.format_prompt(input_json=payload_json)
        prompt_string = prompt_value.to_string()
        cache_status = self._check_cache(prompt_string)

        raw_response = ""
        try:
            response = self.llm.invoke(prompt_value)
            raw_response = str(getattr(response, "content", ""))
            parsed = self.output_parser.parse(raw_response)
            if not validate_llm_response(parsed.get("subject", ""), parsed.get("body", "")):
                raise ValueError("Structured output validation failed.")
        except Exception as exc:  # noqa: BLE001
            return EmailResult(
                invoice_number=str(payload.get("invoice_number", "")),
                subject="",
                body="",
                stage=stage,
                tone=str(payload.get("tone", "")),
                cta=str(payload.get("cta", "")),
                prompt_version=PROMPT_VERSIONS.get(stage, "unknown"),
                model_version=self.model,
                cache_hit_or_miss=cache_status,
                error=str(exc),
                raw_response=raw_response or None,
            )

        return EmailResult(
            invoice_number=str(payload.get("invoice_number", "")),
            subject=parsed.get("subject", ""),
            body=parsed.get("body", ""),
            stage=stage,
            tone=str(payload.get("tone", "")),
            cta=str(payload.get("cta", "")),
            prompt_version=PROMPT_VERSIONS.get(stage, "unknown"),
            model_version=self.model,
            cache_hit_or_miss=cache_status,
            raw_response=raw_response or None,
        )
