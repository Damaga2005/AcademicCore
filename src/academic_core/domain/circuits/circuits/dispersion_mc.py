# SPDX-License-Identifier: MIT
"""CI-7 ola 24 (§8.9.1): diagrama de dispersión de un Monte Carlo.

El catálogo §8.9.1 pide para Monte Carlo un **histograma/dispersión**. El
histograma es la ola 22 (``histograma_mc``); aquí, la dispersión de dos
magnitudes de la **misma** corrida: típicamente un parámetro muestreado
(sonda de parámetro, ``R1``) frente a un observable (``V(n2)``). Cada
iteración da un par; los pares con un ``None`` (iteración fallida) se omiten
y se cuentan.

Convenciones declaradas:

* **Pearson** ``r = Sxy/√(Sxx·Syy)`` y su intervalo al 95 % por la
  transformación de **Fisher** (``atanh r ± z₀.₉₇₅/√(n−3)``, aproximada:
  supone normalidad bivariante; se avisa), con ``n ≥ 4`` y ``|r| < 1``;
* **recta de mínimos cuadrados** ``y = a + b·x`` con ``b = Sxy/Sxx`` y
  ``R² = r²``; con ``x`` constante no hay recta (se dice, no se inventa);
* la pendiente es **empírica y total**: mezcla el efecto de los demás
  parámetros que también varían; no es la derivada parcial (para eso, el
  análisis de sensibilidad). Se avisa en el texto.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, localcontext

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

_CIFRAS = 40
_Z95 = Decimal("1.959963984540054")
AVISO_PENDIENTE = ("la pendiente es empírica (todos los parámetros varían a la vez): "
                   "no es la sensibilidad parcial")


@dataclass(frozen=True)
class Dispersion:
    puntos: tuple = ()           # ((x, y), ...)
    n: int = 0
    omitidos: int = 0
    r: object = None
    r_intervalo: tuple = ()      # (bajo, alto), Fisher 95 %
    pendiente: object = None
    ordenada: object = None
    r2: object = None
    recta: tuple = ()            # dos puntos de la recta en [min x, max x]
    avisos: tuple = ()


def _atanh(x: Decimal) -> Decimal:
    return ((1 + x) / (1 - x)).ln() / 2


def _tanh(z: Decimal) -> Decimal:
    e = (2 * z).exp()
    return (e - 1) / (e + 1)


def dispersion(xs, ys) -> Dispersion:
    """La dispersión de ``ys`` frente a ``xs`` (misma longitud; ``None`` = fallo)."""
    xs, ys = tuple(xs), tuple(ys)
    if len(xs) != len(ys):
        raise EntradaInvalida(f"dispersión: {len(xs)} valores de x y {len(ys)} de y")
    pares = []
    omitidos = 0
    for x, y in zip(xs, ys):
        if x is None or y is None:
            omitidos += 1
            continue
        x, y = Decimal(str(x)), Decimal(str(y))
        if not (x.is_finite() and y.is_finite()):
            raise EntradaInvalida("dispersión: hay valores no finitos")
        pares.append((x, y))
    n = len(pares)
    avisos = []
    if omitidos:
        avisos.append(f"{omitidos} iteraciones con un fallo no se dibujan")
    if n == 0:
        return Dispersion(omitidos=omitidos,
                          avisos=tuple(avisos) + ("no hay ningún par válido",))
    with localcontext() as ctx:
        ctx.prec = _CIFRAS
        mx = sum((p[0] for p in pares), Decimal(0)) / n
        my = sum((p[1] for p in pares), Decimal(0)) / n
        sxx = sum(((x - mx) ** 2 for x, _ in pares), Decimal(0))
        syy = sum(((y - my) ** 2 for _, y in pares), Decimal(0))
        sxy = sum(((x - mx) * (y - my) for x, y in pares), Decimal(0))
        r = intervalo = b = a = r2 = None
        recta = ()
        if n < 2:
            avisos.append("con un solo par no hay correlación ni recta")
        elif sxx == 0:
            avisos.append("x no varía: sin pendiente ni correlación")
        else:
            b = sxy / sxx
            a = my - b * mx
            lo = min(p[0] for p in pares)
            hi = max(p[0] for p in pares)
            recta = ((lo, a + b * lo), (hi, a + b * hi))
            if syy == 0:
                avisos.append("y no varía: la correlación no está definida")
            else:
                r = sxy / (sxx * syy).sqrt()
                r = max(Decimal(-1), min(Decimal(1), r))
                r2 = r * r
                if n >= 4 and abs(r) < 1:
                    z = _atanh(r)
                    d = _Z95 / Decimal(n - 3).sqrt()
                    intervalo = (_tanh(z - d), _tanh(z + d))
                    avisos.append("el intervalo de r (Fisher) supone normalidad bivariante")
            avisos.append(AVISO_PENDIENTE)
        return Dispersion(tuple(pares), n, omitidos, r, intervalo or (), b, a, r2,
                          recta, tuple(avisos))


def texto_dispersion(d: Dispersion, x_nombre: str = "x", y_nombre: str = "y") -> str:
    """Resumen verbal (§17.7)."""
    if not d.n:
        return "; ".join(d.avisos)

    def g(x):
        return "—" if x is None else f"{float(x):.6g}"
    partes = [f"n = {d.n}", f"r = {g(d.r)}"]
    if d.r_intervalo:
        partes.append(f"IC 95 % de r: {g(d.r_intervalo[0])} … {g(d.r_intervalo[1])}")
    if d.pendiente is not None:
        signo = "−" if d.pendiente < 0 else "+"
        partes.append(f"{y_nombre} ≈ {g(d.ordenada)} {signo} {g(abs(d.pendiente))}·{x_nombre}")
        partes.append(f"R² = {g(d.r2)}")
    texto = " · ".join(partes)
    if d.avisos:
        texto += "\n" + "; ".join(d.avisos)
    return texto
