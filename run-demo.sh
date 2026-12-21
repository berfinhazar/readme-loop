#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
demo_python="${LIVING_README_PYTHON:-.venv/bin/python}"
if [ ! -x "$demo_python" ] && [ -x /private/tmp/yasayan-readme-venv/bin/python ]; then
  demo_python=/private/tmp/yasayan-readme-venv/bin/python
fi
if [ ! -x "$demo_python" ]; then
  echo "Önce README'deki kurulum adımlarını uygulayın veya LIVING_README_PYTHON tanımlayın." >&2
  exit 2
fi
"$demo_python" -m living_readme.cli examples/demo-repo --output output/demo
