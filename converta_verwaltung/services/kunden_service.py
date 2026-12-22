"""
Kunden-Service: Anlegen, Lesen, Aktualisieren, Löschen.

Alle Funktionen öffnen eine eigene Verbindung (Context-Manager) und
geben Modelle (Kunde) zurück – nie rohe sqlite3.Row-Objekte.
"""

from __future__ import annotations

from typing import Optional

from db.connection import connect
from db.models import Kunde, kunde_aus_row


def kunde_anlegen(
    firma: str,
    ansprechpartner: str = "",
    email: str = "",
    telefon: str = "",
    strasse: str = "",
    plz: str = "",
    ort: str = "",
    ust_idnr: str = "",
    notizen: str = "",
) -> Kunde:
    """Legt einen neuen Kunden an und gibt ihn mit ID zurück."""
    if not firma.strip():
        raise ValueError("Firmenname darf nicht leer sein.")
    with connect() as conn:
        cur = conn.execute(
            """INSERT INTO kunden
               (firma, ansprechpartner, email, telefon,
                strasse, plz, ort, ust_idnr, notizen)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (firma.strip(), ansprechpartner.strip(), email.strip(),
             telefon.strip(), strasse.strip(), plz.strip(), ort.strip(),
             ust_idnr.strip(), notizen.strip()),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM kunden WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
    return kunde_aus_row(row)


def kunde_aktualisieren(kunde_id: int, **felder) -> Optional[Kunde]:
    """Aktualisiert einzelne Felder eines Kunden.

    Erlaubte Felder: firma, ansprechpartner, email, telefon,
    strasse, plz, ort, ust_idnr, notizen.
    """
    erlaubt = {
        "firma", "ansprechpartner", "email", "telefon",
        "strasse", "plz", "ort", "ust_idnr", "notizen",
    }
    zu_setzen = {k: v for k, v in felder.items() if k in erlaubt}
    if not zu_setzen:
        return kunde_holen(kunde_id)
    if "firma" in zu_setzen and not str(zu_setzen["firma"]).strip():
        raise ValueError("Firmenname darf nicht leer sein.")

    set_clause = ", ".join(f"{k} = ?" for k in zu_setzen)
    werte = list(zu_setzen.values()) + [kunde_id]
    with connect() as conn:
        conn.execute(
            f"UPDATE kunden SET {set_clause} WHERE id = ?", werte
        )
        conn.commit()
    return kunde_holen(kunde_id)


def kunde_holen(kunde_id: int) -> Optional[Kunde]:
    """Liest einen Kunden anhand seiner ID."""
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM kunden WHERE id = ?", (kunde_id,)
        ).fetchone()
    return kunde_aus_row(row) if row else None


def alle_kunden() -> list[Kunde]:
    """Liefert alle Kunden, sortiert nach Firmenname."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM kunden ORDER BY firma COLLATE NOCASE"
        ).fetchall()
    return [kunde_aus_row(r) for r in rows]


def kunden_suchen(suchbegriff: str) -> list[Kunde]:
    """Sucht Kunden nach Firma, Ansprechpartner oder E-Mail."""
    if not suchbegriff.strip():
        return alle_kunden()
    muster = f"%{suchbegriff.strip()}%"
    with connect() as conn:
        rows = conn.execute(
            """SELECT * FROM kunden
               WHERE firma LIKE ? COLLATE NOCASE
                  OR ansprechpartner LIKE ? COLLATE NOCASE
                  OR email LIKE ? COLLATE NOCASE
               ORDER BY firma COLLATE NOCASE""",
            (muster, muster, muster),
        ).fetchall()
    return [kunde_aus_row(r) for r in rows]


def kunde_loeschen(kunde_id: int) -> bool:
    """Löscht einen Kunden, sofern keine Aufträge existieren.

    Gibt True zurück, wenn gelöscht wurde, False, wenn der Kunde
    nicht existiert oder noch Aufträge hat.
    """
    with connect() as conn:
        anzahl = conn.execute(
            "SELECT COUNT(*) FROM auftraege WHERE kunde_id = ?",
            (kunde_id,),
        ).fetchone()[0]
        if anzahl > 0:
            return False
        cur = conn.execute(
            "DELETE FROM kunden WHERE id = ?", (kunde_id,)
        )
        conn.commit()
        return cur.rowcount > 0