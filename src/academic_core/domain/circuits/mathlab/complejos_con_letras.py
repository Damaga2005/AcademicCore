# SPDX-License-Identifier: MIT
"""Números complejos con letras reales: (a + bi)² = a² − b² + 2ab·i, |a + bi| = √(a² + b²), y qué valor de a hace real a (2 + ai)/(1 − i).

Todo se lleva a parte real y parte imaginaria; «ser real», «ser imaginario puro», «tener módulo 5» o «ser igual a w» son entonces
ecuaciones con números reales. Cada resultado se compara con la cuenta directa en complejos, con números en las letras.
"""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales as E
from academic_core.domain.circuits.mathlab import mvexpr_parser, mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab.cuasipolinomios import limpio
from academic_core.domain.circuits.mathlab.fracciones_con_letras import presentable, reducida
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError, UnsupportedError

_0, _1 = A.Num(Fraction(0)), A.Num(Fraction(1))
_p = mvexpr_presentacion.pretty
Par = tuple[A.Expr, A.Expr]


def _r(e: A.Expr) -> A.Expr:
    return reducida(limpio(e))


def _por(z: Par, w: Par) -> Par:
    (a, b), (c, d) = z, w
    return _r(A.Sub(A.Mul(a, c), A.Mul(b, d))), _r(A.Add(A.Mul(a, d), A.Mul(b, c)))


def _cuadrado(z: Par) -> A.Expr:
    return _r(A.Add(A.Mul(z[0], z[0]), A.Mul(z[1], z[1])))


def _modulo(z: Par) -> A.Expr:
    return z[0] if z == (_0, _0) else limpio(A.Root(2, _cuadrado(z)))


def _modulo_escrito(z: Par) -> str:
    """√(2·a²) es √2·|a|."""
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    try:
        p = {m: c for m, c in P.as_poly(_cuadrado(z)).items() if c}
    except AcademicCoreError:
        p = {}
    if len(p) == 1:
        ((m, c),) = p.items()
        if m and c > 0 and all(k % 2 == 0 for _v, k in m):
            dentro: A.Expr = _1
            for v, k in m:
                dentro = A.Mul(dentro, A.Pow(A.Sym(v), A.Num(Fraction(k, 2))))
            fuera = _p(limpio(A.Root(2, A.Num(Fraction(c)))))
            dentro = limpio(dentro)
            t = _p(dentro) if all(k % 4 == 0 for _v, k in m) else f"|{_p(dentro)}|"
            return t if fuera == "1" else f"{fuera}·{t}"
    return _p(_bonita(_modulo(z)))


def partes(e: A.Expr) -> Par:
    """(parte real, parte imaginaria), con las letras como números reales."""
    if isinstance(e, A.Const) and e.name == "i":
        return _0, _1
    if "i" not in mvexpr_walk.constants(e) and not any(isinstance(n, A.Call) and n.name in ("conj", "re", "im") for n in mvexpr_walk._walk(e)):
        return _r(e), _0
    if isinstance(e, A.Neg):
        a, b = partes(e.arg)
        return _r(A.Neg(a)), _r(A.Neg(b))
    if isinstance(e, A.Add | A.Sub):
        (a, b), (c, d) = partes(e.left), partes(e.right)
        return _r(type(e)(a, c)), _r(type(e)(b, d))
    if isinstance(e, A.Mul):
        return _por(partes(e.left), partes(e.right))
    if isinstance(e, A.Div):
        w = partes(e.right)
        n = _cuadrado(w)
        if n == _0:
            raise UnsupportedError("se divide entre 0")
        a, b = _por(partes(e.left), (w[0], _r(A.Neg(w[1]))))
        return _r(A.Div(a, n)), _r(A.Div(b, n))
    if isinstance(e, A.Pow) and isinstance(e.exponent, A.Num | A.Neg):
        k = E.valor_real(e.exponent, {})
        if k is not None and k == int(k) and 0 < abs(k) <= 12:
            if k < 0:
                return partes(A.Div(_1, A.Pow(e.base, A.Num(Fraction(int(-k))))))
            z = w = partes(e.base)
            for _ in range(int(k) - 1):
                w = _por(w, z)
            return w
    if isinstance(e, A.Call) and e.name in ("abs", "conj", "re", "im"):
        z = partes(e.args[0])
        return {"abs": (_modulo(z), _0), "conj": (z[0], _r(A.Neg(z[1]))), "re": (z[0], _0), "im": (z[1], _0)}[e.name]
    raise UnsupportedError(f"con letras no sé separar la parte real y la imaginaria de {_p(e)}")


def _bonita(e: A.Expr) -> A.Expr:
    return presentable(e)


def escrito(z: Par) -> str:
    a, b = _bonita(z[0]), _bonita(z[1])
    if b == _0:
        return _p(a)
    menos = isinstance(b, A.Neg)
    b = b.arg if menos else b
    i = A.Const("i") if b == _1 else A.Mul(b, A.Const("i"))
    return _p(A.Neg(i) if menos else i) if a == _0 else _p(A.Sub(a, i) if menos else A.Add(a, i))


def _pon(e: A.Expr, valores: dict[str, A.Expr]) -> A.Expr:
    for v, k in valores.items():
        e = mvexpr_walk.substitute(e, v, k)
    return e


def _directo(e: A.Expr, valores: dict[str, A.Expr]) -> complex | None:
    """La misma cuenta hecha con complejos de coma flotante, sin separar partes."""
    def ve(n: A.Expr) -> complex:
        if isinstance(n, A.Const) and n.name == "i":
            return 1j
        if isinstance(n, A.Sym):
            return complex(E.valor_real(valores[n.name], {}))
        if isinstance(n, A.Neg):
            return -ve(n.arg)
        if isinstance(n, A.Add | A.Sub | A.Mul | A.Div):
            u, v = ve(n.left), ve(n.right)
            return u + v if isinstance(n, A.Add) else u - v if isinstance(n, A.Sub) else u * v if isinstance(n, A.Mul) else u / v
        if isinstance(n, A.Pow):
            return ve(n.base) ** int(E.valor_real(n.exponent, {})) if not mvexpr_walk.variables(n.exponent) and E.valor_real(n.exponent, {}) == int(E.valor_real(n.exponent, {})) else ve(n.base) ** ve(n.exponent)
        if isinstance(n, A.Call) and n.name in ("abs", "conj", "re", "im"):
            z = ve(n.args[0])
            return {"abs": abs(z), "conj": z.conjugate(), "re": z.real, "im": z.imag}[n.name] + 0j
        v = E.valor_real(_pon(n, valores), {})
        if v is None:
            raise ValueError
        return complex(v)

    try:
        return ve(e)
    except (ValueError, ZeroDivisionError, KeyError, TypeError, OverflowError):
        return None


def _numeros(letras: list[str], i: int) -> dict[str, A.Expr]:
    return {v: A.Num(Fraction((37 * (i + 2) * (j + 3)) % 41 - 17, 7)) for j, v in enumerate(letras)}


def lee(texto: str) -> A.Expr:
    t = re.sub(r"(?<![a-zA-Z])(\d+|[a-hj-oq-zA-Z])\s*i(?![a-zA-Z])", r"\1*i", texto.replace("·", "*").replace("−", "-"))      # bi, 2i
    e = mvexpr_parser.parse(t)
    return _i_es_la_unidad(e)


def _i_es_la_unidad(e: A.Expr) -> A.Expr:
    return mvexpr_walk.substitute(e, "i", A.Const("i")) if "i" in mvexpr_walk.variables(e) else e


def calcula(e: A.Expr, forma: str, trace: Trace) -> tuple[object, list[str], int]:
    """(lo que se enseña, condiciones, comprobaciones)."""
    letras = sorted(mvexpr_walk.variables(e))
    z = partes(e)
    trace.metodo("complejo.letras", "Se separa la parte real de la imaginaria", why=f"{', '.join(letras)} {'son números reales' if len(letras) > 1 else 'es un número real'} e i² = −1")
    trace.regla("complejo.partes", f"Parte real: {_p(_bonita(z[0]))}; parte imaginaria: {_p(_bonita(z[1]))}")
    bien = 0
    for i in range(8):
        v = _numeros(letras, i)
        directo = _directo(e, v)
        a, b = (E.valor_real(_pon(q, v), {}) for q in z)
        if directo is None or None in (a, b):
            continue
        if abs(directo - complex(a, b)) > 1e-9 * (1 + abs(directo)):
            raise UnsupportedError("la cuenta con letras no ha pasado la comprobación")
        bien += 1
    if forma in ("polar", "argumento", "exponencial"):
        from academic_core.domain.circuits.mathlab.raices_de_un_complejo import argumento_con_letras

        filas, avisos = argumento_con_letras(z)
        trace.regla("complejo.cuadrante", "El argumento se mira por cuadrantes: arctan(b/a) solo da el ángulo si la parte real es positiva", why="si es negativa hay que sumar o restar π")
        return ({} if forma == "argumento" else {"Módulo": _modulo_escrito(z)}) | filas, avisos + _abajo(z), bien
    if forma == "modulo":
        return _modulo_escrito(z), _abajo(z), bien
    if forma == "conjugado":
        return escrito((z[0], _r(A.Neg(z[1])))), _abajo(z), bien
    if forma == "partes":
        return {"Parte real": _p(_bonita(z[0])), "Parte imaginaria": _p(_bonita(z[1]))}, _abajo(z), bien
    return escrito(z), _abajo(z), bien


def _abajo(z: Par) -> list[str]:
    ds = {n.right for q in z for n in mvexpr_walk._walk(q) if isinstance(n, A.Div) and mvexpr_walk.variables(n.right)}
    from academic_core.domain.circuits.mathlab.calculadoras_ecuaciones import _discriminante_corto

    def nunca(d: A.Expr) -> bool:                           # 1 + a² no es 0 nunca
        from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

        try:
            return _discriminante_corto(d) is None and P.as_poly(d).get((), 0) > 0
        except AcademicCoreError:
            return False
    return [f"Si {_p(d)} ≠ 0" for d in sorted(ds, key=_p) if not nunca(d)]


def _raices(f: A.Expr, letra: str) -> list[A.Expr] | None:
    """Los valores reales de la letra que anulan f; None si valen todos."""
    from academic_core.domain.circuits.mathlab import ecuacion_general
    from academic_core.domain.circuits.mathlab.calculadoras_ecuaciones import _despeja

    if f == _0:
        return None
    if letra not in mvexpr_walk.variables(f):
        return []
    if mvexpr_walk.variables(f) == {letra}:
        r = ecuacion_general.resolver(f, letra, Trace())
        if not r.completo or any(s.exacta is None for s in r.soluciones):
            raise UnsupportedError("la ecuación que sale no tiene soluciones exactas sencillas")
        return [s.exacta if isinstance(s.exacta, A.Expr) else mvexpr_parser.parse(str(s.exacta)) for s in r.soluciones]
    r = _despeja(f, letra, Trace())
    if r is None or not isinstance(r[0], list):
        raise UnsupportedError("no sé resolver la ecuación que sale con esas letras")
    return [mvexpr_parser.parse(t.split(" = ", 1)[1]) for t in r[0]]


def halla(e: A.Expr, condicion: str, valor: str, letra: str, trace: Trace) -> tuple[dict[str, str] | str, list[str], int]:
    """Los valores reales de la letra para que e sea «real», «imaginario», tenga «modulo» valor o sea «igual» a valor."""
    letras = sorted(mvexpr_walk.variables(e) | (mvexpr_walk.variables(lee(valor)) if valor else set()))
    if not letras:
        raise UnsupportedError("no hay ninguna letra que hallar")
    z = partes(e)
    trace.metodo("complejo.condicion", "Se separa la parte real de la imaginaria y se escribe lo que se pide con ellas", why="dos complejos son iguales cuando lo son sus dos partes")
    trace.regla("complejo.partes", f"Parte real: {_p(_bonita(z[0]))}; parte imaginaria: {_p(_bonita(z[1]))}")
    if condicion == "igual":
        w = partes(lee(valor))
        ecuaciones = [_r(A.Sub(z[0], w[0])), _r(A.Sub(z[1], w[1]))]
        trace.regla("complejo.igualar", f"{_p(_bonita(z[0]))} = {_p(_bonita(w[0]))} y {_p(_bonita(z[1]))} = {_p(_bonita(w[1]))}", why="parte real con parte real, imaginaria con imaginaria")
        if len(letras) == 2:
            return _dos(e, lee(valor), ecuaciones, letras, trace)
        if len(letras) > 2:
            raise UnsupportedError("hay más de dos letras y solo dos ecuaciones")
        letra = letras[0]
    elif condicion == "modulo":
        k = mvexpr_parser.parse(valor)
        if mvexpr_walk.variables(k) or (E.valor_real(k, {}) or 0) < 0:
            raise UnsupportedError("el módulo tiene que ser un número que no sea negativo")
        ecuaciones = [_r(A.Sub(_cuadrado(z), A.Mul(k, k)))]
        trace.regla("complejo.modulo", f"{_p(_bonita(_cuadrado(z)))} = {_p(limpio(A.Mul(k, k)))}", why="el cuadrado del módulo es la suma de los cuadrados de las dos partes")
    else:
        ecuaciones = [z[1] if condicion == "real" else z[0]]
        trace.regla("complejo.parte_nula", f"{_p(_bonita(ecuaciones[0]))} = 0", why="un número real no tiene parte imaginaria" if condicion == "real" else "un imaginario puro no tiene parte real")
    if letra not in letras:
        if letra or len(letras) > 1:
            raise UnsupportedError(f"hay varias letras ({', '.join(letras)}): di cuál hay que hallar")
        letra = letras[0]
    listas = [r for q in ecuaciones if (r := _raices(q, letra)) is not None]
    if not listas:
        return f"Cualquier valor de {letra}", [], 8
    vals = [v for v in listas[0] if all(any(_iguales(v, u) for u in otra) for otra in listas[1:])]
    buenos, avisos, bien = [], [], 0
    otras = [v for v in letras if v != letra]
    for v in vals:
        sirve = True
        for i in range(8 if otras else 1):
            env = _numeros(otras, i)
            en = {**env, letra: _pon(v, env)}
            if E.valor_real(en[letra], {}) is None:
                continue
            c = _directo(e, en)
            if c is None:
                sirve = False
                avisos.append(f"Con {letra} = {_p(v)} se dividiría entre 0")
                break
            meta = _directo(lee(valor), en) if condicion == "igual" else None
            falla = {"real": abs(c.imag), "imaginario": abs(c.real), "modulo": abs(abs(c) - (E.valor_real(mvexpr_parser.parse(valor), {}) if condicion == "modulo" else 0)), "igual": abs(c - meta) if meta is not None else 0}[condicion]
            if falla > 1e-8 * (1 + abs(c)):
                raise UnsupportedError("la solución no ha pasado la comprobación")
            if condicion == "imaginario" and abs(c.imag) < 1e-9:
                sirve = False
                avisos.append(f"Con {letra} = {_p(v)} sale 0, que también es real")
                break
            bien += 1
        if sirve:
            buenos.append(v)
    if not buenos:
        return f"Ningún valor real de {letra} lo cumple", avisos, max(bien, 1)
    sale = {}
    for v in buenos:
        sale[f"{letra} = {_p(_bonita(limpio(v)))}"] = escrito(partes(_pon(e, {letra: v})))
    return sale, avisos, bien


def _iguales(u: A.Expr, v: A.Expr) -> bool:
    a, b = E.valor_real(u, {}), E.valor_real(v, {})
    return a is not None and b is not None and abs(a - b) < 1e-10 * (1 + abs(a))


def _dos(e: A.Expr, w: A.Expr, ecuaciones: list[A.Expr], letras: list[str], trace: Trace) -> tuple[dict[str, str] | str, list[str], int]:
    """Dos letras y dos ecuaciones: se despeja una y se sustituye en la otra."""
    x, y = letras
    for primera, segunda in ((0, 1), (1, 0)):
        for u, v in ((x, y), (y, x)):
            f, g = ecuaciones[primera], ecuaciones[segunda]
            if u not in mvexpr_walk.variables(f):
                continue
            try:
                fuera = []
                for s in _raices(f, u) or []:
                    h = _r(mvexpr_walk.substitute(g, u, s))
                    valen = _raices(h, v)
                    if valen is None:
                        raise UnsupportedError("hay infinitas soluciones")
                    for k in valen:
                        en = {v: k, u: limpio(mvexpr_walk.substitute(s, v, k))}
                        if E.valor_real(en[u], {}) is None:
                            continue
                        a, b = _directo(e, en), _directo(w, en)
                        if a is not None and b is not None and abs(a - b) < 1e-8 * (1 + abs(a)) and all(any(not _iguales(en[q], otra[q]) for q in letras) for otra in fuera):
                            fuera.append(en)
            except AcademicCoreError:
                continue
            if not fuera:
                return "Ningún par de números reales lo cumple", [], 1
            trace.regla("complejo.despejar", f"Se despeja {u} en una de las dos y se pone en la otra")
            if len(fuera) == 1:
                return {q: _p(_bonita(fuera[0][q])) for q in letras}, [], 1
            return {f"Solución {i}": ", ".join(f"{q} = {_p(_bonita(en[q]))}" for q in letras) for i, en in enumerate(fuera, 1)}, [], len(fuera)
    raise UnsupportedError("no sé resolver las dos ecuaciones que salen")


__all__ = ["calcula", "escrito", "halla", "lee", "partes"]
