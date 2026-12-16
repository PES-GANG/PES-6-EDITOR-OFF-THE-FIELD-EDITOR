"""Automated self-tests for PES 6: MISC. EDITOR (no game files needed: synthetic option file, PES6.exe
and Kitserver folders in a temp dir). Run: python tools/selftest.py"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _fake_install(td: str) -> tuple[str, str]:
    """PES 6 folder (PES6.exe with a chant table, Kitserver GDB with one stadium) + a synthetic option file."""
    import struct

    from pes6misc.chants import chants_tab
    from pes6stealer import optionfile as O

    game = Path(td) / "PES6"
    stad = game / "Kitserver" / "GDB" / "stadiums" / "Estadio Monumental"
    (stad / "1_day_fine").mkdir(parents=True)
    (stad / "adboards_tex").mkdir()
    (stad / "adboards_tex" / "default.bin").write_bytes(b"ADBOARDS")
    (stad / "info.txt").write_text("# Stadium info file\nbuilt = 1975\ncapacity = 47000\ncity = Santiago\n")
    (game / "Kitserver" / "GDB" / "stadiums" / "Estadio Nacional" / "4_night_fine").mkdir(parents=True)
    (game / "Kitserver" / "GDB" / "uni").mkdir(parents=True)
    buf = bytearray(chants_tab.CHANT_TABLE_OFFSET + chants_tab.CHANT_TABLE_COUNT * 4 + 16)
    struct.pack_into("<I", buf, chants_tab.CHANT_TABLE_OFFSET + 64 * 4, (0 << 16) | 1200)
    (game / "PES6.exe").write_bytes(buf)
    of = O.OptionFile()
    of.data[:] = bytes(O.LENGTH)
    of_path = Path(td) / "KONAMI-WIN32PES6OPT"
    of.save(str(of_path))
    return str(game), str(of_path)


def _isolated_appdata(td: str) -> None:
    """Settings and backups of the test go to the temp dir, never to the real %APPDATA%."""
    from pes6misc.core import session

    session.APP_DATA_DIR = os.path.join(td, "appdata")
    session.SETTINGS_PATH = os.path.join(session.APP_DATA_DIR, "settings.json")
    session.BACKUP_DIR = os.path.join(session.APP_DATA_DIR, "backups")


def test_layout_like_fl():
    """0.3.0: same package layout as EZ MISC. EDITOR (core/ + one folder per tab), Kit Studio gone."""
    pkg = ROOT / "pes6misc"
    for sub in ("core", "stealer", "daily", "callnames", "chants", "adboards"):
        assert (pkg / sub / "__init__.py").is_file(), sub
    assert (pkg / "searchable.py").is_file()
    assert not (ROOT / "pes6otpe").exists(), "old package name left"
    for gone in ("kits_tab.py", "kit_builder.py", "kit_transformer.py", "kit_3d_viewer.py", "blender_studio.py"):
        assert not list(ROOT.rglob(gone)), f"Kit Studio leftover: {gone} (kits live in PES-6-EZ-KITMAKER)"
    import pes6misc
    assert (ROOT / "VERSION").read_text().strip() == pes6misc.__version__
    print("OK: package layout like EZ MISC. EDITOR")


def test_session_and_save_all():
    """Shared session: one option file for every tab, Save All writes it with a backup in %APPDATA%."""
    from PySide6.QtWidgets import QApplication, QComboBox

    from pes6misc.core import session as sess
    from pes6misc.gui import MainWindow
    from pes6stealer import optionfile as O

    app = QApplication.instance() or QApplication([])
    with tempfile.TemporaryDirectory(prefix="pes6misc_s_") as td:
        _isolated_appdata(td)
        game, of_path = _fake_install(td)
        s = sess.PES6Session(game, of_path)
        assert s.gdb is not None and s.exe_path is not None and s.of is not None
        assert len(s.teams()) == O.CLUBS + 64 and not s.is_dirty

        win = MainWindow(autoload=False)
        assert "MISC. EDITOR" in win.windowTitle()
        assert [win.tabs.tabText(i) for i in range(win.tabs.count())] == \
            ["Stealer", "Daily Updater", "Callnames", "Chants", "Adboards"]
        win.game_field.setText(game)
        win.edit_field.setText(of_path)
        win.reload_session()
        assert win.session is not None and win.session.of is not None
        # every tab got the same session
        assert win.callnames_tab.of is win.session.of
        assert win.daily_tab.save_field.text() == of_path
        assert win.chants_tab.exe_path == win.session.exe_path
        assert win.adboards_tab.stadiums
        # every combo box can be typed into (Javier's rule)
        for cb in win.findChildren(QComboBox):
            assert cb.isEditable() and cb.completer() is not None, cb.objectName() or cb
        # Callnames change -> dirty -> Save All -> backup + file written
        pid = 1
        win.session.of.set(pid, O.call_name, 4242)
        win.session.mark_dirty()
        assert win.any_dirty()
        win.save_session()
        assert not win.any_dirty()
        assert O.OptionFile(of_path).get(pid, O.call_name) == 4242
        assert os.listdir(sess.BACKUP_DIR), "Save All must back up the option file"
        # Chants: copy is pending until Save All
        ct = win.chants_tab
        ct.table[65] = ct.table[64]
        ct.pending[65] = ct.table[64]
        assert win.any_dirty()
        win.save_session()
        from pes6misc.chants import chants_tab
        assert chants_tab.read_chant_table(win.session.exe_path)[65] == 1200 and not ct.dirty
        # Stealer embedded: uses the session's option file object, no own option file row
        win.stealer_tab.open_source("wepes")
        st = win.stealer_tab.stealer
        assert st.of is win.session.of and st.pes6_box.isHidden() and st.menuBar().isHidden()
        st.dirty = True
        assert win.any_dirty()
        win.save_session()
        assert not st.dirty
        win.close()
    print("OK: shared session + Save All (option file, PES6.exe chants, Stealer)")


def _afs(entries: list[bytes]) -> bytes:
    """Minimal AFS archive with the given entries (2048-aligned like the game's)."""
    import struct
    n = len(entries)
    head = 8 + n * 8 + 8
    off = (head + 2047) // 2048 * 2048
    table, body = [], b""
    for e in entries:
        table.append((off + len(body), len(e)))
        body += e + bytes((-len(e)) % 2048)
    out = b"AFS\x00" + struct.pack("<I", n) + b"".join(struct.pack("<II", o, z) for o, z in table) + bytes(8)
    return out + bytes(off - len(out)) + body


def test_callnames_like_fl():
    """0.4.0: Callnames like EZ MISC. EDITOR: audio check (72-byte entries are silent), names from the players
    and the Edit Mode list, search, assign, auto-match team/league, Save All."""
    import struct
    import zlib

    from PySide6.QtWidgets import QApplication

    from pes6misc.core import adx
    from pes6misc.core import callnames as cn
    from pes6misc.core import leagues
    from pes6misc.gui import MainWindow
    from pes6stealer import optionfile as O

    app = QApplication.instance() or QApplication([])  # noqa: F841
    with tempfile.TemporaryDirectory(prefix="pes6misc_cn_") as td:
        _isolated_appdata(td)
        game, of_path = _fake_install(td)
        voice = adx.SILENT_ADX_72 + bytes(400)  # anything over 72 bytes counts as audio
        sound = [b""] * 8200
        sound[8156] = voice              # SANCHEZ
        sound[8157] = adx.SILENT_ADX_72  # empty entry: the commentator says nothing
        sound[8158] = voice              # VIDAL (only in the Edit Mode list)
        (Path(game) / "dat").mkdir()
        (Path(game) / "dat" / "s_sound.afs").write_bytes(_afs(sound))
        # Edit Mode list block in 0_text.afs #491: 32-byte header + zlib of 8 bytes + 48-byte records
        recs = b"".join(n.encode().ljust(40, b"\0") + struct.pack("<HHI", e, 0, 0)
                        for n, e in (("SANCHEZ", 8156), ("VIDAL", 8158), ("NADIE", 8157)))
        z = zlib.compress(bytes(8) + recs)
        block = struct.pack("<III", 0x00010600, len(z), len(recs) + 8).ljust(32, b"\0") + z
        text = [b""] * 492
        text[491] = block
        (Path(game) / "dat" / "0_text.afs").write_bytes(_afs(text))
        # PES6.exe league table: Premier League slot = team ids 64..65 (clubs 0 and 1)
        exe = Path(game) / "PES6.exe"
        buf = bytearray(exe.read_bytes())
        buf += bytes(max(0, leagues.TABLE_A + leagues.TABLE_A_COUNT * 4 - len(buf)))
        vals = [0xFFFFFFFF] * leagues.TABLE_A_COUNT
        vals[16], vals[17] = 64, 65
        struct.pack_into(f"<{leagues.TABLE_A_COUNT}I", buf, leagues.TABLE_A, *vals)
        exe.write_bytes(bytes(buf))
        # option file: club 0 has players 1 (SANCHEZ, callname 8156) and 2 (A. SANCHEZ, none);
        # club 1 has player 3 (VIDAL, callname 8157 = silent)
        of = O.OptionFile(of_path)
        for pid, name, shirt, cid in ((1, "Alexis Sanchez", "SANCHEZ", 8156), (2, "Ana Sanchez", "SANCHEZ", 0xCDCD),
                                      (3, "Arturo Vidal", "VIDAL", 8157)):
            of.set_player_name(pid, name)
            of.set_shirt_name(pid, shirt)
            of.set(pid, O.call_name, cid)
        for li, pids in ((0, (1, 2)), (1, (3,))):
            a = of.slot_adr(O.squad_index(li))
            for k, pid in enumerate(pids):
                of.data[a + 2 * k] = pid & 0xFF
                of.data[a + 2 * k + 1] = pid >> 8
        of.save(of_path)

        assert leagues.read_club_leagues(exe)[0][1] == [0, 1]
        com = cn.Commentary(game, "s_sound.afs", O.OptionFile(of_path))
        assert com.has_audio(8156) and not com.has_audio(8157) and not com.has_audio(0xCDCD)
        assert com.load_edit_list() == 3 and com.name(8158) == "VIDAL"
        names = {e[0] for e in com.entries()}
        assert "SANCHEZ" in names and "VIDAL" in names and "NADIE" not in names, names

        win = MainWindow(autoload=False)
        win.game_field.setText(game)
        win.edit_field.setText(of_path)
        win.reload_session()
        t = win.callnames_tab
        assert t.lang.currentData() == "s_sound.afs"
        t.team.setCurrentIndex(t.team.findData(0))
        assert t.rows == [1, 2], t.rows
        assert t.ptable.item(0, 6).text().startswith("✓") and t.ptable.item(1, 6).text().startswith("✗")
        t.only_missing.setChecked(True)
        assert t.rows == [2]
        t.only_missing.setChecked(False)
        t.q.setText("vidal")
        assert t._list_cid() == 8158
        # auto-match the league: Ana Sanchez -> 8156 (shirt name), Vidal -> 8158 (edit list)
        t.auto_match(True)
        assert win.any_dirty()
        win.save_session()
        of2 = O.OptionFile(of_path)
        assert of2.get(2, O.call_name) == 8156 and of2.get(3, O.call_name) == 8158
        # assign + no callname
        t.team.setCurrentIndex(t.team.findData(0))
        t.ptable.selectRow(0)
        t.clear_callname()
        assert win.session.of.get(1, O.call_name) == 0xCDCD
        win.save_session()
        win.close()
    print("OK: Callnames like EZ MISC. EDITOR")


def test_chants_like_fl():
    """0.4.0: Chants like EZ MISC. EDITOR: own vs generic chants, league filter, Give / Remove / Restore,
    Save chants (PES6.exe with backup)."""
    import struct

    from PySide6.QtWidgets import QApplication

    from pes6misc.chants import chants_tab as ct_mod
    from pes6misc.core import adx
    from pes6misc.gui import MainWindow

    app = QApplication.instance() or QApplication([])  # noqa: F841
    with tempfile.TemporaryDirectory(prefix="pes6misc_ch_") as td:
        _isolated_appdata(td)
        game, of_path = _fake_install(td)
        song = adx.SILENT_ADX_72 + bytes(500)
        sound = [adx.SILENT_ADX_72] * 600
        for e in range(100, 105):
            sound[e] = song   # Colo-Colo's own chants: 0_sound #100-#104
        for e in range(480, 485):
            sound[e] = song   # generic crowd #480-#484
        (Path(game) / "dat").mkdir()
        (Path(game) / "dat" / "0_sound.afs").write_bytes(_afs(sound))
        exe = Path(game) / "PES6.exe"
        buf = bytearray(exe.read_bytes())
        vals = [480] * ct_mod.CHANT_TABLE_COUNT
        vals[64] = 100
        struct.pack_into(f"<{ct_mod.CHANT_TABLE_COUNT}I", buf, ct_mod.CHANT_TABLE_OFFSET, *vals)
        exe.write_bytes(bytes(buf))

        win = MainWindow(autoload=False)
        win.game_field.setText(game)
        win.edit_field.setText(of_path)
        win.reload_session()
        t = win.chants_tab
        assert t.has_own(64) and not t.has_own(65) and t.songs(480) == 5
        assert t.srows == [64], t.srows
        t.only_missing.setChecked(True)
        assert 64 not in t.trows and 65 in t.trows
        t.only_missing.setChecked(False)
        t.league.setCurrentIndex(t.league.findData("nt"))
        assert t.trows == list(range(64))
        t.league.setCurrentIndex(t.league.findData("all"))
        # Give Colo-Colo's chants to club 1 (id 65)
        t.ttable.selectRow(t.trows.index(65))
        t.stable.selectRow(0)
        t.give()
        assert t.pending == {65: 100} and win.any_dirty()
        assert ct_mod.read_chant_table(exe)[65] == 480, "nothing written before Save"
        win.save_session()
        assert ct_mod.read_chant_table(exe)[65] == 100 and not t.dirty
        assert list(exe.parent.glob("PES6.exe.bak-*"))
        # Remove -> generic crowd; Restore -> original from the oldest backup
        t.ttable.selectRow(t.trows.index(64))
        t.remove()
        assert t.table[64] == 480 and t.pending == {64: 480}
        t.restore()
        assert t.table[64] == 100 and not t.pending
        t.ttable.selectRow(t.trows.index(65))
        t.restore()
        assert t.pending == {65: 480}
        t.save()
        assert ct_mod.read_chant_table(exe)[65] == 480
        win.close()
    print("OK: Chants like EZ MISC. EDITOR")


def test_adboards_like_fl():
    """0.5.0: Adboards like EZ MISC. EDITOR on Kitserver Stadium Server: home stadium per team
    (GDB\\stadiums\\map.txt) assigned and saved with Save All, adboards_tex\\default.bin per stadium."""
    from PySide6.QtWidgets import QApplication

    from pes6misc.adboards import adboards_tab as ab
    from pes6misc.gui import MainWindow

    app = QApplication.instance() or QApplication([])  # noqa: F841
    with tempfile.TemporaryDirectory(prefix="pes6misc_ab_") as td:
        _isolated_appdata(td)
        game, of_path = _fake_install(td)
        mp = Path(game) / "Kitserver" / "GDB" / "stadiums" / "map.txt"
        mp.write_bytes(b'# Stadium Server map file\r\n64,"Estadio Nacional"\r\n')
        names = [n for n, _ in ab.discover_stadiums(game)]
        assert names == ["Estadio Monumental", "Estadio Nacional"], names
        assert ab.read_info(Path(game) / "Kitserver" / "GDB" / "stadiums" / "Estadio Monumental")["city"] == "Santiago"

        win = MainWindow(autoload=False)
        win.game_field.setText(game)
        win.edit_field.setText(of_path)
        win.reload_session()
        t = win.adboards_tab
        assert t.home == {64: "Estadio Nacional"}
        t.only_mod.setChecked(True)
        assert t.trows == [64]
        t.only_mod.setChecked(False)
        # club 1 (id 65) gets Monumental as home stadium
        t.ttable.selectRow(t.trows.index(65))
        t.sq.setText("monumental")
        t.assign_selected()
        assert t.pending == {65: "Estadio Monumental"} and win.any_dirty()
        t.ttable.selectRow(t.trows.index(64))
        t.clear_home()
        win.save_session()
        assert not t.dirty
        text = mp.read_text()
        assert '65,"Estadio Monumental"' in text and '#64,"Estadio Nacional"' in text, text
        assert list(mp.parent.glob("map.txt.bak-*"))
        win.reload_session()
        assert win.adboards_tab.home == {65: "Estadio Monumental"}
        win.close()
    print("OK: Adboards like EZ MISC. EDITOR (home stadiums)")


def test_misc_tabs_and_adx():
    """0.2.0: ADX decoder, afs2fs safe write, Callnames, Chants (PES6.exe 0x7AEE20) and Adboards."""
    import struct
    from pes6misc.core import adx
    from pes6misc.chants import chants_tab
    from pes6misc.adboards import adboards_tab

    # 1. Pure-Python ADX type-3 decoder on SILENT_ADX_72
    wav = adx.decode_adx_to_wav_bytes(adx.SILENT_ADX_72)
    assert wav[:4] == b"RIFF" and wav[8:12] == b"WAVE"
    assert adx.is_silent_adx(adx.SILENT_ADX_72)

    # 2. afs2fs override + backup (never touches .afs) + Chants table read/write + Adboards discovery
    with tempfile.TemporaryDirectory(prefix="pes6misc_") as td:
        game = Path(td) / "PES6"
        (game / "Kitserver" / "GDB" / "stadiums" / "Monumental" / "adboards_tex").mkdir(parents=True)
        (game / "Kitserver" / "GDB" / "stadiums" / "Monumental" / "adboards_tex" / "default.bin").write_bytes(b"BIN")
        out = adx.write_afs2fs_adx(str(game), "s_sound.afs", 8200, adx.SILENT_ADX_72)
        assert out.is_file() and out.name == "unknow_08200.adx"
        raw, src = adx.read_sound_entry(str(game), "s_sound.afs", 8200)
        assert src == "afs2fs" and raw == adx.SILENT_ADX_72

        # Synthetic PES6.exe with chant table at 0x7AEE20
        exe = game / "PES6.exe"
        buf = bytearray(chants_tab.CHANT_TABLE_OFFSET + chants_tab.CHANT_TABLE_COUNT * 4 + 16)
        struct.pack_into("<I", buf, chants_tab.CHANT_TABLE_OFFSET + 64 * 4, (0 << 16) | 1200)
        exe.write_bytes(buf)
        tbl = chants_tab.read_chant_table(exe)
        assert tbl[64] == 1200
        bak = chants_tab.write_chant_entry(exe, 65, 1200)
        assert bak.is_file() and chants_tab.read_chant_table(exe)[65] == 1200

        stads = adboards_tab.discover_stadium_adboards(str(game))
        assert len(stads) == 1 and "Monumental" in stads[0][0]
    print("OK: ADX decoder + afs2fs + Chants + Adboards")


def test_merged_tabs():
    """Stealer and Daily Updater tabs."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    import tempfile

    from PySide6.QtWidgets import QApplication

    from pes6misc.daily import daily_tab
    from pes6misc.gui import MainWindow

    # Daily Updater command line = the engine's own flags
    args = daily_tab.build_run_args("C:/x/KONAMI-WIN32PES6OPT", " Colo-Colo,Palestino ", True, True, False, True, True)
    assert args == ["run", "--save", "C:/x/KONAMI-WIN32PES6OPT", "--preview", "--no-create",
                    "--clubs", "Colo-Colo,Palestino", "--last-match", "--use-ids-4784"], args
    assert daily_tab.build_run_args("", "", False, False, False, False, False) == ["run"]
    # the engine is found through PES6_DAILY_EXE (and in daily-updater/target/... from source)
    with tempfile.TemporaryDirectory() as d:
        fake = os.path.join(d, daily_tab.EXE_NAME)
        open(fake, "wb").close()
        old = os.environ.get("PES6_DAILY_EXE")
        os.environ["PES6_DAILY_EXE"] = fake
        try:
            assert daily_tab.find_daily_exe() == fake
        finally:
            if old is None:
                os.environ.pop("PES6_DAILY_EXE")
            else:
                os.environ["PES6_DAILY_EXE"] = old
    assert any(p.replace("\\", "/").endswith("daily-updater/target/release/" + daily_tab.EXE_NAME)
               for p in daily_tab.candidate_paths())

    app = QApplication.instance() or QApplication([])
    win = MainWindow(autoload=False)
    st = win.stealer_tab
    assert st.stealer is None, "the Stealer is only built when a source is chosen"
    assert [st.src_kind.itemData(i) for i in range(st.src_kind.count())] == ["worldzip", "wepes", "fl2027", "pes2021"]
    st.open_source("worldzip")
    assert st.stealer is not None and st.stealer.source == "worldzip"
    # FL layout: one "Steal from" row, STEAL WHOLE LEAGUE under the source list, big STEAL SQUAD
    assert st.stealer.game_field.isHidden() and st.stealer.source_box.isHidden()
    assert st.stealer.steal_league_btn.parent() is st.stealer.from_box
    assert st.stealer.steal_league_btn.text() == "STEAL WHOLE LEAGUE..."
    assert not st.stealer.steal_league_btn.isEnabled(), "needs an option file and a league"
    st.stealer.update_buttons()
    assert st.stealer.steal_btn.text() == "STEAL SQUAD"
    assert st.stealer.league.isEditable() and st.stealer.league.completer() is not None
    st.open_source("wepes")
    assert st.stealer.source == "wepes" and st.src_kind.currentData() == "wepes"
    st.open_source("fl2027")
    assert not st.stealer.source_box.isHidden(), "FL tables / EDIT / key rows stay for Football Life"
    assert st.confirm_close()
    win.close()
    print("OK: Stealer + Daily Updater tabs")


def test_daily_like_fl():
    """Daily Updater: FL screen fed by the Rust engine's JSON (no process is started)."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    import json

    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    from pes6misc.daily import daily_tab
    from pes6misc.gui import MainWindow

    args = daily_tab.build_run_args("OF", "", True, False, False, False, False,
                                    club_ids=[3, 1], fotmob_ids={1: "8455"}, json_path="r.json")
    assert args == ["run", "--save", "OF", "--preview", "--club-ids", "3,1",
                    "--fotmob-id", "1=8455", "--json", "r.json"], args

    app = QApplication.instance() or QApplication([])
    win = MainWindow(autoload=False)
    tab = win.daily_tab
    tab._saved_links = {"palestino": "1234"}
    inspect = {"save": "OF", "clubs": 3, "named_players": 60, "registered_players": 60, "free_slots": 9,
               "leagues": [
                   {"name": "Chile", "clubs": [
                       {"index": 1, "name": "Colo-Colo", "tla": "COL", "players": 23, "fotmob_id": 8455,
                        "fotmob_name": "Colo Colo", "needs_review": False, "manual_fotmob_id": None},
                       {"index": 2, "name": "Palestino", "tla": "PAL", "players": 22, "fotmob_id": None,
                        "fotmob_name": None, "needs_review": False, "manual_fotmob_id": None}]},
                   {"name": "Argentina", "clubs": [
                       {"index": 3, "name": "Boca Juniors", "tla": "BOC", "players": 25, "fotmob_id": 10077,
                        "fotmob_name": "Boca", "needs_review": True, "manual_fotmob_id": None}]}]}
    tab.load_inspect_json("engine log line\n" + json.dumps(inspect))
    assert tab.league.count() == 3 and tab.league.itemText(1) == "Chile (2)"
    assert tab.table.rowCount() == 3 and tab.manual == {2: "1234"}, "saved manual links come back by club name"
    assert tab.table.item(1, 4).text().startswith("manual:")
    assert tab.table.item(2, 4).text().startswith("⚠"), "FotMob match to review"
    tab.league.setCurrentIndex(2)
    assert tab.rows == [3]
    tab.table.item(0, 0).setCheckState(Qt.Checked)
    assert tab.checked == {3} and tab.b_batch.text() == "BATCH UPDATE CHECKED (1)"
    tab.league.setCurrentIndex(0)
    tab.q.setText("colo")
    assert tab.rows == [1]
    tab.select_visible()
    assert tab.checked == {1, 3}
    run = tab._run_args(sorted(tab.checked), False, "b.json")
    assert "--club-ids" in run and run[run.index("--club-ids") + 1] == "1,3" and "--fotmob-id" not in run
    tab.manual[1] = "999"
    run = tab._run_args([1], True)
    assert run[run.index("--fotmob-id") + 1] == "1=999" and "--preview" in run

    slots = [{"slot_index": i, "player_id": 100 + i, "name": f"P{i}", "shirt_number": i + 1, "age": 25,
              "overall": 70, "reg_pos": "GK" if i == 0 else "CF", "form_role": "GK" if i == 0 else "CF",
              "pitch_x": 2 + i * 4, "pitch_y": 50, "is_captain": i == 5} for i in range(14)]
    report = {"transfers_applied": ["a"], "players_created": [], "stats_updated": [], "formations_updated": ["f"],
              "warnings": [], "club_previews": [{"club_index": 1, "club_name": "Colo-Colo", "formation": "4-4-2",
                                                 "source": "FotMob", "slots": slots}]}
    tab.show_report(report, {"kind": "preview", "clubs": [1]})
    assert tab.previewed == 1 and tab.b_apply.isEnabled()
    assert tab.pitch.snap["club_name"] == "Colo-Colo"
    assert "4-4-2" in tab.preview_lbl.text()
    tab.pitch.resize(400, 560)
    tab.pitch.grab()  # paints the pitch without errors
    tab.show_report({"club_previews": []}, {"kind": "preview", "clubs": [2]})
    assert tab.previewed is None and not tab.b_apply.isEnabled()
    assert not tab.is_busy()
    win.close()
    print("OK: Daily Updater like FL")


if __name__ == "__main__":
    test_layout_like_fl()
    test_session_and_save_all()
    test_callnames_like_fl()
    test_chants_like_fl()
    test_adboards_like_fl()
    test_misc_tabs_and_adx()
    test_merged_tabs()
    test_daily_like_fl()
    print("ALL TESTS PASSED")
