"""Main window for PES 6: OTPE (Off The Pitch Editor)."""

from __future__ import annotations

import sys
import webbrowser
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from . import APP_NAME, APP_SUBTITLE, KOFI_URL, __version__
from .daily_tab import DailyUpdaterTab
from .kits_tab import KitsTab
from .stealer_tab import StealerTab


DARK_QSS = """
QMainWindow, QWidget {
    background-color: #13161c;
    color: #e6edf3;
    font-family: "Segoe UI", sans-serif;
    font-size: 12px;
}
QTabWidget::pane {
    border: 1px solid #2a303c;
    border-radius: 6px;
    background: #161a22;
}
QTabBar::tab {
    background: #1e232e;
    color: #9aa5b1;
    padding: 8px 18px;
    margin-right: 4px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    font-weight: 600;
}
QTabBar::tab:selected {
    background: #2563eb;
    color: #ffffff;
}
QTabBar::tab:hover:!selected {
    background: #283040;
    color: #e6edf3;
}
QGroupBox {
    border: 1px solid #2a303c;
    border-radius: 6px;
    margin-top: 10px;
    padding-top: 10px;
    font-weight: 600;
    color: #cbd5e1;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 4px;
}
QPushButton {
    background-color: #242a36;
    color: #e6edf3;
    border: 1px solid #374151;
    border-radius: 5px;
    padding: 5px 10px;
}
QPushButton:hover {
    background-color: #2f3747;
}
QLineEdit, QSpinBox, QComboBox {
    background-color: #1c2029;
    color: #e6edf3;
    border: 1px solid #374151;
    border-radius: 4px;
    padding: 4px 6px;
}
"""


def _placeholder_tab(title: str, badge: str, description: str) -> QWidget:
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay.setSpacing(10)

    lbl_badge = QLabel(badge)
    lbl_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl_badge.setStyleSheet(
        "QLabel { background: #1e293b; color: #60a5fa; border: 1px solid #334155; "
        "border-radius: 12px; padding: 4px 14px; font-weight: bold; font-size: 13px; }"
    )
    lbl_badge.setFixedWidth(180)

    lbl_title = QLabel(title)
    lbl_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl_title.setStyleSheet("font-size: 22px; font-weight: bold; color: #f1f5f9;")

    lbl_desc = QLabel(description)
    lbl_desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl_desc.setWordWrap(True)
    lbl_desc.setMaximumWidth(520)
    lbl_desc.setStyleSheet("font-size: 13px; color: #94a3b8;")

    lay.addWidget(lbl_badge, alignment=Qt.AlignmentFlag.AlignCenter)
    lay.addWidget(lbl_title)
    lay.addWidget(lbl_desc)
    return w


class MainWindow(QMainWindow):
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — {APP_SUBTITLE} (v{__version__})")
        self.resize(1220, 780)

        central = QWidget()
        self.setCentralWidget(central)
        main_lay = QVBoxLayout(central)
        main_lay.setContentsMargins(10, 8, 10, 10)
        main_lay.setSpacing(8)

        # Header bar
        header = QHBoxLayout()
        lbl_app = QLabel(f"{APP_NAME}  <span style='color:#94a3b8; font-weight:normal;'>— {APP_SUBTITLE} v{__version__}</span>")
        lbl_app.setStyleSheet("font-size: 16px; font-weight: bold;")
        header.addWidget(lbl_app)
        header.addStretch(1)

        btn_donate = QPushButton("Donate (Ko-fi)")
        btn_donate.setStyleSheet(
            "QPushButton { background-color: #ff5e5b; color: white; font-weight: bold; "
            "border: none; border-radius: 5px; padding: 6px 14px; }"
            "QPushButton:hover { background-color: #e14b48; }"
        )
        btn_donate.clicked.connect(lambda: webbrowser.open(KOFI_URL))
        header.addWidget(btn_donate)
        main_lay.addLayout(header)

        # Tabs: Kits, Stealer, Daily Updater, Faces, Menus / Music (TBD), Other (TBD)
        self.tabs = QTabWidget()
        self.kits_tab = KitsTab()
        self.tabs.addTab(self.kits_tab, "Kits")
        self.stealer_tab = StealerTab()
        self.tabs.addTab(self.stealer_tab, "Stealer")
        self.daily_tab = DailyUpdaterTab()
        self.tabs.addTab(self.daily_tab, "Daily Updater")
        self.tabs.addTab(
            _placeholder_tab(
                "Quick Faces",
                "NEXT PHASE",
                "Rapid PES 6 face & hair texture/model workflow (bin + HD png for Kitserver fserv). "
                "This module will be built right after Quick Kits.",
            ),
            "Faces",
        )
        self.tabs.addTab(
            _placeholder_tab(
                "Menus / Music",
                "TBD",
                "TBD — Future tools for PES 6 menu textures (via afs2fs) and music/chants (ADX).",
            ),
            "Menus / Music (TBD)",
        )
        self.tabs.addTab(
            _placeholder_tab(
                "Other",
                "TBD",
                "TBD — Future off-the-pitch utilities for PES 6.",
            ),
            "Other (TBD)",
        )
        main_lay.addWidget(self.tabs, 1)

    def closeEvent(self, ev):
        if not self.stealer_tab.confirm_close():
            ev.ignore()
            return
        if self.daily_tab.is_busy() and QMessageBox.question(
            self, APP_NAME, "The Daily Updater is still running. Stop it and close?",
        ) != QMessageBox.StandardButton.Yes:
            ev.ignore()
            return
        self.daily_tab.stop()
        ev.accept()


def main() -> int:
    app = QApplication(sys.argv)
    app.setStyleSheet(DARK_QSS)
    win = MainWindow()
    win.show()
    return app.exec()
