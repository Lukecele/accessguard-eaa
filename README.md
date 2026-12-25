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
- **English (`en`) or Italian (`it`) reports** (`lang`) plus **white-label agency metadata** (`brandName`) for client deliverables.
- **Fair Pay-per-Event billing:** URLs that fail to load, return HTTP errors, or exceed size limits are logged in the Key-Value Store (`ERRORS`) and **are not pushed to the dataset or charged**.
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
  "lang": "en",
  "score": 94,
  "status": "pass",
  "summary": "Found 1 accessibility issue type(s) (0 critical, 0 serious) — Compliance Score: 94/100.",
  "counts": {
    "total": 1,
    "critical": 0,
    "serious": 0,
    "moderate": 1,
    "minor": 0
  },
  "issues": [
    {
      "code": "EAA_MISSING_ACCESSIBILITY_STATEMENT",
      "severity": "moderate",
      "wcag_ref": "EU EAA 2019/882 / EN 301 549",
      "title": "No Accessibility Statement link detected",
      "description": "Under the European Accessibility Act (EAA), covered sites should link visibly to an Accessibility Statement (typically in the footer).",
      "fix": "Publish an Accessibility Statement page describing compliance status and feedback channel, and link it in your footer.",
      "count": 1,
      "samples": []
    }
  ],
  "metadata": {
    "title": "Example Domain",
    "html_lang": "en",
    "images_total": 0,
    "headings_count": 1,
    "form_controls_count": 0,
    "has_main_landmark": true,
    "has_skip_link": false,
    "has_accessibility_statement": false,
    "http_status": 200
  },
  "brand_name": "Acme Digital Studio"
}
```

---

## ⚙️ Common Use Cases

- **Web Agencies & Freelancers** — Batch-audit client sites and downloadable PDF brochures before EAA compliance handoff, with white-label metadata (`brandName`) in English or Italian.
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
Yes — set `"lang": "it"` in the input to receive all issue descriptions and remediation steps in Italian.

---

## 🔗 Related Actors & Author

- **Live on Apify Store:** [apify.com/accessguard-eaa/accessguard-eaa](https://apify.com/accessguard-eaa/accessguard-eaa)
- **Live Examples:** [Audit Website (EN)](https://apify.com/accessguard-eaa/accessguard-eaa/examples/audit-website-en) · [Audit Website (IT)](https://apify.com/accessguard-eaa/accessguard-eaa/examples/audit-website-it)
- **Related Apify Actors by the Same Author:**
  - **[GEO & AEO Audit — AI Search Readiness & `llms.txt` Checker](https://apify.com/accessguard-eaa/geo-aeo-llms-audit)** — Pair with AccessGuard to audit websites for ChatGPT, Perplexity & Claude crawlers, `/llms.txt`, and Schema.org.
  - **[CiteGuard — Scientific Citation, DOI & Retraction Verifier](https://apify.com/accessguard-eaa/citeguard-apify)** — Verify DOIs, PMIDs, arXiv IDs, and BibTeX bibliographies against 5 registries.
  - **[Paper Pulse — PubMed, bioRxiv & medRxiv Literature Scraper](https://apify.com/accessguard-eaa/paper-pulse-apify)** — Search biomedical literature with automated clinical metric extraction.
- **Author:** [Luca Celebrano](https://lucacelebrano.me/) (`luca.celebrano1@gmail.com`) · MIT License
