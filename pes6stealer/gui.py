"""PES 6 Stealer window (PySide6)."""

import json
import os
import shutil
import sys
import time

from PySide6.QtCore import Qt, QAbstractTableModel, QModelIndex, QEventLoop, QThread
from PySide6.QtGui import QDesktopServices, QFont, QIcon, QPixmap
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog, QGridLayout, QGroupBox,
                               QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QMainWindow, QMessageBox, QPushButton, QTableView, QPlainTextEdit, QDialog,
                               QDialogButtonBox, QVBoxLayout, QWidget, QProgressDialog)

from . import __version__
from . import fl, fledit, kits, kitconv, pes6team, pesmaster, steal, wepes, worldzip
from . import optionfile as O
from .gdb import Gdb, auto_gdb

APP = "PES 6 Stealer"

SOURCES = {
    "fl2027": {
        "label": "Football Life 2027",
        "short": "FL 2027",
        "tag": "FL",
        "key_file": "fl_key.bin",
        "save_hint": "Documents\\SPGAME\\Football Life\\2027\\save\\EDIT00000000",
        "key_title": "FL 2027 key: a 64-byte key file or the decrypter21.exe for Football Life 2027",
    },
    "pes2021": {
        "label": "eFootball PES 2021",
        "short": "PES 2021",
        "tag": "PES 2021",
        "key_file": "pes2021_key.bin",
        "save_hint": "Documents\\KONAMI\\eFootball PES 2021 SEASON UPDATE\\<id>\\save\\EDIT00000000",
        "key_title": "PES 2021 key: a 64-byte key file or decrypter21.exe for eFootball PES 2021",
    },
    "wepes": {
        "label": "PES 2021 Option File (WEPES)",
        "short": "WEPES",
        "tag": "WEPES",
        "key_file": "",
        "save_hint": "",
        "key_title": "",
    },
    "worldzip": {
        "label": "Football Life World Pack (.zip)",
        "short": "World Pack",
        "tag": "FL",
        "key_file": "",
        "save_hint": "",
        "key_title": "",
    },
}

# Sources read from one folder/file without tables, option file or key.
NO_KEY_SOURCES = ("wepes", "worldzip")


# ---------------------------------------------------------------- settings

def settings_dir():
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    d = os.path.join(base, "PES6Stealer")
    os.makedirs(d, exist_ok=True)
    return d


def settings_file():
    return os.path.join(settings_dir(), "settings.json")


def reset_settings():
    """Clears all saved session settings so each launch starts fresh."""
    save_settings({})
    return {}


def load_settings():
    try:
        with open(settings_file(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_settings(s):
    try:
        with open(settings_file(), "w", encoding="utf-8") as f:
            json.dump(s, f, indent=1, ensure_ascii=False)
    except OSError:
        pass


def _read_pes6_props():
    props = {}
    for folder in (os.getcwd(), os.path.dirname(os.path.abspath(sys.argv[0]))):
        pf = os.path.join(folder, "PES6_patches.properties")
        if not os.path.isfile(pf):
            continue
        try:
            with open(pf, encoding="latin-1") as fh:
                for line in fh:
                    if "=" in line and not line.startswith("#"):
                        k, v = line.rstrip("\n").split("=", 1)
                        props[k.replace("\\:", ":").replace("\\\\", "\\")] = v.replace("\\:", ":").replace("\\\\", "\\")
        except OSError:
            pass
    return props


def guess_gdb(of_path):
    """kitserver/GDB of the patch: PES Editor's settings, else a kitserver/GDB above the save folder."""
    props = _read_pes6_props()
    if props:
        key = os.path.abspath(of_path)
        if os.sep == "\\":
            key = key.lower()
        d = props.get(key + "|gdb")
        if d and os.path.isdir(d):
            return d
        g = props.get(key + "|game")
        if g and auto_gdb(g):
            return auto_gdb(g)
    d = os.path.dirname(os.path.abspath(of_path))
    while True:
        a = auto_gdb(d)
        if a:
            return a
        up = os.path.dirname(d)
        if up == d:
            return None
        d = up


def guess_option_file(gdb_path):
    """Finds a PES 6 option file (KONAMI-WIN32PES6OPT) from a Kitserver GDB folder hint."""
    if not gdb_path or not os.path.isdir(gdb_path):
        return None
    target = os.path.normcase(os.path.abspath(gdb_path))
    # 1. Reverse lookup in PES6_patches.properties
    for k, v in _read_pes6_props().items():
        if k.endswith("|gdb") and os.path.normcase(os.path.abspath(v)) == target:
            cand = k[:-4]
            if os.path.isfile(cand):
                return cand
    # 2. Walk up from GDB looking for a local save/folder1/KONAMI-WIN32PES6OPT
    d = os.path.abspath(gdb_path)
    game_names = []
    for _ in range(4):
        game_names.append(steal.norm(os.path.basename(d)))
        for rel in (
            os.path.join("save", "folder1", "KONAMI-WIN32PES6OPT"),
            os.path.join("folder1", "KONAMI-WIN32PES6OPT"),
            "KONAMI-WIN32PES6OPT",
        ):
            cand = os.path.join(d, rel)
            if os.path.isfile(cand):
                return cand
        up = os.path.dirname(d)
        if up == d:
            break
        d = up
    # 3. Match patch folder name under Documents\KONAMI\*\save\folder1\KONAMI-WIN32PES6OPT
    konami = os.path.join(os.path.expanduser("~"), "Documents", "KONAMI")
    if os.path.isdir(konami):
        found = []
        for entry in os.listdir(konami):
            cand = os.path.join(konami, entry, "save", "folder1", "KONAMI-WIN32PES6OPT")
            if os.path.isfile(cand):
                found.append((steal.norm(entry), cand))
        for gn in game_names:
            if len(gn) < 4:
                continue
            for en, cand in found:
                if en and (en in gn or gn in en):
                    return cand
        if len(found) == 1:
            return found[0][1]
    return None


def guess_game_from_hint(path, source):
    """Finds the FL / PES 2021 game folder by walking up from a tables or save path, else default_game."""
    if path:
        d = os.path.abspath(path if os.path.isdir(path) else os.path.dirname(path))
        for _ in range(7):
            if kits.is_game(d):
                return d
            up = os.path.dirname(d)
            if up == d:
                break
            d = up
    return kits.default_game(source)


def guess_key_for_edit(edit_path, source):
    """Searches companion tools (PES2021EditorAIo, FL Mod Studio) for a key that opens edit_path."""
    if not edit_path or not os.path.isfile(edit_path):
        return None
    try:
        with open(edit_path, "rb") as fh:
            raw = fh.read()
    except OSError:
        return None
    cands = []
    app = os.environ.get("APPDATA") or ""
    if app:
        key_names = ("fl_key.bin", "pes2021_key.bin") if source == "fl2027" else ("pes2021_key.bin", "fl_key.bin")
        for folder in ("PES2021EditorAIo", "PES6Stealer"):
            for kn in key_names:
                cands.append(os.path.join(app, folder, kn))
    dl = os.path.join(os.path.expanduser("~"), "Downloads")
    if os.path.isdir(dl):
        for entry in sorted(os.listdir(dl), reverse=True):
            low = entry.lower()
            if "modstudio" in low or "decrypter" in low:
                p = os.path.join(dl, entry)
                if os.path.isfile(p) and low.endswith(".exe"):
                    cands.append(p)
                elif os.path.isdir(p):
                    cands.append(os.path.join(p, "decrypter21.exe"))
    for c in cands:
        if not os.path.isfile(c):
            continue
        try:
            with open(c, "rb") as fh:
                blob = fh.read()
            k = fledit.find_key(blob, raw)
            if k is not None:
                return k
        except OSError:
            continue
    return None


# ---------------------------------------------------------------- squad table

class PlanModel(QAbstractTableModel):
    COLS = ("", "No.", "Name", "Pos", "Age", "cm", "Nationality (PES 6)", "Ovr", "In the option file")

    def __init__(self, source_short="FL 2027"):
        super().__init__()
        self.plan = None
        self.db = None
        self.source_short = source_short

    def set_source(self, source_short):
        self.source_short = source_short
        self.headerDataChanged.emit(Qt.Horizontal, 2, 2)

    def set_plan(self, plan, db):
        self.beginResetModel()
        self.plan, self.db = plan, db
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if self.plan is None else len(self.plan.entries) + len(self.plan.left)

    def columnCount(self, parent=QModelIndex()):
        return len(self.COLS)

    def headerData(self, s, orient, role=Qt.DisplayRole):
        if role == Qt.DisplayRole and orient == Qt.Horizontal:
            if s == 2:
                return "Name (%s)" % self.source_short
            return self.COLS[s]
        return None

    def data(self, idx, role=Qt.DisplayRole):
        if self.plan is None:
            return None
        r, c = idx.row(), idx.column()
        out = r >= len(self.plan.entries)
        e = None if out else self.plan.entries[r]
        p = self.plan.left[r - len(self.plan.entries)] if out else e.p
        if role == Qt.ForegroundRole:
            if out:
                return Qt.gray
            if c == 8 and e.match_id < 0:
                return Qt.darkBlue
            return None
        if role == Qt.FontRole and r < 11 and not out:
            f = QFont()
            f.setBold(c in (0, 2))
            return f
        if role != Qt.DisplayRole:
            return None
        if c == 0:
            return "out" if out else "XI" if r < 11 else str(r + 1)
        if c == 1:
            return "" if out else str(e.number)
        if c == 2:
            return p.name()
        if c == 3:
            return p.pos()
        if c == 4:
            return str(p.age)
        if c == 5:
            return str(p.height)
        if c == 6:
            n = steal.pes_nation(self.db, p.nation)
            if n == O.NATION_FREE:
                return self.db.country(p.nation).title() + " (free)"
            return O.NATION[n] if n < len(O.NATION) else "?"
        if c == 7:
            return str(p.overall())
        if out:
            return "does not fit"
        if e.match_id >= 0:
            return "%s (id %d)%s" % (e.match_name, e.match_id, ", renamed" if e.rename else "")
        return "new"


# ---------------------------------------------------------------- source selector

class SourceDialog(QDialog):
    """Startup dialog: pick Football Life 2027 or eFootball PES 2021."""

    def __init__(self, parent=None, current=None):
        super().__init__(parent)
        self.source = None
        self.setWindowTitle("%s %s - Select source game" % (APP, __version__))
        self.setModal(True)
        v = QVBoxLayout(self)
        title = QLabel("<b>Choose the source game for this session</b>")
        v.addWidget(title)
        desc = QLabel(
            "All session settings are reset on startup so Football Life 2027 and eFootball PES 2021 "
            "never mix folders, databases or option file encryption keys."
        )
        desc.setWordWrap(True)
        v.addWidget(desc)
        v.addSpacing(8)

        row = QHBoxLayout()
        for key, title_txt, sub_txt in (
            ("fl2027", "SP Football Life 2027", "Reads SP Football Life 2027/2026 (.cpk, FL Mod Studio tables, FL EDIT00000000)"),
            ("pes2021", "eFootball PES 2021", "Reads Steam eFootball PES 2021 (.cpk, Sider livecpk, PES 2021 EDIT00000000)"),
            ("wepes", "PES 2021 Option File\n(WEPES folder)", "Reads an uninstalled WEPES folder (.ted + .png kits & emblems). No game install or key needed."),
            ("worldzip", "FL World Pack\n(GigaPack .zip)", "Reads an FL Mod Studio World Pack / GigaPack .zip in place: squads, emblems and Sider kits. Nothing to unpack or install."),
        ):
            btn = QPushButton(title_txt)
            btn.setMinimumSize(190, 56)
            f = btn.font()
            f.setBold(True)
            f.setPointSize(f.pointSize() + 1)
            btn.setFont(f)
            btn.setToolTip(sub_txt)
            if current == key:
                btn.setDefault(True)
            btn.clicked.connect(lambda _=False, k=key: self._pick(k))
            row.addWidget(btn)
        v.addLayout(row)

        fl_found = kits.default_game("fl2027")
        p21_found = kits.default_game("pes2021")
        wp_found = wepes.default_folder()
        hint = QLabel(
            "<small>"
            "FL 2027 detected: %s<br>"
            "PES 2021 detected: %s<br>"
            "WEPES detected: %s"
            "</small>" % (
                fl_found or "not found (browse manually)",
                p21_found or "not found (browse manually)",
                wp_found or "not found (browse manually)",
            )
        )
        hint.setWordWrap(True)
        v.addSpacing(4)
        v.addWidget(hint)
        self.setMinimumWidth(620)

    def _pick(self, key):
        self.source = key
        self.accept()


# ---------------------------------------------------------------- window

class Stealer(QMainWindow):
    def __init__(self, source="fl2027"):
        super().__init__()
        self.source = source if source in SOURCES else "fl2027"
        self.src = SOURCES[self.source]
        self.settings = reset_settings()
        self.of = None
        self.dirty = False
        self.backed_up = False
        self.db = None
        self.fl_status = ""
        self.plan = None
        self.gdb = None
        self.files = None
        self.edit = None

        # menu bar
        file_menu = self.menuBar().addMenu("&File")
        act_open = file_menu.addAction("&Open PES 6 option file...")
        act_open.setShortcut("Ctrl+O")
        act_open.triggered.connect(self.choose_option_file)
        self.act_save = file_menu.addAction("&Save to option file")
        self.act_save.setShortcut("Ctrl+S")
        self.act_save.triggered.connect(self.save_option_file)
        self.act_save_as = file_menu.addAction("Save to option file &as...")
        self.act_save_as.setShortcut("Ctrl+Shift+S")
        self.act_save_as.triggered.connect(self.save_option_file_as)
        file_menu.addSeparator()
        act_switch = file_menu.addAction("Switch source &game...")
        act_switch.triggered.connect(self.switch_source)
        file_menu.addSeparator()
        act_exit = file_menu.addAction("E&xit")
        act_exit.triggered.connect(self.close)

        w = QWidget()
        self.setCentralWidget(w)
        root = QVBoxLayout(w)

        # files: PES 6 on the left, source game on the right
        top = QHBoxLayout()
        g6 = self.pes6_box = QGroupBox("PES 6")
        grid = QGridLayout(g6)
        self.of_field = QLineEdit()
        self.of_field.setReadOnly(True)
        self.gdb_field = QLineEdit()
        self.gdb_field.setToolTip("Optional. With it, new players do not inherit the face of the player who "
                                  "had their id, kits can be installed and exports carry faces.")
        b_of, b_gdb = QPushButton("Open..."), QPushButton("Browse...")
        self.save_btn = QPushButton("Save option file")
        grid.addWidget(QLabel("Option file:"), 0, 0)
        grid.addWidget(self.of_field, 0, 1)
        grid.addWidget(b_of, 0, 2)
        grid.addWidget(self.save_btn, 0, 3)
        grid.addWidget(QLabel("Kitserver GDB:"), 1, 0)
        grid.addWidget(self.gdb_field, 1, 1)
        grid.addWidget(b_gdb, 1, 2)
        self.source_box = QGroupBox()
        gridf = QGridLayout(self.source_box)
        self.game_field = QLineEdit()
        self.fl_field = QLineEdit()
        self.fl_field.setPlaceholderText("optional: read from the game files when empty")
        self.save_field = QLineEdit()
        self.save_field.setReadOnly(True)
        self.game_label = QLabel("Game folder:")
        self.tables_label = QLabel("Tables:")
        self.save_label = QLabel()
        b_game, self.b_fl, self.b_save = QPushButton("Browse..."), QPushButton("Browse..."), QPushButton("Browse...")
        self.b_game = b_game
        self.switch_btn = QPushButton("Switch game...")
        self.switch_btn.setToolTip("Reset source settings and switch between Football Life 2027, eFootball PES 2021 and WEPES.")
        self.key_btn = QPushButton("Key...")
        self.b_fl_clear = QPushButton("Use game")
        self.b_fl_clear.setToolTip("Forget the tables folder and read the squads from the game files.")
        gridf.addWidget(self.game_label, 0, 0)
        gridf.addWidget(self.game_field, 0, 1)
        gridf.addWidget(b_game, 0, 2)
        gridf.addWidget(self.switch_btn, 0, 3)
        gridf.addWidget(self.tables_label, 1, 0)
        gridf.addWidget(self.fl_field, 1, 1)
        gridf.addWidget(self.b_fl, 1, 2)
        gridf.addWidget(self.b_fl_clear, 1, 3)
        gridf.addWidget(self.save_label, 2, 0)
        gridf.addWidget(self.save_field, 2, 1)
        gridf.addWidget(self.b_save, 2, 2)
        gridf.addWidget(self.key_btn, 2, 3)
        top.addWidget(g6, 1)
        top.addWidget(self.source_box, 1)
        root.addLayout(top)
        self.status = QLabel(" ")
        root.addWidget(self.status)

        # middle
        mid = QHBoxLayout()
        self.from_box = QGroupBox()
        vl = QVBoxLayout(self.from_box)
        self.league = QComboBox()
        self.fl_search = QLineEdit()
        self.fl_search.setPlaceholderText("Search a team")
        self.fl_list = QListWidget()
        vl.addWidget(self.league)
        vl.addWidget(self.fl_search)
        vl.addWidget(self.fl_list)
        self.from_box.setFixedWidth(230)
        self.squad_box = QGroupBox("Squad")
        vs = QVBoxLayout(self.squad_box)
        self.model = PlanModel(self.src["short"])
        self.table = QTableView()
        self.table.setModel(self.model)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableView.SelectRows)
        self.table.verticalHeader().setDefaultSectionSize(20)
        hh = self.table.horizontalHeader()
        for i, wd in enumerate((28, 32, 150, 40, 34, 34, 110, 34, 180)):
            self.table.setColumnWidth(i, wd)
        hh.setStretchLastSection(True)
        hh.setSectionResizeMode(2, QHeaderView.Stretch)
        vs.addWidget(self.table)
        gr = self.to_box = QGroupBox("To: PES 6 team")
        vr = QVBoxLayout(gr)
        self.pes_search = QLineEdit()
        self.pes_search.setPlaceholderText("Search a team")
        self.pes_list = QListWidget()
        vr.addWidget(self.pes_search)
        vr.addWidget(self.pes_list)
        gr.setFixedWidth(230)
        mid.addWidget(self.from_box)
        mid.addWidget(self.squad_box, 1)
        mid.addWidget(gr)
        root.addLayout(mid, 1)

        # options and buttons
        bottom = QHBoxLayout()
        opts = QVBoxLayout()
        self.keep = QCheckBox("Keep players already in the option file (matched by name)")
        self.keep.setChecked(True)
        self.stats = QCheckBox("Update their abilities too")
        self.stats.setChecked(True)
        self.rename = QCheckBox()
        for c in (self.keep, self.stats, self.rename):
            opts.addWidget(c)
        bottom.addLayout(opts)
        bottom.addStretch(1)
        self.export_kits_btn = QPushButton("Export kits...")
        self.export_kits_btn.setToolTip("Converts the kits to PES 6 kitserver kits (pa, pb, ga... with all.png "
                                        "and config.txt) and saves them in a folder.")
        self.export_btn = QPushButton("Export squad...")
        self.export_btn.setToolTip("Saves the team (squad placed for the selected PES 6 team, kits and emblem) "
                                   "as a .pes6team package for PES Editor AIo (Team > Import team).")
        self.export_league_btn = QPushButton("Export whole league...")
        self.export_league_btn.setToolTip("Exports every team in the selected league to PES 6 format: converted "
                                          "PES 6 kits (pa, pb, ga...) and .pes6team packages (when a PES 6 option "
                                          "file is open).")
        self.steal_league_btn = QPushButton("Steal whole league...")
        self.steal_league_btn.setToolTip("Steals every team of the selected league straight into the option file: "
                                         "each team goes to the PES 6 club with its name or to the clubs you pick "
                                         "(fill a whole PES 6 league slot by slot), with its kits if a GDB is set.")
        self.kits_btn = QPushButton("Steal kits")
        for b in (self.export_kits_btn, self.export_btn, self.export_league_btn, self.steal_league_btn,
                  self.kits_btn):
            b.setMinimumHeight(32)
        self.steal_btn = QPushButton("Steal squad")
        f = self.steal_btn.font()
        f.setBold(True)
        self.steal_btn.setFont(f)
        self.steal_btn.setMinimumHeight(32)
        bottom.addWidget(self.export_kits_btn)
        bottom.addWidget(self.export_btn)
        bottom.addWidget(self.export_league_btn)
        bottom.addSpacing(16)
        bottom.addWidget(self.kits_btn)
        bottom.addWidget(self.steal_league_btn)
        bottom.addWidget(self.steal_btn)
        root.addLayout(bottom)
        self.resize(1200, 700)

        # signals
        b_of.clicked.connect(self.choose_option_file)
        self.b_fl.clicked.connect(self.choose_fl)
        b_gdb.clicked.connect(self.choose_gdb)
        b_game.clicked.connect(self.choose_game)
        self.switch_btn.clicked.connect(self.switch_source)
        self.b_save.clicked.connect(self.choose_fl_save)
        self.key_btn.clicked.connect(self.choose_fl_key)
        self.b_fl_clear.clicked.connect(self.use_game_tables)
        self.kits_btn.clicked.connect(self.do_kits)
        self.export_kits_btn.clicked.connect(self.do_export_kits)
        self.export_btn.clicked.connect(self.do_export)
        self.export_league_btn.clicked.connect(self.do_export_league)
        self.steal_league_btn.clicked.connect(self.do_steal_league)
        self.save_btn.clicked.connect(self.save_option_file)
        self.league.currentIndexChanged.connect(self.fill_fl)
        self.fl_search.textChanged.connect(self.fill_fl)
        self.pes_search.textChanged.connect(self.fill_pes)
        self.fl_list.currentItemChanged.connect(self.fl_changed)
        self.pes_list.currentItemChanged.connect(lambda *a: self.replan())
        self.keep.toggled.connect(self.keep_toggled)
        self.steal_btn.clicked.connect(self.do_steal)

        self.apply_source(self.source)

    def _task(self, title, fn):
        """Runs fn() in a worker thread behind an indeterminate progress dialog and returns its result."""
        owner = QApplication.activeWindow() or self
        box = QProgressDialog(title, None, 0, 0, owner)
        box.setWindowTitle(APP)
        box.setWindowModality(Qt.ApplicationModal)
        box.setCancelButton(None)
        box.setMinimumDuration(0)
        box.show()

        class _Worker(QThread):
            def __init__(self):
                super().__init__()
                self.result = None
                self.error = None

            def run(self):
                try:
                    self.result = fn()
                except Exception as e:      # noqa: BLE001 - re-raised in the caller's thread
                    self.error = e

        t = _Worker()
        loop = QEventLoop()
        t.finished.connect(loop.quit)
        t.start()
        loop.exec()
        t.wait()
        box.close()
        if t.error is not None:
            raise t.error
        return t.result

    def apply_source(self, source):
        """Configures UI labels, defaults and caches for 'fl2027', 'pes2021' or 'wepes' (fresh state)."""
        self.source = source if source in SOURCES else "fl2027"
        self.src = SOURCES[self.source]
        is_wepes = self.source in NO_KEY_SOURCES
        is_zip = self.source == "worldzip"
        lbl = self.src["label"]
        short = self.src["short"]
        self.setWindowTitle("%s %s — %s" % (APP, __version__, lbl))
        self.source_box.setTitle(lbl)
        self.from_box.setTitle("From: %s" % lbl)
        self.game_label.setText("World Pack .zip:" if is_zip else "WEPES folder:" if is_wepes else "Game folder:")
        self.save_label.setText("%s option file:" % short)
        self.rename.setText("Rename the PES 6 club to the %s name" % short)
        self.model.set_source(short)
        for w in (self.tables_label, self.fl_field, self.b_fl, self.b_fl_clear,
                  self.save_label, self.save_field, self.b_save, self.key_btn):
            w.setVisible(not is_wepes)
        if is_zip:
            self.game_field.setToolTip("FL Mod Studio World Pack / GigaPack .zip: squads, emblems and Sider kits "
                                       "are read straight from the .zip (kit folders are extracted to a cache "
                                       "only when you open a team's kits).")
        elif is_wepes:
            self.game_field.setToolTip("Uninstalled PES 2021 Option File folder (WEPES): reads .ted team files "
                                       "and .png kits & emblems directly. No game install or key needed.")
        else:
            self.game_field.setToolTip("%s game folder: squads, kits and emblems are read from its .cpk files." % lbl)
            self.fl_field.setToolTip(
                "Optional: unpacked pesdb tables folder (Player.bin, Team.bin...). "
                "Without it the squads are read directly from the game's .cpk files."
            )
            self.save_field.setToolTip(
                "%s option file (%s): squads and team names after your in-game changes. "
                "Encrypted with %s's own key: give it once with Key... (kept separately per game)."
                % (lbl, self.src["save_hint"], short)
            )
            self.key_btn.setToolTip(self.src["key_title"] + " (kept separately in PES 6 Stealer's settings folder).")

        # reset source-side state
        for k in ("game", "tables", "flSave"):
            self.settings.pop(k, None)
        save_settings(self.settings)
        self.files = None
        self.db = None
        self.edit = None
        self.plan = None
        self.fl_status = ""
        self.game_field.setText("")
        self.fl_field.setText("")
        self.save_field.setText("")
        self.league.blockSignals(True)
        self.league.clear()
        self.league.blockSignals(False)
        self.fl_list.clear()
        self.model.set_plan(None, None)

        if is_zip:
            g = self.settings.get("worldzip", "")
        else:
            g = wepes.default_folder() if is_wepes else kits.default_game(self.source)
        if g and (os.path.isdir(g) or (is_zip and worldzip.is_world_zip(g))):
            self.game_field.setText(g)
        if not is_wepes:
            self.load_edit()
        if self.game_field.text():
            self.load_fl(None)
        if self.of is None and not self.fl_status:
            self.status.setText("Open your PES 6 option file (KONAMI-WIN32PES6OPT) and choose the %s folder." % lbl)
        elif self.of is None:
            self.status.setText("%s  Open your PES 6 option file (KONAMI-WIN32PES6OPT)." % self.fl_status)
        self.replan()
        self.update_buttons()

    def switch_source(self):
        dlg = SourceDialog(self, current=self.source)
        if dlg.exec() == QDialog.Accepted and dlg.source:
            self.apply_source(dlg.source)

    # ------------------------------------------------------------ option file

    def choose_option_file(self):
        if not self.confirm_discard():
            return
        start = os.path.dirname(self.of.path) if self.of else os.path.join(os.path.expanduser("~"), "Documents",
                                                                            "KONAMI")
        f, _ = QFileDialog.getOpenFileName(self, "PES 6 option file (KONAMI-WIN32PES6OPT)", start)
        if f:
            self.open_option_file(f)

    def open_option_file(self, path):
        try:
            of = O.OptionFile(path)
        except (OSError, ValueError) as e:
            QMessageBox.critical(self, APP, "Could not read %s:\n%s" % (path, e))
            return
        self.of = of
        self.dirty = False
        self.backed_up = False
        self.of_field.setText(path)
        self.settings["optionFile"] = os.path.abspath(path)
        gk = "gdb|" + os.path.abspath(path).lower()
        g = self.settings.get(gk)
        if not g or not os.path.isdir(g):
            g = guess_gdb(path)
        self.set_gdb(g)
        save_settings(self.settings)
        self.fill_pes()
        self.status.setText("Option file: %d clubs and 64 national teams.%s"
                            % (O.CLUBS, "  " + self.fl_status if self.db is not None else ""))
        self.replan()

    def choose_gdb(self):
        d = QFileDialog.getExistingDirectory(self, "Kitserver GDB folder of the PES 6 patch", self.gdb_field.text())
        if d:
            self.set_gdb(d)
            if self.of is None:
                of_hint = guess_option_file(d)
                if of_hint and os.path.isfile(of_hint):
                    self.open_option_file(of_hint)
                    # Keep the user's chosen GDB if open_option_file resolved another
                    if self.gdb is None or os.path.normcase(self.gdb.dir) != os.path.normcase(d):
                        self.set_gdb(d)

    def set_gdb(self, d):
        if d and os.path.isdir(d):
            self.gdb = Gdb(d)
            self.gdb_field.setText(d)
            if self.of:
                self.settings["gdb|" + os.path.abspath(self.of.path).lower()] = d
                save_settings(self.settings)
        else:
            self.gdb = None
            self.gdb_field.setText("")

    def fill_pes(self):
        self.pes_list.blockSignals(True)
        cur = self.pes_list.currentItem().data(Qt.UserRole) if self.pes_list.currentItem() else None
        self.pes_list.clear()
        if self.of is not None:
            q = steal.norm(self.pes_search.text())
            for li in range(O.CLUBS + 64):
                n = O.team_name(self.of, li, self.gdb)
                if not q or q in steal.norm(n):
                    it = QListWidgetItem(n + ("   (national team)" if li >= O.CLUBS else ""))
                    it.setData(Qt.UserRole, li)
                    self.pes_list.addItem(it)
                    if li == cur:
                        self.pes_list.setCurrentItem(it)
        self.pes_list.blockSignals(False)

    def pes_li(self):
        it = self.pes_list.currentItem()
        return None if it is None else it.data(Qt.UserRole)

    def confirm_discard(self):
        if not self.dirty:
            return True
        r = QMessageBox.question(self, APP, "The option file has changes that are not saved. Save them now?",
                                 QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel)
        if r == QMessageBox.Yes:
            return self.save_option_file()
        return r == QMessageBox.No

    def save_option_file(self):
        if self.of is None:
            return False
        try:
            if not self.backed_up and os.path.isfile(self.of.path):
                bak = self.of.path + ".bak-" + time.strftime("%Y%m%d-%H%M%S")
                shutil.copy2(self.of.path, bak)
                self.backed_up = True
            self.of.save()
        except OSError as e:
            QMessageBox.critical(self, APP, "Error: %s" % e)
            return False
        self.dirty = False
        self.update_buttons()
        name = os.path.basename(self.of.path)
        self.status.setText("Saved %s (the original is kept as %s.bak-<date>)." % (name, name))
        return True

    def save_option_file_as(self):
        if self.of is None:
            return False
        start = self.of.path or os.path.join(os.path.expanduser("~"), "Documents", "KONAMI", "KONAMI-WIN32PES6OPT")
        f, _ = QFileDialog.getSaveFileName(self, "Save PES 6 option file as", start)
        if not f:
            return False
        try:
            if os.path.isfile(f):
                bak = f + ".bak-" + time.strftime("%Y%m%d-%H%M%S")
                shutil.copy2(f, bak)
            self.of.save(f)
        except OSError as e:
            QMessageBox.critical(self, APP, "Error: %s" % e)
            return False
        self.of.path = f
        self.of_field.setText(f)
        self.settings["optionFile"] = os.path.abspath(f)
        save_settings(self.settings)
        self.dirty = False
        self.backed_up = True
        self.update_buttons()
        self.status.setText("Saved %s." % os.path.basename(f))
        return True

    def closeEvent(self, ev):
        if self.confirm_discard():
            ev.accept()
        else:
            ev.ignore()

    # ------------------------------------------------------------ Football Life

    def choose_fl(self):
        d = QFileDialog.getExistingDirectory(self, "Folder with the FL tables (Player.bin, Team.bin...)",
                                             self.fl_field.text())
        if d:
            if not self.game_field.text():
                g = guess_game_from_hint(d, self.source)
                if g and os.path.isdir(g):
                    self.game_field.setText(g)
                    self.settings["game"] = g
                    save_settings(self.settings)
                    self.files = None
                    if self.edit is None and self.source not in NO_KEY_SOURCES:
                        self.load_edit()
            self.load_fl(d)

    def use_game_tables(self):
        self.settings["tables"] = ""
        save_settings(self.settings)
        self.fl_field.setText("")
        self.load_fl(None)

    def load_fl(self, folder):
        """Squads from a tables folder, the game's .cpk files, a WEPES folder or a World Pack .zip."""
        if self.source == "worldzip":
            z = self.game_field.text()
            if not worldzip.is_world_zip(z):
                return
            def read_zip():
                files = worldzip.ZipWorldFiles(z, os.path.join(os.path.dirname(settings_file()), "worldzip"))
                return fl.FLDatabase(files), files
            try:
                self.db, self.files = self._task("Reading the World Pack .zip...", read_zip)
            except (OSError, ValueError) as e:
                self.status.setText("Could not read the World Pack .zip: %s" % e)
                return
            self.settings["worldzip"] = z
            save_settings(self.settings)
            self.league.blockSignals(True)
            self.league.clear()
            self.league.addItem("All teams")
            self.league.addItems(self.db.leagues)
            self.league.blockSignals(False)
            self.fill_fl()
            self.fl_status = ("%s: %d players, %d teams, %d teams with Sider kits (%s)."
                              % (self.src["label"], len(self.db.players), len(self.db.teams),
                                 len(self.files.sider_kits), os.path.basename(z)))
            self.status.setText(self.fl_status)
            return
        if self.source == "wepes":
            g = self.game_field.text()
            if not g or not os.path.isdir(g):
                return
            def read_wepes():
                db = wepes.WepesDatabase(g)
                return db, wepes.WepesFiles(db)
            try:
                self.db, self.files = self._task("Reading the WEPES folder...", read_wepes)
            except (OSError, ValueError) as e:
                self.status.setText("Could not read the WEPES folder: %s" % e)
                return
            self.league.blockSignals(True)
            self.league.clear()
            self.league.addItem("All teams")
            self.league.addItems(self.db.leagues)
            self.league.blockSignals(False)
            self.fill_fl()
            self.fl_status = ("%s: %d players, %d teams (%s)."
                              % (self.src["label"], len(self.db.players), len(self.db.teams), self.db.describe()))
            self.status.setText(self.fl_status)
            return
        if folder is None:
            files = self.fl_files()
            if files is None:
                return
            source = files
        else:
            source = fl.pesdb_in(folder)
            if source is None:
                self.status.setText("No Player.bin, Team.bin and PlayerAssignment.bin in %s" % folder)
                return
        try:
            self.db = self._task("Reading the %s squads..." % self.src["short"],
                                 lambda: fl.FLDatabase(source))
        except (OSError, ValueError) as e:
            self.status.setText("Could not read the FL squads: %s" % e)
            return
        edit_note = ""
        if self.edit is not None:
            changed, missing = self.db.apply_edit(self.edit)
            edit_note = " %s option file: %d teams differ from the database%s." % (
                self.src["short"], changed, ", %d of its players are not in it" % missing if missing else "")
        if folder is not None:
            self.settings["tables"] = os.path.abspath(source)
            save_settings(self.settings)
            self.fl_field.setText(source)
        else:
            self.fl_field.setText("")
        self.league.blockSignals(True)
        self.league.clear()
        self.league.addItem("All teams")
        self.league.addItems(self.db.leagues)
        self.league.blockSignals(False)
        self.fill_fl()
        self.fl_status = ("%s: %d players, %d teams (from %s).%s"
                          % (self.src["label"], len(self.db.players), len(self.db.teams), self.db.describe(), edit_note))
        self.status.setText(self.fl_status)

    def edit_path(self):
        p = self.settings.get("flSave")
        return p if p and os.path.isfile(p) else fledit.default_path(self.source)

    def key_file(self):
        return os.path.join(settings_dir(), self.src["key_file"])

    def load_edit(self):
        """Reads the source game's option file when its key is known; shows what happened."""
        self.edit = None
        path = self.edit_path()
        if not path:
            self.save_field.setText("")
            self.save_field.setPlaceholderText("not found (%s)" % self.src["save_hint"])
            return
        when = time.strftime("%Y-%m-%d", time.localtime(os.stat(path).st_mtime))
        key = None
        try:
            with open(self.key_file(), "rb") as f:
                key = f.read()
        except OSError:
            pass
        if key is None:
            key = guess_key_for_edit(path, self.source)
            if key is not None:
                try:
                    with open(self.key_file(), "wb") as f:
                        f.write(key)
                except OSError:
                    pass
        if key is None:
            self.save_field.setText("%s   (%s; encrypted: give %s's key with Key...)" % (path, when, self.src["short"]))
            return
        try:
            self.edit = self._task("Reading %s's option file..." % self.src["short"],
                                   lambda: fledit.load(path, key))
        except (OSError, ValueError) as e:
            self.save_field.setText("%s   (%s; could not read it: %s)" % (path, when, e))
            return
        self.save_field.setText("%s   (%s; %d teams, %d edited players)"
                                % (path, when, len(self.edit.teams), self.edit.edited_players))

    def choose_fl_save(self):
        start = fledit.default_save_dir(self.source)
        f, _ = QFileDialog.getOpenFileName(self, "%s option file (EDIT00000000)" % self.src["label"], start)
        if f:
            self.settings["flSave"] = f
            save_settings(self.settings)
            if not self.game_field.text():
                g = guess_game_from_hint(f, self.source)
                if g and os.path.isdir(g):
                    self.game_field.setText(g)
                    self.settings["game"] = g
                    save_settings(self.settings)
                    self.files = None
            self.load_edit()
            self.reload_fl()

    def choose_fl_key(self):
        path = self.edit_path()
        if not path:
            QMessageBox.warning(self, APP, "Choose %s's option file (EDIT00000000) first." % self.src["short"])
            return
        f, _ = QFileDialog.getOpenFileName(self, self.src["key_title"],
                                           os.path.join(os.path.expanduser("~"), "Downloads"))
        if not f:
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            with open(f, "rb") as fh:
                blob = fh.read()
            with open(path, "rb") as fh:
                raw = fh.read()
            key = fledit.find_key(blob, raw)
        except OSError as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, APP, "Error: %s" % e)
            return
        QApplication.restoreOverrideCursor()
        if key is None:
            QMessageBox.warning(self, APP, "%s has no key that opens %s." % (os.path.basename(f), path))
            return
        with open(self.key_file(), "wb") as fh:
            fh.write(key)
        self.load_edit()
        self.reload_fl()

    def reload_fl(self):
        """Reads the FL squads again from the same source (to take FL's option file in or out)."""
        t = self.fl_field.text()
        if t:
            self.load_fl(t)
        elif self.game_field.text():
            self.load_fl(None)

    def fill_fl(self):
        self.fl_list.clear()
        if self.db is None:
            return
        lg = None if self.league.currentIndex() <= 0 else self.league.currentText()
        q = steal.norm(self.fl_search.text())
        for t in self.db.teams_of(lg):
            if t.squad and (not q or q in steal.norm(t.name)):
                it = QListWidgetItem(t.name)
                it.setData(Qt.UserRole, t.id)
                self.fl_list.addItem(it)
        self.update_buttons()

    def fl_team(self):
        it = self.fl_list.currentItem()
        return None if it is None or self.db is None else self.db.teams.get(it.data(Qt.UserRole))

    def fl_changed(self, *a):
        self.guess_pes_team()
        self.replan()
        self.update_buttons()

    # ------------------------------------------------------------ kits

    def choose_game(self):
        if self.source == "worldzip":
            f, _ = QFileDialog.getOpenFileName(self, "FL Mod Studio World Pack / GigaPack (.zip)",
                                               self.game_field.text(), "World Pack (*.zip)")
            if f:
                self.game_field.setText(f)
                self.files = None
                self.load_fl(None)
                self.update_buttons()
            return
        title = ("WEPES option file folder (containing .ted and .png files)" if self.source == "wepes"
                 else "%s game folder (with Data and download)" % self.src["label"])
        d = QFileDialog.getExistingDirectory(self, title, self.game_field.text())
        if d:
            self.game_field.setText(d)
            self.settings["game"] = d
            save_settings(self.settings)
            self.files = None
            if self.source not in NO_KEY_SOURCES and self.edit is None:
                self.load_edit()
            if self.source == "wepes" or not self.fl_field.text():
                self.load_fl(None)
            self.update_buttons()

    def fl_files(self, quiet=False):
        """The game's files (the .cpk tables of contents are read once and cached per source game)."""
        g = self.game_field.text()
        if self.source in NO_KEY_SOURCES:
            if self.files is not None and self.files.game == g:
                return self.files
            if self.source == "worldzip":
                if not worldzip.is_world_zip(g):
                    if not quiet:
                        QMessageBox.warning(self, APP, "Choose the World Pack .zip first.")
                    return None
                self.load_fl(None)
                return self.files
            if not g or not os.path.isdir(g):
                if not quiet:
                    QMessageBox.warning(self, APP, "Choose the WEPES folder first.")
                return None
            self.load_fl(None)
            return self.files
        if self.files is not None and self.files.game == g:
            return self.files
        if not g or not os.path.isdir(g):
            if not quiet:
                QMessageBox.warning(self, APP, "Choose %s's game folder first." % self.src["label"])
            return None
        self.status.setText("Reading the table of contents of %s's .cpk files (only the first time)..."
                            % self.src["label"])
        cache = os.path.join(os.path.dirname(settings_file()), "cpk-index", self.source)
        try:
            self.files = self._task("Reading %s's game files..." % self.src["label"],
                                    lambda: kits.FLFiles(g, cache))
        except (OSError, ValueError) as e:
            QMessageBox.critical(self, APP, "Could not read the game files:\n%s" % e)
            return None
        self.settings["game"] = g
        save_settings(self.settings)
        n = len(self.files.cpks)
        self.status.setText("%s game: %d .cpk files%s." % (self.src["label"], n, "" if not self.files.errors else
                                                           " (%d could not be read)" % len(self.files.errors)))
        return self.files

    def team_kits(self, title):
        """(files, FL team, kits) of the selected FL team, or None (after telling why)."""
        t = self.fl_team()
        if t is None:
            return None
        files = self.fl_files()
        if files is None:
            return None
        ks = kits.team_kits(files, t.id)
        if not ks:
            QMessageBox.information(self, title, "No kits of %s in the game files." % t.name)
            return None
        return files, t, ks

    def converter_name(self):
        """"pesmaster" (when its mapping was taken) or "own"."""
        c = self.settings.get("converter", "pesmaster")
        if c == "pesmaster" and not pesmaster.available(settings_dir()):
            return "own"
        return c

    def converter(self):
        if self.converter_name() == "pesmaster":
            return lambda im: pesmaster.convert(im, settings_dir())
        return kitconv.convert

    def converter_label(self):
        return "PES Master's mapping" if self.converter_name() == "pesmaster" else "PES 6 Stealer's own mapping"

    def convert_kits(self, files, ks):
        conv = self.converter()        # read the setting here, not in the worker thread
        return self._task("Converting the kits to PES 6...",
                          lambda: kits.to_pes6(files, ks, converter=conv))

    def do_kits(self):
        r = self.team_kits("Steal kits")
        if r is None:
            return
        d = KitsDialog(self, *r)
        d.setAttribute(Qt.WA_DeleteOnClose)
        d.exec()

    def out_dir(self, *sub):
        base = self.settings.get("exportFolder") or os.path.join(os.path.expanduser("~"), "Documents",
                                                                  "PES 6 Stealer")
        return os.path.join(base, *sub)

    def do_export_kits(self):
        r = self.team_kits("Export kits")
        if r is None:
            return
        files, t, ks = r
        start = self.settings.get("kitsFolder") or self.out_dir("kits")
        d = QFileDialog.getExistingDirectory(self, "Folder for the PES 6 kits of %s" % t.name, start)
        if not d:
            return
        self.settings["kitsFolder"] = d
        save_settings(self.settings)
        pks, problems = self.convert_kits(files, ks)
        folder = os.path.join(d, kits.ascii_name(t.name))
        try:
            written = kits.save_pes6(pks, folder)
        except OSError as e:
            QMessageBox.critical(self, "Export kits", "Error: %s" % e)
            return
        msg = ("%d kits of %s saved in\n%s\n\n(%s; %s). Copy the team folder into GDB\\uni and point "
               "uni\\map.txt to it, or use Steal kits to do it for a PES 6 team."
               % (len(pks), t.name, folder, ", ".join("%s = %s" % (k.folder, k.label) for k in pks),
                  self.converter_label()))
        if problems:
            msg += "\n\n" + "\n".join(problems)
        done(self, "Export kits", msg, folder if written else None)

    def do_export(self):
        if self.plan is None:
            return
        t = self.plan.team
        name = kits.ascii_name(t.name)
        start = os.path.join(self.settings.get("packageFolder") or self.out_dir(), name + ".pes6team")
        f, _ = QFileDialog.getSaveFileName(self, "Export squad for PES Editor AIo", start,
                                           "PES Editor team package (*.pes6team)")
        if not f:
            return
        if not f.lower().endswith(".pes6team"):
            f += ".pes6team"
        self.settings["packageFolder"] = os.path.dirname(f)
        save_settings(self.settings)
        self.plan.stats = self.stats.isChecked()
        pks, problems, emb = [], [], None
        files = self.fl_files(quiet=True)
        if files is not None:
            ks = kits.team_kits(files, t.id)
            pks, problems = self.convert_kits(files, ks)
            emb = kits.emblem(files, t.id)
        else:
            problems.append("No %s game folder: the package has no kits and no emblem." % self.src["label"])
        game = self.game_field.text()  # read the field here, not in the worker thread
        try:
            data, rep = self._task("Building the team package...",
                                   lambda: pes6team.build(self.of, self.db, self.plan, self.gdb, emb, pks,
                                                          game))
            os.makedirs(os.path.dirname(os.path.abspath(f)), exist_ok=True)
            with open(f, "wb") as fh:
                fh.write(data)
        except OSError as e:
            QMessageBox.critical(self, "Export squad", "Error: %s" % e)
            return
        msg = ("%s\n\nSaved %s.\nIn PES Editor AIo: select a team, then Team > Import team... and choose "
               "this file. Your option file here was not changed.\n\nThe squad is placed for the formation "
               "of %s (the PES 6 team selected here). Kits: %s."
               % (rep, f, O.team_name(self.of, self.plan.li, self.gdb), self.converter_label()))
        if problems:
            msg += "\n\n" + "\n".join(problems)
        done(self, "Export squad", msg, os.path.dirname(f))

    def _match_pes_li(self, t):
        """Returns the PES 6 team index whose name best matches t, or -1 if none."""
        import re
        if t is None or self.of is None:
            return -1
        name = re.sub(r"(?i)\b(CD|CSD|CA|FC|CF|SC|AC|Club|Deportes|SAD)\b", "", t.name)
        f = steal.norm(name)
        best, best_len = -1, 0
        for li in range(O.CLUBS + 64):
            n = steal.norm(O.team_name(self.of, li, self.gdb))
            if len(n) >= 4 and (n in f or f in n) and len(n) > best_len:
                best, best_len = li, len(n)
        return best

    def do_export_league(self):
        """Exports every team in the selected league to PES 6 format (kits + .pes6team packages)."""
        if self.db is None or self.league.currentIndex() <= 0:
            QMessageBox.information(self, "Export whole league", "Select a specific league on the left first.")
            return
        lg = self.league.currentText()
        teams = [t for t in self.db.teams_of(lg) if t.squad]
        if not teams:
            QMessageBox.information(self, "Export whole league", "No teams with squads in %s." % lg)
            return
        start = self.settings.get("leagueFolder") or self.out_dir("leagues")
        d = QFileDialog.getExistingDirectory(self, "Folder to export %s (%d teams)" % (lg, len(teams)), start)
        if not d:
            return
        self.settings["leagueFolder"] = d
        save_settings(self.settings)

        files = self.fl_files(quiet=True)
        conv = self.converter()
        keep = self.keep.isChecked()
        stats = self.stats.isChecked()
        game = self.game_field.text()
        out_root = os.path.join(d, kits.ascii_name(lg))
        kits_root = os.path.join(out_root, "kits")
        os.makedirs(out_root, exist_ok=True)

        prog = QProgressDialog("Exporting %s..." % lg, "Cancel", 0, len(teams), self)
        prog.setWindowTitle("Export whole league")
        prog.setWindowModality(Qt.WindowModal)
        prog.setMinimumDuration(0)

        pkgs_written = 0
        kits_written = 0
        summary_lines = ["League: %s (%d teams)" % (lg, len(teams)), "Converter: %s" % self.converter_label(), ""]
        all_problems = []
        canceled = False

        for i, t in enumerate(teams):
            if prog.wasCanceled():
                canceled = True
                break
            prog.setLabelText("Exporting %d/%d: %s..." % (i + 1, len(teams), t.name))
            prog.setValue(i)
            QApplication.processEvents()

            tname = kits.ascii_name(t.name)
            pks, problems, emb = [], [], None
            if files is not None:
                ks = kits.team_kits(files, t.id)
                if ks:
                    pks, problems = kits.to_pes6(files, ks, converter=conv)
                emb = kits.emblem(files, t.id)
            if pks:
                kits.save_pes6(pks, os.path.join(kits_root, tname))
                kits_written += len(pks)

            pkg_note = "no PES 6 option file open"
            if self.of is not None:
                li = self._match_pes_li(t)
                if li < 0:
                    li = 0
                plan = steal.plan(self.of, li, self.db, t, keep)
                plan.stats = stats
                if plan.entries:
                    data, _ = pes6team.build(self.of, self.db, plan, self.gdb, emb, pks, game)
                    pkg_path = os.path.join(out_root, tname + ".pes6team")
                    with open(pkg_path, "wb") as fh:
                        fh.write(data)
                    pkgs_written += 1
                    pkg_note = "%s.pes6team (%d players)" % (tname, len(plan.entries))
                else:
                    pkg_note = "0 players placed"

            kit_desc = ", ".join(k.folder for k in pks) if pks else "no kits"
            summary_lines.append("%s: %s | kits: %s" % (t.name, pkg_note, kit_desc))
            for pr in problems:
                all_problems.append("%s: %s" % (t.name, pr))

        prog.setValue(len(teams))
        prog.close()
        try:
            with open(os.path.join(out_root, "summary.txt"), "w", encoding="utf-8") as fh:
                fh.write("\n".join(summary_lines) + "\n")
                if all_problems:
                    fh.write("\nWarnings:\n" + "\n".join(all_problems) + "\n")
        except OSError:
            pass

        msg = ("%s%s exported to:\n%s\n\n"
               "Teams processed: %d / %d\n"
               "PES 6 kits saved: %d (in kits\\<team>\\pa, pb, ga...)\n"
               ".pes6team packages: %d%s\n"
               "Converter: %s."
               % ("Canceled. Partial " if canceled else "", lg, out_root,
                  len(summary_lines) - 3, len(teams), kits_written, pkgs_written,
                  "" if self.of is not None else " (open a PES 6 option file to also export .pes6team squads)",
                  self.converter_label()))
        if all_problems:
            msg += "\n\nWarnings (%d, see summary.txt):\n%s" % (len(all_problems), "\n".join(all_problems[:8]))
        done(self, "Export whole league", msg, out_root)

    def do_steal_league(self):
        """Steals every team of the selected league into the option file (EZ MISC. EDITOR's whole league)."""
        if self.of is None or self.db is None or self.league.currentIndex() <= 0:
            QMessageBox.information(self, "Steal whole league", "Open your option file and select a league first.")
            return
        lg = self.league.currentText()
        teams = [t for t in self.db.teams_of(lg) if t.squad]
        if not teams:
            QMessageBox.information(self, "Steal whole league", "No teams with squads in %s." % lg)
            return
        dlg = WholeLeagueDialog(self, lg, teams)
        if dlg.exec() != QDialog.Accepted:
            return
        files = self.fl_files(quiet=True) if dlg.kits.isChecked() else None
        prog = QProgressDialog("Stealing %s..." % lg, "Cancel", 0, len(teams), self)
        prog.setWindowTitle("Steal whole league")
        prog.setWindowModality(Qt.WindowModal)
        prog.setMinimumDuration(0)

        def progress(i, n, name):
            prog.setMaximum(n)
            prog.setValue(i)
            prog.setLabelText("Stealing %d/%d: %s..." % (i + 1, n, name))
            QApplication.processEvents()
            return prog.wasCanceled()

        try:
            rep, n = steal.steal_league(self.of, self.db, dlg.mappings(), keep=dlg.keep.isChecked(),
                                        stats=dlg.stats.isChecked(), rename=dlg.rename.isChecked(),
                                        gdb=self.gdb, files=files, converter=self.converter(),
                                        kits_tag=self.src["tag"], progress=progress)
        except (OSError, ValueError) as e:
            prog.close()
            QMessageBox.critical(self, "Steal whole league", "Error: %s" % e)
            return
        prog.close()
        if n:
            self.dirty = True
        self.fill_pes()
        out = QDialog(self)
        out.setWindowTitle("League stolen: %s (%d teams)" % (lg, n))
        v = QVBoxLayout(out)
        te = QPlainTextEdit(rep + '\n\nPress "Save option file" to write it (the original is kept as a .bak).')
        te.setReadOnly(True)
        te.setMinimumSize(720, 420)
        v.addWidget(te)
        bb = QDialogButtonBox(QDialogButtonBox.Ok)
        bb.accepted.connect(out.accept)
        v.addWidget(bb)
        out.exec()
        self.replan()

    def guess_pes_team(self):
        """Selects the PES 6 team whose name looks like the FL team's."""
        best = self._match_pes_li(self.fl_team())
        if best < 0:
            return
        if self.pes_search.text():
            self.pes_search.setText("")
        for i in range(self.pes_list.count()):
            if self.pes_list.item(i).data(Qt.UserRole) == best:
                self.pes_list.blockSignals(True)
                self.pes_list.setCurrentRow(i)
                self.pes_list.blockSignals(False)
                self.pes_list.scrollToItem(self.pes_list.item(i))
                return

    # ------------------------------------------------------------ plan and steal

    def keep_toggled(self, on):
        self.stats.setEnabled(on)
        self.replan()

    def replan(self):
        t, li = self.fl_team(), self.pes_li()
        if self.of is None or self.db is None or t is None or li is None:
            self.plan = None
            self.model.set_plan(None, self.db)
            self.squad_box.setTitle("Squad")
            self.update_buttons()
            return
        self.plan = steal.plan(self.of, li, self.db, t, self.keep.isChecked())
        self.model.set_plan(self.plan, self.db)
        k = sum(1 for e in self.plan.entries if e.match_id >= 0)
        target = O.team_name(self.of, li, self.gdb)
        self.squad_box.setTitle("%s  ->  %s   (first 11 = starters, placed for %s's formation)"
                                % (t.name, target, target))
        miss = "; NOT ENOUGH free ids for %d" % self.plan.alloc.missing if self.plan.alloc.missing else ""
        self.status.setText("%s [%s]: %d players; %d already in the option file%s."
                            % (t.name, t.league, len(t.squad), k, miss))
        self.update_buttons()

    def update_buttons(self):
        li = self.pes_li()
        has_kits = self.fl_team() is not None and bool(self.game_field.text())
        self.kits_btn.setEnabled(has_kits)
        self.export_kits_btn.setEnabled(has_kits)
        self.export_btn.setEnabled(self.plan is not None and bool(self.plan.entries))
        self.export_league_btn.setEnabled(self.db is not None and self.league.currentIndex() > 0)
        self.steal_league_btn.setEnabled(self.of is not None and self.db is not None
                                         and self.league.currentIndex() > 0)
        self.steal_btn.setEnabled(self.plan is not None and bool(self.plan.entries))
        self.save_btn.setEnabled(self.of is not None and self.dirty)
        self.act_save.setEnabled(self.of is not None and self.dirty)
        self.act_save_as.setEnabled(self.of is not None)
        self.rename.setEnabled(li is not None and li < O.CLUBS)
        if getattr(self, "fixed_steal_label", None):
            return
        self.steal_btn.setText("Steal squad" if li is None or self.of is None
                               else "Steal squad into " + O.team_name(self.of, li, self.gdb))

    def do_steal(self):
        if self.plan is None:
            return
        self.plan.stats = self.stats.isChecked()
        self.plan.rename = self.rename.isChecked() and self.plan.li < O.CLUBS
        target = O.team_name(self.of, self.plan.li, self.gdb)
        if QMessageBox.question(self, "Steal squad", "Replace the squad of %s with %s (%d players)?"
                                % (target, self.plan.team.name, len(self.plan.entries))) != QMessageBox.Yes:
            return
        try:
            rep = steal.apply(self.of, self.db, self.plan, self.gdb)
        except OSError as e:
            QMessageBox.critical(self, "Steal squad", "Error: %s" % e)
            return
        self.dirty = True
        self.fill_pes()
        dlg = QDialog(self)
        dlg.setWindowTitle("Squad stolen")
        v = QVBoxLayout(dlg)
        te = QPlainTextEdit(rep + '\n\nPress "Save option file" to write it (the original is kept as a .bak).')
        te.setReadOnly(True)
        te.setMinimumSize(620, 220)
        v.addWidget(te)
        bb = QDialogButtonBox(QDialogButtonBox.Ok)
        bb.accepted.connect(dlg.accept)
        v.addWidget(bb)
        dlg.exec()
        self.replan()


class WholeLeagueDialog(QDialog):
    """Maps every team of a source league to a PES 6 club (EZ MISC. EDITOR's "Steal whole league",
    for PES 6: clubs cannot be created, so a league is replaced club by club)."""

    def __init__(self, parent, league, teams):
        super().__init__(parent)
        self.p = parent
        self.teams = teams
        self.setWindowTitle("Steal whole league: %s" % league)
        v = QVBoxLayout(self)
        v.addWidget(QLabel("Each %s team goes to the PES 6 club chosen on its row (its squad and, if "
                           "checked, its kits replace that club's). Teams with the same name are mapped "
                           "already; <i>Fill the rest from</i> gives the others the next clubs from the club "
                           "you choose (a whole PES 6 league, slot by slot)." % parent.src["short"]))
        self.club_names = [O.team_name(parent.of, li, parent.gdb) for li in range(O.CLUBS)]
        fill = QHBoxLayout()
        fill.addWidget(QLabel("Fill the rest from:"))
        self.start = QComboBox()
        for li, n in enumerate(self.club_names):
            self.start.addItem("%03d  %s" % (li, n), li)
        fill.addWidget(self.start, 1)
        b_fill = QPushButton("Fill")
        b_fill.clicked.connect(self.fill_rest)
        fill.addWidget(b_fill)
        b_clear = QPushButton("Skip all")
        b_clear.clicked.connect(lambda: [c.setCurrentIndex(0) for c in self.combos])
        fill.addWidget(b_clear)
        v.addLayout(fill)
        grid_w = QWidget()
        grid = QGridLayout(grid_w)
        grid.addWidget(QLabel("<b>%s team</b>" % parent.src["short"]), 0, 0)
        grid.addWidget(QLabel("<b>Players</b>"), 0, 1)
        grid.addWidget(QLabel("<b>PES 6 club</b>"), 0, 2)
        self.combos = []
        auto = steal.auto_map_league(parent.of, teams, parent.gdb)
        for r, (t, li) in enumerate(zip(teams, auto), start=1):
            grid.addWidget(QLabel(t.name), r, 0)
            grid.addWidget(QLabel(str(len(t.squad))), r, 1)
            c = QComboBox()
            c.addItem("- skip -", -1)
            for k, n in enumerate(self.club_names):
                c.addItem("%03d  %s" % (k, n), k)
            c.setCurrentIndex(li + 1 if li >= 0 else 0)
            grid.addWidget(c, r, 2)
            self.combos.append(c)
        from PySide6.QtWidgets import QScrollArea
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setWidget(grid_w)
        v.addWidget(sc, 1)
        self.keep = QCheckBox("Keep players already in the option file (matched by name)")
        self.keep.setChecked(parent.keep.isChecked())
        self.stats = QCheckBox("Update their abilities too")
        self.stats.setChecked(parent.stats.isChecked())
        self.rename = QCheckBox("Rename the PES 6 clubs to the %s names" % parent.src["short"])
        self.rename.setChecked(True)
        self.kits = QCheckBox("Install their kits in the Kitserver GDB (%s)" % parent.converter_label())
        has_gdb = parent.gdb is not None and parent.gdb.ok()
        self.kits.setChecked(has_gdb)
        self.kits.setEnabled(has_gdb)
        if not has_gdb:
            self.kits.setToolTip("Choose the Kitserver GDB folder first.")
        for c in (self.keep, self.stats, self.rename, self.kits):
            v.addWidget(c)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Steal league")
        bb.accepted.connect(self.check_accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        self.resize(760, 560)

    def fill_rest(self):
        taken = {c.currentData() for c in self.combos if c.currentData() >= 0}
        nxt = self.start.currentData()
        for c in self.combos:
            if c.currentData() >= 0:
                continue
            while nxt < O.CLUBS and nxt in taken:
                nxt += 1
            if nxt >= O.CLUBS:
                break
            c.setCurrentIndex(nxt + 1)
            taken.add(nxt)
            nxt += 1

    def mappings(self):
        return [(t, c.currentData()) for t, c in zip(self.teams, self.combos)]

    def check_accept(self):
        used = [li for _, li in self.mappings() if li >= 0]
        if not used:
            QMessageBox.information(self, self.windowTitle(), "Map at least one team to a PES 6 club.")
            return
        dup = sorted({self.club_names[li] for li in used if used.count(li) > 1})
        if dup:
            QMessageBox.warning(self, self.windowTitle(), "Two teams go to the same club: %s" % ", ".join(dup))
            return
        self.accept()


def done(parent, title, msg, folder=None):
    """Message with an "Open folder" button."""
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setIcon(QMessageBox.Information)
    box.setText(msg)
    ob = box.addButton("Open folder", QMessageBox.ActionRole) if folder else None
    box.addButton(QMessageBox.Ok)
    box.exec()
    if ob is not None and box.clickedButton() is ob:
        QDesktopServices.openUrl(QUrl.fromLocalFile(folder))


def pil_pixmap(im):
    """QPixmap of a PIL image (through PNG bytes: Qt keeps no pointer to Python memory)."""
    import io
    b = io.BytesIO()
    im.save(b, "PNG")
    pm = QPixmap()
    pm.loadFromData(b.getvalue(), "PNG")
    return pm


class KitsDialog(QDialog):
    """The FL kits of a team, converted to PES 6: install them for a PES 6 team or save them."""

    CONVERTER = "https://www.pesmaster.com/kit-creator/converter/"

    def __init__(self, parent, files, team, ks):
        super().__init__(parent)
        self.files, self.team, self.ks = files, team, ks
        self.setWindowTitle("Kits of %s (%s)" % (team.name, parent.src["label"]))
        v = QVBoxLayout(self)

        conv_row = QHBoxLayout()
        conv_row.addWidget(QLabel("Converter:"))
        self.conv = QComboBox()
        self.conv.addItem("PES Master's mapping", "pesmaster")
        self.conv.addItem("PES 6 Stealer's own mapping", "own")
        conv_row.addWidget(self.conv)
        self.get_pm = QPushButton("Get PES Master's mapping...")
        self.get_pm.setToolTip("Takes the PES 6 mapping of PES Master's web kit converter (UV table, overlay and "
                               "finish) and keeps it on this computer, in the settings folder.")
        conv_row.addWidget(self.get_pm)
        self.conv_info = QLabel()
        conv_row.addWidget(self.conv_info, 1)
        v.addLayout(conv_row)

        self.row = QHBoxLayout()
        self.cards = []
        for k in ks:
            box = QVBoxLayout()
            pics = QHBoxLayout()
            pic = QLabel()
            pic.setFixedSize(180, 180)
            pic.setAlignment(Qt.AlignCenter)
            pic.setStyleSheet("background:#2b2b2b; color:#ddd")
            pics.addWidget(pic)
            mini = QLabel()
            mini.setFixedSize(130, 180)
            mini.setAlignment(Qt.AlignCenter)
            mini.setStyleSheet("background:#3c6e3c; color:#ddd")
            pics.addWidget(mini)
            box.addLayout(pics)
            lab = QLabel()
            lab.setAlignment(Qt.AlignCenter)
            box.addWidget(lab)
            self.row.addLayout(box)
            self.cards.append((k, pic, mini, lab))
        v.addLayout(self.row)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            for k, pic, mini, lab in self.cards:
                if not k.texture:
                    pic.setText("Plain-colour kit\n(no texture)")
                    continue
                try:
                    im = kits.texture(files, k.texture)
                except (OSError, ValueError) as e:
                    im = None
                    pic.setText("Could not read\n%s" % e)
                if im is not None:
                    pic.setPixmap(pil_pixmap(im.resize((180, 180))))
                elif not pic.text():
                    pic.setText("%s.ftex\nis not in the game files" % k.texture)
        finally:
            QApplication.restoreOverrideCursor()
        self.info = QLabel()
        self.info.setWordWrap(True)
        v.addWidget(self.info)

        li = parent.pes_li()
        self.li = li if parent.of is not None else None
        target = O.team_name(parent.of, li, parent.gdb) if self.li is not None else None
        bb = QHBoxLayout()
        self.install = QPushButton("Install for %s" % target if target else "Install for a PES 6 team")
        f = self.install.font()
        f.setBold(True)
        self.install.setFont(f)
        self.can_install = target is not None and parent.gdb is not None and parent.gdb.ok()
        if parent.gdb is None or not parent.gdb.ok():
            self.install.setToolTip("Choose the PES 6 kitserver GDB folder first.")
        elif target is None:
            self.install.setToolTip("Select the PES 6 team (right list) first.")
        else:
            self.install.setToolTip("Copies pa, pb, ga... into GDB\\uni and points uni\\map.txt to them for "
                                    "%s (the old line is commented out, map.txt.bak keeps the original)." % target)
        self.save6 = QPushButton("Save PES 6 kits...")
        savefl = QPushButton("Save FL PNGs...")
        savefl.setToolTip("The original PES 2021 textures (for PES Master's web converter or an editor).")
        web = QPushButton("PES Master web converter")
        close = QPushButton("Close")
        for w in (self.install, self.save6, savefl, web):
            bb.addWidget(w)
        bb.addStretch(1)
        bb.addWidget(close)
        v.addLayout(bb)
        self.install.clicked.connect(self.do_install)
        self.save6.clicked.connect(lambda: (self.accept(), parent.do_export_kits()))
        savefl.clicked.connect(self.do_save_fl)
        web.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(self.CONVERTER)))
        close.clicked.connect(self.accept)
        self.get_pm.clicked.connect(self.get_mapping)
        self.conv.blockSignals(True)
        self.conv.setCurrentIndex(0 if parent.converter_name() == "pesmaster" else 1)
        self.conv.blockSignals(False)
        self.conv.currentIndexChanged.connect(self.converter_changed)
        self.refresh()

    def converter_changed(self):
        p = self.parent()
        want = self.conv.currentData()
        if want == "pesmaster" and not pesmaster.available(settings_dir()):
            if not self.get_mapping():
                self.conv.blockSignals(True)
                self.conv.setCurrentIndex(1)
                self.conv.blockSignals(False)
                return
        p.settings["converter"] = want
        save_settings(p.settings)
        self.refresh()

    def get_mapping(self):
        """Downloads (or loads from a saved copy of the script) PES Master's mapping. True when done."""
        box = QMessageBox(self)
        box.setWindowTitle("PES Master's mapping")
        box.setText("PES 6 Stealer can take the PES 6 mapping of PES Master's web kit converter and keep it on "
                    "this computer (it is not part of the program).\n\nDownload it now from pesmaster.com, or "
                    "load the converter's script (index.*.js) that you saved yourself?")
        dl = box.addButton("Download", QMessageBox.AcceptRole)
        fl_ = box.addButton("Load file...", QMessageBox.ActionRole)
        box.addButton(QMessageBox.Cancel)
        box.exec()
        b = box.clickedButton()
        try:
            if b is dl:
                QApplication.setOverrideCursor(Qt.WaitCursor)
                try:
                    rep = pesmaster.download(settings_dir())
                finally:
                    QApplication.restoreOverrideCursor()
            elif b is fl_:
                f, _ = QFileDialog.getOpenFileName(self, "PES Master converter script (index.*.js) or UV table",
                                                   os.path.join(os.path.expanduser("~"), "Downloads"))
                if not f:
                    return False
                rep = pesmaster.load_file(settings_dir(), f)
            else:
                return False
        except (OSError, ValueError) as e:
            QMessageBox.warning(self, "PES Master's mapping", "Could not get it: %s" % e)
            return False
        p = self.parent()
        p.settings["converter"] = "pesmaster"
        save_settings(p.settings)
        self.conv.blockSignals(True)
        self.conv.setCurrentIndex(0)
        self.conv.blockSignals(False)
        QMessageBox.information(self, "PES Master's mapping", "Mapping taken: %s.\nKept in %s"
                                % (rep, pesmaster.folder(settings_dir())))
        self.refresh()
        return True

    def refresh(self):
        """Converts the kits with the chosen converter and shows them."""
        p = self.parent()
        have = pesmaster.available(settings_dir())
        i = pesmaster.info(settings_dir())
        self.get_pm.setText("Update PES Master's mapping..." if have else "Get PES Master's mapping...")
        self.conv_info.setText(("<small>PES Master's mapping taken %s</small>" % i.get("date", "")).replace(" </", "</")
                               if have else "<small>PES Master's mapping not taken yet</small>")
        self.pks, self.problems = p.convert_kits(self.files, self.ks)
        by_label = {k.label: k for k in self.pks}
        for k, pic, mini, lab in self.cards:
            pk = by_label.get(k.label)
            mini.clear()
            if pk is not None:
                m = kitconv.mini_kit(pk.image, 1)
                mini.setPixmap(pil_pixmap(m).scaled(124, 176, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            tex_lbl = os.path.basename(k.texture) if k.texture else "-"
            lab.setText("<b>%s</b>%s<br>%s" % (k.label, " &rarr; " + pk.folder if pk else "", tex_lbl))
        self.install.setEnabled(bool(self.pks) and self.can_install)
        self.save6.setEnabled(bool(self.pks))
        self.info.setText("Left: the FL texture (PES 2021, 2048x2048). Right: the PES 6 kit made from it with %s "
                          "(all.png 1024x1024 for kitserver, model 33), seen like the kit selection screen. "
                          "Numbers and name letters stay the game's." % p.converter_label())

    def do_install(self):
        p = self.parent()
        kid = self.li + 64 if self.li < O.CLUBS else self.li - O.CLUBS
        target = O.team_name(p.of, self.li, p.gdb)
        old = p.gdb.mapped("uni", kid)
        if QMessageBox.question(self, "Steal kits", "Give %s the kits of %s (%s)?\n\nNow: %s"
                                % (target, self.team.name, ", ".join(k.folder for k in self.pks),
                                   old or "no kitserver kits")) != QMessageBox.Yes:
            return
        stamp = time.strftime("%Y%m%d-%H%M%S")
        try:
            rel = kits.install(p.gdb, kid, self.team.name, self.pks, stamp, tag=p.src["tag"])
        except OSError as e:
            QMessageBox.critical(self, "Steal kits", "Error: %s" % e)
            return
        msg = ("Kits of %s installed for %s:\nGDB\\uni\\%s\n\nuni\\map.txt now points kit id %d there "
               "(old line commented out; backup map.txt.bak-%s). Restart PES 6 to see them."
               % (self.team.name, target, rel, kid, stamp))
        if self.problems:
            msg += "\n\n" + "\n".join(self.problems)
        done(self, "Steal kits", msg, p.gdb.resolve("uni", rel))

    def do_save_fl(self):
        p = self.parent()
        start = p.settings.get("pngFolder") or p.out_dir("FL textures")
        d = QFileDialog.getExistingDirectory(self, "Folder for the FL textures", start)
        if not d:
            return
        p.settings["pngFolder"] = d
        save_settings(p.settings)
        try:
            saved, problems = p._task("Saving the FL textures...",
                                      lambda: kits.export(self.files, self.team.name, self.ks, d, True))
        except OSError as e:
            saved, problems = [], [str(e)]
        folder = os.path.join(d, kits.safe(self.team.name))
        msg = "%d PNG saved in %s" % (len(saved), folder)
        if problems:
            msg += "\n\n" + "\n".join(problems)
        done(self, "Steal kits", msg, folder if saved else None)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP)
    icon = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.png")
    if os.path.isfile(icon):
        app.setWindowIcon(QIcon(icon))
    reset_settings()
    dlg = SourceDialog()
    if dlg.exec() != QDialog.Accepted or not dlg.source:
        return 0
    w = Stealer(source=dlg.source)
    w.show()
    return app.exec()
