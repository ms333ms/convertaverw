
"""
Kundendetail: Formular zum Anlegen und Bearbeiten eines Kunden.
"""

from __future__ import annotations

import re

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QGroupBox, QGridLayout, QHBoxLayout, QLabel,
    QLineEdit, QPlainTextEdit, QPushButton, QVBoxLayout,
    QWidget,
)

from services import kunden_service
from ui.widgets import fehler_dialog

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PLZ_RE = re.compile(r"^[A-Za-z0-9\s-]{3,12}$")


class KundenDetailDialog(QDialog):
    """Dialog zum Anlegen/Bearbeiten eines Kunden."""

    def __init__(self, parent, kunde_id: int | None = None):
        super().__init__(parent)

        self.setModal(True)
        self.resize(740, 760)
        self.setMinimumWidth(680)

        self.kunde_id = kunde_id
        self.kunde = None

        if kunde_id:
            try:
                self.kunde = kunden_service.kunde_holen(kunde_id)
            except Exception as e:
                fehler_dialog(
                    self,
                    "Fehler beim Laden",
                    f"Kunde #{kunde_id} konnte nicht geladen werden:\n{e}",
                )
                self.reject()
                return

            if not self.kunde:
                fehler_dialog(
                    self,
                    "Fehler",
                    f"Kunde #{kunde_id} nicht gefunden.",
                )
                self.reject()
                return

        self.setWindowTitle(
            f"Kunde: {self.kunde.firma}"
            if self.kunde else "Neuen Kunden anlegen"
        )

        self._build_ui()
        self._daten_laden()

    # -----------------------------------------------------
    # Hilfsfunktion für einheitliche Eingabefelder
    # -----------------------------------------------------
    def _eingabefeld(
        self,
        beschriftung: str,
        eingabe: QWidget,
    ) -> QWidget:
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)

        label = QLabel(beschriftung)
        label.setStyleSheet("""
            color: #465469;
            font-size: 11pt;
            font-weight: 600;
            background: transparent;
        """)

        layout.addWidget(label)
        layout.addWidget(eingabe)

        eingabe.setMinimumHeight(40)

        return container

    # -----------------------------------------------------
    # Benutzeroberfläche
    # -----------------------------------------------------
    def _build_ui(self) -> None:
        v = QVBoxLayout(self)
        v.setContentsMargins(24, 22, 24, 20)
        v.setSpacing(16)

        # Überschrift
        titel = QLabel(
            "Kundendaten bearbeiten"
            if self.kunde else "Neuen Kunden anlegen"
        )
        titel.setStyleSheet("""
            color: #1D2B3F;
            font-size: 20pt;
            font-weight: 650;
            background: transparent;
        """)
        v.addWidget(titel)

        untertitel = QLabel(
            "Unternehmens- und Kontaktdaten erfassen."
        )
        untertitel.setStyleSheet("""
            color: #667489;
            font-size: 11pt;
            background: transparent;
        """)
        v.addWidget(untertitel)

        # -------------------------------------------------
        # Unternehmensdaten
        # -------------------------------------------------
        unternehmen_box = QGroupBox("Unternehmensdaten")
        unternehmen_grid = QGridLayout(unternehmen_box)
        unternehmen_grid.setContentsMargins(16, 20, 16, 16)
        unternehmen_grid.setHorizontalSpacing(16)
        unternehmen_grid.setVerticalSpacing(12)

        self.firma_edit = QLineEdit()
        self.firma_edit.setPlaceholderText(
            "Vollständiger Firmenname"
        )

        self.ust_edit = QLineEdit()
        self.ust_edit.setPlaceholderText(
            "z. B. DE123456789"
        )

        unternehmen_grid.addWidget(
            self._eingabefeld("Firma *", self.firma_edit),
            0, 0, 1, 2,
        )
        unternehmen_grid.addWidget(
            self._eingabefeld("USt-IdNr.", self.ust_edit),
            1, 0, 1, 2,
        )

        unternehmen_grid.setColumnStretch(0, 1)
        unternehmen_grid.setColumnStretch(1, 1)

        v.addWidget(unternehmen_box)

        # -------------------------------------------------
        # Ansprechpartner und Kontakt
        # -------------------------------------------------
        kontakt_box = QGroupBox("Ansprechpartner und Kontakt")
        kontakt_grid = QGridLayout(kontakt_box)
        kontakt_grid.setContentsMargins(16, 20, 16, 16)
        kontakt_grid.setHorizontalSpacing(16)
        kontakt_grid.setVerticalSpacing(12)

        self.ansprech_edit = QLineEdit()
        self.ansprech_edit.setPlaceholderText(
            "Vor- und Nachname"
        )

        self.email_edit = QLineEdit()
        self.email_edit.setPlaceholderText(
            "z. B. kontakt@firma.de"
        )

        self.telefon_edit = QLineEdit()
        self.telefon_edit.setPlaceholderText(
            "Telefonnummer"
        )

        kontakt_grid.addWidget(
            self._eingabefeld(
                "Ansprechpartner", self.ansprech_edit
            ),
            0, 0, 1, 2,
        )

        kontakt_grid.addWidget(
            self._eingabefeld(
                "E-Mail-Adresse", self.email_edit
            ),
            1, 0,
        )

        kontakt_grid.addWidget(
            self._eingabefeld(
                "Telefon", self.telefon_edit
            ),
            1, 1,
        )

        kontakt_grid.setColumnStretch(0, 1)
        kontakt_grid.setColumnStretch(1, 1)

        v.addWidget(kontakt_box)

        # -------------------------------------------------
        # Anschrift
        # -------------------------------------------------
        anschrift_box = QGroupBox("Anschrift")
        anschrift_grid = QGridLayout(anschrift_box)
        anschrift_grid.setContentsMargins(16, 20, 16, 16)
        anschrift_grid.setHorizontalSpacing(16)
        anschrift_grid.setVerticalSpacing(12)

        self.strasse_edit = QLineEdit()
        self.strasse_edit.setPlaceholderText(
            "Straße und Hausnummer"
        )

        self.plz_edit = QLineEdit()
        self.plz_edit.setPlaceholderText("PLZ")
        self.plz_edit.setMaximumWidth(150)

        self.ort_edit = QLineEdit()
        self.ort_edit.setPlaceholderText("Ort")

        anschrift_grid.addWidget(
            self._eingabefeld(
                "Straße und Hausnummer", self.strasse_edit
            ),
            0, 0, 1, 2,
        )

        anschrift_grid.addWidget(
            self._eingabefeld(
                "Postleitzahl", self.plz_edit
            ),
            1, 0,
        )

        anschrift_grid.addWidget(
            self._eingabefeld("Ort", self.ort_edit),
            1, 1,
        )

        anschrift_grid.setColumnStretch(0, 1)
        anschrift_grid.setColumnStretch(1, 2)

        v.addWidget(anschrift_box)

        # -------------------------------------------------
        # Notizen
        # -------------------------------------------------
        notizen_box = QGroupBox("Interne Notizen")
        notizen_layout = QVBoxLayout(notizen_box)
        notizen_layout.setContentsMargins(16, 20, 16, 14)

        self.notizen_edit = QPlainTextEdit()
        self.notizen_edit.setPlaceholderText(
            "Hier können zusätzliche Informationen "
            "zum Kunden hinterlegt werden ..."
        )
        self.notizen_edit.setMinimumHeight(85)
        self.notizen_edit.setMaximumHeight(110)

        notizen_layout.addWidget(self.notizen_edit)
        v.addWidget(notizen_box)

        v.addStretch(1)

        # -------------------------------------------------
        # Schaltflächen
        # -------------------------------------------------
        btn_h = QHBoxLayout()
        btn_h.setSpacing(10)
        btn_h.addStretch(1)

        self.schliessen_btn = QPushButton("Schließen")
        self.schliessen_btn.clicked.connect(self.reject)
        btn_h.addWidget(self.schliessen_btn)

        self.speichern_btn = QPushButton("Speichern")
        self.speichern_btn.setProperty("primary", True)
        self.speichern_btn.setDefault(True)
        self.speichern_btn.clicked.connect(self._speichern)
        btn_h.addWidget(self.speichern_btn)

        v.addLayout(btn_h)

    # -----------------------------------------------------
    # Vorhandene Kundendaten laden
    # -----------------------------------------------------
    def _daten_laden(self) -> None:
        if not self.kunde:
            return

        k = self.kunde

        self.firma_edit.setText(k.firma or "")
        self.ansprech_edit.setText(k.ansprechpartner or "")
        self.email_edit.setText(k.email or "")
        self.telefon_edit.setText(k.telefon or "")
        self.strasse_edit.setText(k.strasse or "")
        self.plz_edit.setText(k.plz or "")
        self.ort_edit.setText(k.ort or "")
        self.ust_edit.setText(k.ust_idnr or "")
        self.notizen_edit.setPlainText(k.notizen or "")

    # -----------------------------------------------------
    # Kunden speichern
    # -----------------------------------------------------
    def _speichern(self) -> None:
        firma = self.firma_edit.text().strip()

        if not firma:
            fehler_dialog(
                self,
                "Eingabe prüfen",
                "Bitte einen Firmennamen angeben.",
            )
            self.firma_edit.setFocus()
            return

        email = self.email_edit.text().strip()

        if email and not _EMAIL_RE.match(email):
            fehler_dialog(
                self,
                "Ungültige E-Mail-Adresse",
                "Bitte eine gültige E-Mail-Adresse eingeben "
                "(z. B. kontakt@firma.de) oder das Feld "
                "leer lassen.",
            )
            self.email_edit.setFocus()
            return

        plz = self.plz_edit.text().strip()

        if plz and not _PLZ_RE.match(plz):
            fehler_dialog(
                self,
                "Ungültige PLZ",
                "Bitte eine gültige Postleitzahl eingeben "
                "(3–12 Zeichen, Buchstaben/Ziffern/"
                "Bindestrich) oder das Feld leer lassen.",
            )
            self.plz_edit.setFocus()
            return

        daten = dict(
            firma=firma,
            ansprechpartner=self.ansprech_edit.text().strip(),
            email=email,
            telefon=self.telefon_edit.text().strip(),
            strasse=self.strasse_edit.text().strip(),
            plz=plz,
            ort=self.ort_edit.text().strip(),
            ust_idnr=self.ust_edit.text().strip(),
            notizen=self.notizen_edit.toPlainText().strip(),
        )

        try:
            if self.kunde:
                kunden_service.kunde_aktualisieren(
                    self.kunde.id, **daten
                )
            else:
                kunden_service.kunde_anlegen(**daten)

        except Exception as e:
            fehler_dialog(
                self,
                "Fehler beim Speichern",
                str(e),
            )
            return

        self.accept()
