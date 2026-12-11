"""Command line check: python -m tools.probe <option file> <FL tables> <PES6 team part> <FL team part> [out]"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pes6stealer import optionfile as O, fl, steal

def main(a):
    of = O.OptionFile(a[0])
    db = fl.FLDatabase(fl.pesdb_in(a[1]))
    li = next(i for i in range(O.CLUBS + 64) if a[2].lower() in O.team_name(of, i).lower())
    ft = next(t for t in db.teams.values() if a[3].lower() in t.name.lower())
    pl = steal.plan(of, li, db, ft, True)
    pl.stats = True
    for e in pl.entries:
        print("  plan %d #%d %s %s ovr %d -> %s" % (e.slot, e.number, e.p.name(), e.p.pos(), e.p.overall(),
              ("keep %s %d" % (e.match_name, e.match_id)) if e.match_id >= 0 else "new id %d" % e.new_id))
    print(steal.apply(of, db, pl, None))
    if len(a) > 4:
        of.save(a[4])

if __name__ == "__main__":
    main(sys.argv[1:])
