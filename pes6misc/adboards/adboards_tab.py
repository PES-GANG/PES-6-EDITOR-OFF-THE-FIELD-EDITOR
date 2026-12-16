"""PES 6 Stadium Adboards tab: browse, preview, export, replace and copy GDB/stadiums adboards."""

from __future__ import annotations

import datetime
import os
import shutil
from pathlib import Path

from PIL import Image
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QImage, QPixmap
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from pes6stealer.gdb import auto_gdb, child


def discover_stadium_adboards(game_dir: str) -> list[tuple[str, Path]]:
    """Return list of (stadium_display_name, adboards_dir) inside Kitserver/GDB/stadiums."""
    gdb = auto_gdb(game_dir)
    if not gdb:
        return []
    stad_root = child(gdb, "stadiums")
    if not stad_root:
        return []
    found: list[tuple[str, Path]] = []
    root_p = Path(stad_root)
    for r, dirs, _ in os.walk(root_p):
        for d in dirs:
            if d.lower() == "adboards":
                ad_dir = Path(r) / d
                rel = Path(r).relative_to(root_p)
                found.append((str(rel), ad_dir))
    found.sort(key=lambda t: t[0].lower())
    return found


def _pil_to_pixmap(img: Image.Image) -> QPixmap:
    rgba = img.convert("RGBA")
    q = QImage(rgba.tobytes("raw", "RGBA"), rgba.width, rgba.height, rgba.width * 4, QImage.Format.Format_RGBA8888)
    return QPixmap.fromImage(q.copy())


class AdboardsTab(QWidget):
    """Manage PES 6 stadium adboards inside Kitserver/GDB/stadiums/<stadium>/adboards."""

    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.game_dir = ""
        self.stadiums: list[tuple[str, Path]] = []
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

        body = QHBoxLayout()
        root.addLayout(body, 1)

        left = QVBoxLayout()
        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText("Filter stadiums...")
        self.ed_search.textChanged.connect(self._populate_stadiums)
        left.addWidget(self.ed_search)

        self.lst_stad = QListWidget()
        self.lst_stad.currentItemChanged.connect(self._on_stadium_selected)
        left.addWidget(self.lst_stad, 1)
        left_w = QWidget()
        left_w.setLayout(left)
        left_w.setFixedWidth(280)
        body.addWidget(left_w)

        right = QVBoxLayout()
        self.lst_files = QListWidget()
        self.lst_files.setMaximumHeight(160)
        self.lst_files.currentItemChanged.connect(self._on_file_selected)
        right.addWidget(QLabel("Adboard files in selected stadium:"))
        right.addWidget(self.lst_files)

        self.lbl_preview = QLabel("Select a PNG adboard to preview")
        self.lbl_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_preview.setMinimumHeight(240)
        self.lbl_preview.setStyleSheet("background:#1c2029; border:1px solid #374151; border-radius:6px;")
        right.addWidget(self.lbl_preview, 1)

        act = QHBoxLayout()
        b_rep = QPushButton("Replace file (with backup)...")
        b_rep.clicked.connect(self._replace_file)
        act.addWidget(b_rep)

        b_exp = QPushButton("Export file...")
        b_exp.clicked.connect(self._export_file)
        act.addWidget(b_exp)

        b_copy = QPushButton("Copy adboards to another stadium...")
        b_copy.clicked.connect(self._copy_to_stadium)
        act.addWidget(b_copy)

        b_open = QPushButton("Open folder")
        b_open.clicked.connect(self._open_folder)
        act.addWidget(b_open)
        act.addStretch(1)
        right.addLayout(act)
        body.addLayout(right, 1)

        self.lbl_status = QLabel("Load a PES 6 folder at the top to browse Kitserver GDB stadium adboards.")
        self.lbl_status.setStyleSheet("color:#94a3b8;")
        root.addWidget(self.lbl_status)

    def on_session_loaded(self) -> None:
        s = self.main.session
        self.game_dir = s.game_dir if s else ""
        self.stadiums = discover_stadium_adboards(self.game_dir) if self.game_dir else []
        self._populate_stadiums()
        self.lbl_status.setText(f"Found {len(self.stadiums)} stadium(s) with adboards in GDB/stadiums.")

    def _populate_stadiums(self):
        self.lst_stad.clear()
        self.lst_files.clear()
        q = self.ed_search.text().strip().lower()
        for name, path in self.stadiums:
            if q and q not in name.lower():
                continue
            it = QListWidgetItem(name)
            it.setData(Qt.ItemDataRole.UserRole, str(path))
            self.lst_stad.addItem(it)
        if self.lst_stad.count() > 0:
            self.lst_stad.setCurrentRow(0)

    def _selected_ad_dir(self) -> Path | None:
        it = self.lst_stad.currentItem()
        return Path(it.data(Qt.ItemDataRole.UserRole)) if it else None

    def _on_stadium_selected(self, cur, _prev):
        self.lst_files.clear()
        self.lbl_preview.setText("Select a PNG adboard to preview")
        ad_dir = self._selected_ad_dir()
        if not ad_dir or not ad_dir.is_dir():
            return
        for f in sorted(ad_dir.iterdir()):
            if f.is_file() and ".bak-" not in f.name:
                it = QListWidgetItem(f"{f.name} ({f.stat().st_size:,} B)")
                it.setData(Qt.ItemDataRole.UserRole, str(f))
                self.lst_files.addItem(it)
        if self.lst_files.count() > 0:
            self.lst_files.setCurrentRow(0)

    def _selected_file(self) -> Path | None:
        it = self.lst_files.currentItem()
        return Path(it.data(Qt.ItemDataRole.UserRole)) if it else None

    def _on_file_selected(self, cur, _prev):
        f = self._selected_file()
        if not f or not f.is_file():
            return
        if f.suffix.lower() in (".png", ".bmp", ".jpg", ".jpeg", ".tga"):
            try:
                im = Image.open(f)
                pm = _pil_to_pixmap(im)
                self.lbl_preview.setPixmap(
                    pm.scaled(self.lbl_preview.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                )
                return
            except Exception as exc:
                self.lbl_preview.setText(f"Preview error: {exc}")
                return
        self.lbl_preview.setText(f"Binary adboard container: {f.name} ({f.stat().st_size:,} bytes)")

    def _replace_file(self):
        f = self._selected_file()
        if not f:
            return
        src, _ = QFileDialog.getOpenFileName(self, f"Replace {f.name}", "", "All files (*)")
        if not src:
            return
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        bak = f.with_name(f"{f.name}.bak-{stamp}")
        shutil.copy2(f, bak)
        shutil.copy2(src, f)
        self.lbl_status.setText(f"Replaced {f.name} (backup: {bak.name})")
        self._on_file_selected(self.lst_files.currentItem(), None)

    def _export_file(self):
        f = self._selected_file()
        if not f:
            return
        dst, _ = QFileDialog.getSaveFileName(self, f"Export {f.name}", f.name, "All files (*)")
        if dst:
            shutil.copy2(f, dst)
            self.lbl_status.setText(f"Exported {dst}")

    def _copy_to_stadium(self):
        src_dir = self._selected_ad_dir()
        if not src_dir or len(self.stadiums) < 2:
            return
        names = [n for n, _ in self.stadiums]
        choice, ok = QInputDialog.getItem(self, "Copy adboards", "Target stadium:", names, 0, False)
        if not ok or not choice:
            return
        dst_dir = dict(self.stadiums)[choice]
        if dst_dir == src_dir:
            return
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        count = 0
        for f in src_dir.iterdir():
            if f.is_file() and ".bak-" not in f.name:
                target = dst_dir / f.name
                if target.exists():
                    shutil.copy2(target, target.with_name(f"{target.name}.bak-{stamp}"))
                shutil.copy2(f, target)
                count += 1
        self.lbl_status.setText(f"Copied {count} file(s) to {choice}")

    def _open_folder(self):
        d = self._selected_ad_dir()
        if d and d.is_dir():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(d)))
