"""Stealer tab: the PES 6 Stealer (`pes6stealer`, squads + kits from Football Life 2027, eFootball
PES 2021, a WEPES folder or an FL World Pack / GigaPack .zip) inside OTPE, like the Stealer tab of
EZ MISC. EDITOR.

The Stealer window is built only when a source is chosen, because opening a source reads the
game's files (it can take a while the first time).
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
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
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
            self.chooser.hide()
            self.lay.addWidget(self.stealer)
        else:
            self.stealer.apply_source(source)
        self.stealer.show()

    def confirm_close(self) -> bool:
        """Asks to save stolen squads not yet written (True = OK to close)."""
        if self.stealer is None:
            return True
        return self.stealer.confirm_discard()
