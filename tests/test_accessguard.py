"""Comprehensive tests for AccessGuard EAA & WCAG 2.1 AA auditor."""

from __future__ import annotations

import fitz
import pytest
from fastapi.testclient import TestClient

from accessguard.api import app
from accessguard.report_pdf import generate_pdf_report
from accessguard.scanner_pdf import scan_pdf_bytes
from accessguard.scanner_web import scan_html, validate_public_url


def _make_sample_pdf(*, title: str = "", with_text: bool = True, with_image: bool = False, pages: int = 1) -> bytes:
    doc = fitz.open()
    if title:
        doc.set_metadata({"title": title})
    for i in range(pages):
        page = doc.new_page(width=595, height=842)
        if with_text:
            page.insert_text((72, 72), f"Sample accessible test document page {i + 1} with enough readable text.", fontsize=11)
        if with_image:
            # Tiny valid 1x1 PNG pixmap
            pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 10, 10), False)
            pix.clear_with(200)
            page.insert_image(fitz.Rect(72, 120, 172, 220), pixmap=pix)
    data = doc.tobytes()
    doc.close()
    return data


def test_scan_html_flags_wcag_and_eaa_issues_en_and_it() -> None:
    bad_html = """
    <html>
      <head>
        <meta name="viewport" content="width=device-width, initial-scale=1, user-scalable=no">
      </head>
      <body>
        <h1>Welcome</h1>
        <h3>Skipped heading</h3>
        <img src="banner.jpg">
        <form><input type="email" name="email"></form>
        <a href="/go">Click here</a>
        <a href="/empty"></a>
        <button></button>
        <iframe src="https://example.org/embed"></iframe>
        <p style="color: #aaaaaa; background-color: #ffffff;">Low contrast text</p>
      </body>
    </html>
    """
    rep_en = scan_html(bad_html, target="https://bad.example", lang="en")
    codes = {i.code for i in rep_en.issues}
    assert "HTML_MISSING_LANG" in codes
    assert "HTML_MISSING_TITLE" in codes
    assert "HTML_VIEWPORT_BLOCKS_ZOOM" in codes
    assert "IMG_MISSING_ALT" in codes
    assert "HEADING_SKIP" in codes
    assert "FORM_MISSING_LABEL" in codes
    assert "LINK_GENERIC_TEXT" in codes
    assert "LINK_EMPTY" in codes
    assert "BUTTON_EMPTY" in codes
    assert "LANDMARK_MISSING_MAIN" in codes
    assert "IFRAME_MISSING_TITLE" in codes
    assert "CONTRAST_LOW_INLINE" in codes
    assert "EAA_MISSING_ACCESSIBILITY_STATEMENT" in codes
    assert rep_en.status == "fail"
    assert rep_en.score < 50

    rep_it = scan_html(bad_html, target="https://bad.example", lang="it")
    assert rep_it.lang == "it"
    assert "mancante" in rep_it.issues[0].title.lower() or "non" in rep_it.summary.lower() or "rilevati" in rep_it.summary.lower()


def test_scan_html_clean_page_passes() -> None:
    good_html = """
    <!doctype html>
    <html lang="en">
      <head>
        <title>Accessible Demo Site</title>
        <meta name="viewport" content="width=device-width, initial-scale=1">
      </head>
      <body>
        <main>
          <h1>Accessible Demo</h1>
          <h2>Overview</h2>
          <img src="logo.png" alt="Demo company logo">
          <label for="em">Email</label>
          <input id="em" type="email">
          <button type="submit">Send message</button>
          <p><a href="/accessibility">Accessibility Statement</a></p>
        </main>
      </body>
    </html>
    """
    rep = scan_html(good_html, target="https://good.example", lang="en")
    assert rep.issues == []
    assert rep.score == 100
    assert rep.status == "pass"


def test_ssrf_protection_blocks_private_and_local_targets() -> None:
    for bad in ("http://localhost:8000", "http://127.0.0.1/secret", "http://0.0.0.0/", "http://169.254.169.254/latest/meta-data", "file:///etc/passwd"):
        with pytest.raises(ValueError):
            validate_public_url(bad)


def test_button_with_accessible_img_or_svg_not_flagged_empty() -> None:
    html = """
    <!doctype html>
    <html lang="en">
      <head><title>Real Page Title</title></head>
      <body>
        <main>
          <h1>Icons Test</h1>
          <button><img src="menu.png" alt="Open menu"></button>
          <button><svg aria-label="Close modal"><path d="M0 0"/></svg></button>
          <button><svg><title>Search</title><circle r="5"/></svg></button>
          <a href="/accessibility">Accessibility Statement</a>
        </main>
      </body>
    </html>
    """
    rep = scan_html(html, target="https://icons.example", lang="en")
    codes = {i.code for i in rep.issues}
    assert "BUTTON_EMPTY" not in codes
    assert rep.metadata["title"] == "Real Page Title"


def test_scan_pdf_flags_untagged_missing_meta_and_scanned_pages() -> None:
    scanned_bytes = _make_sample_pdf(title="", with_text=False, with_image=True, pages=12)
    rep = scan_pdf_bytes(scanned_bytes, filename="scanned_brochure.pdf", lang="it")
    codes = {i.code for i in rep.issues}
    assert "PDF_SCANNED_NO_TEXT" in codes
    assert "PDF_NOT_TAGGED" in codes
    assert "PDF_MISSING_LANG" in codes
    assert "PDF_MISSING_TITLE" in codes
    assert "PDF_IMAGES_NO_ALT_TREE" in codes
    assert "PDF_MISSING_BOOKMARKS" in codes
    assert rep.status == "fail"
    assert rep.metadata["page_count"] == 12


def test_generate_white_label_pdf_report_full_and_preview() -> None:
    pdf_bytes = _make_sample_pdf(title="", with_text=True, with_image=True, pages=1)
    rep = scan_pdf_bytes(pdf_bytes, filename="client.pdf", lang="en", brand_name="Studio Rossi Web")
    out_full = generate_pdf_report(rep, brand_name="Studio Rossi Web")
    assert out_full.startswith(b"%PDF")
    doc = fitz.open(stream=out_full, filetype="pdf")
    full_text = "\n".join(p.get_text("text") for p in doc)
    doc.close()
    assert "STUDIO ROSSI WEB" in full_text
    assert "EAA & WCAG 2.1 AA" in full_text

    out_prev = generate_pdf_report(rep, brand_name="Studio Rossi Web", max_issues=1)
    doc_p = fitz.open(stream=out_prev, filetype="pdf")
    prev_text = "\n".join(p.get_text("text") for p in doc_p)
    doc_p.close()
    assert "Preview Mode" in prev_text


def test_fastapi_endpoints() -> None:
    client = TestClient(app)
    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"

    sample_pdf = _make_sample_pdf(title="", with_text=True, with_image=False, pages=1)
    res = client.post(
        "/api/scan/pdf",
        files={"file": ("sample.pdf", sample_pdf, "application/pdf")},
        data={"lang": "it", "brand_name": "Test Agency"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["target_type"] == "pdf"
    assert body["brand_name"] == "Test Agency"
    assert body["counts"]["total"] >= 2

    pdf_res = client.post(
        "/api/scan/pdf/report.pdf",
        files={"file": ("sample.pdf", sample_pdf, "application/pdf")},
        data={"lang": "en", "brand_name": "Acme Digital"},
    )
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content.startswith(b"%PDF")

    ssrf = client.post("/api/scan/url", json={"url": "http://127.0.0.1:8000", "lang": "en"})
    assert ssrf.status_code == 400
