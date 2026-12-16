"""Adboards tab: same layout and flow as the Adboards tab of EZ MISC. EDITOR, on Kitserver 6's Stadium Server.

How PES 6 does it (kitserver6 `stadium.cpp` + manual, Conocimiento-PES6 doc 21):
- Every GDB stadium is a folder `GDB\\stadiums\\<name>` with 6 weather folders, `info.txt`, `preview.png`
  (128x64) and its adboard textures `adboards_tex\\default.bin`.
- `GDB\\stadiums\\map.txt` gives a team its HOME stadium (`<team id>,"<folder>"`): in "home team" mode
  Stadium Server loads that stadium, and its adboards, for the home team. That is PES 6's "adboards per club".
- Here: left = teams (league filter, type to search) with their home stadium; right = stadiums with preview,
  info and the adboards file. Assign (double-click) changes the home stadium; *Save adboards* / *Save All*
  write map.txt (old lines are commented out, never deleted; backup map.txt.bak-<date>).
- Adboard files: export / replace `adboards_tex\\default.bin`, or copy it to another stadium (written at once,
  with a backup).
"""

from __future__ import annotations

import datetime
import os
import shutil
from pathlib import Path

from PIL import Image
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QImage, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from pes6stealer import optionfile as of_mod
from pes6stealer.gdb import auto_gdb, child

from ..core.leagues import read_club_leagues
from ..searchable import make_searchable

TCOLS = ["Team", "Id", "Home stadium (adboards)"]
SCOLS = ["Stadium", "Adboards file", "City", "Capacity"]
ALL_LEAGUES = "all"
NATIONALS = "nt"
ADBOARDS_REL = os.path.join("adboards_tex", "default.bin")
WEATHER = ("1_day_fine", "2_day_rain", "3_day_snow", "4_night_fine", "5_night_rain", "6_night_snow")


def stadiums_dir(game_dir: str) -> str | None:
    gdb = auto_gdb(game_dir) if game_dir else None
    return child(gdb, "stadiums") if gdb else None


def adboards_file(stad_dir: str | Path) -> Path | None:
    d = child(str(stad_dir), "adboards_tex")
    if not d:
        return None
    for fn in os.listdir(d):
        if fn.lower() == "default.bin":
            return Path(d) / fn
    return None


def discover_stadiums(game_dir: str) -> list[tuple[str, Path]]:
    """(folder name, folder) of every GDB stadium: a folder of GDB\\stadiums with a weather folder or
    adboards_tex. Older layouts with an `adboards` folder are listed too."""
    root = stadiums_dir(game_dir)
    if not root:
        return []
    out = []
    for name in sorted(os.listdir(root), key=str.lower):
        p = Path(root) / name
        if not p.is_dir():
            continue
        subs = {s.lower() for s in os.listdir(p)}
        if subs & {w for w in WEATHER} or "adboards_tex" in subs or "adboards" in subs:
            out.append((name, p))
    return out


# kept for older callers/tests: stadiums that have adboards
def discover_stadium_adboards(game_dir: str) -> list[tuple[str, Path]]:
    out = []
    for name, p in discover_stadiums(game_dir):
        f = adboards_file(p)
        if f is not None:
            out.append((name, f.parent))
        else:
            d = child(str(p), "adboards")
            if d:
                out.append((name, Path(d)))
    return out


def read_info(stad_dir: Path) -> dict[str, str]:
    """info.txt of a stadium (built, capacity, city)."""
    f = None
    for fn in os.listdir(stad_dir):
        if fn.lower() == "info.txt":
            f = stad_dir / fn
    out: dict[str, str] = {}
    if f is None:
        return out
    try:
        text = f.read_bytes().decode("cp1252", errors="replace")
    except OSError:
        return out
    for line in text.splitlines():
        line = line.split("#", 1)[0]
        if "=" in line:
            k, v = line.split("=", 1)
            out[k.strip().lower()] = v.strip().strip('"')
    return out


def _pil_to_pixmap(img: Image.Image) -> QPixmap:
    rgba = img.convert("RGBA")
    q = QImage(rgba.tobytes("raw", "RGBA"), rgba.width, rgba.height, rgba.width * 4, QImage.Format.Format_RGBA8888)
    return QPixmap.fromImage(q.copy())


class AdboardsTab(QWidget):
    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.game_dir = ""
        self.stadiums: list[tuple[str, Path]] = []
        self.home: dict[int, str] = {}       # team id -> stadium folder, as in map.txt on disk
        self.pending: dict[int, str | None] = {}  # team id -> new folder (None = no home stadium)
        self.team_names: list[str] = []
        self.leagues: list[tuple[str, list[int]]] = []
        self.trows: list[int] = []
        self.srows: list[int] = []

        v = QVBoxLayout(self)
        info = QLabel(
            "PES 6 shows the adboards of the stadium where the match is played. With Kitserver's Stadium Server, a "
            "team can have a HOME stadium (GDB\\stadiums\\map.txt): when the stadium mode is \"home team\", that "
            "stadium and its adboards are used. Select a team on the left, a stadium on the right and press Assign "
            "(or double-click). Written to map.txt with Save adboards or Save All. The adboard textures of a stadium "
            "are its adboards_tex\\default.bin: export, replace or copy it below."
        )
        info.setWordWrap(True)
        v.addWidget(info)

        top = QHBoxLayout()
        top.addWidget(QLabel("League:"))
        self.league = make_searchable(QComboBox())
        self.league.setMinimumWidth(230)
        self.league.currentIndexChanged.connect(self.fill_teams)
        top.addWidget(self.league)
        self.tq = QLineEdit()
        self.tq.setPlaceholderText("Filter by team name or id...")
        self.tq.textChanged.connect(self.fill_teams)
        top.addWidget(self.tq, 1)
        self.only_mod = QCheckBox("Only teams with a home stadium")
        self.only_mod.toggled.connect(self.fill_teams)
        top.addWidget(self.only_mod)
        v.addLayout(top)

        split = QSplitter(Qt.Horizontal)
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        self.ttable = self._table(TCOLS)
        self.ttable.setColumnWidth(0, 250)
        self.ttable.setColumnWidth(1, 60)
        lv.addWidget(self.ttable, 1)
        lb = QHBoxLayout()
        b_none = QPushButton("Use game's stadium")
        b_none.setToolTip("No home stadium: the stadium (and adboards) chosen in the game is used.")
        b_none.clicked.connect(self.clear_home)
        b_restore = QPushButton("Restore original")
        b_restore.setToolTip("Undo the unsaved change of the selected team.")
        b_restore.clicked.connect(self.restore_selected)
        self.b_save = QPushButton("Save adboards")
        self.b_save.clicked.connect(self.save)
        for b in (b_none, b_restore, self.b_save):
            lb.addWidget(b)
        lv.addLayout(lb)
        split.addWidget(left)

        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        self.sq = QLineEdit()
        self.sq.setPlaceholderText("Filter stadiums (e.g. Monumental, Santiago, Wembley)...")
        self.sq.textChanged.connect(self.fill_stadiums)
        self.sq.returnPressed.connect(self.assign_selected)
        rv.addWidget(self.sq)
        self.stable = self._table(SCOLS)
        self.stable.setColumnWidth(0, 230)
        self.stable.currentCellChanged.connect(self._stadium_selected)
        self.stable.cellDoubleClicked.connect(lambda *_: self.assign_selected())
        rv.addWidget(self.stable, 1)
        self.preview = QLabel("Select a stadium to see its preview.png.")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumHeight(140)
        rv.addWidget(self.preview)
        rb = QHBoxLayout()
        b_assign = QPushButton("← Assign to selected")
        b_assign.clicked.connect(self.assign_selected)
        b_exp = QPushButton("Export adboards...")
        b_exp.clicked.connect(self._export_file)
        b_rep = QPushButton("Replace adboards...")
        b_rep.setToolTip("Replace adboards_tex\\default.bin of this stadium (written now, with a backup).")
        b_rep.clicked.connect(self._replace_file)
        b_copy = QPushButton("Copy adboards to...")
        b_copy.setToolTip("Copy this stadium's adboards_tex\\default.bin to another stadium (written now, with a backup).")
        b_copy.clicked.connect(self._copy_to_stadium)
        b_open = QPushButton("Open folder")
        b_open.clicked.connect(self._open_folder)
        for b in (b_assign, b_exp, b_rep, b_copy, b_open):
            rb.addWidget(b)
        rv.addLayout(rb)
        self.count_lbl = QLabel("")
        rv.addWidget(self.count_lbl)
        split.addWidget(right)
        split.setSizes([650, 550])
        v.addWidget(split, 1)

        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(110)
        v.addWidget(self.log)

    @staticmethod
    def _table(cols) -> QTableWidget:
        t = QTableWidget(0, len(cols))
        t.setHorizontalHeaderLabels(cols)
        t.setSelectionBehavior(QAbstractItemView.SelectRows)
        t.setSelectionMode(QAbstractItemView.SingleSelection)
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        t.horizontalHeader().setStretchLastSection(True)
        return t

    # --- session
    def on_session_loaded(self) -> None:
        s = self.main.session
        self.game_dir = s.game_dir if s else ""
        self.pending.clear()
        self.stadiums = discover_stadiums(self.game_dir) if self.game_dir else []
        self.home = {}
        if s and s.gdb is not None:
            s.gdb.invalidate()
            for tid in range(256):
                f = s.gdb.mapped("stadiums", tid)
                if f:
                    self.home[tid] = f
        self.team_names = []
        of, gdb = (s.of, s.gdb) if s else (None, None)
        for idx in range(204):
            if idx < 64:
                name = of_mod.national_name(of, idx, gdb) if of else f"Nation {idx}"
            else:
                ci = idx - 64
                name = (of.club_name(ci).strip() if of else "") or (
                    of_mod.folder_name(gdb.mapped("uni", idx)) if gdb else "") or f"Club {ci}"
            self.team_names.append(name)
        self.leagues = read_club_leagues(s.exe_path) if s else []
        self.league.blockSignals(True)
        self.league.clear()
        self.league.addItem("All teams", ALL_LEAGUES)
        self.league.addItem("National teams", NATIONALS)
        for k, (label, lis) in enumerate(self.leagues):
            self.league.addItem(f"{label}: {self.team_names[64 + lis[0]]}...", k)
        self.league.blockSignals(False)
        if self.game_dir:
            self.log.append(f"{len(self.stadiums)} GDB stadium(s), {len(self.home)} team(s) with a home stadium "
                            "in GDB\\stadiums\\map.txt.")
        self.fill_teams()
        self.fill_stadiums()

    @property
    def dirty(self) -> bool:
        return bool(self.pending)

    def current_home(self, tid: int) -> str | None:
        return self.pending[tid] if tid in self.pending else self.home.get(tid)

    # --- left: teams
    def _league_ids(self) -> list[int]:
        key = self.league.currentData()
        if key == NATIONALS:
            return list(range(64))
        if isinstance(key, int) and 0 <= key < len(self.leagues):
            return [64 + li for li in self.leagues[key][1]]
        return list(range(len(self.team_names)))

    def fill_teams(self, *_a) -> None:
        cur = self._team()
        q = self.tq.text().strip().lower()
        rows = []
        for tid in self._league_ids():
            name = self.team_names[tid]
            if q and q not in name.lower() and q != str(tid):
                continue
            if self.only_mod.isChecked() and not self.current_home(tid):
                continue
            rows.append(tid)
        self.trows = rows
        self.ttable.setRowCount(len(rows))
        names = {n for n, _ in self.stadiums}
        for r, tid in enumerate(rows):
            home = self.current_home(tid)
            txt = home or "game's choice"
            if home and home not in names:
                txt += "  (folder missing)"
            for c, val in enumerate((self.team_names[tid], tid, txt)):
                it = QTableWidgetItem(str(val))
                if tid in self.pending:
                    it.setForeground(QColor("#4fc3f7"))
                elif home and home not in names:
                    it.setForeground(QColor("#ff6b6b"))
                self.ttable.setItem(r, c, it)
        if cur in rows:
            self.ttable.selectRow(rows.index(cur))
        elif rows:
            self.ttable.selectRow(0)

    def _team(self) -> int | None:
        r = self.ttable.currentRow()
        return self.trows[r] if 0 <= r < len(self.trows) else None

    # --- right: stadiums
    def fill_stadiums(self, *_a) -> None:
        q = self.sq.text().strip().lower()
        rows = [i for i, (n, _p) in enumerate(self.stadiums) if not q or q in n.lower()]
        self.srows = rows
        self.stable.setRowCount(len(rows))
        for r, i in enumerate(rows):
            name, p = self.stadiums[i]
            f = adboards_file(p)
            info = read_info(p)
            vals = (name, f"{f.stat().st_size:,} B" if f else "none", info.get("city", ""), info.get("capacity", ""))
            for c, val in enumerate(vals):
                it = QTableWidgetItem(str(val))
                if f is None:
                    it.setForeground(QColor("#888888"))
                self.stable.setItem(r, c, it)
        self.count_lbl.setText(f"{len(rows)} stadiums")
        if rows:
            self.stable.selectRow(0)

    def _stadium(self) -> tuple[str, Path] | None:
        r = self.stable.currentRow()
        return self.stadiums[self.srows[r]] if 0 <= r < len(self.srows) else None

    def _stadium_selected(self, *_a) -> None:
        st = self._stadium()
        self.preview.clear()
        if not st:
            return
        name, p = st
        prev = next((p / fn for fn in os.listdir(p) if fn.lower() == "preview.png"), None)
        info = read_info(p)
        text = name + ("  —  " + ", ".join(f"{k} {v}" for k, v in info.items()) if info else "")
        if prev is not None:
            try:
                pm = _pil_to_pixmap(Image.open(prev))
                self.preview.setPixmap(pm.scaled(256, 128, Qt.KeepAspectRatio, Qt.SmoothTransformation))
                self.preview.setToolTip(text)
                return
            except Exception:
                pass
        self.preview.setText(text + "\n(no preview.png)")

    # --- edits
    def _set(self, tid: int, folder: str | None, why: str) -> None:
        if folder == self.home.get(tid):
            self.pending.pop(tid, None)
        else:
            self.pending[tid] = folder
        self.log.append(f"{self.team_names[tid]} [{tid}]: {why}. Press Save adboards or Save All.")
        self.fill_teams()

    def assign_selected(self) -> None:
        tid, st = self._team(), self._stadium()
        if tid is None or st is None:
            self.main.set_status("Select a team on the left and a stadium on the right.")
            return
        self._set(tid, st[0], f"home stadium {st[0]}")

    def clear_home(self) -> None:
        tid = self._team()
        if tid is not None:
            self._set(tid, None, "no home stadium (game's choice)")

    def restore_selected(self) -> None:
        tid = self._team()
        if tid is not None and tid in self.pending:
            self.pending.pop(tid)
            self.log.append(f"{self.team_names[tid]} [{tid}]: back to {self.home.get(tid) or 'game choice'}.")
            self.fill_teams()

    def save(self) -> bool:
        """Writes GDB\\stadiums\\map.txt (old lines commented out, backup). Also called by Save All."""
        s = self.main.session
        if not self.pending or not s or s.gdb is None:
            return False
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        add = [f'{tid},"{folder}"' for tid, folder in sorted(self.pending.items()) if folder]
        s.gdb.edit_map("stadiums", set(self.pending), None, add, stamp)
        for tid, folder in self.pending.items():
            if folder:
                self.home[tid] = folder
            else:
                self.home.pop(tid, None)
        n = len(self.pending)
        self.pending.clear()
        self.log.append(f"Saved {n} home stadium(s) to GDB\\stadiums\\map.txt (backup map.txt.bak-{stamp}).")
        self.fill_teams()
        return True

    # --- adboards file (written at once)
    def _selected_file(self) -> Path | None:
        st = self._stadium()
        return adboards_file(st[1]) if st else None

    def _replace_file(self):
        st = self._stadium()
        if not st:
            return
        src, _ = QFileDialog.getOpenFileName(self, f"Adboards for {st[0]} (default.bin)", "", "Adboards BIN (*.bin);;All files (*)")
        if not src:
            return
        f = self._selected_file() or (st[1] / ADBOARDS_REL)
        f.parent.mkdir(parents=True, exist_ok=True)
        if f.exists():
            stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
            shutil.copy2(f, f.with_name(f"{f.name}.bak-{stamp}"))
        shutil.copy2(src, f)
        self.log.append(f"Replaced {st[0]}\\{ADBOARDS_REL} (written now).")
        self.fill_stadiums()

    def _export_file(self):
        f, st = self._selected_file(), self._stadium()
        if not f or not st:
            QMessageBox.information(self, "Adboards", "This stadium has no adboards_tex\\default.bin.")
            return
        dst, _ = QFileDialog.getSaveFileName(self, f"Export adboards of {st[0]}", f"{st[0]}_adboards.bin", "Adboards BIN (*.bin)")
        if dst:
            shutil.copy2(f, dst)
            self.log.append(f"Exported {dst}")

    def _copy_to_stadium(self):
        from PySide6.QtWidgets import QInputDialog

        f, st = self._selected_file(), self._stadium()
        if not f or not st or len(self.stadiums) < 2:
            return
        names = [n for n, _ in self.stadiums if n != st[0]]
        choice, ok = QInputDialog.getItem(self, "Copy adboards", "Target stadium:", names, 0, True)
        if not ok or choice not in names:
            return
        dst_dir = dict(self.stadiums)[choice]
        target = adboards_file(dst_dir) or (dst_dir / ADBOARDS_REL)
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
            shutil.copy2(target, target.with_name(f"{target.name}.bak-{stamp}"))
        shutil.copy2(f, target)
        self.log.append(f"Copied the adboards of {st[0]} to {choice} (written now).")
        self.fill_stadiums()

    def _open_folder(self):
        st = self._stadium()
        if st and st[1].is_dir():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(st[1])))
