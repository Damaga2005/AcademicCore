# SPDX-License-Identifier: MIT
"""CI-6 §8.8: Fourier de un transitorio con ventanas, THD+N, SINAD, ENOB e
IMD de dos tonos.

* **Amplitud de un tono** en `f` (no en un bin): correlación de la onda con
  `e^{−jωt}` ponderada por la ventana y corregida por su ganancia coherente,
  `A = 2·|Σ w·y·e^{−jωt}| / Σ w`. Ventanas: rectangular (exacta con ciclos
  enteros de cada tono; si no, se rehúsa), **Hann** y **Blackman-Harris** de
  4 términos (para ventanas sin ciclos enteros: la fuga baja con la ventana;
  queda un error que las pruebas acotan).
* **THD+N**, **SINAD** y **ENOB** (rectangular con ciclos enteros): potencia
  alterna total `mean(y²) − mean(y)²` frente a la de la fundamental `A₁²/2`;
  `THD+N = √(P_ac − P₁)/√P₁`, `SINAD = 10·log10(P₁/(P_ac − P₁))`,
  `ENOB = (SINAD − 1,76)/6,02`.
* **IMD de dos tonos** `f1 < f2`: productos de 3.er orden `2f1 − f2` y
  `2f2 − f1`, `IMD3` en dBc respecto al tono medio y el punto de intercepción
  de salida `OIP3 = A_tono,dB + (A_tono,dB − A_IM3,dB)/2` (dB re 1 unidad de
  amplitud de pico); `IIP3 = OIP3 − ganancia` si se da la amplitud de entrada.
"""

from __future__ import annotations

import math

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

VENTANAS = ("rectangular", "hann", "blackman-harris")
_BH = (0.35875, 0.48829, 0.14128, 0.01168)


def _muestras(tiempos, valores):
    xs = [float(x) for x in tiempos]
    ys = [float(y) for y in valores]
    n = len(ys)
    if n < 8 or len(xs) != n:
        raise EntradaInvalida("Fourier: al menos 8 muestras parejas")
    paso = (xs[-1] - xs[0]) / (n - 1)
    if paso <= 0 or any(abs((xs[i + 1] - xs[i]) - paso) > abs(paso) * 1e-6
                        for i in range(n - 1)):
        raise EntradaInvalida("Fourier: el paso de muestreo no es uniforme")
    return xs, ys, n, paso


def _ventana(nombre: str, n: int) -> list:
    if nombre == "rectangular":
        return [1.0] * n
    if nombre == "hann":
        return [0.5 - 0.5 * math.cos(2 * math.pi * i / n) for i in range(n)]
    if nombre == "blackman-harris":
        a0, a1, a2, a3 = _BH
        return [a0 - a1 * math.cos(2 * math.pi * i / n) + a2 * math.cos(4 * math.pi * i / n)
                - a3 * math.cos(6 * math.pi * i / n) for i in range(n)]
    raise EntradaInvalida(f"ventana {nombre!r}: {', '.join(VENTANAS)}")


def _ciclos_enteros(n, paso, f):
    c = n * paso * f
    return abs(c - round(c)) <= 1e-6 and round(c) >= 1


def amplitud(tiempos, valores, f, ventana: str = "rectangular") -> float:
    xs, ys, n, paso = _muestras(tiempos, valores)
    f = float(f)
    if f >= 1 / (2 * paso):
        raise EntradaInvalida(f"Fourier: {f} Hz por encima de Nyquist")
    if ventana == "rectangular" and not _ciclos_enteros(n, paso, f):
        raise EntradaInvalida(f"Fourier: {n * paso * f:.6g} ciclos de {f} Hz con ventana "
                              "rectangular (fuga); use ciclos enteros o una ventana")
    w = _ventana(ventana, n)
    om = 2 * math.pi * f
    re = sum(wi * y * math.cos(om * (x - xs[0])) for wi, x, y in zip(w, xs, ys))
    im = sum(wi * y * math.sin(om * (x - xs[0])) for wi, x, y in zip(w, xs, ys))
    return 2 * math.hypot(re, im) / sum(w)


def thd_n(tiempos, valores, f0) -> dict:
    xs, ys, n, paso = _muestras(tiempos, valores)
    a1 = amplitud(tiempos, valores, f0, "rectangular")
    if a1 == 0:
        raise EntradaInvalida("THD+N: la fundamental es nula")
    media = sum(ys) / n
    p_ac = sum(y * y for y in ys) / n - media * media
    p1 = a1 * a1 / 2
    resto = max(p_ac - p1, 0.0)
    sinad = 10 * math.log10(p1 / resto) if resto > 0 else math.inf
    return {"a1": a1, "thd_n": math.sqrt(resto / p1), "sinad_db": sinad,
            "enob": (sinad - 1.76) / 6.02 if math.isfinite(sinad) else math.inf,
            "convencion": "rectangular con ciclos enteros; potencia alterna total"}


def imd(tiempos, valores, f1, f2, amplitud_entrada=None, ventana="rectangular") -> dict:
    f1, f2 = float(f1), float(f2)
    if not 0 < f1 < f2:
        raise EntradaInvalida("IMD: 0 < f1 < f2")
    if 2 * f1 - f2 <= 0:
        raise EntradaInvalida("IMD: 2·f1 − f2 debe ser positivo")
    a = {k: amplitud(tiempos, valores, f, ventana)
         for k, f in (("f1", f1), ("f2", f2), ("2f1-f2", 2 * f1 - f2), ("2f2-f1", 2 * f2 - f1))}
    tono = (a["f1"] + a["f2"]) / 2
    im3 = (a["2f1-f2"] + a["2f2-f1"]) / 2
    out = {"amplitudes": a}
    if im3 > 0 and tono > 0:
        tdb, idb = 20 * math.log10(tono), 20 * math.log10(im3)
        out["imd3_dbc"] = idb - tdb
        out["oip3_db"] = tdb + (tdb - idb) / 2
        if amplitud_entrada is not None:
            g = tdb - 20 * math.log10(float(amplitud_entrada))
            out["ganancia_db"] = g
            out["iip3_db"] = out["oip3_db"] - g
    return out


__all__ = ["VENTANAS", "amplitud", "thd_n", "imd"]
