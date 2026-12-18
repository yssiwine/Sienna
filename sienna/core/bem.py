"""Boundary element method for exterior radiation and scattering.

Direct collocation with constant elements (line segments in 2D, triangles in
3D), CHIEF points against irregular frequencies. Time convention e^{+iωt}:
  2D: G = −i/4 H₀⁽²⁾(kr),  3D: G = e^{−ikr}/(4πr)
Boundary integral equation at a smooth boundary point x:
  p(x)/2 = p_inc(x) + ∫ (∂G/∂n_y p − G ∂p/∂n_y) dS_y
with the normal n pointing out of the body into the fluid.
"""
import numpy as np
from scipy.special import j0, j1, y0, y1

from .materials import TAU, material
from .mesh import make_mesh, contains
from .signals import freq_list
from .fem import bc_impedance

F4PI = 1 / (4 * np.pi)

# ---------------------------------------------------------------- quadrature rules on reference elements
_GL = {n: np.polynomial.legendre.leggauss(n) for n in (2, 4, 8)}


def _line_rule(n, sub=1):
    """Composite Gauss rule on [0, 1]: points t and weights (sum 1)."""
    x, w = _GL[n]
    t = np.concatenate([(k + (x + 1) / 2) / sub for k in range(sub)])
    ww = np.concatenate([w / 2 / sub for _ in range(sub)])
    return t, ww


_TRI1 = (np.array([[1 / 3, 1 / 3]]), np.array([1.0]))
_TRI3 = (np.array([[1 / 6, 1 / 6], [2 / 3, 1 / 6], [1 / 6, 2 / 3]]), np.array([1 / 3, 1 / 3, 1 / 3]))
_a, _b, _c, _d = 0.0597158717, 0.4701420641, 0.7974269853, 0.1012865073
_TRI7 = (np.array([[1 / 3, 1 / 3], [_a, _b], [_b, _a], [_b, _b], [_c, _d], [_d, _c], [_d, _d]]),
         np.array([0.225, 0.1323941527, 0.1323941527, 0.1323941527, 0.1259391805, 0.1259391805, 0.1259391805]))


def _tri_composite(rule, level):
    """Rule repeated on the 4^level sub-triangles of the reference triangle."""
    tris = [np.array([[0.0, 0.0], [1.0, 0.0], [0.0, 1.0]])]
    for _ in range(level):
        nt = []
        for T in tris:
            m01, m12, m20 = (T[0] + T[1]) / 2, (T[1] + T[2]) / 2, (T[2] + T[0]) / 2
            nt += [np.array([T[0], m01, m20]), np.array([m01, T[1], m12]), np.array([m20, m12, T[2]]), np.array([m01, m12, m20])]
        tris = nt
    P, W = [], []
    for T in tris:
        for (s, t), w in zip(*rule):
            P.append(T[0] + s * (T[1] - T[0]) + t * (T[2] - T[0]))
            W.append(w / len(tris))
    return np.array(P), np.array(W)


_TRI7_16 = _tri_composite(_TRI7, 2)
_TRI7_64 = _tri_composite(_TRI7, 3)

# tiers: (minimum distance / element size, rule)
_TIERS_2D = [(5.0, _line_rule(2)), (1.5, _line_rule(4)), (0.8, _line_rule(8)), (0.0, _line_rule(8, 8))]
_TIERS_3D = [(5.0, _TRI1), (2.0, _TRI3), (1.2, _TRI7), (0.4, _TRI7_16), (0.0, _TRI7_64)]


# ---------------------------------------------------------------- elements
class Elements:
    def __init__(self, mesh):
        self.dim = mesh.dim
        if mesh.dim == 2:
            s = mesh.bem
            self.a = np.column_stack([s[:, 0], s[:, 1]])
            self.b = np.column_stack([s[:, 2], s[:, 3]])
            d = self.b - self.a
            self.L = np.hypot(d[:, 0], d[:, 1])
            self.n = np.column_stack([d[:, 1], -d[:, 0]]) / self.L[:, None]
            self.c = (self.a + self.b) / 2
            self.g = s[:, 4].astype(int)
            self.size = self.L
        else:
            X = mesh.nodes
            F = mesh.bfaces
            self.v = X[F]  # (N, 3, 3)
            cr = np.cross(self.v[:, 1] - self.v[:, 0], self.v[:, 2] - self.v[:, 0])
            A2 = np.linalg.norm(cr, axis=1)
            self.n = cr / A2[:, None]
            self.A = A2 / 2
            self.c = self.v.mean(1)
            self.size = np.sqrt(self.A)
            self.g = mesh.bgroup.astype(int)
            self.nodes = F
        self.N = len(self.c)


def _kernel2d(x, y, n, k):
    """G and ∂G/∂n_y for observation points x, source points y (broadcast)."""
    r = y - x
    rr = np.maximum(np.hypot(r[..., 0], r[..., 1]), 1e-300)
    kr = k * rr
    G = -y0(kr) / 4 - 1j * j0(kr) / 4
    rn = (r[..., 0] * n[..., 0] + r[..., 1] * n[..., 1]) / rr
    H = (k / 4) * (y1(kr) + 1j * j1(kr)) * rn
    return G, H


def _kernel3d(x, y, n, k):
    r = y - x
    rr = np.maximum(np.sqrt((r * r).sum(-1)), 1e-300)
    e = np.exp(-1j * k * rr)
    G = F4PI * e / rr
    rn = (r * n).sum(-1)
    H = F4PI * rn / rr ** 3 * (-1 - 1j * k * rr) * e
    return G, H


def _self2d(L, k):
    """Integral of G over a segment for collocation at its midpoint (∂G/∂n = 0)."""
    t, w = _line_rule(8)
    s = (L[:, None] / 2) * t[None]  # distances on one half
    ww = w[None] * L[:, None]  # both halves together: 2 * (L/2) * w
    ks = k * s
    Gr = (ww * (-y0(ks) / 4 + np.log(s) / TAU)).sum(1) - (1 / np.pi) * ((L / 2) * np.log(L / 2) - L / 2)
    Gi = (ww * (-j0(ks) / 4)).sum(1)
    return Gr + 1j * Gi


def _self3d(el, k):
    """Integral of G over each triangle for collocation at its centroid (Duffy transform)."""
    t, w = _line_rule(4)
    u, v = np.meshgrid(t, t, indexing="ij")
    W = np.outer(w, w)
    out = np.zeros(el.N, complex)
    for s in range(3):
        A, B, P = el.v[:, s], el.v[:, (s + 1) % 3], el.c
        e1, e2 = A - P, B - A
        cr = np.linalg.norm(np.cross(e1, e2), axis=1)
        dvec = e1[:, None, None, :] + v[None, :, :, None] * e2[:, None, None, :]
        dl = np.linalg.norm(dvec, axis=-1)
        r = u[None] * dl
        out += (W[None] * cr[:, None, None] / dl * F4PI * np.exp(-1j * k * r)).sum((1, 2))
    return out


def integrate(el, X, k, self_rows=False, chunk=400000):
    """G[i, j] = ∫_j G(x_i, y) dS and H[i, j] = ∫_j ∂G/∂n_y dS.

    X: observation points (P x 2 or P x 3). With self_rows the first N rows are
    the element centroids and their diagonal terms use the singular rules."""
    P, N = len(X), el.N
    G = np.zeros((P, N), complex)
    H = np.zeros((P, N), complex)
    d = np.sqrt(((X[:, None, :] - el.c[None, :, :]) ** 2).sum(-1)) / el.size[None, :]
    if self_rows:
        idx = np.arange(N)
        d[idx, idx] = -1  # handled separately
    tiers = _TIERS_2D if el.dim == 2 else _TIERS_3D
    upper = np.inf
    for lo, (pts, wts) in tiers:
        ii, jj = np.nonzero((d >= lo) & (d < upper))
        upper = lo
        if not len(ii):
            continue
        nq = len(wts)
        step = max(1, chunk // nq)
        for c0 in range(0, len(ii), step):
            i, j = ii[c0:c0 + step], jj[c0:c0 + step]
            x = X[i][:, None, :]
            if el.dim == 2:
                y = el.a[j][:, None, :] + pts[None, :, None] * (el.b[j] - el.a[j])[:, None, :]
                g, h = _kernel2d(x, y, el.n[j][:, None, :], k)
                scale = el.L[j][:, None] * wts[None]
            else:
                v0, v1, v2 = el.v[j, 0], el.v[j, 1], el.v[j, 2]
                y = v0[:, None] + pts[None, :, 0, None] * (v1 - v0)[:, None] + pts[None, :, 1, None] * (v2 - v0)[:, None]
                g, h = _kernel3d(x, y, el.n[j][:, None, :], k)
                scale = el.A[j][:, None] * wts[None]
            G[i, j] = (g * scale).sum(1)
            H[i, j] = (h * scale).sum(1)
    if self_rows:
        idx = np.arange(N)
        G[idx, idx] = _self2d(el.L, k) if el.dim == 2 else _self3d(el, k)
        H[idx, idx] = 0
    return G, H


def greens(dim, k, r):
    if dim == 2:
        kr = k * np.maximum(r, 1e-12)
        return -y0(kr) / 4 - 1j * j0(kr) / 4
    return np.exp(-1j * k * r) / (4 * np.pi * r)


# ---------------------------------------------------------------- setup and solve
def bem_setup(P):
    geo = dict(P["geo"], hole={"on": False})
    mesh = make_mesh(geo)
    if mesh.dim == 1:
        raise ValueError("The exterior (BEM) problem needs a 2D or 3D geometry")
    el = Elements(mesh)
    dim = mesh.dim
    bcs = [(P.get("bcs") or {}).get(g) or {"type": "rigid"} for g in mesh.groups]
    # CHIEF points: centroids of interior elements spread over the body
    nC = max(4, int(np.ceil(el.N / 25)))
    X = mesh.nodes
    st = max(1, mesh.ne // nC)
    if dim == 2:
        es = np.arange(st // 2, mesh.ne, st)[:nC]
        chief = np.column_stack([X[mesh.tris[es]].mean(1), np.zeros(len(es))])
    else:
        es = np.arange(st // 3, mesh.ne, st)[:nC]
        chief = X[mesh.tets[es]].mean(1)
    # field grid around the body (z = H/2 in 3D)
    lo, hi = mesh.nodes.min(0), mesh.nodes.max(0)
    (minx, miny), (maxx, maxy) = lo[:2], hi[:2]
    ext = max(maxx - minx, maxy - miny) * float((P.get("bem") or {}).get("extent", 1.5))
    x0, x1, y0_, y1_ = minx - ext, maxx + ext, miny - ext, maxy + ext
    nx = 81 if dim == 2 else 51
    ny = max(11, round(nx * (y1_ - y0_) / (x1 - x0)))
    zf = (lo[2] + hi[2]) / 2 if dim == 3 else 0.0
    gx, gy = np.meshgrid(np.linspace(x0, x1, nx), np.linspace(y0_, y1_, ny))
    gpts = np.column_stack([gx.ravel(), gy.ravel(), np.full(gx.size, zf)])
    gin = contains(mesh, gpts[:, :dim])
    gt = []
    for j in range(ny - 1):
        for i in range(nx - 1):
            a = j * nx + i
            b, c, dd = a + 1, a + nx + 1, a + nx
            if not (gin[a] and gin[b] and gin[c]):
                gt.append((a, b, c))
            if not (gin[a] and gin[c] and gin[dd]):
                gt.append((a, c, dd))
    gt = np.array(gt, int).reshape(-1, 3)
    nG = len(gpts)
    if dim == 3:
        pos = np.vstack([gpts, mesh.nodes])
        tris = np.vstack([gt, mesh.bfaces + nG])
    else:
        pos, tris = gpts, gt
    cc = el.c if dim == 3 else np.column_stack([el.c, np.zeros(el.N)])
    near_el = np.full(nG, -1)
    if gin.any():
        dd = ((gpts[gin][:, None, :] - cc[None]) ** 2).sum(-1)
        near_el[gin] = dd.argmin(1)
    field = {"dim": dim, "pos": pos.astype(np.float32), "tris": tris, "body": {"pos": mesh.nodes[:, :2], "tris": mesh.tris} if dim == 2 else None,
             "grid": {"nG": nG, "inside": gin}, "surfStart": len(gt) if dim == 3 else -1}
    zc = (lambda p: float(p.get("z") or 0)) if dim == 3 else (lambda p: 0.0)
    probes = [{"name": p["name"], "x": np.array([float(p["x"]), float(p["y"]), zc(p)])} for p in P.get("probes", [])]
    srcs = [{"Q": float(s["Q"]), "x": np.array([float(s["x"]), float(s["y"]), zc(s)])}
            for s in P.get("sources", []) if s.get("on", True) is not False]
    return {"mesh": mesh, "els": el, "bcs": bcs, "chief": chief, "gpts": gpts, "gin": gin, "near_el": near_el,
            "field": field, "probes": probes, "srcs": srcs, "dim": dim}


def bem_frf(P, B, progress=None):
    el, bcs, dim, mesh = B["els"], B["bcs"], B["dim"], B["mesh"]
    probes, srcs = B["probes"], B["srcs"]
    N = el.N
    freqs = freq_list(P["frf"])
    keep = P["frf"].get("field", True) is not False
    inc = P.get("inc") or {"on": False}
    nG = len(B["gpts"])
    nS = mesh.nn if dim == 3 else 0
    sl = slice(0, dim)
    out = {"freqs": np.array(freqs), "probe": np.zeros((len(probes), len(freqs)), complex), "values": []}
    rows_pts = np.vstack([el.c, B["chief"][:, sl]])
    for fi, f in enumerate(freqs):
        w = TAU * f
        m = material(P["mat"], f)
        rho, c0 = m["rho0"], m["c0"]
        k = w / c0

        def pinc(x):
            x3 = np.zeros((len(x), 3))
            x3[:, :x.shape[1]] = x
            p = np.zeros(len(x), complex)
            if inc.get("on"):
                th = np.deg2rad(float(inc.get("phi", 0)))
                elv = np.deg2rad(float(inc.get("theta", 0) or 0))
                dvec = np.array([np.cos(th), np.sin(th), 0.0]) if dim == 2 else \
                    np.array([np.cos(th) * np.cos(elv), np.sin(th) * np.cos(elv), np.sin(elv)])
                p += float(inc.get("A", 1)) * np.exp(-1j * k * (x3 @ dvec))
            for s in srcs:
                r = np.linalg.norm(x3 - s["x"][None], axis=1)
                p += 1j * w * rho * s["Q"] * greens(dim, k, r)
            return p

        # boundary data: q = ∂p/∂n = a + b p
        a = np.zeros(N, complex)
        b = np.zeros(N, complex)
        for gi, bc in enumerate(bcs):
            selg = el.g == gi
            if bc.get("type") == "velocity":
                ph = np.deg2rad(float(bc.get("phase", 0) or 0))
                a[selg] = -1j * w * rho * float(bc.get("vn", 0)) * np.exp(1j * ph)
            Z = bc_impedance(bc, P["mat"], f)
            if Z is not None:
                b[selg] = 1j * w * rho / Z
        G, H = integrate(el, rows_pts, k, self_rows=True)
        A = -H + G * b[None, :]
        A[np.arange(N), np.arange(N)] += 0.5
        rhs = pinc(rows_pts) - G @ a
        p = np.linalg.lstsq(A, rhs, rcond=None)[0]
        q = a + b * p

        def evalp(x):
            Gx, Hx = integrate(el, x, k)
            return pinc(x) + Hx @ p - Gx @ q

        if probes:
            out["probe"][:, fi] = evalp(np.array([pr["x"][sl] for pr in probes]))
        if keep:
            vals = np.zeros(nG + nS, complex)
            gin = B["gin"]
            vals[:nG][gin] = p[B["near_el"][gin]]
            vals[:nG][~gin] = evalp(B["gpts"][~gin][:, sl])
            if dim == 3:
                cnt = np.bincount(el.nodes.ravel(), minlength=nS)
                sr = np.bincount(el.nodes.ravel(), np.repeat(p.real, 3), minlength=nS)
                si = np.bincount(el.nodes.ravel(), np.repeat(p.imag, 3), minlength=nS)
                okc = cnt > 0
                vals[nG:][okc] = (sr[okc] + 1j * si[okc]) / cnt[okc]
            out["values"].append(vals.astype(np.complex64))
        if progress:
            progress((fi + 1) / len(freqs), "f = %.1f Hz" % f, {"f": f, "fi": fi, "probe": out["probe"][:, fi].copy()})
    return out
