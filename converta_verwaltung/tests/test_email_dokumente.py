"""Umstellung bestehender Datenbanken auf den Dokumenttyp 'email'."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from db import connection
from services import auftrag_service, dokument_service, kunden_service


def test_alte_datenbank_wird_umgestellt(tmp_path, monkeypatch):
    monkeypatch.setattr(connection, "DB_PATH", tmp_path / "kunden.db")
    alt = connection.SCHEMA_PATH.read_text(encoding="utf-8").replace(", 'email'", "")
    with connection.connect() as conn:
        conn.executescript(alt)
    kunde = kunden_service.kunde_anlegen("Test GmbH")
    auftrag = auftrag_service.auftrag_anlegen(kunde.id)
    datei = tmp_path / "anfrage.eml"
    datei.write_text("Subject: Test", encoding="utf-8")
    dokument_service.dokument_hinzufuegen(
        auftrag.id, auftrag.auftragsnummer, datei, "quelle")

    connection.init_database()
    connection.init_database()  # zweiter Start ändert nichts mehr
    dokument_service.dokument_hinzufuegen(
        auftrag.id, auftrag.auftragsnummer, datei, "email")

    typen = [d.typ for d in dokument_service.dokumente_fuer_auftrag(auftrag.id)]
    assert typen == ["quelle", "email"]
    assert len(list(tmp_path.glob("kunden_vor_email_*.db"))) == 1
