"""Series de Fourier con letras: x en [−L, L], una onda de altura A y periodo T.

Con x = L·s el intervalo pasa a ser de números, y la función queda como suma de letras por funciones de s. Cada una de estas la
resuelve el motor de siempre, que ya comprueba sus coeficientes midiendo las integrales; los coeficientes se suman con sus letras.
Se toman positivas las letras del intervalo.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import fourier, mvexpr_evaluacion_especiales, mvexpr_parser, mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.cuasipolinomios import limpio
from academic_core.domain.circuits.mathlab.fracciones_con_letras import presentable, reducida
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError, UnsupportedError, ValidationError

_CERO, _UNO = A.Num(Fraction(0)), A.Num(Fraction(1))


@dataclass
class ConLetras:
    T: A.Expr
    w0: A.Expr
    a0: A.Expr
    an: A.Expr
    bn: A.Expr
    especiales: dict[int, tuple[A.Expr, A.Expr]]
    positivas: list[str]
    t: str

    def texto(self) -> str:
        p = mvexpr_presentacion.text
        out = f"T = {p(self.T)}, ω₀ = {p(self.w0)}; a₀ = {p(self.a0)}; aₙ = {p(self.an)}; bₙ = {p(self.bn)}"
        out += "".join(f"; n = {k}: a = {p(a)}, b = {p(b)}" for k, (a, b) in sorted(self.especiales.items()))
        arg = p(reducida(A.Mul(A.Mul(A.Sym("n"), self.w0), A.Sym(self.t))))
        return f"{out}; f ~ a₀/2 + Σ (aₙ·cos({arg}) + bₙ·sen({arg}))"


def _escrita(e: A.Expr) -> A.Expr:
    return presentable(reducida(limpio(e)))


def _lee(texto: object) -> A.Expr:
    return mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(str(texto)))


def tiene_letras(tramos: object, t: str) -> bool:
    try:
        return any(mvexpr_walk.variables(_lee(c)) - {t} for f in tramos for c in f)
    except (AcademicCoreError, TypeError):
        return False


def _veces(e: A.Expr, letra: str) -> Fraction:
    """Un extremo como q·L."""
    p = P.as_poly(limpio(e))
    if not p:
        return Fraction(0)
    if set(p) != {((letra, 1),)}:
        raise UnsupportedError(f"los extremos tienen que ser números por {letra}: {mvexpr_presentacion.text(e)} no lo es")
    return Fraction(p[((letra, 1),)])


def _abs_fuera(e: A.Expr, letra: str) -> A.Expr:
    """|L·s − L/2| = L·|s − 1/2|, con L > 0."""
    if isinstance(e, A.Call) and e.name == "abs":
        p = P.as_poly(limpio(e.args[0]))
        if p and all(P.mono_exp(m, letra) == 1 for m in p):
            dentro = P.ordenado({tuple((v, k) for v, k in m if v != letra): c for m, c in p.items()})
            return A.Mul(A.Sym(letra), A.Call("abs", (dentro,)))
        return e
    if isinstance(e, (A.Add, A.Sub, A.Mul, A.Div)):
        return type(e)(_abs_fuera(e.left, letra), _abs_fuera(e.right, letra))
    if isinstance(e, A.Neg):
        return A.Neg(_abs_fuera(e.arg, letra))
    if isinstance(e, A.Pow):
        return A.Pow(_abs_fuera(e.base, letra), e.exponent)
    if isinstance(e, A.Call):
        return A.Call(e.name, tuple(limpio(reducida(_abs_fuera(a, letra))) for a in e.args))
    return e


def _partes(e: A.Expr) -> list[tuple[P.Monomial, A.Expr]]:
    """Σ letras·g(t), con cada g sin letras."""
    out: dict = {}
    for m, c in P.as_poly(e).items():
        fuera, dentro = [], []
        for v, k in m:
            if P.is_atom(v):
                if mvexpr_walk.variables(mvexpr_parser.parse(P.atom_text(v))) - {"t"}:
                    raise UnsupportedError(f"con letras dentro de {P.atom_text(v)} no se separa la serie: dales un valor")
                dentro.append((v, k))
            else:
                (dentro if v == "t" else fuera).append((v, k))
        out.setdefault(tuple(fuera), {})[tuple(dentro)] = c
    return [(f, P.to_expr(g)) for f, g in out.items()]


def serie(tramos: list, t: str, trace: Trace) -> ConLetras:
    leidos = [tuple(_lee(c) for c in f) for f in tramos]
    if any(len(f) != 3 for f in leidos):
        raise ValidationError("cada trozo es [expresión, desde, hasta]")
    del_intervalo = sorted({v for _f, a, b in leidos for v in mvexpr_walk.variables(a) | mvexpr_walk.variables(b)})
    if len(del_intervalo) > 1 or t in del_intervalo:
        raise UnsupportedError("el intervalo puede llevar una sola letra, como [−L, L]")
    L = del_intervalo[0] if del_intervalo else None
    piezas = []
    for f, a, b in leidos:
        f = mvexpr_walk.substitute(f, t, A.Mul(A.Sym(L), A.Sym("t")) if L else A.Sym("t"))
        if L:
            f, a, b = _abs_fuera(f, L), A.Num(_veces(a, L)), A.Num(_veces(b, L))
        piezas.append((_partes(limpio(f)), a, b))
    if L:
        trace.regla("fourier.escala", f"Se cambia {t} = {L}·s: el intervalo ya no lleva letras y los coeficientes son los mismos", why=f"se toma {L} > 0")
    letras = list(dict.fromkeys(m for partes, _a, _b in piezas for m, _g in partes)) or [()]
    suma = {"a0": _CERO, "an": _CERO, "bn": _CERO}
    especiales: dict[int, list] = {}
    hechas = []
    p = mvexpr_presentacion.text
    for m in letras:
        propios = [[p(next((g for k, g in partes if k == m), _CERO)), p(a), p(b)] for partes, a, b in piezas]
        hechas.append((P.to_expr({m: Fraction(1)}), fourier.serie(propios, "t", trace)))
    for k in {k for _c, s in hechas for k in s.especiales}:
        especiales[k] = [_CERO, _CERO]
    for c, s in hechas:
        for clave, valor in (("a0", s.a0), ("an", s.an), ("bn", s.bn)):
            suma[clave] = A.Add(suma[clave], A.Mul(c, valor))
        for k, juntos in especiales.items():
            for i, general in enumerate((s.an, s.bn)):
                aqui = s.especiales[k][i] if k in s.especiales else limpio(mvexpr_walk.substitute(general, "n", A.Num(Fraction(k))))
                juntos[i] = A.Add(juntos[i], A.Mul(c, aqui))
    uno = hechas[0][1]
    escala = A.Sym(L) if L else _UNO
    return ConLetras(reducida(A.Mul(uno.T, escala)), reducida(A.Div(uno.omega0(), escala)), *(_escrita(suma[k]) for k in ("a0", "an", "bn")),
                     {k: (_escrita(a), _escrita(b)) for k, (a, b) in especiales.items()}, [L] if L else [], t)


def comprueba(tramos: list, s: ConLetras) -> bool:
    """La misma serie con números en las letras, hecha entera por el motor de siempre."""
    letras = sorted({v for f in tramos for c in f for v in mvexpr_walk.variables(_lee(c))} - {s.t})
    valores = {v: Fraction(2 * i + 3, 2) for i, v in enumerate(letras)}
    con_numeros = []
    for f in tramos:
        fila = []
        for c in f:
            e = _lee(c)
            for v, n in valores.items():
                e = mvexpr_walk.substitute(e, v, A.Num(n))
            fila.append(mvexpr_presentacion.text(e))
        con_numeros.append(fila)
    r = fourier.serie(con_numeros, s.t, Trace())
    env = {v: float(n) for v, n in valores.items()}
    valor = mvexpr_evaluacion_especiales.valor_real
    for k in range(1, 7):
        aqui = s.especiales.get(k, (s.an, s.bn))
        alli = r.especiales.get(k, (r.an, r.bn))
        for x, y in zip(aqui, alli):
            a, b = valor(x, {**env, "n": k}), valor(y, {"n": k})
            if a is None or b is None or abs(a - b) > 1e-9 * max(1.0, abs(b)):
                return False
    a, b = valor(s.a0, env), valor(r.a0, {})
    return a is not None and b is not None and abs(a - b) <= 1e-9 * max(1.0, abs(b))


__all__ = ["ConLetras", "comprueba", "serie", "tiene_letras"]
