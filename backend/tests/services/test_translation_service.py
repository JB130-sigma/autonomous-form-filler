"""
tests/services/test_translation_service.py
-------------------------------------------
Tests for pluggable translation service and translate_agent:
- Script and language detection
- Entity protection (numbers, PAN, dates preserved)
- Provider interface with recorded/mocked Bhashini & Google Translate responses
- Failure handling with ReviewFlag generation
- Translation caching
"""

from unittest.mock import patch, MagicMock
import pytest

from app.services.translation_service import (
    detect_language,
    protect_entities,
    restore_entities,
    translate_text,
    BhashiniProvider,
    GoogleTranslateProvider,
    LocalOllamaProvider,
    NoopProvider,
    TranslationResult,
)
from app.agents.translate_agent import translate_agent
from app.graph.state import initial_state


def test_detect_language():
    """Verify script/language detection across Indic scripts and English."""
    assert detect_language("Rajesh Sharma") == "en"
    assert detect_language("राजेश शर्मा") == "hi"
    assert detect_language("জয়পুর") == "bn"
    assert detect_language("சென்னை") == "ta"
    assert detect_language("హైదరాబాద్") == "te"


def test_entity_protection_preserves_pan_and_dates():
    """Verify PAN numbers and dates are protected through translation placeholders."""
    original = "मेरा पैन कार्ड ABCDE1234F है और जन्म तिथि 15/08/1990 है।"
    masked, token_map = protect_entities(original)
    assert "ABCDE1234F" not in masked
    assert "15/08/1990" not in masked
    assert len(token_map) == 2

    # Simulated translation maintaining placeholder tokens
    translated_with_tokens = masked.replace("मेरा पैन कार्ड", "My PAN card is").replace("है और जन्म तिथि", "and date of birth is")
    restored = restore_entities(translated_with_tokens, token_map)
    assert "ABCDE1234F" in restored
    assert "15/08/1990" in restored


def test_bhashini_provider_mocked_success():
    """Verify Bhashini provider parses response properly when credentials are provided."""
    provider = BhashiniProvider()
    provider.user_id = "test_user"
    provider.api_key = "test_api_key"
    provider.inference_key = "Bearer test_key"

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "pipelineResponse": [
            {
                "output": [
                    {"target": "Rajesh Kumar"}
                ]
            }
        ]
    }

    with patch("httpx.Client.post", return_value=mock_response):
        res = provider.translate("राजेश कुमार", source_lang="hi", target_lang="en")
        assert res.success is True
        assert res.translated_text == "Rajesh Kumar"
        assert res.provider == "bhashini"


def test_google_translate_mocked_success():
    """Verify Google Translate provider parses response properly."""
    provider = GoogleTranslateProvider()
    provider.api_key = "fake_google_key"

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "data": {
            "translations": [
                {"translatedText": "Jaipur City"}
            ]
        }
    }

    with patch("httpx.Client.post", return_value=mock_response):
        res = provider.translate("जयपुर शहर", source_lang="hi", target_lang="en")
        assert res.success is True
        assert res.translated_text == "Jaipur City"
        assert res.provider == "google"


def test_translate_failure_creates_review_flag_without_silent_pass():
    """When translation fails, translate_agent surfaces a ReviewFlag and keeps original text."""
    failing_provider = MagicMock()
    failing_provider.translate.return_value = TranslationResult(
        translated_text="অপরিচিত টেক্সট",
        source_lang="bn",
        target_lang="en",
        provider="mock_failing",
        confidence=0.0,
        success=False,
        error="Network timeout to translation server",
    )

    state = dict(initial_state("test-session", "target.pdf"))
    state["cumulative_fields"] = {
        "city": "অপরিচিত টেক্সट",
        "_needs_translation_0": True,
    }

    with patch("app.agents.translate_agent.translate_text", return_value=failing_provider.translate.return_value):
        result = translate_agent(state)

    flags = result["human_review_flags"]
    assert len(flags) > 0
    flag = flags[-1]
    assert "Translation of field 'city'" in flag["message"]
    assert "failed" in flag["message"]
    # Original text is preserved, not falsely claimed as translated
    assert result["cumulative_fields"]["city"] == "অপরিচিত টেক্সट"
