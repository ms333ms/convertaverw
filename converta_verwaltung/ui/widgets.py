
"""
Gemeinsame Widgets und Helfer für die GUI.

Enthält:
- ConvertaComboBox: Auswahlfeld mit eigenständig gezeichnetem Pfeil
- StatusBadge: farbige Status-Anzeige
- VerzugBadge: rote Markierung für Zahlungsverzug inkl. Tooltip
- formatier_datum: Re-Export aus db.models
- datum_zu_qdate: str/date/datetime → QDate
- bestaetige, fehler_dialog, info_dialog
"""

from __future__ import annotations

import datetime as _dt

from PySide6.QtCore import QDate, QEvent, Qt, QPointF, QTimer
from PySide6.QtGui import QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QLabel,
    QMessageBox,
    QWidget,
)


from db.models import STATUS_LABELS, formatier_datum

__all__ = [
    "STATUS_FARBEN",
    "ConvertaComboBox",
    "StatusBadge",
    "VerzugBadge",
    "formatier_datum",
    "datum_zu_qdate",
    "bestaetige",
    "fehler_dialog",
    "info_dialog",
    "ConvertaDateEdit",
]


class ConvertaComboBox(QComboBox):
    """Einheitliches Auswahlfeld mit selbst gezeichnetem Dropdown-Pfeil."""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setEditable(False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self.setStyleSheet("""
            QComboBox {
                padding-right: 36px;
            }

            QComboBox::down-arrow {
                image: none;
                width: 0px;
                height: 0px;
            }

            QComboBox::drop-down {
                width: 30px;
                background: transparent;
                border: none;
            }
        """)

    def paintEvent(self, event):
        super().paintEvent(event)

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        if not self.isEnabled():
            farbe = "#8993A1"
        elif self.hasFocus():
            farbe = "#A58E68"
        else:
            farbe = "#596579"

        pen = QPen(farbe)
        pen.setWidthF(2.0)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)

        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        mitte_x = self.width() - 17
        mitte_y = self.height() / 2

        pfeil = QPolygonF([
            QPointF(mitte_x - 5, mitte_y - 2),
            QPointF(mitte_x, mitte_y + 3),
            QPointF(mitte_x + 5, mitte_y - 2),
        ])

        painter.drawPolyline(pfeil)
        painter.end()


class ConvertaDateEdit(QDateEdit):
    """Datumsfeld mit selbst gezeichnetem Dropdown-Pfeil."""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setCalendarPopup(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self.setStyleSheet("""
            QDateEdit {
                padding-right: 36px;
            }

            QDateEdit::down-arrow {
                image: none;
                width: 0px;
                height: 0px;
            }

            QDateEdit::drop-down {
                width: 30px;
                background: transparent;
                border: none;
            }
        """)

        self.calendarWidget().installEventFilter(self)

    def _ist_leer(self) -> bool:
        return bool(self.specialValueText()) and self.date() == self.minimumDate()

    def eventFilter(self, objekt, ereignis):
        # Bei leerem Feld den Kalender im aktuellen Monat öffnen.
        if (objekt is self.calendarWidget()
                and ereignis.type() == QEvent.Type.Show and self._ist_leer()):
            QTimer.singleShot(0, self._kalender_auf_heute)
        return super().eventFilter(objekt, ereignis)

    def _kalender_auf_heute(self) -> None:
        heute = QDate.currentDate()
        self.calendarWidget().setCurrentPage(heute.year(), heute.month())

    def stepBy(self, schritte: int) -> None:
        # Pfeiltasten und Mausrad setzen bei leerem Feld zuerst auf heute.
        if self._ist_leer():
            self.setDate(QDate.currentDate())
            return
        super().stepBy(schritte)

    def paintEvent(self, event):
        super().paintEvent(event)

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        if not self.isEnabled():
            farbe = "#8993A1"
        elif self.hasFocus():
            farbe = "#A58E68"
        else:
            farbe = "#596579"

        pen = QPen(farbe)
        pen.setWidthF(2.0)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)

        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        mitte_x = self.width() - 17
        mitte_y = self.height() / 2

        pfeil = QPolygonF([
            QPointF(mitte_x - 5, mitte_y - 2),
            QPointF(mitte_x, mitte_y + 3),
            QPointF(mitte_x + 5, mitte_y - 2),
        ])

        painter.drawPolyline(pfeil)
        painter.end()
        
# ---------------------------------------------------------------------------
# Farben pro Status
# ---------------------------------------------------------------------------

STATUS_FARBEN = {
    "angefragt":       ("#64748B", "#E2E8F0"),
    "in_bearbeitung":  ("#92610C", "#FEF3C7"),
    "geprueft":        ("#1D4ED8", "#DBEAFE"),
    "versendet":       ("#C2410C", "#FFEDD5"),
    "bezahlt":         ("#15803D", "#DCFCE7"),
    "storniert":       ("#B91C1C", "#FEE2E2"),
}


class StatusBadge(QLabel):
    """Farbige Status-Anzeige (Pill-Optik)."""

    def __init__(self, status: str = "angefragt"):
        super().__init__()
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumWidth(110)
        self.setFixedHeight(24)
        self.set_status(status)

    def set_status(self, status: str) -> None:
        text_farbe, bg_farbe = STATUS_FARBEN.get(
            status, ("#334155", "#E2E8F0")
        )
        self.setText(STATUS_LABELS.get(status, status))
        self.setStyleSheet(
            f"QLabel {{"
            f"  background-color: {bg_farbe};"
            f"  color: {text_farbe};"
            f"  border-radius: 12px;"
            f"  padding: 2px 10px;"
            f"  font-size: 11px;"
            f"  font-weight: 600;"
            f"}}"
        )


class VerzugBadge(QLabel):
    """Rote Markierung für Zahlungsverzug / fehlende Bewegung."""

    def __init__(self, text: str = "!", tooltip: str = ""):
        super().__init__(text)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedSize(22, 22)
        if tooltip:
            self.setToolTip(tooltip)
        self.setStyleSheet(
            "QLabel {"
            "  background-color: #FEE2E2;"
            "  color: #B91C1C;"
            "  border-radius: 11px;"
            "  font-weight: bold;"
            "  font-size: 12px;"
            "}"
        )


def datum_zu_qdate(wert) -> QDate:
    """Konvertiert str/date/datetime zu QDate (Fallback: heute)."""
    if not wert:
        return QDate.currentDate()
    if isinstance(wert, _dt.datetime):
        return QDate(wert.year, wert.month, wert.day)
    if isinstance(wert, _dt.date):
        return QDate(wert.year, wert.month, wert.day)
    qd = QDate.fromString(str(wert)[:10], "yyyy-MM-dd")
    return qd if qd.isValid() else QDate.currentDate()


def bestaetige(parent: QWidget, titel: str, text: str) -> bool:
    antwort = QMessageBox.question(
        parent, titel, text,
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No,
    )
    return antwort == QMessageBox.StandardButton.Yes


def fehler_dialog(parent: QWidget, titel: str, text: str) -> None:
    QMessageBox.critical(parent, titel, text)


def info_dialog(parent: QWidget, titel: str, text: str) -> None:
    QMessageBox.information(parent, titel, text)
