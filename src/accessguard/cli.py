"""Command-line interface for AccessGuard EAA/WCAG Auditor."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import __version__
from .report_pdf import generate_pdf_report
from .scanner_pdf import scan_pdf_bytes
from .scanner_web import scan_url


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="accessguard",
        description="AccessGuard — EAA & WCAG 2.1 AA Accessibility Auditor for URLs & PDFs (EN/IT).",
    )
    parser.add_argument("--version", action="version", version=f"accessguard-eaa {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    for name in ("url", "pdf"):
        p = sub.add_parser(name, help=f"Audit a {name.upper()} target.")
        p.add_argument("target", help="URL to audit" if name == "url" else "Path to PDF file")
        p.add_argument("--lang", choices=["en", "it"], default="en", help="Report language (en/it)")
        p.add_argument("--brand", default=None, help="White-label agency brand name for PDF report")
        p.add_argument("--pdf-out", default=None, help="Write white-label PDF report to this path")
        p.add_argument("--json", action="store_true", help="Print JSON output")

    args = parser.parse_args(argv)
    if args.command == "url":
        report = scan_url(args.target, lang=args.lang, brand_name=args.brand)
    else:
        pdf_path = Path(args.target)
        report = scan_pdf_bytes(pdf_path.read_bytes(), filename=pdf_path.name, lang=args.lang, brand_name=args.brand)

    if args.pdf_out:
        out = Path(args.pdf_out)
        out.write_bytes(generate_pdf_report(report, brand_name=args.brand))

    if args.json:
        print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
    else:
        print(f"AccessGuard Score: {report.score}/100 ({report.status.upper()}) — {report.target}")
        print(report.summary)
        for idx, iss in enumerate(report.issues, 1):
            print(f"  [{idx}] {iss.severity.upper()} | {iss.wcag_ref} | {iss.title}")
            print(f"      Fix: {iss.fix}")
        if args.pdf_out:
            print(f"PDF Report saved to: {args.pdf_out}")
    return 0 if report.status == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
