
"""
Auswertungs-Tab: Kennzahlen und Übersichten mit Jahresauswahl.
"""

from __future__ import annotations

import datetime as _dt

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QGroupBox, QHBoxLayout, QLabel, QProgressBar,
    QHeaderView, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from ui.widgets import ConvertaComboBox

from db.models import STATUS_LABELS, alle_status_tuple
from services import auswertung_service, preis_service


class AuswertungWidget(QWidget):
    """Tab mit Kennzahlen und einfachen Auswertungen."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()
        self.aktualisieren()

    def _build_ui(self) -> None:
        v = QVBoxLayout(self)
        v.setContentsMargins(16, 16, 16, 16)
        v.setSpacing(10)

        # -------------------------------------------------
        # Jahresauswahl
        # -------------------------------------------------
        titel = QLabel("Auswertung")
        titel.setObjectName("pageTitle")
        v.addWidget(titel)

        filter_h = QHBoxLayout()
        filter_h.setSpacing(10)

        jahres_label = QLabel("Geschäftsjahr:")
        filter_h.addWidget(jahres_label)

        self.jahr_combo = ConvertaComboBox()
        self.jahr_combo.setMinimumWidth(110)
        self.jahr_combo.currentIndexChanged.connect(
            self._umsatz_aktualisieren
        )
        filter_h.addWidget(self.jahr_combo)

        filter_h.addStretch(1)
        v.addLayout(filter_h)

        # -------------------------------------------------
        # Kennzahlen-Kacheln
        # -------------------------------------------------
        kacheln_h = QHBoxLayout()
        kacheln_h.setSpacing(14)

        self.offene_anzahl = self._kachel(
            "Offene Rechnungen", "0"
        )
        self.offene_summe = self._kachel(
            "Offener Betrag", "0,00 €"
        )
        self.jahresumsatz = self._kachel(
            f"Jahresumsatz {_dt.date.today().year}",
            preis_service.formatiere_preis_cent(0),
        )
        self.auftraege_gesamt = self._kachel(
            "Aufträge gesamt", "0"
        )

        for kachel in (
            self.offene_anzahl,
            self.offene_summe,
            self.jahresumsatz,
            self.auftraege_gesamt,
        ):
            kacheln_h.addWidget(kachel, 1)

        v.addLayout(kacheln_h)

        # -------------------------------------------------
        # Status-Übersicht
        # -------------------------------------------------
        status_box = QGroupBox("Aufträge pro Status")
        status_v = QVBoxLayout(status_box)
        status_v.setContentsMargins(12, 16, 12, 12)
        status_v.setSpacing(8)

        self.status_tabelle = QTableWidget(
            len(alle_status_tuple()), 3
        )
        self.status_tabelle.setHorizontalHeaderLabels(
            ["Status", "Anzahl", "Verteilung"]
        )

        self._tabelle_einrichten(self.status_tabelle)

        header = self.status_tabelle.horizontalHeader()
        header.setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        header.setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch
        )

        # Höhe so wählen, dass alle Status ohne Scrollen sichtbar sind.
        zeilen = self.status_tabelle.verticalHeader()
        zeilen.setMinimumSectionSize(30)
        zeilen.setDefaultSectionSize(30)
        self.status_tabelle.setFixedHeight(
            header.sizeHint().height() + 30 * len(alle_status_tuple()) + 6
        )
        self.status_tabelle.horizontalHeader().setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.status_tabelle.horizontalHeaderItem(1).setTextAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        status_v.addWidget(self.status_tabelle)
        v.addWidget(status_box)

        # -------------------------------------------------
        # Top-Kunden
        # -------------------------------------------------
        top_box = QGroupBox(
            "Top-Kunden (ohne Stornierungen)"
        )
        top_v = QVBoxLayout(top_box)
        top_v.setContentsMargins(12, 16, 12, 12)
        top_v.setSpacing(8)

        self.top_tabelle = QTableWidget(0, 3)
        self.top_tabelle.setHorizontalHeaderLabels(
            ["Firma", "Aufträge", "Umsatz"]
        )

        self._tabelle_einrichten(self.top_tabelle)

        header = self.top_tabelle.horizontalHeader()
        header.setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        header.setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents
        )

        self.top_tabelle.horizontalHeader().setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.top_tabelle.horizontalHeaderItem(1).setTextAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.top_tabelle.horizontalHeaderItem(2).setTextAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        top_v.addWidget(self.top_tabelle)
        v.addWidget(top_box, 1)

    # -----------------------------------------------------
    # Gestaltung der Kennzahlen-Kacheln
    # -----------------------------------------------------
    def _kachel(self, titel: str, wert: str) -> QGroupBox:
        box = QGroupBox(titel)
        box.setMinimumHeight(90)

        h = QHBoxLayout(box)
        h.setContentsMargins(12, 14, 12, 12)

        label = QLabel(wert)
        label.setObjectName("cardValue")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setMinimumHeight(40)

        h.addWidget(label)

        box._wert_label = label
        return box

    # -----------------------------------------------------
    # Einheitliche Tabellengestaltung
    # -----------------------------------------------------
    def _tabelle_einrichten(
        self, tabelle: QTableWidget
    ) -> None:
        tabelle.setAlternatingRowColors(True)
        tabelle.setShowGrid(False)
        tabelle.setWordWrap(False)

        tabelle.verticalHeader().setVisible(False)
        tabelle.verticalHeader().setDefaultSectionSize(38)

        tabelle.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        tabelle.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        tabelle.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection
        )

        tabelle.setFocusPolicy(
            Qt.FocusPolicy.NoFocus
        )

        tabelle.setMinimumHeight(90)

    # -----------------------------------------------------
    # Jahresauswahl
    # -----------------------------------------------------
    def _statushoehe_anpassen(self) -> None:
        """Alle Status ohne Scrollen zeigen, unabhängig von der Zeilenhöhe."""
        tabelle = self.status_tabelle
        tabelle.ensurePolished()
        tabelle.setFixedHeight(
            tabelle.horizontalHeader().sizeHint().height()
            + tabelle.verticalHeader().length()
            + 2 * tabelle.frameWidth() + 2
        )

    def showEvent(self, ereignis) -> None:
        super().showEvent(ereignis)
        self._statushoehe_anpassen()

    def _jahre_befuellen(self) -> int:
        bisheriges = self.jahr_combo.currentData()
        jahre = auswertung_service.verfuegbare_jahre()

        self.jahr_combo.blockSignals(True)
        self.jahr_combo.clear()

        for jahr in jahre:
            self.jahr_combo.addItem(str(jahr), jahr)

        ziel = (
            bisheriges
            if bisheriges in jahre
            else _dt.date.today().year
        )

        idx = self.jahr_combo.findData(ziel)

        self.jahr_combo.setCurrentIndex(
            idx if idx >= 0 else 0
        )

        self.jahr_combo.blockSignals(False)

        return (
            self.jahr_combo.currentData()
            or _dt.date.today().year
        )

    # -----------------------------------------------------
    # Umsatz aktualisieren
    # -----------------------------------------------------
    def _umsatz_aktualisieren(self) -> None:
        jahr = (
            self.jahr_combo.currentData()
            or _dt.date.today().year
        )

        self.jahresumsatz.setTitle(
            f"Jahresumsatz {jahr}"
        )

        self.jahresumsatz._wert_label.setText(
            preis_service.formatiere_preis_cent(
                auswertung_service.jahresumsatz(jahr)
            )
        )

    # -----------------------------------------------------
    # Gesamte Auswertung aktualisieren
    # -----------------------------------------------------
    def aktualisieren(self) -> None:
        self._jahre_befuellen()

        # Kennzahlen
        offen = auswertung_service.offene_rechnungen()

        self.offene_anzahl._wert_label.setText(
            str(offen["anzahl"])
        )

        self.offene_summe._wert_label.setText(
            preis_service.formatiere_preis_cent(
                offen["summe_cent"]
            )
        )

        self._umsatz_aktualisieren()
        self._statushoehe_anpassen()

        pro_status = (
            auswertung_service.auftraege_pro_status()
        )

        gesamt = sum(pro_status.values())

        self.auftraege_gesamt._wert_label.setText(
            str(gesamt)
        )

        # Status-Tabelle einschließlich Balkenanzeige
        status_liste = alle_status_tuple()

        self.status_tabelle.setRowCount(
            len(status_liste)
        )

        for i, status in enumerate(status_liste):
            anzahl = pro_status.get(status, 0)

            status_item = QTableWidgetItem(
                STATUS_LABELS[status]
            )
            anzahl_item = QTableWidgetItem(
                str(anzahl)
            )

            anzahl_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight
                | Qt.AlignmentFlag.AlignVCenter
            )

            self.status_tabelle.setItem(
                i, 0, status_item
            )
            self.status_tabelle.setItem(
                i, 1, anzahl_item
            )

            balken = QProgressBar()
            balken.setTextVisible(False)
            balken.setRange(0, max(gesamt, 1))
            balken.setValue(anzahl)
            balken.setFixedHeight(10)
            balken.setMaximumWidth(260)
            balken.setAccessibleName(
                f"{STATUS_LABELS[status]}: "
                f"{anzahl} von {gesamt} Aufträgen"
            )

            balken.setStyleSheet("""
                QProgressBar {
                    background-color: #E9EDF2;
                    border: none;
                    border-radius: 5px;
                }

                QProgressBar::chunk {
                    background-color: #B7A078;
                    border-radius: 5px;
                }
            """)

            balken_container = QWidget()
            balken_layout = QHBoxLayout(
                balken_container
            )
            balken_layout.setContentsMargins(
                8, 0, 8, 0
            )
            balken_layout.addWidget(balken)

            self.status_tabelle.setCellWidget(
                i, 2, balken_container
            )

        # Top-Kunden
        top = auswertung_service.top_kunden(10)

        self.top_tabelle.setRowCount(len(top))

        for i, k in enumerate(top):
            firma_item = QTableWidgetItem(
                k["firma"]
            )

            anzahl_item = QTableWidgetItem(
                str(k["anzahl"])
            )
            anzahl_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight
                | Qt.AlignmentFlag.AlignVCenter
            )

            umsatz_item = QTableWidgetItem(
                preis_service.formatiere_preis_cent(
                    k["summe_cent"]
                )
            )
            umsatz_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight
                | Qt.AlignmentFlag.AlignVCenter
            )

            self.top_tabelle.setItem(
                i, 0, firma_item
            )
            self.top_tabelle.setItem(
                i, 1, anzahl_item
            )
            self.top_tabelle.setItem(
                i, 2, umsatz_item
            )
