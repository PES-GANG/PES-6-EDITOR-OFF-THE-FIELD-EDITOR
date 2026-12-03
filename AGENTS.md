# AGENTS.md — Instructions for AI Agents Working in `PES 6: OTPE`

When creating or modifying **PES 6 Kitserver 6 kits** in this repository, **always** follow these verified rules so kits render cleanly in-game (both in the Uniform Select menu and on the pitch):

## Mandatory Kitserver 6 (`kserv`) File Rules
1. **`all.png` (`1024×1024` or `512×256`) MUST be 32-bit `RGBA`:**
   - Never save `all.png` as 24-bit `RGB` without an alpha channel, or `kserv` will render the kit **solid black** in the Uniform Select mini-kit.
2. **`font.png`, `num_back.png`, and `num_shorts.png` MUST be 8-bit indexed PNG (`mode="P"`) with `transparency=0` (`tRNS`):**
   - `font.png`: `256×64` (2 rows × 14 cols: `ABCDEFGHIJKLMNOPQRSTUVWXYZ. `).
   - `num_back.png`: `256×128` (2 rows × 5 cols: `0-4` / `5-9`).
   - `num_shorts.png`: `128×64` or `256×128` (2 rows × 5 cols: `0-9`).
   - Never save these as 32-bit `RGBA`: `kserv` renders RGBA font/number files as **solid black squares** on the back and chest.
   - Always export via `pes6otpe.kit_builder.export_kit_folder()`, which automatically converts them with `_save_pes6_indexed_png()`.
3. **`config.txt` MUST be `windows-1252` with `\r\n` line endings** and include:
   - `numbers = "num_back.png"`
   - `font = "font.png"`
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
