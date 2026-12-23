"""
tests/integration/test_smoke.py
---------------------------------
Integration smoke test: runs the compiled LangGraph graph end-to-end
with a synthetic input and asserts on route_history.

Expected path (stub pipeline with one doc and PAN validation failure):
  orchestrator
  → form_type_agent (sets CKYC, registry)
  → orchestrator
  → document_guidance_agent (builds required_docs)
  → orchestrator
  → ocr_agent (OCRs page 0 of stub doc)
  → orchestrator
  → doc_classify_agent (labels as aadhaar)
  → orchestrator
  → extract_agent (extracts fields, advances doc_index)
  → orchestrator
  → validate_agent (returns PAN failure)
  → orchestrator
  → human_review_agent (builds ReviewFlag for PAN)
  → orchestrator  [retry_count now 1; loop ends because retry_count < MAX]

The graph terminates when human_review_agent has run and
the orchestrator detects retry_count ≥ 1 (no supplied docs for next retry,
routes back to human_review — but we cap at 1 iteration for the smoke test).

Assertion: route_history must contain at least these nodes in order.
"""

import pytest
from app.graph.build_graph import build_graph
from app.graph.state import initial_state


EXPECTED_NODES_IN_ORDER = [
    "form_type_agent",
    "document_guidance_agent",
    "ocr_agent",
    "doc_classify_agent",
    "extract_agent",
    "validate_agent",
    "human_review_agent",
]


@pytest.fixture(scope="module")
def graph():
    return build_graph()


@pytest.fixture(scope="module")
def smoke_result(graph):
    state = initial_state("smoke-test-session", "stub_form.pdf")
    state["supplied_docs"] = [
        {
            "path": "stub_aadhaar.pdf",
            "doc_type": None,
            "total_pages": 1,
            "pages_processed": [],
        }
    ]
    state["total_pages"] = 1

    config = {"configurable": {"thread_id": "smoke-test-session"}}
    return graph.invoke(state, config=config)


def test_smoke_route_history_contains_expected_nodes(smoke_result):
    history = smoke_result.get("route_history", [])
    print("\nroute_history:", history)
    for node in EXPECTED_NODES_IN_ORDER:
        assert node in history, f"Expected '{node}' in route_history, got: {history}"


def test_smoke_expected_nodes_in_relative_order(smoke_result):
    """Verify nodes appear in the right relative order (not necessarily adjacent)."""
    history = smoke_result.get("route_history", [])
    positions = {}
    for node in EXPECTED_NODES_IN_ORDER:
        try:
            positions[node] = history.index(node)
        except ValueError:
            pytest.fail(f"Node '{node}' not found in route_history: {history}")

    for i in range(len(EXPECTED_NODES_IN_ORDER) - 1):
        a = EXPECTED_NODES_IN_ORDER[i]
        b = EXPECTED_NODES_IN_ORDER[i + 1]
        assert positions[a] < positions[b], (
            f"Expected '{a}' (pos {positions[a]}) before '{b}' (pos {positions[b]}) in {history}"
        )


def test_smoke_has_human_review_flags(smoke_result):
    """The PAN validation failure must produce at least one ReviewFlag."""
    flags = smoke_result.get("human_review_flags", [])
    assert len(flags) >= 1


def test_smoke_schema_source_is_registry(smoke_result):
    assert smoke_result.get("schema_source") == "registry"


def test_smoke_graph_terminates(smoke_result):
    """Graph must terminate (invoke returns) — not hang."""
    assert smoke_result is not None
