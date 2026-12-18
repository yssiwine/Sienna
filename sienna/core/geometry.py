"""Free geometry: points, lines (straight or circular arcs), areas and volumes.

The geometry is stored in the project as plain lists (geo.points, geo.lines,
geo.areas, geo.volumes); every entity has a fixed integer id so that the
references between them survive when rows are deleted.

    point   {"id", "x", "y", "z", "name"}
            in 1D the end points of the duct network are the boundaries and
            take the point names
    line    {"id", "kind": "line" | "arc", "a", "b", "c", "name"}
            a line runs from point a to point b; an arc runs from a to b around
            the centre point c (the short way, less than 180 degrees)
    area    {"id", "lines": "1 2 3 4", "name"}
            the lines must form one or more closed loops; the largest loop is
            the outline and the others are holes
    volume  {"id", "kind": "areas", "areas": "1 2 3 4 5 6", "name"}
            the areas must close a volume, or
            {"id", "kind": "extrude", "area", "dz", "top", "name"}
            sweeps an area dz in z; the bottom keeps the area's name, the
            sides take the names of the lines and the top is called `top`

In 1D the domain is the network of all lines (ducts with cross-section S).
In 2D the fluid domain is the union of all areas and every line on the outside
of it is a boundary; lines with the same name form one boundary group. In 3D
the domain is the union of all volumes and the areas on the outside are the
boundaries (side walls of an extrusion take the line names).

The mesh is made with gmsh (https://gmsh.info), imported only when needed.
"""
import math
import re
import threading

import numpy as np

from .mesh import Mesh, parse_poly, poly_area

TAU = 2 * math.pi
_LOCK = threading.Lock()


class GeometryError(ValueError):
    pass


# ---------------------------------------------------------------- helpers
def id_list(s):
    """'1 2, 3' or [1, 2, 3] -> [1, 2, 3] (signs are ignored)."""
    if isinstance(s, (list, tuple)):
        vals = s
    else:
        vals = [v for v in re.split(r"[\s,;]+", str(s or "").strip()) if v]
    out = []
    for v in vals:
        try:
            out.append(abs(int(float(v))))
        except (TypeError, ValueError):
            raise GeometryError("'%s' is not an entity number" % v)
    return out


def next_id(items):
    return 1 + max([int(e["id"]) for e in items] or [0])


def _num(v, default=0.0):
    try:
        f = float(v)
        return f if math.isfinite(f) else default
    except (TypeError, ValueError):
        return default


class Model:
    """Lookup tables over the entity lists of a geometry dict."""

    def __init__(self, geo):
        self._geo = geo
        self.dim = int(geo.get("dim", 2))
        self.points = {int(p["id"]): np.array([_num(p.get("x")), _num(p.get("y")), _num(p.get("z")) if self.dim == 3 else 0.0])
                       for p in geo.get("points") or []}
        self.lines = {int(l["id"]): l for l in geo.get("lines") or []}
        self.areas = {int(a["id"]): a for a in geo.get("areas") or []}
        self.volumes = {int(v["id"]): v for v in geo.get("volumes") or []}

    def point(self, i, what):
        if i not in self.points:
            raise GeometryError("%s uses point %s, which does not exist" % (what, i))
        return self.points[i]

    def line_ends(self, lid):
        l = self.lines[lid]
        return int(l["a"]), int(l["b"])

    def line_name(self, lid):
        return str(self.lines[lid].get("name") or "").strip() or "Line %d" % lid

    def point_name(self, pid):
        p = next((q for q in self._geo.get("points") or [] if int(q["id"]) == pid), {})
        return str(p.get("name") or "").strip() or "Point %d" % pid

    def area_name(self, aid):
        return str(self.areas[aid].get("name") or "").strip() or "Area %d" % aid

    def sample_line(self, lid, n=None, h=None):
        """Points along a line, (k, 3)."""
        l = self.lines[lid]
        what = "Line %d" % lid
        A = self.point(int(l["a"]), what)
        Bp = self.point(int(l["b"]), what)
        if l.get("kind") == "arc":
            C = self.point(int(l["c"]), what)
            u, v = A - C, Bp - C
            ru, rv = np.linalg.norm(u), np.linalg.norm(v)
            if ru < 1e-12 or rv < 1e-12:
                raise GeometryError("Arc %d: the centre point coincides with an end point" % lid)
            if abs(ru - rv) > 1e-6 * max(ru, rv):
                raise GeometryError("Arc %d: the end points are not at the same distance from the centre" % lid)
            th = math.acos(max(-1.0, min(1.0, float(u @ v) / (ru * rv))))
            if th > math.pi - 1e-6:
                raise GeometryError("Arc %d spans 180 degrees or more; split it into two arcs" % lid)
            if n is None:
                n = max(4, int(math.ceil(th * ru / (h or ru * 0.2))))
            t = np.linspace(0, 1, n + 1)[:, None]
            return C + (np.sin((1 - t) * th) * u + np.sin(t * th) * v) / math.sin(th)
        if n is None:
            n = 1
        t = np.linspace(0, 1, n + 1)[:, None]
        return A + t * (Bp - A)

    def loops(self, aid):
        """Closed loops of an area as lists of signed line ids, the outline first."""
        a = self.areas[aid]
        lids = id_list(a.get("lines"))
        if not lids:
            raise GeometryError("Area %d has no lines" % aid)
        for lid in lids:
            if lid not in self.lines:
                raise GeometryError("Area %d uses line %d, which does not exist" % (aid, lid))
        if len(set(lids)) != len(lids):
            raise GeometryError("Area %d lists a line twice" % aid)
        left = list(lids)
        loops = []
        while left:
            first = left.pop(0)
            p0, end = self.line_ends(first)
            loop = [first]
            while end != p0:
                for lid in left:
                    a_, b_ = self.line_ends(lid)
                    if a_ == end:
                        loop.append(lid)
                        end = b_
                        break
                    if b_ == end:
                        loop.append(-lid)
                        end = a_
                        break
                else:
                    raise GeometryError("Area %d: the lines do not form a closed loop (open at point %d)" % (aid, end))
                left.remove(abs(loop[-1]))
            loops.append(loop)
        if len(loops) > 1:
            size = [self._loop_size(l) for l in loops]
            k = int(np.argmax(size))
            loops.insert(0, loops.pop(k))
        return loops

    def loop_points(self, loop):
        pts = []
        for s in loop:
            p = self.sample_line(abs(s))
            pts.append(p[:-1] if s > 0 else p[::-1][:-1])
        return np.vstack(pts)

    def _loop_size(self, loop):
        P = self.loop_points(loop)
        return float(np.prod(np.maximum(P.max(0) - P.min(0), 1e-12)[:self.dim]))

    def volume_areas(self, vid):
        v = self.volumes[vid]
        if v.get("kind") == "extrude":
            return [int(v.get("area") or 0)]
        return id_list(v.get("areas"))


def planar(P, tol=1e-7):
    if len(P) < 4:
        return True
    Q = P - P.mean(0)
    s = np.linalg.svd(Q, compute_uv=False)
    return s[-1] <= tol * max(s[0], 1e-30)


# ---------------------------------------------------------------- checks
def check(geo):
    """List of problems with the entities (an empty list means it can be meshed)."""
    M = Model(geo)
    errs = []
    if M.dim == 1 and not M.lines:
        errs.append("Make at least one line between two points.")
    if M.dim == 2 and not M.areas:
        errs.append("Make at least one area: a closed loop of lines.")
    if M.dim == 3 and not M.volumes:
        errs.append("Make at least one volume: from closed areas, or by extruding an area.")
    for lid, l in M.lines.items():
        try:
            if l.get("kind") == "arc":
                M.point(int(l.get("c") or 0), "Arc %d" % lid)
            if int(l.get("a") or 0) == int(l.get("b") or 0):
                raise GeometryError("Line %d starts and ends at the same point" % lid)
            M.sample_line(lid)
        except GeometryError as e:
            errs.append(str(e))
    for aid in (M.areas if M.dim > 1 else []):
        try:
            loops = M.loops(aid)
            if M.dim == 3:
                for lp in loops:
                    if not planar(M.loop_points(lp)) and (len(loops) > 1 or len(lp) not in (3, 4)):
                        raise GeometryError("Area %d is not flat; a curved area needs a single loop of 3 or 4 lines" % aid)
        except GeometryError as e:
            errs.append(str(e))
    if M.dim == 3:
        for vid, v in M.volumes.items():
            for aid in M.volume_areas(vid):
                if aid not in M.areas:
                    errs.append("Volume %d uses area %d, which does not exist" % (vid, aid))
            if v.get("kind") == "extrude" and abs(_num(v.get("dz"))) < 1e-12:
                errs.append("Volume %d: the extrusion height dz is zero" % vid)
    return errs


def estimate(geo):
    """Rough number of mesh nodes."""
    h = max(_num(geo.get("h"), 0.1), 1e-6)
    M = Model(geo)
    try:
        if M.dim == 1:
            return sum(_length(M, lid) for lid in M.lines) / h + 1
        if M.dim == 2:
            A = 0.0
            for aid in M.areas:
                lps = M.loops(aid)
                A += abs(poly_area(M.loop_points(lps[0])[:, :2].tolist()))
                for lp in lps[1:]:
                    A -= abs(poly_area(M.loop_points(lp)[:, :2].tolist()))
            return A / (h * h) * 1.15
        V = 0.0
        for vid, v in M.volumes.items():
            if v.get("kind") == "extrude":
                aid = int(v.get("area") or 0)
                if aid in M.areas:
                    P = M.loop_points(M.loops(aid)[0])
                    V += abs(poly_area(P[:, :2].tolist())) * abs(_num(v.get("dz")))
            else:
                P = np.vstack([M.loop_points(M.loops(a)[0]) for a in M.volume_areas(vid) if a in M.areas])
                V += float(np.prod(P.max(0) - P.min(0))) * 0.7
        return V / h ** 3 * 1.4
    except GeometryError:
        return 0.0


def _length(M, lid):
    P = M.sample_line(lid, n=64 if M.lines[lid].get("kind") == "arc" else 1)
    return float(np.linalg.norm(np.diff(P, axis=0), axis=1).sum())


# ---------------------------------------------------------------- templates
def from_template(geo):
    """Entities that describe the current parametric shape (with the same boundary names)."""
    d3 = int(geo.get("dim", 2)) == 3
    pts, lines = [], []
    if int(geo.get("dim", 2)) == 1:
        a = float(geo.get("Lx") or 1)
        return {"points": [{"id": 1, "x": 0, "y": 0, "z": 0, "name": "x = 0"}, {"id": 2, "x": a, "y": 0, "z": 0, "name": "x = Lx"}],
                "lines": [{"id": 1, "kind": "line", "a": 1, "b": 2, "c": 0, "name": "", "S": 1}], "areas": [], "volumes": []}

    def P(x, y):
        pts.append({"id": len(pts) + 1, "x": round(float(x), 9), "y": round(float(y), 9), "z": 0, "name": ""})
        return len(pts)

    def L(a, b, name, c=None):
        e = {"id": len(lines) + 1, "kind": "arc" if c else "line", "a": a, "b": b, "c": c or 0, "name": name}
        lines.append(e)
        return e["id"]

    def circle(cx, cy, R, name):
        c = P(cx, cy)
        q = [P(cx + R, cy), P(cx, cy + R), P(cx - R, cy), P(cx, cy - R)]
        return [L(q[i], q[(i + 1) % 4], name, c) for i in range(4)]

    def polygon(xy, names):
        ids = [P(x, y) for x, y in xy]
        return [L(ids[i], ids[(i + 1) % len(ids)], names[i]) for i in range(len(ids))]

    shape = geo.get("shape", "rect")
    if shape == "rect":
        a, b = float(geo["Lx"]), float(geo["Ly"])
        outer = polygon([[0, 0], [a, 0], [a, b], [0, b]], ["y = 0", "x = Lx", "y = Ly", "x = 0"])
    elif shape == "circle":
        outer = circle(0, 0, float(geo["R"]), "Mantle" if d3 else "Circle")
    elif shape == "lshape":
        a, b, ca, cb = float(geo["Lx"]), float(geo["Ly"]), float(geo["cx"]), float(geo["cy"])
        xy = [[0, 0], [a, 0], [a, b - cb], [a - ca, b - cb], [a - ca, b], [0, b]]
        outer = polygon(xy, ["Edge %d" % (i + 1) for i in range(6)])
    else:
        xy = parse_poly(geo.get("poly", "")) or [[0, 0], [1, 0], [1, 1], [0, 1]]
        outer = polygon(xy, ["Edge %d" % (i + 1) for i in range(len(xy))])
    ids = list(outer)
    hole = geo.get("hole") or {}
    if hole.get("on") and geo.get("domain") != "exterior":
        ids += circle(float(hole["cx"]), float(hole["cy"]), float(hole["r"]), "Hole")
    areas = [{"id": 1, "lines": " ".join(map(str, ids)), "name": "z = 0" if d3 else "Domain"}]
    vols = [{"id": 1, "kind": "extrude", "area": 1, "dz": float(geo.get("H") or 1), "top": "z = H", "areas": "", "name": ""}]
    return {"points": pts, "lines": lines, "areas": areas, "volumes": vols}


# ---------------------------------------------------------------- quick shapes
def add_rectangle(geo, x0, y0, w, hgt, z=0.0, area=True, name=""):
    return _add_polygon(geo, [[x0, y0], [x0 + w, y0], [x0 + w, y0 + hgt], [x0, y0 + hgt]], z, area, name)


def add_polygon(geo, xy, z=0.0, area=True, name=""):
    return _add_polygon(geo, xy, z, area, name)


def _add_polygon(geo, xy, z, area, name):
    ids = [_add_point(geo, x, y, z) for x, y in xy]
    lids = [_add_line(geo, ids[i], ids[(i + 1) % len(ids)]) for i in range(len(ids))]
    if area:
        return _add_area(geo, lids, name)
    return None


def add_circle(geo, cx, cy, R, z=0.0, area=True, name=""):
    lids = add_arc(geo, cx, cy, R, 0, 360, z)
    if area:
        return _add_area(geo, lids, name)
    return None


def add_arc(geo, cx, cy, R, a0, a1, z=0.0):
    """Circular arc from angle a0 to a1 (degrees, counter-clockwise), split into pieces of at most 90 degrees."""
    a0, a1 = float(a0), float(a1)
    if a1 <= a0:
        a1 += 360
    span = min(a1 - a0, 360.0)
    n = max(1, int(math.ceil(span / 90.0 - 1e-9)))
    full = span >= 360 - 1e-9
    c = _add_point(geo, cx, cy, z)
    ang = [math.radians(a0 + span * k / n) for k in range(n + (0 if full else 1))]
    ids = [_add_point(geo, cx + R * math.cos(t), cy + R * math.sin(t), z) for t in ang]
    if full:
        ids.append(ids[0])
    return [_add_line(geo, ids[k], ids[k + 1], c) for k in range(n)]


def add_box(geo, x0, y0, z0, lx, ly, lz):
    """Box as 8 points, 12 lines, 6 areas and 1 volume (areas named x = .., y = .., z = ..)."""
    c = [[x0, y0], [x0 + lx, y0], [x0 + lx, y0 + ly], [x0, y0 + ly]]
    lo = [_add_point(geo, x, y, z0) for x, y in c]
    hi = [_add_point(geo, x, y, z0 + lz) for x, y in c]
    bl = [_add_line(geo, lo[i], lo[(i + 1) % 4]) for i in range(4)]
    tl = [_add_line(geo, hi[i], hi[(i + 1) % 4]) for i in range(4)]
    vl = [_add_line(geo, lo[i], hi[i]) for i in range(4)]

    def g(v):
        return ("%.6g" % v).replace("-0", "0") if abs(v) > 1e-12 else "0"
    names = ["y = %s" % g(y0), "x = %s" % g(x0 + lx), "y = %s" % g(y0 + ly), "x = %s" % g(x0)]
    areas = [_add_area(geo, bl, "z = %s" % g(z0)), _add_area(geo, tl, "z = %s" % g(z0 + lz))]
    for i in range(4):
        areas.append(_add_area(geo, [bl[i], vl[(i + 1) % 4], tl[i], vl[i]], names[i]))
    return add_volume(geo, areas)


def add_extrusion(geo, area, dz, top=""):
    vols = geo.setdefault("volumes", [])
    v = {"id": next_id(vols), "kind": "extrude", "area": int(area), "dz": float(dz), "top": top or "", "areas": "", "name": ""}
    vols.append(v)
    return v["id"]


def add_volume(geo, areas, name=""):
    vols = geo.setdefault("volumes", [])
    v = {"id": next_id(vols), "kind": "areas", "areas": " ".join(map(str, areas)), "area": 0, "dz": 0, "top": "", "name": name}
    vols.append(v)
    return v["id"]


def _add_point(geo, x, y, z=0.0):
    pts = geo.setdefault("points", [])
    for p in pts:  # reuse a point at the same place, so shapes connect
        if abs(_num(p["x"]) - x) < 1e-9 and abs(_num(p["y"]) - y) < 1e-9 and abs(_num(p.get("z")) - z) < 1e-9:
            return int(p["id"])
    p = {"id": next_id(pts), "x": round(float(x), 9), "y": round(float(y), 9), "z": round(float(z), 9), "name": ""}
    pts.append(p)
    return p["id"]


def _add_line(geo, a, b, c=None):
    lines = geo.setdefault("lines", [])
    for l in lines:  # reuse an identical line
        if l.get("kind", "line") == ("arc" if c else "line") and {int(l["a"]), int(l["b"])} == {a, b} and (not c or int(l.get("c") or 0) == c):
            return int(l["id"])
    l = {"id": next_id(lines), "kind": "arc" if c else "line", "a": a, "b": b, "c": c or 0, "name": "", "S": 1}
    lines.append(l)
    return l["id"]


def _add_area(geo, lids, name=""):
    areas = geo.setdefault("areas", [])
    for a in areas:  # reuse an area with the same lines (a face shared by two volumes)
        try:
            if set(id_list(a.get("lines"))) == set(lids):
                return int(a["id"])
        except GeometryError:
            pass
    a = {"id": next_id(areas), "lines": " ".join(map(str, lids)), "name": name}
    areas.append(a)
    return a["id"]


def delete(geo, kind, eid):
    """Delete an entity and everything that depends on it. Returns the number of entities removed."""
    removed = 0
    eid = int(eid)
    order = ["points", "lines", "areas", "volumes"]
    gone = {k: set() for k in order}
    gone[kind].add(eid)
    for k in order[order.index(kind):]:
        keep = []
        for e in geo.get(k) or []:
            i = int(e["id"])
            dead = i in gone[k]
            if k == "lines":
                dead |= bool({int(e.get("a") or 0), int(e.get("b") or 0)} & gone["points"]) or \
                    (e.get("kind") == "arc" and int(e.get("c") or 0) in gone["points"])
            elif k == "areas":
                try:
                    dead |= bool(set(id_list(e.get("lines"))) & gone["lines"])
                except GeometryError:
                    pass
            elif k == "volumes":
                try:
                    ar = [int(e.get("area") or 0)] if e.get("kind") == "extrude" else id_list(e.get("areas"))
                    dead |= bool(set(ar) & gone["areas"])
                except GeometryError:
                    pass
            if dead:
                gone[k].add(i)
                removed += 1
            else:
                keep.append(e)
        geo[k] = keep
    return removed


# ---------------------------------------------------------------- meshing
def _gmsh():
    try:
        import gmsh
    except ImportError as e:  # pragma: no cover - depends on the installation
        raise GeometryError("Free geometry needs the gmsh package. Install it with:  .venv\\Scripts\\python.exe -m pip install gmsh  (%s)" % e)
    return gmsh


def mesh(geo):
    """Mesh the entities with gmsh. Returns a Mesh like mesh2d / mesh3d do."""
    errs = check(geo)
    if errs:
        raise GeometryError(errs[0])
    if int(geo.get("dim", 2)) == 1:
        return mesh1d(geo)
    gmsh = _gmsh()
    with _LOCK:
        try:
            gmsh.initialize(interruptible=False)
        except TypeError:  # older gmsh
            gmsh.initialize()
        try:
            gmsh.option.setNumber("General.Terminal", 0)
            gmsh.option.setNumber("General.Verbosity", 1)
            gmsh.model.add("sienna")
            return _build(gmsh, geo)
        finally:
            gmsh.finalize()


def mesh1d(geo):
    """Duct network: every line is split into pieces of at most h; shared points join the ducts."""
    M = Model(geo)
    h = max(_num(geo.get("h"), 0.1), 1e-6)
    X, segs, S, line_of = [], [], [], []
    node_of_point = {}

    def pnode(pid):
        if pid not in node_of_point:
            node_of_point[pid] = len(X)
            X.append(M.points[pid])
        return node_of_point[pid]

    for lid in sorted(M.lines):
        l = M.lines[lid]
        L = _length(M, lid)
        n = max(1, int(math.ceil(L / h - 1e-9)))
        P = M.sample_line(lid, n=n)
        ids = [pnode(int(l["a"]))]
        for q in P[1:-1]:
            ids.append(len(X))
            X.append(q)
        ids.append(pnode(int(l["b"])))
        for k in range(n):
            segs.append((ids[k], ids[k + 1]))
            S.append(max(_num(l.get("S"), 1.0), 1e-12))
            line_of.append(lid)
    X = np.array(X, float)
    segs = np.array(segs, int)
    deg = np.bincount(segs.ravel(), minlength=len(X))
    ends = [(pid, node) for pid, node in sorted(node_of_point.items()) if deg[node] == 1]
    groups = _group_ids([M.point_name(pid) for pid, _ in ends])
    bnodes = np.array([node for _, node in ends], int)
    bgroup = np.array([groups.index(M.point_name(pid)) for pid, _ in ends], int)
    S = np.array(S)
    Sn = np.zeros(len(X))
    np.maximum.at(Sn, segs[:, 0], S)
    np.maximum.at(Sn, segs[:, 1], S)
    return Mesh(dim=1, nodes=X, nn=len(X), segs=segs, ne=len(segs), S=S, bnodes=bnodes, bS=Sn[bnodes], bgroup=bgroup,
                groups=groups, h=h, outer=None, holes=[], free=True, line_of=np.array(line_of, int))


def _build(gmsh, geo):
    M = Model(geo)
    h = max(_num(geo.get("h"), 0.1), 1e-6)
    G = gmsh.model.geo
    used = set()
    for aid in M.areas:
        for lp in M.loops(aid):
            for s in lp:
                l = M.lines[abs(s)]
                used |= {int(l["a"]), int(l["b"])} | ({int(l["c"])} if l.get("kind") == "arc" else set())
    for pid in sorted(used):
        x, y, z = M.points[pid]
        G.addPoint(x, y, z, h, pid)
    line_tag = {}
    for lid in sorted({abs(s) for aid in M.areas for lp in M.loops(aid) for s in lp}):
        l = M.lines[lid]
        if l.get("kind") == "arc":
            line_tag[lid] = G.addCircleArc(int(l["a"]), int(l["c"]), int(l["b"]), lid)
        else:
            line_tag[lid] = G.addLine(int(l["a"]), int(l["b"]), lid)
    surf = {}
    loop_tag = 0
    for aid in sorted(M.areas):
        lps = M.loops(aid)
        tags = []
        for lp in lps:
            loop_tag += 1
            tags.append(G.addCurveLoop(lp, loop_tag))
        flat = all(planar(M.loop_points(lp)) for lp in lps)
        surf[aid] = G.addPlaneSurface(tags, aid) if (flat or M.dim == 2) else G.addSurfaceFilling(tags[:1], aid)
    # names: curve tag -> group (2D), surface tag -> group (3D)
    cname = {lid: M.line_name(lid) for lid in line_tag}
    sname = {surf[aid]: M.area_name(aid) for aid in surf}
    vols = []
    if M.dim == 3:
        stag = 0
        for vid in sorted(M.volumes):
            v = M.volumes[vid]
            if v.get("kind") == "extrude":
                aid = int(v["area"])
                out = G.extrude([(2, surf[aid])], 0, 0, _num(v.get("dz")))
                top = out[0][1]
                vols.append(out[1][1])
                sname[top] = str(v.get("top") or "").strip() or "%s top" % M.area_name(aid)
                sides = [t for d, t in out[2:] if d == 2]
                curves = [abs(s) for lp in M.loops(aid) for s in lp]
                for c, sd in zip(curves, sides):
                    sname[sd] = cname[c]
            else:
                stag += 1
                sl = G.addSurfaceLoop([surf[a] for a in M.volume_areas(vid)], 100000 + stag)
                vols.append(G.addVolume([sl], vid + 100000))
    G.synchronize()
    gmsh.option.setNumber("Mesh.MeshSizeMax", h)
    gmsh.option.setNumber("Mesh.MeshSizeMin", h * 0.2)
    gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 0)
    gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 1)
    gmsh.option.setNumber("Mesh.Algorithm", 6)
    gmsh.option.setNumber("Mesh.Algorithm3D", 1)
    gmsh.option.setNumber("Mesh.ElementOrder", 1)
    gmsh.option.setNumber("Mesh.Optimize", 1)
    gmsh.model.mesh.generate(M.dim)
    tags, coords, _ = gmsh.model.mesh.getNodes()
    X = coords.reshape(-1, 3)
    idx = np.full(int(tags.max()) + 1, -1)
    idx[tags.astype(int)] = np.arange(len(tags))
    if M.dim == 2:
        return _collect2d(gmsh, X, idx, cname, h)
    return _collect3d(gmsh, X, idx, sname, vols, h)


def _elements(gmsh, dim, tag, etype, nper, idx):
    types, _, nodes = gmsh.model.mesh.getElements(dim, tag)
    for t, n in zip(types, nodes):
        if t == etype:
            return idx[n.astype(int)].reshape(-1, nper)
    return np.zeros((0, nper), int)


def _compact(X, cells):
    used = np.unique(np.concatenate([c.ravel() for c in cells]))
    remap = -np.ones(len(X), int)
    remap[used] = np.arange(len(used))
    return X[used], [remap[c] if c.size else c for c in cells]


def _group_ids(names):
    groups = []
    for n in names:
        if n not in groups:
            groups.append(n)
    return groups


def _collect2d(gmsh, X, idx, cname, h):
    tris = np.vstack([_elements(gmsh, 2, t, 2, 3, idx) for _, t in gmsh.model.getEntities(2)])
    segs, sg = [], []
    groups = _group_ids([cname[c] for c in sorted(cname)])
    for _, c in gmsh.model.getEntities(1):
        e = _elements(gmsh, 1, c, 1, 2, idx)
        segs.append(e)
        sg.append(np.full(len(e), groups.index(cname.get(c, "Line %d" % c))))
    segs = np.vstack(segs) if segs else np.zeros((0, 2), int)
    sg = np.concatenate(sg) if sg else np.zeros(0, int)
    X, (tris, segs) = _compact(X[:, :2], [tris, segs])
    x0, y0 = X[tris[:, 0], 0], X[tris[:, 0], 1]
    ar = (X[tris[:, 1], 0] - x0) * (X[tris[:, 2], 1] - y0) - (X[tris[:, 2], 0] - x0) * (X[tris[:, 1], 1] - y0)
    tris[ar < 0] = tris[ar < 0][:, [0, 2, 1]]
    E = np.vstack([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]])
    key = np.sort(E, 1)
    _, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    bedges = E[cnt[inv.ravel()] == 1]
    lookup = {tuple(k): g for k, g in zip(np.sort(segs, 1).tolist(), sg.tolist())}
    bgroup = np.array([lookup.get(tuple(sorted(e)), -1) for e in bedges.tolist()], int)
    if (bgroup < 0).any():
        raise GeometryError("internal: boundary edge without a line")
    # keep only groups that are on the boundary, in their original order
    present = [g for g in range(len(groups)) if (bgroup == g).any()]
    remap = {g: i for i, g in enumerate(present)}
    bgroup = np.array([remap[g] for g in bgroup], int)
    groups = [groups[g] for g in present]
    bem = np.column_stack([X[bedges[:, 0]], X[bedges[:, 1]], bgroup])
    return Mesh(dim=2, nodes=X, nn=len(X), tris=tris, ne=len(tris), bedges=bedges, bgroup=bgroup, groups=groups,
                outer=None, holes=[], bem=bem, h=h, nb_boundary=len(bedges), free=True)


def _collect3d(gmsh, X, idx, sname, vols, h):
    tets = np.vstack([_elements(gmsh, 3, v, 4, 4, idx) for v in vols])
    ftri, fg = [], []
    names = []
    for _, s in gmsh.model.getEntities(2):
        e = _elements(gmsh, 2, s, 2, 3, idx)
        nm = sname.get(s, "Area %d" % s)
        if nm not in names:
            names.append(nm)
        ftri.append(e)
        fg.append(np.full(len(e), names.index(nm)))
    ftri = np.vstack(ftri)
    fg = np.concatenate(fg)
    X, (tets, ftri) = _compact(X, [tets, ftri])
    # boundary faces of the tetrahedra, oriented outward
    Fc = np.vstack([tets[:, [0, 1, 2]], tets[:, [0, 1, 3]], tets[:, [0, 2, 3]], tets[:, [1, 2, 3]]])
    opp = np.concatenate([tets[:, 3], tets[:, 2], tets[:, 1], tets[:, 0]])
    key = np.sort(Fc, 1)
    _, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    b = cnt[inv.ravel()] == 1
    F, O = Fc[b], opp[b]
    p0, p1, p2 = X[F[:, 0]], X[F[:, 1]], X[F[:, 2]]
    nrm = np.cross(p1 - p0, p2 - p0)
    flip = ((X[O] - p0) * nrm).sum(1) > 0
    F[flip] = F[flip][:, [0, 2, 1]]
    lookup = {tuple(k): g for k, g in zip(np.sort(ftri, 1).tolist(), fg.tolist())}
    bgroup = np.array([lookup.get(tuple(sorted(f)), -1) for f in F.tolist()], int)
    if (bgroup < 0).any():
        raise GeometryError("internal: boundary face without an area")
    present = [g for g in range(len(names)) if (bgroup == g).any()]
    remap = {g: i for i, g in enumerate(present)}
    bgroup = np.array([remap[g] for g in bgroup], int)
    groups = [names[g] for g in present]
    return Mesh(dim=3, nodes=X, nn=len(X), tets=tets, ne=len(tets), bfaces=F, bgroup=bgroup, groups=groups,
                h=h, outer=None, holes=[], free=True)


# ---------------------------------------------------------------- drawing
def preview(geo):
    """Polylines and labels for drawing the entities (works also when the geometry is incomplete)."""
    M = Model(geo)
    out = {"points": [], "lines": [], "areas": [], "errors": []}
    for pid, p in M.points.items():
        out["points"].append((pid, p))
    for lid in M.lines:
        try:
            out["lines"].append((lid, M.sample_line(lid, n=None if M.lines[lid].get("kind") == "arc" else 1), M.line_name(lid)))
        except GeometryError as e:
            out["errors"].append(str(e))
    for aid in M.areas:
        try:
            out["areas"].append((aid, [M.loop_points(lp) for lp in M.loops(aid)], M.area_name(aid)))
        except GeometryError as e:
            out["errors"].append(str(e))
    return out
