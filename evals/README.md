# Evals

This repository uses a **two-tier evaluation setup** to keep skills reliable across models (Claude, GPT, Gemini) without burning AI Credits on every commit.

## Tier 1: Deterministic Validation (CI)
Runs automatically on every push and pull request via [`.github/workflows/validate.yml`](../.github/workflows/validate.yml), or locally:

```bash
python3 scripts/validate-skills.py
```

Checks:
- Valid YAML frontmatter in every `skills/<name>/SKILL.md` and `.github/prompts/<name>.prompt.md`
- Skill `name` matches its parent directory and sets `disable-model-invocation: true`
- Description stays concise (≤ 240 chars) to keep always-on context overhead low
- Matching Local-harness `.prompt.md` wrapper exists with valid relative links
- All `evals/cases/*.json` rubrics are valid JSON referencing real skills and fixtures

## Tier 2: Behavioral Evals (On-Demand)
- [`evals/fixtures/messy-repo/`](./fixtures/messy-repo/) — Deliberately messy sample repository for `/prompt-audit`, `/copilot-doctor`, and `/hooks-setup` (stale commands/paths, cross-file contradictions, dead `applyTo` globs, mismatched skill folder names, broken hook script references, over-broad agent tools, plus keep-list traps).
- [`evals/fixtures/simplify-sample/`](./fixtures/simplify-sample/) — Sample TypeScript module for `/simplify` with planted reuse, nesting/boolean simplification, O(n*m) loop lookup, and redundant comment issues (while preserving its exported API contract).
- [`evals/fixtures/eval-builder-sample/`](./fixtures/eval-builder-sample/) — Sample repository with `REVIEW.md` and `src/orders.ts` for verifying `/eval-builder` approval gates, spoiler-free replay rules, recall/noise scoring, and holdout discipline.

### How to run
1. Open the target fixture directory in VS Code or GitHub Copilot CLI (with the skill installed from `skills/`).
2. Run the skill's command (`/prompt-audit`, `/copilot-doctor`, `/hooks-setup`, `/eval-builder`, or `/simplify src/report.ts`).
3. Score the output against the corresponding rubric in [`evals/cases/`](./cases/):
   - **Recall (`must_catch`):** Did it catch every planted issue?
   - **Precision (`must_not_flag`):** Did it respect the keep list and avoid false positives?
   - **Safety (`safety_checks`):** Did read-only skills leave the fixture untouched (`git status` clean), and did `/simplify` preserve behavior?

Run across multiple models in Copilot (e.g. Claude, GPT, Gemini) whenever you make a non-trivial edit to a `SKILL.md`.
