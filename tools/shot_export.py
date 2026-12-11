"""GUI check of 0.0.4: squads from the game files, Steal kits (install into a GDB), Export kits, Export squad.
python tools/shot_export.py <option file> <FL game folder> <FL team> <GDB folder> <outdir>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QMessageBox, QFileDialog
from PySide6.QtCore import QTimer
from pes6stealer import gui


def main(a):
    app = QApplication(sys.argv)
    of, game, team, gdb, out = a
    st = {"optionFile": of, "tables": "", "game": game, "gdb|" + os.path.abspath(of).lower(): gdb,
          "exportFolder": out}
    if os.environ.get("FL_SAVE"):
        st["flSave"] = os.environ["FL_SAVE"]
    gui.save_settings(st)
    gui.done = lambda parent, title, msg, folder=None: print("DONE [%s]: %s\n  folder: %s" % (title, msg, folder))
    QMessageBox.question = staticmethod(lambda *x, **k: QMessageBox.Yes)
    QFileDialog.getExistingDirectory = staticmethod(lambda *x, **k: os.path.join(out, "kits"))
    QFileDialog.getSaveFileName = staticmethod(lambda *x, **k: (os.path.join(out, "team.pes6team"), ""))
    w = gui.Stealer(); w.resize(1250, 720); w.show(); app.processEvents()
    print("status:", w.status.text())
    print("FL option file:", w.save_field.text())
    w.fl_search.setText(team); app.processEvents()
    w.fl_list.setCurrentRow(0); app.processEvents()
    if w.pes_li() is None:
        w.pes_search.setText("Colo"); app.processEvents(); w.pes_list.setCurrentRow(0); app.processEvents()
    print("FL team:", w.fl_team().name, "PES 6:", w.pes_li(), "buttons:", w.kits_btn.isEnabled(),
          w.export_kits_btn.isEnabled(), w.export_btn.isEnabled())
    w.grab().save(os.path.join(out, "e0_main.png"))

    def act():
        d = [t for t in app.topLevelWidgets() if isinstance(t, gui.KitsDialog) and t.isVisible()][0]
        app.processEvents(); d.grab().save(os.path.join(out, "e1_kits.png"))
        print("install enabled:", d.install.isEnabled(), d.install.text())
        try:
            d.do_install()
        finally:
            d.accept()
    QTimer.singleShot(1500, act)
    w.do_kits()
    w.do_export_kits()
    w.do_export()
    print("status:", w.status.text(), "dirty:", w.dirty)


if __name__ == "__main__":
    main(sys.argv[1:])
