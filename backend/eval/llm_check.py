"""
Does every model of llm_providers.yaml answer with our keys, within the token limit its
role uses? One small call per (role, model): about a dozen calls of the daily quota.

    cd backend
    python -m eval.llm_check
    python -m eval.llm_check --roles router scam
"""

import argparse
import asyncio
import sys

from pydantic import BaseModel

from alune.llm.providers import TEMPLATE, ChatRequest, Gateway
from alune.llm.providers.registry import get_gateway

# The max_tokens each caller of the role sends (graph agents, scam benchmark). A model
# that thinks before answering may spend a small limit and return nothing.
MAX_TOKENS = {"router": 150, "subagent": 500, "composer": 700, "judge": None, "scam": 300}


class Answer(BaseModel):
    answer: str


async def check(gateway: Gateway, roles: list[str]) -> list[dict]:
    rows = []
    for role in roles:
        chain = gateway.roles[role]
        for link in [x for x in chain if x.provider != TEMPLATE]:
            gateway.roles[role] = [link]  # this model alone, no fallback to hide a failure
            result = await gateway.chat(
                role,
                ChatRequest(
                    messages=[
                        {
                            "role": "user",
                            "content": "Sinh viên có 500.000đ, tiền trọ 1.200.000đ. "
                            "Còn thiếu bao nhiêu? Trả lời một câu ngắn.",
                        }
                    ],
                    response_schema=Answer,
                    temperature=0,
                    max_tokens=MAX_TOKENS.get(role),
                    operation="llm_check",
                ),
            )
            rows.append(
                {
                    "role": role,
                    "model": link.label,
                    "ok": not result.is_template,
                    "latency_ms": result.latency_ms,
                    "tokens_out": result.output_tokens,
                    "detail": result.parsed.answer
                    if isinstance(result.parsed, Answer)
                    else "; ".join(result.skipped),
                }
            )
        gateway.roles[role] = chain
    return rows


async def main_async(roles: list[str] | None) -> int:
    gateway = get_gateway()
    try:
        rows = await check(gateway, roles or list(gateway.roles))
    finally:
        await gateway.aclose()
    for r in rows:
        status = "OK  " if r["ok"] else "FAIL"
        print(
            f"{status} {r['role']:<9} {r['model']:<32} {r['latency_ms']:>6} ms "
            f"out={r['tokens_out']:<4} {r['detail'][:100]}"
        )
    return 0 if rows and all(r["ok"] for r in rows) else 1


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Vietnamese answers on a Windows console
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--roles", nargs="+", choices=sorted(MAX_TOKENS))
    raise SystemExit(asyncio.run(main_async(parser.parse_args().roles)))


if __name__ == "__main__":
    main()
