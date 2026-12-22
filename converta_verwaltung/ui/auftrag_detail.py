"""
Auftragsdetail: Formular zum Anlegen und Bearbeiten eines Auftrags.

Enthält zusätzlich:
- E-Mail-Button (öffnet Mailprogramm mit Vorlage)
- Rechnung-PDF-Button (erzeugt und öffnet Rechnung)
- Zeichen-zählen-Button (zählt aus XML)
- Auftragsakte mit Dokumentenverwaltung und direktem Ordnerzugriff

Die Eingaben werden unmittelbar in der Oberfläche verarbeitet.
In der Datenbank werden Änderungen erst durch "Speichern" übernommen.
Das Fenster bleibt nach dem Speichern geöffnet.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QDate, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QDateEdit, QDialog, QFileDialog, QGridLayout, QGroupBox,
    QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMenu, QMessageBox, QPlainTextEdit, QPushButton,
    QScrollArea, QSpinBox, QTabWidget, QVBoxLayout, QWidget,
)

from db.models import (
    DOKUMENT_LABELS, STATUS_LABELS,
    STATUS_VERSENDET, STATUS_BEZAHLT,
    alle_status_tuple,
)
from services import (
    auftrag_service, dokument_service, email_service, kunden_service,
    preis_service, rechnung_service,
)
from ui.widgets import (
    ConvertaComboBox,
    bestaetige,
    datum_zu_qdate,
    fehler_dialog,
    info_dialog,
    ConvertaDateEdit,
)


class AuftragDetailDialog(QDialog):
    """Dialog zum Anlegen/Bearbeiten eines Auftrags."""

    DATUM_LEER = QDate(1900, 1, 1)

    def __init__(self, parent, auftrag_id: int | None = None):
        super().__init__(parent)

        self.setModal(True)
        self.resize(900, 760)
        self.setMinimumSize(780, 600)

        self.auftrag_id = auftrag_id
        self.auftrag = None
        self.neue_auftrag_id: int | None = None

        # Wird von der aufrufenden Liste nach dem Schließen ausgewertet.
        self.auftrag_gespeichert = False

        # Dynamische Bereiche für neu angelegte Aufträge.
        self._bereiche_erstellt = False
        self._inhalt_layout = None

        if auftrag_id:
            try:
                self.auftrag = auftrag_service.auftrag_holen(auftrag_id)
            except Exception as e:
                fehler_dialog(
                    self, "Fehler beim Laden",
                    f"Auftrag #{auftrag_id} konnte nicht geladen werden:\n{e}"
                )
                self.reject()
                return

            if not self.auftrag:
                fehler_dialog(
                    self, "Fehler",
                    f"Auftrag #{auftrag_id} nicht gefunden."
                )
                self.reject()
                return

        self.setWindowTitle(
            f"Auftrag {self.auftrag.auftragsnummer}"
            if self.auftrag else "Neuer Auftrag"
        )

        self._build_ui()
        self._daten_laden()

        self.status_combo.currentIndexChanged.connect(
            self._status_hinweis_aktualisieren
        )
        self._status_hinweis_aktualisieren()

    # ---------------------------------------------------------
    # Gestaltung und Feldhilfen
    # ---------------------------------------------------------

    def _feld(self, beschriftung: str, eingabe: QWidget) -> QWidget:
        """Erzeugt ein Feld mit Beschriftung oberhalb des Eingabeelements."""
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        label = QLabel(beschriftung)
        label.setStyleSheet(
            "font-size: 11pt; font-weight: 600; color: #536174;"
        )
        layout.addWidget(label)

        eingabe.setMinimumHeight(40)
        layout.addWidget(eingabe)

        return container

    def _gruppe(self, titel: str) -> tuple[QGroupBox, QGridLayout]:
        """Erzeugt eine einheitlich aufgebaute Formulargruppe."""
        gruppe = QGroupBox(titel)
        layout = QGridLayout(gruppe)
        layout.setContentsMargins(16, 22, 16, 16)
        layout.setHorizontalSpacing(18)
        layout.setVerticalSpacing(14)
        return gruppe, layout

    def _optionales_datum_erstellen(self) -> tuple[QWidget, QDateEdit]:
        """
        Erzeugt ein optionales Datumsfeld mit einer eigenen Leeren-Funktion.

        Der Sonderwert DATUM_LEER wird nicht als echtes Datum gespeichert.
        """
        container = QWidget()
        layout = QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        datum = ConvertaDateEdit()
        datum.setCalendarPopup(True)
        datum.setDisplayFormat("dd.MM.yyyy")
        datum.setMinimumDate(self.DATUM_LEER)
        datum.setSpecialValueText("Nicht festgelegt")
        datum.setDate(self.DATUM_LEER)
        datum.setMinimumHeight(40)

        leeren_btn = QPushButton("Leeren")
        leeren_btn.setToolTip("Datum entfernen")
        leeren_btn.setMinimumHeight(40)
        leeren_btn.clicked.connect(
            lambda: datum.setDate(self.DATUM_LEER)
        )

        layout.addWidget(datum, 1)
        layout.addWidget(leeren_btn)

        return container, datum

    def _datum_iso(self, feld: QDateEdit) -> str | None:
        """Liefert ein Datum als ISO-String oder None bei leerem Feld."""
        if feld.date() == self.DATUM_LEER:
            return None
        return feld.date().toString("yyyy-MM-dd")

    def _datum_setzen(
        self, feld: QDateEdit, wert: str | None
    ) -> None:
        """Setzt ein optionales Datumsfeld."""
        if wert:
            feld.setDate(datum_zu_qdate(wert))
        else:
            feld.setDate(self.DATUM_LEER)

    # ---------------------------------------------------------
    # Oberfläche
    # ---------------------------------------------------------

    def _build_ui(self) -> None:
        haupt = QVBoxLayout(self)
        haupt.setContentsMargins(20, 18, 20, 16)
        haupt.setSpacing(12)

        # Kopfbereich
        kopf = QVBoxLayout()
        kopf.setSpacing(4)

        self.titel_label = QLabel(
            "Auftrag bearbeiten" if self.auftrag
            else "Neuen Auftrag anlegen"
        )
        self.titel_label.setObjectName("pageTitle")
        kopf.addWidget(self.titel_label)

        untertitel = QLabel(
            "Auftragsdaten, Abrechnung und Dokumente verwalten."
        )
        untertitel.setObjectName("pageSubtitle")
        kopf.addWidget(untertitel)

        haupt.addLayout(kopf)

        # Scrollbereich
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)

        inhalt = QWidget()
        inhalt_layout = QVBoxLayout(inhalt)
        inhalt_layout.setContentsMargins(2, 4, 8, 4)
        inhalt_layout.setSpacing(14)

        self._inhalt_layout = inhalt_layout

        # -----------------------------------------------------
        # Auftragsdaten
        # -----------------------------------------------------

        auftrag_box, auftrag_grid = self._gruppe("Auftrag")

        self.kunde_combo = ConvertaComboBox()
        for k in kunden_service.alle_kunden():
            anzeige = f"{k.firma} ({k.email})" if k.email else k.firma
            self.kunde_combo.addItem(anzeige, k.id)

        auftrag_grid.addWidget(
            self._feld("Kunde *", self.kunde_combo), 0, 0, 1, 2
        )

        self.eingang_edit = ConvertaDateEdit()
        self.eingang_edit.setCalendarPopup(True)
        self.eingang_edit.setDisplayFormat("dd.MM.yyyy")
        self.eingang_edit.setDate(QDate.currentDate())

        auftrag_grid.addWidget(
            self._feld("Eingangsdatum", self.eingang_edit), 1, 0
        )

        self.status_combo = ConvertaComboBox()
        for s in alle_status_tuple():
            self.status_combo.addItem(STATUS_LABELS[s], s)

        auftrag_grid.addWidget(
            self._feld("Auftragsstatus", self.status_combo), 1, 1
        )

        # Zeichenzahl und Preis
        zeichen_widget = QWidget()
        zeichen_layout = QHBoxLayout(zeichen_widget)
        zeichen_layout.setContentsMargins(0, 0, 0, 0)
        zeichen_layout.setSpacing(10)

        self.zeichen_spin = QSpinBox()
        self.zeichen_spin.setRange(0, 100_000_000)
        self.zeichen_spin.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.zeichen_spin.setSingleStep(1000)
        self.zeichen_spin.setMinimumWidth(150)
        self.zeichen_spin.valueChanged.connect(
            self._preis_aktualisieren
        )
        zeichen_layout.addWidget(self.zeichen_spin)

        zeichen_layout.addWidget(QLabel("Zeichen"))

        self.zeichen_btn = QPushButton("Aus XML zählen …")
        self.zeichen_btn.clicked.connect(self._zeichen_aus_xml)
        zeichen_layout.addWidget(self.zeichen_btn)

        zeichen_layout.addStretch(1)

        preis_box = QWidget()
        preis_layout = QVBoxLayout(preis_box)
        preis_layout.setContentsMargins(10, 0, 10, 0)
        preis_layout.setSpacing(2)

        preis_titel = QLabel("Voraussichtlicher Preis")
        preis_titel.setStyleSheet("color: #687587; font-size: 10pt;")
        preis_layout.addWidget(preis_titel)

        self.preis_label = QLabel("–")
        self.preis_label.setStyleSheet(
            "font-size: 19pt; font-weight: 700; color: #26364B;"
        )
        preis_layout.addWidget(self.preis_label)

        zeichen_layout.addWidget(preis_box)

        auftrag_grid.addWidget(
            self._feld("Abrechenbare Zeichenzahl", zeichen_widget),
            2, 0, 1, 2
        )

        self.status_hinweis = QLabel()
        self.status_hinweis.setWordWrap(True)
        self.status_hinweis.setStyleSheet(
            "color: #687587; font-size: 10pt; padding: 3px 2px;"
        )
        auftrag_grid.addWidget(self.status_hinweis, 3, 0, 1, 2)

        inhalt_layout.addWidget(auftrag_box)

        # -----------------------------------------------------
        # Rechnungsdaten und Termine
        # -----------------------------------------------------

        rechnung_box, rechnung_grid = self._gruppe(
            "Rechnungsdaten und Termine"
        )

        self.rechnung_nr_edit = QLineEdit()
        self.rechnung_nr_edit.setPlaceholderText(
            "Wird bei Rechnungsversand automatisch vergeben"
        )

        rechnung_grid.addWidget(
            self._feld("Rechnungsnummer", self.rechnung_nr_edit), 0, 0
        )

        rechnung_datum_widget, self.rechnung_datum_edit = (
            self._optionales_datum_erstellen()
        )
        rechnung_grid.addWidget(
            self._feld("Rechnungsdatum", rechnung_datum_widget), 0, 1
        )

        versand_widget, self.versand_edit = (
            self._optionales_datum_erstellen()
        )
        rechnung_grid.addWidget(
            self._feld("Versanddatum", versand_widget), 1, 0
        )

        zahlung_widget, self.zahlung_edit = (
            self._optionales_datum_erstellen()
        )
        rechnung_grid.addWidget(
            self._feld("Zahlungseingang", zahlung_widget), 1, 1
        )

        datums_hinweis = QLabel(
            "Optionale Datumsangaben können jederzeit ergänzt oder "
            "entfernt werden. Automatisch gesetzte Termine werden "
            "beim Speichern einer entsprechenden Statusänderung ergänzt."
        )
        datums_hinweis.setWordWrap(True)
        datums_hinweis.setStyleSheet(
            "color: #687587; font-size: 9.5pt; padding: 2px;"
        )
        rechnung_grid.addWidget(datums_hinweis, 2, 0, 1, 2)

        inhalt_layout.addWidget(rechnung_box)

        # -----------------------------------------------------
        # Notizen
        # -----------------------------------------------------

        notizen_box, notizen_grid = self._gruppe("Interne Notizen")

        self.notizen_edit = QPlainTextEdit()
        self.notizen_edit.setPlaceholderText(
            "Ergänzende Informationen zu diesem Auftrag …"
        )
        self.notizen_edit.setMinimumHeight(90)
        self.notizen_edit.setMaximumHeight(130)

        notizen_grid.addWidget(
            self._feld("Notizen", self.notizen_edit), 0, 0
        )

        inhalt_layout.addWidget(notizen_box)

        # Der Stretch bleibt am Ende. Die zusätzlichen Bereiche werden
        # bei Bedarf unmittelbar davor eingefügt.
        inhalt_layout.addStretch(1)

        scroll.setWidget(inhalt)
        self.reiter = QTabWidget()
        self.reiter.addTab(scroll, "Daten")
        haupt.addWidget(self.reiter, 1)

        # -----------------------------------------------------
        # Fußbereich
        # -----------------------------------------------------

        haupt.addSpacing(2)

        btn_layout = QHBoxLayout()
        self._fuss_layout = btn_layout
        btn_layout.addStretch(1)

        self.schliessen_btn = QPushButton("Schließen")
        self.schliessen_btn.clicked.connect(self.reject)
        btn_layout.addWidget(self.schliessen_btn)

        self.speichern_btn = QPushButton("Speichern")
        self.speichern_btn.setProperty("primary", True)
        self.speichern_btn.setDefault(True)
        self.speichern_btn.clicked.connect(self._speichern)
        btn_layout.addWidget(self.speichern_btn)

        haupt.addLayout(btn_layout)
        self._hintergruende_entfernen(inhalt)

        # Bei bestehenden Aufträgen die Zusatzbereiche sofort anlegen.
        if self.auftrag:
            self._aktionen_und_akte_erstellen()

    # ---------------------------------------------------------
    # Aktionen, Auftragsakte und Verlauf
    # ---------------------------------------------------------

    def _aktionen_und_akte_erstellen(self) -> None:
        """Erstellt die Zusatzbereiche genau einmal."""
        if self._bereiche_erstellt or not self.auftrag:
            return

        # Aktionen stehen links neben „Schließen“ und „Speichern“.
        self.email_btn = QPushButton("E-Mail schreiben …")
        self.email_btn.clicked.connect(self._email_schreiben)

        self.rechnung_btn = QPushButton("Rechnung erzeugen …")
        self.rechnung_btn.clicked.connect(self._rechnung_erzeugen)

        for position, knopf in enumerate((self.email_btn, self.rechnung_btn)):
            knopf.setAutoDefault(False)
            self._fuss_layout.insertWidget(position, knopf)

        # Auftragsakte / Dokumente
        dok_box, dok_grid = self._gruppe("Auftragsakte")

        dok_hinweis = QLabel(
            "Alle zu diesem Auftrag gehörenden Dateien. "
            "Mit einem Doppelklick lässt sich ein Dokument öffnen."
        )
        dok_hinweis.setWordWrap(True)
        dok_hinweis.setStyleSheet(
            "color: #687587; font-size: 10pt; padding-bottom: 2px;"
        )
        dok_grid.addWidget(dok_hinweis, 0, 0, 1, 4)

        self.dok_liste = QListWidget()
        self.dok_liste.setMinimumHeight(190)
        self.dok_liste.setAlternatingRowColors(True)
        self.dok_liste.setSelectionMode(
            QListWidget.SelectionMode.SingleSelection
        )
        self.dok_liste.setSpacing(3)
        self.dok_liste.itemDoubleClicked.connect(self._dok_oeffnen)
        self.dok_liste.itemSelectionChanged.connect(
            self._dok_auswahl_aktualisieren
        )

        dok_grid.addWidget(self.dok_liste, 1, 0, 1, 4)

        self.dok_upload_btn = QPushButton("+ Dokument hinzufügen …")
        self.dok_upload_btn.clicked.connect(self._dok_hochladen)

        self.dok_oeffnen_btn = QPushButton("Dokument öffnen")
        self.dok_oeffnen_btn.clicked.connect(self._dok_oeffnen)

        self.dok_entfernen_btn = QPushButton("Entfernen")
        self.dok_entfernen_btn.clicked.connect(self._dok_entfernen)

        self.dok_ordner_btn = QPushButton("Auftragsordner öffnen")
        self.dok_ordner_btn.setToolTip(
            "Den Ablageordner dieses Auftrags im Dateimanager öffnen."
        )
        self.dok_ordner_btn.clicked.connect(
            self._auftragsordner_oeffnen
        )

        dok_grid.addWidget(self.dok_upload_btn, 2, 0)
        dok_grid.addWidget(self.dok_oeffnen_btn, 2, 1)
        dok_grid.addWidget(self.dok_entfernen_btn, 2, 2)
        dok_grid.addWidget(self.dok_ordner_btn, 2, 3)

        self.reiter.addTab(self._seite(dok_box), "Dokumente")

        # Verlauf
        verlauf_box, verlauf_grid = self._gruppe("Verlauf")

        self.ereignis_liste = QListWidget()
        self.ereignis_liste.setAlternatingRowColors(True)
        self.ereignis_liste.setSelectionMode(
            QListWidget.SelectionMode.SingleSelection
        )
        self.ereignis_liste.setSpacing(3)
        self.ereignis_liste.setContextMenuPolicy(
            Qt.ContextMenuPolicy.CustomContextMenu
        )
        self.ereignis_liste.customContextMenuRequested.connect(
            self._verlauf_kontextmenue
        )

        verlauf_grid.addWidget(self.ereignis_liste, 0, 0)

        self.reiter.addTab(self._seite(verlauf_box), "Verlauf")

        self._bereiche_erstellt = True

        self._dokumente_aktualisieren()
        self._verlauf_aktualisieren()
        self._dok_auswahl_aktualisieren()

    def _seite(self, gruppe: QGroupBox) -> QWidget:
        """Verpackt eine Gruppe als Inhalt eines Reiters."""
        seite = QWidget()
        layout = QVBoxLayout(seite)
        layout.setContentsMargins(2, 4, 2, 4)
        layout.addWidget(gruppe)
        self._hintergruende_entfernen(gruppe)
        return seite

    def _hintergruende_entfernen(self, bereich: QWidget) -> None:
        """Reine Behälter sollen keine graue Fläche hinterlegen."""
        for gruppe in bereich.findChildren(QGroupBox):
            for kind in gruppe.findChildren(QWidget):
                if type(kind) is QWidget:
                    kind.setObjectName("behaelter")
                    # Stil neu anwenden, da sich der Name geändert hat.
                    kind.style().unpolish(kind)
                    kind.style().polish(kind)

    def _verlauf_aktualisieren(self) -> None:
        """Lädt den Ereignisverlauf des aktuellen Auftrags neu."""
        if not hasattr(self, "ereignis_liste") or not self.auftrag:
            return

        self.ereignis_liste.clear()

        for e in auftrag_service.ereignisse_fuer_auftrag(self.auftrag.id):
            item = QListWidgetItem(
                f"{e.zeitpunkt_formatiert} – {e.beschreibung}"
            )
            item.setData(Qt.ItemDataRole.UserRole, e.id)
            item.setToolTip(
                "Rechtsklick: Verlaufseintrag löschen"
            )
            self.ereignis_liste.addItem(item)

    def _verlauf_kontextmenue(self, position) -> None:
        """Öffnet per Rechtsklick das Menü für einen Verlaufseintrag."""
        if not self.auftrag or not hasattr(self, "ereignis_liste"):
            return

        # Entscheidend ist der Eintrag direkt unter dem Mauszeiger.
        # So wird nicht versehentlich ein anderer markierter Eintrag gelöscht.
        item = self.ereignis_liste.itemAt(position)

        if item is None:
            return

        self.ereignis_liste.setCurrentItem(item)

        menue = QMenu(self)
        loeschen_aktion = menue.addAction("Eintrag löschen")

        ausgewaehlt = menue.exec(
            self.ereignis_liste.viewport().mapToGlobal(position)
        )

        if ausgewaehlt == loeschen_aktion:
            self._verlauf_eintrag_loeschen(item)

    def _verlauf_eintrag_loeschen(self, item: QListWidgetItem) -> None:
        """Löscht den ausgewählten Verlaufseintrag nach Rückfrage."""
        if not self.auftrag or item is None:
            return

        ereignis_id = item.data(Qt.ItemDataRole.UserRole)

        if not ereignis_id:
            return

        eintrag_text = item.text()

        if not bestaetige(
            self,
            "Verlaufseintrag löschen",
            "Möchten Sie diesen Verlaufseintrag wirklich löschen?\n\n"
            f"{eintrag_text}\n\n"
            "Der Eintrag wird dauerhaft aus dem Verlauf entfernt."
        ):
            return

        try:
            geloescht = auftrag_service.ereignis_loeschen(
                self.auftrag.id,
                ereignis_id,
            )

            if geloescht:
                self._verlauf_aktualisieren()
            else:
                info_dialog(
                    self,
                    "Eintrag nicht gefunden",
                    "Der Verlaufseintrag konnte nicht gefunden werden. "
                    "Möglicherweise wurde er bereits entfernt."
                )
                self._verlauf_aktualisieren()

        except Exception as e:
            fehler_dialog(
                self,
                "Fehler beim Löschen",
                f"Der Verlaufseintrag konnte nicht gelöscht werden:\n{e}"
            )

    # ---------------------------------------------------------
    # Daten laden
    # ---------------------------------------------------------

    def _daten_laden(self) -> None:
        if not self.auftrag:
            return

        a = self.auftrag

        idx = self.kunde_combo.findData(a.kunde_id)
        if idx >= 0:
            self.kunde_combo.setCurrentIndex(idx)

        if a.eingang_am:
            self.eingang_edit.setDate(
                datum_zu_qdate(a.eingang_am)
            )

        idx = self.status_combo.findData(a.status)
        if idx >= 0:
            self.status_combo.setCurrentIndex(idx)

        if a.zeichenzahl:
            self.zeichen_spin.setValue(a.zeichenzahl)

        self._preis_aktualisieren()

        self.rechnung_nr_edit.setText(a.rechnung_nummer or "")

        self._datum_setzen(
            self.rechnung_datum_edit, a.rechnung_am
        )
        self._datum_setzen(
            self.versand_edit, a.versendet_am
        )
        self._datum_setzen(
            self.zahlung_edit, a.bezahlt_am
        )

        self.notizen_edit.setPlainText(a.notizen or "")

        self._dokumente_aktualisieren()
        self._verlauf_aktualisieren()

    # ---------------------------------------------------------
    # Status und Hinweise
    # ---------------------------------------------------------

    def _status_hinweis_aktualisieren(self, *_args) -> None:
        """Zeigt sofort an, welche Folgen eine Statusänderung hat."""
        status = self.status_combo.currentData()

        if not self.auftrag:
            bisheriger_status = None
        else:
            bisheriger_status = self.auftrag.status

        if status == STATUS_VERSENDET and status != bisheriger_status:
            text = (
                "Beim Speichern wird – sofern noch nicht vorhanden – "
                "eine Rechnungsnummer vergeben. Rechnungsdatum und "
                "Versanddatum werden ebenfalls automatisch ergänzt, "
                "sofern sie leer sind."
            )
        elif status == STATUS_BEZAHLT and status != bisheriger_status:
            text = (
                "Beim Speichern wird das Zahlungsdatum automatisch "
                "auf heute gesetzt, sofern noch kein Zahlungsdatum "
                "eingetragen ist."
            )
        elif status == STATUS_VERSENDET:
            text = (
                "Status „Versendet“: Fehlende Rechnungs- und "
                "Versanddaten werden beim Speichern automatisch ergänzt."
            )
        elif status == STATUS_BEZAHLT:
            text = (
                "Status „Bezahlt“: Ein fehlendes Zahlungsdatum wird "
                "beim Speichern automatisch ergänzt."
            )
        else:
            text = (
                "Änderungen werden erst mit einem Klick auf "
                "„Speichern“ übernommen."
            )

        self.status_hinweis.setText(text)

    # ---------------------------------------------------------
    # Preis und Zeichenzahl
    # ---------------------------------------------------------

    def _preis_aktualisieren(self, *_args) -> None:
        zeichen = self.zeichen_spin.value()

        if zeichen > 0:
            preis_cent = preis_service.berechne_preis_cent(zeichen)
            self.preis_label.setText(
                preis_service.formatiere_preis_cent(preis_cent)
            )
        else:
            self.preis_label.setText("–")

    def _zeichen_aus_xml(self) -> None:
        """Lässt den Nutzer eine XML-Datei wählen und zählt die Zeichen."""
        pfad, _ = QFileDialog.getOpenFileName(
            self, "XML-Datei auswählen", "",
            "XML-Dateien (*.xml);;Alle Dateien (*)"
        )

        if not pfad:
            return

        try:
            anzahl = preis_service.zeichen_zaehlen_xml(Path(pfad))
            self.zeichen_spin.setValue(anzahl)

            info_dialog(
                self, "Zeichen gezählt",
                f"Die XML-Datei enthält {anzahl:,} abrechenbare Zeichen."
                .replace(",", ".")
            )
        except Exception as e:
            fehler_dialog(self, "Fehler beim Zählen", str(e))

    # ---------------------------------------------------------
    # Änderungen erkennen
    # ---------------------------------------------------------

    def _hat_ungespeicherte_aenderungen(self) -> bool:
        """Prüft, ob die sichtbaren Eingaben vom gespeicherten Stand abweichen."""
        if not self.auftrag:
            return True

        a = self.auftrag

        aktuelle_daten = {
            "kunde_id": self.kunde_combo.currentData(),
            "eingang_am": self.eingang_edit.date().toString("yyyy-MM-dd"),
            "status": self.status_combo.currentData(),
            "zeichenzahl": self.zeichen_spin.value() or None,
            "rechnung_nummer": (
                self.rechnung_nr_edit.text().strip() or None
            ),
            "rechnung_am": self._datum_iso(
                self.rechnung_datum_edit
            ),
            "versendet_am": self._datum_iso(self.versand_edit),
            "bezahlt_am": self._datum_iso(self.zahlung_edit),
            "notizen": self.notizen_edit.toPlainText().strip(),
        }

        gespeicherte_daten = {
            "kunde_id": a.kunde_id,
            "eingang_am": a.eingang_am,
            "status": a.status,
            "zeichenzahl": a.zeichenzahl,
            "rechnung_nummer": a.rechnung_nummer,
            "rechnung_am": a.rechnung_am,
            "versendet_am": a.versendet_am,
            "bezahlt_am": a.bezahlt_am,
            "notizen": a.notizen or "",
        }

        return aktuelle_daten != gespeicherte_daten

    def _ungespeicherte_aenderungen_pruefen(self) -> bool:
        """Verhindert Aktionen auf Basis eines veralteten Auftragsstands."""
        if not self._hat_ungespeicherte_aenderungen():
            return True

        info_dialog(
            self,
            "Änderungen noch nicht gespeichert",
            "Bitte speichern Sie zunächst die Änderungen am Auftrag. "
            "Danach können Sie diese Aktion ausführen."
        )
        return False

    # ---------------------------------------------------------
    # Speichern
    # ---------------------------------------------------------

    def _speichern(self) -> None:
        kunde_id = self.kunde_combo.currentData()

        if not kunde_id:
            fehler_dialog(
                self, "Fehler", "Bitte einen Kunden auswählen."
            )
            return

        eingang = self.eingang_edit.date().toString("yyyy-MM-dd")
        status = self.status_combo.currentData()
        zeichen = self.zeichen_spin.value() or None
        notizen = self.notizen_edit.toPlainText().strip()
        rechnung_nr = self.rechnung_nr_edit.text().strip() or None

        rechnung_datum = self._datum_iso(
            self.rechnung_datum_edit
        )
        versand_datum = self._datum_iso(self.versand_edit)
        zahlung_datum = self._datum_iso(self.zahlung_edit)

        try:
            if self.auftrag:
                auftrag_id = self.auftrag.id

                felder = {
                    "kunde_id": kunde_id,
                    "eingang_am": eingang,
                    "zeichenzahl": zeichen,
                    "notizen": notizen,
                    "rechnung_nummer": rechnung_nr,
                    "rechnung_am": rechnung_datum,
                    "versendet_am": versand_datum,
                    "bezahlt_am": zahlung_datum,
                }

                auftrag_service.auftrag_aktualisieren(
                    auftrag_id, **felder
                )

                # Status erst nach den übrigen Feldern setzen.
                if status != self.auftrag.status:
                    auftrag_service.status_setzen(
                        auftrag_id, status
                    )

            else:
                neuer = auftrag_service.auftrag_anlegen(
                    kunde_id=kunde_id,
                    eingang_am=eingang,
                    zeichenzahl=zeichen,
                    notizen=notizen,
                )

                auftrag_id = neuer.id
                self.neue_auftrag_id = neuer.id

                if rechnung_nr or rechnung_datum:
                    auftrag_service.auftrag_aktualisieren(
                        neuer.id,
                        rechnung_nummer=rechnung_nr,
                        rechnung_am=rechnung_datum,
                    )

                if versand_datum or zahlung_datum:
                    auftrag_service.auftrag_aktualisieren(
                        neuer.id,
                        versendet_am=versand_datum,
                        bezahlt_am=zahlung_datum,
                    )

                if status != neuer.status:
                    auftrag_service.status_setzen(
                        neuer.id, status
                    )

            # Den tatsächlich gespeicherten Stand erneut aus der DB laden.
            self.auftrag = auftrag_service.auftrag_holen(auftrag_id)

            if not self.auftrag:
                raise RuntimeError(
                    "Der gespeicherte Auftrag konnte nicht erneut geladen werden."
                )

        except Exception as e:
            fehler_dialog(
                self, "Fehler beim Speichern", str(e)
            )
            return

        self.auftrag_id = self.auftrag.id
        self.auftrag_gespeichert = True

        self.setWindowTitle(
            f"Auftrag {self.auftrag.auftragsnummer}"
        )
        self.titel_label.setText(
            f"Auftrag {self.auftrag.auftragsnummer}"
        )

        # Nach dem ersten Speichern eines neuen Auftrags werden die
        # Aktions- und Dokumentenbereiche eingeblendet.
        if not self._bereiche_erstellt:
            self._aktionen_und_akte_erstellen()

        # Eingabefelder auf den tatsächlich gespeicherten Stand bringen.
        self._daten_laden()
        self._status_hinweis_aktualisieren()

        info_dialog(
            self,
            "Auftrag gespeichert",
            "Die Auftragsdaten wurden erfolgreich gespeichert.\n\n"
            "Sie können das Fenster geöffnet lassen und weitere "
            "Arbeitsschritte ausführen."
        )

    # ---------------------------------------------------------
    # E-Mail
    # ---------------------------------------------------------

    def _email_schreiben(self) -> None:
        """Öffnet das Mailprogramm mit einer Vorlage."""
        if not self.auftrag:
            return

        if not self._ungespeicherte_aenderungen_pruefen():
            return

        kunde = kunden_service.kunde_holen(self.auftrag.kunde_id)

        if not kunde:
            fehler_dialog(self, "Fehler", "Kunde nicht gefunden.")
            return

        if not (kunde.email or "").strip():
            if not bestaetige(
                self,
                "Keine E-Mail-Adresse hinterlegt",
                f"Für den Kunden '{kunde.firma}' ist keine E-Mail-Adresse "
                f"gespeichert.\n\nTrotzdem das Mailprogramm öffnen?"
            ):
                return

        vorlagen = list(email_service.VORLAGEN.keys())

        labels = {
            "bestaetigung": "Anfrage bestätigen",
            "lieferung": "Lieferung (XML + Protokoll + Rechnung)",
            "erinnerung": "Zahlungserinnerung",
        }

        label_liste = [labels[v] for v in vorlagen]

        auswahl, ok = QInputDialog.getItem(
            self, "E-Mail-Vorlage", "Welche Vorlage?",
            label_liste, 0, False
        )

        if not ok:
            return

        vorlage = vorlagen[label_liste.index(auswahl)]

        try:
            link = email_service.mailto_link(
                vorlage, self.auftrag, kunde
            )
            QDesktopServices.openUrl(QUrl(link))

            if vorlage == "lieferung":
                box = QMessageBox(self)
                box.setIcon(QMessageBox.Icon.Information)
                box.setWindowTitle("Anhänge manuell hinzufügen")
                box.setText(
                    "Das Mailprogramm wurde geöffnet.\n\n"
                    "Hinweis: Über mailto: können keine Dateien automatisch "
                    "angehängt werden. Bitte fügen Sie XML-Datei, "
                    "Prüfprotokoll und Rechnung manuell hinzu."
                )

                ordner = dokument_service.auftrag_ordner(
                    self.auftrag.auftragsnummer
                )

                ordner_btn = None

                if ordner.is_dir():
                    ordner_btn = box.addButton(
                        "Auftragsordner öffnen",
                        QMessageBox.ButtonRole.ActionRole,
                    )

                box.addButton(QMessageBox.StandardButton.Ok)
                box.exec()

                if ordner_btn and box.clickedButton() == ordner_btn:
                    QDesktopServices.openUrl(
                        QUrl.fromLocalFile(str(ordner))
                    )

        except Exception as e:
            fehler_dialog(
                self, "Fehler beim E-Mail-Versand", str(e)
            )

    # ---------------------------------------------------------
    # Rechnung
    # ---------------------------------------------------------

    def _rechnung_erzeugen(self) -> None:
        """Erzeugt eine Rechnungs-PDF und öffnet sie."""
        if not self.auftrag:
            return

        if not self._ungespeicherte_aenderungen_pruefen():
            return

        if not self.auftrag.preis_cent or not self.auftrag.zeichenzahl:
            fehler_dialog(
                self,
                "Keine Rechnungsdaten",
                "Bitte zuerst Zeichenzahl und Preis setzen."
            )
            return

        # Rechnungsnummer automatisch vergeben, falls noch keine vorhanden
        if not self.auftrag.rechnung_nummer:
            try:
                self.auftrag = auftrag_service.rechnungsnummer_vergeben(
                    self.auftrag.id
                )

                self.rechnung_nr_edit.setText(
                    self.auftrag.rechnung_nummer or ""
                )

                self._datum_setzen(
                    self.rechnung_datum_edit,
                    self.auftrag.rechnung_am
                )

            except Exception as e:
                fehler_dialog(
                    self,
                    "Fehler beim Vergeben der Rechnungsnummer",
                    str(e)
                )
                return

        kunde = kunden_service.kunde_holen(self.auftrag.kunde_id)

        if not kunde:
            fehler_dialog(self, "Fehler", "Kunde nicht gefunden.")
            return

        pfad, _ = QFileDialog.getSaveFileName(
            self,
            "Rechnung speichern",
            f"rechnung_{self.auftrag.rechnung_nummer}.pdf",
            "PDF-Dateien (*.pdf)"
        )

        if not pfad:
            return

        try:
            rechnung_service.rechnung_erzeugen(
                pdf_pfad=Path(pfad),
                auftrag=self.auftrag,
                kunde=kunde,
            )

            dokument_service.dokument_hinzufuegen(
                auftrag_id=self.auftrag.id,
                auftragsnummer=self.auftrag.auftragsnummer,
                quell_datei=Path(pfad),
                typ="rechnung",
            )

            self._dokumente_aktualisieren()

            info_dialog(
                self, "Rechnung erzeugt",
                f"Rechnung gespeichert:\n{pfad}"
            )

            QDesktopServices.openUrl(
                QUrl.fromLocalFile(str(pfad))
            )

        except Exception as e:
            fehler_dialog(
                self, "Fehler beim Erzeugen der Rechnung", str(e)
            )

    # ---------------------------------------------------------
    # Auftragsakte / Dokumente
    # ---------------------------------------------------------

    def _dokumente_aktualisieren(self) -> None:
        """Lädt die Dokumente des aktuellen Auftrags neu."""
        if not self.auftrag or not hasattr(self, "dok_liste"):
            return

        self.dok_liste.clear()

        for d in dokument_service.dokumente_fuer_auftrag(
            self.auftrag.id
        ):
            item = QListWidgetItem(
                f"{d.typ_label}   |   {d.dateiname}"
            )
            item.setData(Qt.ItemDataRole.UserRole, d.id)
            item.setToolTip(d.dateiname)
            self.dok_liste.addItem(item)

        self._dok_auswahl_aktualisieren()

    def _dok_auswahl_aktualisieren(self) -> None:
        """Aktiviert Dokumentaktionen nur bei einer Auswahl."""
        if not hasattr(self, "dok_liste"):
            return

        ausgewaehlt = self.dok_liste.currentItem() is not None

        self.dok_oeffnen_btn.setEnabled(ausgewaehlt)
        self.dok_entfernen_btn.setEnabled(ausgewaehlt)

    def _auftragsordner_oeffnen(self) -> None:
        """Öffnet den Ablageordner des aktuellen Auftrags."""
        if not self.auftrag:
            return

        try:
            ordner = dokument_service.auftrag_ordner(
                self.auftrag.auftragsnummer
            )

            # Auch ein bisher noch leerer Auftragsordner soll
            # direkt über diese Schaltfläche erreichbar sein.
            ordner.mkdir(parents=True, exist_ok=True)

            if not QDesktopServices.openUrl(
                QUrl.fromLocalFile(str(ordner))
            ):
                fehler_dialog(
                    self,
                    "Ordner kann nicht geöffnet werden",
                    f"Der Auftragsordner konnte nicht geöffnet werden:\n{ordner}"
                )

        except Exception as e:
            fehler_dialog(
                self,
                "Fehler beim Öffnen des Auftragsordners",
                str(e)
            )

    def _dok_hochladen(self) -> None:
        if not self.auftrag:
            return

        pfad, _ = QFileDialog.getOpenFileName(
            self,
            "Dokument hinzufügen",
            "",
            "Alle Dateien (*);;E-Mail (*.eml *.msg);;PDF (*.pdf);;XML (*.xml)"
        )

        if not pfad:
            return

        # Gespeicherte Mails werden ohne Rückfrage als E-Mail abgelegt.
        if Path(pfad).suffix.lower() in (".eml", ".msg"):
            typ = "email"
        else:
            typen = list(DOKUMENT_LABELS.keys())
            labels = [DOKUMENT_LABELS[t] for t in typen]

            label, ok = QInputDialog.getItem(
                self, "Dokumenttyp", "Welcher Dokumenttyp?",
                labels, 0, False
            )

            if not ok:
                return

            typ = typen[labels.index(label)]

        try:
            dokument_service.dokument_hinzufuegen(
                auftrag_id=self.auftrag.id,
                auftragsnummer=self.auftrag.auftragsnummer,
                quell_datei=Path(pfad),
                typ=typ,
            )

            self._dokumente_aktualisieren()

        except Exception as e:
            fehler_dialog(
                self, "Fehler beim Hinzufügen", str(e)
            )

    def _dok_oeffnen(self, *args) -> None:
        if not hasattr(self, "dok_liste"):
            return

        item = self.dok_liste.currentItem()

        if not item:
            return

        dok_id = item.data(Qt.ItemDataRole.UserRole)

        if not dok_id:
            return

        dok = dokument_service.dokument_holen(dok_id)

        if not dok:
            return

        pfad = dokument_service.dokument_absoluter_pfad(dok)

        if not pfad.is_file():
            fehler_dialog(
                self,
                "Datei nicht gefunden",
                f"Die Datei existiert nicht mehr:\n{pfad}"
            )
            return

        QDesktopServices.openUrl(
            QUrl.fromLocalFile(str(pfad))
        )

    def _dok_entfernen(self) -> None:
        if not hasattr(self, "dok_liste"):
            return

        item = self.dok_liste.currentItem()

        if not item:
            return

        dok_id = item.data(Qt.ItemDataRole.UserRole)

        if not dok_id:
            return

        if not bestaetige(
            self,
            "Dokument entfernen",
            "Dokument wirklich entfernen?"
        ):
            return

        if dokument_service.dokument_loeschen(dok_id):
            self._dokumente_aktualisieren()