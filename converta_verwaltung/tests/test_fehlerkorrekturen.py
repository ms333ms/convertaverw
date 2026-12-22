"""Tests zu den Fehlerkorrekturen: Datumswerte, Übersicht, Mail-Link, Preis."""

import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtWidgets import QApplication

from db import connection
from services import auftrag_service, email_service, kunden_service


@pytest.fixture
def auftrag(tmp_path, monkeypatch):
    monkeypatch.setattr(connection, "DB_PATH", tmp_path / "kunden.db")
    connection.init_database()
    kunde = kunden_service.kunde_anlegen("Test GmbH", email="a@example.com")
    return auftrag_service.auftrag_anlegen(kunde.id, zeichenzahl=1000)


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_uebersicht_zeigt_auftraege(app, auftrag):
    from ui.main_window import Hauptfenster
    seite = Hauptfenster()._seiten["uebersicht"]
    seite.aktualisieren()
    assert seite.tabelle.rowCount() == 1


def test_frisch_geladen_ohne_aenderungen(app, auftrag):
    from ui.auftrag_detail import AuftragDetailDialog
    dialog = AuftragDetailDialog(None, auftrag.id)
    assert not dialog._hat_ungespeicherte_aenderungen()


def test_sortierung_mit_leerem_versanddatum(app, auftrag):
    zweiter = auftrag_service.auftrag_anlegen(auftrag.kunde_id)
    auftrag_service.status_setzen(zweiter.id, "versendet")
    from ui.auftrag_liste import AuftragListeWidget
    liste = AuftragListeWidget()
    tabelle = liste.tabelle
    tabelle.sortItems(5)
    assert tabelle.rowCount() == 2


def test_mail_link_ohne_pluszeichen(auftrag):
    kunde = kunden_service.kunde_holen(auftrag.kunde_id)
    link = email_service.mailto_link("bestaetigung", auftrag, kunde)
    assert "+" not in link and "Ihre%20Anfrage" in link


def test_preis_wird_geleert(auftrag):
    neu = auftrag_service.auftrag_aktualisieren(auftrag.id, zeichenzahl=None)
    assert neu.preis_cent is None
