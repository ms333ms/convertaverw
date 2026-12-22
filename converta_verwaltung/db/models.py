"""
Datenklassen für die Converta-Verwaltung.

Die Klassen sind bewusst schlank: Sie kapseln die Felder einer Tabellenzeile
und bieten Convenience-Methoden (z. B. Preis formatieren). Die Persistenz
übernimmt die Service-Schicht (Etappe 2).
"""

from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass
from typing import Optional

# ---------------------------------------------------------------------------
# Konstanten
# ---------------------------------------------------------------------------
STATUS_ANGEFRAGT = "angefragt"
STATUS_IN_BEARBEITUNG = "in_bearbeitung"
STATUS_GEPRUEFT = "geprueft"
STATUS_VERSENDET = "versendet"
STATUS_BEZAHLT = "bezahlt"
STATUS_STORNIERT = "storniert"

ALLE_STATUS = (
    STATUS_ANGEFRAGT,
    STATUS_IN_BEARBEITUNG,
    STATUS_GEPRUEFT,
    STATUS_VERSENDET,
    STATUS_BEZAHLT,
    STATUS_STORNIERT,
)

STATUS_LABELS = {
    STATUS_ANGEFRAGT: "Angefragt",
    STATUS_IN_BEARBEITUNG: "In Bearbeitung",
    STATUS_GEPRUEFT: "Geprüft",
    STATUS_VERSENDET: "Versendet",
    STATUS_BEZAHLT: "Bezahlt",
    STATUS_STORNIERT: "Storniert",
}

DOKUMENT_TYPEN = ("quelle", "xml", "pruefprotokoll", "rechnung", "email")

DOKUMENT_LABELS = {
    "quelle": "Quelldatei",
    "xml": "XML-Datei",
    "pruefprotokoll": "Prüfprotokoll",
    "rechnung": "Rechnung",
    "email": "E-Mail",
}


# ---------------------------------------------------------------------------
# Kunde
# ---------------------------------------------------------------------------
@dataclass
class Kunde:
    id: Optional[int] = None
    firma: str = ""
    ansprechpartner: str = ""
    email: str = ""
    telefon: str = ""
    strasse: str = ""
    plz: str = ""
    ort: str = ""
    ust_idnr: str = ""
    notizen: str = ""
    erstellt_am: Optional[str] = None

    @property
    def anschrift_einzeilig(self) -> str:
        """Adresse als einzeiliger String (für Rechnungen/E-Mails)."""
        teile = []
        if self.strasse:
            teile.append(self.strasse)
        if self.plz or self.ort:
            teile.append(f"{self.plz} {self.ort}".strip())
        return ", ".join(teile)


# ---------------------------------------------------------------------------
# Auftrag
# ---------------------------------------------------------------------------
@dataclass
class Auftrag:
    id: Optional[int] = None
    kunde_id: int = 0
    auftragsnummer: str = ""
    eingang_am: str = ""           # ISO-Datum YYYY-MM-DD
    status: str = STATUS_ANGEFRAGT
    zeichenzahl: Optional[int] = None
    preis_cent: Optional[int] = None
    rechnung_nummer: Optional[str] = None
    rechnung_am: Optional[str] = None
    versendet_am: Optional[str] = None
    bezahlt_am: Optional[str] = None
    notizen: str = ""
    erstellt_am: Optional[str] = None

    # --- Darstellung ------------------------------------------------------
    @property
    def preis_formatiert(self) -> str:
        if self.preis_cent is None:
            return "–"
        euro = self.preis_cent / 100
        return f"{euro:,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")

    @property
    def status_label(self) -> str:
        return STATUS_LABELS.get(self.status, self.status)

    @property
    def ist_offen(self) -> bool:
        """True, wenn der Auftrag noch nicht abgeschlossen ist."""
        return self.status not in (STATUS_BEZAHLT, STATUS_STORNIERT)

    @property
    def wartet_auf_zahlung(self) -> bool:
        """True, wenn versendet, aber noch nicht bezahlt."""
        return self.status == STATUS_VERSENDET


# ---------------------------------------------------------------------------
# Dokument
# ---------------------------------------------------------------------------
@dataclass
class Dokument:
    id: Optional[int] = None
    auftrag_id: int = 0
    typ: str = "quelle"
    dateiname: str = ""
    pfad: str = ""
    hochgeladen_am: Optional[str] = None

    @property
    def typ_label(self) -> str:
        return DOKUMENT_LABELS.get(self.typ, self.typ)


# ---------------------------------------------------------------------------
# Ereignis
# ---------------------------------------------------------------------------
@dataclass
class Ereignis:
    id: Optional[int] = None
    auftrag_id: int = 0
    zeitpunkt: Optional[str] = None
    beschreibung: str = ""

    @property
    def zeitpunkt_formatiert(self) -> str:
        """Formatiert den Zeitstempel als DD.MM.YYYY HH:MM."""
        if not self.zeitpunkt:
            return "–"
        try:
            dt = _dt.datetime.fromisoformat(self.zeitpunkt)
            return dt.strftime("%d.%m.%Y %H:%M")
        except (ValueError, TypeError):
            return self.zeitpunkt


# ---------------------------------------------------------------------------
# Hilfsfunktionen
# ---------------------------------------------------------------------------
def heute_iso() -> str:
    """Aktuelles Datum als ISO-String (YYYY-MM-DD)."""
    return _dt.date.today().isoformat()


def jetzt_iso() -> str:
    """Aktueller Zeitstempel als ISO-String (YYYY-MM-DD HH:MM:SS)."""
    return _dt.datetime.now().replace(microsecond=0).isoformat(sep=" ")


def formatier_datum(wert) -> str:
    """Formatiert ein Datum (ISO-String, date oder datetime) als DD.MM.YYYY."""
    if not wert:
        return "–"
    if isinstance(wert, _dt.datetime):
        return wert.strftime("%d.%m.%Y")
    if isinstance(wert, _dt.date):
        return wert.strftime("%d.%m.%Y")
    text = str(wert).strip()
    if not text:
        return "–"
    try:
        dt = _dt.date.fromisoformat(text[:10])
        return dt.strftime("%d.%m.%Y")
    except (ValueError, TypeError):
        return text


# ---------------------------------------------------------------------------
# Row → Modell-Konvertierung
# ---------------------------------------------------------------------------
def kunde_aus_row(row) -> Kunde:
    return Kunde(
        id=row["id"],
        firma=row["firma"],
        ansprechpartner=row["ansprechpartner"] or "",
        email=row["email"] or "",
        telefon=row["telefon"] or "",
        strasse=row["strasse"] or "",
        plz=row["plz"] or "",
        ort=row["ort"] or "",
        ust_idnr=row["ust_idnr"] or "",
        notizen=row["notizen"] or "",
        erstellt_am=row["erstellt_am"],
    )


def auftrag_aus_row(row) -> Auftrag:
    return Auftrag(
        id=row["id"],
        kunde_id=row["kunde_id"],
        auftragsnummer=row["auftragsnummer"],
        eingang_am=row["eingang_am"],
        status=row["status"],
        zeichenzahl=row["zeichenzahl"],
        preis_cent=row["preis_cent"],
        rechnung_nummer=row["rechnung_nummer"],
        rechnung_am=row["rechnung_am"],
        versendet_am=row["versendet_am"],
        bezahlt_am=row["bezahlt_am"],
        notizen=row["notizen"] or "",
        erstellt_am=row["erstellt_am"],
    )


def dokument_aus_row(row) -> Dokument:
    return Dokument(
        id=row["id"],
        auftrag_id=row["auftrag_id"],
        typ=row["typ"],
        dateiname=row["dateiname"],
        pfad=row["pfad"],
        hochgeladen_am=row["hochgeladen_am"],
    )


def ereignis_aus_row(row) -> Ereignis:
    return Ereignis(
        id=row["id"],
        auftrag_id=row["auftrag_id"],
        zeitpunkt=row["zeitpunkt"],
        beschreibung=row["beschreibung"],
    )


def alle_status_tuple() -> tuple[str, ...]:
    """Liefert alle Status-Werte als Tuple (für GUI-Dropdowns)."""
    return ALLE_STATUS
