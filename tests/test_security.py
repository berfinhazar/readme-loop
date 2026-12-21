import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from living_readme.cli import export
from living_readme.security import collect, locations, redact
from living_readme.workflow import ai_repair, run


class SecurityTests(unittest.TestCase):
    def setUp(self):
        self.secret = "sk-" + "A" * 32
        self.facts = {"scripts": [], "files": [], "env_names": []}

    def test_redaction_is_idempotent(self):
        text = '# Title\nAPI_KEY="' + self.secret + '"\n'
        self.assertTrue(locations(text))
        clean = redact(text)
        self.assertNotIn(self.secret, clean)
        self.assertEqual(locations(clean), [])
        self.assertEqual(redact(clean), clean)

    def test_source_and_readme_security_loop(self):
        text = "# App\n" + self.secret
        documents = {"settings.py": 'API_KEY="' + self.secret + '"\n', ".gitignore": ""}
        result = run(text, self.facts, security_documents=documents)
        self.assertEqual(result["stopped"], "checks_passed")
        self.assertEqual(result["iteration"], 1)
        self.assertNotIn(self.secret, result["candidate"])
        self.assertNotIn(self.secret, result["security_documents"]["settings.py"])
        self.assertIn(".env", result["security_documents"][".gitignore"])
        self.assertIn(self.secret, documents["settings.py"])

    def test_artifacts_do_not_contain_detected_secret_even_in_check_mode(self):
        text = "# App\n" + self.secret
        for rounds in (0, 5):
            with tempfile.TemporaryDirectory() as tmp:
                result = run(text, self.facts, max_rounds=rounds,
                             security_documents={"settings.py": 'API_KEY="' + self.secret + '"', ".gitignore": ""})
                export(result, Path(tmp))
                for path in Path(tmp).rglob("*"):
                    if path.is_file():
                        self.assertNotIn(self.secret, path.read_text(), str(path))

    def test_model_never_receives_detected_readme_secret(self):
        from types import SimpleNamespace
        with patch.dict("os.environ", {"OPENAI_API_KEY": "test-value"}), patch("langchain_openai.ChatOpenAI") as model:
            model.return_value.invoke.return_value = SimpleNamespace(content="# Clean")
            ai_repair({"model": "test", "candidate": "# App\n" + self.secret, "facts": self.facts, "findings": []})
            payload = str(model.return_value.invoke.call_args)
            self.assertNotIn(self.secret, payload)

    def test_local_env_contents_are_not_collected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".env").write_text("OPENAI_API_KEY=" + self.secret)
            documents, _, scope = collect(root, [".env"])
            self.assertNotIn(self.secret, json.dumps(documents))
            self.assertFalse(scope["env_contents_scanned"])

    def test_tracked_env_blocks_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            (root / ".env").write_text("OPENAI_API_KEY=" + self.secret)
            subprocess.run(["git", "-C", str(root), "add", ".env"], check=True)
            documents, blockers, scope = collect(root, [".env"])
            result = run("# App", self.facts, security_documents=documents, security_blockers=blockers)
            self.assertTrue(scope["git_index_checked"])
            self.assertNotEqual(result["stopped"], "checks_passed")
            self.assertTrue(any(f["kind"] == "tracked_env" for f in result["findings"]))

    def test_secret_introduced_by_model_is_rejected(self):
        text = "`npm run serve`"
        facts = {"scripts": ["start"], "files": [], "env_names": []}
        with patch("living_readme.workflow.ai_repair", return_value="`npm run start`\n" + self.secret):
            result = run(text, facts, mode="ai")
        self.assertNotIn(self.secret, result["candidate"])
        self.assertEqual(result["stopped"], "no_progress")

    def test_private_key_block_is_masked(self):
        block = "-----BEGIN PRIVATE KEY-----\nsynthetic\n-----END PRIVATE KEY-----"
        self.assertEqual(redact(block), "<REDACTED_SECRET>")

    def test_empty_key_does_not_consume_next_setting(self):
        text = "OPENAI_API_KEY=\nOPENAI_MODEL=gpt-4.1-mini\n"
        self.assertEqual(locations(text), [])
        self.assertEqual(redact(text), text)

    def test_noncredential_labels_are_not_secrets(self):
        self.assertEqual(locations('"secret_file": "Gizli bilgi"'), [])

    def test_documented_turkish_placeholders_are_not_exposures(self):
        for value in ("buraya-kendi-anahtarin", "LANGSMITH_anahtarın", "OPENAI_anahtarın", "TAVILY_anahtarın", "lsv2_...", "tvly-..."):
            self.assertEqual(locations("API_KEY=" + value), [], value)
