# 🛡️ AccessGuard (`accessguard-eaa`)

**Deterministic European Accessibility Act (EAA) & WCAG 2.1 AA Accessibility Auditor for Websites and PDFs (EN / IT).**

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

## Deploy to Apify Store

1. Create a free account at [apify.com](https://apify.com) and run `apify login`.
2. From `/home/luca/accessguard`, run `apify push`.
3. Enable **Pay-per-event** pricing in the Apify Console (e.g. `$0.05–$0.15 / audited URL or PDF`).

## Author

**Luca Celebrano** — `luca.celebrano1@gmail.com` · MIT License
