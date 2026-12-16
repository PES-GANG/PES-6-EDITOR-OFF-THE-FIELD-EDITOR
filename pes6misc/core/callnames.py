"""PES 6 callnames: which commentary entry the commentator says for each player (Conocimiento-PES6 doc 08).

- Player record offset 48, u16 = entry of the language sound AFS (`s_sound.afs`, `e_sound.afs`...).
  0xCDCD = no callname (the commentator says nothing). 0 is treated the same.
- An entry "has audio" when it is a real ADX: empty entries are 72-byte silent ADX (The Den: 2,700 of the
  3,800 entries #8156-#11953). A Kitserver afs2fs file (`kitserver\\dat\\<afs>\\unknow_NNNNN.adx`) wins over
  the .afs entry.
- Names: the game's Edit Mode list (`0_text.afs` #485-#492, zlib, 48-byte records: 40-byte UTF-8 name + entry)
  when it can be read, plus the names of the players of the option file that use each entry.
"""

from __future__ import annotations

import os
import struct
import unicodedata
import zlib
from pathlib import Path

from pes6stealer import optionfile as of_mod
from pes6stealer.gdb import child

from . import adx

NONE_IDS = (0, 0xCDCD)
SILENT_MAX = 72  # bytes of an empty (silent) ADX entry
LANG_AFS = (
    ("Spanish", "s_sound.afs"),
    ("English", "e_sound.afs"),
    ("French", "f_sound.afs"),
    ("German", "g_sound.afs"),
    ("Italian", "i_sound.afs"),
    ("Japanese", "j_sound.afs"),
)
EDIT_LIST_ENTRIES = range(485, 493)  # 0_text.afs, one per language (The Den: #491)


def norm(s: str) -> str:
    """Upper case, no accents, only letters/digits/spaces (for searching)."""
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).upper()
    s = "".join(c if c.isalnum() else " " for c in s)
    return " ".join(s.split())


def find_languages(game_dir: str) -> list[tuple[str, str]]:
    """(label, afs name) of the commentary sound archives present in dat\\ (Spanish first)."""
    dat = child(game_dir, "dat") if game_dir else None
    out = []
    for label, name in LANG_AFS:
        if dat and os.path.isfile(os.path.join(dat, name)):
            out.append((f"{label} ({name})", name))
    if not out:  # nothing found: still offer them (afs2fs-only installs, tests)
        out = [(f"{label} ({name})", name) for label, name in LANG_AFS]
    return out


def afs_sizes(afs_path: str | Path) -> list[int]:
    """Size of every entry of an .afs (read-only, only the table)."""
    p = Path(afs_path)
    if not p.is_file():
        return []
    with p.open("rb") as fh:
        hdr = fh.read(8)
        if len(hdr) < 8 or hdr[:4] != b"AFS\x00":
            return []
        n = struct.unpack_from("<I", hdr, 4)[0]
        raw = fh.read(n * 8)
    if len(raw) < n * 8:
        return []
    return [struct.unpack_from("<II", raw, 8 * i)[1] if struct.unpack_from("<I", raw, 8 * i)[0] else 0
            for i in range(n)]


def parse_edit_list(raw: bytes | None, max_entry: int = 0xFFFF) -> list[tuple[int, str]]:
    """(entry, name) records of one Edit Mode callname list block, [] if it is not one.

    Header 0x00010600, sizes, then zlib; 48-byte records from offset 8 of the inflated data: 40-byte
    UTF-8 name + the entry number in one of the last 8 bytes (u16 or u32, detected)."""
    if not raw or len(raw) < 40:
        return []
    data = None
    for off in (32, 16, 8):
        try:
            data = zlib.decompress(raw[off:])
            break
        except zlib.error:
            continue
    if data is None:
        k = raw.find(b"\x78\x9c")
        if k < 0:
            k = raw.find(b"\x78\xda")
        if k < 0:
            return []
        try:
            data = zlib.decompress(raw[k:])
        except zlib.error:
            return []
    n = (len(data) - 8) // 48
    if n <= 0:
        return []
    recs = [data[8 + 48 * i: 8 + 48 * (i + 1)] for i in range(n)]
    best, best_hits = None, 0
    for fmt, off in (("<H", 40), ("<H", 42), ("<H", 44), ("<H", 46), ("<I", 40), ("<I", 44)):
        hits = sum(1 for r in recs if 0 < struct.unpack_from(fmt, r, off)[0] <= max_entry)
        if hits > best_hits:
            best, best_hits = (fmt, off), hits
    if best is None or best_hits < n // 2:
        return []
    out = []
    for r in recs:
        name = r[:40].split(b"\x00", 1)[0].decode("utf-8", "replace").strip()
        val = struct.unpack_from(best[0], r, best[1])[0]
        if name and 0 < val <= max_entry:
            out.append((val, name))
    return out


class Commentary:
    """One commentary language: which entries have audio and the names known for them."""

    def __init__(self, game_dir: str, afs_name: str, of: of_mod.OptionFile | None = None):
        self.game_dir = game_dir
        self.afs_name = afs_name
        dat = child(game_dir, "dat") if game_dir else None
        self.afs_path = os.path.join(dat, afs_name) if dat else ""
        self.sizes = afs_sizes(self.afs_path) if self.afs_path else []
        self.overrides: dict[int, int] = {}  # afs2fs entry -> size
        ks = adx.kitserver_dir(game_dir) if game_dir else None
        odir = child(child(ks, "dat"), afs_name) if ks else None
        if odir:
            for fn in os.listdir(odir):
                low = fn.lower()
                if low.startswith("unknow_") and (low.endswith(".adx") or low.endswith(".bin")):
                    try:
                        self.overrides[int(low[7:12])] = os.path.getsize(os.path.join(odir, fn))
                    except (ValueError, OSError):
                        pass
        self.edit_names: dict[int, str] = {}
        self.users: dict[int, list[int]] = {}  # entry -> player ids using it
        self.of = of
        if of is not None:
            self.scan_players()

    def scan_players(self) -> None:
        self.users = {}
        of = self.of
        for pid in list(range(1, of_mod.TOTAL)) + list(range(of_mod.FIRST_EDIT, of_mod.FIRST_EDIT + of_mod.TOTAL_EDIT)):
            try:
                cid = of.get(pid, of_mod.call_name)
            except (IndexError, struct.error):
                continue
            if cid not in NONE_IDS:
                self.users.setdefault(cid, []).append(pid)

    def load_edit_list(self) -> int:
        """Reads the Edit Mode names from 0_text.afs, picking the block that best matches the callnames
        the players use. Returns how many names were read (0 when the list can't be read)."""
        dat = child(self.game_dir, "dat") if self.game_dir else None
        path = os.path.join(dat, "0_text.afs") if dat else ""
        if not path or not os.path.isfile(path):
            return 0
        best: list[tuple[int, str]] = []
        best_score = -1
        for e in EDIT_LIST_ENTRIES:
            try:
                recs = parse_edit_list(adx.afs_entry(path, e), max(len(self.sizes), 0xFFFF))
            except Exception:
                recs = []
            if not recs:
                continue
            score = sum(1 for cid, _ in recs if cid in self.users) * 10 + sum(1 for cid, _ in recs if self.has_audio(cid))
            if score > best_score:
                best, best_score = recs, score
        self.edit_names = {cid: name for cid, name in best}
        return len(self.edit_names)

    def size(self, cid: int) -> int:
        if cid in self.overrides:
            return self.overrides[cid]
        return self.sizes[cid] if 0 <= cid < len(self.sizes) else 0

    def has_audio(self, cid: int) -> bool:
        return cid not in NONE_IDS and self.size(cid) > SILENT_MAX

    def source(self, cid: int) -> str:
        return "afs2fs" if cid in self.overrides else "afs"

    def read(self, cid: int) -> bytes | None:
        raw, _src = adx.read_sound_entry(self.game_dir, self.afs_name, cid)
        return raw

    def name(self, cid: int) -> str:
        """What the commentator says for this entry: Edit Mode name, else the most common shirt name
        of the players using it."""
        if cid in self.edit_names:
            return self.edit_names[cid]
        users = self.users.get(cid)
        if users and self.of is not None:
            counts: dict[str, int] = {}
            for pid in users:
                n = (self.of.shirt_name(pid) or self.of.player_name(pid)).strip()
                if n:
                    counts[n] = counts.get(n, 0) + 1
            if counts:
                return max(counts.items(), key=lambda kv: kv[1])[0]
        return ""

    def entries(self) -> list[tuple[str, int, int, str, str]]:
        """Callname list with audio: (name, entry, players using it, from, search key)."""
        out = []
        seen = set()
        for cid, nm in self.edit_names.items():
            if self.has_audio(cid):
                out.append((nm, cid, len(self.users.get(cid, ())), "edit list", norm(nm)))
                seen.add(cid)
        for cid in sorted(self.users):
            if cid in seen or not self.has_audio(cid):
                continue
            nm = self.name(cid)
            out.append((nm or f"#{cid}", cid, len(self.users[cid]), "players", norm(nm)))
        out.sort(key=lambda e: e[4] or "~")
        return out

    def build_index(self) -> dict[str, list[int]]:
        """Normalised name / surname -> entries with audio (most used first)."""
        idx: dict[str, dict[int, int]] = {}

        def add(key: str, cid: int, w: int) -> None:
            if key:
                d = idx.setdefault(key, {})
                d[cid] = d.get(cid, 0) + w

        for cid, nm in self.edit_names.items():
            if self.has_audio(cid):
                add(norm(nm), cid, 100)
        if self.of is not None:
            for cid, users in self.users.items():
                if not self.has_audio(cid):
                    continue
                for pid in users:
                    add(norm(self.of.shirt_name(pid)), cid, 1)
                    full = norm(self.of.player_name(pid))
                    add(full, cid, 1)
                    if full:
                        add(full.split()[-1], cid, 1)
        return {k: [c for c, _ in sorted(d.items(), key=lambda kv: -kv[1])] for k, d in idx.items()}


def effective_id(of: of_mod.OptionFile, pid: int) -> int:
    return of.get(pid, of_mod.call_name)


def set_callname(of: of_mod.OptionFile, pid: int, cid: int) -> None:
    of.set(pid, of_mod.call_name, cid & 0xFFFF)
    of.set(pid, of_mod.call_edited, 1)


def suggest(of: of_mod.OptionFile, pid: int, index: dict[str, list[int]]) -> int | None:
    """Callname for a player by shirt name, surname or full name (None if nothing with audio fits)."""
    full = norm(of.player_name(pid))
    for key in (norm(of.shirt_name(pid)), full.split()[-1] if full else "", full):
        if key and index.get(key):
            return index[key][0]
    return None
