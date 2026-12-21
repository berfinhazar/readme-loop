import shutil
import tempfile
import unittest
from pathlib import Path

from living_readme.automation import prepare, stage_readme

DEMO = Path(__file__).resolve().parents[1] / "examples" / "demo-repo"


class AutomationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "repo"
        self.output = Path(self.tmp.name) / "report"
        shutil.copytree(DEMO, self.root)

    def test_preparation_does_not_change_repository(self):
        original = (self.root / "README.md").read_text()
        proposal = prepare(self.root, self.output)
        self.assertTrue(proposal["ready"])
        self.assertEqual((self.root / "README.md").read_text(), original)
        self.assertTrue((self.output / "pull-request-body.md").is_file())

    def test_staging_changes_only_readme_and_second_run_is_empty(self):
        before = {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        proposal = prepare(self.root, self.output)
        self.assertTrue(stage_readme(self.root, proposal))
        after = {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        self.assertEqual([str(p) for p in before if before[p] != after[p]], ["README.md"])
        again = prepare(self.root, self.output)
        self.assertFalse(again["ready"])
        self.assertFalse(stage_readme(self.root, again))

    def test_unresolved_finding_prevents_staging(self):
        original = "# Demo\n`npm run unknown-command`\nPORT APP_MODE\n"
        (self.root / "README.md").write_text(original)
        proposal = prepare(self.root, self.output)
        self.assertFalse(proposal["ready"])
        self.assertFalse(stage_readme(self.root, proposal))
        self.assertEqual((self.root / "README.md").read_text(), original)

    def test_concurrent_edit_prevents_overwrite(self):
        proposal = prepare(self.root, self.output)
        (self.root / "README.md").write_text("Changed during analysis")
        with self.assertRaises(ValueError):
            stage_readme(self.root, proposal)

    def test_reports_must_be_outside_target_checkout(self):
        with self.assertRaises(ValueError):
            prepare(self.root, self.root / "output")
