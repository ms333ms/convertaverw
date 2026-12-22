"""
Preis-Service: Zeichenzählung und Preisberechnung.

Preismodell: 0,7 Cent pro sichtbarem Zeichen (Endpreis, § 19 UStG).
"""

from __future__ import annotations

import unicodedata
from pathlib import Path

# ---------------------------------------------------------------------------
# Konstanten
# ---------------------------------------------------------------------------
PREIS_PRO_ZEICHEN_CENT = 0.7  # 0,7 Cent


def berechne_preis_cent(zeichenzahl: int) -> int:
    """Berechnet den Preis in Cent (kaufmännisch gerundet)."""
    if zeichenzahl < 0:
        raise ValueError("Zeichenzahl darf nicht negativ sein.")
    return round(zeichenzahl * PREIS_PRO_ZEICHEN_CENT)


def formatiere_preis_cent(preis_cent: int) -> str:
    """Formatiert Cent als deutschen Euro-Betrag: 35000 → '350,00 €'."""
    euro = preis_cent / 100
    return f"{euro:,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")


def zeichen_zaehlen_xml(xml_pfad: Path) -> int:
    """Zählt die abrechenbaren Zeichen in einer XML-Datei.

    Abrechenbar sind alle sichtbaren Zeichen (Textknoten), ohne
    Whitespace und ohne Steuerzeichen – analog zur Logik des
    Converta-Prüfers (count_billable_xml_chars).
    """
    from lxml import etree

    xml_pfad = Path(xml_pfad)
    if not xml_pfad.is_file():
        raise FileNotFoundError(f"XML-Datei nicht gefunden: {xml_pfad}")

    parser = etree.XMLParser(
        resolve_entities=False, no_network=True,
        load_dtd=False, huge_tree=False,
        remove_comments=True, remove_pis=True,
    )
    doc = etree.parse(str(xml_pfad), parser=parser)
    root = doc.getroot()
    return count_billable_chars(root)


def count_billable_chars(root) -> int:
    """Zählt sichtbare Zeichen in einem lxml-Element-Baum.

    Sichtbar = nicht Whitespace, keine Unicode-Kontrollzeichen.
    """
    total = 0
    for el in root.iter():
        if not isinstance(el.tag, str):
            continue
        for chunk in (el.text, el.tail):
            if chunk:
                total += sum(
                    1 for ch in chunk
                    if not ch.isspace()
                    and not unicodedata.category(ch).startswith("C")
                )
    return total


def zeichen_zaehlen_text(text: str) -> int:
    """Zählt sichtbare Zeichen in einem reinen Text (z. B. aus PDF)."""
    if not text:
        return 0
    return sum(
        1 for ch in text
        if not ch.isspace()
        and not unicodedata.category(ch).startswith("C")
    )
