# copilot-skills

Curated **Agent Skills** and diagnostic workflows built for **GitHub Copilot** — bringing Claude Code-style diagnostics, review evals & cleanup (`/doctor`, `/doctor prompt-audit`, `/eval-builder`, `/simplify`) plus Copilot-native guardrail tooling to Copilot Chat, Copilot CLI, and VS Code.

Built on the open [Agent Skills](https://agentskills.io) (`SKILL.md`) format.

## Design Philosophy

- **Explicit-only (`disable-model-invocation: true`):** Every skill runs only when you invoke its `/command`. Installing the full suite will **not** auto-trigger or interfere with your existing instructions and coding workflows.
- **Copilot-native & multi-model aware:** Tuned for Copilot's real surfaces (`.github/copilot-instructions.md`, `.github/instructions/*.instructions.md`, `REVIEW.md`, `AGENTS.md`, `.github/skills/`, `.github/agents/`, `.github/hooks/`) and multi-model reality (Claude, GPT, Gemini).
- **Safe by default:** Diagnostic/setup/eval skills never write repo files or run multi-trial eval batches without explicit approval; `/simplify` only applies behavior-preserving cleanups scoped to your current diff.

## Skills

| Skill | Command | What it does |
|---|---|---|
| [`prompt-audit`](./skills/prompt-audit/SKILL.md) | `/prompt-audit [path]` | Audits Copilot instructions, skills, prompts, and agents for dated prompting patterns, stale repo paths/commands, cross-file contradictions, and `applyTo` glob issues. Adapted from Anthropic's [`prompt-audit.md`](https://github.com/anthropics/skills/blob/main/skills/claude-api/shared/prompt-audit.md). |
| [`copilot-doctor`](./skills/copilot-doctor/SKILL.md) | `/copilot-doctor` | Full workspace setup & AI-Credit checkup: inventories all Copilot surfaces, measures always-on token footprint, validates frontmatter/globs/hooks JSON, and flags legacy `.prompt.md` files or expensive subagent model pins. |
| [`hooks-setup`](./skills/hooks-setup/SKILL.md) | `/hooks-setup` | Scans instruction files for deterministic guardrails (blocking `.env` edits, stopping destructive commands, auto-formatting) and proposes enforceable GitHub Copilot Agent Hooks under `.github/hooks/`. |
| [`control-session`](./skills/control-session/SKILL.md) | `/control-session` | FirstMate-style single Control Session for VS Code Copilot Chat: stays strictly read-only via a `preToolUse` hook, dispatches parallel `Ship Worker` (isolated git worktree) and `Scout Worker` (read-only) subagents, and tracks restart-proof disk state with a zero-token watcher. |
| [`eval-builder`](./skills/eval-builder/SKILL.md) | `/eval-builder [classifier <name>]` | Universal code review eval harness adapted from Anthropic's [`/eval-builder`](https://code.claude.com/docs/en/eval-builder): mines past bug-introducing + healthy PRs from git history, materializes spoiler-free diffs/snapshots (`checkout-snapshot --init-clean-git`), normalizes any review output (SARIF, GitHub PR JSON, generic JSON, Markdown), scores majority-vote **Recall** & **Noise** with a sealed 1/3 holdout at 20+ bug PRs, and statistically compares `REVIEW.md` rules, custom review agents, harnesses, or models. |
| [`simplify`](./skills/simplify/SKILL.md) | `/simplify [path]` | Post-implementation diff cleanup inspired by Claude Code's `/simplify`: reviews your current git diff across 4 angles (**reuse, simplification, efficiency, abstraction clarity**) and applies safe cleanups without changing behavior. |

## Install

### Option 1: Install via Agent Skills CLI (recommended)
```bash
npx skills add talfri1/copilot-skills
```
Or install a single skill:
```bash
npx skills add talfri1/copilot-skills --skill prompt-audit
```

### Option 2: Drop directly into your repo (Copilot harness)
Copy any folder from [`skills/`](./skills/) into your repository's `.github/skills/` directory—for example:
```bash
mkdir -p .github/skills/prompt-audit
curl -fsSL https://raw.githubusercontent.com/talfri1/copilot-skills/main/skills/prompt-audit/SKILL.md \
  -o .github/skills/prompt-audit/SKILL.md
```
Then invoke `/prompt-audit`, `/copilot-doctor`, `/hooks-setup`, `/control-session`, `/eval-builder`, or `/simplify` in Copilot Chat or Copilot CLI.

### Option 3: Legacy VS Code Local harness (`.prompt.md`)
If your team still uses `.github/prompts/*.prompt.md`, copy the desired `SKILL.md` into `.github/prompts/<name>.prompt.md` and replace `disable-model-invocation: true` with `agent: agent`.

## Validation & Evals

- **CI Validation:** Every push and PR runs `python3 scripts/validate-skills.py` to check YAML frontmatter, naming conventions, description token budgets, and prompt wrapper links, plus `python3 -m unittest discover -s tests` for bundled scripts.
- **Behavioral Evals:** See [`evals/`](./evals/README.md) for planted-issue fixture repos (`evals/fixtures/`) and precision/recall rubrics (`evals/cases/*.json`) you can run on-demand across Claude, GPT, and Gemini in Copilot.

## Repository Layout

```text
copilot-skills/
├── skills/
│   ├── prompt-audit/SKILL.md
│   ├── copilot-doctor/SKILL.md
│   ├── hooks-setup/SKILL.md
│   ├── simplify/SKILL.md
│   ├── eval-builder/
│   │   ├── SKILL.md
│   │   └── scripts/              # eval-builder.py (miner, scorer, holdout, stats)
│   └── control-session/
│       ├── SKILL.md
│       ├── assets/agents/        # Control Session, Ship Worker, Scout Worker
│       ├── assets/hooks/         # Optional workspace sessionStart hook
│       └── scripts/              # control-session.py + guard-controller.py
├── .github/
│   ├── prompts/                  # Local-harness wrappers
│   └── workflows/validate.yml    # Deterministic CI checks
├── evals/
│   ├── fixtures/                 # Planted-issue test repos
│   ├── cases/                    # Precision & recall rubrics
│   └── README.md
├── tests/
│   ├── test_control_session.py
│   └── test_eval_builder.py
├── scripts/
│   └── validate-skills.py
└── README.md
```

## License

MIT
