
"""Zentrales Erscheinungsbild der Converta-Verwaltung."""

CONVERTA_STYLESHEET = r"""
/* =========================================================
   1. Grundgestaltung
   ========================================================= */

QWidget {
    background: #F4F6F8;
    color: #253247;
    font-family: "Segoe UI", "Arial", sans-serif;
    font-size: 14pt;
}

QMainWindow {
    background: #F4F6F8;
}

/* Beschriftungen transparent halten:
   verhindert unerwünschte farbige Kästen hinter Texten. */
QLabel {
    background: transparent;
    color: #253247;
}

/* =========================================================
   2. Menü und Werkzeugleiste
   ========================================================= */

QMenuBar {
    background: #FFFFFF;
    color: #344054;
    border-bottom: 1px solid #E5E9EF;
    padding: 4px 8px;
}

QMenuBar::item {
    padding: 6px 10px;
    background: transparent;
}

QMenuBar::item:selected {
    background: #EEF1F5;
    border-radius: 4px;
}

QMenu {
    background: #FFFFFF;
    border: 1px solid #DDE3EA;
    padding: 5px;
    color: #253247;
}

QMenu::item {
    background: transparent;
    color: #253247;
    padding: 7px 28px 7px 12px;
    border-radius: 4px;
}

QMenu::item:selected {
    background: #EEF1F5;
    color: #1D2B3F;
}

QToolBar {
    background: #FFFFFF;
    border: none;
    border-bottom: 1px solid #E5E9EF;
    spacing: 8px;
    padding: 7px 12px;
}

QToolButton {
    background: #F4F6F8;
    border: 1px solid #E1E6EC;
    border-radius: 6px;
    padding: 9px 14px;
    color: #344054;
    font-size: 13pt;
}

QToolButton:hover {
    background: #E9EDF2;
    color: #1D2B3F;
}

/* =========================================================
   3. Schaltflächen
   ========================================================= */

QPushButton {
    background: #FFFFFF;
    color: #344054;
    border: 1px solid #D7DEE7;
    border-radius: 6px;
    padding: 9px 16px;
    font-size: 13pt;
    min-height: 22px;
}

QPushButton:hover {
    background: #EEF1F5;
    color: #1D2B3F;
    border-color: #BCC7D4;
}

QPushButton:pressed {
    background: #E4E9EF;
    color: #1D2B3F;
}

QPushButton:checked {
    background: #E9E3D8;
    color: #4B4030;
    border-color: #C8B99D;
}

QPushButton:disabled {
    background: #EEF1F4;
    color: #929BA8;
    border-color: #E1E5EA;
}

QPushButton[primary="true"] {
    background: #26364B;
    color: #FFFFFF;
    border: 1px solid #26364B;
    font-weight: 600;
    padding: 8px 15px;
}

QPushButton[primary="true"]:hover {
    background: #344A64;
    color: #FFFFFF;
}

QPushButton[primary="true"]:disabled {
    background: #8793A2;
    color: #FFFFFF;
    border-color: #8793A2;
}

/* =========================================================
   4. Eingabe- und Auswahlfelder
   ========================================================= */

QLineEdit,
QComboBox,
QDateEdit,
QSpinBox,
QDoubleSpinBox,
QTextEdit,
QPlainTextEdit {
    background: #FFFFFF;
    color: #253247;
    border: 1px solid #D7DEE7;
    border-radius: 5px;
    padding: 8px 10px;
    min-height: 22px;
    selection-background-color: #D8C8A8;
    selection-color: #253247;
}

QLineEdit:focus,
QComboBox:focus,
QDateEdit:focus,
QSpinBox:focus,
QDoubleSpinBox:focus,
QTextEdit:focus,
QPlainTextEdit:focus {
    background: #FFFFFF;
    color: #253247;
    border: 1px solid #A58E68;
}

QLineEdit:read-only,
QTextEdit:read-only {
    background: #F1F3F6;
    color: #465469;
}

QLineEdit:disabled,
QComboBox:disabled,
QDateEdit:disabled,
QSpinBox:disabled,
QDoubleSpinBox:disabled,
QTextEdit:disabled,
QPlainTextEdit:disabled {
    background: #EEF1F4;
    color: #8993A1;
    border-color: #E1E5EA;
}

/* Auswahlfelder:
   Der Pfeil wird von ConvertaComboBox selbst gezeichnet.
   Der rechte Bereich bleibt ohne eigene Fläche oder Trennlinie. */

QComboBox {
    background-color: #FFFFFF;
    color: #253247;
    border: 1px solid #D7DEE7;
    border-radius: 6px;
    padding: 8px 36px 8px 10px;
    min-height: 22px;
}

QComboBox:hover {
    border-color: #BCC7D4;
}

QComboBox:focus {
    border: 1px solid #A58E68;
    background-color: #FFFFFF;
}

QComboBox::drop-down {
    width: 30px;
    background: transparent;
    border: none;
}

QComboBox::down-arrow {
    image: none;
    width: 0px;
    height: 0px;
}

/* Aufgeklappte Auswahlliste */

QComboBox QAbstractItemView {
    background: #FFFFFF;
    color: #253247;
    border: 1px solid #D7DEE7;
    selection-background-color: #E9E3D8;
    selection-color: #253247;
    outline: none;
}

/* =========================================================
   5. Tabellen
   ========================================================= */

QTableWidget,
QTableView {
    background: #FFFFFF;
    color: #253247;
    alternate-background-color: #F8F9FB;
    border: 1px solid #E1E6EC;
    border-radius: 7px;
    gridline-color: #EEF1F4;
    selection-background-color: #DCE5EF;
    selection-color: #1D2B3F;
}

QTableWidget::item,
QTableView::item {
    background: transparent;
    color: #253247;
    padding: 7px 6px;
}

QTableWidget::item:selected,
QTableView::item:selected {
    background: #DCE5EF;
    color: #1D2B3F;
}

QHeaderView::section {
    background: #F1F3F6;
    color: #465469;
    border: none;
    border-bottom: 1px solid #DDE3EA;
    padding: 11px 10px;
    font-size: 12pt;
    font-weight: 600;
}

QWidget#behaelter {
    background: transparent;
}

QTabWidget::pane {
    border: none;
}

QTabBar::tab {
    background: transparent;
    color: #667489;
    border: none;
    border-bottom: 2px solid transparent;
    padding: 8px 18px;
}

QTabBar::tab:selected {
    color: #1D2B3F;
    border-bottom: 2px solid #A58E68;
}

/* =========================================================
   6. Gruppen und Informationsbereiche
   ========================================================= */

QGroupBox {
    background: #FFFFFF;
    color: #253247;
    border: 1px solid #E1E6EC;
    border-radius: 8px;
    margin-top: 12px;
    padding: 12px 10px 10px 10px;
    font-weight: 600;
}

QGroupBox::title {
    background: #FFFFFF;
    color: #465469;
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 5px;
}

/* =========================================================
   7. Überschriften und Dashboard
   ========================================================= */

QLabel#pageTitle {
    background: transparent;
    color: #1D2B3F;
    font-size: 25pt;
    font-weight: 650;
}

QLabel#pageSubtitle {
    background: transparent;
    color: #667489;
    font-size: 12pt;
}

QLabel#cardTitle {
    background: transparent;
    color: #596579;
    font-size: 12pt;
    font-weight: 500;
}

QLabel#cardValue {
    background: transparent;
    color: #1D2B3F;
    font-size: 31pt;
    font-weight: 650;
}

QFrame#dashboardCard {
    background: #FFFFFF;
    border: 1px solid #E3E8EE;
    border-radius: 9px;
}

/* =========================================================
   8. Navigation und Markenbereich
   ========================================================= */

QFrame#sidebar {
    background: #19283B;
    border: none;
}

QLabel#brandName {
    background: transparent;
    color: #FFFFFF;
    font-size: 19pt;
    font-weight: 700;
    letter-spacing: 1px;
}

QLabel#brandCaption {
    background: transparent;
    color: #C9D1DC;
    font-size: 10pt;
    letter-spacing: 1.5px;
}

QPushButton#navButton {
    background: transparent;
    color: #E2E8F0;
    border: none;
    text-align: left;
    padding: 17px 16px;
    border-radius: 7px;
    font-size: 16pt;
    min-height: 34px;
}

QPushButton#navButton:hover {
    background: #26384F;
    color: #FFFFFF;
}

QPushButton#navButton:checked {
    background: #34465C;
    color: #FFFFFF;
    border-left: 3px solid #B7A078;
    padding-left: 11px;
    font-weight: 600;
}

/* =========================================================
   9. Statusleiste und Bildlaufleisten
   ========================================================= */

QStatusBar {
    background: #FFFFFF;
    color: #667489;
    border-top: 1px solid #E5E9EF;
}

QStatusBar QLabel {
    background: transparent;
    color: #667489;
}

QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 2px;
}

QScrollBar::handle:vertical {
    background: #CBD2DC;
    border-radius: 4px;
    min-height: 25px;
}

QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical {
    height: 0;
}
"""
