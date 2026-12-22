"""
SQLite-Verbindung und Initialisierung.

Die Datenbank liegt standardmäßig unter ``daten/kunden.db`` neben dem
Programmverzeichnis. Bei Bedarf kann der Pfad über die Umgebungsvariable
CONVERTA_DB_PATH überschrieben werden.
"""

from __future__ import annotations

import datetime as _dt
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

# ---------------------------------------------------------------------------
# Pfade
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent
DATEN_DIR = BASE_DIR / "daten"
DB_PATH = Path(os.environ.get("CONVERTA_DB_PATH", DATEN_DIR / "kunden.db"))
SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def get_daten_dir() -> Path:
    """Liefert das aktive Datenverzeichnis (Elternordner von DB_PATH)."""
    return DB_PATH.parent


def get_auftraege_dir() -> Path:
    """Liefert den Dokumentenordner passend zur aktiven Datenbank."""
    return get_daten_dir() / "auftraege"


def _ensure_dirs() -> None:
    """Legt Daten- und Dokumentenordner an, falls sie fehlen."""
    get_daten_dir().mkdir(parents=True, exist_ok=True)
    get_auftraege_dir().mkdir(parents=True, exist_ok=True)


def _load_schema() -> str:
    """Liest die schema.sql-Datei."""
    if not SCHEMA_PATH.is_file():
        raise FileNotFoundError(f"Schema-Datei nicht gefunden: {SCHEMA_PATH}")
    return SCHEMA_PATH.read_text(encoding="utf-8")


def init_database() -> None:
    """Initialisiert die Datenbank (legt Tabellen an, falls nötig).

    Kann mehrfach aufgerufen werden – die CREATE TABLE IF NOT EXISTS-
    Anweisungen sind idempotent.
    """
    _ensure_dirs()
    schema_sql = _load_schema()
    with connect() as conn:
        conn.executescript(schema_sql)
        conn.commit()
        _erlaube_email_dokumente(conn)


def _erlaube_email_dokumente(conn: sqlite3.Connection) -> None:
    """Ergänzt in bestehenden Datenbanken den Dokumenttyp 'email'.

    SQLite kann eine CHECK-Regel nicht ändern, daher wird die Tabelle neu
    aufgebaut. Vorher entsteht eine Sicherung neben der Datenbank.
    """
    sql = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='dokumente'"
    ).fetchone()[0]
    if "'email'" in sql:
        return

    stempel = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    sicherung = sqlite3.connect(
        str(DB_PATH.with_name(f"{DB_PATH.stem}_vor_email_{stempel}.db"))
    )
    try:
        conn.backup(sicherung)
    finally:
        sicherung.close()

    neu = sql.replace("'rechnung'", "'rechnung', 'email'").replace(
        "dokumente", "dokumente_neu", 1
    )
    # Alles in einer Transaktion: Bei einem Fehler bleibt der alte Stand.
    conn.executescript(f"""
        BEGIN;
        {neu};
        INSERT INTO dokumente_neu SELECT * FROM dokumente;
        DROP TABLE dokumente;
        ALTER TABLE dokumente_neu RENAME TO dokumente;
        CREATE INDEX idx_dokumente_auftrag ON dokumente(auftrag_id);
        COMMIT;
    """)


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    """Öffnet eine SQLite-Verbindung mit sinnvollen Voreinstellungen.

    - Fremdschlüssel sind aktiviert
    - Row-Factory liefert sqlite3.Row (Zugriff per Spaltenname)
    - Die Verbindung wird nach dem Block automatisch geschlossen
    """
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
    finally:
        conn.close()


def db_exists() -> bool:
    """Prüft, ob die Datenbankdatei existiert."""
    return DB_PATH.is_file()


# ---------------------------------------------------------------------------
# Direktstart: Datenbank anlegen (z. B. per ``python -m db.connection``)
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    init_database()
    print(f"Datenbank initialisiert: {DB_PATH}")
