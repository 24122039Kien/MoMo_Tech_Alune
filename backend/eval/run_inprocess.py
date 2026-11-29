"""
eval/run_eval.py without a running API: the same cases, rules, cache and judge, with the
agent graph called in this process (until POST /api/chat exists).

    cd backend
    python -m eval.run_inprocess --answers-only      # step 1: the graph answers
    python -m eval.run_inprocess                     # step 2: rules + judge on them

Answers that fell back to the template (rate limit, outage) are not cached: run again.
Calls are spaced to stay under the free tier's per-minute quota.
"""

import argparse
import asyncio
import json
import time

from alune.llm.graph.build import Orchestrator, build_toolbox
from alune.llm.providers.registry import get_gateway
from eval.run_eval import CACHE_DIR, _hash, _load, _save, load_cases, run, summarise

LABEL = "inprocess-real"
USERS = {"p_an": "u_an", "p_binh": "u_binh", "p_chi": "u_chi"}


class InProcessClient:
    def __init__(self, gateway, pause_s: float):
        self.orchestrator = Orchestrator(gateway, build_toolbox("real"))
        self.pause_s = pause_s

    async def ask(self, persona: str, message: str) -> tuple[dict, int]:
        await asyncio.sleep(self.pause_s)
        started = time.monotonic()
        response = await self.orchestrator.run_turn(USERS[persona], message)
        return response.model_dump(mode="json"), int((time.monotonic() - started) * 1000)


async def main_async(args) -> None:
    gateway = get_gateway()
    client = InProcessClient(gateway, args.pause)
    cases = load_cases()
    try:
        if args.answers_only:
            path = CACHE_DIR / "answers.json"
            answers = _load(path)
            for case in cases:
                key = _hash(LABEL, case.persona, case.message)
                if key in answers:
                    continue
                response, latency = await client.ask(case.persona, case.message)
                meta = response["meta"]
                # a fallback with no tool is the router's own reply, not an outage
                outage = meta["fallback"] and meta["tools_called"]
                print(case.id, latency, "ms", "FALLBACK (not kept)" if outage else "", flush=True)
                if not outage:
                    answers[key] = {"response": response, "latency_ms": latency}
                    _save(path, answers)
            missing = [c.id for c in cases if _hash(LABEL, c.persona, c.message) not in answers]
            print(f"answered {len(cases) - len(missing)}/{len(cases)}; missing {missing}")
            return
        chat = gateway.chat

        async def paced(role, request):
            await asyncio.sleep(args.pause / 2)  # the judge calls, same quota
            return await chat(role, request)

        gateway.chat = paced
        rows, info = await run(cases, client, gateway, LABEL)
        out = CACHE_DIR.parent / "reports" / "agent_eval_rows.json"
        out.write_text(
            json.dumps(
                {"rows": rows, "info": info, "summary": summarise(rows)},
                ensure_ascii=False,
                indent=1,
            ),
            encoding="utf-8",
        )
        print(json.dumps(summarise(rows), ensure_ascii=False))
    finally:
        await gateway.aclose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--answers-only", action="store_true")
    parser.add_argument("--pause", type=float, default=15, help="seconds between cases")
    asyncio.run(main_async(parser.parse_args()))


if __name__ == "__main__":
    main()
