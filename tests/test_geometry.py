"""Free geometry (points, lines, areas, volumes): meshing and analytic checks in 1D, 2D and 3D.

Run with:  python -m pytest tests
"""
import numpy as np
import pytest

from sienna.core import geometry as G
from sienna.core import run, ref_props
from sienna.core.mesh import contains, locate, make_mesh
from sienna.project import default_project, merge, EXAMPLES, example_project

pytest.importorskip("gmsh")

C0 = ref_props({"type": "air", "T": 20, "p0": 101325})[1]
RHO = ref_props({"type": "air", "T": 20, "p0": 101325})[0]


def project(**kw):
    return merge(default_project(), kw)


def box_modes(L, n):
    import itertools
    f = sorted(C0 / 2 * np.sqrt(sum((m / l) ** 2 for m, l in zip(idx, L)))
               for idx in itertools.product(range(8), repeat=len(L)))
    return np.array(f[:n])


def eig(geo, n):
    P = project(geo=geo, run={"frf": False, "eig": True, "time": False}, eig={"n": n, "fs": 0})
    return run(P)[0]["eig"]["freqs"]


# ---------------------------------------------------------------- entities
def test_loops_and_holes():
    g = {"dim": 2}
    a = G.add_rectangle(g, 0, 0, 4, 3)
    G.add_circle(g, 2, 1.5, 0.5, area=False)
    g["areas"][0]["lines"] = "8 1 5 2 6 3 7 4"  # any order, mixed with the hole
    loops = G.Model(g).loops(a)
    assert len(loops) == 2 and sorted(map(abs, loops[0])) == [1, 2, 3, 4]
    g["areas"][0]["lines"] = "1 2 3"
    assert any("closed loop" in e for e in G.check(g))


def test_delete_cascades():
    g = {"dim": 3}
    G.add_box(g, 0, 0, 0, 1, 1, 1)
    n = G.delete(g, "points", 1)
    assert n == 1 + 3 + 3 + 1  # the point, its 3 lines, 3 areas and the volume
    assert not g["volumes"] and len(g["areas"]) == 3


def test_template_conversion_keeps_names():
    for i in range(5):
        P = example_project(i)
        geo = dict(P["geo"], **G.from_template(P["geo"]))
        geo["shape"] = "free"
        old, new = make_mesh(P["geo"]), make_mesh(geo)
        assert sorted(old.groups) == sorted(new.groups)


# ---------------------------------------------------------------- 1D
def test_duct_1d_modes_and_rho_c():
    geo = {"dim": 1, "shape": "rect", "Lx": 2.0, "h": 0.02}
    f = eig(geo, 4)
    assert np.allclose(f[1:], C0 / 4 * np.arange(1, 4), rtol=2e-3)
    # piston and anechoic end: p = ρc v
    P = project(geo=geo, bcs={"x = 0": {"type": "velocity", "vn": 0.01}, "x = Lx": {"type": "radiation"}},
                probes=[{"name": "a", "x": 0.7, "y": 0}], frf={"f0": 100, "f1": 400, "n": 4, "spacing": "lin", "field": False})
    p = run(P)[0]["frf"]["probe"][0]
    assert np.allclose(np.abs(p), RHO * C0 * 0.01, rtol=1e-2)


def test_duct_1d_junction():
    """Duct S splitting into two anechoic branches of S/2 behaves as one anechoic duct: p = ρc v."""
    g = {"dim": 1, "shape": "free", "h": 0.01}
    a, j = G._add_point(g, 0, 0), G._add_point(g, 1, 0)
    b1, b2 = G._add_point(g, 2, 1), G._add_point(g, 2, -1)
    for p, q in [(a, j), (j, b1), (j, b2)]:
        G._add_line(g, p, q)
    g["lines"][1]["S"] = g["lines"][2]["S"] = 0.5
    g["points"][0]["name"] = "In"
    P = project(geo=g, bcs={"In": {"type": "velocity", "vn": 0.01}, "Point 3": {"type": "radiation"}, "Point 4": {"type": "radiation"}},
                probes=[{"name": "a", "x": 0.5, "y": 0}, {"name": "b", "x": 1.5, "y": 0.5}],
                frf={"f0": 100, "f1": 300, "n": 3, "spacing": "lin", "field": False})
    p = run(P)[0]["frf"]["probe"]
    assert np.allclose(np.abs(p), RHO * C0 * 0.01, rtol=1e-2)


# ---------------------------------------------------------------- 2D
def test_free_2d_rectangle_modes():
    g = {"dim": 2, "shape": "free", "h": 0.1}
    G.add_rectangle(g, 0, 0, 5, 4)
    f = eig(g, 10)
    assert np.allclose(f[1:], box_modes([5, 4], 10)[1:], rtol=5e-3)


def test_free_2d_circle_mode():
    """First non-zero mode of a rigid circle: k a = 1.8412 (from four 90° arcs)."""
    g = {"dim": 2, "shape": "free", "h": 0.04}
    G.add_circle(g, 0, 0, 1.0)
    f = eig(g, 3)
    assert abs(f[1] / (1.8412 * C0 / (2 * np.pi)) - 1) < 3e-3


def test_free_2d_two_areas_share_a_line():
    g = {"dim": 2, "shape": "free", "h": 0.1}
    G.add_rectangle(g, 0, 0, 2, 4)
    G.add_rectangle(g, 2, 0, 3, 4)  # reuses the points and the line at x = 2
    m = make_mesh(g)
    assert "Line 2" not in m.groups  # the shared line is inside the domain
    f = eig(g, 6)
    assert np.allclose(f[1:], box_modes([5, 4], 6)[1:], rtol=5e-3)


# ---------------------------------------------------------------- 3D
def test_free_3d_box_modes_and_location():
    g = {"dim": 3, "shape": "free", "h": 0.2}
    G.add_box(g, 0, 0, 0, 4, 3, 2.5)
    m = make_mesh(g)
    assert sorted(m.groups) == sorted(["x = 0", "x = 4", "y = 0", "y = 3", "z = 0", "z = 2.5"])
    assert list(contains(m, [[1, 1, 1], [5, 1, 1], [1, 1, -0.1]])) == [True, False, False]
    L = locate(m, [1.0, 2.0, 0.5])
    assert np.allclose(L["w"] @ m.nodes[L["nodes"]], [1.0, 2.0, 0.5])
    f = eig(g, 8)
    assert np.allclose(f[1:], box_modes([4, 3, 2.5], 8)[1:], rtol=1.5e-2)


def test_free_3d_extruded_cylinder_mode():
    """Rigid cylinder of radius 0.5 m and height 0.3 m: first mode k a = 1.8412."""
    g = {"dim": 3, "shape": "free", "h": 0.05}
    a = G.add_circle(g, 0, 0, 0.5)
    G.add_extrusion(g, a, 0.3, "Top")
    m = make_mesh(g)
    assert {"Top", "Area 1"} <= set(m.groups)
    f = eig(g, 3)
    assert abs(f[1] / (1.8412 * C0 / (2 * np.pi * 0.5)) - 1) < 1.5e-2


def test_free_3d_two_boxes():
    """Two boxes that share a face form one 2 x 1 x 1 room."""
    g = {"dim": 3, "shape": "free", "h": 0.12}
    G.add_box(g, 0, 0, 0, 1, 1, 1)
    G.add_box(g, 1, 0, 0, 1, 1, 1)
    f = eig(g, 5)
    assert np.allclose(f[1:], box_modes([2, 1, 1], 5)[1:], rtol=1.5e-2)


def test_free_3d_bem_box_runs():
    g = {"dim": 3, "shape": "free", "h": 0.08, "domain": "exterior"}
    G.add_box(g, 0, 0, 0, 0.3, 0.25, 0.4)
    P = project(geo=g, bcs={"y = 0": {"type": "velocity", "vn": 0.01}}, probes=[{"name": "F", "x": 0.15, "y": -1, "z": 0.2}],
                frf={"f0": 100, "f1": 200, "n": 2, "spacing": "lin", "field": True})
    s = run(P)[0]
    assert s["method"] == "BEM" and np.all(np.isfinite(s["frf"]["probe"]))


def test_free_examples_run():
    for i, (name, _) in enumerate(EXAMPLES):
        if "free geometry" in name:
            P = example_project(i)
            P["frf"]["n"] = 3
            P["eig"]["n"] = 3
            P["time"]["tend"] = 0.001
            assert run(P)
