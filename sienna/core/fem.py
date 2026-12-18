"""Finite element method for the Helmholtz equation and the wave equation.

Linear line elements (1D ducts with cross-section S), linear triangles (2D)
and linear tetrahedra (3D). Time convention e^{+iωt}.
Weak form per unit volume: (1/ρ)∇p·∇q − ω²/(ρc²) p q, boundary terms:
  impedance Z (outward):      + iω/Z ∫ p q
  normal velocity vₙ (into fluid): right-hand side iω vₙ ∫ q
  point source Q (volume velocity): right-hand side iω Q q(x_s)
"""
import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import splu, eigsh

from .materials import TAU, material, ref_props
from .mesh import make_mesh, locate
from .signals import freq_list, signal, dsignal


class Cancelled(Exception):
    pass


def _assemble(n, E, vals):
    """Assemble element matrices vals[e, a, b] for connectivity E[e, a]."""
    nen = E.shape[1]
    I = np.repeat(E, nen, axis=1).ravel()
    J = np.tile(E, (1, nen)).ravel()
    return sp.csr_matrix((vals.ravel(), (I, J)), shape=(n, n))


def build_fem(mesh):
    n = mesh.nn
    X = mesh.nodes
    if mesh.dim == 1:
        E = mesh.segs
        L = np.linalg.norm(X[E[:, 1]] - X[E[:, 0]], axis=1)
        S = mesh.S
        Ke = (S / L)[:, None, None] * np.array([[1.0, -1.0], [-1.0, 1.0]])[None]
        Me = (S * L / 6)[:, None, None] * np.array([[2.0, 1.0], [1.0, 2.0]])[None]
    elif mesh.dim == 2:
        E = mesh.tris
        x, y = X[E, 0], X[E, 1]
        A2 = (x[:, 1] - x[:, 0]) * (y[:, 2] - y[:, 0]) - (x[:, 2] - x[:, 0]) * (y[:, 1] - y[:, 0])
        A = np.abs(A2) / 2
        b = np.column_stack([y[:, 1] - y[:, 2], y[:, 2] - y[:, 0], y[:, 0] - y[:, 1]]) / A2[:, None]
        c = np.column_stack([x[:, 2] - x[:, 1], x[:, 0] - x[:, 2], x[:, 1] - x[:, 0]]) / A2[:, None]
        Ke = A[:, None, None] * (b[:, :, None] * b[:, None, :] + c[:, :, None] * c[:, None, :])
        Me = (A / 12)[:, None, None] * (np.ones((3, 3)) + np.eye(3))[None]
    else:
        E = mesh.tets
        p = X[E]  # (ne, 4, 3)
        J = np.stack([p[:, 1] - p[:, 0], p[:, 2] - p[:, 0], p[:, 3] - p[:, 0]], axis=2)  # columns = edges
        det = np.linalg.det(J)
        V = np.abs(det) / 6
        inv = np.linalg.inv(J)  # rows: gradients of N1..N3
        g = np.concatenate([-inv.sum(1, keepdims=True), inv], axis=1)  # (ne, 4, 3)
        Ke = V[:, None, None] * np.einsum("eik,ejk->eij", g, g)
        Me = (V / 20)[:, None, None] * (np.ones((4, 4)) + np.eye(4))[None]
    K = _assemble(n, E, Ke)
    M = _assemble(n, E, Me)
    # boundary operators per group
    groups = []
    for gi in range(len(mesh.groups)):
        sel = mesh.bgroup == gi
        if mesh.dim == 1:
            F = mesh.bnodes[sel][:, None]
            Ce = mesh.bS[sel][:, None, None]
            le = mesh.bS[sel][:, None]
            area = float(mesh.bS[sel].sum())
        elif mesh.dim == 2:
            F = mesh.bedges[sel]
            L = np.linalg.norm(X[F[:, 1]] - X[F[:, 0]], axis=1)
            Ce = (L / 6)[:, None, None] * (np.ones((2, 2)) + np.eye(2))[None]
            le = np.repeat((L / 2)[:, None], 2, 1)
            area = L.sum()
        else:
            F = mesh.bfaces[sel]
            p = X[F]
            Aa = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1) / 2
            Ce = (Aa / 12)[:, None, None] * (np.ones((3, 3)) + np.eye(3))[None]
            le = np.repeat((Aa / 3)[:, None], 3, 1)
            area = Aa.sum()
        C = _assemble(n, F, Ce) if len(F) else sp.csr_matrix((n, n))
        load = np.bincount(F.ravel(), le.ravel(), minlength=n) if len(F) else np.zeros(n)
        groups.append({"C": C, "load": load, "nodes": np.unique(F), "area": area})
    return {"K": K, "M": M, "bnd": groups, "mesh": mesh}


def bc_impedance(bc, mat, f):
    """Complex specific impedance of a boundary condition, or None."""
    t = bc.get("type")
    if t == "impedance":
        return complex(float(bc.get("zr", 0)), float(bc.get("zi", 0)))
    if t == "absorption":
        a = min(max(float(bc.get("alpha", 0.5)), 1e-6), 0.999999)
        R = np.sqrt(1 - a)
        m = material(mat, f)
        return complex(m["rho0"] * m["c0"] * (1 + R) / (1 - R))
    if t == "radiation":
        m = material(mat, f)
        return m["rho"] * m["c"]
    return None


def fem_setup(P, mesh=None):
    mesh = mesh or make_mesh(P["geo"])
    sys_ = build_fem(mesh)
    probes = [{"name": p["name"], "x": float(p["x"]), "y": float(p["y"]), "z": float(p.get("z") or 0),
               "loc": locate(mesh, [float(p["x"]), float(p["y"]), float(p.get("z") or 0)])} for p in P.get("probes", [])]
    srcs = [{"Q": float(s["Q"]), "loc": locate(mesh, [float(s["x"]), float(s["y"]), float(s.get("z") or 0)])}
            for s in P.get("sources", []) if s.get("on", True) is not False]
    bcs = [(P.get("bcs") or {}).get(g) or {"type": "rigid"} for g in mesh.groups]
    return {"mesh": mesh, "sys": sys_, "probes": probes, "srcs": srcs, "bcs": bcs}


def _probe_vals(probes, u):
    return np.array([np.dot(pr["loc"]["w"], u[pr["loc"]["nodes"]]) for pr in probes], dtype=u.dtype)


def _dirichlet(bcs, bnd, n):
    """Prescribed nodes and their complex pressures."""
    val = {}
    for g, bc in enumerate(bcs):
        if bc.get("type") == "pressure":
            ph = np.deg2rad(float(bc.get("phase", 0) or 0))
            for node in bnd[g]["nodes"]:
                val[int(node)] = float(bc.get("p", 0)) * np.exp(1j * ph)
    D = np.array(sorted(val), int)
    free = np.setdiff1d(np.arange(n), D)
    return D, np.array([val[i] for i in D], complex), free


def fem_frf(P, setup, progress=None):
    mesh, S, probes, srcs, bcs = setup["mesh"], setup["sys"], setup["probes"], setup["srcs"], setup["bcs"]
    K, M, bnd = S["K"], S["M"], S["bnd"]
    n = mesh.nn
    freqs = freq_list(P["frf"])
    keep = P["frf"].get("field", True) is not False
    D, pD, free = _dirichlet(bcs, bnd, n)
    out = {"freqs": np.array(freqs), "probe": np.zeros((len(probes), len(freqs)), complex), "values": []}
    for fi, f in enumerate(freqs):
        w = TAU * f
        m = material(P["mat"], f)
        A = K * (1 / m["rho"]) - M * (w * w / (m["rho"] * m["c"] ** 2))
        b = np.zeros(n, complex)
        for g, bc in enumerate(bcs):
            G = bnd[g]
            if bc.get("type") == "velocity":
                ph = np.deg2rad(float(bc.get("phase", 0) or 0))
                b += 1j * w * float(bc.get("vn", 0)) * np.exp(1j * ph) * G["load"]
            Z = bc_impedance(bc, P["mat"], f)
            if Z is not None:
                A = A + G["C"] * (1j * w / Z)
        for s in srcs:
            np.add.at(b, s["loc"]["nodes"], 1j * w * s["Q"] * s["loc"]["w"])
        A = A.tocsc()
        u = np.zeros(n, complex)
        if len(D):
            u[D] = pD
            rhs = b[free] - A[free][:, D] @ pD
            u[free] = splu(A[free][:, free].tocsc()).solve(rhs)
        else:
            u = splu(A).solve(b)
        out["probe"][:, fi] = _probe_vals(probes, u)
        if keep:
            out["values"].append(u.astype(np.complex64))
        if progress:
            progress((fi + 1) / len(freqs), "f = %.1f Hz" % f, {"f": f, "fi": fi, "probe": out["probe"][:, fi].copy()})
    return out


def fem_eig(P, setup, progress=None):
    mesh, S, bcs = setup["mesh"], setup["sys"], setup["bcs"]
    K, M, bnd = S["K"], S["M"], S["bnd"]
    n = mesh.nn
    _, c0 = ref_props(P["mat"])
    D, _, free = _dirichlet(bcs, bnd, n)
    nf = len(free)
    nev = int(min(max(1, round(float(P["eig"]["n"]))), nf - 2))
    ks = TAU * max(0.0, float(P["eig"].get("fs", 0) or 0)) / c0
    kd = TAU * 2 / c0
    sigma = ks * ks - kd * kd
    if progress:
        progress(0.05, "Factorising")
    Kf = K[free][:, free].tocsc()
    Mf = M[free][:, free].tocsc()
    v0 = np.random.default_rng(12345).random(nf) - 0.5
    lam, V = eigsh(Kf, k=nev, M=Mf, sigma=sigma, which="LM", v0=v0)
    order = np.argsort(lam)
    lam, V = lam[order], V[:, order]
    freqs = c0 * np.sqrt(np.maximum(lam, 0)) / TAU
    freqs[freqs < 1e-3] = 0
    values = []
    for k in range(len(lam)):
        x = np.zeros(n)
        x[free] = V[:, k]
        mx = x[np.argmax(np.abs(x))]
        values.append((x / (mx or 1)).astype(np.float32))
    if progress:
        progress(1, "%d modes found" % len(lam))
    return {"freqs": freqs, "values": values}


def fem_time(P, setup, progress=None):
    mesh, S, probes, srcs, bcs = setup["mesh"], setup["sys"], setup["probes"], setup["srcs"], setup["bcs"]
    K, M, bnd = S["K"], S["M"], S["bnd"]
    n = mesh.nn
    rho, c0 = ref_props(P["mat"])
    td = P["time"]
    sig = td["signal"]
    fmax = float(sig["f0"]) * (1.5 if sig["type"] == "gauss" else 2)
    dt = float(td.get("dt", 0) or 0)
    dt = dt if dt > 0 else 1 / (20 * fmax)
    nt = int(min(200000, np.ceil(float(td["tend"]) / dt)))
    beta, gam = 0.25, 0.5  # Newmark average acceleration
    a0, a1, a2 = 1 / (beta * dt * dt), gam / (beta * dt), 1 / (beta * dt)
    a3, a4, a5 = 1 / (2 * beta) - 1, gam / beta - 1, dt / 2 * (gam / beta - 2)
    Mm = M / (c0 * c0)
    Cd = sp.csr_matrix((n, n))
    for g, bc in enumerate(bcs):  # impedance boundaries as dashpots, Z taken at the signal frequency
        Z = bc_impedance(bc, P["mat"], float(sig["f0"]))
        if Z is not None:
            Cd = Cd + bnd[g]["C"] * (rho / max(abs(Z.real), 1e-9))
    Ke = (K + a0 * Mm + a1 * Cd).tolil()
    dmax = np.abs(Ke.diagonal()).max()
    pen = dmax * 1e8
    dirn = []
    for g, bc in enumerate(bcs):
        if bc.get("type") == "pressure":
            for node in bnd[g]["nodes"]:
                Ke[node, node] = Ke[node, node] + pen
                dirn.append((int(node), float(bc.get("p", 0))))
    lu = splu(Ke.tocsc())
    vload = np.zeros(n)
    qload = np.zeros(n)
    for g, bc in enumerate(bcs):
        if bc.get("type") == "velocity":
            vload += rho * float(bc.get("vn", 0)) * bnd[g]["load"]
    for s in srcs:
        np.add.at(qload, s["loc"]["nodes"], rho * s["Q"] * s["loc"]["w"])
    load = vload + qload
    Mm = Mm.tocsr()
    Cd = Cd.tocsr()
    u = np.zeros(n); v = np.zeros(n); a = np.zeros(n)
    nsnap = max(2, min(int(td.get("snaps", 100) or 100), 400))
    every = max(1, round(nt / nsnap))
    t_arr = np.zeros(nt + 1)
    pr = np.zeros((len(probes), nt + 1))
    snapT, values = [0.0], [u.astype(np.float32)]
    dI = np.array([d[0] for d in dirn], int)
    dP = np.array([d[1] for d in dirn])
    for k in range(1, nt + 1):
        t = k * dt
        r = Mm @ (a0 * u + a2 * v + a3 * a) + Cd @ (a1 * u + a4 * v + a5 * a) + dsignal(sig, t) * load
        if len(dI):
            r[dI] = pen * dP * signal(sig, t)
        un = lu.solve(r)
        an = a0 * (un - u) - a2 * v - a3 * a
        v = v + dt * ((1 - gam) * a + gam * an)
        a = an
        u = un
        t_arr[k] = t
        if probes:
            pr[:, k] = _probe_vals(probes, u)
        if k % every == 0:
            snapT.append(t)
            values.append(u.astype(np.float32))
        if progress and k % 25 == 0:
            progress(k / nt, "t = %.2f ms" % (t * 1000))
    return {"t": t_arr, "probe": pr, "snapT": np.array(snapT), "values": values, "dt": dt}
