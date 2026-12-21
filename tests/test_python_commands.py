import unittest

from living_readme.workflow import run


class PythonCommandTests(unittest.TestCase):
    def test_verified_rename_updates_command_in_its_context_only(self):
        text = "# Demo\n```bash\ncd lesson\nuv run main.py memory\n```\n```bash\ncd other\nuv run main.py memory\n```\n"
        facts = {"files": ["lesson/agent.py", "other/main.py"], "scripts": [], "env_names": [], "renames": {"lesson/main.py": "lesson/agent.py"}}
        result = run(text, facts)
        self.assertEqual(result["stopped"], "checks_passed")
        self.assertIn("cd lesson\nuv run agent.py memory", result["candidate"])
        self.assertIn("cd other\nuv run main.py memory", result["candidate"])

    def test_missing_file_without_git_evidence_is_not_invented(self):
        text = "```bash\npython missing.py\n```"
        result = run(text, {"files": ["some.py"], "scripts": [], "env_names": []})
        self.assertEqual(result["candidate"], text)
        self.assertEqual(result["stopped"], "needs_review")

    def test_module_and_pip_commands_are_not_file_paths(self):
        text = "```bash\npython -m pip install .\nuv run python -m app\n```"
        result = run(text, {"files": [], "scripts": [], "env_names": []})
        self.assertEqual(result["findings"], [])
