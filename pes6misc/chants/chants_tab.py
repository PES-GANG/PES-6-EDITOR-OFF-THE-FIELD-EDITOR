"""PES 6 Chants tab: reads PES6.exe chant table (0x7AEE20) and manages 5 ADX slots via afs2fs."""

from __future__ import annotations

import datetime
import shutil
import struct
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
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

from ..core import adx
from ..core.leagues import read_club_leagues
from ..searchable import make_searchable
from ..core.session import find_pes6_exe  # noqa: F401  (re-exported for the tests)

CHANT_TABLE_OFFSET = 0x7AEE20
CHANT_TABLE_COUNT = 274
AFS_NAMES = {
    0: "0_sound.afs",
    1: "0_text.afs",
    2: "s_sound.afs",
    3: "s_text.afs",
}


def read_chant_table(exe_path: str | Path) -> list[int]:
    with open(exe_path, "rb") as fh:
        fh.seek(CHANT_TABLE_OFFSET)
        raw = fh.read(CHANT_TABLE_COUNT * 4)
    return list(struct.unpack(f"<{CHANT_TABLE_COUNT}I", raw))


def write_chant_entries(exe_path: str | Path, entries: dict[int, int]) -> Path:
    """Writes {team index: value} into the chant table, with ONE backup of PES6.exe first."""
    p = Path(exe_path)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    bak = p.with_name(f"{p.name}.bak-{stamp}")
    shutil.copy2(p, bak)
    with p.open("r+b") as fh:
        for team_idx, value in sorted(entries.items()):
            fh.seek(CHANT_TABLE_OFFSET + team_idx * 4)
            fh.write(struct.pack("<I", value & 0xFFFFFFFF))
    return bak


def original_chant_table(exe_path: str | Path) -> list[int] | None:
    """Chant table of the oldest `PES6.exe.bak-<date>` next to PES6.exe (= before any edit), or None."""
    p = Path(exe_path)
    baks = sorted(p.parent.glob(p.name + ".bak-*"))
    for b in baks:
        try:
            return read_chant_table(b)
        except (OSError, struct.error):
            continue
    return None


def generic_values(table: list[int], teams: int = 204, min_share: int = 3) -> set[int]:
    """Chant values shared by `min_share`+ teams: the generic crowd (The Den: 0_sound #480-#500)."""
    count: dict[int, int] = {}
    for v in table[:teams]:
        count[v] = count.get(v, 0) + 1
    return {v for v, n in count.items() if n >= min_share}


def write_chant_entry(exe_path: str | Path, team_idx: int, value: int) -> Path:
    return write_chant_entries(exe_path, {team_idx: value})


TCOLS = ["Team", "Id", "Chants", "Songs"]
SCOLS = ["Chants of", "Id", "Entries", "Songs"]
CCOLS = ["Slot", "Entry", "Audio"]
ALL_LEAGUES = "all"
NATIONALS = "nt"


class ChantsTab(QWidget):
    """Same layout and flow as the Chants tab of EZ MISC. EDITOR, on PES6.exe's chant table (0x7AEE20):
    each team id (0-203) points at 5 consecutive sound entries (file << 16 | entry)."""

    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.pending: dict[int, int] = {}  # team index -> new chant value, written with Save All
        self.game_dir = ""
        self.exe_path: Path | None = None
        self.table: list[int] = []
        self.disk: list[int] = []
        self.original: list[int] | None = None
        self.team_names: list[str] = []
        self.generic: set[int] = set()
        self.leagues: list[tuple[str, list[int]]] = []
        self._songs: dict[int, int] = {}
        self._sizes: dict[str, tuple[list[int], dict[int, int]]] = {}
        self.trows: list[int] = []
        self.srows: list[int] = []

        v = QVBoxLayout(self)
        info = QLabel(
            "The fans sing the 5 chants of their team: PES6.exe links every team to 5 sound entries (0_sound.afs or "
            "the language s_sound.afs...). A team without its own chants shares the generic crowd with many others. "
            "Select a team on the left, type a team on the right to find chants, press Play to hear them and Give "
            "(or double-click) to copy them to your team. Written to PES6.exe (with a backup) with Save chants or "
            "Save All. Import ADX / Mute change one song through Kitserver afs2fs."
        )
        info.setWordWrap(True)
        v.addWidget(info)

        top = QHBoxLayout()
        top.addWidget(QLabel("League:"))
        self.league = make_searchable(QComboBox())
        self.league.setMinimumWidth(260)
        self.league.currentIndexChanged.connect(self.fill_teams)
        top.addWidget(self.league)
        self.tq = QLineEdit()
        self.tq.setPlaceholderText("Type a team name or id to filter")
        self.tq.textChanged.connect(self.fill_teams)
        top.addWidget(self.tq, 1)
        self.only_missing = QCheckBox("Only teams without chants")
        self.only_missing.toggled.connect(self.fill_teams)
        top.addWidget(self.only_missing)
        v.addLayout(top)

        split = QSplitter(Qt.Horizontal)
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        self.ttable = self._table(TCOLS)
        self.ttable.setColumnWidth(0, 230)
        self.ttable.setColumnWidth(2, 210)
        self.ttable.currentCellChanged.connect(self._team_selected)
        lv.addWidget(self.ttable, 1)
        lv.addWidget(QLabel("Songs of the selected team:"))
        self.ctable = self._table(CCOLS)
        self.ctable.setColumnWidth(1, 200)
        self.ctable.setMaximumHeight(190)
        self.ctable.cellDoubleClicked.connect(lambda *_: self.play_team_song())
        lv.addWidget(self.ctable)
        lb = QHBoxLayout()
        b_play = QPushButton("▶ Play song")
        b_play.clicked.connect(self.play_team_song)
        b_stop = QPushButton("■ Stop")
        b_stop.clicked.connect(adx.stop_playback)
        b_imp = QPushButton("Import ADX...")
        b_imp.setToolTip("Replace the selected song with your own .adx through Kitserver afs2fs (written now).")
        b_imp.clicked.connect(self._import_adx)
        b_mute = QPushButton("Mute song")
        b_mute.setToolTip("Silence the selected song through Kitserver afs2fs (a 72-byte empty ADX, written now).")
        b_mute.clicked.connect(self._mute_slot)
        b_rm = QPushButton("Remove chants")
        b_rm.setToolTip("The team goes back to the generic crowd (the chants most teams share).")
        b_rm.clicked.connect(self.remove)
        b_orig = QPushButton("Restore original")
        b_orig.setToolTip("Put back what PES6.exe had for this team before it was first edited here "
                          "(oldest PES6.exe.bak-<date>), or what it has on disk.")
        b_orig.clicked.connect(self.restore)
        self.b_save = QPushButton("Save chants")
        self.b_save.clicked.connect(self.save)
        for b in (b_play, b_stop, b_imp, b_mute, b_rm, b_orig, self.b_save):
            lb.addWidget(b)
        lv.addLayout(lb)
        split.addWidget(left)

        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        self.sq = QLineEdit()
        self.sq.setPlaceholderText("Type a team or id to find chants (e.g. COLO, BOCA, 139)")
        self.sq.textChanged.connect(self.fill_sources)
        self.sq.returnPressed.connect(self.give)
        rv.addWidget(self.sq)
        self.stable = self._table(SCOLS)
        self.stable.setColumnWidth(0, 230)
        self.stable.cellDoubleClicked.connect(lambda *_: self.give())
        rv.addWidget(self.stable, 1)
        rb = QHBoxLayout()
        b_splay = QPushButton("▶ Play")
        b_splay.setToolTip("Play the first song of these chants.")
        b_splay.clicked.connect(self.play_source)
        b_give = QPushButton("← Give these chants to selected team")
        b_give.clicked.connect(self.give)
        rb.addWidget(b_splay)
        rb.addWidget(b_give)
        self.count_lbl = QLabel("")
        rb.addWidget(self.count_lbl, 1)
        rv.addLayout(rb)
        split.addWidget(right)
        split.setSizes([700, 500])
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

    # --- save
    @property
    def dirty(self) -> bool:
        return bool(self.pending)

    def save(self) -> bool:
        """Writes the pending chant changes into PES6.exe (backup next to it). Also called by Save All."""
        if not self.pending or not self.exe_path:
            return False
        bak = write_chant_entries(self.exe_path, self.pending)
        if self.original is None:
            self.original = list(self.disk)
        for idx, val in self.pending.items():
            self.disk[idx] = val
        self.pending.clear()
        self.log.append(f"Saved chants into {self.exe_path.name} (backup: {bak.name}).")
        self.fill_teams()
        return True

    # --- names / values
    @staticmethod
    def split(val: int) -> tuple[str, int]:
        return AFS_NAMES.get((val >> 16) & 0xFFFF, "0_sound.afs"), val & 0xFFFF

    def describe(self, val: int) -> str:
        afs_name, entry = self.split(val)
        return f"{afs_name} #{entry}-{entry + 4}"

    def _size(self, afs_name: str, entry: int) -> int:
        """Size of a sound entry from the AFS table / afs2fs folder, without reading the audio."""
        if afs_name not in self._sizes:
            from ..core.callnames import Commentary
            com = Commentary(self.game_dir, afs_name)
            self._sizes[afs_name] = (com.sizes, com.overrides)
        sizes, overrides = self._sizes[afs_name]
        if entry in overrides:
            return overrides[entry]
        return sizes[entry] if 0 <= entry < len(sizes) else 0

    def songs(self, val: int) -> int:
        """How many of the 5 entries have audio (more than an empty 72-byte ADX)."""
        if val not in self._songs:
            afs_name, entry = self.split(val)
            self._songs[val] = sum(1 for k in range(5) if self._size(afs_name, entry + k) > 72) if self.game_dir else 0
        return self._songs[val]

    def has_own(self, idx: int) -> bool:
        val = self.table[idx]
        return val not in self.generic and self.songs(val) > 0

    def shared_with(self, idx: int) -> list[int]:
        return [i for i, v in enumerate(self.table[:204]) if v == self.table[idx] and i != idx]

    # --- session
    def on_session_loaded(self) -> None:
        s = self.main.session
        self.game_dir = s.game_dir if s else ""
        self.exe_path = s.exe_path if s else None
        self.pending.clear()
        self._songs.clear()
        self._sizes.clear()
        self.table, self.disk, self.team_names = [], [], []
        self.original = None
        self.ttable.setRowCount(0)
        self.ctable.setRowCount(0)
        self.stable.setRowCount(0)
        self.league.blockSignals(True)
        self.league.clear()
        self.league.blockSignals(False)
        if not self.exe_path:
            self.log.append("PES6.exe not found in the game folder: chants can't be read.")
            return
        try:
            self.table = read_chant_table(self.exe_path)
        except Exception as exc:
            self.log.append(f"Could not read the chant table: {exc}")
            return
        self.disk = list(self.table)
        self.original = original_chant_table(self.exe_path)
        self.generic = generic_values(self.table)
        of, gdb = s.of, s.gdb
        for idx in range(204):
            if idx < 64:
                name = of_mod.national_name(of, idx, gdb) if of else f"Nation {idx}"
            else:
                ci = idx - 64
                name = (of.club_name(ci).strip() if of else "") or (
                    of_mod.folder_name(gdb.mapped("uni", idx)) if gdb else "") or f"Club {ci}"
            self.team_names.append(name)
        self.leagues = read_club_leagues(self.exe_path)
        self.league.blockSignals(True)
        self.league.addItem("All teams", ALL_LEAGUES)
        self.league.addItem("National teams", NATIONALS)
        for k, (label, lis) in enumerate(self.leagues):
            first = self.team_names[64 + lis[0]] if lis else ""
            self.league.addItem(f"{label}: {first}...", k)
        self.league.blockSignals(False)
        own = sum(1 for i in range(204) if self.has_own(i))
        self.log.append(f"{self.exe_path.name}: {own} of 204 teams have their own chants; the rest share the generic crowd.")
        self.fill_teams()
        self.fill_sources()

    # --- left: teams
    def _league_ids(self) -> list[int]:
        key = self.league.currentData()
        if key == NATIONALS:
            return list(range(64))
        if isinstance(key, int) and 0 <= key < len(self.leagues):
            return [64 + li for li in self.leagues[key][1]]
        return list(range(204))

    def fill_teams(self, *_a) -> None:
        cur = self._team()
        q = self.tq.text().strip().lower()
        rows = []
        for idx in self._league_ids():
            if idx >= len(self.table):
                continue
            name = self.team_names[idx]
            if q and q not in name.lower() and q != str(idx):
                continue
            own = self.has_own(idx)
            if self.only_missing.isChecked() and own:
                continue
            rows.append((idx, name, own))
        self.ttable.setRowCount(len(rows))
        self.trows = []
        for r, (idx, name, own) in enumerate(rows):
            val = self.table[idx]
            changed = val != self.disk[idx]
            what = self.describe(val) + ("" if own else "  (generic)")
            for c, txt in enumerate((name, idx, what, self.songs(val))):
                it = QTableWidgetItem(str(txt))
                if changed:
                    it.setForeground(QColor("#4fc3f7"))
                elif not own:
                    it.setForeground(QColor("#ff6b6b"))
                self.ttable.setItem(r, c, it)
            self.trows.append(idx)
        if cur in self.trows:
            self.ttable.selectRow(self.trows.index(cur))
        elif self.trows:
            self.ttable.selectRow(0)

    def _team(self) -> int | None:
        r = self.ttable.currentRow()
        return self.trows[r] if 0 <= r < len(self.trows) else None

    def _team_selected(self, *_a) -> None:
        self.ctable.setRowCount(0)
        idx = self._team()
        if idx is None:
            return
        afs_name, entry = self.split(self.table[idx])
        self.ctable.setRowCount(5)
        for k in range(5):
            raw, src = adx.read_sound_entry(self.game_dir, afs_name, entry + k) if self.game_dir else (None, "missing")
            if raw is None:
                audio, col = "missing", "#ff6b6b"
            elif adx.is_silent_adx(raw) or len(raw) <= 72:
                audio, col = f"empty ({src})", "#888888"
            else:
                audio, col = f"✓ {len(raw):,} B ({src})", None
            for c, txt in enumerate((f"Chant {k + 1}", f"{afs_name} #{entry + k}", audio)):
                it = QTableWidgetItem(txt)
                it.setData(Qt.UserRole, (afs_name, entry + k))
                if col:
                    it.setForeground(QColor(col))
                self.ctable.setItem(k, c, it)
        self.ctable.selectRow(0)

    # --- right: chant sources (teams that have their own chants)
    def fill_sources(self, *_a) -> None:
        q = self.sq.text().strip().lower()
        rows = []
        seen = set()
        for idx in range(min(204, len(self.table))):
            if not self.has_own(idx):
                continue
            name = self.team_names[idx]
            if q and q not in name.lower() and q != str(idx):
                continue
            val = self.table[idx]
            if val in seen and not q:
                continue
            seen.add(val)
            rows.append(idx)
        self.stable.setRowCount(len(rows))
        self.srows = rows
        for r, idx in enumerate(rows):
            val = self.table[idx]
            for c, txt in enumerate((self.team_names[idx], idx, self.describe(val), self.songs(val))):
                self.stable.setItem(r, c, QTableWidgetItem(str(txt)))
        self.count_lbl.setText(f"{len(rows)} teams with their own chants")
        if rows:
            self.stable.selectRow(0)

    def _source(self) -> int | None:
        r = self.stable.currentRow()
        return self.srows[r] if 0 <= r < len(self.srows) else None

    # --- edits
    def _set(self, idx: int, val: int, why: str) -> None:
        self.table[idx] = val
        if val == self.disk[idx]:
            self.pending.pop(idx, None)
        else:
            self.pending[idx] = val
        self.log.append(f"{self.team_names[idx]} [{idx}]: {why} ({self.describe(val)}). Press Save chants or Save All.")
        self.fill_teams()
        self._team_selected()

    def give(self) -> None:
        idx, src = self._team(), self._source()
        if idx is None or src is None:
            self.main.set_status("Select a team on the left and chants on the right.")
            return
        self._set(idx, self.table[src], f"chants of {self.team_names[src]}")

    def remove(self) -> None:
        idx = self._team()
        if idx is None or not self.generic:
            return
        count: dict[int, int] = {}
        for v in self.table[:204]:
            if v in self.generic:
                count[v] = count.get(v, 0) + 1
        crowd = max(count.items(), key=lambda kv: kv[1])[0]
        self._set(idx, crowd, "generic crowd")

    def restore(self) -> None:
        idx = self._team()
        if idx is None:
            return
        base = self.original if self.original is not None else self.disk
        self._set(idx, base[idx], "original chants")

    # --- afs2fs (written at once)
    def _selected_slot_info(self) -> tuple[str, int] | None:
        r = self.ctable.currentRow()
        it = self.ctable.item(r, 0) if r >= 0 else None
        return it.data(Qt.UserRole) if it else None

    def _warn_shared(self, idx: int) -> bool:
        others = self.shared_with(idx)
        if not others:
            return True
        names = ", ".join(self.team_names[i] for i in others[:8]) + (" ..." if len(others) > 8 else "")
        return QMessageBox.question(
            self, "Chants", f"These songs are shared with {len(others)} other team(s) ({names}). Change them for "
            "all of them?") == QMessageBox.StandardButton.Yes

    def _import_adx(self):
        info, idx = self._selected_slot_info(), self._team()
        if not info or not self.game_dir or idx is None or not self._warn_shared(idx):
            return
        afs_name, entry = info
        f, _ = QFileDialog.getOpenFileName(self, "Select CRI ADX chant", "", "CRI ADX (*.adx);;All files (*)")
        if not f:
            return
        try:
            out = adx.write_afs2fs_adx(self.game_dir, afs_name, entry, Path(f).read_bytes())
        except Exception as exc:
            QMessageBox.critical(self, "Import failed", str(exc))
            return
        self._songs.clear()
        self._sizes.clear()
        self.log.append(f"Wrote afs2fs chant {out} (written now).")
        self.fill_teams()
        self._team_selected()

    def _mute_slot(self):
        info, idx = self._selected_slot_info(), self._team()
        if not info or not self.game_dir or idx is None or not self._warn_shared(idx):
            return
        afs_name, entry = info
        try:
            out = adx.write_afs2fs_adx(self.game_dir, afs_name, entry, adx.SILENT_ADX_72)
        except Exception as exc:
            QMessageBox.critical(self, "Mute failed", str(exc))
            return
        self._songs.clear()
        self._sizes.clear()
        self.log.append(f"Muted {afs_name} #{entry} through afs2fs: {out}")
        self.fill_teams()
        self._team_selected()

    # --- audio
    def _play(self, afs_name: str, entry: int) -> None:
        raw, _ = adx.read_sound_entry(self.game_dir, afs_name, entry) if self.game_dir else (None, "")
        if not raw or adx.is_silent_adx(raw) or len(raw) <= 72:
            self.main.set_status(f"{afs_name} #{entry} is silent or missing.")
            return
        try:
            adx.play_adx_bytes(raw)
        except Exception as exc:
            self.log.append(f"[ERROR] could not play {afs_name} #{entry}: {exc}")

    def play_team_song(self) -> None:
        info = self._selected_slot_info()
        if info:
            self._play(*info)

    def play_source(self) -> None:
        src = self._source()
        if src is None:
            return
        afs_name, entry = self.split(self.table[src])
        for k in range(5):
            if self._size(afs_name, entry + k) > 72:
                self._play(afs_name, entry + k)
                return
        self.main.set_status("These chants have no audio.")
