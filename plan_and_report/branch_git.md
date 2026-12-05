The `main` branch contains the starter templates; each member's task is to pull it and fill in the templates (adding or editing necessary/related files and folders as needed).

Branch naming must follow this convention:


<branch-type>/<member-name> / <feature-name>
Branch type prefixes:
feat/: Developing a new algorithm or feature (e.g., feat/nam/bfs-solver, feat/hiep/core-state, feat/hung/pygame-ui).
fix/: Fixing a logic or algorithm bug (e.g., fix/tuan/visited-cycle-dfs).
docs/: Writing reports, updating README (e.g., docs/an/heuristic-proof).
perf/: Optimizing runtime or memory (e.g., perf/tuan/priority-queue-ucs).
test/: Writing test case datasets or benchmark scripts (e.g., test/an/benchmark-script).

Commit messages must follow this convention:
<type>(<scope>): <short description of the action taken>

Components:
type (Required):
feat: Add a new feature/algorithm.
fix: Fix a bug.
refactor: Rewrite code to be cleaner/more optimal without changing logic or adding features.
perf: Performance optimization (reduce RAM, speed up execution).
docs: Update documentation, docstrings, Markdown files.
test: Add new maps, new test cases.
chore: Environment configuration, libraries in requirements.txt.
scope (Optional but recommended): Name of the affected module or algorithm (e.g., core, bfs, astar, gui, state, metrics).
description: Concise, under 72 characters, using imperative mood or directly describing the action.

Atomic Commits: Break work into small pieces. Each commit should solve exactly 1 small issue (e.g., commit 1 implements the queue, commit 2 handles path backtracking).
Do not commit broken code: Before committing, make sure the file has no syntax errors that would crash the program.


Note: Evaluation criteria will also consider each member's commit practices.


Sample Workflow (Reference):
Whenever starting a new task, members should follow this exact sequence of commands:
Step 1: Sync source code from the latest `main`
Bash
git checkout main
git pull origin main

Step 2: Create a new branch for the assigned feature
Bash
git checkout -b feat/ten-thuat-toan

Step 3: Code and commit locally on your machine
After completing a function or a small feature:
Bash
git status
git add src/solvers/bfs.py
git commit -m "feat(bfs): implement queue exploration logic"

Step 4: Update your branch with the latest `main` before submitting
(To detect and resolve source code conflicts locally before creating a PR)
Bash
git fetch origin
git merge origin/main
# If there is a conflict, open the conflicted file to resolve it, then git commit

Step 5: Push the branch to GitHub
Bash
git push -u origin feat/ten-thuat-toan

Step 6: Create a Pull Request (PR) and tag your Mentor
Go to the GitHub repository UI and click New Pull Request:
Base branch: main
Compare branch: feat/ten-thuat-toan
Fill out the description using the PR template (Section 5 below).
Reviewers: Select the exact member assigned as your reviewing Mentor.

No co-authored by Claude line
