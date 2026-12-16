"""Daily Updater tab: same layout and flow as the Daily Updater tab of EZ MISC. EDITOR, driving the PES 6
Daily Updater engine (`PES6DailyEdit.exe`, Rust, in `daily-updater/`; Javier chose this on 16-dic-2026).

- The club list comes from `PES6DailyEdit inspect --json` on the option file opened at the top (leagues of the
  option file, FotMob match of each club).
- **Auto** on a club = `run --preview --club-ids N --json ...`: the engine fetches the live squad and the tab draws
  the Starting XI it would write on a tactical pitch. **Manual** = the same with a FotMob link/id you paste.
- **APPLY PREVIEWED CLUB TO PES 6** and **BATCH UPDATE CHECKED** run the engine for real (backup first) and the
  option file is reloaded when it finishes.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from typing import Optional

from PySide6.QtCore import QPointF, QProcess, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..searchable import make_searchable

EXE_NAME = "PES6DailyEdit.exe" if os.name == "nt" else "PES6DailyEdit"
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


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
                   last_match: bool, use_ids_4784: bool, max_clubs: int = 0,
                   club_ids: list[int] | None = None, fotmob_ids: dict[int, str] | None = None,
                   json_path: str = "") -> list[str]:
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
    if club_ids:
        args += ["--club-ids", ",".join(str(i) for i in club_ids)]
    if fotmob_ids:
        args += ["--fotmob-id", ",".join(f"{i}={v}" for i, v in sorted(fotmob_ids.items()))]
    if json_path:
        args += ["--json", json_path]
    return args



ROLE_COLORS = {
    "GK": "#f5b041",
    "CB": "#2980b9", "CWP": "#2980b9", "SB": "#2980b9", "WB": "#2980b9",
    "DMF": "#27ae60", "CMF": "#27ae60", "SMF": "#27ae60", "AMF": "#27ae60",
}
ATTACK_COLOR = "#c0392b"
CCOLS = ["", "Club", "Idx", "Players", "FotMob", "", ""]
ALL = "all"


def short_name(full: str) -> str:
    parts = (full or "").strip().split()
    if not parts:
        return "?"
    if len(parts) >= 3 and len(parts[-2]) <= 3:
        return f"{parts[-2]} {parts[-1]}"[:14]
    return parts[-1][:12]


class TacticalPitchWidget(QWidget):
    """2D pitch with the previewed Starting XI (Konami coordinates: x 2..46 own goal -> attack,
    y 10..94 left -> right), like EZ MISC. EDITOR's."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(380, 490)
        self.snap: dict | None = None

    def set_snapshot(self, snap: dict | None) -> None:
        self.snap = snap
        self.update()

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        hdr_h, foot_h = 28, 22
        p.fillRect(0, 0, w, hdr_h, QColor("#1e242c"))
        p.setPen(QColor("#eceff4"))
        hf = QFont()
        hf.setBold(True)
        hf.setPointSize(9)
        p.setFont(hf)
        starters = [s for s in (self.snap or {}).get("slots", []) if s.get("slot_index", 99) < 11]
        if self.snap:
            ovr = int(round(sum(s.get("overall", 0) for s in starters) / max(1, len(starters))))
            title = f"{self.snap.get('club_name', '')}  |  {self.snap.get('formation') or '?'}  |  XI OVR: {ovr}"
        else:
            title = "Tactical Pitch Preview (Starting XI)"
        p.drawText(QRectF(8, 0, w - 16, hdr_h), Qt.AlignVCenter | Qt.AlignLeft, title)

        p.fillRect(0, h - foot_h, w, foot_h, QColor("#1e242c"))
        lf = QFont()
        lf.setPointSize(8)
        p.setFont(lf)
        lx = 10
        for col, lbl in (("#f5b041", "GK"), ("#2980b9", "Defence"), ("#27ae60", "Midfield"), (ATTACK_COLOR, "Attack")):
            p.setBrush(QBrush(QColor(col)))
            p.setPen(Qt.NoPen)
            p.drawEllipse(lx, h - foot_h + 6, 10, 10)
            p.setPen(QColor("#d8dee9"))
            p.drawText(lx + 14, h - 6, lbl)
            lx += 26 + len(lbl) * 6

        pad = 10
        rx, ry = pad, hdr_h + pad
        rw, rh = max(40, w - 2 * pad), max(60, h - hdr_h - foot_h - 2 * pad)
        p.fillRect(0, hdr_h, w, h - hdr_h - foot_h, QColor("#1b4d2e"))
        stripes = 10
        sh = rh / float(stripes)
        for i in range(stripes):
            p.fillRect(QRectF(rx, ry + i * sh, rw, sh + 1), QColor("#256b3d") if i % 2 == 0 else QColor("#215f36"))
        p.setPen(QPen(QColor(255, 255, 255, 190), 1.6))
        p.setBrush(Qt.NoBrush)
        p.drawRect(QRectF(rx, ry, rw, rh))
        mid_y = ry + rh * 0.5
        p.drawLine(QPointF(rx, mid_y), QPointF(rx + rw, mid_y))
        cr = min(rw, rh) * 0.13
        p.drawEllipse(QPointF(rx + rw * 0.5, mid_y), cr, cr)
        pen_w, pen_h = rw * 0.56, rh * 0.16
        six_w, six_h = rw * 0.28, rh * 0.06
        p.drawRect(QRectF(rx + (rw - pen_w) * 0.5, ry, pen_w, pen_h))
        p.drawRect(QRectF(rx + (rw - six_w) * 0.5, ry, six_w, six_h))
        p.drawRect(QRectF(rx + (rw - pen_w) * 0.5, ry + rh - pen_h, pen_w, pen_h))
        p.drawRect(QRectF(rx + (rw - six_w) * 0.5, ry + rh - six_h, six_w, six_h))
        if not starters:
            p.setPen(QColor(235, 245, 235, 200))
            p.drawText(QRectF(rx, ry, rw, rh), Qt.AlignCenter, "Click Auto or Manual on any club\nto preview its Starting XI")
            return

        num_font, name_font, sub_font = QFont(), QFont(), QFont()
        num_font.setBold(True)
        num_font.setPointSize(9)
        name_font.setBold(True)
        name_font.setPointSize(8)
        sub_font.setPointSize(7)
        for s in starters:
            nx = min(0.92, max(0.08, (s.get("pitch_y", 52) - 10) / 84.0))
            ny = min(0.93, max(0.08, 1.0 - (s.get("pitch_x", 24) - 2) / 44.0))
            cx, cy, rad = rx + rw * nx, ry + rh * ny, 12.5
            role = s.get("form_role", "")
            fill = QColor(ROLE_COLORS.get(role, ATTACK_COLOR))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, 90))
            p.drawEllipse(QPointF(cx + 1.5, cy + 2.0), rad, rad)
            p.setBrush(QBrush(fill))
            p.setPen(QPen(QColor("#ffffff"), 1.8))
            p.drawEllipse(QPointF(cx, cy), rad, rad)
            p.setFont(num_font)
            p.setPen(QColor("#ffffff"))
            p.drawText(QRectF(cx - rad, cy - rad, rad * 2, rad * 2), Qt.AlignCenter, str(s.get("shirt_number", "")))
            sname = short_name(s.get("name", "")) + (" (C)" if s.get("is_captain") else "")
            pill_w = max(58.0, len(sname) * 6.2 + 10.0)
            pill = QRectF(cx - pill_w * 0.5, cy + rad + 2, pill_w, 24)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(15, 20, 26, 205))
            p.drawRoundedRect(pill, 4, 4)
            p.setFont(name_font)
            p.setPen(QColor("#ffffff"))
            p.drawText(QRectF(pill.x(), pill.y() + 1, pill.width(), 12), Qt.AlignCenter, sname)
            p.setFont(sub_font)
            p.setPen(QColor("#a3be8c"))
            p.drawText(QRectF(pill.x(), pill.y() + 12, pill.width(), 11), Qt.AlignCenter,
                       f"{role or s.get('reg_pos', '')} · {s.get('overall', '')}")


class DailyUpdaterTab(QWidget):
    def __init__(self, main: Optional[QWidget] = None):
        super().__init__(main)
        self.main = main
        self.proc: Optional[QProcess] = None
        self.job: dict = {}
        self._out = ""
        self._writes = False
        self.leagues: list[dict] = []
        self.clubs: dict[int, dict] = {}
        self.checked: set[int] = set()
        self.rows: list[int] = []
        self.previewed: int | None = None
        self.manual: dict[int, str] = {}
        self._tmp = tempfile.mkdtemp(prefix="pes6misc_daily_")

        v = QVBoxLayout(self)
        info = QLabel(
            "Real squads, transfers, shirt numbers, captains, formations and starting XIs from FotMob / Transfermarkt "
            "/ Flashscore, written to the option file at the top (backup first). Click <b>Auto</b> on a club to "
            "preview its live squad, or <b>Manual</b> to paste its FotMob link. <b>Close PES 6 first.</b>")
        info.setWordWrap(True)
        v.addWidget(info)

        row1 = QHBoxLayout()
        row1.addWidget(QLabel("Play with:"))
        self.lineup = QComboBox()
        self.lineup.addItem("Usual formation (last 5 matches)", "usual")
        self.lineup.addItem("Last XI (most recent match)", "last")
        make_searchable(self.lineup)
        row1.addWidget(self.lineup)
        self.no_create = QCheckBox("Don't create missing players")
        self.no_stats = QCheckBox("Don't adjust existing players' stats")
        self.use_ids = QCheckBox("Also use ids 4784–4999 (PES6.exe with ml5000)")
        self.instant = QCheckBox("Apply instantly after download")
        for c in (self.no_create, self.no_stats, self.use_ids, self.instant):
            row1.addWidget(c)
        row1.addStretch(1)
        v.addLayout(row1)

        row2 = QHBoxLayout()
        row2.addWidget(QLabel("League:"))
        self.league = make_searchable(QComboBox())
        self.league.setMinimumWidth(260)
        self.league.currentIndexChanged.connect(self.fill_clubs)
        row2.addWidget(self.league)
        self.q = QLineEdit()
        self.q.setPlaceholderText("Type a club name or index to filter")
        self.q.textChanged.connect(self.fill_clubs)
        row2.addWidget(self.q, 1)
        b_all = QPushButton("All")
        b_all.clicked.connect(self.select_visible)
        b_none = QPushButton("None")
        b_none.clicked.connect(self.clear_checked)
        self.b_auto_league = QPushButton("Auto")
        self.b_auto_league.setToolTip("Preview every club of the selected league (one engine run).")
        self.b_auto_league.clicked.connect(self.auto_league)
        self.b_batch = QPushButton("BATCH UPDATE CHECKED (0)")
        self.b_batch.setStyleSheet("font-weight:bold;")
        self.b_batch.clicked.connect(self.batch_update)
        for b in (b_all, b_none, self.b_auto_league, self.b_batch):
            row2.addWidget(b)
        v.addLayout(row2)

        split = QSplitter(Qt.Horizontal)
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        self.table = QTableWidget(0, len(CCOLS))
        self.table.setHorizontalHeaderLabels(CCOLS)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setColumnWidth(0, 28)
        self.table.setColumnWidth(1, 220)
        self.table.setColumnWidth(2, 44)
        self.table.setColumnWidth(3, 60)
        self.table.setColumnWidth(4, 220)
        self.table.itemChanged.connect(self._check_changed)
        lv.addWidget(self.table, 1)
        split.addWidget(left)

        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        self.pitch = TacticalPitchWidget()
        rv.addWidget(self.pitch, 1)
        self.preview_lbl = QLabel("Click Auto or Manual on any club to preview its live squad.")
        self.preview_lbl.setWordWrap(True)
        rv.addWidget(self.preview_lbl)
        self.b_apply = QPushButton("APPLY PREVIEWED CLUB TO PES 6")
        self.b_apply.setMinimumHeight(44)
        self.b_apply.setStyleSheet("QPushButton{background:#2563eb;color:white;font-weight:bold;border-radius:6px}"
                                   "QPushButton:disabled{background:#9db4e8}")
        self.b_apply.setEnabled(False)
        self.b_apply.clicked.connect(self.apply_previewed)
        rv.addWidget(self.b_apply)
        split.addWidget(right)
        split.setSizes([700, 420])
        v.addWidget(split, 1)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setFont(QFont("Consolas", 9))
        self.log.setMaximumHeight(150)
        v.addWidget(self.log)

        bottom = QHBoxLayout()
        self.exe_label = QLabel()
        self.exe_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        bottom.addWidget(self.exe_label, 1)
        self.b_stop = QPushButton("Stop")
        self.b_stop.setEnabled(False)
        self.b_stop.clicked.connect(self.stop)
        self.b_window = QPushButton("Open the full Daily Updater window")
        self.b_window.setToolTip("The engine's own window: AI import, Flashscore, more options.")
        self.b_window.clicked.connect(self.open_window)
        bottom.addWidget(self.b_stop)
        bottom.addWidget(self.b_window)
        v.addLayout(bottom)
        self.save_field = QLineEdit(readOnly=True)  # option file in use (from the top bar)
        self.save_field.hide()
        self.refresh_exe()

    # ------------------------------------------------------------------ engine
    def refresh_exe(self) -> Optional[str]:
        exe = find_daily_exe()
        if exe:
            self.exe_label.setText(f"<small>Engine: {exe}</small>")
        else:
            self.exe_label.setText(
                f"<small><b>{EXE_NAME} not found.</b> The release .exe carries it inside. From source: "
                "<code>cd daily-updater &amp;&amp; cargo build --release -p pes6-app</code>, or set "
                "<code>PES6_DAILY_EXE</code>.</small>")
        return exe

    def _start(self, args: list[str], job: dict) -> bool:
        exe = self.refresh_exe()
        if not exe:
            QMessageBox.warning(self, "Daily Updater", f"{EXE_NAME} not found (see the note at the bottom).")
            return False
        if self.proc is not None:
            QMessageBox.information(self, "Daily Updater", "The updater is still running.")
            return False
        self.job = job
        self._out = ""
        if job.get("kind") != "inspect":
            self.log.appendPlainText("$ " + " ".join([os.path.basename(exe)] + args))
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.ProcessChannelMode.SeparateChannels)
        self.proc.readyReadStandardOutput.connect(self._read)
        self.proc.readyReadStandardError.connect(self._read_err)
        self.proc.finished.connect(self._finished)
        self._set_running(True)
        self.proc.start(exe, args)
        return True

    def _read(self):
        if self.proc is None:
            return
        data = bytes(self.proc.readAllStandardOutput()).decode("utf-8", errors="replace")
        self._out += data
        if self.job.get("kind") != "inspect":
            self.log.moveCursor(self.log.textCursor().MoveOperation.End)
            self.log.insertPlainText(data)
            self.log.ensureCursorVisible()

    def _read_err(self):
        if self.proc is None:
            return
        data = bytes(self.proc.readAllStandardError()).decode("utf-8", errors="replace")
        self.log.moveCursor(self.log.textCursor().MoveOperation.End)
        self.log.insertPlainText(data)

    def _finished(self, code, _status):
        self._read()
        self._read_err()
        job, out = self.job, self._out
        self.proc = None
        self.job = {}
        self._set_running(False)
        kind = job.get("kind")
        if code != 0:
            self.log.appendPlainText(f"[finished, exit code {code}]\n")
            return
        if kind == "inspect":
            self.load_inspect_json(out)
            return
        self.log.appendPlainText("[finished]\n")
        if job.get("json") and os.path.isfile(job["json"]):
            try:
                with open(job["json"], encoding="utf-8") as fh:
                    self.show_report(json.load(fh), job)
            except (OSError, ValueError) as exc:
                self.log.appendPlainText(f"[could not read the engine's report: {exc}]")
        if job.get("writes") and self.main is not None:
            self.log.appendPlainText("[reloading the option file]")
            self.main.reload_session()

    def _set_running(self, on: bool):
        for b in (self.b_batch, self.b_auto_league):
            b.setEnabled(not on)
        self.b_apply.setEnabled(not on and self.previewed is not None)
        self.b_stop.setEnabled(on)
        for r in range(self.table.rowCount()):
            for c in (5, 6):
                w = self.table.cellWidget(r, c)
                if w is not None:
                    w.setEnabled(not on)

    def stop(self):
        if self.proc is not None:
            self.proc.kill()
            self.proc.waitForFinished(2000)

    def is_busy(self) -> bool:
        """True only while the engine may be writing the option file (reading/previewing can just be stopped)."""
        return self.proc is not None and bool(self.job.get("writes"))

    def open_window(self):
        exe = self.refresh_exe()
        if not exe:
            QMessageBox.warning(self, "Daily Updater", f"{EXE_NAME} not found (see the note at the bottom).")
            return
        if not QProcess.startDetached(exe, []):
            QMessageBox.warning(self, "Daily Updater", f"Could not start {exe}.")

    # ------------------------------------------------------------------ session / clubs
    def on_session_loaded(self) -> None:
        s = getattr(self.main, "session", None)
        self.save_field.setText(s.of_path if s and s.of else "")
        settings = getattr(self.main, "settings", {}) or {}
        self.manual = {}
        self.previewed = None
        self.pitch.set_snapshot(None)
        self.b_apply.setEnabled(False)
        saved = settings.get("daily_fotmob", {})
        self._saved_links = dict(saved) if isinstance(saved, dict) else {}
        if self.save_field.text() and self.proc is None and find_daily_exe():
            self._start(["inspect", "--save", self.save_field.text(), "--json"], {"kind": "inspect"})

    def load_inspect_json(self, text: str) -> None:
        """Fills the league selector and club table from `inspect --json`."""
        try:
            data = json.loads(text.strip().splitlines()[-1] if text.strip() else "{}")
        except (ValueError, IndexError) as exc:
            self.log.appendPlainText(f"[could not read the club list: {exc}]")
            return
        self.leagues = data.get("leagues", [])
        self.clubs = {c["index"]: dict(c, league=lg.get("name", "")) for lg in self.leagues for c in lg.get("clubs", [])}
        for idx, c in self.clubs.items():
            link = self._saved_links.get(c["name"].strip().lower())
            if link:
                self.manual[idx] = link
        self.checked &= set(self.clubs)
        self.league.blockSignals(True)
        self.league.clear()
        self.league.addItem("All leagues", ALL)
        for k, lg in enumerate(self.leagues):
            self.league.addItem(f"{lg.get('name', '')} ({len(lg.get('clubs', []))})", k)
        self.league.blockSignals(False)
        self.log.appendPlainText(
            f"Option file: {data.get('clubs', 0)} clubs, {data.get('named_players', 0)} players, "
            f"{data.get('free_slots', 0)} free slots for new players.")
        self.fill_clubs()

    def fill_clubs(self, *_a) -> None:
        key = self.league.currentData()
        q = self.q.text().strip().lower()
        if isinstance(key, int) and 0 <= key < len(self.leagues):
            idxs = [c["index"] for c in self.leagues[key].get("clubs", [])]
        else:
            idxs = sorted(self.clubs)
        rows = [i for i in idxs if not q or q in self.clubs[i]["name"].lower() or q == str(i)]
        self.rows = rows
        self.table.blockSignals(True)
        self.table.setRowCount(len(rows))
        for r, idx in enumerate(rows):
            c = self.clubs[idx]
            chk = QTableWidgetItem()
            chk.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled)
            chk.setCheckState(Qt.Checked if idx in self.checked else Qt.Unchecked)
            self.table.setItem(r, 0, chk)
            if idx in self.manual:
                fm, col = f"manual: {self.manual[idx]}", "#4fc3f7"
            elif c.get("fotmob_id") and not c.get("needs_review"):
                fm, col = f"✓ #{c['fotmob_id']} {c.get('fotmob_name') or ''}", None
            elif c.get("fotmob_id"):
                fm, col = f"⚠ check #{c['fotmob_id']} {c.get('fotmob_name') or ''}", "#e67e22"
            else:
                fm, col = "searched by name", "#888888"
            for col_i, txt in ((1, c["name"]), (2, idx), (3, c.get("players", 0)), (4, fm)):
                it = QTableWidgetItem(str(txt))
                if col_i == 4 and col:
                    it.setForeground(QColor(col))
                self.table.setItem(r, col_i, it)
            b_auto = QPushButton("Auto")
            b_auto.clicked.connect(lambda _=False, i=idx: self.auto_club(i))
            b_man = QPushButton("Manual")
            b_man.clicked.connect(lambda _=False, i=idx: self.manual_club(i))
            self.table.setCellWidget(r, 5, b_auto)
            self.table.setCellWidget(r, 6, b_man)
        self.table.blockSignals(False)
        self._update_batch_label()

    def _check_changed(self, item: QTableWidgetItem) -> None:
        if item.column() != 0 or not (0 <= item.row() < len(self.rows)):
            return
        idx = self.rows[item.row()]
        if item.checkState() == Qt.Checked:
            self.checked.add(idx)
        else:
            self.checked.discard(idx)
        self._update_batch_label()

    def _update_batch_label(self) -> None:
        self.b_batch.setText(f"BATCH UPDATE CHECKED ({len(self.checked)})")

    def select_visible(self) -> None:
        self.checked |= set(self.rows)
        self.fill_clubs()

    def clear_checked(self) -> None:
        self.checked.clear()
        self.fill_clubs()

    # ------------------------------------------------------------------ actions
    def _run_args(self, club_ids: list[int], preview: bool, json_path: str = "") -> list[str]:
        manual = {i: self.manual[i] for i in club_ids if i in self.manual}
        return build_run_args(
            self.save_field.text(), "", preview, self.no_create.isChecked(), self.no_stats.isChecked(),
            self.lineup.currentData() == "last", self.use_ids.isChecked(),
            club_ids=club_ids, fotmob_ids=manual, json_path=json_path)

    def _can_write(self) -> bool:
        if not self.save_field.text().strip():
            QMessageBox.information(self, "Daily Updater", "Open the option file at the top of the window first.")
            return False
        if self.main is not None and self.main.any_dirty():
            QMessageBox.information(self, "Daily Updater",
                                    "There are unsaved changes in the option file. Press Save All first.")
            return False
        return True

    def _preview(self, club_ids: list[int], label: str) -> None:
        if not self.save_field.text().strip():
            QMessageBox.information(self, "Daily Updater", "Open the option file at the top of the window first.")
            return
        path = os.path.join(self._tmp, "preview.json")
        try:
            os.remove(path)
        except OSError:
            pass
        self.preview_lbl.setText(f"Downloading {label}...")
        self._start(self._run_args(club_ids, True, path), {"kind": "preview", "clubs": club_ids, "json": path})

    def auto_club(self, idx: int) -> None:
        self._preview([idx], self.clubs.get(idx, {}).get("name", str(idx)))

    def manual_club(self, idx: int) -> None:
        name = self.clubs.get(idx, {}).get("name", str(idx))
        text, ok = QInputDialog.getText(self, "Manual source", f"Paste the FotMob team link or id for {name}:",
                                        text=self.manual.get(idx, ""))
        if not ok:
            return
        text = text.strip().replace(",", "")
        if not text:
            self.manual.pop(idx, None)
        else:
            self.manual[idx] = text
            if self.main is not None:
                links = self.main.settings.setdefault("daily_fotmob", {})
                links[name.strip().lower()] = text
                self._saved_links[name.strip().lower()] = text
                from ..core.session import save_settings
                save_settings(self.main.settings)
        self.fill_clubs()
        if text:
            self._preview([idx], name)

    def auto_league(self) -> None:
        key = self.league.currentData()
        if not (isinstance(key, int) and 0 <= key < len(self.leagues)):
            QMessageBox.information(self, "Daily Updater", "Select a league first.")
            return
        ids = [c["index"] for c in self.leagues[key].get("clubs", [])]
        self._preview(ids, self.leagues[key].get("name", "the league"))

    def show_report(self, report: dict, job: dict) -> None:
        snaps = {s.get("club_index"): s for s in report.get("club_previews", [])}
        clubs = job.get("clubs") or []
        first = next((snaps[i] for i in clubs if i in snaps), None)
        self.pitch.set_snapshot(first)
        warn = len(report.get("warnings", []))
        summary = (f"{len(report.get('transfers_applied', []))} transfers, "
                   f"{len(report.get('players_created', []))} new players, "
                   f"{len(report.get('stats_updated', []))} stats, "
                   f"{len(report.get('formations_updated', []))} formations"
                   + (f", {warn} warnings" if warn else ""))
        if job.get("kind") == "preview":
            if first is None:
                self.previewed = None
                self.preview_lbl.setText("The engine returned no squad for this club (see the log).")
            else:
                self.previewed = first.get("club_index")
                more = f" (+{len(snaps) - 1} more clubs in the log)" if len(snaps) > 1 else ""
                self.preview_lbl.setText(f"Preview of {first.get('club_name')}: {first.get('formation') or '?'} "
                                         f"from {first.get('source') or 'live data'}. {summary}{more}.")
            self.b_apply.setEnabled(self.previewed is not None)
            if self.instant.isChecked() and self.previewed is not None:
                self.apply_previewed(confirm=False)
        else:
            self.preview_lbl.setText(f"Applied: {summary}. Backup: {report.get('backup_path') or '-'}")

    def apply_previewed(self, confirm: bool = True) -> None:
        if self.previewed is None or not self._can_write():
            return
        name = self.clubs.get(self.previewed, {}).get("name", str(self.previewed))
        if confirm and QMessageBox.question(
                self, "Daily Updater", f"Write {name}'s live squad into the option file? PES 6 must be closed. "
                "A backup is made first.") != QMessageBox.StandardButton.Yes:
            return
        path = os.path.join(self._tmp, "apply.json")
        self._start(self._run_args([self.previewed], False, path),
                    {"kind": "apply", "clubs": [self.previewed], "json": path, "writes": True})

    def batch_update(self) -> None:
        if not self.checked:
            QMessageBox.information(self, "Daily Updater", "Tick the clubs to update first.")
            return
        if not self._can_write():
            return
        if QMessageBox.question(
                self, "Daily Updater", f"Update {len(self.checked)} club(s) in the option file? PES 6 must be "
                "closed. A backup is made first.") != QMessageBox.StandardButton.Yes:
            return
        ids = sorted(self.checked)
        path = os.path.join(self._tmp, "batch.json")
        self._start(self._run_args(ids, False, path), {"kind": "batch", "clubs": ids, "json": path, "writes": True})
