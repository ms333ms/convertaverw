"""
Backup-Service: Datenbank + Dokumente als ZIP exportieren und wiederherstellen.

Struktur im ZIP:
    kunden.db
    auftraege/<auftragsnummer>/...
    manifest.json (Zeitstempel, Version)
"""

from __future__ import annotations

import datetime as _dt
import json
import shutil
import sqlite3
import tempfile
import zipfile
from pathlib import Path

from db import connection as db_conn


def _sqlite_snapshot(quell_db: Path, ziel_db: Path) -> None:
    """Erzeugt ein konsistentes SQLite-Backup mittels Online-Backup-API."""
    src = sqlite3.connect(str(quell_db))
    dst = sqlite3.connect(str(ziel_db))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()


def backup_erstellen(ziel_pfad: Path) -> Path:
    """Erstellt ein konsistentes ZIP-Backup aller Daten.

    ziel_pfad: Pfad zur ZIP-Datei (z. B. backup_2026-12-19.zip)
    Gibt den Pfad zurück.
    """
    ziel_pfad = Path(ziel_pfad)
    ziel_pfad.parent.mkdir(parents=True, exist_ok=True)

    db_path = db_conn.DB_PATH
    daten_dir = db_conn.get_daten_dir()
    auftraege_dir = db_conn.get_auftraege_dir()

    if not db_path.is_file():
        raise FileNotFoundError(f"Datenbank nicht gefunden: {db_path}")

    with tempfile.TemporaryDirectory() as tmp_dir:
        snapshot_db = Path(tmp_dir) / "kunden.db"
        _sqlite_snapshot(db_path, snapshot_db)

        with zipfile.ZipFile(ziel_pfad, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.write(snapshot_db, "kunden.db")

            if auftraege_dir.is_dir():
                for pfad in sorted(auftraege_dir.rglob("*")):
                    if pfad.is_file():
                        rel = pfad.relative_to(daten_dir)
                        zf.write(pfad, str(rel).replace("\\", "/"))

            manifest = {
                "erstellt_am": _dt.datetime.now().isoformat(timespec="seconds"),
                "version": "1.1",
                "datenbank": "kunden.db",
                "dokumente_ordner": "auftraege/",
            }
            zf.writestr(
                "manifest.json",
                json.dumps(manifest, ensure_ascii=False, indent=2),
            )

    return ziel_pfad


def backup_wiederherstellen(zip_pfad: Path) -> Path:
    """Stellt Datenbank und Dokumente aus einem Backup-ZIP wieder her.

    Prüft vor dem Überschreiben die SQLite-Integrität des Backups.
    Gibt den Pfad der wiederhergestellten Datenbank zurück.
    """
    zip_pfad = Path(zip_pfad)
    if not zip_pfad.is_file():
        raise FileNotFoundError(f"Backup-Datei nicht gefunden: {zip_pfad}")

    db_path = db_conn.DB_PATH
    daten_dir = db_conn.get_daten_dir()
    auftraege_dir = db_conn.get_auftraege_dir()

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_root = Path(tmp_dir)
        with zipfile.ZipFile(zip_pfad, "r") as zf:
            if "kunden.db" not in zf.namelist():
                raise ValueError("Ungültiges Backup: 'kunden.db' fehlt im Archiv.")
            # Sicherheit gegen Zip-Slip (Path Traversal)
            for info in zf.infolist():
                ziel = (tmp_root / info.filename).resolve()
                if tmp_root.resolve() not in ziel.parents and ziel != tmp_root.resolve():
                    raise ValueError(f"Unsicherer Pfad im Backup: {info.filename}")
            zf.extractall(tmp_root)

        backup_db = tmp_root / "kunden.db"
        check_conn = sqlite3.connect(str(backup_db))
        try:
            ergebnis = check_conn.execute("PRAGMA integrity_check").fetchone()
            if not ergebnis or ergebnis[0] != "ok":
                raise ValueError("Backup-Datenbank ist beschädigt.")
        finally:
            check_conn.close()

        daten_dir.mkdir(parents=True, exist_ok=True)
        _sqlite_snapshot(backup_db, db_path)

        backup_auftraege = tmp_root / "auftraege"
        if auftraege_dir.exists():
            shutil.rmtree(auftraege_dir)
        if backup_auftraege.is_dir():
            shutil.copytree(backup_auftraege, auftraege_dir)
        else:
            auftraege_dir.mkdir(parents=True, exist_ok=True)

    return db_path


def backup_vorschlag() -> Path:
    """Erzeugt einen sinnvollen Backup-Dateinamen (neben der Datenbank)."""
    datum = _dt.date.today().isoformat()
    return db_conn.get_daten_dir() / f"backup_converta_{datum}.zip"
