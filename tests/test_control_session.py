#!/usr/bin/env python3
"""Unit tests for control-session.py and guard-controller.py."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT / "skills" / "control-session" / "scripts"
CONTROL_SCRIPT = SCRIPTS_DIR / "control-session.py"
GUARD_SCRIPT = SCRIPTS_DIR / "guard-controller.py"


def run_cli(args: list[str], cwd: Path, stdin_text: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(CONTROL_SCRIPT), *args],
        cwd=str(cwd),
        input=stdin_text,
        text=True,
        capture_output=True,
        check=False,
    )


def run_guard(payload: str) -> dict:
    res = subprocess.run(
        [sys.executable, str(GUARD_SCRIPT)],
        input=payload,
        text=True,
        capture_output=True,
        check=True,
    )
    return json.loads(res.stdout)


def init_temp_git_repo(base_dir: Path) -> Path:
    repo = base_dir / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-b", "main"], cwd=str(repo), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=str(repo), check=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=str(repo), check=True)
    (repo / "README.md").write_text("# Demo\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=str(repo), check=True)
    subprocess.run(["git", "commit", "-m", "Initial commit"], cwd=str(repo), check=True, capture_output=True)
    return repo


class TestControlSessionCLI(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = init_temp_git_repo(Path(self._tmp.name))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_init_creates_state_and_git_exclude(self) -> None:
        res = run_cli(["init"], cwd=self.repo)
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(res.stdout)
        self.assertTrue(data["ok"])
        self.assertEqual(data["default_branch"], "main")
        self.assertTrue((self.repo / ".copilot-control" / "state.json").exists())
        self.assertTrue((self.repo / ".copilot-control" / "decisions.md").exists())
        exclude = (self.repo / ".git" / "info" / "exclude").read_text(encoding="utf-8")
        self.assertIn(".copilot-control/", exclude)

    def test_ship_lifecycle_dispatch_status_land_cleanup(self) -> None:
        run_cli(["init"], cwd=self.repo)

        # Dispatch ship task -> creates isolated worktree + cs/<id> branch
        disp = run_cli(["dispatch", "--mode", "ship", "--title", "Add health endpoint"], cwd=self.repo)
        self.assertEqual(disp.returncode, 0, disp.stderr)
        task = json.loads(disp.stdout)
        task_id = task["id"]
        self.assertEqual(task_id, "add-health-endpoint")
        self.assertEqual(task["branch"], "cs/add-health-endpoint")
        wt_abs = Path(task["worktree_abs"])
        self.assertTrue(wt_abs.exists())

        # Make a dirty change in worktree and verify watcher flags DIRTY_READY
        (wt_abs / "health.txt").write_text("ok\n", encoding="utf-8")
        run_cli(["update", task_id, "--status", "ready"], cwd=self.repo)
        st_dirty = json.loads(run_cli(["status", "--json"], cwd=self.repo).stdout)
        self.assertEqual(st_dirty["tasks"][0]["dirty_files"], 1)
        self.assertIn("DIRTY_READY", st_dirty["tasks"][0]["anomalies"])

        # Dry-run land must fail while worktree is dirty
        land_fail = run_cli(["land", task_id, "--strategy", "merge", "--dry-run"], cwd=self.repo)
        self.assertNotEqual(land_fail.returncode, 0)

        # Commit inside worktree
        subprocess.run(["git", "add", "health.txt"], cwd=str(wt_abs), check=True)
        subprocess.run(["git", "commit", "-m", "Add health check"], cwd=str(wt_abs), check=True, capture_output=True)

        # Status now shows 1 commit ahead, 0 dirty, no anomalies
        st_clean = json.loads(run_cli(["status", "--json"], cwd=self.repo).stdout)
        self.assertEqual(st_clean["tasks"][0]["commits_ahead"], 1)
        self.assertEqual(st_clean["tasks"][0]["dirty_files"], 0)
        self.assertEqual(st_clean["tasks"][0]["anomalies"], [])

        # Dry-run land succeeds
        land_dry = run_cli(["land", task_id, "--strategy", "merge", "--dry-run"], cwd=self.repo)
        self.assertEqual(land_dry.returncode, 0, land_dry.stderr)
        self.assertTrue(json.loads(land_dry.stdout)["dry_run"])

        # Cleanup refuses unlanded task without --force
        clean_refused = run_cli(["cleanup", task_id], cwd=self.repo)
        self.assertNotEqual(clean_refused.returncode, 0)

        # Real local merge lands changes onto main
        land_ok = run_cli(["land", task_id, "--strategy", "merge"], cwd=self.repo)
        self.assertEqual(land_ok.returncode, 0, land_ok.stderr)
        self.assertTrue((self.repo / "health.txt").exists())

        # Cleanup removes worktree and local branch
        clean_ok = run_cli(["cleanup", task_id, "--delete-branch"], cwd=self.repo)
        self.assertEqual(clean_ok.returncode, 0, clean_ok.stderr)
        self.assertFalse(wt_abs.exists())
        self.assertTrue(json.loads(clean_ok.stdout)["branch_deleted"])

    def test_scout_report_and_decisions(self) -> None:
        run_cli(["init"], cwd=self.repo)
        disp = run_cli(["dispatch", "--mode", "scout", "--title", "Audit auth flow"], cwd=self.repo)
        self.assertEqual(disp.returncode, 0, disp.stderr)
        task_id = json.loads(disp.stdout)["id"]

        # Record a decision -> appears in decisions.md and status anomalies
        run_cli(
            ["update", task_id, "--status", "blocked", "--decision", "Use JWT or session cookies?"],
            cwd=self.repo,
        )
        decisions_md = (self.repo / ".copilot-control" / "decisions.md").read_text(encoding="utf-8")
        self.assertIn("Use JWT or session cookies?", decisions_md)

        st = json.loads(run_cli(["status", "--json"], cwd=self.repo).stdout)
        self.assertIn("NEEDS_DECISION", st["tasks"][0]["anomalies"])

        # Persist scout report via stdin and mark ready
        rep = run_cli(
            ["report", task_id, "--mark-ready"],
            cwd=self.repo,
            stdin_text="# Auth Audit\n\nFindings here.\n",
        )
        self.assertEqual(rep.returncode, 0, rep.stderr)
        self.assertTrue((self.repo / ".copilot-control" / "reports" / f"{task_id}.md").exists())

        # watch --once prints brief status cleanly
        watch_res = run_cli(["watch", "--once"], cwd=self.repo)
        self.assertEqual(watch_res.returncode, 0, watch_res.stderr)
        self.assertIn(task_id, watch_res.stdout)


class TestGuardControllerHook(unittest.TestCase):
    def test_blocks_direct_project_edits(self) -> None:
        res = run_guard(json.dumps({"toolName": "edit_file", "toolArgs": {"path": "src/app.ts"}}))
        self.assertEqual(res.get("permissionDecision"), "deny")

    def test_allows_edits_inside_control_dir(self) -> None:
        res = run_guard(
            json.dumps({"toolName": "write_file", "toolArgs": {"path": ".copilot-control/reports/audit.md"}})
        )
        self.assertEqual(res, {})

    def test_blocks_path_traversal_into_project(self) -> None:
        res = run_guard(
            json.dumps({"toolName": "write_file", "toolArgs": {"path": ".copilot-control/../src/app.ts"}})
        )
        self.assertEqual(res.get("permissionDecision"), "deny")

    def test_allows_control_session_cli_and_readonly_git(self) -> None:
        for cmd in (
            "python3 .github/skills/control-session/scripts/control-session.py status",
            "git status",
            "git diff main..cs/fix-bug",
            "git worktree list",
            "git branch -a",
            "gh pr list --state open",
            "ls -la",
        ):
            res = run_guard(json.dumps({"toolName": "execute", "toolArgs": {"command": cmd}}))
            self.assertEqual(res, {}, f"Expected allow for {cmd!r}, got {res}")

    def test_blocks_mutating_shell_and_chaining(self) -> None:
        for cmd in (
            "git commit -m 'sneaky'",
            "git push origin main",
            "git branch -D cs/foo",
            "rm -rf src/",
            "echo hacked > README.md",
            "python3 .github/skills/control-session/scripts/control-session.py status && rm -rf src",
            "find . -name '*.tmp' -delete",
            "gh pr merge 42",
        ):
            res = run_guard(json.dumps({"toolName": "execute", "toolArgs": {"command": cmd}}))
            self.assertEqual(res.get("permissionDecision"), "deny", f"Expected deny for {cmd!r}")

    def test_fails_closed_on_malformed_json(self) -> None:
        res = run_guard("{not valid json")
        self.assertEqual(res.get("permissionDecision"), "deny")


if __name__ == "__main__":
    unittest.main()
