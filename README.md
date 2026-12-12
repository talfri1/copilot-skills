# agent-skills

Reusable [Agent Skills](https://agentskills.io) and agentic workflows for **GitHub Copilot**, **VS Code**, and **Claude Code**.

## Available Skills

| Skill | Invocation | Description |
|---|---|---|
| [`prompt-audit`](./skills/prompt-audit/SKILL.md) | `/prompt-audit [path]` | Audits GitHub Copilot instructions (`.github/copilot-instructions.md`, `.github/instructions/*.instructions.md`, `AGENTS.md`), skills, prompts, and custom agents for dated prompting patterns, stale repo paths/commands, cross-file contradictions, and `applyTo` glob issues. Adapted from Anthropic's [`prompt-audit.md`](https://github.com/anthropics/skills/blob/main/skills/claude-api/shared/prompt-audit.md) for Copilot's customization surface and multi-model environment. |

## Usage

### Option 1: Install via the Agent Skills CLI
```bash
npx skills add talfri1/agent-skills
```

### Option 2: Copy into a repository (GitHub Copilot / VS Code)
For the **Copilot harness** (recommended), copy the skill folder into your repo:
```bash
mkdir -p .github/skills/prompt-audit
curl -fsSL https://raw.githubusercontent.com/talfri1/agent-skills/main/skills/prompt-audit/SKILL.md \
  -o .github/skills/prompt-audit/SKILL.md
```
Then run `/prompt-audit` (or `/prompt-audit .github/`) in Copilot Chat.

If you are still on VS Code's legacy **Local harness** (`.prompt.md`), copy [`skills/prompt-audit/SKILL.md`](./skills/prompt-audit/SKILL.md) to `.github/prompts/prompt-audit.prompt.md` and replace `disable-model-invocation: true` with `agent: agent`.

### Option 3: Copy into Claude Code
```bash
mkdir -p .claude/skills/prompt-audit
curl -fsSL https://raw.githubusercontent.com/talfri1/agent-skills/main/skills/prompt-audit/SKILL.md \
  -o .claude/skills/prompt-audit/SKILL.md
```

## Structure

```text
agent-skills/
├── skills/
│   └── prompt-audit/
│       └── SKILL.md          # Canonical Agent Skill (Copilot, VS Code, Claude Code)
├── .github/
│   └── prompts/
│       └── prompt-audit.prompt.md
└── README.md
```

## License

MIT
