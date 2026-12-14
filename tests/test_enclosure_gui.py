"""Enclosure tools in the real FreeCAD GUI with KiCad StepUp. Run with KiCad's Python:
    python tests/test_enclosure_gui.py [screenshot.png]
Board 60 x 40 with a pin header (too tall for the case), a 0603 next to the wall and one in the middle.
FreeCAD: open enclosure, add a case, Check fit, outline from the case floor, show case in KiCad."""
import json, os, subprocess, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "plugins"))
import pcbnew, kpaths

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGINS = os.path.abspath(os.path.join(HERE, "..", "plugins"))
mm = pcbnew.FromMM
d = tempfile.mkdtemp()
pcb = os.path.join(d, "fit.kicad_pcb")
shot = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(d, "fit.png")
result = os.path.join(d, "result.json")

b = pcbnew.NewBoard(pcb)
for x0, y0, x1, y1 in [(0, 0, 60, 0), (60, 0, 60, 40), (60, 40, 0, 40), (0, 40, 0, 0)]:
    s = pcbnew.PCB_SHAPE(b)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(pcbnew.VECTOR2I(mm(x0), mm(y0)))
    s.SetEnd(pcbnew.VECTOR2I(mm(x1), mm(y1)))
    s.SetWidth(mm(0.1))
    s.SetLayer(pcbnew.Edge_Cuts)
    b.Add(s)
fpdir = kpaths.footprint_dir()
for ref, lib, name, x, y in [("J1", "Connector_PinHeader_2.54mm", "PinHeader_1x04_P2.54mm_Vertical", 10, 15),
                             ("R1", "Resistor_SMD", "R_0603_1608Metric", 30, 20),
                             ("C1", "Capacitor_SMD", "C_0603_1608Metric", 60, 5)]:
    fp = pcbnew.FootprintLoad(os.path.join(fpdir, lib + ".pretty"), name)
    fp.SetReference(ref)
    b.Add(fp)
    fp.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
pcbnew.SaveBoard(pcb, b)

script = os.path.join(d, "gui_test.py")
open(script, "w", encoding="utf-8").write(r'''
import json, traceback
import FreeCAD as App, FreeCADGui as Gui, Part
from PySide import QtGui
out = {}
try:
    bridge.open_enclosure()
    d = bridge.enc_doc()
    out["enc_file"] = d.FileName
    out["copies"] = sorted(bridge.copies)
    bb = [o for o in bridge.board_doc().Objects if o.Label.startswith("Pcb")][0].Shape.BoundBox
    out["pcb"] = [bb.XMin, bb.XMax, bb.YMin, bb.YMax, bb.ZMin, bb.ZMax]
    # case: 1 mm side gap, 2 mm under the board, cavity 10 mm high (6.4 mm above a 1.6 mm board), 2 mm walls
    outer = Part.makeBox(bb.XLength + 6, bb.YLength + 6, 14, App.Vector(bb.XMin - 3, bb.YMin - 3, bb.ZMin - 4))
    inner = Part.makeBox(bb.XLength + 2, bb.YLength + 2, 10, App.Vector(bb.XMin - 1, bb.YMin - 1, bb.ZMin - 2))
    case = d.addObject("Part::Feature", "Case")
    case.Shape = outer.cut(inner)
    d.recompute()
    bridge.check_fit()
    out["findings"] = [bridge.results.item(i).text() for i in range(bridge.results.count())]
    out["status"] = bridge.status.text()
    out["clash_objs"] = len(d.getObject("Fit_Clashes").Group)
    bridge.show_finding(bridge.results.item(0))
    out["selected"] = sorted(o.Label for o in Gui.Selection.getSelection(d.Name))

    fl = [i for i, f in enumerate(case.Shape.Faces) if f.normalAt(0, 0).z > 0.999 and abs(f.CenterOfMass.z - (bb.ZMin - 2)) < 1e-6][0]
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(d.Name, case.Name, "Face%d" % (fl + 1))
    QtGui.QMessageBox.question = staticmethod(lambda *a, **k: QtGui.QMessageBox.No)  # don't open StepUp's push dialog
    bridge.outline_from_face()
    sk = [o for o in bridge.board_doc().Objects if o.TypeId == "Sketcher::SketchObject" and o.Label.startswith("PCB_Sketch")][0]
    s = sk.Shape.BoundBox
    out["sketch"] = [s.XMin, s.XMax, s.YMin, s.YMax]
    out["sketch_status"] = bridge.status.text()

    bridge.case_to_kicad()
    out["kicad_status"] = bridge.status.text()

    Gui.ActiveDocument = Gui.getDocument(d.Name)
    case.ViewObject.Transparency = 70
    Gui.ActiveDocument.ActiveView.viewIsometric()
    Gui.SendMsgToActiveView("ViewFit")
    Gui.updateGui()
    Gui.ActiveDocument.ActiveView.saveImage(SHOT, 1400, 900, "White")
    Gui.getMainWindow().grab().save(SHOT.replace(".png", "_window.png"))
except Exception:
    out["error"] = traceback.format_exc()
json.dump(out, open(RESULT, "w"), indent=1)
for doc in list(App.listDocuments()):
    App.closeDocument(doc)
Gui.getMainWindow().close()
'''.replace("SHOT", repr(shot.replace("\\", "/"))).replace("RESULT", repr(result.replace("\\", "/"))))

env = dict(os.environ, MYPLUGIN_PCB=pcb, MYPLUGIN_KICAD_PY=kpaths.kicad_python(), MYPLUGIN_DIR=PLUGINS,
           MYPLUGIN_TEST_SCRIPT=script, KICAD10_3DMODEL_DIR=kpaths.model_dir() or "")
p = subprocess.Popen([kpaths.freecad(), os.path.join(PLUGINS, "freecad_kicad_bridge.FCMacro")], cwd=d, env=env)
t0 = time.time()
while not os.path.exists(result) and time.time() - t0 < 300:
    time.sleep(1)
time.sleep(2)
if p.poll() is None:
    p.kill()
r = json.load(open(result))
print(json.dumps(r, indent=1))
assert "error" not in r, r["error"]
assert set(r["copies"]) >= {"PCB", "J1", "R1", "C1"}, r["copies"]
assert any(f.startswith("X  J1 hits Case") for f in r["findings"]), r["findings"]
assert any(f.startswith("!  C1 ") for f in r["findings"]), r["findings"]
assert not any(" R1 " in f or " PCB " in f for f in r["findings"]), r["findings"]
assert r["clash_objs"] >= 1 and r["selected"] == ["Case", "J1"], r
x0, x1, y0, y1 = r["pcb"][:4]
assert [round(v, 3) for v in r["sketch"]] == [round(x0 - 0.5, 3), round(x1 + 0.5, 3), round(y0 - 0.5, 3), round(y1 + 0.5, 3)], r
fit_txt = os.path.join(d, "fit_enclosure_fit.txt")
assert "collision" in open(fit_txt, encoding="utf-8").read()

# the case in KiCad: kicad-cli's STEP has it 3 mm around the board (KiCad y flipped: board y 0..40 -> -40..0)
enc = [f for f in pcbnew.LoadBoard(pcb).GetFootprints() if f.GetReference() == "ENCLOSURE"]
assert len(enc) == 1, r["kicad_status"]
out = os.path.join(d, "out.step")
subprocess.run([kpaths.kicad_cli(), "pcb", "export", "step", "--force", "--user-origin", "0x0mm", "-o", out, pcb],
               capture_output=True)
chk = os.path.join(d, "chk.py")
open(chk, "w").write("import Part\nfor s in Part.read(%r).Solids:\n    b = s.BoundBox\n"
                     "    print('BB %%.2f %%.2f %%.2f %%.2f %%.2f' %% (b.XMin, b.XMax, b.YMin, b.YMax, b.ZLength))\n" % out.replace("\\", "/"))
fccmd = os.path.join(os.path.dirname(kpaths.freecad()), "freecadcmd.exe" if kpaths.WIN else "freecadcmd")
bbs = [l.split()[1:] for l in subprocess.run([fccmd, chk], capture_output=True, text=True).stdout.splitlines() if l.startswith("BB ")]
assert ["-3.00", "63.00", "-43.00", "3.00", "14.00"] in bbs, bbs
print("test_enclosure_gui: OK  (screenshot %s)" % shot)
