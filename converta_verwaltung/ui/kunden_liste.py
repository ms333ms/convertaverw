"""
Kundenliste: Tabellenansicht mit Anlegen, Bearbeiten, Löschen, Sortierung.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QMenu, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
    QWidget,
)

from services import kunden_service
from ui.widgets import bestaetige, fehler_dialog


class KundenListeWidget(QWidget):
    """Tabellenansicht aller Kunden."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._kunden = []
        self._kunden_by_id: dict[int, object] = {}
        self._build_ui()
        self.aktualisieren()

    def _build_ui(self) -> None:
        v = QVBoxLayout(self)
        v.setContentsMargins(12, 12, 12, 12)
        v.setSpacing(10)

        titel = QLabel("Kunden")
        titel.setObjectName("pageTitle")
        v.addWidget(titel)

        filter_h = QHBoxLayout()
        filter_h.addWidget(QLabel("Suche:"))
        self.suche_edit = QLineEdit()
        self.suche_edit.setPlaceholderText(
            "Firma, Ansprechpartner oder E-Mail…")
        self.suche_edit.textChanged.connect(self.aktualisieren)
        filter_h.addWidget(self.suche_edit, 1)

        self.neu_btn = QPushButton("+ Neuer Kunde")
        self.neu_btn.clicked.connect(self._neuer_kunde)
        filter_h.addWidget(self.neu_btn)
        v.addLayout(filter_h)

        self.tabelle = QTableWidget(0, 4)
        self.tabelle.setHorizontalHeaderLabels(
            ["Firma", "Ansprechpartner", "E-Mail", "Ort"])
        self.tabelle.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabelle.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection)
        self.tabelle.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabelle.verticalHeader().setVisible(False)
        self.tabelle.setAlternatingRowColors(True)
        self.tabelle.setSortingEnabled(True)
        self.tabelle.doubleClicked.connect(self._bearbeiten)

        enter_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Return), self.tabelle)
        enter_shortcut.setContext(Qt.ShortcutContext.WidgetShortcut)
        enter_shortcut.activated.connect(self._bearbeiten)

        self.tabelle.setContextMenuPolicy(
            Qt.ContextMenuPolicy.CustomContextMenu)
        self.tabelle.customContextMenuRequested.connect(self._kontextmenue)

        header = self.tabelle.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)

        self.tabelle.horizontalHeader().setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        v.addWidget(self.tabelle, 1)

        self.status_label = QLabel("")
        v.addWidget(self.status_label)

    def aktualisieren(self) -> None:
        suchbegriff = self.suche_edit.text().strip()
        if suchbegriff:
            self._kunden = kunden_service.kunden_suchen(suchbegriff)
        else:
            self._kunden = kunden_service.alle_kunden()
        self._kunden_by_id = {k.id: k for k in self._kunden}

        sorting = self.tabelle.isSortingEnabled()
        self.tabelle.setSortingEnabled(False)
        self.tabelle.setRowCount(len(self._kunden))
        for i, k in enumerate(self._kunden):
            firma_item = QTableWidgetItem(k.firma)
            firma_item.setData(Qt.ItemDataRole.UserRole, k.id)
            self.tabelle.setItem(i, 0, firma_item)
            self.tabelle.setItem(i, 1, QTableWidgetItem(k.ansprechpartner))
            self.tabelle.setItem(i, 2, QTableWidgetItem(k.email))
            self.tabelle.setItem(i, 3, QTableWidgetItem(k.ort))
        self.tabelle.setSortingEnabled(sorting)

        anzahl = len(self._kunden)
        einheit = "Kunde" if anzahl == 1 else "Kunden"
        self.status_label.setText(f"{anzahl} {einheit} angezeigt")

    def _ausgewaehlter_kunde(self, row: int | None = None):
        if row is None:
            row = self.tabelle.currentRow()
        if row < 0:
            return None
        item = self.tabelle.item(row, 0)
        if not item:
            return None
        kunde_id = item.data(Qt.ItemDataRole.UserRole)
        return self._kunden_by_id.get(kunde_id)

    def _neuer_kunde(self) -> None:
        from ui.kunden_detail import KundenDetailDialog
        dialog = KundenDetailDialog(self, kunde_id=None)
        if dialog.exec():
            self.aktualisieren()

    def _bearbeiten(self, index=None) -> None:
        row = index.row() if index is not None and hasattr(index, "row") else None
        k = self._ausgewaehlter_kunde(row)
        if not k:
            return
        from ui.kunden_detail import KundenDetailDialog
        dialog = KundenDetailDialog(self, kunde_id=k.id)
        if dialog.exec():
            self.aktualisieren()

    def _kontextmenue(self, pos) -> None:
        k = self._ausgewaehlter_kunde()
        if not k:
            return
        menu = QMenu(self)

        bearbeiten = QAction("Bearbeiten", self)
        bearbeiten.triggered.connect(self._bearbeiten)
        menu.addAction(bearbeiten)

        menu.addSeparator()

        loeschen = QAction("Löschen", self)
        loeschen.triggered.connect(self._loeschen)
        menu.addAction(loeschen)

        menu.exec(self.tabelle.viewport().mapToGlobal(pos))

    def _loeschen(self) -> None:
        k = self._ausgewaehlter_kunde()
        if not k:
            return
        if not bestaetige(
            self, "Kunde löschen",
            f"Kunde '{k.firma}' wirklich löschen?"):
            return
        if not kunden_service.kunde_loeschen(k.id):
            fehler_dialog(
                self, "Löschen nicht möglich",
                "Der Kunde hat noch Aufträge und kann nicht gelöscht werden.")
            return
        self.aktualisieren()
