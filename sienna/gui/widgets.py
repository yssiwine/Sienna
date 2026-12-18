"""Small widgets and helpers shared by the pages: data binding, form rows, plot canvas."""
import math

from PySide6.QtCore import QObject, Qt, Signal, QDate
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDateEdit, QGridLayout, QGroupBox, QHBoxLayout, QLabel,
                               QLineEdit, QPlainTextEdit, QPushButton, QSizePolicy, QVBoxLayout, QWidget)

import matplotlib

matplotlib.use("QtAgg")
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

LINEC = ["#0000ff", "#008000", "#ff0000", "#00bfbf", "#bf00bf", "#bfbf00", "#000000", "#ff7f0e"]
TAB10 = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b", "#e377c2", "#7f7f7f", "#bcbd22", "#17becf"]


def fmt(v, d=4):
    """Compact number formatting for read-only fields."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "–"
    if not math.isfinite(v):
        return "–"
    a = abs(v)
    if a != 0 and (a < 1e-3 or a >= 1e6):
        return "%.2e" % v
    s = "%.*g" % (d, v)
    return s


def parse_float(s):
    try:
        v = float(str(s).replace(",", ".").strip())
        return v if math.isfinite(v) else None
    except ValueError:
        return None


# ---------------------------------------------------------------- binding
class Binder(QObject):
    """Two-way binding between widgets and paths in the project dict."""

    changed = Signal(str)

    def __init__(self, get_project):
        super().__init__()
        self.P = get_project
        self.items = []  # (widget, path, kind)
        self.shows = []  # (widget, fn(P))
        self._syncing = False

    # path helpers -------------------------------------------------
    @staticmethod
    def _key(o, k):
        return int(k) if isinstance(o, list) else k

    def get(self, path):
        o = self.P()
        for k in path.split("."):
            if o is None:
                return None
            k = self._key(o, k)
            try:
                o = o[k]
            except (KeyError, IndexError, TypeError):
                return None
        return o

    def set(self, path, v):
        ks = path.split(".")
        o = self.P()
        for k in ks[:-1]:
            k = self._key(o, k)
            if isinstance(o, dict) and o.get(k) is None:
                o[k] = {}
            o = o[k]
        o[self._key(o, ks[-1])] = v
        if not self._syncing:
            self.changed.emit(path)

    # widget factories --------------------------------------------
    def text(self, path):
        w = QLineEdit()
        w.textEdited.connect(lambda s: self.set(path, s))
        self.items.append((w, path, "text"))
        return w

    def num(self, path, integer=False):
        w = QLineEdit()
        w.setAlignment(Qt.AlignRight)

        def edited(s):
            v = parse_float(s)
            if v is not None:
                self.set(path, int(round(v)) if integer else v)
        w.textEdited.connect(edited)
        w.editingFinished.connect(lambda: self._sync_one(w, path, "num"))
        self.items.append((w, path, "num"))
        return w

    def combo(self, path, options, num=False):
        w = QComboBox()
        for val, label in options:
            w.addItem(label, val)
        w.currentIndexChanged.connect(lambda i: self.set(path, w.itemData(i)))
        self.items.append((w, path, "combo"))
        return w

    def check(self, path, label=""):
        w = QCheckBox(label)
        w.toggled.connect(lambda b: self.set(path, bool(b)))
        self.items.append((w, path, "check"))
        return w

    def memo(self, path):
        w = QPlainTextEdit()
        w.textChanged.connect(lambda: None if self._syncing else self.set(path, w.toPlainText()))
        self.items.append((w, path, "memo"))
        return w

    def date(self, path):
        w = QDateEdit()
        w.setCalendarPopup(True)
        w.setDisplayFormat("yyyy-MM-dd")
        w.dateChanged.connect(lambda d: None if self._syncing else self.set(path, d.toString("yyyy-MM-dd")))
        self.items.append((w, path, "date"))
        return w

    def show_if(self, widget, fn):
        self.shows.append((widget, fn))
        return widget

    def remove_prefix(self, prefix):
        self.items = [it for it in self.items if not it[1].startswith(prefix)]

    # syncing -----------------------------------------------------
    def _sync_one(self, w, path, kind, focus_skip=False):
        if focus_skip and w.hasFocus() and kind in ("text", "num", "memo"):
            return
        v = self.get(path)
        w.blockSignals(True)
        self._syncing = True
        try:
            if kind == "text":
                w.setText("" if v is None else str(v))
            elif kind == "num":
                w.setText("" if v is None else ("%g" % v if isinstance(v, float) else str(v)))
            elif kind == "combo":
                i = w.findData(v)
                if i < 0 and v is not None:
                    for j in range(w.count()):
                        if str(w.itemData(j)) == str(v):
                            i = j
                w.setCurrentIndex(max(i, 0))
            elif kind == "check":
                w.setChecked(bool(v))
            elif kind == "memo":
                if w.toPlainText() != (v or ""):
                    w.setPlainText(v or "")
            elif kind == "date":
                d = QDate.fromString(str(v or ""), "yyyy-MM-dd")
                w.setDate(d if d.isValid() else QDate.currentDate())
        finally:
            self._syncing = False
            w.blockSignals(False)

    def sync(self, prefix=""):
        for w, path, kind in self.items:
            if path.startswith(prefix):
                self._sync_one(w, path, kind, focus_skip=True)
        self.refresh_show()

    def refresh_show(self):
        P = self.P()
        for w, fn in self.shows:
            try:
                ok = bool(fn(P))
            except Exception:
                ok = False
            w.setVisible(ok)


# ---------------------------------------------------------------- layout helpers
def group(title, layout=None):
    g = QGroupBox(title)
    lay = layout or QVBoxLayout()
    lay.setContentsMargins(8, 6, 8, 8)
    lay.setSpacing(4)
    g.setLayout(lay)
    return g, lay


class Form(QWidget):
    """Rows of  label | input | unit  as in the Sonocat dialogs."""

    def __init__(self, wide=False):
        super().__init__()
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(6)
        self.grid.setVerticalSpacing(4)
        self.grid.setColumnStretch(0, 1)
        if wide:
            self.grid.setColumnStretch(1, 2)
        else:
            self.grid.setColumnMinimumWidth(1, 120)
            self.grid.setColumnMinimumWidth(2, 42)
        self.wide = wide
        self.r = 0

    def row(self, label, widget, unit="", bold=False):
        lab = QLabel(label)
        if bold:
            lab.setProperty("bold", True)
        self.grid.addWidget(lab, self.r, 0)
        if self.wide:
            self.grid.addWidget(widget, self.r, 1, 1, 2)
        else:
            self.grid.addWidget(widget, self.r, 1)
            u = QLabel(unit)
            u.setProperty("unit", True)
            self.grid.addWidget(u, self.r, 2)
        self.r += 1
        return lab

    def full(self, widget):
        self.grid.addWidget(widget, self.r, 0, 1, 3)
        self.r += 1
        return widget


def readonly(text=""):
    w = QLineEdit(text)
    w.setReadOnly(True)
    return w


def cyan(text, slot=None):
    b = QPushButton(text)
    b.setProperty("cyan", True)
    b.setCursor(Qt.PointingHandCursor)
    if slot:
        b.clicked.connect(slot)
    return b


def note(text="", warn=False):
    l = QLabel(text)
    l.setWordWrap(True)
    l.setProperty("note", "warn" if warn else True)
    return l


def hbox(*widgets, stretch_first=False, stretch_last=False):
    w = QWidget()
    l = QHBoxLayout(w)
    l.setContentsMargins(0, 0, 0, 0)
    l.setSpacing(4)
    if stretch_first:
        l.addStretch(1)
    for x in widgets:
        l.addWidget(x)
    if stretch_last:
        l.addStretch(1)
    return w


def separator():
    s = QWidget()
    s.setFixedHeight(1)
    s.setStyleSheet("background:#cfcfcf")
    return s


# ---------------------------------------------------------------- plots
class PlotCanvas(QWidget):
    """A matplotlib figure with the standard navigation toolbar."""

    def __init__(self, parent=None, projection=None):
        super().__init__(parent)
        self.fig = Figure(figsize=(6, 4), dpi=100, facecolor="white")
        self.canvas = FigureCanvasQTAgg(self.fig)
        self.canvas.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.toolbar = NavigationToolbar2QT(self.canvas, self)
        self.toolbar.setIconSize(self.toolbar.iconSize() * 0.9)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        lay.addWidget(self.toolbar)
        lay.addWidget(self.canvas, 1)
        self.ax = None
        self.new_axes(projection)

    def new_axes(self, projection=None):
        self.fig.clear()
        self.ax = self.fig.add_subplot(111, projection=projection)
        return self.ax

    def draw(self):
        self.canvas.draw_idle()


def style_axes(ax, xlabel="", ylabel="", title=None):
    ax.grid(True, which="major", color="#b0b0b0", lw=0.6)
    ax.grid(True, which="minor", color="#dddddd", lw=0.4)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    if title:
        ax.set_title(title, fontsize=10)


def empty_message(ax, text):
    ax.text(0.5, 0.5, text, ha="center", va="center", transform=ax.transAxes, color="#666666")
