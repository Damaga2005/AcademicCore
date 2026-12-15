# SPDX-License-Identifier: MIT
"""CI-7 ola 22 (§8.9.1): histograma de un Monte Carlo del laboratorio.

El catálogo §8.9.1 pide para Monte Carlo un **histograma/dispersión** con
«normal ajustada, percentiles, límites de especificación, ``yield``». Los
valores vienen de la traza (el ``SweepData`` del visor sobre un análisis
``MONTE_CARLO``: un valor por iteración, ``None`` las fallidas).

Convenciones declaradas:

* **clases**: de igual anchura entre el mínimo y el máximo; número por la
  regla de Sturges ``⌈log₂ n⌉ + 1`` (máx. 50) salvo que se pida otro; cada clase
  es ``[a, b)`` salvo la última, ``[a, b]``;
* **normal ajustada**: media y desviación típica **muestral** (``n − 1``); su
  densidad se escala a recuentos (``n·anchura·φ``) para superponerla;
* **percentiles**: interpolación lineal entre estadísticos de orden (el
  «tipo 7» de Hyndman-Fan, el de ``statistics.quantiles(method="inclusive")``);
* **rendimiento** (``yield``) con límites ``[LIE, LSE]`` (cualquiera puede
  faltar): el **empírico** ``k/n`` con su intervalo de **Wilson** al 95 % y
  el de la **normal ajustada**, ``Φ((LSE−μ)/σ) − Φ((LIE−μ)/σ)``, que solo vale
  si la distribución es aproximadamente normal (se avisa). ``Φ`` es la de
  ``mathlab.probabilidad`` (en coma flotante: ~1e-15).

Las iteraciones fallidas no se cuentan como valores (un fallo no es un 0);
su número se da aparte.
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass, field
from decimal import Decimal, localcontext

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

_CIFRAS = 40
_Z95 = Decimal("1.959963984540054")      # cuantil 0,975 de la normal


@dataclass(frozen=True)
class Histograma:
    bordes: tuple = ()           # n_clases + 1 bordes
    cuentas: tuple = ()
    n: int = 0
    fallidas: int = 0
    media: object = None
    sigma: object = None
    percentiles: dict = field(default_factory=dict)   # {5: x, 50: x, 95: x, ...}
    normal: tuple = ()           # ((x, recuento esperado), ...)
    lie: object = None
    lse: object = None
    rendimiento: object = None           # k/n
    wilson: tuple = ()                   # (bajo, alto)
    rendimiento_normal: object = None
    avisos: tuple = ()


def percentil(ordenados, p) -> Decimal:
    """Percentil ``p`` (0–100) de valores **ordenados**, tipo 7."""
    n = len(ordenados)
    if n == 0:
        raise EntradaInvalida("percentil de una lista vacía")
    p = Decimal(p)
    if not (0 <= p <= 100):
        raise EntradaInvalida("el percentil va de 0 a 100")
    with localcontext() as ctx:
        ctx.prec = _CIFRAS
        h = (n - 1) * p / 100
        i = int(h)
        if i >= n - 1:
            return ordenados[-1]
        return ordenados[i] + (h - i) * (ordenados[i + 1] - ordenados[i])


def wilson(k: int, n: int, z: Decimal = _Z95) -> tuple:
    """Intervalo de Wilson de una proporción ``k/n``."""
    if n <= 0 or not (0 <= k <= n):
        raise EntradaInvalida("Wilson: 0 ≤ k ≤ n y n > 0")
    with localcontext() as ctx:
        ctx.prec = _CIFRAS
        p = Decimal(k) / n
        z2 = z * z
        den = 1 + z2 / n
        centro = (p + z2 / (2 * n)) / den
        radio = z * ((p * (1 - p) / n + z2 / (4 * n * n)).sqrt()) / den
        return max(Decimal(0), centro - radio), min(Decimal(1), centro + radio)


def _sturges(n: int) -> int:
    k = 0
    while (1 << k) < n:
        k += 1
    return min(50, k + 1)


def histograma(valores, *, clases: int | None = None, lie=None, lse=None,
               puntos_normal: int = 81) -> Histograma:
    """El histograma de ``valores`` (``None`` = iteración fallida)."""
    buenos = [Decimal(str(v)) for v in valores if v is not None]
    fallidas = sum(1 for v in valores if v is None)
    if any(not v.is_finite() for v in buenos):
        raise EntradaInvalida("histograma: hay valores no finitos")
    if lie is not None and lse is not None and Decimal(lie) > Decimal(lse):
        raise EntradaInvalida("LIE > LSE")
    if clases is not None and (isinstance(clases, bool) or not isinstance(clases, int)
                               or not 1 <= clases <= 200):
        raise EntradaInvalida("clases: un entero de 1 a 200")
    n = len(buenos)
    if n == 0:
        return Histograma(fallidas=fallidas, avisos=("no hay ninguna iteración válida",))
    avisos = []
    if fallidas:
        avisos.append(f"{fallidas} iteraciones fallidas no cuentan")
    ordenados = sorted(buenos)
    with localcontext() as ctx:
        ctx.prec = _CIFRAS
        lo, hi = ordenados[0], ordenados[-1]
        k = clases or _sturges(n)
        if lo == hi:
            bordes = (lo, hi)
            cuentas = (n,)
            avisos.append("todos los valores son iguales: una sola clase")
        else:
            ancho = (hi - lo) / k
            bordes = tuple(lo + ancho * i for i in range(k)) + (hi,)
            cuentas = [0] * k
            for v in ordenados:
                # [a, b): un valor justo en un borde interior va a la clase de la
                # derecha; el máximo, a la última (cerrada)
                i = bisect_right(bordes, v) - 1
                cuentas[min(i, k - 1)] += 1
            cuentas = tuple(cuentas)
        media = sum(ordenados, Decimal(0)) / n
        sigma = None
        if n >= 2:
            sigma = (sum(((v - media) ** 2 for v in ordenados), Decimal(0)) / (n - 1)).sqrt()
        pct = {p: percentil(ordenados, p) for p in (1, 5, 25, 50, 75, 95, 99)}
        normal = ()
        if sigma and sigma > 0 and len(bordes) > 1:
            ancho_c = bordes[1] - bordes[0]
            pi = Decimal("3.14159265358979323846264338327950288419716939937510")
            a, b = media - 4 * sigma, media + 4 * sigma
            pts = []
            for j in range(puntos_normal):
                x = a + (b - a) * j / (puntos_normal - 1)
                z = (x - media) / sigma
                dens = (-(z * z) / 2).exp() / (sigma * (2 * pi).sqrt())
                pts.append((x, n * ancho_c * dens))
            normal = tuple(pts)
        rend = rend_n = None
        intervalo = ()
        if lie is not None or lse is not None:
            l_ = None if lie is None else Decimal(lie)
            u_ = None if lse is None else Decimal(lse)
            dentro = sum(1 for v in ordenados
                         if (l_ is None or v >= l_) and (u_ is None or v <= u_))
            rend = Decimal(dentro) / n
            intervalo = wilson(dentro, n)
            if sigma and sigma > 0:
                from academic_core.domain.circuits.mathlab.probabilidad_base import Phi
                arriba = Decimal(1) if u_ is None else Decimal(str(Phi(float((u_ - media) / sigma))))
                abajo = Decimal(0) if l_ is None else Decimal(str(Phi(float((l_ - media) / sigma))))
                rend_n = arriba - abajo
                avisos.append("el rendimiento de la normal ajustada solo vale si la "
                              "distribución es aproximadamente normal")
        return Histograma(bordes, cuentas, n, fallidas, media, sigma, pct, normal,
                          None if lie is None else Decimal(lie),
                          None if lse is None else Decimal(lse),
                          rend, intervalo, rend_n, tuple(avisos))


def texto_histograma(h: Histograma) -> str:
    """Resumen verbal (§17.7)."""
    if not h.n:
        return "; ".join(h.avisos)
    def g(x):
        return "—" if x is None else f"{float(x):.6g}"
    partes = [f"n = {h.n}", f"media = {g(h.media)}", f"σ = {g(h.sigma)}",
              f"P5 = {g(h.percentiles.get(5))}", f"P50 = {g(h.percentiles.get(50))}",
              f"P95 = {g(h.percentiles.get(95))}"]
    texto = " · ".join(partes)
    if h.rendimiento is not None:
        texto += (f"\nrendimiento {float(h.rendimiento) * 100:.4g} % "
                  f"(Wilson 95 %: {float(h.wilson[0]) * 100:.4g}–{float(h.wilson[1]) * 100:.4g} %)")
        if h.rendimiento_normal is not None:
            texto += f" · normal ajustada {float(h.rendimiento_normal) * 100:.4g} %"
    if h.avisos:
        texto += "\n" + "; ".join(h.avisos)
    return texto
