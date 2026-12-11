"""FL Mod Studio World Pack / GigaPack .zip as a source, read in place (no unpacking, no install).

Ported from EZ MISC. EDITOR's ``ZipWorldAdapter`` (javierchileno33/FL-PES2021-MISC.EDITOR,
``flotpe/stealer/steal.py``). The class offers the same interface as ``kits.FLFiles``, so
``fl.FLDatabase``, ``kits.team_kits``, ``kits.texture`` and ``kits.emblem`` work on it unchanged:

- ``read(inner)``: a file of the world by its inner game path (``common/etc/pesdb/Team.bin``,
  ``common/render/symbol/flag/e_000101_r_l.png``...). The world root is the folder that holds
  ``common/etc/pesdb/Team.bin``.
- ``sider_kits``: ``{team id: folder}`` from the pack's Sider ``content/kit-server/map.txt`` (or
  ``content/kits/map.txt``). A team's kit folder is extracted to a cache folder the first time it
  is asked for, because the kit readers work on real folders (``order.ini``, ``p1/config.txt``...).
- ``fl26world.txt`` (real league names of FL Mod Studio worlds) is extracted next to the cache
  and found through ``roots``.
"""

import os
import re
import tempfile
import zipfile

PESDB_TEAM = "common/etc/pesdb/team.bin"
KIT_MAPS = ("content/kit-server/map.txt", "content/kits/map.txt")
_MAP_QUOTED_RE = re.compile(r'^\s*(\d+)\s*,\s*"([^"]+)"')
_MAP_PLAIN_RE = re.compile(r"^\s*(\d+)\s*,\s*([^#;]+)")


def is_world_zip(path):
    """True if `path` is a .zip that contains a world (``common/etc/pesdb/Team.bin``)."""
    if not path or not os.path.isfile(path) or not path.lower().endswith(".zip"):
        return False
    try:
        with zipfile.ZipFile(path) as zf:
            return any(n.lower().endswith(PESDB_TEAM) for n in zf.namelist())
    except (OSError, zipfile.BadZipFile):
        return False


def parse_kit_map(text):
    """``{team id: relative folder}`` from a Sider kit map.txt (quoted or plain, # / ; comments)."""
    out = {}
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith(("#", ";")):
            continue
        m = _MAP_QUOTED_RE.match(s) or _MAP_PLAIN_RE.match(s)
        if not m:
            continue
        rel = m.group(2).strip().strip('"').replace("\\", "/").strip("/")
        if rel:
            out[int(m.group(1))] = rel
    return out


class _LazyKitFolders(dict):
    """dict team id -> extracted kit folder; extracts on first ``get``."""

    def __init__(self, owner, mapping):
        super().__init__()
        self._owner = owner
        self._mapping = mapping

    def get(self, tid, default=None):
        if tid not in self._mapping:
            return default
        if not dict.__contains__(self, tid):
            dict.__setitem__(self, tid, self._owner._extract_kit_folder(self._mapping[tid]))
        return dict.__getitem__(self, tid)

    def __contains__(self, tid):
        return tid in self._mapping

    def __len__(self):
        return len(self._mapping)

    def keys(self):
        return self._mapping.keys()


class ZipWorldFiles:
    """Read-only game files over a World Pack .zip (e.g. ``GigaPack-1.0.zip``)."""

    def __init__(self, zip_path, cache_dir=None):
        self.game = zip_path
        self.zip_path = zip_path
        self.cpks = []
        self.errors = []
        self.sider = None
        self.zf = zipfile.ZipFile(zip_path, "r")
        names = [n for n in self.zf.namelist() if not n.endswith("/")]
        self._lower = {n.lower(): n for n in names}

        self.world_prefix = None
        for n in names:
            if n.lower().endswith(PESDB_TEAM):
                self.world_prefix = n[: -len(PESDB_TEAM)]
                break
        if self.world_prefix is None:
            raise ValueError("No common/etc/pesdb/Team.bin inside this .zip: it is not a Football Life world pack.")

        base = cache_dir or os.path.join(tempfile.gettempdir(), "pes6stealer_worldzip")
        st = os.stat(zip_path)
        tag = re.sub(r"[^\w.-]", "_", os.path.basename(zip_path)) + "_%d_%d" % (st.st_size, int(st.st_mtime))
        self.cache = os.path.join(base, tag)
        os.makedirs(self.cache, exist_ok=True)
        self.roots = [self.cache]

        # Sider kits inside the pack
        self.kit_root = ""
        mapping = {}
        for n in names:
            low = n.lower()
            hit = next((k for k in KIT_MAPS if low.endswith(k)), None)
            if hit:
                self.kit_root = n[: -len("map.txt")]
                mapping = {tid: self.kit_root + rel + "/" for tid, rel in
                           parse_kit_map(self.zf.read(n).decode("utf-8", errors="replace")).items()}
                break
        self.sider_kits = _LazyKitFolders(self, mapping)

        # FL Mod Studio world names
        for n in names:
            if os.path.basename(n).lower() == "fl26world.txt":
                with open(os.path.join(self.cache, "fl26world.txt"), "wb") as fh:
                    fh.write(self.zf.read(n))
                break

    def _actual(self, inner):
        return self._lower.get((self.world_prefix + inner.lstrip("/").replace("\\", "/")).lower())

    def read(self, inner):
        a = self._actual(inner)
        return self.zf.read(a) if a else None

    def where(self, inner):
        return os.path.basename(self.zip_path) if self._actual(inner) else None

    def names(self, prefix):
        p = (self.world_prefix + prefix).lower()
        cut = len(self.world_prefix)
        return set(n[cut:] for low, n in self._lower.items() if low.startswith(p))

    def _extract_kit_folder(self, folder_in_zip):
        """Extracts one team's kit folder (all sub-folders) to the cache; returns its path."""
        low = folder_in_zip.lower()
        rel = folder_in_zip[len(self.kit_root):].strip("/")
        if not rel or ".." in rel.split("/") or ":" in rel:
            return None
        dest = os.path.join(self.cache, "kits", *rel.split("/"))
        for lname, n in self._lower.items():
            if not lname.startswith(low):
                continue
            sub = n[len(folder_in_zip):]
            if not sub or ".." in sub.split("/"):
                continue
            out = os.path.join(dest, *sub.split("/"))
            if os.path.isfile(out):
                continue
            os.makedirs(os.path.dirname(out), exist_ok=True)
            with open(out, "wb") as fh:
                fh.write(self.zf.read(n))
        return dest if os.path.isdir(dest) else None

    def close(self):
        self.zf.close()
