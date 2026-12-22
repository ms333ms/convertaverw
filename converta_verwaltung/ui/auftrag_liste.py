
"""
Auftragsliste: Tabellenansicht mit Filter, Suche, Sortierung, Verzug-Markierung.

Spalten: Nr., Kunde, Status, Betrag, Eingang, Versand, Hinweis
"""

from __future__ import annotations

import datetime as _dt

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QMenu, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from db.models import STATUS_LABELS, alle_status_tuple
from services import auftrag_service, dokument_service, kunden_service
from ui.widgets import (
    ConvertaComboBox,
    StatusBadge,
    VerzugBadge,
    bestaetige,
    fehler_dialog,
    formatier_datum,
)


class _SortItem(QTableWidgetItem):
    """QTableWidgetItem mit numerischem bzw. ISO-Datum-Sortierschlüssel."""

    def __init__(self, text: str, sort_key):
        super().__init__(text)
        self._sort_key = sort_key

    def __lt__(self, other: QTableWidgetItem) -> bool:
        if isinstance(other, _SortItem):
            if self._sort_key is None:
                return False
            if other._sort_key is None:
                return True
            return self._sort_key < other._sort_key
        return super().__lt__(other)


def _tage_seit(iso_wert: str | None) -> int | None:
    if not iso_wert:
        return None
    try:
        d = _dt.date.fromisoformat(str(iso_wert)[:10])
        return max(0, (_dt.date.today() - d).days)
    except (ValueError, TypeError):
        return None


class AuftragListeWidget(QWidget):
    """Tabellenansicht aller Aufträge."""

    auftrag_geoeffnet = Signal(int)
    auftrag_angelegt = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._kunden_cache: dict[int, str] = {}
        self._auftraege: list = []
        self._auftraege_by_id: dict[int, object] = {}
        self._verzug_gruende: dict[int, str] = {}
        self._build_ui()
        self.aktualisieren()

    def _build_ui(self) -> None:
        v = QVBoxLayout(self)
        v.setContentsMargins(12, 12, 12, 12)
        v.setSpacing(10)

        titel = QLabel("Aufträge")
        titel.setObjectName("pageTitle")
        v.addWidget(titel)

        filter_h = QHBoxLayout()
        filter_h.setSpacing(8)

        filter_h.addWidget(QLabel("Status:"))
        self.status_filter = ConvertaComboBox()
        self.status_filter.addItem("Alle", "")
        for s in alle_status_tuple():
            self.status_filter.addItem(STATUS_LABELS[s], s)
        self.status_filter.currentIndexChanged.connect(self.aktualisieren)
        filter_h.addWidget(self.status_filter)

        filter_h.addSpacing(12)
        filter_h.addWidget(QLabel("Suche:"))
        self.suche_edit = QLineEdit()
        self.suche_edit.setPlaceholderText(
            "Nummer, Kunde oder Notiz…")
        self.suche_edit.setMinimumWidth(180)
        self.suche_edit.textChanged.connect(self.aktualisieren)
        filter_h.addWidget(self.suche_edit, 1)

        self.nur_offene_cb = QPushButton("Nur offene")
        self.nur_offene_cb.setCheckable(True)
        self.nur_offene_cb.toggled.connect(self.aktualisieren)
        filter_h.addWidget(self.nur_offene_cb)

        self.nur_verzug_cb = QPushButton("Nur Verzug")
        self.nur_verzug_cb.setCheckable(True)
        self.nur_verzug_cb.toggled.connect(self.aktualisieren)
        filter_h.addWidget(self.nur_verzug_cb)

        self.neu_btn = QPushButton("+ Neuer Auftrag")
        self.neu_btn.clicked.connect(self._neuer_auftrag)
        filter_h.addWidget(self.neu_btn)

        v.addLayout(filter_h)

        self.tabelle = QTableWidget(0, 7)
        self.tabelle.setHorizontalHeaderLabels(
            ["Nr.", "Kunde", "Status", "Betrag", "Eingang", "Versand", "Hinweis"]
        )
        self.tabelle.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabelle.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection)
        self.tabelle.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabelle.verticalHeader().setVisible(False)
        self.tabelle.verticalHeader().setDefaultSectionSize(50)
        self.tabelle.verticalHeader().setMinimumSectionSize(50)
        self.tabelle.setAlternatingRowColors(True)
        self.tabelle.setSortingEnabled(True)
        self.tabelle.doubleClicked.connect(self._oeffne_auswahl)

        enter_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Return), self.tabelle)
        enter_shortcut.setContext(Qt.ShortcutContext.WidgetShortcut)
        enter_shortcut.activated.connect(self._oeffne_auswahl)

        self.tabelle.setContextMenuPolicy(
            Qt.ContextMenuPolicy.CustomContextMenu)
        self.tabelle.customContextMenuRequested.connect(self._kontextmenue)

        header = self.tabelle.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)


        # Status-Spalte mit fester Breite, damit kein Badge abgeschnitten wird.
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.tabelle.setColumnWidth(2, 140)
        header.setMinimumSectionSize(70)
        
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.Fixed)
        self.tabelle.setColumnWidth(6, 80)

        self.tabelle.horizontalHeader().setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.tabelle.horizontalHeaderItem(3).setTextAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        v.addWidget(self.tabelle, 1)

        self.status_label = QLabel("")
        v.addWidget(self.status_label)

    def aktualisieren(self) -> None:
        # Verzugsgründe ermitteln (für Markierung, Tooltip und Filter)
        self._verzug_gruende = {}
        try:
            for a in auftrag_service.auftraege_mit_zahlungsverzug(tage=14):
                tage = _tage_seit(a.versendet_am)
                grund = (
                    f"Zahlungsverzug seit {tage} Tagen"
                    if tage is not None
                    else "Zahlungsverzug (>14 Tage)"
                )
                self._verzug_gruende[a.id] = grund

            for a in auftrag_service.auftraege_ohne_bewegung(tage=7):
                if a.id not in self._verzug_gruende:
                    ereignisse = auftrag_service.ereignisse_fuer_auftrag(a.id)
                    letztes = (
                        ereignisse[-1].zeitpunkt
                        if ereignisse else a.eingang_am
                    )
                    tage = _tage_seit(letztes)
                    grund = (
                        f"Keine Bewegung seit {tage} Tagen"
                        if tage is not None
                        else "Keine Bewegung (>7 Tage)"
                    )
                    self._verzug_gruende[a.id] = grund
        except Exception:
            pass

        suchbegriff = self.suche_edit.text().strip()
        if suchbegriff:
            auftraege = auftrag_service.auftrag_suchen(suchbegriff)
        else:
            auftraege = auftrag_service.alle_auftraege()

        # Alle aktiven Filter konsistent als UND-Verknüpfung anwenden
        status = self.status_filter.currentData() or ""
        if status:
            auftraege = [a for a in auftraege if a.status == status]

        if self.nur_offene_cb.isChecked():
            auftraege = [a for a in auftraege if a.ist_offen]

        if self.nur_verzug_cb.isChecked():
            auftraege = [
                a for a in auftraege if a.id in self._verzug_gruende
            ]

        self._auftraege = auftraege
        self._auftraege_by_id = {a.id: a for a in auftraege}

        self._kunden_cache.clear()
        for k in kunden_service.alle_kunden():
            self._kunden_cache[k.id] = k.firma

        self._tabelle_fuellen()

    def _tabelle_fuellen(self) -> None:
        sorting = self.tabelle.isSortingEnabled()
        self.tabelle.setSortingEnabled(False)
        self.tabelle.setRowCount(len(self._auftraege))

        for i, a in enumerate(self._auftraege):
            self.tabelle.setRowHeight(i, 50)

            kunde_name = self._kunden_cache.get(
                a.kunde_id, f"#{a.kunde_id}"
            )

            nr_item = QTableWidgetItem(a.auftragsnummer)
            nr_item.setData(Qt.ItemDataRole.UserRole, a.id)

            kunde_item = QTableWidgetItem(kunde_name)

            # Status ohne zusätzlichen sichtbaren Hintergrund.
            status_widget = QWidget()
            status_widget.setStyleSheet(
                "background: transparent; border: none;"
            )
            status_h = QHBoxLayout(status_widget)
            status_h.setContentsMargins(0, 0, 0, 0)
            status_h.setSpacing(0)
            status_h.addWidget(
                StatusBadge(a.status),
                0,
                Qt.AlignmentFlag.AlignCenter,
            )

            betrag_item = _SortItem(
                a.preis_formatiert,
                a.preis_cent if a.preis_cent is not None else -1,
            )
            betrag_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )

            eingang_item = _SortItem(
                formatier_datum(a.eingang_am), a.eingang_am or ""
            )
            versand_item = _SortItem(
                formatier_datum(a.versendet_am), a.versendet_am or ""
            )

            # Hinweis ebenfalls ohne zusätzlichen sichtbaren Hintergrund.
            hinweis_widget = QWidget()
            hinweis_widget.setStyleSheet(
                "background: transparent; border: none;"
            )
            hinweis_h = QHBoxLayout(hinweis_widget)
            hinweis_h.setContentsMargins(0, 0, 0, 0)
            hinweis_h.setSpacing(0)

            if a.id in self._verzug_gruende:
                tooltip = self._verzug_gruende[a.id]
                hinweis_h.addWidget(
                    VerzugBadge("!", tooltip=tooltip),
                    0,
                    Qt.AlignmentFlag.AlignCenter,
                )

            self.tabelle.setItem(i, 0, nr_item)
            self.tabelle.setItem(i, 1, kunde_item)
            self.tabelle.setCellWidget(i, 2, status_widget)
            self.tabelle.setItem(i, 3, betrag_item)
            self.tabelle.setItem(i, 4, eingang_item)
            self.tabelle.setItem(i, 5, versand_item)
            self.tabelle.setCellWidget(i, 6, hinweis_widget)

        self.tabelle.setSortingEnabled(sorting)

        anzahl = len(self._auftraege)
        einheit = "Auftrag" if anzahl == 1 else "Aufträge"
        self.status_label.setText(f"{anzahl} {einheit} angezeigt")

    def _ausgewaehlter_auftrag(self, row: int | None = None):
        if row is None:
            row = self.tabelle.currentRow()

        if row < 0:
            return None

        item = self.tabelle.item(row, 0)
        if not item:
            return None

        auftrag_id = item.data(Qt.ItemDataRole.UserRole)
        return self._auftraege_by_id.get(auftrag_id)

    def _oeffne_auswahl(self, index=None) -> None:
        row = (
            index.row()
            if index is not None and hasattr(index, "row")
            else None
        )
        a = self._ausgewaehlter_auftrag(row)
        if not a:
            return

        self.auftrag_geoeffnet.emit(a.id)

    def _neuer_auftrag(self) -> None:
        from ui.auftrag_detail import AuftragDetailDialog

        dialog = AuftragDetailDialog(self, auftrag_id=None)
        dialog.exec()

        # Das Dialogfenster kann nach dem Speichern offen bleiben.
        # Erst nach dem tatsächlichen Schließen wird die Liste aktualisiert.
        if getattr(dialog, "auftrag_gespeichert", False):
            self.aktualisieren()

            if dialog.neue_auftrag_id:
                self.auftrag_angelegt.emit(dialog.neue_auftrag_id)

    def _kontextmenue(self, pos) -> None:
        # Kontextmenü auf der tatsächlich angeklickten Zeile öffnen.
        angeklickte_zeile = self.tabelle.rowAt(pos.y())
        if angeklickte_zeile >= 0:
            self.tabelle.selectRow(angeklickte_zeile)

        a = self._ausgewaehlter_auftrag(angeklickte_zeile)
        if not a:
            return

        menu = QMenu(self)

        oeffnen = QAction("Öffnen", self)
        oeffnen.triggered.connect(
            lambda: self.auftrag_geoeffnet.emit(a.id)
        )
        menu.addAction(oeffnen)

        menu.addSeparator()

        loeschen = QAction("Löschen", self)
        loeschen.triggered.connect(self._loeschen)
        menu.addAction(loeschen)

        menu.exec(self.tabelle.viewport().mapToGlobal(pos))

    def _loeschen(self) -> None:
        a = self._ausgewaehlter_auftrag()
        if not a:
            return

        if not bestaetige(
            self,
            "Auftrag löschen",
            f"Auftrag {a.auftragsnummer} wirklich löschen?\n\n"
            f"Dokumente und Ereignisse werden ebenfalls entfernt.",
        ):
            return

        if auftrag_service.auftrag_loeschen(a.id):
            try:
                dokument_service.auftrag_ordner_loeschen(a.auftragsnummer)
            except OSError as e:
                fehler_dialog(
                    self,
                    "Hinweis zu Dokumenten",
                    f"Der Auftrag wurde gelöscht, aber der Dokumentenordner "
                    f"konnte nicht entfernt werden:\n{e}",
                )

            self.aktualisieren()
