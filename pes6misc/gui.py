"""PES 6: MISC. EDITOR main window: Stealer, Daily Updater, Callnames, Chants and Adboards for
Pro Evolution Soccer 6. Same layout and flow as EZ MISC. EDITOR (FL-PES2021-MISC.EDITOR): the game
folder and option file are chosen once at the top, every tab reads them from one shared session,
and *Save All* writes every change with a backup.

Kits live in their own app: PES 6 EZ KITMAKER (https://github.com/PES-GANG/PES-6-EZ-KITMAKER).
"""

from __future__ import annotations

import os
import sys

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QGridLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from . import APP_NAME, KOFI_URL, __version__
from .adboards.adboards_tab import AdboardsTab
from .callnames.callnames_tab import CallnamesTab
from .chants.chants_tab import ChantsTab
from .core.session import (
    PES6Session,
    detect_option_file,
    detect_pes6_dir,
    load_settings,
    save_settings,
)
from .daily.daily_tab import DailyUpdaterTab
from .stealer.stealer_tab import StealerTab


def kofi_button(parent=None) -> QPushButton:
    """Small Ko-fi support button; opens the page in the default browser."""
    b = QPushButton("\u2615 Ko-fi", parent)
    b.setToolTip("Support the author on Ko-fi")
    b.setCursor(Qt.PointingHandCursor)
    b.setStyleSheet("QPushButton{background:#ff5e5b;color:white;font-weight:bold;border:none;border-radius:4px;padding:3px 10px;margin:2px}"
                    "QPushButton:hover{background:#e04643}")
    b.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(KOFI_URL)))
    return b


class MainWindow(QMainWindow):
    def __init__(self, autoload: bool = True):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} {__version__} — Pro Evolution Soccer 6")
        icon_p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pes6stealer", "icon.png")
        if os.path.isfile(icon_p):
            self.setWindowIcon(QIcon(icon_p))

        self.menuBar().setCornerWidget(kofi_button(self), Qt.TopRightCorner)
        self.settings = load_settings()
        self.session: PES6Session | None = None

        top = QGridLayout()
        self.game_field = QLineEdit(readOnly=True, placeholderText="PES 6 folder with PES6.exe and Kitserver\\GDB (e.g. D:\\PES 6 The Den Patch 2026-27)")
        self.edit_field = QLineEdit(readOnly=True, placeholderText="Option file KONAMI-WIN32PES6OPT (Documents\\KONAMI\\Pro Evolution Soccer 6\\save\\folder1)")
        b_game = QPushButton("Browse game...")
        b_detect = QPushButton("Detect")
        b_edit = QPushButton("Open option file...")
        b_reload = QPushButton("Load / Reload")
        b_save = QPushButton("Save All")
        b_game.clicked.connect(self.choose_game_dir)
        b_detect.clicked.connect(self.detect)
        b_edit.clicked.connect(self.choose_edit_file)
        b_reload.clicked.connect(self.reload_session)
        b_save.clicked.connect(self.save_session)

        top.addWidget(QLabel("Game folder (PES 6)"), 0, 0)
        top.addWidget(self.game_field, 0, 1)
        top.addWidget(b_game, 0, 2)
        top.addWidget(b_reload, 0, 3)
        top.addWidget(b_detect, 0, 4)
        top.addWidget(QLabel("Option File (KONAMI-WIN32PES6OPT)"), 1, 0)
        top.addWidget(self.edit_field, 1, 1)
        top.addWidget(b_edit, 1, 2)
        top.addWidget(b_save, 1, 3)

        self.status = QLabel("Select your PES 6 folder to begin.")
        self.status.setWordWrap(True)

        self.stealer_tab = StealerTab(self)
        self.daily_tab = DailyUpdaterTab(self)
        self.callnames_tab = CallnamesTab(self)
        self.chants_tab = ChantsTab(self)
        self.adboards_tab = AdboardsTab(self)

        self.tabs = QTabWidget()
        self.tabs.addTab(self.stealer_tab, "Stealer")
        self.tabs.addTab(self.daily_tab, "Daily Updater")
        self.tabs.addTab(self.callnames_tab, "Callnames")
        self.tabs.addTab(self.chants_tab, "Chants")
        self.tabs.addTab(self.adboards_tab, "Adboards")

        root = QWidget()
        v = QVBoxLayout(root)
        v.addLayout(top)
        v.addWidget(self.tabs, 1)
        v.addWidget(self.status)
        self.setCentralWidget(root)
        self.resize(1320, 800)

        if not autoload:
            return
        gdir = self.settings.get("game_dir") or detect_pes6_dir()
        epath = self.settings.get("edit_path") or detect_option_file(gdir)
        if gdir:
            self.game_field.setText(gdir)
        if epath:
            self.edit_field.setText(epath)
        if gdir and os.path.isdir(gdir):
            self.reload_session()

    # ------------------------------------------------------------------
    def all_tabs(self):
        return (self.stealer_tab, self.daily_tab, self.callnames_tab, self.chants_tab, self.adboards_tab)

    def set_status(self, msg: str) -> None:
        self.status.setText(msg)
        QApplication.processEvents()

    def _remember(self) -> None:
        self.settings["game_dir"] = self.game_field.text().strip()
        self.settings["edit_path"] = self.edit_field.text().strip()
        save_settings(self.settings)

    def choose_game_dir(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Select the PES 6 folder (PES6.exe + Kitserver)", self.game_field.text())
        if d:
            self.game_field.setText(os.path.normpath(d))
            if not self.edit_field.text():
                self.edit_field.setText(detect_option_file(d))
            self._remember()
            self.reload_session()

    def detect(self) -> None:
        gdir = detect_pes6_dir()
        epath = detect_option_file(gdir or self.game_field.text())
        if not gdir and not epath:
            QMessageBox.information(self, APP_NAME, "No PES 6 install or option file was found. Use Browse game... and Open option file...")
            return
        if gdir:
            self.game_field.setText(gdir)
        if epath:
            self.edit_field.setText(epath)
        self._remember()
        self.reload_session()

    def choose_edit_file(self) -> None:
        start = self.edit_field.text() or os.path.join(os.path.expanduser("~"), "Documents", "KONAMI")
        f, _ = QFileDialog.getOpenFileName(self, "Select KONAMI-WIN32PES6OPT", start, "Option File (KONAMI-WIN32PES6OPT);;All files (*)")
        if f:
            self.edit_field.setText(os.path.normpath(f))
            self._remember()
            self.reload_session()

    def confirm_discard(self) -> bool:
        """True when there is nothing unsaved or the user accepts to lose it."""
        if not self.any_dirty():
            return True
        return QMessageBox.question(
            self, APP_NAME, "There are unsaved changes. Discard them?",
        ) == QMessageBox.StandardButton.Yes

    def any_dirty(self) -> bool:
        return (bool(self.session and (self.session.is_dirty or self.stealer_tab.dirty))
                or self.chants_tab.dirty or self.adboards_tab.dirty)

    def reload_session(self) -> None:
        gdir = self.game_field.text().strip()
        epath = self.edit_field.text().strip()
        if not gdir or not os.path.isdir(gdir):
            return
        if not self.confirm_discard():
            return
        try:
            QApplication.setOverrideCursor(Qt.WaitCursor)
            self.set_status(f"Loading PES 6 from {gdir}...")
            self.session = PES6Session(gdir, epath)
            for tab in self.all_tabs():
                tab.on_session_loaded()
            s = self.session
            parts = [f"Loaded PES 6: {len(s.teams())} teams" if s.of else "Loaded PES 6 (no option file)"]
            parts.append("Kitserver GDB found" if s.gdb else "no Kitserver GDB")
            parts.append(s.exe_path.name if s.exe_path else "PES6.exe not found")
            self.set_status(", ".join(parts) + ".")
        except Exception as exc:
            QMessageBox.critical(self, "Load Error", str(exc))
        finally:
            QApplication.restoreOverrideCursor()

    def save_session(self) -> None:
        if not self.session:
            return
        chants = self.chants_tab.dirty
        adboards = self.adboards_tab.dirty
        if self.stealer_tab.dirty:
            self.session.mark_dirty()
        if not self.session.is_dirty and not chants and not adboards:
            self.set_status("No unsaved changes.")
            return
        try:
            saved = self.session.save()
            self.stealer_tab.mark_saved()
            if chants and self.chants_tab.save():
                saved.append(self.session.exe_path.name if self.session.exe_path else "PES6.exe")
            if adboards and self.adboards_tab.save():
                saved.append("stadiums map.txt")
            self.set_status(f"Saved {len(saved)} file(s): {', '.join(saved)} (backups in %APPDATA%\\PES6MISC\\backups).")
        except Exception as exc:
            QMessageBox.critical(self, "Save Error", str(exc))

    def closeEvent(self, ev):
        if not self.confirm_discard():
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
    win = MainWindow()
    win.show()
    return app.exec()
