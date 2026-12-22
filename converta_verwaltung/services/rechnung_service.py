"""
Rechnungs-Service: PDF-Rechnung mit ReportLab erzeugen.

Absender- und Bankdaten können über eine JSON-Konfigurationsdatei gepflegt
werden (Umgebungsvariable ``CONVERTA_CONFIG_PATH`` oder
``<daten_dir>/rechnung_config.json`` bzw. ``<base_dir>/rechnung_config.json``).

Beispiel ``rechnung_config.json``:
{
  "absender": {
    "name": "Converta",
    "strasse": "Musterstraße 1",
    "plz_ort": "49808 Lingen (Ems)",
    "email": "info@abschlusskonverter.eu"
  },
  "bankverbindung": {
    "inhaber": "Converta",
    "iban": "DE.. .... .... .... .... ..",
    "bic": "XXXXXXXXXXX",
    "bank": "Bankname"
  }
}
"""

from __future__ import annotations

import datetime as _dt
import json
import os
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable, Image, Paragraph, SimpleDocTemplate, Spacer, Table,
    TableStyle,
)

from db import connection as db_conn
from db.models import Auftrag, Kunde
from services.preis_service import formatiere_preis_cent

# ---------------------------------------------------------------------------
# Layout-Konstanten
# ---------------------------------------------------------------------------
PAGE_MARGIN_LR = 18 * mm
PAGE_MARGIN_TB = 16 * mm
CONTENT_WIDTH = A4[0] - 2 * PAGE_MARGIN_LR

COLOR_PRIMARY = colors.HexColor("#0F172A")
COLOR_SECONDARY = colors.HexColor("#334155")
COLOR_MUTED = colors.HexColor("#64748B")
COLOR_BORDER = colors.HexColor("#B8C2D0")
COLOR_GRID = colors.HexColor("#E2E8F0")
COLOR_ROW_ALT = colors.HexColor("#F8FAFC")

STANDARD_KONFIG = {
    "absender": {
        "name": "Converta",
        "strasse": "",
        "plz_ort": "",
        "email": "",
    },
    "bankverbindung": {
        "inhaber": "Converta",
        "iban": "",
        "bic": "",
        "bank": "",
    },
}


def _esc(wert: object) -> str:
    """Maskiert dynamische Texte sicher für ReportLab-Paragraph-HTML."""
    if wert is None:
        return ""
    return xml_escape(str(wert), entities={'"': "&quot;", "'": "&#39;"})


def konfiguration_laden(base_dir: Path | None = None) -> dict:
    """Lädt Absender- und Bankdaten aus einer optionalen JSON-Datei."""
    konfig = {
        "absender": dict(STANDARD_KONFIG["absender"]),
        "bankverbindung": dict(STANDARD_KONFIG["bankverbindung"]),
    }
    kandidaten: list[Path] = []
    env_path = os.environ.get("CONVERTA_CONFIG_PATH")
    if env_path:
        kandidaten.append(Path(env_path))
    kandidaten.append(db_conn.get_daten_dir() / "rechnung_config.json")
    if base_dir:
        kandidaten.append(Path(base_dir) / "rechnung_config.json")

    for pfad in kandidaten:
        if pfad.is_file():
            daten = json.loads(pfad.read_text(encoding="utf-8"))
            if isinstance(daten, dict):
                for sektion in ("absender", "bankverbindung"):
                    if isinstance(daten.get(sektion), dict):
                        for k in konfig[sektion]:
                            if k in daten[sektion] and daten[sektion][k] is not None:
                                konfig[sektion][k] = str(daten[sektion][k]).strip()
            break
    return konfig


def _register_fonts(base_dir: Path) -> tuple[str, str]:
    """Registriert IBM Plex Sans (falls vorhanden), sonst Helvetica."""
    regular_candidates = [
        base_dir / "ibm-plex-sans-regular.ttf",
        base_dir / "IBMPlexSans-Regular.ttf",
        Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
    ]
    bold_candidates = [
        base_dir / "ibm-plex-sans-bold.ttf",
        base_dir / "IBMPlexSans-Bold.ttf",
        Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
    ]
    regular_name, bold_name = "Helvetica", "Helvetica-Bold"
    for path in regular_candidates:
        if path.exists():
            try:
                pdfmetrics.registerFont(TTFont("CustomRegular", str(path)))
                regular_name = "CustomRegular"
                break
            except Exception:
                pass
    for path in bold_candidates:
        if path.exists():
            try:
                pdfmetrics.registerFont(TTFont("CustomBold", str(path)))
                bold_name = "CustomBold"
                break
            except Exception:
                pass
    return regular_name, bold_name


def _make_styles(font_regular: str, font_bold: str) -> dict:
    base = getSampleStyleSheet()
    return {
        "brand": ParagraphStyle(
            "Brand", parent=base["Normal"], fontName=font_bold,
            fontSize=16, leading=19, textColor=COLOR_PRIMARY),
        "subbrand": ParagraphStyle(
            "SubBrand", parent=base["Normal"], fontName=font_regular,
            fontSize=9, leading=12, textColor=COLOR_SECONDARY),
        "doc_title": ParagraphStyle(
            "DocTitle", parent=base["Normal"], fontName=font_bold,
            fontSize=14, leading=17, alignment=TA_RIGHT,
            textColor=COLOR_PRIMARY),
        "doc_meta": ParagraphStyle(
            "DocMeta", parent=base["Normal"], fontName=font_regular,
            fontSize=9, leading=12, alignment=TA_RIGHT,
            textColor=COLOR_SECONDARY),
        "h2": ParagraphStyle(
            "H2", parent=base["Normal"], fontName=font_bold,
            fontSize=10.5, leading=14, textColor=COLOR_PRIMARY,
            spaceBefore=8, spaceAfter=4),
        "body": ParagraphStyle(
            "Body", parent=base["Normal"], fontName=font_regular,
            fontSize=9.5, leading=13, textColor=COLOR_PRIMARY),
        "small": ParagraphStyle(
            "Small", parent=base["Normal"], fontName=font_regular,
            fontSize=8, leading=11, textColor=COLOR_MUTED),
    }


def _build_logo(base_dir: Path, target_dir: Path) -> Path | None:
    """Sucht ein Logo und bereitet es für ReportLab vor."""
    try:
        from PIL import Image as PILImage
    except ImportError:
        return None
    candidates = [
        base_dir / "converta_logo.png",
        base_dir / "converta_logo.jpg",
        base_dir / "images" / "converta.png",
    ]
    src = next((p for p in candidates if p.exists()), None)
    if not src:
        return None
    out = target_dir / "rechnung_logo.png"
    try:
        with PILImage.open(src) as im:
            rgba = im.convert("RGBA")
            bbox = rgba.getchannel("A").getbbox()
            if bbox:
                rgba = rgba.crop(bbox)
            bg = PILImage.new("RGBA", rgba.size, (255, 255, 255, 255))
            composed = PILImage.alpha_composite(bg, rgba).convert("RGB")
            composed.save(out, "PNG")
        return out
    except Exception:
        return None


def rechnung_erzeugen(
    pdf_pfad: Path,
    auftrag: Auftrag,
    kunde: Kunde,
    base_dir: Path | None = None,
    konfig: dict | None = None,
) -> Path:
    """Erzeugt eine Rechnungs-PDF und gibt den Pfad zurück."""
    pdf_pfad = Path(pdf_pfad)
    pdf_pfad.parent.mkdir(parents=True, exist_ok=True)
    base_dir = base_dir or Path(__file__).resolve().parent.parent

    cfg = konfig if konfig is not None else konfiguration_laden(base_dir)
    absender = cfg.get("absender", STANDARD_KONFIG["absender"])
    bank = cfg.get("bankverbindung", STANDARD_KONFIG["bankverbindung"])

    font_regular, font_bold = _register_fonts(base_dir)
    styles = _make_styles(font_regular, font_bold)

    rechnung_nr = auftrag.rechnung_nummer or "–"
    doc = SimpleDocTemplate(
        str(pdf_pfad), pagesize=A4,
        leftMargin=PAGE_MARGIN_LR, rightMargin=PAGE_MARGIN_LR,
        topMargin=PAGE_MARGIN_TB, bottomMargin=PAGE_MARGIN_TB,
        title=f"Rechnung {auftrag.rechnung_nummer or auftrag.auftragsnummer}",
        author=absender.get("name") or "Converta",
    )

    rechnung_datum = auftrag.rechnung_am or _dt.date.today().isoformat()
    try:
        rechnung_datum_str = _dt.date.fromisoformat(
            str(rechnung_datum)[:10]).strftime("%d.%m.%Y")
    except (ValueError, TypeError):
        rechnung_datum_str = str(rechnung_datum)

    story = []

    with tempfile.TemporaryDirectory() as tmp_dir:
        logo_file = _build_logo(base_dir, Path(tmp_dir))

        # --- Kopf: Logo + Rechnungstitel ---
        if logo_file and logo_file.exists():
            left_header = [Image(str(logo_file), width=42 * mm, height=14 * mm)]
        else:
            left_header = [
                Paragraph(_esc((absender.get("name") or "CONVERTA").upper()),
                          styles["brand"]),
                Paragraph("XML-Konvertierung für das Unternehmensregister",
                          styles["subbrand"]),
            ]
        right_header = [
            Paragraph("RECHNUNG", styles["doc_title"]),
            Paragraph(f"Nr. {_esc(rechnung_nr)}", styles["doc_meta"]),
            Paragraph(f"Datum: {_esc(rechnung_datum_str)}", styles["doc_meta"]),
        ]
        header_table = Table(
            [[left_header, right_header]],
            colWidths=[CONTENT_WIDTH * 0.55, CONTENT_WIDTH * 0.45],
        )
        header_table.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ALIGN", (0, 0), (0, 0), "LEFT"),
            ("ALIGN", (1, 0), (1, 0), "RIGHT"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(header_table)
        story.append(Spacer(1, 4 * mm))
        story.append(HRFlowable(
            width=CONTENT_WIDTH, thickness=1, color=COLOR_BORDER,
            spaceBefore=1, spaceAfter=8))

        # --- Absender + Empfänger ---
        absender_teile = [
            absender.get("name", ""),
            absender.get("strasse", ""),
            absender.get("plz_ort", ""),
        ]
        absender_text = " · ".join(_esc(t) for t in absender_teile if t)
        if absender_text:
            story.append(Paragraph(
                f'<font size="7" color="#64748B">{absender_text}</font>',
                styles["small"]))
            story.append(Spacer(1, 2 * mm))

        empfaenger_zeilen = []
        if kunde.firma:
            empfaenger_zeilen.append(_esc(kunde.firma))
        if kunde.ansprechpartner:
            empfaenger_zeilen.append(_esc(kunde.ansprechpartner))
        if kunde.strasse:
            empfaenger_zeilen.append(_esc(kunde.strasse))
        if kunde.plz or kunde.ort:
            empfaenger_zeilen.append(_esc(f"{kunde.plz} {kunde.ort}".strip()))
        empfaenger_html = "<br/>".join(
            empfaenger_zeilen) if empfaenger_zeilen else "–"
        story.append(Paragraph(empfaenger_html, styles["body"]))
        story.append(Spacer(1, 8 * mm))

        # --- Betreff ---
        betreff = (
            f"Rechnung Nr. {_esc(rechnung_nr)} – "
            f"XML-Konvertierung Auftrag {_esc(auftrag.auftragsnummer)}"
        )
        story.append(Paragraph(f"<b>{betreff}</b>", styles["body"]))
        story.append(Spacer(1, 4 * mm))

        # --- Einleitungstext ---
        story.append(Paragraph(
            "Sehr geehrte Damen und Herren,<br/><br/>"
            "wir erlauben uns, Ihnen die folgende Leistung in Rechnung "
            "zu stellen:", styles["body"]))
        story.append(Spacer(1, 4 * mm))

        # --- Positionstabelle ---
        zeichen = auftrag.zeichenzahl or 0
        preis_cent = auftrag.preis_cent or 0
        preis_text = formatiere_preis_cent(preis_cent)

        pos_rows = [
            ["Pos.", "Beschreibung", "Zeichen", "Preis"],
            ["1", f"XML-Konvertierung Auftrag {auftrag.auftragsnummer}",
             f"{zeichen:,}".replace(",", "."), preis_text],
        ]
        pos_table = Table(
            pos_rows,
            colWidths=[12 * mm, CONTENT_WIDTH - 12 * mm - 30 * mm - 30 * mm,
                       30 * mm, 30 * mm],
        )
        pos_table.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, 0), font_bold),
            ("FONTNAME", (0, 1), (-1, -1), font_regular),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("TEXTCOLOR", (0, 0), (-1, 0), COLOR_PRIMARY),
            ("TEXTCOLOR", (0, 1), (-1, -1), COLOR_PRIMARY),
            ("BACKGROUND", (0, 0), (-1, 0), COLOR_ROW_ALT),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
            ("GRID", (0, 0), (-1, -1), 0.4, COLOR_GRID),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(pos_table)
        story.append(Spacer(1, 4 * mm))

        # --- Summe ---
        summe_rows = [
            ["Summe netto:", preis_text],
            ["Umsatzsteuer:", "0,00 € (Kleinunternehmer § 19 UStG)"],
            [Paragraph("<b>Rechnungsbetrag:</b>", styles["body"]),
             Paragraph(f"<b>{_esc(preis_text)}</b>", styles["doc_meta"])],
        ]
        summe_table = Table(
            summe_rows,
            colWidths=[CONTENT_WIDTH - 45 * mm, 45 * mm],
        )
        summe_table.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, -1), font_regular),
            ("FONTSIZE", (0, 0), (-1, -1), 9.5),
            ("ALIGN", (1, 0), (1, -1), "RIGHT"),
            ("LINEABOVE", (0, 2), (-1, 2), 0.8, COLOR_BORDER),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(summe_table)
        story.append(Spacer(1, 8 * mm))

        # --- Zahlungshinweis ---
        story.append(Paragraph(
            "Bitte überweisen Sie den Rechnungsbetrag innerhalb von "
            "14 Tagen auf das unten genannte Konto. Geben Sie dabei bitte "
            f"die Rechnungsnummer {_esc(rechnung_nr)} an.", styles["body"]))
        story.append(Spacer(1, 4 * mm))

        # --- Bankverbindung ---
        iban = bank.get("iban", "")
        bic = bank.get("bic", "")
        bank_name = bank.get("bank", "")
        inhaber = bank.get("inhaber") or absender.get("name") or "Converta"
        if iban:
            zeile_1 = f"{_esc(inhaber)} · IBAN: {_esc(iban)}"
            zeile_2_teile = []
            if bic:
                zeile_2_teile.append(f"BIC: {_esc(bic)}")
            if bank_name:
                zeile_2_teile.append(_esc(bank_name))
            bank_html = f"<b>Bankverbindung:</b><br/>{zeile_1}"
            if zeile_2_teile:
                bank_html += f"<br/>{' · '.join(zeile_2_teile)}"
        else:
            bank_html = (
                "<b>Bankverbindung:</b><br/>"
                "<i>Hinweis: Bankdaten in rechnung_config.json hinterlegen.</i>"
            )
        story.append(Paragraph(bank_html, styles["body"]))
        story.append(Spacer(1, 8 * mm))

        # --- Kleinunternehmer-Hinweis ---
        story.append(Paragraph(
            "Gemäß § 19 UStG (Kleinunternehmerregelung) wird keine "
            "Umsatzsteuer berechnet. Der Rechnungsbetrag ist der Endpreis.",
            styles["small"]))
        story.append(Spacer(1, 6 * mm))

        # --- Fußzeile ---
        fuss_teile = [
            absender.get("name", ""),
            absender.get("strasse", ""),
            absender.get("plz_ort", ""),
            absender.get("email", ""),
        ]
        fuss_text = " · ".join(_esc(t) for t in fuss_teile if t)
        story.append(HRFlowable(
            width=CONTENT_WIDTH, thickness=0.6, color=COLOR_BORDER,
            spaceBefore=2, spaceAfter=4))
        if fuss_text:
            story.append(Paragraph(fuss_text, styles["small"]))

        doc.build(story)

    return pdf_pfad
