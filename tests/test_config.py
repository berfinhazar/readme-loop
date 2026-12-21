import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from living_readme.config import load_settings


class ConfigTests(unittest.TestCase):
    def test_loads_key_and_model_without_interpolation(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {}, clear=True):
            path = Path(tmp) / ".env"
            path.write_text('OPENAI_API_KEY="test-${literal}"\nOPENAI_MODEL=test-model\nOTHER_SETTING=ignored\n')
            load_settings(path)
            self.assertEqual(os.environ["OPENAI_API_KEY"], "test-${literal}")
            self.assertEqual(os.environ["OPENAI_MODEL"], "test-model")
            self.assertNotIn("OTHER_SETTING", os.environ)

    def test_injected_secrets_take_priority(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"OPENAI_API_KEY": "injected"}, clear=True):
            path = Path(tmp) / ".env"
            path.write_text("OPENAI_API_KEY=file-value\n")
            load_settings(path)
            self.assertEqual(os.environ["OPENAI_API_KEY"], "injected")

    def test_missing_file_is_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            load_settings(Path(tmp) / "absent.env")
