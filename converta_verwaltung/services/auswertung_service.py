"""
Auswertungs-Service: Kennzahlen für die Übersicht.

- Umsatz pro Monat (versendet/bezahlt)
- Offene Rechnungen (versendet, nicht bezahlt)
- Aufträge pro Status
- Kunden mit den meisten Aufträgen (ohne Stornierungen)
"""

from __future__ import annotations

import datetime as _dt
from collections import defaultdict

from db.connection import connect
from db.models import (
    STATUS_BEZAHLT, STATUS_VERSENDET, STATUS_STORNIERT,
)


def umsatz_pro_monat(jahr: int) -> dict[str, int]:
    """Summiert den Rechnungsbetrag (in Cent) pro Monat (YYYY-MM).

    Grundlage: Aufträge mit Status 'bezahlt' oder 'versendet',
    gruppiert nach Rechnungsdatum (falls vorhanden) oder Versanddatum.
    """
    with connect() as conn:
        rows = conn.execute(    
            """SELECT rechnung_am, versendet_am, preis_cent
               FROM auftraege
               WHERE status IN (?, ?)
                 AND preis_cent IS NOT NULL""",
            (STATUS_BEZAHLT, STATUS_VERSENDET),
        ).fetchall()
    ergebnis: dict[str, int] = defaultdict(int)
    for row in rows:
        datum = row["rechnung_am"] or row["versendet_am"]
        if not datum:
            continue
        monat = str(datum)[:7]  # YYYY-MM
        if monat.startswith(f"{jahr}-"):
            ergebnis[monat] += row["preis_cent"]
    return dict(sorted(ergebnis.items()))


def offene_rechnungen() -> dict:
    """Liefert Summe und Anzahl der offenen Rechnungen (versendet)."""
    with connect() as conn:
        row = conn.execute(
            """SELECT COUNT(*) AS anzahl, COALESCE(SUM(preis_cent), 0) AS summe
               FROM auftraege
               WHERE status = ?""",
            (STATUS_VERSENDET,),
        ).fetchone()
    return {"anzahl": row["anzahl"], "summe_cent": row["summe"]}


def auftraege_pro_status() -> dict[str, int]:
    """Zählt die Aufträge pro Status."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT status, COUNT(*) AS anzahl FROM auftraege GROUP BY status"
        ).fetchall()
    return {row["status"]: row["anzahl"] for row in rows}


def top_kunden(limit: int = 10) -> list[dict]:
    """Liefert die Kunden mit den meisten nicht-stornierten Aufträgen."""
    with connect() as conn:
        rows = conn.execute(
            """SELECT k.firma, COUNT(a.id) AS anzahl,
                      COALESCE(SUM(a.preis_cent), 0) AS summe
               FROM kunden k
               LEFT JOIN auftraege a
                 ON a.kunde_id = k.id
                AND a.status != ?
               GROUP BY k.id
               ORDER BY anzahl DESC, summe DESC
               LIMIT ?""",
            (STATUS_STORNIERT, limit),
        ).fetchall()
    return [
        {"firma": r["firma"], "anzahl": r["anzahl"],
         "summe_cent": r["summe"]}
        for r in rows
    ]


def jahresumsatz(jahr: int) -> int:
    """Gesamtumsatz (Cent) eines Jahres (bezahlte + versendete Aufträge).

    Verwendet COALESCE(rechnung_am, versendet_am), damit Aufträge bei
    Jahreswechseln nicht doppelt gezählt werden.
    """
    with connect() as conn:
        row = conn.execute(
            """SELECT COALESCE(SUM(preis_cent), 0) AS summe
               FROM auftraege
               WHERE status IN (?, ?)
                 AND COALESCE(rechnung_am, versendet_am) LIKE ?""",
            (STATUS_BEZAHLT, STATUS_VERSENDET, f"{jahr}-%"),
        ).fetchone()
    return row["summe"]


def verfuegbare_jahre() -> list[int]:
    """Liefert alle Jahre mit Aufträgen (inkl. aktuellem Jahr), absteigend."""
    jahre = {_dt.date.today().year}
    with connect() as conn:
        rows = conn.execute(
            """SELECT DISTINCT substr(COALESCE(rechnung_am, versendet_am, eingang_am), 1, 4) AS jahr
               FROM auftraege"""
        ).fetchall()
    for r in rows:
        wert = r["jahr"]
        if wert and str(wert).isdigit():
            jahre.add(int(wert))
    return sorted(jahre, reverse=True)
