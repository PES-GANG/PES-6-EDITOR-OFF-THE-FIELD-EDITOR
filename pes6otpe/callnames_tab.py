"""PES 6 Callnames tab (ported from FL-PES2021-MISC.EDITOR to PES 6 Option File + afs2fs ADX)."""

from __future__ import annotations

import datetime
import os
import shutil
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from pes6stealer import optionfile as of_mod
from pes6stealer.gdb import Gdb, auto_gdb

from . import adx

LANG_AFS = (
    ("Spanish (s_sound.afs)", "s_sound.afs"),
    ("English (e_sound.afs)", "e_sound.afs"),
    ("French (f_sound.afs)", "f_sound.afs"),
    ("German (g_sound.afs)", "g_sound.afs"),
    ("Italian (i_sound.afs)", "i_sound.afs"),
    ("Japanese (j_sound.afs)", "j_sound.afs"),
)


class CallnamesTab(QWidget):
    """Browse player callname IDs (OF offset 48), play ADX audio, assign IDs, and import ADX via afs2fs."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.game_dir: str = ""
        self.of_path: str = ""
        self.of: of_mod.OptionFile | None = None
        self.gdb: Gdb | None = None
        self._dirty = False
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

        top = QHBoxLayout()
        top.addWidget(QLabel("Language AFS:"))
        self.cb_lang = QComboBox()
        for label, fname in LANG_AFS:
            self.cb_lang.addItem(label, fname)
        self.cb_lang.currentIndexChanged.connect(self._refresh_players)
        top.addWidget(self.cb_lang)

        top.addWidget(QLabel("Team:"))
        self.cb_team = QComboBox()
        self.cb_team.setMinimumWidth(240)
        self.cb_team.currentIndexChanged.connect(self._refresh_players)
        top.addWidget(self.cb_team, 1)

        self.ed_filter = QLineEdit()
        self.ed_filter.setPlaceholderText("Filter players...")
        self.ed_filter.textChanged.connect(self._refresh_players)
        top.addWidget(self.ed_filter)

        self.b_save = QPushButton("Save Option File (with backup)")
        self.b_save.setStyleSheet("QPushButton{background:#2e7d32;color:white;font-weight:bold;padding:5px 12px}")
        self.b_save.setEnabled(False)
        self.b_save.clicked.connect(self._save_of)
        top.addWidget(self.b_save)
        root.addLayout(top)

        self.tbl = QTableWidget(0, 5)
        self.tbl.setHorizontalHeaderLabels(["Player ID", "Name", "Callname ID", "AFS Entry", "Audio Status"])
        self.tbl.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.tbl.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tbl.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.tbl.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tbl.itemSelectionChanged.connect(self._on_row_selected)
        root.addWidget(self.tbl, 1)

        act = QHBoxLayout()
        self.b_play = QPushButton("Play ADX")
        self.b_play.clicked.connect(self._play_selected)
        act.addWidget(self.b_play)

        b_stop = QPushButton("Stop")
        b_stop.clicked.connect(adx.stop_playback)
        act.addWidget(b_stop)

        act.addSpacing(12)
        act.addWidget(QLabel("Callname ID:"))
        self.sp_id = QSpinBox()
        self.sp_id.setRange(0, 65535)
        self.sp_id.setValue(0)
        act.addWidget(self.sp_id)

        b_assign = QPushButton("Assign ID")
        b_assign.clicked.connect(self._assign_id)
        act.addWidget(b_assign)

        b_clear = QPushButton("Clear (0xCDCD)")
        b_clear.clicked.connect(self._clear_id)
        act.addWidget(b_clear)

        act.addSpacing(12)
        b_imp = QPushButton("Import ADX to afs2fs...")
        b_imp.clicked.connect(self._import_adx)
        act.addWidget(b_imp)
        act.addStretch(1)
        root.addLayout(act)

        self.lbl_status = QLabel("Load a PES 6 folder and Option File in the top bar to edit Callnames.")
        self.lbl_status.setStyleSheet("color:#94a3b8;")
        root.addWidget(self.lbl_status)

    def set_context(self, game_dir: str, of_path: str) -> None:
        self.game_dir = game_dir or ""
        self.of_path = of_path or ""
        gdb_dir = auto_gdb(self.game_dir) if self.game_dir else None
        self.gdb = Gdb(gdb_dir) if gdb_dir else None
        self.of = None
        self._dirty = False
        self.b_save.setEnabled(False)
        self.cb_team.clear()
        self.tbl.setRowCount(0)
        if self.of_path and os.path.isfile(self.of_path):
            try:
                self.of = of_mod.OptionFile(self.of_path)
            except Exception as exc:
                self.lbl_status.setText(f"Could not read Option File: {exc}")
                return
            for li in range(of_mod.CLUBS + 64):
                name = of_mod.team_name(self.of, li, self.gdb)
                tag = "Club" if of_mod.is_club(li) else "NT"
                self.cb_team.addItem(f"{name} ({tag})", li)
            self.lbl_status.setText(f"Loaded {self.of_path}")
            self._refresh_players()
        else:
            self.lbl_status.setText("Select a valid KONAMI-WIN32PES6OPT in the top bar.")

    def _afs_name(self) -> str:
        return str(self.cb_lang.currentData() or "s_sound.afs")

    def _refresh_players(self):
        self.tbl.setRowCount(0)
        if self.of is None or self.cb_team.currentData() is None:
            return
        li = int(self.cb_team.currentData())
        q = self.ed_filter.text().strip().lower()
        afs_name = self._afs_name()

        squad = self.of.squad_ids(li)
        for pid in squad:
            if not of_mod.valid_id(pid):
                continue
            pname = self.of.player_name(pid)
            if q and q not in pname.lower() and q not in str(pid):
                continue
            cid = self.of.get(pid, of_mod.call_name)
            row = self.tbl.rowCount()
            self.tbl.insertRow(row)

            it_pid = QTableWidgetItem(str(pid))
            it_pid.setData(Qt.ItemDataRole.UserRole, pid)
            self.tbl.setItem(row, 0, it_pid)
            self.tbl.setItem(row, 1, QTableWidgetItem(pname))

            if cid == 0xCDCD or cid == 0:
                self.tbl.setItem(row, 2, QTableWidgetItem("None (0xCDCD)" if cid == 0xCDCD else "0"))
                self.tbl.setItem(row, 3, QTableWidgetItem("-"))
                st = QTableWidgetItem("No callname")
                st.setForeground(QColor("#f87171"))
                self.tbl.setItem(row, 4, st)
            else:
                self.tbl.setItem(row, 2, QTableWidgetItem(str(cid)))
                self.tbl.setItem(row, 3, QTableWidgetItem(f"{afs_name} #{cid}"))
                raw, src = adx.read_sound_entry(self.game_dir, afs_name, cid) if self.game_dir else (None, "missing")
                if raw is None:
                    label, col = "Not found", "#f87171"
                elif adx.is_silent_adx(raw):
                    label, col = f"Empty 72B ({src})", "#fbbf24"
                else:
                    label, col = f"ADX {len(raw)} B ({src})", "#4ade80"
                st = QTableWidgetItem(label)
                st.setForeground(QColor(col))
                self.tbl.setItem(row, 4, st)

    def _selected_pid(self) -> int | None:
        r = self.tbl.currentRow()
        if r < 0:
            return None
        it = self.tbl.item(r, 0)
        return int(it.data(Qt.ItemDataRole.UserRole)) if it else None

    def _on_row_selected(self):
        pid = self._selected_pid()
        if pid is not None and self.of is not None:
            cid = self.of.get(pid, of_mod.call_name)
            self.sp_id.setValue(0 if cid == 0xCDCD else cid)

    def _play_selected(self):
        pid = self._selected_pid()
        if pid is None or self.of is None or not self.game_dir:
            return
        cid = self.of.get(pid, of_mod.call_name)
        if cid in (0, 0xCDCD):
            QMessageBox.information(self, "Callnames", "This player has no callname ID assigned.")
            return
        raw, _ = adx.read_sound_entry(self.game_dir, self._afs_name(), cid)
        if not raw or adx.is_silent_adx(raw):
            QMessageBox.information(self, "Callnames", f"Entry #{cid} is empty or missing.")
            return
        try:
            adx.play_adx_bytes(raw)
        except Exception as exc:
            QMessageBox.warning(self, "Playback error", str(exc))

    def _assign_id(self):
        pid = self._selected_pid()
        if pid is None or self.of is None:
            return
        cid = self.sp_id.value()
        self.of.set(pid, of_mod.call_name, cid)
        self.of.set(pid, of_mod.call_edited, 1)
        self._dirty = True
        self.b_save.setEnabled(True)
        self._refresh_players()

    def _clear_id(self):
        pid = self._selected_pid()
        if pid is None or self.of is None:
            return
        self.of.set(pid, of_mod.call_name, 0xCDCD)
        self.of.set(pid, of_mod.call_edited, 1)
        self._dirty = True
        self.b_save.setEnabled(True)
        self._refresh_players()

    def _import_adx(self):
        pid = self._selected_pid()
        if pid is None or self.of is None or not self.game_dir:
            QMessageBox.warning(self, "Callnames", "Select a player and load a PES 6 folder first.")
            return
        cid = self.of.get(pid, of_mod.call_name)
        if cid in (0, 0xCDCD):
            cid = self.sp_id.value()
        if cid in (0, 0xCDCD):
            QMessageBox.warning(self, "Callnames", "Assign a non-zero Callname ID first.")
            return
        f, _ = QFileDialog.getOpenFileName(self, "Select CRI ADX file", "", "CRI ADX (*.adx);;All files (*)")
        if not f:
            return
        raw = Path(f).read_bytes()
        try:
            out = adx.write_afs2fs_adx(self.game_dir, self._afs_name(), cid, raw)
            self.lbl_status.setText(f"Wrote afs2fs override: {out}")
            self._refresh_players()
        except Exception as exc:
            QMessageBox.critical(self, "Import failed", str(exc))

    def _save_of(self):
        if self.of is None or not self.of_path:
            return
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        bak = f"{self.of_path}.bak-{stamp}"
        shutil.copy2(self.of_path, bak)
        self.of.save(self.of_path)
        self._dirty = False
        self.b_save.setEnabled(False)
        self.lbl_status.setText(f"Saved Option File (backup: {os.path.basename(bak)})")
