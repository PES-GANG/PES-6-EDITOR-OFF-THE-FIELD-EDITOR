"""Main window for PES 6: MISC. EDITOR (formerly PES 6: OTPE).

Note: Kits Studio has moved to its dedicated app: PES 6 EZ KITMAKER
(https://github.com/PES-GANG/PES-6-EZ-KITMAKER).
"""

from __future__ import annotations

import os
import sys
import webbrowser
from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from pes6stealer.gdb import auto_gdb

from . import APP_NAME, APP_SUBTITLE, KOFI_URL, __version__
from .adboards_tab import AdboardsTab
from .callnames_tab import CallnamesTab
from .chants_tab import ChantsTab
from .daily_tab import DailyUpdaterTab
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


def _detect_pes6() -> tuple[str, str]:
    """Quick auto-detection of a PES 6 install (with Kitserver/GDB) and Option File."""
    game = ""
    if os.name == "nt":
        for drive in "DEFGHIJC":
            root = Path(f"{drive}:/")
            if not root.exists():
                continue
            try:
                for p in root.iterdir():
                    if p.is_dir() and auto_gdb(str(p)):
                        if any((p / exe).is_file() for exe in ("PES6.exe", "pes6.exe")):
                            game = str(p)
                            break
            except OSError:
                continue
            if game:
                break

    of_path = ""
    docs = Path.home() / "Documents" / "KONAMI"
    if docs.is_dir():
        candidates: list[Path] = []
        for r, _, files in os.walk(docs):
            for fn in files:
                if fn.upper() == "KONAMI-WIN32PES6OPT":
                    p = Path(r) / fn
                    if p.stat().st_size >= 1191936:
                        candidates.append(p)
        if candidates:
            candidates.sort(key=lambda x: x.stat().st_mtime, reverse=True)
            of_path = str(candidates[0])
    return game, of_path


class MainWindow(QMainWindow):
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} — {APP_SUBTITLE} (v{__version__})")
        self.resize(1260, 800)

        central = QWidget()
        self.setCentralWidget(central)
        main_lay = QVBoxLayout(central)
        main_lay.setContentsMargins(10, 8, 10, 10)
        main_lay.setSpacing(8)

        # Header bar
        header = QHBoxLayout()
        lbl_app = QLabel(
            f"{APP_NAME}  <span style='color:#94a3b8; font-weight:normal;'>— {APP_SUBTITLE} v{__version__}</span>"
        )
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

        # Shared PES 6 context bar (feeds Callnames, Chants & Adboards)
        ctx = QHBoxLayout()
        ctx.addWidget(QLabel("PES 6 folder:"))
        self.ed_game = QLineEdit()
        self.ed_game.setPlaceholderText("Folder containing PES6.exe and Kitserver\\GDB")
        ctx.addWidget(self.ed_game, 2)
        b_game = QPushButton("Browse...")
        b_game.clicked.connect(self._browse_game)
        ctx.addWidget(b_game)

        ctx.addWidget(QLabel("Option File:"))
        self.ed_of = QLineEdit()
        self.ed_of.setPlaceholderText("KONAMI-WIN32PES6OPT")
        ctx.addWidget(self.ed_of, 2)
        b_of = QPushButton("Browse...")
        b_of.clicked.connect(self._browse_of)
        ctx.addWidget(b_of)

        b_det = QPushButton("Detect")
        b_det.clicked.connect(self._auto_detect)
        ctx.addWidget(b_det)

        b_load = QPushButton("Load")
        b_load.setStyleSheet("QPushButton{background:#2563eb;color:white;font-weight:bold;padding:5px 14px}")
        b_load.clicked.connect(self._apply_context)
        ctx.addWidget(b_load)
        main_lay.addLayout(ctx)

        # Tabs: Stealer, Daily Updater, Callnames, Chants, Adboards
        self.tabs = QTabWidget()
        self.stealer_tab = StealerTab()
        self.tabs.addTab(self.stealer_tab, "Stealer")
        self.daily_tab = DailyUpdaterTab()
        self.tabs.addTab(self.daily_tab, "Daily Updater")
        self.callnames_tab = CallnamesTab()
        self.tabs.addTab(self.callnames_tab, "Callnames")
        self.chants_tab = ChantsTab()
        self.tabs.addTab(self.chants_tab, "Chants")
        self.adboards_tab = AdboardsTab()
        self.tabs.addTab(self.adboards_tab, "Adboards")
        main_lay.addWidget(self.tabs, 1)

    def _browse_game(self):
        d = QFileDialog.getExistingDirectory(self, "Select PES 6 folder", self.ed_game.text() or "")
        if d:
            self.ed_game.setText(d)

    def _browse_of(self):
        f, _ = QFileDialog.getOpenFileName(
            self, "Select KONAMI-WIN32PES6OPT", self.ed_of.text() or "", "Option File (KONAMI-WIN32PES6OPT);;All files (*)"
        )
        if f:
            self.ed_of.setText(f)

    def _auto_detect(self):
        game, of_path = _detect_pes6()
        if game:
            self.ed_game.setText(game)
        if of_path:
            self.ed_of.setText(of_path)
        self._apply_context()

    def _apply_context(self):
        game = self.ed_game.text().strip()
        of_path = self.ed_of.text().strip()
        self.callnames_tab.set_context(game, of_path)
        self.chants_tab.set_context(game, of_path)
        self.adboards_tab.set_context(game, of_path)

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
