#!/usr/bin/env python3
"""Deterministic validator for copilot-skills SKILL.md, .prompt.md, and eval rubrics."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = ROOT / "skills"
PROMPTS_DIR = ROOT / ".github" / "prompts"
EVAL_CASES_DIR = ROOT / "evals" / "cases"

MAX_DESCRIPTION_CHARS = 240
FRONTMATTER_RE = re.compile(r"\A---\n(.*?)\n---\n(.*)\Z", re.DOTALL)
LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def parse_frontmatter(path: Path) -> tuple[dict[str, str], str, list[str]]:
    errors: list[str] = []
    text = path.read_text(encoding="utf-8")
    match = FRONTMATTER_RE.match(text)
    if not match:
        return {}, "", [f"{path.relative_to(ROOT)}: missing or malformed YAML frontmatter"]

    raw_fm, body = match.group(1), match.group(2)
    fields: dict[str, str] = {}
    for line in raw_fm.splitlines():
        if not line.strip() or line.strip().startswith("#"):
            continue
        if ":" not in line:
            errors.append(f"{path.relative_to(ROOT)}: invalid frontmatter line: {line!r}")
            continue
        key, val = line.split(":", 1)
        fields[key.strip()] = val.strip().strip("'\"")
    return fields, body.strip(), errors


def validate_skills() -> list[str]:
    errors: list[str] = []
    skill_dirs = sorted(p for p in SKILLS_DIR.iterdir() if p.is_dir())
    if not skill_dirs:
        return ["skills/: no skill directories found"]

    for skill_dir in skill_dirs:
        skill_file = skill_dir / "SKILL.md"
        rel = skill_file.relative_to(ROOT)
        if not skill_file.exists():
            errors.append(f"{skill_dir.relative_to(ROOT)}: missing SKILL.md")
            continue

        fm, body, fm_errors = parse_frontmatter(skill_file)
        errors.extend(fm_errors)
        if not fm:
            continue

        name = fm.get("name", "")
        if name != skill_dir.name:
            errors.append(f"{rel}: frontmatter name {name!r} != directory name {skill_dir.name!r}")

        desc = fm.get("description", "")
        if not desc:
            errors.append(f"{rel}: missing description")
        elif len(desc) > MAX_DESCRIPTION_CHARS:
            errors.append(
                f"{rel}: description is {len(desc)} chars (max {MAX_DESCRIPTION_CHARS})"
            )

        if fm.get("disable-model-invocation") != "true":
            errors.append(f"{rel}: expected disable-model-invocation: true")

        if not body:
            errors.append(f"{rel}: empty markdown body")

        # Validate matching Local-harness prompt wrapper
        prompt_file = PROMPTS_DIR / f"{skill_dir.name}.prompt.md"
        if not prompt_file.exists():
            errors.append(f"missing matching prompt wrapper: {prompt_file.relative_to(ROOT)}")
            continue

        pfm, pbody, p_errors = parse_frontmatter(prompt_file)
        errors.extend(p_errors)
        if pfm.get("name") != skill_dir.name:
            errors.append(
                f"{prompt_file.relative_to(ROOT)}: name {pfm.get('name')!r} != {skill_dir.name!r}"
            )
        if not pfm.get("description"):
            errors.append(f"{prompt_file.relative_to(ROOT)}: missing description")
        if not pfm.get("agent"):
            errors.append(f"{prompt_file.relative_to(ROOT)}: missing agent")

        for target in LINK_RE.findall(pbody):
            if target.startswith(("http://", "https://", "#")):
                continue
            resolved = (prompt_file.parent / target).resolve()
            if not resolved.exists():
                errors.append(
                    f"{prompt_file.relative_to(ROOT)}: broken relative link {target!r}"
                )

    return errors


def validate_eval_cases() -> list[str]:
    errors: list[str] = []
    if not EVAL_CASES_DIR.exists():
        return []

    required_keys = {"skill", "fixture", "prompt", "must_catch", "must_not_flag", "safety_checks"}
    for case_file in sorted(EVAL_CASES_DIR.glob("*.json")):
        rel = case_file.relative_to(ROOT)
        try:
            data = json.loads(case_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"{rel}: invalid JSON ({exc})")
            continue

        missing = required_keys - set(data.keys())
        if missing:
            errors.append(f"{rel}: missing required keys: {sorted(missing)}")
            continue

        skill_path = SKILLS_DIR / data["skill"] / "SKILL.md"
        if not skill_path.exists():
            errors.append(f"{rel}: references unknown skill {data['skill']!r}")

        fixture_path = ROOT / data["fixture"]
        if not fixture_path.exists():
            errors.append(f"{rel}: fixture path does not exist: {data['fixture']!r}")

    return errors


def main() -> int:
    errors = validate_skills() + validate_eval_cases()
    if errors:
        print("Validation failed:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    skill_count = sum(1 for p in SKILLS_DIR.iterdir() if p.is_dir())
    case_count = len(list(EVAL_CASES_DIR.glob("*.json"))) if EVAL_CASES_DIR.exists() else 0
    print(f"OK: validated {skill_count} skill(s) and {case_count} eval rubric(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
