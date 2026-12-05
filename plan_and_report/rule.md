# RULE — The Alune team's workflow

> Effective 26/11/2026 for all 3 members: **Kiên** (Backend & LLM), **Tu** (ML & Data), **Tài** (Frontend & Product).
> This file **supplements** [branch_git.md](branch_git.md) (branch and commit conventions). Where the two files disagree, follow this file and update branch_git.md to match.
> The analysis of why we chose this approach is in [Appendix A](#appendix-a--analysis-why-we-chose-this-approach).

---

## 0. Seven rules to remember

1. **Nobody pushes directly to `main`.** Every change to `main` goes through a Pull Request (PR), even a one-line documentation fix.
2. **Each PR has 1 reviewer, assigned by a rotating schedule** (section 4). Forward day: Kiên → Tu → Tài → Kiên. Reverse day: Kiên → Tài → Tu → Kiên.
3. **The reviewer must run the code and be able to explain it back.** No rubber-stamp approvals.
4. **The author merges themselves** once there is an approval and CI is green, using **"Create a merge commit"**. No squash.
5. **Commits must follow `type(scope): description`**, with no `Co-authored-by` or "Generated with" line from an AI tool.
6. **Small PRs**: at most about 400 changed lines (excluding auto-generated files). At least 1 PR per person per day; don't let work pile up.
7. **Install the git hook once** after cloning: `git config core.hooksPath .githooks`. The hook blocks violations of rules 1 and 5 before they reach GitHub.

---

## 1. Lifecycle of a task

Follow the 6 steps in [branch_git.md](branch_git.md), plus the parts in **bold**.

| Step | Action | Command |
|---|---|---|
| 0 | **Pick up a task with an ID** (KI-xx, TU-xx, TA-xx in [implementation_plan.md](implementation_plan.md) section 5). If there is no ID yet, message the team before starting | |
| 1 | Sync `main` | `git checkout main` then `git pull origin main` |
| 2 | Create a branch from the latest `main` | `git checkout -b feat/tu/feature-store` |
| 3 | Code, make small commits, one thing per commit | `git add <specific file>` then `git commit -m "feat(ml): add income stability features"` |
| 4 | Update from `main` before opening the PR | `git fetch origin` then `git merge origin/main` |
| **4b** | **Run local checks** (section 3.2). All must pass | |
| 5 | Push the branch | `git push -u origin feat/tu/feature-store` |
| 6 | **Open the PR, fill in the template, assign the reviewer per today's schedule** (section 4) | GitHub → New pull request |
| **7** | **Address review feedback**: add commits on the same branch, no force push | |
| **8** | **The author merges** once the conditions are met (section 3.4). Afterwards the branch can be deleted on GitHub | |

---

## 2. Branches and commits

### 2.1 Branch name: `<type>/<member>/<feature>`
- **type:** `feat`, `fix`, `docs`, `perf`, `test` (per branch_git.md), plus **`refactor`** and **`chore`**. These two types are already in the commit type list, and the baseline already used `chore/`.
- **member:** `kien`, `tu`, `tai` (lowercase, no diacritics).
- **feature:** lowercase letters, digits, hyphens. Examples: `feat/tai/transfer-scam-card`, `fix/kien/verifier-rounding`, `test/tu/scam-eval-set`.

### 2.2 Commit message: `type(scope): description`
- **type:** `feat`, `fix`, `refactor`, `perf`, `docs`, `test`, `chore`, plus `style` and `ci`.
- **scope** should be present: `chat`, `scam`, `ml`, `credit`, `plan`, `api`, `db`, `web`, `ui`, `ci`, `deploy`...
- **description:** in English, imperative mood, subject line under 72 characters. Example: `fix(scam): quote exact message span in signals`.
- **Invalid:** `add 1 sentence`, `update`, `fix bug`, `Feat: Add thing`.
- **No attribution line for AI tools** (`Co-authored-by: Claude/Copilot/...`, `Generated with ...`). This is a team rule. The `commit-msg` hook blocks it.

### 2.3 Commit identity (affects each person's score)
The organizers also grade the commit practices of **each individual member**. A commit only counts for you when the **commit email has been added to your GitHub account**.
- Check: `git config user.name` and `git config user.email` in the repo.
- On GitHub, open one of your commits: you must see your avatar and account name. If you only see a gray plain-text name, go to **Settings → Emails** and add that email, or switch to the noreply email that GitHub provides.

---

## 3. Pull Requests

### 3.1 Size and cadence
- About 400 changed lines is the maximum. This excludes `web/lib/types.gen.ts`, `web/lib/openapi.json`, lockfiles, and notebook output.
- If larger, split it: for example PR 1 is the contract and stubs, PR 2 is the logic, PR 3 is the UI.
- Each person merges **at least 1 PR per day**. For unfinished work, merge the part that already works and leave the rest behind a feature flag or stub.

### 3.2 Must pass locally before opening a PR
| Area | Command |
|---|---|
| Backend (in `backend/`, using `.venv`) | `ruff check .` · `ruff format --check .` · `pytest -q` |
| Web (in `web/`) | `npm run lint` · `npm run typecheck` · `npm run build` |
| If you changed `schemas.py` | `python scripts/export_openapi.py` (in `backend/`), then `npm run gen:types` (in `web/`), and commit both generated files |

### 3.3 PR description
GitHub auto-fills the template from [.github/pull_request_template.md](../.github/pull_request_template.md). Fill it in completely: what the PR does, task ID, how to verify, screenshots if it is UI, whether it touches the contract, and the scheduled reviewer.

### 3.4 Merge conditions
- [ ] **Approval** from the scheduled reviewer (a PR that changes the contract needs **2 approvals**, see section 5).
- [ ] **CI is green** on GitHub.
- [ ] The branch has merged the latest `origin/main`, with no remaining conflicts.
- [ ] Every reviewer comment has been answered: either fixed, or explained why not.

**Who merges:** the author, using the **"Create a merge commit"** button. Do not use "Squash and merge". A detailed commit history is the evidence that the product was built during the competition period (Articles 12.5 and 31.1).

---

## 4. Rotating review

### 4.1 Two directions of rotation
Let **A = Kiên, B = Tu, C = Tài**.

| Direction | Kiên's PR | Tu's PR | Tài's PR |
|---|---|---|---|
| **Forward** (A → B → C → A) | Tu reviews | Tài reviews | Kiên reviews |
| **Reverse** (A → C → B → A) | Tài reviews | Kiên reviews | Tu reviews |

After 2 days, each person has reviewed the code of **both other people**, and each person has received reviews from both.

### 4.2 Schedule (by the day the PR is opened, Vietnam time)
| Day | 26/11 Wed | 27/11 Thu | 28/11 Fri | 29/11 Sat | 30/11 Sun | 01/12 Mon | 02/12 Tue | 03/12 Wed |
|---|---|---|---|---|---|---|---|---|
| Direction | Forward | Reverse | Forward | Reverse | Forward | Reverse | Forward | Reverse |

Easy-to-remember rule: **even days forward, odd days reverse.** 01/12 is an odd day, so it runs in reverse. A PR **keeps the reviewer assigned when it was opened**, even after the day changes.

### 4.3 Response time
| Period | Regular PR | PR blocking others |
|---|---|---|
| 26–29/11 | Same day (PR opened before 21:00) | 2 hours |
| 30/11 – 03/12 (close to freeze and submission) | 2 hours | 1 hour |

If a reviewer is busy, **say so immediately** in the group. If the deadline passes with no response, the author reassigns the PR to the third person and states the reason in the PR.

### 4.4 What the reviewer must do
The goal of review here has 2 parts: catching bugs, and **making sure everyone understands the others' code**. So approve only after completing all 4 tasks:

1. **Run it:** check out the branch locally (`git fetch` then `git checkout <branch>`), run the tests, and open the app if it is UI.
2. **Read against the checklist:**
   - *Process:* branch name, commit messages, no secrets or `.env`, CI green.
   - *Contract:* responses match `schemas.py`; money is an integer VND; time is ISO 8601.
   - *Product principles:* the LLM does not compute numbers itself; every claim has an `evidence_id`; the AI does not carry out money-related actions on its own; no PII is sent to the LLM.
   - *Quality:* tests exist for the new code; errors are handled; no dead code or debug `print` left.
3. **Ask about whatever you don't understand.** "What is this part for?" is a valid question. The author should answer with a code comment if the answer would help later readers.
4. **Write a review summary** (mandatory, even when there is no feedback):
   ```
   Summary: This PR <does what, 1–2 sentences in the reviewer's own words>.
   Checked: <which tests were run, what was tried by hand>.
   Concerns: <open risks or questions, or "none">.
   ```

**The reviewer is not required to be an expert in that area.** When Tài reviews Tu's ML code, he doesn't need to evaluate the algorithm. Tài needs to understand the input, output, how to run it, whether there are tests, and whether he can explain it back. If deeper expertise is needed, the reviewer adds the area owner as a **secondary reviewer** (approval not required).

### 4.5 Teach-back at the 21:00 sync
Each person spends **2 minutes** presenting **1 PR by someone else** that they reviewed that day. The PR owner only adds something if there is a mistake. Total 6 minutes.

Reason: at the finals (11/12), the technical judges may ask **anyone** about **any part**. After about 8 days, everyone will have explained both others' code themselves many times.

### 4.6 Exceptions
| Case | What to do |
|---|---|
| PR that changes the **contract** (section 5) | Needs approval from **both other people** |
| PR that only changes docs in `plan_and_report/` | Approval from any 1 person. If it changes scope or decisions, report it at the sync |
| Urgent incident (`main` CI red, URL down) | `fix/...` PR, whoever is online reviews within 30 minutes. The scheduled reviewer looks again afterwards and leaves a summary |
| Reviewer absent past the deadline | Reassign to the third person, state the reason in the PR |

---

## 5. Shared areas and contracts

Each person owns their own directory (implementation_plan.md section 1). **The following files are contracts**; touching them affects the whole team:

| File | Why |
|---|---|
| `backend/alune/schemas.py` | The JSON shape between backend and web |
| `backend/alune/ml/service.py` | The interface between backend and ML |
| DB models and migrations | Shared data structure |
| `web/lib/openapi.json`, `web/lib/types.gen.ts` | Auto-generated from `schemas.py`, **do not edit by hand** |
| `.github/workflows/`, `.githooks/` | Shared process |
| `plan_and_report/implementation_plan.md` section 3 | The description of the contract |

**Process for changing a contract:**
1. Message the team first: what to change, and why.
2. Make a separate PR (`refactor/<member>/contract-...`) containing only the contract change, plus the corresponding fixtures and stubs.
3. Needs **2 approvals**.
4. After merging, notify the team so everyone runs `git merge origin/main`.

**Do not edit files in someone else's directory** without asking. If you urgently need to, message the directory owner first and assign them as reviewer.

---

## 6. Using AI tools (Claude, ChatGPT, Copilot...)

- **Allowed.** Record the tool name in the list that goes into the README section "AI tools used" (Article 28.4 of the rules).
- **No AI attribution line** in commits or PR descriptions. Some tools add this line automatically, so check before committing. The hook blocks it if it remains.
- **The committer is responsible** for AI-generated code. Reviewers review it like normal code.
- **Do not paste** API keys, `.env` files, `kaggle.json`, raw data with restrictive terms, or real personal data into AI tools.
- Anyone using Claude Code can create their own `CLAUDE.md` locally (already in `.gitignore`) and point it at this file.

---

## 7. Rule-enforcement tools

| Layer | What it blocks | Status |
|---|---|---|
| **`commit-msg` hook** ([.githooks/commit-msg](../.githooks/commit-msg)) | Subject with wrong format or longer than 72 characters; AI attribution line | Available, **each person installs once** |
| **`pre-push` hook** ([.githooks/pre-push](../.githooks/pre-push)) | Push to `main`; wrong branch name; branch containing commits that violate the convention | Available, installed with the same command |
| **PR template** | Missing description, missing verification steps, forgotten reviewer | Available, auto-filled by GitHub |
| **CI** ([.github/workflows/ci.yml](../.github/workflows/ci.yml)) | Lint, tests, build, contract drift | Running |
| **Branch protection for `main`** | Merging without approval or with red CI; direct push to `main` from a machine without the hook | **Not enabled yet**, see Appendix A3 |

**Install the hook** (run once in the repo directory; on Windows, Git Bash or PowerShell both work):
```bash
git config core.hooksPath .githooks
```
Test: `git commit --allow-empty -m "test"` must be blocked. The hook can be bypassed with `--no-verify`. **Do not use `--no-verify`** unless the whole team agrees.

---

## 8. Milestones and phase rules

| Phase | What can be merged |
|---|---|
| Until 22:00 30/11 | Any kind of PR |
| 22:00 30/11 → 18:00 03/12 (**feature freeze**) | Only `fix/`, `docs/`, `test/`, `perf/`. `feat/` PRs need the whole team's agreement |
| From 18:00 03/12 (**submitted**) | **No merging, no deploying** (Article 31.4). Add the `submission` tag, turn off auto-deploy |
| 04/12 → 11/12 | Only monitor uptime and the LLM budget. No code changes |

---

## 9. When something goes wrong

| Incident | What to do |
|---|---|
| Conflict on `git merge origin/main` | Resolve it locally. For conflicts in someone else's file, call them to fix it together |
| Red CI on a PR | The author fixes it before asking for review. Do not merge when CI is red |
| Accidentally pushed to `main` | **Do not force push.** Tell the team immediately. If it needs to be undone, make a `git revert` PR |
| Accidentally committed a secret (API key, `.env`) | **Revoke the key immediately** on the provider's page, then tell Kiên. Deleting the commit is not enough, because the key is already in the history |
| Stuck for more than 1 hour | Ask in the group; don't sit alone |

---

## Appendix A — Analysis: why we chose this approach

### A1. Current state of the repo (27/11)
- **`main` is not protected.** `main` has changed 4 times without a PR: 3 direct merges (Kiên's 2 foundation branches and Tu's LLM gateway branch, which the team decided to do to keep up with the schedule) and 1 commit pushed directly to `main`. At that time no tool blocked it.
- **3/24 commits on `main` do not follow the format** (`add 1 sentence`, `more clarity about this app`, `add plan_and_report/project_overview.md`). The cause was the lack of a hook as a reminder, not intent.
- **The old review pairing piled work onto Kiên.** Per implementation_plan.md section 1, Kiên reviewed both Tu's and Tài's PRs, while Tài reviewed no one. Result: Tài did not read backend and ML code, and Kiên became a bottleneck.
- **branch_git.md still has some gaps:**
  - The branch type list lacks `chore` and `refactor`, even though they are in the commit types and the baseline already used `chore/`.
  - The branch name template has extra spaces (`<member-name> / <feature-name>`).
  - It mentions "the PR template (Section 5 below)" but there is no Section 5.
  - The examples come from another project (`bfs-solver`, `pygame-ui`).
  - It doesn't say who merges, how to merge, or whether CI is required.

  This file and the PR template fill those gaps. branch_git.md should also be updated to match.

### A2. Comparison of review approaches
| Approach | Pros | Cons |
|---|---|---|
| Fixed pairs (old approach) | Reviewer has the right expertise, fast | Concentrates load, knowledge doesn't spread across the team, some people never review |
| **Forward/reverse rotation by day (chosen)** | Each person reads both others' code; even load; the team doesn't depend on 1 person | Reviewer may lack the expertise to catch deep bugs; switching days breaks context continuity |
| Every PR needs 2 reviewers | Widest knowledge coverage | Double the review time, slow exactly when time is tightest |
| Whole team reviews together (mob) | Best shared understanding | Hard to schedule alongside class schedules |

**Compensating for the drawbacks of rotation:**
- Lack of expertise → the checklist requires "understand and be able to run it" rather than "evaluate the algorithm", and there is a secondary expert reviewer when needed (4.4).
- Contract PRs are where bugs are most expensive → 2 approvals are mandatory (4.6).
- Broken context continuity → a PR keeps the reviewer assigned when opened (4.2); the 21:00 teach-back reconnects it (4.5).

**Why switch direction by day rather than by milestone:** only 8 days remain. Switching by milestone (M2, M3...) would mean each direction runs only 1–2 times, and one person might not read the other's code for 3–4 days in a row.

### A3. The biggest gap: `main` is not locked
- Hooks only run on machines where they are installed, and can be bypassed with `--no-verify`. The real barrier must be on GitHub.
- According to GitHub's documentation, **branch protection and rulesets for private repos require the GitHub Pro plan or higher**. This repo is private, so the Free plan cannot enable them.
- The fix: the repo owner (Kiên) signs up for the **GitHub Student Developer Pack** (free for students, includes GitHub Pro). Then enable for `main`:
  - Require PRs, 1 approval (for contract PRs, remind each other to get 2).
  - CI must be green.
  - Forbid force push, forbid branch deletion.
  - Do not let admins bypass.
- If there is no Pro yet: rely on hooks plus team discipline. We could add a CI step that checks the commit messages of every PR so that errors show red on GitHub (not done yet, needs team agreement).
- Re-check in the repo's **Settings → Branches**, because GitHub's plans and features may change.

### A4. Time cost
If each person opens 2–3 PRs/day, each person also reviews about 2–3 PRs/day. With PRs under 400 lines, each PR takes 20–30 minutes, i.e. about **1–1.5 hours/day/person**, plus 6 minutes of teach-back. About 15% of working time. In return:
- Integration bugs are caught early (this is the biggest risk of 3 people working in parallel on a shared contract).
- No one is the single bottleneck: if one person is sick for 1 day, the other 2 still understand that part.
- The whole team can answer finals questions about every part of the product.
- A clean, even commit history for all 3 people, matching the criteria the organizers said they would consider.

**How to keep the cost low:** small PRs are the biggest lever. Reviewing 3 PRs × 150 lines is faster and more thorough than reviewing 1 PR of 450 lines.

### A5. Remaining risks
| Risk | Sign | Response |
|---|---|---|
| Perfunctory review (approving without reading) | Generic review summary, approval after 2 minutes | Teach-back exposes it immediately; remind at the sync |
| Review becomes a bottleneck near the deadline | PR waits past the deadline in section 4.3 | Reassign to the third person; split into smaller PRs |
| Hook not installed | Commits with wrong format show up in a PR | Reviewer reminds; enable branch protection (A3) |
| Changing the process midway causes confusion | Asking "who reviews today" | Fixed schedule in section 4.2, also written into the PR template |
