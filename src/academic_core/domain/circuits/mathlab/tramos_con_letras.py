"""Crecimiento, curvatura, asíntotas, simetría y cortes de una función con letras positivas: x³ − 3a²x, x²/(x − a), x·e^(−ax).

Los puntos donde algo puede cambiar (ceros de la derivada y bordes del dominio) se hallan con las letras puestas; el signo de cada
tramo se mira con números en ellas. Si el orden de los puntos o algún signo cambia de unos números a otros, no se contesta.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import derive_mv, mvexpr_evaluacion_especiales, mvexpr_parser, mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.cuasipolinomios import limpio
from academic_core.domain.circuits.mathlab.fracciones_con_letras import _lee, _NoEs, _parte, presentable, reducida
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError

CASOS = 12
_CERO, _1 = A.Num(Fraction(0)), A.Num(Fraction(1))
_p = mvexpr_presentacion.pretty


def _no(m: str) -> UnsupportedError:
    return UnsupportedError(m + ": dales un número")


def _valor(e: A.Expr, env: dict[str, float]) -> float | None:
    try:
        v = mvexpr_evaluacion_especiales.valor_real(e, env)
    except (ValueError, ZeroDivisionError, OverflowError):
        return None
    return None if v is None or v != v or abs(v) == float("inf") else float(v)


@dataclass(frozen=True)
class Tramo:
    lo: int | None                                          # número de corte; None, sin fin
    hi: int | None
    signo: int | None                                       # None: fuera del dominio


@dataclass(frozen=True)
class Mapa:
    cortes: tuple[A.Expr, ...]
    dentro: tuple[bool, ...]                                # si la función existe en cada corte
    tramos: tuple[Tramo, ...]

    def donde(self, signo: int | None = None) -> str:
        """Los tramos con ese signo (None: donde existe), juntando los vecinos que se tocan en un punto del dominio."""
        juntos: list[list[int | None]] = []
        for t in self.tramos:
            if t.signo is None or signo is not None and t.signo != signo:
                continue
            if juntos and juntos[-1][1] == t.lo and t.lo is not None and self.dentro[t.lo]:
                juntos[-1][1] = t.hi
            else:
                juntos.append([t.lo, t.hi])
        return " ∪ ".join(self._intervalo(lo, hi) for lo, hi in juntos) or "—"

    def _intervalo(self, lo: int | None, hi: int | None) -> str:
        if lo is None and hi is None:
            return "ℝ"
        borde = lambda k, por: self.dentro[k] and any(t.signo is None and getattr(t, por) == k for t in self.tramos)  # noqa: E731
        a = "(−∞" if lo is None else ("[" if borde(lo, "hi") else "(") + _p(self.cortes[lo])
        return a + ", " + ("+∞)" if hi is None else _p(self.cortes[hi]) + ("]" if borde(hi, "lo") else ")"))

    def cambios(self) -> list[int]:
        """Los cortes del dominio donde cambia el signo."""
        return [b.lo for a, b in zip(self.tramos, self.tramos[1:]) if b.lo is not None and self.dentro[b.lo] and None not in (a.signo, b.signo) and a.signo * b.signo < 0]


def _trozos(e: A.Expr, x: str) -> list[A.Expr]:
    """Los factores que pueden valer 0; e^u no puede."""
    if not mvexpr_walk.depends(e, x) or isinstance(e, A.Call) and e.name == "exp" or isinstance(e, A.Pow) and isinstance(e.base, A.Const):
        return []
    if isinstance(e, A.Mul):
        return _trozos(e.left, x) + _trozos(e.right, x)
    return _trozos(e.arg, x) if isinstance(e, A.Neg) else [e]


def ceros(e: A.Expr, x: str, trace: Trace) -> list[A.Expr]:
    """Dónde puede valer 0, también lo que solo es real con algunos números."""
    from academic_core.domain.circuits.mathlab.calculadoras_ecuaciones import _despeja
    from academic_core.domain.circuits.mathlab.estudio_con_letras import _factores

    if not mvexpr_walk.depends(e, x):
        return []
    if any(isinstance(n, A.Call) and n.name in ("sin", "cos", "tan", "abs") and mvexpr_walk.depends(n, x) for n in mvexpr_walk._walk(e)):
        raise _no("con senos, cosenos o valores absolutos y letras no sé hallar todos los ceros")
    try:
        factores = _factores(e, x)
    except (_NoEs, UnsupportedError):
        from academic_core.domain.circuits.mathlab.limite_con_letras import _fraccion

        factores = _trozos(_fraccion(e)[0], x)
    out = []
    for q in factores:
        r = _despeja(q, x, trace)
        if r is None or not isinstance(r[0], list):
            cual = _p(q) if len(_p(q)) < 80 else "la derivada o el denominador"
            raise _no(f"no sé cuándo es 0 {cual} con esas letras")
        out += [_sin_cuadrados(presentable(limpio(mvexpr_parser.parse(t.split(" = ", 1)[1])))) for t in r[0] if " = " in t]
    return out


def _raices_de_quebrados(e: A.Expr) -> A.Expr:
    """√(1/2) es √2/2."""
    from academic_core.domain.circuits.mathlab.estudio_diferenciabilidad import _mapea

    def una(n: A.Expr) -> A.Expr:
        if isinstance(n, A.Root) and n.degree == 2 and isinstance(n.radicand, A.Num) and n.radicand.value.denominator > 1:
            q = n.radicand.value
            return A.Div(A.Root(2, A.Num(Fraction(q.numerator * q.denominator))), A.Num(Fraction(q.denominator)))
        return n

    return _mapea(e, una)


def _sin_cuadrados(e: A.Expr) -> A.Expr:
    """√(3·a²) es √3·a con a > 0, y −ln(1/b) es ln b."""
    from academic_core.domain.circuits.mathlab.primitivas_con_letras import _raiz

    if isinstance(e, A.Div):                                # a/√a es √a
        baja = e.right.arg if isinstance(e.right, A.Neg) else e.right
        if isinstance(baja, A.Root) and baja.degree == 2 and baja.radicand == e.left:
            return A.Neg(baja) if isinstance(e.right, A.Neg) else baja
    if isinstance(e, A.Pow) and isinstance(e.base, A.Root) and e.base.degree == 2 and e.exponent == A.Num(Fraction(2)):
        return e.base.radicand
    if isinstance(e, (A.Add, A.Sub, A.Mul, A.Div)):
        return type(e)(_sin_cuadrados(e.left), _sin_cuadrados(e.right))
    if isinstance(e, A.Neg):
        u = e.arg
        if isinstance(u, A.Div):
            return _sin_cuadrados(A.Div(A.Neg(u.left), u.right)) if isinstance(u.left, A.Call) else A.Neg(_sin_cuadrados(u))
        if isinstance(u, A.Call) and u.name == "ln" and isinstance(u.args[0], A.Div):
            v = u.args[0]
            return A.Call("ln", (v.right if v.left == _1 else A.Div(v.right, v.left),))
        return A.Neg(_sin_cuadrados(u))
    if isinstance(e, A.Root) and e.degree == 2:
        try:
            p = P.as_poly(e.radicand)
        except (UnsupportedError, ValueError):
            return e
        if p and len(p) == 1 and next(iter(p.values())) > 0:
            _s, r, pide, _c = _raiz(p)
            return _raices_de_quebrados(r) if not pide else e
    return e


def _bordes(f: A.Expr, x: str, trace: Trace) -> list[A.Expr]:
    from academic_core.domain.circuits.mathlab.estudio_con_letras import _pide

    if any(isinstance(n, A.Call) and n.name in ("sin", "cos", "tan", "abs") and mvexpr_walk.depends(n, x) for n in mvexpr_walk._walk(f)):
        raise _no("con senos, cosenos o valores absolutos y letras no sé partir la función en tramos")
    return [c for u, _s in _pide(f, x) for c in ceros(u, x, trace)]


def _entornos(letras: list[str]) -> list[dict[str, float]]:
    from academic_core.domain.circuits.mathlab.estudio_con_letras import _numeros

    return [_numeros(letras, i) for i in range(CASOS)]


def _ordena(puntos: list[A.Expr], letras: list[str]) -> list[A.Expr]:
    vivos: list[tuple[A.Expr, list[float]]] = []
    for q in dict.fromkeys(puntos):
        vs = [_valor(q, env) for env in _entornos(letras)]
        if all(v is None for v in vs):
            continue                                        # nunca es un número real
        if None in vs:
            raise _no(f"{_p(q)} es real o no según los números que lleven las letras")
        if not any(all(abs(a - b) < 1e-9 * (1 + abs(a)) for a, b in zip(vs, otros)) for _q, otros in vivos):
            vivos.append((q, vs))
    vivos.sort(key=lambda t: t[1][0])
    for (a, va), (b, vb) in zip(vivos, vivos[1:]):
        if any(u >= v for u, v in zip(va, vb)):
            raise _no(f"cuál va antes, {_p(a)} o {_p(b)}, depende de los números que lleven las letras")
    return [q for q, _v in vivos]


def mapa(f: A.Expr, g: A.Expr, x: str, trace: Trace) -> Mapa:
    """El signo de g en cada tramo del dominio de f."""
    letras = sorted((mvexpr_walk.variables(f) | mvexpr_walk.variables(g)) - {x})
    nulo = isinstance(g, A.Num) and g.value == 0
    cortes = _ordena(_bordes(f, x, trace) + ([] if nulo else ceros(g, x, trace)), letras)
    entornos = _entornos(letras)
    numeros = [[_valor(c, env) for c in cortes] for env in entornos]
    tramos = []
    for k in range(len(cortes) + 1):
        vistos: set[int | None] = set()
        for env, cs in zip(entornos, numeros):
            lo, hi = cs[k - 1] if k else None, cs[k] if k < len(cs) else None
            if lo is None and hi is None:
                prueba = [-7.1, -2.3, -0.4, 0.3, 1.9, 6.7]
            elif lo is None or hi is None:
                prueba = [(hi if lo is None else lo) + (-s if lo is None else s) for s in (0.02, 0.3, 1.1, 2.7, 9.0)]
            else:
                prueba = [lo + s * (hi - lo) for s in (0.02, 0.2, 0.5, 0.8, 0.97)]
            for v in prueba:
                y, d = _valor(f, {**env, x: v}), _valor(g, {**env, x: v})
                vistos.add(None if y is None or d is None else (d > 0) - (d < 0))
        if len(vistos) != 1:
            raise _no("el signo de algún tramo depende de los números que lleven las letras")
        tramos.append(Tramo(k - 1 if k else None, k if k < len(cortes) else None, vistos.pop()))
    dentro = []
    for i, _c in enumerate(cortes):
        existe = {_valor(f, {**env, x: cs[i]}) is not None for env, cs in zip(entornos, numeros)}
        # √0 con decimales puede salir como la raíz de un −1e-17
        dentro.append(existe == {True} or existe != {False} and _valor(limpio(mvexpr_walk.substitute(f, x, cortes[i])), entornos[0]) is not None)
    return Mapa(tuple(cortes), tuple(dentro), tuple(tramos))


def dominio(f: A.Expr, x: str, trace: Trace) -> str:
    return mapa(f, _1, x, trace).donde()


def _derivada(f: A.Expr, x: str) -> A.Expr:
    return reducida(limpio(derive_mv.differentiate(f, x)))


def crecimiento(f: A.Expr, x: str, trace: Trace) -> dict[str, str]:
    d = _derivada(f, x)
    m = mapa(f, d, x, trace)
    trace.regla("estudio.letras.crecimiento", f"f'({x}) = {_p(presentable(d))} puede cambiar de signo en {', '.join(_p(c) for c in m.cortes) or 'ningún punto'}", why="donde f′ > 0 la función crece, y donde f′ < 0 decrece")
    return {"Crece en": m.donde(1), "Decrece en": m.donde(-1)}


def curvatura(f: A.Expr, x: str, trace: Trace) -> dict[str, str]:
    from academic_core.domain.circuits.mathlab.estudio_con_letras import _en

    d = _derivada(_derivada(f, x), x)
    m = mapa(f, d, x, trace)
    trace.regla("estudio.letras.curvatura", f"f''({x}) = {_p(presentable(d))} puede cambiar de signo en {', '.join(_p(c) for c in m.cortes) or 'ningún punto'}", why="donde f″ > 0 la curva se abre hacia arriba, y donde f″ < 0, hacia abajo")
    return {"cóncava hacia arriba (∪) en": m.donde(1), "cóncava hacia abajo (∩) en": m.donde(-1),
            "Puntos de inflexión": "; ".join(f"inflexión en ({_p(m.cortes[k])}, {_p(presentable(limpio(_sin_cuadrados(_en(f, x, m.cortes[k])))))})" for k in m.cambios()) or "ninguno"}


def simetria(f: A.Expr, x: str) -> str:
    vuelta = mvexpr_walk.substitute(f, x, A.Neg(A.Sym(x)))
    letras = sorted(mvexpr_walk.variables(f) - {x})

    def siempre(k: int) -> bool:
        return all((a := _valor(f, {**env, x: v})) == (b := _valor(vuelta, {**env, x: v})) or None not in (a, b) and abs(a - k * b) < 1e-9 * (1 + abs(a)) for env in _entornos(letras) for v in (0.23, 0.9, 1.7, 3.1))
    if any(_valor(e, {**env, x: v}) is not None for e in (f, vuelta) for env in _entornos(letras) for v in (0.23, 1.7)):
        if siempre(1):
            return "par: f(−x) = f(x), simétrica respecto del eje Y"
        if siempre(-1):
            return "impar: f(−x) = −f(x), simétrica respecto del origen"
    return "ni par ni impar"


def cortes(f: A.Expr, x: str, trace: Trace) -> str:
    from academic_core.domain.circuits.mathlab.estudio_con_letras import _en

    letras = sorted(mvexpr_walk.variables(f) - {x})
    fuera = []
    if all(_valor(f, {**env, x: 0.0}) is not None for env in _entornos(letras)):
        fuera.append(f"eje Y en (0, {_p(presentable(reducida(limpio(_sin_cuadrados(limpio(_en(f, x, _CERO)))))))})")
    for c in _ordena(ceros(f, x, trace), letras):
        if all((y := _valor(f, {**env, x: _valor(c, env)})) is not None and abs(y) < 1e-6 for env in _entornos(letras)):
            fuera.append(f"eje X en ({_p(c)}, 0)")
    return "; ".join(fuera) or "ninguno"


def _explota(f: A.Expr, x: str, c: A.Expr, lado: int, letras: list[str]) -> int | None:
    """±1 si f se va a ±∞ al acercarse a c por ese lado; 0 si no; None si por ahí no existe."""
    vistos: set[int | None] = set()
    for env in _entornos(letras):
        a = _valor(c, env)
        ys = [_valor(f, {**env, x: a + lado * h * max(abs(a), 0.1)}) for h in (1e-2, 1e-4, 1e-6)]
        if None in ys:
            vistos.add(None)
            continue
        d1, d2 = ys[1] - ys[0], ys[2] - ys[1]               # un logaritmo sube siempre lo mismo; un polo, cada vez más; lo que tiene límite, cada vez menos
        vistos.add((1 if d2 > 0 else -1) if abs(d2) > 1e-3 * (1 + abs(ys[0])) and d1 * d2 > 0 and abs(d2) > 0.5 * abs(d1) else 0)
    if len(vistos) != 1:
        raise _no("hacia dónde se va cerca de una asíntota depende de los números que lleven las letras")
    return vistos.pop()


def _por_grados(p: P.Polynomial, x: str) -> dict[int, P.Polynomial]:
    out: dict[int, P.Polynomial] = {}
    for mono, c in p.items():
        out.setdefault(P.mono_exp(mono, x), {})[tuple((v, k) for v, k in mono if v != x)] = c
    return out


def _recta(n: P.Polynomial, d: P.Polynomial, x: str) -> A.Expr | None:
    """La recta a la que se acerca n/d lejos del origen; None si no hay."""
    if not n:
        return _CERO
    a, b = _por_grados(n, x), _por_grados(d, x)
    g, h = max(a), max(b)
    if g < h:
        return _CERO
    q = lambda i, j: reducida(A.Div(P.ordenado(a.get(i, {})) if a.get(i) else _CERO, P.ordenado(b[j])))  # noqa: E731
    if g == h:
        return q(g, h)
    if g > h + 1:
        return None
    m = q(g, h)
    menos = A.Mul(m, P.ordenado(b[h - 1])) if h and b.get(h - 1) else _CERO
    k = reducida(A.Div(A.Sub(P.ordenado(a[g - 1]) if a.get(g - 1) else _CERO, menos), P.ordenado(b[h])))
    mx = A.Sym(x) if m == _1 else A.Mul(m, A.Sym(x))
    return mx if k == _CERO else A.Sub(mx, k.arg) if isinstance(k, A.Neg) else A.Add(mx, k)


def lejos(f: A.Expr, x: str, hacia: int) -> A.Expr | None:
    """La asíntota horizontal u oblicua en ±∞, con potencias de x y una sola e^u."""
    exps: dict[A.Expr, None] = {}

    def tapa(n: A.Expr) -> A.Expr:
        u = n.args[0] if isinstance(n, A.Call) and n.name == "exp" else n.exponent if isinstance(n, A.Pow) and isinstance(n.base, A.Const) and n.base.name == "e" else None
        if not mvexpr_walk.depends(n, x) or u is None:
            if isinstance(n, (A.Add, A.Sub, A.Mul, A.Div)):
                return type(n)(tapa(n.left), tapa(n.right))
            return A.Neg(tapa(n.arg)) if isinstance(n, A.Neg) else A.Pow(tapa(n.base), n.exponent) if isinstance(n, A.Pow) else n
        if isinstance(u, A.Neg):
            return A.Div(_1, tapa(A.Call("exp", (u.arg,))))
        exps[u] = None
        return A.Sym("zz")

    try:
        t = reducida(tapa(f))
        if len(exps) > 1:
            raise _NoEs
        n, d = _lee(t, [])
        (_kn, fn), (_kd, fd) = _parte(n, sorted(mvexpr_walk.variables(t))), _parte(d, sorted(mvexpr_walk.variables(t)))
    except _NoEs:
        raise _no("no sé a qué se acerca la función lejos del origen con esas letras") from None
    del fn, fd
    if exps:
        (u,), letras = exps, sorted(mvexpr_walk.variables(f) - {x})
        crece = {(v := _valor(u, {**env, x: hacia * 1e4})) is not None and v > 0 for env in _entornos(letras)}
        if len(crece) != 1:
            raise _no("si la exponencial crece o se apaga depende de los números que lleven las letras")
        a, b = _por_grados(n, "zz"), _por_grados(d, "zz")
        if crece.pop():                                     # manda la potencia más alta de e^u
            if max(a) != max(b):
                return _CERO if max(a) < max(b) else None
            n, d = a[max(a)], b[max(b)]
        else:                                               # e^u se apaga: mandan las más bajas
            if min(a) != min(b):
                return _CERO if min(a) > min(b) else None
            n, d = a[min(a)], b[min(b)]
    return _recta(n, d, x)


def asintotas(f: A.Expr, x: str, trace: Trace) -> str:
    letras = sorted(mvexpr_walk.variables(f) - {x})
    fuera = []
    for c in _ordena(_bordes(f, x, trace), letras):
        for lado, por in ((-1, "izquierda"), (1, "derecha")):
            if s := _explota(f, x, c, lado, letras):
                fuera.append(f"vertical {x} = {_p(c)} (por la {por} → {'+∞' if s > 0 else '−∞'})")
    m = mapa(f, _1, x, trace)
    for hacia, t in ((1, m.tramos[-1]), (-1, m.tramos[0])):
        if t.signo is None:                                 # por ahí no existe
            continue
        r = lejos(f, x, hacia)
        if r is None:
            continue
        for env in _entornos(letras)[:4]:                   # la distancia a la recta tiene que ir a 0
            ds = [abs(a - b) for v in (1e2, 1e4) if None not in ((a := _valor(f, {**env, x: hacia * v})), (b := _valor(r, {**env, x: hacia * v})))]
            if len(ds) == 2 and ds[1] > 1e-2 * (1 + ds[0]):
                raise _no("la asíntota no ha pasado la comprobación con números en las letras")
        plana = not mvexpr_walk.depends(r, x)
        fuera.append(f"{'horizontal' if plana else 'oblicua'} y = {_p(r)} en {'+∞' if hacia > 0 else '−∞'}")
    trace.regla("estudio.letras.asintotas", "; ".join(fuera) or "no hay ninguna", why="verticales donde se anula un denominador o un logaritmo se queda sin nada; lejos del origen mandan los términos de grado más alto")
    return "; ".join(fuera) or "ninguna"


__all__ = ["asintotas", "cortes", "crecimiento", "curvatura", "dominio", "simetria"]
