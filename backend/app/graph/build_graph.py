"""
graph/build_graph.py
---------------------
Assembles the LangGraph StateGraph and returns a compiled graph ready to
call with graph.invoke(initial_state).

Architecture:
  - Every agent node has a single conditional edge that always routes to
    the orchestrator.
  - The orchestrator returns the next node name (or END).
  - This means ALL routing decisions go through orchestrator.py — nowhere
    else in the codebase.

AGENT_RULES compliance (rule 3):
  - No hardcoded agent-to-agent edges.
  - The orchestrator is the only place that decides "what next".
"""

from __future__ import annotations

from langgraph.graph import END, StateGraph
from app.graph.checkpointer import PersistentSQLAlchemySaver

from app.agents.decision_agent       import decision_agent
from app.agents.doc_classify_agent   import doc_classify_agent
from app.agents.document_guidance_agent import document_guidance_agent
from app.agents.extract_agent        import extract_agent
from app.agents.form_type_agent      import form_type_agent
from app.agents.human_review_agent   import human_review_agent
from app.agents.map_agent            import map_agent
from app.agents.ocr_agent            import ocr_agent
from app.agents.schema_inference_agent import schema_inference_agent
from app.agents.translate_agent      import translate_agent
from app.agents.validate_agent       import validate_agent
from app.graph.orchestrator          import (
    NODE_DECISION,
    NODE_DOC_CLASSIFY,
    NODE_DOCUMENT_GUIDANCE,
    NODE_EXTRACT,
    NODE_FORM_TYPE_AGENT,
    NODE_HUMAN_REVIEW,
    NODE_MAP,
    NODE_OCR,
    NODE_SCHEMA_INFERENCE,
    NODE_TRANSLATE,
    NODE_VALIDATE,
    orchestrate,
)
from app.graph.state import AgentState

_ORCHESTRATOR = "orchestrator"


def build_graph(checkpointer=None):
    """
    Build and compile the LangGraph StateGraph.

    Args:
        checkpointer: LangGraph checkpointer instance.
                      Defaults to MemorySaver() (in-memory, suitable for dev/test).
                      Pass a SqliteSaver in production.

    Returns:
        CompiledStateGraph ready for graph.invoke() / graph.stream().
    """
    if checkpointer is None:
        checkpointer = PersistentSQLAlchemySaver()

    g = StateGraph(AgentState)

    # ── Add agent nodes ───────────────────────────────────────────────────
    g.add_node(NODE_FORM_TYPE_AGENT,    form_type_agent)
    g.add_node(NODE_SCHEMA_INFERENCE,   schema_inference_agent)
    g.add_node(NODE_DOCUMENT_GUIDANCE,  document_guidance_agent)
    g.add_node(NODE_OCR,                ocr_agent)
    g.add_node(NODE_DOC_CLASSIFY,       doc_classify_agent)
    g.add_node(NODE_EXTRACT,            extract_agent)
    g.add_node(NODE_TRANSLATE,          translate_agent)
    g.add_node(NODE_VALIDATE,           validate_agent)
    g.add_node(NODE_DECISION,           decision_agent)
    g.add_node(NODE_MAP,                map_agent)
    g.add_node(NODE_HUMAN_REVIEW,       human_review_agent)

    # ── Add orchestrator node ─────────────────────────────────────────────
    g.add_node(_ORCHESTRATOR, lambda state: {})  # orchestrator is routing-only; no state change

    # ── Entry point → orchestrator ────────────────────────────────────────
    g.set_entry_point(_ORCHESTRATOR)

    # ── Orchestrator routes to any agent (conditional edge) ───────────────
    all_nodes = [
        NODE_FORM_TYPE_AGENT,
        NODE_SCHEMA_INFERENCE,
        NODE_DOCUMENT_GUIDANCE,
        NODE_OCR,
        NODE_DOC_CLASSIFY,
        NODE_EXTRACT,
        NODE_TRANSLATE,
        NODE_VALIDATE,
        NODE_DECISION,
        NODE_MAP,
        NODE_HUMAN_REVIEW,
        END,
    ]
    g.add_conditional_edges(_ORCHESTRATOR, orchestrate, {n: n for n in all_nodes})

    # ── Every agent returns to orchestrator ───────────────────────────────
    for node in [
        NODE_FORM_TYPE_AGENT,
        NODE_SCHEMA_INFERENCE,
        NODE_DOCUMENT_GUIDANCE,
        NODE_OCR,
        NODE_DOC_CLASSIFY,
        NODE_EXTRACT,
        NODE_TRANSLATE,
        NODE_VALIDATE,
        NODE_DECISION,
        NODE_MAP,
        NODE_HUMAN_REVIEW,
    ]:
        g.add_edge(node, _ORCHESTRATOR)

    return g.compile(checkpointer=checkpointer)


# Singleton graph for use by FastAPI routers
_graph = None


def get_graph():
    """Return the shared compiled graph (lazy singleton)."""
    global _graph
    if _graph is None:
        _graph = build_graph()
    return _graph
