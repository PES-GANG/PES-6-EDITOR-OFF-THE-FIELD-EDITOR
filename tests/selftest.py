"""Automated self-tests for PES 6: OTPE v0.0.2 (synthetic images + temp folder)."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PIL import Image, ImageDraw

from pes6otpe.kit_builder import (
    QuickKitParams,
    StickerLayer,
    build_kit_from_slot,
    build_quick_kit,
    compose_back_preview_with_guides,
    default_team_slots,
    draw_crop_overlay,
    draw_template_guides,
    export_kit_folder,
    export_team_slots,
    extract_shirt_palette,
    next_slot_code,
    render_font_png,
    render_mini_kit,
    render_numbers_png,
    trim_background,
)
from pes6otpe.kit_transformer import (
    SHEET_BOXES,
    SHEET_H,
    SHEET_W,
    generate_photoshop_guide_overlay,
    generate_photoshop_template,
    transform_pes6_to_sheet,
    transform_sheet_to_pes6,
)


def _make_synthetic_shirt(primary=(190, 20, 30), stripe=(245, 245, 245), is_back=False) -> Image.Image:
    im = Image.new("RGB", (600, 600), (255, 255, 255))
    d = ImageDraw.Draw(im)
    d.polygon([(70, 120), (190, 90), (200, 240), (105, 265)], fill=primary)
    d.polygon([(530, 120), (410, 90), (400, 240), (495, 265)], fill=primary)
    d.rectangle((185, 85, 415, 520), fill=primary)
    if not is_back:
        d.rectangle((275, 85, 325, 520), fill=stripe)
        d.ellipse((340, 155, 380, 195), fill=(250, 210, 40))
    else:
        d.rectangle((260, 90, 340, 110), fill=stripe)
    return im


def _make_brand_png() -> Image.Image:
    im = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((12, 12, 116, 116), fill=(255, 215, 0, 255), outline=(20, 20, 20, 255), width=6)
    return im


def test_core_and_designer():
    # 1. Photo mode compatibility
    front = _make_synthetic_shirt(is_back=False)
    back = _make_synthetic_shirt(is_back=True)
    trimmed = trim_background(front, tolerance=28)
    assert trimmed.width < front.width
    dom, acc = extract_shirt_palette(trimmed)
    assert dom[0] > 140

    params = QuickKitParams(sleeve_mode="from_front", shorts_color=(20, 25, 45), shorts_accent=acc)
    all_png, f_trim, b_trim = build_quick_kit(front, back, params)
    assert all_png.size == (1024, 1024) and f_trim is not None and b_trim is not None

    # 2. Designer mode + stickers + back box + font/numbers
    slots = default_team_slots()
    assert [s.params.slot_code for s in slots] == ["pa", "pb", "ga", "gb"]

    code_p, _ = next_slot_code([s.params.slot_code for s in slots], is_gk=False)
    code_g, _ = next_slot_code([s.params.slot_code for s in slots], is_gk=True)
    assert code_p == "pc" and code_g == "gc"

    pa = slots[0]
    pa.params.back_box_enabled = True
    pa.stickers.append(StickerLayer(name="brand.png", image=_make_brand_png(), zone="front", x=0.65, y=0.25, scale=0.18))
    all_d, f_torso, b_torso, _, _ = build_kit_from_slot(pa)
    assert all_d.size == (1024, 1024)

    back_prev = compose_back_preview_with_guides(b_torso, pa.params)
    assert back_prev.size == b_torso.size

    font_im = render_font_png(pa.params)
    num_b = render_numbers_png(pa.params, (256, 128))
    num_s = render_numbers_png(pa.params, (128, 64))
    assert font_im.size == (256, 64) and num_b.size == (256, 128) and num_s.size == (128, 64)

    mini = render_mini_kit(all_d, scale=2.0)
    assert mini.mode == "RGBA"
    assert draw_template_guides(all_d).size == all_d.size
    assert draw_crop_overlay(f_trim, params.front_crop, show_sleeves=True).size == f_trim.size

    # 3. Full team export + backup check
    with tempfile.TemporaryDirectory(prefix="pes6otpe_v2_") as td:
        team_dir = Path(td) / "team"
        exported = export_team_slots(team_dir, slots)
        assert set(exported.keys()) == {"pa", "pb", "ga", "gb"}
        for code, folder in exported.items():
            for fname in ("all.png", "config.txt", "font.png", "num_back.png", "num_shorts.png"):
                assert (folder / fname).exists(), f"Missing {fname} in {code}"
            for fname, exp_size in (("font.png", (256, 64)), ("num_back.png", (256, 128)), ("num_shorts.png", (256, 128))):
                p = folder / fname
                raw = p.read_bytes()
                w, h, bd, ct = int.from_bytes(raw[16:20], "big"), int.from_bytes(raw[20:24], "big"), raw[24], raw[25]
                assert (w, h) == exp_size, f"{fname} size {(w, h)} != {exp_size}"
                assert bd == 4 and ct == 3, f"{fname} must be 4-bit indexed PNG (got bd={bd}, ct={ct})"
                with Image.open(p) as im_f:
                    trns = im_f.info.get("transparency")
                assert isinstance(trns, bytes) and len(trns) == 16 and trns[0] == 0, f"{fname} invalid tRNS: {trns!r}"
        # Re-exporting pa must create backups
        export_kit_folder(team_dir / "pa", all_d, pa.params)
        baks = list((team_dir / "pa").glob("*.bak-*"))
        assert len(baks) == 5, f"Expected 5 backup files, got {len(baks)}"

    print("OK: Designer, Stickers, Fonts, Multi-Slot & Team Export")


def test_back_name_number_layout():
    """Regression 0.0.15: back name/number must use the real Kitserver 6 glyph grid and valid config values."""
    import numpy as np

    from pes6otpe.kit_builder import ensure_number_contrast, generate_config_txt

    params = QuickKitParams(font_fill_color=(250, 250, 250), font_outline_color=(20, 20, 20), font_outline_width=2)

    # num_back: digits in 32x64 cells, columns 0..4 only (x < 160); right part must stay empty.
    nums = np.asarray(render_numbers_png(params, (256, 128)))[:, :, 3] > 40
    assert not nums[:, 162:].any(), "digits leaked outside x=0..160 (old 51px grid)"
    for row in range(2):
        for col in range(5):
            cell = nums[row * 64:(row + 1) * 64, col * 32:(col + 1) * 32]
            ys, xs = np.where(cell)
            assert xs.size > 0, f"digit {row * 5 + col} missing"
            assert ys.max() - ys.min() >= 40, f"digit {row * 5 + col} too small ({ys.max() - ys.min()} px tall)"

    # font.png: every letter inside its fixed PES 6 slot (FONT_GLYPH_SLOTS) and >= 16 px tall.
    from pes6otpe.kit_builder import FONT_GLYPH_SLOTS

    font = np.asarray(render_font_png(params))[:, :, 3] > 40
    for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        row, x0, x1 = FONT_GLYPH_SLOTS[ch]
        ys, _ = np.where(font[row * 32:(row + 1) * 32, x0:x1 + 1])
        assert ys.size > 0 and ys.max() - ys.min() >= 16, f"letter {ch} missing/too small"

    # config.txt: only values kserv (gdb.cpp) accepts; legacy "top" -> "topright"; no fake "font" key.
    params.shirt_number_location = "top"
    cfg = generate_config_txt(Image.new("RGBA", (1024, 1024), (200, 30, 30, 255)), params)
    assert "shirt.number.location = topright" in cfg
    assert "\nfont =" not in cfg and "shorts.num-pal.pa" in cfg

    # Contrast guard: white numbers on a white shirt get switched to dark.
    p2 = QuickKitParams(font_fill_color=(248, 247, 242))
    assert ensure_number_contrast(p2, (248, 247, 242)) is not None and p2.font_fill_color == (20, 20, 20)
    p3 = QuickKitParams(font_fill_color=(20, 20, 20))
    assert ensure_number_contrast(p3, (248, 247, 242)) is None

    print("OK: Back name/number grid (32x64), font grid (14x2), kserv config values, contrast")


def test_club_front_number_and_mono_names():
    """Regression 0.0.16: no front number by default; names/numbers = 1 colour + alpha ramp (like real kits)."""
    import numpy as np

    from pes6otpe.kit_builder import generate_config_txt

    # Clubs: no front number unless asked for (real PECH/Den kits all use "off").
    cfg = generate_config_txt(Image.new("RGBA", (1024, 1024), (0, 150, 150, 255)), QuickKitParams())
    assert "shirt.number.location = off" in cfg, cfg
    assert "\r\r\n" not in cfg

    # Brujas de Salamanca case: white name with a dark outline on a teal shirt.
    params = QuickKitParams(
        slot_code="pa", font_fill_color=(242, 246, 245), font_outline_color=(0, 57, 58), font_outline_width=2
    )
    all_png = Image.new("RGBA", (1024, 1024), (0, 150, 150, 255))
    with tempfile.TemporaryDirectory(prefix="pes6otpe_mono_") as td:
        out = Path(td) / "pa"
        export_kit_folder(out, all_png, params)
        assert b"\r\r\n" not in (out / "config.txt").read_bytes()
        for fname in ("font.png", "num_back.png"):
            with Image.open(out / fname) as im:
                pal = im.getpalette()[:48]
                trns = im.info["transparency"]
                idx = np.asarray(im)
            colours = {tuple(pal[i * 3:i * 3 + 3]) for i in range(16)}
            assert colours == {(242, 246, 245)}, f"{fname}: more than one colour {colours}"
            assert trns[0] == 0 and list(trns[1:]) == sorted(trns[1:]) and trns[15] == 255, f"{fname}: bad ramp"
            assert idx.max() <= 15 and (idx == 15).sum() > 500, f"{fname}: glyphs not solid"

    # Regression 0.0.17: letters must sit in the game's fixed slots (no ink of a neighbour inside a
    # slot, no ink outside the slots), and share one cap height. Equal 18.3 px cells made "R" read as "I:".
    from pes6otpe.kit_builder import FONT_GLYPH_SLOTS

    font = np.asarray(render_font_png(QuickKitParams(font_outline_width=2)))[:, :, 3] > 40
    tops = []
    for row in range(2):
        band = font[row * 32:(row + 1) * 32]
        inside = np.zeros(256, dtype=bool)
        for ch, (r, x0, x1) in FONT_GLYPH_SLOTS.items():
            if r != row:
                continue
            inside[x0:x1 + 1] = True
            cols = np.where(band[:, x0:x1 + 1].any(0))[0]
            assert cols.size and cols.min() <= 2 and cols.max() >= (x1 - x0) - 2 or ch in "I.", f"{ch} not filling its slot"
            if ch != ".":
                tops.append(np.where(band[:, x0:x1 + 1].any(1))[0].min())
        assert not band[:, ~inside].any(), f"ink outside the PES 6 letter slots in row {row}"
    assert max(tops) - min(tops) <= 2, f"uneven letter tops {tops}"

    print("OK: Club kits without front number, 1-colour names/numbers, even cap height")


def test_kit_transformer_roundtrip():
    tpl = generate_photoshop_template(with_subtle_guides=False)
    assert tpl.size == (SHEET_W, SHEET_H)
    guide = generate_photoshop_guide_overlay()
    assert guide.size == (SHEET_W, SHEET_H) and guide.mode == "RGBA"

    # Paint distinct colors in each box so we can verify every region maps accurately
    edited = tpl.copy()
    d = ImageDraw.Draw(edited)
    d.rectangle(SHEET_BOXES["front"], fill=(210, 30, 40))
    d.rectangle(SHEET_BOXES["back"], fill=(30, 70, 200))
    d.rectangle(SHEET_BOXES["sleeve_l"], fill=(40, 180, 70))
    d.rectangle(SHEET_BOXES["sleeve_r"], fill=(230, 170, 30))
    d.rectangle(SHEET_BOXES["shorts"], fill=(25, 30, 50))
    d.rectangle(SHEET_BOXES["socks"], fill=(160, 40, 180))

    all_png, parts = transform_sheet_to_pes6(edited, out_w=1024, out_h=1024)
    assert all_png.size == (1024, 1024)
    assert set(parts.keys()) == set(SHEET_BOXES.keys())

    # Check center of front (u=157.5, v=45) is red and center of back (u=413.5, v=45) is blue
    r_f, g_f, b_f = all_png.getpixel((int(157.5 * 2), int(45 * 4)))
    r_b, g_b, b_b = all_png.getpixel((int(413.5 * 2), int(45 * 4)))
    assert r_f > 180 and g_f < 60, f"Front pixel mismatch: {(r_f, g_f, b_f)}"
    assert b_b > 170 and r_b < 60, f"Back pixel mismatch: {(r_b, g_b, b_b)}"

    # Inverse transform: PES 6 all.png -> Photoshop sheet
    unfolded = transform_pes6_to_sheet(all_png)
    assert unfolded.size == (SHEET_W, SHEET_H)
    fx0, fy0, fx1, fy1 = SHEET_BOXES["front"]
    ur, ug, ub = unfolded.getpixel(((fx0 + fx1) // 2, (fy0 + fy1) // 2))
    assert ur > 180 and ug < 60, f"Unfolded front mismatch: {(ur, ug, ub)}"

    # Per-garment Blender templates (shirt-only, shorts-only, socks-only)
    from pes6otpe.kit_transformer import apply_blender_template_to_pes6, build_blender_template_from_pes6

    tpl_shirt = build_blender_template_from_pes6(all_png, "PES6_Shirt")
    assert tpl_shirt.size == (1600, 1400)
    tpl_short = build_blender_template_from_pes6(all_png, "PES6_Shorts")
    assert tpl_short.size == (1200, 900)
    tpl_socks = build_blender_template_from_pes6(all_png, "PES6_Socks")
    assert tpl_socks.size == (1200, 900)

    # Painting front of the shirt green must update shirt front while leaving shorts intact
    d_sh = ImageDraw.Draw(tpl_shirt)
    d_sh.rectangle((250, 250, 550, 650), fill=(20, 210, 60))
    merged = apply_blender_template_to_pes6(all_png, tpl_shirt, "PES6_Shirt")
    mr, mg, mb = merged.getpixel((int(157.5 * 2), int(45 * 4)))
    sr, sg, sb = merged.getpixel((int(100 * 2), int(125 * 4)))
    assert mg > 170 and mr < 60, f"Shirt merge mismatch: {(mr, mg, mb)}"
    assert sb < 80 and sr < 60, f"Shorts should remain untouched: {(sr, sg, sb)}"

    print("OK: Kit Transformer (Photoshop & Per-Garment Blender Templates) verified")


def test_blender_addon_packaged():
    """The .exe must ship the Blender script (Blender runs it, OTPE never imports it)."""
    import tempfile
    from pes6otpe.blender_studio import ADDON_NAME, find_blender_addon, stage_blender_addon

    src = find_blender_addon()
    assert src is not None and src.name == ADDON_NAME, "Blender Kit Studio script missing"
    with tempfile.TemporaryDirectory() as tmp:
        staged = stage_blender_addon(Path(tmp) / "blender")
        assert staged.is_file() and staged.read_bytes() == src.read_bytes()

    root = Path(__file__).resolve().parents[1]
    wf = (root / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    assert f"pes6otpe/{ADDON_NAME};pes6otpe" in wf, (
        "release.yml must pass --add-data for the Blender script or the .exe "
        "shows 'Blender script not found'"
    )
    assert "daily-updater/target/release/PES6DailyEdit.exe;." in wf, (
        "release.yml must bundle the Daily Updater engine (--add-binary) or the Daily Updater tab "
        "says 'PES6DailyEdit.exe not found'"
    )
    print("OK: Blender Kit Studio script is bundled and staged")


def test_gui_smoke():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from pes6otpe.gui import MainWindow

    app = QApplication.instance() or QApplication([])
    win = MainWindow()
    assert "MISC. EDITOR" in win.windowTitle()
    assert win.tabs.count() == 5
    assert [win.tabs.tabText(i) for i in range(5)] == ["Stealer", "Daily Updater", "Callnames", "Chants", "Adboards"]
    from pes6otpe.kits_tab import KitsTab
    kt = KitsTab()
    assert len(kt.slots) == 4

    # Add extra player kit (pc) and goalkeeper kit (gc)
    kt._add_slot(is_gk=False)
    kt._add_slot(is_gk=True)
    assert [s.params.slot_code for s in kt.slots] == ["pa", "pb", "ga", "gb", "pc", "gc"]

    # Verify 6 sub-tabs: Shirt, Shorts, Socks, Logos PNG, Back / Font, Photoshop
    assert kt.subtabs.count() == 6

    # 0.0.18: the whole UI is in English (no Spanish labels left on any widget).
    import re

    from PySide6.QtWidgets import QAbstractButton, QComboBox, QGroupBox, QLabel, QTabWidget

    spanish = re.compile(r"[áéíóúñ¿¡]|\b(de|del|la|las|los|el|en|con|sin|para|polera|medias|camiseta|espalda|frente|"
                         r"arriba|abajo|izq|der|brocha|estampar|importar|plantilla|equipo|dorsal|fuente|jugador|quitar)\b", re.I)
    texts = []
    for w in kt.findChildren(QAbstractButton) + kt.findChildren(QLabel):
        texts.append(w.text())
    for g in kt.findChildren(QGroupBox):
        texts.append(g.title())
    for c in kt.findChildren(QComboBox):
        texts.extend(c.itemText(i) for i in range(c.count()) if c is not kt.cmb_font)
    for t in kt.findChildren(QTabWidget):
        texts.extend(t.tabText(i) for i in range(t.count()))
    leftovers = [t for t in texts if t and spanish.search(t)]
    assert not leftovers, f"Spanish UI text left: {leftovers}"

    # Test 3D sleeve length + 3D window switching + UV brush + UV sticker + base texture import
    kt.cmb_slot.setCurrentIndex(0)
    kt._set_3d_window("shorts", sync_btn=True)
    kt._set_3d_window("socks", sync_btn=True)
    kt._set_3d_window("shirt", sync_btn=True)
    kt.cmb_sleeve_len.setCurrentIndex(2)  # long sleeves
    assert kt.current_slot().params.sleeve_length == "long"

    from pes6otpe.kit_builder import UVStickerLayer, hit_test_uv_sticker, paint_uv_stroke, render_3d_preview_texture
    paint_uv_stroke(kt.current_slot().uv_paint, 150.0, 40.0, 165.0, 40.0, 10, (20, 20, 20, 255))
    assert kt.current_slot().uv_paint.getbbox() is not None
    st = UVStickerLayer(name="logo.png", image=_make_brand_png(), part_group="shirt", u_pes6=157.5, v_pes6=32.0, size_u=34.0)
    kt.current_slot().uv_stickers.append(st)
    kt._refresh_sticker_list(select_idx=0)
    kt._rebuild_current_slot()

    # Test hit-test & live 3D drag-move + drag-resize
    idx_hit, act = hit_test_uv_sticker(kt.current_slot().uv_stickers, 157.5, 32.0, selected_idx=0)
    assert idx_hit == 0 and act == "move"
    kt.btn_tool_select.setChecked(True)
    kt._on_3d_uv_clicked("shirt", 157.5, 32.0)
    kt._on_3d_uv_dragged("shirt", 172.0, 38.0)
    kt._on_3d_uv_released()
    assert abs(st.u_pes6 - 172.0) < 0.1 and abs(st.v_pes6 - 38.0) < 0.1

    tex_3d = render_3d_preview_texture(
        kt._last_all_png, kt.current_slot().params, show_numbers=True,
        stickers=kt.current_slot().uv_stickers, selected_sticker_idx=0,
    )
    assert tex_3d.size == (1024, 1024)

    with tempfile.TemporaryDirectory(prefix="pes6otpe_gui4_") as td:
        sh_path = Path(td) / "sheet.png"
        generate_photoshop_template().save(sh_path)
        kt.load_photoshop_sheet(str(sh_path))
        assert kt.current_slot().params.source_mode == "sheet"
        assert kt.current_slot().sheet_image is not None

    kt._rebuild_current_slot()
    assert not kt.lbl_mini.pixmap().isNull()
    assert not kt.lbl_uv.pixmap().isNull()

    kt.close()
    win.close()
    print("OK: PySide6 GUI + MISC EDITOR tabs smoke test")


def test_misc_tabs_and_adx():
    """0.2.0: ADX decoder, afs2fs safe write, Callnames, Chants (PES6.exe 0x7AEE20) and Adboards."""
    import struct
    from pes6otpe import adx, chants_tab, adboards_tab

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
    """0.1.0: Stealer and Daily Updater tabs (OTPE + PES 6 Stealer + PES 6 Daily Updater in one program)."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    import tempfile

    from PySide6.QtWidgets import QApplication

    from pes6otpe import daily_tab
    from pes6otpe.gui import MainWindow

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
    win = MainWindow()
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
    test_core_and_designer()
    test_back_name_number_layout()
    test_club_front_number_and_mono_names()
    test_kit_transformer_roundtrip()
    test_blender_addon_packaged()
    test_gui_smoke()
    test_misc_tabs_and_adx()
    test_merged_tabs()
    print("ALL TESTS PASSED")
