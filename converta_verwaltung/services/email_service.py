"""
E-Mail-Service: Vorlagen mit Platzhaltern und mailto-Link.

Vorlagen:
- bestaetigung: Anfrage bestätigt
- lieferung: XML + Protokoll + Rechnung versendet
- erinnerung: Zahlungserinnerung
"""

from __future__ import annotations

import urllib.parse

from db.models import Auftrag, Kunde, formatier_datum


# ---------------------------------------------------------------------------
# Vorlagen
# ---------------------------------------------------------------------------
VORLAGEN = {
    "bestaetigung": {
        "betreff": "Ihre Anfrage bei Converta – Auftrag {auftragsnummer}",
        "text": """Guten Tag {ansprechpartner},

vielen Dank für Ihre Anfrage. Wir haben Ihre Unterlagen erhalten und
werden die Konvertierung in den nächsten 24 Stunden durchführen.

Auftragsnummer: {auftragsnummer}
Eingegangen am: {eingang_am}

Mit freundlichen Grüßen
Converta
""",
    },
    "lieferung": {
        "betreff": "Ihre XML-Datei für das Unternehmensregister – Auftrag {auftragsnummer}",
        "text": """Guten Tag {ansprechpartner},

anbei erhalten Sie die fertige XML-Datei, das XSD-Prüfprotokoll sowie
unsere Rechnung.

Auftragsnummer: {auftragsnummer}
Rechnungsnummer: {rechnung_nummer}
Betrag: {betrag}

Die Zahlung erfolgt per Überweisung innerhalb von 14 Tagen.

Mit freundlichen Grüßen
Converta
""",
    },
    "erinnerung": {
        "betreff": "Zahlungserinnerung – Auftrag {auftragsnummer}",
        "text": """Guten Tag {ansprechpartner},

wir möchten Sie freundlich an die offene Rechnung erinnern:

Auftragsnummer: {auftragsnummer}
Rechnungsnummer: {rechnung_nummer}
Betrag: {betrag}
Versendet am: {versendet_am}

Sollten Sie die Zahlung bereits veranlasst haben, betrachten Sie diese
Nachricht als gegenstandslos.

Mit freundlichen Grüßen
Converta
""",
    },
}


def _platzhalter(auftrag: Auftrag, kunde: Kunde) -> dict[str, str]:
    """Erzeugt die Platzhalter-Werte für eine Vorlage."""
    return {
        "auftragsnummer": auftrag.auftragsnummer or "–",
        "rechnung_nummer": auftrag.rechnung_nummer or "–",
        "betrag": auftrag.preis_formatiert,
        "eingang_am": formatier_datum(auftrag.eingang_am),
        "versendet_am": formatier_datum(auftrag.versendet_am),
        "ansprechpartner": kunde.ansprechpartner or "Damen und Herren",
        "firma": kunde.firma or "",
        "email": kunde.email or "",
    }


def email_text(vorlage: str, auftrag: Auftrag, kunde: Kunde) -> tuple[str, str]:
    """Liefert (betreff, text) für eine Vorlage."""
    if vorlage not in VORLAGEN:
        raise ValueError(f"Unbekannte Vorlage: {vorlage}")
    v = VORLAGEN[vorlage]
    werte = _platzhalter(auftrag, kunde)
    betreff = v["betreff"].format(**werte)
    text = v["text"].format(**werte)
    return betreff, text


def mailto_link(vorlage: str, auftrag: Auftrag, kunde: Kunde) -> str:
    """Erzeugt einen mailto-Link mit Betreff und Body."""
    betreff, text = email_text(vorlage, auftrag, kunde)
    params = urllib.parse.urlencode({
        "subject": betreff,
        "body": text,
    }, quote_via=urllib.parse.quote)
    email = (kunde.email or "").strip()
    return f"mailto:{email}?{params}"
