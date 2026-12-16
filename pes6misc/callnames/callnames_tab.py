"""Callnames tab: see and change which name the commentator says for each player (same layout and flow as
the Callnames tab of EZ MISC. EDITOR, on the PES 6 option file + commentary .afs / Kitserver afs2fs)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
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
from ..core import callnames as cn
from ..core.leagues import league_of, read_club_leagues
from ..searchable import make_searchable

PCOLS = ["Role", "#", "Player", "Id", "Callname", "Says", "Audio"]
LCOLS = ["Name", "Callname id", "Players", "From"]
MAX_LIST = 600


class CallnamesTab(QWidget):
    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.game_dir = ""
        self.of: of_mod.OptionFile | None = None
        self.com: cn.Commentary | None = None
        self._cache: dict[str, cn.Commentary] = {}
        self._index: dict[str, list[int]] | None = None
        self.entries: list[tuple[str, int, int, str, str]] = []
        self.rows: list[int] = []
        self.leagues: list[tuple[str, list[int]]] = []

        v = QVBoxLayout(self)
        info = QLabel(
            "The commentator says a player's name from his callname: an entry of the commentary sound file "
            "(s_sound.afs, e_sound.afs...). Pick the commentary language and a team, select a player, then type a "
            "name in the search box on the right and press Assign (or double-click). Red = the commentator has no "
            "audio for that player and says nothing. Changes are written with Save All."
        )
        info.setWordWrap(True)
        v.addWidget(info)

        top = QHBoxLayout()
        top.addWidget(QLabel("Commentary:"))
        self.lang = make_searchable(QComboBox())
        self.lang.setMinimumWidth(200)
        self.lang.currentIndexChanged.connect(self.load_lang)
        top.addWidget(self.lang)
        top.addWidget(QLabel("Team:"))
        self.team = make_searchable(QComboBox())
        self.team.setMinimumWidth(280)
        self.team.currentIndexChanged.connect(self.load_team)
        top.addWidget(self.team)
        self.only_missing = QCheckBox("Only players without audio")
        self.only_missing.toggled.connect(self.load_team)
        top.addWidget(self.only_missing)
        top.addStretch(1)
        v.addLayout(top)

        split = QSplitter(Qt.Horizontal)
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        self.ptable = QTableWidget(0, len(PCOLS))
        self.ptable.setHorizontalHeaderLabels(PCOLS)
        self.ptable.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.ptable.setSelectionMode(QAbstractItemView.SingleSelection)
        self.ptable.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.ptable.horizontalHeader().setStretchLastSection(True)
        self.ptable.setColumnWidth(2, 200)
        self.ptable.setColumnWidth(5, 170)
        self.ptable.currentCellChanged.connect(self._player_selected)
        lv.addWidget(self.ptable, 1)
        pb = QHBoxLayout()
        b_play = QPushButton("▶ Play player's callname")
        b_play.clicked.connect(self.play_player)
        b_stop = QPushButton("■ Stop")
        b_stop.clicked.connect(adx.stop_playback)
        b_clear = QPushButton("No callname")
        b_clear.setToolTip("Callname 0xCDCD: the commentator says nothing for this player.")
        b_clear.clicked.connect(self.clear_callname)
        b_imp = QPushButton("Import ADX...")
        b_imp.setToolTip("Put your own .adx as this player's callname, through Kitserver afs2fs "
                         "(kitserver\\dat\\<afs>\\unknow_NNNNN.adx). The .afs files are never changed.")
        b_imp.clicked.connect(self.import_adx)
        b_auto = QPushButton("Auto-match team")
        b_auto.setToolTip("For every player of this team without audio, look for his surname in the callname list "
                          "and assign it. Players that already have audio are left alone.")
        b_auto.clicked.connect(lambda: self.auto_match(False))
        b_auto_l = QPushButton("Auto-match league")
        b_auto_l.setToolTip("Same as Auto-match team, for every club of this team's league (from PES6.exe).")
        b_auto_l.clicked.connect(lambda: self.auto_match(True))
        for b in (b_play, b_stop, b_clear, b_imp, b_auto, b_auto_l):
            pb.addWidget(b)
        lv.addLayout(pb)
        split.addWidget(left)

        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        self.q = QLineEdit()
        self.q.setPlaceholderText("Type a name or callname id to search (e.g. GONZALEZ, 8421)")
        self.q.textChanged.connect(self.filter_list)
        self.q.returnPressed.connect(self.assign)
        rv.addWidget(self.q)
        self.ltable = QTableWidget(0, len(LCOLS))
        self.ltable.setHorizontalHeaderLabels(LCOLS)
        self.ltable.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.ltable.setSelectionMode(QAbstractItemView.SingleSelection)
        self.ltable.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.ltable.horizontalHeader().setStretchLastSection(True)
        self.ltable.setColumnWidth(0, 220)
        self.ltable.cellDoubleClicked.connect(lambda *_: self.assign())
        rv.addWidget(self.ltable, 1)
        rb = QHBoxLayout()
        b_lplay = QPushButton("▶ Play")
        b_lplay.clicked.connect(self.play_list)
        b_assign = QPushButton("← Assign to selected player")
        b_assign.clicked.connect(self.assign)
        rb.addWidget(b_lplay)
        rb.addWidget(b_assign)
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

    # --- session / language
    def on_session_loaded(self) -> None:
        s = self.main.session
        self.game_dir = s.game_dir if s else ""
        self.of = s.of if s else None
        self.leagues = read_club_leagues(s.exe_path) if s else []
        self._cache.clear()
        self.com = None
        self.lang.blockSignals(True)
        self.lang.clear()
        if s:
            for label, name in cn.find_languages(s.game_dir):
                self.lang.addItem(label, name)
        self.lang.blockSignals(False)
        self.team.blockSignals(True)
        self.team.clear()
        if s and s.of is not None:
            for li, name, club in s.teams():
                self.team.addItem(f"{name}  [{'Club' if club else 'NT'}]", li)
        self.team.blockSignals(False)
        if s and s.of is None:
            self.log.append("Open the option file at the top to edit callnames.")
        self.load_lang()

    def load_lang(self, *_a) -> None:
        name = self.lang.currentData()
        self.com = None
        self._index = None
        if self.game_dir and name and self.of is not None:
            com = self._cache.get(name)
            if com is None:
                QApplication.setOverrideCursor(Qt.WaitCursor)
                try:
                    com = cn.Commentary(self.game_dir, name, self.of)
                    n_edit = com.load_edit_list()
                    self._cache[name] = com
                    with_audio = sum(1 for c in com.users if com.has_audio(c))
                    self.log.append(
                        f"{name}: {len(com.sizes)} entries, {len(com.overrides)} afs2fs files; "
                        f"{with_audio} of the {len(com.users)} callnames used by players have audio; "
                        + (f"{n_edit} names in the game's edit list." if n_edit else
                           "edit list not read (names come from the players)."))
                except Exception as exc:
                    self.log.append(f"[ERROR] {name}: {exc}")
                finally:
                    QApplication.restoreOverrideCursor()
            self.com = com
        self.entries = self.com.entries() if self.com else []
        self.filter_list()
        self.load_team()

    def index(self) -> dict[str, list[int]]:
        if self._index is None and self.com:
            self._index = self.com.build_index()
        return self._index or {}

    def _refresh_names(self) -> None:
        """After a change the players using each callname change: rebuild list and index."""
        if self.com:
            self.com.scan_players()
            self._index = None
            self.entries = self.com.entries()
            self.filter_list()

    # --- callname list
    def filter_list(self, *_a) -> None:
        q = cn.norm(self.q.text())
        if q:
            hits = [e for e in self.entries if q in e[4] or q == str(e[1])]
            hits.sort(key=lambda e: (q != str(e[1]) and e[4] != q, not e[4].startswith(q),
                                     f" {q} " not in f" {e[4]} ", e[4]))
            hits = hits[:MAX_LIST]
        else:
            hits = self.entries[:MAX_LIST]
        self.ltable.setRowCount(len(hits))
        for r, (nm, cid, users, src, _k) in enumerate(hits):
            for c, val in enumerate((nm, cid, users, src)):
                it = QTableWidgetItem(str(val))
                it.setData(Qt.UserRole, cid)
                self.ltable.setItem(r, c, it)
        more = " (first %d, type more to narrow)" % MAX_LIST if len(hits) >= MAX_LIST else ""
        self.count_lbl.setText(f"{len(hits)} callnames{more}")
        if hits:
            self.ltable.selectRow(0)

    def _list_cid(self) -> int | None:
        r = self.ltable.currentRow()
        it = self.ltable.item(r, 0) if r >= 0 else None
        return it.data(Qt.UserRole) if it else None

    # --- players
    def load_team(self, *_a) -> None:
        li = self.team.currentData()
        self.rows = []
        self.ptable.setRowCount(0)
        of = self.of
        if of is None or li is None:
            return
        out = []
        sq = of_mod.squad_index(li)
        squad = of.squad_ids(sq)
        nums = of.data[of.num_adr(sq):of.num_adr(sq) + len(squad)]
        for idx, pid in enumerate(squad):
            if not of_mod.valid_id(pid):
                continue
            cid = cn.effective_id(of, pid)
            audio = bool(self.com and self.com.has_audio(cid))
            if self.only_missing.isChecked() and audio:
                continue
            role = "XI" if idx < 11 else "Bench" if idx < 23 else "Reserve"
            num = nums[idx] + 1 if idx < len(nums) and nums[idx] < 99 else ""
            out.append((pid, role, num, cid, audio))
        self.ptable.setRowCount(len(out))
        for r, (pid, role, num, cid, audio) in enumerate(out):
            says = self.com.name(cid) if (audio and self.com) else ""
            cur = "none" if cid in cn.NONE_IDS else str(cid)
            vals = (role, num, of.player_name(pid), pid, cur, says,
                    f"✓ {self.com.source(cid)}" if audio else "✗ none")
            for c, val in enumerate(vals):
                it = QTableWidgetItem(str(val))
                if not audio:
                    it.setForeground(QColor("#ff6b6b"))
                self.ptable.setItem(r, c, it)
            self.rows.append(pid)

    def _player(self) -> int | None:
        r = self.ptable.currentRow()
        return self.rows[r] if 0 <= r < len(self.rows) else None

    def _player_selected(self, *_a) -> None:
        pid = self._player()
        if pid is not None and self.com and self.of is not None and not self.com.has_audio(cn.effective_id(self.of, pid)):
            sug = cn.suggest(self.of, pid, self.index())
            if sug is not None:
                self.q.setText(str(sug))

    def _set(self, pid: int, cid: int) -> None:
        cn.set_callname(self.of, pid, cid)
        self.main.session.mark_dirty()

    def _reselect(self, row: int) -> None:
        self.load_team()
        if row < self.ptable.rowCount():
            self.ptable.selectRow(row)

    def assign(self) -> None:
        pid, cid = self._player(), self._list_cid()
        if pid is None or cid is None:
            self.main.set_status("Select a player on the left and a callname on the right.")
            return
        row = self.ptable.currentRow()
        self._set(pid, cid)
        self.log.append(f"{self.of.player_name(pid)} [{pid}] -> callname {cid} ({self.com.name(cid) if self.com else ''}). "
                        "Press Save All to write it.")
        self._refresh_names()
        self._reselect(row)

    def clear_callname(self) -> None:
        pid = self._player()
        if pid is None:
            return
        row = self.ptable.currentRow()
        self._set(pid, 0xCDCD)
        self.log.append(f"{self.of.player_name(pid)} [{pid}] -> no callname (0xCDCD). Press Save All to write it.")
        self._refresh_names()
        self._reselect(row)

    def auto_match(self, league: bool) -> None:
        li = self.team.currentData()
        if self.of is None or not self.com or li is None:
            return
        teams = league_of(self.leagues, li) if league else [li]
        if league and teams == [li]:
            self.log.append("This team is in no club league of PES6.exe: matching only this team.")
        idx = self.index()
        done, missing = 0, []
        for t in teams:
            for pid in self.of.squad_ids(of_mod.squad_index(t)):
                if not of_mod.valid_id(pid) or self.com.has_audio(cn.effective_id(self.of, pid)):
                    continue
                sug = cn.suggest(self.of, pid, idx)
                if sug is None:
                    missing.append(self.of.player_name(pid))
                    continue
                self._set(pid, sug)
                done += 1
                self.log.append(f"{self.of.player_name(pid)} -> {self.com.name(sug)} [{sug}]")
        self.log.append(f"Auto-match: {done} player(s) got a callname; {len(missing)} without a match"
                        + (f": {', '.join(missing[:30])}{' ...' if len(missing) > 30 else ''}" if missing else "")
                        + ". Press Save All to write.")
        if done:
            self._refresh_names()
        self.load_team()

    def import_adx(self) -> None:
        pid = self._player()
        if pid is None or self.of is None or not self.game_dir or not self.com:
            QMessageBox.warning(self, "Callnames", "Select a player first.")
            return
        cid = cn.effective_id(self.of, pid)
        if cid in cn.NONE_IDS:
            QMessageBox.information(self, "Callnames", "Assign a callname to this player first (the ADX goes into "
                                    "that entry).")
            return
        if len(self.com.users.get(cid, ())) > 1 and QMessageBox.question(
                self, "Callnames", f"Callname {cid} is used by {len(self.com.users[cid])} players. Replace its audio "
                "for all of them?") != QMessageBox.StandardButton.Yes:
            return
        f, _ = QFileDialog.getOpenFileName(self, "Select CRI ADX file", "", "CRI ADX (*.adx);;All files (*)")
        if not f:
            return
        try:
            out = adx.write_afs2fs_adx(self.game_dir, self.com.afs_name, cid, Path(f).read_bytes())
        except Exception as exc:
            QMessageBox.critical(self, "Import failed", str(exc))
            return
        self.com.overrides[cid] = out.stat().st_size
        self.log.append(f"Wrote afs2fs file {out} (written now, not with Save All).")
        self._refresh_names()
        self.load_team()

    # --- audio
    def _play(self, cid: int | None) -> None:
        if cid is None or not self.com or cid in cn.NONE_IDS:
            return
        raw = self.com.read(cid)
        if not raw or adx.is_silent_adx(raw) or len(raw) <= cn.SILENT_MAX:
            self.main.set_status(f"No audio for callname {cid}.")
            return
        try:
            adx.play_adx_bytes(raw)
        except Exception as exc:
            self.log.append(f"[ERROR] could not play {cid}: {exc}")

    def play_player(self) -> None:
        pid = self._player()
        if pid is not None and self.of is not None:
            self._play(cn.effective_id(self.of, pid))

    def play_list(self) -> None:
        self._play(self._list_cid())
