"""Stealer tab: same layout and flow as the Stealer tab of EZ MISC. EDITOR, with the PES 6 Stealer engine
(`pes6stealer`: squads, starting XIs, numbers, emblems and kits from SP Football Life 2027, eFootball PES 2021,
a WEPES Option File folder or an FL World Pack / GigaPack .zip).

Top row "Steal from [kind] [path] Browse & Load..." like EZ MISC. EDITOR; below, source team (league + search
+ STEAL WHOLE LEAGUE...), the squad plan with STEAL SQUAD, and the target PES 6 team. The Stealer works on the
SAME option file object as the rest of the program (opened at the top), so stolen squads are written with
*Save All*. Its window is built on the first Browse & Load, because opening a source reads the game's files.
"""

from __future__ import annotations

import os
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from ..searchable import make_searchable

SOURCE_KINDS = (
    ("worldzip", "GigaPack / FL Mod Studio World Pack (.zip)...", "FL Mod Studio World Pack .zip read in place. Nothing to unpack."),
    ("wepes", "WEPES Option File (.ted/.png)...", "Uninstalled PES 2021 Option File folder (.ted + .png). No key needed."),
    ("fl2027", "SP Football Life 2027 folder...", "Game folder (.cpk), FL Mod Studio tables, FL EDIT00000000"),
    ("pes2021", "eFootball PES 2021 folder...", "Steam PES 2021 (.cpk, Sider livecpk, EDIT00000000)"),
)
# kept for older callers
SOURCE_BUTTONS = tuple((k, label.rstrip("."), tip) for k, label, tip in SOURCE_KINDS)


class StealerTab(QWidget):
    def __init__(self, main: Optional[QWidget] = None):
        super().__init__(main)
        self.main = main
        self.stealer = None
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)

        src_row = QHBoxLayout()
        src_row.addWidget(QLabel("Steal from"))
        self.src_kind = QComboBox()
        for key, label, tip in SOURCE_KINDS:
            self.src_kind.addItem(label, key)
            self.src_kind.setItemData(self.src_kind.count() - 1, tip, Qt.ToolTipRole)
        make_searchable(self.src_kind)
        src_row.addWidget(self.src_kind)
        self.src_path = QLineEdit(readOnly=True, placeholderText="Choose a GigaPack .zip, a WEPES folder or a Football Life / PES 2021 install")
        src_row.addWidget(self.src_path, 1)
        b_load = QPushButton("Browse && Load...")
        b_load.clicked.connect(self.browse_source)
        src_row.addWidget(b_load)
        self.lay.addLayout(src_row)

        self.placeholder = QLabel(
            "Steal squads, starting XIs, shirt numbers, emblems and kits into your PES 6 option file and Kitserver "
            "GDB — one team or a whole league.\n\nChoose what to steal from and press Browse & Load...")
        self.placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.placeholder.setWordWrap(True)
        self.lay.addWidget(self.placeholder, 1)

    # ------------------------------------------------------------------
    def _build(self, source: str):
        from pes6stealer.gui import Stealer

        st = Stealer(source=source)
        st.setWindowFlags(Qt.WindowType.Widget)
        # The option file and GDB come from the top bar; saving is Save All; the source path from our row.
        st.menuBar().hide()
        st.pes6_box.hide()
        st.save_option_file = self._save_via_main
        st.fixed_steal_label = True
        make_searchable(st.league)
        # FL layout: STEAL WHOLE LEAGUE... under the source list, big red STEAL SQUAD.
        st.steal_league_btn.setParent(None)
        st.steal_league_btn.setText("STEAL WHOLE LEAGUE...")
        st.steal_league_btn.setStyleSheet("font-weight:bold; padding:8px;")
        st.from_box.layout().addWidget(st.steal_league_btn)
        st.steal_btn.setText("STEAL SQUAD")
        st.steal_btn.setMinimumHeight(58)
        st.steal_btn.setMinimumWidth(220)
        f = QFont()
        f.setPointSize(14)
        f.setBold(True)
        st.steal_btn.setFont(f)
        st.steal_btn.setStyleSheet(
            "QPushButton{background:#c62828;color:white;border-radius:8px;padding:8px 20px}"
            "QPushButton:hover{background:#e53935}"
            "QPushButton:disabled{background:#d99;color:#fee}")
        st.to_box.setTitle("Target PES 6 team")
        self.placeholder.hide()
        self.lay.addWidget(st, 1)
        self.stealer = st

    def _tidy(self) -> None:
        """Our row replaces the Stealer's game row; hide its source box when nothing else is left in it."""
        st = self.stealer
        for w in (st.game_label, st.game_field, st.b_game, st.switch_btn):
            w.hide()
        st.from_box.setTitle("Source team")
        st.source_box.setVisible(st.source not in ("wepes", "worldzip"))

    def open_source(self, source: str):
        """Switch the Stealer to a source kind (builds it the first time)."""
        if self.stealer is None:
            self._build(source)
        elif self.stealer.source != source:
            self.stealer.apply_source(source)
        i = self.src_kind.findData(source)
        if i >= 0:
            self.src_kind.setCurrentIndex(i)
        self._tidy()
        self.on_session_loaded()
        self.src_path.setText(self.stealer.game_field.text())
        self.stealer.show()

    def browse_source(self):
        source = self.src_kind.currentData() or "worldzip"
        self.open_source(source)
        self.stealer.choose_game()  # the Stealer's own dialog for that kind (.zip / folder) + loading
        self.src_path.setText(self.stealer.game_field.text())
        if self.main is not None and self.stealer.db is not None:
            self.main.set_status(f"Stealer: {self.stealer.fl_status or 'source loaded'} "
                                 f"({os.path.basename(self.src_path.text())}).")

    def on_session_loaded(self) -> None:
        """Points the Stealer at the session's option file object and Kitserver GDB."""
        st = self.stealer
        s = getattr(self.main, "session", None)
        if st is None:
            return
        st.of = s.of if s else None
        st.dirty = False
        st.backed_up = True  # Save All makes the backup
        st.of_field.setText(s.of_path if s and s.of else "")
        st.set_gdb(s.gdb_dir if s else "")
        st.fill_pes()
        st.replan()
        st.update_buttons()
        if st.db is None:
            st.status.setText("Press Browse & Load... to choose the %s." % st.src["label"])

    @property
    def dirty(self) -> bool:
        return self.stealer is not None and self.stealer.dirty

    def mark_saved(self) -> None:
        if self.stealer is not None:
            self.stealer.dirty = False
            self.stealer.update_buttons()

    def _save_via_main(self) -> bool:
        self.main.save_session()
        return not self.dirty

    def confirm_close(self) -> bool:
        """Stolen squads live in the shared option file: the main window asks about them."""
        return True
