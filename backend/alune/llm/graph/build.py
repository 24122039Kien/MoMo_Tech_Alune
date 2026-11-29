"""
The agent graph of one chat turn (implementation_plan.md 13.2):

    router -> sub-agents IN PARALLEL -> composer -> verifier -> (judge) -> ChatResponse
                                           ^____________|  at most one retry

A fixed DAG in plain asyncio rather than LangGraph: the only cycle is the bounded
composer retry, the only "human in the loop" is a confirmation card the frontend shows
(the assistant never acts), and every step must also run without a model. Bounds (13.4):
- each sub-agent: `max_tool_rounds` and `subagent_timeout_s`; on timeout the code still
  runs the calls the answer needs (`ensure`), so a slow model costs words, not decisions;
- the whole turn: `turn_deadline_s`, handed to every model call as an absolute deadline;
- composer <- verifier/judge: one retry in total, counted in code;
- `max_concurrent_chats` turns at once; more are answered "busy" at once.
"""

import asyncio
import logging
import time
import uuid
from dataclasses import dataclass
from functools import lru_cache, partial
from typing import Literal

from alune.errors import AluneError
from alune.llm.agents.base import LLM, run_agent
from alune.llm.agents.composer import compose, recommend, template_blocks
from alune.llm.agents.router import route
from alune.llm.agents.subagents import AGENTS, SINGLE, AgentSpec, agent_task
from alune.llm.graph.state import Finding, TurnState
from alune.llm.judge import judge, judge_passes, judge_prompt
from alune.llm.prompts import load_prompt
from alune.llm.tools import Toolbox, ToolRunner
from alune.llm.verifier import VerifyReport, verify
from alune.scam import guard
from alune.schemas import AnswerBlock, Card, ChatMeta, ChatResponse, Recommendation

logger = logging.getLogger("alune.agents")

# Seconds kept for the composer and the verifier after the sub-agents
COMPOSER_RESERVE_S = 6.0


@dataclass(frozen=True)
class GraphConfig:
    mode: Literal["single", "multi"] = "multi"
    subagent_timeout_s: float = 10.0
    turn_deadline_s: float = 25.0
    max_concurrent_chats: int = 10
    max_tool_rounds: int = 4
    judge_online: bool = False


class Orchestrator:
    def __init__(self, llm: LLM, toolbox: Toolbox, config: GraphConfig | None = None):
        self.llm = llm
        self.toolbox = toolbox
        self.config = config or GraphConfig()
        self._active = 0

    async def run_turn(
        self, user_id: str, message: str, conversation_id: str | None = None
    ) -> ChatResponse:
        if self._active >= self.config.max_concurrent_chats:
            raise AluneError(
                "Alune đang bận, bạn thử lại sau vài giây nhé.", code="busy", status_code=503
            )
        self._active += 1
        try:
            return await self._turn(user_id, message, conversation_id)
        finally:
            self._active -= 1

    async def _turn(self, user_id: str, message: str, conversation_id: str | None) -> ChatResponse:
        cfg = self.config
        state = TurnState(user_id, message, time.monotonic() + cfg.turn_deadline_s)

        started = time.monotonic()
        state.route = await route(self.llm, message, state.deadline, use_model=cfg.mode == "multi")
        state.mark(f"router[{state.route.source}]", started)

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
        blocks, report, regenerated, fallback = await self._compose(state, recommendation)

        response = ChatResponse(
            conversation_id=conversation_id or f"c_{uuid.uuid4().hex[:12]}",
            answer_blocks=blocks,
            recommendation=recommendation,
            alternatives=state.results.options,
            cards=_cards(state),
            evidence=state.results.evidence,
            meta=ChatMeta(
                claims_total=report.claims_total,
                claims_grounded=report.claims_grounded,
                regenerated=regenerated,
                fallback=fallback,
                tools_called=state.results.tools_called,
                latency_ms=state.elapsed_ms(),
            ),
        )
        logger.info(
            "agent_turn mode=%s intent=%s agents=%s timeline=%s latency_ms=%d grounded=%d/%d "
            "regenerated=%s fallback=%s",
            cfg.mode, state.route.intent, ",".join(state.route.agents) or "-", state.timeline(),
            response.meta.latency_ms, report.claims_grounded, report.claims_total,
            regenerated, fallback,
        )  # fmt: skip
        return response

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

    # ----- steps 3-5: composer, verifier, judge ----- #

    async def _compose(
        self, state: TurnState, recommendation: Recommendation | None
    ) -> tuple[list[AnswerBlock], VerifyReport, bool, bool]:
        """The answer blocks, the final verifier report, regenerated, fallback."""
        results = state.results

        def check(blocks: list[AnswerBlock]) -> VerifyReport:
            return verify(blocks, results.evidence, recommendation, results.decision, results.scam)

        def template() -> tuple[list[AnswerBlock], VerifyReport]:
            blocks = template_blocks(state, recommendation)
            return blocks, check(blocks)

        canned = state.route is not None and not state.route.agents
        started = time.monotonic()
        blocks = None if canned else await compose(self.llm, state, recommendation)
        state.mark("composer", started, "ok" if blocks else "template")
        if not blocks:
            return (*template(), False, True)

        started = time.monotonic()
        report = check(blocks)
        state.mark("verifier", started, "ok" if report.ok else "reject")
        problems = report.problems

        if report.ok and self.config.judge_online:
            problems = await self._judge(state, blocks, recommendation)

        if not problems:
            return blocks, report, False, False

        # The one retry of the turn, shared by the verifier and the judge
        started = time.monotonic()
        retried = await compose(self.llm, state, recommendation, problems, blocks)
        state.mark("composer_retry", started, "ok" if retried else "template")
        if retried:
            retry_report = check(retried)
            if retry_report.ok:
                return retried, retry_report, True, False
            kept = retry_report.kept_blocks()
            if kept:
                return kept, check(kept), True, False
        if report.ok:  # the judge objected but the first answer was grounded: keep it
            return blocks, report, True, False
        return (*template(), True, True)

    async def _judge(
        self, state: TurnState, blocks: list[AnswerBlock], recommendation: Recommendation | None
    ) -> list[str]:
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
        verdict = await judge(
            self.llm,  # type: ignore[arg-type]  # the gateway, or a fake in tests
            judge_prompt(category, state.message, "\n".join(b.text for b in blocks),
                         decision, evidence),
        )  # fmt: skip
        passed = verdict is None or judge_passes(verdict)
        state.mark("judge", started, "pass" if passed else "fail")
        if passed or verdict is None:
            return []
        issues = [f"không có căn cứ: {claim}" for claim in verdict.unsupported_claims]
        return issues + [f"giám khảo: {verdict.explanation}"]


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
