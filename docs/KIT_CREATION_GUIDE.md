# Automatic Kit Creation Guide for PES 6 (`PES 6: OTPE`)

This guide lets **any assistant/chat or script** generate complete **Pro Evolution Soccer 6 (Kitserver 6 / `kserv`)** kits without in-game graphical glitches, using the `pes6otpe` engine.

---

## 1. Critical Kitserver 6 Rules (Mandatory)

If these rules are not met, PES 6 shows **graphical glitches** even when the kit looks fine in the editor:

1. **`all.png` must be 32-bit `RGBA` (`1024×1024` HD or `512×256`):**
   - **Never** save `all.png` as 24-bit `RGB` without an alpha channel. Without alpha, `kserv` draws it **completely black** on the Uniform Select screen.
2. **`font.png`, `num_back.png` and `num_shorts.png` must be 4-bit indexed PNG (`bit_depth=4`, `color_type=3`, 16-colour `PLTE` palette + 16-byte `tRNS`, index `0` transparent):**
   - `font.png`: `256×64`, 2 rows (`A-N` / `O-Z .`), letters in fixed proportional slots (see rule 3).
   - `num_back.png`: `256×128`, grid of **2 rows × 5 columns** (`01234` top, `56789` bottom).
   - `num_shorts.png`: `256×128`, same `0-9` grid with the canonical alpha ramp across the 16 indices (`0..1` transparent, `2..15` alpha `21..255`) for `shorts.num-pal.<slot>`.
   - **Never** save them as 32-bit `RGBA` or as 8-bit 255-colour PNG: `kserv.dll` (`ApplyDIBTo4Bit` / `ApplyPalFromDIB`) only copies the first **16 palette entries** (`0x40` bytes) and truncates 8-bit indices with `idx & 0x0F`, which corrupts or hides the names/numbers in-game.
   - `pes6otpe.kit_builder.export_kit_folder()` already applies `_save_pes6_mono_ramp_png()` (font/num_back) and `_save_pes6_shorts_pal_png()` automatically.
3. **Glyph layouts (verified against real PECH and Den Patch kits and the `kitserver6` source):**
   - `num_back.png` / `num_shorts.png`: **32×64** cells; `0-4` in the top row and `5-9` in the bottom row, **only in `x = 0..160`** (the right part stays empty). If the 5 digits are spread across the full 256 px, the game reads empty cells and the number disappears or shows the wrong digit.
   - `font.png`: **not a grid of 14 equal columns.** The game cuts every letter from FIXED proportional ranges (identical in every real PECH kit): A 2-19, B 24-37, C 42-57, D 62-77, E 81-93, F 97-109, G 114-129, H 133-147, I 152-157, J 162-173, K 178-192, L 196-209, M 212-231, N 236-252 / O 2-19, P 23-37, Q 42-59, R 63-79, S 83-97, T 102-117, U 122-135, V 140-157, W 160-181, X 185-201, Y 205-221, Z 226-241, . 246-250 (x inclusive; row 0 = y 0..31, row 1 = y 32..63). Each letter must fill its range and there must be no ink between ranges; otherwise the game shows half a letter + half of the next one ("R" reads as "I:", names with stripes in the shirt colour). `render_font_png()` uses `FONT_GLYPH_SLOTS`.
   - Glyphs must fill their cell and contrast with the shirt colour (a white number on a white shirt "does not exist").
   - **`font.png` and `num_back.png` = ONE colour + 16-step alpha ramp** (index `0` transparent, `1..15` the same RGB with alpha rising to `255`). **Every** real PECH kit checked is like this (Vélez, River, Independiente, Unión, Platense…). **Never** an outline in another colour: with only 16 entries the outline and edges mix into stray shades and the name turns into unreadable blotches (Brujas de Salamanca case: white with a dark green outline; Colchagua: black with a white outline).
   - All letters share the same cap height (a `J` or `Q` with a descender must not stick out).
   - `kserv` has **no `font` key**: it loads `font.png` by fixed name. `shirt.number.location` is the **front** number: **`off` for clubs** (every real PECH club kit); `center|topright` only for national teams.
4. **`config.txt` encoded as `windows-1252` with `\r\n` line endings:**
   - Must include:
     ```ini
     description = "Uniform Name"
     model = 33
     collar = yes
     name.location = top
     name.shape = type1
     shirt.number.location = off      # FRONT number: off for clubs; center|topright only for national teams
     shorts.number.location = left
     radar.color = FFFFFF
     shorts.color = FFFFFF
     numbers = "num_back.png"
     shorts.num-pal.pa = "num_shorts.png"
     ```

---

## 2. PES 6 UV Coordinate Map (`512×256` normalized)

- **Shirt body:** `v = 0..90`, `u = 0..512` (front centred at `u = 157.5`, back centred at `u = 413.5`)
- **Shorts:** `v = 90..160`, `u = 0..456` (right leg `0..228`, left leg `228..456`)
- **Sleeves:** `v = 160..256`, `u = 0..195` (left) and `u = 195..389` (right); cuff at `v = 160`, shoulder at `v = 252`
- **Socks:** `v = 160..256`, `u = 389..512` (top at `u = 512`, foot at `u = 389`)

---

## 3. How to Generate a Kit Automatically in Python (Readable Template → PES 6)

The cleanest, distortion-free way to build a kit from a photo or design is to draw on the readable `2048×1536` template (`SHEET_BOXES`) and transform it with `transform_sheet_to_pes6` + `export_kit_folder`:

```python
from pathlib import Path
from PIL import Image, ImageDraw
from pes6otpe.kit_builder import QuickKitParams, export_kit_folder
from pes6otpe.kit_transformer import (
    SHEET_BOXES,
    generate_photoshop_template,
    transform_sheet_to_pes6,
)

# 1. Create the 2048x1536 base sheet
sheet = generate_photoshop_template(with_subtle_guides=False)
draw = ImageDraw.Draw(sheet)

# 2. Paint each garment inside its box in SHEET_BOXES:
#    "front", "back", "sleeve_l", "sleeve_r", "shorts", "socks"
primary = (255, 255, 255)
accent = (20, 40, 140)
for key in ("front", "back", "sleeve_l", "sleeve_r"):
    draw.rectangle(SHEET_BOXES[key], fill=primary)
for key in ("shorts", "socks"):
    draw.rectangle(SHEET_BOXES[key], fill=accent)

# (Paste RGBA crests, brands and sponsors here with sheet.paste(..., mask=...))

# 3. Transform to all.png (1024x1024) and export a folder ready for Kitserver 6
all_png, _ = transform_sheet_to_pes6(sheet, out_w=1024, out_h=1024, seam_blend=8.0)

params = QuickKitParams(
    slot_code="pa",
    slot_label="My Team (Home)",
    description="My Team (pa)",
    base_color=primary,
    shorts_color=accent,
    socks_color=accent,
    font_fill_color=accent,
    font_outline_width=0,  # no outline: PES 6 uses 1 colour + alpha
    generate_font_files=True,
    collar=True,
    model=33,
    name_location="top",
    name_shape="type1",
    shirt_number_location="off",  # clubs: no front number
    shorts_number_location="left",
)

export_kit_folder(Path("output/pa"), all_png, params)
```

`export_kit_folder()` automatically produces:
- `all.png` (`RGBA 1024×1024`)
- `config.txt` (`windows-1252`)
- `font.png` (`P` 4-bit `256×64`, 1 colour + 16-step alpha ramp)
- `num_back.png` (`P` 4-bit `256×128`, 1 colour + 16-step alpha ramp)
- `num_shorts.png` (`P` 4-bit `256×128`, 16 colours + `tRNS` alpha ramp)
