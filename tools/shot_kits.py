"""GUI check of Steal kits: python tools/shot_kits.py <option file> <tables> <FL game folder> <FL team> <outdir>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QMessageBox
from PySide6.QtCore import QTimer
from pes6stealer import gui

def main(a):
    app = QApplication(sys.argv)
    out = a[4]
    gui.save_settings({"optionFile": a[0], "tables": a[1], "game": a[2], "kitsFolder": os.path.join(out, "kits")})
    w = gui.Stealer(); w.show(); app.processEvents()
    w.fl_search.setText(a[3]); app.processEvents()
    w.fl_list.setCurrentRow(0); app.processEvents()
    print("FL team:", w.fl_team().name, "kits button:", w.kits_btn.isEnabled())
    w.grab().save(os.path.join(out, "k0_main.png"))
    QMessageBox.information = staticmethod(lambda *x, **k: print("MESSAGE:", x[2]))
    def act():
        d = [t for t in app.topLevelWidgets() if isinstance(t, gui.KitsDialog) and t.isVisible()][0]
        app.processEvents(); d.grab().save(os.path.join(out, "k1_dialog.png"))
        d.do_save(); d.accept()
    QTimer.singleShot(1500, act)
    w.do_kits()
    print("status:", w.status.text())

if __name__ == "__main__":
    main(sys.argv[1:])
