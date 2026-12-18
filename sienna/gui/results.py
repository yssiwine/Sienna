"""The Results page: response curves and pressure fields."""
import numpy as np
import scipy.sparse as sp
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog, QInputDialog, QLabel, QListWidget,
                               QListWidgetItem, QSlider, QVBoxLayout, QWidget)
from matplotlib import cm
from matplotlib.colors import Normalize
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

from .pages import columns
from .views import body_patch, draw_markers, eye_vector, face_average, face_normals, set_equal_3d, slice_tets
from .widgets import Form, PlotCanvas, cyan, empty_message, fmt, group, hbox, style_axes, LINEC

QLAB = {"spl": "Sound pressure level [dB re 20 µPa]", "abs": "Pressure amplitude |p| [Pa]", "re": "Re(p) [Pa]", "phase": "Phase [°]"}
CMAPS = {"viridis": "viridis", "jet": "jet", "coolwarm": "coolwarm", "grey": "gray"}


def spl(amp):
    return 20 * np.log10(np.maximum(amp, 1e-12) / np.sqrt(2) / 2e-5)


def a_weight(f):
    f2 = np.asarray(f, float) ** 2
    ra = 12194 ** 2 * f2 * f2 / ((f2 + 20.6 ** 2) * np.sqrt((f2 + 107.7 ** 2) * (f2 + 737.9 ** 2)) * (f2 + 12194 ** 2))
    return 20 * np.log10(ra) + 2.0


def c_weight(f):
    f2 = np.asarray(f, float) ** 2
    rc = 12194 ** 2 * f2 / ((f2 + 20.6 ** 2) * (f2 + 12194 ** 2))
    return 20 * np.log10(rc) + 0.062


def resp_series(s, k, q, band, wt):
    F = s["frf"]["freqs"]
    p = s["frf"]["probe"][k]
    W = a_weight(F) if wt == "A" else c_weight(F) if wt == "C" else np.zeros_like(F)
    if band != "narrow" and q in ("spl", "abs"):
        nb = 3 if band == "third" else 1
        x, y = [], []
        for b in range(-20 * nb, 15 * nb):
            fc = 1000 * 2 ** (b / nb)
            lo, hi = fc * 2 ** (-0.5 / nb), fc * 2 ** (0.5 / nb)
            m = (F >= lo) & (F < hi)
            if m.any():
                e = np.mean(np.abs(p[m]) ** 2 * 10 ** (W[m] / 10))
                x.append(fc)
                y.append(spl(np.sqrt(e)) if q == "spl" else np.sqrt(e))
        return np.array(x), np.array(y)
    amp = np.abs(p) * 10 ** (W / 20)
    y = {"spl": spl(amp), "abs": amp, "re": p.real, "phase": np.degrees(np.angle(p))}[q]
    return F, y


class ResultsPage:
    def __init__(self, app):
        self.app = app
        B = app.binder
        self.widget, L, R = columns(370)
        g, gl = group("Calculation selection")
        self.sel_all = QCheckBox("Select all")
        self.sel_all.toggled.connect(self.select_all)
        gl.addWidget(self.sel_all)
        self.list = QListWidget()
        self.list.itemChanged.connect(self.item_changed)
        self.list.currentItemChanged.connect(self.current_changed)
        gl.addWidget(self.list, 1)
        gl.addWidget(hbox(cyan("Rename", self.rename), cyan("Copy data", self.copy), cyan("Remove", self.remove)))
        g.setMinimumHeight(240)
        L.addWidget(g, 1)

        g, gl = group("Export/Plot")
        f = Form(wide=True)
        f.row("Plot:", B.combo("ui.res.view", [("resp", "Response at result points"), ("field", "Pressure field / mode shape")]))
        self.q = B.combo("ui.res.q", [("spl", "Sound pressure level [dB]"), ("abs", "Pressure amplitude |p| [Pa]"), ("re", "Instantaneous pressure Re(p) [Pa]"), ("phase", "Phase [°]")])
        f.row("Quantity:", self.q)
        gl.addWidget(f)
        f = Form(wide=True)
        f.row("Frequency band:", B.combo("ui.res.band", [("narrow", "Narrow band"), ("third", "1/3 octave"), ("oct", "Octave")]))
        f.row("Weighting:", B.combo("ui.res.wt", [("Z", "Z (none)"), ("A", "A-weighting"), ("C", "C-weighting")]))
        B.show_if(f, lambda P: P["ui"]["res"]["view"] == "resp")
        gl.addWidget(f)
        fld = QWidget()
        fl = QVBoxLayout(fld)
        fl.setContentsMargins(0, 0, 0, 0)
        self.f_idx = Form(wide=True)
        self.idx = QComboBox()
        self.idx.currentIndexChanged.connect(self.idx_changed)
        self.idx_label = self.f_idx.row("Frequency:", self.idx)
        fl.addWidget(self.f_idx)
        self.t_label = QLabel("Time")
        self.t_label.setProperty("unit", True)
        self.t_slider = QSlider(Qt.Horizontal)
        self.t_slider.valueChanged.connect(self.t_changed)
        self.t_box = QWidget()
        tl = QVBoxLayout(self.t_box)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.addWidget(self.t_label)
        tl.addWidget(self.t_slider)
        fl.addWidget(self.t_box)
        f = Form(wide=True)
        f.row("Colour map:", B.combo("ui.res.cmap", [("auto", "Automatic"), ("viridis", "Viridis"), ("jet", "Jet"), ("coolwarm", "Cool–warm"), ("grey", "Grey")]))
        fl.addWidget(f)
        self.f_disp = Form(wide=True)
        self.f_disp.row("3D display:", B.combo("ui.res.disp", [("surface", "Walls (cut-away)"), ("section", "Horizontal section + walls")]))
        fl.addWidget(self.f_disp)
        self.lay_box = QWidget()
        ll = QVBoxLayout(self.lay_box)
        ll.setContentsMargins(0, 0, 0, 0)
        lab = QLabel("Section height")
        lab.setProperty("unit", True)
        ll.addWidget(lab)
        self.lay = QSlider(Qt.Horizontal)
        self.lay.setRange(0, 100)
        self.lay.valueChanged.connect(self.layer_changed)
        ll.addWidget(self.lay)
        fl.addWidget(self.lay_box)
        fl.addWidget(B.check("ui.res.anim", "Animate"))
        B.show_if(fld, lambda P: P["ui"]["res"]["view"] == "field")
        gl.addWidget(fld)
        self.b_hold = cyan("Hold on", self.hold)
        self.b_hold.setCheckable(True)
        gl.addWidget(hbox(cyan("Export", self.export), self.b_hold, cyan("Plot", self.plot_results)))
        L.addWidget(g)

        g, gl = group("Results")
        self.plot = PlotCanvas()
        gl.addWidget(self.plot, 1)
        self.hint = QLabel("")
        self.hint.setProperty("unit", True)
        gl.addWidget(self.hint)
        R.addWidget(g, 1)

        self.held = []
        self.series = []
        self.csv = ""
        self.phase = 0.0
        self.timer = QTimer()
        self.timer.timeout.connect(self.anim_step)
        self._field = None
        self.plot.canvas.mpl_connect("button_release_event", self._released)

    # ------------------------------------------------------------ selection
    def checked(self):
        return [s for s in self.app.studies if s.get("checked")]

    def active(self):
        c = self.checked()
        return next((s for s in c if s["id"] == self.app.active_id), c[0] if c else None)

    def refresh(self):
        self.res_list()
        self.field_sel()
        self.plot_results()

    def res_list(self):
        self.list.blockSignals(True)
        self.list.clear()
        if not self.app.studies:
            it = QListWidgetItem("No calculations yet")
            it.setFlags(Qt.NoItemFlags)
            self.list.addItem(it)
        for s in self.app.studies:
            it = QListWidgetItem(s["name"])
            it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if s.get("checked") else Qt.Unchecked)
            it.setData(Qt.UserRole, s["id"])
            self.list.addItem(it)
            if s["id"] == self.app.active_id:
                self.list.setCurrentItem(it)
        self.list.blockSignals(False)
        self.sel_all.blockSignals(True)
        self.sel_all.setChecked(bool(self.app.studies) and all(s.get("checked") for s in self.app.studies))
        self.sel_all.blockSignals(False)

    def _study(self, it):
        sid = it.data(Qt.UserRole) if it is not None else None
        return next((s for s in self.app.studies if s["id"] == sid), None)

    def item_changed(self, it):
        s = self._study(it)
        if s is None:
            return
        s["checked"] = it.checkState() == Qt.Checked
        if s["checked"]:
            self.app.active_id = s["id"]
        self.res_list()
        self.field_sel()
        self.plot_results()

    def current_changed(self, it, _prev):
        s = self._study(it)
        if s is not None and s.get("checked"):
            self.app.active_id = s["id"]
            self.field_sel()
            self.plot_results()

    def select_all(self, on):
        for s in self.app.studies:
            s["checked"] = on
        self.refresh()

    def rename(self):
        s = self.active()
        if not s:
            return
        name, ok = QInputDialog.getText(self.widget, "Rename calculation", "Name:", text=s["name"])
        if ok and name.strip():
            s["name"] = name.strip()
            self.app.studies_changed()

    def remove(self):
        self.app.studies[:] = [s for s in self.app.studies if not s.get("checked")]
        self.app.studies_changed()

    def copy(self):
        QApplication.clipboard().setText(self.csv)
        self.app.toast("Copied to the clipboard")

    def export(self):
        if not self.csv:
            return
        path, _ = QFileDialog.getSaveFileName(self.widget, "Export data", "sienna_results.csv", "CSV files (*.csv)")
        if path:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(self.csv)
            self.app.toast("Saved " + path)

    def hold(self, on):
        self.held = [dict(s, ls="--") for s in self.series if s.get("kind") != "vline"] if on else []
        self.plot_results()

    # ------------------------------------------------------------ field selection widgets
    def field_sel(self):
        s, R = self.active(), self.app.P["ui"]["res"]
        self.t_box.setVisible(False)
        self.f_idx.setVisible(True)
        self.idx.blockSignals(True)
        self.idx.clear()
        if s is None:
            self.idx.blockSignals(False)
            self.f_disp.setVisible(False)
            self.lay_box.setVisible(False)
            return
        self.q.setEnabled(not (R["view"] == "field" and s["kind"] != "frf"))
        if s["kind"] == "frf":
            self.idx_label.setText("Frequency:")
            for f in s["frf"]["freqs"]:
                self.idx.addItem("%s Hz" % fmt(f, 5))
            n = len(s["frf"]["freqs"])
        elif s["kind"] == "eig":
            self.idx_label.setText("Mode:")
            for i, f in enumerate(s["eig"]["freqs"]):
                self.idx.addItem("Mode %d: %s Hz" % (i + 1, fmt(f, 5)))
            n = len(s["eig"]["freqs"])
        else:
            self.f_idx.setVisible(False)
            self.t_box.setVisible(R["view"] == "field")
            n = len(s["time"]["snapT"])
            self.t_slider.blockSignals(True)
            self.t_slider.setRange(0, n - 1)
            self.t_slider.blockSignals(False)
        if R.get("idx", 0) >= n:
            R["idx"] = 0
        if s["kind"] != "time":
            self.idx.setCurrentIndex(R.get("idx", 0))
        else:
            self.t_slider.blockSignals(True)
            self.t_slider.setValue(R.get("idx", 0))
            self.t_slider.blockSignals(False)
        self.idx.blockSignals(False)
        d3 = s.get("field") is not None and s["field"]["dim"] == 3 and s["method"] == "FEM"
        self.f_disp.setVisible(d3 and R["view"] == "field")
        self.lay_box.setVisible(d3 and R["disp"] == "section" and R["view"] == "field")
        self.lay.blockSignals(True)
        self.lay.setValue(int(round(float(R.get("layer", 0.5)) * 100)))
        self.lay.blockSignals(False)

    def idx_changed(self, i):
        if i >= 0:
            self.app.P["ui"]["res"]["idx"] = i
            self.plot_results()

    def t_changed(self, v):
        self.app.P["ui"]["res"]["idx"] = v
        s = self.active()
        if s:
            self.draw_field(s, 0, update=True)

    def layer_changed(self, v):
        self.app.P["ui"]["res"]["layer"] = v / 100
        self.plot_results()

    # ------------------------------------------------------------ plotting
    def plot_results(self):
        if self.app.page != "results":
            return
        R = self.app.P["ui"]["res"]
        sel = self.checked()
        if R["view"] != "field":
            self.stop_anim()
            self._field = None
            self.hint.setText("")
            self.plot_response(sel, R)
            return
        s = self.active()
        if not s or not s.get("field") or not len(s["field"]["values"]):
            self.stop_anim()
            self._field = None
            ax = self.plot.new_axes()
            ax.set_axis_off()
            empty_message(ax, "This calculation has no stored fields (tick “Store pressure fields” before calculating)" if s else "Tick a calculation on the left")
            self.plot.draw()
            self.hint.setText("")
            return
        self.phase = 0.0
        self.draw_field(s, 0)
        if R.get("anim") and (s["kind"] != "frf" or R["q"] == "re"):
            self.start_anim()
        else:
            self.stop_anim()

    def plot_response(self, sel, R):
        ax = self.plot.new_axes()
        if not sel:
            style_axes(ax, "Frequency [Hz]", QLAB[R["q"]])
            empty_message(ax, "Tick a calculation on the left" if self.app.studies else "No calculations yet – go to Calculate")
            self.csv = ""
            self.series = []
            self.plot.draw()
            return
        kind = (self.active() or sel[0])["kind"]
        series = []
        ci = 0
        multi = len(sel) > 1
        if kind == "time":
            for s in [x for x in sel if x["kind"] == "time"]:
                for k, p in enumerate(s["probes"]):
                    series.append({"x": s["time"]["t"] * 1000, "y": s["time"]["probe"][k], "label": (s["name"] + " – " if multi else "") + p["name"], "color": LINEC[ci % 8]})
                    ci += 1
            for d in self.held + series:
                ax.plot(d["x"], d["y"], ls=d.get("ls", "-"), color=d["color"], label=d["label"])
            style_axes(ax, "Time [ms]", "Pressure p(t) [Pa]")
            xl = "Time [ms]"
        else:
            frfs = [x for x in sel if x["kind"] == "frf"]
            eigs = [x for x in sel if x["kind"] == "eig"]
            logx = R["band"] != "narrow"
            for s in frfs:
                F = s["frf"]["freqs"]
                if len(F) > 2 and F[-1] / F[0] > 8 and abs((F[2] - F[1]) - (F[1] - F[0])) > 1e-6 * F[1]:
                    logx = True
                for k, p in enumerate(s["probes"]):
                    x, y = resp_series(s, k, R["q"], R["band"], R["wt"])
                    lab = (s["name"] + " – " if multi else "") + p["name"] + (" (%s)" % R["wt"] if R["wt"] != "Z" and R["q"] in ("spl", "abs") else "")
                    series.append({"x": x, "y": y, "label": lab, "color": LINEC[ci % 8], "marker": "o" if R["band"] != "narrow" else None})
                    ci += 1
            for d in self.held + series:
                ax.plot(d["x"], d["y"], ls=d.get("ls", "-"), color=d["color"], label=d["label"], marker=d.get("marker"), ms=4)
            for s in eigs:
                fs = np.array(s["eig"]["freqs"])
                if frfs:
                    lo = min(f["frf"]["freqs"][0] for f in frfs)
                    hi = max(f["frf"]["freqs"][-1] for f in frfs)
                    fs = fs[(fs >= lo) & (fs <= hi)]
                for i, f in enumerate(fs):
                    ax.axvline(f, color="#d62728", ls="--", lw=1, label=("Eigenfrequencies" + (" – " + s["name"] if len(eigs) > 1 else "")) if i == 0 else None)
                    if not frfs:
                        ax.text(f, 1.0, str(i + 1), color="#d62728", fontsize=8, ha="center", va="bottom", transform=ax.get_xaxis_transform())
                series.append({"kind": "vline", "x": fs, "y": np.zeros_like(fs), "label": "Eigenfrequencies – " + s["name"]})
            if logx:
                from matplotlib.ticker import ScalarFormatter
                ax.set_xscale("log")
                ax.xaxis.set_major_formatter(ScalarFormatter())
            yl = "Sound pressure level [dB(%s)]" % R["wt"] if R["q"] == "spl" and R["wt"] != "Z" else QLAB[R["q"]]
            xl = "Frequency [Hz]" if R["band"] == "narrow" else ("1/3-octave" if R["band"] == "third" else "Octave") + " band centre frequency [Hz]"
            style_axes(ax, xl, yl if frfs else "")
            if not frfs:
                ax.set_ylim(0, 1)
                ax.set_yticks([])
        if ax.get_legend_handles_labels()[0]:
            ax.legend(fontsize=8, loc="best")
        self.series = series
        self.csv = self.series_csv(series, xl)
        self.plot.fig.tight_layout()
        self.plot.draw()

    @staticmethod
    def series_csv(series, xl):
        lines = []
        for d in series:
            lines.append("# " + d["label"])
            lines.append(xl + "," + ("value" if d.get("kind") == "vline" else "y"))
            lines += ["%.9g,%.9g" % (x, y) for x, y in zip(d["x"], d["y"])]
            lines.append("")
        return "\n".join(lines)

    # ------------------------------------------------------------ fields
    def field_values(self, s, phase):
        R = self.app.P["ui"]["res"]
        F = s["field"]
        idx = min(R.get("idx", 0), len(F["values"]) - 1)
        v = F["values"][idx]
        q = R["q"] if s["kind"] == "frf" else "re"
        if s["kind"] == "eig":
            vals = np.asarray(v, float) * np.cos(phase)
            unit = "Mode shape (normalised) [-]"
            title = "Mode %d: %s Hz" % (idx + 1, fmt(s["eig"]["freqs"][idx], 5))
        elif s["kind"] == "time":
            vals = np.asarray(v, float)
            unit = "Pressure [Pa]"
            t = s["time"]["snapT"][idx] * 1000
            title = "t = %s ms" % fmt(t, 4)
            self.t_label.setText("Time: %s ms (snapshot %d of %d)" % (fmt(t, 4), idx + 1, len(s["time"]["snapT"])))
        else:
            v = np.asarray(v)
            if q == "spl":
                vals = spl(np.abs(v))
            elif q == "abs":
                vals = np.abs(v)
            elif q == "phase":
                vals = np.degrees(np.angle(v))
            else:
                vals = (v * np.exp(1j * phase)).real
            unit = QLAB[q]
            title = "%s Hz" % fmt(s["frf"]["freqs"][idx], 5)
        usable = np.ones(len(vals), bool)
        if F.get("grid"):
            usable[:F["grid"]["nG"]] = ~F["grid"]["inside"]
        # colour range
        if s["kind"] == "time":
            if "_tmax" not in F:
                F["_tmax"] = max(float(np.abs(np.asarray(x)[usable]).max()) for x in F["values"]) or 1.0
            mn, mx = -F["_tmax"], F["_tmax"]
        elif q == "re" or s["kind"] == "eig":
            m = float(np.abs(np.asarray(v)[usable]).max()) or 1.0
            mn, mx = -m, m
        elif q == "phase":
            mn, mx = -180, 180
        else:
            mn, mx = float(vals[usable].min()), float(vals[usable].max())
            if q == "spl":
                mn = max(mn, mx - 60)
            if q == "abs":
                mn = 0
            if mx <= mn:
                mx = mn + 1
        signed = s["kind"] != "frf" or q == "re"
        cmap = R["cmap"] if R["cmap"] != "auto" else ("coolwarm" if signed else "jet" if q == "phase" else "viridis")
        return vals, usable, (mn, mx), CMAPS.get(cmap, cmap), unit, title

    def draw_field(self, s, phase, update=False):
        R = self.app.P["ui"]["res"]
        F = s["field"]
        vals, usable, (mn, mx), cmap, unit, title = self.field_values(s, phase)
        norm = Normalize(mn, mx)
        cm_ = cm.get_cmap(cmap) if hasattr(cm, "get_cmap") else __import__("matplotlib").colormaps[cmap]
        pos = np.asarray(F["pos"], float)
        dim = F["dim"]
        d3 = dim == 3
        full_title = s["name"].split(" (")[0] + " – " + title
        key = (s["id"], R.get("disp"), R.get("layer"), cmap, dim)
        if update and self._field is not None and self._field["key"] == key:
            fd = self._field
            if dim == 2:
                fd["art"].set_array(vals)
                fd["art"].set_clim(mn, mx)
            elif dim == 1:
                fd["art"].set_array(vals[fd["segs"]].mean(1))
                fd["art"].set_clim(mn, mx)
            else:
                fd["art"].set_facecolor(cm_(norm(fd["W"] @ vals)))
            fd["sm"].set_clim(mn, mx)
            fd["ax"].set_title(full_title, fontsize=10)
            self.plot.draw()
            self._update_csv(pos, vals, usable, unit)
            return
        ax = self.plot.new_axes("3d" if d3 else None)
        fd = {"key": key, "ax": ax, "study": s}
        if dim == 1:
            from matplotlib.collections import LineCollection
            segs = np.asarray(F["segs"])
            art = LineCollection(pos[segs][:, :, :2], cmap=cm_, norm=norm, linewidths=7, capstyle="round")
            art.set_array(vals[segs].mean(1))
            ax.add_collection(art)
            ax.autoscale_view()
            ax.set_aspect("equal", adjustable="datalim")
            ax.margins(0.05)
            ax.set_xlabel("x [m]")
            ax.set_ylabel("y [m]")
            draw_markers(ax, {"probes": s["probes"], "sources": []}, False)
            fd["art"], fd["segs"] = art, segs
            self.hint.setText("Ducts coloured by the value along them. Use the toolbar to pan and zoom.")
        elif dim == 2:
            tris = np.asarray(F["tris"])
            art = ax.tripcolor(pos[:, 0], pos[:, 1], tris, vals, shading="gouraud", cmap=cm_, vmin=mn, vmax=mx)
            if F.get("body") is not None:
                bp = body_patch(F["body"])
                ax.add_collection(bp) if hasattr(bp, "get_paths") else ax.add_patch(bp)
            ax.set_aspect("equal")
            ax.set_xlabel("x [m]")
            ax.set_ylabel("y [m]")
            draw_markers(ax, {"probes": s["probes"], "sources": []}, False)
            fd["art"] = art
            self.hint.setText("Use the toolbar to pan and zoom.")
        else:
            ax.view_init(*getattr(self, "view3d", (25, -60)))
            verts, W, title_extra = self._faces3d(s, ax)
            full_title += title_extra
            art = Poly3DCollection(verts, facecolors=cm_(norm(W @ vals)), edgecolors="none")
            ax.add_collection3d(art, autolim=False)
            set_equal_3d(ax, pos)
            draw_markers(ax, {"probes": s["probes"], "sources": []}, True)
            fd["art"], fd["W"] = art, W
            self.hint.setText("Drag to rotate; the view is redrawn when you release the mouse.")
        sm = cm.ScalarMappable(norm=norm, cmap=cm_)
        if d3:
            cb = self.plot.fig.colorbar(sm, ax=ax, shrink=0.7, pad=0.08)
        else:
            from mpl_toolkits.axes_grid1 import make_axes_locatable
            cax = make_axes_locatable(ax).append_axes("right", size="3%", pad=0.15)
            cb = self.plot.fig.colorbar(sm, cax=cax)
        cb.set_label(unit)
        fd["sm"] = sm
        ax.set_title(full_title, fontsize=10)
        self._field = fd
        if not d3:
            self.plot.fig.tight_layout()
        self.plot.draw()
        self._update_csv(pos, vals, usable, unit)

    def _faces3d(self, s, ax):
        """Polygons to show in 3D and the matrix that maps node values to them:
        far walls (cut-away), a horizontal section through the tetrahedra, or BEM grid plus body."""
        F = s["field"]
        R = self.app.P["ui"]["res"]
        pos = np.asarray(F["pos"], float)
        tris = np.asarray(F["tris"])
        eye = eye_vector(ax)
        extra = ""
        if s["method"] == "FEM":
            faces = tris[face_normals(pos, tris) @ eye < 0]
            verts, W = list(pos[faces]), face_average(faces, len(pos))
            if R.get("disp") == "section" and F.get("tets") is not None:
                z0, z1 = pos[:, 2].min(), pos[:, 2].max()
                z = z0 + (z1 - z0) * min(0.999, max(0.001, float(R.get("layer", 0.5))))
                sv, sW = slice_tets(pos, np.asarray(F["tets"]), z)
                verts += sv
                W = sp.vstack([W, sW]).tocsr()
                extra = "  ·  section z = %s m" % fmt(z, 3)
            return verts, W, extra
        ss = F["surfStart"]
        grid, body = tris[:ss], tris[ss:]
        front = face_normals(pos, body) @ eye > 0
        faces = np.vstack([grid, body[front]])
        return list(pos[faces]), face_average(faces, len(pos)), extra

    def _update_csv(self, pos, vals, usable, unit):
        lines = ["x,y,z," + unit]
        lines += ["%.6g,%.6g,%.6g,%.6g" % (p[0], p[1], p[2], v) for p, v, u in zip(pos, vals, usable) if u]
        self.csv = "\n".join(lines)

    def _released(self, ev):
        fd = self._field
        if fd is None or getattr(fd["ax"], "name", "") != "3d" or ev.inaxes is not fd["ax"]:
            return
        self.view3d = (fd["ax"].elev, fd["ax"].azim)
        self.draw_field(fd["study"], self.phase)

    # ------------------------------------------------------------ animation
    def start_anim(self):
        if not self.timer.isActive():
            self.timer.start(50)

    def stop_anim(self):
        self.timer.stop()
        self.phase = 0.0

    def anim_step(self):
        s = self.active()
        R = self.app.P["ui"]["res"]
        if not s or not R.get("anim") or R["view"] != "field" or self.app.page != "results":
            self.timer.stop()
            return
        if s["kind"] == "time":
            R["idx"] = (R.get("idx", 0) + 1) % len(s["time"]["snapT"])
            self.t_slider.blockSignals(True)
            self.t_slider.setValue(R["idx"])
            self.t_slider.blockSignals(False)
        else:
            self.phase += 0.05 * np.pi * 1.2 * 2
        self.draw_field(s, self.phase, update=True)
