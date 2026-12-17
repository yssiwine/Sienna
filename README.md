# Sienna

A desktop-style acoustic simulation program (FEM and BEM) that runs entirely in the browser. No installation, no server: open `index.html` and start modelling.

**Live app:** https://yssiwine.github.io/Sienna/

## Workflow

The left-hand icon column walks you through a model step by step:

1. **Project** – name, units, speed of sound and density of the medium.
2. **Geometry** – draw or parametrise a 2D domain, optionally extruded to 3D, and mesh it.
3. **Materials** – air or other fluids, and porous (equivalent-fluid) materials.
4. **Boundaries** – rigid walls, impedance/absorption, pressure or velocity sources, and point sources.
5. **Calculate** – choose an analysis and run it. Solvers run in a Web Worker so the UI stays responsive.
6. **Results** – response curves at result points and coloured pressure fields, with CSV export.

Projects can be saved and loaded as JSON.

## Analyses

| Method | Analysis | Notes |
|---|---|---|
| FEM | Frequency response | Linear triangles (2D) and tetrahedra (3D, extruded 2D mesh); sparse skyline LDLᵀ solver with RCM reordering |
| FEM | Eigenfrequencies | Shift-invert Lanczos |
| FEM | Time domain | Newmark integration |
| BEM | Exterior radiation and scattering | Constant elements, CHIEF points against irregular frequencies |

Time convention: e^{+iωt}. The solvers have been checked against analytic results for room modes, a duct terminated by ρc, and a pulsating and a scattering cylinder.

## Repository layout

```
src/ui.html     HTML/CSS template with /*CORE*/ and /*MAIN*/ placeholders
src/core.js     meshing and the FEM/BEM solvers (runs in a Web Worker)
src/main.js     user interface, plots and project handling
build.js        inlines core.js and main.js into ui.html → index.html
index.html      the built single-file app (committed so it can be opened directly)
```

## Building

Requires [Node.js](https://nodejs.org/) (any recent version, no dependencies).

```sh
node build.js
```

This writes `index.html`. Open it in a browser, or serve the folder locally, for example with `npx serve .`.

After editing anything in `src/`, run the build again and commit both the source and the new `index.html`.

## Deployment

Every push to `main` runs `.github/workflows/pages.yml`, which builds `index.html` from `src/` and publishes it to GitHub Pages. If the first run fails because Pages is not enabled, go to **Settings → Pages** and set **Source** to **GitHub Actions**, then re-run the workflow.

## Licence

[MIT](LICENSE)
