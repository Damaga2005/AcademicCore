# SPDX-License-Identifier: MIT
"""Para qué valores de una letra una ecuación de segundo grado tiene dos soluciones, una doble o ninguna: el signo del discriminante."""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, mvexpr_parser, mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import ValidationError


def discute(ecuacion: str, var: str, letra: str, trace: Trace) -> tuple[dict[str, str], A.Expr, list[A.Expr]]:
    """(lo que se contesta, el discriminante, [a, b, c])."""
    if ecuacion.count("=") > 1:
        raise ValidationError("BAD_INPUT: la ecuación tiene más de un «=»")
    izq, _, der = ecuacion.partition("=")
    f = A.Sub(mvexpr_parser.parse(izq), mvexpr_parser.parse(der or "0"))
    if mvexpr_walk.variables(f) - {var, letra}:
        raise ValidationError(f"BAD_INPUT: solo puede llevar {var} y {letra}")
    coefs: list[dict] = [{}, {}, {}]
    try:
        poli = P.as_poly(f)
    except Exception:  # noqa: BLE001
        raise ValidationError("BAD_INPUT: tiene que ser un polinomio") from None
    for mono, k in poli.items():
        grado = dict(mono).get(var, 0)
        if grado > 2:
            raise ValidationError(f"BAD_INPUT: no es de segundo grado en {var}")
        coefs[int(grado)][tuple(t for t in mono if t[0] != var)] = k
    if not coefs[2]:
        raise ValidationError(f"BAD_INPUT: no es de segundo grado en {var}")
    c, b, a = (P.ordenado(x) if x else A.Num(Fraction(0)) for x in coefs)
    disc = P.ordenado(P.as_poly(A.Sub(A.Mul(b, b), A.Mul(A.Num(Fraction(4)), A.Mul(a, c)))))
    texto, pa = mvexpr_presentacion.text(disc), mvexpr_presentacion.text(a)
    trace.metodo("grado2.discriminante", "Se mira el signo de b² − 4ac", why="positivo son dos soluciones; cero, una doble; negativo, ninguna real")
    trace.regla("grado2.cuenta", f"Con a = {mvexpr_presentacion.pretty(a)}, b = {mvexpr_presentacion.pretty(b)} y c = {mvexpr_presentacion.pretty(c)}: b² − 4ac = {mvexpr_presentacion.pretty(disc)}")
    out = {"b² − 4ac": mvexpr_presentacion.pretty(disc)}
    if letra in mvexpr_walk.variables(a):                   # si a(m) = 0 ya no es de segundo grado
        ceros = _ceros(pa, letra)
        if ceros:
            for z in ceros:
                quedan = [_en(x, letra, z) for x in (b, c)]
                recta = A.Add(A.Mul(quedan[0], A.Sym(var)), quedan[1])
                que = "una solución, y no es doble" if not _nulo(quedan[0]) else "ninguna solución" if not _nulo(quedan[1]) else "se cumple siempre"
                out[f"Con {letra} = {mvexpr_presentacion.pretty(z)}"] = f"no es de segundo grado: queda {mvexpr_presentacion.pretty(P.ordenado(P.as_poly(recta)))} = 0, {que}"
    fuera = f" y {pa} ≠ 0".replace("*", "·") if letra in mvexpr_walk.variables(a) else ""
    for nombre, op in (("Una solución doble", "="), ("Dos soluciones", ">"), ("Ninguna solución real", "<")):
        if letra not in mvexpr_walk.variables(disc):
            v = mvexpr_evaluacion_especiales.valor_real(disc, {}) or 0.0
            out[nombre] = f"con cualquier {letra}" + fuera if (v > 0) - (v < 0) == {"=": 0, ">": 1, "<": -1}[op] else "nunca"
            continue
        if op == "=":
            buenos = [z for z in _ceros(texto, letra) if not _nulo(_en(a, letra, z))]
            out[nombre] = " o ".join(f"{letra} = {mvexpr_presentacion.pretty(z)}" for z in buenos) or "nunca"
        else:
            r = C.calcular(C.Peticion("resolver_inequidad", f"{texto} {op} 0"))
            t = r.exacto if isinstance(r.exacto, str) else mvexpr_presentacion.pretty(r.exacto) if isinstance(r.exacto, A.Expr) else str(r.exacto)
            t = t.split(" ⇒ ")[-1]
            out[nombre] = "nunca" if t in ("∅", "sin solución") else f"con cualquier {letra}" + fuera if t in ("ℝ", "(−∞, +∞)", "(-∞, +∞)", "(-∞, ∞)") else (t if letra in t else f"{letra} ∈ {t}") + fuera
    return out, disc, [a, b, c]


def _ceros(texto: str, letra: str) -> list[A.Expr]:
    from academic_core.domain.circuits.mathlab import sistemas_ecuaciones

    s = sistemas_ecuaciones.resolver([f"{texto} = 0"] * 2, Trace(), [letra])
    return [p[0] for p in s.parejas]


def _en(e: A.Expr, letra: str, z: A.Expr) -> A.Expr:
    from academic_core.domain.circuits.mathlab import limites_pliega_tasas

    return limites_pliega_tasas._limpio(mvexpr_walk.substitute(e, letra, z))


def _nulo(e: A.Expr) -> bool:
    v = mvexpr_evaluacion_especiales.valor_real(e, {})
    return v is not None and abs(v) < 1e-12


def comprueba(disc: A.Expr, coefs: list[A.Expr], letra: str) -> bool:
    """En unos cuantos valores de la letra, el discriminante contra la cuenta hecha con sus a, b y c."""
    for z in (-3.7, -1.3, 0.4, 1.9, 5.2):
        a, b, c = (mvexpr_evaluacion_especiales.valor_real(x, {letra: z}) or 0.0 for x in coefs)
        d = mvexpr_evaluacion_especiales.valor_real(disc, {letra: z}) or 0.0
        if abs(b * b - 4 * a * c - d) > 1e-9 * max(1.0, abs(d)):
            return False
    return True


__all__ = ["comprueba", "discute"]
