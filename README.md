# copilot-skills

Agent Skills and diagnostic workflows built for **GitHub Copilot** — starting with **`/prompt-audit`**, bringing Claude Code's `/doctor prompt-audit` to Copilot instructions, skills, prompts, and custom agents.

Built on the open [Agent Skills](https://agentskills.io) (`SKILL.md`) format supported natively by GitHub Copilot and VS Code.

## Skills

| Skill | Command | What it does |
|---|---|---|
| [`prompt-audit`](./skills/prompt-audit/SKILL.md) | `/prompt-audit [path]` | Audits `.github/copilot-instructions.md`, `.github/instructions/*.instructions.md`, `AGENTS.md`, `.github/skills/`, `.github/prompts/`, and `.github/agents/` for dated prompting patterns, stale repo paths/commands, cross-file contradictions, always-on token bloat, and `applyTo` glob issues. Proposes diffs without auto-editing. |

### What `/prompt-audit` checks
- **Dated prompt text:** `CRITICAL`/`MUST`/`NEVER` pressure spam, obsolete "think step by step" / `<scratchpad>` scaffolds, over-specified choreography, and walls of prohibitions without rationale.
- **Repo rot & contradictions:** Hardcoded file paths, scripts, or CLI flags that no longer exist in the repo, plus conflicting rules across `copilot-instructions.md`, `AGENTS.md`, and `.instructions.md` files (using `git blame` to check provenance before proposing removals).
- **Copilot-specific hygiene:** Dead or overly broad `applyTo` globs (`**/*`), always-on bloat in `copilot-instructions.md` that belongs in path-scoped instructions or on-demand skills, bloated `SKILL.md` trigger descriptions, and over-permissive `.agent.md` tool allowlists.
- **Explicit keep list:** Preserves domain/team context, fragile operation scripts, and security/compliance controls.

Adapted from Anthropic's [`prompt-audit.md`](https://github.com/anthropics/skills/blob/main/skills/claude-api/shared/prompt-audit.md) for GitHub Copilot's customization surface and multi-model environment (Claude, GPT, Gemini).

## Install

### Option 1: Agent Skills CLI (recommended)
```bash
npx skills add talfri1/copilot-skills
```

### Option 2: Drop directly into your repo (Copilot harness)
```bash
mkdir -p .github/skills/prompt-audit
curl -fsSL https://raw.githubusercontent.com/talfri1/copilot-skills/main/skills/prompt-audit/SKILL.md \
  -o .github/skills/prompt-audit/SKILL.md
```
Then open Copilot Chat and run:
```text
/prompt-audit
```
Or scope it to a specific directory:
```text
/prompt-audit .github/
```

### Option 3: Legacy VS Code Local harness (`.prompt.md`)
If your team still uses `.github/prompts/*.prompt.md`, copy [`skills/prompt-audit/SKILL.md`](./skills/prompt-audit/SKILL.md) to `.github/prompts/prompt-audit.prompt.md` and replace `disable-model-invocation: true` with `agent: agent`.

## Repository Layout

```text
copilot-skills/
├── skills/
│   └── prompt-audit/
│       └── SKILL.md                   # Canonical Copilot Agent Skill
├── .github/
│   └── prompts/
│       └── prompt-audit.prompt.md     # Local-harness wrapper
└── README.md
```

## License

MIT
