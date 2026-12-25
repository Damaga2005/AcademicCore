# SPDX-License-Identifier: MIT
"""Intervalos, momentos y simulacion, en el bloque escindido de ``probabilidad.py``.

Spec: MATH_LAB ML-9 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``probabilidad_intervalos.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: Intervalo, lee_suceso, probabilidad_intervalo, simplifica, texto_exacto, valor_de, F_por_cuadratura, momentos_numericos, Simulacion, simula, en_intervalo, redondeo_tabla, cuantil_tabla.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction
from typing import Callable

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.eventos import Generador
from academic_core.domain.circuits.mathlab.probabilidad_base import _error, fraccion
from academic_core.domain.circuits.mathlab.probabilidad_distribuciones import (
    Distribucion,
    _fmt,
    distribucion,
)
from academic_core.domain.circuits.mathlab.probabilidad_especiales import (
    integral_a_infinito,
    tanh_sinh,
)


@dataclass(frozen=True)
class Intervalo:
    lo: Fraction | None
    lo_cerrado: bool
    hi: Fraction | None
    hi_cerrado: bool

    def texto(self, v: str = "X") -> str:
        if self.lo is not None and self.hi is not None and self.lo == self.hi:
            return f"{v} = {_fmt(self.lo)}"
        if self.lo is not None and self.hi is None:
            return f"{v} {'≥' if self.lo_cerrado else '>'} {_fmt(self.lo)}"
        partes = []
        if self.lo is not None:
            partes.append(f"{_fmt(self.lo)} {'≤' if self.lo_cerrado else '<'} ")
        partes.append(v)
        if self.hi is not None:
            partes.append(f" {'≤' if self.hi_cerrado else '<'} {_fmt(self.hi)}")
        return "".join(partes)

    def interseca(self, otro: "Intervalo") -> "Intervalo":
        lo, lc = self.lo, self.lo_cerrado
        if otro.lo is not None and (lo is None or otro.lo > lo or (otro.lo == lo and not otro.lo_cerrado)):
            lo, lc = otro.lo, otro.lo_cerrado
        hi, hc = self.hi, self.hi_cerrado
        if otro.hi is not None and (hi is None or otro.hi < hi or (otro.hi == hi and not otro.hi_cerrado)):
            hi, hc = otro.hi, otro.hi_cerrado
        return Intervalo(lo, lc, hi, hc)

    def vacio(self) -> bool:
        if self.lo is None or self.hi is None:
            return False
        return self.lo > self.hi or (self.lo == self.hi and not (self.lo_cerrado and self.hi_cerrado))


_OPS = {"<=": "≤", ">=": "≥", "=<": "≤", "=>": "≥"}


def lee_suceso(texto: str) -> tuple[Intervalo, Intervalo | None]:
    """``"P(2 < X <= 5)"`` → intervalo; ``"P(X > 3 | X > 1)"`` → (A, B)."""
    t = texto.strip().replace(" ", "").replace("−", "-")
    for a, b in _OPS.items():
        t = t.replace(a, b)
    if t[:2].upper() == "P(" and t.endswith(")"):
        t = t[2:-1]
    import re

    if m := re.fullmatch(r"\|([A-Za-z])\|(<|≤)([^<>≤≥=|]+)", t):       # |X| < a es −a < X < a
        t = f"{str(-fraccion(m[3], 'el extremo'))}{m[2]}{m[1]}{m[2]}{m[3]}"
    if "|" in t:
        a, b = t.split("|", 1)
        return _un_suceso(a), _un_suceso(b)
    return _un_suceso(t), None


def _un_suceso(t: str) -> Intervalo:
    import re

    m = re.fullmatch(r"([^<>≤≥=]+)(<|≤)([A-Za-z])(<|≤)([^<>≤≥=]+)", t)
    if m:
        return Intervalo(fraccion(m.group(1), "el extremo"), m.group(2) == "≤",
                         fraccion(m.group(5), "el extremo"), m.group(4) == "≤")
    m = re.fullmatch(r"([A-Za-z])(<|≤|>|≥|=|==)([^<>≤≥=]+)", t)
    if m:
        v = fraccion(m.group(3), "el valor")
        op = m.group(2)
    else:
        m = re.fullmatch(r"([^<>≤≥=]+)(<|≤|>|≥|=|==)([A-Za-z])", t)
        if not m:
            raise _error("BAD_INPUT", f"no entiendo el suceso «{t}» (ejemplos: X <= 3, "
                                      "2 < X <= 5, X > 1 | X > 0.5)")
        v = fraccion(m.group(1), "el valor")
        op = {"<": ">", "≤": "≥", ">": "<", "≥": "≤"}.get(m.group(2), m.group(2))
    if op in ("=", "=="):
        return Intervalo(v, True, v, True)
    if op == "<":
        return Intervalo(None, False, v, False)
    if op == "≤":
        return Intervalo(None, False, v, True)
    if op == ">":
        return Intervalo(v, False, None, False)
    return Intervalo(v, True, None, False)


def probabilidad_intervalo(d: Distribucion, I: Intervalo) -> tuple[float, object]:
    """``(valor, exacto)`` de ``P(X ∈ I)``; ``exacto`` es Fraction, Expr o None."""
    if I.vacio():
        return 0.0, Fraction(0)
    if d.discreta:
        lo = -math.inf if I.lo is None else (math.ceil(I.lo) if I.lo_cerrado else math.floor(I.lo) + 1)
        hi = math.inf if I.hi is None else (math.floor(I.hi) if I.hi_cerrado else math.ceil(I.hi) - 1)
        lo = max(lo, d.soporte[0])
        hi = min(hi, d.soporte[1])
        if lo > hi:
            return 0.0, Fraction(0)

        def Fd(k):
            return 0.0 if k < d.soporte[0] else (1.0 if k >= d.soporte[1] else d.F(k))

        valor = Fd(hi) - Fd(lo - 1)
        exacto = None
        if d.F_exacta is not None:
            Fhi = Fraction(1) if hi == math.inf or hi >= d.soporte[1] else d.F_exacta(int(hi))
            Flo = Fraction(0) if lo <= d.soporte[0] else d.F_exacta(int(lo) - 1)
            exacto = _resta(Fhi, Flo)
        return valor, exacto
    a = -math.inf if I.lo is None else float(I.lo)
    b = math.inf if I.hi is None else float(I.hi)
    Fb = 1.0 if b == math.inf else d.F(b)
    Fa = 0.0 if a == -math.inf else d.F(a)
    exacto = None
    if d.F_exacta is not None:
        Eb = Fraction(1) if I.hi is None else d.F_exacta(I.hi)
        Ea = Fraction(0) if I.lo is None else d.F_exacta(I.lo)
        if Eb is not None and Ea is not None:
            exacto = _resta(Eb, Ea)
    return Fb - Fa, exacto


def _resta(a, b):
    if isinstance(a, Fraction) and isinstance(b, Fraction):
        return a - b
    if a is None or b is None:
        return None
    ea = mx.num(a) if isinstance(a, Fraction) else a
    eb = mx.num(b) if isinstance(b, Fraction) else b
    return simplifica(mx.Sub(ea, eb))


def simplifica(e: mx.Expr) -> mx.Expr:
    from academic_core.domain.circuits.mathlab import calculadoras_base as K

    try:
        e = K.pliega_constante(e)
    except Exception:  # noqa: BLE001
        pass
    q = mx.exact_value(e)
    return mx.num(q) if q is not None else e


def texto_exacto(v) -> str:
    if v is None:
        return ""
    if isinstance(v, Fraction):
        if v.denominator > 10 ** 40 or abs(v.numerator) > 10 ** 40:
            return ""          # una fracción de cientos de cifras no se lee: solo el decimal
        return str(v)
    if isinstance(v, (int,)):
        return str(v)
    if isinstance(v, mx.Expr):
        return mx.text(v).replace("+ -", "- ")
    return str(v)


def valor_de(v) -> float | None:
    if v is None:
        return None
    if isinstance(v, (Fraction, int, float)):
        return float(v)
    r = mx.valor_real(v, {})
    return None if r is None else float(r)


# ---------------------------------------------------------------------------
# segundos caminos
# ---------------------------------------------------------------------------


def F_por_cuadratura(d: Distribucion, x: float) -> float:
    """``F(x)`` integrando la densidad (tanh-sinh), sin usar la forma cerrada."""
    lo, hi = d.soporte
    if x <= lo:
        return 0.0
    if x >= hi:
        return 1.0
    if math.isfinite(lo):
        cortes = [lo, *(c for c in d.extra.get("quiebros", ()) if lo < c < x), x]      # donde la densidad tiene un pico, se parte
        return sum(tanh_sinh(d.densidad, a, b) for a, b in zip(cortes, cortes[1:]))
    # simétricas respecto de su centro (normal, t, Laplace): ½ ± ∫ desde el centro
    centro = float(d.parametros.get("μ", 0)) if d.nombre in ("normal", "Laplace") else 0.0
    if x >= centro:
        return 0.5 + tanh_sinh(d.densidad, centro, x)
    return 0.5 - tanh_sinh(d.densidad, x, centro)


def momentos_numericos(d: Distribucion) -> tuple[float, float] | None:
    """``(E[X], Var X)`` sumando o integrando, sin las fórmulas de la familia."""
    if d.discreta:
        lo = int(d.soporte[0])
        try:   # una ventana de ±40σ alrededor de la media (Poisson con λ = 10⁶)
            m0, v0 = float(d.media_f()), float(d.varianza_f())
            lo = max(lo, int(m0 - 40 * math.sqrt(v0) - 1))
        except (TypeError, ValueError):
            pass
        s0 = s1 = s2 = 0.0
        k = lo
        while k <= d.soporte[1] and k < lo + 200000:
            p = float(d.densidad(k))  # vía numérica: en float (en Fraction,
            # (1−p)^k con k ~ 1/p cuelga con miles de cifras: P1c de PPE-2025)
            s0 += p
            s1 += k * p
            s2 += k * k * p
            if k > lo + 50 and s0 > 1 - 1e-15 and p < 1e-18:
                break
            k += 1
        m = s1 / s0
        return m, s2 / s0 - m * m
    lo, hi = d.soporte
    if "en_logaritmo" in d.extra:                            # colas largas: x = e^y, desde el centro hacia los dos lados
        c, ancho, log_f = d.extra["en_logaritmo"]
        abajo = lo <= 0                                      # con un mínimo positivo no hay nada a la izquierda del centro
        m, m2 = (ancho * (integral_a_infinito(lambda t, k=k: math.exp((k + 1) * (c + ancho * t) + log_f(c + ancho * t)), 0)
                          + (integral_a_infinito(lambda t, k=k: math.exp((k + 1) * (c - ancho * t) + log_f(c - ancho * t)), 0) if abajo else 0.0)) for k in (1, 2))
        return m, m2 - m * m
    if d.extra.get("quiebros"):
        cortes = [lo, *(c for c in d.extra["quiebros"] if lo < c < hi), hi]
        m, m2 = (sum(tanh_sinh(lambda x, k=k: x ** k * d.densidad(x), a, b) for a, b in zip(cortes, cortes[1:])) for k in (1, 2))
        return m, m2 - m * m
    if math.isfinite(lo) and math.isfinite(hi):
        m = tanh_sinh(lambda x: x * d.densidad(x), lo, hi)
        m2 = tanh_sinh(lambda x: x * x * d.densidad(x), lo, hi)
        return m, m2 - m * m
    if math.isfinite(lo):
        m = integral_a_infinito(lambda x: x * d.densidad(x), lo)
        m2 = integral_a_infinito(lambda x: x * x * d.densidad(x), lo)
        return m, m2 - m * m
    c = float(d.parametros.get("μ", 0)) if d.nombre in ("normal", "Laplace") else 0.0
    m = c + integral_a_infinito(lambda x: x * d.densidad(c + x), 0) - integral_a_infinito(
        lambda x: x * d.densidad(c - x), 0)
    m2 = integral_a_infinito(lambda x: (c + x) ** 2 * d.densidad(c + x), 0) + \
        integral_a_infinito(lambda x: (c - x) ** 2 * d.densidad(c - x), 0)
    return m, m2 - m * m


@dataclass(frozen=True)
class Simulacion:
    valor: float
    error_tipico: float
    muestras: int
    semilla: int

    def dentro(self, objetivo: float, sigmas: float = 5.0) -> bool:
        return abs(self.valor - objetivo) <= sigmas * max(self.error_tipico, 1e-12) + 1e-12

    def texto(self) -> str:
        return (f"{self.valor:.6g} ± {self.error_tipico:.2g} (1σ, {self.muestras} muestras, "
                f"semilla {self.semilla})")


def simula(indicador: Callable[[Generador], float], muestras: int = 20000,
           semilla: int = 20261007) -> Simulacion:
    g = Generador(semilla)
    s = s2 = 0.0
    for _ in range(muestras):
        v = indicador(g)
        s += v
        s2 += v * v
    m = s / muestras
    var = max(0.0, (s2 - muestras * m * m) / (muestras - 1))
    return Simulacion(m, math.sqrt(var / muestras), muestras, semilla)


def en_intervalo(I: Intervalo, x: float) -> bool:
    if I.lo is not None:
        if x < I.lo or (x == I.lo and not I.lo_cerrado):
            return False
    if I.hi is not None:
        if x > I.hi or (x == I.hi and not I.hi_cerrado):
            return False
    return True


# ---------------------------------------------------------------------------
# tablas (§15.2 punto 9): calculadas, con el redondeo «de tabla» declarado
# ---------------------------------------------------------------------------


def redondeo_tabla(v: float, cifras: int = 2) -> str:
    return f"{v:.{cifras}f}".replace(".", ",")


def cuantil_tabla(ley: str, p: float, **gl) -> tuple[float, float]:
    """``(cuantil, comprobación F(cuantil))``: el cuantil por la función especial
    y la F por cuadratura de la densidad (independiente)."""
    d = distribucion(ley, gl)
    q = d.cuantil(p)
    return q, F_por_cuadratura(d, q)
