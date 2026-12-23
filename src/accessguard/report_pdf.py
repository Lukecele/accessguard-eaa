"""White-label vector PDF Accessibility Audit Report generator (EN/IT) via PyMuPDF Story."""

from __future__ import annotations

import hashlib
import html
import io
import time

import fitz  # pymupdf

from .models import AuditReport, t

_SEV_STYLE = {
    "critical": ("#b91c1c", "#fef2f2", "CRITICAL", "CRITICO"),
    "serious": ("#b45309", "#fffbeb", "SERIOUS", "GRAVE"),
    "moderate": ("#1d4ed8", "#eff6ff", "MODERATE", "MODERATO"),
    "minor": ("#475569", "#f1f5f9", "MINOR", "MINORE"),
}


def generate_pdf_report(
    report: AuditReport,
    *,
    brand_name: str | None = None,
    max_issues: int | None = None,
) -> bytes:
    """Render an executive white-label EAA/WCAG Audit Report PDF."""
    lang = report.lang
    brand = (brand_name or report.brand_name or "AccessGuard EAA Auditor").strip()
    date_str = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
    cert_hash = hashlib.sha256(
        f"{report.target}:{report.score}:{len(report.issues)}:{date_str}".encode("utf-8")
    ).hexdigest()[:14].upper()

    score_color = "#047857" if report.status == "pass" else ("#b45309" if report.status == "warning" else "#b91c1c")
    status_label = {
        "pass": t(lang, "PASS (Automated)", "CONFORME (Automatico)"),
        "warning": t(lang, "NEEDS ATTENTION", "DA MIGLIORARE"),
        "fail": t(lang, "NON-COMPLIANT RISK", "RISCHIO NON CONFORMITÀ"),
    }[report.status]

    shown_issues = report.issues if max_issues is None else report.issues[:max_issues]
    hidden_count = max(0, len(report.issues) - len(shown_issues))

    rows_html = []
    if not shown_issues:
        rows_html.append(
            f"<p style='color:#047857;font-weight:bold;'>"
            f"{html.escape(t(lang, 'No automated accessibility issues found.', 'Nessun problema automatico di accessibilità rilevato.'))}"
            f"</p>"
        )
    for idx, iss in enumerate(shown_issues, 1):
        fg, bg, lbl_en, lbl_it = _SEV_STYLE.get(iss.severity, _SEV_STYLE["minor"])
        sev_label = lbl_it if lang == "it" else lbl_en
        samples_html = ""
        if iss.samples:
            safe_samples = ", ".join(html.escape(s) for s in iss.samples[:5])
            samples_html = (
                f"<div style='font-size:8.5pt;color:#475569;margin-top:3pt;'>"
                f"<b>{t(lang, 'Examples', 'Esempi')}:</b> {safe_samples}</div>"
            )
        rows_html.append(
            f"""
            <div style="border-left:3.5pt solid {fg}; background-color:{bg}; padding:8pt 10pt; margin-bottom:8pt;">
              <div style="font-size:8pt;color:{fg};font-weight:bold;">
                #{idx} &middot; {sev_label} &middot; {html.escape(iss.wcag_ref)}
                {f' &middot; ({iss.count}x)' if iss.count > 1 else ''}
              </div>
              <div style="font-size:10.5pt;font-weight:bold;color:#0f172a;margin-top:2pt;">
                {html.escape(iss.title)}
              </div>
              <div style="font-size:9pt;color:#334155;margin-top:3pt;">
                {html.escape(iss.description)}
              </div>
              <div style="font-size:9pt;color:#0f172a;margin-top:4pt;">
                <b>{t(lang, 'Recommended fix', 'Azione consigliata')}:</b> {html.escape(iss.fix)}
              </div>
              {samples_html}
            </div>
            """
        )

    if hidden_count > 0:
        rows_html.append(
            f"<div style='border:1pt solid #f59e0b;background-color:#fffbeb;padding:8pt 10pt;font-size:9pt;color:#92400e;'>"
            f"<b>{t(lang, 'Preview Mode:', 'Modalità Anteprima:')}</b> "
            f"{t(lang, f'{hidden_count} additional issue(s) hidden. Unlock the full report to view every fix.', f'{hidden_count} altro/i problema/i nascosti. Sblocca il report completo per vedere tutti i fix.')}"
            f"</div>"
        )

    disclaimer = t(
        lang,
        "Disclaimer: Automated screening detects key technical EAA / EN 301 549 / WCAG 2.1 AA / PDF-UA issues. Full legal compliance also requires manual keyboard, screen-reader, and visual contrast verification.",
        "Nota: Il controllo automatico rileva le principali criticità tecniche EAA / EN 301 549 / WCAG 2.1 AA / PDF-UA. La piena conformità legale richiede anche verifiche manuali da tastiera, screen reader e contrasto visivo.",
    )

    doc_html = f"""
    <html>
    <head>
      <style>
        body {{ font-family: sans-serif; color: #0f172a; font-size: 9.5pt; line-height: 1.4; }}
        h1 {{ font-size: 18pt; margin: 0 0 4pt 0; color: #0f172a; }}
        h2 {{ font-size: 12pt; margin: 14pt 0 6pt 0; color: #0f172a; border-bottom: 1pt solid #cbd5e1; padding-bottom: 3pt; }}
        table.kpi {{ width: 100%; border-collapse: collapse; margin: 10pt 0; }}
        table.kpi td {{ border: 1pt solid #e2e8f0; padding: 7pt; text-align: center; background-color: #f8fafc; }}
      </style>
    </head>
    <body>
      <div style="background-color:#0f172a;color:#ffffff;padding:12pt 14pt;margin-bottom:12pt;">
        <div style="font-size:8pt;color:#34d399;font-weight:bold;">{html.escape(brand.upper())}</div>
        <div style="font-size:16pt;font-weight:bold;margin-top:2pt;">
          {t(lang, 'EAA & WCAG 2.1 AA Accessibility Audit Report', 'Report di Audit Accessibilità EAA & WCAG 2.1 AA')}
        </div>
        <div style="font-size:8.5pt;color:#cbd5e1;margin-top:3pt;">
          {t(lang, 'Target', 'Risorsa')}: {html.escape(report.target)} &middot; {html.escape(date_str)} &middot; Ref: AG-{cert_hash}
        </div>
      </div>

      <table class="kpi">
        <tr>
          <td>
            <div style="font-size:7.5pt;color:#64748b;font-weight:bold;">{t(lang, 'SCORE', 'PUNTEGGIO')}</div>
            <div style="font-size:18pt;font-weight:bold;color:{score_color};">{report.score}/100</div>
            <div style="font-size:7.5pt;color:{score_color};font-weight:bold;">{status_label}</div>
          </td>
          <td>
            <div style="font-size:7.5pt;color:#64748b;font-weight:bold;">{t(lang, 'CRITICAL', 'CRITICI')}</div>
            <div style="font-size:16pt;font-weight:bold;color:#b91c1c;">{report.critical_count}</div>
          </td>
          <td>
            <div style="font-size:7.5pt;color:#64748b;font-weight:bold;">{t(lang, 'SERIOUS', 'GRAVI')}</div>
            <div style="font-size:16pt;font-weight:bold;color:#b45309;">{report.serious_count}</div>
          </td>
          <td>
            <div style="font-size:7.5pt;color:#64748b;font-weight:bold;">{t(lang, 'MODERATE', 'MODERATI')}</div>
            <div style="font-size:16pt;font-weight:bold;color:#1d4ed8;">{report.moderate_count}</div>
          </td>
          <td>
            <div style="font-size:7.5pt;color:#64748b;font-weight:bold;">{t(lang, 'MINOR', 'MINORI')}</div>
            <div style="font-size:16pt;font-weight:bold;color:#475569;">{report.minor_count}</div>
          </td>
        </tr>
      </table>

      <p style="font-size:9.5pt;color:#334155;">{html.escape(report.summary)}</p>

      <h2>{t(lang, 'Prioritized Findings & Remediation Plan', 'Criticità Prioritarie e Piano di Adeguamento')}</h2>
      {"".join(rows_html)}

      <p style="margin-top:14pt;font-size:7.5pt;color:#64748b;border-top:1pt solid #e2e8f0;padding-top:6pt;">
        {html.escape(disclaimer)}
      </p>
    </body>
    </html>
    """

    mediabox = fitz.paper_rect("a4")
    where = mediabox + (36, 36, -36, -36)
    story = fitz.Story(html=doc_html)
    buf = io.BytesIO()
    writer = fitz.DocumentWriter(buf)
    more = True
    while more:
        device = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(device)
        writer.end_page()
    writer.close()
    return buf.getvalue()
