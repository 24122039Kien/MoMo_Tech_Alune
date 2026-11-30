"""
The agent graph of one chat turn (implementation_plan.md 13.2, decisions_2811.md 2.1):

    router -> sub-agents IN PARALLEL -> composer -> verifier -> (judge) -> ChatResponse
                                           ^____________|  at most 2 revisions

A fixed DAG in plain asyncio. decisions_2811.md section 1 keeps this graph and cuts the
rewrite in LangGraph; implementation_plan.md 13.2 allows "asyncio.gather / LangGraph Send".
The only cycles are the bounded agent loop and the bounded revision loop; the assistant
never acts (actions wait for the user, alune/actions.py), and every step also runs without
a model. Bounds (13.4):
- each sub-agent: `max_tool_rounds` and `subagent_timeout_s`; on timeout the code still
  runs the calls the answer needs (`ensure`), so a slow model costs words, not decisions;
- the whole turn: `turn_deadline_s`; the router, the agents and the composer are cut at
  it, so the answer (the template, at worst) comes before the deadline;
- composer <- verifier/judge: at most 2 revisions, stopping early when a revision does not
  reduce the number of problems;
- `max_concurrent_chats` turns at once; more are answered "busy" at once.

Every turn ends in one of six exits (`meta.exit`): answered, revised, partial, clarify,
template, handoff.
"""

import asyncio
import logging
import time
import uuid
from collections.abc import Coroutine
from dataclasses import dataclass, field
from functools import lru_cache, partial
from typing import Any, Literal, TypeVar

from alune.errors import AluneError
from alune.llm.agents.base import LLM, run_agent
from alune.llm.agents.composer import compose, recommend, template_blocks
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


class Orchestrator:
    def __init__(self, llm: LLM, toolbox: Toolbox, config: GraphConfig | None = None):
        self.llm = llm
        self.toolbox = toolbox
        self.config = config or GraphConfig()
        self._active = 0

    async def run_turn(
        self,
        user_id: str,
        message: str,
        conversation_id: str | None = None,
        history: list[dict[str, str]] | None = None,
        user_name: str | None = None,
    ) -> ChatResponse:
        return (await self.run(user_id, message, conversation_id, history, user_name)).response

    async def run(
        self,
        user_id: str,
        message: str,
        conversation_id: str | None = None,
        history: list[dict[str, str]] | None = None,
        user_name: str | None = None,
    ) -> TurnOutcome:
        if self._active >= self.config.max_concurrent_chats:
            raise AluneError(
                "Alune đang bận, bạn thử lại sau vài giây nhé.", code="busy", status_code=503
            )
        self._active += 1
        try:
            return await self._turn(user_id, message, conversation_id, history or [], user_name)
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
    ) -> TurnOutcome:
        cfg = self.config
        state = TurnState(
            user_id,
            message,
            time.monotonic() + cfg.turn_deadline_s,
            history=history,
            user_name=user_name,
        )

        started = time.monotonic()
        routed = await self._bounded(
            route(
                self.llm,
                message,
                state.deadline,
                use_model=cfg.mode == "multi",
                history=history,
            ),
            state,
            keep_s=COMPOSER_RESERVE_S,
        )
        state.route = routed or rules_route(message)
        state.mark(f"router[{state.route.source}]", started, "ok" if routed else "timeout")

        runner = ToolRunner(
            self.toolbox,
            user_id,
            state.results,
            state.route.amount,
            state.route.item,
            scam_review=partial(guard.review, self.llm, state.deadline),
        )
        if state.route.agents:
            if cfg.mode == "multi":
                specs = [AGENTS[name] for name in state.route.agents]
                state.findings = list(
                    await asyncio.gather(*(self._subagent(s, state, runner) for s in specs))
                )
            else:
                state.findings = [await self._subagent(SINGLE, state, runner)]

        recommendation = recommend(state.results)
        composed = await self._compose(state, recommendation)
        exit_ = _exit(state, composed)
        blocks = composed.blocks
        scam = state.results.scam
        if scam is not None and scam.risk == "high":  # handoff: always the safe way out
            blocks = [*blocks, AnswerBlock(text=load_policy().hotline_vi)]

        response = ChatResponse(
            conversation_id=conversation_id or f"c_{uuid.uuid4().hex[:12]}",
            answer_blocks=blocks,
            recommendation=recommendation,
            alternatives=state.results.options,
            cards=_cards(state),
            evidence=state.results.evidence,
            meta=ChatMeta(
                claims_total=composed.report.claims_total,
                claims_grounded=composed.report.claims_grounded,
                regenerated=composed.revisions > 0,
                fallback=composed.fallback,
                tools_called=state.results.tools_called,
                latency_ms=state.elapsed_ms(),
                exit=exit_,
                revisions=composed.revisions,
                steps=[
                    ChatStep(name=s.name, status=s.status, start_ms=s.start_ms, end_ms=s.end_ms)
                    for s in state.steps
                ],
            ),
        )
        logger.info(
            "agent_turn mode=%s intent=%s agents=%s exit=%s timeline=%s latency_ms=%d "
            "grounded=%d/%d revisions=%d fallback=%s",
            cfg.mode,
            state.route.intent,
            ",".join(state.route.agents) or "-",
            exit_,
            state.timeline(),
            response.meta.latency_ms,
            composed.report.claims_grounded,
            composed.report.claims_total,
            composed.revisions,
            composed.fallback,
        )
        return TurnOutcome(response, state.route, state.results)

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

    async def _compose(self, state: TurnState, recommendation: Recommendation | None) -> _Composed:
        r = state.results

        def template(revisions: int = 0) -> _Composed:
            blocks = template_blocks(state, recommendation)
            report = verify(blocks, r.evidence, recommendation, r.decision, r.scam)
            return _Composed(blocks, report, revisions, fallback=True)

        if state.route is not None and not state.route.agents and (
            state.route.intent not in CHATTY_INTENTS
        ):  # forbidden: always the same safe words
            return template()

        started = time.monotonic()
        blocks = await self._bounded(compose(self.llm, state, recommendation), state, keep_s=0.3)
        state.mark("composer", started, "ok" if blocks else "template")
        if not blocks:
            return template()

        report, problems = await self._problems(state, blocks, recommendation)
        attempts = [_Composed(blocks, report, problems=problems)]
        revisions = 0
        while problems and revisions < MAX_REVISIONS:
            revisions += 1
            started = time.monotonic()
            revised = await self._bounded(
                compose(self.llm, state, recommendation, problems, blocks), state, keep_s=0.3
            )
            state.mark(f"composer_revise_{revisions}", started, "ok" if revised else "template")
            if not revised:
                break
            new_report, new_problems = await self._problems(state, revised, recommendation)
            attempts.append(_Composed(revised, new_report, revisions, problems=new_problems))
            if not new_problems:
                return attempts[-1]
            if len(new_problems) >= len(problems):  # no better than the last one: stop early
                break
            blocks, problems = revised, new_problems

        # No attempt passed everything. A grounded answer only the judge objected to is kept
        # (the latest); otherwise the blocks that passed the verifier (exit "partial").
        for attempt in reversed(attempts):
            if attempt.report.ok:
                attempt.revisions = revisions
                return attempt
        best = min(reversed(attempts), key=lambda a: len(a.report.problems))
        kept = best.report.kept_blocks()
        if kept:
            kept_report = verify(kept, r.evidence, recommendation, r.decision, r.scam)
            return _Composed(kept, kept_report, revisions, partial=True)
        return template(revisions)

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
