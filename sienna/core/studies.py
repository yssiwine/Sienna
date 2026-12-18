"""Run the calculations requested in a project."""
import time

import numpy as np

from .bem import bem_setup, bem_frf
from .fem import fem_setup, fem_frf, fem_eig, fem_time
from .mesh import make_mesh

KINDNAME = {"frf": "Frequency response", "eig": "Eigenfrequencies", "time": "Time domain"}


def field_of(mesh):
    if mesh.dim == 1:
        pos = np.zeros((mesh.nn, 3), np.float32)
        pos[:, :mesh.nodes.shape[1]] = mesh.nodes
        return {"dim": 1, "pos": pos, "segs": mesh.segs, "tris": None, "body": None, "grid": None}
    if mesh.dim == 2:
        pos = np.column_stack([mesh.nodes, np.zeros(mesh.nn)]).astype(np.float32)
        return {"dim": 2, "pos": pos, "tris": mesh.tris, "body": None, "grid": None}
    return {"dim": 3, "pos": mesh.nodes.astype(np.float32), "tris": mesh.bfaces, "tets": mesh.tets, "body": None, "grid": None}


def run(P, progress=lambda kind, fr, msg, live=None: None, mesh=None):
    """Run every study selected in P['run']. Returns a list of study dicts.

    progress(kind, fraction, message, live) is called during the work; it may
    raise Cancelled to stop."""
    studies = []
    stamp = P.get("stamp") or time.time()
    probes = [{"name": p["name"], "x": float(p["x"]), "y": float(p["y"]), "z": float(p.get("z") or 0)} for p in P.get("probes", [])]

    def meta(kind, method):
        return {"kind": kind, "method": method, "dim": int(P["geo"]["dim"]), "created": stamp, "probes": probes,
                "mat": P["mat"].get("name") or P["mat"].get("type")}

    want = P["run"]
    if P["geo"].get("domain") == "exterior":
        if want.get("frf"):
            B = bem_setup(P)
            r = bem_frf(P, B, lambda fr, msg, live=None: progress("frf", fr, msg, live))
            st = meta("frf", "BEM")
            st.update(frf={"freqs": r["freqs"], "probe": r["probe"]}, field=dict(B["field"], values=r["values"]), nel=B["els"].N)
            studies.append(st)
        return studies
    setup = fem_setup(P, mesh=mesh)
    if want.get("frf"):
        r = fem_frf(P, setup, lambda fr, msg, live=None: progress("frf", fr, msg, live))
        st = meta("frf", "FEM")
        st.update(frf={"freqs": r["freqs"], "probe": r["probe"]}, field=dict(field_of(setup["mesh"]), values=r["values"]))
        studies.append(st)
    if want.get("eig"):
        r = fem_eig(P, setup, lambda fr, msg, live=None: progress("eig", fr, msg, live))
        st = meta("eig", "FEM")
        st.update(eig={"freqs": r["freqs"]}, field=dict(field_of(setup["mesh"]), values=r["values"]))
        studies.append(st)
    if want.get("time"):
        r = fem_time(P, setup, lambda fr, msg, live=None: progress("time", fr, msg, live))
        st = meta("time", "FEM")
        st.update(time={"t": r["t"], "probe": r["probe"], "snapT": r["snapT"], "dt": r["dt"], "signal": P["time"]["signal"]},
                  field=dict(field_of(setup["mesh"]), values=r["values"]))
        studies.append(st)
    return studies


def make_mesh_for(P):
    geo = dict(P["geo"])
    if geo.get("domain") == "exterior":
        geo["hole"] = {"on": False}
    return make_mesh(geo)
