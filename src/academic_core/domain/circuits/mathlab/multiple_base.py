# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``multiple.py``.

Spec: MATH_LAB ML-6, integración múltiple (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``multiple.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: leer, Resultado, leer_limite, es_infinito.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import latex_expr as LX
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.errors import UnsupportedError, ValidationError

NOMBRES = frozenset({"rho", "phi", "theta"})
GL_PUNTOS = 24
MAX_DIM = 3



def _tex_barrow(F, v: str, lo, hi, arriba, abajo, exacto) -> str:
    """``[F]_{v=lo}^{v=hi} = (F(hi)) − (F(lo)) = valor`` (todo o nada)."""
    t = [LX.latex_o_vacio(x) for x in (F, lo, hi, arriba, abajo, exacto)]
    if not all(t):
        return ""
    var = LX.latex_o_vacio(expresiones_ast.Sym(v))
    return LX.une(rf"\left[{t[0]}\right]_{{{var}={t[1]}}}^{{{var}={t[2]}}}",
                  rf"\left({t[3]}\right) - \left({t[4]}\right)", t[5])


def _tex_trozos(trozos) -> str:
    """``[a, b]: g;  [b, c]: h`` de la partición por el valor absoluto (todo o nada)."""
    partes = []
    for g, a_, b_ in trozos:
        t = [LX.latex_o_vacio(x) for x in (a_, b_, g)]
        if not all(t):
            return ""
        partes.append(rf"\left[{t[0]}, {t[1]}\right]:\ {t[2]}")
    return r";\quad ".join(partes)

def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


def leer(texto) -> expresiones_ast.Expr:
    if isinstance(texto, expresiones_ast.Expr):
        return texto
    if isinstance(texto, (int, Fraction)):
        return expresiones_ast.Num(Fraction(texto)) if texto >= 0 else expresiones_ast.Neg(expresiones_ast.Num(-Fraction(texto)))
    return mvexpr_parser.parse(str(texto), nombres=NOMBRES)


@dataclass(frozen=True)
class Resultado:
    exacto: expresiones_ast.Expr | None
    numerico: float
    coincide: bool
    #: solo numérico: diferencia relativa entre dos truncaciones de la cuadratura,
    #: que acota de forma orientativa (no rigurosa) el error del método
    error_rel: float | None = None

    def __post_init__(self) -> None:
        # con valor exacto (ya contrastado con la cuadratura) el decimal sale de él:
        # la cuadratura cerca de una singularidad integrable pierde cifras
        if self.exacto is not None:
            v = mvexpr_evaluacion_especiales.valor_real(self.exacto, {})
            if v is not None and math.isfinite(float(v)):
                object.__setattr__(self, "numerico", float(v))

    def texto(self) -> str:
        if self.exacto is None:
            return f"≈ {self.numerico:.12g}"
        if not math.isfinite(self.numerico):        # resultado con parámetros
            return mvexpr_presentacion.text(self.exacto)
        return f"{mvexpr_presentacion.text(self.exacto)} ≈ {self.numerico:.12g}"


INFINITO = expresiones_ast.Const("oo")


_MAS_INF = {"oo", "+oo", "inf", "+inf", "∞", "+∞", "infinito", "+infinito"}


_MENOS_INF = {"-oo", "-inf", "-∞", "-infinito", "−oo", "−inf", "−∞"}


def leer_limite(x) -> expresiones_ast.Expr:
    """Un extremo de integración: número, expresión o ±∞ (``oo``, ``inf``, ``∞``)."""
    if isinstance(x, str):
        t = x.strip().replace(" ", "").lower()
        if t in _MAS_INF:
            return INFINITO
        if t in _MENOS_INF:
            return expresiones_ast.Neg(INFINITO)
    return leer(x)


def es_infinito(e: expresiones_ast.Expr) -> int:
    """+1 si e es +∞, −1 si es −∞, 0 si no."""
    if e == INFINITO:
        return 1
    if isinstance(e, expresiones_ast.Neg) and e.arg == INFINITO:
        return -1
    return 0


def _norm_limites(limites) -> list[tuple[str, expresiones_ast.Expr, expresiones_ast.Expr]]:
    out = []
    for item in limites:
        if len(item) == 3:
            out.append((str(item[0]), leer(item[1]), leer(item[2])))
    # escritos de fuera hacia dentro ([x, 0, 1], [y, 0, x]), como en la pizarra: si
    # ese orden no vale y el inverso sí, se entiende así (auditoría 2026-10-12)
    if len(out) == len(limites) and not _orden_valido(out) and _orden_valido(out[::-1]):
        limites = list(limites)[::-1]
    out = []
    for item in limites:
        if len(item) != 3:
            raise _error("BAD_INPUT", "cada límite es [variable, desde, hasta]")
        out.append((str(item[0]), leer_limite(item[1]), leer_limite(item[2])))
    if not 1 <= len(out) <= MAX_DIM:
        raise _error("BAD_INPUT", f"entre 1 y {MAX_DIM} integrales")
    vistos = []
    for v, lo, hi in out:
        if v in vistos:
            raise _error("BAD_INPUT", f"{v} aparece dos veces")
        # un límite solo puede depender de variables más exteriores (Fubini)
        interiores = {w for w, _, _ in out[:out.index((v, lo, hi)) + 1]}
        malas = (mvexpr_walk.variables(lo) | mvexpr_walk.variables(hi)) & interiores
        if malas:
            raise _error("BAD_INPUT", f"los límites de {v} dependen de {', '.join(sorted(malas))}, "
                                      "que se integra antes: el orden no es válido")
        vistos.append(v)
    return out



def _orden_valido(out) -> bool:
    for i, (v, lo, hi) in enumerate(out):
        interiores = {w for w, _, _ in out[:i + 1]}
        if (mvexpr_walk.variables(lo) | mvexpr_walk.variables(hi)) & interiores:
            return False
    return True


def _tanh_sinh(h: float = 1 / 12, tmax: float = 3.2) -> list[tuple[float, float]]:
    """Nodos y pesos de tanh-sinh en (−1, 1): tolera singularidades integrables en
    los extremos (√(1 − x²), 1/√x…), que es lo que rompe a Gauss."""
    out = []
    k = -int(tmax / h)
    while k * h <= tmax:
        t = k * h
        u = math.pi / 2 * math.sinh(t)
        x = math.tanh(u)
        w = h * math.pi / 2 * math.cosh(t) / math.cosh(u) ** 2
        if abs(x) < 1 and w > 1e-300:
            out.append((x, w))
        k += 1
    return out


_NODOS_CORTOS = _tanh_sinh(1 / 12, 2.6)
