"""Main window: menu, icon column, pages and status bar."""
import copy
import datetime
import json
import os
import time

import numpy as np
from PySide6.QtCore import QSettings, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QIcon, QKeySequence
from PySide6.QtWidgets import (QButtonGroup, QFileDialog, QHBoxLayout, QLabel, QMainWindow, QMessageBox, QStackedWidget,
                               QToolButton, QVBoxLayout, QWidget)

from .. import __version__
from ..core import KINDNAME, make_mesh_for, mesh_estimate, n_boundary, ref_props
from ..project import EXAMPLES, default_project, example_project, load_project, merge, save_project
from .pages import BoundariesPage, CalculatePage, GeometryPage, MaterialsPage, ProjectPage, bc_text
from .results import ResultsPage, spl
from .widgets import Binder, fmt
from .worker import start_worker

RES = os.path.join(os.path.dirname(os.path.dirname(__file__)), "resources")
PAGES = [("project", "Project"), ("geometry", "Geometry"), ("materials", "Materials"), ("boundaries", "Boundaries"),
         ("calc", "Calculate"), ("results", "Results")]
MAX_NODES = 150000


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.settings = QSettings("Sienna", "Sienna")
        self.P = example_project(0)
        self.path = None
        self.studies = []
        self.study_seq = 1
        self.active_id = None
        self.mesh = None
        self.dirty = False
        self.page = "project"
        self.thread = None
        self.worker = None
        self.binder = Binder(lambda: self.P)
        self.binder.changed.connect(self.changed)
        self.mesh_timer = QTimer(singleShot=True, interval=300, timeout=self.remesh)
        self.save_timer = QTimer(singleShot=True, interval=800, timeout=self.persist)

        self.setWindowIcon(QIcon(os.path.join(RES, "sienna.svg")))
        self.resize(1360, 860)
        self._menus()
        central = QWidget()
        lay = QHBoxLayout(central)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(6)
        nav = QWidget()
        nav.setObjectName("nav")
        nl = QVBoxLayout(nav)
        nl.setContentsMargins(2, 4, 2, 4)
        nl.setSpacing(2)
        self.nav = QButtonGroup(self)
        self.nav_buttons = {}
        for key, label in PAGES:
            b = QToolButton()
            b.setText(label)
            b.setIcon(QIcon(os.path.join(RES, key + ".svg")))
            b.setIconSize(QSize(56, 52))
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setFixedWidth(84)
            b.clicked.connect(lambda _=False, k=key: self.go(k))
            self.nav.addButton(b)
            nl.addWidget(b)
            self.nav_buttons[key] = b
        nl.addStretch(1)
        lay.addWidget(nav)
        self.stack = QStackedWidget()
        lay.addWidget(self.stack, 1)
        self.setCentralWidget(central)

        self.project_page = ProjectPage(self)
        self.geo_page = GeometryPage(self)
        self.mat_page = MaterialsPage(self)
        self.bc_page = BoundariesPage(self)
        self.calc_page = CalculatePage(self)
        self.res_page = ResultsPage(self)
        self.pages = {"project": self.project_page, "geometry": self.geo_page, "materials": self.mat_page,
                      "boundaries": self.bc_page, "calc": self.calc_page, "results": self.res_page}
        for key, _ in PAGES:
            self.stack.addWidget(self.pages[key].widget)

        self.st_mesh = QLabel()
        self.st_solver = QLabel("idle")
        self.st_solver.setObjectName("solverState")
        sb = self.statusBar()
        sb.addWidget(self.st_mesh, 1)
        sb.addPermanentWidget(QLabel("Solver status:"))
        sb.addPermanentWidget(self.st_solver)

        # restore the last session's project
        saved = self.settings.value("project")
        self.path = self.settings.value("path") or None
        if saved:
            try:
                self.P = merge(default_project(), json.loads(saved))
                self.P["geo"]["dim"] = int(self.P["geo"]["dim"])
            except Exception:
                self.P = example_project(0)
        self.binder.sync()
        self.update_title()
        self.remesh()
        self.go(self.P["ui"].get("page") or "project")
        m = self.mesh
        if m is not None and ((self.P["geo"]["domain"] == "interior" and (m.dim == 2 or m.nn < 6000)) or
                              (self.P["geo"]["domain"] == "exterior" and m.dim == 2)):
            QTimer.singleShot(200, self.run_calc)

    # ------------------------------------------------------------ menus
    def _menus(self):
        mb = self.menuBar()
        m = mb.addMenu("&File")
        self._act(m, "&New project", self.new_project, QKeySequence.New)
        self._act(m, "&Open project…", self.open_dialog, QKeySequence.Open)
        self._act(m, "&Save project", self.save, QKeySequence.Save)
        self._act(m, "Save project &as…", self.save_as, QKeySequence.SaveAs)
        m.addSeparator()
        ex = m.addMenu("Examples")
        for i, (name, _) in enumerate(EXAMPLES):
            self._act(ex, name, lambda _=False, i=i: self.load(example_project(i), True))
        m.addSeparator()
        self._act(m, "E&xit", self.close, QKeySequence.Quit)
        m = mb.addMenu("&Tools")
        self._act(m, "Regenerate mesh", lambda: (self.remesh(), self.go("geometry")))
        self._act(m, "Remove all calculations", self.clear_studies)
        self._act(m, "Model summary", self.summary)
        m = mb.addMenu("&Help")
        self._act(m, "Quick guide", self.guide, QKeySequence.HelpContents)
        self._act(m, "About Sienna", self.about)

    def _act(self, menu, text, slot, key=None):
        a = QAction(text, self)
        if key is not None:
            a.setShortcut(key)
        a.triggered.connect(slot)
        menu.addAction(a)
        return a

    # ------------------------------------------------------------ navigation and changes
    def go(self, page):
        if page not in self.pages:
            page = "project"
        self.page = page
        self.P["ui"]["page"] = page
        self.nav_buttons[page].setChecked(True)
        self.stack.setCurrentWidget(self.pages[page].widget)
        if page == "geometry":
            self.geo_page.draw()
        elif page == "materials":
            self.mat_page.refresh()
        elif page == "boundaries":
            self.bc_page.refresh()
        elif page == "calc":
            self.calc_page.info()
        elif page == "results":
            self.res_page.refresh()
        elif page == "project":
            self.project_page.refresh()

    def changed(self, path):
        if not path.startswith("ui."):
            self.mark_dirty()
        self.binder.refresh_show()
        if path.startswith("geo."):
            self.mesh_timer.start()
            if path in ("geo.domain", "geo.dim"):
                self.calc_page.info()
                self.bc_page.source_table()
                self.calc_page._pr_shape = None
                self.calc_page.probe_table()
        if path.startswith("mat."):
            self.mat_page.refresh()
            self.geo_page.stats()
            self.update_status()
        if path.split(".")[0] in ("frf", "eig", "time", "run"):
            self.calc_page.info()
        if path.startswith("info."):
            self.update_title()
        if path.startswith("inc."):
            self.bc_page.draw()
        if path.startswith("probes") or path.startswith("sources"):
            self.bc_page.draw()
            self.geo_page.draw()
            self.calc_page.probe_check()
            self.calc_page.info()
        if path.startswith("ui.res."):
            if path in ("ui.res.view", "ui.res.q", "ui.res.disp"):
                self.res_page.field_sel()
            self.res_page.plot_results()

    def mark_dirty(self):
        self.dirty = True
        self.update_title()
        self.save_timer.start()

    def persist(self):
        o = {k: v for k, v in self.P.items()}
        self.settings.setValue("project", json.dumps(o))
        self.settings.setValue("path", self.path or "")

    def update_title(self):
        self.setWindowTitle("%s%s – Sienna" % (self.P["info"].get("name") or "Untitled", "*" if self.dirty else ""))

    def toast(self, msg):
        self.statusBar().showMessage(msg, 2500)

    # ------------------------------------------------------------ mesh
    def remesh(self):
        est = mesh_estimate(self.P["geo"])
        self.geo_page.note.setText("")
        if est > MAX_NODES:
            self.mesh = None
            self.geo_page.note.setText("This element size gives about {:,} nodes. Increase h to keep the calculation manageable.".format(int(est)))
        else:
            try:
                self.mesh = make_mesh_for(self.P)
            except Exception as e:
                self.mesh = None
                self.geo_page.note.setText("Meshing failed: %s" % e)
        if self.mesh is not None and self.P["ui"].get("sel") not in self.mesh.groups:
            self.P["ui"]["sel"] = self.mesh.groups[0]
        self.geo_page.stats()
        self.update_status()
        self.geo_page.draw()
        self.bc_page.refresh()
        self.calc_page.info()
        self.project_page.refresh()
        self.mat_page.refresh()

    def mesh_text(self):
        m = self.mesh
        if m is None:
            return "No mesh"
        ext = self.P["geo"].get("domain") == "exterior"
        _, c = ref_props(self.P["mat"])
        fmax = c / (6 * float(self.P["geo"]["h"]))
        s = ("BEM: {:,} boundary elements".format(n_boundary(m, True)) if ext else
             "FEM: {:,} nodes, {:,} {}".format(m.nn, m.ne, {1: "line elements", 2: "triangles", 3: "tetrahedra"}[m.dim]))
        return s + "  ·  max. frequency ≈ %s Hz" % fmt(fmax, 3)

    def update_status(self):
        self.st_mesh.setText(self.mesh_text())

    def mesh_centre(self):
        if self.mesh is None:
            return [0.0, 0.0, 0.0]
        X = self.mesh.nodes
        c = (X.min(0) + X.max(0)) / 2
        return [float(c[0]), float(c[1]), float(c[2]) if len(c) > 2 else 0.0]

    # ------------------------------------------------------------ files
    def load(self, P, autorun=False, path=None):
        if self.thread is not None:
            self.stop_calc()
        self.P = P
        self.path = path
        self.studies = []
        self.dirty = False
        self.res_page.held = []
        self.calc_page._pr_shape = None
        self.persist()
        self.binder.sync()
        self.update_title()
        self.remesh()
        self.studies_changed()
        self.calc_page.live_plot({"f": [], "v": []}, self.P)
        self.go(self.page)
        if autorun:
            QTimer.singleShot(50, self.run_calc)

    def new_project(self):
        if not self.confirm_discard():
            return
        p = default_project()
        p["info"]["name"] = "New project"
        self.load(p)
        self.go("geometry")

    def open_dialog(self):
        if not self.confirm_discard():
            return
        start = os.path.dirname(self.path) if self.path else ""
        path, _ = QFileDialog.getOpenFileName(self, "Open project", start, "Sienna projects (*.json);;All files (*)")
        if path:
            try:
                self.load(load_project(path), path=path)
                self.toast("Opened " + path)
            except Exception as e:
                QMessageBox.warning(self, "Open project", "Could not read %s:\n%s" % (os.path.basename(path), e))

    def save(self):
        if not self.path:
            return self.save_as()
        try:
            save_project(self.P, self.path)
        except OSError as e:
            QMessageBox.warning(self, "Save project", str(e))
            return False
        self.dirty = False
        self.update_title()
        self.persist()
        self.toast("Saved " + self.path)
        return True

    def save_as(self):
        name = (self.P["info"].get("name") or "project").strip().replace(" ", "_") + ".json"
        start = os.path.join(os.path.dirname(self.path), name) if self.path else name
        path, _ = QFileDialog.getSaveFileName(self, "Save project", start, "Sienna projects (*.json)")
        if not path:
            return False
        if not path.lower().endswith(".json"):
            path += ".json"
        self.path = path
        return self.save()

    def confirm_discard(self):
        if not self.dirty:
            return True
        r = QMessageBox.question(self, "Sienna", "Save the changes to “%s”?" % (self.P["info"].get("name") or "Untitled"),
                                 QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
        if r == QMessageBox.Save:
            return bool(self.save())
        return r == QMessageBox.Discard

    def closeEvent(self, ev):
        if self.dirty and not self.confirm_discard():
            ev.ignore()
            return
        self.persist()
        if self.thread is not None:
            self.worker.stop()
            self.thread.quit()
            self.thread.wait(3000)
        ev.accept()

    # ------------------------------------------------------------ calculation
    def run_calc(self):
        if self.thread is not None:
            return
        cp = self.calc_page
        if self.mesh is None:
            cp.write("No valid mesh. Check the geometry.")
            return
        P = self.P
        ext = P["geo"].get("domain") == "exterior"
        if not (P["run"]["frf"] or P["run"]["eig"] or P["run"]["time"]):
            cp.write("Select at least one calculation type.")
            self.go("calc")
            return
        if ext and self.mesh.dim == 3 and len(self.mesh.bgroup) > 6000:
            cp.write("Too many boundary elements for BEM (%d). Increase the element size." % len(self.mesh.bgroup))
            return
        Pc = copy.deepcopy({k: v for k, v in P.items() if k != "ui"})
        Pc["stamp"] = time.time()
        self.run_P = Pc
        self.t0 = time.time()
        cp.log.clear()
        cp.write("Started %s – %s" % (datetime.datetime.now().strftime("%H:%M:%S"),
                                      "BEM, %d elements" % n_boundary(self.mesh, True) if ext else "FEM, %d nodes" % self.mesh.nn))
        self.live = {"f": [], "v": [[] for _ in Pc["probes"]]}
        self.last_kind = ""
        self._live_t = 0
        cp.live_plot(self.live, Pc)
        self.set_busy(True)
        mesh = None if ext else self.mesh
        self.thread, self.worker = start_worker(Pc, mesh, self.on_progress, self.on_done, self.on_failed, self.on_cancelled)

    def stop_calc(self):
        if self.worker is not None:
            self.worker.stop()
            self.calc_page.bar.setFormat("Stopping…")

    def set_busy(self, b):
        cp = self.calc_page
        cp.b_run.setEnabled(not b)
        cp.b_stop.setEnabled(b)
        self.st_solver.setText("running" if b else "idle")
        self.st_solver.setProperty("busy", b)
        self.st_solver.style().unpolish(self.st_solver)
        self.st_solver.style().polish(self.st_solver)

    def _finish_thread(self):
        if self.thread is not None:
            self.thread.quit()
            self.thread.wait(2000)
        self.thread = None
        self.worker = None
        self.set_busy(False)

    def on_progress(self, kind, fr, msg, live):
        cp = self.calc_page
        cp.bar.setValue(int(fr * 1000))
        cp.bar.setFormat("%s: %s" % (KINDNAME[kind], msg))
        if kind != self.last_kind:
            cp.write(KINDNAME[kind] + "…")
            self.last_kind = kind
        if live is not None:
            self.live["f"].append(live["f"])
            for k, p in enumerate(live["probe"]):
                self.live["v"][k].append(float(spl(abs(p))))
            now = time.time()
            if now - self._live_t > 0.25 or fr >= 1:
                self._live_t = now
                cp.live_plot(self.live, self.run_P)

    def on_done(self, studies):
        P = self.run_P
        cp = self.calc_page
        dt = time.time() - self.t0
        self._finish_thread()
        hm = datetime.datetime.fromtimestamp(P["stamp"]).strftime("%H:%M:%S")
        for s in self.studies:
            s["checked"] = False
        for s in studies:
            s["id"] = self.study_seq
            self.study_seq += 1
            s["name"] = "%s (%s %dD) %s" % (KINDNAME[s["kind"]], s["method"], s["dim"], hm)
            s["checked"] = True
            s["project"] = P["info"]["name"]
            self.studies.append(s)
            extra = ""
            if s["kind"] == "eig":
                fs = s["eig"]["freqs"]
                extra = ": " + ", ".join(fmt(f, 4) for f in fs[:8]) + (" … Hz" if len(fs) > 8 else " Hz")
            cp.write("✓ " + s["name"] + extra)
        cp.write("Finished in %.1f s. Open Results to look at the fields." % dt)
        cp.bar.setValue(1000)
        cp.bar.setFormat("Done in %.1f s" % dt)
        self.P["ui"]["res"]["idx"] = 0
        self.active_id = studies[0]["id"] if studies else None
        cp.live_plot(self.live, P)
        tm = next((s for s in studies if s["kind"] == "time"), None)
        eg = next((s for s in studies if s["kind"] == "eig"), None)
        has_frf = any(s["kind"] == "frf" for s in studies)
        ax = cp.plot.ax
        if tm and not has_frf:
            ax = cp.plot.new_axes()
            for k, p in enumerate(P["probes"]):
                ax.plot(tm["time"]["t"] * 1000, tm["time"]["probe"][k], color=["#0000ff", "#008000", "#ff0000", "#00bfbf"][k % 4], label=p["name"])
            from .widgets import style_axes
            style_axes(ax, "Time [ms]", "Pressure [Pa]")
            if P["probes"]:
                ax.legend(fontsize=8)
        if eg:
            fs = np.array(eg["eig"]["freqs"])
            if has_frf:
                fs = fs[(fs >= float(P["frf"]["f0"])) & (fs <= float(P["frf"]["f1"]))]
            elif not tm:
                ax = cp.plot.new_axes()
                from .widgets import style_axes
                style_axes(ax, "Frequency [Hz]", "")
                ax.set_yticks([])
            if has_frf or not tm:
                for i, f in enumerate(fs):
                    ax.axvline(f, color="#d62728", ls="--", lw=1, label="Eigenfrequencies" if i == 0 else None)
                ax.legend(fontsize=8)
        cp.plot.fig.tight_layout()
        cp.plot.draw()
        self.studies_changed()

    def on_failed(self, msg):
        self._finish_thread()
        self.calc_page.write("Error: " + msg)
        self.calc_page.bar.setFormat("Failed")

    def on_cancelled(self):
        self._finish_thread()
        self.calc_page.write("Stopped by user.")
        self.calc_page.bar.setFormat("Stopped")

    def studies_changed(self):
        self.project_page.refresh()
        if self.page == "results":
            self.res_page.refresh()
        else:
            self.res_page.res_list()

    def clear_studies(self):
        self.studies = []
        self.studies_changed()

    # ------------------------------------------------------------ dialogs
    def summary(self):
        P = self.P
        rho, c = ref_props(P["mat"])
        rows = [("Project", P["info"]["name"]),
                ("Geometry", "%dD %s, %s" % (int(P["geo"]["dim"]), P["geo"]["shape"], P["geo"]["domain"])),
                ("Mesh", self.mesh_text()),
                ("Material", "%s (ρ₀ = %s kg/m³, c₀ = %s m/s)" % (P["mat"].get("name"), fmt(rho), fmt(c))),
                ("Boundaries", "; ".join("%s: %s" % (k, bc_text(v)) for k, v in P["bcs"].items()) or "all rigid"),
                ("Sources", "%d point source(s)" % len(P["sources"])),
                ("Result points", str(len(P["probes"]))),
                ("Calculations", str(len(self.studies)))]
        html = "<table cellspacing=4>" + "".join("<tr><td><b>%s</b></td><td>%s</td></tr>" % (k, v) for k, v in rows) + "</table>"
        QMessageBox.information(self, "Model summary", html)

    def guide(self):
        QMessageBox.information(self, "Quick guide", GUIDE)

    def about(self):
        QMessageBox.about(self, "About Sienna", ABOUT % __version__)


GUIDE = """<p><b>1. Project</b> – name the project and see the calculations you have run.</p>
<p><b>2. Geometry</b> – choose 1D (ducts), 2D or 3D, an interior problem (fluid inside the shape, solved with FEM) or an exterior problem (a body in free field, solved with BEM), the shape and the element size. With <i>Free geometry</i> you build the model from points, lines (straight or circular arcs), areas and volumes, or with the quick shapes. Use about 6 elements per wavelength at the highest frequency.</p>
<p><b>3. Materials</b> – air from temperature and pressure, any fluid with a loss factor, or a porous absorber (Miki model).</p>
<p><b>4. Boundaries</b> – click a boundary and set rigid, normal velocity, pressure, impedance, absorption coefficient or radiation (ρc). Add point sources, and for exterior problems an incident plane wave.</p>
<p><b>5. Calculate</b> – choose frequency response, eigenfrequencies and/or time domain, add result points and press Calculate.</p>
<p><b>6. Results</b> – tick calculations, plot responses (narrow band, 1/3 octave, octave, A/C weighting) or pressure fields and mode shapes, animate, and export the data as CSV. Use the toolbar above a plot to zoom, pan and save the figure.</p>
<p>Projects are saved as .json files (File menu). Calculations are not stored in the file; press Calculate after opening it.</p>"""

ABOUT = """<p><b>Sienna %s</b> – acoustic finite and boundary element calculations.</p>
<p>FEM: linear Helmholtz equation with linear line elements (1D ducts), triangles (2D) and tetrahedra (3D), sparse LU solver (SciPy). Free geometry is meshed with gmsh (gmsh.info, GPL). Eigenfrequencies by shift-invert Lanczos (ARPACK). Time domain by Newmark average acceleration.</p>
<p>BEM: direct collocation with constant elements, CHIEF points against irregular frequencies, plane-wave and monopole incident fields.</p>
<p>Checked against analytic room modes, plane waves in ducts, a pulse in a duct, a pulsating and a scattering cylinder, and a monopole radiated by a 3D boundary element model.</p>
<p>MIT licence.</p>"""
