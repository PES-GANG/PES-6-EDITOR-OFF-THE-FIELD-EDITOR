# PES 6 Stealer

Takes squads and kits from **SP Football Life 2026/2027** (based on PES 2021) for **Pro Evolution Soccer 6**: squads go straight into your option file (or into a team package for PES Editor AIo); kits are converted to PES 6 kitserver kits. Faces later.

> *Resumen en español:* PES 6 Stealer copia plantillas de Football Life 2026/2027 (base PES 2021) al option file de PES 6 y convierte sus kits al formato kitserver de PES 6. Lee todo directo de los `.cpk` del juego (FL Mod Studio ya no es necesario). Eliges el equipo de FL y el de PES 6, revisas el plantel y pulsas *Steal squad*; *Steal kits* instala las camisetas; *Export squad* / *Export kits* las guardan para PES Editor AIo. Más adelante, las caras. La documentación técnica en `docs/` está en español.

## Download
Get `PES6.Stealer.<version>.exe` from **[Releases](../../releases)** and double-click it. Nothing to install. Windows may warn that the program is not signed: *More info > Run anyway*.

## What you need
- Football Life's game folder (`D:\SP Football Life 2027`...): squads, kits and emblems are read from its `.cpk` files. It is taken from FL Mod Studio's settings when it is there.
- Your PES 6 option file (`Documents\KONAMI\<patch>\save\folder1\KONAMI-WIN32PES6OPT`).
- The patch's kitserver `GDB` folder (to install kits, and so new players do not inherit faces). It is found by itself when the save folder is inside the game folder; otherwise choose it.
- Optional: the tables unpacked by **FL Mod Studio** (*5. Settings > The game's tables > Unpack the game's tables*, `%APPDATA%\FL26ModStudio\tables27\common\etc\pesdb`) or the `common\etc\pesdb` of a built world, if you want the squads from there instead of the game files.

## Use
1. **Open...** your option file (it is remembered).
2. On the left, choose the league and the Football Life team. The PES 6 team with the same name is selected on the right (choose another one if you want).
3. Check the squad in the middle: the first 11 are the starters, placed for the PES 6 team's formation; the last column says which players are already in your option file.
4. **Steal squad**, then **Save option file**. The first save keeps a copy of the original (`KONAMI-WIN32PES6OPT.bak-<date>`).
5. **Steal kits** shows the FL team's kits next to the PES 6 kits made from them (the first time, press *Get PES Master's mapping...* to convert like PES Master's web converter); **Install for <team>** puts them in `GDB\uni` and points `uni\map.txt` to them (with a backup). The original PNGs can be saved too.
6. **Export kits...** saves the PES 6 kit folders (`pa`, `pb`, `ga`... with `all.png` and `config.txt`); **Export squad...** saves a `.pes6team` package (squad, kits, emblem, faces of the players you already had) for **PES Editor AIo**: *Team > Import team...*. Exports do not change your option file.

## What it does
- Players already in the option file are kept (matched by name, also with the patch's short or different spellings, checking age, shirt number, nationality and position): they keep their **face, hair and boots** and leave their old club. Importing a national team does not take players from their clubs. A kept player whose name in the patch is another one gets the FL name.
- New players get free ids. Their old face/hair/boots/skin lines in the GDB `map.txt` files are commented out (with a backup), so they do not show someone else's face.
- Shirt numbers, positions, foot, side, age, height, weight, nationality, weak foot, form, injury, the 26 abilities and the special abilities are converted from PES 2021 values (approximate).
- Optional: rename the PES 6 club to the FL name.

## Limits
- Squads: from FL's database, and from FL's option file (`EDIT00000000`) when you give its key (*Key...*: a 64-byte key file or the `decrypter21.exe` modified for FL 2027). Players created or edited in the game (not in the database) are not read yet. Kits are not in the option file: they come from the game files and Sider's livecpk folders.
- Kits are converted with PES Master's mapping when you take it (*Steal kits > Get PES Master's mapping...*: it is downloaded from pesmaster.com to your computer, it does not come with the program) or with the Stealer's own mapping (experimental: kitserver 6's "pes6" template, model 33). Numbers and name letters stay the game's. Faces: not yet.

## Run from source
```
pip install -r requirements.txt
python -m pes6stealer
```
Python 3.9 or newer. Checks: `python tools/selftest.py` (no game files needed), `python tools/probe.py <option file> <FL tables> <PES 6 team> <FL team> [out]` (plan, apply, save), `python tools/shot.py ...`, `python tools/shot_kits.py ...` and `python tools/shot_export.py ...` (window screenshots). See `AGENTS.md`.

## Releases
Every push to `main` runs `.github/workflows/release.yml` on Windows: when the version in `pes6stealer/__init__.py` has no release yet, it builds `PES6.Stealer.<version>.exe` with PyInstaller and publishes it with the notes of that version from `CHANGELOG.md`. Each new version adds 0.0.1.

## Credits and licence
- GPL v3. The option file code is a Python port of **PES Editor 6.1.1** (Compulsion) / [PES Editor AIo](https://github.com/javierchileno33/PES-6-Editor--AIo-2027-).
- The layout of FL's player record and competition tables was learned from **FL Mod Studio** (Matozanato and the FL Mod Studio team; free licence, parts MIT) and checked against the data.
- The PES 6 kit layout was learned from **kitserver 6** (Juce and Robbie): its kit masks, mini-kit tables and manual (they do not endorse this program). The PES 2021 side was measured on FL's own kits. PES Master's converter was not used for it. The optional PES Master mapping belongs to the **PES Master** team; the Stealer only reads it from their public converter on the user's computer, at the user's request, and never includes or redistributes it. Each user takes it at run time and must respect PES Master's terms of use.
- FL's option file is decrypted with the algorithm of **pesXdecrypter** (the 4chan Cup, public domain); its layout follows **4ccEditor** (the 4chan Cup). FL's key is not included: the user provides it (it comes with an unofficial modification of the decrypter for FL 2027, after Devil Cold52's tools).
- An AI (Claude, by Anthropic) wrote it together with javierchileno33.
