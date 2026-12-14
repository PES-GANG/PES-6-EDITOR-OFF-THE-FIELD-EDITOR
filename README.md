# PES 6: MISC. EDITOR (formerly PES 6: OTPE)

All-in-one off-the-pitch & miscellaneous editor for **Pro Evolution Soccer 6**, aligned with [FL-PES2021-MISC.EDITOR](https://github.com/javierchileno33/FL-PES2021-MISC.EDITOR).

> **Note:** The 3D Kit Studio (`Kits` tab) has moved to its dedicated application: **[PES-6-EZ-KITMAKER](https://github.com/PES-GANG/PES-6-EZ-KITMAKER)**.

## Tabs included (`v0.2.0`)

1. **Stealer** — Downgrade squads, stats, formations and kits from SP Football Life 2027, PES 2021, WEPES (`.ted`/`.png`) and FL World Packs (`.zip`) into PES 6 (single team or whole league).
2. **Daily Updater** — Integrated Rust engine (`PES6DailyEdit.exe`) for real-world squad, transfer, lineup and rating updates.
3. **Callnames** — Inspect player callname IDs (`KONAMI-WIN32PES6OPT` offset 48), play CRI ADX audio directly in Python, assign/clear callname IDs, and import custom ADX overrides via Kitserver **`afs2fs`** (never modifies `.afs` archives).
4. **Chants** — Read team chant assignments from `PES6.exe` (`0x7AEE20`, 5 ADX slots per team), preview ADX audio, import or mute slots via **`afs2fs`**, and copy chant assignments between teams with automatic `.bak-<timestamp>` backups.
5. **Adboards** — Browse, preview, export, replace and copy stadium adboards in `Kitserver/GDB/stadiums/<stadium>/adboards` with automatic backups.

## Running from source

```bash
pip install -r requirements.txt
python run_misc_editor.py
```

## Automated tests

```bash
python tests/selftest.py
python tests/selftest_stealer_league.py
python tools/selftest_stealer.py
cd daily-updater && cargo test -p pes6-save
```

## License

GPL-3.0
