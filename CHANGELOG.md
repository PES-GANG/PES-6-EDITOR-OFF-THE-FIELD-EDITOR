# Changelog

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
