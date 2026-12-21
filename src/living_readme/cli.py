from __future__ import annotations

import argparse
import difflib
import json
import os
import sys
from pathlib import Path

from .analysis import inventory, read_local
from .config import load_settings
from .security import collect, redact
from .reporting import render_report
from .workflow import build_graph, run


def export(result: dict, output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    diff = "".join(difflib.unified_diff(
        redact(result["original"]).splitlines(keepends=True), redact(result["candidate"]).splitlines(keepends=True),
        fromfile="a/README.md", tofile="b/README.md",
    ))
    report = {k: result[k] for k in ("mode", "iteration", "stopped", "history", "findings")}
    report["repo_name"] = result.get("repo_name", "README incelemesi")
    report["validation"] = "static_only; no repository commands executed; human review required"
    report["security_scope"] = result["security_scope"]
    report["security_proposals"] = []
    for name, text in result["security_documents"].items():
        if text != result["security_originals"].get(name, ""):
            relative = Path(name)
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError("Geçersiz güvenlik önerisi dosya yolu.")
            destination = output / "security-proposals" / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(redact(text), encoding="utf-8")
            report["security_proposals"].append(name)
    (output / "README.proposed.md").write_text(redact(result["candidate"]), encoding="utf-8")
    (output / "changes.diff").write_text(diff, encoding="utf-8")
    (output / "report.json").write_text(redact(json.dumps(report, ensure_ascii=False, indent=2)), encoding="utf-8")
    (output / "workflow.mmd").write_text(build_graph().get_graph().draw_mermaid(), encoding="utf-8")
    (output / "README.original.md").write_text(redact(result["original"]), encoding="utf-8")
    (output / "report.html").write_text(render_report(result, report, diff), encoding="utf-8")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="LangGraph ile README analiz ve düzeltme döngüsü")
    parser.add_argument("repo", type=Path, help="Yerel depo klasörü; README.md depo kökünde olmalı")
    parser.add_argument("--output", type=Path, default=Path("output/latest"))
    parser.add_argument("--max-rounds", type=int, default=5)
    parser.add_argument("--check", action="store_true", help="Yalnızca analiz et; bulgu varsa çıkış kodu 1")
    parser.add_argument("--fail-on-drift", action="store_true", help="Öneri düzelse bile ilk analizde bulgu varsa çıkış kodu 1 (CI)")
    parser.add_argument("--mode", choices=["rules", "ai"], default="rules")
    parser.add_argument("--model", help="Model adı; verilmezse OPENAI_MODEL veya gpt-4.1-mini")
    parser.add_argument("--env-file", type=Path, default=Path(".env"), help="Ayar dosyası; varsayılan çalıştırılan klasördeki .env")
    parser.add_argument("--apply", action="store_true", help="Kontroller geçtiyse öneriyi yerel README'ye yaz")
    args = parser.parse_args(argv)
    if args.check and args.apply:
        parser.error("--check ve --apply birlikte kullanılamaz.")
    if args.mode == "ai" and args.apply:
        parser.error("AI önerileri önce changes.diff üzerinden insan incelemesi gerektirir; --apply yalnızca rules modunda kullanılabilir.")
    try:
        load_settings(args.env_file)
        root = args.repo.resolve()
        if not root.is_dir():
            raise ValueError("Depo klasörü bulunamadı.")
        output = args.output.resolve()
        # Never let exporting artifacts overwrite a repository's source files.
        if output == root or root.is_relative_to(output):
            raise ValueError("Çıktı klasörü depo kökü veya onun üst klasörü olamaz.")
        text = read_local(root, "README.md")
        facts = inventory(root)
        documents, blockers, scope = collect(root, facts["files"])
        result = run(text, facts, 0 if args.check else args.max_rounds, args.mode,
                     args.model or os.environ.get("OPENAI_MODEL") or "gpt-4.1-mini",
                     documents, blockers, scope)
        result["repo_name"] = root.name
        export(result, output)
        for row in result["history"]:
            print(f"Tur {row['round']}: {row['remaining']} bulgu (azalma: {row['resolved_since_previous']})")
        print(f"Durum: {result['stopped']} | Rapor: {output / 'report.html'}")
        print("Statik doğrulama yapıldı; depo komutları çalıştırılmadı.")
        if any(content != result["security_originals"].get(name, "") for name, content in result["security_documents"].items()):
            print("Güvenlik düzeltmeleri öneridir: security-proposals/ klasörünü inceleyin; kaynak dosyalar değiştirilmedi.")
        if args.apply:
            if any(content != result["security_originals"].get(name, "") for name, content in result["security_documents"].items()):
                print("Güvenlik dosyası önerilerini security-proposals/ altında inceleyin. Kaynak dosyalar veya README otomatik uygulanmadı.", file=sys.stderr)
                return 1
            if result["findings"]:
                print("Kalan bulgular nedeniyle README değiştirilmedi.", file=sys.stderr)
                return 1
            # Recheck file containment and concurrent edits immediately before write.
            if read_local(root, "README.md") != text:
                raise ValueError("README çalışma sırasında değişti; tekrar analiz edin.")
            (root / "README.md").write_text(result["candidate"], encoding="utf-8")
            print("Yerel README güncellendi. Git üzerinden değişikliği inceleyebilirsiniz.")
        return 1 if result["findings"] or (args.fail_on_drift and result["history"][0]["remaining"]) else 0
    except Exception as exc:
        print(f"İşlem tamamlanamadı: {redact(str(exc))}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
