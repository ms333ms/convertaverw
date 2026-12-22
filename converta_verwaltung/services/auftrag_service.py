"""
Auftrags-Service: Anlegen, Statuswechsel, Nummern-Generierung.

Zentrale Geschäftslogik:
- Automatische Auftragsnummer (JAHR-LFDNR, z. B. 2026-001)
- Automatische Rechnungsnummer (JAHR-LFDNR)
- Statuswechsel mit Ereignis-Eintrag
- Wiedervorlagen (Zahlungsverzug)
"""

from __future__ import annotations

import datetime as _dt
from typing import Optional

from db.connection import connect
from db.models import (
    Auftrag, Ereignis, auftrag_aus_row, ereignis_aus_row,
    heute_iso,
    STATUS_ANGEFRAGT, STATUS_IN_BEARBEITUNG, STATUS_GEPRUEFT,
    STATUS_VERSENDET, STATUS_BEZAHLT, STATUS_STORNIERT,
)

# ---------------------------------------------------------------------------
# Status-Beschreibungen für das Ereignis-Log
# ---------------------------------------------------------------------------
STATUS_BESCHREIBUNG = {
    STATUS_ANGEFRAGT: "Anfrage eingegangen",
    STATUS_IN_BEARBEITUNG: "Bearbeitung gestartet",
    STATUS_GEPRUEFT: "XSD-Validierung bestanden",
    STATUS_VERSENDET: "E-Mail mit XML + Protokoll + Rechnung versendet",
    STATUS_BEZAHLT: "Zahlung eingegangen",
    STATUS_STORNIERT: "Auftrag storniert",
}

_NUMMERN_SPALTEN = frozenset({"auftragsnummer", "rechnung_nummer"})


# ---------------------------------------------------------------------------
# Nummern-Generierung
# ---------------------------------------------------------------------------
def _naechste_nummer(conn, spalte: str, jahr: Optional[int] = None) -> str:
    """Ermittelt innerhalb einer bestehenden Verbindung die höchste laufende
    Nummer eines Jahres und gibt die nächste freie Nummer zurück."""
    if spalte not in _NUMMERN_SPALTEN:
        raise ValueError(f"Unzulässige Nummernspalte: {spalte}")
    jahr = jahr or _dt.date.today().year
    prefix = f"{jahr}-"
    rows = conn.execute(
        f"SELECT {spalte} FROM auftraege WHERE {spalte} LIKE ?",
        (f"{prefix}%",),
    ).fetchall()
    max_lfdnr = 0
    for row in rows:
        wert = row[0] or ""
        if not wert.startswith(prefix):
            continue
        suffix = wert[len(prefix):]
        if suffix.isdigit():
            nummer = int(suffix)
            if nummer > max_lfdnr:
                max_lfdnr = nummer
    return f"{jahr}-{max_lfdnr + 1:03d}"


def naechste_auftragsnummer(jahr: Optional[int] = None) -> str:
    """Generiert die nächste Auftragsnummer im Format JAHR-LFDNR."""
    with connect() as conn:
        return _naechste_nummer(conn, "auftragsnummer", jahr)


def naechste_rechnungsnummer(jahr: Optional[int] = None) -> str:
    """Generiert die nächste Rechnungsnummer im Format JAHR-LFDNR."""
    with connect() as conn:
        return _naechste_nummer(conn, "rechnung_nummer", jahr)


# ---------------------------------------------------------------------------
# Auftrag anlegen / aktualisieren
# ---------------------------------------------------------------------------
def auftrag_anlegen(
    kunde_id: int,
    eingang_am: Optional[str] = None,
    zeichenzahl: Optional[int] = None,
    notizen: str = "",
) -> Auftrag:
    """Legt einen neuen Auftrag an (Status: angefragt).

    - Auftragsnummer wird automatisch vergeben.
    - Preis wird automatisch berechnet, wenn zeichenzahl übergeben wird.
    - Ereignis 'Anfrage eingegangen' wird automatisch geschrieben.
    """
    eingang = eingang_am or heute_iso()
    preis_cent = None
    if zeichenzahl is not None:
        from services.preis_service import berechne_preis_cent
        preis_cent = berechne_preis_cent(zeichenzahl)

    with connect() as conn:
        auftragsnummer = _naechste_nummer(conn, "auftragsnummer")
        cur = conn.execute(
            """INSERT INTO auftraege
               (kunde_id, auftragsnummer, eingang_am, status,
                zeichenzahl, preis_cent, notizen)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (kunde_id, auftragsnummer, eingang, STATUS_ANGEFRAGT,
             zeichenzahl, preis_cent, notizen.strip()),
        )
        auftrag_id = cur.lastrowid
        conn.execute(
            "INSERT INTO ereignisse (auftrag_id, beschreibung) "
            "VALUES (?, ?)",
            (auftrag_id, STATUS_BESCHREIBUNG[STATUS_ANGEFRAGT]),
        )
        conn.commit()
    return auftrag_holen(auftrag_id)


def auftrag_aktualisieren(auftrag_id: int, **felder) -> Optional[Auftrag]:
    """Aktualisiert einzelne Felder eines Auftrags.

    Erlaubte Felder: kunde_id, eingang_am, zeichenzahl, preis_cent,
    rechnung_nummer, rechnung_am, versendet_am, bezahlt_am, notizen.
    """
    erlaubt = {
        "kunde_id", "eingang_am", "zeichenzahl", "preis_cent",
        "rechnung_nummer", "rechnung_am", "versendet_am",
        "bezahlt_am", "notizen",
    }
    zu_setzen = {k: v for k, v in felder.items() if k in erlaubt}
    if not zu_setzen:
        return auftrag_holen(auftrag_id)

    # Preis folgt der Zeichenzahl; ohne Zeichen gibt es keinen Preis.
    if "zeichenzahl" in zu_setzen and "preis_cent" not in zu_setzen:
        anzahl = zu_setzen["zeichenzahl"]
        if anzahl:
            from services.preis_service import berechne_preis_cent
            zu_setzen["preis_cent"] = berechne_preis_cent(anzahl)
        else:
            zu_setzen["preis_cent"] = None

    set_clause = ", ".join(f"{k} = ?" for k in zu_setzen)
    werte = list(zu_setzen.values()) + [auftrag_id]
    with connect() as conn:
        conn.execute(
            f"UPDATE auftraege SET {set_clause} WHERE id = ?", werte
        )
        conn.commit()
    return auftrag_holen(auftrag_id)


def rechnungsnummer_vergeben(auftrag_id: int) -> Optional[Auftrag]:
    """Vergibt eine Rechnungsnummer, falls noch keine vorhanden ist.

    Setzt auch das Rechnungsdatum auf heute. Gibt den aktualisierten
    Auftrag zurück.
    """
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM auftraege WHERE id = ?", (auftrag_id,)
        ).fetchone()
        if not row:
            return None
        auftrag = auftrag_aus_row(row)
        if auftrag.rechnung_nummer:
            return auftrag

        heute = heute_iso()
        nr = _naechste_nummer(conn, "rechnung_nummer")
        conn.execute(
            "UPDATE auftraege SET rechnung_nummer = ?, rechnung_am = ? "
            "WHERE id = ?",
            (nr, heute, auftrag_id),
        )
        conn.execute(
            "INSERT INTO ereignisse (auftrag_id, beschreibung) "
            "VALUES (?, ?)",
            (auftrag_id, f"Rechnungsnummer {nr} vergeben"),
        )
        conn.commit()
    return auftrag_holen(auftrag_id)


# ---------------------------------------------------------------------------
# Statuswechsel
# ---------------------------------------------------------------------------
def status_setzen(auftrag_id: int, neuer_status: str) -> Optional[Auftrag]:
    """Setzt den Status eines Auftrags und schreibt ein Ereignis.

    Bei Status 'versendet' wird automatisch die Rechnungsnummer vergeben
    (falls noch nicht vorhanden) sowie Rechnungs- und Versanddatum gesetzt.
    Bei Status 'bezahlt' wird das Zahldatum gesetzt.
    """
    if neuer_status not in STATUS_BESCHREIBUNG:
        raise ValueError(f"Unbekannter Status: {neuer_status}")

    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM auftraege WHERE id = ?", (auftrag_id,)
        ).fetchone()
        if not row:
            return None
        auftrag = auftrag_aus_row(row)
        if neuer_status == auftrag.status:
            return auftrag

        heute = heute_iso()
        updates = {"status": neuer_status}
        ereignis_texte: list[str] = []

        if neuer_status == STATUS_VERSENDET:
            if not auftrag.rechnung_nummer:
                nr = _naechste_nummer(conn, "rechnung_nummer")
                updates["rechnung_nummer"] = nr
                ereignis_texte.append(f"Rechnungsnummer {nr} vergeben")
            if not auftrag.rechnung_am:
                updates["rechnung_am"] = heute
            if not auftrag.versendet_am:
                updates["versendet_am"] = heute

        if neuer_status == STATUS_BEZAHLT and not auftrag.bezahlt_am:
            updates["bezahlt_am"] = heute

        ereignis_texte.append(STATUS_BESCHREIBUNG[neuer_status])

        set_clause = ", ".join(f"{k} = ?" for k in updates)
        werte = list(updates.values()) + [auftrag_id]
        conn.execute(
            f"UPDATE auftraege SET {set_clause} WHERE id = ?", werte
        )
        for text in ereignis_texte:
            conn.execute(
                "INSERT INTO ereignisse (auftrag_id, beschreibung) "
                "VALUES (?, ?)",
                (auftrag_id, text),
            )
        conn.commit()
    return auftrag_holen(auftrag_id)


# ---------------------------------------------------------------------------
# Lesen / Suchen
# ---------------------------------------------------------------------------
def auftrag_holen(auftrag_id: int) -> Optional[Auftrag]:
    """Liest einen Auftrag anhand seiner ID."""
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM auftraege WHERE id = ?", (auftrag_id,)
        ).fetchone()
    return auftrag_aus_row(row) if row else None


def alle_auftraege() -> list[Auftrag]:
    """Liefert alle Aufträge, neueste zuerst."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM auftraege ORDER BY eingang_am DESC, id DESC"
        ).fetchall()
    return [auftrag_aus_row(r) for r in rows]


def auftraege_nach_status(status: str) -> list[Auftrag]:
    """Liefert alle Aufträge mit einem bestimmten Status."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM auftraege WHERE status = ? "
            "ORDER BY eingang_am DESC, id DESC",
            (status,),
        ).fetchall()
    return [auftrag_aus_row(r) for r in rows]


def offene_auftraege() -> list[Auftrag]:
    """Liefert alle Aufträge, die noch nicht bezahlt oder storniert sind."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM auftraege "
            "WHERE status NOT IN (?, ?) "
            "ORDER BY eingang_am DESC, id DESC",
            (STATUS_BEZAHLT, STATUS_STORNIERT),
        ).fetchall()
    return [auftrag_aus_row(r) for r in rows]


def auftraege_fuer_kunde(kunde_id: int) -> list[Auftrag]:
    """Liefert alle Aufträge eines Kunden."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM auftraege WHERE kunde_id = ? "
            "ORDER BY eingang_am DESC, id DESC",
            (kunde_id,),
        ).fetchall()
    return [auftrag_aus_row(r) for r in rows]


def auftrag_suchen(suchbegriff: str) -> list[Auftrag]:
    """Sucht Aufträge nach Auftragsnummer, Rechnungsnummer, Notizen,
    Firmenname oder Ansprechpartner des Kunden."""
    if not suchbegriff.strip():
        return alle_auftraege()
    muster = f"%{suchbegriff.strip()}%"
    with connect() as conn:
        rows = conn.execute(
            """SELECT a.* FROM auftraege a
               LEFT JOIN kunden k ON k.id = a.kunde_id
               WHERE a.auftragsnummer LIKE ? COLLATE NOCASE
                  OR a.rechnung_nummer LIKE ? COLLATE NOCASE
                  OR a.notizen LIKE ? COLLATE NOCASE
                  OR k.firma LIKE ? COLLATE NOCASE
                  OR k.ansprechpartner LIKE ? COLLATE NOCASE
               ORDER BY a.eingang_am DESC, a.id DESC""",
            (muster, muster, muster, muster, muster),
        ).fetchall()
    return [auftrag_aus_row(r) for r in rows]


# ---------------------------------------------------------------------------
# Wiedervorlagen
# ---------------------------------------------------------------------------
def auftraege_mit_zahlungsverzug(tage: int = 14) -> list[Auftrag]:
    """Liefert Aufträge, die seit mehr als ``tage`` Tagen versendet,
    aber noch nicht bezahlt sind."""
    grenze = (_dt.date.today() - _dt.timedelta(days=tage)).isoformat()
    with connect() as conn:
        rows = conn.execute(
            """SELECT * FROM auftraege
               WHERE status = ?
                 AND versendet_am IS NOT NULL
                 AND versendet_am <= ?
               ORDER BY versendet_am ASC""",
            (STATUS_VERSENDET, grenze),
        ).fetchall()
    return [auftrag_aus_row(r) for r in rows]


def auftraege_ohne_bewegung(tage: int = 7) -> list[Auftrag]:
    """Liefert Aufträge, bei denen seit mehr als ``tage`` Tagen
    kein Ereignis mehr eingetragen wurde (und die noch offen sind)."""
    grenze = (_dt.date.today() - _dt.timedelta(days=tage)).isoformat()
    with connect() as conn:
        rows = conn.execute(
            """SELECT a.* FROM auftraege a
               WHERE a.status NOT IN (?, ?)
                 AND NOT EXISTS (
                     SELECT 1 FROM ereignisse e
                     WHERE e.auftrag_id = a.id
                       AND e.zeitpunkt >= ?
                 )
               ORDER BY a.eingang_am ASC""",
            (STATUS_BEZAHLT, STATUS_STORNIERT, grenze),
        ).fetchall()
    return [auftrag_aus_row(r) for r in rows]


# ---------------------------------------------------------------------------
# Ereignisse
# ---------------------------------------------------------------------------
def ereignisse_fuer_auftrag(auftrag_id: int) -> list[Ereignis]:
    """Liefert alle Ereignisse eines Auftrags, chronologisch."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM ereignisse WHERE auftrag_id = ? "
            "ORDER BY zeitpunkt ASC, id ASC",
            (auftrag_id,),
        ).fetchall()
    return [ereignis_aus_row(r) for r in rows]


def ereignis_hinzufuegen(auftrag_id: int, beschreibung: str) -> Ereignis:
    """Fügt ein manuelles Ereignis hinzu (z. B. Notiz)."""
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO ereignisse (auftrag_id, beschreibung) "
            "VALUES (?, ?)",
            (auftrag_id, beschreibung.strip()),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM ereignisse WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
    return ereignis_aus_row(row)


def ereignis_loeschen(auftrag_id: int, ereignis_id: int) -> bool:
    """Löscht genau einen Verlaufseintrag eines bestimmten Auftrags.

    Die Kombination aus Auftrags-ID und Ereignis-ID verhindert, dass
    versehentlich ein Ereignis eines anderen Auftrags gelöscht wird.
    Manuelle und automatisch erzeugte Ereignisse sind gleichermaßen
    löschbar.
    """
    with connect() as conn:
        cur = conn.execute(
            "DELETE FROM ereignisse "
            "WHERE id = ? AND auftrag_id = ?",
            (ereignis_id, auftrag_id),
        )
        conn.commit()
        return cur.rowcount > 0


# ---------------------------------------------------------------------------
# Auftrag löschen
# ---------------------------------------------------------------------------
def auftrag_loeschen(auftrag_id: int) -> bool:
    """Löscht einen Auftrag inkl. Dokumente und Ereignisse.

    Die Dokumentendateien im Dateisystem werden NICHT gelöscht – das
    übernimmt der Dokument-Service (dokument_service.auftrag_ordner_loeschen).
    """
    with connect() as conn:
        cur = conn.execute(
            "DELETE FROM auftraege WHERE id = ?", (auftrag_id,)
        )
        conn.commit()
        return cur.rowcount > 0