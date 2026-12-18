"""The Project, Geometry, Materials, Boundaries and Calculate pages."""
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPixmap, QIcon
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QPlainTextEdit, QProgressBar, QScrollArea, QTableWidget,
                               QToolButton, QVBoxLayout, QWidget)

from ..core import ref_props, material, freq_list, MATLIB, in_poly, n_boundary
from ..core.materials import porous_layer
from .views import MeshView, group_color
from .widgets import (Form, PlotCanvas, cyan, fmt, group, hbox, note, parse_float, readonly, separator, style_axes,
                      LINEC, empty_message)


def columns(left_width=360):
    """A page with a scrollable left column and an expanding right column."""
    page = QWidget()
    lay = QHBoxLayout(page)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(6)
    left = QWidget()
    ll = QVBoxLayout(left)
    ll.setContentsMargins(0, 0, 4, 0)
    ll.setSpacing(6)
    sc = QScrollArea()
    sc.setWidget(left)
    sc.setWidgetResizable(True)
    sc.setFixedWidth(left_width)
    sc.setFrameShape(QScrollArea.NoFrame)
    sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    right = QWidget()
    rl = QVBoxLayout(right)
    rl.setContentsMargins(0, 0, 0, 0)
    rl.setSpacing(6)
    lay.addWidget(sc)
    lay.addWidget(right, 1)
    return page, ll, rl


def chip_icon(color):
    pm = QPixmap(12, 12)
    pm.fill(QColor(color))
    return QIcon(pm)


BC_TYPES = [("rigid", "Rigid (sound hard)"), ("velocity", "Normal velocity"), ("pressure", "Pressure"),
            ("impedance", "Impedance"), ("absorption", "Absorption coefficient"), ("radiation", "Radiation (ρc)")]
BC_DEFAULTS = {"velocity": {"vn": 0.01, "phase": 0}, "pressure": {"p": 1, "phase": 0}, "impedance": {"zr": 2000, "zi": 0},
               "absorption": {"alpha": 0.5}, "radiation": {}, "rigid": {}}


def bc_text(b):
    t = b.get("type", "rigid")
    if t == "velocity":
        ph = float(b.get("phase", 0) or 0)
        return "vₙ = %s m/s" % fmt(b.get("vn")) + (" ∠%s°" % fmt(ph) if ph else "")
    if t == "pressure":
        return "p = %s Pa" % fmt(b.get("p"))
    if t == "impedance":
        zi = float(b.get("zi", 0))
        return "Z = %s %s %si" % (fmt(b.get("zr")), "+" if zi >= 0 else "−", fmt(abs(zi)))
    if t == "absorption":
        return "α = %s" % fmt(b.get("alpha"))
    if t == "radiation":
        return "Radiation (ρc)"
    return "Rigid"


# ====================================================================== Project
class ProjectPage:
    def __init__(self, app):
        self.app = app
        B = app.binder
        self.widget, L, R = columns(440)
        g, gl = group("Project information")
        f = Form(wide=True)
        f.row("Project name:", B.text("info.name"))
        f.row("Engineer:", B.text("info.engineer"))
        f.row("Client / location:", B.text("info.location"))
        f.row("Date:", B.date("info.date"))
        gl.addWidget(f)
        gl.addWidget(QLabel("Project comment:"))
        gl.addWidget(B.memo("info.comment"), 1)
        L.addWidget(g, 1)
        g, gl = group("Model")
        f = Form(wide=True)
        self.dim, self.dom, self.mat, self.mesh = readonly(), readonly(), readonly(), readonly()
        f.row("Dimension:", self.dim)
        f.row("Problem type:", self.dom)
        f.row("Material:", self.mat)
        f.row("Mesh:", self.mesh)
        gl.addWidget(f)
        L.addWidget(g)

        g, gl = group("Calculation overview")
        self.list = QListWidget()
        gl.addWidget(self.list, 1)
        gl.addWidget(hbox(cyan("Import", app.open_dialog), cyan("View", self.view), cyan("Remove", self.remove), stretch_first=True))
        R.addWidget(g, 1)
        g, gl = group("Solver information")
        f = Form(wide=True)
        from .. import __version__
        f.row("Version:", readonly("Sienna %s (Python desktop)" % __version__))
        f.row("FEM:", readonly("Linear triangles (2D) / tetrahedra (3D), sparse LU (SciPy)"))
        f.row("BEM:", readonly("Constant elements, collocation, CHIEF points"))
        f.row("Time convention:", readonly("e^{+iωt}, pressure in Pa (peak)"))
        gl.addWidget(f)
        R.addWidget(g)

    def refresh(self):
        P = self.app.P
        rho, c = ref_props(P["mat"])
        g = P["geo"]
        self.dim.setText("3D (extruded %s, H = %s m)" % (g["shape"], g["H"]) if int(g["dim"]) == 3 else "2D (plane, per metre depth)")
        self.dom.setText("Exterior (BEM)" if g.get("domain") == "exterior" else "Interior (FEM)")
        self.mat.setText("%s, c₀ = %s m/s" % (P["mat"].get("name") or P["mat"]["type"], fmt(c, 4)))
        self.mesh.setText(self.app.mesh_text())
        self.list.clear()
        if not self.app.studies:
            it = QListWidgetItem("No calculations yet. Go to Calculate and press Calculate.")
            it.setFlags(Qt.NoItemFlags)
            self.list.addItem(it)
        for s in self.app.studies:
            it = QListWidgetItem(s["name"])
            it.setData(Qt.UserRole, s["id"])
            self.list.addItem(it)

    def _sel(self):
        it = self.list.currentItem()
        if it is None or it.data(Qt.UserRole) is None:
            return None
        return next((s for s in self.app.studies if s["id"] == it.data(Qt.UserRole)), None)

    def view(self):
        s = self._sel()
        if s:
            for x in self.app.studies:
                x["checked"] = x is s
            self.app.active_id = s["id"]
        self.app.go("results")

    def remove(self):
        s = self._sel()
        if s:
            self.app.studies.remove(s)
            self.app.studies_changed()


# ====================================================================== Geometry
class GeometryPage:
    def __init__(self, app):
        self.app = app
        B = app.binder
        self.widget, L, R = columns()
        g, gl = group("Settings")
        fw = Form(wide=True)
        fw.row("Dimension:", B.combo("geo.dim", [(2, "2D (plane)"), (3, "3D (extruded)")]), bold=True)
        fw.row("Problem type:", B.combo("geo.domain", [("interior", "Interior – fluid inside shape (FEM)"), ("exterior", "Exterior – body in free field (BEM)")]), bold=True)
        fw.row("Shape:", B.combo("geo.shape", [("rect", "Rectangle / box"), ("circle", "Circle / cylinder"), ("lshape", "L-shape"), ("polygon", "Polygon (vertices)")]))
        gl.addWidget(fw)
        gl.addWidget(separator())
        f2 = Form()
        f2.row("Length Lx:", B.num("geo.Lx"), "[m]")
        f2.row("Width Ly:", B.num("geo.Ly"), "[m]")
        B.show_if(f2, lambda P: P["geo"]["shape"] in ("rect", "lshape"))
        gl.addWidget(f2)
        f3 = Form()
        f3.row("Cut-out in x:", B.num("geo.cx"), "[m]")
        f3.row("Cut-out in y:", B.num("geo.cy"), "[m]")
        B.show_if(f3, lambda P: P["geo"]["shape"] == "lshape")
        gl.addWidget(f3)
        f4 = Form()
        f4.row("Radius R (centre at 0,0):", B.num("geo.R"), "[m]")
        B.show_if(f4, lambda P: P["geo"]["shape"] == "circle")
        gl.addWidget(f4)
        poly = QWidget()
        pl = QVBoxLayout(poly)
        pl.setContentsMargins(0, 0, 0, 0)
        pl.addWidget(QLabel("Vertices x, y (one per line, counter-clockwise):"))
        m = B.memo("geo.poly")
        m.setStyleSheet("font-family: Consolas, 'DejaVu Sans Mono', monospace;")
        m.setFixedHeight(120)
        pl.addWidget(m)
        B.show_if(poly, lambda P: P["geo"]["shape"] == "polygon")
        gl.addWidget(poly)
        f5 = Form()
        f5.row("Height H (extrusion in z):", B.num("geo.H"), "[m]")
        B.show_if(f5, lambda P: int(P["geo"]["dim"]) == 3)
        gl.addWidget(f5)
        hole = QWidget()
        hl = QVBoxLayout(hole)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.addWidget(separator())
        hl.addWidget(B.check("geo.hole.on", "Circular obstacle (hole) in the domain"))
        f6 = Form()
        f6.row("Centre x:", B.num("geo.hole.cx"), "[m]")
        f6.row("Centre y:", B.num("geo.hole.cy"), "[m]")
        f6.row("Radius:", B.num("geo.hole.r"), "[m]")
        B.show_if(f6, lambda P: P["geo"]["hole"].get("on"))
        hl.addWidget(f6)
        B.show_if(hole, lambda P: P["geo"].get("domain") == "interior")
        gl.addWidget(hole)
        L.addWidget(g)

        g, gl = group("Mesh")
        f = Form()
        f.row("Element size h:", B.num("geo.h"), "[m]", bold=True)
        self.nn, self.ne, self.nb, self.fmax = readonly(), readonly(), readonly(), readonly()
        f.row("Nodes:", self.nn, "[-]")
        self.el_label = f.row("Elements:", self.ne, "[-]")
        f.row("Boundary elements:", self.nb, "[-]")
        f.row("Max. frequency (6 el./λ):", self.fmax, "[Hz]", bold=True)
        gl.addWidget(f)
        self.note = note()
        gl.addWidget(self.note)
        gl.addWidget(cyan("Mesh", app.remesh))
        L.addWidget(g)
        L.addStretch(1)

        g, gl = group("Geometry and mesh")
        self.cb_edges = QCheckBox("Show mesh edges")
        self.cb_edges.setChecked(True)
        self.cb_mark = QCheckBox("Show sources and result points")
        self.cb_mark.setChecked(True)
        for cb in (self.cb_edges, self.cb_mark):
            cb.toggled.connect(self.draw)
        gl.addWidget(hbox(self.cb_edges, self.cb_mark, stretch_last=True))
        self.view = MeshView()
        gl.addWidget(self.view, 1)
        R.addWidget(g, 1)

    def stats(self):
        mesh, P = self.app.mesh, self.app.P
        if mesh is None:
            for w in (self.nn, self.ne, self.nb, self.fmax):
                w.setText("–")
            return
        ext = P["geo"].get("domain") == "exterior"
        _, c = ref_props(P["mat"])
        self.nn.setText("{:,}".format(mesh.nn))
        self.ne.setText("{:,}".format(mesh.ne))
        self.el_label.setText("Tetrahedra:" if mesh.dim == 3 else "Triangles:")
        nb = n_boundary(mesh, ext)
        self.nb.setText("{:,}".format(nb))
        self.fmax.setText(fmt(c / (6 * float(P["geo"]["h"])), 4))
        if ext:
            self.note.setText("Exterior problem: only the surface (%d boundary elements) is used by the BEM solver; the interior mesh is used for CHIEF points." % nb)

    def draw(self):
        if self.app.page != "geometry":
            return
        self.view.show(self.app.mesh, self.app.P, None, self.cb_edges.isChecked(), self.cb_mark.isChecked())


# ====================================================================== Materials
class MaterialsPage:
    def __init__(self, app):
        self.app = app
        B = app.binder
        self.widget, L, R = columns()
        g, gl = group("Fluid material")
        fw = Form(wide=True)
        fw.row("Material model:", B.combo("mat.type", [("air", "Air (from temperature and pressure)"), ("fluid", "Fluid (density, speed of sound, loss)"), ("porous", "Porous absorber (Miki model)")]), bold=True)
        fw.row("Name:", B.text("mat.name"))
        gl.addWidget(fw)
        gl.addWidget(separator())
        f = Form()
        f.row("Temperature:", B.num("mat.T"), "[°C]")
        f.row("Atmospheric pressure:", B.num("mat.p0"), "[Pa]")
        B.show_if(f, lambda P: P["mat"]["type"] != "fluid")
        gl.addWidget(f)
        f = Form()
        f.row("Density ρ:", B.num("mat.rho"), "[kg/m³]")
        f.row("Speed of sound c:", B.num("mat.c"), "[m/s]")
        f.row("Loss factor η:", B.num("mat.eta"), "[-]")
        B.show_if(f, lambda P: P["mat"]["type"] == "fluid")
        gl.addWidget(f)
        f = Form()
        f.row("Flow resistivity σ:", B.num("mat.sigma"), "[Pa·s/m²]")
        f.row("Preview layer thickness:", B.num("mat.d"), "[m]")
        B.show_if(f, lambda P: P["mat"]["type"] == "porous")
        gl.addWidget(f)
        gl.addWidget(separator())
        f = Form()
        self.orho, self.oc, self.oz = readonly(), readonly(), readonly()
        f.row("Density ρ₀:", self.orho, "[kg/m³]", bold=True)
        f.row("Speed of sound c₀:", self.oc, "[m/s]", bold=True)
        f.row("Impedance ρ₀c₀:", self.oz, "[Pa·s/m]", bold=True)
        gl.addWidget(f)
        self.note = note()
        gl.addWidget(self.note)
        L.addWidget(g)
        g, gl = group("Library")
        self.lib = QListWidget()
        for name, _ in MATLIB:
            self.lib.addItem(name)
        self.lib.itemActivated.connect(self.pick)
        self.lib.itemClicked.connect(self.pick)
        gl.addWidget(self.lib)
        L.addWidget(g, 1)
        g, gl = group("Material properties")
        self.plot = PlotCanvas()
        gl.addWidget(self.plot, 1)
        R.addWidget(g, 1)

    def pick(self, item):
        m = dict(MATLIB[self.lib.row(item)][1])
        self.app.P["mat"].update(m)
        self.app.binder.sync("mat.")
        self.app.changed("mat.type")

    def refresh(self):
        P = self.app.P
        rho, c = ref_props(P["mat"])
        self.orho.setText(fmt(rho, 5))
        self.oc.setText(fmt(c, 5))
        self.oz.setText(fmt(rho * c, 5))
        t = P["mat"]["type"]
        self.note.setText("Equivalent fluid with complex, frequency-dependent density and speed of sound. Eigenfrequency and time-domain calculations use the air values."
                          if t == "porous" else "The loss factor makes the speed of sound complex: c = c₀√(1+iη)." if t == "fluid" and float(P["mat"].get("eta") or 0) > 0 else "")
        if self.app.page != "materials":
            return
        ax = self.plot.new_axes()
        fr = 20 * 1000 ** (np.arange(120) / 119)
        if t == "porous":
            d = float(P["mat"].get("d") or 0.05)
            al, zc = porous_layer(P["mat"], fr, d)
            ax.semilogx(fr, al, color=LINEC[0], lw=2, label="Absorption α, %s mm layer on a rigid wall" % fmt(d * 1000, 3))
            ax.semilogx(fr, zc.real, color=LINEC[1], label="Re(Zc)/ρ₀c₀")
            ax.semilogx(fr, zc.imag, color=LINEC[2], ls="--", label="Im(Zc)/ρ₀c₀")
            style_axes(ax, "Frequency [Hz]", "[-]")
        else:
            lam = [material(P["mat"], f)["c"].real / f for f in fr]
            ax.loglog(fr, lam, color=LINEC[0], lw=2, label="Wavelength λ = c/f")
            ax.loglog(fr, np.full(fr.shape, 6 * float(P["geo"]["h"])), color=LINEC[2], ls="--", label="6 × element size (mesh limit)")
            style_axes(ax, "Frequency [Hz]", "Length [m]")
        ax.legend(fontsize=8)
        self.plot.fig.tight_layout()
        self.plot.draw()


# ====================================================================== Boundaries
class BoundariesPage:
    def __init__(self, app):
        self.app = app
        B = app.binder
        self.widget, L, R = columns(380)
        g, gl = group("Boundary selection")
        self.list = QListWidget()
        self.list.setMaximumHeight(200)
        self.list.currentRowChanged.connect(self._row)
        gl.addWidget(self.list)
        gl.addWidget(note("Click a boundary in the list or in the view."))
        L.addWidget(g)

        g, gl = group("Boundary condition")
        f = Form(wide=True)
        self.name = readonly()
        f.row("Boundary:", self.name, bold=True)
        self.type = QComboBox()
        for v, lab in BC_TYPES:
            self.type.addItem(lab, v)
        self.type.currentIndexChanged.connect(lambda i: self.set_bc("type", self.type.itemData(i)))
        f.row("Type:", self.type)
        gl.addWidget(f)
        self.fields = {}
        self.panels = {}

        def field(form, key, label, unit):
            w = QLineEdit()
            w.setAlignment(Qt.AlignRight)
            w.textEdited.connect(lambda s, k=key: self._num(k, s))
            form.row(label, w, unit)
            self.fields.setdefault(key, []).append(w)

        for t, rows, extra in [
            ("velocity", [("vn", "Normal velocity vₙ (into fluid):", "[m/s]"), ("phase", "Phase:", "[°]")], None),
            ("pressure", [("p", "Pressure amplitude:", "[Pa]"), ("phase", "Phase:", "[°]")], None),
            ("impedance", [("zr", "Impedance, real part:", "[Pa·s/m]"), ("zi", "Impedance, imaginary part:", "[Pa·s/m]")], None),
            ("absorption", [("alpha", "Absorption coefficient α:", "[-]")], "Converted to a real normal-incidence impedance Z = ρc(1+√(1−α))/(1−√(1−α))."),
            ("radiation", [], "Plane-wave absorbing boundary, Z = ρc of the fluid."),
        ]:
            w = QWidget()
            wl = QVBoxLayout(w)
            wl.setContentsMargins(0, 0, 0, 0)
            ff = Form()
            for key, lab, unit in rows:
                field(ff, key, lab, unit)
            if rows:
                wl.addWidget(ff)
            if extra:
                wl.addWidget(note(extra))
            gl.addWidget(w)
            self.panels[t] = w
        L.addWidget(g)

        g, gl = group("Sources")
        self.src = QTableWidget()
        self.src.verticalHeader().setVisible(False)
        self.src.setSelectionMode(QAbstractItemView.NoSelection)
        gl.addWidget(self.src)
        gl.addWidget(cyan("Add point source", self.add_source))
        self.src_note = note()
        gl.addWidget(self.src_note)
        L.addWidget(g)

        g, gl = group("Incident plane wave")
        gl.addWidget(B.check("inc.on", "Include incident plane wave"))
        f = Form()
        f.row("Amplitude:", B.num("inc.A"), "[Pa]")
        f.row("Direction angle φ (from x-axis):", B.num("inc.phi"), "[°]")
        gl.addWidget(f)
        f2 = Form()
        f2.row("Elevation θ:", B.num("inc.theta"), "[°]")
        B.show_if(f2, lambda P: int(P["geo"]["dim"]) == 3)
        gl.addWidget(f2)
        B.show_if(g, lambda P: P["geo"].get("domain") == "exterior")
        L.addWidget(g)
        L.addStretch(1)

        g, gl = group("Boundaries and sources")
        self.view = MeshView()
        self.view.picked.connect(self.select)
        gl.addWidget(self.view, 1)
        self.hint = note()
        gl.addWidget(self.hint)
        R.addWidget(g, 1)
        self._src_shape = None

    # ------------------------------------------------------------
    def bc_of(self, g):
        return self.app.P["bcs"].get(g) or {"type": "rigid"}

    def refresh(self):
        self.render_list()
        self.editor()
        self.source_table()
        self.draw()

    def render_list(self):
        mesh = self.app.mesh
        self.list.blockSignals(True)
        self.list.clear()
        if mesh is None:
            self.list.addItem("No mesh")
        else:
            for i, gname in enumerate(mesh.groups):
                it = QListWidgetItem(chip_icon(group_color(i)), "%s    —  %s" % (gname, bc_text(self.bc_of(gname))))
                it.setData(Qt.UserRole, gname)
                self.list.addItem(it)
                if gname == self.app.P["ui"].get("sel"):
                    self.list.setCurrentItem(it)
        self.list.blockSignals(False)

    def _row(self, r):
        it = self.list.item(r)
        if it is not None and it.data(Qt.UserRole):
            self.select(it.data(Qt.UserRole))

    def select(self, g):
        self.app.P["ui"]["sel"] = g
        self.render_list()
        self.editor()
        self.draw()

    def editor(self):
        g = self.app.P["ui"].get("sel")
        b = self.bc_of(g or "")
        self.name.setText(g or "–")
        self.type.blockSignals(True)
        self.type.setCurrentIndex(max(0, self.type.findData(b.get("type", "rigid"))))
        self.type.blockSignals(False)
        for key, ws in self.fields.items():
            v = b.get(key, BC_DEFAULTS.get(b.get("type"), {}).get(key, ""))
            for w in ws:
                if not w.hasFocus():
                    w.setText("" if v == "" else "%g" % float(v))
        for t, w in self.panels.items():
            w.setVisible(t == b.get("type"))

    def _num(self, key, s):
        v = parse_float(s)
        if v is not None:
            self.set_bc(key, v)

    def set_bc(self, field, v):
        g = self.app.P["ui"].get("sel")
        if not g:
            return
        bcs = self.app.P["bcs"]
        b = dict(bcs.get(g) or {"type": "rigid"})
        if field == "type":
            rest = {k: x for k, x in b.items() if k != "type"}
            b = dict({"type": v}, **dict(BC_DEFAULTS.get(v, {}), **rest))
        else:
            b[field] = v
        if b["type"] == "rigid":
            bcs.pop(g, None)
        else:
            bcs[g] = b
        self.app.mark_dirty()
        self.editor()
        self.render_list()
        self.draw()
        self.app.calc_page.info()

    # ------------------------------------------------------------ sources
    def source_table(self):
        P = self.app.P
        d3 = int(P["geo"]["dim"]) == 3
        B = self.app.binder
        B.remove_prefix("sources.")
        keys = ["x", "y"] + (["z"] if d3 else [])
        heads = ["", "Name"] + ["%s [m]" % k for k in keys] + ["Q [%s]" % ("m³/s" if d3 else "m²/s"), ""]
        t = self.src
        t.clear()
        t.setColumnCount(len(heads))
        t.setRowCount(len(P["sources"]))
        t.setHorizontalHeaderLabels(heads)
        for i, s in enumerate(P["sources"]):
            cb = B.check("sources.%d.on" % i)
            t.setCellWidget(i, 0, hbox(cb))
            t.setCellWidget(i, 1, B.text("sources.%d.name" % i))
            for j, k in enumerate(keys):
                t.setCellWidget(i, 2 + j, B.num("sources.%d.%s" % (i, k)))
            t.setCellWidget(i, 2 + len(keys), B.num("sources.%d.Q" % i))
            x = QToolButton()
            x.setText("✕")
            x.setAutoRaise(True)
            x.clicked.connect(lambda _=False, i=i: self.remove_source(i))
            t.setCellWidget(i, 3 + len(keys), x)
        hh = t.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.Stretch)
        hh.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(len(heads) - 1, QHeaderView.ResizeToContents)
        t.setFixedHeight(28 + 30 * max(1, len(P["sources"])))
        B.sync("sources.")
        self.src_note.setText("Q is the volume velocity amplitude of a monopole source." if P["sources"] else
                              "No point sources. Use a velocity boundary, a pressure boundary" + (" or the incident plane wave" if P["geo"].get("domain") == "exterior" else "") +
                              " to excite the model, or add a point source.")

    def add_source(self):
        c = self.app.mesh_centre()
        S = self.app.P["sources"]
        S.append({"name": "S%d" % (len(S) + 1), "x": round(c[0], 3), "y": round(c[1], 3), "z": round(c[2], 3), "Q": 0.001, "on": True})
        self.source_table()
        self.app.changed("sources")

    def remove_source(self, i):
        self.app.P["sources"].pop(i)
        self.source_table()
        self.app.changed("sources")

    def draw(self):
        if self.app.page != "boundaries":
            return
        self.view.show(self.app.mesh, self.app.P, self.app.P["ui"].get("sel"), edges=False, markers=True)
        mesh = self.app.mesh
        self.hint.setText("Click a boundary to select it." + (" Drag to rotate." if mesh is not None and mesh.dim == 3 else ""))


# ====================================================================== Calculate
class CalculatePage:
    def __init__(self, app):
        self.app = app
        B = app.binder
        self.widget, L, R = columns(380)
        g, gl = group("Settings")
        fw = Form(wide=True)
        self.method = readonly()
        fw.row("Method:", self.method, bold=True)
        gl.addWidget(fw)
        self.c_frf = B.check("run.frf", "Frequency response")
        self.c_frf.setProperty("bold", True)
        gl.addWidget(self.c_frf)
        w = QWidget()
        wl = QVBoxLayout(w)
        wl.setContentsMargins(0, 0, 0, 0)
        f = Form()
        f.row("Start frequency:", B.num("frf.f0"), "[Hz]")
        f.row("End frequency:", B.num("frf.f1"), "[Hz]")
        f.row("Spacing:", B.combo("frf.spacing", [("lin", "Linear"), ("log", "Logarithmic"), ("third", "1/3-octave centres")]))
        wl.addWidget(f)
        f2 = Form()
        f2.row("Number of frequencies:", B.num("frf.n", integer=True), "[-]")
        B.show_if(f2, lambda P: P["frf"]["spacing"] != "third")
        wl.addWidget(f2)
        f3 = Form()
        self.df = readonly()
        f3.row("Frequency resolution:", self.df, "[Hz]", bold=True)
        wl.addWidget(f3)
        wl.addWidget(B.check("frf.field", "Store pressure fields (for field plots)"))
        B.show_if(w, lambda P: P["run"]["frf"])
        gl.addWidget(w)
        gl.addWidget(separator())
        self.c_eig = B.check("run.eig", "Eigenfrequencies")
        self.c_eig.setProperty("bold", True)
        gl.addWidget(self.c_eig)
        f = Form()
        f.row("Number of modes:", B.num("eig.n", integer=True), "[-]")
        f.row("Search from frequency:", B.num("eig.fs"), "[Hz]")
        B.show_if(f, lambda P: P["run"]["eig"])
        gl.addWidget(f)
        gl.addWidget(separator())
        self.c_time = B.check("run.time", "Time domain")
        self.c_time.setProperty("bold", True)
        gl.addWidget(self.c_time)
        w = QWidget()
        wl = QVBoxLayout(w)
        wl.setContentsMargins(0, 0, 0, 0)
        f = Form()
        f.row("Source signal:", B.combo("time.signal.type", [("burst", "Tone burst (Hann)"), ("gauss", "Gaussian pulse"), ("ricker", "Ricker wavelet"), ("sine", "Continuous sine")]))
        f.row("Signal frequency:", B.num("time.signal.f0"), "[Hz]")
        wl.addWidget(f)
        f2 = Form()
        f2.row("Number of cycles:", B.num("time.signal.cycles"), "[-]")
        B.show_if(f2, lambda P: P["time"]["signal"]["type"] == "burst")
        wl.addWidget(f2)
        f3 = Form()
        f3.row("End time:", B.num("time.tend"), "[s]")
        f3.row("Time step (0 = automatic):", B.num("time.dt"), "[s]")
        self.nst = readonly()
        f3.row("Steps / time step used:", self.nst, "", bold=True)
        f3.row("Stored snapshots:", B.num("time.snaps", integer=True), "[-]")
        wl.addWidget(f3)
        B.show_if(w, lambda P: P["run"]["time"])
        gl.addWidget(w)
        self.note = note(warn=True)
        gl.addWidget(self.note)
        L.addWidget(g)

        g, gl = group("Result points")
        self.pr = QTableWidget()
        self.pr.verticalHeader().setVisible(False)
        self.pr.setSelectionMode(QAbstractItemView.NoSelection)
        gl.addWidget(self.pr)
        gl.addWidget(cyan("Add result point", self.add_probe))
        self.pr_note = note(warn=True)
        gl.addWidget(self.pr_note)
        L.addWidget(g)

        g, gl = group("Calculate")
        f = Form(wide=True)
        self.dof = readonly()
        f.row("Degrees of freedom:", self.dof, bold=True)
        gl.addWidget(f)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setFormat("Idle")
        self.bar.setTextVisible(True)
        self.bar.setAlignment(Qt.AlignCenter)
        gl.addWidget(self.bar)
        self.b_stop = cyan("Stop", app.stop_calc)
        self.b_run = cyan("Calculate", app.run_calc)
        self.b_stop.setEnabled(False)
        gl.addWidget(hbox(self.b_stop, self.b_run))
        L.addWidget(g)
        L.addStretch(1)

        g, gl = group("Results")
        self.plot = PlotCanvas()
        gl.addWidget(self.plot, 3)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setProperty("log", True)
        self.log.setMaximumHeight(130)
        gl.addWidget(self.log)
        R.addWidget(g, 1)
        self._pr_shape = None
        self.live_plot({"f": [], "v": []}, app.P)

    # ------------------------------------------------------------
    def info(self):
        P, mesh = self.app.P, self.app.mesh
        ext = P["geo"].get("domain") == "exterior"
        self.method.setText("BEM – exterior radiation / scattering" if ext else "FEM – interior")
        self.c_eig.setEnabled(not ext)
        self.c_time.setEnabled(not ext)
        if ext:
            P["run"]["eig"] = False
            P["run"]["time"] = False
        fl = freq_list(P["frf"])
        sp = P["frf"]["spacing"]
        self.df.setText(fmt(fl[1] - fl[0], 4) if sp == "lin" and len(fl) > 1 else ("%d bands" % len(fl)) if sp == "third" else "log")
        sig = P["time"]["signal"]
        fmax = float(sig["f0"] or 1) * (1.5 if sig["type"] == "gauss" else 2)
        dt = float(P["time"]["dt"] or 0)
        dt = dt if dt > 0 else 1 / (20 * fmax)
        self.nst.setText("{:,} × {} µs".format(int(np.ceil(float(P["time"]["tend"]) / dt)), fmt(dt * 1e6, 3)))
        notes = []
        if ext:
            notes.append("Exterior problems use BEM: only the frequency response is available.")
        if mesh is not None:
            _, c = ref_props(P["mat"])
            fm = c / (6 * float(P["geo"]["h"]))
            if P["run"]["frf"] and float(P["frf"]["f1"]) > fm * 1.05:
                notes.append("End frequency is above the mesh limit (%s Hz). Results at high frequencies will be inaccurate; reduce the element size." % fmt(fm, 3))
            if P["run"]["time"] and fmax > fm * 1.05:
                notes.append("The signal contains frequencies up to %s Hz, above the mesh limit." % fmt(fmax, 3))
        any_ex = any(s.get("on", True) is not False for s in P["sources"]) or \
            any(b.get("type") == "velocity" or (b.get("type") == "pressure" and float(b.get("p", 0))) for b in P["bcs"].values()) or \
            (ext and P["inc"].get("on"))
        if not any_ex:
            notes.append("There is no excitation yet: add a source or a velocity / pressure boundary.")
        self.note.setText("\n".join(notes))
        self.note.setVisible(bool(notes))
        self.dof.setText("–" if mesh is None else ("{:,} surface unknowns (dense)".format(n_boundary(mesh, True)) if ext else "{:,} nodal pressures (sparse)".format(mesh.nn)))
        self.probe_table()
        self.app.binder.sync()
        self.probe_check()

    def probe_table(self):
        P = self.app.P
        d3 = int(P["geo"]["dim"]) == 3
        shape = (len(P["probes"]), d3)
        if shape == self._pr_shape:
            return
        self._pr_shape = shape
        B = self.app.binder
        B.remove_prefix("probes.")
        keys = ["x", "y"] + (["z"] if d3 else [])
        heads = ["Name"] + ["%s [m]" % k for k in keys] + [""]
        t = self.pr
        t.clear()
        t.setColumnCount(len(heads))
        t.setRowCount(len(P["probes"]))
        t.setHorizontalHeaderLabels(heads)
        for i in range(len(P["probes"])):
            t.setCellWidget(i, 0, B.text("probes.%d.name" % i))
            for j, k in enumerate(keys):
                t.setCellWidget(i, 1 + j, B.num("probes.%d.%s" % (i, k)))
            x = QToolButton()
            x.setText("✕")
            x.setAutoRaise(True)
            x.clicked.connect(lambda _=False, i=i: self.remove_probe(i))
            t.setCellWidget(i, len(heads) - 1, x)
        hh = t.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.Stretch)
        hh.setSectionResizeMode(len(heads) - 1, QHeaderView.ResizeToContents)
        t.setFixedHeight(28 + 30 * max(1, len(P["probes"])))
        B.sync("probes.")

    def add_probe(self):
        c = self.app.mesh_centre()
        Pr = self.app.P["probes"]
        Pr.append({"name": "P%d" % (len(Pr) + 1), "x": round(c[0], 3), "y": round(c[1], 3), "z": round(c[2], 3)})
        self.probe_table()
        self.app.changed("probes")

    def remove_probe(self, i):
        self.app.P["probes"].pop(i)
        self.probe_table()
        self.app.changed("probes")

    def probe_check(self):
        mesh, P = self.app.mesh, self.app.P
        if mesh is None:
            return
        ext = P["geo"].get("domain") == "exterior"
        bad = []
        for p in P["probes"]:
            x, y = float(p["x"]), float(p["y"])
            inside = bool(in_poly(x, y, mesh.outer)) and not any(bool(in_poly(x, y, h)) for h in (mesh.holes or []))
            inz = mesh.dim != 3 or 0 <= float(p.get("z") or 0) <= float(P["geo"]["H"])
            if (inside and inz) if ext else not (inside and inz):
                bad.append(str(p["name"]))
        self.pr_note.setText(((("Inside the body: " if ext else "Outside the fluid domain: ") + ", ".join(bad)) if bad else ""))
        self.pr_note.setVisible(bool(bad))

    def write(self, msg):
        self.log.appendPlainText(msg)

    def live_plot(self, live, P):
        ax = self.plot.new_axes()
        for k, p in enumerate(P["probes"]):
            if k < len(live["v"]):
                ax.plot(live["f"], live["v"][k], "-o", ms=3, color=LINEC[k % 8], label=str(p["name"]))
        style_axes(ax, "Frequency [Hz]", "Sound pressure level [dB re 20 µPa]")
        if not P["run"]["frf"]:
            empty_message(ax, "Frequency response not selected")
        elif not P["probes"]:
            empty_message(ax, "Add result points to see a response curve")
        elif live["f"]:
            ax.legend(fontsize=8)
        self.plot.fig.tight_layout()
        self.plot.draw()
