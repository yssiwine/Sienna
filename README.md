# Sienna

Acoustic simulations with the finite element method (FEM) and the boundary element method (BEM), with a desktop user interface in the style of the Sonocat software.

Sienna is a Python program. You get it with `git clone`, install it in a `.venv` in the repository folder, start it from PowerShell with `.venv\Scripts\sienna-gui.exe`, and keep it up to date with `git pull`. You can also build a stand-alone `Sienna.exe` that runs on computers without Python.

![Calculate page with the live response of the 2D room example](docs/calculate.png)

## Install on Windows (first time)

You need **Python 3.10 or newer** (<https://www.python.org/downloads/>, tick “Add python.exe to PATH”) and **Git** (<https://git-scm.com/download/win>). In PowerShell:

```powershell
cd $HOME
git clone https://github.com/yssiwine/Sienna.git
cd Sienna
python -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -e .
```

This installs numpy, scipy, matplotlib and PySide6 in `.venv` and creates the program `.venv\Scripts\sienna-gui.exe`. You never need to activate the environment, so the PowerShell execution policy does not matter.

## Start Sienna

```powershell
cd $HOME\Sienna
.venv\Scripts\sienna-gui.exe
```

If the window does not appear, start Sienna with `.venv\Scripts\sienna.exe` instead: it opens the same program but shows any error in PowerShell. Start-up messages are also written to `%LOCALAPPDATA%\Sienna\sienna.log`.

## Update

```powershell
cd $HOME\Sienna
git pull
.venv\Scripts\python.exe -m pip install -e .
```

Because Sienna is installed with `-e` (editable), `git pull` alone already brings the new code; the second line only matters when new packages are needed, and is quick otherwise.

## Build a stand-alone Sienna.exe (optional)

```powershell
cd $HOME\Sienna
.venv\Scripts\python.exe -m pip install pyinstaller
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean sienna.spec
```

The program is written to `dist\Sienna\`. Start `dist\Sienna\Sienna.exe`; to give Sienna to someone else, zip and send the whole `dist\Sienna` folder (Python is not needed on their computer).

The same build also runs on GitHub: every version tag (for example `v1.1.0`) attaches `Sienna-windows.zip` to the GitHub release, and you can start a build by hand under **Actions → Python app → Run workflow**.

## Linux and macOS

```sh
git clone https://github.com/yssiwine/Sienna.git
cd Sienna
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/sienna-gui
```

## Workflow

The icon column on the left walks you through a model, as in Sonocat:

1. **Project** – name, engineer, date and comment, and an overview of the calculations you have run.
2. **Geometry** – 2D or 3D (extruded), interior problem (fluid inside the shape, FEM) or exterior problem (body in free field, BEM), rectangle, circle, L-shape or polygon, an optional circular obstacle, and the element size.
3. **Materials** – air from temperature and pressure, a fluid with a loss factor, or a porous absorber (Miki model), with a library of common materials.
4. **Boundaries** – click a boundary in the list or in the view and set it rigid, normal velocity, pressure, impedance, absorption coefficient or radiation (ρc). Add point sources and, for exterior problems, an incident plane wave.
5. **Calculate** – frequency response, eigenfrequencies and time domain, result points, a live response plot while the solver runs, and a Stop button.
6. **Results** – response curves (SPL, |p|, Re p, phase; narrow band, 1/3 octave and octave; A and C weighting), pressure fields and mode shapes in 2D and 3D, animation, Hold on to compare runs, and CSV export. The matplotlib toolbar above each plot zooms, pans and saves figures.

![Pressure field in the 3D shoebox room, horizontal section and walls](docs/results-3d.png)

Projects are saved as `.json` files (File menu). Project files from the earlier browser version open as well. Calculation results are not stored in the file; press Calculate after opening a project. The File menu also holds five examples.

## Analyses

| Method | Analysis | Notes |
|---|---|---|
| FEM | Frequency response | Linear triangles (2D) and tetrahedra (3D, extruded 2D mesh); sparse LU (SciPy) |
| FEM | Eigenfrequencies | Shift-invert Lanczos (ARPACK) |
| FEM | Time domain | Newmark average acceleration |
| BEM | Exterior radiation and scattering | Constant elements, collocation, CHIEF points against irregular frequencies |

Time convention: e^{+iωt}; pressures are peak values in Pa.

## Checks

`tests/test_analytic.py` compares the solvers with analytic solutions:

- room modes of a 2D rectangle and a 3D box,
- a duct driven by a piston and terminated by ρc (plane wave), in the frequency domain and with a pulse in the time domain,
- a pulsating cylinder and a rigid cylinder in a plane wave (2D BEM),
- the field of a monopole reproduced by a 3D boundary element model,
- all built-in examples run.

Run them with:

```sh
pip install pytest
python -m pytest
```

## Repository layout

```
pyproject.toml       package description; creates the sienna-gui program
requirements.txt     the same Python packages, for pip install -r
sienna.spec          PyInstaller build description
sienna/core/         meshing, materials, FEM and BEM solvers (numpy / scipy)
sienna/gui/          the PySide6 user interface (pages, plots, solver thread)
sienna/project.py    project defaults, examples, JSON files
tests/               checks against analytic solutions
```

## Licence

[MIT](LICENSE)
