# PES 6: MISC. EDITOR (formerly PES 6: OTPE) for Pro Evolution Soccer 6

Stealer + Daily Updater + Callnames + Chants + Adboards for **Pro Evolution Soccer 6** (PC, `KONAMI-WIN32PES6OPT` + Kitserver 6). It follows the layout and flow of **[EZ MISC. EDITOR](https://github.com/javierchileno33/FL-PES2021-MISC.EDITOR)** for SP Football Life 2027 / PES 2021.

Kits are not here: use **[PES 6 EZ KITMAKER](https://github.com/PES-GANG/PES-6-EZ-KITMAKER)**.

## How it works
- At the top choose the **game folder** (the one with `PES6.exe` and `Kitserver\GDB`) and the **option file** (`KONAMI-WIN32PES6OPT`), or press **Detect**. Both are remembered (`%APPDATA%\PES6MISC\settings.json`) and loaded when the program opens.
- Every tab works on that same option file. Nothing is written until you press **Save All**, which backs up first (`%APPDATA%\PES6MISC\backups`, and `PES6.exe.bak-<date>` next to `PES6.exe` for chants).
- Every selector can be typed into to search.

## Features
- **Stealer**: import squads, starting XI, shirt numbers, emblems and kits from SP Football Life 2027, eFootball PES 2021, a WEPES Option File folder (`.ted` + `.png`) or an FL World Pack (`.zip`) into PES 6 — single team or whole league.
- **Daily Updater**: real squads, transfers, numbers, captains, formations and starting XIs from FotMob / Transfermarkt / Flashscore / AI import, with the Rust engine `PES6DailyEdit.exe` (inside the release `.exe`): pick clubs by league, preview their live squad on a tactical pitch with **Auto** / **Manual** (FotMob link), then apply one club or **batch update** the ticked ones. The option file is reloaded when it finishes.
- **Callnames**: see which commentary entry each player uses (option file offset 48) and whether it has audio, play it (CRI ADX), assign or clear it, and import your own `.adx` through Kitserver `afs2fs` (the `.afs` files are never touched).
- **Chants**: see the 5 chants of every team (`PES6.exe` table at `0x7AEE20`), play them, import or mute a slot through `afs2fs`, and give a team the chants of another.
- **Adboards**: browse, preview, export, replace and copy the stadium adboards in `Kitserver\GDB\stadiums`.

## Run from source
```powershell
pip install -r requirements.txt
python run_misc_editor.py
```

## Self-tests
```powershell
python tools/selftest.py
python tools/selftest_stealer_league.py
python tools/selftest_stealer.py
cd daily-updater; cargo test -p pes6-save
```

## Credits
- Built on the PES 6 knowledge base [Conocimiento-PES6](https://github.com/PES-GANG/Conocimiento-PES6).
- Layout and flow from [EZ MISC. EDITOR](https://github.com/javierchileno33/FL-PES2021-MISC.EDITOR).

## License
GPL-3.0 (the Daily Updater engine in `daily-updater/` is MIT).
