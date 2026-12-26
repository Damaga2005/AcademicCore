# SPDX-License-Identifier: MIT
"""El área de la superficie que da y = f(x) al girar: 2π·∫ |f|·√(1 + f′²) dx alrededor del eje X, y 2π·∫ |x|·√(1 + f′²) dx alrededor del eje Y."""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import calculo_extra as CX
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import limites_pliega_tasas
from academic_core.domain.circuits.mathlab import mvexpr_presentacion as P
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import ValidationError

_DOS = A.Num(Fraction(2))
_UNO = A.Num(Fraction(1))


def _signo(f: A.Expr, var: str, a: float, b: float) -> int | None:
    vs = [CX._v(f, {var: a + (b - a) * k / 200}) for k in range(1, 200)]
    if None in vs:
        return None
    return 1 if min(vs) >= -1e-12 else -1 if max(vs) <= 1e-12 else None


def area(f: A.Expr, var: str, a: A.Expr, b: A.Expr, eje: str, trace: Trace) -> CX.Aplicacion:
    from academic_core.domain.circuits.mathlab import valores_exactos

    limpio = limites_pliega_tasas._limpio
    xa, xb = CX._v(a), CX._v(b)
    if xa is None or xb is None or xa >= xb:
        raise ValidationError("BAD_INPUT: hace falta a < b")
    radio = f if eje == "x" else A.Sym(var)
    signo = _signo(radio, var, xa, xb)
    if signo is None:
        raise ValidationError("BAD_INPUT: " + ("la curva cruza el eje dentro del intervalo: hazlo por trozos, uno a cada lado del corte" if eje == "x" else "el intervalo pasa por x = 0, y las dos partes se pisan al girar"))
    if signo < 0:
        radio = limpio(A.Neg(radio))
    d = CX._d(f, var)
    limites = f"∫_{P.text(a)}^{P.text(b)}"
    plan = f"2π·{limites} {P.pretty(radio) if isinstance(radio, (A.Sym, A.Num)) else f'({P.pretty(radio)})'}·√(1 + ({P.pretty(d)})²) d{var}"
    trace.regla("superficie.formula", plan, why="cada trocito de curva, de largo √(1 + f′²) dx, da al girar una banda de 2π por su distancia al eje")
    raiz = A.Root(2, limpio(A.Add(_UNO, A.Pow(d, _DOS))))
    candidatos = []
    if (corto := CX._sin_raiz(d, var, xa, xb)) is not None:
        candidatos.append(limpio(A.Mul(radio, corto)))
    candidatos.append(A.Mul(radio, raiz))
    # radio·√(1 + f′²) = √(radio² + (radio·f′)²): con f = √p desaparecen los denominadores
    junto = valores_exactos.en_corto(limpio(A.Add(A.Pow(radio, _DOS), A.Pow(limpio(A.Mul(radio, d)), _DOS))))
    candidatos.append(limpio(A.Root(2, junto)))
    medio = CX._v(candidatos[-2], {var: xa + 0.37 * (xb - xa)})
    dos_pi = A.Mul(_DOS, A.Const("pi"))
    numerico = None
    for g in candidatos:
        v = CX._v(g, {var: xa + 0.37 * (xb - xa)})
        if v is None or medio is None or abs(v - medio) > 1e-9 * max(1.0, abs(medio)):
            continue
        e, n = CX._definida(g, var, a, b)
        numerico = n if numerico is None else numerico
        if e is not None:
            if g is not candidatos[-2]:
                trace.regla("superficie.junto", f"{P.pretty(A.Mul(radio, raiz))} = {P.pretty(g)}", why="metiendo la distancia al eje dentro de la raíz")
            return CX.Aplicacion("superficie", plan, valores_exactos.en_corto(limpio(A.Mul(dos_pi, e))), 6.283185307179586 * n)
    if numerico is None:
        raise ValidationError("BAD_INPUT: la función o su derivada no existen dentro del intervalo")
    return CX.Aplicacion("superficie", plan, None, 6.283185307179586 * numerico)


__all__ = ["area"]
