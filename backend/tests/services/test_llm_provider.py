"""
tests/services/test_llm_provider.py
------------------------------------
FF-M: Unit tests for the swappable LLM provider layer, PII masking, and grounded span validation.
"""

import os
import pytest
from app.services.llm import (
    get_llm_provider,
    mask_pii_in_text,
    validate_source_span,
    AnthropicProvider,
    OllamaProvider,
    GeminiProvider,
    OpenAIProvider,
)


class TestPIIMasking:
    """India DPDP Act 2023 Mindset: identifiers masked in logs/prompts."""

    def test_mask_aadhaar_with_spaces(self):
        raw = "My Aadhaar is 2345 6789 0123 for verification."
        masked = mask_pii_in_text(raw)
        assert "2345" not in masked
        assert "XXXX-XXXX-0123" in masked

    def test_mask_aadhaar_without_spaces(self):
        raw = "Aadhaar: 234567890123"
        masked = mask_pii_in_text(raw)
        assert "2345" not in masked
        assert "XXXX-XXXX-0123" in masked

    def test_mask_pan(self):
        raw = "PAN is ABCPS1234F recorded."
        masked = mask_pii_in_text(raw)
        assert "1234" in masked
        assert "XXXXX1234X" in masked
        assert "ABCPS" not in masked

    def test_mask_mobile(self):
        raw = "Contact: 9876543210 immediately."
        masked = mask_pii_in_text(raw)
        assert "987654" not in masked
        assert "XXXXXX3210" in masked


class TestGroundedExtraction:
    """FF-M Grounding: value must match a substring in source text."""

    def test_grounded_exact_match(self):
        source = "Permanent Address: Flat No. 302, Shreeji Residency, Vadodara"
        assert validate_source_span("Flat No. 302", source) is True

    def test_grounded_case_insensitive(self):
        source = "Applicant Name: ROHAN KUMAR VERMA"
        assert validate_source_span("Rohan Kumar Verma", source) is True

    def test_ungrounded_hallucination_rejected(self):
        source = "Permanent Address: Vadodara, Gujarat"
        # Model hallucinated flat number not in text
        assert validate_source_span("Flat No. 302, Shreeji Residency", source) is False

    def test_empty_string_rejected(self):
        assert validate_source_span("", "some text") is False
        assert validate_source_span("val", "") is False


class TestProviderFactory:

    def test_factory_default_anthropic(self, monkeypatch):
        monkeypatch.delenv("LLM_PROVIDER", raising=False)
        p = get_llm_provider("primary")
        assert isinstance(p, (AnthropicProvider, OllamaProvider))

    def test_factory_ollama_explicit(self, monkeypatch):
        monkeypatch.setenv("LLM_PROVIDER", "ollama")
        p = get_llm_provider()
        assert isinstance(p, OllamaProvider)

    def test_factory_gemini_explicit(self, monkeypatch):
        monkeypatch.setenv("LLM_PROVIDER", "gemini")
        p = get_llm_provider()
        assert isinstance(p, GeminiProvider)

    def test_factory_openai_explicit(self, monkeypatch):
        monkeypatch.setenv("LLM_PROVIDER", "openai")
        p = get_llm_provider()
        assert isinstance(p, OpenAIProvider)

    def test_provider_info_reporting(self):
        p = OllamaProvider(model_name="llama3.2")
        info = p.get_info()
        assert info.provider == "OllamaProvider"
        assert info.model == "llama3.2"
        assert hasattr(info, "degraded")
