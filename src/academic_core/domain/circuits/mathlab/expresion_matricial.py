"""Cuentas y ecuaciones con matrices que tienen nombre: 2A − B·Aᵗ, |(2C)^100|, AX + X = B, «¿para qué a es A·Aᵗ diagonal?».

La ecuación en X se convierte en un sistema: X entra de forma lineal, así que basta ver qué hace con cada matriz de un solo 1. La
solución se pone en la ecuación y se rehace la cuenta. Con letras, se dice por qué expresiones se ha dividido.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import discusion_sistemas as S
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import limite_con_letras as L
from academic_core.domain.circuits.mathlab import matrices_con_letras as ML
from academic_core.domain.circuits.mathlab import mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab.contrato import error
from academic_core.domain.circuits.mathlab.fracciones_con_letras import _lee, _NoEs, reducida
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError, UnsupportedError

_CERO, _1 = A.Num(Fraction(0)), A.Num(Fraction(1))
_p = mvexpr_presentacion.pretty
MAX_EXPONENTE = 1000
PROPIEDADES = ("diagonal", "simetrica", "antisimetrica", "invertible", "singular", "nula", "identidad", "ortogonal")


@dataclass(frozen=True)
class Id:
    """k·I, que toma el tamaño de lo que tenga al lado."""

    k: A.Expr


Valor = A.Expr | list | Id


def lee_matrices(texto: str) -> dict[str, ML.Matriz]:
    """«A = [1, 0; 0, 1]; B = [2; 3]»."""
    out = {m[1]: ML.lee([[c for c in (f.split(",") if "," in f else f.split()) if c.strip()] for f in m[2].split(";")]) for m in re.finditer(r"([A-Z])\s*=\s*\[([^\[\]]*)\]", str(texto))}
    if not out:
        raise error("BAD_INPUT", "faltan las matrices, por ejemplo «A = [1, 0; 0, 1]; B = [2, 3; 4, 5]»")
    if "X" in out:
        raise error("BAD_INPUT", "la X se guarda para la incógnita")
    return out


# -- leer la fórmula: un árbol de tuplas
def _tokens(texto: str) -> list[str]:
    t = texto
    for a, b in (("ᵗ", "^t"), ("ᵀ", "^t"), ("⁻¹", "^-1"), ("²", "^2"), ("³", "^3"), ("·", "*"), ("×", "*"), ("−", "-"), ("′", "'")):
        t = t.replace(a, b)
    t = re.sub(r"\^\(\s*(-?\d+|[tT])\s*\)", r"^\1", t)
    t = re.sub(r"\^\s*T\b|(?<=[A-Z)])'", "^t", t)
    found = re.findall(r"\^\s*-?\s*\d+|\^\s*t|det|tr|\d+(?:[.]\d+)?|[A-Za-zλμ]|[-+*/()|]|\S", t)
    malo = [x for x in found if not re.fullmatch(r"\^.*|det|tr|[\d.]+|[A-Za-zλμ]|[-+*/()|]", x)]
    if malo:
        raise error("BAD_INPUT", f"no se entiende «{malo[0]}» en «{texto}»")
    return [x.replace(" ", "") for x in found]


class _Lector:
    def __init__(self, texto: str) -> None:
        self.t, self.i, self.texto = _tokens(texto), 0, texto

    def mira(self) -> str:
        return self.t[self.i] if self.i < len(self.t) else ""

    def come(self) -> str:
        self.i += 1
        return self.t[self.i - 1] if self.i <= len(self.t) else ""

    def todo(self) -> tuple:
        e = self.suma()
        if self.mira():
            raise error("BAD_INPUT", f"sobra «{self.mira()}» en «{self.texto}»")
        return e

    def suma(self) -> tuple:
        signo = self.come() if self.mira() in ("-", "+") else "+"
        e = self.producto()
        e = ("menos", e) if signo == "-" else e
        while self.mira() in ("+", "-"):
            e = (self.come(), e, self.producto())
        return e

    def producto(self) -> tuple:
        e = self.factor()
        while (m := self.mira()) and m not in ("+", "-", ")", "|"):
            if m in "*/":
                self.come()
            e = ("/" if m == "/" else "*", e, self.factor())
        return e

    def factor(self) -> tuple:
        m = self.come()
        if m == "(":
            e = self.suma()
            self.cierra(")")
        elif m == "|":
            e = ("det", self.suma())
            self.cierra("|")
        elif m in ("det", "tr"):
            con = self.mira() == "("
            if con:
                self.come()
            e = (m, self.suma() if con else self.factor())
            if con:
                self.cierra(")")
        elif re.fullmatch(r"[\d.]+", m):
            e = ("num", m)
        elif re.fullmatch(r"[A-Z]", m):
            e = ("matriz", m)
        elif re.fullmatch(r"[a-zλμ]", m):
            e = ("letra", m)
        else:
            raise error("BAD_INPUT", f"no se entiende «{self.texto}»")
        while self.mira().startswith("^"):
            k = self.come()[1:]
            e = ("t", e) if k == "t" else ("^", e, int(k))
        return e

    def cierra(self, con: str) -> None:
        if self.come() != con:
            raise error("BAD_INPUT", f"falta cerrar «{con}» en «{self.texto}»")


# -- hacer la cuenta
def _es(v: Valor) -> bool:
    return isinstance(v, list)


def _forma(m: list) -> str:
    return f"{len(m)}×{len(m[0])}"


def _identidad(n: int, k: A.Expr = _1) -> list:
    return [[k if i == j else _CERO for j in range(n)] for i in range(n)]


def _suma(a: Valor, b: Valor, signo: int) -> Valor:
    if isinstance(a, Id) and isinstance(b, Id):
        return Id(reducida(A.Add(a.k, b.k) if signo > 0 else A.Sub(a.k, b.k)))
    for x, y in ((a, b), (b, a)):
        if isinstance(x, Id) and _es(y):
            if len(y) != len(y[0]):
                raise error("BAD_INPUT", "la identidad solo se suma a una matriz cuadrada")
            a, b = (_identidad(len(y), v.k) if isinstance(v, Id) else v for v in (a, b))
    op = A.Add if signo > 0 else A.Sub
    if _es(a) and _es(b):
        if _forma(a) != _forma(b):
            raise error("BAD_INPUT", f"no se pueden sumar una matriz {_forma(a)} y otra {_forma(b)}")
        return [[reducida(op(x, y)) for x, y in zip(f, g)] for f, g in zip(a, b)]
    if _es(a) or _es(b) or isinstance(a, Id) or isinstance(b, Id):
        raise error("BAD_INPUT", "no se puede sumar un número a una matriz: quizá falta la identidad, I")
    return reducida(op(a, b))


def _por(a: Valor, b: Valor) -> Valor:
    if isinstance(a, Id):
        return Id(reducida(A.Mul(a.k, b.k))) if isinstance(b, Id) else _por(a.k, b) if _es(b) else Id(reducida(A.Mul(a.k, b)))
    if isinstance(b, Id):
        return _por(b, a)
    if _es(a) and _es(b):
        return ML.producto(a, b)
    if _es(a) or _es(b):
        k, m = (b, a) if _es(a) else (a, b)
        return [[reducida(A.Mul(k, x)) for x in f] for f in m]
    return reducida(A.Mul(a, b))


def determinante(m: list) -> A.Expr:
    if len(m) != len(m[0]):
        raise error("BAD_INPUT", f"una matriz {_forma(m)} no tiene determinante: no es cuadrada")
    if len(m) == 1:
        return m[0][0]
    ts = [ML._por(k if j % 2 == 0 else A.Neg(k), determinante([f[:j] + f[j + 1:] for f in m[1:]])) for j, k in enumerate(m[0]) if k != _CERO]
    return ML._suma(ts)


def inversa(m: list, entre: list[A.Expr]) -> list:
    n = len(m)
    d = determinante(m)
    if d == _CERO:
        raise error("BAD_INPUT", "esa matriz no tiene inversa: su determinante es 0")
    if mvexpr_walk.variables(d):
        entre.append(d)
    if n == 1:
        return [[reducida(A.Div(_1, d))]]
    menor = lambda i, j: determinante([f[:j] + f[j + 1:] for k, f in enumerate(m) if k != i])  # noqa: E731
    return [[reducida(A.Div(menor(j, i) if (i + j) % 2 == 0 else A.Neg(menor(j, i)), d)) for j in range(n)] for i in range(n)]


def _potencia(b: Valor, k: int, entre: list[A.Expr]) -> Valor:
    if abs(k) > MAX_EXPONENTE:
        raise UnsupportedError(f"el exponente llega hasta {MAX_EXPONENTE}")
    if not _es(b):
        base = b.k if isinstance(b, Id) else b
        v = reducida(A.Pow(base, A.Num(Fraction(k)))) if abs(k) <= 8 or mvexpr_walk.variables(base) else A.Num(base.value ** k) if isinstance(base, A.Num) else A.Pow(base, A.Num(Fraction(k)))
        return Id(v) if isinstance(b, Id) else v
    if len(b) != len(b[0]):
        raise error("BAD_INPUT", f"solo se eleva una matriz cuadrada, y esa es {_forma(b)}")
    if k < 0:
        b, k = inversa(b, entre), -k
    if k > 8 and any(mvexpr_walk.variables(x) for f in b for x in f):
        raise UnsupportedError("con letras, la potencia de una matriz llega a 8")
    out: list | None = None
    while k:                                                # de cuadrado en cuadrado
        if k & 1:
            out = b if out is None else ML.producto(out, b)
        k >>= 1
        if k:
            b = ML.producto(b, b)
    return out if out is not None else _identidad(len(b))


def evalua(e: tuple, con: dict[str, Valor], entre: list[A.Expr]) -> Valor:
    op = e[0]
    if op == "num":
        return A.Num(Fraction(e[1]))
    if op == "letra":
        return A.Sym(e[1])
    if op == "matriz":
        if e[1] in con:
            return con[e[1]]
        if e[1] == "I":
            return Id(_1)
        raise error("BAD_INPUT", f"no se ha dicho qué matriz es {e[1]}")
    if op == "menos":
        return _por(A.Num(Fraction(-1)), evalua(e[1], con, entre))
    if op in "+-":
        return _suma(evalua(e[1], con, entre), evalua(e[2], con, entre), 1 if op == "+" else -1)
    if op == "*":
        return _por(evalua(e[1], con, entre), evalua(e[2], con, entre))
    if op == "/":
        a, b = evalua(e[1], con, entre), evalua(e[2], con, entre)
        if _es(b) or isinstance(b, Id):
            raise error("BAD_INPUT", "no se divide entre una matriz: se multiplica por su inversa")
        if b == _CERO:
            raise error("BAD_INPUT", "no se puede dividir entre 0")
        return _por(reducida(A.Div(_1, b)), a)
    if op == "^":
        return _potencia(evalua(e[1], con, entre), e[2], entre)
    if op == "t":
        m = evalua(e[1], con, entre)
        return [list(c) for c in zip(*m)] if _es(m) else m
    if op == "det" and e[1][0] == "^":                       # |Mⁿ| = |M|ⁿ, sin elevar la matriz
        d = evalua(("det", e[1][1]), con, entre)
        return d if e[1][2] == 1 else A.Pow(d, A.Num(Fraction(e[1][2]))) if isinstance(d, A.Num) and d.value not in (0, 1, -1) and abs(e[1][2]) > 8 else _potencia(d, e[1][2], entre)
    m = evalua(e[1], con, entre)
    if not _es(m):
        raise error("BAD_INPUT", "hace falta una matriz para el determinante o la traza")
    if op == "det":
        return determinante(m)
    if len(m) != len(m[0]):
        raise error("BAD_INPUT", f"una matriz {_forma(m)} no tiene traza: no es cuadrada")
    return ML._suma([m[i][i] for i in range(len(m)) if m[i][i] != _CERO])


def texto(v: Valor) -> str:
    return ML.texto(v) if _es(v) else ("I" if v.k == _1 else f"{_p(v.k)}·I") if isinstance(v, Id) else _p(v)


def _donde(entre: list[A.Expr]) -> list[str]:
    fuera: dict[str, None] = {}
    for d in entre:
        try:
            for q in sorted(S._factores(_lee(d, [])[0], sorted(mvexpr_walk.variables(d))), key=mvexpr_presentacion.text):
                fuera[S._distinto(q)] = None
        except _NoEs:
            fuera[f"{_p(d)} ≠ 0"] = None
    return [f"Si {t}" for t in fuera]


def _flotante(e: tuple, con: dict[str, object], env: dict[str, float]):
    """La misma cuenta en coma flotante y sin reducir nada; None si algo no se puede."""
    op, f = e[0], lambda x: _flotante(x, con, env)
    if op == "num":
        return float(Fraction(e[1]))
    if op == "letra":
        return env.get(e[1])
    if op == "matriz":
        return ML._numeros(con[e[1]], env) if e[1] in con else Id(1.0)
    a = f(e[1])
    if op == "det" and e[1][0] == "^":
        b = f(e[1][1])
        return ML._det(b) ** e[1][2] if isinstance(b, list) and (e[1][2] >= 0 or ML._det(b)) else None
    if a is None:
        return None
    m = isinstance(a, list)
    if op in ("+", "-", "*") and (isinstance(a, Id) or isinstance(b := f(e[2]), Id)):
        b = f(e[2])
        if op == "*":
            if isinstance(a, Id) and isinstance(b, Id):
                return Id(a.k * b.k)
            k, z = (a.k, b) if isinstance(a, Id) else (b.k, a)
            return None if z is None else [[k * x for x in r] for r in z] if isinstance(z, list) else Id(k * z)
        k = 1 if op == "+" else -1
        if isinstance(a, Id) and isinstance(b, Id):
            return Id(a.k + k * b.k)
        n = len(b if isinstance(a, Id) else a) if isinstance(a, list) or isinstance(b, list) else 0
        a, b = ([[x.k * (i == j) for j in range(n)] for i in range(n)] if isinstance(x, Id) else x for x in (a, b))
        return [[x + k * y for x, y in zip(r, s)] for r, s in zip(a, b)] if n else None
    if isinstance(a, Id):
        return None
    if op == "menos":
        return [[-x for x in r] for r in a] if m else -a
    if op == "t":
        return [list(c) for c in zip(*a)] if m else a
    if op == "det":
        return ML._det(a)
    if op == "tr":
        return math.fsum(a[i][i] for i in range(len(a)))
    if op == "^":
        if not m:
            return a ** e[2] if a or e[2] > 0 else None
        if e[2] < 0:
            a = _inv(a)
        if a is None or not e[2]:
            return None
        out = a
        for _ in range(abs(e[2]) - 1):
            out = _mul(a, out)
        return out
    b = f(e[2])
    if b is None:
        return None
    if op in "+-":
        k = 1 if op == "+" else -1
        return [[x + k * y for x, y in zip(r, s)] for r, s in zip(a, b)] if m and isinstance(b, list) else None if m or isinstance(b, list) else a + k * b
    if op == "/":
        return None if not b else [[x / b for x in r] for r in a] if m else a / b
    if m and isinstance(b, list):
        return _mul(a, b)
    return [[a * x for x in r] for r in b] if isinstance(b, list) else [[x * b for x in r] for r in a] if m else a * b


def _inv(a: list) -> list | None:
    """Gauss-Jordan con decimales; la cuenta exacta va por adjuntos."""
    n = len(a)
    m = [[*r, *(float(i == j) for j in range(n))] for i, r in enumerate(a)]
    for c in range(n):
        p = max(range(c, n), key=lambda i: abs(m[i][c]))
        if abs(m[p][c]) < 1e-12:
            return None
        m[c], m[p] = m[p], m[c]
        m[c] = [x / m[c][c] for x in m[c]]
        m = [r if i == c else [x - r[c] * y for x, y in zip(r, m[c])] for i, r in enumerate(m)]
    return [r[n:] for r in m]


def _mul(a: list, b: list) -> list:
    return [[math.fsum(r[k] * b[k][j] for k in range(len(b))) for j in range(len(b[0]))] for r in a]


def comprueba(expr: str, matrices: dict[str, ML.Matriz], v: Valor) -> bool:
    """True si la cuenta en coma flotante, hecha aparte, da lo mismo con tres juegos de números en las letras."""
    e = _Lector(expr).todo()
    letras = sorted({x for m in matrices.values() for f in m for c in f for x in mvexpr_walk.variables(c)} | set(re.findall(r"[a-zλμ]", re.sub(r"det|tr|\^\s*t", "", expr))))
    vistos = 0
    for env in L._entornos(letras):
        try:
            a = _flotante(e, matrices, env)
        except OverflowError:
            a = None
        b = ML._numeros(v, env) if _es(v) else None if isinstance(v, Id) else L._valor(v, env)
        if a is None or b is None:
            continue
        pares = [(x, y) for f, g in zip(a, b) for x, y in zip(f, g)] if isinstance(a, list) and isinstance(b, list) else [(a, b)]
        if any(isinstance(x, list) != isinstance(y, list) or abs(x - y) > 1e-7 * (1 + abs(x)) for x, y in pares):
            return False
        vistos += 1
    return vistos >= 3


def calcula(expr: str, matrices: dict[str, ML.Matriz], trace: Trace) -> tuple[Valor, list[str]]:
    entre: list[A.Expr] = []
    v = evalua(_Lector(expr).todo(), matrices, entre)
    trace.regla("matrices.cuenta", f"{expr} = {texto(v)}", why="se hacen las cuentas de dentro afuera, y el orden de los productos no se cambia")
    return v, _donde(entre)


# -- ecuaciones
def _partes(ecuacion: str) -> tuple[tuple, tuple]:
    if ecuacion.count("=") != 1:
        raise error("BAD_INPUT", "hace falta una ecuación con un solo «=»")
    izq, der = ecuacion.split("=")
    return _Lector(izq).todo(), _Lector(der).todo() if der.strip() != "0" else ("num", "0")


def _x_elevada(e: tuple, dentro: bool = False) -> bool:
    """¿Hay una X dentro de una potencia, un determinante o una traza?"""
    if e == ("matriz", "X"):
        return dentro
    return any(_x_elevada(h, dentro or e[0] in ("^", "det", "tr")) for h in e[1:] if isinstance(h, tuple))


def _resta(izq: tuple, der: tuple, con: dict[str, Valor], entre: list[A.Expr]) -> list:
    a = evalua(izq, con, entre)
    if der == ("num", "0") and _es(a):
        return a
    d = _suma(a, evalua(der, con, entre), -1)
    if not _es(d):
        raise error("BAD_INPUT", "la ecuación tiene que ser entre matrices")
    return d


def despeja(ecuacion: str, matrices: dict[str, ML.Matriz], trace: Trace) -> tuple[list | None, tuple[str, ...], list[str]]:
    """(X, letras libres, condiciones); X es None si no hay ninguna."""
    izq, der = _partes(ecuacion)
    if _x_elevada(izq) or _x_elevada(der):
        raise UnsupportedError("la X tiene que aparecer sola, sin cuadrados ni inversas")
    formas = []
    for r in range(1, 6):
        for c in range(1, 6):
            try:
                cero = _resta(izq, der, matrices | {"X": [[_CERO] * c for _ in range(r)]}, [])
            except AcademicCoreError:
                continue
            formas.append((r, c, cero))
    if not formas:
        raise error("BAD_INPUT", "ningún tamaño de X hace que cuadren las cuentas: revisa la ecuación")
    if len(formas) > 1:
        raise error("BAD_INPUT", "con esa ecuación X puede tener varios tamaños")
    r, c, cero = formas[0]
    trace.regla("matrices.tamano", f"X tiene que ser {r}×{c}", why="es el único tamaño con el que se pueden hacer las cuentas")
    base = []
    for k in range(r * c):
        uno = [[_1 if i * c + j == k else _CERO for j in range(c)] for i in range(r)]
        base.append(_suma(_resta(izq, der, matrices | {"X": uno}, []), cero, -1))
    filas = [[base[k][i][j] for k in range(r * c)] + [reducida(A.Neg(cero[i][j]))] for i in range(len(cero)) for j in range(len(cero[0]))]
    # ¿de verdad es lineal? Con una X cualquiera tiene que salir la combinación de las anteriores
    otra = [[A.Num(Fraction(2 * i + 3 * j + 2)) for j in range(c)] for i in range(r)]
    llana = [x for f in otra for x in f]
    real = [x for f in _resta(izq, der, matrices | {"X": otra}, []) for x in f]
    if any(reducida(A.Sub(ML._suma([ML._por(a, x) for a, x in zip(fila[:-1], llana) if a != _CERO]), A.Add(fila[-1], v))) != _CERO for fila, v in zip(filas, real)):
        raise UnsupportedError("la X tiene que aparecer sola, sin cuadrados ni inversas")
    letras = sorted(set().union(*(mvexpr_walk.variables(x) for f in filas for x in f)))
    trace.regla("matrices.sistema", f"Casilla a casilla queda un sistema de {len(filas)} ecuaciones con {r * c} incógnitas", why="la X solo aparece multiplicada por matrices conocidas")
    entre: list[A.Expr] = []
    rango, ampliada, sol, libres, _s = S._gauss(filas, r * c, letras, entre)
    if rango < ampliada:
        return None, (), _donde(entre)
    if r * c - rango > len(libres):
        raise UnsupportedError("quedan demasiados números libres en X para escribirla")
    X = [sol[i * c:(i + 1) * c] for i in range(r)]
    if any(x != _CERO for f in _resta(izq, der, matrices | {"X": X}, []) for x in f):
        raise UnsupportedError("la X que sale no ha pasado la comprobación en la ecuación")
    return X, tuple(libres), _donde(entre)


def cumple(condicion: str, propiedad: str, matrices: dict[str, ML.Matriz], trace: Trace) -> str:
    """Sin letras: «Sí» o «No», con el motivo."""
    if propiedad and propiedad != "nula":
        m = evalua(_Lector(condicion).todo(), matrices, [])
        if _es(m) and len(m) != len(m[0]):
            return f"No: es {_forma(m)}, y tiene que ser cuadrada" if propiedad != "singular" else f"Sí: es {_forma(m)}, y solo una cuadrada puede tener inversa"
        if propiedad in ("invertible", "singular"):
            d = determinante(m)
            trace.regla("matrices.det", f"|{condicion}| = {_p(d)}", why="tiene inversa cuando el determinante no es 0")
            return f"{'Sí' if (d != _CERO) == (propiedad == 'invertible') else 'No'}: su determinante es {_p(d)}"
    vals, _menos = valores(condicion, propiedad, matrices, "", trace)
    return "Sí" if vals is None else "No"


def valores(condicion: str, propiedad: str, matrices: dict[str, ML.Matriz], letra: str, trace: Trace) -> tuple[list[A.Expr] | None, bool]:
    """(valores de la letra que lo cumplen, si es al revés: «todos menos esos»). None: vale cualquiera."""
    if propiedad:
        if propiedad not in PROPIEDADES:
            raise error("BAD_INPUT", f"la propiedad es una de: {', '.join(PROPIEDADES)}")
        m = evalua(_Lector(condicion).todo(), matrices, [])
        if not _es(m) or len(m) != len(m[0]) and propiedad != "nula":
            raise error("BAD_INPUT", "hace falta una matriz cuadrada")
        n = len(m)
        if propiedad in ("invertible", "singular"):
            ceros = [determinante(m)]
            trace.regla("matrices.det", f"|{condicion}| = {_p(ceros[0])}", why="tiene inversa cuando el determinante no es 0")
        elif propiedad == "ortogonal":
            ceros = [x for f in _suma(ML.producto(m, [list(c) for c in zip(*m)]), Id(_1), -1) for x in f]
        else:
            pares = [(i, j) for i in range(n) for j in range(len(m[0]))]
            ceros = {"diagonal": lambda: [m[i][j] for i, j in pares if i != j], "simetrica": lambda: [reducida(A.Sub(m[i][j], m[j][i])) for i, j in pares if i < j],
                     "antisimetrica": lambda: [reducida(A.Add(m[i][j], m[j][i])) for i, j in pares if i <= j], "nula": lambda: [m[i][j] for i, j in pares],
                     "identidad": lambda: [x for f in _suma(m, Id(_1), -1) for x in f]}[propiedad]()
        if propiedad not in ("invertible", "singular"):
            trace.regla("matrices.casillas", f"{condicion} = {texto(m)}", why="se iguala a 0 lo que tiene que serlo")
    else:
        d = _resta(*_partes(condicion), matrices, [])
        trace.regla("matrices.casillas", f"Un lado menos el otro da {texto(d)}", why="tiene que ser la matriz nula: cada casilla, 0")
        ceros = [x for f in d for x in f]
    reves = propiedad == "invertible"
    ceros = [x for x in ceros if x != _CERO]
    if not ceros:
        return ([], False) if reves else (None, False)
    if any(mvexpr_walk.variables(x) - {letra} for x in ceros):
        raise UnsupportedError(f"hay más letras que {letra}: dales un número")
    comunes: set[A.Expr] | None = None
    for x in ceros:
        try:
            fs = S._factores(_lee(x, [])[0], [letra])
        except _NoEs:
            raise UnsupportedError("las casillas tienen que ser cuentas de sumar, restar, multiplicar y dividir") from None
        comunes = fs if comunes is None else comunes & fs
    out = [r for q in sorted(comunes or (), key=mvexpr_presentacion.text) for r in S._despeja(q)[1]]
    for r in out:                                           # al sustituir, 0 en todas
        for x in ceros:
            if not S._nulo(reducida(mvexpr_walk.substitute(x, letra, r))):
                raise UnsupportedError("un valor no ha pasado la comprobación")
    return (None, False) if reves and not out else (out, reves)


__all__ = ["PROPIEDADES", "calcula", "comprueba", "cumple", "despeja", "determinante", "lee_matrices", "texto", "valores"]
