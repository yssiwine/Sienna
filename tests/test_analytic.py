"""Checks of the solvers against analytic solutions.

Run with:  python -m pytest tests
"""
import numpy as np
import pytest
from scipy.special import hankel2, jv, jvp, h2vp

from sienna.project import default_project, merge
from sienna.core import run, ref_props
from sienna.core.bem import Elements, integrate, greens
from sienna.core.mesh import make_mesh

C0 = ref_props({"type": "air", "T": 20, "p0": 101325})[1]
RHO = ref_props({"type": "air", "T": 20, "p0": 101325})[0]


def close(a, b, tol):
    """Complex values agree within tol relative to |b|."""
    a, b = np.asarray(a), np.asarray(b)
    return np.all(np.abs(a - b) <= tol * np.abs(b))


def project(**kw):
    return merge(default_project(), kw)


def box_modes(L, n):
    import itertools
    f = sorted(C0 / 2 * np.sqrt(sum((m / l) ** 2 for m, l in zip(idx, L)))
               for idx in itertools.product(range(8), repeat=len(L)))
    return np.array(f[:n])


def test_room_modes_2d():
    P = project(geo={"dim": 2, "shape": "rect", "Lx": 5, "Ly": 4, "h": 0.1}, run={"frf": False, "eig": True}, eig={"n": 10, "fs": 0})
    f = run(P)[0]["eig"]["freqs"]
    ref = box_modes([5, 4], 10)
    assert f[0] == 0
    assert np.allclose(f[1:], ref[1:], rtol=5e-3)


def test_room_modes_3d():
    P = project(geo={"dim": 3, "shape": "rect", "Lx": 4, "Ly": 3, "H": 2.5, "h": 0.2}, run={"frf": False, "eig": True}, eig={"n": 8, "fs": 0})
    f = run(P)[0]["eig"]["freqs"]
    assert np.allclose(f[1:], box_modes([4, 3, 2.5], 8)[1:], rtol=1.5e-2)


def test_duct_rho_c():
    """Plane wave in a duct driven by a piston and terminated by ρc: p = ρc v e^{-ikx}.
    (Up to 500 Hz, i.e. at least 34 linear elements per wavelength; the phase
    error of linear elements grows with (kh)² and the distance travelled.)"""
    v = 0.01
    P = project(geo={"dim": 2, "shape": "rect", "Lx": 2, "Ly": 0.1, "h": 0.02},
                bcs={"x = 0": {"type": "velocity", "vn": v, "phase": 0}, "x = Lx": {"type": "radiation"}},
                probes=[{"name": "a", "x": 0.5, "y": 0.05}, {"name": "b", "x": 1.5, "y": 0.05}],
                frf={"f0": 100, "f1": 500, "n": 5, "spacing": "lin", "field": False})
    s = run(P)[0]
    k = 2 * np.pi * s["frf"]["freqs"] / C0
    for i, x in enumerate([0.5, 1.5]):
        ref = RHO * C0 * v * np.exp(-1j * k * x)
        assert close(s["frf"]["probe"][i], ref, 3e-2)


def test_duct_time_domain():
    """A Gaussian pulse in the same duct arrives after x/c with amplitude ρc v."""
    v = 0.01
    P = project(geo={"dim": 2, "shape": "rect", "Lx": 3, "Ly": 0.1, "h": 0.02},
                bcs={"x = 0": {"type": "velocity", "vn": v}, "x = Lx": {"type": "radiation"}},
                probes=[{"name": "a", "x": 1.0, "y": 0.05}],
                run={"frf": False, "time": True},
                time={"tend": 0.008, "dt": 0, "snaps": 10, "signal": {"type": "gauss", "f0": 1000}})
    s = run(P)[0]["time"]
    t, p = s["t"], s["probe"][0]
    tau = 1 / (np.pi * 1000)
    i = np.argmax(p)
    assert abs(t[i] - (4 * tau + 1.0 / C0)) < 2e-5
    assert p[i] == pytest.approx(RHO * C0 * v, rel=3e-2)


def test_pulsating_cylinder_bem():
    """p(r) = iρc v H0(kr)/H1(ka) for a cylinder of radius a with normal velocity v."""
    a, v = 0.5, 0.01
    P = project(geo={"dim": 2, "domain": "exterior", "shape": "circle", "R": a, "h": 0.03},
                bcs={"Circle": {"type": "velocity", "vn": v}},
                probes=[{"name": "r1", "x": 1.5, "y": 0}, {"name": "r2", "x": 0, "y": -3}],
                frf={"f0": 50, "f1": 800, "n": 6, "spacing": "log", "field": False})
    s = run(P)[0]
    k = 2 * np.pi * s["frf"]["freqs"] / C0
    for i, r in enumerate([1.5, 3.0]):
        ref = 1j * RHO * C0 * v * hankel2(0, k * r) / hankel2(1, k * a)
        assert close(s["frf"]["probe"][i], ref, 2e-2)


def cylinder_scattering(k, a, r, th, nmax=60):
    p = 0
    for n in range(nmax):
        eps = 1 if n == 0 else 2
        p += eps * (-1j) ** n * (jv(n, k * r) - jvp(n, k * a) / h2vp(n, k * a) * hankel2(n, k * r)) * np.cos(n * th)
    return p


def test_scattering_cylinder_bem():
    a = 0.5
    P = project(geo={"dim": 2, "domain": "exterior", "shape": "circle", "R": a, "h": 0.03},
                inc={"on": True, "A": 1, "phi": 0},
                probes=[{"name": "front", "x": -1, "y": 0}, {"name": "shadow", "x": 1.5, "y": 0}, {"name": "side", "x": 0.3, "y": 1.2}],
                frf={"f0": 50, "f1": 1000, "n": 6, "spacing": "log", "field": False})
    s = run(P)[0]
    k = 2 * np.pi * s["frf"]["freqs"] / C0
    for i, (x, y) in enumerate([(-1, 0), (1.5, 0), (0.3, 1.2)]):
        ref = cylinder_scattering(k, a, np.hypot(x, y), np.arctan2(y, x))
        assert close(s["frf"]["probe"][i], ref, 3e-2)


def test_bem_3d_monopole():
    """A box carrying the normal derivative of a monopole inside it must radiate that monopole."""
    geo = {"dim": 3, "domain": "exterior", "shape": "rect", "Lx": 0.4, "Ly": 0.3, "H": 0.35, "h": 0.05, "hole": {"on": False}}
    el = Elements(make_mesh(geo))
    xs = np.array([0.2, 0.15, 0.17])
    for f in (100, 300, 600):
        k = 2 * np.pi * f / C0
        r = el.c - xs
        rr = np.linalg.norm(r, axis=1)
        q = (r * el.n).sum(1) / rr * np.exp(-1j * k * rr) * (-1 - 1j * k * rr) / (4 * np.pi * rr ** 2)
        G, H = integrate(el, el.c, k, self_rows=True)
        A = -H.copy()
        A[np.arange(el.N), np.arange(el.N)] += 0.5
        p = np.linalg.solve(A, -G @ q)
        assert np.median(np.abs(p - greens(3, k, rr)) / np.abs(greens(3, k, rr))) < 2e-2
        X = np.array([[1.2, 0.1, 0.2], [0.2, -0.9, 0.5]])
        Gx, Hx = integrate(el, X, k)
        px = Hx @ p - Gx @ q
        assert close(px, greens(3, k, np.linalg.norm(X - xs, axis=1)), 3e-2)


def test_examples_run():
    """Every built-in example runs and gives finite results."""
    from sienna.project import EXAMPLES, example_project
    for i in range(len(EXAMPLES)):
        P = example_project(i)
        P["frf"]["n"] = 3
        P["frf"]["spacing"] = "lin"
        P["time"]["tend"] = 0.001
        for s in run(P):
            if s["kind"] == "frf":
                assert np.isfinite(s["frf"]["probe"]).all()
