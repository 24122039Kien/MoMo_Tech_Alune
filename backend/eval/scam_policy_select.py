# ruff: noqa: E501 (Markdown table rows)
"""
How should the LLM's verdict raise Scam Guard's risk? Chosen on a sample of the TRAINING
split, never on the test split (the benchmark showed that "is_scam" alone flags about
half of the ordinary SMS, mostly as spam_ads).

    cd backend
    python -m eval.scam_policy_select --sample 150        # about 15 minutes at 10/min

Writes eval/reports/scam_policy.md. Answers are cached like the benchmark's.
"""

import argparse
import asyncio
import json
import random

import httpx

from alune.llm.providers.registry import get_gateway
from eval.scam_llm_benchmark import (
    CACHE_FILE,
    DATA,
    REPORTS,
    cache_key,
    classify_all,
    read_csv,
    scores,
)

SEED = 42

# verdict -> does Scam Guard raise a HIGH alert / at least a MEDIUM one
POLICIES = {
    "high: is_scam and risk=high": lambda v: v["is_scam"] and v["risk"] == "high",
    "high: is_scam, risk=high, not spam_ads": lambda v: (
        v["is_scam"] and v["risk"] == "high" and v["scam_type"] != "spam_ads"
    ),
    "medium+: is_scam (any)": lambda v: v["is_scam"],
    "medium+: is_scam, not spam_ads": lambda v: v["is_scam"] and v["scam_type"] != "spam_ads",
    "medium+: is_scam, not (spam_ads below high)": lambda v: (
        v["is_scam"] and (v["scam_type"] != "spam_ads" or v["risk"] == "high")
    ),
}


async def main_async(args) -> None:
    with httpx.Client(timeout=60) as client:
        train = read_csv(client.get(f"{DATA}/train.csv").raise_for_status().text)
    train = list(dict.fromkeys(train))
    sample = random.Random(SEED).sample(train, args.sample)

    gateway = get_gateway()
    chain = [link.label for link in gateway.roles["scam"]]
    cache = json.loads(CACHE_FILE.read_text(encoding="utf-8")) if CACHE_FILE.exists() else {}
    CACHE_FILE.parent.mkdir(exist_ok=True)
    try:
        await classify_all(gateway, [m for m, _ in sample], cache, chain, 4, None, args.rpm)
    finally:
        CACHE_FILE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
        await gateway.aclose()

    answered = [
        (label, v)
        for m, label in sample
        if (a := cache.get(cache_key(chain, m))) and (v := a["verdict"])
    ]
    rows = []
    for name, policy in POLICIES.items():
        r = scores([(label, bool(policy(v))) for label, v in answered])
        rows.append(
            f"| {name} | {r['precision']:.3f} | {r['recall']:.3f} | {r['false_positive_rate']} |"
        )
    report = f"""# Scam Guard: choosing how the LLM verdict raises the risk

Random sample of {args.sample} messages of the training split (seed {SEED}, exact duplicates
removed); {len(answered)} answered; {sum(label for label, _ in answered)} labelled scam or spam.
Chain `{" -> ".join(chain)}`.

| Policy | Precision | Recall | False positive rate |
|---|---|---|---|
{chr(10).join(rows)}
"""
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "scam_policy.md").write_text(report, encoding="utf-8")
    print(report)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--sample", type=int, default=150)
    parser.add_argument("--rpm", type=float, default=10)
    asyncio.run(main_async(parser.parse_args()))


if __name__ == "__main__":
    main()
