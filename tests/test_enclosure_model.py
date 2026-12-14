"""Enclosure in KiCad's 3D view lands where it was in FreeCAD. Run with KiCad's Python (needs FreeCAD):
    python tests/test_enclosure_model.py
A box drawn in FreeCAD exactly over the board (StepUp coordinates, any origin) is attached with
boards.enclosure_model; kicad-cli's STEP of the board must then show it exactly over the board again."""
import os, subprocess, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "plugins"))
import pcbnew, kpaths, boards

mm = pcbnew.FromMM
d = tempfile.mkdtemp()
pcb = os.path.join(d, "t.kicad_pcb")
fccmd = os.path.join(os.path.dirname(kpaths.freecad()), "freecadcmd.exe" if kpaths.WIN else "freecadcmd")


def fc(code):
    script = os.path.join(d, "fc.py")
    open(script, "w").write(code)
    r = subprocess.run([fccmd, script], capture_output=True, text=True)
    out = [l for l in r.stdout.splitlines() if l.startswith("RESULT ")]
    assert out, r.stdout[-2000:] + r.stderr[-2000:]
    return out[-1][7:]


# board 50 x 30 at KiCad (100, 50) .. (150, 80), 1.6 mm thick
b = pcbnew.NewBoard(pcb)
for x0, y0, x1, y1 in [(100, 50, 150, 50), (150, 50, 150, 80), (150, 80, 100, 80), (100, 80, 100, 50)]:
    s = pcbnew.PCB_SHAPE(b)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(pcbnew.VECTOR2I(mm(x0), mm(y0)))
    s.SetEnd(pcbnew.VECTOR2I(mm(x1), mm(y1)))
    s.SetWidth(mm(0.1))
    s.SetLayer(pcbnew.Edge_Cuts)
    b.Add(s)
pcbnew.SaveBoard(pcb, b)

# FreeCAD (StepUp put the board at x 7..57, y -18..12, z 0..1.6): a "case" box over the board, 5 mm tall,
# with a 2 mm lip sticking out on the +x side only (so a mirrored / shifted result can't pass by symmetry)
case = os.path.join(d, "case.step").replace("\\", "/")
fc("import Part, FreeCAD as App\n"
   "s = Part.makeBox(52, 30, 5, App.Vector(7, -18, 1.6))\n"
   "s.exportStep('%s')\nprint('RESULT ok')\n" % case)

dx, dy = boards.enclosure_model(pcb, case, 7.0, 12.0, 1.6)
assert (round(dx, 6), round(dy, 6)) == (-93.0, 62.0), (dx, dy)
fps = [f for f in pcbnew.LoadBoard(pcb).GetFootprints() if f.GetReference() == "ENCLOSURE"]
assert len(fps) == 1 and fps[0].IsBoardOnly() if hasattr(fps[0], "IsBoardOnly") else len(fps) == 1
boards.enclosure_model(pcb, case, 7.0, 12.0, 1.6)  # again: replaced, not doubled
assert len([f for f in pcbnew.LoadBoard(pcb).GetFootprints() if f.GetReference() == "ENCLOSURE"]) == 1

# kicad-cli STEP (board origin): board at x 100..150, y -80..-50 (y flipped), z 0..1.6
out = os.path.join(d, "out.step")
r = subprocess.run([kpaths.kicad_cli(), "pcb", "export", "step", "--force", "--user-origin", "0x0mm", "-o", out, pcb],
                   capture_output=True, text=True)
assert os.path.isfile(out), r.stdout + r.stderr
bbs = fc("import Part\ns = Part.read('%s')\n"
         "print('RESULT ' + ';'.join('%%.3f,%%.3f,%%.3f,%%.3f,%%.3f,%%.3f' %% (x.BoundBox.XMin, x.BoundBox.XMax, "
         "x.BoundBox.YMin, x.BoundBox.YMax, x.BoundBox.ZMin, x.BoundBox.ZMax) for x in s.Solids))\n" % out.replace("\\", "/"))
solids = sorted(tuple(float(v) for v in t.split(",")) for t in bbs.split(";"))
want_case = (100.0, 152.0, -80.0, -50.0, 1.6, 6.6)
assert any(all(abs(a - b) < 0.01 for a, b in zip(s, want_case)) for s in solids), solids
print("test_enclosure_model: OK", solids)
