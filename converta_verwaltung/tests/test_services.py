"""Basis-Tests für die Service-Schicht der Converta-Verwaltung."""

from __future__ import annotations

from pathlib import Path

import pytest

from db import connection as db_conn
from db.models import STATUS_STORNIERT, STATUS_VERSENDET
from services import (
    auftrag_service,
    auswertung_service,
    backup_service,
    dokument_service,
    email_service,
    kunden_service,
    preis_service,
    rechnung_service,
)


@pytest.fixture
def temp_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "daten" / "kunden.db"
    monkeypatch.setattr(db_conn, "DB_PATH", db_file)
    db_conn.init_database()
    return db_file


def test_preis_berechnung_und_formatierung():
    assert preis_service.berechne_preis_cent(0) == 0
    assert preis_service.berechne_preis_cent(1000) == 700
    assert preis_service.formatiere_preis_cent(35000) == "350,00 €"
    with pytest.raises(ValueError):
        preis_service.berechne_preis_cent(-1)


def test_nummernvergabe_nach_loeschung(temp_db):
    k = kunden_service.kunde_anlegen("Test GmbH & Co. KG", email="info@test.de")
    a1 = auftrag_service.auftrag_anlegen(k.id, zeichenzahl=1000)
    a2 = auftrag_service.auftrag_anlegen(k.id, zeichenzahl=2000)
    jahr = a1.auftragsnummer.split("-")[0]
    assert a1.auftragsnummer == f"{jahr}-001"
    assert a2.auftragsnummer == f"{jahr}-002"

    assert auftrag_service.auftrag_loeschen(a1.id) is True
    a3 = auftrag_service.auftrag_anlegen(k.id, zeichenzahl=3000)
    assert a3.auftragsnummer == f"{jahr}-003"


def test_status_versendet_vergibt_rechnungsnummer(temp_db):
    k = kunden_service.kunde_anlegen("Muster AG", email="a@muster.de")
    a = auftrag_service.auftrag_anlegen(k.id, zeichenzahl=5000)
    assert a.rechnung_nummer is None

    aktualisiert = auftrag_service.status_setzen(a.id, STATUS_VERSENDET)
    assert aktualisiert is not None
    assert aktualisiert.rechnung_nummer is not None
    assert aktualisiert.rechnung_am is not None
    assert aktualisiert.versendet_am is not None


def test_kunde_id_aktualisieren_und_kundensuche(temp_db):
    k1 = kunden_service.kunde_anlegen("Alpha GmbH", ansprechpartner="Max Mustermann")
    k2 = kunden_service.kunde_anlegen("Beta GmbH", ansprechpartner="Erika Muster")
    a = auftrag_service.auftrag_anlegen(k1.id, notizen="Jahresabschluss")

    assert len(auftrag_service.auftrag_suchen("Alpha")) == 1
    assert len(auftrag_service.auftrag_suchen("Mustermann")) == 1

    auftrag_service.auftrag_aktualisieren(a.id, kunde_id=k2.id)
    geladen = auftrag_service.auftrag_holen(a.id)
    assert geladen is not None and geladen.kunde_id == k2.id
    assert len(auftrag_service.auftrag_suchen("Beta")) == 1


def test_auswertung_jahreswechsel_und_stornierte(temp_db):
    k = kunden_service.kunde_anlegen("Bilanz AG")
    a1 = auftrag_service.auftrag_anlegen(k.id, zeichenzahl=10000)
    auftrag_service.status_setzen(a1.id, STATUS_VERSENDET)
    auftrag_service.auftrag_aktualisieren(
        a1.id, rechnung_am="2025-12-30", versendet_am="2026-01-02"
    )
    assert auswertung_service.jahresumsatz(2025) == 7000
    assert auswertung_service.jahresumsatz(2026) == 0

    a2 = auftrag_service.auftrag_anlegen(k.id, zeichenzahl=20000)
    auftrag_service.status_setzen(a2.id, STATUS_STORNIERT)
    top = auswertung_service.top_kunden(5)
    assert top[0]["firma"] == "Bilanz AG"
    assert top[0]["anzahl"] == 1
    assert top[0]["summe_cent"] == 7000


def test_email_service_ohne_gui(temp_db):
    k = kunden_service.kunde_anlegen("Firma GmbH", email="info@firma.de")
    a = auftrag_service.auftrag_anlegen(k.id, eingang_am="2026-03-04", zeichenzahl=1000)
    betreff, text = email_service.email_text("bestaetigung", a, k)
    assert a.auftragsnummer in betreff
    assert "04.03.2026" in text


def test_rechnung_pdf_escaped_sonderzeichen(temp_db, tmp_path: Path):
    k = kunden_service.kunde_anlegen(
        firma="Müller & Söhne GmbH & Co. KG",
        ansprechpartner="Dr. Hans <Test> & Co",
        strasse="Bahnhofstr. 1",
        plz="49808",
        ort="Lingen",
    )
    a = auftrag_service.auftrag_anlegen(k.id, zeichenzahl=10000)
    a = auftrag_service.status_setzen(a.id, STATUS_VERSENDET)
    pdf = tmp_path / "rechnung.pdf"
    konfig = {
        "absender": {
            "name": "Converta",
            "strasse": "Testweg 1",
            "plz_ort": "49808 Lingen",
            "email": "test@example.com",
        },
        "bankverbindung": {
            "inhaber": "Converta",
            "iban": "DE12 3456 7890 1234 5678 90",
            "bic": "TESTDEFFXXX",
            "bank": "Testbank",
        },
    }
    out = rechnung_service.rechnung_erzeugen(pdf, a, k, konfig=konfig)
    assert out.is_file()
    assert out.stat().st_size > 0


def test_backup_und_restore(temp_db, tmp_path: Path):
    k = kunden_service.kunde_anlegen("Backup GmbH")
    a = auftrag_service.auftrag_anlegen(k.id, zeichenzahl=1000)
    quelle = tmp_path / "input.xml"
    quelle.write_text("<root>Hallo</root>", encoding="utf-8")
    dok = dokument_service.dokument_hinzufuegen(a.id, a.auftragsnummer, quelle, "xml")

    zip_pfad = tmp_path / "backup.zip"
    backup_service.backup_erstellen(zip_pfad)
    assert zip_pfad.is_file()

    # Auftrag und Dokument entfernen und aus Backup wiederherstellen
    assert auftrag_service.auftrag_loeschen(a.id) is True
    assert dokument_service.auftrag_ordner_loeschen(a.auftragsnummer) is True
    assert auftrag_service.auftrag_holen(a.id) is None

    backup_service.backup_wiederherstellen(zip_pfad)
    wiederhergestellt = auftrag_service.auftrag_holen(a.id)
    assert wiederhergestellt is not None
    assert wiederhergestellt.auftragsnummer == a.auftragsnummer
    assert dokument_service.dokument_absoluter_pfad(dok).is_file()
