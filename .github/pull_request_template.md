## What This PR Does
<!-- 1–3 sentences. Include task ID: KI-xx / TU-xx / TA-xx -->

Task:

## How to Test
- [ ] Backend: `ruff check .` · `ruff format --check .` · `pytest -q`
- [ ] Web: `npm run lint` · `npm run typecheck` · `npm run build`
- [ ] Not applicable (docs-only change)

Manual test steps:

## Screenshots
<!-- Required for UI changes. Remove this section if not applicable -->

## Contracts
- [ ] No contract changes
- [ ] Modified `schemas.py` / `ml/service.py` / DB → notified the team, regenerated `openapi.json` + `types.gen.ts`, **requires 2 approvals**

## Reviewer by Rotation Schedule
<!--
Even day = Forward: Kiên → Tu, Tu → Tài, Tài → Kiên
Odd day  = Reverse: Kiên → Tài, Tài → Tu, Tu → Kiên
Details: plan_and_report/rule.md section 4
-->
Today: Forward / Reverse → reviewer:

## Pre-PR Self-Check
- [ ] Branch name `<type>/<member>/<feature>`
- [ ] Commits formatted as `type(scope): description`, no AI tool co-author attribution lines
- [ ] Merged latest `origin/main` (`git merge origin/main`), no remaining conflicts
- [ ] No secrets, `.env`, `kaggle.json`, or raw data
