"""Bounded static analysis. Repository code is never executed."""
from __future__ import annotations

import json
import posixpath
import re
import shlex
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import unquote, urlsplit

MAX_BYTES = 256_000
SKIP = {".git", ".venv", "node_modules", "__pycache__", "output", "dist", "build"}


def read_local(root: Path, relative: str) -> str:
    root = root.resolve()
    path = root / relative
    # Only regular, contained files; also reject directory symlinks.
    if any(p.is_symlink() for p in [path, *path.parents] if p != root.parent):
        raise ValueError(f"Sembolik bağlantı okunmaz: {relative}")
    if not path.resolve().is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError(f"Depo içinde normal dosya bulunamadı: {relative}")
    if path.stat().st_size > MAX_BYTES:
        raise ValueError(f"Dosya boyut sınırını aşıyor: {relative}")
    return path.read_text(encoding="utf-8")


@dataclass
class Finding:
    kind: str
    evidence: str
    old: str = ""
    new: str = ""
    fixable: bool = False
    line_number: int = 0

    def dict(self) -> dict:
        return asdict(self)


def inventory(root: Path) -> dict:
    """Collect a bounded index, not arbitrary repository contents or secrets."""
    root = root.resolve()
    files: list[str] = []
    pending = [root]
    visited = 0
    while pending:
        directory = pending.pop()
        for path in sorted(directory.iterdir()):
            visited += 1
            if visited > 10_000:
                raise ValueError("Depo tarama sınırı aşıldı (10.000 giriş).")
            if path.is_symlink() or path.name in SKIP or path.name.startswith("._"):
                continue
            if path.is_dir():
                pending.append(path)
            elif path.is_file():
                files.append(path.relative_to(root).as_posix())
    scripts = {}
    if "package.json" in files:
        manifest = json.loads(read_local(root, "package.json"))
        scripts = manifest.get("scripts", {})
        if not isinstance(scripts, dict) or not all(isinstance(k, str) for k in scripts):
            raise ValueError("package.json scripts alanı bir nesne olmalı.")
    env_names = []
    if ".env.example" in files:
        for line in read_local(root, ".env.example").splitlines():
            match = re.match(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z_0-9]*)\s*=", line)
            if match and match[1] not in env_names:
                env_names.append(match[1])
    renames = {}
    try:
        diff = subprocess.run(["git", "-C", str(root), "diff", "--name-status", "-z", "--find-renames", "HEAD^", "HEAD", "--"], capture_output=True, timeout=5, check=False)
        if diff.returncode == 0:
            fields = iter(diff.stdout.decode("utf-8", errors="replace").split("\0"))
            for status in fields:
                if not status: continue
                old = next(fields, "")
                if status.startswith(("R", "C")):
                    new = next(fields, "")
                    if status.startswith("R") and new in files: renames[old] = new
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass
    return {"files": files, "scripts": sorted(scripts), "env_names": env_names, "npm_project": "package.json" in files, "renames": renames}


def analyze(text: str, facts: dict) -> list[Finding]:
    findings = []
    # Inspect fenced and inline code only, not prose containing command names.
    code_regions = re.findall(r"```[^\n]*\n(.*?)```|`([^`\n]+)`", text, re.S)
    commands = "\n".join(a or b for a, b in code_regions)
    for block in re.finditer(r"```[^\n]*\n(.*?)```", text, re.S):
        cwd = "."
        line_number = text[:block.start(1)].count("\n") + 1
        for offset, line in enumerate(block[1].splitlines()):
            try: parts = shlex.split(line.strip().removeprefix("$ "), comments=True)
            except ValueError: continue
            if not parts: continue
            if parts[0] == "cd" and len(parts) == 2:
                cwd = posixpath.normpath(posixpath.join(cwd, parts[1]))
                continue
            index = None
            if parts[0] in {"python", "python3"}: index = 1
            elif parts[:2] == ["uv", "run"]: index = 3 if len(parts) > 2 and parts[2] in {"python", "python3"} else 2
            elif parts[:3] in (["poetry", "run", "python"], ["poetry", "run", "python3"]): index = 3
            if index is None or index >= len(parts) or not parts[index].endswith(".py"): continue
            old_path = posixpath.normpath(posixpath.join(cwd, parts[index]))
            if old_path in facts["files"]: continue
            target = facts.get("renames", {}).get(old_path)
            fixable = bool(target and target in facts["files"])
            new_line = line.replace(parts[index], posixpath.relpath(target, cwd), 1) if fixable else ""
            findings.append(Finding("python_command", f"README.md:{line_number + offset} — Python dosyası bulunamadı: {old_path}." + (f" Son commit Git yeniden adlandırma kanıtı: {target}." if fixable else " Otomatik düzeltme için doğrulanmış yeniden adlandırma kanıtı yok."), line, new_line, fixable, line_number + offset))
    for name in sorted(set(re.findall(r"\bnpm\s+run\s+([\w:.-]+)", commands))):
        if not facts.get("npm_project", bool(facts["scripts"])):
            continue
        if name in facts["scripts"]:
            continue
        # An explicit, conservative alias; ambiguous substitutions need review.
        aliases = {"serve": "start", "start": "serve", "dev": "start"}
        replacement = aliases.get(name)
        fixable = replacement in facts["scripts"]
        findings.append(Finding(
            "stale_command", f"package.json scripts içinde '{name}' yok; mevcut: {', '.join(facts['scripts']) or '(boş)'}. Komutun çalışma davranışı test edilmedi.",
            f"npm run {name}", f"npm run {replacement}" if fixable else "", fixable,
        ))
    for name in facts["env_names"]:
        if not re.search(rf"(?<![\w]){re.escape(name)}(?![\w])", text):
            findings.append(Finding("missing_env", f".env.example içinde {name} tanımlı; README'de adı geçmiyor.", new=name, fixable=True))
    for target in dict.fromkeys(re.findall(r"(?<!!)\[[^\]\n]+\]\(([^\s)]+)\)", text)):
        parsed = urlsplit(target)
        if parsed.scheme or parsed.netloc or not parsed.path or target.startswith("/"):
            continue
        path = posixpath.normpath(unquote(parsed.path))
        if path in facts["files"] or any(f.startswith(path.rstrip("/") + "/") for f in facts["files"]):
            continue
        matches = [f for f in facts["files"] if Path(f).name == Path(path).name]
        replacement = matches[0] if len(matches) == 1 else ""
        findings.append(Finding(
            "broken_link", f"Yerel hedef bulunamadı: {path}" + (f"; tek isim eşleşmesi: {replacement}" if replacement else ""),
            target, replacement + (f"#{parsed.fragment}" if parsed.fragment else "") if replacement else "", bool(replacement),
        ))
    return findings


def repair(text: str, findings: list[dict]) -> str:
    """One issue category per turn; the next pass must re-evaluate the result."""
    fixable = [f for f in findings if f["fixable"]]
    if not fixable:
        return text
    category = fixable[0]["kind"]
    for finding in fixable:
        if finding["kind"] != category:
            continue
        if category == "stale_command":
            # Limit edits to code regions, and match the whole script token.
            def replace_region(match):
                return re.sub(re.escape(finding["old"]) + r"(?![\w:.-])", lambda _: finding["new"], match[0])
            text = re.sub(r"```[^\n]*\n.*?```|`[^`\n]+`", replace_region, text, flags=re.S)
        elif category == "broken_link":
            text = text.replace(f"]({finding['old']})", f"]({finding['new']})")
        elif category == "python_command":
            lines = text.splitlines(keepends=True)
            index = finding["line_number"] - 1
            if index < len(lines) and lines[index].rstrip("\r\n") == finding["old"]:
                ending = "\n" if lines[index].endswith("\n") else ""
                lines[index] = finding["new"] + ending
                text = "".join(lines)
        else:
            text = text.rstrip() + f"\n\n### `{finding['new']}`\n\nBu değişken `.env.example` içinde tanımlıdır. Değerini kendi ortamınıza göre ayarlayın.\n"
    return text
