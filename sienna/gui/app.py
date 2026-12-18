"""Application start-up and the Sonocat-like style."""
import os
import sys
import time

from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QFont, QIcon, QPalette
from PySide6.QtWidgets import QApplication

STYLE = """
QMainWindow, QWidget { background: #f0f0f0; color: #111; }
QMenuBar { background: #ffffff; border-bottom: 1px solid #cfcfcf; }
QMenuBar::item:selected, QMenu::item:selected { background: #cde8f8; color: #111; }
QMenu { background: #ffffff; border: 1px solid #cfcfcf; }
QGroupBox { font-weight: bold; border: 1px solid #cfcfcf; margin-top: 9px; padding-top: 6px; background: #f0f0f0; }
QGroupBox::title { subcontrol-origin: margin; left: 7px; padding: 0 3px; }
QGroupBox QWidget { font-weight: normal; }
QLabel[bold="true"], QCheckBox[bold="true"] { font-weight: bold; }
QLabel[unit="true"] { color: #555; }
QLabel[note="true"] { color: #555; }
QLabel[note="warn"] { color: #b03a00; }
QLineEdit, QComboBox, QPlainTextEdit, QDateEdit, QListWidget, QTableWidget { background: #ffffff; border: 1px solid #a9a9a9; border-radius: 0; selection-background-color: #cde8f8; selection-color: #111; }
QLineEdit, QComboBox, QDateEdit { min-height: 21px; padding: 0 4px; }
QLineEdit[readOnly="true"] { background: #e6e6e6; border-color: #cfcfcf; }
QListWidget::item:selected { background: #cde8f8; color: #111; }
QTableWidget QLineEdit { border-color: transparent; background: transparent; }
QTableWidget QLineEdit:focus { border-color: #a9a9a9; background: #fff; }
QHeaderView::section { background: #ffffff; color: #555; border: 0; border-bottom: 1px solid #cfcfcf; padding: 2px 4px; }
QPushButton[cyan="true"] { background: #22b2e6; color: #fff; font-weight: bold; border: 1px solid transparent; min-height: 26px; padding: 0 10px; }
QPushButton[cyan="true"]:hover { background: #1597c8; }
QPushButton[cyan="true"]:disabled { background: #d9d9d9; color: #8a8a8a; }
QPushButton[cyan="true"]:checked { background: #0a6f96; }
QWidget#nav { background: #ffffff; border: 1px solid #cfcfcf; }
QWidget#nav QToolButton { background: transparent; border: 1px solid transparent; font-weight: bold; padding: 3px 0 5px 0; }
QWidget#nav QToolButton:hover { background: #eef7fd; }
QWidget#nav QToolButton:checked { background: #cde8f8; border-color: #9fd3f0; }
QProgressBar { border: 1px solid #a9a9a9; background: #fff; height: 16px; text-align: center; }
QProgressBar::chunk { background: #22b2e6; }
QPlainTextEdit[log="true"] { font-family: Consolas, "DejaVu Sans Mono", monospace; font-size: 9pt; }
QLabel#solverState { font-weight: bold; color: #1a8a3a; }
QLabel#solverState[busy="true"] { color: #d07000; }
QStatusBar { background: #f0f0f0; border-top: 1px solid #cfcfcf; }
QScrollArea { background: transparent; }
"""


LOG = None


def log_path():
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".local", "state")
    d = os.path.join(base, "Sienna")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "sienna.log")


def _log(msg):
    try:
        with open(LOG, "a", encoding="utf-8") as fh:
            fh.write("%s  %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except Exception:
        pass


def _show_error(title, text):
    """Message box that also works when Qt itself failed to start."""
    try:
        from PySide6.QtWidgets import QMessageBox
        if QApplication.instance() is not None:
            QMessageBox.warning(None, title, text)
            return
    except Exception:
        pass
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, text, title, 0x30)
        except Exception:
            pass


def _excepthook(etype, value, tb):
    """Show unexpected errors in a message box instead of losing them (no console with sienna-gui.exe)."""
    import traceback
    text = "".join(traceback.format_exception(etype, value, tb))
    _log("ERROR\n" + text)
    if sys.__stderr__ is not None:
        sys.__stderr__.write(text)
    _show_error("Sienna – unexpected error", "Something went wrong. Please report this message.\n"
                "It is also in the log file " + str(LOG) + "\n\n" + text[-3000:])


def main():
    global LOG
    try:
        LOG = log_path()
        with open(LOG, "w", encoding="utf-8") as fh:
            fh.write("Sienna log (Python %s, %s)\n" % (sys.version.split()[0], sys.executable))
    except Exception:
        LOG = os.devnull
    if sys.stdout is None or sys.stderr is None:  # sienna-gui.exe / pythonw: no console, send output to the log
        fh = open(LOG, "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or fh
        sys.stderr = sys.stderr or fh
    sys.excepthook = _excepthook
    try:
        _main()
    except SystemExit:
        raise
    except BaseException:
        _excepthook(*sys.exc_info())
        sys.exit(1)


def _main():
    _log("starting Qt")
    if sys.platform == "win32":  # own taskbar icon instead of the Python one
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Sienna.FEMBEM")
        except Exception:
            pass
    app = QApplication(sys.argv)
    app.setApplicationName("Sienna")
    app.setOrganizationName("Sienna")
    app.setStyle("Fusion")
    pal = QPalette()
    for role, col in [(QPalette.Window, "#f0f0f0"), (QPalette.Base, "#ffffff"), (QPalette.Text, "#111111"),
                      (QPalette.WindowText, "#111111"), (QPalette.Button, "#f0f0f0"), (QPalette.ButtonText, "#111111"),
                      (QPalette.Highlight, "#22b2e6"), (QPalette.HighlightedText, "#ffffff"), (QPalette.ToolTipBase, "#ffffe1")]:
        pal.setColor(role, QColor(col))
    app.setPalette(pal)
    f = QFont("Segoe UI", 9)
    f.setStyleHint(QFont.SansSerif)
    app.setFont(f)
    app.setStyleSheet(STYLE)
    splash = _splash()
    _log("loading numpy, scipy and matplotlib (the first start can take a minute)")
    from .mainwindow import MainWindow, RES
    app.setWindowIcon(QIcon(os.path.join(RES, "sienna.svg")))
    _log("opening the main window")
    w = MainWindow()
    w.show()
    if splash is not None:
        splash.finish(w)
    _log("ready")
    sys.exit(app.exec())


def _splash():
    """Small 'Starting Sienna…' window shown while the heavy packages load."""
    try:
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QPainter, QPixmap
        from PySide6.QtSvg import QSvgRenderer
        from PySide6.QtWidgets import QSplashScreen
        pm = QPixmap(360, 150)
        pm.fill(QColor("#ffffff"))
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        QSvgRenderer(os.path.join(os.path.dirname(os.path.dirname(__file__)), "resources", "sienna.svg")).render(p, QRectF(20, 35, 80, 80))
        p.setPen(QColor("#111111"))
        f = QFont("Segoe UI", 18)
        f.setBold(True)
        p.setFont(f)
        p.drawText(120, 75, "Sienna")
        p.setFont(QFont("Segoe UI", 9))
        p.setPen(QColor("#555555"))
        p.drawText(120, 100, "FEM/BEM acoustics")
        p.setPen(QColor("#cfcfcf"))
        p.drawRect(0, 0, 359, 149)
        p.end()
        sp = QSplashScreen(pm)
        sp.showMessage("Starting… the first start can take a minute", Qt.AlignBottom | Qt.AlignHCenter, QColor("#555555"))
        sp.show()
        QApplication.processEvents()
        return sp
    except Exception as e:
        _log("no splash screen: %s" % e)
        return None


if __name__ == "__main__":
    main()
