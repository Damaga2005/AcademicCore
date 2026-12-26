"""Área entre curvas, volumen de revolución y longitud de arco con letras: el área entre y = x² e y = a·x es a³/6.

La integral la hace la calculadora de integrales, con las letras como números fijos. Se toman positivas; si las curvas se cruzan
dentro del intervalo no se contesta, porque habría que partir el área.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import derive_mv, laplace_inversa_parcial, mvexpr_evaluacion_especiales, mvexpr_parser, mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.cuasipolinomios import limpio
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError

_p = mvexpr_presentacion.pretty
_valor = mvexpr_evaluacion_especiales.valor_real
_DOS, _PI = A.Num(Fraction(2)), A.Const("pi")


def _muestras(letras: list[str], n: int = 12) -> list[dict[str, float]]:
    return [{v: (0.35 + ((0.6180339887 * (i + 1) * (j + 3)) % 1) * 2.4) * (0.2, 1, 2.5)[i % 3] for j, v in enumerate(letras)} for i in range(n)]


def _cortes(f: A.Expr, g: A.Expr, x: str, trace: Trace) -> tuple[A.Expr, A.Expr]:
    from academic_core.domain.circuits.mathlab.calculadoras_ecuaciones import _despeja

    r = _despeja(A.Sub(f, g), x, trace)
    if r is None or not isinstance(r[0], list) or len(r[0]) != 2:
        raise UnsupportedError("con esas letras no salen dos puntos de corte: di entre qué valores va el área")
    puntos = [mvexpr_parser.parse(t.split(" = ", 1)[1]) for t in r[0]]
    letras = sorted({v for e in (f, g) for v in mvexpr_walk.variables(e)} - {x})
    orden = {tuple(sorted((0, 1), key=lambda i: (_valor(puntos[i], env) if _valor(puntos[i], env) is not None else math.nan))) for env in _muestras(letras)}
    if len(orden) != 1:
        raise UnsupportedError("cuál de los dos cortes va antes depende de las letras: di entre qué valores va el área")
    i, j = orden.pop()
    trace.regla("aplicacion.letras.cortes", f"Se cortan en {x} = {_p(puntos[i])} y en {x} = {_p(puntos[j])}")
    return puntos[i], puntos[j]


def calcula(tipo: str, f: A.Expr, g: A.Expr, x: str, a: A.Expr | None, b: A.Expr | None, eje: str, trace: Trace) -> tuple[str, V.Seal, tuple[str, ...]]:
    trace.metodo(f"aplicacion.letras.{tipo}", {"area": "El área entre dos curvas es ∫(la de arriba − la de abajo)", "volumen": "El volumen de revolución: π·∫f² alrededor de OX, y 2π·∫x·f alrededor de OY",
                                              "longitud": "La longitud de un arco es ∫√(1 + f′²)"}[tipo], why="las letras se tratan como números fijos")
    if a is None or b is None:
        a, b = _cortes(f, g, x, trace)
    if any(x in mvexpr_walk.variables(e) for e in (a, b)):
        raise ValidationError(f"los extremos no pueden llevar {x}")
    letras = sorted({v for e in (f, g, a, b) for v in mvexpr_walk.variables(e)} - {x})
    muestras = _muestras(letras)
    en_orden = [env for env in muestras if None not in (_valor(a, env), _valor(b, env)) and _valor(a, env) < _valor(b, env)]
    if len(en_orden) < 3:
        raise UnsupportedError(f"{_p(a)} tiene que ir antes que {_p(b)}")
    si = () if len(en_orden) == len(muestras) else (f"Si {_p(a)} < {_p(b)}",)
    muestras = en_orden

    def signos(e: A.Expr) -> set[int]:
        out = set()
        for env in muestras:
            p, q = _valor(a, env), _valor(b, env)
            for k in range(1, 20):
                v = _valor(e, {**env, x: p + (q - p) * k / 20})
                if v is None:
                    raise UnsupportedError("la función no existe en todo el intervalo para cualquier valor de las letras")
                out.add(0 if abs(v) < 1e-12 else 1 if v > 0 else -1)
        return out - {0}

    if tipo == "area":
        dentro = A.Sub(f, g)
        s = signos(dentro)
        if len(s) > 1:
            raise UnsupportedError("las curvas se cruzan dentro del intervalo, o cuál va por encima depende de las letras: da el área por tramos")
        if s == {-1}:
            dentro = A.Sub(g, f)
    elif tipo == "volumen" and eje == "x":
        dentro = A.Mul(_PI, A.Pow(f, _DOS))
    elif tipo == "volumen":
        if min(_valor(a, env) for env in muestras) < 0 or -1 in signos(f):
            raise UnsupportedError("alrededor de OY, con letras, hace falta x ≥ 0 y f ≥ 0")
        dentro = A.Mul(A.Mul(_DOS, _PI), A.Mul(A.Sym(x), f))
    else:
        dentro = A.Root(2, A.Add(A.Num(Fraction(1)), A.Pow(derive_mv.differentiate(f, x), _DOS)))
    dentro = limpio(dentro)
    if not mvexpr_walk.depends(dentro, x):
        out, avisos = limpio(A.Mul(dentro, A.Sub(b, a))), ()
    else:
        t = mvexpr_presentacion.text
        r = C.calcular(C.Peticion("integrar", {"integrando": t(dentro), "var": x, "desde": t(a), "hasta": t(b)}))
        if r.exacto_expr is None or r.sello.verdict != V.VERIFIED:
            raise UnsupportedError("la integral no sale exacta con letras: dales un número")
        out, avisos = r.exacto_expr, tuple(v for v in r.avisos if "integrando es continuo" not in v)
    trace.regla("aplicacion.letras.integral", f"∫ de {_p(a)} a {_p(b)} de {_p(dentro)} d{x} = {_p(out)}")
    bien = 0
    for env in muestras:
        medido = laplace_inversa_parcial._cuadratura(lambda u, env=env: float(_valor(dentro, {**env, x: u})), _valor(a, env), _valor(b, env))
        v = _valor(out, env)
        if v is None or abs(v - medido) > 1e-7 * max(1.0, abs(medido)):
            return _p(out), V.Seal(V.DISCREPANT, "midiendo el área con números en las letras", f"{v} / {medido}"), avisos
        bien += 1
    return _p(out), V.Seal(V.VERIFIED, "midiendo la integral con números en las letras", f"{bien} comprobaciones"), (*avisos, *si, f"Se toma{'n' if len(letras) > 1 else ''} {', '.join(letras)} > 0")


__all__ = ["calcula"]
