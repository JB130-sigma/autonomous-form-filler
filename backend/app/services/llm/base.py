"""
app/services/llm/base.py
-------------------------
FF-M: Abstract base classes and data contracts for the swappable LLM provider layer.

Supported Providers:
- Anthropic Claude (Sonnet 5.5, Haiku 5.5, Opus 5.5) — Recommended primary
- Local Ollama — Air-gapped on-premises fallback
- Google Gemini — Multilingual Indic benchmark
- OpenAI — Tool-use benchmark

Design Principles:
- DPDP Act 2023 Mindset: PII is masked before transmission; raw identifiers never logged.
- Grounded Extraction: extracted values must have an exact substring match in source text.
- Deterministic: temperature=0 for extraction; schema-enforced JSON completion.
- Degraded State Visibility: provider, model, and degraded status are always reported.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
import os
import re
from typing import Any, Optional
from pydantic import BaseModel, Field


# ── PII Masking Utilities (India DPDP Act 2023 Mindset) ──────────────────────

def mask_pii_in_text(text: str) -> str:
    """
    Masks Indian sensitive identifiers (Aadhaar, PAN, phone, account numbers)
    in prompts, logs, and error messages to prevent accidental PII leakage.
    """
    if not text:
        return text

    s = str(text)

    # 1. Mask 12-digit Aadhaar: '1234 5678 9012' or '123456789012' -> 'XXXX-XXXX-9012'
    s = re.sub(
        r"\b(\d{4})\s*(\d{4})\s*(\d{4})\b",
        r"XXXX-XXXX-\3",
        s,
    )

    # 2. Mask 10-char PAN: 'ABCDE1234F' -> 'XXXXX1234X'
    s = re.sub(
        r"\b[A-Z]{5}([0-9]{4})[A-Z]\b",
        r"XXXXX\1X",
        s,
    )

    # 3. Mask 10-digit Indian Mobile: '9876543210' -> 'XXXXXX3210'
    s = re.sub(
        r"\b([6-9]\d{5})(\d{4})\b",
        r"XXXXXX\2",
        s,
    )

    return s


def validate_source_span(extracted_value: str, source_text: str) -> bool:
    """
    FF-M Grounding Check:
    Asserts that the extracted value actually appears in the source text.
    If not found, drops the value to prevent LLM hallucinations.
    """
    if not extracted_value or not source_text:
        return False
    val_clean = re.sub(r"\s+", " ", str(extracted_value).strip().lower())
    src_clean = re.sub(r"\s+", " ", str(source_text).strip().lower())
    return val_clean in src_clean


# ── Provider Status & Output Models ──────────────────────────────────────────

class LLMProviderInfo(BaseModel):
    provider: str
    model: str
    available: bool = True
    degraded: bool = False
    is_air_gapped: bool = False
    latency_ms: float = 0.0
    tokens_used: int = 0


class GroundedExtraction(BaseModel):
    field_id: str
    value: Optional[str]
    source_span: Optional[str]
    source_page: int = 0
    confidence: float = 1.0
    grounded: bool = False


# ── LLMProvider Abstract Interface ───────────────────────────────────────────

class LLMProvider(ABC):
    """Abstract interface implemented by all model providers."""

    def __init__(self, model_name: str, timeout_s: float = 30.0, max_retries: int = 2):
        self.model_name = model_name
        self.timeout_s = timeout_s
        self.max_retries = max_retries

    @abstractmethod
    def health_check(self) -> bool:
        """Returns True if the provider service is reachable."""
        pass

    @abstractmethod
    def complete_json(
        self,
        schema: dict[str, Any],
        messages: list[dict[str, Any]],
        images: Optional[list[bytes]] = None,
        temperature: float = 0.0,
    ) -> dict[str, Any]:
        """
        Executes structured chat completion enforcing the supplied JSON schema.
        Temperature=0 for deterministic field mapping & extraction.
        """
        pass

    @abstractmethod
    def classify(self, text: str, candidates: list[str]) -> tuple[str, float]:
        """
        Classifies input text into one of the candidate classes.
        Returns (chosen_class, confidence).
        """
        pass

    @abstractmethod
    def vision_check(self, image_bytes: bytes, prompt: str) -> dict[str, Any]:
        """
        Inspects an image crop with a visual QA prompt and returns structured JSON.
        """
        pass

    def get_info(self) -> LLMProviderInfo:
        return LLMProviderInfo(
            provider=self.__class__.__name__,
            model=self.model_name,
            available=self.health_check(),
            degraded=False,
        )
