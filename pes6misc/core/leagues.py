"""Club leagues of PES 6, read from the Team-Position table of PES6.exe (Conocimiento-PES6 doc 07).

Table A at file offset 0x95BEF0: 57 u32, pairs (first team id, last team id); pairs 8..15 are the club
leagues (Premier League, Ligue 1, Serie A, Eredivisie, Primera Division, League A, League B, League C in
Konami's naming; patches rename them). Team ids 64..203 are clubs = option file list index id - 64.
0xFFFFFFFF = league disabled.
"""

from __future__ import annotations

import struct
from pathlib import Path

TABLE_A = 0x95BEF0
TABLE_A_COUNT = 57
CLUB_PAIRS = range(8, 16)
EXE_LEAGUE_NAMES = ("Premier League", "Ligue 1", "Serie A", "Eredivisie", "Primera Division",
                    "League A", "League B", "League C")


def read_club_leagues(exe_path: str | Path | None) -> list[tuple[str, list[int]]]:
    """[(label, [option file list index...])] for every enabled club league; [] when unreadable."""
    if not exe_path:
        return []
    try:
        with open(exe_path, "rb") as fh:
            fh.seek(TABLE_A)
            raw = fh.read(TABLE_A_COUNT * 4)
    except OSError:
        return []
    if len(raw) < TABLE_A_COUNT * 4:
        return []
    vals = struct.unpack(f"<{TABLE_A_COUNT}I", raw)
    out = []
    for k, pair in enumerate(CLUB_PAIRS):
        first, last = vals[2 * pair], vals[2 * pair + 1]
        if first == 0xFFFFFFFF or last == 0xFFFFFFFF or not (64 <= first <= last <= 203):
            continue
        out.append((f"{EXE_LEAGUE_NAMES[k]} slot ({first}-{last})", [i - 64 for i in range(first, last + 1)]))
    return out


def league_of(leagues: list[tuple[str, list[int]]], li: int) -> list[int]:
    """Clubs of the league that holds club `li` ([li] alone when it has none)."""
    for _label, lis in leagues:
        if li in lis:
            return list(lis)
    return [li]
