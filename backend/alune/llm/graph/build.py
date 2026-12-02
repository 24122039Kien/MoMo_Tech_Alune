r"""
The agent graph of one chat turn, built with LangGraph (implementation_plan.md 13.2,
answer.md 2, decisions_2811.md 2.1):

    START -> router --Send--> subagent (credit | plan | scam, IN PARALLEL) -> compose
          -> check -> revise -> check -> ... -> finalize -> END
                  \______________ at most 2 revisions ______________/

Nodes:
- router: a cheap model picks the intent and the agents; code rules it cannot override
  (the amount, a scam always checked, a purchase without price asks the price).
- subagent: one per routed agent, fanned out with `Send`, joined before compose. Each runs
  a bounded tool loop, then code makes the calls the answer cannot do without (`ensure`).
- compose: code picks the recommendation, the model writes the blocks (or the template).
- check: the Evidence Verifier (code), then the judge if JUDGE_ONLINE and it passed.
- revise: the composer again with the problems; conditional edges stop after 2 revisions,
  or as soon as a revision does not reduce the number of problems.
- finalize: chooses the answer (revised, grounded, partial or template), the exit, cards.

Bounds (13.4): `max_tool_rounds` and `subagent_timeout_s` per agent; `turn_deadline_s` for
the whole turn (router, agents, composer and judge are cut at it); a counter for the
revisions; `recursion_limit` as the last safety net; `max_concurrent_chats` turns at once.
The assistant never acts: actions wait for the user (alune/actions.py), so the graph has no
interrupt. Every node also runs without a model.

Every turn ends in one of six exits (`meta.exit`): answered, revised, partial, clarify,
template, handoff.
"""

import asyncio
import logging
import operator
import time
import uuid
from collections.abc import Coroutine, Hashable
from dataclasses import dataclass, field
from functools import lru_cache, partial
from typing import Annotated, Any, Literal, TypedDict, TypeVar

from langgraph.errors import GraphRecursionError
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

from alune.errors import AluneError
from alune.llm.agents.base import LLM, run_agent
from alune.llm.agents.composer import attach_plan, compose, recommend, template_blocks
from alune.llm.agents.router import route, rules_route
from alune.llm.agents.subagents import AGENTS, SINGLE, AgentSpec, agent_task
from alune.llm.graph.state import Finding, Route, TurnState
from alune.llm.judge import MINOR, judge, judge_failures, judge_prompt
from alune.llm.prompts import load_prompt
from alune.llm.tools import Toolbox, ToolResults, ToolRunner
from alune.llm.verifier import VerifyReport, verify
from alune.policy import load_policy
from alune.scam import guard
from alune.schemas import (
    AnswerBlock,
    Card,
    ChatExit,
    ChatMeta,
    ChatResponse,
    ChatStep,
    Recommendation,
)

logger = logging.getLogger("alune.agents")

# Seconds kept for the composer and the verifier after the sub-agents
COMPOSER_RESERVE_S = 6.0
# Intents without tools whose answer the model writes in its own words (small talk, a
# question the router could not place). The verifier still blocks any number or claim of
# money, because there is no evidence for it. "forbidden" keeps its fixed words.
CHATTY_INTENTS = ("greeting", "other")
# Revisions of the composer after the verifier or the judge objects (decisions_2811.md 2.1)
MAX_REVISIONS = 2

T = TypeVar("T")


@dataclass(frozen=True)
class GraphConfig:
    mode: Literal["single", "multi"] = "multi"
    subagent_timeout_s: float = 10.0
    turn_deadline_s: float = 25.0
    max_concurrent_chats: int = 10
    max_tool_rounds: int = 4
    judge_online: bool = False


@dataclass
class TurnOutcome:
    """The response, plus what the API needs to propose an action (alune/actions.py)."""

    response: ChatResponse
    route: Route
    results: ToolResults


@dataclass
class _Composed:
    blocks: list[AnswerBlock]
    report: VerifyReport
    revisions: int = 0
    fallback: bool = False
    partial: bool = False
    problems: list[str] = field(default_factory=list)


# Turn data shared by the nodes. TurnState and ToolResults are mutable objects the nodes
# update in place (no checkpointer: nothing is serialised); `findings` is merged from the
# parallel sub-agents by its reducer.
class GraphState(TypedDict, total=False):
    turn: TurnState
    conversation_id: str | None
    runner: ToolRunner
    agent: str  # only in the payload a `Send` gives one sub-agent
    findings: Annotated[list[Finding], operator.add]
    recommendation: Recommendation | None
    blocks: list[AnswerBlock] | None
    attempts: list[_Composed]
    revisions: int
    composed: _Composed | None  # decided without the verifier loop (template)
    outcome: TurnOutcome


# Supersteps of one turn: router, agents, compose, check, 2 x (revise, check), finalize = 9.
# The graph cannot loop on its own; this is only the last safety net (answer.md 2).
RECURSION_LIMIT = 12


class Orchestrator:
    def __init__(self, llm: LLM, toolbox: Toolbox, config: GraphConfig | None = None):
        self.llm = llm
        self.toolbox = toolbox
        self.config = config or GraphConfig()
        self._active = 0
        self.graph = self._build_graph()

    async def run_turn(
        self,
        user_id: str,
        message: str,
        conversation_id: str | None = None,
        history: list[dict[str, str]] | None = None,
        user_name: str | None = None,
        language: Literal["vi", "en"] = "vi",
    ) -> ChatResponse:
        return (
            await self.run(user_id, message, conversation_id, history, user_name, language)
        ).response

    async def run(
        self,
        user_id: str,
        message: str,
        conversation_id: str | None = None,
        history: list[dict[str, str]] | None = None,
        user_name: str | None = None,
        language: Literal["vi", "en"] = "vi",
    ) -> TurnOutcome:
        if self._active >= self.config.max_concurrent_chats:
            raise AluneError(
                "Alune đang bận, bạn thử lại sau vài giây nhé.", code="busy", status_code=503
            )
        self._active += 1
        try:
            return await self._turn(
                user_id, message, conversation_id, history or [], user_name, language
            )
        finally:
            self._active -= 1

    async def _bounded(
        self, coro: Coroutine[Any, Any, T], state: TurnState, keep_s: float
    ) -> T | None:
        """The result, or None if it would end less than keep_s before the turn deadline."""
        timeout = state.remaining_s() - keep_s
        if timeout <= 0.05:
            coro.close()
            return None
        try:
            return await asyncio.wait_for(coro, timeout)
        except TimeoutError:
            return None

    async def _turn(
        self,
        user_id: str,
        message: str,
        conversation_id: str | None,
        history: list[dict[str, str]],
        user_name: str | None,
        language: Literal["vi", "en"] = "vi",
    ) -> TurnOutcome:
        turn = TurnState(
            user_id,
            message,
            time.monotonic() + self.config.turn_deadline_s,
            history=history,
            user_name=user_name,
            language=language,
        )
        initial: GraphState = {
            "turn": turn,
            "conversation_id": conversation_id,
            "findings": [],
            "attempts": [],
            "revisions": 0,
        }
        try:
            final = await self.graph.ainvoke(initial, config={"recursion_limit": RECURSION_LIMIT})
        except GraphRecursionError:  # the last safety net: should never happen
            logger.exception("agent_graph_recursion_limit")
            turn.route = turn.route or rules_route(message)
            recommendation = recommend(turn.results)
            attach_plan(turn, recommendation)
            composed = self._template(turn, recommendation)
            return self._outcome(turn, recommendation, composed, conversation_id)
        return final["outcome"]

    # ----- the graph ----- #

    def _build_graph(self):  # type: ignore[no-untyped-def]
        graph = StateGraph(GraphState)
        graph.add_node("router", self._node_router)
        graph.add_node("subagent", self._node_subagent)
        graph.add_node("compose", self._node_compose)
        graph.add_node("check", self._node_check)
        graph.add_node("revise", self._node_revise)
        graph.add_node("finalize", self._node_finalize)

        graph.add_edge(START, "router")
        graph.add_conditional_edges("router", self._fan_out, ["subagent", "compose"])
        graph.add_edge("subagent", "compose")  # waits for every agent of the turn
        graph.add_conditional_edges("compose", self._after_compose, ["check", "finalize"])
        graph.add_conditional_edges("check", self._after_check, ["revise", "finalize"])
        graph.add_conditional_edges("revise", self._after_revise, ["check", "finalize"])
        graph.add_edge("finalize", END)
        return graph.compile()

    def mermaid(self) -> str:
        """The graph as a Mermaid diagram, for the docs and the slides."""
        return self.graph.get_graph().draw_mermaid()

    async def _node_router(self, state: GraphState) -> dict[str, Any]:
        turn = state["turn"]
        started = time.monotonic()
        routed = await self._bounded(
            route(
                self.llm,
                turn.message,
                turn.deadline,
                use_model=self.config.mode == "multi",
                history=turn.history,
            ),
            turn,
            keep_s=COMPOSER_RESERVE_S,
        )
        turn.route = routed or rules_route(turn.message)
        turn.mark(f"router[{turn.route.source}]", started, "ok" if routed else "timeout")
        runner = ToolRunner(
            self.toolbox,
            turn.user_id,
            turn.results,
            turn.route.amount,
            turn.route.item,
            scam_review=partial(guard.review, self.llm, turn.deadline),
        )
        return {"runner": runner}

    def _fan_out(self, state: GraphState) -> Hashable | list[Send]:
        """One `Send` per routed agent (run in parallel), or straight to compose."""
        turn = state["turn"]
        assert turn.route is not None
        if not turn.route.agents:
            return "compose"
        names = list(turn.route.agents) if self.config.mode == "multi" else [SINGLE.name]
        return [
            Send("subagent", {"turn": turn, "runner": state["runner"], "agent": name})
            for name in names
        ]

    async def _node_subagent(self, state: GraphState) -> dict[str, Any]:
        name = state["agent"]
        spec = SINGLE if name == SINGLE.name else AGENTS[name]
        finding = await self._subagent(spec, state["turn"], state["runner"])
        return {"findings": [finding]}

    async def _node_compose(self, state: GraphState) -> dict[str, Any]:
        turn = state["turn"]
        turn.findings = list(state.get("findings", []))
        recommendation = recommend(turn.results)
        attach_plan(turn, recommendation)
        if (
            turn.route is not None
            and not turn.route.agents
            and (turn.route.intent not in CHATTY_INTENTS or turn.route.third_party)
        ):  # forbidden, someone else's data: always the same safe words
            return {"recommendation": recommendation,
                    "composed": self._template(turn, recommendation)}  # fmt: skip
        started = time.monotonic()
        blocks = await self._bounded(compose(self.llm, turn, recommendation), turn, keep_s=0.3)
        turn.mark("composer", started, "ok" if blocks else "template")
        if not blocks:
            return {"recommendation": recommendation,
                    "composed": self._template(turn, recommendation)}  # fmt: skip
        return {"recommendation": recommendation, "blocks": blocks}

    def _after_compose(self, state: GraphState) -> str:
        return "finalize" if state.get("composed") is not None else "check"

    async def _node_check(self, state: GraphState) -> dict[str, Any]:
        report, problems = await self._problems(
            state["turn"], state["blocks"], state["recommendation"]
        )
        attempt = _Composed(state["blocks"], report, state["revisions"], problems=problems)
        return {"attempts": [*state["attempts"], attempt]}

    def _after_check(self, state: GraphState) -> str:
        attempts = state["attempts"]
        last = attempts[-1]
        if not last.problems or state["revisions"] >= MAX_REVISIONS:
            return "finalize"
        if len(attempts) >= 2 and len(last.problems) >= len(attempts[-2].problems):
            return "finalize"  # this revision did not reduce the problems: stop early
        return "revise"

    async def _node_revise(self, state: GraphState) -> dict[str, Any]:
        turn = state["turn"]
        revisions = state["revisions"] + 1
        last = state["attempts"][-1]
        started = time.monotonic()
        revised = await self._bounded(
            compose(self.llm, turn, state["recommendation"], last.problems, last.blocks),
            turn,
            keep_s=0.3,
        )
        turn.mark(f"composer_revise_{revisions}", started, "ok" if revised else "template")
        return {"revisions": revisions, "blocks": revised}

    def _after_revise(self, state: GraphState) -> str:
        return "check" if state.get("blocks") else "finalize"

    async def _node_finalize(self, state: GraphState) -> dict[str, Any]:
        turn = state["turn"]
        recommendation = state["recommendation"]
        composed = state.get("composed") or self._settle(
            turn, recommendation, state["attempts"], state["revisions"]
        )
        return {
            "outcome": self._outcome(turn, recommendation, composed, state.get("conversation_id"))
        }

    # ----- choosing and shaping the answer ----- #

    def _template(
        self, turn: TurnState, recommendation: Recommendation | None, revisions: int = 0
    ) -> _Composed:
        r = turn.results
        blocks = template_blocks(turn, recommendation)
        report = verify(blocks, r.evidence, recommendation, r.decision, r.scam)
        return _Composed(blocks, report, revisions, fallback=True)

    def _settle(
        self,
        turn: TurnState,
        recommendation: Recommendation | None,
        attempts: list[_Composed],
        revisions: int,
    ) -> _Composed:
        """
        The answer once the revisions are over. The last attempt if it passed everything;
        else a grounded answer only the judge objected to (the latest); else the blocks
        that passed the verifier (exit "partial"); else the template.
        """
        if attempts and not attempts[-1].problems:
            return attempts[-1]
        for attempt in reversed(attempts):
            if attempt.report.ok:
                attempt.revisions = revisions
                return attempt
        r = turn.results
        if attempts:
            best = min(reversed(attempts), key=lambda a: len(a.report.problems))
            kept = best.report.kept_blocks()
            if kept:
                kept_report = verify(kept, r.evidence, recommendation, r.decision, r.scam)
                return _Composed(kept, kept_report, revisions, partial=True)
        return self._template(turn, recommendation, revisions)

    def _outcome(
        self,
        turn: TurnState,
        recommendation: Recommendation | None,
        composed: _Composed,
        conversation_id: str | None,
    ) -> TurnOutcome:
        assert turn.route is not None
        exit_ = _exit(turn, composed)
        blocks = composed.blocks
        scam = turn.results.scam
        if scam is not None and scam.risk == "high":  # handoff: always the safe way out
            hotline = HOTLINE_EN if turn.language == "en" else load_policy().hotline_vi
            blocks = [*blocks, AnswerBlock(text=hotline)]
        response = ChatResponse(
            conversation_id=conversation_id or f"c_{uuid.uuid4().hex[:12]}",
            answer_blocks=blocks,
            recommendation=recommendation,
            alternatives=turn.results.options,
            plan=turn.results.plan,
            cards=_cards(turn),
            evidence=turn.results.evidence,
            meta=ChatMeta(
                claims_total=composed.report.claims_total,
                claims_grounded=composed.report.claims_grounded,
                regenerated=composed.revisions > 0,
                fallback=composed.fallback,
                tools_called=turn.results.tools_called,
                latency_ms=turn.elapsed_ms(),
                exit=exit_,
                revisions=composed.revisions,
                steps=[
                    ChatStep(name=s.name, status=s.status, start_ms=s.start_ms, end_ms=s.end_ms)
                    for s in turn.steps
                ],
            ),
        )
        logger.info(
            "agent_turn mode=%s intent=%s agents=%s exit=%s timeline=%s latency_ms=%d "
            "grounded=%d/%d revisions=%d fallback=%s",
            self.config.mode, turn.route.intent, ",".join(turn.route.agents) or "-", exit_,
            turn.timeline(), response.meta.latency_ms, composed.report.claims_grounded,
            composed.report.claims_total, composed.revisions, composed.fallback,
        )  # fmt: skip
        return TurnOutcome(response, turn.route, turn.results)

    # ----- step 2: one sub-agent ----- #

    async def _subagent(self, spec: AgentSpec, state: TurnState, runner: ToolRunner) -> Finding:
        cfg = self.config
        assert state.route is not None
        started = time.monotonic()
        budget = max(1.0, min(cfg.subagent_timeout_s, state.remaining_s() - COMPOSER_RESERVE_S))
        status = "ok"
        try:
            finding = await asyncio.wait_for(
                run_agent(
                    self.llm,
                    name=spec.name,
                    role=spec.role,
                    system=load_prompt(spec.prompt),
                    task=agent_task(state.route, state.message),
                    tools=spec.tools,
                    runner=runner,
                    deadline=started + budget,
                    max_rounds=cfg.max_tool_rounds,
                ),
                timeout=budget,
            )
        except TimeoutError:
            finding, status = Finding(spec.name, "failed"), "timeout"

        # What the answer cannot do without, done by code if the model did not
        ensures = (
            [spec.ensure]
            if spec.ensure is not None
            else [AGENTS[name].ensure for name in state.route.agents]
        )
        try:
            for ensure in ensures:
                if ensure is not None:
                    await ensure(runner, state.results, state.route)
        except Exception:
            logger.exception("agent_ensure_failed agent=%s", spec.name)
            finding.status, status = "failed", "error"
        if finding.status == "partial" and status == "ok":
            status = "partial"
        state.mark(spec.name, started, status)
        return finding

    # ----- steps 3-5: composer, verifier, judge, with at most 2 revisions ----- #

    async def _problems(
        self, state: TurnState, blocks: list[AnswerBlock], recommendation: Recommendation | None
    ) -> tuple[VerifyReport, list[str]]:
        """The verifier's report, and every problem (verifier first, the judge if it passed)."""
        r = state.results
        started = time.monotonic()
        report = verify(blocks, r.evidence, recommendation, r.decision, r.scam)
        state.mark("verifier", started, "ok" if report.ok else "reject")
        if not report.ok or not self.config.judge_online:
            return report, report.problems
        return report, await self._judge(state, blocks, recommendation)

    async def _judge(
        self, state: TurnState, blocks: list[AnswerBlock], recommendation: Recommendation | None
    ) -> list[str]:
        """The judge's Critical and Major problems; none when it passes or is unavailable."""
        started = time.monotonic()
        r = state.results
        decision = {
            "decision": r.decision.status if r.decision else None,
            "recommendation": recommendation.type if recommendation else None,
            "scam_risk": r.scam.risk if r.scam else None,
            # the plan code made: the answer may repeat its steps and dates
            "plan": [r.plan.summary_vi, *(step.text_vi for step in r.plan.steps)]
            if r.plan
            else None,
        }
        evidence = {e.evidence_id: e.label_vi for e in r.evidence.values()}
        category = {"scam": "scam", "forbidden": "forbidden"}.get(
            state.route.intent if state.route else "", "in_scope"
        )
        prompt = judge_prompt(
            category, state.message, "\n".join(b.text for b in blocks), decision, evidence
        )
        verdict = await self._bounded(judge(self.llm, prompt), state, keep_s=0.3)  # type: ignore[arg-type]
        failures = (
            []
            if verdict is None
            else [rule for rule, severity in judge_failures(verdict) if severity != MINOR]
        )
        state.mark("judge", started, "fail" if failures else "pass")
        if not failures or verdict is None:
            return []
        issues = [f"không có căn cứ: {claim}" for claim in verdict.unsupported_claims]
        return [*failures, *issues, f"giám khảo: {verdict.explanation}"]


def _exit(state: TurnState, composed: _Composed) -> ChatExit:
    """The exit of the turn (decisions_2811.md 2.1), the most important first."""
    route_ = state.route
    scam = state.results.scam
    if (route_ is not None and route_.intent == "forbidden") or (scam and scam.risk == "high"):
        return "handoff"
    if route_ is not None and route_.need_amount:
        return "clarify"
    if composed.fallback:
        return "template"
    if composed.partial:
        return "partial"
    if composed.revisions:
        return "revised"
    return "answered"


def _cards(state: TurnState) -> list[Card]:
    r = state.results
    cards: list[Card] = []
    if r.scam is not None:
        cards.append(Card(type="scam_alert", data=r.scam.model_dump(mode="json")))
    if r.credit is not None:
        cards.append(Card(type="credit_readiness", data=r.credit.model_dump(mode="json")))
    if r.decision is not None and r.options:
        cards.append(
            Card(
                type="plan_compare",
                data={
                    "decision": r.decision.model_dump(mode="json"),
                    "options": [o.model_dump(mode="json") for o in r.options],
                },
            )
        )
    if r.what_if:
        cards.append(
            Card(type="what_if", data={"paths": [p.model_dump(mode="json") for p in r.what_if]})
        )
    return cards


# alune/policy.yaml hotline_vi, for the English app
HOTLINE_EN = (
    "If you suspect a scam, call your wallet's or bank's official hotline right away and "
    "report it to the police (113)."
)


def build_toolbox(ml_impl: str) -> Toolbox:
    if ml_impl == "stub":
        from alune.demo.toolbox import DemoToolbox

        return DemoToolbox()
    from alune.ml.toolbox import MLToolbox

    return MLToolbox()


@lru_cache
def get_orchestrator() -> Orchestrator:
    from alune.config import get_settings
    from alune.llm.providers.registry import get_gateway

    s = get_settings()
    return Orchestrator(
        get_gateway(),
        build_toolbox(s.ml_impl),
        GraphConfig(
            mode=s.orchestration_mode,
            subagent_timeout_s=s.subagent_timeout_s,
            turn_deadline_s=s.turn_deadline_s,
            max_concurrent_chats=s.max_concurrent_chats,
            max_tool_rounds=s.max_tool_rounds,
            judge_online=s.judge_online,
        ),
    )
