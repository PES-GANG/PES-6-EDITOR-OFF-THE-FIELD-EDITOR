"""Stealer tab: the PES 6 Stealer (`pes6stealer`, squads + kits from Football Life 2027, eFootball
PES 2021, a WEPES folder or an FL World Pack / GigaPack .zip) inside MISC. EDITOR, like the Stealer
tab of EZ MISC. EDITOR.

The Stealer window is built only when a source is chosen, because opening a source reads the
game's files (it can take a while the first time). It works on the SAME option file object as the
rest of the program (the one opened at the top), so stolen squads are written with *Save All*.
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

SOURCE_BUTTONS = (
    ("fl2027", "SP Football Life 2027", "Game folder (.cpk), FL Mod Studio tables, FL EDIT00000000"),
    ("pes2021", "eFootball PES 2021", "Steam PES 2021 (.cpk, Sider livecpk, EDIT00000000)"),
    ("wepes", "PES 2021 Option File (WEPES)", "Uninstalled WEPES folder (.ted + .png). No key needed."),
    ("worldzip", "FL World Pack (GigaPack .zip)", "FL Mod Studio World Pack .zip read in place. Nothing to unpack."),
)


class StealerTab(QWidget):
    def __init__(self, main: Optional[QWidget] = None):
        super().__init__(main)
        self.main = main
        self.stealer = None
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)

        self.chooser = QWidget()
        v = QVBoxLayout(self.chooser)
        v.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title = QLabel("<h2>Stealer</h2>Steal squads, starting XIs, shirt numbers, emblems and kits into your "
                       "PES 6 option file and Kitserver GDB — one team or a whole league.<br><br>"
                       "<b>Choose the source:</b>")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setWordWrap(True)
        v.addWidget(title)
        row = QHBoxLayout()
        for key, label, tip in SOURCE_BUTTONS:
            b = QPushButton(label)
            b.setMinimumSize(200, 56)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, k=key: self.open_source(k))
            row.addWidget(b)
        v.addLayout(row)
        self.lay.addWidget(self.chooser)

    def open_source(self, source: str):
        from pes6stealer.gui import Stealer

        if self.stealer is None:
            self.stealer = Stealer(source=source)
            self.stealer.setWindowFlags(Qt.WindowType.Widget)
            # The option file and GDB come from the top bar; saving is Save All.
            self.stealer.menuBar().hide()
            self.stealer.pes6_box.hide()
            self.stealer.save_option_file = self._save_via_main
            self.chooser.hide()
            self.lay.addWidget(self.stealer)
        else:
            self.stealer.apply_source(source)
        self.on_session_loaded()
        self.stealer.show()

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
