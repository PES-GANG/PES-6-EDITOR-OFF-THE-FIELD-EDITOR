"""Checks that need no game files: imports, a synthetic option file round trip, the WESYS reader,
the Hungarian assignment and the name rules. Run: python tools/selftest.py"""
import os
import sys
import struct
import tempfile
import zlib

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pes6stealer import cpk, fl, fledit, ftex, gdb as gdbmod, kitconv, pes6team, steal  # noqa: E402
from pes6stealer import optionfile as O  # noqa: E402


def main():
    # option file: encrypt/decrypt/checksum round trip on random data
    of = O.OptionFile()
    of.data[:] = os.urandom(O.LENGTH)
    pid = 1234
    of.set_player_name(pid, "Arturo Vidal")
    of.set_shirt_name(pid, "VIDAL")
    of.set(pid, O.age, 39 - 15)
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "KONAMI-WIN32PES6OPT")
        of.save(p)
        of2 = O.OptionFile(p)
        assert of2.data == of.data, "round trip"
        assert of2.player_name(pid) == "Arturo Vidal" and of2.shirt_name(pid) == "VIDAL"
        assert of2.get(pid, O.age) + 15 == 39
    # WESYS
    raw = b"hello pesdb" * 50
    z = zlib.compress(raw)
    pack = b"\x00\x01\x01" + b"\x57" + b"WESYS" + struct.pack("<II", len(z), len(raw)) + z
    pack = b"\xff\x10\x81\x57" + pack[4:]
    assert fl.unpack(pack) == raw
    # Hungarian
    assert steal.hungarian([[4, 1, 3], [2, 0, 5]]) == [1, 0]
    # names
    assert steal.norm("Joaquín Sosa") == "joaquinsosa"
    assert steal.abbreviation("CSD Colo Colo") == "COL"
    assert steal.jround(2.5) == 3 and steal.avg(77, 78) == 78
    # FTEX: a 4x4 RGBA texture in two zlib chunks
    px = bytes(range(64))
    c1, c2 = zlib.compress(px[:32]), zlib.compress(px[32:])
    table = struct.pack("<HHI", len(c1), 32, 16) + struct.pack("<HHI", len(c2), 32, 16 + len(c1))
    body = table + c1 + c2
    hdr = bytearray(80)
    hdr[0:4] = b"FTEX"
    struct.pack_into("<HHH", hdr, 8, 0, 4, 4)
    hdr[16] = 1
    struct.pack_into("<IIIBBH", hdr, 64, 80, 64, len(body), 0, 0, 2)
    im = ftex.to_image(bytes(hdr) + body)
    assert im.size == (4, 4) and im.getpixel((0, 0)) == (2, 1, 0, 3)
    # kit converter: a flat red PES 2021 texture gives a red PES 6 kit
    from PIL import Image
    k6 = kitconv.convert(Image.new("RGB", (256, 256), (200, 10, 20)))
    assert k6.size == (kitconv.OUT_W, kitconv.OUT_H)
    assert kitconv.colours(k6)[0] == (200, 10, 20)
    assert "radar.color = C80A14" in kitconv.config_txt("Home", k6)
    assert kitconv.mini_kit(k6).getbbox() is not None
    # java.util.Properties escaping
    assert pes6team._esc("Colo-Colo: 1=a") == "Colo-Colo\\: 1\\=a"
    assert pes6team._esc("Ñuñoa") == "\\u00D1u\\u00F1oa"
    # FL tables through a reader (like the game's .cpk files)

    class Reader:
        def read(self, inner):
            return {"common/etc/pesdb/Team.bin": bytes(fl.T_REC)}.get(inner, b"" if "Player" in inner else None)

        def where(self, inner):
            return "test.cpk"
    db = fl.FLDatabase(Reader())
    assert not db.teams and db.describe() == "the game's files (test.cpk)"
    # Player.bin name preference: Latin names[3] over Japanese names[0] (PES 2021)
    p = fl.FLPlayer()
    p.names = ["マルク テア シュテーゲン", "TER STEGEN", "TER STEGEN", "M. TER STEGEN"]
    assert p.name() == "M. TER STEGEN"
    p.names = ["Fallback Name", "", "", ""]
    assert p.name() == "Fallback Name"
    # Emblem fallback suffixes (_r_w_ll for monochrome crests like Juventus in PES 2021)
    from pes6stealer import kits
    class EmbReader:
        def read(self, inner):
            return b"PNGDATA" if inner == "common/render/symbol/flag/e_000120_r_w_ll.png" else None
    assert kits.emblem(EmbReader(), 120) == b"PNGDATA"
    # WEPES .ted decrypt + parse (synthetic PES 2021 .ted + kit/emblem PNG)
    from pes6stealer import wepes
    ted = bytearray(wepes.TED_SIZE)
    struct.pack_into("<II", ted, 0, wepes.TED_VER_2021, 80)
    struct.pack_into("<I", ted, 80, 121)
    ted[80 + 104:80 + 109] = b"MILAN"
    ted[80 + 423:80 + 432] = b"milan.png"
    struct.pack_into("<IIH", ted, 756, 121, 5555, 0)
    struct.pack_into("<H", ted, 756 + 164, 16)
    struct.pack_into("<I", ted, 1668, 0x001E4000)
    ted[1668 + 98:1668 + 107] = b"kit_h.png"
    struct.pack_into("<I", ted, 1668 + 132, 0x001E4080)
    ted[1668 + 132 + 98:1668 + 132 + 108] = b"kit_gk.png"
    struct.pack_into("<IIHBB", ted, 2328, 5555, 0, 208, 191, 91)
    ted[2328 + 54:2328 + 66] = b"Mike Maignan"
    ted[2328 + 115:2328 + 122] = b"MAIGNAN"
    raw_key = bytes(range(1, 33))
    rot_key = raw_key[16 + 5:] + raw_key[:16 + 5]
    enc_ted = bytearray(ted[:48] + raw_key + bytes(ted[80 + i] ^ rot_key[i & 31] for i in range(len(ted) - 80)))
    with tempfile.TemporaryDirectory() as wd:
        os.makedirs(os.path.join(wd, "Serie A", "Milan"))
        os.makedirs(os.path.join(wd, "Teds"))
        with open(os.path.join(wd, "Teds", "Milan.ted"), "wb") as fh:
            fh.write(enc_ted)
        Image.new("RGB", (64, 64), (200, 0, 0)).save(os.path.join(wd, "Serie A", "Milan", "kit_h.png"))
        Image.new("RGB", (64, 64), (0, 200, 0)).save(os.path.join(wd, "Serie A", "Milan", "kit_gk.png"))
        Image.new("RGBA", (32, 32), (255, 255, 255, 255)).save(os.path.join(wd, "Serie A", "Milan", "milan.png"))
        wdb = wepes.WepesDatabase(wd)
        wfiles = wepes.WepesFiles(wdb)
        assert 121 in wdb.teams and wdb.teams[121].name == "MILAN" and wdb.teams[121].league == "Serie A"
        assert wdb.players[5555].name() == "Mike Maignan" and wdb.country(208) == "FRANCE"
        wks = kits.team_kits(wfiles, 121)
        assert len(wks) == 2 and wks[0].kind == "1st" and wks[1].kind == "GK1st"
        assert kits.emblem(wfiles, 121) is not None and kits.texture(wfiles, wks[0].texture).size == (64, 64)
    # Sider kitserver map.txt + order.ini + config.txt + fl26world.txt league names
    with tempfile.TemporaryDirectory() as sd:
        kdir = os.path.join(sd, "SiderAddons", "content", "kits")
        os.makedirs(os.path.join(kdir, "World", "ClubA", "p1"))
        os.makedirs(os.path.join(kdir, "World", "ClubA", "g1"))
        with open(os.path.join(sd, "SiderAddons", "sider.ini"), "w", encoding="utf-8") as fh:
            fh.write('cpk.root = ".\\livecpk\\_FL26Megapack"\ncpk.root = ".\\livecpk\\PES21EditorAIo"\n')
        os.makedirs(os.path.join(sd, "SiderAddons", "livecpk", "_FL26Megapack"))
        os.makedirs(os.path.join(sd, "SiderAddons", "livecpk", "PES21EditorAIo"))
        with open(os.path.join(kdir, "map.txt"), "w", encoding="utf-8") as fh:
            fh.write('71581, "World\\ClubA"\n')
        with open(os.path.join(kdir, "World", "ClubA", "order.ini"), "w", encoding="utf-8") as fh:
            fh.write("p1\n")
        with open(os.path.join(kdir, "World", "ClubA", "gk_order.ini"), "w", encoding="utf-8") as fh:
            fh.write("g1\n")
        with open(os.path.join(kdir, "World", "ClubA", "p1", "config.txt"), "w", encoding="utf-8") as fh:
            fh.write("KitFile=home_kit\n")
        Image.new("RGB", (64, 64), (10, 80, 200)).save(os.path.join(kdir, "World", "ClubA", "p1", "home_kit.png"))
        Image.new("RGB", (64, 64), (20, 200, 80)).save(os.path.join(kdir, "World", "ClubA", "g1", "gk_kit.png"))
        roots = kits.sider_roots(sd)
        assert os.path.basename(roots[0]) == "PES21EditorAIo", "PES21EditorAIo promoted first"
        smap = kits.sider_kits_map(sd)
        assert 71581 in smap
        sk = kits._sider_team_kits(smap[71581], 71581)
        assert len(sk) == 2 and sk[0].kind == "1st" and sk[1].kind == "GK1st"
        assert kits.texture(None, sk[0].texture).size == (64, 64)
        wtxt = os.path.join(sd, "SiderAddons", "livecpk", "_FL26Megapack", "fl26world.txt")
        with open(wtxt, "w", encoding="utf-8") as fh:
            fh.write("league 60 cid=132 region=31 country=3 name=Bangladesh Premier League\n")
        by_cid, by_num = fl.read_fl26world_names([wtxt])
        assert by_cid[132] == "Bangladesh Premier League" and by_num[60] == "Bangladesh Premier League"
    # Mersenne Twister: mt19937ar's reference output for init_by_array(0x123, 0x234, 0x345, 0x456)
    ref_mt = fledit._MT([0x123, 0x234, 0x345, 0x456]).words(1000)
    assert ref_mt[:3].tolist() == [1067595299, 955945823, 477289528] and int(ref_mt[-1]) == 3460025646
    # FL option file: the key stream matches pesXdecrypter's loop, and it is its own inverse
    key = bytes((i * 37 + 11) & 255 for i in range(64))
    blob = bytes(range(256)) * 9 + b"xyz"
    enc = fledit.crypt_stream(key, blob)
    assert fledit.crypt_stream(key, enc) == blob
    import numpy as np
    mt = fledit._MT(list(struct.unpack("<16I", key)))
    w = [int(x) for x in mt.words(4 + 3)]
    c0, c1, c2, c3 = w[:4]
    ref = []
    for c4 in w[4:]:
        ref.append(c4 ^ c3 ^ c2 ^ c1 ^ c0)
        c0, c1, c2, c3 = fledit._r32(c1, 15), fledit._l32(c2, 11), fledit._l32(c3, 7), fledit._r32(c4, 13)
    got = np.frombuffer(fledit.crypt_stream(key, bytes(12)), dtype=np.uint32).tolist()
    assert got == ref, "key stream"
    # CWP (ROLES[1]) is cleared for a reused id, like every other position bit
    pid = 1234
    of = O.OptionFile()
    of.set(pid, O.cwp, 1)
    p = fl.FLPlayer()
    p.id, p.names = 999, ["Test Player", "TEST", "TEST", "Test Player"]
    p.reg_pos, p.height, p.weight, p.age, p.nation, p.foot = 12, 180, 75, 25, 0, 0
    p.weak_acc = p.weak_use = p.form = p.injury = 0
    p.pos_rating = [0] * 13
    p.pos_rating[12] = 1
    p.abil, p.skill, p._ovr = [70] * 25, [False] * 48, None

    class DB:
        countries = {}
    steal.write_player(of, pid, DB(), p, False)
    assert of.get(pid, O.cwp) == 0 and of.get(pid, O.reg_pos) == 12
    # the name index is reused until the option file changes
    idx1 = steal._name_index(of)
    assert steal._name_index(of)[0] is idx1[0]
    of.set(pid, O.age, 3)
    assert steal._name_index(of)[0] is not idx1[0]
    # a surrogate pair is written whole, not split at 30 bytes
    of.set_player_name(pid, "A\U0001F600B")
    assert of.player_name(pid) == "A\U0001F600B"
    # map.txt keeps LF line endings (and still gets the new line)
    with tempfile.TemporaryDirectory() as gd:
        os.makedirs(os.path.join(gd, "uni"))
        mf = os.path.join(gd, "uni", "map.txt")
        with open(mf, "wb") as fh:
            fh.write(b'1,"kit_a"\n2,"kit_b"\n')
        assert gdbmod.Gdb(gd).edit_map("uni", {1}, 1, ['1,"kit_c"'], "t")
        with open(mf, "rb") as fh:
            raw = fh.read()
        assert b"\r\n" not in raw and b'1,"kit_c"' in raw
    # truncated CRILAYLA data fails cleanly
    try:
        cpk.crilayla(b"CRILAYLA" + bytes(8))
    except ValueError:
        pass
    else:
        raise AssertionError("crilayla accepted truncated data")
    print("selftest ok")


if __name__ == "__main__":
    main()
