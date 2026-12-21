"""Prepare README-only proposals in a disposable GitHub Actions checkout."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .analysis import inventory, read_local
from .cli import export
from .security import collect, redact
from .workflow import run


def prepare(root: Path, output: Path, mode: str = "rules", model: str = "gpt-4.1-mini") -> dict:
    root = root.resolve()
    output = output.resolve()
    if output.is_relative_to(root) or root.is_relative_to(output):
        raise ValueError("Otomasyon raporu hedef deponun dışında tutulmalı.")
    original = read_local(root, "README.md")
    facts = inventory(root)
    documents, blockers, scope = collect(root, facts["files"])
    result = run(original, facts, mode=mode, model=model,
                 security_documents=documents, security_blockers=blockers, security_scope=scope)
    result["repo_name"] = root.name
    export(result, output)
    ready = not result["findings"] and result["candidate"] != original
    reason = "proposal_ready" if ready else "needs_review" if result["findings"] else "no_readme_change"
    initial = result["history"][0]["remaining"]
    body = (
        "## README güncelleme önerisi\n\n"
        "Bu taslak PR yalnızca `README.md` için hazırlanmıştır. "
        "Ana dala doğrudan değişiklik uygulanmaz; otomatik birleştirme yapılmaz.\n\n"
        f"- İlk analiz: {initial} bulgu\n"
        f"- Aday üzerinde kalan bulgu: {len(result['findings'])}\n"
        f"- Düzeltme turu: {result['iteration']}\n\n"
        "Kontroller statiktir; depo komutları çalıştırılmadı. "
        "Güvenlik kaynak dosyası önerileri bu PR'a dahil edilmez. "
        "Maskelenmiş raporlar workflow'un `readme-loop-report` artifact'inde bulunur. "
        "Öneriyi inceleyip birleştirme kararını depo sahibi verir.\n"
    )
    (output / "pull-request-body.md").write_text(body, encoding="utf-8")
    (output / "automation.json").write_text(json.dumps({"ready": ready, "reason": reason}, indent=2), encoding="utf-8")
    return {"ready": ready, "reason": reason, "result": result}


def stage_readme(root: Path, proposal: dict) -> bool:
    if not proposal["ready"]:
        return False
    result = proposal["result"]
    if result["findings"]:
        raise ValueError("Bulgular bitmeden PR adayı hazırlanamaz.")
    if read_local(root, "README.md") != result["original"]:
        raise ValueError("README analizden sonra değişti; aday uygulanmadı.")
    # Only the ephemeral checkout is changed, never source proposals or base refs.
    (root / "README.md").write_text(redact(result["candidate"]), encoding="utf-8")
    return True


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Geçici Actions checkout'unda README önerisi hazırla")
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mode", choices=["rules", "ai"], default="rules")
    parser.add_argument("--model", default="gpt-4.1-mini")
    args = parser.parse_args(argv)
    if os.environ.get("GITHUB_ACTIONS") != "true":
        parser.error("Bu komut yalnızca geçici GitHub Actions checkout'u içindir. Yerelde living-readme kullanın.")
    try:
        proposal = prepare(args.repo, args.output, args.mode, args.model)
        changed = stage_readme(args.repo, proposal)
        if os.environ.get("GITHUB_OUTPUT"):
            with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as stream:
                stream.write(f"changed={'true' if changed else 'false'}\n")
        print(f"Öneri durumu: {proposal['reason']}; README önerisi: {changed}")
        return 0
    except Exception as exc:
        print(f"PR önerisi hazırlanamadı: {redact(str(exc))}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
