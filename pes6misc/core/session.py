"""PES6Session: one PES 6 install + one KONAMI-WIN32PES6OPT, loaded once and shared by every tab
(like FLSession in EZ MISC. EDITOR). Tabs change the option file in memory and call mark_dirty();
the main window's *Save All* writes it with a backup."""

from __future__ import annotations

import json
import os
from pathlib import Path

from pes6stealer import optionfile as of_mod
from pes6stealer.gdb import Gdb, auto_gdb

from . import backup

APP_DATA_DIR = os.path.join(
    os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config"),
    "PES6MISC",
)
SETTINGS_PATH = os.path.join(APP_DATA_DIR, "settings.json")
BACKUP_DIR = os.path.join(APP_DATA_DIR, "backups")

CHANT_TABLE_END = 0x7AEE20 + 274 * 4  # PES6.exe must be at least this big (chant table)


def load_settings() -> dict:
    try:
        with open(SETTINGS_PATH, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def save_settings(data: dict) -> None:
    try:
        os.makedirs(APP_DATA_DIR, exist_ok=True)
        with open(SETTINGS_PATH, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)
    except OSError:
        pass


def find_pes6_exe(game_dir: str) -> Path | None:
    """PES6.exe of an install (any .exe big enough to hold the chant table as a fallback)."""
    p = Path(game_dir) if game_dir else None
    if p is None or not p.is_dir():
        return None
    for cand in ("PES6.exe", "pes6.exe"):
        f = p / cand
        if f.is_file() and f.stat().st_size > CHANT_TABLE_END:
            return f
    try:
        for f in p.iterdir():
            if f.is_file() and f.suffix.lower() == ".exe" and f.stat().st_size > CHANT_TABLE_END:
                return f
    except OSError:
        pass
    return None


def is_pes6_dir(path: str) -> bool:
    return bool(path) and os.path.isdir(path) and (
        any(os.path.isfile(os.path.join(path, n)) for n in ("PES6.exe", "pes6.exe")) or bool(auto_gdb(path)))


def detect_pes6_dir() -> str:
    """First folder at the root of a drive (D: first) with PES6.exe and Kitserver\\GDB."""
    if os.name != "nt":
        return ""
    for drive in "DEFGHIJC":
        root = Path(f"{drive}:/")
        if not root.exists():
            continue
        try:
            for p in root.iterdir():
                if p.is_dir() and auto_gdb(str(p)) and any((p / exe).is_file() for exe in ("PES6.exe", "pes6.exe")):
                    return str(p)
        except OSError:
            continue
    return ""


def detect_option_file(game_dir: str = "") -> str:
    """Newest KONAMI-WIN32PES6OPT in Documents\\KONAMI (or inside the patch folder)."""
    roots = [Path.home() / "Documents" / "KONAMI"]
    if game_dir:
        roots.append(Path(game_dir))
    found: list[Path] = []
    for docs in roots:
        if not docs.is_dir():
            continue
        for r, _, files in os.walk(docs):
            for fn in files:
                if fn.upper() == "KONAMI-WIN32PES6OPT":
                    p = Path(r) / fn
                    try:
                        if p.stat().st_size >= of_mod.LENGTH:
                            found.append(p)
                    except OSError:
                        pass
        if found:
            break
    if not found:
        return ""
    found.sort(key=lambda x: x.stat().st_mtime, reverse=True)
    return str(found[0])


class PES6Session:
    """Game folder (PES6.exe, Kitserver\\GDB, dat\\*.afs) + option file, shared by all tabs."""

    def __init__(self, game_dir: str, of_path: str = ""):
        self.game_dir = game_dir or ""
        self.of_path = of_path or ""
        gdir = auto_gdb(self.game_dir) if self.game_dir else None
        self.gdb_dir = gdir or ""
        self.gdb = Gdb(gdir) if gdir else None
        self.exe_path = find_pes6_exe(self.game_dir)
        self.of: of_mod.OptionFile | None = None
        if self.of_path:
            if not os.path.isfile(self.of_path):
                raise FileNotFoundError(f"Option file not found: {self.of_path}")
            self.of = of_mod.OptionFile(self.of_path)
        self._dirty = False

    # -- teams ---------------------------------------------------------
    def teams(self) -> list[tuple[int, str, bool]]:
        """(list index, name, is_club) for every team, clubs first (PES Editor order)."""
        if self.of is None:
            return []
        out = []
        for li in range(of_mod.CLUBS + 64):
            try:
                name = of_mod.team_name(self.of, li, self.gdb)
            except Exception:
                name = f"Team {li}"
            out.append((li, (name or f"Team {li}").strip(), of_mod.is_club(li)))
        return out

    # -- dirty / save --------------------------------------------------
    @property
    def is_dirty(self) -> bool:
        return self._dirty and self.of is not None

    def mark_dirty(self) -> None:
        self._dirty = True

    def save(self) -> list[str]:
        """Writes the option file (backup in %APPDATA%\\PES6MISC\\backups first). Returns saved files."""
        if not self.is_dirty:
            return []
        backup.make_backup(self.of_path, BACKUP_DIR)
        self.of.save(self.of_path)
        self._dirty = False
        return [os.path.basename(self.of_path)]
