"""The LangGraph shape of the agent graph, and its last safety net (recursion_limit)."""

import asyncio

from test_agent_graph import AN, FakeLLM, off

from alune.demo.toolbox import DemoToolbox
from alune.llm.graph import build
from alune.llm.graph.build import GraphConfig, Orchestrator


def test_the_graph_has_the_nodes_and_edges_of_flows_md() -> None:
    graph = Orchestrator(FakeLLM(off), DemoToolbox()).graph.get_graph()
    assert set(graph.nodes) == {
        "__start__", "router", "subagent", "compose", "check", "revise", "finalize", "__end__",
    }  # fmt: skip
    edges = {(e.source, e.target) for e in graph.edges}
    assert {
        ("__start__", "router"), ("router", "subagent"), ("router", "compose"),
        ("subagent", "compose"), ("compose", "check"), ("compose", "finalize"),
        ("check", "revise"), ("check", "finalize"), ("revise", "check"),
        ("revise", "finalize"), ("finalize", "__end__"),
    } <= edges  # fmt: skip


def test_mermaid_diagram_for_the_docs() -> None:
    diagram = Orchestrator(FakeLLM(off), DemoToolbox()).mermaid()
    assert "router" in diagram and "revise -.-> check" in diagram


def test_hitting_the_recursion_limit_still_answers(monkeypatch) -> None:
    monkeypatch.setattr(build, "RECURSION_LIMIT", 2)  # router + agents, then the net
    orchestrator = Orchestrator(FakeLLM(off), DemoToolbox(), GraphConfig())
    response = asyncio.run(orchestrator.run_turn(*AN))
    assert response.meta.exit == "template" and response.answer_blocks
    assert response.recommendation and response.recommendation.type == "installment"
