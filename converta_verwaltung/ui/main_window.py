
"""Hauptfenster der Converta-Verwaltung mit Seiten-Navigation und Übersicht."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import (
    QAction, QKeySequence, QIcon, QPixmap, QPainter, QPen, QColor,
    QPainterPath, QImage, QBitmap, QRegion,
)
from PySide6.QtWidgets import (
    QAbstractItemView, QFrame, QHBoxLayout, QLabel, QMainWindow,
    QMessageBox, QPushButton, QStackedWidget, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget, QFileDialog,
    QHeaderView, QApplication,
)

from db.models import STATUS_LABELS
from services import auftrag_service, backup_service, kunden_service, auswertung_service
from ui.auftrag_liste import AuftragListeWidget
from ui.auswertung import AuswertungWidget
from ui.kunden_liste import KundenListeWidget
from ui.theme import CONVERTA_STYLESHEET
from ui.widgets import fehler_dialog, info_dialog


class KennzahlenKarte(QFrame):
    def __init__(self, titel: str, objektname: str = ""):
        super().__init__()
        self.setObjectName("dashboardCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 13, 16, 15)
        layout.setSpacing(5)
        self.titel = QLabel(titel)
        self.titel.setObjectName("cardTitle")
        self.wert = QLabel("–")
        self.wert.setObjectName("cardValue")
        layout.addWidget(self.titel)
        layout.addWidget(self.wert)

    def set_wert(self, wert: str) -> None:
        self.wert.setText(wert)


class UebersichtWidget(QWidget):
    """Startseite mit live ermittelten Kennzahlen und den letzten Aufträgen."""

    def __init__(self, auftrag_oeffnen, neuer_auftrag, auftraege_anzeigen, parent=None):
        super().__init__(parent)
        self._auftrag_oeffnen = auftrag_oeffnen
        self._neuer_auftrag = neuer_auftrag
        self._auftraege_anzeigen = auftraege_anzeigen
        self._kunden_namen: dict[int, str] = {}
        self._auftraege = []
        self._ui_aufbauen()
        self.aktualisieren()

    def _ui_aufbauen(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(18)

        kopf = QHBoxLayout()
        titelblock = QVBoxLayout()
        titel = QLabel("Übersicht")
        titel.setObjectName("pageTitle")
        untertitel = QLabel("Ihre aktuelle Arbeitsübersicht")
        untertitel.setObjectName("pageSubtitle")
        titelblock.addWidget(titel)
        titelblock.addWidget(untertitel)
        kopf.addLayout(titelblock)
        kopf.addStretch(1)

        neu = QPushButton("＋  Neuer Auftrag")
        neu.setProperty("primary", True)
        neu.clicked.connect(self._neuer_auftrag)
        kopf.addWidget(neu, alignment=Qt.AlignmentFlag.AlignVCenter)
        root.addLayout(kopf)

        karten = QHBoxLayout()
        karten.setSpacing(12)
        self.karte_auftraege = KennzahlenKarte("Aufträge insgesamt")
        self.karte_offen = KennzahlenKarte("In Bearbeitung / offen")
        self.karte_rechnungen = KennzahlenKarte("Offene Rechnungen")
        self.karte_kunden = KennzahlenKarte("Kunden")

        for karte in (
            self.karte_auftraege,
            self.karte_offen,
            self.karte_rechnungen,
            self.karte_kunden,
        ):
            karten.addWidget(karte)

        root.addLayout(karten)

        abschnitt = QHBoxLayout()
        label = QLabel("Zuletzt eingegangene Aufträge")
        label.setStyleSheet("font-size: 12pt; font-weight: 600; color: #26364B;")
        abschnitt.addWidget(label)
        abschnitt.addStretch(1)

        alle = QPushButton("Alle Aufträge anzeigen  ›")
        alle.clicked.connect(self._auftraege_anzeigen)
        abschnitt.addWidget(alle)
        root.addLayout(abschnitt)

        self.tabelle = QTableWidget(0, 5)
        self.tabelle.setHorizontalHeaderLabels(
            ["Auftragsnummer", "Kunde", "Status", "Eingang", "Betrag"]
        )
        self.tabelle.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.tabelle.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.tabelle.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.tabelle.verticalHeader().setVisible(False)
        self.tabelle.setAlternatingRowColors(True)
        self.tabelle.setShowGrid(False)
        self.tabelle.verticalHeader().setDefaultSectionSize(39)

        header = self.tabelle.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)

        self.tabelle.doubleClicked.connect(self._zeile_oeffnen)
        self.tabelle.horizontalHeader().setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.tabelle.horizontalHeaderItem(4).setTextAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        root.addWidget(self.tabelle, 1)

        hinweis = QLabel(
            "Tipp: Mit einem Doppelklick öffnen Sie einen Auftrag direkt."
        )
        hinweis.setObjectName("pageSubtitle")
        root.addWidget(hinweis)

    def _zeile_oeffnen(self, index) -> None:
        item = self.tabelle.item(index.row(), 0)
        if item:
            auftrag_id = item.data(Qt.ItemDataRole.UserRole)
            if auftrag_id is not None:
                self._auftrag_oeffnen(int(auftrag_id))

    def aktualisieren(self) -> None:
        try:
            self._auftraege = auftrag_service.alle_auftraege()
            kunden = kunden_service.alle_kunden()
            self._kunden_namen = {k.id: k.firma for k in kunden}

            offene = sum(a.ist_offen for a in self._auftraege)
            rechnungen = auswertung_service.offene_rechnungen()

            self.karte_auftraege.set_wert(str(len(self._auftraege)))
            self.karte_offen.set_wert(str(offene))
            self.karte_rechnungen.set_wert(
                f"{rechnungen['anzahl']}  ·  "
                f"{rechnungen['summe_cent'] / 100:,.2f} €".replace(
                    ",", "X"
                ).replace(".", ",").replace("X", ".")
            )
            self.karte_kunden.set_wert(str(len(kunden)))

            letzte = self._auftraege[:8]
            self.tabelle.setRowCount(len(letzte))

            for zeile, auftrag in enumerate(letzte):
                nr = QTableWidgetItem(auftrag.auftragsnummer)
                nr.setData(Qt.ItemDataRole.UserRole, auftrag.id)
                self.tabelle.setItem(zeile, 0, nr)

                self.tabelle.setItem(
                    zeile,
                    1,
                    QTableWidgetItem(
                        self._kunden_namen.get(
                            auftrag.kunde_id,
                            f"Kunde #{auftrag.kunde_id}",
                        )
                    ),
                )

                self.tabelle.setItem(
                    zeile,
                    2,
                    QTableWidgetItem(
                        STATUS_LABELS.get(auftrag.status, auftrag.status)
                    ),
                )

                datum = auftrag.eingang_am or "–"
                if len(datum) == 10:
                    datum = f"{datum[8:10]}.{datum[5:7]}.{datum[:4]}"

                self.tabelle.setItem(
                    zeile, 3, QTableWidgetItem(datum)
                )

                betrag = QTableWidgetItem(auftrag.preis_formatiert)
                betrag.setTextAlignment(
                    Qt.AlignmentFlag.AlignRight
                    | Qt.AlignmentFlag.AlignVCenter
                )
                self.tabelle.setItem(zeile, 4, betrag)

        except Exception as exc:
            self.karte_auftraege.set_wert("–")
            self.karte_offen.set_wert("–")
            self.karte_rechnungen.set_wert("–")
            self.karte_kunden.set_wert("–")
            self.tabelle.setRowCount(0)
            self.tabelle.setToolTip(
                f"Die Übersicht konnte nicht geladen werden: {exc}"
            )


def _converta_logo() -> QLabel:
    """Logo für die Seitenleiste; ohne Bilddatei erscheint der Schriftzug."""
    label = QLabel()
    label.setObjectName("brandName")

    bild = QImage(str(Path(__file__).resolve().parent / "assets" / "converta.png"))
    if bild.isNull():
        label.setText("Converta")
        return label

    # Transparenten Rand abschneiden, damit das Logo die Breite ausnutzt.
    maske = QRegion(QBitmap.fromImage(bild.createAlphaMask()))
    bild = bild.copy(maske.boundingRect())

    faktor = QApplication.primaryScreen().devicePixelRatio()
    bild = bild.scaledToWidth(
        round(200 * faktor), Qt.TransformationMode.SmoothTransformation
    )
    bild.setDevicePixelRatio(faktor)
    label.setPixmap(QPixmap.fromImage(bild))
    label.setAccessibleName("Converta")
    return label


def _converta_nav_icon(name: str) -> QIcon:
    """Zeichnet plattformunabhängige, kontrastreiche Navigationsicons."""
    size = 40
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    pen = QPen(QColor("#E2E8F0"), 2.4)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    if name == "uebersicht":
        painter.drawRoundedRect(7, 7, 26, 26, 4, 4)
        painter.drawLine(7, 15, 33, 15)
        painter.drawLine(15, 15, 15, 33)
        painter.drawLine(15, 23, 33, 23)

    elif name == "auftraege":
        painter.drawRoundedRect(9, 5, 22, 30, 3, 3)
        painter.drawLine(14, 14, 26, 14)
        painter.drawLine(14, 21, 26, 21)
        painter.drawLine(14, 28, 23, 28)

    elif name == "kunden":
        painter.drawEllipse(14, 6, 12, 12)
        path = QPainterPath()
        path.moveTo(6, 34)
        path.cubicTo(7, 24, 13, 21, 20, 21)
        path.cubicTo(27, 21, 33, 24, 34, 34)
        painter.drawPath(path)

    elif name == "auswertung":
        painter.drawLine(7, 34, 34, 34)
        painter.drawLine(9, 32, 9, 23)
        painter.drawLine(17, 32, 17, 16)
        painter.drawLine(25, 32, 25, 9)
        painter.drawLine(33, 32, 33, 5)

    painter.end()
    return QIcon(pixmap)


class Hauptfenster(QMainWindow):
    """Hauptfenster mit dauerhafter Navigation und zentralem Arbeitsbereich."""

    def __init__(self):
        super().__init__()

        self.setWindowTitle("Converta – Verwaltung")
        self.resize(1380, 880)
        self.setMinimumSize(1080, 700)
        self.setStyleSheet(CONVERTA_STYLESHEET)

        self._seiten = {}
        self._nav_buttons = {}

        self._oberflaeche_aufbauen()
        self._aktionen_aufbauen()
        self._menue_aufbauen()

        self.statusBar().showMessage("Bereit")
        self._seite_anzeigen("uebersicht")

    def _oberflaeche_aufbauen(self) -> None:
        zentral = QWidget()
        layout = QHBoxLayout(zentral)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.sidebar = QFrame()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(252)

        nav = QVBoxLayout(self.sidebar)
        nav.setContentsMargins(17, 25, 17, 20)
        nav.setSpacing(9)

        marke = _converta_logo()

        claim = QLabel("VERWALTUNG")
        claim.setObjectName("brandCaption")

        nav.addWidget(marke)
        nav.addWidget(claim)
        nav.addSpacing(31)

        bereich = QLabel("ARBEITSBEREICH")
        bereich.setStyleSheet(
            "color:#8794A6; font-size:9pt; letter-spacing:1px; "
            "padding:0 10px 5px;"
        )
        nav.addWidget(bereich)

        for key, text in (
            ("uebersicht", "Übersicht"),
            ("auftraege", "Aufträge"),
            ("kunden", "Kunden"),
            ("auswertung", "Auswertung"),
        ):
            button = QPushButton(text)
            button.setObjectName("navButton")
            button.setIcon(_converta_nav_icon(key))
            button.setIconSize(QSize(34, 34))
            button.setMinimumHeight(62)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setCheckable(True)
            button.clicked.connect(
                lambda checked=False, k=key: self._seite_anzeigen(k)
            )

            nav.addWidget(button)
            self._nav_buttons[key] = button

        nav.addStretch(1)

        fuss = QLabel("CONVERTA  ·  VERSION 1.4")
        fuss.setStyleSheet(
            "color:#8794A6; font-size:9pt; padding:7px 8px;"
        )
        nav.addWidget(fuss)

        self.stack = QStackedWidget()

        self.auftrag_tab = AuftragListeWidget()
        self.auftrag_tab.auftrag_geoeffnet.connect(
            self._auftrag_oeffnen
        )

        self.kunden_tab = KundenListeWidget()
        self.auswertung_tab = AuswertungWidget()

        self.uebersicht = UebersichtWidget(
            self._auftrag_oeffnen,
            self._neuen_auftrag_anlegen,
            lambda: self._seite_anzeigen("auftraege"),
        )

        self._seiten = {
            "uebersicht": self.uebersicht,
            "auftraege": self.auftrag_tab,
            "kunden": self.kunden_tab,
            "auswertung": self.auswertung_tab,
        }

        for widget in self._seiten.values():
            self.stack.addWidget(widget)

        layout.addWidget(self.sidebar)
        layout.addWidget(self.stack, 1)
        self.setCentralWidget(zentral)

    def _aktionen_aufbauen(self) -> None:
        self.act_neuer_auftrag = QAction("＋  Neuer Auftrag", self)
        self.act_neuer_auftrag.setShortcut(
            QKeySequence.StandardKey.New
        )
        self.act_neuer_auftrag.triggered.connect(
            self._neuen_auftrag_anlegen
        )
        self.act_neuer_kunde = QAction("＋  Neuer Kunde", self)
        self.act_neuer_kunde.triggered.connect(
            self.kunden_tab._neuer_kunde
        )
        self.act_aktualisieren = QAction("Aktualisieren", self)
        self.act_aktualisieren.setShortcut(
            QKeySequence.StandardKey.Refresh
        )
        self.act_aktualisieren.triggered.connect(
            self._alles_aktualisieren
        )

    def _menue_aufbauen(self) -> None:
        menue = self.menuBar()

        datei = menue.addMenu("Datei")
        datei.addAction(self.act_neuer_auftrag)
        datei.addAction(self.act_neuer_kunde)
        datei.addSeparator()

        backup = QAction("Backup erstellen…", self)
        backup.setShortcut(QKeySequence("Ctrl+B"))
        backup.triggered.connect(self._backup_erstellen)
        datei.addAction(backup)

        datei.addSeparator()

        beenden = QAction("Beenden", self)
        beenden.setShortcut(QKeySequence.StandardKey.Quit)
        beenden.triggered.connect(self.close)
        datei.addAction(beenden)

        ansicht = menue.addMenu("Ansicht")
        ansicht.addAction(self.act_aktualisieren)

        hilfe = menue.addMenu("Hilfe")
        ueber = QAction("Über Converta…", self)
        ueber.triggered.connect(self._ueber)
        hilfe.addAction(ueber)

    def _seite_anzeigen(self, key: str) -> None:
        widget = self._seiten[key]
        self.stack.setCurrentWidget(widget)

        for name, button in self._nav_buttons.items():
            button.setChecked(name == key)

        if hasattr(widget, "aktualisieren"):
            widget.aktualisieren()

        self.statusBar().showMessage({
            "uebersicht": "Arbeitsübersicht",
            "auftraege": "Auftragsverwaltung",
            "kunden": "Kundenverwaltung",
            "auswertung": "Auswertungen",
        }[key])

    def _alles_aktualisieren(self) -> None:
        for widget in self._seiten.values():
            if hasattr(widget, "aktualisieren"):
                widget.aktualisieren()

        self.statusBar().showMessage(
            "Daten wurden aktualisiert", 3000
        )

    def _neuen_auftrag_anlegen(self) -> None:
        """Öffnet die Neuanlage und aktualisiert nach dem Schließen alle Ansichten."""
        self.auftrag_tab._neuer_auftrag()
        self._alles_aktualisieren()

    def _auftrag_oeffnen(self, auftrag_id: int) -> None:
        """Öffnet einen bestehenden Auftrag und aktualisiert nach dem Speichern."""
        from ui.auftrag_detail import AuftragDetailDialog

        dialog = AuftragDetailDialog(
            self,
            auftrag_id=auftrag_id,
        )
        dialog.exec()

        if getattr(dialog, "auftrag_gespeichert", False):
            self._alles_aktualisieren()

    def _backup_erstellen(self) -> None:
        vorschlag = backup_service.backup_vorschlag()

        pfad, _ = QFileDialog.getSaveFileName(
            self,
            "Backup speichern",
            str(vorschlag),
            "ZIP-Dateien (*.zip)",
        )

        if not pfad:
            return

        try:
            ziel = backup_service.backup_erstellen(Path(pfad))
            info_dialog(
                self,
                "Backup erstellt",
                f"Backup gespeichert:\n{ziel}",
            )
        except Exception as exc:
            fehler_dialog(
                self,
                "Fehler beim Backup",
                str(exc),
            )

    def _ueber(self) -> None:
        QMessageBox.about(
            self,
            "Über Converta Verwaltung",
            "Converta – Auftragsverwaltung\n\n"
            "Version 1.1\n"
            "Kunden- und Auftragsverwaltung für XML-Konvertierungen.\n\n"
            "© 2026 Converta",
        )
