# 🛡️ AccessGuard — EAA & WCAG 2.1 Website & PDF Accessibility Auditor

[![Run on Apify](https://img.shields.io/badge/Apify_Store-Run_Live_Audit-00a67e?logo=apify&logoColor=white)](https://apify.com/accessguard-eaa/accessguard-eaa)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)

**Deterministic European Accessibility Act (EAA, Directive 2019/882) & WCAG 2.1 AA Accessibility Auditor for Websites and PDFs — in English (`en`) and Italian (`it`).**

> ☁️ **Run in the cloud with zero setup:** **[AccessGuard on Apify Store](https://apify.com/accessguard-eaa/accessguard-eaa)** — live examples: **[Audit Website (EN)](https://apify.com/accessguard-eaa/accessguard-eaa/examples/audit-website-en)** · **[Audit Website (IT)](https://apify.com/accessguard-eaa/accessguard-eaa/examples/audit-website-it)**

---

## 🎯 Why AccessGuard?

The **European Accessibility Act (EAA, Directive EU 2019/882)** applies to e-commerce sites, banking, public-facing digital services, and downloadable PDFs across the EU. Most accessibility tools only inspect web pages and ignore PDF documents — or require heavy headless browser runs.

AccessGuard audits **both websites (HTML) and PDF documents** in one fast, deterministic run and returns:
- A **0–100 compliance score** and **severity breakdown** (`critical`, `serious`, `moderate`, `minor`).
- **Prioritized issues** mapped to exact WCAG 2.1 AA / EN 301 549 criteria with code-level remediation steps.
- **English (`en`) or Italian (`it`) reports** plus **white-label agency metadata** (`agencyName`) for client deliverables.
- **Built-in SSRF protection** blocking localhost, private, and link-local IPs across every redirect hop.

---

## ✅ Checks Covered

### Websites / HTML (WCAG 2.1 AA + EAA 2019/882)
- Missing `<html lang>` or `<title>`
- Viewport meta tags disabling pinch-to-zoom (`user-scalable=no`, `maximum-scale=1`)
- Images missing `alt` attributes (`IMG_MISSING_ALT`)
- Heading hierarchy errors (`HEADING_MISSING_H1`, `HEADING_SKIP`)
- Form controls without linked `<label>` or `aria-label` (`FORM_MISSING_LABEL`)
- Empty links, generic link labels (*"click here" / "clicca qui"*), and empty buttons
- Missing `<main>` landmark & untitled `<iframe>` elements
- Inline color contrast below WCAG 4.5:1
- Missing Accessibility Statement / *Dichiarazione di Accessibilità* link

### PDF Documents (EN 301 549 / PDF-UA-1)
- Scanned / image-only pages lacking an OCR text layer (`PDF_SCANNED_NO_TEXT`)
- Untagged PDFs missing `/StructTreeRoot` (`PDF_NOT_TAGGED`) & `/MarkInfo /Marked true`
- Missing `/Lang` document catalog language & missing metadata Title
- Embedded images in untagged PDFs lacking accessible Figure/Alt descriptions
- Long documents (10+ pages) missing bookmarks/outline
- Excessive tiny font text (`< 7.5pt`)

---

## 📤 Example Output (JSON)

Each audited URL or PDF returns one structured dataset row:

```json
{
  "target": "https://example.com",
  "target_type": "url",
  "language": "en",
  "agency_name": "Acme Digital Studio",
  "score": 82,
  "status": "PARTIAL",
  "summary": {
    "critical": 0,
    "serious": 1,
    "moderate": 2,
    "minor": 0,
    "total_issues": 3
  },
  "issues": [
    {
      "code": "ACCESSIBILITY_STATEMENT_MISSING",
      "severity": "moderate",
      "wcag": "EAA Directive 2019/882",
      "message": "No link to an Accessibility Statement found.",
      "remediation": "Publish an Accessibility Statement page and link it in the site footer."
    }
  ]
}
```

---

## ⚙️ Common Use Cases

- **Web Agencies & Freelancers** — Batch-audit client sites and downloadable PDF brochures before EAA compliance handoff, with white-label metadata (`agencyName`) in English or Italian.
- **Compliance & QA Automation** — Schedule recurring WCAG/EAA checks via Apify API, webhooks, n8n, or Make and alert when score drops.
- **Lead Generation & Pre-Sales Audits** — Generate fast, evidence-backed accessibility scorecards for prospective e-commerce or institutional clients.

---

## 💻 Local CLI & Self-Hosting

One lightweight Python core also powers a local CLI, FastAPI server, and White-Label Vector PDF generator (`accessguard.report_pdf`):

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

---

## ❓ FAQ

**Does AccessGuard check both websites and PDFs in the same run?**  
Yes — pass any mix of website URLs and direct `.pdf` links in `urls`, and AccessGuard detects the content type automatically.

**Can I get remediation notes in Italian for AgID / EAA clients?**  
Yes — set `"language": "it"` in the input to receive all issue descriptions and remediation steps in Italian.

---

## 🔗 Links & Author

- **Live on Apify Store:** [apify.com/accessguard-eaa/accessguard-eaa](https://apify.com/accessguard-eaa/accessguard-eaa)
- **Live Examples:** [Audit Website (EN)](https://apify.com/accessguard-eaa/accessguard-eaa/examples/audit-website-en) · [Audit Website (IT)](https://apify.com/accessguard-eaa/accessguard-eaa/examples/audit-website-it)
- **Author:** Luca Celebrano (`luca.celebrano1@gmail.com`) · MIT License
