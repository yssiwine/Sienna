# PyInstaller build description for Sienna.  Build with:  pyinstaller sienna.spec
# The result is dist/Sienna/Sienna.exe.
import os

import gmsh

block_cipher = None
# gmsh.py looks for its library next to itself, so put the library at the top of the bundle
gmsh_libs = [(gmsh.libpath, ".")] if getattr(gmsh, "libpath", None) else []
here = os.path.abspath(SPECPATH)

a = Analysis(
    [os.path.join(here, "sienna_app.py")],
    pathex=[here],
    datas=[(os.path.join(here, "sienna", "resources"), os.path.join("sienna", "resources"))],
    binaries=gmsh_libs,
    hiddenimports=["gmsh", "PySide6.QtSvg", "matplotlib.backends.backend_qtagg", "scipy.special._cdflib"],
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
