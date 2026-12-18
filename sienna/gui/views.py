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
    def show(self, mesh, P, sel=None, edges=True, markers=True, title=None):
        ax_old = self.plot.ax
        if ax_old is not None and getattr(ax_old, "name", "") == "3d":
            self.view3d = (ax_old.elev, ax_old.azim)
        self._faces = None
        if mesh is None:
            ax = self.plot.new_axes()
            ax.set_axis_off()
            empty_message(ax, "No mesh – check the geometry")
            self.plot.draw()
            return
        exterior = P["geo"].get("domain") == "exterior"
        if mesh.dim == 2:
            self._draw2d(mesh, P, sel, edges, markers, exterior)
        else:
            self._draw3d(mesh, P, sel, edges, markers, exterior)
        if title:
            self.plot.ax.set_title(title, fontsize=10)
        self.fig.tight_layout()
        self.plot.draw()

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
        ax.add_collection3d(pc)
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


def body_patch(pts):
    return Polygon(np.asarray(pts), closed=True, facecolor="#9a9a9a", edgecolor="#555555", lw=0.8, zorder=3)
