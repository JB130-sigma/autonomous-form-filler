"""
agents/translate_agent.py
--------------------------
Normalises non-English text (e.g. Hindi/Marathi in Devanagari script, Bengali, Tamil, etc.)
in cumulative_fields to standard English.
Invoked ONLY when extraction detects regional/non-Latin content.

AGENT_RULES compliance:
  - Rule 1: Offline-first transliteration/translation via pluggable providers (Bhashini, Google, Local).
  - Rule 6: Surfaces explicit review flags if translation fails — never silently passes untranslated text.
  - Normalizes text values and clears _needs_translation_{i} sentinel.
"""

from __future__ import annotations

from app.graph.state import AgentState
from app.schemas.agent_io import ReviewFlag, ReviewSeverity, SchemaSource
from app.services.translation_service import detect_language, translate_text


def translate_agent(state: AgentState) -> dict:
    """
    Normalises regional Indic and non-English field values to English.
    """
    route_history = list(state.get("route_history", []))
    route_history.append("translate_agent")

    cumulative_fields = dict(state.get("cumulative_fields", {}))
    translation_meta = dict(cumulative_fields.get("_translation_meta", {}))
    original_values = dict(cumulative_fields.get("_original_values", {}))
    human_review_flags = list(state.get("human_review_flags", []))

    # Iterate through all fields and translate any string with non-English script
    # Preserve raw original regional text in _original_values without altering identifiers.
    for key, val in list(cumulative_fields.items()):
        if key.startswith("_"):
            continue
        if isinstance(val, str) and detect_language(val) != "en":
            original_values.setdefault(key, val)
            res = translate_text(val, target_lang="en")
            if res.success:
                cumulative_fields[key] = res.translated_text
                translation_meta[key] = {
                    "provider": res.provider,
                    "confidence": res.confidence,
                    "source_lang": res.source_lang,
                    "original_value": val,
                }
            else:
                # Failure fallback: do not silently claim it was translated
                human_review_flags.append(
                    ReviewFlag(
                        severity=ReviewSeverity.non_blocking,
                        field_name=key,
                        message=(
                            f"Translation of field '{key}' ('{val}') from {res.source_lang} to English "
                            f"failed via provider '{res.provider}': {res.error or 'unknown error'}. "
                            f"Original regional text was preserved."
                        ),
                        schema_source=SchemaSource.registry,
                    ).model_dump()
                )

    cumulative_fields["_translation_meta"] = translation_meta
    cumulative_fields["_original_values"] = original_values

    # Clear translation flags across all doc indices
    for k in list(cumulative_fields.keys()):
        if k.startswith("_needs_translation_"):
            cumulative_fields[k] = False

    current_doc_index = state.get("current_doc_index", 0)

    return {
        "cumulative_fields":  cumulative_fields,
        "human_review_flags": human_review_flags,
        "current_doc_index":  current_doc_index + 1,
        "current_page":       0,
        "route_history":      route_history,
        "error":              None,
    }
