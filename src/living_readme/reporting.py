"""Offline report UI; repository Markdown is rendered with raw HTML disabled."""
from __future__ import annotations

from html import escape
from pathlib import Path
from urllib.parse import quote

from markdown_it import MarkdownIt

from .security import redact

LABELS = {
    "secret_readme": "Gizli bilgi", "secret_file": "Gizli bilgi",
    "stale_command": "Çalıştırma komutu", "missing_env": "Ortam değişkeni",
    "broken_link": "Yerel bağlantı", "env_ignore": "Git dışlama kuralı", "tracked_env": "İzlenen ayar dosyası",
    "python_command": "Python çalıştırma yolu",
}


def e(value) -> str:
    return escape(redact(str(value)), quote=True)


def markdown(text: str) -> str:
    return MarkdownIt("commonmark", {"html": False}).enable("table").disable("image").render(redact(text))


def render_report(result: dict, report: dict, diff: str) -> str:
    history = result["history"]
    first, last = history[0]["remaining"], len(result["findings"])
    resolved = first - last
    passed = last == 0
    status = "Kontroller tamamlandı" if passed else "İnceleme gerekiyor"
    mode = "AI destekli" if result["mode"] == "ai" else "Kural tabanlı"
    scope = result.get("security_scope", {})
    css = Path(__file__).with_name("report.css").read_text(encoding="utf-8")
    rounds = []
    for row in history:
        n = row["round"]
        width = row["remaining"] / max(first, 1) * 100
        title = "İlk analiz" if n == 0 else f"Düzeltme turu {n}"
        previous = history[max(0, n - 1)].get("findings", [])
        remaining_keys = {(f["kind"], f["evidence"], f["new"]) for f in row.get("findings", [])}
        kinds = list(dict.fromkeys(LABELS.get(f["kind"], "Diğer") for f in previous
                                   if (f["kind"], f["evidence"], f["new"]) not in remaining_keys))
        note = "Belge ve depo kanıtları incelendi." if n == 0 else (" · ".join(kinds[:3]) or "Aday yeniden değerlendirildi.")
        if row.get("rejected_candidate_findings") is not None:
            note = "İlerlemeyen aday reddedildi; önceki öneri korundu."
        rounds.append(f'<li class="round"><span class="round-index">{n:02}</span><div class="round-label"><strong>{title}</strong><span>{e(note)}</span></div><div class="track"><i style="width:{width:.2f}%"></i></div><span class="round-count">{row["remaining"]}<small>bulgu</small></span></li>')
    finding_rows = []
    current = result["findings"]
    for i, finding in enumerate(history[0]["findings"], 1):
        still_open = any((f["kind"], f["new"], f["evidence"]) == (finding["kind"], finding["new"], finding["evidence"]) for f in current)
        badge = "Açık" if still_open else "Öneride giderildi"
        finding_rows.append(f'<li class="finding"><span class="finding-no">{i:02}</span><div><h3>{e(LABELS.get(finding["kind"], finding["kind"]))}</h3><p>{e(finding["evidence"])}</p></div><span class="pill {"amber" if still_open else "green"}">{badge}</span></li>')
    diff_lines = []
    for line in diff.splitlines():
        cls = "meta" if line.startswith(("---", "+++", "@@")) else "added" if line.startswith("+") else "removed" if line.startswith("-") else "context"
        diff_lines.append(f'<span class="diff-line {cls}">{e(line) or " "}</span>')
    proposals = []
    for name in report.get("security_proposals", []):
        href = quote("security-proposals/" + name, safe="/")
        proposals.append(f'<a class="file-row" href="{e(href)}" download><span class="file-icon" aria-hidden="true">↳</span><code>{e(name)}</code><span>Öneriyi indir ↗</span></a>')
    open_rows = "".join(f'<li>{e(f["evidence"])}</li>' for f in current)
    skipped = len(scope.get("skipped_files", []))
    git = "Kontrol edildi" if scope.get("git_index_checked") else "Kontrol edilemedi"
    original = result.get("original", "")
    svg = '<svg viewBox="0 0 36 36" fill="none" aria-hidden="true"><path d="M28 13a11 11 0 1 0 1 9M28 5v8h-8" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    return f'''<!doctype html>
<html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'">
<title>Readme Loop — İnceleme raporu</title><style>{css}</style></head>
<body><a class="skip" href="#main">İçeriğe geç</a>
<aside class="sidebar"><a class="brand" href="#overview">{svg}<span>readme<span class="brand-light">loop</span></span></a>
<div class="sidebar-caption">DOKÜMANTASYON BAKIMI</div>
<nav aria-label="Rapor bölümleri"><a href="#overview"><span>01</span> Genel bakış</a><a href="#iterations"><span>02</span> İyileştirme döngüsü</a><a href="#changes"><span>03</span> Belge değişiklikleri</a><a href="#findings"><span>04</span> Bulgular</a><a href="#files"><span>05</span> Dosya önerileri</a></nav>
<div class="sidebar-bottom"><span class="tiny-label">ÇALIŞMA BİÇİMİ</span><strong>{mode}</strong><p>LangGraph ile analiz,<br>düzeltme ve yeniden kontrol.</p><span class="version">v0.1 / LOCAL REPORT</span></div></aside>
<main id="main"><header class="topbar"><span>Çalışma alanı <b>/</b> {e(report.get("repo_name", "README incelemesi"))}</span><span class="top-tag">YEREL RAPOR <i></i></span></header>
<section id="overview" class="hero"><div class="eyebrow"><span class="dot"></span> README İNCELEMESİ</div>
<div class="hero-row"><div><h1>Her değişiklik,<br>bir daha kontrol.</h1><p class="intro">Belgenin nerede eskidiğini, neyin düzeltildiğini<br class="desktop-br"> ve hangi önerilerin incelenmesi gerektiğini görün.</p></div><div class="result-stamp {"success" if passed else "review"}"><span class="stamp-icon">{"✓" if passed else "!"}</span><strong>{status}</strong><span>{"Desteklenen kontrollerde açık bulgu yok." if passed else f"{last} bulgu için insan incelemesi gerekli."}</span><a href="#changes">Değişikliklere git <span aria-hidden="true">↗</span></a></div></div>
<div class="metrics"><div><span>Başlangıç bulgusu</span><strong>{first:02}<small>tespit</small></strong></div><div><span>Öneride giderilen</span><strong>{resolved:02}<small>bulgu</small></strong></div><div><span>Kalan bulgu</span><strong class="{"positive" if passed else "warning"}">{last:02}<small>açık</small></strong></div><div><span>Düzeltme turu</span><strong>{result["iteration"]:02}<small>tur</small></strong></div></div></section>
<section id="iterations"><div class="section-heading"><div><span class="section-number">02 / SÜREÇ</span><h2>İyileştirme izi</h2></div><p>Her öneri aynı kontrollerden yeniden geçti.</p></div><ol class="rounds">{"".join(rounds)}</ol></section>
<section id="changes"><div class="section-heading"><div><span class="section-number">03 / BELGE</span><h2>Neler değişti?</h2></div><a class="text-link" href="README.proposed.md" download>README önerisini indir ↗</a></div>
<div class="document-shell"><div class="document-toolbar"><span class="document-name">▤ &nbsp; README.md</span><div class="switcher" aria-label="Belge görünümü"><button type="button" data-view="diff" aria-pressed="true">Değişiklikler</button><button type="button" data-view="proposed" aria-pressed="false">Önerilen belge</button><button type="button" data-view="original" aria-pressed="false">İlk belge</button></div></div>
<div id="view-diff" class="view"><div class="diff-legend"><span><b class="legend-added">+</b> Eklenen</span><span><b class="legend-removed">−</b> Çıkarılan</span><a href="changes.diff" download>Fark dosyası ↗</a></div><pre class="diff-code" tabindex="0" aria-label="README değişiklikleri"><code>{"".join(diff_lines) or '<span class="diff-line context">Görünür metin değişikliği yok. Maskeleme işlemleri için bulgu geçmişini inceleyin.</span>'}</code></pre></div>
<article id="view-proposed" class="view markdown" hidden>{markdown(result["candidate"])}</article><article id="view-original" class="view markdown" hidden>{markdown(original)}</article></div>
<p class="fine-print">Tanınan gizli değerler ilk belgede ve fark görünümünde de maskelenir.</p></section>
<section id="findings"><div class="section-heading"><div><span class="section-number">04 / KANITLAR</span><h2>Bulguların dökümü</h2></div><span class="count-label">{first} başlangıç bulgusu</span></div><ul class="findings">{"".join(finding_rows) or '<li class="empty">Desteklenen kontrollerde bulgu bulunmadı.</li>'}</ul>
{f'<div class="open-findings"><h3>İnceleme bekleyenler</h3><ul>{open_rows}</ul></div>' if current else ''}</section>
<section id="files"><div class="section-heading"><div><span class="section-number">05 / ÇIKTILAR</span><h2>Dosya önerileri</h2></div><span class="count-label">İnsan incelemesi için</span></div><div class="file-list">{"".join(proposals) or '<p class="empty">Ek kaynak dosyası önerisi yok.</p>'}</div><p class="fine-print">Kaynak dosyalar değiştirilmedi. Öneriler, uygulamadan önce incelenmelidir.</p></section>
<details class="scope"><summary><span>Kapsam ve doğrulama notları</span><span aria-hidden="true">+</span></summary><div><dl><div><dt>Taranan metin dosyası</dt><dd>{scope.get("scanned_files", "—")}</dd></div><div><dt>Atlanan dosya</dt><dd>{skipped}</dd></div><div><dt>Git indeksi</dt><dd>{git}</dd></div><div><dt>Çalışma durumu</dt><dd><code>{e(result["stopped"])}</code></dd></div></dl><p>Kontroller statiktir; komutlar çalıştırılmadı. Sıfır bulgu, belgenin tüm doğruluğunu veya uygulamanın güvenliğini kanıtlamaz. Gerçek .env içeriği taranmadı. Sızmış anahtarların iptali ve Git geçmişinin temizlenmesi otomatik yapılmaz.</p><a class="text-link" href="report.json" download>Teknik raporu indir ↗</a></div></details>
<footer><a class="footer-brand" href="#overview">readmeloop <span>↺</span></a><span>Analiz. Düzeltme. Yeniden değerlendirme.</span><a href="workflow.mmd" download>Akış şeması ↗</a></footer></main>
<script>document.querySelectorAll('[data-view]').forEach(function(button){{button.addEventListener('click',function(){{document.querySelectorAll('[data-view]').forEach(function(b){{b.setAttribute('aria-pressed',String(b===button));}});document.querySelectorAll('.view').forEach(function(panel){{panel.hidden=panel.id!=='view-'+button.dataset.view;}});}});}});</script></body></html>'''
