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
    ad = game / "Kitserver" / "GDB" / "stadiums" / "Chile" / "Monumental" / "adboards"
    ad.mkdir(parents=True)
    (ad / "adboards.png").write_bytes(b"PNG")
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
        (game / "Kitserver" / "GDB" / "stadiums" / "Chile" / "Monumental" / "adboards").mkdir(parents=True)
        (game / "Kitserver" / "GDB" / "stadiums" / "Chile" / "Monumental" / "adboards" / "adboards.png").write_bytes(b"PNG")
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
    st.open_source("worldzip")
    assert st.stealer is not None and st.stealer.source == "worldzip"
    assert st.stealer.game_label.text() == "World Pack .zip:"
    assert st.stealer.steal_league_btn.text() == "Steal whole league..."
    assert not st.stealer.steal_league_btn.isEnabled(), "needs an option file and a league"
    st.open_source("wepes")
    assert st.stealer.source == "wepes"
    assert st.confirm_close()
    win.close()
    print("OK: Stealer + Daily Updater tabs")


if __name__ == "__main__":
    test_layout_like_fl()
    test_session_and_save_all()
    test_misc_tabs_and_adx()
    test_merged_tabs()
    print("ALL TESTS PASSED")
