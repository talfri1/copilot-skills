# copilot-skills

Curated **Agent Skills** and diagnostic workflows built for **GitHub Copilot** — bringing Claude Code-style diagnostic & quality gates (`/doctor`, `/doctor prompt-audit`, `/simplify`, `/verify`) plus Copilot-native tooling to Copilot Chat, Copilot CLI, and VS Code.

Built on the open [Agent Skills](https://agentskills.io) (`SKILL.md`) format.

## Design Philosophy

- **Explicit-only (`disable-model-invocation: true`):** Every skill runs only when you invoke its `/command`. Installing the full suite will **not** auto-trigger or interfere with your existing company instructions and coding workflows.
- **Copilot-native & multi-model aware:** Tuned for Copilot's real surfaces (`.github/copilot-instructions.md`, `.github/instructions/*.instructions.md`, `AGENTS.md`, `.github/skills/`, `.github/agents/`, `.github/hooks/`) and multi-model reality (Claude, GPT, Gemini).
- **Safe by default:** Diagnostic and config skills are read-only and propose diffs before touching any file.

## v1 Skill Suite

| Skill | Command | Category | What it does |
|---|---|---|---|
| [`prompt-audit`](./skills/prompt-audit/SKILL.md) | `/prompt-audit [path]` | Diagnostics | Audits Copilot instructions, skills, prompts, and agents for dated prompting patterns, stale repo paths/commands, cross-file contradictions, and `applyTo` glob issues. Adapted from Anthropic's [`prompt-audit.md`](https://github.com/anthropics/skills/blob/main/skills/claude-api/shared/prompt-audit.md). |
| [`copilot-doctor`](./skills/copilot-doctor/SKILL.md) | `/copilot-doctor` | Diagnostics | Full workspace setup & AI-Credit checkup: inventories all Copilot surfaces, measures always-on token footprint, validates frontmatter/globs/hooks JSON, and flags legacy `.prompt.md` files or expensive subagent model pins. |
| [`simplify`](./skills/simplify/SKILL.md) | `/simplify [path]` | Pre-commit quality | Post-implementation cleanup inspired by Claude Code's `/simplify`: reviews your current git diff across 4 angles (**reuse, simplification, efficiency, abstraction clarity**) and applies safe cleanups without changing behavior. |
| [`verify`](./skills/verify/SKILL.md) | `/verify` | Pre-commit quality | Evidence-based verification gate inspired by Claude Code's `/verify`: discovers and runs the repo's real build, typecheck, lint, test, and smoke commands on changed paths, and reports observed results before commit/PR. |
| [`hooks-setup`](./skills/hooks-setup/SKILL.md) | `/hooks-setup` | Copilot-native | Scans instruction files for deterministic guardrails (blocking `.env` edits, stopping destructive commands, auto-formatting) and proposes enforceable GitHub Copilot Agent Hooks under `.github/hooks/`. |

## Install

### Option 1: Install the full suite via Agent Skills CLI (recommended)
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
Then invoke `/prompt-audit`, `/copilot-doctor`, `/simplify`, `/verify`, or `/hooks-setup` in Copilot Chat or Copilot CLI.

### Option 3: Legacy VS Code Local harness (`.prompt.md`)
If your team still uses `.github/prompts/*.prompt.md`, copy the desired `SKILL.md` into `.github/prompts/<name>.prompt.md` and replace `disable-model-invocation: true` with `agent: agent`.

## Repository Layout

```text
copilot-skills/
├── skills/
│   ├── prompt-audit/SKILL.md
│   ├── copilot-doctor/SKILL.md
│   ├── simplify/SKILL.md
│   ├── verify/SKILL.md
│   └── hooks-setup/SKILL.md
├── .github/
│   └── prompts/                  # Local-harness wrappers
└── README.md
```

## License

MIT
