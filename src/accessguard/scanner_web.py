"""Deterministic HTML / Website EAA & WCAG 2.1 AA Accessibility Auditor with SSRF protection."""

from __future__ import annotations

import ipaddress
import re
import socket
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx

from .models import AuditIssue, AuditReport, build_report, normalize_lang, t

MAX_HTML_BYTES = 5 * 1024 * 1024   # 5 MB
MAX_PDF_BYTES = 20 * 1024 * 1024   # 20 MB

GENERIC_LINK_TEXTS = {
    "click here", "here", "read more", "more", "learn more", "link", "details", "info",
    "clicca qui", "qui", "leggi di più", "leggi tutto", "scopri di più", "altro", "dettagli", "vai",
}

ACCESSIBILITY_STATEMENT_PATTERNS = (
    "accessibility statement",
    "accessibility policy",
    "dichiarazione di accessibilità",
    "dichiarazione di accessibilita",
    "accessibilità",
    "web accessibility",
    "wcag",
)

_NAMED_COLORS = {
    "white": (255, 255, 255),
    "black": (0, 0, 0),
    "gray": (128, 128, 128),
    "grey": (128, 128, 128),
    "silver": (192, 192, 192),
    "red": (255, 0, 0),
    "blue": (0, 0, 255),
    "green": (0, 128, 0),
    "yellow": (255, 255, 0),
}


def _parse_css_color(raw: str | None) -> tuple[int, int, int] | None:
    if not raw:
        return None
    s = raw.strip().lower()
    if s in _NAMED_COLORS:
        return _NAMED_COLORS[s]
    m_hex = re.fullmatch(r"#([0-9a-f]{3}|[0-9a-f]{6})", s)
    if m_hex:
        h = m_hex.group(1)
        if len(h) == 3:
            return tuple(int(c * 2, 16) for c in h)  # type: ignore[return-value]
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    m_rgb = re.fullmatch(r"rgb\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)", s)
    if m_rgb:
        vals = tuple(min(255, int(g)) for g in m_rgb.groups())
        return vals  # type: ignore[return-value]
    return None


def _contrast_ratio(fg: tuple[int, int, int], bg: tuple[int, int, int]) -> float:
    def _lum(rgb: tuple[int, int, int]) -> float:
        out = []
        for ch in rgb:
            v = ch / 255.0
            out.append(v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4)
        return 0.2126 * out[0] + 0.7152 * out[1] + 0.0722 * out[2]

    l1, l2 = _lum(fg), _lum(bg)
    lighter, darker = max(l1, l2), min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


class _A11yHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.html_lang: str | None = None
        self.in_title = False
        self.title_parts: list[str] = []
        self.viewport_content: str = ""
        self.has_main = False
        self.has_skip_link = False
        self.images_total = 0
        self.images_missing_alt: list[str] = []
        self.headings: list[tuple[int, str]] = []
        self._heading_level: int | None = None
        self._heading_buf: list[str] = []
        self.label_fors: set[str] = set()
        self.in_label = False
        self.form_controls: list[dict[str, str]] = []
        self.in_link = False
        self._link_attrs: dict[str, str] = {}
        self._link_text: list[str] = []
        self._link_has_img_alt = False
        self.empty_links: list[str] = []
        self.generic_links: list[str] = []
        self.in_button = False
        self._button_attrs: dict[str, str] = {}
        self._button_text: list[str] = []
        self._button_has_accessible_child = False
        self.empty_buttons: int = 0
        self._svg_depth = 0
        self._in_svg_title = False
        self._svg_title_buf: list[str] = []
        self.iframes_missing_title: list[str] = []
        self.low_contrast_inline: list[str] = []
        self.all_text_parts: list[str] = []
        self._ignore_text_depth = 0
        self.link_texts_lower: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tl = tag.lower()
        ad = {k.lower(): (v or "") for k, v in attrs}

        if tl in {"script", "style", "noscript"}:
            self._ignore_text_depth += 1

        if tl == "svg":
            self._svg_depth += 1
            if ad.get("aria-label", "").strip() or ad.get("aria-labelledby", "").strip():
                if self.in_button:
                    self._button_has_accessible_child = True
                if self.in_link:
                    self._link_has_img_alt = True
        elif tl == "html":
            self.html_lang = ad.get("lang", "").strip()
        elif tl == "title":
            if self._svg_depth > 0:
                self._in_svg_title = True
                self._svg_title_buf = []
            else:
                self.in_title = True
        elif tl == "meta" and ad.get("name", "").lower() == "viewport":
            self.viewport_content = ad.get("content", "")
        elif tl == "main" or ad.get("role", "").lower() == "main":
            self.has_main = True
        elif tl == "img":
            self.images_total += 1
            if "alt" not in ad:
                src = ad.get("src", "(inline)")[:60]
                self.images_missing_alt.append(src)
            elif ad.get("alt", "").strip():
                if self.in_link:
                    self._link_has_img_alt = True
                if self.in_button:
                    self._button_has_accessible_child = True
        elif tl in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self._heading_level = int(tl[1])
            self._heading_buf = []
        elif tl == "label":
            self.in_label = True
            if ad.get("for"):
                self.label_fors.add(ad["for"].strip())
        elif tl in {"input", "select", "textarea"}:
            itype = ad.get("type", "text").lower()
            if itype not in {"hidden", "submit", "button", "reset", "image"}:
                self.form_controls.append(
                    {
                        "tag": tl,
                        "type": itype,
                        "id": ad.get("id", "").strip(),
                        "name": ad.get("name", "").strip(),
                        "aria_label": ad.get("aria-label", "").strip(),
                        "aria_labelledby": ad.get("aria-labelledby", "").strip(),
                        "title": ad.get("title", "").strip(),
                        "wrapped": "1" if self.in_label else "0",
                    }
                )
        elif tl == "a":
            self.in_link = True
            self._link_attrs = ad
            self._link_text = []
            self._link_has_img_alt = False
            href = ad.get("href", "")
            if href.startswith("#") and any(w in href.lower() for w in ("main", "content", "skip")):
                self.has_skip_link = True
        elif tl == "button":
            self.in_button = True
            self._button_attrs = ad
            self._button_text = []
            self._button_has_accessible_child = False
        elif tl == "iframe":
            if not (ad.get("title", "").strip() or ad.get("aria-label", "").strip()):
                self.iframes_missing_title.append(ad.get("src", "(iframe)")[:60])

        # Inline contrast heuristic
        style = ad.get("style", "")
        if style and "color" in style.lower() and "background" in style.lower():
            m_fg = re.search(r"(?<![a-z-])color\s*:\s*([^;]+)", style, re.IGNORECASE)
            m_bg = re.search(r"background(?:-color)?\s*:\s*([^;]+)", style, re.IGNORECASE)
            fg = _parse_css_color(m_fg.group(1) if m_fg else None)
            bg = _parse_css_color(m_bg.group(1) if m_bg else None)
            if fg and bg:
                ratio = _contrast_ratio(fg, bg)
                if ratio < 4.5 and len(self.low_contrast_inline) < 5:
                    self.low_contrast_inline.append(f"<{tl}> ratio={ratio:.2f}:1")

    def handle_endtag(self, tag: str) -> None:
        tl = tag.lower()
        if tl in {"script", "style", "noscript"} and self._ignore_text_depth > 0:
            self._ignore_text_depth -= 1
        elif tl == "svg" and self._svg_depth > 0:
            self._svg_depth -= 1
        elif tl == "title":
            if self._in_svg_title:
                svg_title = " ".join("".join(self._svg_title_buf).split())
                if svg_title:
                    if self.in_button:
                        self._button_has_accessible_child = True
                    if self.in_link:
                        self._link_has_img_alt = True
                self._in_svg_title = False
                self._svg_title_buf = []
            else:
                self.in_title = False
        elif tl in {"h1", "h2", "h3", "h4", "h5", "h6"} and self._heading_level is not None:
            self.headings.append((self._heading_level, " ".join("".join(self._heading_buf).split())[:80]))
            self._heading_level = None
            self._heading_buf = []
        elif tl == "label":
            self.in_label = False
        elif tl == "a" and self.in_link:
            txt = " ".join("".join(self._link_text).split())
            aria = self._link_attrs.get("aria-label", "").strip()
            title = self._link_attrs.get("title", "").strip()
            href = self._link_attrs.get("href", "").strip()
            accessible = txt or aria or title or self._link_has_img_alt
            if accessible:
                self.link_texts_lower.append(f"{txt} {aria} {href}".lower())
            if href and not accessible:
                self.empty_links.append(href[:60])
            elif txt.lower().strip(" .!:") in GENERIC_LINK_TEXTS and not aria:
                self.generic_links.append(f"'{txt}' -> {href[:40]}")
            self.in_link = False
        elif tl == "button" and self.in_button:
            txt = " ".join("".join(self._button_text).split())
            aria = self._button_attrs.get("aria-label", "").strip()
            aria_by = self._button_attrs.get("aria-labelledby", "").strip()
            title = self._button_attrs.get("title", "").strip()
            if not (txt or aria or aria_by or title or self._button_has_accessible_child):
                self.empty_buttons += 1
            self.in_button = False

    def handle_data(self, data: str) -> None:
        if self._in_svg_title:
            self._svg_title_buf.append(data)
        if self.in_title:
            self.title_parts.append(data)
        if self._heading_level is not None:
            self._heading_buf.append(data)
        if self.in_link:
            self._link_text.append(data)
        if self.in_button:
            self._button_text.append(data)
        if self._ignore_text_depth == 0:
            self.all_text_parts.append(data)


def validate_public_url(url: str) -> str:
    """Validate URL scheme and block SSRF targets (localhost / private / link-local / reserved IPs)."""
    clean = (url or "").strip()
    if not clean:
        raise ValueError("URL is required.")
    if not re.match(r"^https?://", clean, re.IGNORECASE):
        clean = f"https://{clean}"
    parsed = urlparse(clean)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Only valid http:// and https:// URLs are supported.")
    host = parsed.hostname.lower().strip("[]")
    if host in {"localhost", "0.0.0.0"} or host.endswith(".local"):
        raise ValueError("Private or localhost URLs cannot be scanned.")
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise ValueError(f"Could not resolve hostname '{host}'.") from exc
    for info in infos:
        ip_str = info[4][0]
        try:
            ip = ipaddress.ip_address(ip_str)
        except ValueError:
            continue
        if (
            not ip.is_global
            or ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        ):
            raise ValueError(f"Refusing to scan non-public IP address for '{host}'.")
    return clean


def scan_html(
    html_text: str,
    *,
    target: str = "inline.html",
    lang: str = "en",
    brand_name: str | None = None,
) -> AuditReport:
    """Run deterministic WCAG 2.1 AA / EAA checks against raw HTML."""
    norm_lang = normalize_lang(lang)
    parser = _A11yHTMLParser()
    parser.feed(html_text or "")
    parser.close()

    issues: list[AuditIssue] = []
    page_title = " ".join("".join(parser.title_parts).split())
    combined_text = " ".join(parser.all_text_parts).lower()

    # 1. Missing <html lang>
    if not parser.html_lang:
        issues.append(
            AuditIssue(
                code="HTML_MISSING_LANG",
                severity="serious",
                wcag_ref="WCAG 3.1.1 / EN 301 549 §9.3.1.1",
                title=t(norm_lang, "Missing <html lang> attribute", "Attributo <html lang> mancante"),
                description=t(
                    norm_lang,
                    "The page does not declare a primary language on the <html> element, causing screen readers to mispronounce content.",
                    "La pagina non dichiara la lingua principale sul tag <html>, impedendo agli screen reader di scegliere la pronuncia corretta.",
                ),
                fix=t(
                    norm_lang,
                    'Add lang="en" (or lang="it") to the opening <html> tag.',
                    'Aggiungi lang="it" (o lang="en") al tag <html> di apertura.',
                ),
            )
        )

    # 2. Missing <title>
    if not page_title:
        issues.append(
            AuditIssue(
                code="HTML_MISSING_TITLE",
                severity="serious",
                wcag_ref="WCAG 2.4.2 / EN 301 549 §9.2.4.2",
                title=t(norm_lang, "Missing page <title>", "Tag <title> mancante o vuoto"),
                description=t(
                    norm_lang,
                    "Every page must have a descriptive <title> so users know where they are across tabs and screen readers.",
                    "Ogni pagina deve avere un <title> descrittivo per orientare gli utenti tra schede e screen reader.",
                ),
                fix=t(
                    norm_lang,
                    "Add a concise, unique <title> inside <head>.",
                    "Inserisci un <title> chiaro e univoco dentro <head>.",
                ),
            )
        )

    # 3. Viewport blocks pinch-zoom
    vp = parser.viewport_content.lower().replace(" ", "")
    if "user-scalable=no" in vp or "user-scalable=0" in vp or re.search(r"maximum-scale=1(\.0)?(,|$)", vp):
        issues.append(
            AuditIssue(
                code="HTML_VIEWPORT_BLOCKS_ZOOM",
                severity="critical",
                wcag_ref="WCAG 1.4.4 / EN 301 549 §9.1.4.4",
                title=t(
                    norm_lang,
                    "Viewport meta tag disables browser zoom",
                    "Il meta viewport blocca lo zoom del browser",
                ),
                description=t(
                    norm_lang,
                    "Disabling pinch-to-zoom prevents low-vision users from enlarging text up to 200%.",
                    "Bloccare lo zoom impedisce agli utenti ipovedenti di ingrandire il testo fino al 200%.",
                ),
                fix=t(
                    norm_lang,
                    'Remove user-scalable=no and maximum-scale=1 from <meta name="viewport">.',
                    'Rimuovi user-scalable=no e maximum-scale=1 da <meta name="viewport">.',
                ),
                samples=[parser.viewport_content[:80]],
            )
        )

    # 4. Images missing alt
    if parser.images_missing_alt:
        issues.append(
            AuditIssue(
                code="IMG_MISSING_ALT",
                severity="critical",
                wcag_ref="WCAG 1.1.1 / EN 301 549 §9.1.1.1",
                title=t(
                    norm_lang,
                    f"{len(parser.images_missing_alt)} image(s) missing alt attribute",
                    f"{len(parser.images_missing_alt)} immagine/i prive di attributo alt",
                ),
                description=t(
                    norm_lang,
                    "Images without an alt attribute are unreadable by screen readers or read out as raw filenames.",
                    "Le immagini senza attributo alt non sono leggibili dagli screen reader o vengono lette come nomi di file.",
                ),
                fix=t(
                    norm_lang,
                    'Add descriptive alt="..." text for informative images, or alt="" for purely decorative images.',
                    'Aggiungi alt="..." descrittivo per le immagini informative, oppure alt="" per quelle decorative.',
                ),
                count=len(parser.images_missing_alt),
                samples=parser.images_missing_alt[:5],
            )
        )

    # 5. Headings structure
    h1_count = sum(1 for lvl, _ in parser.headings if lvl == 1)
    if h1_count == 0:
        issues.append(
            AuditIssue(
                code="HEADING_MISSING_H1",
                severity="moderate",
                wcag_ref="WCAG 1.3.1 / 2.4.6",
                title=t(norm_lang, "Page is missing an <h1> heading", "Manca il titolo principale <h1>"),
                description=t(
                    norm_lang,
                    "Screen-reader users rely on a single clear <h1> landmark heading to identify the page topic.",
                    "Gli utenti con screen reader si affidano a un <h1> chiaro per identificare subito l'argomento della pagina.",
                ),
                fix=t(
                    norm_lang,
                    "Add one descriptive <h1> heading representing the main content.",
                    "Aggiungi un solo <h1> descrittivo per il contenuto principale.",
                ),
            )
        )
    skipped: list[str] = []
    for i in range(1, len(parser.headings)):
        prev_lvl = parser.headings[i - 1][0]
        cur_lvl, cur_txt = parser.headings[i]
        if cur_lvl > prev_lvl + 1:
            skipped.append(f"h{prev_lvl} -> h{cur_lvl} ({cur_txt[:30]})")
    if skipped:
        issues.append(
            AuditIssue(
                code="HEADING_SKIP",
                severity="moderate",
                wcag_ref="WCAG 1.3.1 / Info & Relationships",
                title=t(norm_lang, "Skipped heading levels detected", "Salti nella gerarchia dei titoli (h1–h6)"),
                description=t(
                    norm_lang,
                    "Jumping heading levels (e.g. h1 directly to h3) breaks document outline navigation.",
                    "Saltare livelli di titolo (es. da h1 a h3) compromette la navigazione strutturale della pagina.",
                ),
                fix=t(
                    norm_lang,
                    "Ensure heading levels increase sequentially by at most 1 level.",
                    "Fai crescere i livelli dei titoli in modo sequenziale (senza saltare livelli).",
                ),
                count=len(skipped),
                samples=skipped[:5],
            )
        )

    # 6. Form controls without accessible label
    unlabeled_controls: list[str] = []
    for ctrl in parser.form_controls:
        has_label = (
            ctrl["wrapped"] == "1"
            or (ctrl["id"] and ctrl["id"] in parser.label_fors)
            or bool(ctrl["aria_label"])
            or bool(ctrl["aria_labelledby"])
            or bool(ctrl["title"])
        )
        if not has_label:
            unlabeled_controls.append(f"<{ctrl['tag']} type={ctrl['type']} name={ctrl['name'] or ctrl['id'] or '?'}>")
    if unlabeled_controls:
        issues.append(
            AuditIssue(
                code="FORM_MISSING_LABEL",
                severity="critical",
                wcag_ref="WCAG 1.3.1 / 3.3.2 / EN 301 549 §9.3.3.2",
                title=t(
                    norm_lang,
                    f"{len(unlabeled_controls)} form field(s) missing accessible label",
                    f"{len(unlabeled_controls)} campo/i modulo privi di etichetta (label)",
                ),
                description=t(
                    norm_lang,
                    "Inputs, selects, or textareas without a linked <label> or aria-label cannot be identified by assistive technologies.",
                    "Campi input, select o textarea senza <label> associata o aria-label non sono identificabili dagli screen reader.",
                ),
                fix=t(
                    norm_lang,
                    'Link a <label for="field-id"> to every field, or provide an explicit aria-label.',
                    'Collega una <label for="id-campo"> a ogni input, oppure aggiungi aria-label.',
                ),
                count=len(unlabeled_controls),
                samples=unlabeled_controls[:5],
            )
        )

    # 7. Empty or generic links
    if parser.empty_links:
        issues.append(
            AuditIssue(
                code="LINK_EMPTY",
                severity="serious",
                wcag_ref="WCAG 2.4.4 / 4.1.2",
                title=t(
                    norm_lang,
                    f"{len(parser.empty_links)} link(s) have no accessible text",
                    f"{len(parser.empty_links)} link privi di testo accessibile",
                ),
                description=t(
                    norm_lang,
                    "Empty links (often icon-only links without aria-label) give no indication of their destination.",
                    "I link vuoti (spesso icone senza aria-label) non comunicano la loro destinazione.",
                ),
                fix=t(
                    norm_lang,
                    "Add visible text, an aria-label, or descriptive img alt text inside every <a> element.",
                    "Aggiungi testo visibile, un aria-label o un alt descrittivo dentro ogni elemento <a>.",
                ),
                count=len(parser.empty_links),
                samples=parser.empty_links[:5],
            )
        )
    if parser.generic_links:
        issues.append(
            AuditIssue(
                code="LINK_GENERIC_TEXT",
                severity="minor",
                wcag_ref="WCAG 2.4.4 / Link Purpose",
                title=t(
                    norm_lang,
                    f"{len(parser.generic_links)} generic link label(s) (e.g. 'click here')",
                    f"{len(parser.generic_links)} link con testo generico (es. 'clicca qui')",
                ),
                description=t(
                    norm_lang,
                    "Generic phrases like 'click here' or 'read more' make no sense out of context in screen-reader link lists.",
                    "Frasi generiche come 'clicca qui' o 'leggi tutto' perdono significato nell'elenco link degli screen reader.",
                ),
                fix=t(
                    norm_lang,
                    "Use descriptive link text explaining where the link goes (or add a descriptive aria-label).",
                    "Usa un testo descrittivo che spieghi la destinazione del link (o aggiungi aria-label).",
                ),
                count=len(parser.generic_links),
                samples=parser.generic_links[:5],
            )
        )

    # 8. Empty buttons
    if parser.empty_buttons > 0:
        issues.append(
            AuditIssue(
                code="BUTTON_EMPTY",
                severity="serious",
                wcag_ref="WCAG 4.1.2 / Name, Role, Value",
                title=t(
                    norm_lang,
                    f"{parser.empty_buttons} button(s) lack an accessible name",
                    f"{parser.empty_buttons} pulsante/i privi di nome accessibile",
                ),
                description=t(
                    norm_lang,
                    "Icon-only buttons without text or aria-label are announced simply as 'button'.",
                    "I pulsanti con sola icona senza testo o aria-label vengono annunciati solo come 'pulsante'.",
                ),
                fix=t(
                    norm_lang,
                    "Add visible button text or an explicit aria-label describing the action.",
                    "Aggiungi testo visibile o un aria-label che descriva l'azione.",
                ),
                count=parser.empty_buttons,
            )
        )

    # 9. Missing <main> landmark
    if not parser.has_main:
        issues.append(
            AuditIssue(
                code="LANDMARK_MISSING_MAIN",
                severity="moderate",
                wcag_ref="WCAG 1.3.1 / 2.4.1",
                title=t(norm_lang, "Missing <main> landmark region", "Landmark <main> assente"),
                description=t(
                    norm_lang,
                    "Wrapping primary content in <main> lets keyboard and screen-reader users jump past repeated headers/navigation.",
                    "Racchiudere il contenuto principale in <main> permette di saltare rapidamente menu e intestazioni ripetute.",
                ),
                fix=t(
                    norm_lang,
                    'Wrap primary page content inside a <main> element (or role="main").',
                    'Inserisci il contenuto principale dentro un elemento <main> (o role="main").',
                ),
            )
        )

    # 10. Iframes without title
    if parser.iframes_missing_title:
        issues.append(
            AuditIssue(
                code="IFRAME_MISSING_TITLE",
                severity="serious",
                wcag_ref="WCAG 4.1.2 / 2.4.1",
                title=t(
                    norm_lang,
                    f"{len(parser.iframes_missing_title)} <iframe> element(s) missing title",
                    f"{len(parser.iframes_missing_title)} elemento/i <iframe> privi di title",
                ),
                description=t(
                    norm_lang,
                    "Embedded frames without a title attribute make it unclear what content is embedded.",
                    "Gli iframe senza attributo title non chiariscono quale contenuto incorporato contengano.",
                ),
                fix=t(
                    norm_lang,
                    'Add a clear title="..." attribute to every <iframe> (e.g. map, video player, checkout frame).',
                    'Aggiungi un attributo title="..." descrittivo a ogni <iframe>.',
                ),
                count=len(parser.iframes_missing_title),
                samples=parser.iframes_missing_title[:5],
            )
        )

    # 11. Low contrast inline styles
    if parser.low_contrast_inline:
        issues.append(
            AuditIssue(
                code="CONTRAST_LOW_INLINE",
                severity="moderate",
                wcag_ref="WCAG 1.4.3 / Contrast (Minimum 4.5:1)",
                title=t(
                    norm_lang,
                    "Low color contrast detected in inline styles",
                    "Basso contrasto colore rilevato in stili inline",
                ),
                description=t(
                    norm_lang,
                    "Found inline color/background pairs below the WCAG 2.1 AA 4.5:1 minimum contrast threshold.",
                    "Trovate combinazioni colore/sfondo inline sotto la soglia minima WCAG 2.1 AA di 4.5:1.",
                ),
                fix=t(
                    norm_lang,
                    "Darken text or lighten background colors until contrast ratio reaches at least 4.5:1 (3:1 for large text).",
                    "Scurisci il testo o schiarisci lo sfondo fino a raggiungere almeno 4.5:1 (3:1 per testo grande).",
                ),
                count=len(parser.low_contrast_inline),
                samples=parser.low_contrast_inline[:5],
            )
        )

    # 12. EAA Accessibility Statement link presence
    has_a11y_statement = any(
        any(pat in lt for pat in ACCESSIBILITY_STATEMENT_PATTERNS) for lt in parser.link_texts_lower
    ) or any(pat in combined_text for pat in ("accessibility statement", "dichiarazione di accessibilità", "dichiarazione di accessibilita"))
    if not has_a11y_statement:
        issues.append(
            AuditIssue(
                code="EAA_MISSING_ACCESSIBILITY_STATEMENT",
                severity="moderate",
                wcag_ref="EU EAA 2019/882 / EN 301 549",
                title=t(
                    norm_lang,
                    "No Accessibility Statement link detected",
                    "Link alla Dichiarazione di Accessibilità non rilevato",
                ),
                description=t(
                    norm_lang,
                    "Under the European Accessibility Act (EAA), covered sites should link visibly to an Accessibility Statement (typically in the footer).",
                    "Ai sensi dell'European Accessibility Act (EAA), i siti soggetti devono esporre un link visibile alla Dichiarazione di Accessibilità (di solito nel footer).",
                ),
                fix=t(
                    norm_lang,
                    "Publish an Accessibility Statement page describing compliance status and feedback channel, and link it in your footer.",
                    "Pubblica una pagina di Dichiarazione di Accessibilità con stato di conformità e canale di feedback, e collegala nel footer.",
                ),
            )
        )

    metadata: dict[str, Any] = {
        "title": page_title or None,
        "html_lang": parser.html_lang or None,
        "images_total": parser.images_total,
        "headings_count": len(parser.headings),
        "form_controls_count": len(parser.form_controls),
        "has_main_landmark": parser.has_main,
        "has_skip_link": parser.has_skip_link,
        "has_accessibility_statement": has_a11y_statement,
    }
    return build_report(
        target=target,
        target_type="url",
        lang=norm_lang,
        issues=issues,
        metadata=metadata,
        brand_name=brand_name,
    )


def scan_url(
    url: str,
    *,
    lang: str = "en",
    brand_name: str | None = None,
    timeout: float = 12.0,
) -> AuditReport:
    """Fetch a public HTTP/HTTPS URL safely (SSRF-protected per redirect hop, bounded streaming) and run EAA/WCAG checks."""
    current_url = validate_public_url(url)
    with httpx.Client(
        timeout=timeout,
        follow_redirects=False,
        headers={"User-Agent": "AccessGuardEAA/0.1 (+https://lucacelebrano.me/)"},
    ) as client:
        for _ in range(6):
            with client.stream("GET", current_url) as resp:
                if resp.status_code in {301, 302, 303, 307, 308}:
                    loc = resp.headers.get("location")
                    if not loc:
                        resp.raise_for_status()
                    current_url = validate_public_url(urljoin(str(resp.url), loc))
                    continue
                resp.raise_for_status()
                final_url = str(resp.url)
                content_type = (resp.headers.get("content-type") or "").lower()
                is_pdf = ("application/pdf" in content_type) or urlparse(final_url).path.lower().endswith(".pdf")
                max_bytes = MAX_PDF_BYTES if is_pdf else MAX_HTML_BYTES
                cl_hdr = resp.headers.get("content-length")
                if cl_hdr and cl_hdr.isdigit() and int(cl_hdr) > max_bytes:
                    raise ValueError(f"Remote resource exceeds {max_bytes // (1024 * 1024)} MB size limit.")
                chunks: list[bytes] = []
                total = 0
                for chunk in resp.iter_bytes():
                    total += len(chunk)
                    if total > max_bytes:
                        raise ValueError(f"Remote resource exceeds {max_bytes // (1024 * 1024)} MB size limit.")
                    chunks.append(chunk)
                raw_bytes = b"".join(chunks)
                if is_pdf:
                    from .scanner_pdf import scan_pdf_bytes

                    return scan_pdf_bytes(raw_bytes, filename=final_url, lang=lang, brand_name=brand_name)
                encoding = resp.encoding or "utf-8"
                html_text = raw_bytes.decode(encoding, errors="replace")
                report = scan_html(html_text, target=final_url, lang=lang, brand_name=brand_name)
                report.metadata["http_status"] = resp.status_code
                report.metadata["content_type"] = content_type
                return report
        raise ValueError("Too many redirects (>6) while fetching URL.")
