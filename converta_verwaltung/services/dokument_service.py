"""
Dokument-Service: Dokumentenablage pro Auftrag.

Struktur im Dateisystem:
    <daten_dir>/auftraege/<auftragsnummer>/<typ>/<dateiname>

Typen: quelle, xml, pruefprotokoll, rechnung
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Optional

from db import connection as db_conn
from db.models import Dokument, dokument_aus_row, DOKUMENT_TYPEN


def _auftraege_dir() -> Path:
    return db_conn.get_auftraege_dir()


def auftrag_ordner(auftragsnummer: str) -> Path:
    """Liefert den Ordner für einen Auftrag (legt ihn nicht an)."""
    return _auftraege_dir() / auftragsnummer


def dokument_hinzufuegen(
    auftrag_id: int,
    auftragsnummer: str,
    quell_datei: Path,
    typ: str,
) -> Dokument:
    """Kopiert eine Datei in die Auftragsablage und registriert sie.

    - quell_datei: Pfad zur Originaldatei
    - typ: 'quelle', 'xml', 'pruefprotokoll' oder 'rechnung'
    - Gibt das Dokument-Modell zurück (mit ID und relativem Pfad)
    """
    if typ not in DOKUMENT_TYPEN:
        raise ValueError(f"Unbekannter Dokumenttyp: {typ}")

    quell_datei = Path(quell_datei)
    if not quell_datei.is_file():
        raise FileNotFoundError(f"Quelldatei nicht gefunden: {quell_datei}")

    auftraege_dir = _auftraege_dir()
    ziel_ordner = auftraege_dir / auftragsnummer / typ
    ziel_ordner.mkdir(parents=True, exist_ok=True)
    ziel = ziel_ordner / quell_datei.name

    # Kollision: Datei existiert bereits → Suffix anhängen
    if ziel.exists():
        stem, suffix = ziel.stem, ziel.suffix
        i = 2
        while ziel.exists():
            ziel = ziel_ordner / f"{stem}_{i}{suffix}"
            i += 1

    shutil.copy2(quell_datei, ziel)

    rel_pfad = str(ziel.relative_to(auftraege_dir))
    with db_conn.connect() as conn:
        cur = conn.execute(
            """INSERT INTO dokumente (auftrag_id, typ, dateiname, pfad)
               VALUES (?, ?, ?, ?)""",
            (auftrag_id, typ, ziel.name, rel_pfad),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM dokumente WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
    return dokument_aus_row(row)


def dokument_holen(dokument_id: int) -> Optional[Dokument]:
    """Liest ein einzelnes Dokument anhand seiner ID."""
    with db_conn.connect() as conn:
        row = conn.execute(
            "SELECT * FROM dokumente WHERE id = ?", (dokument_id,)
        ).fetchone()
    return dokument_aus_row(row) if row else None


def dokumente_fuer_auftrag(auftrag_id: int) -> list[Dokument]:
    """Liefert alle Dokumente eines Auftrags."""
    with db_conn.connect() as conn:
        rows = conn.execute(
            "SELECT * FROM dokumente WHERE auftrag_id = ? ORDER BY id",
            (auftrag_id,),
        ).fetchall()
    return [dokument_aus_row(r) for r in rows]


def dokument_absoluter_pfad(dok: Dokument) -> Path:
    """Liefert den absoluten Pfad einer Dokumentendatei."""
    return _auftraege_dir() / dok.pfad


def dokument_loeschen(dokument_id: int) -> bool:
    """Löscht ein Dokument (Datenbank + Datei)."""
    with db_conn.connect() as conn:
        row = conn.execute(
            "SELECT * FROM dokumente WHERE id = ?", (dokument_id,)
        ).fetchone()
        if not row:
            return False
        dok = dokument_aus_row(row)
        datei = _auftraege_dir() / dok.pfad
        try:
            if datei.is_file():
                datei.unlink()
        except OSError:
            pass
        cur = conn.execute(
            "DELETE FROM dokumente WHERE id = ?", (dokument_id,)
        )
        conn.commit()
        return cur.rowcount > 0


def auftrag_ordner_loeschen(auftragsnummer: str) -> bool:
    """Löscht den gesamten Dokumentenordner eines Auftrags."""
    ordner = _auftraege_dir() / auftragsnummer
    if not ordner.is_dir():
        return False
    shutil.rmtree(ordner)
    return True
