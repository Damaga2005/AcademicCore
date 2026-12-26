# SPDX-License-Identifier: MIT
"""Los pasos de una ecuación con fracciones, valores absolutos, raíces, exponenciales o logaritmos, como se escriben en clase.

Solo cuenta el camino: las soluciones las halla y las comprueba ``ecuacion_general``. ``pasos`` devuelve las que salen por aquí, y quien
llama no enseña el camino si no son las mismas.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast as E
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales as V
from academic_core.domain.circuits.mathlab import mvexpr_presentacion, mvexpr_valor_exacto, mvexpr_walk
from academic_core.domain.circuits.mathlab.pasos_grado_alto import _dec, _en, _enteros, _mas, _polinomio, _recorta, _segundo
from academic_core.domain.circuits.mathlab.pasos_polinomio import _par, _poli, _q, _raiz
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError

F = Fraction
Poli = list[Fraction]
#: Una solución: cómo se escribe y cuánto vale.
Raiz = tuple[str, float]
REGLA = "ecuacion.camino."
MAYOR_POLI, MAS_TROZOS = 8, 6


class Fuera(Exception):
    """Este camino no sirve para esta ecuación."""


# --- polinomios como listas de coeficientes ------------------------------------

def _suma(a: Poli, b: Poli, por: Fraction = F(1)) -> Poli:
    n = max(len(a), len(b))
    return [(a[i] if i < len(a) else F(0)) + por * (b[i] if i < len(b) else F(0)) for i in range(n)]


def _por(a: Poli, b: Poli) -> Poli:
    out = [F(0)] * (len(a) + len(b) - 1)
    for i, u in enumerate(a):
        for j, v in enumerate(b):
            out[i + j] += u * v
    return out


def _divide(a: Poli, b: Poli) -> tuple[Poli, Poli]:
    a, q = list(a), [F(0)] * max(1, len(a) - len(b) + 1)
    for k in range(len(a) - len(b), -1, -1):
        q[k] = a[k + len(b) - 1] / b[-1]
        for i, v in enumerate(b):
            a[k + i] -= q[k] * v
    return q, _corta(a)


def _corta(c: Poli) -> Poli:
    return _recorta(list(c)) or [F(0)]


def _mcd(a: Poli, b: Poli) -> Poli:
    while any(b):
        a, b = b, _divide(a, b)[1] if len(a) >= len(b) else a
    return [v / a[-1] for v in a]


def _valor(c: Poli, v: float) -> float:
    return sum(float(k) * v**i for i, k in enumerate(c))


# --- lo que lleva la ecuación --------------------------------------------------

def _letra(var: str) -> str:
    return var if len(var) == 1 else rf"\mathrm{{{var}}}"


def _desmonta(e: E.Expr, var: str) -> tuple[Poli, dict[E.Expr, Poli]]:
    """e = polinomio + Σ polinomio·(trozo que no es polinomio)."""
    c = mvexpr_valor_exacto._coeficientes(e, var)
    if c is not None:
        return _corta(c), {}
    if isinstance(e, E.Neg):
        return _escala(_desmonta(e.arg, var), [F(-1)])
    if isinstance(e, (E.Add, E.Sub)):
        (p, a), (q, b) = _desmonta(e.left, var), _desmonta(e.right, var)
        s = F(1) if isinstance(e, E.Add) else F(-1)
        for t, k in b.items():
            a[t] = _corta(_suma(a.get(t, [F(0)]), k, s))
        return _corta(_suma(p, q, s)), {t: k for t, k in a.items() if any(k)}
    if isinstance(e, E.Mul):
        for uno, otro in ((e.left, e.right), (e.right, e.left)):
            c = mvexpr_valor_exacto._coeficientes(uno, var)
            if c is not None:
                return _escala(_desmonta(otro, var), c)
    if isinstance(e, E.Div):
        c = mvexpr_valor_exacto._coeficientes(e.right, var)
        if c is not None and len(c := _corta(c)) == 1 and c[0]:
            return _escala(_desmonta(e.left, var), [1 / c[0]])
    if mvexpr_walk.variables(e) - {var} or not mvexpr_walk.variables(e) and not (isinstance(e, E.Call) and e.name in ("ln", "log", "log10")):
        raise Fuera
    return [F(0)], {e: [F(1)]}


def _escala(partes: tuple[Poli, dict[E.Expr, Poli]], c: Poli) -> tuple[Poli, dict[E.Expr, Poli]]:
    p, a = partes
    return _corta(_por(p, c)), {t: _corta(_por(k, c)) for t, k in a.items()}


def _numeros(trozos: dict[E.Expr, Poli]) -> dict[E.Expr, Fraction]:
    """Los coeficientes, si todos son números."""
    if any(len(k) > 1 for k in trozos.values()):
        raise Fuera
    return {t: k[0] for t, k in trozos.items()}


def _de(e: E.Expr, var: str) -> Poli:
    c = mvexpr_valor_exacto._coeficientes(e, var)
    if c is None:
        raise Fuera
    return _corta(c)


def _tex(e: E.Expr) -> str:
    return mvexpr_presentacion.latex(e)


def _con(k: Fraction, tex: str, primero: bool) -> str:
    """El término k·tex dentro de una suma."""
    signo = ("-" if k < 0 else "") if primero else (" - " if k < 0 else " + ")
    return signo + (tex if abs(k) == 1 else _q(abs(k)) + (r" \cdot " if tex[0].isdigit() else " ") + tex)


def _raices(c: Poli, x: str, trace: Trace, que: str = "La ecuación") -> list[Raiz]:
    """Las soluciones reales de c(x) = 0, contando cómo salen."""
    c = _corta(c)
    if len(c) == 1:
        if not c[0]:
            raise Fuera                                     # se cumple siempre: de eso se encarga el motor
        trace.regla(REGLA + "imposible", "No se cumple nunca: no hay soluciones por aquí", latex=rf"{_q(c[0])} \ne 0")
        return []
    if len(c) == 2:
        r = -c[0] / c[1]
        trace.regla(REGLA + "primero", f"Se despeja {x}", latex=rf"{_poli(c, x)} = 0 \;\Rightarrow\; {x} = {_q(r)}")
        return [(_q(r), float(r))]
    if len(c) == 3 and not c[0]:
        r = -c[1] / c[2]
        if not r:
            trace.regla(REGLA + "comun", "Un cuadrado solo es cero si lo es el número", latex=rf"{_poli(c, x)} = 0 \;\Rightarrow\; {x} = 0")
            return [("0", 0.0)]
        trace.regla(REGLA + "comun", "Se saca factor común", latex=rf"{x} \cdot \left({_poli(c[1:], x)}\right) = 0 \;\Rightarrow\; {x} = 0,\quad {x} = {_q(r)}", why="un producto es cero solo si lo es alguno de sus factores")
        return [("0", 0.0), (_q(r), float(r))]
    if len(c) == 3 and not c[1]:
        q = -c[0] / c[2]
        if q < 0:
            trace.regla(REGLA + "imposible", "Un cuadrado nunca es negativo: no hay soluciones reales", latex=rf"{x}^{{2}} = {_q(q)} < 0")
            return []
        f, k = _raiz(q)
        t = con_raiz(f, k)
        trace.regla(REGLA + "cuadrado", "Se despeja el cuadrado", latex=rf"{x}^{{2}} = {_q(q)} \;\Rightarrow\; {x} = \pm {t}", why="hay dos números con ese cuadrado, uno de cada signo")
        return [(f"-{t}", -math.sqrt(q)), (t, math.sqrt(q))]
    if len(c) == 3:
        textos, valores, _exactas = _segundo(c, x, trace, que)
        return list(zip(textos, valores, strict=True))
    if len(c) > MAYOR_POLI:
        raise Fuera
    trace.regla(REGLA + "grado", f"Queda una ecuación de grado {len(c) - 1}", latex=f"{_poli(c, x)} = 0")
    valores = _polinomio(c, x, trace)
    if valores is None:
        raise Fuera
    return [_escrita(c, v) for v in valores]


def con_raiz(f: Fraction, k: int) -> str:
    """f·√k, con la raíz en el numerador: √3/2."""
    if k == 1:
        return _q(f)
    n = abs(f.numerator)
    arriba = ("" if n == 1 else str(n)) + rf"\sqrt{{{k}}}"
    return ("-" if f < 0 else "") + (arriba if f.denominator == 1 else rf"\frac{{{arriba}}}{{{f.denominator}}}")


def _escrita(c: Poli, v: float) -> Raiz:
    r = F(v).limit_denominator(1000)
    return (_q(r), float(r)) if abs(float(r) - v) < 1e-9 and _en(c, r) == 0 else (_dec(v), v)


def _signo(r: Raiz) -> str:
    return r"\approx" if "{,}" in r[0] else "="


def _enteros_y_cuenta(c: Poli) -> Poli:
    """Con coeficientes enteros sin divisor común y el primero positivo."""
    c = _corta(c)
    if len(c) == 1:
        return c
    c = _enteros(c)[0]
    return [-v for v in c] if c[-1] < 0 else c


# --- fracciones ----------------------------------------------------------------

def _razon(e: E.Expr, var: str) -> tuple[Poli, Poli]:
    c = mvexpr_valor_exacto._coeficientes(e, var)
    if c is not None:
        return _corta(c), [F(1)]
    if isinstance(e, E.Neg):
        n, d = _razon(e.arg, var)
        return [-v for v in n], d
    if isinstance(e, (E.Add, E.Sub, E.Mul, E.Div)):
        (a, b), (c, d) = _razon(e.left, var), _razon(e.right, var)
        if isinstance(e, E.Mul):
            return _corta(_por(a, c)), _corta(_por(b, d))
        if isinstance(e, E.Div):
            if not any(c):
                raise Fuera
            return _corta(_por(a, d)), _corta(_por(b, c))
        return _corta(_suma(_por(a, d), _por(c, b), F(1) if isinstance(e, E.Add) else F(-1))), _corta(_por(b, d))
    if isinstance(e, E.Pow):
        k = mvexpr_valor_exacto.exact_integer(e.exponent)
        if k is not None and abs(k) <= 6:
            n, d = _razon(e.base, var)
            if k < 0:
                n, d = d, n
            if not any(d):
                raise Fuera
            a, b = [F(1)], [F(1)]
            for _ in range(abs(k)):
                a, b = _corta(_por(a, n)), _corta(_por(b, d))
            return a, b
    raise Fuera


def _sumandos(e: E.Expr) -> list[E.Expr]:
    if isinstance(e, E.Neg):
        return [E.Neg(t) for t in _sumandos(e.arg)]
    if isinstance(e, (E.Add, E.Sub)):
        return _sumandos(e.left) + (_sumandos(e.right) if isinstance(e, E.Add) else [E.Neg(t) for t in _sumandos(e.right)])
    return [e]


def _con_fracciones(e: E.Expr, var: str, trace: Trace) -> list[float]:
    x = _letra(var)
    terminos = [_razon(t, var) for t in _sumandos(e)]
    comun, distintos = [F(1)], []
    for _n, d in terminos:
        if len(d) == 1:
            continue
        d = [v / d[-1] for v in d]
        if d not in distintos:
            distintos.append(d)
        g = _mcd(comun, d)
        comun = _por(comun, _divide(d, g)[0])
    if not distintos:
        raise Fuera
    trace.metodo(REGLA + "fracciones", "Hay fracciones con la incógnita abajo: se quitan los denominadores", latex=rf"{_tex(e.left)} = {_tex(e.right)}" if isinstance(e, E.Sub) else f"{_tex(e)} = 0", why="multiplicando los dos lados por el mínimo común múltiplo desaparecen todos a la vez")
    prohibidos: list[Raiz] = []
    condiciones = []
    for d in distintos:
        d = _enteros_y_cuenta(d)
        suyas = _raices(d, x, Trace())
        nuevas = [r for r in suyas if all(abs(r[1] - p[1]) > 1e-12 for p in prohibidos)]
        if suyas and not nuevas:
            continue                                        # x² − 4 detrás de x − 2 y x + 2: no dice nada nuevo
        prohibidos += nuevas
        condiciones.append(rf"{_poli(d, x)} \ne 0" + ("" if d == [F(0), F(1)] else r" \;\Rightarrow\; " + r",\ ".join(rf"{x} \ne {r[0]}" for r in suyas) if suyas else r"\text{ siempre}"))
    trace.regla(REGLA + "prohibidos", f"Los valores que {x} no puede tomar", latex=r",\qquad ".join(condiciones), why="un denominador nunca puede ser cero: si alguna solución fuera uno de esos valores, no valdría")
    comun = _enteros_y_cuenta(comun)
    veces = math.lcm(*(v.denominator for n, d in terminos for v in _por(n, _divide(comun, d)[0])))
    comun = [v * veces for v in comun]
    total: Poli = [F(0)]
    piezas = ""
    for n, d in terminos:
        por, resto = _divide(comun, d)
        if any(resto):
            raise Fuera
        total = _suma(total, _por(n, por))
        trozo = _producto_de(_corta(n), _corta(por), x)
        if trozo:
            piezas += (f" {_mas(trozo)}" if piezas else trozo)
    total = _corta(total)
    trace.regla(REGLA + "multiplica", "Se multiplica todo por el denominador común", latex=rf"\text{{m.c.m.}} = {_factorizado(distintos, comun, x)}:\qquad {piezas} = 0")
    trace.regla(REGLA + "ordena", "Se hacen las cuentas y se ordena", latex=f"{_poli(total, x)} = 0")
    if len(total) == 1 and not total[0]:
        raise Fuera
    limpia = _enteros_y_cuenta(total)
    salen = _raices(limpia, x, trace)
    return _filtra(salen, lambda v: not any(abs(v - p[1]) < 1e-9 * max(1.0, abs(v)) for p in prohibidos), x, trace,
                   lambda r: rf"{x} = {r[0]} \;\text{{ anula un denominador}}", "Está entre los valores prohibidos: no es solución")


def _producto_de(n: Poli, por: Poli, x: str) -> str:
    """n·por, con paréntesis donde hacen falta y el signo delante."""
    if not any(n):
        return ""
    def entre(c: Poli) -> str:
        return _poli(c, x) if sum(1 for v in c if v) == 1 else rf"\left({_poli(c, x)}\right)"
    if len(por) == 1 or len(n) == 1:
        num, resto = (por[0], n) if len(por) == 1 else (n[0], por)
        if num.denominator != 1:                            # ½·(2x² + 2) se escribe x² + 1
            num, resto = F(-1 if num < 0 else 1), [v * abs(num) for v in resto]
        if sum(1 for v in resto if v) == 1:
            return _poli([v * num for v in resto], x)
        return ("-" if num < 0 else "") + ("" if abs(num) == 1 else _q(abs(num))) + entre(resto)
    if all(sum(1 for v in c if v) == 1 for c in (n, por)):
        return _poli(_por(n, por), x)
    return rf"{entre(n)} \cdot {entre(por)}"


def _factorizado(partes: list[Poli], comun: Poli, x: str) -> str:
    """El denominador común como producto de los que había, si lo es."""
    partes = [_enteros_y_cuenta(p) for p in partes]
    p = [F(1)]
    for q in partes:
        p = _por(p, q)
    veces = comun[-1] / p[-1]
    if [v * veces for v in _corta(p)] == comun and len(partes) > 1:
        return ("" if veces == 1 else _q(veces) + r" \cdot ") + r" \cdot ".join(_poli(q, x) if sum(1 for v in q if v) == 1 else rf"\left({_poli(q, x)}\right)" for q in partes)
    return _poli(comun, x)


def _filtra(raices: list[Raiz], vale, x: str, trace: Trace, tex, porque: str) -> list[float]:
    out = []
    for r in raices:
        if vale(r[1]):
            out.append(r[1])
        else:
            trace.regla(REGLA + "descarta", f"Se descarta {porque[0].lower()}{porque[1:]}" if porque.startswith("Porque") else porque, latex=tex(r))
    return sorted(set(out))


# --- valor absoluto ------------------------------------------------------------

def _con_valor_absoluto(e: E.Expr, var: str, trace: Trace) -> list[float]:
    x = _letra(var)
    p, trozos = _desmonta(e, var)
    ks = _numeros(trozos)
    if not ks or not all(isinstance(t, E.Call) and t.name == "abs" for t in ks):
        raise Fuera
    dentro = {t: _de(t.args[0], var) for t in ks}
    if len(ks) == 1:
        (t, k), = ks.items()
        a, b = dentro[t], _corta([-v / k for v in p])
        trace.metodo(REGLA + "absoluto", "Se deja solo el valor absoluto", latex=rf"{_tex(t)} = {_poli(b, x)}", why="así se ve que lo de dentro puede ser eso mismo o lo contrario")
        if len(b) == 1 and b[0] < 0:
            trace.regla(REGLA + "imposible", "Un valor absoluto nunca es negativo: no tiene solución", latex=rf"{_tex(t)} \ge 0 > {_q(b[0])}")
            return []
        return _dos_casos(a, b, x, trace, lambda v: _valor(b, v) >= -1e-9 * max(1.0, abs(v)), rf"{_tex(t)} = {_poli(b, x)}", b)
    if len(ks) == 2 and not any(p):
        (t1, k1), (t2, k2) = ks.items()
        if k1 == -k2:
            trace.metodo(REGLA + "absoluto", "Dos valores absolutos iguales", latex=rf"{_tex(t1)} = {_tex(t2)}", why="los de dentro son iguales o de signo contrario")
            return _dos_casos(dentro[t1], dentro[t2], x, trace, lambda v: True, "", None)
    if len(ks) > MAS_TROZOS or any(len(c) != 2 for c in dentro.values()):
        raise Fuera
    return _por_trozos(p, ks, dentro, x, trace)


def _dos_casos(a: Poli, b: Poli, x: str, trace: Trace, vale, tex: str, lado: Poli | None) -> list[float]:
    salen: list[Raiz] = []
    menos = [-v for v in b]
    for i, otro in enumerate([b] if not any(b) else [b, menos]):
        c = _corta(_suma(a, otro, F(-1)))
        trace.regla(REGLA + "caso", "Lo de dentro vale cero" if not any(b) else ("Primer caso: iguales" if i == 0 else "Segundo caso: de signo contrario"), latex=rf"{_poli(a, x)} = {_poli(otro, x)}")
        if len(c) == 1 and not c[0]:
            raise Fuera
        salen += _raices(_enteros_y_cuenta(c), x, trace)
    if lado is not None and len(lado) > 1:
        return _filtra(salen, vale, x, trace, lambda r: rf"{x} {_signo(r)} {r[0]}:\quad {_poli(lado, x)} {_signo(r) if 'sqrt' not in r[0] else chr(92) + 'approx'} {_dec(_valor(lado, r[1]))} < 0", "No vale: un valor absoluto no puede dar un número negativo")
    return sorted({r[1] for r in salen})


def _por_trozos(p: Poli, ks: dict, dentro: dict, x: str, trace: Trace) -> list[float]:
    cortes = sorted({-c[0] / c[1] for c in dentro.values()})
    trace.metodo(REGLA + "trozos", "Se parte la recta donde cambia de signo lo de dentro", latex=r",\quad ".join(rf"{_poli(c, x)} = 0 \;\Rightarrow\; {x} = {_q(-c[0] / c[1])}" for c in dentro.values()),
                 why="en cada trozo cada valor absoluto es lo de dentro, tal cual o cambiado de signo")
    out: set[float] = set()
    for i in range(len(cortes) + 1):
        a, b = cortes[i - 1] if i else None, cortes[i] if i < len(cortes) else None
        prueba = b - 1 if a is None else a + 1 if b is None else (a + b) / 2
        c = p
        for t, k in ks.items():
            c = _suma(c, dentro[t], k if _en(dentro[t], prueba) > 0 else -k)
        c = _corta(c)
        zona = rf"{x} < {_q(b)}" if a is None else rf"{x} \ge {_q(a)}" if b is None else rf"{_q(a)} \le {x} < {_q(b)}"
        if len(c) == 1:
            if not c[0]:
                raise Fuera                                 # todo el trozo es solución
            trace.regla(REGLA + "trozo", "En este trozo no hay solución", latex=rf"{zona}:\quad {_q(c[0])} \ne 0")
            continue
        suyas = _raices(c, x, trace if len(c) > 2 else Trace())
        for r in suyas:
            esta = (a is None or r[1] >= float(a) - 1e-12) and (b is None or r[1] < float(b) - 1e-12)
            trace.regla(REGLA + "trozo", "Está en su trozo: es solución" if esta else "Cae fuera de su trozo: no vale", latex=rf"{zona}:\quad {_poli(c, x)} = 0 \;\Rightarrow\; {x} {_signo(r)} {r[0]}")
            if esta:
                out.add(r[1])
    return sorted(out)


# --- raíces --------------------------------------------------------------------

def _potencia_de(c: Poli, n: int) -> Poli:
    out = [F(1)]
    for _ in range(n):
        out = _corta(_por(out, c))
    return out


def _con_raices(e: E.Expr, var: str, trace: Trace) -> list[float]:
    x = _letra(var)
    p, trozos = _desmonta(e, var)
    ks = _numeros(trozos)
    if not ks or not all(isinstance(t, E.Root) for t in ks):
        raise Fuera
    dentro = {t: _de(t.radicand, var) for t in ks}
    original = p, ks, dentro
    if len(ks) == 1:
        (t, k), = ks.items()
        n, g, b = t.degree, dentro[t], _corta([-v / k for v in p])
        trace.metodo(REGLA + "raiz", "Se deja sola la raíz", latex=rf"{_tex(t)} = {_poli(b, x)}", why="así, al elevar, desaparece")
        if n % 2 == 0 and len(b) == 1 and b[0] < 0:
            trace.regla(REGLA + "imposible", "Una raíz de índice par nunca es negativa: no tiene solución", latex=rf"{_tex(t)} \ge 0 > {_q(b[0])}")
            return []
        _eleva(n, trace, rf"{_poli(g, x)} = {_elevado(b, n, x)}", n % 2 == 0 and len(b) > 1)
        c = _enteros_y_cuenta(_suma(g, _potencia_de(b, n), F(-1)))
        salen = _raices(c, x, trace)
        return _comprueba(salen, original, x, trace) if n % 2 == 0 else sorted({r[1] for r in salen})
    if len(ks) != 2 or any(t.degree != 2 for t in ks):
        raise Fuera
    (t1, k1), (t2, k2) = ks.items()
    if len(dentro[t1]) < len(dentro[t2]):
        t1, k1, t2, k2 = t2, k2, t1, k1
    g1, g2 = dentro[t1], dentro[t2]
    q, m = _corta([-v / k1 for v in p]), -k2 / k1             # √g1 = q + m·√g2
    if len(q) > 1:
        raise Fuera
    solo = _con(m, _tex(t2), not q[0])
    trace.metodo(REGLA + "raiz", "Una raíz a cada lado", latex=rf"{_tex(t1)} = {_q(q[0]) if q[0] else ''}{solo}", why="al elevar al cuadrado desaparece la que está sola")
    # g1 = q² + 2qm√g2 + m²g2
    cruz = 2 * q[0] * m
    fuera = _corta(_suma(_suma(g1, [q[0] ** 2], F(-1)), g2, -m * m))
    if not cruz:
        _eleva(2, trace, rf"{_poli(g1, x)} = {_poli(_corta([m * m * v for v in g2]), x)}", True)
        return _comprueba(_raices(_enteros_y_cuenta(fuera), x, trace), original, x, trace)
    _eleva(2, trace, rf"{_poli(g1, x)} = {_q(q[0] ** 2)}{_con(cruz, _tex(t2), False)} {_mas(_poli(_corta([m * m * v for v in g2]), x))}", True)
    b = _corta([v / cruz for v in fuera])
    trace.regla(REGLA + "raiz", "Se deja sola la raíz que queda", latex=rf"{_tex(t2)} = {_poli(b, x)}")
    if len(b) == 1 and b[0] < 0:
        trace.regla(REGLA + "imposible", "Una raíz cuadrada nunca es negativa: no tiene solución", latex=rf"{_tex(t2)} \ge 0 > {_q(b[0])}")
        return []
    _eleva(2, trace, rf"{_poli(g2, x)} = {_elevado(b, 2, x)}", len(b) > 1)
    return _comprueba(_raices(_enteros_y_cuenta(_suma(g2, _potencia_de(b, 2), F(-1))), x, trace), original, x, trace)


def _elevado(b: Poli, n: int, x: str) -> str:
    return _q(b[0] ** n) if len(b) == 1 else rf"\left({_poli(b, x)}\right)^{{{n}}} = {_poli(_potencia_de(b, n), x)}"


def _eleva(n: int, trace: Trace, tex: str, sobran: bool) -> None:
    a = {2: "al cuadrado", 3: "al cubo"}.get(n, f"a la {n}")
    trace.regla(REGLA + "eleva", f"Se elevan {a} los dos lados", latex=tex, why="al elevar puede aparecer alguna solución que no lo es: habrá que comprobarlas" if sobran else "")


def _comprueba(raices: list[Raiz], original, x: str, trace: Trace) -> list[float]:
    p, ks, dentro = original
    out = []
    for r in raices:
        total, partes, existe = _valor(p, r[1]), [], True
        for t, k in ks.items():
            g = _valor(dentro[t], r[1])
            g = 0.0 if abs(g) < 1e-9 else g
            if g < 0:
                existe = False
                trace.regla(REGLA + "descarta", "No vale: queda la raíz de un número negativo", latex=rf"{x} {_signo(r)} {r[0]}:\quad \sqrt{{{_dec(g)}}}")
                break
            total += float(k) * g ** (1 / t.degree)
            partes.append(_con(k, rf"\sqrt{'' if t.degree == 2 else f'[{t.degree}]'}{{{_dec(g)}}}", not partes))
        if not existe:
            continue
        vale = abs(total) < 1e-7 * max(1.0, abs(r[1]))
        izquierda, derecha = "".join(partes), _dec(-_valor(p, r[1]))
        trace.regla(REGLA + ("vale" if vale else "descarta"), "Se comprueba: vale" if vale else "Se comprueba: no vale, apareció al elevar",
                    latex=rf"{x} {_signo(r)} {r[0]}:\quad {izquierda} {'=' if vale else chr(92) + 'ne'} {derecha}")
        if vale:
            out.append(r[1])
    return sorted(set(out))


# --- exponenciales -------------------------------------------------------------

def _exponencial(t: E.Expr, var: str) -> tuple[Fraction | None, Poli]:
    """(base, exponente) de b^(αx + β); base ``None`` es e."""
    if isinstance(t, E.Call) and t.name == "exp":
        base, ex = None, t.args[0]
    elif isinstance(t, E.Pow):
        ex = t.exponent
        if isinstance(t.base, E.Const) and t.base.name == "e":
            base = None
        else:
            base = mvexpr_valor_exacto.exact_value(t.base)
            if base is None or base <= 0 or base == 1:
                raise Fuera
    else:
        raise Fuera
    c = _de(ex, var)
    if len(c) != 2:
        raise Fuera
    return base, c


def _raiz_de_base(b: Fraction) -> tuple[Fraction, int]:
    """b = m^k con m lo más pequeña posible (4 → 2², 1/9 → 3⁻²)."""
    signo = 1
    if b.numerator == 1 and b.denominator > 1:
        b, signo = 1 / b, -1
    if b.denominator == 1:
        for k in range(b.numerator.bit_length(), 1, -1):
            m = round(b.numerator ** (1 / k))
            if m > 1 and m**k == b.numerator:
                return F(m), signo * k
    return b, signo


def _con_exponenciales(e: E.Expr, var: str, trace: Trace) -> list[float]:
    x = _letra(var)
    p, trozos = _desmonta(e, var)
    ks = _numeros(trozos)
    if not ks or len(p) > 1:
        raise Fuera
    datos = [(k, *_exponencial(t, var), t) for t, k in ks.items()]
    bases = {b if b is None else _raiz_de_base(b)[0] for _k, b, _c, _t in datos}
    if len(bases) > 1:
        if len(datos) == 2 and not p[0]:
            return _dos_bases(datos, x, trace)
        raise Fuera
    base = bases.pop()
    potencias: dict[Fraction, Fraction] = {}                  # exponente de x → coeficiente
    cambiada = False
    for k, b, c, _t in datos:
        veces = 1 if b is None else _raiz_de_base(b)[1]
        cambiada |= b != base
        fijo = c[0] * veces
        if fijo and (base is None or fijo.denominator != 1 or abs(fijo) > 40):
            raise Fuera
        cambiada |= bool(fijo)
        a = c[1] * veces
        potencias[a] = potencias.get(a, F(0)) + k * (base ** int(fijo) if fijo else 1)
    potencias = {a: k for a, k in potencias.items() if k}
    if not potencias:
        raise Fuera
    b_tex = r"\mathrm{e}" if base is None else _q(base) if base.denominator == 1 else _par(base)
    u_de = lambda a: f"{b_tex}^{{{_poli([F(0), a], x)}}}"  # noqa: E731
    igualada = "".join(_con(k, u_de(a), i == 0) for i, (a, k) in enumerate(sorted(potencias.items(), reverse=True)))
    if p[0]:
        igualada += f" {_mas(_q(p[0]))}"
    trace.metodo(REGLA + "exponencial", f"Se escribe todo con potencias de {'e' if base is None else base}", latex=f"{igualada} = 0", why="así solo aparece una exponencial, y se puede llamar t" if len(potencias) > 1 else "así se puede despejar la exponencial")
    ln_b = 1.0 if base is None else math.log(base)
    if len(potencias) == 1:
        (a, k), = potencias.items()
        valor = -p[0] / k
        trace.regla(REGLA + "despeja", "Se despeja la exponencial", latex=f"{u_de(a)} = {_q(valor)}")
        if valor <= 0:
            trace.regla(REGLA + "imposible", "Una exponencial siempre es positiva: no tiene solución", latex=rf"{u_de(a)} > 0 \ge {_q(valor)}")
            return []
        return [_logaritmo(a, (_q(valor), float(valor)), base, ln_b, x, u_de(a), trace, valor)]
    g = F(0)
    for a in potencias:
        g = F(math.gcd(g.numerator * a.denominator, a.numerator * g.denominator), g.denominator * a.denominator) if g else abs(a)
    grados = {int(a / g): k for a, k in potencias.items()}
    grados[0] = grados.get(0, F(0)) + p[0]
    baja = min(k for k, v in grados.items() if v)
    if max(grados) - min(baja, 0) > MAYOR_POLI:
        raise Fuera
    c = _corta([grados.get(i + min(baja, 0), F(0)) for i in range(max(grados) - min(baja, 0) + 1)])
    trace.regla(REGLA + "cambio", "Se cambia de incógnita", latex=rf"t = {u_de(g)} \;\Rightarrow\; {_poli(c, 't')} = 0", why=f"con exponentes negativos hay que multiplicar antes por {'t' if baja == -1 else f't^{-baja}'}" if baja < 0 else "")
    out = []
    for r in _raices(_enteros_y_cuenta(c), "t", trace):
        if r[1] <= 0:
            trace.regla(REGLA + "descarta", "No vale: una exponencial siempre es positiva", latex=rf"{u_de(g)} {_signo(r)} {r[0]} \le 0")
            continue
        exacta = F(r[1]).limit_denominator(10**6) if "sqrt" not in r[0] and "{,}" not in r[0] else None
        out.append(_logaritmo(g, r, base, ln_b, x, u_de(g), trace, exacta))
    return sorted(set(out))


def _logaritmo(a: Fraction, r: Raiz, base: Fraction | None, ln_b: float, x: str, u: str, trace: Trace, exacta: Fraction | None) -> float:
    """Deshace b^(a·x) = r."""
    v = math.log(r[1]) / (float(a) * ln_b)
    entero = round(math.log(r[1]) / ln_b)
    lado = _poli([F(0), a], x)
    if exacta is not None and abs(entero) < 200 and (exacta == 1 and entero == 0 or base is not None and base**entero == exacta):
        sol = F(entero) / a
        b_tex = r"\mathrm{e}" if base is None else _q(base) if base.denominator == 1 else _par(base)
        trace.regla(REGLA + "iguala", "Potencias de la misma base: se igualan los exponentes", latex=rf"{u} = {r[0]} = {b_tex}^{{{entero}}} \;\Rightarrow\; " + (f"{lado} = {entero}" + (rf" \;\Rightarrow\; {x} = {_q(sol)}" if a != 1 else "")))
        return float(sol)
    ln = rf"\ln\left({r[0]}\right)"
    abajo = [t for t in ("" if abs(a) == 1 else _q(abs(a)), "" if base is None else rf"\ln\left({_q(base)}\right)") if t]
    final = ("-" if a < 0 else "") + (rf"\frac{{{ln}}}{{{' '.join(abajo)}}}" if abajo else ln)
    trace.regla(REGLA + "toma_ln", "Se toman logaritmos en los dos lados", latex=rf"{u} {_signo(r)} {r[0]} \;\Rightarrow\; {x} = {final} \approx {_dec(v)}")
    return v


def _dos_bases(datos, x: str, trace: Trace) -> list[float]:
    (k1, b1, c1, t1), (k2, b2, c2, t2) = datos
    r = -k2 / k1                                              # b1^(…) = r·b2^(…)
    izq, der = _tex(t1), ("" if abs(r) == 1 else _q(r) + r" \cdot ") + _tex(t2) if r > 0 else rf"{_q(r)} \cdot {_tex(t2)}"
    trace.metodo(REGLA + "bases", "Una potencia a cada lado", latex=rf"{izq} = {der}", why="las bases no son potencias de un mismo número: se toman logaritmos")
    if r < 0:
        trace.regla(REGLA + "imposible", "Un lado es positivo y el otro negativo: no tiene solución", latex=rf"{izq} > 0")
        return []
    l1, l2 = (0.0 if b == 1 else 1.0 if b is None else math.log(b) for b in (b1, b2))
    def ln(b):
        return "" if b is None else rf"\ln {_q(b)}" if b.denominator == 1 else rf"\ln\left({_q(b)}\right)"
    def lado(c, b):
        cuerpo = _poli(c, x)
        return cuerpo if b is None else rf"{cuerpo if sum(1 for v in c if v) == 1 else chr(92) + 'left(' + cuerpo + chr(92) + 'right)'} \cdot {ln(b)}"
    suelto = "" if r == 1 else rf"\ln\left({_q(r)}\right) + "
    trace.regla(REGLA + "toma_ln", "Se toman logaritmos en los dos lados: los exponentes bajan", latex=rf"{lado(c1, b1)} = {suelto}{lado(c2, b2)}")
    abajo = float(c1[1]) * l1 - float(c2[1]) * l2
    if abs(abajo) < 1e-12:
        raise Fuera
    v = (float(c2[0]) * l2 - float(c1[0]) * l1 + math.log(r)) / abajo

    def suma(partes):
        s = ""
        for k, tex in partes:
            if k:
                s += _con(k, tex, not s) if tex else (_q(k) if not s else " " + _mas(_q(k)))
        return s or "0"
    arriba = suma([(c2[0], ln(b2)), (-c1[0], ln(b1)), (F(0) if r == 1 else F(1), rf"\ln\left({_q(r)}\right)")])
    trace.regla(REGLA + "agrupa", f"Se juntan los términos con {x} y se despeja", latex=rf"{x} = \frac{{{arriba}}}{{{suma([(c1[1], ln(b1)), (-c2[1], ln(b2))])}}} \approx {_dec(v)}")
    return [v]


# --- logaritmos ----------------------------------------------------------------

def _log(t: E.Expr) -> tuple[Fraction | None, E.Expr]:
    """(base, argumento); base ``None`` es e."""
    if isinstance(t, E.Call):
        if t.name == "ln":
            return None, t.args[0]
        if t.name == "log10" or t.name == "log" and len(t.args) == 1:
            return F(10), t.args[0]
        if t.name == "log":
            b = mvexpr_valor_exacto.exact_value(t.args[0])
            if b is not None and b > 0 and b != 1:
                return b, t.args[1]
    raise Fuera


def _con_logaritmos(e: E.Expr, var: str, trace: Trace) -> list[float]:
    x = _letra(var)
    p, trozos = _desmonta(e, var)
    ks = _numeros(trozos)
    if not ks or len(p) > 1:
        raise Fuera
    grados: dict[int, Fraction] = {0: p[0]}
    vistos = set()
    for t, k in ks.items():
        n, dentro = (mvexpr_valor_exacto.exact_integer(t.exponent), t.base) if isinstance(t, E.Pow) else (1, t)
        if n is None or not 1 <= n <= MAYOR_POLI:
            raise Fuera
        vistos.add((n, dentro))
        grados[n] = grados.get(n, F(0)) + k
    if max(grados) > 1:
        if len({d for _n, d in vistos}) != 1:
            raise Fuera
        dentro = next(iter(vistos))[1]
        base, arg = _log(dentro)
        c = _corta([grados.get(i, F(0)) for i in range(max(grados) + 1)])
        trace.metodo(REGLA + "logaritmo", "Solo aparece un logaritmo: se cambia de incógnita", latex=rf"t = {_tex(dentro)} \;\Rightarrow\; {_poli(c, 't')} = 0", why="queda un polinomio en t")
        a = _de(arg, var)
        if len(a) != 2:
            raise Fuera
        return sorted({_deshace(a, base, r, x, _tex(dentro), trace) for r in _raices(_enteros_y_cuenta(c), "t", trace)})
    logs = [(k, *_log(t), t) for t, k in ks.items()]
    if len({b for _k, b, _a, _t in logs}) != 1:
        raise Fuera
    base = logs[0][1]
    dentro = [_de(a, var) for _k, _b, a, _t in logs]
    if len(logs) == 1:
        k = logs[0][0]
        t = _q(-p[0] / k), float(-p[0] / k)
        trace.metodo(REGLA + "logaritmo", "Se deja solo el logaritmo", latex=rf"{_tex(logs[0][3])} = {t[0]}", why="después se deshace con una exponencial")
        if len(dentro[0]) == 2:
            return [_deshace(dentro[0], base, t, x, _tex(logs[0][3]), trace)]
    trace.metodo(REGLA + "dominio", "Dónde existen los logaritmos", latex=r",\qquad ".join(rf"{_poli(c, x)} > 0" for c in dentro if len(c) > 1), why="lo de dentro de un logaritmo tiene que ser positivo; al final se comprueba")
    menor = min((abs(k) for k, *_r in logs))
    veces = [k / menor for k, *_r in logs]
    if any(v.denominator != 1 or abs(v) > 4 for v in veces):
        raise Fuera
    lado = -p[0] / menor
    if lado and (base is None or lado.denominator != 1 or abs(lado) > 40):
        raise Fuera
    arriba, abajo, tex_a, tex_b = [F(1)], [F(1)], [], []
    for v, c in zip(veces, dentro, strict=True):
        solo = abs(v) == 1 and sum(1 for w in veces if (w > 0) == (v > 0)) == 1
        cuerpo = _poli(c, x) if len(c) == 1 or c == [F(0), F(1)] or solo else rf"\left({_poli(c, x)}\right)"
        cuerpo += "" if abs(v) == 1 else f"^{{{abs(v)}}}"
        if v > 0:
            arriba = _corta(_por(arriba, _potencia_de(c, int(v))))
            tex_a.append(cuerpo)
        else:
            abajo = _corta(_por(abajo, _potencia_de(c, int(-v))))
            tex_b.append(cuerpo)
    nombre = r"\ln" if base is None else r"\log" if base == 10 else rf"\log_{{{_q(base)}}}"
    junto = lambda t: r" \cdot ".join(t) or "1"  # noqa: E731
    numero = _q(base**int(lado)) if lado else ""
    if lado:
        igual = rf"{nombre}\left({junto(tex_a) if not tex_b else chr(92) + 'frac{' + junto(tex_a) + '}{' + junto(tex_b) + '}'}\right) = {_q(lado)}"
    else:
        igual = rf"{nombre}\left({junto(tex_a)}\right) = {nombre}\left({junto(tex_b)}\right)"
    if len(logs) > 1:
        trace.regla(REGLA + "junta", "Se juntan los logaritmos", latex=igual, why="la suma de logaritmos es el logaritmo del producto; la resta, el del cociente; y el número de delante pasa a exponente")
    derecha = [v * (base**int(lado) if lado else 1) for v in abajo]
    trace.regla(REGLA + "quita_log", "Se quitan los logaritmos", latex=rf"{junto(tex_a)} = {(numero + (rf' {chr(92)}cdot {chr(92)}left({junto(tex_b)}{chr(92)}right)' if tex_b else '')) if lado else junto(tex_b)}", why="si los logaritmos son iguales, lo de dentro también" if not lado else f"es la definición de logaritmo: la base elevada a {lado}")
    c = _enteros_y_cuenta(_suma(arriba, derecha, F(-1)))
    out = []
    for r in _raices(c, x, trace):
        mal = next((d for d in dentro if _valor(d, r[1]) <= 1e-12), None)
        if mal is None:
            out.append(r[1])
        else:
            trace.regla(REGLA + "descarta", "No vale: queda el logaritmo de un número que no es positivo", latex=rf"{x} {_signo(r)} {r[0]}:\quad {_poli(mal, x)} {_signo(r) if 'sqrt' not in r[0] else chr(92) + 'approx'} {_dec(_valor(mal, r[1]))}")
    return sorted(set(out))


def _deshace(a: Poli, base: Fraction | None, r: Raiz, x: str, tex: str, trace: Trace) -> float:
    """log_b(a₁·x + a₀) = r."""
    v = (math.exp(r[1] * (1.0 if base is None else math.log(base))) - float(a[0])) / float(a[1])
    b = r"\mathrm{e}" if base is None else _q(base) if base.denominator == 1 else _par(base)
    entero = "sqrt" not in r[0] and "{,}" not in r[0] and float(r[1]).is_integer() and abs(r[1]) < 40
    numero = b if r[0] == "1" else f"{b}^{{{r[0]}}}"
    if entero and (base is not None or r[1] == 0):
        q = F(1) if base is None else base ** int(r[1])
        sol = (q - a[0]) / a[1]
        final = rf"{numero} = {_q(q)}" + ("" if a == [F(0), F(1)] else rf" \;\Rightarrow\; {x} = {_q(sol)}")
    else:
        final = numero + (rf" \approx {_dec(v)}" if a == [F(0), F(1)] else rf" \;\Rightarrow\; {x} = " + _despejada(a, numero) + rf" \approx {_dec(v)}")
    trace.regla(REGLA + "deshace", "Se deshace el logaritmo", latex=rf"{tex} {_signo(r)} {r[0]} \;\Rightarrow\; {_poli(a, x)} = {final}")
    return v


def _despejada(a: Poli, numero: str) -> str:
    arriba = numero + (f" {_mas(_q(-a[0]))}" if a[0] else "")
    return arriba if a[1] == 1 else rf"\frac{{{arriba}}}{{{_q(a[1])}}}"


# --- todo junto ----------------------------------------------------------------

CAMINOS = (_con_fracciones, _con_valor_absoluto, _con_raices, _con_exponenciales, _con_logaritmos)


def pasos(expresion: E.Expr, var: str, trace: Trace) -> list[float] | None:
    """Añade los pasos a ``trace`` y devuelve las soluciones reales a las que llega, o ``None`` si no es de ninguna de estas formas."""
    if mvexpr_valor_exacto._coeficientes(expresion, var) is not None:
        return None
    for camino in CAMINOS:
        parte = Trace(trace.level)
        try:
            out = camino(expresion, var, parte)
        except (Fuera, ArithmeticError, ValueError, UnsupportedError, ValidationError):
            continue
        trace.extend(parte)
        return out
    return None


def cumple(expresion: E.Expr, var: str, v: float) -> bool:
    """¿Se anula ahí? Para comparar sin fiarse del camino."""
    y = V.valor_real(expresion, {var: v})
    return y is not None and abs(y) < 1e-6 * max(1.0, abs(v))


__all__ = ["pasos", "cumple"]
