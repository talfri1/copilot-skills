---
name: verify
description: Run evidence-based build, lint, typecheck, test, and runtime verification on recent changes before committing or opening a PR.
disable-model-invocation: true
---

# Verify Changes

Verify that the current changes actually build, pass checks, and work as intended using **observed command output**—never claim a change works based on reading code alone.

## Step 1: Identify What Changed
- Inspect `git status` and `git diff` (plus `git diff --cached`, or branch diff against `main`/`master` if clean).
- Summarize the changed components, entry points, and risk areas (e.g., API contract, CLI flags, UI flow, database query, config).

## Step 2: Discover the Repo's Real Verification Commands
Read the project's manifests and CI workflows (e.g., `package.json`, `Makefile`, `pyproject.toml`, `Cargo.toml`, `go.mod`, `.github/workflows/*.yml`, `AGENTS.md`) to find the exact commands the repo uses for:
1. **Build / compile / typecheck**
2. **Lint / format check**
3. **Unit & integration tests** (both targeted for changed files and full suite if fast)
4. **Runtime smoke check** (if applicable: running the CLI command, hitting a local endpoint, or exercising the changed code path)

Do not invent commands that aren't defined in the repo. Never run commands that mutate production state, push to remotes, or publish packages.

## Step 3: Execute Checks & Gather Evidence
Run the relevant checks in order (fast/targeted first, then broader):
1. Run build/typecheck and linter on affected code.
2. Run tests covering the changed code paths. If new behavior or a bug fix has no test coverage, note the gap explicitly.
3. Where safe and local, exercise the changed behavior directly (e.g., invoke the CLI with valid and edge-case inputs, or run a targeted script) and inspect the real output.

If a check fails:
- Read the full error output and distinguish between failures caused by the current diff vs. pre-existing failures.
- Fix failures caused by the current diff (or report them clearly if the user asked for a read-only check), then **re-run the failing check** to confirm it passes.

## Step 4: Verification Report
Produce a concise, evidence-backed summary:
- **Status:** `PASS`, `FAIL`, or `PARTIAL` (when some checks couldn't run locally, e.g., missing credentials or external services).
- **Commands Run:** table of exact command, exit status, and key output (pass/fail counts, warnings).
- **Coverage & Gaps:** any untested edge cases, skipped checks, or environment limits that still need CI or manual verification.
- **Ready for Commit/PR:** clear yes/no based strictly on observed results.
