"""Stealer additions taken from EZ MISC. EDITOR: World Pack / GigaPack .zip source and whole-league steal.
No game files needed. Run: python tests/selftest_stealer_league.py"""
import io
import os
import struct
import sys
import tempfile
import zipfile
import zlib

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image  # noqa: E402

from pes6stealer import fl, kits, steal, worldzip  # noqa: E402
from pes6stealer import optionfile as O  # noqa: E402

PREFIX = "GigaPack/SiderAddons/livecpk/_FL26Megapack/"


def wesys(raw):
    z = zlib.compress(raw)
    return b"\x00\x01\x01\x57WESYS" + struct.pack("<II", len(z), len(raw)) + z


def team_rec(tid, name):
    r = bytearray(fl.T_REC)
    struct.pack_into("<I", r, 8, tid)
    r[368:368 + len(name)] = name.encode()
    return bytes(r)


def player_rec(pid, name):
    r = bytearray(fl.P_REC)
    struct.pack_into("<I", r, 8, pid)
    for k in (0, 3):
        r[68 + 61 * k:68 + 61 * k + len(name)] = name.encode()
    r[68 + 61:68 + 61 + len(name.split()[-1])] = name.split()[-1].upper().encode()
    return bytes(r)


def assign_rec(pid, tid, order, shirt):
    r = bytearray(fl.A_REC)
    struct.pack_into("<IIII", r, 0, 0, pid, tid, (order << 10) | (shirt - 1))
    return bytes(r)


SQUADS = {
    101: ("Colo Colo", ["Brayan Cortes"] + ["Colo Player %d" % k for k in range(1, 16)]),
    102: ("Universidad de Chile", ["Gabriel Castellon"] + ["La U Player %d" % k for k in range(1, 16)]),
}


def make_zip(path):
    teams, players, assigns = b"", b"", b""
    pid = 1000
    for tid, (name, squad) in SQUADS.items():
        teams += team_rec(tid, name)
        for k, pname in enumerate(squad):
            pid += 1
            players += player_rec(pid, pname)
            assigns += assign_rec(pid, tid, k, k + 1)
    png = io.BytesIO()
    Image.new("RGBA", (32, 32), (200, 0, 0, 255)).save(png, "PNG")
    kit = io.BytesIO()
    Image.new("RGB", (64, 64), (10, 80, 200)).save(kit, "PNG")
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(PREFIX + "common/etc/pesdb/Team.bin", wesys(teams))
        z.writestr(PREFIX + "common/etc/pesdb/Player.bin", wesys(players))
        z.writestr(PREFIX + "common/etc/pesdb/PlayerAssignment.bin", wesys(assigns))
        z.writestr(PREFIX + "common/render/symbol/flag/e_000101_r_l.png", png.getvalue())
        z.writestr("GigaPack/SiderAddons/content/kit-server/map.txt", '101, "Chile\\Colo Colo"\n102,"../../evil"\n')
        z.writestr("GigaPack/SiderAddons/content/kit-server/Chile/Colo Colo/order.ini", "p1\n")
        z.writestr("GigaPack/SiderAddons/content/kit-server/Chile/Colo Colo/p1/config.txt", "KitFile=home\n")
        z.writestr("GigaPack/SiderAddons/content/kit-server/Chile/Colo Colo/p1/home.png", kit.getvalue())
        z.writestr("GigaPack/SiderAddons/livecpk/_FL26Megapack/fl26world.txt",
                   "league 60 x cid=17 name=Liga de Primera\n")
        z.writestr("evil.txt", "outside")


def synthetic_of():
    of = O.OptionFile()
    of.data[:] = bytes(O.LENGTH)
    for li, name in ((0, "Colo-Colo"), (1, "Universidad de Chile"), (2, "Club Two"), (3, "Club Three")):
        of.set_club_name(li, name)
        s, f = O.squad_index(li), O.form_index(li)
        for k in range(32):
            of.set_form_slot(f, k, k)
            of.data[of.num_adr(s) + k] = 0xFF
    # an existing player of the target file, free agent, with the same name as a Colo Colo player
    of.set_player_name(1500, "Brayan Cortes")
    of.set_shirt_name(1500, "CORTES")
    return of


def main():
    with tempfile.TemporaryDirectory() as d:
        zp = os.path.join(d, "GigaPack-1.0.zip")
        make_zip(zp)
        assert worldzip.is_world_zip(zp)
        assert not worldzip.is_world_zip(os.path.join(d, "nope.zip"))
        files = worldzip.ZipWorldFiles(zp, os.path.join(d, "cache"))
        assert files.read("common/etc/pesdb/team.bin") is not None, "case-insensitive inner paths"
        assert files.where("common/etc/pesdb/Team.bin") == "GigaPack-1.0.zip"
        assert "common/etc/pesdb/Player.bin" in files.names("common/etc/pesdb/")
        # the database works on the .zip like on the game's .cpk files
        db = fl.FLDatabase(files)
        assert len(db.teams) == 2 and len(db.players) == 32
        colo = db.teams[101]
        assert colo.name == "Colo Colo" and len(colo.squad) == 16
        assert db.players[colo.squad[0][2]].name() == "Brayan Cortes"
        # emblem + Sider kits (extracted lazily) + world names file
        assert kits.emblem(files, 101)[:4] == b"\x89PNG"
        assert 101 in files.sider_kits and len(files.sider_kits) == 2
        ks = kits.team_kits(files, 101)
        assert len(ks) == 1 and ks[0].kind == "1st", ks
        assert kits.texture(files, ks[0].texture).size == (64, 64)
        assert files.sider_kits.get(102) is None, "map.txt paths with .. are never extracted"
        assert not os.path.exists(os.path.join(d, "evil"))
        assert os.path.isfile(os.path.join(files.cache, "fl26world.txt"))
        files.close()

        # whole league: auto-mapping by name, then slot by slot
        of = synthetic_of()
        teams = [db.teams[101], db.teams[102]]
        assert steal.auto_map_league(of, teams) == [0, 1]
        of.set_club_name(1, "Zzzz Unknown")
        assert steal.auto_map_league(of, teams) == [0, -1]
        assert steal.auto_map_league(of, teams, start_li=0) == [0, 1], "fill skips taken clubs"
        assert steal.auto_map_league(of, teams, start_li=2) == [0, 2]
        try:
            steal.steal_league(of, db, [(teams[0], 2), (teams[1], 2)])
            raise AssertionError("two teams to one club must fail")
        except ValueError:
            pass
        rep, n = steal.steal_league(of, db, [(teams[0], 0), (teams[1], 3)], keep=True, stats=True, rename=True)
        assert n == 2, rep
        ids0 = [i for i in of.squad_ids(O.squad_index(0)) if i]
        ids3 = [i for i in of.squad_ids(O.squad_index(3)) if i]
        assert len(ids0) == 16 and len(ids3) == 16 and not set(ids0) & set(ids3)
        assert 1500 in ids0, "the existing Brayan Cortes is kept, not duplicated"
        assert of.club_name(3) == "Universidad de Chile"
        names = {of.player_name(i) for i in ids3}
        assert "G. Castellon" in names, sorted(names)  # PES 6 names: 15 characters at most
        # round trip through save
        p = os.path.join(d, "KONAMI-WIN32PES6OPT")
        of.save(p)
        of2 = O.OptionFile(p)
        assert [i for i in of2.squad_ids(O.squad_index(3)) if i] == ids3
    print("OK: World Pack .zip source + whole-league steal")


if __name__ == "__main__":
    main()
