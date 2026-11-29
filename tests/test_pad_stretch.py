"""Pad Stretch self-check. Run with KiCad's Python:  python tests/test_pad_stretch.py"""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "plugins"))
import pcbnew, kpaths, pad_stretch as ps

mm, to = pcbnew.FromMM, pcbnew.ToMM
L = pcbnew.PADSTACK.ALL_LAYERS
d = tempfile.mkdtemp()
bf = os.path.join(d, "Demo_v2.kicad_pcb")
b = pcbnew.BOARD()


def add(lib, name, ref, x, y, rot=0, bottom=False):
    fp = pcbnew.FootprintLoad(os.path.join(kpaths.footprint_dir(), lib + ".pretty"), name)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    fp.SetReference(ref)
    b.Add(fp)
    fp.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
    fp.SetOrientationDegrees(rot)
    if bottom:
        fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_TOP_BOTTOM)
    return fp


r1 = add("Resistor_SMD", "R_0603_1608Metric", "R1", 10, 10)
r2 = add("Resistor_SMD", "R_0603_1608Metric", "R2", 20, 10, rot=90)
r3 = add("Resistor_SMD", "R_0603_1608Metric", "R3", 30, 10, bottom=True)
c1 = add("Capacitor_SMD", "C_0603_1608Metric", "C1", 40, 10)
u1 = add("Package_SO", "SOIC-8_3.9x4.9mm_P1.27mm", "U1", 10, 30)
u2 = add("Package_DFN_QFN", "QFN-16-1EP_3x3mm_P0.5mm_EP1.7x1.7mm", "U2", 30, 30)
pcbnew.SaveBoard(bf, b)


def pads(fp):
    return {p.GetNumber(): (round(to(p.GetSize(L).x), 3), round(to(p.GetSize(L).y), 3),
                            round(to(p.GetFPRelativePosition().x), 3), round(to(p.GetFPRelativePosition().y), 3))
            for p in fp.Pads()}


before = {f.GetReference(): pads(f) for f in b.GetFootprints()}
# all R by prefix: 0603 pads are 0.8 x 0.95 mm at x = +-0.825 -> 1.3 wide at +-1.075
parts = ps.pick(b, "prefix", ["r"])
assert sorted(f.GetReference() for f in parts) == ["R1", "R2", "R3"]
st = ps.Stretch(parts)
assert st.apply(0.5) == 6
for r in (r1, r2, r3):
    p = pads(r)
    assert p["1"][0] == round(before["R1"]["1"][0] + 0.5, 3) and p["1"][1] == before["R1"]["1"][1], (r.GetReference(), p)
    assert p["1"][2] == round(before["R1"]["1"][2] - 0.25, 3) and p["2"][2] == round(before["R1"]["2"][2] + 0.25, 3), p
assert pads(c1) == before["C1"], "C1 not picked"
# the gap between the pads stays the same (stretched outward only)
p = pads(r1)
assert round((p["2"][2] - p["2"][0] / 2) - (p["1"][2] + p["1"][0] / 2), 3) == round(
    (before["R1"]["2"][2] - before["R1"]["2"][0] / 2) - (before["R1"]["1"][2] + before["R1"]["1"][0] / 2), 3)
st.restore()
assert pads(r1) == before["R1"] and pads(r2) == before["R2"]

# QFN: side pads grow outward, thermal pad (centre) untouched; SOIC pads too
st = ps.Stretch([u1, u2])
st.apply(0.3)
q = pads(u2)
ep = [n for n in q if q[n][2] == 0 and q[n][3] == 0][0]
assert q[ep] == before["U2"][ep], "centre pad unchanged"
assert all(q[n] != before["U2"][n] for n in q if n != ep), "every side pad stretched"
st.restore()

# the courtyard grows with the pads: rect, stepped outline, rotated (also 30 degrees), bottom side; restore is exact
def yard(fp):
    return [(g.GetStart().x, g.GetStart().y, g.GetEnd().x, g.GetEnd().y,
             [(p.x, p.y) for p in g.GetPolyPoints()] if g.GetShape() == pcbnew.SHAPE_T_POLY else 0)
            for g in fp.GraphicalItems() if g.GetLayer() in (pcbnew.F_CrtYd, pcbnew.B_CrtYd)]


def covered(fp):
    """Every SMD pad inside the courtyard, which is still one closed outline."""
    fp.BuildCourtyardCaches()
    cy = fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd)
    assert cy.OutlineCount() == 1, (fp.GetReference(), cy.OutlineCount())
    for p in fp.Pads():
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD:
            poly = pcbnew.SHAPE_POLY_SET()
            p.TransformShapeToPolygon(poly, pcbnew.B_Cu if fp.IsFlipped() else pcbnew.F_Cu, mm(0.2), mm(0.005),
                                      pcbnew.ERROR_INSIDE)
            poly.BooleanSubtract(cy)
            if poly.Area() > 0:
                return False
    return True


sot = add("Package_TO_SOT_SMD", "SOT-23-6", "X1", 50, 50, rot=30)
sotb = add("Package_TO_SOT_SMD", "SOT-23-6", "X2", 60, 50, rot=270, bottom=True)
usb = add("Connector_USB", "USB_C_Receptacle_HRO_TYPE-C-31-M-12", "X3", 80, 50, rot=90)
cap = add("Capacitor_SMD", "CP_Elec_4x5.4", "X4", 100, 50)
group = parts + [u1, u2, sot, sotb, usb, cap]
yards, p1 = [yard(f) for f in group], [pads(f) for f in group]
assert all(yards)
st = ps.Stretch(group)
st.apply(1.0)
for f, y in zip(group, yards):
    assert covered(f), f.GetReference()
    assert yard(f) != y, f.GetReference()
st.apply(0.5)
assert all(covered(f) for f in group)
st.restore()
assert [yard(f) for f in group] == yards, "restore"
# a board stretched by the old version (pads only): 0 mm fixes the courtyard, pads stay
st.apply(1.0)
for ys in st.yards:
    for y in ys:
        y.restore()
old = [pads(f) for f in group]
assert not any(covered(f) for f in group)
fix = ps.Stretch(group)
fix.apply(0)
assert all(covered(f) for f in group) and [pads(f) for f in group] == old
fix.restore()
st.restore()
assert [pads(f) for f in group] == p1 and [yard(f) for f in group] == yards

# keep for the project: library, fp-lib-table, parts relinked, schematic updated
sch = os.path.join(d, "Demo_v2.kicad_sch")
open(sch, "w").write('''(kicad_sch (version 20260306) (generator "eeschema")
  (lib_symbols)
  (symbol (lib_id "Device:R") (at 50 50 0) (unit 1)
    (property "Reference" "R1" (at 0 0 0))
    (property "Footprint" "Resistor_SMD:R_0603_1608Metric" (at 0 0 0)))
  (symbol (lib_id "Device:C") (at 60 50 0) (unit 1)
    (property "Reference" "C1" (at 0 0 0))
    (property "Footprint" "Capacitor_SMD:C_0603_1608Metric" (at 0 0 0)))
)
''')
n, mapping, changed, busy = ps.run(b, bf, parts, 0.5)
assert n == 6 and mapping == {"Resistor_SMD:R_0603_1608Metric": "Demo-pads:R_0603_1608Metric_ext0.50"}, mapping
lib = os.path.join(d, "libs", "Demo-pads.pretty", "R_0603_1608Metric_ext0.50.kicad_mod")
assert os.path.isfile(lib), os.listdir(d)
saved = pcbnew.FootprintLoad(os.path.dirname(lib), "R_0603_1608Metric_ext0.50")
sp = pads(saved)
assert sp["1"][0] == round(before["R1"]["1"][0] + 0.5, 3) and sp["1"][2] == round(before["R1"]["1"][2] - 0.25, 3), sp
assert '(name "Demo-pads")' in open(os.path.join(d, "fp-lib-table")).read()
assert all(f.GetFPIDAsString() == "Demo-pads:R_0603_1608Metric_ext0.50" for f in parts)
text = open(sch).read()
assert changed == 1 and '"Demo-pads:R_0603_1608Metric_ext0.50"' in text and '"Capacitor_SMD:C_0603_1608Metric"' in text, text
# an open schematic (lock file) is left alone
open(os.path.join(d, "~Demo_v2.kicad_sch.lck"), "w").write("x")
assert ps.update_schematics(bf, ["C1"], {"C1": "X:Y"}) == (0, ["Demo_v2.kicad_sch"])
# stretching a kept part again: the name says the total; 0 mm keeps it
r_lib = "Demo-pads:R_0603_1608Metric_ext"
assert covered(saved), "kept footprint has the grown courtyard"
assert ps.keep(b, bf, parts, 0) == {r_lib + "0.50": r_lib + "0.50"}
assert ps.keep(b, bf, parts, 0.25) == {r_lib + "0.50": r_lib + "0.75"}
print("pad_stretch ok")
