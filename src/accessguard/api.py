"""FastAPI microservice exposing AccessGuard EAA/WCAG URL & PDF audits and white-label PDF reports."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from . import __version__
from .report_pdf import generate_pdf_report
from .scanner_pdf import scan_pdf_bytes
from .scanner_web import scan_url

MAX_PDF_BYTES = 20 * 1024 * 1024  # 20 MB

app = FastAPI(
    title="AccessGuard EAA & WCAG API",
    description="Deterministic European Accessibility Act (EAA) & WCAG 2.1 AA auditor for websites and PDFs (EN/IT).",
    version=__version__,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class UrlScanRequest(BaseModel):
    url: str = Field(..., min_length=3, max_length=2048)
    lang: str = Field(default="en")
    brand_name: str | None = Field(default=None, max_length=120)


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "service": "accessguard-eaa", "version": __version__, "languages": ["en", "it"]}


@app.post("/api/scan/url")
def api_scan_url(req: UrlScanRequest) -> dict[str, Any]:
    try:
        report = scan_url(req.url, lang=req.lang, brand_name=req.brand_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Could not fetch URL: {exc}") from exc
    return report.to_dict()


@app.post("/api/scan/url/report.pdf")
def api_scan_url_pdf_report(req: UrlScanRequest) -> Response:
    try:
        report = scan_url(req.url, lang=req.lang, brand_name=req.brand_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Could not fetch URL: {exc}") from exc
    pdf_bytes = generate_pdf_report(report, brand_name=req.brand_name)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="accessguard_eaa_report.pdf"'},
    )


@app.post("/api/scan/pdf")
async def api_scan_pdf(
    file: UploadFile = File(...),
    lang: str = Form(default="en"),
    brand_name: str | None = Form(default=None),
) -> dict[str, Any]:
    raw = await file.read()
    if len(raw) > MAX_PDF_BYTES:
        raise HTTPException(status_code=413, detail="PDF exceeds 20 MB limit.")
    try:
        report = scan_pdf_bytes(raw, filename=file.filename or "document.pdf", lang=lang, brand_name=brand_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return report.to_dict()


@app.post("/api/scan/pdf/report.pdf")
async def api_scan_pdf_report(
    file: UploadFile = File(...),
    lang: str = Form(default="en"),
    brand_name: str | None = Form(default=None),
) -> Response:
    raw = await file.read()
    if len(raw) > MAX_PDF_BYTES:
        raise HTTPException(status_code=413, detail="PDF exceeds 20 MB limit.")
    try:
        report = scan_pdf_bytes(raw, filename=file.filename or "document.pdf", lang=lang, brand_name=brand_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    pdf_bytes = generate_pdf_report(report, brand_name=brand_name)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="accessguard_pdf_report.pdf"'},
    )
