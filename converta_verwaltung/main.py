
"""
Einstiegspunkt der Converta-Verwaltung (GUI).

Startet das Hauptfenster mit Tabs für Aufträge, Kunden und Auswertung.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from PySide6.QtCore import Qt, QPoint
from PySide6.QtGui import QPainter, QPolygon, QColor
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QProxyStyle,
    QStyle,
)

from db.connection import init_database
from ui.main_window import Hauptfenster


class ConvertaStyle(QProxyStyle):
    """Ergänzt den nativen Qt-Stil um einen klaren ComboBox-Pfeil."""

    def drawPrimitive(self, element, option, painter, widget=None):
        if (
            element == QStyle.PrimitiveElement.PE_IndicatorArrowDown
            and isinstance(widget, QComboBox)
        ):
            rect = option.rect
            mitte_x = rect.center().x()
            mitte_y = rect.center().y()

            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#536276"))

            pfeil = QPolygon([
                QPoint(mitte_x - 4, mitte_y - 2),
                QPoint(mitte_x + 4, mitte_y - 2),
                QPoint(mitte_x, mitte_y + 3),
            ])

            painter.drawPolygon(pfeil)
            painter.restore()
            return

        super().drawPrimitive(element, option, painter, widget)


def main() -> None:
    # Datenbank initialisieren
    init_database()

    app = QApplication(sys.argv)
    app.setApplicationName("Converta Verwaltung")
    app.setOrganizationName("Converta")

    # Nativen Qt-Stil beibehalten und nur den ComboBox-Pfeil ergänzen
    converta_style = ConvertaStyle(app.style())
    app.setStyle(converta_style)

    win = Hauptfenster()
    win.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
