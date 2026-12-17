"""Project model: defaults, examples and file handling.

A project is a plain dict that is saved as JSON. The format is the same as the
browser version of Sienna, so project files can be exchanged between both.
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
                "hole": {"on": False, "cx": 2.5, "cy": 2, "r": 0.4}},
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
