"""Fluid and porous material models.

Time convention e^{+iωt}: lossy media have a negative imaginary part of the
wavenumber, so waves decay as they travel.
"""
import numpy as np

TAU = 2 * np.pi


def air_props(T, p0):
    """Density and speed of sound of air from temperature [°C] and pressure [Pa]."""
    Tk = 273.15 + float(T)
    return float(p0) / (287.058 * Tk), 331.3 * np.sqrt(Tk / 273.15)


def material(mat, f):
    """Complex density and speed of sound at frequency f.

    Returns a dict with keys rho, c (complex) and rho0, c0 (real reference values).
    """
    t = mat.get("type", "air")
    if t in ("air", "porous"):
        rho0, c0 = air_props(mat.get("T", 20), mat.get("p0", 101325))
    else:
        rho0, c0 = float(mat.get("rho", 1.2)), float(mat.get("c", 343))
    if t == "porous":
        # Miki (1990) equivalent-fluid model, written for e^{+iωt}
        ff = max(float(f), 1e-3)
        X = ff / float(mat.get("sigma", 20000))
        A, B = X ** -0.632, X ** -0.618
        Zc = rho0 * c0 * complex(1 + 0.0699 * A, -0.107 * A)
        w = TAU * ff
        kc = (w / c0) * complex(1 + 0.109 * B, -0.160 * B)
        return {"rho": Zc * kc / w, "c": w / kc, "rho0": rho0, "c0": c0}
    eta = 0.0 if t == "air" else float(mat.get("eta", 0) or 0)
    return {"rho": complex(rho0), "c": c0 * np.sqrt(complex(1, eta)), "rho0": rho0, "c0": c0}


def ref_props(mat):
    """Real reference density and speed of sound (used for eigen and time analyses)."""
    m = material(mat, 1000)
    return m["rho0"], m["c0"]


def porous_layer(mat, freqs, d):
    """Absorption of a porous layer of thickness d on a rigid wall, and its
    normalised characteristic impedance. Returns (alpha, Zc/ρ0c0)."""
    rho0, c0 = ref_props(mat)
    z0 = rho0 * c0
    al, zc = [], []
    for f in freqs:
        m = material(mat, f)
        Zc = m["rho"] * m["c"]
        kc = TAU * f / m["c"]
        Zs = -1j * Zc / np.tan(kc * d)
        R = (Zs - z0) / (Zs + z0)
        al.append(1 - abs(R) ** 2)
        zc.append(Zc / z0)
    return np.array(al), np.array(zc)


MATLIB = [
    ("Air, 20 °C", {"type": "air", "name": "Air", "T": 20, "p0": 101325}),
    ("Air, 0 °C", {"type": "air", "name": "Air (0 °C)", "T": 0, "p0": 101325}),
    ("Water", {"type": "fluid", "name": "Water", "rho": 998, "c": 1481, "eta": 0}),
    ("Helium", {"type": "fluid", "name": "Helium", "rho": 0.166, "c": 1007, "eta": 0}),
    ("Damped air (η = 0.02)", {"type": "fluid", "name": "Damped air", "rho": 1.204, "c": 343.2, "eta": 0.02}),
    ("Glass wool, σ = 10 kPa·s/m²", {"type": "porous", "name": "Glass wool", "T": 20, "p0": 101325, "sigma": 10000}),
    ("Mineral wool, σ = 30 kPa·s/m²", {"type": "porous", "name": "Mineral wool", "T": 20, "p0": 101325, "sigma": 30000}),
]
