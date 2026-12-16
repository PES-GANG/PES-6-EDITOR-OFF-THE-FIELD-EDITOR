# AGENTS.md — Instructions for AI agents working in `PES 6: MISC. EDITOR`

Goal (Javier, 16-dic-2026): this program must stay **as close as possible to [EZ MISC. EDITOR](https://github.com/javierchileno33/FL-PES2021-MISC.EDITOR)** (`flotpe/`) — same tabs, layout, wording and flow — adapted to PES 6 formats. Differences and the phase plan: [Conocimiento-PES6 doc 21](https://github.com/PES-GANG/Conocimiento-PES6/blob/main/modding/conocimiento/21-misc-editor-pes6-vs-fl.md).

## Layout
| Path | What | Licence |
|---|---|---|
| `pes6misc/gui.py` | Main window (top bar, tabs, Save All), like `flotpe/gui.py` | GPL v3 |
| `pes6misc/core/` | `session.py` (`PES6Session`: game folder, `PES6.exe`, Kitserver GDB, option file; settings in `%APPDATA%\PES6MISC`), `adx.py`, `backup.py` | GPL v3 |
| `pes6misc/<tab>/` | `stealer/`, `daily/`, `callnames/`, `chants/`, `adboards/` | GPL v3 |
| `pes6misc/searchable.py` | Every `QComboBox` must go through `make_searchable()` (Javier's rule: type to search) | GPL v3 |
| `pes6stealer/` | PES 6 Stealer engine + its window (embedded in the Stealer tab). Rules: [`docs/stealer/AGENTS-stealer.md`](docs/stealer/AGENTS-stealer.md) | GPL v3 |
| `daily-updater/` | Rust engine `PES6DailyEdit.exe` (`cargo build --release -p pes6-app`) | MIT |

## Rules
- Tabs take the main window, implement `on_session_loaded()` and read `self.main.session`. They change `session.of` in memory and call `session.mark_dirty()`; **only Save All writes** (with a backup). A tab with its own pending file (Chants → `PES6.exe`) exposes `dirty` and `save()`, called by Save All.
- Never write the option file byte-incompatible with PES Editor; never write `.afs` files (use Kitserver `afs2fs`: `kitserver\dat\<file.afs>\unknow_NNNNN.adx`).
- UI text in English. Kits are not here: [PES-6-EZ-KITMAKER](https://github.com/PES-GANG/PES-6-EZ-KITMAKER).
- Versions: program = `VERSION` + `pes6misc/__init__.py` (must match), Stealer = `pes6stealer/__init__.py`, engine = `daily-updater/Cargo.toml`. Add a `CHANGELOG.md` entry: the release notes come from it.

## Tests
```
python tools/selftest.py                # MISC. EDITOR (session, Save All, tabs)
python tools/selftest_stealer_league.py
python tools/selftest_stealer.py        # one Sider check uses '\' paths and fails on Linux
cd daily-updater && cargo test -p pes6-save
```

Knowledge base for everything PES 6: [PES-GANG/Conocimiento-PES6](https://github.com/PES-GANG/Conocimiento-PES6). Upload what you learn there.
