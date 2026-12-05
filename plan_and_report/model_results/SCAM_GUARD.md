# Scam Guard: Three Layers in the App (29/11/2026)

Code: `backend/alune/scam/` (`guard.py` merges results). Supersedes the conclusion in `EDA.md` section 4.

| Layer | When It Runs | What It Can Do |
|---|---|---|
| 1. Rules (`rules.py`, `rules.yaml`) | Every message | Sets the initial level. If flagged **high**, stops and does not call the LLM |
| 2. LLM (`llm.py`, role `scam`) | Messages not flagged high by rules | Can only **escalate** the level: `high` → high; uncertain → medium; uncertain promotional/ad → unchanged |
| 3. Small model (`classifier.py`) | LLM fails to respond | Can only escalate from low to **medium** |

- Phone numbers and sequences of 8 or more digits are masked before **layer 2** sends the message to the LLM. The graph's router, sub-agents, and composer still receive the original message.
- Quotes from the LLM are only shown when they appear verbatim in the message.

## Measurements (`backend/eval/reports/scam_guard.md`)

Deduplicated SMS test set, 504 messages, 85 scam or spam:

| Scenario | High Alert: precision / recall / false positive rate | Medium or Above: precision / recall / false positive rate |
|---|---|---|
| Rules only | 0.96 / 0.31 / 0.2% | 0.79 / 0.53 / 2.9% |
| Rules + LLM | 0.77 / 0.84 / 5.0% | 0.58 / 0.84 / 12.4% |
| Rules + small model (LLM down) | 0.96 / 0.31 / 0.2% | 0.70 / 0.95 / 8.1% |

22 Alune scenarios (13 scam), rules + LLM: high alert catches 13/13 with zero false positives.

## How the LLM Policy Was Chosen

Evaluated 5 policies on 150 messages sampled randomly from **train** (`scam_policy.md`). Raising a high alert when the LLM outputs
`is_scam` and `risk = high`: precision 0.87, recall 0.92, false positive rate 4.5%.

## Limitations

- The test set was previously inspected when measuring rules and LLM separately, so the numbers above are not strictly blind.
- Label 1 in the dataset includes spam messages, not just scams.
- The 22 scenarios are small in number and written by the team.
- The "medium or above" level has a 12% false positive rate: medium only prompts the user to verify, and does not block transfers.
- Not yet evaluated on real student chat messages.
