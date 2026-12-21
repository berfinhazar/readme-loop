import json
import tempfile
import unittest
from pathlib import Path

from living_readme.analysis import analyze, inventory, read_local
from living_readme.cli import main
from living_readme.workflow import run

DEMO = Path(__file__).resolve().parents[1] / "examples" / "demo-repo"


class WorkflowTests(unittest.TestCase):
    def test_demo_converges_and_is_idempotent(self):
        facts = inventory(DEMO)
        original = read_local(DEMO, "README.md")
        result = run(original, facts)
        self.assertEqual([h["remaining"] for h in result["history"]], [4, 3, 1, 0])
        self.assertIn("npm run start", result["candidate"])
        self.assertIn("](docs/guide.md)", result["candidate"])
        self.assertEqual(result["stopped"], "checks_passed")
        again = run(result["candidate"], facts)
        self.assertEqual(again["candidate"], result["candidate"])
        self.assertEqual(again["iteration"], 0)
        self.assertEqual(read_local(DEMO, "README.md"), original)

    def test_unknown_command_is_not_invented(self):
        result = run("Run `npm run launch`.\n", {"scripts": ["build", "test"], "files": [], "env_names": []})
        self.assertEqual(result["iteration"], 0)
        self.assertEqual(result["stopped"], "needs_review")
        self.assertEqual(len(result["findings"]), 1)

    def test_round_limit_keeps_unresolved_findings(self):
        result = run(read_local(DEMO, "README.md"), inventory(DEMO), max_rounds=1)
        self.assertEqual(result["stopped"], "round_limit")
        self.assertEqual(len(result["findings"]), 3)

    def test_environment_values_never_enter_facts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".env.example").write_text("SECRET_TOKEN=private-example-value\n")
            (root / ".env").write_text("SECRET_TOKEN=real-secret\n")
            encoded = json.dumps(inventory(root))
            self.assertIn("SECRET_TOKEN", encoded)
            self.assertNotIn("private-example-value", encoded)
            self.assertNotIn("real-secret", encoded)

    def test_symlink_and_oversized_input_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "real.md").write_text("hello")
            (root / "README.md").symlink_to(root / "real.md")
            with self.assertRaises(ValueError):
                read_local(root, "README.md")
            (root / "big.md").write_text("x" * 256_001)
            with self.assertRaises(ValueError):
                read_local(root, "big.md")

    def test_ambiguous_link_requires_review(self):
        findings = analyze("[Help](guide.md)", {"files": ["a/guide.md", "b/guide.md"], "scripts": [], "env_names": []})
        self.assertEqual(len(findings), 1)
        self.assertFalse(findings[0].fixable)

    def test_command_boundaries_and_prose_preserved(self):
        original = "Eski npm run serve örneği\n\n`npm run serve`\n`npm run serve:custom`\n"
        result = run(original, {"scripts": ["start", "serve:custom"], "files": [], "env_names": []})
        self.assertIn("Eski npm run serve örneği", result["candidate"])
        self.assertIn("`npm run serve:custom`", result["candidate"])
        self.assertIn("`npm run start`", result["candidate"])

    def test_cli_reports_and_check_exit_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            before = read_local(DEMO, "README.md")
            self.assertEqual(main([str(DEMO), "--output", tmp, "--check"]), 1)
            report = json.loads((Path(tmp) / "report.json").read_text())
            self.assertEqual(report["iteration"], 0)
            self.assertEqual(main([str(DEMO), "--output", tmp, "--fail-on-drift"]), 1)
            self.assertTrue((Path(tmp) / "report.html").is_file())
            self.assertEqual(read_local(DEMO, "README.md"), before)

    def test_apply_on_copy(self):
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            shutil.copytree(DEMO, repo)
            self.assertEqual(main([str(repo), "--output", str(root / "report"), "--apply"]), 0)
            self.assertEqual(analyze(read_local(repo, "README.md"), inventory(repo)), [])
            self.assertEqual(main([str(repo), "--output", str(root / "report"), "--check"]), 0)

    def test_negative_round_limit_rejected(self):
        with self.assertRaises(ValueError):
            run("hello", {}, max_rounds=-1)

    def test_regression_is_rejected(self):
        from unittest.mock import patch
        text = "Run `npm run serve`.\n"
        facts = {"scripts": ["start"], "files": [], "env_names": []}
        with patch("living_readme.workflow.ai_repair", return_value="`npm run missing`\n`npm run other`\n"):
            result = run(text, facts, mode="ai")
        self.assertEqual(result["candidate"], text)
        self.assertEqual(result["stopped"], "no_progress")
        self.assertEqual(result["history"][-1]["rejected_candidate_findings"], 2)

    def test_relative_link_and_missing_manifest(self):
        findings = analyze("[Help](./docs/guide.md)\n`npm run example`", {
            "files": ["docs/guide.md"], "scripts": [], "env_names": [], "npm_project": False,
        })
        self.assertEqual(findings, [])


if __name__ == "__main__":
    unittest.main()
