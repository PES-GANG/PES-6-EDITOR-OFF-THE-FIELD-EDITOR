"""GUI check under xvfb: steals a team and saves screenshots. python tools/shot.py <option file> <tables> <FL team> <outdir>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QMessageBox, QDialog
from PySide6.QtCore import QTimer
from pes6stealer import gui

def main(a):
    app = QApplication(sys.argv)
    gui.save_settings({"tables": a[1], "optionFile": a[0]})
    w = gui.Stealer(); w.show(); app.processEvents()
    out = a[3]
    i = w.league.findText("Chile D1 League"); w.league.setCurrentIndex(i); app.processEvents()
    for r in range(w.fl_list.count()):
        if a[2] in w.fl_list.item(r).text():
            w.fl_list.setCurrentRow(r)
    app.processEvents()
    w.grab().save(os.path.join(out, "py_plan.png"))
    QMessageBox.question = staticmethod(lambda *x, **k: QMessageBox.Yes)
    shots = []
    def grab_dialog():
        for d in app.topLevelWidgets():
            if isinstance(d, QDialog) and d.isVisible():
                d.grab().save(os.path.join(out, "py_report.png")); d.accept()
    QTimer.singleShot(800, grab_dialog)
    w.do_steal(); app.processEvents()
    w.save_option_file(); app.processEvents()
    w.grab().save(os.path.join(out, "py_saved.png"))
    print("status:", w.status.text()); print("dirty:", w.dirty)

if __name__ == "__main__":
    main(sys.argv[1:])
