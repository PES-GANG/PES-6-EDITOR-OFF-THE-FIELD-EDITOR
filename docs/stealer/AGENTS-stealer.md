# AGENTS.md — guide for AI agents and new maintainers

PES 6 Stealer copies squads (later kits and faces) from SP Football Life 2026/2027 (PES 2021 based) into a PES 6 option file. Python 3, PySide6. Written by an AI (Claude) with the maintainer (javierchileno33).

> **Fork first.** This repository is the maintainer's. Do not push, tag, release or rewrite history here; work in a fork and send a pull request. The exception is an agent working for the maintainer, at his request, in his own sessions.

## Layout
| Path | What |
|---|---|
| `pes6stealer/optionfile.py` | PES 6 PC option file: decrypt/encrypt/checksums, player fields, squads, formations, clubs, team names. Port of PES Editor 6.1.1 / PES Editor AIo (`OptionFile`, `Stats`, `Player`, `Squads`, `Formations`, `Clubs`, `TeamNames`). |
| `pes6stealer/pes6data.py` | Constant tables (encryption keys, nationality list). |
| `pes6stealer/gdb.py` | Kitserver GDB `map.txt` read and edit (comment old lines, backup). |
| `pes6stealer/fl.py` | Football Life tables (WESYS + record layouts); squads/names from FL's option file on top. |
| `pes6stealer/fledit.py` | FL's option file (`EDIT00000000`): pesXdecrypter's algorithm (numpy key stream), key search in a key file or decrypter .exe, teams and squads (PES 2021 layout). |
| `pes6stealer/steal.py` | Plan (starting eleven, bench, numbers, matching players by name) and apply (write into the option file). |
| `pes6stealer/cpk.py` | CRI CPK archives (table of contents, reading, CRILAYLA). |
| `pes6stealer/ftex.py` | Fox Engine FTEX textures -> PIL image. |
| `pes6stealer/kits.py` | FL kits: per-team kit configs, file lookup like the game (Sider livecpk, download/*.cpk, Data/*.cpk), PNG export, emblem, conversion to PES 6 kit folders, install into GDB/uni. |
| `pes6stealer/pesmaster.py` | Optional: takes PES Master's PES 6 mapping from their web converter (download or saved script) into the user's settings folder, and converts with it like the web converter. |
| `pes6stealer/kitconv.py` | Own PES 2021 -> PES 6 kit texture converter (all `TEMPLATE` numbers in one dict) and the kserv-like mini-kit preview. |
| `pes6stealer/pes6team.py` | `.pes6team` packages for PES Editor AIo (Team > Import team), built on a copy of the option file. |
| `pes6stealer/gui.py` | The window (and the kits dialog). |
| `tools/` | `selftest.py`, `probe.py`, `shot.py`, `shot_kits.py`, `shot_export.py`, `notes.py`. |
| `docs/` | Knowledge (Spanish). |

## Rules
- **Option file writes must stay byte-compatible with PES Editor**: same field order and masks (`OptionFile.set` writes 16 bits at offset-1/offset). When you change `optionfile.py`, compare a saved file with one saved by PES Editor (see `docs/02-verificacion.md`).
- Never write the option file until the user presses Save; the first save keeps `<file>.bak-<date>`.
- GDB `map.txt`: comment old lines out (`#... # replaced on import <stamp>`), never delete; keep the file's encoding and BOM; backup `map.txt.bak-<stamp>`.
- UI strings in English, short. The maintainer writes in Spanish: answer him in Spanish.
- Every release adds 0.0.1 to `__version__` in `pes6stealer/__init__.py` and gets a `CHANGELOG.md` section; pushing to `main` builds and publishes it.
- No game files (option files, FL tables, textures) in the repository. No keys (FL's option file key) and no PES Master data either: users give them at run time.

## Several agents at once (maintainer's sessions)
The maintainer works with more than one agent in parallel (chat sessions, other tools), all pushing to `main`. So:
1. **Start from the latest GitHub version.** Before reading or changing code, and again when a chat is resumed after a pause, fetch `main` and rebase on it (a shallow clone: `git fetch --depth=50 origin main && git rebase origin/main`; a fresh session: clone it). Answer and work on that version, never on an old local copy. Read the new `CHANGELOG.md` sections: another agent may already have done part of the request.
2. **Version:** take `__version__` (`pes6stealer/__init__.py`) *after* fetching and add 0.0.1. If someone pushed meanwhile, rebase again and renumber: yours = theirs + 0.0.1, your `CHANGELOG.md` section on top (it merges with `merge=union`, see `.gitattributes`; check the result).
3. **Push right after each delivery** (small commits; `push.negotiate=true` from a shallow clone), so the other agents see it. Fetch and rebase just before pushing.
4. On the maintainer's PC, GitHub (Desktop or git) only needs *Fetch / Pull origin* to get these changes; agents push from their own clone.

## Open items
1. **Kit converter accuracy** (`kitconv.TEMPLATE`): the PES 6 side follows kitserver 6's "pes6" template (masks, kserv mini-kit tables, the manual's sample kit `docs/kit_badge.jpg`); the PES 2021 side was measured on a few FL kits. Not yet checked in the game: front/back split, the exact shirt top line, shorts legs and sock direction. Calibrate with real PES 6 kits of the patch (`GDB/uni/<team>/pa/all.png`). Other templates (models with the sleeve badge: socks 389-453) and numbers/name fonts (`_back`, `_chest`, `_leg` = shorts numbers, `_name`) are not converted. PES Master's mapping (`pesmaster.py`) is taken by each user at run time into `%APPDATA%\PES6Stealer\pesmaster`: never commit it (UV table, overlay, finish) to the repository.
2. **A whole league at once.**
3. **Faces** (FL has PES 2021 3D faces; PES 6 needs its own `.bin` faces).
4. FL's option file: squads, numbers and team names are read; edited/created players (player section, 312-byte PES 2021 player entries: layout in 4ccEditor `fill_player_entry20`) are not yet. It has no kits.
5. CRILAYLA decompression follows the reference algorithm but was not tested on real data (FL's `.cpk` files are not compressed).
6. Plain-colour FL kits (96-byte config, no texture) are skipped.
