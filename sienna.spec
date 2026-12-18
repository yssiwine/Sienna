# PyInstaller build description for Sienna.  Build with:  pyinstaller sienna.spec
# (or run build_exe.bat on Windows). The result is dist/Sienna/Sienna.exe.
import os

block_cipher = None
here = os.path.abspath(SPECPATH)

a = Analysis(
    [os.path.join(here, "sienna_app.py")],
    pathex=[here],
    datas=[(os.path.join(here, "sienna", "resources"), os.path.join("sienna", "resources"))],
    hiddenimports=["PySide6.QtSvg", "matplotlib.backends.backend_qtagg", "scipy.special._cdflib"],
    excludes=["tkinter", "PyQt5", "PyQt6", "IPython", "pytest", "pandas", "lxml",
              "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtPdf", "PySide6.QtWebEngineCore"],
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Sienna",
    icon=os.path.join(here, "sienna", "resources", "sienna.ico"),
    console=False,
)
coll = COLLECT(exe, a.binaries, a.zipfiles, a.datas, name="Sienna")
