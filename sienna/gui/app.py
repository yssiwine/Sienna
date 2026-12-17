"""Application start-up and the Sonocat-like style."""
import os
import sys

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


def _excepthook(etype, value, tb):
    """Show unexpected errors in a message box instead of losing them (no console with pythonw/.exe)."""
    import traceback
    from PySide6.QtWidgets import QMessageBox
    text = "".join(traceback.format_exception(etype, value, tb))
    sys.__stderr__ and sys.__stderr__.write(text)
    if QApplication.instance() is not None:
        QMessageBox.warning(None, "Sienna – unexpected error", "Something went wrong. Please report this message:\n\n" + text[-3000:])


def main():
    sys.excepthook = _excepthook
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
    from .mainwindow import MainWindow, RES
    app.setWindowIcon(QIcon(os.path.join(RES, "sienna.svg")))
    w = MainWindow()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
