"""Load only application settings; injected environment variables take priority."""
import os
from pathlib import Path

from dotenv import dotenv_values


def load_settings(path: Path) -> None:
    if not path.is_file():
        return
    values = dotenv_values(path, encoding="utf-8", interpolate=False)
    for name in ("OPENAI_API_KEY", "OPENAI_MODEL"):
        value = values.get(name)
        if value:
            os.environ.setdefault(name, value)
