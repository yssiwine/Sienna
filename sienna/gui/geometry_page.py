"""The Geometry page: ready-made shapes, or free geometry from points, lines, areas and volumes."""
import math

from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QHeaderView, QLabel, QLineEdit, QStackedWidget,
                               QTableWidget, QTabWidget, QToolButton, QVBoxLayout, QWidget)

from ..core import ref_props, n_boundary
from ..core import geometry as G
from .views import MeshView
from .widgets import Form, cyan, fmt, group, hbox, note, parse_float, readonly, separator

DIMS = [(1, "1D (ducts)"), (2, "2D (plane)"), (3, "3D")]
SHAPES = [("rect", "Rectangle / box"), ("circle", "Circle / cylinder"), ("lshape", "L-shape"), ("polygon", "Polygon (vertices)"),
          ("free", "Free geometry (points, lines, areas, volumes)")]


def _free(P):
    return P["geo"].get("shape") == "free"


def _dim(P):
    return int(P["geo"]["dim"])


def _table(heads):
    t = QTableWidget()
    t.verticalHeader().setVisible(False)
    t.setSelectionMode(QAbstractItemView.NoSelection)
    t.setColumnCount(len(heads))
    t.setHorizontalHeaderLabels(heads)
    return t


class QuickShapes:
    """Small forms that add a rectangle, circle, arc, line, box or extrusion to the free geometry."""

    KINDS = [("rect", "Rectangle", (1, 2, 3)), ("circle", "Circle", (1, 2, 3)), ("arc", "Circular arc", (1, 2, 3)),
             ("line", "Straight line", (1, 2, 3)), ("box", "Box", (3,)), ("extrude", "Extrude an area in z", (3,))]
    FIELDS = {
        "rect": [("x0", "Corner x:", "0"), ("y0", "Corner y:", "0"), ("w", "Width (x):", "1"), ("hh", "Height (y):", "1"), ("z", "At z:", "0")],
        "circle": [("cx", "Centre x:", "0"), ("cy", "Centre y:", "0"), ("R", "Radius:", "0.5"), ("z", "At z:", "0"),
                   ("name", "Name of its lines:", "")],
        "arc": [("cx", "Centre x:", "0"), ("cy", "Centre y:", "0"), ("R", "Radius:", "0.5"), ("a0", "Start angle [°]:", "0"),
                ("a1", "End angle [°]:", "90"), ("z", "At z:", "0"), ("name", "Name of its lines:", "")],
        "line": [("x0", "From x:", "0"), ("y0", "From y:", "0"), ("z0", "From z:", "0"), ("x1", "To x:", "1"), ("y1", "To y:", "0"), ("z1", "To z:", "0")],
        "box": [("x0", "Corner x:", "0"), ("y0", "Corner y:", "0"), ("z0", "Corner z:", "0"), ("lx", "Length x:", "1"), ("ly", "Length y:", "1"),
                ("lz", "Length z:", "1")],
        "extrude": [("area", "Area number:", "1"), ("dz", "Height dz:", "1"), ("top", "Name of the top:", "")],
    }

    def __init__(self, page):
        self.page = page
        self.widget = QWidget()
        lay = QVBoxLayout(self.widget)
        lay.setContentsMargins(0, 0, 0, 0)
        self.kind = QComboBox()
        lay.addWidget(self.kind)
        self.stack = QStackedWidget()
        self.edits, self.rows, self.forms = {}, {}, {}
        for k, label, _ in self.KINDS:
            f = Form()
            self.edits[k] = {}
            self.rows[k] = {}
            for key, lab, val in self.FIELDS[k]:
                e = QLineEdit(val)
                self.edits[k][key] = e
                self.rows[k][key] = f.row(lab, e, "" if key in ("area", "top", "a0", "a1", "name") else "[m]")
                if key == "name":
                    e.setPlaceholderText("e.g. Circle 1 (empty: Line n)")
            if k in ("rect", "circle"):
                cb = QCheckBox("Also make an area from it")
                cb.setChecked(True)
                self.edits[k]["area"] = cb
                f.full(cb)
            self.forms[k] = f
            self.stack.addWidget(f)
        lay.addWidget(self.stack)
        lay.addWidget(cyan("Add to the geometry", self.add))
        self.kind.currentIndexChanged.connect(lambda i: self._show())
        self.refresh(2)

    def refresh(self, dim):
        cur = self.kind.currentData()
        self.kind.blockSignals(True)
        self.kind.clear()
        for k, label, dims in self.KINDS:
            if dim in dims:
                self.kind.addItem(label, k)
        i = self.kind.findData(cur)
        self.kind.setCurrentIndex(max(i, 0))
        self.kind.blockSignals(False)
        self.dim = dim
        self._show()

    def _show(self):
        k = self.kind.currentData()
        if k is None:
            return
        self.stack.setCurrentWidget(self.forms[k])
        for key in ("z", "z0", "z1"):
            if key in self.edits[k]:
                vis = self.dim == 3
                self.edits[k][key].setVisible(vis)
                lab = self.rows[k][key]
                lab.setVisible(vis)
                grid = self.forms[k].grid
                r = grid.getItemPosition(grid.indexOf(lab))[0]
                unit = grid.itemAtPosition(r, 2)
                if unit is not None and unit.widget() is not None:
                    unit.widget().setVisible(vis)
        if "area" in self.edits[k] and k in ("rect", "circle"):
            self.edits[k]["area"].setVisible(self.dim > 1)

    def add(self):
        k = self.kind.currentData()
        e = self.edits[k]

        def v(key, default=0.0):
            x = parse_float(e[key].text()) if key in e else None
            return default if x is None else x
        geo = self.page.app.P["geo"]
        z = v("z") if self.dim == 3 else 0.0
        area = self.dim > 1 and k in ("rect", "circle") and e["area"].isChecked()
        try:
            if k == "rect":
                if v("w") <= 0 or v("hh") <= 0:
                    raise G.GeometryError("Width and height must be positive")
                G.add_rectangle(geo, v("x0"), v("y0"), v("w"), v("hh"), z, area)
            elif k == "circle":
                if v("R") <= 0:
                    raise G.GeometryError("The radius must be positive")
                n0 = G.next_id(geo.setdefault("lines", []))
                G.add_circle(geo, v("cx"), v("cy"), v("R"), z, area)
                self._name_lines(geo, n0, e["name"].text())
            elif k == "arc":
                if v("R") <= 0:
                    raise G.GeometryError("The radius must be positive")
                n0 = G.next_id(geo.setdefault("lines", []))
                G.add_arc(geo, v("cx"), v("cy"), v("R"), v("a0"), v("a1"), z)
                self._name_lines(geo, n0, e["name"].text())
            elif k == "line":
                d3 = self.dim == 3
                a = G._add_point(geo, v("x0"), v("y0"), v("z0") if d3 else 0.0)
                b = G._add_point(geo, v("x1"), v("y1"), v("z1") if d3 else 0.0)
                if a == b:
                    raise G.GeometryError("The two end points are the same")
                G._add_line(geo, a, b)
            elif k == "box":
                if min(v("lx"), v("ly"), v("lz")) <= 0:
                    raise G.GeometryError("The lengths must be positive")
                G.add_box(geo, v("x0"), v("y0"), v("z0"), v("lx"), v("ly"), v("lz"))
            elif k == "extrude":
                aid = int(v("area"))
                if aid not in {int(a["id"]) for a in geo.get("areas") or []}:
                    raise G.GeometryError("Area %d does not exist" % aid)
                G.add_extrusion(geo, aid, v("dz", 1.0), e["top"].text().strip())
            self.page.msg.setText("")
        except G.GeometryError as ex:
            self.page.msg.setText(str(ex))
            return
        self.page.entities_changed()

    @staticmethod
    def _name_lines(geo, first_id, name):
        name = name.strip()
        if name:
            for l in geo["lines"]:
                if int(l["id"]) >= first_id and not l.get("name"):
                    l["name"] = name


class GeometryPage:
    def __init__(self, app):
        from .pages import columns
        self.app = app
        B = app.binder
        self.widget, L, R = columns(470)
        g, gl = group("Settings")
        fw = Form(wide=True)
        fw.row("Dimension:", B.combo("geo.dim", DIMS), bold=True)
        fw.row("Problem type:", B.combo("geo.domain", [("interior", "Interior – fluid inside shape (FEM)"), ("exterior", "Exterior – body in free field (BEM)")]), bold=True)
        self.shape_row = fw.row("Shape:", B.combo("geo.shape", SHAPES))
        gl.addWidget(fw)
        gl.addWidget(separator())
        f1 = Form()
        f1.row("Duct length Lx:", B.num("geo.Lx"), "[m]")
        gl.addWidget(f1)
        B.show_if(f1, lambda P: _dim(P) == 1 and not _free(P))
        n1 = note("In 1D a ready-made shape is a straight duct with cross-section 1 m². Choose free geometry for duct networks.")
        B.show_if(n1, lambda P: _dim(P) == 1 and not _free(P))
        gl.addWidget(n1)
        tmpl = QWidget()
        tl = QVBoxLayout(tmpl)
        tl.setContentsMargins(0, 0, 0, 0)
        f2 = Form()
        f2.row("Length Lx:", B.num("geo.Lx"), "[m]")
        f2.row("Width Ly:", B.num("geo.Ly"), "[m]")
        B.show_if(f2, lambda P: P["geo"]["shape"] in ("rect", "lshape"))
        tl.addWidget(f2)
        f3 = Form()
        f3.row("Cut-out in x:", B.num("geo.cx"), "[m]")
        f3.row("Cut-out in y:", B.num("geo.cy"), "[m]")
        B.show_if(f3, lambda P: P["geo"]["shape"] == "lshape")
        tl.addWidget(f3)
        f4 = Form()
        f4.row("Radius R (centre at 0,0):", B.num("geo.R"), "[m]")
        B.show_if(f4, lambda P: P["geo"]["shape"] == "circle")
        tl.addWidget(f4)
        poly = QWidget()
        pl = QVBoxLayout(poly)
        pl.setContentsMargins(0, 0, 0, 0)
        pl.addWidget(QLabel("Vertices x, y (one per line, counter-clockwise):"))
        m = B.memo("geo.poly")
        m.setStyleSheet("font-family: Consolas, 'DejaVu Sans Mono', monospace;")
        m.setFixedHeight(120)
        pl.addWidget(m)
        B.show_if(poly, lambda P: P["geo"]["shape"] == "polygon")
        tl.addWidget(poly)
        f5 = Form()
        f5.row("Height H (extrusion in z):", B.num("geo.H"), "[m]")
        B.show_if(f5, lambda P: _dim(P) == 3)
        tl.addWidget(f5)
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
        tl.addWidget(hole)
        B.show_if(tmpl, lambda P: _dim(P) > 1 and not _free(P))
        gl.addWidget(tmpl)
        conv = cyan("Edit this shape as free geometry", self.to_free)
        conv.setToolTip("Turns the shape into points, lines, areas (and a volume in 3D) that you can change one by one.")
        B.show_if(conv, lambda P: not _free(P))
        gl.addWidget(conv)
        L.addWidget(g)

        # ---- free geometry
        g, gl = group("Free geometry")
        self.tabs = QTabWidget()
        self.t_pts = _table([])
        self.t_lin = _table([])
        self.t_are = _table([])
        self.t_vol = _table([])
        self.tab_pages = {}
        for key, t, label, add in [("points", self.t_pts, "Points", "Add point"), ("lines", self.t_lin, "Lines", "Add line"),
                                   ("areas", self.t_are, "Areas", "Add area"), ("volumes", self.t_vol, "Volumes", "Add volume")]:
            w = QWidget()
            wl = QVBoxLayout(w)
            wl.setContentsMargins(4, 4, 4, 4)
            wl.addWidget(t, 1)
            wl.addWidget(cyan(add, lambda _=False, k=key: self.add_row(k)))
            self.tab_pages[key] = (w, label)
            self.tabs.addTab(w, label)
        self.tabs.setMinimumHeight(300)
        gl.addWidget(self.tabs)
        self.help = note()
        gl.addWidget(self.help)
        gl.addWidget(separator())
        gl.addWidget(QLabel("<b>Quick shapes</b>"))
        self.quick = QuickShapes(self)
        gl.addWidget(self.quick.widget)
        gl.addWidget(separator())
        self.cb_draw = QCheckBox("Draw with the mouse (2D view): click to add points,")
        self.cb_join = QCheckBox("join each new point to the previous one with a line")
        self.cb_join.setChecked(True)
        self.cb_draw.toggled.connect(self._draw_mode)
        gl.addWidget(self.cb_draw)
        gl.addWidget(self.cb_join)
        fs = Form()
        self.snap = QLineEdit("0.05")
        fs.row("Snap to a grid of:", self.snap, "[m]")
        gl.addWidget(fs)
        gl.addWidget(note("Click near an existing point to reuse it (to close a loop). Right-click ends the line chain."))
        self.msg = note(warn=True)
        gl.addWidget(self.msg)
        gl.addWidget(cyan("Clear the free geometry", self.clear))
        B.show_if(g, _free)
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
        self.cb_ent = QCheckBox("Show points, lines and areas")
        self.cb_ent.setChecked(True)
        for cb in (self.cb_edges, self.cb_mark, self.cb_ent):
            cb.toggled.connect(self.draw)
        gl.addWidget(hbox(self.cb_edges, self.cb_mark, self.cb_ent, stretch_last=True))
        B.show_if(self.cb_ent, _free)
        self.view = MeshView()
        self.view.canvas.mpl_connect("button_press_event", self._click)
        gl.addWidget(self.view, 1)
        R.addWidget(g, 1)
        self._shape = None
        self._last_point = None

    # ------------------------------------------------------------ tables
    def tables(self, force=False):
        P = self.app.P
        geo = P["geo"]
        dim = _dim(P)
        shape = (dim, tuple(len(geo.get(k) or []) for k in ("points", "lines", "areas", "volumes")),
                 tuple(str(l.get("kind")) for l in geo.get("lines") or []), tuple(str(v.get("kind")) for v in geo.get("volumes") or []))
        if shape == self._shape and not force:
            return
        self._shape = shape
        for k in ("points", "lines", "areas", "volumes"):
            geo.setdefault(k, [])
        B = self.app.binder
        B.remove_prefix("geo.points.")
        B.remove_prefix("geo.lines.")
        B.remove_prefix("geo.areas.")
        B.remove_prefix("geo.volumes.")
        d3 = dim == 3
        # points
        heads = ["#", "x [m]", "y [m]"] + (["z [m]"] if d3 else []) + (["Name (boundary)"] if dim == 1 else []) + [""]
        self._fill(self.t_pts, heads, geo["points"], "points", lambda i, e: (
            [B.num("geo.points.%d.x" % i), B.num("geo.points.%d.y" % i)] + ([B.num("geo.points.%d.z" % i)] if d3 else []) +
            ([B.text("geo.points.%d.name" % i)] if dim == 1 else [])))
        # lines
        heads = ["#", "Type", "From", "To", "Centre"] + (["S [m²]"] if dim == 1 else []) + (["Name"] if dim > 1 else []) + [""]

        def line_cells(i, e):
            kind = B.combo("geo.lines.%d.kind" % i, [("line", "Line"), ("arc", "Arc")])
            kind.currentIndexChanged.connect(lambda _=0: self.tables(force=True))
            c = B.num("geo.lines.%d.c" % i, integer=True)
            c.setEnabled(e.get("kind") == "arc")
            c.setToolTip("Centre point of the arc (the arc goes the short way, less than 180°)")
            cells = [kind, B.num("geo.lines.%d.a" % i, integer=True), B.num("geo.lines.%d.b" % i, integer=True), c]
            if dim == 1:
                cells.append(B.num("geo.lines.%d.S" % i))
            if dim > 1:
                cells.append(B.text("geo.lines.%d.name" % i))
            return cells
        self._fill(self.t_lin, heads, geo["lines"], "lines", line_cells)
        # areas
        heads = ["#", "Lines (closed loops)", "Name (boundary)" if d3 else "Name", ""]
        self._fill(self.t_are, heads, geo["areas"], "areas", lambda i, e: [B.text("geo.areas.%d.lines" % i), B.text("geo.areas.%d.name" % i)])
        # volumes
        heads = ["#", "Type", "Areas / area", "dz [m]", "Top name", ""]

        def vol_cells(i, e):
            kind = B.combo("geo.volumes.%d.kind" % i, [("areas", "Closed areas"), ("extrude", "Extrude area")])
            kind.currentIndexChanged.connect(lambda _=0: self.tables(force=True))
            ext = e.get("kind") == "extrude"
            ar = B.num("geo.volumes.%d.area" % i, integer=True) if ext else B.text("geo.volumes.%d.areas" % i)
            dz = B.num("geo.volumes.%d.dz" % i)
            top = B.text("geo.volumes.%d.top" % i)
            dz.setEnabled(ext)
            top.setEnabled(ext)
            return [kind, ar, dz, top]
        self._fill(self.t_vol, heads, geo["volumes"], "volumes", vol_cells)
        # tab visibility
        want = {"points": True, "lines": True, "areas": dim > 1, "volumes": d3}
        for k, (w, label) in self.tab_pages.items():
            i = self.tabs.indexOf(w)
            if hasattr(self.tabs, "setTabVisible"):
                self.tabs.setTabVisible(i, want[k])
        self.help.setText({
            1: "1D: the lines are ducts with cross-section S. The free ends are the boundaries and take the point names.",
            2: "2D: areas are closed loops of lines (list the line numbers in any order; extra loops are holes). "
               "The outer lines are the boundaries; lines with the same name form one boundary.",
            3: "3D: areas are flat loops of lines (or curved ones with 3 or 4 lines). Volumes are closed sets of areas, "
               "or an area extruded in z. The outer areas are the boundaries; areas with the same name form one boundary."}[dim])
        self.quick.refresh(dim)
        B.sync("geo.")

    def _fill(self, t, heads, items, kind, cells):
        t.clear()
        t.setColumnCount(len(heads))
        t.setHorizontalHeaderLabels(heads)
        t.setRowCount(len(items))
        for i, e in enumerate(items):
            lab = QLabel(" %s" % e["id"])
            t.setCellWidget(i, 0, lab)
            for j, w in enumerate(cells(i, e)):
                t.setCellWidget(i, 1 + j, w)
            x = QToolButton()
            x.setText("✕")
            x.setAutoRaise(True)
            x.setToolTip("Delete (and everything that uses it)")
            x.clicked.connect(lambda _=False, k=kind, eid=e["id"]: self.delete(k, eid))
            t.setCellWidget(i, len(heads) - 1, x)
        hh = t.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.Stretch)
        hh.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(len(heads) - 1, QHeaderView.ResizeToContents)
        t.verticalHeader().setDefaultSectionSize(28)

    def add_row(self, kind):
        geo = self.app.P["geo"]
        items = geo.setdefault(kind, [])
        i = G.next_id(items)
        if kind == "points":
            last = items[-1] if items else {"x": 0, "y": 0, "z": 0}
            items.append({"id": i, "x": float(last.get("x") or 0) + (1 if items else 0), "y": float(last.get("y") or 0),
                          "z": float(last.get("z") or 0), "name": ""})
        elif kind == "lines":
            pts = [int(p["id"]) for p in geo.get("points") or []]
            a, b = (pts[-2], pts[-1]) if len(pts) >= 2 else (1, 2)
            items.append({"id": i, "kind": "line", "a": a, "b": b, "c": 0, "name": "", "S": 1})
        elif kind == "areas":
            items.append({"id": i, "lines": "", "name": ""})
        else:
            items.append({"id": i, "kind": "areas", "areas": "", "area": 1, "dz": 1, "top": "", "name": ""})
        self.entities_changed()

    def delete(self, kind, eid):
        n = G.delete(self.app.P["geo"], kind, eid)
        self.msg.setText("Removed %d other entities that used it." % (n - 1) if n > 1 else "")
        self.entities_changed()

    def clear(self):
        geo = self.app.P["geo"]
        for k in ("points", "lines", "areas", "volumes"):
            geo[k] = []
        self._last_point = None
        self.entities_changed()

    def to_free(self):
        geo = self.app.P["geo"]
        geo.update(G.from_template(geo))
        geo["shape"] = "free"
        self.app.binder.sync("geo.")
        self.entities_changed()

    def entities_changed(self):
        self.tables()
        self.app.changed("geo.entities")

    # ------------------------------------------------------------ mouse drawing
    def _draw_mode(self, on):
        if on:
            self.cb_ent.setChecked(True)
        self._last_point = None

    def _click(self, ev):
        if not self.cb_draw.isChecked() or not _free(self.app.P) or _dim(self.app.P) == 3:
            return
        if ev.inaxes is None or self.view.plot.toolbar.mode != "":
            return
        if ev.button == 3:
            self._last_point = None
            return
        if ev.button != 1 or ev.xdata is None:
            return
        geo = self.app.P["geo"]
        ax = ev.inaxes
        # reuse a point that is close on screen
        best, bd = None, 9.0
        for p in geo.get("points") or []:
            px, py = ax.transData.transform((float(p["x"]), float(p["y"])))
            d = math.hypot(px - ev.x, py - ev.y)
            if d < bd:
                best, bd = int(p["id"]), d
        if best is None:
            s = parse_float(self.snap.text()) or 0
            x, y = ev.xdata, ev.ydata
            if s > 0:
                x, y = round(x / s) * s, round(y / s) * s
            best = G._add_point(geo, round(x, 9), round(y, 9), 0.0)
        if self.cb_join.isChecked() and self._last_point is not None and self._last_point != best:
            G._add_line(geo, self._last_point, best)
        self._last_point = best
        self.entities_changed()

    # ------------------------------------------------------------ stats and drawing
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
        self.el_label.setText({1: "Line elements:", 2: "Triangles:", 3: "Tetrahedra:"}[mesh.dim])
        nb = n_boundary(mesh, ext)
        self.nb.setText("{:,}".format(nb))
        self.fmax.setText(fmt(c / (6 * float(P["geo"]["h"])), 4))
        if ext:
            self.note.setText("Exterior problem: only the surface (%d boundary elements) is used by the BEM solver; the interior mesh is used for CHIEF points." % nb)

    def draw(self):
        if self.app.page != "geometry":
            return
        P = self.app.P
        if _free(P):
            self.tables()
        # keep the view when only the entities change
        ent = _free(P) and self.cb_ent.isChecked()
        self.view.show(self.app.mesh, P, None, self.cb_edges.isChecked(), self.cb_mark.isChecked(), entities=ent)
