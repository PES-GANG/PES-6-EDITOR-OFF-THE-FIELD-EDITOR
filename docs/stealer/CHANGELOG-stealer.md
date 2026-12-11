# Changelog

Every new version adds 0.0.1.

## 0.0.14 (2026-12-02)
- New players: among the free ids below 4414, empty slots first, then **duplicate free agents** (a copy of a player already in a squad: same name, nationality and age within 3 years, so nothing is lost), then the weakest free agents. Same order as PES Editor AIo 0.0.38.

## 0.0.13 (2026-12-02)
- **Master League stats fix**: new players now get free-agent ids (`< 4414`) first, and a team's own leavers are reused only if their id is below 4784. PES 6's unused ids (4784-4999) are a last resort: in Master League players there lose their stats. Same rule as PES Editor AIo 0.0.36+; PES Editor AIo `Fixes > Master League: players in unused IDs` repairs option files written by older versions.

## 0.0.12 (2026-12-01)
- **Export whole league (`Export whole league...`)**: exports every team of the selected league to PES 6 format in one step with a cancelable progress dialog — saves converted PES 6 kits (`kits/<team>/pa, pb, ga...` with `all.png` and `config.txt`), `.pes6team` packages for PES Editor AIo (when a PES 6 option file is open), and a `summary.txt` report. Works with Football Life 2027 (including FL Mod Studio Sider kits), eFootball PES 2021, and WEPES folders.
- **Cross-field automatic file discovery**: filling one path automatically infers related files when empty — choosing *Kitserver GDB* locates `KONAMI-WIN32PES6OPT` (via `PES6_patches.properties`, sibling `save/folder1`, or `Documents\KONAMI`), choosing *Tables* or *EDIT00000000* locates the game folder, and opening *EDIT00000000* without a saved key searches companion tools (`PES2021EditorAIo`, `FL26ModStudio` `decrypter21.exe`) for a matching key.

## 0.0.11 (2026-12-01)
- **Full FL Mod Studio & PES 2021 Editor AIo support**:
  - **Sider Kitserver (`content/kits/map.txt` and `content/kit-server/map.txt`)**: reads kits installed by FL Mod Studio worlds (such as `_FL26Megapack`, 4,400+ mapped teams) and PES 2021 Editor AIo (`order.ini`, `gk_order.ini`, `config.txt`, `.ftex`/`.png`), falling back to game `.cpk`/`livecpk` `realUni` kits.
  - **Real FL Mod Studio league names (`fl26world.txt`)**: resolves custom world leagues (`Fl 060 League`, `Fl 216 League`, etc.) to their real names (*Bangladesh Premier League*, *Canadian Premier League*, *Liga FPD*, *A-League Men*, etc.).
  - **`PES21EditorAIo` overlay priority**: promotes `SiderAddons\livecpk\PES21EditorAIo` ahead of base worlds in `sider.ini` so edits made in PES 2021 Editor AIo always take precedence.
  - **Edited/created players & Game Plan lineup order in `EDIT00000000`**: reads the 312-byte edited/created players section (`0x7C`) and Game Plan starting XI order (`0xA09880`) so in-game and PES 2021 Editor AIo player/lineup edits are applied on top of the database.

## 0.0.10 (2026-12-01)
- **Reused ids no longer keep the old CWP (sweeper) flag**: `write_player` now clears every position bit, including `ROLES[1]`. A player that reuses the id of a leaving libero could keep `CWP=1`.
- **Name matching is cached** per option file revision (`steal._name_index`): changing team no longer rebuilds the index of ~5,184 players on every click. The cache is invalidated by every write (`OptionFile.set`, names, squads, clubs, `apply`).
- **Nationality cache moved onto the database** instead of `id(db)` (which Python may reuse after garbage collection).
- **Heavy work runs in a worker thread** behind a progress dialog: reading the `.cpk` table of contents, the FL/WEPES database and FL's option file, kit conversion, texture export and `.pes6team` building. The window no longer freezes.
- **CRILAYLA hardened**: truncated headers/data, out-of-range references and output overruns raise `ValueError` instead of an `IndexError` or silent corruption.
- **Kit converter**: the sleeve grid is checked for empty regions (same guard as shorts), so retuning `TEMPLATE` cannot crash it.
- **`map.txt` keeps its line endings** (CRLF or LF) instead of always writing CRLF.
- **Kit install**: collision detection uses the real `uni` folder even when it does not exist yet.
- **Player names**: UTF-16 is written character by character so a surrogate pair is never split at the 30-byte limit.
- `national_name` no longer swallows every exception (only `OSError`/`ValueError`/`IndexError`/`TypeError`).
- Dependencies have upper bounds (`PySide6<7`, `Pillow<13`, `numpy<3`); the release workflow pins PyInstaller.
- New `test.yml` runs the self-test and imports the GUI on every push and pull request.
- PES Master's mapping: the README now says it is taken at run time under their terms and is never redistributed.

## 0.0.9 (2026-11-30)
- **File menu bar**: added a top *File* menu with *Open PES 6 option file...* (`Ctrl+O`), *Save to option file* (`Ctrl+S`), *Save to option file as...* (`Ctrl+Shift+S`), *Switch source game...*, and *Exit*.

## 0.0.8 (2026-11-30)
- **Uninstalled PES 2021 Option File (`WEPES` folder) support**: new third source option in the startup selector (*PES 2021 Option File (WEPES folder)*). Reads `.ted` team export files and `.png` kits & emblems directly with no game installation, no patches, and no external decryption key.
  - Decrypts PES 2021/2020 `.ted` files using their embedded header key and extracts full squads, shirt numbers, player stats, positions, nationalities, skills, emblems and kits (home, away, third, goalkeeper).
  - Auto-detects `Downloads\WEPES` (or `Documents\KONAMI\eFootball PES 2021 SEASON UPDATE\WEPES`), groups teams by league from the folder layout, and supports *Steal squad*, *Steal kits*, *Export kits* and *Export squad* (`.pes6team`).

## 0.0.7 (2026-11-30)
- **Startup reset and source game selector (Football Life 2027 / eFootball PES 2021)**: every launch resets all session settings and asks whether to work with **SP Football Life 2027** or **eFootball PES 2021**, preventing mixed folders, databases or option file keys. A *Switch game...* button also lets you change source mid-session.
- **Full eFootball PES 2021 support**:
  - Auto-detects Steam's `eFootball PES 2021` installation and `Documents\KONAMI\eFootball PES 2021 SEASON UPDATE\<id>\save\EDIT00000000` (and Sider `sider.ini` in `SiderAddons/`, `sider/`, or the game root).
  - Keeps separate option file encryption keys (`fl_key.bin` vs `pes2021_key.bin`) and separate `.cpk` index caches (`cpk-index/fl2027` vs `cpk-index/pes2021`).
  - Fixes PES 2021 player names: reads the Latin display name (`names[3]`) instead of the Japanese slot (`names[0]`).
  - Fixes monochrome team emblems (e.g. Juventus `_r_w_ll` / `_r_b_ll`).

## 0.0.6 (2026-11-30)
- **FL's option file is read** (`EDIT00000000`): give its key once with *Key...* (a 64-byte key file, or the `decrypter21.exe` modified for Football Life 2027, from which the key is taken). The squads, shirt numbers and team names in it are used over the database, so changes made in the game (or by tools that write that file) are stolen too. The key is kept in `%APPDATA%\PES6Stealer\fl_key.bin`; it is not part of the program.
- FL's option file does not hold kits: kits keep coming from the game files and Sider's livecpk folders.

## 0.0.5 (2026-11-30)
- Kits can be converted with **PES Master's mapping**: *Steal kits > Get PES Master's mapping...* downloads the PES 6 mapping of PES Master's web kit converter (UV table, overlay and finish images) from pesmaster.com, or loads it from a copy of the converter's script you saved, and keeps it in `%APPDATA%\PES6Stealer\pesmaster`. The conversion then works like the web converter (triangles, edge filling, shirt colour, overlay, finish). It is not part of the program: each user takes it on their own computer.
- *Converter* choice in the kits window (PES Master's mapping or the Stealer's own); Export kits, Export squad and Install use the one chosen. With the mapping taken, it is the default.
- Own converter: socks the right way up.

## 0.0.4 (2026-11-30)
- **Squads without FL Mod Studio**: when no tables folder is chosen, the squads are read straight from Football Life's game files (`download\data_s*.cpk`, newest first, then `Data`). The tables folder is now optional ("Use game" goes back to the game files).
- **Kits converted to PES 6 inside the Stealer** (own converter, experimental): each FL kit becomes a kitserver kit (`pa`, `pb`, `pc`... and `ga` for goalkeepers) with `all.png` (1024x1024, "pes6" template) and `config.txt` (model 33, radar and shorts colours). The kits window shows a preview like PES 6's kit selection screen.
  - **Steal kits > Install for <team>**: copies the kits into `GDB\uni` next to the team's current kits and points `uni\map.txt` to them (old line commented out, `map.txt.bak-<date>`).
  - **Export kits...**: saves the PES 6 kit folders in a folder of your choice.
  - The original PES 2021 PNGs can still be saved (Save FL PNGs...).
- **Export squad...**: saves the FL team as a `.pes6team` package for **PES Editor AIo** (*Team > Import team...*): squad placed for the selected PES 6 team's formation, numbers, player records (abilities converted), faces/hair/boots of the players your option file already had, the PES 6 kits and the FL emblem. Your option file is not changed.
- Window: the PES 6 settings (option file, GDB) and the Football Life ones (game folder, tables, FL option file) are now in two groups. The FL option file (`EDIT00000000`) is shown but still not read (FL's own encryption).

## 0.0.3 (2026-11-30)
- New: **Steal kits**. For the Football Life team you choose, it finds its kits (home, away, third, goalkeeper) in FL's own `.cpk` files (and Sider's livecpk folders), shows them and saves the textures as PNG (PES 2021 format, 2048x2048) in `Documents\PES 6 Stealer\kits\<team>`. Upload them to PES Master's kit converter (button in the window) and choose PES 6.
  - The FL game folder is taken from FL Mod Studio's settings; the `.cpk` tables of contents are read once and cached.
  - Option: also the extra textures (back, chest, shorts and name numbers).

## 0.0.2 (2026-11-29)
- PES 6 Stealer is now a Python program (PySide6 window, one `.exe` for Windows, built by GitHub Actions). Same results as 0.0.1: for the same teams it writes byte-identical option files and map.txt changes.
- Settings are kept in `%APPDATA%\PES6Stealer\settings.json`.

## 0.0.1 (2026-11-29)
- First version (Java, not released here): squads from SP Football Life 2026/2027 (FL Mod Studio's unpacked tables) into a PES 6 option file.
  - FL teams by league; the PES 6 team with the same name is selected by itself.
  - Starting eleven placed for the PES 6 formation; FL shirt numbers.
  - Players already in the option file kept (face, hair, boots); others get free ids and their old GDB lines are commented out.
  - Abilities, positions and the rest converted from PES 2021.
  - Save with a backup of the original option file.
