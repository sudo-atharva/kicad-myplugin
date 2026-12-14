"""Board <-> enclosure fit, inside FreeCAD (no GUI needed, so it runs headless in tests with freecadcmd).

- board_parts(doc, refs): the board, each part (by KiCad reference) and each daughter board (DB_<name>) of a
  board loaded by KiCad StepUp, as (name, shape) in global coordinates
- check(items, against, clearance): collisions (overlapping volume) and gaps below `clearance` mm
- outline_wire(face, clearance) / fill_sketch(sketch, wire): board outline from an enclosure face, shrunk by the
  clearance, written into StepUp's PCB_Sketch (StepUp's Push then sends it to KiCad)
"""
import math, re

import FreeCAD as App
import Part

TOL_VOL = 1e-3  # mm^3: smaller overlaps are touching faces / numeric noise, not collisions


def refs_in_pcb(pcb_file):
    """Footprint references in a .kicad_pcb (KiCad 6+ format)."""
    txt = open(pcb_file, encoding="utf-8", errors="replace").read()
    return set(re.findall(r'\(property\s+"Reference"\s+"([^"]+)"', txt))


def _global_shape(obj):
    s = Part.getShape(obj, "", needSubElement=False, transform=False)
    if s.isNull():
        return s
    s = s.copy()
    s.Placement = obj.getGlobalPlacement()
    return s


def _ref_of(label, refs):
    """Longest KiCad reference the StepUp label starts with ('R12_R_0603_1a2b' -> 'R12'), else None."""
    best = None
    for r in refs:
        if label.startswith(r + "_") and (best is None or len(r) > len(best)):
            best = r
    return best


def board_parts(doc, refs):
    """[(name, shape)] for the StepUp board document: 'PCB' plus one entry per footprint 3D model (several models of
    one footprint are joined). Virtual models (Step_Virtual_Models) are skipped."""
    found = {}

    def walk(obj):
        for child in getattr(obj, "Group", []) or []:
            ref = getattr(child, "Reference", "").strip('"') or _ref_of(child.Label, refs)
            if ref and ref in refs:
                s = _global_shape(child)
                if not s.isNull():
                    found.setdefault(ref, []).append(s)
            else:
                walk(child)

    out = []
    for o in doc.Objects:
        if o.Label.startswith("Pcb") and o.TypeId.startswith("Part::") and not o.Shape.isNull():
            out.append(("PCB", _global_shape(o)))
        elif o.Label.startswith("Step_Models"):
            walk(o)
    for ref in sorted(found):
        shapes = found[ref]
        out.append((ref, shapes[0] if len(shapes) == 1 else Part.makeCompound(shapes)))
    return out


def _probe(bb, grow):
    bb = App.BoundBox(bb)
    bb.enlarge(max(grow, 0.01))
    return Part.makeBox(bb.XLength, bb.YLength, bb.ZLength, App.Vector(bb.XMin, bb.YMin, bb.ZMin)), bb


def check(items, against, clearance=0.5):
    """Each item against each shape in `against`. Returns [{a, b, kind, value, overlap}] worst first:
    kind 'clash' (value = overlapping mm^3, overlap = that shape) or 'close' (value = gap in mm < clearance)."""
    out = []
    for a, sa in items:
        probe, bb = _probe(sa.BoundBox, clearance)
        for b, sb in against:
            if a == b or not bb.intersect(sb.BoundBox):
                continue
            try:  # cheap filter: nothing of b within the clearance box of a -> fine (most parts, hollow cases)
                if sb.Solids and probe.common(sb).Volume < TOL_VOL:
                    continue
            except Part.OCCError:
                pass
            vol, overlap = 0.0, None
            if sa.Solids and sb.Solids:
                try:
                    overlap = sa.common(sb)
                    vol = overlap.Volume
                except Part.OCCError:
                    overlap = None
            if vol > TOL_VOL:
                out.append(dict(a=a, b=b, kind="clash", value=vol, overlap=overlap))
                continue
            d = sa.distToShape(sb)[0]
            if d < 1e-6 and not (sa.Solids and sb.Solids):
                out.append(dict(a=a, b=b, kind="clash", value=0.0, overlap=None))  # open shell model touches/cuts
            elif d < clearance:
                out.append(dict(a=a, b=b, kind="close", value=d, overlap=None))
    out.sort(key=lambda f: (f["kind"] != "clash", -f["value"] if f["kind"] == "clash" else f["value"]))
    return out


def outline_wire(face, clearance=0.0):
    """Outer boundary of a flat, horizontal face (e.g. the inside floor of a case), shrunk by `clearance` mm."""
    if not isinstance(face.Surface, Part.Plane) or abs(face.normalAt(0, 0).z) < 0.999:
        raise ValueError("Pick a flat face parallel to the board (e.g. the inside floor of the case).")
    f = Part.Face(face.OuterWire)
    if clearance > 0:
        f = f.makeOffset2D(-clearance, join=0)
        if not f.Faces:
            raise ValueError("Clearance %.2f mm leaves nothing of this face." % clearance)
        f = f.Faces[0]
    return f.OuterWire


def _geometry(edge):
    c = edge.Curve
    flat = lambda v: App.Vector(v.x, v.y, 0)
    if isinstance(c, Part.Line):
        return [Part.LineSegment(flat(edge.Vertexes[0].Point), flat(edge.Vertexes[-1].Point))]
    if isinstance(c, Part.Circle):
        circ = Part.Circle(flat(c.Center), App.Vector(0, 0, 1), c.Radius)
        if edge.isClosed():
            return [circ]
        # sketch arcs run counter-clockwise about +Z; the edge's circle may point down, so go by angles
        ang = lambda p: math.atan2(p.y - circ.Center.y, p.x - circ.Center.x) % (2 * math.pi)
        a1, a2 = ang(edge.Vertexes[0].Point), ang(edge.Vertexes[-1].Point)
        am = ang(edge.valueAt((edge.FirstParameter + edge.LastParameter) / 2))
        if (am - a1) % (2 * math.pi) > (a2 - a1) % (2 * math.pi):
            a1, a2 = a2, a1  # mid point is not on the ccw way a1 -> a2: the arc runs the other way
        if a2 <= a1:
            a2 += 2 * math.pi
        return [Part.ArcOfCircle(circ, a1, a2)]
    # ponytail: splines/ellipses become short lines (0.05 mm deviation); KiCad would get segments anyway
    pts = [flat(p) for p in edge.discretize(Deflection=0.05)]
    return [Part.LineSegment(p, q) for p, q in zip(pts, pts[1:]) if (q - p).Length > 1e-6]


def fill_sketch(sketch, wire):
    """Replace the sketch's geometry with `wire` (given in global coordinates)."""
    local = wire.copy()
    local.transformShape(sketch.getGlobalPlacement().inverse().toMatrix())  # rigid: arcs stay arcs
    geo = []
    for e in local.Edges:
        geo += _geometry(e)
    sketch.deleteAllGeometry()
    sketch.addGeometry(geo, False)
    return len(geo)
