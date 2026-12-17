# Sienna

Acoustic simulations with the finite element method (FEM) and the boundary element method (BEM), with a desktop user interface in the style of the Sonocat software.

Sienna is a Python program. You get it with `git clone`, keep it up to date with `git pull`, and start it with a double-click on `run_sienna.bat`. You can also build a stand-alone `Sienna.exe` that runs on computers without Python.

![Calculate page with the live response of the 2D room example](docs/calculate.png)

## Install on Windows (first time)

1. Install **Python 3.10 or newer** from <https://www.python.org/downloads/>. In the first screen of the installer tick **“Add python.exe to PATH”**.
2. Install **Git** from <https://git-scm.com/download/win> (the default options are fine).
3. Open a Command Prompt in the folder where you want Sienna, for example `C:\Users\<you>\Documents`, and run:

   ```bat
   git clone https://github.com/yssiwine/Sienna.git
   ```

4. Open the new `Sienna` folder and double-click **`run_sienna.bat`**.

   The first start creates a Python environment in the folder `.venv` and installs the packages from `requirements.txt` (numpy, scipy, matplotlib, PySide6). This takes a few minutes and needs an internet connection. Later starts take a few seconds.

Tip: right-click `run_sienna.bat` → *Send to* → *Desktop (create shortcut)* to start Sienna from the desktop.

## Update

Double-click **`update_sienna.bat`**, or in a Command Prompt in the Sienna folder:

```bat
git pull
run_sienna.bat
```

`run_sienna.bat` notices when `requirements.txt` has changed and installs the new packages by itself.

## Build a stand-alone Sienna.exe (optional)

After `run_sienna.bat` has run once, double-click **`build_exe.bat`**. It installs [PyInstaller](https://pyinstaller.org) in `.venv` and writes the program to `dist\Sienna\`. Start `dist\Sienna\Sienna.exe`; to give Sienna to someone else, zip and send the whole `dist\Sienna` folder (Python is not needed on their computer).

The same build also runs on GitHub: every version tag (for example `v1.1.0`) attaches `Sienna-windows.zip` to the GitHub release, and you can start a build by hand under **Actions → Python app → Run workflow**.

## Linux and macOS

```sh
git clone https://github.com/yssiwine/Sienna.git
cd Sienna
./run_sienna.sh
```

Or with your own Python environment: `pip install -r requirements.txt` and `python -m sienna`.

## Workflow

The icon column on the left walks you through a model, as in Sonocat:

1. **Project** – name, engineer, date and comment, and an overview of the calculations you have run.
2. **Geometry** – 2D or 3D (extruded), interior problem (fluid inside the shape, FEM) or exterior problem (body in free field, BEM), rectangle, circle, L-shape or polygon, an optional circular obstacle, and the element size.
3. **Materials** – air from temperature and pressure, a fluid with a loss factor, or a porous absorber (Miki model), with a library of common materials.
4. **Boundaries** – click a boundary in the list or in the view and set it rigid, normal velocity, pressure, impedance, absorption coefficient or radiation (ρc). Add point sources and, for exterior problems, an incident plane wave.
5. **Calculate** – frequency response, eigenfrequencies and time domain, result points, a live response plot while the solver runs, and a Stop button.
6. **Results** – response curves (SPL, |p|, Re p, phase; narrow band, 1/3 octave and octave; A and C weighting), pressure fields and mode shapes in 2D and 3D, animation, Hold on to compare runs, and CSV export. The matplotlib toolbar above each plot zooms, pans and saves figures.

![Pressure field in the 3D shoebox room, horizontal section and walls](docs/results-3d.png)

Projects are saved as `.json` files (File menu). The file format is the same as the browser version, so project files can be opened in both. Calculation results are not stored in the file; press Calculate after opening a project. The File menu also holds five examples.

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

For the 2D examples the Python solvers give the same numbers as the browser version.

## Repository layout

```
run_sienna.bat       start Sienna on Windows (creates .venv on the first start)
update_sienna.bat    git pull, then start
build_exe.bat        build dist\Sienna\Sienna.exe with PyInstaller
run_sienna.sh        start Sienna on Linux / macOS
requirements.txt     Python packages
sienna.spec          PyInstaller build description
sienna/core/         meshing, materials, FEM and BEM solvers (numpy / scipy)
sienna/gui/          the PySide6 user interface (pages, plots, solver thread)
sienna/project.py    project defaults, examples, JSON files
tests/               checks against analytic solutions

src/, build.js, index.html   the earlier browser version (JavaScript)
```

## Browser version

The first version of Sienna runs in a web browser: open `index.html`, or <https://yssiwine.github.io/Sienna/>. Its source is in `src/` (`core.js` solvers, `main.js` user interface); `node build.js` rebuilds `index.html`. Every push to `main` publishes it to GitHub Pages through `.github/workflows/pages.yml`.

## Licence

[MIT](LICENSE)
