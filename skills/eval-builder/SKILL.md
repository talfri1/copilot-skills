---
name: eval-builder
description: Build code review evals from past bugs in git history, measure recall and noise across repeat runs, and tune REVIEW.md or Copilot review instructions without overfitting.
disable-model-invocation: true
---

# Code Review Eval Builder

Evaluate how well AI code review catches your repository's real past bugs, measure review noise on healthy PRs, and test changes to `REVIEW.md` (or Copilot review instructions) before merging. Adapted from Anthropic's `/eval-builder` workflow for GitHub Copilot.

**Safety & cost gates:**
- **Do not create or edit repository files** (`dataset.json`, `REVIEW.md`, `.github/copilot-instructions.md`, or `.instructions.md`) until the user confirms the cases or proposed rule diff.
- **Confirm before running an eval batch:** State the exact number of review runs (`cases × trials`, default `3` trials per PR), the model, and that repeat reviews consume Copilot AI Credits—wait for user approval before starting.
- **No future spoilers:** During each review replay, inspect **only** the historical diff (`base_sha..head_sha` via `eval-builder.py export-diff`) and files at `head_sha` (`git show <head_sha>:<path>`). Never inspect later fix/revert commits, PR comments, issue trackers, or expected findings during the review pass.
- **Keep holdout sealed:** Once the dataset reaches 20 bug PRs, ~1/3 is held out automatically. Never inspect per-case holdout details while tuning rules—use aggregate holdout scores only as a final check.

All dataset management, git mining, majority-vote scoring, holdout splitting, and statistical comparisons are handled by the zero-dependency helper script `<scripts>/eval-builder.py` (typically `.github/skills/eval-builder/scripts/eval-builder.py` or `skills/eval-builder/scripts/eval-builder.py`).

## Step 0: Check Mode & Prerequisites
1. Inspect current state:
   ```bash
   python3 <scripts>/eval-builder.py status
   ```
   This detects `.github/code-review/eval/` (or an existing `.claude/code-review/eval/`), checks whether the repo is a shallow clone, reports dataset counts and holdout state, and hashes active review instructions (`REVIEW.md`, `.github/copilot-instructions.md`, `.github/instructions/*.instructions.md`, `AGENTS.md`, `CLAUDE.md`).
2. If `is_shallow_clone` is `true`, warn the user that git history is truncated and recommend `git fetch --unshallow` before mining past bugs.
3. Route by request and state:
   - If the user passed `classifier <name>` (e.g., `/eval-builder classifier change_risk`), follow **Classifier Mode** below.
   - If no dataset exists yet (or the user asks to **build / grow** the test set), follow **Phase 1**.
   - If a dataset exists and the user asks to **run**, **score**, **inspect misses**, or **tune `REVIEW.md`**, jump to **Phase 2** or **Phase 3**.

## Phase 1: Build or Grow the Test Set
1. Ask the user whether they want to point to specific incident PRs/issues/commits, or mine git history alone.
2. Run the read-only git miner (default `--limit 3` on a first run; raise `--limit` when growing the set):
   ```bash
   python3 <scripts>/eval-builder.py mine --limit 3
   ```
3. Inspect the candidate diffs (`git show <fix_sha>` and `git diff <base_sha>..<head_sha>`) to verify each candidate bug and summarize what the introducing PR got wrong. Pair them with similar healthy PRs (comparable file area and diff size, with no known bug).
4. Present the candidates to the user and ask them to **confirm every case**—a revert is not always a bug, and a healthy PR may contain an undetected bug.
5. Only after user approval, initialize the eval folder and add each confirmed case:
   ```bash
   python3 <scripts>/eval-builder.py init
   python3 <scripts>/eval-builder.py add-case \
     --id pr-142 --kind bug --base-sha <base> --head-sha <head> --fix-sha <fix> \
     --title "<short title>" --finding "<file>::<concise bug description>"
   python3 <scripts>/eval-builder.py add-case \
     --id pr-148 --kind healthy --base-sha <base> --head-sha <head> --title "<short title>"
   ```
   Remind the user they can commit `.github/code-review/eval/` to share the test set with their team.

## Phase 2: Run the Eval & Score Recall vs. Noise
1. Confirm the run plan with the user before executing: number of cases, trials per case (default `3` at high effort), active model, and active review instruction files.
2. Keep the model, effort, and instruction files fixed across the run.
3. For each `(case_id, trial)` (use isolated read-only subagents if available so trials do not bleed context into each other):
   - **Review pass (blind):** Run `eval-builder.py export-diff <case_id>` and load the repo's current review instructions (`REVIEW.md`, `.github/copilot-instructions.md`, and matching `.github/instructions/*.instructions.md`). Optionally read surrounding file context at `head_sha` via `git show <head_sha>:<path>`. Do **not** read `dataset.json` or any commit after `head_sha`.
   - Classify each review finding as `important` (breaks behavior, leaks data, security/correctness defect, or blocks rollback) or `nit` / `info` (style, naming, minor polish).
   - **Grading pass (separate from review):** Match each trial's comments against the case's known `findings` IDs (`matched_finding_ids`).
4. Persist and score the run:
   ```bash
   python3 <scripts>/eval-builder.py record-run \
     --label baseline-1 --model "<model-name>" --trials 3 --input <trials.json>
   ```
5. Present the two core scores clearly:
   - **Recall:** `X of Y findings caught` — a known bug counts as caught **only** when strictly more than half of its PR's reviews (`≥ 2 of 3`) flag it as **`important`**. Catching a bug only as a `nit` counts as a miss.
   - **Noise:** `N comments per review of a healthy PR, M of them important` — counts all comments on healthy PRs (including nits and pre-existing issues), **excluding** comments the user explicitly labels as real bugs.
6. Offer two follow-ups:
   - Inspect missed bugs on the `tune` split to see why review missed them.
   - List important comments on healthy PRs (`eval-builder.py list-healthy-important <run_id>`) so the user can label genuine bugs (`eval-builder.py label-real-bug <case_id> --summary "<text>"`) and remove them from noise.

## Phase 3: Baseline Spread, Growing the Set & Tuning `REVIEW.md`
1. **Grow before trusting rule edits:** Three bug PRs are great for a first run, but aim for **at least 20 bug-introducing PRs and ~20 healthy PRs** before judging `REVIEW.md` changes. At 20 bug PRs, `eval-builder.py` automatically locks ~1/3 into a sealed `holdout` split so you can detect overfitting.
2. **Measure baseline spread:** Before editing any rules, run the eval **twice unchanged** (`baseline-1` and `baseline-2`) with the same model and test set so you know the natural run-to-run spread.
3. **Propose one concrete rule at a time:** For a missed bug class on the `tune` split, propose a single focused rule in root `REVIEW.md` (which both GitHub Copilot Code Review and Claude Code read) or in `.github/copilot-instructions.md` / a path-scoped `.github/instructions/*.instructions.md`:
   - Name the **code pattern**, **what to check**, and **severity** (e.g., *"When a route loads or mutates a record by request ID, verify tenant/user ownership; report missing checks as Important."*).
   - Avoid vague rules (*"check for security issues"*) and avoid over-specific rules that memorize one past PR.
   - Wait for user approval before editing the instruction file.
4. **Re-run and compare:** Run the eval again with the same model and test set, then compare:
   ```bash
   python3 <scripts>/eval-builder.py compare <baseline-1> <candidate> \
     --split tune --baseline-pair <baseline-2>
   ```
   Report:
   - Whether recall or noise moved **by more than chance** (McNemar / sign test + baseline spread check) and the recommendation (`keep`, `revert`, `inconclusive`, or `grow_dataset`).
   - **Which comments disappeared** if noise dropped—verify no real bugs were silently suppressed.
   - Once a rule looks good on `tune` (and the dataset has ≥ 20 bug PRs), check **aggregate `holdout` scores** (`--split holdout`) once before merging.

## Classifier Mode (`/eval-builder classifier <name>`)
To evaluate a custom PR approval or risk classifier (using criteria or ordinal labels such as `low` / `medium` / `high` or `approve` / `needs-human`):
1. Pick past PRs with the user and record each expected label with `eval-builder.py add-case --kind classifier --classifier-name <name> --expected-label <label>`.
2. After user approval of the review count, replay the classifier 3 times per PR on spoiler-free diffs (`export-diff`) and save trials with `predicted_label` via `record-run`.
3. Report majority-vote accuracy (`Right X of Y answers (Z%)`) and list wrong cases (`case_id (predicted, expected = ...)`). Adjust classifier instructions in the working tree and re-run to verify fixes.

## Practical Caveats
- **Local proxy vs. hosted PR review:** Hosted GitHub Copilot Code Review runs its own agentic pipeline (reading `REVIEW.md`, `.github/copilot-instructions.md`, `.github/instructions/*.instructions.md`, `AGENTS.md`, and `CLAUDE.md` from the PR's head branch), so live GitHub PR comments can differ from local eval scores.
- **Diff review is not runtime verification:** Review evals measure static diff defect detection; pair them with automated tests or runtime/browser verification checks for behavior that only surfaces when the app runs.
