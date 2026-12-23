"""Data models, bilingual (EN/IT) helpers, and EAA/WCAG compliance scoring."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

Severity = Literal["critical", "serious", "moderate", "minor"]
Lang = Literal["en", "it"]

SEVERITY_PENALTY: dict[str, int] = {
    "critical": 20,
    "serious": 12,
    "moderate": 6,
    "minor": 2,
}

SEVERITY_RANK: dict[str, int] = {
    "critical": 0,
    "serious": 1,
    "moderate": 2,
    "minor": 3,
}


@dataclass
class AuditIssue:
    code: str
    severity: Severity
    wcag_ref: str
    title: str
    description: str
    fix: str
    count: int = 1
    samples: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AuditReport:
    target: str
    target_type: Literal["url", "pdf"]
    lang: Lang
    score: int
    status: Literal["pass", "warning", "fail"]
    summary: str
    issues: list[AuditIssue]
    metadata: dict[str, Any] = field(default_factory=dict)
    brand_name: str | None = None

    @property
    def critical_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == "critical")

    @property
    def serious_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == "serious")

    @property
    def moderate_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == "moderate")

    @property
    def minor_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == "minor")

    def to_dict(self) -> dict[str, Any]:
        return {
            "target": self.target,
            "target_type": self.target_type,
            "lang": self.lang,
            "score": self.score,
            "status": self.status,
            "summary": self.summary,
            "counts": {
                "total": len(self.issues),
                "critical": self.critical_count,
                "serious": self.serious_count,
                "moderate": self.moderate_count,
                "minor": self.minor_count,
            },
            "issues": [i.to_dict() for i in self.issues],
            "metadata": self.metadata,
            "brand_name": self.brand_name,
        }


def t(lang: str, en: str, it: str) -> str:
    return it if lang == "it" else en


def normalize_lang(lang: str | None) -> Lang:
    return "it" if (lang or "").strip().lower().startswith("it") else "en"


def compute_score(issues: list[AuditIssue]) -> tuple[int, Literal["pass", "warning", "fail"]]:
    """Compute a deterministic 0-100 EAA/WCAG compliance score."""
    penalty = 0
    for iss in issues:
        base = SEVERITY_PENALTY.get(iss.severity, 4)
        # Mild scaling for repeated occurrences without instantly zeroing on one issue type
        extra = min(max(iss.count - 1, 0), 4) * max(1, base // 6)
        penalty += base + extra
    score = max(0, min(100, 100 - penalty))
    if score >= 85 and not any(i.severity == "critical" for i in issues):
        status: Literal["pass", "warning", "fail"] = "pass"
    elif score >= 60:
        status = "warning"
    else:
        status = "fail"
    return score, status


def build_report(
    *,
    target: str,
    target_type: Literal["url", "pdf"],
    lang: Lang,
    issues: list[AuditIssue],
    metadata: dict[str, Any] | None = None,
    brand_name: str | None = None,
) -> AuditReport:
    ordered = sorted(issues, key=lambda i: (SEVERITY_RANK.get(i.severity, 9), -i.count, i.code))
    score, status = compute_score(ordered)
    crit = sum(1 for i in ordered if i.severity == "critical")
    ser = sum(1 for i in ordered if i.severity == "serious")
    if not ordered:
        summary = t(
            lang,
            "No automated EAA/WCAG issues detected in this check. Manual keyboard & screen-reader testing is still recommended.",
            "Nessun problema EAA/WCAG automatico rilevato in questo controllo. Si consiglia comunque un test manuale da tastiera e screen reader.",
        )
    else:
        summary = t(
            lang,
            f"Found {len(ordered)} accessibility issue type(s) ({crit} critical, {ser} serious) — Compliance Score: {score}/100.",
            f"Rilevati {len(ordered)} tipi di problemi di accessibilità ({crit} critici, {ser} gravi) — Punteggio conformità: {score}/100.",
        )
    return AuditReport(
        target=target,
        target_type=target_type,
        lang=lang,
        score=score,
        status=status,
        summary=summary,
        issues=ordered,
        metadata=metadata or {},
        brand_name=brand_name,
    )
