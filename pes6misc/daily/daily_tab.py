"""Daily Updater tab: runs the PES 6 Daily Updater engine (`PES6DailyEdit.exe`, Rust, in
`daily-updater/`) from MISC. EDITOR, like the Daily Updater tab of EZ MISC. EDITOR. It updates
the option file chosen at the top of the window and reloads it when the engine is done.

The engine keeps its own window (button "Open the full Daily Updater window"); this tab drives its
command line (`inspect` / `run --preview` / `run`) and shows the output live, so the usual flow
(choose clubs, preview, update) works without leaving MISC. EDITOR.
"""

from __future__ import annotations

import os
import shutil
import sys
from typing import Optional

from PySide6.QtCore import QProcess, Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QCheckBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

EXE_NAME = "PES6DailyEdit.exe" if os.name == "nt" else "PES6DailyEdit"
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def candidate_paths() -> list[str]:
    """Where the engine is looked for, in order."""
    out = []
    env = os.environ.get("PES6_DAILY_EXE")
    if env:
        out.append(env)
    meipass = getattr(sys, "_MEIPASS", None)  # PyInstaller one-file bundle
    if meipass:
        out.append(os.path.join(meipass, EXE_NAME))
    if getattr(sys, "frozen", False):
        out.append(os.path.join(os.path.dirname(sys.executable), EXE_NAME))
    for profile in ("release", "debug"):
        out.append(os.path.join(REPO_ROOT, "daily-updater", "target", profile, EXE_NAME))
    found = shutil.which(EXE_NAME)
    if found:
        out.append(found)
    return out


def find_daily_exe() -> Optional[str]:
    for p in candidate_paths():
        if p and os.path.isfile(p):
            return staged(p)
    return None


def staged(exe: str) -> str:
    """The engine inside a one-file .exe lives in `_MEI...`, deleted when MISC. EDITOR closes: copy it to
    `%TEMP%\\pes6misc_daily\\` first (like the Blender script), so a Daily Updater window opened from
    MISC. EDITOR keeps working after it exits."""
    meipass = getattr(sys, "_MEIPASS", None)
    if not meipass or os.path.dirname(os.path.abspath(exe)) != os.path.abspath(meipass):
        return exe
    import tempfile
    dst_dir = os.path.join(tempfile.gettempdir(), "pes6misc_daily")
    dst = os.path.join(dst_dir, EXE_NAME)
    try:
        if (not os.path.isfile(dst) or os.path.getsize(dst) != os.path.getsize(exe)
                or int(os.path.getmtime(dst)) != int(os.path.getmtime(exe))):
            os.makedirs(dst_dir, exist_ok=True)
            shutil.copy2(exe, dst)
        return dst
    except OSError:
        return exe


def build_run_args(save: str, clubs: str, preview: bool, no_create: bool, no_stats: bool,
                   last_match: bool, use_ids_4784: bool, max_clubs: int = 0) -> list[str]:
    """Command line for `PES6DailyEdit run` (same flags as the engine's CLI)."""
    args = ["run"]
    if save.strip():
        args += ["--save", save.strip()]
    if preview:
        args.append("--preview")
    if no_create:
        args.append("--no-create")
    if no_stats:
        args.append("--no-stats")
    if clubs.strip():
        args += ["--clubs", clubs.strip()]
    if last_match:
        args.append("--last-match")
    if use_ids_4784:
        args.append("--use-ids-4784")
    if max_clubs > 0:
        args += ["--max-clubs", str(max_clubs)]
    return args


class DailyUpdaterTab(QWidget):
    def __init__(self, main: Optional[QWidget] = None):
        super().__init__(main)
        self.main = main
        self.proc: Optional[QProcess] = None
        self._writes = False
        lay = QVBoxLayout(self)

        intro = QLabel(
            "<b>PES 6 Daily Updater</b> — real squads, transfers, shirt numbers, captains, formations and "
            "starting XIs from FotMob / Transfermarkt / Flashscore / AI import, written to your "
            "<code>KONAMI-WIN32PES6OPT</code> with checksums verified and an automatic backup. "
            "<b>Close PES 6 first.</b>"
        )
        intro.setWordWrap(True)
        lay.addWidget(intro)

        box = QGroupBox("Clubs")
        g = QGridLayout(box)
        self.save_field = QLineEdit(readOnly=True)
        self.save_field.setPlaceholderText("Open the option file at the top of the window")
        self.clubs_field = QLineEdit()
        self.clubs_field.setPlaceholderText('Empty = every club. e.g. "Colo-Colo, Real Madrid" or club numbers')
        g.addWidget(QLabel("Option file:"), 0, 0)
        g.addWidget(self.save_field, 0, 1)
        g.addWidget(QLabel("Clubs:"), 1, 0)
        g.addWidget(self.clubs_field, 1, 1)
        lay.addWidget(box)

        opts = QGroupBox("Options")
        o = QVBoxLayout(opts)
        self.no_create = QCheckBox("Don't create missing players")
        self.no_stats = QCheckBox("Don't adjust existing players' stats")
        self.last_match = QCheckBox("Copy the XI and formation of the last match (default: usual formation of the last 5)")
        self.use_ids = QCheckBox("Also create players in the empty ids 4784–4999 (only with PES6.exe patched with ml5000)")
        for c in (self.no_create, self.no_stats, self.last_match, self.use_ids):
            o.addWidget(c)
        lay.addWidget(opts)

        row = QHBoxLayout()
        self.b_inspect = QPushButton("Inspect option file")
        self.b_preview = QPushButton("Preview (dry run)")
        self.b_update = QPushButton("Update option file")
        self.b_update.setStyleSheet("QPushButton { background-color: #2563eb; color: white; font-weight: bold; }")
        self.b_stop = QPushButton("Stop")
        self.b_stop.setEnabled(False)
        self.b_window = QPushButton("Open the full Daily Updater window")
        self.b_window.setToolTip("Club list, FotMob / Transfermarkt / Flashscore links, AI import, lineup preview...")
        self.b_inspect.clicked.connect(self.do_inspect)
        self.b_preview.clicked.connect(lambda: self.do_run(preview=True))
        self.b_update.clicked.connect(lambda: self.do_run(preview=False))
        self.b_stop.clicked.connect(self.stop)
        self.b_window.clicked.connect(self.open_window)
        for b in (self.b_inspect, self.b_preview, self.b_update, self.b_stop):
            row.addWidget(b)
        row.addStretch(1)
        row.addWidget(self.b_window)
        lay.addLayout(row)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setFont(QFont("Consolas", 9))
        lay.addWidget(self.log, 1)

        self.exe_label = QLabel()
        self.exe_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(self.exe_label)
        self.refresh_exe()

    # ------------------------------------------------------------------
    def refresh_exe(self) -> Optional[str]:
        exe = find_daily_exe()
        if exe:
            self.exe_label.setText(f"<small>Engine: {exe}</small>")
        else:
            self.exe_label.setText(
                f"<small><b>{EXE_NAME} not found.</b> The release .exe carries it inside. From source: "
                "<code>cd daily-updater &amp;&amp; cargo build --release -p pes6-app</code>, or set "
                "<code>PES6_DAILY_EXE</code>.</small>"
            )
        return exe

    def on_session_loaded(self) -> None:
        s = getattr(self.main, "session", None)
        self.save_field.setText(s.of_path if s and s.of else "")

    def _start(self, args: list[str]):
        exe = self.refresh_exe()
        if not exe:
            QMessageBox.warning(self, "Daily Updater", f"{EXE_NAME} not found (see the note at the bottom).")
            self._writes = False
            return
        if self.proc is not None:
            QMessageBox.information(self, "Daily Updater", "The updater is still running.")
            self._writes = False
            return
        self.log.appendPlainText("$ " + " ".join([os.path.basename(exe)] + args))
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.proc.readyReadStandardOutput.connect(self._read)
        self.proc.finished.connect(self._finished)
        self._set_running(True)
        self.proc.start(exe, args)

    def _read(self):
        if self.proc is None:
            return
        data = bytes(self.proc.readAllStandardOutput()).decode("utf-8", errors="replace")
        self.log.insertPlainText(data)
        self.log.ensureCursorVisible()

    def _finished(self, code, _status):
        self._read()
        self.log.appendPlainText(f"[finished, exit code {code}]\n")
        self.proc = None
        self._set_running(False)
        if self._writes and code == 0 and self.main is not None:
            self._writes = False
            self.log.appendPlainText("[reloading the option file]")
            self.main.reload_session()
        self._writes = False

    def _set_running(self, on: bool):
        for b in (self.b_inspect, self.b_preview, self.b_update):
            b.setEnabled(not on)
        self.b_stop.setEnabled(on)

    def stop(self):
        if self.proc is not None:
            self.proc.kill()

    def do_inspect(self):
        save = self.save_field.text().strip()
        if not save:
            QMessageBox.information(self, "Daily Updater", "Choose the option file to inspect.")
            return
        self._start(["inspect", "--save", save])

    def do_run(self, preview: bool):
        if not self.save_field.text().strip():
            QMessageBox.information(self, "Daily Updater", "Open the option file at the top of the window first.")
            return
        if not preview:
            if self.main is not None and self.main.any_dirty():
                QMessageBox.information(self, "Daily Updater",
                                        "There are unsaved changes in the option file. Press Save All first.")
                return
            if QMessageBox.question(
                self, "Daily Updater",
                "Update the option file now? PES 6 must be closed. A backup is made first.",
            ) != QMessageBox.StandardButton.Yes:
                return
            self._writes = True
        self._start(build_run_args(
            self.save_field.text(), self.clubs_field.text(), preview,
            self.no_create.isChecked(), self.no_stats.isChecked(),
            self.last_match.isChecked(), self.use_ids.isChecked(),
        ))

    def open_window(self):
        exe = self.refresh_exe()
        if not exe:
            QMessageBox.warning(self, "Daily Updater", f"{EXE_NAME} not found (see the note at the bottom).")
            return
        if not QProcess.startDetached(exe, []):
            QMessageBox.warning(self, "Daily Updater", f"Could not start {exe}.")

    def is_busy(self) -> bool:
        return self.proc is not None
