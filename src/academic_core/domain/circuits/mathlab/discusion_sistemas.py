"""Discusión de un sistema lineal con parámetros (Rouché-Frobenius): cada caso, clasificado y resuelto.

Se resuelve el sistema con las letras como números cualesquiera y se busca dónde deja de valer eso: donde se anulan a la vez los
menores que dan el rango de A o de la ampliada. Cada valor que sale se sustituye y se vuelve a discutir. Con varias letras, cuando
basta una sola condición (el determinante, o lo que sobra al eliminar). Se comprueba con números, rango a rango y sustituyendo.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from fractions import Fraction
from itertools import combinations

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, mvexpr_parser, mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.contrato import error
from academic_core.domain.circuits.mathlab.fracciones_con_letras import _lee, _NoEs, _parte, presentable, reducida
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError, UnsupportedError

MAX = 5
_CERO, _1 = A.Num(Fraction(0)), A.Num(Fraction(1))
_p = mvexpr_presentacion.pretty
DETERMINADO, INDETERMINADO, INCOMPATIBLE = "compatible determinado", "compatible indeterminado", "incompatible"


@dataclass(frozen=True)
class Caso:
    iguales: tuple[tuple[str, A.Expr], ...]                 # a = 1, b = 2a…
    distintos: tuple[A.Expr, ...]                           # lo que no puede ser 0
    rango: int
    ampliada: int
    incognitas: int
    solucion: tuple[A.Expr, ...]                            # vacía si no hay
    libres: tuple[str, ...] = ()

    @property
    def tipo(self) -> str:
        return INCOMPATIBLE if self.rango < self.ampliada else DETERMINADO if self.rango == self.incognitas else INDETERMINADO

    def cuando(self) -> str:
        cs = [f"{v} = {_p(e)}" for v, e in self.iguales] + [_distinto(q) for q in self.distintos]
        return f"Si {' y '.join(cs)}" if cs else "Siempre"

    def dice(self, nombres: list[str]) -> str:
        sol = ", ".join(f"{n} = {_p(e)}" for n, e in zip(nombres, self.solucion))
        return f"{self.tipo} (rg A = {self.rango}, rg A* = {self.ampliada})" + (f": {sol}" if sol else "")


def _distinto(q: A.Expr) -> str:
    """a − 1 ≠ 0 se dice a ≠ 1, y a² − 5, a ≠ −√5 y a ≠ √5."""
    try:
        v, rs = _despeja(q)
    except UnsupportedError:
        return f"{_p(q)} ≠ 0"
    return " y ".join(f"{v} ≠ {_p(r)}" for r in rs) if rs else f"{_p(q)} ≠ 0"


def _nulo(e: A.Expr) -> bool:
    if isinstance(e, A.Num):
        return e.value == 0
    if mvexpr_walk.variables(e):
        return False                                        # ya está reducida: si fuera 0 siempre, sería el número 0
    v = mvexpr_evaluacion_especiales.valor_real(e, {})
    if v is None or abs(v) > 1e-9:
        return False
    if V.check_equivalence(e, _CERO)[0]:
        return True
    raise UnsupportedError(f"no he podido asegurar si {_p(e)} es 0")


def _despeja(q: A.Expr) -> tuple[str, list[A.Expr]]:
    """(letra, valores reales con los que q = 0)."""
    p = P.as_poly(q)
    letras = sorted(mvexpr_walk.variables(q))
    for v in letras:
        if P.degree_in(p, v) == 1:
            k = {tuple((w, e) for w, e in m if w != v): c for m, c in p.items() if P.mono_exp(m, v) == 1}
            if set(k) == {()}:
                resto = {m: c for m, c in p.items() if P.mono_exp(m, v) == 0}
                return v, [P.ordenado(P.scale(resto, -1 / Fraction(k[()]))) if resto else _CERO]
    if len(letras) == 1 and P.degree_in(p, letras[0]) == 2:
        v = letras[0]
        c = {P.mono_exp(m, v): Fraction(k) for m, k in p.items()}
        d = c.get(1, Fraction(0)) ** 2 - 4 * c[2] * c.get(0, Fraction(0))
        if d < 0:
            return v, []
        medio, dentro = -c.get(1, Fraction(0)) / (2 * c[2]), d / (4 * c[2] ** 2)          # medio ± √dentro
        n, fuera = dentro.numerator * dentro.denominator, 1
        for k in range(2, 1000):
            while n % (k * k) == 0:
                n, fuera = n // (k * k), fuera * k
        por = Fraction(fuera, dentro.denominator)
        arriba = A.Root(2, A.Num(Fraction(n))) if por.numerator == 1 else A.Mul(A.Num(Fraction(por.numerator)), A.Root(2, A.Num(Fraction(n))))
        r = arriba if por.denominator == 1 else A.Div(arriba, A.Num(Fraction(por.denominator)))
        return v, [A.Neg(r), r] if not medio else [A.Sub(A.Num(medio), r), A.Add(A.Num(medio), r)]
    if len(letras) == 1 and all(P.mono_exp(m, letras[0]) in (0, P.degree_in(p, letras[0])) for m in p) and P.degree_in(p, letras[0]) == 3:
        n = {P.mono_exp(m, letras[0]): Fraction(k) for m, k in p.items()}
        return letras[0], [presentable(mvexpr_parser.parse(f"-root({n[0] / n[3]}, 3)" if n[0] > 0 else f"root({-n[0] / n[3]}, 3)"))]
    raise UnsupportedError(f"no sé cuándo es 0 {_p(q)}")


def _gauss(filas: list[list[A.Expr]], n: int, nombres: list[str], entre: list[A.Expr] | None = None) -> tuple[int, int, list[A.Expr], list[str], list[A.Expr]]:
    """(rango de A, de la ampliada, solución, parámetros libres, lo que sobra en las filas de ceros). ``entre`` recoge por lo que se ha dividido."""
    M = [f[:] for f in filas]
    pivotes: list[int] = []
    fila = 0
    for col in range(n):
        candidatas = [i for i in range(fila, len(M)) if not _nulo(M[i][col])]
        if not candidatas:
            continue
        i = min(candidatas, key=lambda i: (len(mvexpr_walk.variables(M[i][col])), len(mvexpr_presentacion.text(M[i][col]))))
        M[fila], M[i] = M[i], M[fila]
        k = M[fila][col]
        if entre is not None and mvexpr_walk.variables(k):
            entre.append(k)
        M[fila] = [reducida(A.Div(v, k)) for v in M[fila]]
        for j in range(len(M)):
            if j != fila and not _nulo(M[j][col]):
                por = M[j][col]
                M[j] = [reducida(A.Sub(v, A.Mul(por, w))) for v, w in zip(M[j], M[fila])]
        pivotes.append(col)
        fila += 1
    sobra = [f[n] for f in M[fila:] if not _nulo(f[n])]
    if sobra:
        return fila, fila + 1, [], [], sobra
    libres = [c for c in range(n) if c not in pivotes]
    griegas = [g for g in ("λ", "μ", "ν", "ρ", "σ") if g not in nombres][:len(libres)]
    sol: list[A.Expr] = [_CERO] * n
    for c, g in zip(libres, griegas):
        sol[c] = A.Sym(g)
    for k, col in enumerate(pivotes):
        e = M[k][n]
        for c, g in zip(libres, griegas):
            e = A.Sub(e, A.Mul(M[k][c], A.Sym(g)))
        sol[col] = reducida(e)
    return fila, fila, sol, griegas, []


def _det(M: list[list[P.Polynomial]]) -> P.Polynomial:
    if len(M) == 1:
        return M[0][0]
    out: P.Polynomial = {}
    for j, k in enumerate(M[0]):
        if k:
            out = P.add(out, P.mul(k, _det([f[:j] + f[j + 1:] for f in M[1:]])), (-1) ** j)
    return out


def _factores(p: P.Polynomial, letras: list[str]) -> set[A.Expr]:
    return {q for q, _v in _parte(p, letras)[1].items()} if p else set()


def _comunes(M: list[list[P.Polynomial]], r: int, letras: list[str]) -> set[A.Expr]:
    """Los factores que tienen a la vez todos los menores de orden r."""
    comunes: set[A.Expr] | None = None
    for fs in combinations(range(len(M)), r):
        for cs in combinations(range(len(M[0])), r):
            d = _det([[M[i][j] for j in cs] for i in fs]) if r else {(): Fraction(1)}
            if d:
                comunes = _factores(d, letras) if comunes is None else comunes & _factores(d, letras)
                if not comunes:
                    return set()
    return comunes or set()


def _numerador(e: A.Expr) -> P.Polynomial:
    try:
        return _lee(e, [])[0]
    except _NoEs:
        raise UnsupportedError("los coeficientes tienen que ser cuentas de sumar, restar, multiplicar y dividir con las letras") from None


def _discute(filas: list[list[A.Expr]], n: int, ocupados: list[str], iguales: tuple[tuple[str, A.Expr], ...], trace: Trace) -> list[Caso]:
    letras = sorted(set().union(*(mvexpr_walk.variables(e) for f in filas for e in f)))
    rA, rB, sol, libres, sobra = _gauss(filas, n, ocupados)
    if not letras:
        return [Caso(iguales, (), rA, rB, n, tuple(sol), tuple(libres))]
    M = [[P.as_poly(e) for e in f] for f in filas]
    solo_A = [f[:n] for f in M]
    if len(letras) > 1 and rA == len(M) and any(set(_det([[f[j] for j in cs] for f in solo_A])) == {()} for cs in combinations(range(n), rA)):
        donde: set[A.Expr] = set()                          # un menor que es un número: el rango no baja nunca
    elif len(letras) == 1 or len(M) == n == rA:
        donde = _comunes(solo_A, rA, letras)
        if len(letras) == 1:
            donde |= _comunes(M, rB, letras)
    elif all(set(p) <= {()} for f in solo_A for p in f):
        if len(sobra) > 1:
            raise UnsupportedError("con varias letras y más de una condición a la vez no sé discutirlo: dales un número a algunas")
        donde = _factores(_numerador(sobra[0]), letras) if sobra else set()
    else:
        raise UnsupportedError("con varias letras y sin un determinante que lo decida no sé discutirlo: dales un número a algunas")
    for e in sol:                                           # la solución de este caso tiene que valer en todo el caso
        try:
            donde |= _factores(_lee(e, [])[1], letras)
        except _NoEs:
            raise UnsupportedError("no sé cuándo vale la solución que sale") from None
    reales = [q for q in sorted(donde, key=mvexpr_presentacion.text) if _despeja(q)[1]]
    dichos = ", ".join(_distinto(q) for q in reales)
    trace.regla("discusion.caso", f"{'Con ' + ', '.join(f'{v} = {_p(e)}' for v, e in iguales) + ': ' if iguales else ''}rg A = {rA} y rg A* = {rB}" + (f", si {dichos}" if dichos else ""),
                why="el rango solo puede cambiar donde se anulan a la vez todos los menores de ese orden")
    casos = [Caso(iguales, tuple(reales), rA, rB, n, tuple(sol), tuple(libres))]
    for q in reales:
        v, valores = _despeja(q)
        for valor in valores:
            nuevas = [[reducida(presentable(mvexpr_walk.substitute(e, v, valor))) if v in mvexpr_walk.variables(e) else e for e in f] for f in filas]
            antes = tuple((w, reducida(mvexpr_walk.substitute(e, v, valor))) for w, e in iguales)
            casos += _discute(nuevas, n, ocupados, (*antes, (v, valor)), trace)
    return casos


def _rango(M: list[list[float | Fraction]]) -> int:
    M, r = [f[:] for f in M], 0
    for c in range(len(M[0])):
        i = max(range(r, len(M)), key=lambda i: abs(M[i][c]), default=None)
        if i is None or abs(M[i][c]) < 1e-9:
            continue
        M[r], M[i] = M[i], M[r]
        for j in range(r + 1, len(M)):
            k = M[j][c] / M[r][c]
            M[j] = [a - k * b for a, b in zip(M[j], M[r])]
        r += 1
    return r


def _bien(filas: list[list[A.Expr]], n: int, casos: list[Caso]) -> bool:
    """Con números que caen en cada caso: los dos rangos contados aparte y la solución puesta en el sistema."""
    letras = sorted(set().union(*(mvexpr_walk.variables(e) for f in filas for e in f)))
    for caso in casos:
        vistos = 0
        for k in range(1, 40):
            env = {v: float(Fraction((7 * k + 5 * i) % 23 - 11, 3 + (k + i) % 4)) for i, v in enumerate(letras)}
            for _ in letras:                                # a = 2b y b = 1: hasta que cuadran todas
                env |= {v: float(mvexpr_evaluacion_especiales.valor_real(e, env)) for v, e in caso.iguales}
            if any(abs(mvexpr_evaluacion_especiales.valor_real(q, env)) < 1e-6 for q in caso.distintos):
                continue
            M = [[float(mvexpr_evaluacion_especiales.valor_real(e, env)) for e in f] for f in filas]
            if _rango([f[:n] for f in M]) != caso.rango or _rango(M) != caso.ampliada:
                return False
            if caso.solucion:
                s = [float(mvexpr_evaluacion_especiales.valor_real(e, env | {g: 0.7 + 1.3 * i for i, g in enumerate(caso.libres)})) for e in caso.solucion]
                if any(abs(sum(a * x for a, x in zip(f, s)) - f[n]) > 1e-7 * (1 + sum(abs(a * x) for a, x in zip(f, s))) for f in M):
                    return False
            vistos += 1
            if vistos == 4 or not letras:
                break
        if not vistos:
            return False
    return True


def _junta(casos: list[Caso]) -> list[Caso]:
    """Un caso al que se llega por dos caminos, una sola vez."""
    out: list[Caso] = []
    for c in casos:
        clave = (tuple(sorted((v, mvexpr_presentacion.text(e)) for v, e in c.iguales)), c.distintos)
        if clave not in [(tuple(sorted((v, mvexpr_presentacion.text(e)) for v, e in d.iguales)), d.distintos) for d in out]:
            out.append(replace(c, iguales=tuple(sorted(c.iguales, key=lambda t: t[0]))))
    return out


def discute(matriz: list, b: list, nombres: list[str] | None, trace: Trace) -> tuple[list[Caso], list[str]]:
    """(casos, nombres de las incógnitas)."""
    if not isinstance(matriz, (list, tuple)) or not matriz or not all(isinstance(f, (list, tuple)) and len(f) == len(matriz[0]) > 0 for f in matriz) or not isinstance(b, (list, tuple)) or len(b) != len(matriz):
        raise error("BAD_INPUT", "hacen falta una matriz de filas iguales y un término independiente por fila")
    n = len(matriz[0])
    if len(matriz) > MAX or n > MAX:
        raise UnsupportedError(f"con letras, hasta {MAX} ecuaciones y {MAX} incógnitas")
    filas = [[reducida(mvexpr_parser.parse(str(v))) for v in (*f, t)] for f, t in zip(matriz, b)]
    for f in filas:
        for e in f:
            try:
                P.as_poly(e)
            except (AcademicCoreError, ValueError):
                raise UnsupportedError(f"«{_p(e)}» no es un polinomio en las letras") from None
    letras = set().union(*(mvexpr_walk.variables(e) for f in filas for e in f))
    if not nombres or len(nombres) != n or set(nombres) & letras:
        nombres = list("xyzt"[:n]) if n <= 4 and not set("xyzt"[:n]) & letras else [f"x{k}" for k in range(1, n + 1)]
    try:
        casos = _junta(_discute(filas, n, [*nombres, *sorted(letras)], (), trace))         # λ del enunciado y λ de la solución, no
    except _NoEs:
        raise UnsupportedError("los coeficientes tienen que ser cuentas de sumar, restar, multiplicar y dividir con las letras") from None
    if not _bien(filas, n, casos):
        raise UnsupportedError("la discusión no ha pasado la comprobación con números")
    return casos, nombres


__all__ = ["Caso", "discute"]
