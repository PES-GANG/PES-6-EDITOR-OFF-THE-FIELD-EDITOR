"""Team packages (.pes6team) for PES Editor AIo (Team > Import team...).

A zip with team.properties, of/club.bin (clubs), of/formation.bin, of/slots.bin, of/numbers.bin,
players/<slot>.bin (124-byte player records), gdb/<category>/<path> (faces, hair, boots, skins of the
players PES 6 already had, with the .png next to each .bin), gdb/uni/<kit folder>/... (kits) and
emblem.png. Same layout PES Editor AIo writes (TeamTransfer.export, format 1).

The package is made from a copy of the option file with the FL squad applied, so the real option file
is not touched.
"""

import copy
import io
import os
import time
import zipfile

from . import optionfile as O
from . import steal

FORMAT = 1
EXT = "pes6team"
CATS = ("faces", "hair", "boots", "skins")


def _esc(s, key=False):
    """java.util.Properties escaping (ISO-8859-1 with \\uXXXX)."""
    out = []
    for i, c in enumerate(s):
        o = ord(c)
        if c == "\\":
            out.append("\\\\")
        elif c == "\t":
            out.append("\\t")
        elif c == "\n":
            out.append("\\n")
        elif c == "\r":
            out.append("\\r")
        elif c == "\f":
            out.append("\\f")
        elif c in "=:#!":
            out.append("\\" + c)
        elif c == " " and (key or i == 0):
            out.append("\\ ")
        elif o < 0x20 or o > 0x7E:
            if o > 0xFFFF:
                b = c.encode("utf-16-be")
                out.append("\\u%04X\\u%04X" % (int.from_bytes(b[:2], "big"), int.from_bytes(b[2:], "big")))
            else:
                out.append("\\u%04X" % o)
        else:
            out.append(c)
    return "".join(out)


def properties(p, comment):
    lines = ["#" + comment, "#" + time.strftime("%a %b %d %H:%M:%S %Y")]
    for k, v in p.items():
        lines.append(_esc(k, True) + "=" + _esc(str(v)))
    return ("\n".join(lines) + "\n").encode("latin-1")


def clean(rel):
    r = rel.replace("\\", "/")
    while r.startswith("/"):
        r = r[1:]
    return r.replace("../", "")


def png_key(key):
    d = key.rfind(".")
    return (key[:d] if d > key.rfind("/") else key) + ".png"


def companion_png(path):
    if not path.lower().endswith(".bin"):
        return None
    d, n = os.path.split(path)
    base = n[:-4] + ".png"
    p = os.path.join(d, base)
    if os.path.isfile(p):
        return p
    try:
        for x in os.listdir(d):
            if x.lower() == base.lower():
                return os.path.join(d, x)
    except OSError:
        pass
    return None


def _read(path):
    with open(path, "rb") as f:
        return f.read()


def build(of, db, pl, gdb=None, emblem=None, pes6kits=(), source=""):
    """The package (bytes) of FL team pl.team made for PES 6 team slot pl.li. of is not changed.
    Returns (zip bytes, report)."""
    work = copy.copy(of)
    work.data = bytearray(of.data)
    pl = copy.copy(pl)
    pl.rename = pl.li < O.CLUBS
    steal.apply(work, db, pl, None)

    li, s, size = pl.li, pl.squad, pl.size
    club = li < O.CLUBS
    name = steal.jtrim(steal.ascii_(pl.team.name)) or pl.team.name
    p = {}
    p["format"] = str(FORMAT)
    p["kind"] = "club" if club else "national"
    p["name"] = name
    if club:
        a = O.C_START + li * O.C_SIZE
        abv = bytes(work.data[a + 49:a + 52]).split(b"\0", 1)[0].decode("latin-1", errors="replace")
        p["abv"] = abv or steal.abbreviation(name)
    p["group"] = pl.team.league or "Football Life"
    p["source.listIndex"] = str(li)
    p["source.optionFile"] = ""
    p["source.game"] = source
    p["exported"] = time.strftime("%Y-%m-%d %H:%M")
    p["squadSize"] = str(size)

    files = {}
    if club:
        a = O.C_START + li * O.C_SIZE
        files["of/club.bin"] = bytes(work.data[a:a + O.C_SIZE])
    fa = O.F_START + O.form_index(li) * O.F_SIZE
    files["of/formation.bin"] = bytes(work.data[fa:fa + O.F_SIZE])
    sa, na = work.slot_adr(s), work.num_adr(s)
    files["of/slots.bin"] = bytes(work.data[sa:sa + size * 2])
    files["of/numbers.bin"] = bytes(work.data[na:na + size])

    kept = {e.match_id for e in pl.entries if e.match_id >= 0}
    players = assets = 0
    stored = set()
    for k in range(size):
        pid = work.u16(sa + k * 2)
        if not O.valid_id(pid):
            continue
        players += 1
        p["player.%d.id" % k] = str(pid)
        p["player.%d.name" % k] = work.player_name(pid)
        ad = work.player_adr(pid)
        files["players/%d.bin" % k] = bytes(work.data[ad:ad + O.P_SIZE])
        if gdb is None or not gdb.ok() or pid not in kept:
            continue
        for cat in CATS:
            rel = gdb.mapped(cat, pid)
            if rel and _store(files, stored, gdb, cat, rel):
                p["player.%d.%s" % (k, cat)] = clean(rel)
                assets += 1
        gl = gdb.mapped2("skins", pid)
        if gl and _store(files, stored, gdb, "skins", gl):
            p["player.%d.gloves" % k] = clean(gl)
    p["players"] = str(players)

    kit_files = 0
    if pes6kits:
        p["kit.folder"] = "Football Life\\" + name
        for k in pes6kits:
            for rel, data in k.files().items():
                files["gdb/uni/" + rel] = data
                kit_files += 1
    p["kit.files"] = str(kit_files)
    if emblem:
        files["emblem.png"] = emblem
    p["chant.parts"] = "0"

    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("team.properties", properties(p, "PES Editor AIo team package (PES 6 Stealer)"))
        for k, v in files.items():
            z.writestr(k, v)
    rep = "%s: %d players (%d already in your option file, %d face/hair/boots/skin files), %d kit files%s." % (
        name, players, len(kept), assets, kit_files, ", emblem" if emblem else "")
    return b.getvalue(), rep


def _store(files, stored, gdb, cat, rel):
    key = "gdb/%s/%s" % (cat, clean(rel))
    if key in stored:
        return True
    f = gdb.resolve(cat, rel)
    if not f or not os.path.isfile(f):
        return False
    files[key] = _read(f)
    stored.add(key)
    png = companion_png(f)
    if png:
        files[png_key(key)] = _read(png)
    return True
