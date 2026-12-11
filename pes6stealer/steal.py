"""Squad of a Football Life team -> a PES 6 team of the option file.

- The starting eleven is chosen for the PES 6 team's own formation (best player for each place).
- Players already in the option file are kept (matched by name and other checks): they keep their
  id, face, hair, boots and national team; if they were at another club they leave it.
- New players get free ids (the team's own leavers first, then unused ids, then free agents) and
  their old face/hair/boots/skin lines in the GDB map.txt files are commented out.
- Abilities, positions, foot, age, height, nationality... are converted from PES 2021 values.
"""

import math
import re
import time
import unicodedata
import weakref

from . import fl
from . import optionfile as O

JWS = " \t\n\x0b\x0c\r"  # Java's \s


def jtrim(s):
    """Java String.trim (drops chars <= ' ')."""
    i, j = 0, len(s)
    while i < j and s[i] <= " ":
        i += 1
    while j > i and s[j - 1] <= " ":
        j -= 1
    return s[i:j]


def jsplit(pattern, s):
    """Java String.split (trailing empty strings removed)."""
    parts = re.split(pattern, s)
    if len(parts) == 1:
        return parts
    while parts and parts[-1] == "":
        parts.pop()
    return parts


def words(s):
    return jsplit(r"[ \t\n\x0b\x0c\r]+", jtrim(s))


def jround(x):
    return int(math.floor(x + 0.5))


def avg(*v):
    return jround(sum(v) / float(len(v)))


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def _strip_marks(s):
    d = unicodedata.normalize("NFD", s)
    return "".join(c for c in d if not unicodedata.category(c).startswith("M"))


def norm(s):
    if s is None:
        return ""
    return re.sub(r"[^a-z]", "", _strip_marks(s).lower())


def ascii_(s):
    d = _strip_marks(s or "")
    for a, b in (("ß", "ss"), ("Ø", "O"), ("ø", "o"), ("Ł", "L"), ("ł", "l"), ("Đ", "D"), ("đ", "d"),
                 ("Æ", "AE"), ("æ", "ae")):
        d = d.replace(a, b)
    return re.sub(r"[^\x20-\x7e]", "", d)


def lev(a, b):
    prev = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        cur = [i] + [0] * len(b)
        for j in range(1, len(b) + 1):
            c = 0 if a[i - 1] == b[j - 1] else 1
            cur[j] = min(cur[j - 1] + 1, prev[j] + 1, prev[j - 1] + c)
        prev = cur
    return prev[len(b)]


# ---------------------------------------------------------------- plan

class Entry:
    __slots__ = ("p", "number", "match_id", "match_name", "rename", "new_id", "slot")

    def __init__(self, p, slot):
        self.p, self.slot = p, slot
        self.number = 0
        self.match_id = -1
        self.match_name = ""
        self.rename = False
        self.new_id = -1


class Alloc:
    def __init__(self):
        self.ids = []
        self.reused = self.unused = self.free_agents = self.missing = 0

    def describe(self):
        s = "%d replace current players of the slot" % self.reused
        if self.unused > 0:
            s += ", %d use free IDs" % self.unused
        if self.free_agents > 0:
            s += ", %d replace players without a team" % self.free_agents
        if self.missing > 0:
            s += ", %d without a free ID (not imported)" % self.missing
        return s


class Plan:
    def __init__(self):
        self.li = self.squad = self.form = self.size = 0
        self.team = None
        self.entries = []
        self.left = []
        self.alloc = None
        self.keep = self.stats = self.rename = False


def fl_pos_of_place(code):
    """PES 6 formation place code -> FL position index (fl.POS)."""
    if code == 0:
        return 0
    if 1 <= code <= 7:
        return 1
    if code in (8, 15):
        return 2
    if code in (9, 16):
        return 3
    if 10 <= code <= 14:
        return 4
    if 17 <= code <= 21:
        return 5
    if code == 22:
        return 6
    if code == 23:
        return 7
    if 24 <= code <= 28:
        return 8
    if code == 29:
        return 9
    if code == 30:
        return 10
    if 31 <= code <= 35:
        return 11
    return 12


def cost(p, pos):
    r = p.pos_rating[pos]
    pen = 0 if r >= 2 else 6 if r == 1 else 30
    if pos == 0 and r == 0:
        pen = 200
    if pos != 0 and p.reg_pos == 0:
        pen = 200
    return 100 - p.overall() + pen


def plan(of, li, db, team, keep=True):
    pl = Plan()
    pl.li, pl.team, pl.keep = li, team, keep
    pl.squad, pl.form, pl.size = O.squad_index(li), O.form_index(li), O.squad_size(li)

    allp, num = [], {}
    for order, shirt, pid in team.squad:
        p = db.players.get(pid)
        if p is not None:
            allp.append(p)
            num[p.id] = shirt + 1
    want = [fl_pos_of_place(of.form_pos(pl.form, 0, k)) for k in range(11)]
    n = len(allp)
    rows = min(11, n)
    pick = [-1] * 11
    if rows > 0:
        c = [[cost(allp[j], want[k]) for j in range(n)] for k in range(rows)]
        a = hungarian(c)
        for k in range(rows):
            pick[k] = a[k]
    used = set()
    order = []
    for k in range(rows):
        order.append(allp[pick[k]])
        used.add(pick[k])
    bench = [allp[j] for j in range(n) if j not in used]
    bench.sort(key=lambda p: -p.overall())  # stable, like Collections.sort
    for j in range(len(bench)):
        if bench[j].reg_pos == 0:
            bench.insert(0, bench.pop(j))
            break
    if rows + len(bench) > pl.size:
        gks = sum(1 for p in order if p.reg_pos == 0)
        extra = []
        j = 0
        while j < len(bench):
            if bench[j].reg_pos == 0:
                gks += 1
                if gks > 3:
                    extra.append(bench.pop(j))
                    continue
            j += 1
        bench.extend(extra)
    for p in bench:
        if len(order) < pl.size:
            order.append(p)
        else:
            pl.left.append(p)
    taken = set()
    for k, p in enumerate(order):
        e = Entry(p, k)
        w = num[p.id]
        if w < 1 or w > 99 or w in taken:
            w = 0
        e.number = w
        if w > 0:
            taken.add(w)
        pl.entries.append(e)
    for e in pl.entries:
        if e.number == 0:
            for w in range(1, 100):
                if w not in taken:
                    e.number = w
                    taken.add(w)
                    break
    if keep:
        match(of, pl, db)
    needed = sum(1 for e in pl.entries if e.match_id < 0)
    pl.alloc = allocate(of, pl, needed)
    k = 0
    for e in pl.entries:
        if e.match_id < 0 and k < len(pl.alloc.ids):
            e.new_id = pl.alloc.ids[k]
            k += 1
    return pl


def _avg(of, pid):
    v = [of.get(pid, st) for st in O.ABILITY99]
    return sum(v) // len(v)


def duplicates(of, used):
    """Free agents (< 4414, in no squad) that copy a squad player: same name and nationality,
    age within 3 years. Replacing them loses nothing."""
    by_name = {}
    for pid in used:
        k = norm(of.player_name(pid))
        if len(k) >= 3:
            by_name.setdefault(k, []).append(pid)
    dup = set()
    for pid in range(1, O.FIRST_ML):
        if pid in used:
            continue
        cands = by_name.get(norm(of.player_name(pid)))
        if not cands:
            continue
        nat, age = of.get(pid, O.nationality), of.get(pid, O.age)
        if any(of.get(o, O.nationality) == nat and abs(of.get(o, O.age) - age) <= 3 for o in cands):
            dup.add(pid)
    return dup


def safe_free_ids(of, skip, needed):
    """Ids < 4414 in no squad: empty slots, duplicates, then the weakest free agents."""
    if needed <= 0:
        return []
    used = of.referenced(-1)
    dup = duplicates(of, used)
    empty, dups, rest = [], [], []
    for pid in range(O.FIRST_ML - 1, 0, -1):
        if pid in used or pid in skip:
            continue
        if of.player_name(pid).startswith("<"):
            empty.append(pid)
        elif pid in dup:
            dups.append(pid)
        else:
            rest.append(pid)
    dups.sort(key=lambda p: _avg(of, p))
    rest.sort(key=lambda p: _avg(of, p))
    return (empty + dups + rest)[:needed]


def allocate(of, pl, needed):
    al = Alloc()
    kept = {e.match_id for e in pl.entries if e.match_id >= 0}
    elsewhere = of.referenced(pl.squad)
    taken = set(kept)
    own_list = of.squad_ids(pl.squad)[:pl.size]
    own = set(own_list)
    for pid in own_list:
        if len(al.ids) >= needed:
            break
        if O.valid_id(pid) and pid < O.FIRST_UNUSED and pid not in elsewhere and pid not in taken:
            taken.add(pid)
            al.ids.append(pid)
            al.reused += 1
    # Free ids below 4414 first: in Master League, players in PES 6's unused ids
    # (4784-4999) lose their stats, so those are only a last resort. Among them: empty
    # slots, then duplicate free agents (copies of a player already in a squad), then the
    # weakest free agents (same order as PES Editor AIo).
    skip = elsewhere | own | taken
    for pid in safe_free_ids(of, skip, needed - len(al.ids)):
        taken.add(pid)
        al.ids.append(pid)
        al.free_agents += 1
    pid = O.FIRST_UNUSED
    while pid < O.TOTAL and len(al.ids) < needed:
        if pid not in elsewhere and pid not in own and pid not in taken:
            taken.add(pid)
            al.ids.append(pid)
            al.unused += 1
        pid += 1
    al.missing = needed - len(al.ids)
    return al


# ---------------------------------------------------------------- names

def keys(p):
    k = []

    def add(s):
        if len(s) >= 3 and s not in k:
            k.append(s)

    full = p.name()
    add(norm(full))
    add(norm(p.names[3]))
    w = words(full)
    if len(w) >= 2:
        last = w[-1]
        add(norm(w[0][:1] + last))
        add(norm(w[0] + last))
        if len(w) >= 3:
            add(norm(w[0][:1] + w[-2] + last))
            add(norm(w[0] + w[-2]))
    if len(w) >= 2:
        add(norm(w[-1]))
    return k


def line(reg):
    """0 goalkeeper, 1 defender, 2 midfielder, 3 forward (PES 6 registered position)."""
    return 0 if reg == 0 else 1 if reg <= 4 or reg == 6 else 2 if reg <= 9 else 3


_INDEX = None  # (weakref to the option file, revision, names, surnames, names list, clubbed ids)


def _name_index(of):
    """Name indexes of every player and club membership, cached per option file revision."""
    global _INDEX
    rev = getattr(of, "revision", None)
    if _INDEX is not None:
        ref, cached_rev = _INDEX[0], _INDEX[1]
        if ref() is of and cached_rev == rev:
            return _INDEX[2:]
    by_name, by_surname = {}, {}

    def put(m, key, pid):
        if len(key) >= 3:
            m.setdefault(key, []).append(pid)

    ids = list(range(1, O.TOTAL)) + list(range(O.FIRST_EDIT, O.FIRST_EDIT + O.TOTAL_EDIT))
    names = {}
    for pid in ids:
        n = of.player_name(pid)
        names[pid] = n
        if n.startswith("<"):
            continue
        put(by_name, norm(n), pid)
        w = words(n)
        put(by_surname, norm(w[-1]), pid)
    clubbed = set()
    for s in range(73, 73 + O.CLUBS):
        for pid in of.squad_ids(s):
            if pid != 0:
                clubbed.add(pid)
    try:
        ref = weakref.ref(of)
    except TypeError:
        ref = lambda: of      # objects without weak references just never reuse the cache
    _INDEX = (ref, rev, by_name, by_surname, names, clubbed)
    return by_name, by_surname, names, clubbed


def match(of, pl, db):
    by_name, by_surname, names, clubbed = _name_index(of)
    own_list = of.squad_ids(pl.squad)[:pl.size]
    mine = set(pid for pid in own_list if pid != 0)
    given = set()

    def page(pid):
        return of.get(pid, O.age) + 15

    for e in pl.entries:
        best, best_score = -1, -1
        nw = words(e.p.name())
        surname_key = norm(nw[-1]) if len(nw) >= 2 else ""
        strong = {norm(e.p.name()), norm(e.p.names[3])}
        for key in keys(e.p):
            for pid in by_name.get(key, ()):
                if pid in given:
                    continue
                age = page(pid)
                own = pid in mine
                if own and key not in strong and key == surname_key and abs(age - e.p.age) > 4:
                    continue
                if not own:
                    full = key in strong and abs(age - e.p.age) <= 2
                    short = (abs(age - e.p.age) <= 1
                             and of.get(pid, O.nationality) == pes_nation(db, e.p.nation)
                             and line(REG[min(e.p.reg_pos, 12)]) == line(of.get(pid, O.reg_pos)))
                    if not full and not short:
                        continue
                sc = (30 if own else 20 if pid in clubbed else 10) - min(9, abs(age - e.p.age))
                if sc > best_score:
                    best, best_score = pid, sc
        if best < 0:
            w = words(e.p.name())
            c = by_surname.get(norm(w[-1]))
            if c is None:
                c = by_name.get(norm(e.p.shirt()))
            if c is not None:
                found, count = -1, 0
                initial = norm(w[0])[:1]
                for pid in c:
                    if pid not in mine or pid in given:
                        continue
                    ow = jsplit(r"[ \t\n\x0b\x0c\r.]+", jtrim(names[pid]))
                    same_first = len(ow) == 1 or norm(ow[0]).startswith(initial)
                    if same_first and abs(page(pid) - e.p.age) <= 4:
                        found = pid
                        count += 1
                if count == 1:
                    best = found
        if best >= 0:
            e.match_id = best
            e.match_name = names[best]
            given.add(best)
    # last pass, own squad only
    nums = of.data[of.num_adr(pl.squad):of.num_adr(pl.squad) + pl.size]
    own_number = {}
    for k, pid in enumerate(own_list):
        if pid != 0:
            own_number[pid] = nums[k] + 1
    for e in pl.entries:
        if e.match_id >= 0:
            continue
        w = words(e.p.name())
        sur, sh = norm(w[-1]), norm(e.p.shirt())
        sur2 = norm(w[-2] + w[-1]) if len(w) >= 3 else sur
        ini = norm(w[0])[:1]
        found, count = -1, 0
        for pid in mine:
            if pid in given or pid <= 0:
                continue
            age = page(pid)
            ogk = of.get(pid, O.reg_pos) == 0
            if ogk != (e.p.reg_pos == 0):
                continue
            age_ok = abs(age - e.p.age) <= 4
            osh = norm(of.shirt_name(pid))
            ow = jsplit(r"[ \t\n\x0b\x0c\r.]+", jtrim(names[pid]))
            osur, oall = norm(ow[-1]), norm(names[pid])
            shirt_ok = len(sh) >= 4 and len(osh) >= 4 and lev(sh, osh) <= 2
            sur_ok = ((len(sur) >= 4 and len(osur) >= 4 and lev(sur, osur) <= 1)
                      or (len(sur2) >= 5 and (sur2 == oall or sur2 == osh)))
            ini_ok = len(ow) == 1 or norm(ow[0]).startswith(ini) or sur2 == oall
            on = own_number.get(pid)
            num_ok = on is not None and on == e.number
            twin = (num_ok and abs(age - e.p.age) <= 1
                    and abs(of.get(pid, O.height) + 148 - e.p.height) <= 3
                    and of.get(pid, O.foot) == e.p.foot
                    and of.get(pid, O.nationality) == pes_nation(db, e.p.nation)
                    and line(REG[min(e.p.reg_pos, 12)]) == line(of.get(pid, O.reg_pos)))
            if (age_ok and (shirt_ok or (sur_ok and ini_ok) or twin)) or (sur_ok and num_ok):
                found = pid
                count += 1
        if count == 1:
            e.match_id = found
            e.match_name = names[found]
            given.add(found)
    for e in pl.entries:
        if e.match_id >= 0:
            sur = norm(words(e.p.name())[-1])
            have = norm(e.match_name) + norm(of.shirt_name(e.match_id))
            e.rename = len(sur) >= 3 and sur not in have and lev(sur, norm(e.match_name)) > 2


def pes_name(p):
    """PES 6 name: at most 15 characters."""
    n = jtrim(p.name())
    if len(n) <= 15:
        return n
    w = jsplit(r"[ \t\n\x0b\x0c\r]+", n)
    if len(w) >= 2:
        s = w[0][0] + ". " + w[-1]
        if len(s) <= 15:
            return s
        if len(w[-1]) <= 15:
            return w[-1]
    return jtrim(n[:15])


def pes_shirt(p):
    """PES 6 shirt name: A-Z . space _, at most 15."""
    s = jtrim(re.sub(r"[^A-Z. _]", "", ascii_(p.shirt()).upper()))
    if len(s) == 0:
        w = jsplit(r"[ \t\n\x0b\x0c\r]+", ascii_(p.name()).upper())
        s = re.sub(r"[^A-Z. _]", "", w[-1])
    if len(s) > 15:
        s = jtrim(s[:15])
    return s


# ---------------------------------------------------------------- nationality

NATION_ALIAS = (("republicofkorea", "southkorea"), ("korearepublic", "southkorea"), ("koreadpr", "northkorea"),
                ("usa", "unitedstates"), ("caboverde", "capeverde"), ("congodr", "drcongo"),
                ("northmacedonia", "macedonia"), ("czechia", "czechrepublic"),
                ("curacao", "netherlandsantilles"), ("eswatini", "swaziland"), ("turkiye", "turkey"),
                ("irelandrepublic", "ireland"), ("republicofireland", "ireland"), ("ivorycoast", "cotedivoire"),
                ("bosniaherzegovina", "bosniaandherzegovina"))

def pes_nation(db, fl_id):
    """PES 6 nationality index of an FL country, cached on the database itself."""
    cache = getattr(db, "_nation_cache", None)
    if cache is None:
        try:
            cache = db._nation_cache = {}
        except (AttributeError, TypeError):
            return _pes_nation(db, fl_id)
    if fl_id not in cache:
        cache[fl_id] = _pes_nation(db, fl_id)
    return cache[fl_id]


def _pes_nation(db, fl_id):
    names = db.countries.get(fl_id)
    if names is None:
        return O.NATION_FREE
    idx = {}
    for i, n in enumerate(O.NATION):
        idx[norm(n)] = i
    for slot in (2, 0, 1, 3, 4, 6, 7):
        if slot >= len(names):
            continue
        k = norm(names[slot])
        if k in idx:
            return idx[k]
        for a, b in NATION_ALIAS:
            if a == k and b in idx:
                return idx[b]
    k = norm(names[2])
    if k in ("serbia", "montenegro") and "serbiaandmontenegro" in idx:
        return idx["serbiaandmontenegro"]
    return O.NATION_FREE


# ---------------------------------------------------------------- stats

def abilities(p):
    """PES 6 abilities (optionfile.ABILITY99 order) from the 25 PES 2021 abilities."""
    a = p.abil
    gk = p.reg_pos == 0
    oa, da = a[fl.OA], a[fl.DA]
    gk_all = avg(a[fl.GKA], a[fl.GKC], a[fl.GKCL], a[fl.GKR], a[fl.GKREACH])
    r = [min(oa, 35) if gk else oa,
         avg(a[fl.GKA], a[fl.GKR], a[fl.GKREACH]) if gk else da,
         avg(a[fl.BAL], a[fl.PC]),
         a[fl.STA],
         a[fl.SPD],
         a[fl.ACC],
         avg(a[fl.GKR], a[fl.GKA]) if gk else avg(max(oa, da), a[fl.ACC], a[fl.BAL]),
         avg(a[fl.BAL], a[fl.TP], a[fl.ACC]),
         a[fl.DR],
         avg(a[fl.DR], a[fl.SPD]),
         a[fl.LP],
         avg(a[fl.LP], a[fl.LP], a[fl.KP]),
         a[fl.LOP],
         avg(a[fl.LOP], a[fl.KP]),
         a[fl.FIN],
         a[fl.KP],
         avg(a[fl.FIN], a[fl.BC], a[fl.CURL]),
         a[fl.PK],
         a[fl.CURL],
         a[fl.HEAD],
         a[fl.JUMP],
         a[fl.BC],
         avg(oa, a[fl.AGG]),
         avg(a[fl.BW], a[fl.PC], a[fl.AGG]),
         gk_all if gk else 50,
         avg(a[fl.LP], a[fl.STA], max(oa, da))]
    return [clamp(x, 1, 99) for x in r]


REG = (0, 3, 4, 4, 5, 7, 8, 8, 9, 10, 10, 11, 12)
ROLE = REG


def specials(p):
    """PES 6 special abilities, in optionfile.ABILITY_SPECIAL order."""
    a = p.abil
    pos = p.reg_pos
    att, mid, cb, gk = pos >= 8, 4 <= pos <= 8, pos == 1, pos == 0
    h = p.has
    return [
        a[fl.DR] >= 85 or (a[fl.DR] >= 80 and (h("Double Touch") or h("Marseille Turn") or h("Flip Flap"))),
        a[fl.TP] >= 85,
        (att or mid) and a[fl.OA] >= 85,
        att and ((a[fl.OA] >= 85 and a[fl.ACC] >= 82) or h("Incisive Run")),
        h("Through Passing") and a[fl.LP] >= 80,
        a[fl.LP] >= 84 or h("Weighted Pass"),
        pos >= 9 and a[fl.FIN] >= 84,
        (a[fl.FIN] >= 85 and a[fl.BC] >= 85) or (h("Chip shot control") and a[fl.FIN] >= 80),
        pos == 12 and a[fl.PC] >= 82,
        cb and a[fl.DA] >= 84,
        h("Long Range Shooting") or h("Long Range Drive") or h("Long Ranger"),
        h("Pinpoint Crossing") or h("Early Cross"),
        h("Through Passing") and 4 <= pos <= 8,
        h("Penalty Specialist"),
        h("One-touch Pass"),
        h("Outside Curler"),
        h("Man Marking"),
        not gk and (a[fl.BW] >= 84 or h("Acrobatic Clear")),
        not gk and (h("Interception") or a[fl.DA] >= 86),
        cb and h("Captaincy"),
        gk and h("GK Penalty Saver"),
        gk and a[fl.GKR] >= 82,
        h("Long Throw") or h("GK Long Throw"),
    ]


def write_player(of, pid, db, p, names):
    """Writes everything known of p into option file player pid."""
    if names:
        of.set_player_name(pid, pes_name(p))
        sh = pes_shirt(p)
        if sh:
            of.set_shirt_name(pid, sh)
    for st in O.ROLES:
        of.set(pid, st, 0)          # includes CWP (ROLES[1]), or a reused id would keep it
    for i in range(len(fl.POS)):
        if p.pos_rating[i] >= 1:
            of.set(pid, O.ROLES[ROLE[i]], 1)
    reg = REG[p.reg_pos] if p.reg_pos < len(REG) else 12
    of.set(pid, O.ROLES[reg], 1)
    full_back = p.pos_rating[2] >= 1 or p.pos_rating[3] >= 1
    wide_mid = p.pos_rating[6] >= 1 or p.pos_rating[7] >= 1
    if full_back and (wide_mid or p.abil[fl.STA] >= 80):
        of.set(pid, O.wb, 1)
    of.set(pid, O.reg_pos, reg)
    of.set(pid, O.height, clamp(p.height, 148, 211) - 148)
    of.set(pid, O.weight, clamp(p.weight, 0, 127))
    of.set(pid, O.age, clamp(p.age, 15, 46) - 15)
    of.set(pid, O.nationality, pes_nation(db, p.nation))
    of.set(pid, O.foot, p.foot)
    left = p.reg_pos in (2, 6, 9)
    right = p.reg_pos in (3, 7, 10)
    if left or right:
        side = 0 if left == (p.foot == 1) else 1
    else:
        side = 2 if p.reg_pos >= 8 else 0
    of.set(pid, O.fav_side, side)
    weak = (2, 4, 6, 7)  # shown as 3, 5, 7, 8
    of.set(pid, O.wfa, weak[clamp(p.weak_acc, 0, 3)])
    of.set(pid, O.wff, weak[clamp(p.weak_use, 0, 3)])
    of.set(pid, O.consistency, clamp(p.form, 0, 7))
    of.set(pid, O.condition, 4)
    of.set(pid, O.injury, clamp(p.injury, 0, 2))
    for st, v in zip(O.ABILITY99, abilities(p)):
        of.set(pid, st, v)
    for st, v in zip(O.ABILITY_SPECIAL, specials(p)):
        of.set(pid, st, 1 if v else 0)
    of.set(pid, O.ability_edited, 1)


# ---------------------------------------------------------------- apply

def apply(of, db, pl, gdb=None):
    """Writes the plan into the option file (in memory). Returns a report."""
    rep = []
    of.revision += 1        # invalidate cached name/squad indexes
    s, size = pl.squad, pl.size
    of.fix_form(s, True)
    sa, na = of.slot_adr(s), of.num_adr(s)
    moved = 0
    for e in pl.entries:
        if e.match_id < 0 or s < 73:
            continue
        for other in of.squads_of(e.match_id):
            if other == s or other < 73:
                continue
            remove_from(of, other, e.match_id)
            moved += 1
    for k in range(size):
        of.data[sa + k * 2] = 0
        of.data[sa + k * 2 + 1] = 0
        of.data[na + k] = 0xFF
    kept = created = 0
    fresh = set()
    for e in pl.entries:
        pid = e.match_id if e.match_id >= 0 else e.new_id
        if pid <= 0 or e.slot >= size:
            continue
        if e.match_id >= 0:
            kept += 1
            if pl.stats:
                write_player(of, pid, db, e.p, e.rename)
            elif e.rename:
                of.set_player_name(pid, pes_name(e.p))
                sh = pes_shirt(e.p)
                if sh:
                    of.set_shirt_name(pid, sh)
        else:
            created += 1
            fresh.add(pid)
            write_player(of, pid, db, e.p, True)
        of.data[sa + e.slot * 2] = pid & 0xFF
        of.data[sa + e.slot * 2 + 1] = (pid >> 8) & 0xFF
        of.data[na + e.slot] = (e.number - 1) & 0xFF
    of.fix_form(s, True)
    if pl.rename and pl.li < O.CLUBS:
        nm = jtrim(ascii_(pl.team.name))
        if nm:
            of.set_club_name(pl.li, nm[:48])
            of.set_club_abv(pl.li, abbreviation(nm))
    title = O.team_name(of, pl.li, gdb)
    rep.append("%s <- %s (FL): %d players." % (title, pl.team.name, kept + created))
    line_ = "  %d already in the option file (kept their face, hair and boots)" % kept
    if moved > 0:
        line_ += ", %d of them left another club" % moved
    rep.append(line_ + ".")
    rep.append("  %d new (%s)." % (created, pl.alloc.describe()))
    if pl.left:
        rep.append("  Did not fit (squad of %d): %s." % (size, ", ".join(p.name() for p in pl.left)))
    if gdb is not None and gdb.ok() and fresh:
        stamp = time.strftime("%Y%m%d-%H%M%S")
        for cat in ("faces", "hair", "boots", "skins"):
            if gdb.category_dir(cat) is not None:
                gdb.edit_map(cat, fresh, -1, None, stamp)
        rep.append("  Old face/hair/boots/skin lines of the reused ids are commented out in map.txt "
                   "(backup map.txt.bak-%s)." % stamp)
    rep.append("")
    rep.append("Abilities are converted from PES 2021 values (approximate). New players keep the generic "
               "look of the id they got: give them faces in PES Editor (Squad window).")
    of.revision += 1
    return "\n".join(rep)


def remove_from(of, s, pid):
    """Takes player pid out of squad s; the first substitute fills a starting place."""
    size = 23 if s < 73 else 32
    sa, na = of.slot_adr(s), of.num_adr(s)
    d = of.data
    for k in range(size):
        if of.u16(sa + k * 2) != pid:
            continue
        d[sa + k * 2] = 0
        d[sa + k * 2 + 1] = 0
        d[na + k] = 0xFF
        if k < 11:
            for j in range(11, size):
                if of.u16(sa + j * 2) != 0:
                    d[sa + k * 2] = d[sa + j * 2]
                    d[sa + k * 2 + 1] = d[sa + j * 2 + 1]
                    d[na + k] = d[na + j]
                    d[sa + j * 2] = 0
                    d[sa + j * 2 + 1] = 0
                    d[na + j] = 0xFF
                    break
        of.tidy(s)


SKIP_ABV = ("CD", "CSD", "FC", "CF", "SC", "AC", "CA", "CS", "AS", "SD", "UD", "CLUB", "DEPORTES", "DE", "DEL",
            "LA", "EL", "UNIVERSIDAD")


def abbreviation(name):
    best = None
    for w in jsplit(r"[^A-Z]+", name.upper()):
        if len(w) >= 3 and w not in SKIP_ABV:
            best = w
            break
    if best is None:
        best = re.sub(r"[^A-Z]", "", name.upper()) + "XXX"
    return best[:3]


def hungarian(a):
    """Minimum-cost assignment (rows <= cols); returns the column of each row."""
    n, m = len(a), len(a[0])
    INF = (2 ** 31 - 1) // 4
    u = [0] * (n + 1)
    v = [0] * (m + 1)
    p = [0] * (m + 1)
    way = [0] * (m + 1)
    for i in range(1, n + 1):
        p[0] = i
        j0 = 0
        minv = [INF] * (m + 1)
        used = [False] * (m + 1)
        while True:
            used[j0] = True
            i0, delta, j1 = p[j0], INF, 0
            for j in range(1, m + 1):
                if not used[j]:
                    cur = a[i0 - 1][j - 1] - u[i0] - v[j]
                    if cur < minv[j]:
                        minv[j] = cur
                        way[j] = j0
                    if minv[j] < delta:
                        delta = minv[j]
                        j1 = j
            for j in range(m + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while True:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
            if j0 == 0:
                break
    r = [0] * n
    for j in range(1, m + 1):
        if p[j] != 0:
            r[p[j] - 1] = j - 1
    return r


# ---------------------------------------------------------------- whole league (from EZ MISC. EDITOR)

def auto_map_league(of, teams, gdb=None, start_li=None):
    """Maps every source team to a PES 6 club index (li < CLUBS), or -1.

    1. A club whose name matches (the longest PES 6 name inside the source name, or the other way
       round, like the single-team guess) and that no other team of the league took.
    2. With `start_li`, the teams left are given the next free clubs from `start_li` on, slot by
       slot (PES 6 keeps each league's clubs together, so this fills a whole PES 6 league).
    Like EZ MISC. EDITOR's "Steal whole league" auto-mapping, without creating clubs: PES 6 has a
    fixed number of club slots."""
    import re
    names = {li: norm(O.team_name(of, li, gdb)) for li in range(O.CLUBS)}
    out, taken = [], set()
    for t in teams:
        f = norm(re.sub(r"(?i)\b(CD|CSD|CA|FC|CF|SC|AC|Club|Deportes|SAD)\b", "", t.name))
        best, best_len = -1, 0
        for li, n in names.items():
            if li in taken or len(n) < 4:
                continue
            if (n in f or f in n) and len(n) > best_len:
                best, best_len = li, len(n)
        if best >= 0:
            taken.add(best)
        out.append(best)
    if start_li is not None:
        nxt = start_li
        for k, li in enumerate(out):
            if li >= 0:
                continue
            while nxt < O.CLUBS and nxt in taken:
                nxt += 1
            if nxt >= O.CLUBS:
                break
            out[k] = nxt
            taken.add(nxt)
            nxt += 1
    return out


def steal_league(of, db, mappings, keep=True, stats=True, rename=True, gdb=None, files=None,
                 converter=None, kits_tag="FL", progress=None):
    """Steals every (source team, PES 6 club index) pair into the option file (in memory).

    Teams mapped to -1 are skipped. With `files` and a usable `gdb`, the kits of each team are
    converted and installed for its club too (kitserver kit id = li + 64). `progress(i, n, name)`
    may return True to stop. Returns (report text, number of teams stolen)."""
    from . import kits as kitsmod
    rep, done_n = [], 0
    pairs = [(t, li) for t, li in mappings if li is not None and li >= 0]
    used = [li for _, li in pairs]
    if len(used) != len(set(used)):
        raise ValueError("Two teams are mapped to the same PES 6 club.")
    stamp = time.strftime("%Y%m%d-%H%M%S")
    for i, (t, li) in enumerate(pairs):
        if progress is not None and progress(i, len(pairs), t.name):
            rep.append("Stopped by the user.")
            break
        if not t.squad:
            rep.append("%s: no squad, skipped." % t.name)
            continue
        pl = plan(of, li, db, t, keep)
        pl.stats = stats
        pl.rename = rename and li < O.CLUBS
        if not pl.entries:
            rep.append("%s: 0 players placed, skipped." % t.name)
            continue
        rep.append("=== %s -> %s ===" % (t.name, O.team_name(of, li, gdb)))
        rep.append(apply(of, db, pl, gdb).split("\n\nAbilities", 1)[0].rstrip())
        done_n += 1
        if files is not None and gdb is not None and gdb.ok():
            try:
                ks = kitsmod.team_kits(files, t.id)
                pks, problems = kitsmod.to_pes6(files, ks, converter=converter) if ks else ([], [])
                if pks:
                    rel = kitsmod.install(gdb, li + 64, t.name, pks, stamp, tag=kits_tag)
                    rep.append("  Kits: %s -> GDB\\uni\\%s" % (", ".join(k.folder for k in pks), rel))
                else:
                    rep.append("  Kits: none found.")
                for pr in problems:
                    rep.append("  Kits: %s" % pr)
            except (OSError, ValueError) as e:
                rep.append("  Kits: error: %s" % e)
    rep.append("")
    rep.append("Abilities are converted from PES 2021 values (approximate). New players keep the generic "
               "look of the id they got: give them faces in PES Editor (Squad window).")
    return "\n".join(rep), done_n
