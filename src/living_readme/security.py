"""Defensive heuristic secret scanning; no secret validity checks or network calls."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

MASK = "<REDACTED_SECRET>"
TOKEN = re.compile(r"\b(?:sk-(?:proj-)?[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|AKIA[A-Z0-9]{16})\b")
PEM = re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----.*?-----END (?:RSA |EC |OPENSSH )?PRIVATE KEY-----", re.S)
ASSIGN = re.compile(r'''(?i)(?P<prefix>["']?\b[\w]*(?:api_key|access_key|token|password|secret_key|client_secret)[\w]*["']?[ \t]*[:=][ \t]*)(?P<value>"[^"\r\n]*"|'[^'\r\n]*'|[^\s#;,]+)''')
EXTENSIONS = {".py", ".js", ".ts", ".tsx", ".jsx", ".json", ".yml", ".yaml", ".toml", ".md", ".txt", ".ini", ".cfg", ".sh"}


def suspicious(value: str) -> bool:
    plain = value.strip("\"'")
    if len(plain) < 8 or MASK in plain:
        return False
    if plain.lower() in {"test-value", "file-value", "injected", "password", "changeme", "your_api_key", "your-api-key"}:
        return False
    if plain.lower() in {"buraya-kendi-anahtarin", "langsmith_anahtarın", "openai_anahtarın", "tavily_anahtarın", "lsv2_...", "tvly-..."}:
        return False
    if plain.startswith(("<", "$", "os.", "process.", "env.", "getenv(", "environ", "test-", "fake-", "dummy-")):
        return False
    if any(ch in plain for ch in "()[]"):
        return False
    return True


def locations(text: str) -> list[tuple[str, int]]:
    matches = [("private_key", m.start()) for m in PEM.finditer(text)]
    matches += [("provider_token", m.start()) for m in TOKEN.finditer(text)]
    matches += [("hardcoded_secret", m.start("value")) for m in ASSIGN.finditer(text) if suspicious(m["value"])]
    return list(dict.fromkeys((kind, text.count("\n", 0, offset) + 1) for kind, offset in matches))


def redact(text: str) -> str:
    text = PEM.sub(MASK, text)
    text = TOKEN.sub(MASK, text)

    def replace(match):
        value = match["value"]
        if not suspicious(value):
            return match[0]
        quote = value[0] if value[:1] in {"'", '"'} else ""
        return match["prefix"] + quote + MASK + quote

    return ASSIGN.sub(replace, text)


def secret_findings(text: str, path: str) -> list[dict]:
    return [{"kind": "secret_readme" if path == "README.md" else "secret_file",
             "evidence": f"{redact(path)}:{line} — {kind}: gizli bilgi benzeri değer. Yalnızca örüntü eşleşmesi; geçerlilik doğrulanmadı.",
             "old": "", "new": path, "fixable": True} for kind, line in locations(text)]


def env_ignored(text: str) -> bool:
    # Conservative textual recommendation, not a complete Git ignore interpreter.
    rules = [line.strip() for line in text.splitlines() if line.strip() and not line.startswith("#")]
    return any(rule in {".env", "/.env", "**/.env", ".env*", "**/.env*"} for rule in rules) and not any(rule in {"!.env", "!/.env"} for rule in rules)


def scan_documents(documents: dict[str, str]) -> list[dict]:
    findings = []
    for path, text in documents.items():
        findings.extend(secret_findings(text, path))
    if documents and not env_ignored(documents.get(".gitignore", "")):
        findings.append({"kind": "env_ignore", "evidence": ".gitignore için açık bir .env dışlama kuralı öneriliyor (sınırlı metin kontrolü).", "old": "", "new": ".gitignore", "fixable": True})
    return findings


def repair_documents(documents: dict[str, str]) -> dict[str, str]:
    revised = {path: redact(text) for path, text in documents.items()}
    if revised and not env_ignored(revised.get(".gitignore", "")):
        revised[".gitignore"] = revised.get(".gitignore", "").rstrip() + "\n.env\n.env.*\n!.env.example\n"
    return revised


def collect(root: Path, files: list[str]) -> tuple[dict[str, str], list[dict], dict]:
    from .analysis import read_local

    documents = {".gitignore": ""}
    skipped = []
    total = 0
    for name in files:
        path = Path(name)
        if name == "README.md" or (path.name.startswith(".env") and path.name != ".env.example"):
            continue
        if path.suffix not in EXTENSIONS and path.name not in {".env.example", ".gitignore"}:
            continue
        if len(documents) >= 200:
            skipped.append(name)
            continue
        try:
            content = read_local(root, name)
        except (ValueError, UnicodeError):
            skipped.append(name)
            continue
        total += len(content.encode())
        if total > 5_000_000:
            skipped.append(name)
            continue
        documents[name] = content
    blockers = []
    git_checked = False
    try:
        proc = subprocess.run(["git", "-C", str(root), "ls-files", "-z"], capture_output=True, timeout=5, check=False)
        git_checked = proc.returncode == 0
        if git_checked:
            for name in proc.stdout.decode("utf-8", errors="replace").split("\0"):
                base = Path(name).name
                if base == ".env" or (base.startswith(".env.") and base != ".env.example"):
                    blockers.append({"kind": "tracked_env", "evidence": f"{redact(name)} Git tarafından izleniyor. .gitignore eklemek geçmişi veya mevcut izlemeyi temizlemez; insan incelemesi gerekli.", "old": "", "new": "", "fixable": False})
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass
    return documents, blockers, {"scanned_files": len(documents), "skipped_files": [redact(p) for p in skipped], "git_index_checked": git_checked, "env_contents_scanned": False}
