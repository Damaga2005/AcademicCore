# SPDX-License-Identifier: MIT
"""Los z que cumplen una condición con módulos, partes real e imaginaria, conjugados o un argumento: ``|z−1| = 2|z+1|``, ``|z−1|+|z+1| = 4``, ``arg(z−i) = π/4``…

Se pone z = x + iy y cada módulo queda como la raíz de un polinomio, √N(x, y). Se eleva al cuadrado una vez (un módulo, o dos sin nada más) o dos (dos
módulos y algo más) hasta que no quedan raíces. Elevar al cuadrado no pierde puntos pero puede añadir otros, así que se buscan puntos de la curva que sale
y se ponen en la condición de partida, con números complejos: si no la cumplen todos, se dice qué parte vale.

Lo que no se sabe dejar así (tres módulos, un cociente entre z, una parte de una curva sin nombre) se rechaza.
"""

from __future__ import annotations

import cmath
import math
import re
from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.domain.circuits.mathlab import conicas_elementos as CE
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import polinomios_multivariables as PM
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError, UnsupportedError, ValidationError

_0, _1 = Fraction(0), Fraction(1)
Poli = dict[tuple[int, int], Fraction]
_FICHA = re.compile(r"\s*(?:(?P<num>\d+(?:[.,]\d+)?)|(?P<fun>Re|Im|re|im|conj|abs|sqrt|√)(?=\s*[(\d])|(?P<sym>[zi])|(?P<op>[-+*/^()|]))")


def _no(m: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {m}")


def _mal(m: str) -> ValidationError:
    return ValidationError(f"BAD_INPUT: {m}")


def _suma(p: Poli, q: Poli, k: Fraction = _1) -> Poli:
    r = dict(p)
    for m, c in q.items():
        r[m] = r.get(m, _0) + k * c
    return {m: c for m, c in r.items() if c}


def _prod(p: Poli, q: Poli) -> Poli:
    r: Poli = {}
    for (a, b), c in p.items():
        for (d, e), f in q.items():
            r[a + d, b + e] = r.get((a + d, b + e), _0) + c * f
    if any(sum(m) > 8 for m in r):
        raise _no("la condición tiene un grado demasiado alto")
    return {m: c for m, c in r.items() if c}


def _cte(p: Poli) -> Fraction | None:
    return p.get((0, 0), _0) if set(p) <= {(0, 0)} else None


@dataclass
class _Valor:
    """u + iv, más una suma de k·√N."""

    u: Poli = field(default_factory=dict)
    v: Poli = field(default_factory=dict)
    raices: dict[frozenset, Fraction] = field(default_factory=dict)

    def mas(self, o: _Valor, k: Fraction = _1) -> _Valor:
        r = dict(self.raices)
        for n, c in o.raices.items():
            r[n] = r.get(n, _0) + k * c
        return _Valor(_suma(self.u, o.u, k), _suma(self.v, o.v, k), {n: c for n, c in r.items() if c})

    def por(self, o: _Valor) -> _Valor:
        a, b = (self, o) if self.raices else (o, self)
        if a.raices and b.raices:
            if a.u or a.v or b.u or b.v or len(a.raices) != 1 or set(a.raices) != set(b.raices):
                raise _no("un producto de dos módulos distintos no se sabe tratar aquí")
            (n, c), d = next(iter(a.raices.items())), next(iter(b.raices.values()))
            return _Valor({m: c * d * x for m, x in dict(n).items()})
        k = _cte(b.u) if not b.v else None
        if a.raices and k is None:
            raise _no("un módulo multiplicado por algo que lleva z no se sabe tratar aquí")
        return _Valor(_suma(_prod(a.u, b.u), _prod(a.v, b.v), -_1), _suma(_prod(a.u, b.v), _prod(a.v, b.u)), {n: c * k for n, c in a.raices.items() if k})


def _raiz_de(n: Poli) -> _Valor:
    c = _cte(n)
    if c is not None:
        if c < 0:
            raise _mal("la raíz de un número negativo")
        p, q = math.isqrt(c.numerator), math.isqrt(c.denominator)
        if p * p == c.numerator and q * q == c.denominator:
            return _Valor({(0, 0): Fraction(p, q)} if p else {})
    return _Valor(raices={frozenset(n.items()): _1})


def _modulo(w: _Valor) -> _Valor:
    if w.raices:
        raise _no("un módulo dentro de otro no se sabe tratar aquí")
    return _raiz_de(_suma(_prod(w.u, w.u), _prod(w.v, w.v)))


def _fichas(t: str) -> list[tuple[str, str]]:
    fuera, i, t = [], 0, t.strip()
    while i < len(t):
        m = _FICHA.match(t, i)
        if m is None:
            raise _mal(f"no se entiende «{t[i:i + 12]}» en una condición sobre z")
        fuera.append((m.lastgroup or "", m[m.lastgroup or 0]))
        i = m.end()
    return fuera


class _Lector:
    def __init__(self, texto: str) -> None:
        self.f, self.i, self.dentro = _fichas(texto), 0, 0

    def mira(self) -> tuple[str, str]:
        return self.f[self.i] if self.i < len(self.f) else ("", "")

    def pide(self, op: str) -> None:
        if self.mira()[1] != op:
            raise _mal(f"falta «{op}» en la condición")
        self.i += 1

    def todo(self) -> _Valor:
        v = self.suma()
        if self.i != len(self.f):
            raise _mal(f"sobra «{self.mira()[1]}» en la condición")
        return v

    def suma(self) -> _Valor:
        v, signo = _Valor(), _1
        if self.mira()[1] in ("+", "-"):
            signo = -_1 if self.mira()[1] == "-" else _1
            self.i += 1
        v = v.mas(self.producto(), signo)
        while self.mira()[1] in ("+", "-"):
            signo = -_1 if self.mira()[1] == "-" else _1
            self.i += 1
            v = v.mas(self.producto(), signo)
        return v

    def producto(self) -> _Valor:
        v = self.potencia()
        while True:
            que, t = self.mira()
            if t == "*":
                self.i += 1
                v = v.por(self.potencia())
            elif t == "/":
                self.i += 1
                d = self.potencia()
                k = _cte(d.u)
                if d.raices or d.v or not k:
                    raise _no("solo se divide entre un número real; quita antes los denominadores")
                v = v.por(_Valor({(0, 0): 1 / k}))
            elif que in ("num", "fun", "sym") or t == "(" or t == "|" and not self.dentro:
                v = v.por(self.potencia())
            else:
                return v

    def potencia(self) -> _Valor:
        v = self.pieza()
        if self.mira()[1] == "^":
            self.i += 1
            que, t = self.mira()
            if que != "num" or t not in ("1", "2", "3", "4"):
                raise _no("solo potencias de exponente 1 a 4")
            self.i += 1
            base = v
            for _ in range(int(t) - 1):
                v = v.por(base)
        return v

    def pieza(self) -> _Valor:
        que, t = self.mira()
        self.i += 1
        if que == "num":
            return _Valor({(0, 0): Fraction(t.replace(",", "."))} if float(t.replace(",", ".")) else {})
        if t == "z":
            return _Valor({(1, 0): _1}, {(0, 1): _1})
        if t == "i":
            return _Valor({}, {(0, 0): _1})
        if t == "|":
            antes, self.dentro = self.dentro, 1
            v = self.suma()
            self.pide("|")
            self.dentro = antes
            return _modulo(v)
        if t == "(" or que == "fun":
            if t == "√" and self.mira()[0] == "num":
                return _raiz_de(self.pieza().u)
            if que == "fun":
                self.pide("(")
            antes, self.dentro = self.dentro, 0
            v = self.suma()
            self.pide(")")
            self.dentro = antes
            if que != "fun":
                return v
            if t == "abs":
                return _modulo(v)
            if t in ("sqrt", "√"):
                if v.raices or v.v or _cte(v.u) is None:
                    raise _no("solo raíces de números")
                return _raiz_de(v.u)
            if v.raices:
                v = _Valor(v.u, v.v, v.raices) if t.lower() != "im" else _Valor(v.u, v.v)
            return {"re": lambda: _Valor(v.u, {}, v.raices), "im": lambda: _Valor(v.v), "conj": lambda: _Valor(v.u, {m: -c for m, c in v.v.items()}, v.raices)}[t.lower()]()
        raise _mal("la condición no se entiende")


def _prepara(t: str) -> str:
    t = re.sub(r"z\s*[̄̅]|z̄|z\*(?=\s*(?:$|[=<>)|+-]))", "conj(z)", t)
    for a, b in {"−": "-", "·": "*", "²": "^2", "³": "^3", "**": "^", "≤": "<=", "≥": ">=", "π": "pi"}.items():
        t = t.replace(a, b)
    return t


def _expr(p: Poli) -> mx.Expr:
    return PM.to_expr({tuple((n, e) for n, e in (("x", a), ("y", b)) if e): c for (a, b), c in p.items()})


def _vale(p: Poli, x: float, y: float) -> float:
    return sum(float(c) * x ** a * y ** b for (a, b), c in p.items())


def _primitivo(p: Poli) -> tuple[Poli, Fraction]:
    """Sin denominadores ni factor común, y por qué se ha dividido (positivo)."""
    d = math.lcm(*(c.denominator for c in p.values()))
    g = math.gcd(*(int(c * d) for c in p.values()))
    return {m: c * d / g for m, c in p.items()}, Fraction(g, d)


def _diferencia(v: _Valor, x: float, y: float) -> float:
    """izquierda − derecha en un punto, con cada módulo como raíz."""
    return _vale(v.u, x, y) + sum(float(c) * math.sqrt(max(_vale(dict(n), x, y), 0.0)) for n, c in v.raices.items())


def _puntos(q: Poli) -> list[tuple[float, float]]:
    """Puntos de Q = 0 por cambios de signo a lo largo de rectas horizontales y verticales, a varias escalas."""
    fuera: list[tuple[float, float]] = []
    for radio in (2.137, 9.71, 47.3, 311.0):
        malla = [radio * (2 * i / 37 - 1) + 0.0123 for i in range(38)]
        for t in malla:
            for plano in (lambda s, t=t: (t, s), lambda s, t=t: (s, t)):
                vals = [_vale(q, *plano(s)) for s in malla]
                for a, b, fa, fb in zip(malla, malla[1:], vals, vals[1:], strict=False):
                    if fa * fb < 0:
                        for _ in range(80):
                            m = (a + b) / 2
                            fm = _vale(q, *plano(m))
                            if fa * fm <= 0:
                                b = m
                            else:
                                a, fa = m, fm
                        fuera.append(plano((a + b) / 2))
        if len(fuera) > 60:
            break
    return fuera


def _cumple(v: _Valor, x: float, y: float) -> bool:
    talla = sum(abs(float(c)) * abs(x) ** a * abs(y) ** b for (a, b), c in v.u.items()) + sum(abs(float(c)) * math.sqrt(abs(_vale(dict(n), x, y))) for n, c in v.raices.items())
    return abs(_diferencia(v, x, y)) < 1e-6 * max(1.0, talla)


def _sin_raices(v: _Valor, trace: Trace) -> Poli:
    """La ecuación en x e y, sin raíces (sus soluciones incluyen todas las de partida)."""
    ra = list(v.raices.items())
    if not ra:
        return v.u
    if len(ra) == 1:
        n, c = ra[0]
        trace.regla("lugar.cuadrado", "Se deja el módulo solo y se eleva al cuadrado: |a + bi|² = a² + b²")
        return _suma({m: c * c * k for m, k in dict(n).items()}, _prod(v.u, v.u), -_1)
    if len(ra) > 2:
        raise _no("con tres módulos o más no se sabe quitar las raíces aquí")
    (n1, c1), (n2, c2) = ra
    a, b = ({m: c * c * k for m, k in dict(n).items()} for n, c in ra)
    if not v.u:
        if c1 * c2 > 0:
            raise _no("una suma de módulos solo es cero si lo son los dos; resuelve cada uno por separado")
        trace.regla("lugar.cuadrado", "Un módulo a cada lado y se eleva al cuadrado: |a + bi|² = a² + b²")
        return _suma(a, b, -_1)
    trace.regla("lugar.dos_cuadrados", "Un módulo a cada lado con lo demás, se eleva al cuadrado, se deja sola la raíz que queda y se vuelve a elevar")
    p2 = _prod(v.u, v.u)
    resto = _suma(_suma(a, p2, -_1), b, -_1)
    return _suma(_prod(resto, resto), _prod(p2, b), Fraction(-4))


def _recta(q: Poli) -> str:
    a, b, c = (q.get(m, _0) for m in ((1, 0), (0, 1), (0, 0)))
    if not b:
        return f"x = {-c / a}"
    if not a:
        return f"y = {-c / b}"
    return f"{mx.pretty(_expr({m: k for m, k in q.items() if m != (0, 0)}))} = {-c}"


def _trozo_de_recta(v: _Valor, q: Poli) -> tuple[str, list[tuple[float, float]]]:
    """Qué parte de la recta q = 0 cumple la condición. Los cambios solo pueden estar donde se anula un módulo o lo que va fuera de ellos."""
    a, b, c = (q.get(m, _0) for m in ((1, 0), (0, 1), (0, 0)))
    n = a * a + b * b
    p0, d = (-a * c / n, -b * c / n), (b, -a) if b > 0 or not b and a < 0 else (-b, a)
    en = [_suma(_suma({}, {(0, 0): p0[k]}), {(1, 0): d[k]}) for k in (0, 1)]

    def sobre(p: Poli) -> list[Fraction]:
        r: Poli = {}
        for (i, j), k in p.items():
            t: Poli = {(0, 0): k}
            for e in [en[0]] * i + [en[1]] * j:
                t = _prod(t, e)
            r = _suma(r, t)
        return [r.get((i, 0), _0) for i in range(max((m[0] for m in r), default=0) + 1)]

    cortes: set[Fraction] = set()
    lista = [sobre(dict(x)) for x in v.raices] + ([sobre(v.u)] if v.u else [])
    for k in lista:
        while k and not k[-1]:
            k.pop()
        if len(k) == 2:
            cortes.add(-k[0] / k[1])
        elif len(k) == 3:
            disc = k[1] ** 2 - 4 * k[0] * k[2]
            if disc < 0:
                continue
            r, s = math.isqrt(disc.numerator), math.isqrt(disc.denominator)
            if r * r != disc.numerator or s * s != disc.denominator:
                raise _no("los extremos de esa parte de la recta no son racionales")
            cortes |= {(-k[1] + e * Fraction(r, s)) / (2 * k[2]) for e in (1, -1)}
        elif len(k) > 3:
            raise _no("no se sabe qué parte de la recta cumple la condición")
    t = sorted(cortes)
    pt = lambda s: (p0[0] + s * d[0], p0[1] + s * d[1])                                          # noqa: E731
    cumple = lambda s: _cumple(v, *map(float, pt(s)))                                            # noqa: E731
    escrito = lambda s: "({}, {})".format(*pt(s))                                                # noqa: E731
    if not t:
        return ("toda" if cumple(_0) and cumple(Fraction(17, 3)) else ""), [tuple(map(float, pt(Fraction(s)))) for s in (-9, 9)]
    huecos = [(None, t[0]), *zip(t, t[1:], strict=False), (t[-1], None)]
    si = [cumple((x if x is not None else y - 3) if y is None else (y - 3 if x is None else (x + y) / 2)) if y is not None else cumple(x + 3) for x, y in huecos]
    dentro = [h for h, ok in zip(huecos, si, strict=True) if ok]
    if len(dentro) == len(huecos) and all(cumple(x) for x in t):
        return "toda", [tuple(map(float, pt(s))) for s in (t[0] - 9, t[-1] + 9)]
    if len(dentro) != 1:
        if not dentro and (sueltos := [x for x in t if cumple(x)]):
            return "puntos " + ", ".join(escrito(x) for x in sueltos), []
        raise _no("la condición solo se cumple en varios trozos de la recta")
    x, y = dentro[0]
    if x is None or y is None:
        fin = y if x is None else x
        lado = pt(fin + (-1 if x is None else 1))
        return f"semirrecta desde {escrito(fin)} que pasa por ({lado[0]}, {lado[1]})", [tuple(map(float, pt(s))) for s in (fin, fin + (-9 if x is None else 9))]
    return f"segmento entre {escrito(x)} y {escrito(y)}", [tuple(map(float, pt(s))) for s in (x, y)]


def _grafica(texto: str, nombre: str, ramas: list, zona: bool = False) -> C.Graph | None:
    series = tuple(C.Serie(nombre, tuple(xs), tuple(ys)) for xs, ys in ramas if len(xs) > 1)
    return C.Graph(series, "Re(z)", "Im(z)", f"los puntos del plano complejo con {texto}", zonas=(C.Serie("Región", series[0].xs, series[0].ys),) if zona and series else ()) if series else None


def _escribe(q: Poli) -> str:
    izq = {m: c for m, c in q.items() if m != (0, 0)}
    return f"{mx.pretty(_expr(izq))}", -q.get((0, 0), _0)          # type: ignore[return-value]


@dataclass
class Lugar:
    filas: dict[str, str]
    grafica: C.Graph | None
    puntos: int                     # cuántos puntos se han puesto en la condición de partida
    seguro: bool = True             # no, si «ningún punto» sale solo de probar puntos


def _argumento(izq: str, der: str, trace: Trace) -> Lugar | None:
    m = re.fullmatch(r"\s*arg(?:umento)?\s*\((.+)\)\s*", izq)
    if m is None:
        return None
    from academic_core.domain.circuits.mathlab.valores_exactos import en_corto

    w = _Lector(m[1]).todo()
    a = w.u.get((1, 0), _0)
    if w.raices or a <= 0 or set(w.u) - {(1, 0), (0, 0)} or set(w.v) - {(0, 1), (0, 0)} or w.v.get((0, 1), _0) != a:
        raise _no("el argumento se sabe tratar de z − z₀, no de otras expresiones")
    x0, y0 = -w.u.get((0, 0), _0) / a, -w.v.get((0, 0), _0) / a
    angulo = mx.parse(der)
    t = mx.valor_real(angulo, {})
    if t is None or not -math.pi - 1e-12 < t <= math.pi + 1e-12:
        raise _mal("el argumento va de −π (sin incluir) a π")
    trace.regla("lugar.argumento", f"arg(z − z₀) = θ son los z que se ven desde z₀ = ({x0}, {y0}) con ese ángulo: una semirrecta sin su origen")
    if abs(math.cos(t)) < 1e-12:
        ec = f"x = {x0}, con y {'>' if math.sin(t) > 0 else '<'} {y0}"
    else:
        m_ = en_corto(mx.Call("tan", (angulo,)))
        recta = mx.Add(mx.Mul(m_, mx.Sub(mx.Sym("x"), mx.Num(x0))) if x0 else mx.Mul(m_, mx.Sym("x")), mx.Num(y0))
        if m_ == mx.ZERO:
            recta = mx.Num(y0)
        elif not y0:
            recta = recta.left                                      # type: ignore[attr-defined]
        if isinstance(m_, mx.Num) and isinstance(recta, mx.Expr) and m_ != mx.ZERO:
            recta = _expr({k: c for k, c in {(1, 0): m_.value, (0, 0): y0 - m_.value * x0}.items() if c})
        ec = f"y = {mx.pretty(recta)}, con x {'>' if math.cos(t) > 0 else '<'} {x0}"
    f0 = (float(x0), float(y0))
    for r in (0.5, 3.0, 40.0):
        p = complex(*f0) + cmath.rect(r, t)
        x, y = p.real, p.imag
        if abs(math.remainder(cmath.phase(complex(_vale(w.u, x, y), _vale(w.v, x, y))) - t, 2 * math.pi)) > 1e-9:
            raise _no("la comprobación de la semirrecta no cuadra")
    return Lugar({"Lugar": f"una semirrecta que sale de ({x0}, {y0}), sin ese punto", "Ecuación": ec}, _grafica(f"{izq} = {der}", "Semirrecta", [([f0[0], f0[0] + 6 * math.cos(t)], [f0[1], f0[1] + 6 * math.sin(t)])]), 3)


def _corona(texto: str, a: str, op1: str, w: str, op2: str, b: str, trace: Trace) -> Lugar:
    """a < |z − z₀| < b: las dos condiciones a la vez."""
    if op1[0] != op2[0]:
        raise _mal("las dos desigualdades tienen que ir en el mismo sentido")
    if op1[0] == ">":
        a, op1, op2, b = b, op2.replace(">", "<"), op1.replace(">", "<"), a
    fuera, dentro = resuelve(f"{w} {op1.replace('<', '>')} {a}", trace), resuelve(f"{w} {op2} {b}", trace)
    if [d.filas["Lugar"].split(",")[0] for d in (fuera, dentro)] == ["el exterior de una circunferencia", "el interior de una circunferencia"]:
        r, s = (float(d.filas["Radio"].split("≈")[-1].replace("√", "")) if "≈" in d.filas["Radio"] else float(Fraction(d.filas["Radio"])) for d in (fuera, dentro))
        if r >= s:
            return Lugar({"Lugar": "ningún punto"}, None, 0)
        nombre = "una corona circular"
        filas = {"Lugar": nombre, "Centro": dentro.filas["Centro"], "Radios": f"{fuera.filas['Radio']} y {dentro.filas['Radio']}"}
    elif all(d.filas["Lugar"].startswith("un semiplano") for d in (fuera, dentro)):
        nombre, filas = "una franja entre dos rectas paralelas", {"Lugar": "una franja entre dos rectas paralelas"}
    else:
        raise _no("esa doble desigualdad no se sabe describir aquí")
    filas |= {"Condición": f"{fuera.filas['Condición']} y a la vez {dentro.filas['Condición']}"}
    series = [s for d in (fuera, dentro) if d.grafica for s in d.grafica.series]
    return Lugar(filas, C.Graph(tuple(series), "Re(z)", "Im(z)", f"los bordes de {nombre}: {texto}"), fuera.puntos + dentro.puntos)


def resuelve(texto: str, trace: Trace) -> Lugar:
    t = _prepara(texto)
    if (m := re.fullmatch(r"([^<>=]+)([<>]=?)([^<>=]+)([<>]=?)([^<>=]+)", t)) and "z" not in m[1] + m[5]:
        return _corona(texto, m[1].strip(), m[2], m[3].strip(), m[4], m[5].strip(), trace)
    m = re.fullmatch(r"([^<>=]+)(<=|>=|=|<|>)([^<>=]+)", t)
    if m is None:
        raise _mal("hace falta una condición sobre z, con un solo =, <, >, ≤ o ≥")
    izq, op, der = m[1].strip(), m[2], m[3].strip()
    if "z" not in izq + der:
        raise _mal("la condición no lleva z")
    if re.match(r"arg", izq):
        if op != "=":
            raise _no("con el argumento, solo igualdades")
        return _argumento(izq, der, trace)                           # type: ignore[return-value]
    v = _Lector(izq).todo().mas(_Lector(der).todo(), -_1)
    if v.v:
        raise _no("es una ecuación con números complejos a los dos lados, no una condición real: se resuelve como ecuación")
    trace.regla("lugar.cartesianas", "Se pone z = x + y·i: Re(z) = x, Im(z) = y, |z|² = x² + y²")
    if op != "=":
        return _region(texto, v, op, trace)
    q = _sin_raices(v, trace)
    if not q:
        if v.raices:
            raise _no("al elevar al cuadrado no queda ninguna condición: la cumple una parte del plano que aquí no se sabe describir")
        return Lugar({"Lugar": "todo el plano: es una identidad"}, None, 0)
    if _cte(q) is not None:
        return Lugar({"Lugar": "ningún punto"}, None, 0)
    q, _ = _primitivo(q)
    if min((k for k in q if k != (0, 0)), key=lambda k: (-sum(k), -k[0])) and q[min((k for k in q if k != (0, 0)), key=lambda k: (-sum(k), -k[0]))] < 0:
        q = {k: -c for k, c in q.items()}
    grado = max(sum(k) for k in q)
    trace.regla("lugar.ecuacion", "La ecuación en x e y", after=f"{mx.pretty(_expr(q))} = 0")
    if grado == 1:
        return _una_recta(texto, v, q, trace)
    if grado > 2:
        return _curva(texto, v, q, trace)
    con = CE.analiza(f"{mx.text(_expr(q))} = 0", trace)
    if con.tipo == "ningún punto":
        return Lugar({"Lugar": "ningún punto"}, None, 0)
    if con.tipo == "un punto":
        a, b, c, d, e = (q.get(k, _0) for k in ((2, 0), (1, 1), (0, 2), (1, 0), (0, 1)))
        det = 4 * a * c - b * b
        x, y = (b * e - 2 * c * d) / det, (b * d - 2 * a * e) / det
        return Lugar({"Lugar": f"un solo punto: z = {_z(x, y)}" if _cumple(v, float(x), float(y)) else "ningún punto"}, None, 1)
    if con.tipo == "una recta doble":
        return _una_recta(texto, v, _raiz_de_la_recta(q), trace)
    pts = _puntos(q)
    si = [p for p in pts if _cumple(v, *p)]
    if len(pts) < 8:
        raise _no("no se han encontrado bastantes puntos de la curva para comprobarla")
    if not si:
        return Lugar({"Lugar": "ningún punto"}, None, len(pts), seguro=False)
    filas = {("Lugar" if k == "Tipo" else k): d for k, d in con.datos.items()}
    if con.tipo in ("circunferencia", "elipse", "parábola", "hipérbola"):
        filas["Lugar"] = f"una {con.tipo}"
    ramas = CE.trazo(con)
    if len(si) < len(pts):
        filas["Lugar"] = _parte(con, si, pts)
        filas.pop("Asíntotas", None)
        ramas = [r for r in ramas if sum(_cumple(v, x, y) for x, y in zip(*r, strict=True)) > len(r[0]) / 2]
        trace.regla("lugar.parte", "Al elevar al cuadrado aparecen puntos que no cumplen la condición de partida", after=filas["Lugar"])
    if "Ecuación" not in filas:
        filas = {"Lugar": filas.pop("Lugar"), "Ecuación": f"{mx.pretty(_expr(q))} = 0", **filas}
    trace.regla("lugar.comprobacion", f"{len(si)} puntos de la curva puestos en la condición de partida: la cumplen")
    return Lugar(filas, _grafica(texto, filas["Lugar"], ramas), len(si))


def _z(x: Fraction, y: Fraction) -> str:
    if not y:
        return str(x)
    im = "i" if abs(y) == 1 else f"{abs(y)}·i"
    return (f"{x} {'+' if y > 0 else '-'} " if x else "" if y > 0 else "-") + im


def _parte(con: CE.Conica, si: list, pts: list) -> str:
    """De la hipérbola, la rama que vale: la que está más cerca de uno de los focos."""
    if con.tipo != "hipérbola" or len(con.focos) != 2:
        raise _no(f"la condición solo la cumple una parte de la curva ({con.tipo}), y aquí no se sabe describir")
    cerca = {0 if math.dist(p, con.focos[0]) < math.dist(p, con.focos[1]) else 1 for p in si}
    otros = {0 if math.dist(p, con.focos[0]) < math.dist(p, con.focos[1]) else 1 for p in pts if p not in si}
    if len(cerca) != 1 or cerca & otros:
        raise _no("la condición solo la cumple una parte de la hipérbola, y aquí no se sabe describir")
    return f"una rama de hipérbola, la que rodea al foco {con.datos['Focos'].split('), (')[next(iter(cerca))].strip('()').join('()')}"


def _raiz_de_la_recta(q: Poli) -> Poli:
    """(ax + by + c)² → ax + by + c."""
    m = (2, 0) if q.get((2, 0)) else (0, 2)
    k = q[m]
    p = {(1, 0): _1, (0, 1): q.get((1, 1), _0) / (2 * k), (0, 0): q.get((1, 0), _0) / (2 * k)} if m == (2, 0) else {(0, 1): _1, (0, 0): q.get((0, 1), _0) / (2 * k)}
    return _primitivo({a: b for a, b in p.items() if b})[0]


def _una_recta(texto: str, v: _Valor, q: Poli, trace: Trace) -> Lugar:
    que, ext = _trozo_de_recta(v, q)
    recta = _recta(q)
    if not que:
        return Lugar({"Lugar": "ningún punto"}, None, 1)
    trace.regla("lugar.recta", f"Es la recta {recta}" + ("" if que == "toda" else f", y de ella solo cumple la condición: {que}"))
    if que.startswith("puntos"):
        return Lugar({"Lugar": "solo " + que}, None, 1)
    return Lugar({"Lugar": "una recta" if que == "toda" else f"{'un ' if que[1] == 'e' and que.startswith('segm') else 'una '}{que}", "Ecuación": recta}, _grafica(texto, "Recta", [([p[0] for p in ext], [p[1] for p in ext])]), 2)


def _curva(texto: str, v: _Valor, q: Poli, trace: Trace) -> Lugar:
    pts = _puntos(q)
    si = [p for p in pts if _cumple(v, *p)]
    if len(pts) < 8 or len(si) < len(pts):
        raise _no("sale una curva de grado mayor que 2 y solo una parte cumple la condición, o no se puede comprobar")
    return Lugar({"Lugar": f"una curva de grado {max(sum(k) for k in q)}", "Ecuación": f"{mx.pretty(_expr(q))} = 0"}, None, len(si))


def _region(texto: str, v: _Valor, op: str, trace: Trace) -> Lugar:
    ra = list(v.raices.items())
    menor = op.startswith("<")
    if len(ra) == 1:
        k = _cte(v.u)
        n, c = ra[0]
        if k is None or -k / c <= 0:
            raise _no("con desigualdades, un módulo se compara con un número positivo o con otro módulo")
        menor = menor == (c > 0)
    elif len(ra) == 2:
        if v.u or ra[0][1] * ra[1][1] > 0:
            raise _no("con desigualdades, un módulo se compara con un número positivo o con otro módulo")
        menor = menor == (ra[0][1] > 0)
    elif ra:
        raise _no("con tres módulos o más no se sabe tratar aquí")
    q = _sin_raices(v, trace)
    if not q or _cte(q) is not None:
        raise _no("la condición no depende de z")
    q, _ = _primitivo(q)
    cabeza = min((k for k in q if k != (0, 0)), key=lambda k: (-sum(k), -k[0]))
    if q[cabeza] < 0:
        q, menor = {k: -c for k, c in q.items()}, not menor
    signo = ("<" if menor else ">") if len(op) == 1 else ("≤" if menor else "≥")
    vistos = 0
    for r in (0.7, 3.1, 17.0):                                        # contra la condición de partida, en una malla
        for i in range(-6, 7):
            for j in range(-6, 7):
                x, y = r * i / 6 + 0.0137, r * j / 6 - 0.0219
                a, b = _diferencia(v, x, y), _vale(q, x, y)
                if abs(a) > 1e-9 and abs(b) > 1e-9:
                    vistos += 1
                    if (a < 0) != (b < 0) and op[0] == signo.replace("≤", "<").replace("≥", ">") or (a < 0) == (b < 0) and op[0] != signo.replace("≤", "<").replace("≥", ">"):
                        raise _no("la región no cuadra con la condición de partida")
    borde = "con el borde" if len(op) == 2 else "sin el borde"
    grado = max(sum(k) for k in q)
    izq, der = _escribe(q)
    if grado == 1:
        return Lugar({"Lugar": f"un semiplano, {borde}", "Condición": f"{izq} {signo} {der}"}, _grafica(texto, "Borde", [tuple(zip(*_trozo_de_recta(_Valor(q), q)[1], strict=True))]), vistos)
    if grado > 2:
        return Lugar({"Lugar": f"una región limitada por una curva de grado {grado}, {borde}", "Condición": f"{izq} {signo} {der}"}, None, vistos)
    con = CE.analiza(f"{mx.text(_expr(q))} = 0", trace)
    if con.tipo in ("circunferencia", "elipse"):
        datos = {"Lugar": f"el {'interior' if menor else 'exterior'} de una {con.tipo}, {borde}", "Condición": f"{izq} {signo} {der}", **{k: d for k, d in con.datos.items() if k in ("Centro", "Radio", "Semiejes")}}
        if con.tipo == "circunferencia":
            datos["Condición"] = con.datos["Ecuación"].replace("=", signo)
        return Lugar(datos, _grafica(texto, "Borde", CE.trazo(con), zona=menor), vistos)
    if con.tipo in ("parábola", "hipérbola", "dos rectas", "dos rectas paralelas"):
        return Lugar({"Lugar": f"una región limitada por {'una ' if con.tipo in ('parábola', 'hipérbola') else ''}{con.tipo}, {borde}", "Condición": f"{izq} {signo} {der}"}, _grafica(texto, "Borde", CE.trazo(con)), vistos)
    raise _no("la región queda reducida a un caso límite que aquí no se describe")


def es_condicion(texto: str) -> bool:
    """¿Es una condición sobre z que aquí se sabe tratar?"""
    try:
        resuelve(texto, Trace())
    except (AcademicCoreError, ArithmeticError, ValueError):
        return False
    return True


__all__ = ["Lugar", "es_condicion", "resuelve"]
