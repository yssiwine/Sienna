"""Matplotlib views of the mesh, the boundaries and the result fields."""
import numpy as np
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QVBoxLayout, QWidget
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.patches import Polygon
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from mpl_toolkits.mplot3d import proj3d

from .widgets import PlotCanvas, TAB10, empty_message


def group_color(i):
    return TAB10[i % 10]


def eye_vector(ax):
    az, el = np.deg2rad(ax.azim), np.deg2rad(ax.elev)
    return np.array([np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)])


def face_normals(pos, tris):
    p = pos[tris]
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    return n / np.maximum(np.linalg.norm(n, axis=1), 1e-300)[:, None]


def set_equal_3d(ax, pts):
    mn, mx = pts.min(0), pts.max(0)
    span = np.maximum(mx - mn, 1e-9)
    ax.set_xlim(mn[0], mx[0])
    ax.set_ylim(mn[1], mx[1])
    ax.set_zlim(mn[2], mx[2])
    ax.set_box_aspect(span)
    ax.set_xlabel("x [m]")
    ax.set_ylabel("y [m]")
    ax.set_zlabel("z [m]")


def draw_markers(ax, P, d3, sources=True, probes=True):
    if sources:
        for s in P.get("sources", []):
            if s.get("on", True) is False:
                continue
            if d3:
                ax.scatter([s["x"]], [s["y"]], [s.get("z") or 0], marker="*", s=120, c="#e8463c", edgecolors="k", linewidths=0.5, depthshade=False)
                ax.text(s["x"], s["y"], (s.get("z") or 0), "  " + str(s["name"]), color="#b0201a", fontsize=8)
            else:
                ax.plot([s["x"]], [s["y"]], marker="*", ms=12, color="#e8463c", mec="k", mew=0.5, zorder=5)
                ax.annotate(str(s["name"]), (s["x"], s["y"]), xytext=(6, 4), textcoords="offset points", color="#b0201a", fontsize=8, zorder=6)
    if probes:
        for p in P.get("probes", []):
            if d3:
                ax.scatter([p["x"]], [p["y"]], [p.get("z") or 0], marker="o", s=30, c="white", edgecolors="k", depthshade=False)
                ax.text(p["x"], p["y"], (p.get("z") or 0), "  " + str(p["name"]), fontsize=8)
            else:
                ax.plot([p["x"]], [p["y"]], marker="o", ms=6, color="white", mec="k", zorder=5)
                ax.annotate(str(p["name"]), (p["x"], p["y"]), xytext=(6, -10), textcoords="offset points", fontsize=8, zorder=6)


class MeshView(QWidget):
    """Mesh and boundary groups, 2D or 3D, with click-to-select of boundaries."""

    picked = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.plot = PlotCanvas(self)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.plot)
        self.fig, self.canvas = self.plot.fig, self.plot.canvas
        self.view3d = (25, -60)
        self._press = None
        self._faces = None
        self.canvas.mpl_connect("pick_event", self._on_pick)
        self.canvas.mpl_connect("button_press_event", self._on_press)
        self.canvas.mpl_connect("button_release_event", self._on_release)

    # ------------------------------------------------------------
    def show(self, mesh, P, sel=None, edges=True, markers=True, title=None, entities=False, labels=True):
        ax_old = self.plot.ax
        if ax_old is not None and getattr(ax_old, "name", "") == "3d":
            self.view3d = (ax_old.elev, ax_old.azim)
        self._faces = None
        d3 = int(P["geo"].get("dim", 2)) == 3
        if mesh is None and entities:
            ax = self.plot.new_axes("3d" if d3 else None)
            if d3:
                ax.view_init(*self.view3d)
            pv = draw_entities(ax, P["geo"], d3, labels)
            pts = np.array([p for _, p in pv["points"]] or [[0, 0, 0], [1, 1, 1]])
            if d3:
                set_equal_3d(ax, np.vstack([pts, pts.min(0) - 1e-3, pts.max(0) + 1e-3]))
            else:
                ax.autoscale_view()
                ax.set_aspect("equal", adjustable="datalim")
                ax.margins(0.1)
                ax.set_xlabel("x [m]")
                ax.set_ylabel("y [m]")
                if markers:
                    draw_markers(ax, P, False)
            ax.set_title(title or "Geometry (not meshed yet)", fontsize=10)
            self.fig.tight_layout()
            self.plot.draw()
            return
        if mesh is None:
            ax = self.plot.new_axes()
            ax.set_axis_off()
            empty_message(ax, "No mesh – check the geometry")
            self.plot.draw()
            return
        exterior = P["geo"].get("domain") == "exterior"
        if mesh.dim == 1:
            self._draw1d(mesh, P, sel, edges, markers)
        elif mesh.dim == 2:
            self._draw2d(mesh, P, sel, edges, markers, exterior)
        else:
            self._draw3d(mesh, P, sel, edges, markers, exterior)
        if entities:
            draw_entities(self.plot.ax, P["geo"], mesh.dim == 3, labels)
        if title:
            self.plot.ax.set_title(title, fontsize=10)
        self.fig.tight_layout()
        self.plot.draw()

    def _draw1d(self, mesh, P, sel, edges, markers):
        ax = self.plot.new_axes()
        X = mesh.nodes[:, :2]
        segs = X[mesh.segs]
        w = 2 + 6 * np.sqrt(mesh.S / max(mesh.S.max(), 1e-30))
        ax.add_collection(LineCollection(segs, colors="#7cc3ea", linewidths=w, capstyle="round", zorder=2))
        if edges:
            ax.plot(X[:, 0], X[:, 1], "|" if np.ptp(X[:, 1]) < 1e-12 else ".", color="#555555", ms=6, zorder=3)
        handles = []
        for gi, name in enumerate(mesh.groups):
            m = mesh.bgroup == gi
            on = sel is None or sel == name
            pts = X[mesh.bnodes[m]]
            h, = ax.plot(pts[:, 0], pts[:, 1], "o", ms=(13 if sel == name else 10), color=group_color(gi), mec="k",
                         alpha=(1 if on else 0.35), picker=8, zorder=4, label=name)
            h.set_gid(name)
            handles.append(h)
        if markers:
            draw_markers(ax, P, False)
        ax.autoscale_view()
        ax.set_aspect("equal", adjustable="datalim")
        ax.margins(0.08)
        ax.set_xlabel("x [m]")
        ax.set_ylabel("y [m]")
        if len(handles) <= 14:
            ax.legend(handles=handles, fontsize=7, loc="upper left", bbox_to_anchor=(1.01, 1), borderaxespad=0, frameon=False)

    def _draw2d(self, mesh, P, sel, edges, markers, exterior):
        ax = self.plot.new_axes()
        X = mesh.nodes
        polys = X[mesh.tris]
        fill = "#c9c9c9" if exterior else "#d8eefa"
        ax.add_collection(PolyCollection(polys, facecolors=fill, edgecolors="#8a8a8a" if edges else "none", linewidths=0.3))
        if exterior:
            segs = mesh.bem[:, :4].reshape(-1, 2, 2)
            grp = mesh.bem[:, 4].astype(int)
        else:
            segs = X[mesh.bedges]
            grp = mesh.bgroup
        handles = []
        for gi, name in enumerate(mesh.groups):
            m = grp == gi
            if not m.any():
                continue
            on = sel is None or sel == name
            lc = LineCollection(segs[m], colors=group_color(gi), linewidths=(4 if sel == name else 2.5), alpha=(1 if on else 0.35),
                                picker=6, zorder=3, label=name)
            lc.set_gid(name)
            ax.add_collection(lc)
            handles.append(lc)
        if markers:
            draw_markers(ax, P, False)
            inc = P.get("inc") or {}
            if exterior and inc.get("on"):
                c = X.mean(0)
                sz = np.ptp(X, 0).max()
                ph = np.deg2rad(float(inc.get("phi", 0)))
                d = np.array([np.cos(ph), np.sin(ph)])
                st = c - d * sz * 1.1
                ax.annotate("Plane wave", xy=st + d * sz * 0.45, xytext=st, arrowprops=dict(arrowstyle="-|>", color="#e8463c", lw=2), color="#b0201a", fontsize=8)
        ax.autoscale_view()
        ax.set_aspect("equal", adjustable="datalim")
        ax.margins(0.08)
        ax.set_xlabel("x [m]")
        ax.set_ylabel("y [m]")
        if len(handles) <= 14:
            ax.legend(handles=handles, fontsize=7, loc="upper left", bbox_to_anchor=(1.01, 1), borderaxespad=0, frameon=False)

    def _draw3d(self, mesh, P, sel, edges, markers, exterior):
        ax = self.plot.new_axes("3d")
        ax.view_init(*self.view3d)
        X = mesh.nodes
        F = mesh.bfaces
        cols = np.array([matplotlib_rgba(group_color(g)) for g in mesh.bgroup])
        if sel is not None:
            gsel = mesh.groups.index(sel) if sel in mesh.groups else -1
            cols[mesh.bgroup != gsel] = matplotlib_rgba("#cfcfcf")
            cols[:, 3] = np.where(mesh.bgroup == gsel, 0.95, 0.35)
        else:
            cols[:, 3] = 0.55
        pc = Poly3DCollection(X[F], facecolors=cols, edgecolors=(0.25, 0.25, 0.25, 0.4) if edges else "none", linewidths=0.25)
        ax.add_collection3d(pc, autolim=False)
        self._faces = (X[F].mean(1), face_normals(X, F), mesh.bgroup, mesh.groups)
        if markers:
            draw_markers(ax, P, True)
        set_equal_3d(ax, X)
        from matplotlib.patches import Patch
        hs = [Patch(color=group_color(i), label=g) for i, g in enumerate(mesh.groups)]
        if len(hs) <= 14:
            ax.legend(handles=hs, fontsize=7, loc="upper left", bbox_to_anchor=(1.02, 1), frameon=False)

    # ------------------------------------------------------------ picking
    def _on_pick(self, ev):
        gid = ev.artist.get_gid()
        if gid and self.plot.toolbar.mode == "":
            self.picked.emit(gid)

    def _on_press(self, ev):
        self._press = (ev.x, ev.y) if ev.inaxes else None

    def _on_release(self, ev):
        if self._faces is None or self._press is None or ev.inaxes is None:
            return
        if abs(ev.x - self._press[0]) + abs(ev.y - self._press[1]) > 4 or self.plot.toolbar.mode != "":
            return
        ax = self.plot.ax
        c, n, grp, names = self._faces
        front = n @ eye_vector(ax) > 0
        if not front.any():
            return
        xs, ys, _ = proj3d.proj_transform(c[:, 0], c[:, 1], c[:, 2], ax.get_proj())
        pix = ax.transData.transform(np.column_stack([xs, ys]))
        d = np.hypot(pix[:, 0] - ev.x, pix[:, 1] - ev.y)
        d[~front] = np.inf
        i = int(np.argmin(d))
        if d[i] < 40:
            self.picked.emit(names[grp[i]])


def matplotlib_rgba(c):
    from matplotlib.colors import to_rgba
    return list(to_rgba(c))


def body_patch(body):
    """Grey body for 2D BEM plots: an outline polygon, or a dict with the body's triangles."""
    if isinstance(body, dict):
        from matplotlib.collections import PolyCollection
        pos = np.asarray(body["pos"], float)
        return PolyCollection(pos[np.asarray(body["tris"])], facecolor="#9a9a9a", edgecolor="#9a9a9a", lw=0.3, zorder=3)
    return Polygon(np.asarray(body), closed=True, facecolor="#9a9a9a", edgecolor="#555555", lw=0.8, zorder=3)


def face_average(faces, n):
    """Sparse matrix that averages node values over each face."""
    import scipy.sparse as sp
    faces = np.asarray(faces)
    k = faces.shape[1] if faces.size else 3
    rows = np.repeat(np.arange(len(faces)), k)
    return sp.csr_matrix((np.full(rows.size, 1.0 / k), (rows, faces.ravel())), shape=(len(faces), n))


def slice_tets(pos, tets, z):
    """Cut the tetrahedra with the plane at height z.

    Returns the cut polygons (triangles or quadrilaterals) and a sparse matrix
    that maps node values to the mean value on each polygon."""
    import scipy.sparse as sp
    zt = pos[tets, 2] - z
    above = zt > 0
    na = above.sum(1)
    cut = np.where((na > 0) & (na < 4))[0]
    edges = [(0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3)]
    polys, rows, cols, vals = [], [], [], []
    for r, e in enumerate(cut):
        T = tets[e]
        d = zt[e]
        pts, wts = [], []
        for i, j in edges:
            if (d[i] > 0) != (d[j] > 0):
                t = d[i] / (d[i] - d[j])
                pts.append(pos[T[i]] + t * (pos[T[j]] - pos[T[i]]))
                wts.append(((T[i], 1 - t), (T[j], t)))
        P = np.array(pts)
        if len(P) == 4:  # order the quadrilateral around its centre
            c = P.mean(0)
            o = np.argsort(np.arctan2(P[:, 1] - c[1], P[:, 0] - c[0]))
            P = P[o]
        polys.append(P)
        for pair in wts:
            for node, w in pair:
                rows.append(r)
                cols.append(node)
                vals.append(w / len(wts))
    W = sp.csr_matrix((vals, (rows, cols)), shape=(len(cut), len(pos)))
    return polys, W


def draw_entities(ax, geo, d3, labels=True):
    """Points, lines and areas of a free geometry (labels P1, L1, A1 ...)."""
    from ..core.geometry import preview
    pv = preview(geo)
    if not d3:
        for aid, loops, name in pv["areas"]:
            ax.add_patch(Polygon(loops[0][:, :2], closed=True, facecolor="#7cc3ea", alpha=0.25, edgecolor="none", zorder=1))
            for lp in loops[1:]:
                ax.add_patch(Polygon(lp[:, :2], closed=True, facecolor="white", alpha=0.9, edgecolor="none", zorder=1))
            if labels:
                c = loops[0][:, :2].mean(0)
                ax.text(c[0], c[1], "A%d" % aid, color="#1d6fa3", fontsize=9, fontweight="bold", ha="center", va="center", zorder=7)
    for lid, P, name in pv["lines"]:
        if d3:
            ax.plot(P[:, 0], P[:, 1], P[:, 2], color="#20262e", lw=1.4)
        else:
            ax.plot(P[:, 0], P[:, 1], color="#20262e", lw=1.4, zorder=5)
        if labels:
            m = P[len(P) // 2] if len(P) > 2 else P.mean(0)
            if d3:
                ax.text(m[0], m[1], m[2], "L%d" % lid, color="#7a3e00", fontsize=7)
            else:
                ax.annotate("L%d" % lid, (m[0], m[1]), xytext=(3, 3), textcoords="offset points", color="#7a3e00", fontsize=7, zorder=7)
    if pv["points"]:
        X = np.array([p for _, p in pv["points"]])
        if d3:
            ax.scatter(X[:, 0], X[:, 1], X[:, 2], s=14, c="#20262e", depthshade=False)
        else:
            ax.plot(X[:, 0], X[:, 1], "o", ms=4, color="#20262e", zorder=6)
        if labels:
            for pid, p in pv["points"]:
                if d3:
                    ax.text(p[0], p[1], p[2], " P%d" % pid, fontsize=7, color="#444444")
                else:
                    ax.annotate("P%d" % pid, (p[0], p[1]), xytext=(-12, -11), textcoords="offset points", fontsize=7, color="#444444", zorder=7)
    if d3 and pv["areas"]:
        polys = [np.vstack(lps) for _, lps, _ in pv["areas"]]
        ax.add_collection3d(Poly3DCollection([lp[0] for _, lp, _ in pv["areas"]], facecolors=(0.49, 0.76, 0.92, 0.25), edgecolors="none"), autolim=False)
        if labels:
            for (aid, lps, _), P in zip(pv["areas"], polys):
                c = lps[0].mean(0)
                ax.text(c[0], c[1], c[2], "A%d" % aid, color="#1d6fa3", fontsize=8, fontweight="bold")
    return pv
