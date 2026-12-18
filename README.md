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
2. **Geometry** – 1D (ducts), 2D or 3D, interior problem (fluid inside the shape, FEM) or exterior problem (body in free field, BEM), and the element size. Choose a ready-made shape (rectangle, circle, L-shape or polygon, with an optional circular obstacle, extruded in 3D) or build a **free geometry**, see below.
3. **Materials** – air from temperature and pressure, a fluid with a loss factor, or a porous absorber (Miki model), with a library of common materials.
4. **Boundaries** – click a boundary in the list or in the view and set it rigid, normal velocity, pressure, impedance, absorption coefficient or radiation (ρc). Add point sources and, for exterior problems, an incident plane wave.
5. **Calculate** – frequency response, eigenfrequencies and time domain, result points, a live response plot while the solver runs, and a Stop button.
6. **Results** – response curves (SPL, |p|, Re p, phase; narrow band, 1/3 octave and octave; A and C weighting), pressure fields and mode shapes in 2D and 3D, animation, Hold on to compare runs, and CSV export. The matplotlib toolbar above each plot zooms, pans and saves figures.

### Free geometry

With *Shape: Free geometry* you build the model from entities, as in most FEM pre-processors. Each entity has a number; the tables on the Geometry page list them, and the view shows them as P1, L1, A1.

| Entity | Made of | Notes |
|---|---|---|
| Point | x, y (and z in 3D) | In 1D the free ends of the ducts are the boundaries and take the point names. |
| Line | two points, straight or a circular arc around a centre point | Arcs go the short way (less than 180°). In 1D each line is a duct with cross-section S; in 2D the outer lines are the boundaries and lines with the same name form one boundary. |
| Area | lines that form closed loops | List the line numbers in any order; extra loops are holes. Areas that share a line are joined. In 3D, flat areas, or curved ones with 3 or 4 lines. |
| Volume | closed set of areas, or an area extruded in z | 3D only. The outer areas are the boundaries; the side walls of an extrusion take the line names. |

*Quick shapes* adds a rectangle, circle, arc, straight line, box or extrusion in one step, and in 2D you can click points in the view, joined by lines. *Edit this shape as free geometry* turns a ready-made shape into entities with the same boundary names, so its boundary conditions stay valid. Deleting an entity also deletes what uses it.

Free geometry is meshed with [gmsh](https://gmsh.info), which is installed with Sienna (1D ducts are meshed by Sienna itself). The File menu has three free-geometry examples: a branched duct (1D), a vaulted hall (2D) and a room with a curved wall (3D).

![Pressure field in the 3D shoebox room, horizontal section and walls](docs/results-3d.png)

Projects are saved as `.json` files (File menu). Project files from the earlier browser version open as well. Calculation results are not stored in the file; press Calculate after opening a project. The File menu also holds eight examples.

## Analyses

| Method | Analysis | Notes |
|---|---|---|
| FEM | Frequency response | Linear line elements (1D ducts), triangles (2D) and tetrahedra (3D); sparse LU (SciPy) |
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

`tests/test_geometry.py` checks the free geometry: duct modes, ρc termination and a duct junction in 1D, rectangle, circle and joined areas in 2D, box, extruded cylinder and two joined boxes in 3D, and an exterior BEM model of a box.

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
sienna/core/         meshing (own mesher and gmsh), materials, FEM and BEM solvers (numpy / scipy)
sienna/gui/          the PySide6 user interface (pages, plots, solver thread)
sienna/project.py    project defaults, examples, JSON files
tests/               checks against analytic solutions
```

## Licence

[MIT](LICENSE). Sienna uses [gmsh](https://gmsh.info) for free geometry, which is GPL-licensed; a `Sienna.exe` that includes gmsh is therefore distributed under the GPL.
