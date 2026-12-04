# AGENTS.md — Instructions for AI Agents Working in `PES 6: OTPE`

When creating or modifying **PES 6 Kitserver 6 kits** in this repository, **always** follow these verified rules so kits render cleanly in-game (both in the Uniform Select menu and on the pitch):

## Mandatory Kitserver 6 (`kserv`) File Rules
1. **`all.png` (`1024×1024` or `512×256`) MUST be 32-bit `RGBA`:**
   - Never save `all.png` as 24-bit `RGB` without an alpha channel, or `kserv` will render the kit **solid black** in the Uniform Select mini-kit.
2. **`font.png`, `num_back.png`, and `num_shorts.png` MUST be 4-bit indexed PNG (`bit_depth=4`, `color_type=3`, 16-entry `PLTE` + 16-byte `tRNS`) with index `0` transparent:**
   - `font.png`: `256×64` (2 rows × 14 cols: `ABCDEFGHIJKLMNOPQRSTUVWXYZ. `).
   - `num_back.png`: `256×128` (2 rows × 5 cols: `0-4` / `5-9`).
   - `num_shorts.png`: `256×128` (2 rows × 5 cols: `0-9`) using the canonical PES 6 16-entry alpha ramp (`indices 0..1` transparent `0`, `indices 2..15` increasing alpha `21..255`) for `shorts.num-pal.<slot_code>`.
   - **Never** save these as 32-bit `RGBA` or 8-bit 256-color PNG: `kserv.dll` (`ApplyDIBTo4Bit` / `ApplyPalFromDIB`) only copies the first **16 palette entries** (`0x40` bytes) and truncates 8-bit pixel indices with `idx & 0x0F`, which scrambles or hides numbers/names in-game.
   - `font.png` / `num_back.png` must be **ONE colour + 16-step alpha ramp** (index 0 transparent, 1..15 same RGB, rising alpha to 255), exactly like every real PECH kit. **No outline of another colour**: in 16 entries it degrades into blobs and the name is unreadable (Brujas de Salamanca / Colchagua, fixed in 0.0.16).
   - Always export via `pes6otpe.kit_builder.export_kit_folder()`, which automatically converts them with `_save_pes6_mono_ramp_png()` and `_save_pes6_shorts_pal_png()`.
3. **Glyph grids (verified against real PECH/Den Patch kits and `kitserver6` source):**
   - `num_back.png` / `num_shorts.png` (`256×128`): **32×64 cells**, `0-4` row 0 and `5-9` row 1, **only `x = 0..160`**. Never spread 5 digits across 256 px — the game samples 32 px cells and the back number disappears or shows the wrong digit.
   - `font.png` (`256×64`): 14 cols × 2 rows (`256/14 ≈ 18.3` × 32), bottom-aligned letters ~21 px tall.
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
