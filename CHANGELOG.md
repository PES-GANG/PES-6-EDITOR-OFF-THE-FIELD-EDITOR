# Changelog

## 0.8.0
- **Daily Updater tab like EZ MISC. EDITOR**, on the same Rust engine (`PES6DailyEdit.exe`), not a port of FL's Python updater:
  - *Play with* (usual formation of the last 5 matches / last XI), *Don't create missing players*, *Don't adjust existing players' stats*, *Also use ids 4784-4999* and *Apply instantly after download*.
  - *League* selector + filter, club table with a tick box, index, players and the FotMob match (**✓** found, **⚠** to check, *manual* link), **Auto** and **Manual** (paste the FotMob link or id; remembered per club in the settings). **All / None**, **Auto** for the whole league and **BATCH UPDATE CHECKED (n)**.
  - Auto/Manual download the live squad as a preview (nothing is written) and draw it on a **tactical pitch** (positions, numbers, captain, XI overall); **APPLY PREVIEWED CLUB TO PES 6** writes it (backup first) and the option file is reloaded.
  - The engine's own window stays one click away (*Open the full Daily Updater window*) for AI import, Flashscore and the rest.
- Engine (`daily-updater`): `inspect --json` (leagues and clubs with their FotMob match), `run --club-ids 1,5,9` (exact club indexes) and `run --json report.json` (the full report with the preview squads). `--fotmob-id 12=...` with a number now only matches club index 12.
- Closing the program while the Daily Updater only reads or previews no longer asks; it asks only while it writes.

## 0.7.0
- **Stealer tab like EZ MISC. EDITOR**: one row at the top, *Steal from* [GigaPack / World Pack .zip, WEPES Option File, SP Football Life 2027 folder, eFootball PES 2021 folder] + path + **Browse & Load...**, instead of the page with four source buttons and the Stealer's own game row and *Switch game*. Below, the same three columns as EZ MISC. EDITOR: *Source team* (league, type to search, **STEAL WHOLE LEAGUE...** under the list), *Squad*, and *Target PES 6 team*, with a big red **STEAL SQUAD** button. The FL tables / FL EDIT / key row stays for Football Life and PES 2021 sources. The engine (`pes6stealer`) is unchanged.

## 0.6.0
- **Adboards tab like EZ MISC. EDITOR**, on Kitserver's Stadium Server (checked in the kitserver6 source and manual). PES 6 shows the adboards of the stadium where the match is played, and Stadium Server can give every team a **home stadium** (`GDB\stadiums\map.txt`, used in "home team" mode): that is PES 6's "adboards per club", like EZ MISC. EDITOR's *Clubs — home team*.
  - Left: teams with their home stadium, *League* selector (All, National teams, club leagues of PES6.exe), filter and *Only teams with a home stadium*. **Blue = changed**, red = the folder in map.txt does not exist.
  - Right: GDB stadiums with filter, `preview.png`, `info.txt` (built, capacity, city) and the size of their adboards. **Assign** (or double-click / Enter) sets the home stadium; *Use game's stadium* removes it; *Restore original* undoes it.
  - **Save adboards** or **Save All** write `map.txt`: old lines are commented out, never deleted, with a `map.txt.bak-<date>`.
  - Export / Replace / Copy the adboard textures of a stadium (`adboards_tex\default.bin`), written at once with a backup.
- **Fixed:** the Adboards tab looked for `adboards` folders, but Stadium Server keeps a stadium's adboards in `adboards_tex\default.bin`, so real patches showed no stadium.

## 0.5.0
- **Chants tab like EZ MISC. EDITOR**: *League* selector (All teams, National teams and the club leagues of PES6.exe), filter by typing a team or id, and *Only teams without chants*. The team table shows which 5 sound entries each team uses and how many have audio: **red = no own chants** (the generic crowd that many teams share, e.g. The Den's `0_sound` #480-#500), **blue = changed, not saved yet**.
  - *Songs of the selected team* with **▶ Play**, **Import ADX...** and **Mute song** (Kitserver afs2fs, written at once; it warns when the songs are shared with other teams).
  - On the right, type a team or id to find teams with their own chants, **▶ Play** the first song and **Give** them (or double-click) to the selected team. **Remove chants** puts the generic crowd back; **Restore original** puts back what PES6.exe had before it was first edited (oldest `PES6.exe.bak-<date>`).
  - **Save chants** or **Save All** writes PES6.exe once, with a backup. Audio is checked from the AFS tables, so the list loads without reading every song.

## 0.4.0
- **Callnames tab like EZ MISC. EDITOR**: pick the commentary language (only the `?_sound.afs` files the patch has) and a team (type to search). Every player shows his role, shirt number, callname, the name the commentator says and whether there is audio (**red = no audio**: no callname, or an empty 72-byte entry like the 2,700 of The Den). *Only players without audio* filters them.
  - On the right, type a name or id to search every callname with audio, **▶ Play** it and **Assign** it (or double-click / Enter). Names come from the game's Edit Mode list (`0_text.afs` #485-#492, read when possible; the block that best matches the patch is used) and from the players of the option file who use each callname.
  - Selecting a player without audio suggests a callname with his shirt name or surname. **Auto-match team / league** gives every player without audio the callname of his surname when one exists (league = the club league of PES6.exe's Team-Position table).
  - *No callname* (0xCDCD) and *Import ADX...* (afs2fs) stay. Changes are written with Save All.
- **Fixed:** the Callnames tab listed the wrong players for most teams (it read squad number = team number; clubs are squads 73+).

## 0.3.0
- **Same layout and flow as EZ MISC. EDITOR** (FL-PES2021-MISC.EDITOR):
  - Top bar in two rows: *Game folder (PES 6)* with Browse game / Load / Detect, and *Option File* with Open / **Save All**. Status line at the bottom ("Loaded PES 6: 204 teams, Kitserver GDB found, PES6.exe"). Ko-fi button in the menu bar corner. Default Windows look (the dark theme is gone, like EZ MISC. EDITOR).
  - **One shared session**: the option file is opened once and every tab (Stealer, Daily Updater, Callnames, Chants, Adboards) uses the same one. Before, Callnames, Chants and the Stealer each opened their own copy, so saving in one tab could undo another tab's changes.
  - **Save All** writes everything at once with a backup in `%APPDATA%\PES6MISC\backups`. Callnames no longer has its own save button; *Copy chants from team* is kept until Save All (one `PES6.exe.bak-<date>` per save); squads stolen with the Stealer are saved with Save All too. Closing or reloading with unsaved changes asks first.
  - The game folder and option file are remembered and loaded when the program opens (`%APPDATA%\PES6MISC\settings.json`).
  - Every selector can be typed into to search (team and language in Callnames).
  - The Stealer tab hides its own option file / GDB row and menu: they come from the top bar.
  - The Daily Updater tab updates the option file from the top bar and reloads it when the engine finishes; it asks to Save All first if there are unsaved changes.
- Code layout like EZ MISC. EDITOR: package `pes6misc/` with `core/` (session, ADX, backups) and one folder per tab. Tests moved to `tools/selftest.py` and `tools/selftest_stealer_league.py`.
- Removed the old Kit Studio code (`kits_tab`, `kit_builder`, `kit_transformer`, 3D viewer, Blender add-on, `docs/KIT_CREATION_GUIDE.md`) and `run_otpe.py`: kits live in PES 6 EZ KITMAKER since 0.2.0.
- Release notes are taken from this changelog, with the SHA-256 of the `.exe`.

## 0.2.0
- **Renamed to PES 6: MISC. EDITOR** (formerly PES 6: OTPE), aligned with `FL-PES2021-MISC.EDITOR`. Release executable is now `PES6.MISC.EDITOR.<version>.exe` (plus `PES6DailyEdit.exe`).
- **Moved Kits tab** to its dedicated repository **[PES-6-EZ-KITMAKER](https://github.com/PES-GANG/PES-6-EZ-KITMAKER)**.
- **Shared PES 6 context bar** at the top of the main window (`PES 6 folder`, `KONAMI-WIN32PES6OPT`, `Detect`, `Load`).
- **New Callnames tab**: read/assign/clear player callname IDs (`KONAMI-WIN32PES6OPT` offset 48), play CRI ADX audio with a pure-Python ADX type-3 decoder, and import custom `.adx` files via Kitserver `afs2fs` (never touches `.afs`).
- **New Chants tab**: read `PES6.exe` chant table (`0x7AEE20`), preview 5 ADX slots per team, import/mute via `afs2fs`, and copy chant assignments with automatic backups.
- **New Adboards tab**: browse, preview, export, replace and copy PES 6 stadium adboards under `Kitserver/GDB/stadiums/`.

## 0.1.0 (2026-12-11)
- **OTPE + PES 6 Stealer + PES 6 Daily Updater in one program**, like EZ MISC. EDITOR (Stealer + Daily Updater) for Football Life:
  - New **Stealer** tab: the whole PES 6 Stealer (0.0.14 → 0.0.15, code in `pes6stealer/`). It is built when you pick the source, so opening OTPE stays fast. Closing OTPE asks to save stolen squads that were not saved.
  - New **Daily Updater** tab: drives `PES6DailyEdit.exe` (Rust engine, code in `daily-updater/`): Inspect / Preview / Update with live output, clubs filter, last match, ids 4784–4999, and a button for the engine's full window. The release `.exe` carries the engine inside (copied to `%TEMP%\pes6otpe_daily\` before running, like the Blender script) and the release also publishes `PES6DailyEdit.exe` alone.
- **Stealer, updated after EZ MISC. EDITOR's Stealer:**
  - New source **FL World Pack (GigaPack .zip)**: squads, emblems and Sider kits read straight from an FL Mod Studio World Pack `.zip` (`pes6stealer/worldzip.py`, port of `ZipWorldAdapter`). Kit folders are extracted to a cache only when a team's kits are opened; `map.txt` paths with `..` are refused.
  - New **Steal whole league...**: every team of the selected league into the option file at once — auto-mapped to the PES 6 club with its name, *Fill the rest from* gives the others consecutive clubs (replace a PES 6 league slot by slot), optional club renaming and kits installed in `GDB\uni` (kit id = club + 64). PES 6 cannot create clubs, so unlike FL the league is replaced, not created.
- Release workflow builds and tests everything (Python self-tests, `cargo test -p pes6-save`); new `test.yml` for pull requests (with the Daily Updater's known skipped tests).
- `VERSION` and `__version__` agree again (0.0.20 vs 0.0.19 before).

## 0.0.20 (2026-12-04)
- **Fixed: "Could not open Blender: Blender script not found ... \_MEI...\pes6otpe\blender_kit_studio_addon.py"** in the Windows .exe. PyInstaller only bundles modules that OTPE imports; the Blender Kit Studio script is run by Blender, not imported, so it was never inside the .exe. The release build now passes `--add-data "pes6otpe/blender_kit_studio_addon.py;pes6otpe"`.
- The script is copied to `%TEMP%\pes6otpe_blender\` before launching Blender, so Blender keeps working even after OTPE closes (the one-file `_MEI...` folder is deleted on exit).
- New regression test `test_blender_addon_packaged` (fails if `release.yml` drops the `--add-data`).

## 0.0.19 (2026-12-04)
- **Everything in English, not only the UI**: `docs/KIT_CREATION_GUIDE.md` translated, Spanish leftovers removed from CHANGELOG, docstrings, comments and tests.
- Blender Kit Studio object names are now English: `PES6_Shirt`, `PES6_Shorts`, `PES6_Socks`, `PES6_Mannequin` (were `PES6_Polera`, `PES6_Short`, `PES6_Medias`, `PES6_Maniqui`).

## 0.0.18 (2026-12-04)
- **The whole program is now in English**: Kits tab (3D window, camera buttons, tools, patterns, shorts/socks styles, name/number placement, Photoshop tab), status bar and dialog messages, export notes, Blender Kit Studio panel, and the Photoshop template / Blender template labels (SHIRT FRONT, LEFT SLEEVE, CREST, BRAND, NAME, NUMBER...). Default preview name `PLAYER`.
- Fixed group box / button titles with `&` showing as an underline (`Typography _Colors`): now `&&`.
- GUI smoke test now fails if any Spanish label is left on a widget.

## 0.0.17 (2026-12-04)
- **Fixed: back names with stray bars / shirt-coloured lines** (seen in-game on Brujas de Salamanca "BARRIOS" and Colchagua "TOBAR"). PES 6 does not read `font.png` as 14 equal columns: it cuts every letter from **fixed proportional x ranges** (narrow `I`, wide `M`/`W`), identical in every real PECH kit. OTPE placed letters in equal 18.3 px cells, so the game cut half a letter plus half of the next one (`R` → `I:`, `T` → `TI`). `render_font_png()` now fits each letter into its real slot (`FONT_GLYPH_SLOTS`, measured on 8 PECH 2026 kits): A 2-19, B 24-37, C 42-57, D 62-77, E 81-93, F 97-109, G 114-129, H 133-147, I 152-157, J 162-173, K 178-192, L 196-209, M 212-231, N 236-252 / O 2-19, P 23-37, Q 42-59, R 63-79, S 83-97, T 102-117, U 122-135, V 140-157, W 160-181, X 185-201, Y 205-221, Z 226-241, . 246-250.
- New regression check: no ink outside the slots, each letter fills its slot, even cap height.

## 0.0.16 (2026-12-04)
- **Fixed: every exported kit had a front number.** `shirt.number.location` now defaults to `off` (clubs never carry one; every real PECH club kit uses `off`). The GUI lists "No front number (off) — clubs" first; `center` / `topright` are marked as national-team options.
- **Fixed: unreadable back names on Brujas de Salamanca and Colchagua.** `font.png` / `num_back.png` are now exported like real patch kits: **one colour + 16-step alpha ramp**. Before, fill + outline + anti-aliasing were quantized into 15 mixed colours with random alpha, so a contrasting outline (white on teal with dark border, black with white border) turned into blobs in-game. Outlines are no longer exported for back name/number (the export dialog explains it).
- Letters with descenders (`J`, `Q`) no longer stick out above the other letters in `font.png`.
- `config.txt` is written with `write_bytes`: on Windows `write_text` turned `\r\n` into `\r\r\n` (blank line after each key).
- New regression test `test_club_front_number_and_mono_names`.

## 0.0.15 (2026-12-04)
- **Fixed: kits exported by OTPE showed no player name/number on the back in-game** (verified against `kitserver6` source and real PECH PATCH 2026 / Den Patch 2026-27 kits):
  - `num_back.png` / `num_shorts.png` now use the real Kitserver 6 grid: **32×64 cells**, digits `0-4` in row 0 and `5-9` in row 1, only in `x = 0..160` (columns 5–7 stay empty). Earlier versions spread the 5 digits over the full 256 px (51 px cells), so the game sampled half-empty cells and the back number came out missing or as the wrong digit.
  - Glyphs are now drawn large and fitted to their cell (digits ~55 px tall, letters ~21 px, condensed horizontally like real patch fonts). Earlier versions could fall back to PIL's 6×11 bitmap font and produce ~10 px digits that were invisible on the pitch. `_load_font()` now falls back to Pillow's scalable font (`load_default(size)`) before the bitmap font.
  - Contrast guard on export: if the number colour is almost the shirt colour (e.g. white numbers on a white shirt, lime on lime) it is switched to black/white for that kit, and the export dialog says so (`LAST_EXPORT_NOTES`).
  - `config.txt` values are validated against what `kserv` accepts (`gdb.cpp`): `shirt.number.location` is `center|topright|off` (old `top` → `topright`). The useless `font = "font.png"` key is no longer written (kserv loads `font.png` by fixed name).
  - `shirt.number.location` is the **front** number (national teams only); the GUI label now says so and the back preview always shows the back number.
- Note: kits exported with OTPE ≤ 0.0.12 (8-bit, 256 colours, 1-byte `tRNS`) render invisible names/numbers because `kserv` (`ApplyAlphaChunk`) only receives alpha for palette index 0. Re-export them with 0.0.15.
- New regression test `test_back_name_number_layout`.

## 0.0.13 (2026-12-03)
- Fixed in-game `font.png`, `num_back.png`, and `num_shorts.png` (dorsales) rendering in Kitserver 6 (`kserv.dll`):
  - Exported all three files as **4-bit indexed PNG** (`bit_depth=4`, `color_type=3`, 16-entry `PLTE` + 16-byte `tRNS` with index `0` transparent) instead of 255-color 8-bit PNG (which `kserv.dll` truncated with `idx & 0x0F` and 16-entry palette cap).
  - Exported `num_shorts.png` at `256×128` using the canonical PES 6 16-entry alpha ramp (`indices 0..1` transparent, `2..15` alpha `21..255`) required by `ApplyPalFromDIB` (`shorts.num-pal.<slot>`).

## 0.0.6 (2026-12-01)
- Memorized exact garment silhouette boundaries at fixed `2048x1536` template resolution in `kit_transformer.py` so the Kit Transformer samples strictly inside each garment with zero background bleed, zero stretched shoulder bars, and straight undistorted crest/sponsor geometry.
- Updated `CREST` (`ESCUDO`) and `BRAND` (`MARCA`) guide sizes in the transparent guide overlay to true PES 6 in-game proportions.

## 0.0.5 (2026-12-01)
- Upgraded the default Photoshop template (`2048x1536`) with real garment silhouettes inside each of the 6 boxes.

## 0.0.4 (2026-12-01)
- Streamlined the Kits tab to 3 focused sub-tabs: Kit Transformer, Sleeves/Shorts, and Font/Back.

## 0.0.3 (2026-12-01)
- Added **Kit Transformer (Photoshop ⇄ PES 6)** and inverse `all.png -> Photoshop` converter.

## 0.0.2 (2026-12-01)
- Added multi-uniform team slot manager (`pa`, `pb`, `ga`, `gb`, `+`), Windows font/number generator, and back preview boxes.

## 0.0.1 (2026-12-01)
- Initial release of PES 6: OTPE (Off The Pitch Editor).
