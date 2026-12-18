"""Geometry outlines and meshing.

2D: boundary points at spacing h, an interior hexagonal lattice, Delaunay
triangulation, and removal of triangles outside the domain.
3D: the 2D mesh is extruded in z into prisms, each split into 3 tetrahedra.
"""
import math
import re

import numpy as np
from scipy.spatial import Delaunay, cKDTree

TAU = 2 * math.pi


class Mesh:
    """Plain container for mesh data (attributes are set by the meshers)."""

    def __init__(self, **kw):
        self.__dict__.update(kw)


# ---------------------------------------------------------------- outlines
def parse_poly(s):
    pts = []
    for t in re.split(r"[;\n]+", str(s or "")):
        v = [x for x in re.split(r"[\s,]+", t.strip()) if x]
        try:
            if len(v) >= 2:
                x, y = float(v[0]), float(v[1])
                if math.isfinite(x) and math.isfinite(y):
                    pts.append([x, y])
        except ValueError:
            pass
    return pts


def poly_area(p):
    a = 0.0
    for i in range(len(p)):
        q = p[(i + 1) % len(p)]
        a += p[i][0] * q[1] - q[0] * p[i][1]
    return a / 2


def in_poly(x, y, poly):
    """Even-odd point-in-polygon test, vectorised over x and y."""
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    P = np.asarray(poly, float)
    inside = np.zeros(np.broadcast(x, y).shape, bool)
    xj, yj = P[-1]
    for xi, yi in P:
        cond = (yi > y) != (yj > y)
        with np.errstate(divide="ignore", invalid="ignore"):
            xc = (xj - xi) * (y - yi) / (yj - yi) + xi
        inside ^= cond & (x < xc)
        xj, yj = xi, yi
    return inside


def seg_dist(px, py, ax, ay, bx, by):
    """Distance from points p to segments a-b (all arrays broadcast)."""
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(L > 0, ((px - ax) * dx + (py - ay) * dy) / L, 0.0)
    t = np.clip(t, 0, 1)
    return np.hypot(ax + t * dx - px, ay + t * dy - py)


def outline(geo):
    """Loops of geometric edges; each edge carries a boundary group name."""
    d3 = int(geo.get("dim", 2)) == 3
    h = float(geo["h"])
    loops = []
    shape = geo.get("shape", "rect")
    if shape == "rect":
        a, b = float(geo["Lx"]), float(geo["Ly"])
        loops.append({"pts": [[0, 0], [a, 0], [a, b], [0, b]], "names": ["y = 0", "x = Lx", "y = Ly", "x = 0"], "curved": False})
    elif shape == "circle":
        R = float(geo["R"])
        n = max(12, math.ceil(TAU * R / h))
        pts = [[R * math.cos(TAU * i / n), R * math.sin(TAU * i / n)] for i in range(n)]
        loops.append({"pts": pts, "names": ["Mantle" if d3 else "Circle"] * n, "curved": True})
    elif shape == "lshape":
        a, b, ca, cb = float(geo["Lx"]), float(geo["Ly"]), float(geo["cx"]), float(geo["cy"])
        pts = [[0, 0], [a, 0], [a, b - cb], [a - ca, b - cb], [a - ca, b], [0, b]]
        loops.append({"pts": pts, "names": ["Edge %d" % (i + 1) for i in range(len(pts))], "curved": False})
    else:
        pts = parse_poly(geo.get("poly", ""))
        if len(pts) < 3:
            pts = [[0, 0], [1, 0], [1, 1], [0, 1]]
        names = ["Edge %d" % (i + 1) for i in range(len(pts))]
        if poly_area(pts) < 0:  # make counter-clockwise, keep each edge's name
            pts = pts[::-1]
            names = names[:-1][::-1] + names[-1:]
        loops.append({"pts": pts, "names": names, "curved": False})
    hole = geo.get("hole") or {}
    if hole.get("on") and geo.get("domain") != "exterior":
        R = float(hole["r"])
        n = max(10, math.ceil(TAU * R / h))
        pts = [[float(hole["cx"]) + R * math.cos(-TAU * i / n), float(hole["cy"]) + R * math.sin(-TAU * i / n)] for i in range(n)]
        loops.append({"pts": pts, "names": ["Hole"] * n, "curved": True, "hole": True})
    return loops


# ---------------------------------------------------------------- 2D mesher
def mesh2d(geo):
    h = max(1e-6, float(geo["h"]))
    loops = outline(geo)
    groups = []

    def gid(name):
        if name not in groups:
            groups.append(name)
        return groups.index(name)

    X, Y, bseg = [], [], []  # boundary segments [i, j, group, loop]
    for li, L in enumerate(loops):
        start = len(X)
        P = L["pts"]
        for e in range(len(P)):
            a, b = P[e], P[(e + 1) % len(P)]
            g = gid(L["names"][e])
            n = 1 if L["curved"] else max(1, math.ceil(math.hypot(b[0] - a[0], b[1] - a[1]) / h))
            for k in range(n):
                X.append(a[0] + (b[0] - a[0]) * k / n)
                Y.append(a[1] + (b[1] - a[1]) * k / n)
                bseg.append([len(X) - 1, -1, g, li])
        for s in range(start, len(X)):
            bseg[s][1] = s + 1 if s + 1 < len(X) else start
    nb = len(X)
    bseg = np.array(bseg, int)
    X = np.array(X)
    Y = np.array(Y)
    outer = loops[0]["pts"]
    holes = [l["pts"] for l in loops if l.get("hole")]

    def inside(x, y):
        r = in_poly(x, y, outer)
        for hp in holes:
            r &= ~in_poly(x, y, hp)
        return r

    sax, say, sbx, sby = X[bseg[:, 0]], Y[bseg[:, 0]], X[bseg[:, 1]], Y[bseg[:, 1]]
    op = np.array(outer, float)
    minx, miny = op.min(0)
    maxx, maxy = op.max(0)
    # interior hexagonal lattice, kept at least 0.55 h away from the boundary
    dy = h * math.sqrt(3) / 2
    ys = np.arange(miny + dy * 0.5, maxy, dy)
    cand = []
    for row, y in enumerate(ys):
        xs = np.arange(minx + (h * 0.5 if row % 2 else 0) + h * 0.25, maxx, h)
        cand.append(np.column_stack([xs, np.full(xs.shape, y)]))
    cand = np.vstack(cand) if cand else np.zeros((0, 2))
    if len(cand):
        cand = cand[inside(cand[:, 0], cand[:, 1])]
    if len(cand):
        mid = np.column_stack([(sax + sbx) / 2, (say + sby) / 2])
        half = 0.5 * np.hypot(sbx - sax, sby - say).max()
        tree = cKDTree(mid)
        near = tree.query_ball_point(cand, r=0.55 * h + half + 1e-12)
        ok = np.ones(len(cand), bool)
        for i, lst in enumerate(near):
            if lst:
                l = np.asarray(lst)
                if (seg_dist(cand[i, 0], cand[i, 1], sax[l], say[l], sbx[l], sby[l]) < 0.55 * h).any():
                    ok[i] = False
        cand = cand[ok]
    PX = np.concatenate([X, cand[:, 0]])
    PY = np.concatenate([Y, cand[:, 1]])
    tri = Delaunay(np.column_stack([PX, PY])).simplices
    x0, y0 = PX[tri[:, 0]], PY[tri[:, 0]]
    ar = (PX[tri[:, 1]] - x0) * (PY[tri[:, 2]] - y0) - (PX[tri[:, 2]] - x0) * (PY[tri[:, 1]] - y0)
    tri[ar < 0] = tri[ar < 0][:, [0, 2, 1]]  # counter-clockwise
    ar = np.abs(ar)
    cx, cy = PX[tri].mean(1), PY[tri].mean(1)
    tri = tri[(ar > 1e-12 * h * h) & inside(cx, cy)]
    # drop unused nodes
    used = np.unique(tri)
    remap = -np.ones(len(PX), int)
    remap[used] = np.arange(len(used))
    nodes = np.column_stack([PX[used], PY[used]])
    T = remap[tri]
    # boundary edges = edges with one triangle; (a, b) is counter-clockwise for the owner
    E = np.vstack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    key = np.sort(E, 1)
    _, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    bedges = E[cnt[inv.ravel()] == 1]
    mx = nodes[bedges, 0].mean(1)
    my = nodes[bedges, 1].mean(1)
    bgroup = np.zeros(len(bedges), int)
    for c0 in range(0, len(bedges), 256):
        sl = slice(c0, c0 + 256)
        d = seg_dist(mx[sl, None], my[sl, None], sax[None], say[None], sbx[None], sby[None])
        bgroup[sl] = bseg[d.argmin(1), 2]
    # discrete segments of the outer loop for the BEM (counter-clockwise => outward normal (dy, -dx))
    m0 = bseg[:, 3] == 0
    bem = np.column_stack([sax[m0], say[m0], sbx[m0], sby[m0], bseg[m0, 2]])
    return Mesh(dim=2, nodes=nodes, nn=len(nodes), tris=T, ne=len(T), bedges=bedges, bgroup=bgroup,
                groups=groups, outer=outer, holes=holes, bem=bem, h=h, nb_boundary=nb)


# ---------------------------------------------------------------- 3D mesher
def mesh3d(geo):
    m2 = mesh2d(dict(geo, dim=3))
    H = float(geo["H"])
    h = float(geo["h"])
    nz = max(1, math.ceil(H / h))
    nb = m2.nn
    zl = H * np.arange(nz + 1) / nz
    nodes = np.column_stack([np.tile(m2.nodes, (nz + 1, 1)), np.repeat(zl, nb)])
    t = np.sort(m2.tris, 1)
    tets = []
    for l in range(nz):
        b = l * nb + t
        tp = b + nb
        tets.append(np.column_stack([b[:, 0], b[:, 1], b[:, 2], tp[:, 2]]))
        tets.append(np.column_stack([b[:, 0], b[:, 1], tp[:, 2], tp[:, 1]]))
        tets.append(np.column_stack([b[:, 0], tp[:, 1], tp[:, 2], tp[:, 0]]))
    tets = np.vstack(tets)
    groups = list(m2.groups) + ["z = 0", "z = H"]
    gB, gT = len(groups) - 2, len(groups) - 1
    faces, fnorm, fgroup = [], [], []
    tr = m2.tris
    faces.append(tr); fnorm.append(np.tile([0, 0, -1.0], (len(tr), 1))); fgroup.append(np.full(len(tr), gB))
    faces.append(tr + nz * nb); fnorm.append(np.tile([0, 0, 1.0], (len(tr), 1))); fgroup.append(np.full(len(tr), gT))
    a, b = m2.bedges[:, 0], m2.bedges[:, 1]
    nx = m2.nodes[b, 1] - m2.nodes[a, 1]
    ny = -(m2.nodes[b, 0] - m2.nodes[a, 0])
    lo, hi = np.minimum(a, b), np.maximum(a, b)
    nrm = np.column_stack([nx, ny, np.zeros_like(nx)])
    for l in range(nz):
        L0, L1 = l * nb, (l + 1) * nb
        faces.append(np.column_stack([L0 + lo, L0 + hi, L1 + hi])); fnorm.append(nrm); fgroup.append(m2.bgroup)
        faces.append(np.column_stack([L0 + lo, L1 + hi, L1 + lo])); fnorm.append(nrm); fgroup.append(m2.bgroup)
    F = np.vstack(faces)
    N = np.vstack(fnorm)
    G = np.concatenate(fgroup)
    p0, p1, p2 = nodes[F[:, 0]], nodes[F[:, 1]], nodes[F[:, 2]]
    cr = np.cross(p1 - p0, p2 - p0)
    flip = (cr * N).sum(1) < 0
    F[flip] = F[flip][:, [0, 2, 1]]  # outward orientation
    return Mesh(dim=3, nodes=nodes, nn=len(nodes), tets=tets, ne=len(tets), bfaces=F, bgroup=G, groups=groups,
                base=m2, nb=nb, nz=nz, zl=zl, H=H, h=h, outer=m2.outer, holes=m2.holes)


def is_free(geo):
    return geo.get("shape") == "free" or int(geo.get("dim", 2)) == 1


def make_mesh(geo):
    from . import geometry
    if is_free(geo):
        g = geo if geo.get("shape") == "free" else dict(geo, **geometry.from_template(geo))
        return geometry.mesh(g)
    return mesh3d(geo) if int(geo.get("dim", 2)) == 3 else mesh2d(geo)


def n_boundary(mesh, exterior):
    if mesh.dim == 1:
        return len(mesh.bnodes)
    if mesh.dim == 2:
        return len(mesh.bem) if exterior else len(mesh.bgroup)
    return len(mesh.bgroup)


def mesh_estimate(geo):
    """Rough number of nodes, used to refuse meshes that would be too large."""
    h = max(float(geo["h"]), 1e-6)
    s = geo.get("shape")
    if is_free(geo):
        from . import geometry
        g = geo if s == "free" else dict(geo, **geometry.from_template(geo))
        return geometry.estimate(g)
    if s == "rect":
        A = float(geo["Lx"]) * float(geo["Ly"])
    elif s == "circle":
        A = math.pi * float(geo["R"]) ** 2
    elif s == "lshape":
        A = float(geo["Lx"]) * float(geo["Ly"]) - float(geo["cx"]) * float(geo["cy"])
    else:
        A = abs(poly_area(parse_poly(geo.get("poly"))))
    n2 = A / (h * h) * 1.15
    return n2 * (float(geo["H"]) / h + 1) if int(geo.get("dim", 2)) == 3 else n2


# ---------------------------------------------------------------- point location
def _cells(mesh):
    return mesh.segs if mesh.dim == 1 else mesh.tris if mesh.dim == 2 else mesh.tets


def _bary(mesh, p, cand):
    """Barycentric weights of point p in the elements cand, (k, nen)."""
    X = mesh.nodes
    E = _cells(mesh)[cand]
    if mesh.dim == 1:
        a, b = X[E[:, 0]], X[E[:, 1]]
        d = b - a
        t = ((p[:len(a[0])] - a) * d).sum(1) / np.maximum((d * d).sum(1), 1e-300)
        off = np.linalg.norm(a + t[:, None] * d - p[:len(a[0])], axis=1) / np.sqrt(np.maximum((d * d).sum(1), 1e-300))
        return np.column_stack([1 - t, t]), off
    nd = mesh.dim
    V = X[E][:, :, :nd]
    T = np.transpose(V[:, 1:] - V[:, :1], (0, 2, 1))  # (k, nd, nd)
    rhs = (np.asarray(p[:nd], float) - V[:, 0])[..., None]
    with np.errstate(all="ignore"):
        l = np.linalg.solve(T, rhs)[..., 0]
    w = np.column_stack([1 - l.sum(1), l])
    return w, None


def _search(mesh, p, k=24):
    """Element and weights for point p; checks the k elements with the nearest centroids first."""
    from scipy.spatial import cKDTree
    E = _cells(mesh)
    tree = getattr(mesh, "_ctree", None)
    if tree is None:
        tree = cKDTree(mesh.nodes[E].mean(1))
        mesh._ctree = tree
    p = np.asarray(p, float)
    q = np.zeros(mesh.nodes.shape[1])
    q[:min(len(p), len(q))] = p[:len(q)]
    for kk in (min(k, len(E)), len(E)):
        _, cand = tree.query(q, k=kk)
        cand = np.atleast_1d(cand)
        w, off = _bary(mesh, q, cand)
        if mesh.dim == 1:
            bad = np.maximum(np.maximum(-w[:, 0], -w[:, 1]), 0) + off
        else:
            bad = np.nan_to_num((-w).max(1), nan=1e9)
        j = int(bad.argmin())
        if bad[j] <= 1e-9 or kk == len(E):
            return int(cand[j]), w[j], float(bad[j])
    return int(cand[j]), w[j], float(bad[j])  # pragma: no cover


def locate(mesh, p):
    """Element nodes and interpolation weights at point p. Returns dict(nodes, w, outside)."""
    if mesh.dim == 3 and getattr(mesh, "base", None) is None or mesh.dim == 1:
        e, w, bd = _search(mesh, p)
        outside = False
        if bd > 1e-9:
            w = np.maximum(w, 0)
            w /= w.sum()
            outside = bd > 0.05
        return {"nodes": _cells(mesh)[e].copy(), "w": w, "outside": outside}
    if mesh.dim == 2:
        X = mesh.nodes
        T = mesh.tris
        x1, y1 = X[T[:, 0], 0], X[T[:, 0], 1]
        x2, y2 = X[T[:, 1], 0], X[T[:, 1], 1]
        x3, y3 = X[T[:, 2], 0], X[T[:, 2], 1]
        d = (y2 - y3) * (x1 - x3) + (x3 - x2) * (y1 - y3)
        l1 = ((y2 - y3) * (p[0] - x3) + (x3 - x2) * (p[1] - y3)) / d
        l2 = ((y3 - y1) * (p[0] - x3) + (x1 - x3) * (p[1] - y3)) / d
        l3 = 1 - l1 - l2
        out = np.maximum(np.maximum(-l1, -l2), -l3)
        e = int(out.argmin())
        w = np.array([l1[e], l2[e], l3[e]])
        bd = out[e]
        outside = False
        if bd > 1e-9:
            w = np.maximum(w, 0)
            w /= w.sum()
            outside = bd > 0.05
        return {"nodes": T[e].copy(), "w": w, "outside": outside}
    b2 = locate(mesh.base, p)
    z = p[2] if len(p) > 2 else 0.0
    l = 0
    while l < mesh.nz - 1 and z > mesh.zl[l + 1]:
        l += 1
    z0, z1 = mesh.zl[l], mesh.zl[l + 1]
    t = min(1.0, max(0.0, (z - z0) / (z1 - z0)))
    nodes = np.concatenate([l * mesh.nb + b2["nodes"], (l + 1) * mesh.nb + b2["nodes"]])
    w = np.concatenate([b2["w"] * (1 - t), b2["w"] * t])
    return {"nodes": nodes, "w": w, "outside": b2["outside"] or z < -1e-9 or z > mesh.H + 1e-9}


def contains(mesh, pts, tol=1e-9):
    """True for the points (k, 2 or 3) that lie inside the meshed domain (1D: on a duct)."""
    pts = np.atleast_2d(np.asarray(pts, float))
    if mesh.dim == 2:  # even-odd rule over all boundary edges
        X = mesh.nodes
        a, b = X[mesh.bedges[:, 0]], X[mesh.bedges[:, 1]]
        x, y = pts[:, 0][:, None], pts[:, 1][:, None]
        out = np.zeros(len(pts), bool)
        for c0 in range(0, len(a), 2048):
            ax, ay, bx, by = a[c0:c0 + 2048, 0], a[c0:c0 + 2048, 1], b[c0:c0 + 2048, 0], b[c0:c0 + 2048, 1]
            cond = (ay > y) != (by > y)
            with np.errstate(divide="ignore", invalid="ignore"):
                xc = (bx - ax) * (y - ay) / (by - ay) + ax
            out ^= (cond & (x < xc)).sum(1) % 2 == 1
        return out
    res = np.zeros(len(pts), bool)
    for i, p in enumerate(pts):
        _, _, bd = _search(mesh, p)
        res[i] = bd <= (1e-3 if mesh.dim == 1 else tol)
    return res
