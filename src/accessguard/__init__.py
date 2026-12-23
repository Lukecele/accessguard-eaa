"""AccessGuard — Deterministic EAA & WCAG 2.1 AA Accessibility Auditor (EN/IT)."""

__version__ = "0.1.0"

from .models import AuditIssue, AuditReport, Severity
from .scanner_pdf import scan_pdf_bytes
from .scanner_web import scan_html, scan_url

__all__ = [
    "__version__",
    "AuditIssue",
    "AuditReport",
    "Severity",
    "scan_pdf_bytes",
    "scan_html",
    "scan_url",
]
