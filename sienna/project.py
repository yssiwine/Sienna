"""Project model: defaults, examples and file handling.

A project is a plain dict that is saved as JSON. The format is the same as the
earlier browser version of Sienna, so its project files still open.
"""
import copy
import datetime
import json


def today():
    return datetime.date.today().isoformat()


def default_project():
    return {
        "version": 1,
        "info": {"name": "Room 2D", "engineer": "", "location": "", "date": today(), "comment": ""},
        "geo": {"dim": 2, "domain": "interior", "shape": "rect", "Lx": 5, "Ly": 4, "R": 0.5, "cx": 2, "cy": 1.5,
                "poly": "0, 0\n4, 0\n4, 3\n2, 4\n0, 3", "H": 2.5, "h": 0.15,
                "hole": {"on": False, "cx": 2.5, "cy": 2, "r": 0.4},
                "points": [], "lines": [], "areas": [], "volumes": []},
        "mat": {"type": "air", "name": "Air", "T": 20, "p0": 101325, "rho": 1000, "c": 1480, "eta": 0, "sigma": 20000, "d": 0.05},
        "bcs": {},
        "sources": [],
        "inc": {"on": False, "A": 1, "phi": 0, "theta": 0},
        "probes": [],
        "run": {"frf": True, "eig": False, "time": False},
        "frf": {"f0": 20, "f1": 200, "n": 91, "spacing": "lin", "field": True},
        "eig": {"n": 12, "fs": 0},
        "time": {"tend": 0.05, "dt": 0, "snaps": 120, "signal": {"type": "burst", "f0": 100, "cycles": 4}},
        "bem": {"extent": 1.5},
        "ui": {"page": "project", "sel": None,
               "res": {"view": "resp", "q": "spl", "band": "narrow", "wt": "Z", "idx": 0, "cmap": "auto",
                       "disp": "surface", "layer": 0.5, "anim": False}},
    }


def merge(a, b):
    """Recursively copy the values of b into a (dicts are merged, the rest replaced)."""
    for k, v in b.items():
        if isinstance(v, dict) and isinstance(a.get(k), dict):
            merge(a[k], v)
        else:
            a[k] = copy.deepcopy(v)
    return a


EXAMPLES = [
    ("Room 2D – modes and response", {
        "info": {"name": "Room 2D", "comment": "5 × 4 m room section. One absorbing wall (α = 0.3), point source in a corner. Frequency response 20–200 Hz and the first 12 room modes."},
        "geo": {"dim": 2, "domain": "interior", "shape": "rect", "Lx": 5, "Ly": 4, "h": 0.15},
        "bcs": {"x = Lx": {"type": "absorption", "alpha": 0.3}},
        "sources": [{"name": "S1", "x": 0.6, "y": 0.7, "z": 1, "Q": 0.001, "on": True}],
        "probes": [{"name": "P1", "x": 4.3, "y": 3.4, "z": 1.2}, {"name": "P2", "x": 2.5, "y": 2.0, "z": 1.2}],
        "run": {"frf": True, "eig": True, "time": False}, "frf": {"f0": 20, "f1": 200, "n": 91, "spacing": "lin"}, "eig": {"n": 12, "fs": 0}}),
    ("Expansion chamber muffler 2D", {
        "info": {"name": "Muffler 2D", "comment": "Expansion chamber, 50 mm pipes. Piston at the inlet (Edge 12), anechoic outlet (Edge 6). Frequency response and a 3-cycle tone burst at 800 Hz."},
        "geo": {"dim": 2, "domain": "interior", "shape": "polygon", "h": 0.02,
                "poly": "0, -0.025\n0.3, -0.025\n0.3, -0.15\n0.8, -0.15\n0.8, -0.025\n1.1, -0.025\n1.1, 0.025\n0.8, 0.025\n0.8, 0.15\n0.3, 0.15\n0.3, 0.025\n0, 0.025"},
        "bcs": {"Edge 12": {"type": "velocity", "vn": 0.01, "phase": 0}, "Edge 6": {"type": "radiation"}},
        "sources": [], "probes": [{"name": "Inlet", "x": 0.1, "y": 0, "z": 0}, {"name": "Outlet", "x": 1.0, "y": 0, "z": 0}],
        "run": {"frf": True, "eig": False, "time": True}, "frf": {"f0": 50, "f1": 2000, "n": 120, "spacing": "lin"},
        "time": {"tend": 0.008, "dt": 0, "snaps": 160, "signal": {"type": "burst", "f0": 800, "cycles": 3}}}),
    ("Shoebox room 3D", {
        "info": {"name": "Shoebox room 3D", "comment": "4 × 3 × 2.5 m room. Absorbing ceiling (α = 0.5), source near a corner, listener at the opposite side."},
        "geo": {"dim": 3, "domain": "interior", "shape": "rect", "Lx": 4, "Ly": 3, "H": 2.5, "h": 0.3},
        "bcs": {"z = H": {"type": "absorption", "alpha": 0.5}},
        "sources": [{"name": "S1", "x": 0.5, "y": 0.5, "z": 0.5, "Q": 0.001, "on": True}],
        "probes": [{"name": "Listener", "x": 3.2, "y": 2.2, "z": 1.2}],
        "run": {"frf": True, "eig": True, "time": False}, "frf": {"f0": 20, "f1": 150, "n": 66, "spacing": "lin"}, "eig": {"n": 15, "fs": 0}}),
    ("Scattering by a cylinder 2D (BEM)", {
        "info": {"name": "Cylinder scattering", "comment": "Rigid cylinder, radius 0.5 m, in a plane wave travelling in +x. Result points in front and in the shadow."},
        "geo": {"dim": 2, "domain": "exterior", "shape": "circle", "R": 0.5, "h": 0.04, "hole": {"on": False}},
        "bcs": {}, "sources": [], "inc": {"on": True, "A": 1, "phi": 0, "theta": 0},
        "probes": [{"name": "Front", "x": -1, "y": 0, "z": 0}, {"name": "Shadow", "x": 1.5, "y": 0, "z": 0}],
        "run": {"frf": True, "eig": False, "time": False}, "frf": {"f0": 50, "f1": 1000, "n": 40, "spacing": "log"}}),
    ("Loudspeaker cabinet 3D (BEM)", {
        "info": {"name": "Loudspeaker cabinet", "comment": "0.3 × 0.25 × 0.4 m closed box. The front baffle (y = 0) vibrates with 1 cm/s. Result points 1 m in front and 1 m to the side."},
        "geo": {"dim": 3, "domain": "exterior", "shape": "rect", "Lx": 0.3, "Ly": 0.25, "H": 0.4, "h": 0.05, "hole": {"on": False}},
        "bcs": {"y = 0": {"type": "velocity", "vn": 0.01, "phase": 0}}, "sources": [], "inc": {"on": False, "A": 1, "phi": 0, "theta": 0},
        "probes": [{"name": "Front 1 m", "x": 0.15, "y": -1, "z": 0.2}, {"name": "Side 1 m", "x": 1.3, "y": 0.125, "z": 0.2}],
        "run": {"frf": True, "eig": False, "time": False}, "frf": {"f0": 50, "f1": 1000, "n": 25, "spacing": "log"}}),
]


def _free_examples():
    from .core import geometry as G
    # 1D: a duct that splits in two branches of different cross-section
    d1 = {"dim": 1}
    for a, b in [((0, 0), (1, 0)), ((1, 0), (2, 0.5)), ((1, 0), (2, -0.6))]:
        G._add_line(d1, G._add_point(d1, *a), G._add_point(d1, *b))
    d1["lines"][0]["S"] = 0.01
    d1["lines"][1]["S"] = 0.005
    d1["lines"][2]["S"] = 0.002
    for p, name in zip(d1["points"], ["Inlet", "Junction", "Branch A", "Branch B"]):
        p["name"] = name
    # 2D: hall section with a vaulted ceiling (two arcs) and a column
    d2 = {"dim": 2}
    pts = [G._add_point(d2, x, y) for x, y in [(0, 0), (8, 0), (8, 4), (0, 4)]]
    c = G._add_point(d2, 4, 1)
    top = G._add_point(d2, 4, 6)
    ls = [G._add_line(d2, pts[0], pts[1]), G._add_line(d2, pts[1], pts[2]), G._add_line(d2, pts[2], top, c),
          G._add_line(d2, top, pts[3], c), G._add_line(d2, pts[3], pts[0])]
    for lid, name in zip(ls, ["Floor", "Wall", "Ceiling", "Ceiling", "Wall"]):
        d2["lines"][lid - 1]["name"] = name
    G.add_circle(d2, 5.5, 1.5, 0.3, area=False)
    n = len(d2["lines"])
    for l in d2["lines"][n - 4:]:
        l["name"] = "Column"
    G._add_area(d2, ls + [l["id"] for l in d2["lines"][n - 4:]], "Hall")
    # 3D: room with a rounded corner, extruded from its floor plan
    d3 = {"dim": 3}
    q = [G._add_point(d3, x, y) for x, y in [(0, 0), (4, 0), (5, 1), (5, 3), (0, 3)]]
    cc = G._add_point(d3, 4, 1)
    ls = [G._add_line(d3, q[0], q[1]), G._add_line(d3, q[1], q[2], cc), G._add_line(d3, q[2], q[3]),
          G._add_line(d3, q[3], q[4]), G._add_line(d3, q[4], q[0])]
    for lid, name in zip(ls, ["Wall y = 0", "Curved wall", "Wall x = 5", "Wall y = 3", "Wall x = 0"]):
        d3["lines"][lid - 1]["name"] = name
    a = G._add_area(d3, ls, "Floor")
    G.add_extrusion(d3, a, 2.6, "Ceiling")
    return d1, d2, d3


_F1, _F2, _F3 = _free_examples()
EXAMPLES += [
    ("Branched duct 1D (free geometry)", {
        "info": {"name": "Branched duct 1D", "comment": "Duct network from free geometry: a 1 m inlet duct (S = 100 cm²) splits into two branches of 50 and 20 cm². Piston at the inlet, anechoic branch ends."},
        "geo": dict(_F1, domain="interior", shape="free", h=0.02),
        "bcs": {"Inlet": {"type": "velocity", "vn": 0.01, "phase": 0}, "Branch A": {"type": "radiation"}, "Branch B": {"type": "radiation"}},
        "sources": [], "probes": [{"name": "Inlet", "x": 0.05, "y": 0, "z": 0}, {"name": "Branch B", "x": 1.9, "y": -0.54, "z": 0}],
        "run": {"frf": True, "eig": False, "time": True}, "frf": {"f0": 20, "f1": 1000, "n": 200, "spacing": "lin"},
        "time": {"tend": 0.01, "dt": 0, "snaps": 120, "signal": {"type": "gauss", "f0": 800, "cycles": 3}}}),
    ("Vaulted hall 2D (free geometry)", {
        "info": {"name": "Vaulted hall 2D", "comment": "Free geometry: 8 m wide hall section with a vaulted ceiling made of two circular arcs, and a column. Absorbing floor (audience, α = 0.6)."},
        "geo": dict(_F2, domain="interior", shape="free", h=0.12),
        "bcs": {"Floor": {"type": "absorption", "alpha": 0.6}},
        "sources": [{"name": "S1", "x": 1, "y": 1.5, "z": 0, "Q": 0.001, "on": True}],
        "probes": [{"name": "Listener", "x": 7, "y": 1.2, "z": 0}],
        "run": {"frf": True, "eig": True, "time": False}, "frf": {"f0": 20, "f1": 200, "n": 91, "spacing": "lin"}, "eig": {"n": 12, "fs": 0}}),
    ("Room with a curved wall 3D (free geometry)", {
        "info": {"name": "Curved room 3D", "comment": "Free geometry: floor plan with a rounded corner (circular arc), extruded 2.6 m. Absorbing ceiling (α = 0.5)."},
        "geo": dict(_F3, domain="interior", shape="free", h=0.3),
        "bcs": {"Ceiling": {"type": "absorption", "alpha": 0.5}},
        "sources": [{"name": "S1", "x": 0.6, "y": 0.6, "z": 1.2, "Q": 0.001, "on": True}],
        "probes": [{"name": "Listener", "x": 4.2, "y": 1.6, "z": 1.2}],
        "run": {"frf": True, "eig": True, "time": False}, "frf": {"f0": 20, "f1": 150, "n": 66, "spacing": "lin"}, "eig": {"n": 12, "fs": 0}}),
]


def example_project(i):
    return merge(default_project(), EXAMPLES[i][1])


def load_project(path):
    with open(path, "r", encoding="utf-8") as fh:
        o = json.load(fh)
    if not isinstance(o, dict) or "geo" not in o:
        raise ValueError("no geometry section")
    p = merge(default_project(), o)
    p["geo"]["dim"] = int(p["geo"]["dim"])
    return p


def save_project(P, path):
    o = {k: v for k, v in P.items() if k != "ui"}
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(o, fh, indent=1, ensure_ascii=False)
