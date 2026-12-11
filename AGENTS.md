# AGENTS.md — Instructions for AI Agents Working in `PES 6: OTPE`

When creating or modifying **PES 6 Kitserver 6 kits** in this repository, **always** follow these verified rules so kits render cleanly in-game (both in the Uniform Select menu and on the pitch):

## Mandatory Kitserver 6 (`kserv`) File Rules
1. **`all.png` (`1024×1024` or `512×256`) MUST be 32-bit `RGBA`:**
   - Never save `all.png` as 24-bit `RGB` without an alpha channel, or `kserv` will render the kit **solid black** in the Uniform Select mini-kit.
2. **`font.png`, `num_back.png`, and `num_shorts.png` MUST be 4-bit indexed PNG (`bit_depth=4`, `color_type=3`, 16-entry `PLTE` + 16-byte `tRNS`) with index `0` transparent:**
   - `font.png`: `256×64` (2 rows `A-N` / `O-Z .`, letters in fixed proportional slots — see rule 3).
   - `num_back.png`: `256×128` (2 rows × 5 cols: `0-4` / `5-9`).
   - `num_shorts.png`: `256×128` (2 rows × 5 cols: `0-9`) using the canonical PES 6 16-entry alpha ramp (`indices 0..1` transparent `0`, `indices 2..15` increasing alpha `21..255`) for `shorts.num-pal.<slot_code>`.
   - **Never** save these as 32-bit `RGBA` or 8-bit 256-color PNG: `kserv.dll` (`ApplyDIBTo4Bit` / `ApplyPalFromDIB`) only copies the first **16 palette entries** (`0x40` bytes) and truncates 8-bit pixel indices with `idx & 0x0F`, which scrambles or hides numbers/names in-game.
   - `font.png` / `num_back.png` must be **ONE colour + 16-step alpha ramp** (index 0 transparent, 1..15 same RGB, rising alpha to 255), exactly like every real PECH kit. **No outline of another colour**: in 16 entries it degrades into blobs and the name is unreadable (Brujas de Salamanca / Colchagua, fixed in 0.0.16).
   - Always export via `pes6otpe.kit_builder.export_kit_folder()`, which automatically converts them with `_save_pes6_mono_ramp_png()` and `_save_pes6_shorts_pal_png()`.
3. **Glyph grids (verified against real PECH/Den Patch kits and `kitserver6` source):**
   - `num_back.png` / `num_shorts.png` (`256×128`): **32×64 cells**, `0-4` row 0 and `5-9` row 1, **only `x = 0..160`**. Never spread 5 digits across 256 px — the game samples 32 px cells and the back number disappears or shows the wrong digit.
   - `font.png` (`256×64`): **NOT a 14-column grid.** The game cuts every letter from FIXED proportional x ranges (same in every real PECH kit): A 2-19, B 24-37, C 42-57, D 62-77, E 81-93, F 97-109, G 114-129, H 133-147, I 152-157, J 162-173, K 178-192, L 196-209, M 212-231, N 236-252 / O 2-19, P 23-37, Q 42-59, R 63-79, S 83-97, T 102-117, U 122-135, V 140-157, W 160-181, X 185-201, Y 205-221, Z 226-241, . 246-250 (inclusive; row 0 = y 0..31, row 1 = y 32..63). Each letter must fill its range and nothing may be drawn between ranges, or the game shows half of one letter + half of the next ("R" read as "I:"). Use `FONT_GLYPH_SLOTS` / `render_font_png()`.
   - Glyphs must fill their cells (never PIL's 6×11 bitmap font) and contrast with the shirt colour.
   - `kserv` has **no `font` key**: it loads `font.png` by fixed name. `shirt.number.location` is the FRONT number: **`off` for clubs** (default; all real PECH club kits), `center|topright` only for national teams.
4. **`config.txt` MUST be `windows-1252` with `\r\n` line endings** and include:
   - `numbers = "num_back.png"`
   - `shorts.num-pal.<slot_code> = "num_shorts.png"`

## Fast Automatic Kit Generation Recipe
To generate a complete PES 6 kit from a photo or specification without distortion:
1. Build on the human-readable `2048×1536` template using `pes6otpe.kit_transformer.generate_photoshop_template()` and `SHEET_BOXES` (`front`, `back`, `sleeve_l`, `sleeve_r`, `shorts`, `socks`).
2. Convert to `all.png` (`1024×1024`) with `transform_sheet_to_pes6(sheet, out_w=1024, out_h=1024, seam_blend=8.0)`.
3. Export with `pes6otpe.kit_builder.export_kit_folder(out_dir, all_png, params)` (sets `RGBA` `all.png`, 8-bit `P` `font.png`/`num_back.png`/`num_shorts.png`, and `config.txt`).

See [`docs/KIT_CREATION_GUIDE.md`](docs/KIT_CREATION_GUIDE.md) for the full code example and UV coordinate map (`512×256`).

## Verification
Run the automated test suite after any change:
```powershell
python tests/selftest.py
```

## Repository layout since 0.1.0 (OTPE + Stealer + Daily Updater)
| Path | What | Licence |
|---|---|---|
| `pes6otpe/` | OTPE window and Kits tab; `stealer_tab.py` and `daily_tab.py` host the other two tools | — |
| `pes6stealer/` | PES 6 Stealer (Python). Its own rules: [`docs/stealer/AGENTS-stealer.md`](docs/stealer/AGENTS-stealer.md) (option file writes byte-compatible with PES Editor, never write before Save, `map.txt` lines commented out never deleted) | GPL v3 |
| `daily-updater/` | PES 6 Daily Updater (Rust workspace, `cargo build --release -p pes6-app` → `PES6DailyEdit.exe`) | MIT |
| `tools/` | Stealer tools (`selftest_stealer.py`, `probe.py`, `shot*.py`) | GPL v3 |

- Versions: OTPE = `VERSION` (+ `pes6otpe/__init__.py`), Stealer = `pes6stealer/__init__.py`, engine = `daily-updater/Cargo.toml` `[workspace.package]`. Bump the one you change.
- Tests to run: `python tests/selftest.py`, `python tests/selftest_stealer_league.py`, `python tools/selftest_stealer.py` (Windows: one of its Sider checks uses `\` paths and fails on Linux), `cargo test -p pes6-save` in `daily-updater/`.
- Knowledge base for everything PES 6: [PES-GANG/Conocimiento-PES6](https://github.com/PES-GANG/Conocimiento-PES6). Upload what you learn there.
