"""Run with FreeCAD's command line:  "C:\\Program Files\\FreeCAD 1.1\\bin\\freecadcmd.exe" tests/test_mcad_fit.py"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__ if "__file__" in dir() else sys.argv[-1]))
sys.path.insert(0, os.path.join(HERE, "..", "plugins"))

import FreeCAD as App
import Part
import mcad_fit as m

V = App.Vector
doc = App.newDocument("fit_test")

# --- a StepUp-like board document: Pcb, Step_Models/Top/<ref>_<model>, nested placements
pcb = doc.addObject("Part::Feature", "Pcb")
pcb.Shape = Part.makeBox(50, 30, 1.6)
models = doc.addObject("App::Part", "Step_Models")
top = doc.addObject("App::Part", "Top")
models.addObject(top)
top.Placement.Base = V(5, 0, 0)  # parent offset must reach the parts


def part(label, box, at):
    o = doc.addObject("Part::Feature", "M")
    o.Label = label
    o.Shape = Part.makeBox(*box)
    o.Placement.Base = at
    top.addObject(o)
    return o


part("U1_QFN-32_1a2b", (5, 5, 1), V(10, 10, 1.6))         # fine, middle of the board
part("C10_C_0603_9f9f", (1.6, 0.8, 0.9), V(40, 2, 1.6))   # must be C10, not C1
part("J1_USB_C_7c7c", (9, 7, 3.2), V(-7, 12, 1.6))        # global x -2..7: 1 mm into the left wall (x < -1)
part("C1_C_0603_aaaa", (1.6, 0.8, 0.9), V(44.2, 25, 1.6)) # global x 49.2..50.8, wall at 51 -> 0.2 mm gap
part("DB_Display_stack_bbbb", (40, 25, 15), V(0, 2, 11.6)) # daughter board stack, top at z 28.2: hits the lid
doc.recompute()

refs = {"U1", "C1", "C10", "J1", "DB_Display"}
parts = dict(m.board_parts(doc, refs))
assert set(parts) == {"PCB", "U1", "C1", "C10", "J1", "DB_Display"}, sorted(parts)
assert abs(parts["U1"].BoundBox.XMin - 15) < 1e-6, parts["U1"].BoundBox  # 5 (Top) + 10

# --- a case: 1 mm around the 50x30 board, walls 2 mm, cavity z -3..26 (board on 3 mm standoffs)
outer = Part.makeBox(56, 36, 33, V(-3, -3, -5))  # x -3..53, y -3..33, z -5..28
inner = Part.makeBox(52, 32, 29, V(-1, -1, -3))  # x -1..51, y -1..31, z -3..26
case = outer.cut(inner)

found = m.check(list(parts.items()), [("Case", case)], clearance=0.5)
by = {(f["a"], f["kind"]) for f in found}
assert ("J1", "clash") in by, found
assert ("DB_Display", "clash") in by, found
assert ("C1", "close") in by and ("C1", "clash") not in by, found
assert not {a for a, _ in by} & {"U1", "C10", "PCB"}, found
j1 = [f for f in found if f["a"] == "J1"][0]
assert abs(j1["value"] - 1 * 7 * 3.2) < 1e-3, j1  # x -1..0 inside the wall: 1 x 7 x 3.2
c1 = [f for f in found if f["a"] == "C1"][0]
assert abs(c1["value"] - 0.2) < 1e-6, c1
assert found[0]["kind"] == "clash"

# daughter board against main-board parts: J1 is 3.2 tall, daughter starts at 11.6 -> nothing
assert m.check([("DB_Display", parts["DB_Display"])], [(r, s) for r, s in parts.items() if r != "DB_Display"]) == []

# --- outline from the case's inside floor, 0.5 mm clearance, into a sketch that is not at the origin
floor = [f for f in case.Faces if isinstance(f.Surface, Part.Plane) and abs(f.CenterOfMass.z + 3) < 1e-6
         and f.normalAt(0, 0).z > 0.999][0]
wire = m.outline_wire(floor, 0.5)
bb = wire.BoundBox
assert abs(bb.XMin + 0.5) < 1e-6 and abs(bb.XMax - 50.5) < 1e-6 and abs(bb.YMax - 30.5) < 1e-6, bb

sk = doc.addObject("Sketcher::SketchObject", "PCB_Sketch")
sk.Placement.Base = V(100, -7, 0)
n = m.fill_sketch(sk, wire)
doc.recompute()
sb = sk.Shape.BoundBox
assert n == 4, n
assert abs(sb.XMin + 0.5) < 1e-6 and abs(sb.YMin + 0.5) < 1e-6 and abs(sb.XMax - 50.5) < 1e-6, sb

# rounded outline (arcs, both turning directions) survives into the sketch
rounded = Part.Face(Part.makePolygon([V(0, 0, 0), V(20, 0, 0), V(20, 10, 0), V(0, 10, 0), V(0, 0, 0)])).makeOffset2D(3, join=0)
w = m.outline_wire(rounded.Faces[0], 0)
n = m.fill_sketch(sk, w)
doc.recompute()
arcs = [g for g in sk.Geometry if isinstance(g, Part.ArcOfCircle)]
assert len(arcs) == 4, sk.Geometry
assert sk.Shape.isClosed() if hasattr(sk.Shape, "isClosed") else True
sb = sk.Shape.BoundBox
assert abs(sb.XMin + 3) < 1e-6 and abs(sb.XMax - 23) < 1e-6 and abs(sb.YMax - 13) < 1e-6, sb
assert abs(Part.Face(Part.Wire(Part.__sortEdges__(sk.Shape.Edges))).Area - rounded.Faces[0].Area) < 1e-3

assert m.refs_in_pcb.__doc__
try:
    m.outline_wire(case.Faces[[i for i, f in enumerate(case.Faces) if abs(f.normalAt(0, 0).x) > 0.999][0]], 0)
    raise AssertionError("a wall face must be refused")
except ValueError:
    pass

print("test_mcad_fit: OK")
