# PES 6: OTPE (Off The Pitch Editor)

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/javierchileno33)

**Off The Pitch Editor** for **Pro Evolution Soccer 6 (PC)** — a rapid off-the-pitch asset creation suite built in Python + PySide6.

## Features (v0.0.12)

### Kits Tab — 3D Studio, Blender Sync & Kit Transformer
- **3D Kit Viewport (`Polera` / `Short` / `Medias` / `Kit Completo`)**: Interactive PySide6 OpenGL preview with PNG logo drag/resize/rotate, sleeve length selector (`short` / `tight` / `long`), and live back name/number preview.
- **Blender Kit Studio (`Abrir en Blender`)**: Opens the active garment directly in Blender's `Texture Paint` workspace with a dedicated readable 2D template, non-paintable in-game mannequin, and live reload back into OTPE.
- **AI / Script Kit Creation Guide**: See [`docs/KIT_CREATION_GUIDE.md`](docs/KIT_CREATION_GUIDE.md) for the exact Kitserver 6 format rules (`RGBA` `all.png`, 8-bit indexed `font.png` / `num_back.png` / `num_shorts.png`, `config.txt`) and a copy-paste Python recipe to generate kits automatically in any chat.
- **Human-Readable Photoshop Template (`2048×1536`)**: Download a clean 6-part silhouette template (**Front Shirt**, **Back Shirt**, **Left Sleeve**, **Right Sleeve**, **Shorts**, **Socks**) plus an optional transparent placement guide layer (**Brand**, **Crest**, **Sponsor**, **Name**, **Number**).
- **Memorized Silhouette Mapping**: Samples strictly inside each garment's memorized `2048×1536` boundaries with zero dark background bleed, zero stretched shoulders, and straight undistorted crest/sponsor scale.
- **Inverse Converter (`all.png → Photoshop`)**: Unfold any existing PES 6 Kitserver `all.png` back into the readable 6-part Photoshop template for easy editing.
- **Multi-Uniform Team Slot Manager**: Manage **Player 1 (`pa`)**, **Player 2 (`pb`)**, **Goalkeeper 1 (`ga`)**, **Goalkeeper 2 (`gb`)**, and add unlimited extra outfield (`pc`, `pd`...) or goalkeeper (`gc`, `gd`...) uniforms.
- **Typography & Back Preview**: Select any installed Windows font to automatically generate Kitserver **`font.png`**, **`num_back.png`**, and **`num_shorts.png`**, configure `config.txt` name/number positions, and add an optional solid back panel box for striped kits.
- **Live PES 6 Preview & Safe Export**: Authentic Kitserver `kserv` mini-kit preview + flat `all.png` preview with optional UV zone guides. Export a single uniform or the entire team folder with automatic `.bak-<timestamp>` backups.

### Roadmap Tabs
- **Faces**: Next phase — Quick Faces creator (`bin` + HD `png` for Kitserver `fserv`).
- **Menus / Music (TBD)**: Future `afs2fs` menu textures and ADX music/chants tools.
- **Other (TBD)**: Future off-the-pitch PES 6 utilities.

---

## Run from source
```powershell
pip install -r requirements.txt
python run_otpe.py
```

## Automated tests
```powershell
python tests/selftest.py
```

## Support
If this tool helps your PES 6 modding workflow:

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/javierchileno33)
