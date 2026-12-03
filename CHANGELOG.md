# Changelog

## 0.0.13 (2026-12-03)
- Fixed in-game `font.png`, `num_back.png`, and `num_shorts.png` (dorsales) rendering in Kitserver 6 (`kserv.dll`):
  - Exported all three files as **4-bit indexed PNG** (`bit_depth=4`, `color_type=3`, 16-entry `PLTE` + 16-byte `tRNS` with index `0` transparent) instead of 255-color 8-bit PNG (which `kserv.dll` truncated with `idx & 0x0F` and 16-entry palette cap).
  - Exported `num_shorts.png` at `256×128` using the canonical PES 6 16-entry alpha ramp (`indices 0..1` transparent, `2..15` alpha `21..255`) required by `ApplyPalFromDIB` (`shorts.num-pal.<slot>`).

## 0.0.6 (2026-12-01)
- Memorized exact garment silhouette boundaries at fixed `2048x1536` template resolution in `kit_transformer.py` so the Kit Transformer samples strictly inside each garment with zero background bleed, zero stretched shoulder bars, and straight undistorted crest/sponsor geometry.
- Updated `ESCUDO` and `MARCA` guide sizes in the transparent guide overlay to true PES 6 in-game proportions.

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
