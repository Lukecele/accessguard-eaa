"""Deterministic PDF Accessibility & EAA / PDF-UA Auditor powered by PyMuPDF."""

from __future__ import annotations

import re
from typing import Any

import fitz  # pymupdf

from .models import AuditIssue, AuditReport, build_report, normalize_lang, t


def _has_pdf_catalog_key(doc: fitz.Document, key: str) -> bool:
    """Safely check whether the PDF Root catalog contains a non-null entry."""
    try:
        cat_xref = doc.pdf_catalog()
        if not cat_xref:
            return False
        raw = doc.xref_get_key(cat_xref, key)
        if not raw:
            return False
        kind, value = raw
        if kind == "null":
            return False
        return bool(str(value or "").strip())
    except Exception:
        return False


def _is_pdf_marked(doc: fitz.Document) -> bool:
    try:
        cat_xref = doc.pdf_catalog()
        if not cat_xref:
            return False
        mark_info = doc.xref_get_key(cat_xref, "MarkInfo")
        if not mark_info or mark_info[0] == "null":
            return False
        raw_val = str(mark_info[1] or "")
        if re.search(r"/Marked\s+true", raw_val, re.IGNORECASE):
            return True
        # Indirect dictionary reference (e.g. "12 0 R")
        m = re.match(r"(\d+)\s+\d+\s+R", raw_val.strip())
        if m:
            obj = doc.xref_object(int(m.group(1))) or ""
            return bool(re.search(r"/Marked\s+true", obj, re.IGNORECASE))
    except Exception:
        return False
    return False


def scan_pdf_bytes(
    pdf_bytes: bytes,
    *,
    filename: str = "document.pdf",
    lang: str = "en",
    brand_name: str | None = None,
) -> AuditReport:
    """Audit raw PDF bytes against core EAA / EN 301 549 / PDF-UA accessibility criteria."""
    norm_lang = normalize_lang(lang)
    if not pdf_bytes:
        raise ValueError("Uploaded PDF file is empty.")
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    except Exception as exc:
        raise ValueError(f"Could not parse PDF file '{filename}': {exc}") from exc

    issues: list[AuditIssue] = []
    try:
        page_count = doc.page_count
        meta = doc.metadata or {}
        has_struct_tree = _has_pdf_catalog_key(doc, "StructTreeRoot")
        is_marked = _is_pdf_marked(doc)
        has_lang = _has_pdf_catalog_key(doc, "Lang")
        title = str(meta.get("title") or "").strip()
        toc = doc.get_toc() or []

        empty_text_pages: list[int] = []
        image_pages: list[int] = []
        total_images = 0
        small_font_spans = 0
        small_font_samples: list[str] = []
        total_text_chars = 0
        link_count = 0

        for idx in range(page_count):
            page = doc[idx]
            text = (page.get_text("text") or "").strip()
            total_text_chars += len(text)
            imgs = page.get_images(full=False) or []
            total_images += len(imgs)
            if imgs:
                image_pages.append(idx + 1)
            if len(text) < 20 and imgs:
                empty_text_pages.append(idx + 1)
            links = page.get_links() or []
            link_count += sum(1 for lnk in links if lnk.get("uri"))

            # Inspect font sizes for readability (capped to keep large PDFs fast)
            if idx < 25:
                try:
                    blocks = (page.get_text("dict") or {}).get("blocks") or []
                    for blk in blocks:
                        if blk.get("type") != 0:
                            continue
                        for line in blk.get("lines") or []:
                            for span in line.get("spans") or []:
                                span_txt = str(span.get("text") or "").strip()
                                size = float(span.get("size") or 0)
                                if span_txt and 0 < size < 7.5 and len(span_txt) >= 3:
                                    small_font_spans += 1
                                    if len(small_font_samples) < 3:
                                        small_font_samples.append(f"p.{idx + 1} ({size:.1f}pt): {span_txt[:30]}")
                except Exception:
                    pass

        # 1. Scanned / image-only pages without OCR text layer
        if page_count > 0 and empty_text_pages:
            sample_pages = [f"p.{p}" for p in empty_text_pages[:8]]
            is_fully_scanned = len(empty_text_pages) == page_count
            issues.append(
                AuditIssue(
                    code="PDF_SCANNED_NO_TEXT",
                    severity="critical",
                    wcag_ref="WCAG 1.4.5 / EN 301 549 §10.1.4.5",
                    title=t(
                        norm_lang,
                        "Scanned / image-only pages without selectable text",
                        "Pagine scannerizzate / solo immagine senza testo selezionabile",
                    ),
                    description=t(
                        norm_lang,
                        f"{len(empty_text_pages)} of {page_count} page(s) contain images with little or no text layer. Screen readers cannot read these pages.",
                        f"{len(empty_text_pages)} pagina/e su {page_count} contengono immagini con testo assente o quasi. Gli screen reader non possono leggerle.",
                    )
                    if not is_fully_scanned
                    else t(
                        norm_lang,
                        f"All {page_count} page(s) appear to be scanned images without an OCR text layer.",
                        f"Tutte le {page_count} pagine sembrano immagini scannerizzate senza livello di testo OCR.",
                    ),
                    fix=t(
                        norm_lang,
                        "Re-export from the original Word/InDesign/LaTeX source as tagged text PDF, or run OCR (e.g. Adobe Acrobat / ocrmypdf) and verify reading order.",
                        "Riesporta dal sorgente originale (Word/InDesign/LaTeX) come PDF testuale taggato, oppure esegui OCR (es. Adobe Acrobat / ocrmypdf) e verifica l'ordine di lettura.",
                    ),
                    count=len(empty_text_pages),
                    samples=sample_pages,
                )
            )

        # 2. Missing PDF/UA logical structure tree (tagged PDF)
        if not has_struct_tree:
            issues.append(
                AuditIssue(
                    code="PDF_NOT_TAGGED",
                    severity="critical",
                    wcag_ref="PDF/UA-1 §7.1 / EN 301 549 §10.1.3.1",
                    title=t(
                        norm_lang,
                        "PDF is not tagged (missing StructTreeRoot)",
                        "PDF non taggato (manca StructTreeRoot)",
                    ),
                    description=t(
                        norm_lang,
                        "This document has no logical tag structure (headings, paragraphs, tables, lists). Assistive technologies cannot navigate or interpret its hierarchy.",
                        "Il documento è privo di struttura logica a tag (titoli, paragrafi, tabelle, elenchi). Le tecnologie assistive non possono navigarne la gerarchia.",
                    ),
                    fix=t(
                        norm_lang,
                        "Enable 'Document structure tags for accessibility' when exporting from Word/LibreOffice/InDesign, or tag the document using Adobe Acrobat Pro / PDFix.",
                        "Abilita 'Tag della struttura del documento per l'accessibilità' in esportazione da Word/LibreOffice/InDesign, oppure tagga il PDF con Adobe Acrobat Pro / PDFix.",
                    ),
                )
            )
        elif not is_marked:
            issues.append(
                AuditIssue(
                    code="PDF_MARKINFO_UNSET",
                    severity="moderate",
                    wcag_ref="PDF/UA-1 §7.1",
                    title=t(
                        norm_lang,
                        "MarkInfo /Marked flag is missing or false",
                        "Flag MarkInfo /Marked assente o falso",
                    ),
                    description=t(
                        norm_lang,
                        "A structure tree exists, but the PDF catalog does not declare /MarkInfo << /Marked true >>.",
                        "La struttura a tag esiste, ma il catalogo PDF non dichiara /MarkInfo << /Marked true >>.",
                    ),
                    fix=t(
                        norm_lang,
                        "Set /MarkInfo << /Marked true >> in the PDF catalog and validate with PAC 2024.",
                        "Imposta /MarkInfo << /Marked true >> nel catalogo PDF e valida con PAC 2024.",
                    ),
                )
            )

        # 3. Missing document language (/Lang)
        if not has_lang:
            issues.append(
                AuditIssue(
                    code="PDF_MISSING_LANG",
                    severity="serious",
                    wcag_ref="WCAG 3.1.1 / EN 301 549 §10.3.1.1",
                    title=t(
                        norm_lang,
                        "Document language (/Lang) is not set",
                        "Lingua del documento (/Lang) non impostata",
                    ),
                    description=t(
                        norm_lang,
                        "Without a catalog language code (e.g. 'en' or 'it'), screen readers may pronounce the document using the wrong voice.",
                        "Senza il codice lingua nel catalogo (es. 'it' o 'en'), gli screen reader possono leggere il documento con la pronuncia sbagliata.",
                    ),
                    fix=t(
                        norm_lang,
                        "Set the document language in File → Properties → Advanced → Language before exporting (or in Acrobat / PAC).",
                        "Imposta la lingua del documento in File → Proprietà → Avanzate → Lingua prima di esportare (o in Acrobat / PAC).",
                    ),
                )
            )

        # 4. Missing metadata title
        if not title:
            issues.append(
                AuditIssue(
                    code="PDF_MISSING_TITLE",
                    severity="serious",
                    wcag_ref="WCAG 2.4.2 / EN 301 549 §10.2.4.2",
                    title=t(
                        norm_lang,
                        "PDF metadata title is missing",
                        "Titolo nei metadati PDF assente",
                    ),
                    description=t(
                        norm_lang,
                        "No document title is defined in PDF metadata, so viewers and screen readers fall back to displaying the raw filename.",
                        "Non è definito alcun titolo nei metadati PDF: lettori e screen reader mostrano il nome grezzo del file.",
                    ),
                    fix=t(
                        norm_lang,
                        "Add a descriptive Title in document properties and enable 'Display Document Title' in Initial View settings.",
                        "Inserisci un Titolo descrittivo nelle proprietà del documento e attiva 'Mostra titolo del documento' nella vista iniziale.",
                    ),
                )
            )

        # 5. Embedded images warning (needs manual alt-text verification when not tagged)
        if total_images > 0 and not has_struct_tree:
            issues.append(
                AuditIssue(
                    code="PDF_IMAGES_NO_ALT_TREE",
                    severity="serious",
                    wcag_ref="WCAG 1.1.1 / EN 301 549 §10.1.1.1",
                    title=t(
                        norm_lang,
                        f"{total_images} image(s) lack accessible figure tags / alt text",
                        f"{total_images} immagine/i prive di tag Figure / testo alternativo",
                    ),
                    description=t(
                        norm_lang,
                        f"Found {total_images} embedded image(s) across {len(image_pages)} page(s) in an untagged PDF, meaning none carry PDF/UA alternate descriptions.",
                        f"Trovate {total_images} immagini in {len(image_pages)} pagina/e di un PDF non taggato: nessuna dispone di descrizione alternativa PDF/UA.",
                    ),
                    fix=t(
                        norm_lang,
                        "Add meaningful Alt Text to informative images and mark decorative graphics as Artifacts.",
                        "Aggiungi testo alternativo significativo alle immagini informative e contrassegna come Artefatto gli elementi decorativi.",
                    ),
                    count=total_images,
                    samples=[f"p.{p}" for p in image_pages[:8]],
                )
            )

        # 6. Long PDFs missing bookmarks / outline
        if page_count >= 10 and not toc:
            issues.append(
                AuditIssue(
                    code="PDF_MISSING_BOOKMARKS",
                    severity="moderate",
                    wcag_ref="PDF/UA-1 §7.4 / EN 301 549 §10.2.4.5",
                    title=t(
                        norm_lang,
                        "Long document has no bookmarks / outline",
                        "Documento lungo privo di segnalibri / indice navigabile",
                    ),
                    description=t(
                        norm_lang,
                        f"This {page_count}-page PDF has no bookmarks (Table of Contents outline), making keyboard navigation slow.",
                        f"Questo PDF di {page_count} pagine non ha segnalibri (indice navigabile), rendendo difficile la navigazione da tastiera.",
                    ),
                    fix=t(
                        norm_lang,
                        "Generate bookmarks automatically from document Headings (H1/H2/H3) during export.",
                        "Genera automaticamente i segnalibri dai titoli (H1/H2/H3) in fase di esportazione.",
                    ),
                )
            )

        # 7. Very small font text
        if small_font_spans >= 5:
            issues.append(
                AuditIssue(
                    code="PDF_SMALL_FONT",
                    severity="minor",
                    wcag_ref="WCAG 1.4.4 / Readability",
                    title=t(
                        norm_lang,
                        "Excessive very small text (< 7.5pt)",
                        "Presenza di testo molto piccolo (< 7.5pt)",
                    ),
                    description=t(
                        norm_lang,
                        f"Detected {small_font_spans} text spans smaller than 7.5pt in the first 25 pages, which can reduce readability for low-vision users.",
                        f"Rilevati {small_font_spans} blocchi di testo inferiori a 7.5pt nelle prime 25 pagine, penalizzanti per utenti ipovedenti.",
                    ),
                    fix=t(
                        norm_lang,
                        "Use at least 9–11pt for body copy and 8pt minimum for footnotes/disclaimers where feasible.",
                        "Usa almeno 9–11pt per il corpo testo e minimo 8pt per note/disclaimer dove possibile.",
                    ),
                    count=small_font_spans,
                    samples=small_font_samples,
                )
            )

        metadata: dict[str, Any] = {
            "filename": filename,
            "page_count": page_count,
            "total_text_chars": total_text_chars,
            "total_images": total_images,
            "link_count": link_count,
            "has_struct_tree": has_struct_tree,
            "is_marked": is_marked,
            "has_lang": has_lang,
            "has_title": bool(title),
            "title": title or None,
            "has_bookmarks": bool(toc),
            "pdf_encrypted": bool(doc.is_encrypted),
        }
        return build_report(
            target=filename,
            target_type="pdf",
            lang=norm_lang,
            issues=issues,
            metadata=metadata,
            brand_name=brand_name,
        )
    finally:
        doc.close()
