"""Frequency lists and time signals."""
import math

TAU = 2 * math.pi


def freq_list(fr):
    f0 = max(float(fr["f0"]), 0.1)
    f1 = max(float(fr["f1"]), f0)
    n = max(1, round(float(fr.get("n", 1))))
    sp = fr.get("spacing", "lin")
    if sp == "third":
        out = [1000 * 2 ** (b / 3) for b in range(-20, 50)]
        out = [f for f in out if f0 * 0.999 <= f <= f1 * 1.001]
        return out or [f0]
    if n == 1:
        return [f0]
    if sp == "log":
        return [f0 * (f1 / f0) ** (i / (n - 1)) for i in range(n)]
    return [f0 + (f1 - f0) * i / (n - 1) for i in range(n)]


def signal(sig, t):
    f0 = float(sig["f0"])
    typ = sig.get("type", "burst")
    if typ == "burst":
        T = float(sig.get("cycles", 4)) / f0
        return 0.0 if t < 0 or t > T else math.sin(TAU * f0 * t) * 0.5 * (1 - math.cos(TAU * t / T))
    if typ == "gauss":
        tau = 1 / (math.pi * f0)
        t0 = 4 * tau
        return math.exp(-(((t - t0) / tau) ** 2))
    if typ == "ricker":
        t0 = 1.5 / f0
        a = (math.pi * f0 * (t - t0)) ** 2
        return (1 - 2 * a) * math.exp(-a)
    ramp = 2 / f0  # continuous sine with a smooth start
    return math.sin(TAU * f0 * t) * (0.5 * (1 - math.cos(math.pi * t / ramp)) if t < ramp else 1)


def dsignal(sig, t):
    d = 1e-4 / float(sig["f0"])
    return (signal(sig, t + d) - signal(sig, t - d)) / (2 * d)
