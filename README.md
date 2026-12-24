# 🛡️ AccessGuard (`accessguard-eaa`)

[![Run on Apify](https://img.shields.io/badge/Apify_Store-Run_Live_Audit-00a67e?logo=apify&logoColor=white)](https://apify.com/accessguard-eaa/accessguard-eaa)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)

**Deterministic European Accessibility Act (EAA) & WCAG 2.1 AA Accessibility Auditor for Websites and PDFs (EN / IT).**

> ☁️ **Run in the cloud with zero setup:** **[AccessGuard on Apify Store](https://apify.com/accessguard-eaa/accessguard-eaa)** — live examples: **[Audit Website (EN)](https://apify.com/accessguard-eaa/accessguard-eaa/examples/audit-website-en)** · **[Audit Website (IT)](https://apify.com/accessguard-eaa/accessguard-eaa/examples/audit-website-it)**

One lightweight Python core powering **4 monetization channels**:
1. **Apify Store Actor** (`.actor/actor.json`, `Dockerfile`, `accessguard.apify_main`) — pay-per-use on the Apify marketplace, zero cold outreach.
2. **FastAPI SaaS API** (`accessguard.api`) — instant URL & PDF checks + downloadable **White-Label Vector PDF Audit Reports** for web agencies.
3. **CLI Tool** (`accessguard url ...` / `accessguard pdf ...`) — local audits & JSON/PDF export.
4. **White-Label PDF Generator** (`accessguard.report_pdf`) — agency-branded EAA remediation certificates (`--brand "Your Agency"`).

## Checks Covered

### Websites / HTML (WCAG 2.1 AA + EAA 2019/882)
- Missing `<html lang>` / `<title>`
- Viewport meta tag disabling pinch-to-zoom (`user-scalable=no`, `maximum-scale=1`)
- Images missing `alt` attribute (`IMG_MISSING_ALT`)
- Heading hierarchy issues (`HEADING_MISSING_H1`, `HEADING_SKIP`)
- Form controls without linked `<label>` or `aria-label` (`FORM_MISSING_LABEL`)
- Empty links, generic link labels (*"click here" / "clicca qui"*), empty buttons
- Missing `<main>` landmark & untitled `<iframe>` elements
- Inline color contrast below WCAG 4.5:1
- Missing Accessibility Statement / *Dichiarazione di Accessibilità* link
- Built-in **SSRF protection** (blocks localhost, private, link-local & reserved IPs across every redirect hop)

### PDF Documents (EN 301 549 / PDF-UA-1)
- Scanned / image-only pages lacking OCR text layer (`PDF_SCANNED_NO_TEXT`)
- Untagged PDF missing `/StructTreeRoot` (`PDF_NOT_TAGGED`) & `/MarkInfo /Marked true`
- Missing `/Lang` catalog language & missing metadata Title
- Embedded images in untagged PDFs lacking accessible Figure/Alt descriptions
- Long documents (10+ pages) missing bookmarks/outline
- Excessive tiny font text (`< 7.5pt`)

## Quickstart

```bash
pip install -e ".[dev]"

# Run tests
pytest -v

# Audit a website (Italian report + white-label PDF)
accessguard url https://example.com --lang it --brand "Mia Agenzia Web" --pdf-out report.pdf

# Audit a PDF document (English JSON)
accessguard pdf document.pdf --lang en --json

# Run FastAPI server
uvicorn accessguard.api:app --reload --port 8001
```

## Live on Apify Store

Use it directly without installing anything at **[apify.com/accessguard-eaa/accessguard-eaa](https://apify.com/accessguard-eaa/accessguard-eaa)** (pay-per-event pricing from `$0.05–$0.10 / audited URL or PDF`), or run `apify push` to deploy your own fork.

## Author

**Luca Celebrano** — `luca.celebrano1@gmail.com` · MIT License
