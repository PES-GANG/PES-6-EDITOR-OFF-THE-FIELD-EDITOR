"""PES 6 Chants tab: reads PES6.exe chant table (0x7AEE20) and manages 5 ADX slots via afs2fs."""

from __future__ import annotations

import datetime
import shutil
import struct
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from pes6stealer import optionfile as of_mod

from ..core import adx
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


def write_chant_entry(exe_path: str | Path, team_idx: int, value: int) -> Path:
    return write_chant_entries(exe_path, {team_idx: value})


class ChantsTab(QWidget):
    """Inspect, play, import (afs2fs), mute, and copy PES 6 team chants (5 ADX slots per team)."""

    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.pending: dict[int, int] = {}  # team index -> new chant value, written with Save All
        self.game_dir: str = ""
        self.exe_path: Path | None = None
        self.table: list[int] = []
        self.team_names: list[str] = []
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

        body = QHBoxLayout()
        root.addLayout(body, 1)

        left = QVBoxLayout()
        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText("Filter teams...")
        self.ed_search.textChanged.connect(self._populate_teams)
        left.addWidget(self.ed_search)

        self.lst_teams = QListWidget()
        self.lst_teams.currentItemChanged.connect(self._on_team_selected)
        left.addWidget(self.lst_teams, 1)
        left_w = QWidget()
        left_w.setLayout(left)
        left_w.setFixedWidth(260)
        body.addWidget(left_w)

        right = QVBoxLayout()
        self.lbl_team = QLabel("Select a team")
        self.lbl_team.setStyleSheet("font-size:14px; font-weight:bold; color:#93c5fd;")
        right.addWidget(self.lbl_team)

        self.tbl = QTableWidget(0, 4)
        self.tbl.setHorizontalHeaderLabels(["Slot", "AFS", "Entry #", "Audio Status"])
        self.tbl.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.tbl.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tbl.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.tbl.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        right.addWidget(self.tbl, 1)

        act = QHBoxLayout()
        b_play = QPushButton("Play ADX")
        b_play.clicked.connect(self._play_selected)
        act.addWidget(b_play)

        b_stop = QPushButton("Stop")
        b_stop.clicked.connect(adx.stop_playback)
        act.addWidget(b_stop)

        b_imp = QPushButton("Import ADX (afs2fs)...")
        b_imp.clicked.connect(self._import_adx)
        act.addWidget(b_imp)

        b_mute = QPushButton("Mute slot (72B afs2fs)")
        b_mute.clicked.connect(self._mute_slot)
        act.addWidget(b_mute)

        b_copy = QPushButton("Copy chants from team...")
        b_copy.clicked.connect(self._copy_from_team)
        act.addWidget(b_copy)
        act.addStretch(1)
        right.addLayout(act)
        body.addLayout(right, 1)

        self.lbl_status = QLabel("Load a PES 6 folder at the top to manage chants. Chant changes are written with Save All.")
        self.lbl_status.setStyleSheet("color:#94a3b8;")
        root.addWidget(self.lbl_status)

    @property
    def dirty(self) -> bool:
        return bool(self.pending)

    def save(self) -> bool:
        """Writes the pending chant changes into PES6.exe (backup next to it). Called by Save All."""
        if not self.pending or not self.exe_path:
            return False
        bak = write_chant_entries(self.exe_path, self.pending)
        self.pending.clear()
        self.lbl_status.setText(f"Saved chants into {self.exe_path.name} (backup: {bak.name})")
        return True

    def on_session_loaded(self) -> None:
        s = self.main.session
        self.game_dir = s.game_dir if s else ""
        self.exe_path = s.exe_path if s else None
        self.pending.clear()
        self.table = []
        self.team_names = []
        self.lst_teams.clear()
        self.tbl.setRowCount(0)

        if not self.exe_path:
            self.lbl_status.setText("PES6.exe not found in the selected game folder.")
            return
        try:
            self.table = read_chant_table(self.exe_path)
        except Exception as exc:
            self.lbl_status.setText(f"Could not read chant table: {exc}")
            return

        of = s.of
        gdb = s.gdb

        # 0..63 = nationals, 64..203 = clubs
        for idx in range(204):
            if idx < 64:
                name = of_mod.national_name(of, idx, gdb) if of else f"Nation {idx}"
                self.team_names.append(f"[{idx:3d}] {name} (NT)")
            else:
                ci = idx - 64
                name = of.club_name(ci).strip() if of else (of_mod.folder_name(gdb.mapped("uni", idx)) if gdb else f"Club {ci}")
                self.team_names.append(f"[{idx:3d}] {name or f'Club {ci}'} (Club)")

        self._populate_teams()
        self.lbl_status.setText(f"Loaded {len(self.table)} chant entries from {self.exe_path.name}")

    def _populate_teams(self):
        self.lst_teams.clear()
        q = self.ed_search.text().strip().lower()
        for idx, label in enumerate(self.team_names):
            if q and q not in label.lower():
                continue
            it = QListWidgetItem(label)
            it.setData(Qt.ItemDataRole.UserRole, idx)
            self.lst_teams.addItem(it)
        if self.lst_teams.count() > 0:
            self.lst_teams.setCurrentRow(0)

    def _selected_team_idx(self) -> int | None:
        it = self.lst_teams.currentItem()
        return int(it.data(Qt.ItemDataRole.UserRole)) if it else None

    def _on_team_selected(self, cur, _prev):
        self.tbl.setRowCount(0)
        idx = self._selected_team_idx()
        if idx is None or idx >= len(self.table):
            return
        val = self.table[idx]
        afs_idx = (val >> 16) & 0xFFFF
        base_entry = val & 0xFFFF
        afs_name = AFS_NAMES.get(afs_idx, "0_sound.afs")
        self.lbl_team.setText(f"{self.team_names[idx]}  —  base: {afs_name} #{base_entry} (0x{val:08X})")

        for slot in range(5):
            entry = base_entry + slot
            self.tbl.insertRow(slot)
            self.tbl.setItem(slot, 0, QTableWidgetItem(f"Chant {slot + 1}"))
            self.tbl.setItem(slot, 1, QTableWidgetItem(afs_name))
            it_e = QTableWidgetItem(str(entry))
            it_e.setData(Qt.ItemDataRole.UserRole, (afs_name, entry))
            self.tbl.setItem(slot, 2, it_e)

            raw, src = adx.read_sound_entry(self.game_dir, afs_name, entry)
            if raw is None:
                text, col = "Missing", "#f87171"
            elif adx.is_silent_adx(raw):
                text, col = f"Empty / Muted 72B ({src})", "#fbbf24"
            else:
                text, col = f"ADX {len(raw)} B ({src})", "#4ade80"
            st = QTableWidgetItem(text)
            st.setForeground(QColor(col))
            self.tbl.setItem(slot, 3, st)

    def _selected_slot_info(self) -> tuple[str, int] | None:
        r = self.tbl.currentRow()
        if r < 0:
            return None
        it = self.tbl.item(r, 2)
        return it.data(Qt.ItemDataRole.UserRole) if it else None

    def _play_selected(self):
        info = self._selected_slot_info()
        if not info or not self.game_dir:
            return
        afs_name, entry = info
        raw, _ = adx.read_sound_entry(self.game_dir, afs_name, entry)
        if not raw or adx.is_silent_adx(raw):
            QMessageBox.information(self, "Chants", f"{afs_name} #{entry} is silent or missing.")
            return
        try:
            adx.play_adx_bytes(raw)
        except Exception as exc:
            QMessageBox.warning(self, "Playback error", str(exc))

    def _import_adx(self):
        info = self._selected_slot_info()
        if not info or not self.game_dir:
            return
        afs_name, entry = info
        f, _ = QFileDialog.getOpenFileName(self, "Select CRI ADX chant", "", "CRI ADX (*.adx);;All files (*)")
        if not f:
            return
        try:
            out = adx.write_afs2fs_adx(self.game_dir, afs_name, entry, Path(f).read_bytes())
            self.lbl_status.setText(f"Wrote afs2fs chant: {out}")
            self._on_team_selected(self.lst_teams.currentItem(), None)
        except Exception as exc:
            QMessageBox.critical(self, "Import failed", str(exc))

    def _mute_slot(self):
        info = self._selected_slot_info()
        if not info or not self.game_dir:
            return
        afs_name, entry = info
        try:
            out = adx.write_afs2fs_adx(self.game_dir, afs_name, entry, adx.SILENT_ADX_72)
            self.lbl_status.setText(f"Muted slot via afs2fs: {out}")
            self._on_team_selected(self.lst_teams.currentItem(), None)
        except Exception as exc:
            QMessageBox.critical(self, "Mute failed", str(exc))

    def _copy_from_team(self):
        idx = self._selected_team_idx()
        if idx is None or not self.exe_path:
            return
        choice, ok = QInputDialog.getItem(
            self, "Copy chants", "Copy chant assignment from team:", self.team_names, 0, False
        )
        if not ok or not choice:
            return
        src_idx = self.team_names.index(choice)
        val = self.table[src_idx]
        self.table[idx] = val
        self.pending[idx] = val
        self.lbl_status.setText(f"Chants of {self.team_names[idx]} changed: press Save All to write {self.exe_path.name}.")
        self._on_team_selected(self.lst_teams.currentItem(), None)
