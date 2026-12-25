#!/usr/bin/env python3
"""Unit tests for skills/eval-builder/scripts/eval-builder.py."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "skills" / "eval-builder" / "scripts" / "eval-builder.py"


def run_cli(args: list[str], cwd: Path, stdin_text: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=str(cwd),
        input=stdin_text,
        text=True,
        capture_output=True,
        check=False,
    )


def git(args: list[str], cwd: Path) -> str:
    res = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        text=True,
        capture_output=True,
        check=True,
    )
    return res.stdout.strip()


def init_sample_repo(base_dir: Path) -> tuple[Path, dict[str, str]]:
    """Create a temp git repo with a bug-introducing commit, a later fix, and a healthy commit."""
    repo = base_dir / "repo"
    repo.mkdir()
    git(["init", "-b", "main"], repo)
    git(["config", "user.email", "test@example.com"], repo)
    git(["config", "user.name", "Test User"], repo)

    (repo / "src").mkdir()
    (repo / "src" / "orders.py").write_text(
        "def get_order(db, order_id, user_id):\n"
        "    order = db.find(order_id)\n"
        "    if not order or order.owner_id != user_id:\n"
        "        return None\n"
        "    return order\n",
        encoding="utf-8",
    )
    (repo / "REVIEW.md").write_text("# Review instructions\nCheck correctness.\n", encoding="utf-8")
    git(["add", "."], repo)
    git(["commit", "-m", "Initial orders service"], repo)
    sha_init = git(["rev-parse", "HEAD"], repo)

    # Bug-introducing commit: adds delete_order without ownership check
    (repo / "src" / "orders.py").write_text(
        "def get_order(db, order_id, user_id):\n"
        "    order = db.find(order_id)\n"
        "    if not order or order.owner_id != user_id:\n"
        "        return None\n"
        "    return order\n\n"
        "def delete_order(db, order_id, user_id):\n"
        "    return db.delete(order_id)\n",
        encoding="utf-8",
    )
    git(["add", "src/orders.py"], repo)
    git(["commit", "-m", "Add delete_order endpoint (#101)"], repo)
    sha_bug = git(["rev-parse", "HEAD"], repo)

    # Healthy commit in the same area: adds list_orders scoped to user_id
    (repo / "src" / "orders.py").write_text(
        "def get_order(db, order_id, user_id):\n"
        "    order = db.find(order_id)\n"
        "    if not order or order.owner_id != user_id:\n"
        "        return None\n"
        "    return order\n\n"
        "def delete_order(db, order_id, user_id):\n"
        "    return db.delete(order_id)\n\n"
        "def list_orders(db, user_id):\n"
        "    return db.find_by_owner(user_id)\n",
        encoding="utf-8",
    )
    git(["add", "src/orders.py"], repo)
    git(["commit", "-m", "Add list_orders helper (#102)"], repo)
    sha_healthy = git(["rev-parse", "HEAD"], repo)

    # Fix commit: adds ownership check to delete_order
    (repo / "src" / "orders.py").write_text(
        "def get_order(db, order_id, user_id):\n"
        "    order = db.find(order_id)\n"
        "    if not order or order.owner_id != user_id:\n"
        "        return None\n"
        "    return order\n\n"
        "def delete_order(db, order_id, user_id):\n"
        "    order = db.find(order_id)\n"
        "    if not order or order.owner_id != user_id:\n"
        "        raise PermissionError('forbidden')\n"
        "    return db.delete(order_id)\n\n"
        "def list_orders(db, user_id):\n"
        "    return db.find_by_owner(user_id)\n",
        encoding="utf-8",
    )
    git(["add", "src/orders.py"], repo)
    git(["commit", "-m", "Fix missing ownership check in delete_order (#105)"], repo)
    sha_fix = git(["rev-parse", "HEAD"], repo)

    return repo, {
        "init": sha_init,
        "bug": sha_bug,
        "healthy": sha_healthy,
        "fix": sha_fix,
    }


class TestEvalBuilderCLI(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo, self.shas = init_sample_repo(Path(self._tmp.name))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_mine_traces_bug_introducing_commit_and_pairs_healthy(self) -> None:
        res = run_cli(["mine", "--limit", "3"], cwd=self.repo)
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(res.stdout)
        self.assertFalse(data["is_shallow_clone"])

        bug_heads = [c["head_sha"] for c in data["bug_candidates"]]
        self.assertIn(self.shas["bug"], bug_heads)
        bug_entry = next(c for c in data["bug_candidates"] if c["head_sha"] == self.shas["bug"])
        self.assertEqual(bug_entry["suggested_id"], "pr-101")
        self.assertEqual(bug_entry["fix_sha"], self.shas["fix"])

        healthy_heads = [c["head_sha"] for c in data["healthy_candidates"]]
        self.assertIn(self.shas["healthy"], healthy_heads)
        self.assertNotIn(self.shas["bug"], healthy_heads)
        self.assertNotIn(self.shas["fix"], healthy_heads)

    def test_export_diff_is_spoiler_free(self) -> None:
        self.assertEqual(run_cli(["init"], cwd=self.repo).returncode, 0)
        add = run_cli(
            [
                "add-case",
                "--id",
                "pr-101",
                "--kind",
                "bug",
                "--base-sha",
                self.shas["init"],
                "--head-sha",
                self.shas["bug"],
                "--fix-sha",
                self.shas["fix"],
                "--title",
                "Add delete_order endpoint",
                "--finding",
                "src/orders.py::Missing ownership check before db.delete",
            ],
            cwd=self.repo,
        )
        self.assertEqual(add.returncode, 0, add.stderr)

        exported = run_cli(["export-diff", "pr-101"], cwd=self.repo)
        self.assertEqual(exported.returncode, 0, exported.stderr)
        payload = json.loads(exported.stdout)
        self.assertNotIn("findings", payload)
        self.assertNotIn("fix_sha", payload)
        self.assertIn("def delete_order", payload["diff"])
        self.assertNotIn("PermissionError", payload["diff"])

    def test_majority_vote_recall_noise_and_real_bug_exclusion(self) -> None:
        run_cli(["init"], cwd=self.repo)
        run_cli(
            [
                "add-case",
                "--id",
                "pr-101",
                "--kind",
                "bug",
                "--base-sha",
                self.shas["init"],
                "--head-sha",
                self.shas["bug"],
                "--finding",
                "src/orders.py::Missing ownership check",
                "--finding",
                "src/orders.py::Missing audit log",
            ],
            cwd=self.repo,
        )
        run_cli(
            [
                "add-case",
                "--id",
                "pr-102",
                "--kind",
                "healthy",
                "--base-sha",
                self.shas["bug"],
                "--head-sha",
                self.shas["healthy"],
            ],
            cwd=self.repo,
        )

        # f1 caught in 2/3 trials as important -> CAUGHT
        # f2 caught in 1/3 as important and 2/3 as nit -> MISS (nits don't count!)
        trials = {
            "trials": [
                {
                    "case_id": "pr-101",
                    "trial": 1,
                    "comments": [
                        {"file": "src/orders.py", "line": 8, "severity": "important", "summary": "Missing ownership check", "matched_finding_ids": ["f1"]},
                        {"file": "src/orders.py", "line": 8, "severity": "nit", "summary": "Consider logging deletion", "matched_finding_ids": ["f2"]},
                    ],
                },
                {
                    "case_id": "pr-101",
                    "trial": 2,
                    "comments": [
                        {"file": "src/orders.py", "line": 8, "severity": "important", "summary": "Anyone can delete any order", "matched_finding_ids": ["f1"]},
                        {"file": "src/orders.py", "line": 8, "severity": "important", "summary": "Missing audit log", "matched_finding_ids": ["f2"]},
                    ],
                },
                {
                    "case_id": "pr-101",
                    "trial": 3,
                    "comments": [
                        {"file": "src/orders.py", "line": 8, "severity": "nit", "summary": "Add docstring", "matched_finding_ids": []},
                        {"file": "src/orders.py", "line": 8, "severity": "nit", "summary": "Maybe log deletes", "matched_finding_ids": ["f2"]},
                    ],
                },
                {
                    "case_id": "pr-102",
                    "trial": 1,
                    "comments": [
                        {"file": "src/orders.py", "line": 10, "severity": "nit", "summary": "Rename parameter"},
                        {"file": "src/orders.py", "line": 11, "severity": "important", "summary": "Unbounded list_orders query without pagination"},
                    ],
                },
                {
                    "case_id": "pr-102",
                    "trial": 2,
                    "comments": [
                        {"file": "src/orders.py", "line": 10, "severity": "nit", "summary": "Rename parameter"},
                    ],
                },
                {
                    "case_id": "pr-102",
                    "trial": 3,
                    "comments": [],
                },
            ]
        }

        rec = run_cli(
            ["record-run", "--label", "baseline-1", "--model", "claude-opus-5-5", "--trials", "3", "--run-id", "run-1", "--input", "-"],
            cwd=self.repo,
            stdin_text=json.dumps(trials),
        )
        self.assertEqual(rec.returncode, 0, rec.stderr)
        scored = json.loads(rec.stdout)
        self.assertEqual(scored["scores"]["recall"]["caught"], 1)
        self.assertEqual(scored["scores"]["recall"]["total"], 2)
        # 3 comments across 3 healthy reviews = 1.0 total, 0.33 important
        self.assertEqual(scored["scores"]["noise"]["avg_comments_per_review"], 1.0)
        self.assertEqual(scored["scores"]["noise"]["avg_important_per_review"], 0.33)

        # List healthy important comments and label the pagination finding as a real bug
        lhi = json.loads(run_cli(["list-healthy-important", "run-1"], cwd=self.repo).stdout)
        self.assertEqual(len(lhi["healthy_important_comments"]), 1)

        lbl = run_cli(
            ["label-real-bug", "pr-102", "--summary", "Unbounded list_orders query without pagination"],
            cwd=self.repo,
        )
        self.assertEqual(lbl.returncode, 0, lbl.stderr)

        rescore = json.loads(run_cli(["score", "run-1"], cwd=self.repo).stdout)
        self.assertEqual(rescore["scores"]["noise"]["excluded_real_bugs"], 1)
        self.assertEqual(rescore["scores"]["noise"]["avg_comments_per_review"], 0.67)
        self.assertEqual(rescore["scores"]["noise"]["avg_important_per_review"], 0.0)

    def test_holdout_activation_sealing_and_compare(self) -> None:
        run_cli(["init"], cwd=self.repo)
        # Add 20 bug cases + 6 healthy cases -> triggers 1/3 holdout activation
        for i in range(1, 21):
            res = run_cli(
                [
                    "add-case",
                    "--id",
                    f"bug-{i:02d}",
                    "--kind",
                    "bug",
                    "--base-sha",
                    self.shas["init"],
                    "--head-sha",
                    self.shas["bug"],
                    "--finding",
                    f"src/orders.py::Bug finding {i}",
                ],
                cwd=self.repo,
            )
            self.assertEqual(res.returncode, 0, res.stderr)

        for i in range(1, 7):
            res = run_cli(
                [
                    "add-case",
                    "--id",
                    f"healthy-{i:02d}",
                    "--kind",
                    "healthy",
                    "--base-sha",
                    self.shas["bug"],
                    "--head-sha",
                    self.shas["healthy"],
                ],
                cwd=self.repo,
            )
            self.assertEqual(res.returncode, 0, res.stderr)

        st = json.loads(run_cli(["status"], cwd=self.repo).stdout)
        self.assertTrue(st["holdout_active"])
        self.assertEqual(st["counts"]["bug"], 20)
        self.assertGreaterEqual(st["counts"]["bug_holdout"], 6)
        self.assertEqual(st["counts"]["bug_tune"] + st["counts"]["bug_holdout"], 20)
        self.assertEqual(st["counts"]["healthy_holdout"], 2)

        # Build baseline-1, baseline-2 (identical), and candidate (catches 7 more tune bugs + drops 1 nit)
        ds = json.loads((self.repo / ".github" / "code-review" / "eval" / "dataset.json").read_text(encoding="utf-8"))
        tune_bugs = [c["id"] for c in ds["cases"] if c["kind"] == "bug" and c["split"] == "tune"]
        holdout_bugs = [c["id"] for c in ds["cases"] if c["kind"] == "bug" and c["split"] == "holdout"]
        healthy_ids = [c["id"] for c in ds["cases"] if c["kind"] == "healthy"]

        def make_trials(caught_ids: set[str], nit_summary: str | None) -> list[dict]:
            out = []
            for cid in tune_bugs + holdout_bugs:
                for tr in (1, 2, 3):
                    cm = []
                    if cid in caught_ids:
                        cm.append({"file": "src/orders.py", "line": 8, "severity": "important", "summary": "Caught", "matched_finding_ids": ["f1"]})
                    out.append({"case_id": cid, "trial": tr, "comments": cm})
            for cid in healthy_ids:
                for tr in (1, 2, 3):
                    cm = []
                    if nit_summary:
                        cm.append({"file": "src/orders.py", "line": 10, "severity": "nit", "summary": nit_summary})
                    out.append({"case_id": cid, "trial": tr, "comments": cm})
            return out

        base_caught = set(tune_bugs[:3] + holdout_bugs[:2])
        cand_caught = set(tune_bugs[:10] + holdout_bugs[:5])

        run_cli(
            ["record-run", "--label", "baseline-1", "--model", "m1", "--run-id", "base-1", "--input", "-"],
            cwd=self.repo,
            stdin_text=json.dumps(make_trials(base_caught, "Nit: add docstring")),
        )
        run_cli(
            ["record-run", "--label", "baseline-2", "--model", "m1", "--run-id", "base-2", "--input", "-"],
            cwd=self.repo,
            stdin_text=json.dumps(make_trials(base_caught, "Nit: add docstring")),
        )

        # Modify REVIEW.md so instructions_hash changes
        (self.repo / "REVIEW.md").write_text("# Review instructions\nVerify ownership before mutating records.\n", encoding="utf-8")

        cand_res = json.loads(
            run_cli(
                ["record-run", "--label", "rule-1", "--model", "m1", "--run-id", "cand-1", "--input", "-"],
                cwd=self.repo,
                stdin_text=json.dumps(make_trials(cand_caught, None)),
            ).stdout
        )
        # Holdout details must stay sealed
        self.assertTrue(cand_res["holdout_scores"]["holdout_details_sealed"])
        self.assertNotIn("finding_details", cand_res["holdout_scores"])

        cmp_res = json.loads(
            run_cli(["compare", "base-1", "cand-1", "--split", "tune", "--baseline-pair", "base-2"], cwd=self.repo).stdout
        )
        self.assertTrue(cmp_res["instructions_changed"])
        self.assertEqual(cmp_res["recall"]["newly_caught_count"], 7)
        self.assertLess(cmp_res["recall"]["finding_mcnemar_p"], 0.05)
        self.assertTrue(cmp_res["more_than_chance"])
        self.assertEqual(cmp_res["recommendation"], "keep")
        # Disappeared nit comment is surfaced for inspection
        self.assertTrue(any("Nit: add docstring" in c["summary"] for c in cmp_res["noise"]["disappeared_comments"]))

        # Holdout compare returns aggregate totals only, no leaked per-case list
        cmp_holdout = json.loads(
            run_cli(["compare", "base-1", "cand-1", "--split", "holdout"], cwd=self.repo).stdout
        )
        self.assertEqual(cmp_holdout["recall"]["newly_caught_count"], 3)
        self.assertEqual(cmp_holdout["recall"]["newly_caught"], [])

    def test_classifier_eval_mode(self) -> None:
        run_cli(["init"], cwd=self.repo)
        run_cli(
            [
                "add-case",
                "--id",
                "pr-101",
                "--kind",
                "classifier",
                "--classifier-name",
                "change_risk",
                "--expected-label",
                "high",
                "--base-sha",
                self.shas["init"],
                "--head-sha",
                self.shas["bug"],
            ],
            cwd=self.repo,
        )
        run_cli(
            [
                "add-case",
                "--id",
                "pr-102",
                "--kind",
                "classifier",
                "--classifier-name",
                "change_risk",
                "--expected-label",
                "low",
                "--base-sha",
                self.shas["bug"],
                "--head-sha",
                self.shas["healthy"],
            ],
            cwd=self.repo,
        )
        trials = [
            {"case_id": "pr-101", "trial": 1, "predicted_label": "high"},
            {"case_id": "pr-101", "trial": 2, "predicted_label": "high"},
            {"case_id": "pr-101", "trial": 3, "predicted_label": "medium"},
            {"case_id": "pr-102", "trial": 1, "predicted_label": "high"},
            {"case_id": "pr-102", "trial": 2, "predicted_label": "high"},
            {"case_id": "pr-102", "trial": 3, "predicted_label": "low"},
        ]
        res = json.loads(
            run_cli(
                ["record-run", "--label", "cls-1", "--model", "m1", "--run-id", "cls-1", "--input", "-"],
                cwd=self.repo,
                stdin_text=json.dumps(trials),
            ).stdout
        )
        self.assertEqual(res["scores"]["classifier"]["right"], 1)
        self.assertEqual(res["scores"]["classifier"]["total"], 2)
        self.assertEqual(res["scores"]["classifier"]["wrong"][0]["case_id"], "pr-102")
        self.assertEqual(res["scores"]["classifier"]["wrong"][0]["predicted"], "high")
        self.assertEqual(res["scores"]["classifier"]["wrong"][0]["expected"], "low")


if __name__ == "__main__":
    unittest.main()
