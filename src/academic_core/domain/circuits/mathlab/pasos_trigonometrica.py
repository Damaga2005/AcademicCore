# SPDX-License-Identifier: MIT
"""Los pasos de una ecuación trigonométrica: ángulos múltiples, un solo seno, coseno o tangente, factor común o una sola onda, y los ángulos.

Solo cuenta el camino: las soluciones las hallan y las comprueban ``ecuaciones_casos`` y ``ecuacion_general``. ``pasos`` devuelve las
familias que salen por aquí, como (base, periodo), y quien llama no enseña el camino si no son las mismas.
"""

from __future__ import annotations

import math
from fractions import Fraction
from typing import NamedTuple

from academic_core.domain.circuits.mathlab import expresiones_ast as E
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, mvexpr_presentacion, mvexpr_valor_exacto, mvexpr_walk
from academic_core.domain.circuits.mathlab.pasos_ecuacion import Fuera, Raiz, _con, _corta, _enteros_y_cuenta, _letra, _raices, _signo, con_raiz
from academic_core.domain.circuits.mathlab.pasos_grado_alto import _dec, _mas
from academic_core.domain.circuits.mathlab.pasos_polinomio import _poli, _q, _raiz
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError

F = Fraction
#: Σ coef·senⁱ·cosʲ, como {(i, j): coef}.
Mono = dict[tuple[int, int], Fraction]


class Familia(NamedTuple):
    """base + paso·k en decimales, y la base escrita exacta si se sabe (con el paso en múltiplos de π)."""

    base: float
    paso: float
    exacta: E.Expr | None = None
    paso_pi: Fraction = F(0)


REGLA = "ecuacion.trig."
SEN, COS, TAN = r"\operatorname{sen}", r"\cos", r"\tan"
ARCO = {"sen": r"\operatorname{arcsen}", "cos": r"\arccos", "tg": r"\arctan"}
MAYOR_VEZ = 4
ONDA = "a·sen u + b·cos u = R·sen(u + φ), con R = √(a² + b²) y tg φ = b/a"


def _por(a: Mono, b: Mono) -> Mono:
    out: Mono = {}
    for (i, j), u in a.items():
        for (k, m), v in b.items():
            out[i + k, j + m] = out.get((i + k, j + m), F(0)) + u * v
    return {k: v for k, v in out.items() if v}


def _mas_mono(a: Mono, b: Mono, por: Fraction = F(1)) -> Mono:
    out = dict(a)
    for k, v in b.items():
        out[k] = out.get(k, F(0)) + por * v
    return {k: v for k, v in out.items() if v}


def _multiple(nombre: str, n: int) -> Mono:
    """sen(n·w) y cos(n·w) con sen w y cos w."""
    s: Mono = {(1, 0): F(1)}
    c: Mono = {(0, 1): F(1)}
    a, b = s, c
    for _ in range(abs(n) - 1):
        a, b = _mas_mono(_por(a, c), _por(b, s)), _mas_mono(_por(b, c), _por(a, s), F(-1))
    if nombre == "cos":
        return b
    return a if n > 0 else {k: -v for k, v in a.items()}


def _llamadas(e: E.Expr, var: str) -> list[E.Call]:
    out: list[E.Call] = []

    def baja(n):
        if isinstance(n, E.Call) and var in mvexpr_walk.variables(n):
            out.append(n)
            return
        for h in ("left", "right", "arg", "base", "exponent", "radicand"):
            if isinstance(hijo := getattr(n, h, None), E.Expr):
                baja(hijo)
    baja(e)
    return out


def _con_pi(arg: E.Expr, var: str) -> bool:
    """¿Es π·a·x + b, con a racional? (cos(2πt), sen(πx/2 − 1)…)"""
    if mvexpr_valor_exacto._coeficientes(arg, var) is not None:
        return False
    y = [mvexpr_evaluacion_especiales.valor_real(arg, {var: v}) for v in (0.0, 1.0, 2.0, -3.7)]
    if None in y:
        return False
    a = (y[1] - y[0]) / math.pi
    recta = all(abs(w - y[0] - a * math.pi * v) < 1e-9 for w, v in zip(y, (0.0, 1.0, 2.0, -3.7), strict=True))
    return recta and a != 0 and abs(a - float(F(a).limit_denominator(1000))) < 1e-12


def _angulo(arg: E.Expr, var: str) -> tuple[Fraction, E.Expr | None]:
    """a·x + b: (a, b), con b ``None`` si no hay. Con π·a·x + b, a va en medias vueltas y lo dice ``_con_pi``."""
    if _con_pi(arg, var):
        y0, y1 = (mvexpr_evaluacion_especiales.valor_real(arg, {var: v}) for v in (0.0, 1.0))
        cero = mvexpr_walk.substitute(arg, var, E.Num(F(0)))
        try:
            cero = _expr(*_partes(cero))
        except Fuera:
            pass
        return F((y1 - y0) / math.pi).limit_denominator(1000), None if abs(y0) < 1e-12 else cero

    def lee(n) -> tuple[Fraction, E.Expr | None]:
        if var not in mvexpr_walk.variables(n):
            return F(0), n
        c = mvexpr_valor_exacto._coeficientes(n, var)
        if c is not None and len(c := _corta(c)) == 2:
            return c[1], (E.Num(c[0]) if c[0] else None)
        if isinstance(n, (E.Add, E.Sub)):
            (a, b), (c1, d) = lee(n.left), lee(n.right)
            menos = isinstance(n, E.Sub)
            if d is not None and menos:
                d = E.Neg(d)
            return a + (-c1 if menos else c1), b if d is None else d if b is None else E.Add(b, d)
        raise Fuera
    return lee(arg)


def _en_pi(v: float) -> Fraction | None:
    """v = p/q·π con q pequeño."""
    q = F(v / math.pi).limit_denominator(24)
    return q if abs(float(q) * math.pi - v) < 1e-12 * max(1.0, abs(v)) else None


def _pi(q: Fraction) -> str:
    if not q:
        return "0"
    arriba = ("-" if q < 0 else "") + ("" if abs(q.numerator) == 1 else str(abs(q.numerator)))
    return rf"{arriba}\pi" if q.denominator == 1 else rf"{'-' if q < 0 else ''}\frac{{{'' if abs(q.numerator) == 1 else abs(q.numerator)}\pi}}{{{q.denominator}}}"


def _mono_de(e: E.Expr, var: str, lee) -> Mono:
    if var not in mvexpr_walk.variables(e):
        v = mvexpr_valor_exacto.exact_value(e)
        if v is None:
            raise Fuera
        return {(0, 0): v} if v else {}
    if isinstance(e, E.Neg):
        return {k: -v for k, v in _mono_de(e.arg, var, lee).items()}
    if isinstance(e, (E.Add, E.Sub)):
        return _mas_mono(_mono_de(e.left, var, lee), _mono_de(e.right, var, lee), F(1) if isinstance(e, E.Add) else F(-1))
    if isinstance(e, E.Mul):
        return _por(_mono_de(e.left, var, lee), _mono_de(e.right, var, lee))
    if isinstance(e, E.Div):
        v = mvexpr_valor_exacto.exact_value(e.right) if var not in mvexpr_walk.variables(e.right) else None
        if not v:
            raise Fuera
        return {k: c / v for k, c in _mono_de(e.left, var, lee).items()}
    if isinstance(e, E.Pow):
        n = mvexpr_valor_exacto.exact_integer(e.exponent)
        if n is None or not 0 <= n <= 6:
            raise Fuera
        out: Mono = {(0, 0): F(1)}
        for _ in range(n):
            out = _por(out, _mono_de(e.base, var, lee))
        return out
    if isinstance(e, E.Call):
        return lee(e)
    raise Fuera


def _escrito(m: Mono, w: str) -> str:
    out = ""
    for (i, j), k in sorted(m.items(), key=lambda t: (-sum(t[0]), t[1] < 0, -t[0][0])):
        trozo = " ".join(f"{n}{'' if g == 1 else f'^{{{g}}}'} {w}" for n, g in ((SEN, i), (COS, j)) if g)
        out += _con(k, trozo, not out) if trozo else (f" {_mas(_q(k))}" if out else _q(k))
    return out or "0"


def _partes(e: E.Expr | None) -> tuple[Fraction, Fraction]:
    """Una constante como r + q·π: (r, q)."""
    if e is None:
        return F(0), F(0)
    v = mvexpr_valor_exacto.exact_value(e)
    if v is not None:
        return F(v), F(0)
    if e == E.Const("pi"):
        return F(0), F(1)
    if isinstance(e, E.Neg):
        r, q = _partes(e.arg)
        return -r, -q
    if isinstance(e, (E.Add, E.Sub)):
        (a, b), (c, d) = _partes(e.left), _partes(e.right)
        return (a + c, b + d) if isinstance(e, E.Add) else (a - c, b - d)
    if isinstance(e, (E.Mul, E.Div)):
        for uno, otro in ((e.left, e.right), (e.right, e.left)):
            k = mvexpr_valor_exacto.exact_value(otro)
            if k is not None and (isinstance(e, E.Mul) or otro is e.right and k):
                r, q = _partes(uno)
                k = F(k) if isinstance(e, E.Mul) else 1 / F(k)
                return r * k, q * k
    raise Fuera


def _suma_tex(*terminos: str) -> str:
    out = ""
    for t in terminos:
        if t and t != "0":
            out += f" {_mas(t)}" if out else t
    return out


class _Angulo:
    """u = a·x + b, y lo que hace falta para despejar x."""

    def __init__(self, a: Fraction, b: E.Expr | None, tex: str, x: str, con_pi: bool = False) -> None:
        self.a, self.x, self.tex, self.con_pi = a, x, tex, con_pi
        self.b = 0.0 if b is None else mvexpr_evaluacion_especiales.valor_real(b, {})
        if self.b is None or not a:
            raise Fuera
        self.partes = _partes(b)
        self.b_tex = "" if b is None else mvexpr_presentacion.latex(b)

    def sumado(self, fi: float, fi_tex: str) -> _Angulo:
        """El ángulo u + φ."""
        v = object.__new__(_Angulo)
        v.a, v.x, v.tex, v.b, v.con_pi = self.a, self.x, f"{self.tex} {_mas(fi_tex)}", self.b + fi, self.con_pi
        en_pi = _en_pi(fi)
        v.partes = None if en_pi is None or self.partes is None else (self.partes[0], self.partes[1] + en_pi)
        v.b_tex = f"{self.b_tex} {_mas(fi_tex)}" if self.b_tex else fi_tex
        return v

    def _quitado(self) -> str:
        """« − b», con el signo ya cambiado si b es un solo término."""
        t = self.b_tex
        if not t:
            return ""
        if " + " in t or " - " in t:
            return rf" - \left({t}\right)"
        return f" + {t[1:]}" if t.startswith("-") else f" - {t}"

    def _en_vueltas(self, bases: list[tuple[str, float]], periodo: Fraction, trace: Trace, cabeza: str, why: str) -> list[Familia]:
        """π·a·x + b = base + periodo·π·k: al dividir entre π, las soluciones son fracciones."""
        paso, out, textos = abs(periodo / self.a), [], []
        for t, v in bases:
            en_pi = _en_pi(v)
            if en_pi is not None and self.partes is not None and not self.partes[0]:
                q = (en_pi - self.partes[1]) / self.a
                sol = _q(q) if q else ""
            else:
                sol = rf"\frac{{{t}{self._quitado()}}}{{{'' if self.a == 1 else _q(self.a) + ' '}\pi}}" if self.a.denominator == 1 and self.a > 0 else rf"\frac{{{t}{self._quitado()}}}{{{_pi(self.a)}}}"
            textos.append(rf"{self.x} = {sol + ' + ' if sol else ''}{'k' if paso == 1 else _q(paso) + ' k'}")
            out.append(Familia((v - self.b) / (float(self.a) * math.pi), float(paso)))
        medio = r",\quad ".join(rf"{self.tex} = {'' if v == 0 else t + ' + '}{_pi(periodo)} k" for t, v in bases)
        trace.regla(REGLA + "angulos", f"Los ángulos que la cumplen, y se despeja {self.x}", latex=rf"{cabeza} \;\Rightarrow\; {medio} \;\Rightarrow\; " + r",\quad ".join(textos), why=why)
        return out

    def _con_arco(self, arco: E.Expr | None, v: float) -> E.Expr | None:
        """(v − b)/a con v = arco, −arco o π − arco."""
        if arco is None or self.partes is None:
            return None
        valor = mvexpr_evaluacion_especiales.valor_real(arco, {})
        k, giro = min(((s, g) for s in (1, -1) for g in (0, 1)), key=lambda t: abs(t[0] * valor + t[1] * math.pi - v))
        r, q = self.partes
        k = k / self.a
        parte = arco if k == 1 else E.Neg(arco) if k == -1 else E.Mul(E.Num(k), arco)
        resto = _expr(-r / self.a, (giro - q) / self.a)
        return parte if resto == E.Num(F(0)) else E.Add(parte, resto)

    def familias(self, bases: list[tuple[str, float]], periodo: Fraction, trace: Trace, cabeza: str, why: str = "", arco: E.Expr | None = None) -> list[Familia]:
        """u = base + periodo·π·k, y de ahí x."""
        if self.con_pi:
            return self._en_vueltas(bases, periodo, trace, cabeza, why)
        paso = periodo / self.a
        medio = r",\quad ".join(rf"{self.tex} = {'' if v == 0 else t + ' + '}{_pi(periodo)} k" for t, v in bases)
        out, textos = [], []
        for t, v in bases:
            en_pi = _en_pi(v)
            x = (v - self.b) / float(self.a)
            if en_pi is not None and self.partes is not None:
                r, q = self.partes
                sol = _suma_tex(_pi((en_pi - q) / self.a), _q(-r / self.a))
                exacta = _expr(-r / self.a, (en_pi - q) / self.a)
            else:
                arriba = t + self._quitado()
                sol = arriba if self.a == 1 else rf"\frac{{{arriba}}}{{{_q(self.a)}}}"
                exacta = self._con_arco(arco, v)
            textos.append(rf"{self.x} = {sol + ' + ' if sol else ''}{_pi(abs(paso))} k")
            out.append(Familia(x, float(abs(paso)) * math.pi, exacta, abs(paso)))
        ya = self.tex == self.x
        trace.regla(REGLA + "angulos", "Los ángulos que la cumplen" if ya else f"Los ángulos que la cumplen, y se despeja {self.x}",
                    latex=rf"{cabeza} \;\Rightarrow\; {medio}" + ("" if ya else r" \;\Rightarrow\; " + r",\quad ".join(textos)), why=why)
        return out


def _expr(r: Fraction, q: Fraction) -> E.Expr:
    """r + q·π."""
    pi = E.Const("pi") if q == 1 else E.Mul(E.Num(q), E.Const("pi"))
    return E.Num(r) if not q else pi if not r else E.Add(pi, E.Num(r))


def _arco_exacto(nombre: str, r: Raiz) -> E.Expr | None:
    """arcsen r, arccos r o arctg r, si r es una fracción."""
    q = F(r[1]).limit_denominator(1000)
    return E.Call({"sen": "asin", "cos": "acos", "tg": "atan"}[nombre], (E.Num(q),)) if r[0] == _q(q) else None


def _arco(nombre: str, r: Raiz) -> tuple[str, float]:
    v = getattr(math, {"sen": "asin", "cos": "acos", "tg": "atan"}[nombre])(r[1])
    q = _en_pi(v)
    return (_pi(q), float(q) * math.pi) if q is not None else (rf"{ARCO[nombre]}\left({r[0]}\right)", v)


def _despeja(nombre: str, r: Raiz, u: _Angulo, trace: Trace) -> list[Familia]:
    """sen u = r, cos u = r o tg u = r."""
    f = {"sen": SEN, "cos": COS, "tg": TAN}[nombre]
    w = u.tex if len(u.tex) == 1 or u.tex.startswith("\\left") else rf"\left({u.tex}\right)"
    cabeza = rf"{f} {w} {_signo(r)} {r[0]}"
    arco = _arco_exacto(nombre, r)
    if nombre == "tg":
        return u.familias([_arco("tg", r)], F(1), trace, cabeza, "la tangente se repite cada π", arco)
    if abs(r[1]) > 1 + 1e-12:
        trace.regla(REGLA + "imposible", f"No tiene solución: el {'seno' if nombre == 'sen' else 'coseno'} va de −1 a 1", latex=cabeza)
        return []
    r = (r[0], max(-1.0, min(1.0, r[1])))
    t, v = _arco(nombre, r)
    if abs(r[1]) < 1e-12:
        return u.familias([(t, v)], F(1), trace, cabeza, f"el {'seno' if nombre == 'sen' else 'coseno'} vale cero cada media vuelta")
    if abs(abs(r[1]) - 1) < 1e-12:
        return u.familias([(t, v)], F(2), trace, cabeza, "solo pasa una vez por vuelta")
    if nombre == "sen":
        q = _en_pi(v)
        otro = (_pi(1 - q), math.pi - v) if q is not None else (rf"\pi - {t}", math.pi - v)
        return u.familias([(t, v), otro], F(2), trace, cabeza, "dos ángulos suplementarios tienen el mismo seno", arco)
    return u.familias([(t, v), (t[1:] if t.startswith("-") else f"-{t}", -v)], F(2), trace, cabeza, "dos ángulos opuestos tienen el mismo coseno", arco)


def _en_una(m: Mono, cual: str) -> list[Fraction] | None:
    """El polinomio en sen u (o en cos u) usando sen² + cos² = 1, si se puede."""
    s = cual == "sen"
    out = [F(0)]
    for (i, j), k in m.items():
        queda, sobra = (i, j) if s else (j, i)
        if sobra % 2:
            return None
        trozo = [F(0)] * queda + [k]
        for _ in range(sobra // 2):
            trozo = [(trozo[n] if n < len(trozo) else F(0)) - (trozo[n - 2] if n >= 2 else F(0)) for n in range(len(trozo) + 2)]
        out = [(out[n] if n < len(out) else F(0)) + (trozo[n] if n < len(trozo) else F(0)) for n in range(max(len(out), len(trozo)))]
    return _corta(out)


def _de_una(nombre: str, c: list[Fraction], u: _Angulo, trace: Trace) -> list[Familia]:
    """Un polinomio en sen u, cos u o tg u igualado a cero."""
    f = {"sen": SEN, "cos": COS, "tg": TAN}[nombre]
    w = u.tex if len(u.tex) == 1 else rf"\left({u.tex}\right)"
    c = _enteros_y_cuenta(c)
    if len(c) == 1:
        if not c[0]:
            raise Fuera
        trace.regla(REGLA + "imposible", "No se cumple nunca", latex=rf"{_q(c[0])} \ne 0")
        return []
    if len(c) == 2:
        r = -c[0] / c[1]
        return _despeja(nombre, (_q(r), float(r)), u, trace)
    trace.regla(REGLA + "cambio", "Se cambia de incógnita", latex=rf"t = {f} {w} \;\Rightarrow\; {_poli(c, 't')} = 0", why="queda un polinomio en t")
    out: list[Familia] = []
    for r in _raices(c, "t", trace):
        out += _despeja(nombre, r, u, trace)
    return out


def _resuelve(m: Mono, u: _Angulo, trace: Trace) -> list[Familia]:
    w = u.tex if len(u.tex) == 1 else rf"\left({u.tex}\right)"
    if not m:
        raise Fuera
    en_sen, en_cos = _en_una(m, "sen"), _en_una(m, "cos")
    solo_sen, solo_cos = all(j == 0 for _i, j in m), all(i == 0 for i, _j in m)
    if solo_sen:
        return _de_una("sen", en_sen, u, trace)
    if solo_cos:
        return _de_una("cos", en_cos, u, trace)
    i0, j0 = min(i for i, _j in m), min(j for _i, j in m)
    if i0 or j0:
        resto = {(i - i0, j - j0): k for (i, j), k in m.items()}
        fuera = " ".join(f"{n}{'' if g == 1 else f'^{{{g}}}'} {w}" for n, g in ((SEN, i0), (COS, j0)) if g)
        if len(resto) == 1:
            trace.regla(REGLA + "producto", "Un producto es cero solo si lo es alguno de sus factores", latex=f"{fuera} = 0")
        else:
            trace.regla(REGLA + "comun", "Se saca factor común", latex=rf"{fuera} \cdot \left({_escrito(resto, w)}\right) = 0", why="un producto es cero solo si lo es alguno de sus factores: se resuelve cada uno")
        out = _despeja("sen", ("0", 0.0), u, trace) if i0 else []
        out += _despeja("cos", ("0", 0.0), u, trace) if j0 else []
        return out + (_resuelve(resto, u, trace) if len(resto) > 1 else [])
    if set(m) <= {(1, 0), (0, 1), (0, 0)}:
        a, b, d = m.get((1, 0), F(0)), m.get((0, 1), F(0)), m.get((0, 0), F(0))
        return _tangente([b, a], w, u, trace, 1) if not d else _una_onda(a, b, -d, w, u, trace)
    if en_sen is not None or en_cos is not None:
        nombre, c = ("sen", en_sen) if en_cos is None or en_sen is not None and len(en_sen) <= len(en_cos) else ("cos", en_cos)
        otro, este = (COS, SEN) if nombre == "sen" else (SEN, COS)
        trace.regla(REGLA + "pitagoras", f"Se deja todo en {'senos' if nombre == 'sen' else 'cosenos'}", latex=rf"{otro}^{{2}} {w} = 1 - {este}^{{2}} {w} \;\Rightarrow\; {_escrito({((n, 0) if nombre == 'sen' else (0, n)): v for n, v in enumerate(c) if v}, w)} = 0", why="sen² + cos² = 1")
        return _de_una(nombre, c, u, trace)
    grado = max(i + j for i, j in m)
    if all((grado - i - j) % 2 == 0 for i, j in m) and grado <= 4:                 # se completa con sen² + cos² = 1 y se divide por cosⁿ
        homog: Mono = {}
        uno: Mono = {(2, 0): F(1), (0, 2): F(1)}
        for k, v in m.items():
            trozo: Mono = {k: v}
            for _ in range((grado - sum(k)) // 2):
                trozo = _por(trozo, uno)
            homog = _mas_mono(homog, trozo)
        if min(i for i, _j in homog) or min(j for _i, j in homog):
            trace.regla(REGLA + "pitagoras", "Los números sueltos se multiplican por sen² + cos², que vale 1", latex=f"{_escrito(homog, w)} = 0")
            return _resuelve(homog, u, trace)
        if homog != m:
            trace.regla(REGLA + "pitagoras", "Los números sueltos se multiplican por sen² + cos², que vale 1", latex=f"{_escrito(homog, w)} = 0")
        return _tangente([homog.get((n, grado - n), F(0)) for n in range(grado + 1)], w, u, trace, grado)
    raise Fuera


def _tangente(c: list[Fraction], w: str, u: _Angulo, trace: Trace, grado: int) -> list[Familia]:
    trace.regla(REGLA + "divide", "Se divide todo entre el coseno" + ("" if grado == 1 else f" elevado a {grado}"), latex=rf"{TAN} {w} = \frac{{{SEN} {w}}}{{{COS} {w}}} \;\Rightarrow\; {_tan_poli(_enteros_y_cuenta(c), w)} = 0",
                why="se puede: si el coseno fuera cero, el seno también tendría que serlo, y no lo son nunca a la vez")
    return _de_una("tg", c, u, trace)


def _tan_poli(c: list[Fraction], w: str) -> str:
    out = ""
    for n in range(len(c) - 1, -1, -1):
        if c[n]:
            trozo = "" if not n else f"{TAN}{'' if n == 1 else f'^{{{n}}}'} {w}"
            out += _con(c[n], trozo, not out) if trozo else (f" {_mas(_q(c[n]))}" if out else _q(c[n]))
    return out


def _una_onda(a: Fraction, b: Fraction, d: Fraction, w: str, u: _Angulo, trace: Trace) -> list[Familia]:
    """a·sen u + b·cos u = d  →  R·sen(u + φ) = d."""
    f, k = _raiz(a * a + b * b)
    R = math.sqrt(a * a + b * b)
    R_tex = con_raiz(f, k)
    fi = math.atan2(b, a)
    q = _en_pi(fi)
    fi_tex = _pi(q) if q is not None else rf"\arctan\left({_q(b / a)}\right)" + ("" if a > 0 else r" + \pi" if b > 0 else r" - \pi")
    dentro = rf"{u.tex} {_mas(fi_tex)}"
    s_tex = con_raiz(d / f / k, k)                            # d/(f√k) = (d/(f·k))·√k
    trace.regla(REGLA + "onda", "Un seno y un coseno del mismo ángulo se juntan en uno solo",
                latex=rf"R = \sqrt{{{_cuadrado(a)} + {_cuadrado(b)}}} = {R_tex},\quad \varphi {'=' if q is not None else chr(92) + 'approx ' + _dec(fi) + ' ='} {fi_tex} \;\Rightarrow\; {'' if R_tex == '1' else R_tex + ' '}{SEN}\left({dentro}\right) = {_q(d)}",
                why=ONDA)
    return _despeja("sen", (s_tex, float(d) / R), u.sumado(fi, fi_tex), trace)


def _cuadrado(v: Fraction) -> str:
    return (rf"\left({_q(v)}\right)" if v < 0 or v.denominator != 1 else _q(v)) + "^{2}"


def _pasos(e: E.Expr, var: str, trace: Trace) -> list[Familia]:
    x = _letra(var)
    llamadas = _llamadas(e, var)
    nombres = {c.name for c in llamadas}
    if not llamadas or not nombres <= {"sin", "cos", "tan"}:
        raise Fuera
    argumentos = list(dict.fromkeys(c.args[0] for c in llamadas))
    angulos = [_angulo(a, var) for a in argumentos]
    entera = rf"{mvexpr_presentacion.latex(e.left)} = {mvexpr_presentacion.latex(e.right)}" if isinstance(e, E.Sub) else f"{mvexpr_presentacion.latex(e)} = 0"
    if nombres == {"tan"}:
        if len(argumentos) != 1:
            raise Fuera
        u = _Angulo(*angulos[0], mvexpr_presentacion.latex(argumentos[0]), x, _con_pi(argumentos[0], var))
        trace.metodo(REGLA + "forma", "Solo aparece la tangente de un ángulo", latex=entera, why="se despeja y se buscan los ángulos")
        m = _mono_de(e, var, lambda _c: {(1, 0): F(1)})
        return _de_una("tg", _corta([m.get((n, 0), F(0)) for n in range(max((i for i, _j in m), default=0) + 1)]), u, trace)
    if len(argumentos) == 1:
        u = _Angulo(*angulos[0], mvexpr_presentacion.latex(argumentos[0]), x, _con_pi(argumentos[0], var))
        m = _mono_de(e, var, lambda c: _lee(c, 1))
        trace.metodo(REGLA + "forma", "Todos los ángulos son iguales" if len(llamadas) > 1 else "Solo aparece un ángulo", latex=entera, why="se trata como una ecuación en ese seno o ese coseno")
        return _resuelve(m, u, trace)
    if any(b is not None for _a, b in angulos) or any(_con_pi(a, var) for a in argumentos):
        raise Fuera
    g = F(0)
    for a, _b in angulos:
        g = F(math.gcd(g.numerator * a.denominator, a.numerator * g.denominator), g.denominator * a.denominator) if g else abs(a)
    veces = {arg: a / g for arg, (a, _b) in zip(argumentos, angulos, strict=True)}
    if any(abs(v) > MAYOR_VEZ for v in veces.values()):
        raise Fuera
    w = _poli([F(0), g], x)
    dentro = w if len(w) == 1 else rf"\left({w}\right)"
    trace.metodo(REGLA + "forma", "Hay ángulos distintos: se escriben con uno solo", latex=entera, why="con las fórmulas del ángulo doble (y las que salen de repetirlas) todo queda en senos y cosenos del mismo ángulo")
    m = _mono_de(e, var, lambda c: _lee(c, int(veces[c.args[0]])))
    usadas = {(c.name, int(veces[c.args[0]])) for c in llamadas if abs(veces[c.args[0]]) != 1}
    formulas = [rf"{SEN if n == 'sin' else COS}\left({_poli([F(0), g * k], x)}\right) = {_escrito(_multiple(n, k), dentro)}" for n, k in sorted(usadas)]
    if formulas:
        trace.regla(REGLA + "multiple", "Las fórmulas de los ángulos múltiples", latex=r",\qquad ".join(formulas))
    trace.regla(REGLA + "junta", "Se sustituye y se pasa todo a un lado", latex=f"{_escrito(m, dentro)} = 0")
    return _resuelve(m, _Angulo(g, None, w, x), trace)


NOTABLES = {F(0): "0", F(1, 6): r"\frac{1}{2}", F(1, 4): r"\frac{\sqrt{2}}{2}", F(1, 3): r"\frac{\sqrt{3}}{2}", F(1, 2): "1"}


def _onda_con_raices(e: E.Expr, var: str, trace: Trace) -> list[Familia]:
    """√3·sen u + cos u = 1: los coeficientes llevan raíces, pero R y los ángulos son de los conocidos."""
    llamadas = _llamadas(e, var)
    if {c.name for c in llamadas} != {"sin", "cos"} or len({c.args[0] for c in llamadas}) != 1:
        raise Fuera
    s, c = E.Sym("s"), E.Sym("c")

    def cambia(n):
        if isinstance(n, E.Call) and n in llamadas:
            return s if n.name == "sin" else c
        if isinstance(n, E.Neg):
            return E.Neg(cambia(n.arg))
        if isinstance(n, (E.Add, E.Sub, E.Mul, E.Div)):
            return type(n)(cambia(n.left), cambia(n.right))
        if var in mvexpr_walk.variables(n):
            raise Fuera
        return n
    g = cambia(e)

    def en(u: float, v: float) -> float:
        y = mvexpr_evaluacion_especiales.valor_real(g, {"s": u, "c": v})
        if y is None:
            raise Fuera
        return y
    k = en(0.0, 0.0)
    a, b = en(1.0, 0.0) - k, en(0.0, 1.0) - k
    if any(abs(en(u, v) - (a * u + b * v + k)) > 1e-9 for u, v in ((2.0, 3.0), (-1.5, 0.7), (0.3, -4.0))):
        raise Fuera                                          # no es a·sen u + b·cos u = d
    R2 = F(a * a + b * b).limit_denominator(1000)
    f, n = _raiz(R2)
    fi, R = _en_pi(math.atan2(b, a)), math.sqrt(R2)
    if fi is None or abs(float(R2) - a * a - b * b) > 1e-12 * max(1.0, float(R2)):
        raise Fuera
    seno = -k / R
    angulo = _en_pi(math.asin(seno)) if abs(seno) <= 1 else None
    if angulo is None or abs(angulo) not in NOTABLES:
        raise Fuera
    arg = llamadas[0].args[0]
    u = _Angulo(*_angulo(arg, var), mvexpr_presentacion.latex(arg), _letra(var), _con_pi(arg, var))
    trace.metodo(REGLA + "forma", "Todos los ángulos son iguales", latex=rf"{mvexpr_presentacion.latex(e.left)} = {mvexpr_presentacion.latex(e.right)}" if isinstance(e, E.Sub) else f"{mvexpr_presentacion.latex(e)} = 0", why="se trata como una ecuación en ese seno o ese coseno")
    v = u.sumado(float(fi) * math.pi, _pi(fi))
    s_tex = ("-" if angulo < 0 else "") + NOTABLES[abs(angulo)]
    trace.regla(REGLA + "onda", "Un seno y un coseno del mismo ángulo se juntan en uno solo", latex=rf"R = {con_raiz(f, n)},\quad \varphi = {_pi(fi)} \;\Rightarrow\; {SEN}\left({v.tex}\right) = {s_tex}", why=ONDA)
    return _despeja("sen", (s_tex, seno), v, trace)


UNO, CERO = E.Num(F(1)), E.Num(F(0))
VUELTAS = 12


def _limpio(e: E.Expr) -> E.Expr:
    from academic_core.domain.circuits.mathlab import ecuacion_general as EG

    return EG._limpio(e)


def _veces(a: E.Expr, b: E.Expr) -> E.Expr:
    """a·b sin unos ni ceros a la vista, el número delante y sen·sen como cuadrado."""
    if a == UNO or b == CERO:
        return b
    if b == UNO or a == CERO:
        return a
    if a == b:
        return E.Pow(a, E.Num(F(2)))
    return E.Mul(b, a) if isinstance(b, E.Num) else E.Mul(a, b)


def _producto(factores: dict[E.Expr, int]) -> E.Expr:
    out: E.Expr = UNO
    for g, n in factores.items():
        out = _veces(out, g if n == 1 else E.Pow(g, E.Num(F(n))))
    return out


def _cociente(e: E.Expr, var: str, agujeros: list[E.Expr]) -> tuple[E.Expr, dict[E.Expr, int]]:
    """e = N/D, con D en factores (factor → veces) y la tangente, secante… en senos y cosenos.

    ``agujeros`` se lleva lo que tampoco puede ser 0 y desaparece al dar la vuelta: 1/tg x = cos x/sen x, pero donde cos x = 0 no hay tangente."""
    if var not in mvexpr_walk.variables(e):
        return e, {}
    if isinstance(e, E.Call):
        if len(e.args) != 1 or e.name not in ("sin", "cos", "tan", "cot", "sec", "csc"):
            raise Fuera
        seno, coseno = E.Call("sin", e.args), E.Call("cos", e.args)
        return {"tan": (seno, {coseno: 1}), "cot": (coseno, {seno: 1}), "sec": (UNO, {coseno: 1}), "csc": (UNO, {seno: 1})}.get(e.name, (e, {}))
    if isinstance(e, E.Neg):
        n, d = _cociente(e.arg, var, agujeros)
        return E.Neg(n), d
    if isinstance(e, (E.Add, E.Sub)):
        (n, d), (m, q) = _cociente(e.left, var, agujeros), _cociente(e.right, var, agujeros)
        comun = {g: max(d.get(g, 0), q.get(g, 0)) for g in [*d, *q]}
        n, m = (_veces(_producto({g: k - t.get(g, 0) for g, k in comun.items() if k > t.get(g, 0)}), p) for p, t in ((n, d), (m, q)))
        return type(e)(n, m), comun
    if isinstance(e, E.Mul):
        (n, d), (m, q) = _cociente(e.left, var, agujeros), _cociente(e.right, var, agujeros)
        return _veces(n, m), {g: d.get(g, 0) + q.get(g, 0) for g in [*d, *q]}
    if isinstance(e, E.Div):
        (n, d), (m, q) = _cociente(e.left, var, agujeros), _cociente(e.right, var, agujeros)
        if var not in mvexpr_walk.variables(m):
            return E.Div(n, m) if m != UNO else n, d
        agujeros += q
        return _veces(_producto(q), n), {**d, m: d.get(m, 0) + 1}
    if isinstance(e, E.Pow):
        k = mvexpr_valor_exacto.exact_integer(e.exponent)
        n, d = _cociente(e.base, var, agujeros)
        if k is None or not 1 <= abs(k) <= 6:
            raise Fuera
        if k < 0:
            agujeros += d
            n, d = _producto(d), {n: 1}
        return (UNO if n == UNO else E.Pow(n, E.Num(F(abs(k)))) if abs(k) > 1 else n), {g: v * abs(k) for g, v in d.items()}
    raise Fuera


def _con_divisor(e: E.Expr, var: str, trace: Trace) -> list[Familia]:
    """1/cos x = 2, tg x = sen x: se multiplica por lo que divide, y al final se quita donde vale 0."""
    agujeros: list[E.Expr] = []
    n, d = _cociente(e, var, agujeros)
    nulos = list(dict.fromkeys([*d, *agujeros]))
    if not nulos:
        raise Fuera
    if isinstance(n, E.Sub) and n.right == CERO:
        n = n.left
    antes = rf"{mvexpr_presentacion.latex(e.left)} = {mvexpr_presentacion.latex(e.right)}" if isinstance(e, E.Sub) else f"{mvexpr_presentacion.latex(e)} = 0"
    despues = rf"{mvexpr_presentacion.latex(n.left)} = {mvexpr_presentacion.latex(n.right)}" if isinstance(n, E.Sub) else f"{mvexpr_presentacion.latex(n)} = 0"
    trace.metodo(REGLA + "divisor", "Se multiplica por lo que divide, que no puede ser 0", latex=rf"{antes} \;\Rightarrow\; {despues}, \quad " + r",\ ".join(rf"{mvexpr_presentacion.latex(g)} \neq 0" for g in nulos),
                 why="tg = sen/cos, cotg = cos/sen, sec = 1/cos y cosec = 1/sen" if any(c.name not in ("sin", "cos") for c in _llamadas(e, var)) else "así desaparecen los denominadores")
    out: list[Familia] = []
    quitadas = 0
    for f in _pasos(n, var, trace):
        nulo = []
        for k in range(5 * VUELTAS):
            v = [mvexpr_evaluacion_especiales.valor_real(g, {var: f.base + k * f.paso}) for g in nulos]
            if None in v or any(1e-9 < abs(y) < 1e-6 for y in v):
                raise Fuera
            nulo.append(any(abs(y) <= 1e-9 for y in v))
        if not any(nulo):
            out.append(f)
            continue
        quitadas += 1
        p = next((p for p in range(1, VUELTAS + 1) if all(nulo[k] == nulo[k % p] for k in range(len(nulo)))), None)
        if p is None:
            raise Fuera
        for k in (k for k in range(p) if not nulo[k]):
            exacta = None if f.exacta is None else _limpio(E.Add(f.exacta, E.Mul(E.Num(k * f.paso_pi), E.Const("pi"))))
            out.append(Familia(f.base + k * f.paso, p * f.paso, exacta, p * f.paso_pi))
    if quitadas:
        def dice(f: Familia) -> str:
            base, paso = _en_pi(f.base), _en_pi(f.paso)
            if base is None or paso is None:
                raise Fuera
            return f"{_letra(var)} = {_pi(base) + ' + ' if base else ''}{_pi(paso)} k"
        trace.regla(REGLA + "agujeros", "Se quitan los valores que anulan lo que divide", latex=r"\text{Quedan } " + r",\quad ".join(map(dice, out)) if out else r"\text{No queda ninguno}", why="ahí la ecuación no existe")
    return out


def _lee(c: E.Call, n: int) -> Mono:
    if c.name == "tan":
        raise Fuera
    return _multiple(c.name, n) if abs(n) != 1 else {(1, 0) if c.name == "sin" else (0, 1): F(1 if n > 0 or c.name == "cos" else -1)}


def pasos(expresion: E.Expr, var: str, trace: Trace) -> list[Familia] | None:
    """Añade los pasos a ``trace`` y devuelve las familias (base, periodo) a las que llega, o ``None`` si no es de estas formas."""
    for camino in (_pasos, _onda_con_raices, _con_divisor):
        parte = Trace(trace.level)
        try:
            out = camino(expresion, var, parte)
        except (Fuera, ArithmeticError, ValueError, UnsupportedError, ValidationError):
            continue
        trace.extend(parte)
        return out
    return None


def puntos(familias, hasta: float = 10.0) -> list[float]:
    """Los valores de las familias entre −hasta y hasta, sin repetir: para comparar dos maneras de escribir lo mismo."""
    pares = [(f[0], f[1]) for f in familias]
    todos = sorted(b + p * k for b, p in pares for k in range(math.ceil((-hasta - b) / p), math.floor((hasta - b) / p) + 1)) if all(p for _b, p in pares) else []
    return [v for i, v in enumerate(todos) if not i or v - todos[i - 1] > 1e-7]


__all__ = ["pasos", "puntos"]
