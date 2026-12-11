# PES 6: OTPE (Off The Pitch Editor)

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/javierchileno33)

**Off The Pitch Editor** for **Pro Evolution Soccer 6 (PC)** — one program for kits, stealing squads/kits from Football Life / PES 2021, and daily real-world squad updates. Built like [EZ MISC. EDITOR](https://github.com/javierchileno33/FL-PES2021-MISC.EDITOR) for Football Life.

Since **0.1.0** this repository also holds:
- **PES 6 Stealer** (`pes6stealer/`, formerly [PES-6-Stealer](https://github.com/javierchileno33/PES-6-Stealer) 0.0.14) → **Stealer** tab.
- **PES 6 Daily Updater** (`daily-updater/`, Rust, formerly [pes6-daily-updater](https://github.com/PES-GANG/pes6-daily-updater) 0.12.0) → **Daily Updater** tab; the release `.exe` carries the engine inside.

## Tabs (v0.1.0)

### Stealer
Squads, starting XI, shirt numbers, abilities, emblems and kits into your `KONAMI-WIN32PES6OPT` and Kitserver `GDB` from:
- **SP Football Life 2027/2026** (game `.cpk`, FL Mod Studio tables, FL `EDIT00000000` with its key),
- **eFootball PES 2021** (Steam `.cpk`, Sider livecpk, `EDIT00000000`),
- a **WEPES** folder (`.ted` + `.png`, no key),
- **new in 0.1.0:** an **FL Mod Studio World Pack / GigaPack `.zip`**, read in place (squads, emblems and Sider kits; nothing to unpack).

One team (**Steal squad**, **Steal kits**, `.pes6team` export for PES Editor AIo) or **a whole league**: **Export whole league...** (kits + `.pes6team`) and, **new in 0.1.0**, **Steal whole league...**: every team goes straight into the option file — to the PES 6 club with its name, or to the clubs you choose (*Fill the rest from* = replace a PES 6 league slot by slot) — with club names and kits. Players already in your file keep their face/hair/boots. Details: [`docs/stealer/`](docs/stealer/README-stealer.md).

### Daily Updater
Runs the PES 6 Daily Updater engine (`PES6DailyEdit.exe`): real squads, transfers, numbers, captains, formations and starting XIs from FotMob / Transfermarkt / Flashscore / AI import, with checksums verified and an automatic backup. From the tab: **Inspect**, **Preview (dry run)**, **Update option file** (clubs filter, last match / usual formation, ids 4784–4999 for ml5000) with live output, or **Open the full Daily Updater window** (club links, AI import, lineup preview). Details: [`daily-updater/README.md`](daily-updater/README.md).

## Kits tab

### Kits Tab — 3D Studio, Blender Sync & Kit Transformer
- **3D Kit Viewport (`Shirt` / `Shorts` / `Socks` / `Full Kit`)**: Interactive PySide6 OpenGL preview with PNG logo drag/resize/rotate, sleeve length selector (`short` / `tight` / `long`), and live back name/number preview.
- **Blender Kit Studio (`Open in Blender`)**: Opens the active garment directly in Blender's `Texture Paint` workspace with a dedicated readable 2D template, non-paintable in-game mannequin, and live reload back into OTPE.
- **AI / Script Kit Creation Guide**: See [`docs/KIT_CREATION_GUIDE.md`](docs/KIT_CREATION_GUIDE.md) for the exact Kitserver 6 format rules (`RGBA` `all.png`, 4-bit indexed `font.png` / `num_back.png` / `num_shorts.png`, `config.txt`) and a copy-paste Python recipe to generate kits automatically in any chat.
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
cd daily-updater; cargo build --release -p pes6-app; cd ..   # Daily Updater engine (Rust)
python run_otpe.py
```
The Daily Updater tab finds the engine in `daily-updater/target/release/`, next to the `.exe`, inside the one-file `.exe`, or at `PES6_DAILY_EXE`. The Stealer alone still runs with `python -m pes6stealer` and the Daily Updater alone with `PES6DailyEdit.exe`.

## Automated tests
```powershell
python tests/selftest.py                 # OTPE + the Stealer / Daily Updater tabs
python tests/selftest_stealer_league.py  # World Pack .zip source + whole-league steal
python tools/selftest_stealer.py         # Stealer (option file, FL tables, kits, WEPES...)
cd daily-updater; cargo test -p pes6-save
```

## Releases
Every push to `main` runs `.github/workflows/release.yml` on Windows: tests, builds `PES6DailyEdit.exe` and `PES6.OTPE.<VERSION>.exe` (with the engine inside) and publishes both. Pull requests run `.github/workflows/test.yml`.

## Credits and licences
- **Stealer** (`pes6stealer/`, `tools/`, `docs/stealer/`): **GPL v3** ([`LICENSE-GPL-3.0.txt`](LICENSE-GPL-3.0.txt)). Python port of PES Editor 6.1.1 (Compulsion) / PES Editor AIo; FL layouts from FL Mod Studio; kit layout from kitserver 6 (Juce and Robbie); PES Master's mapping is downloaded by each user and never redistributed; pesXdecrypter / 4ccEditor (the 4chan Cup). The World Pack `.zip` reader and the whole-league steal are ported from EZ MISC. EDITOR.
- **Daily Updater** (`daily-updater/`): **MIT**, based on [FL Daily Edit](https://github.com/gvoze32/fldailyedit) by **gvoze32**; see [`daily-updater/LICENSE`](daily-updater/LICENSE) and [`THIRD_PARTY_NOTICES.md`](daily-updater/THIRD_PARTY_NOTICES.md). Thanks to Compulsion and PeterC10 for the `KONAMI-WIN32PES6OPT` format.
- Because the program now ships GPL v3 code, the combined `.exe` is distributed under GPL v3.

## Support
If this tool helps your PES 6 modding workflow:

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/javierchileno33)
