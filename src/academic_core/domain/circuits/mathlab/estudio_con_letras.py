"""Dominio y extremos de una función con letras: √(x − a), a·x² + b·x + c, A·x·e^(−kx).

Los extremos salen de f′ = 0, factor a factor, y se clasifican probando la función a los dos lados con números positivos en las
letras. Si el tipo cambia de unos números a otros no se contesta. El dominio, solo cuando hay una raíz, un logaritmo o un
denominador. Lo demás (crecimiento, curvatura, asíntotas, cortes) está en ``tramos_con_letras``.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import derive_mv, desigualdad_con_letras, mvexpr_evaluacion_especiales, mvexpr_parser, mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.cuasipolinomios import limpio
from academic_core.domain.circuits.mathlab.fracciones_con_letras import _lee, _NoEs, _parte, presentable, reducida
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError, UnsupportedError

_CERO = A.Num(Fraction(0))
_p = mvexpr_presentacion.pretty
_valor = mvexpr_evaluacion_especiales.valor_real


def _numeros(letras: list[str], i: int) -> dict[str, float]:
    return {v: 0.35 + ((0.6180339887 * (i + 1) * (j + 3)) % 1) * 2.4 for j, v in enumerate(letras)}


def _factores(e: A.Expr, x: str) -> list[A.Expr]:
    """Los factores del numerador que llevan x; e^u no se anula nunca y no cuenta."""
    tapados: dict[A.Expr, str] = {}

    def tapa(n: A.Expr) -> A.Expr:
        if isinstance(n, A.Call) and n.name == "exp" or isinstance(n, A.Pow) and isinstance(n.base, A.Const):
            exponente = n.args[0] if isinstance(n, A.Call) else n.exponent
            if isinstance(exponente, A.Neg):                # e^(−u) = 1/e^u: que no parezcan dos cosas distintas
                return A.Div(A.Num(Fraction(1)), tapa(A.Call("exp", (exponente.arg,))))
            return A.Sym(tapados.setdefault(n, f"zz{len(tapados)}"))
        if isinstance(n, (A.Add, A.Sub, A.Mul, A.Div)):
            return type(n)(tapa(n.left), tapa(n.right))
        if isinstance(n, A.Neg):
            return A.Neg(tapa(n.arg))
        if isinstance(n, A.Pow):
            return A.Pow(tapa(n.base), n.exponent)
        return n

    t = tapa(e)
    n = _lee(t, [])[0]
    if not n:
        raise UnsupportedError("la derivada es 0 en todas partes: no hay extremos")
    fs = [q for q, v in _parte(n, sorted(mvexpr_walk.variables(t)))[1].items() if v and q not in map(A.Sym, tapados.values())]
    if any(set(tapados.values()) & mvexpr_walk.variables(q) for q in fs):
        raise UnsupportedError("no sé resolver f′ = 0 con esas letras: dales un número")
    return [q for q in fs if x in mvexpr_walk.variables(q)]


def _de_e(u: A.Expr) -> A.Expr | None:
    """k si u es e^k, 1/e^k o e: su logaritmo."""
    if isinstance(u, A.Div) and u.left == A.Num(Fraction(1)):
        k = _de_e(u.right)
        return None if k is None else limpio(A.Neg(k))
    if isinstance(u, A.Const) and u.name == "e":
        return A.Num(Fraction(1))
    if isinstance(u, A.Call) and u.name == "exp":
        return u.args[0]
    if isinstance(u, A.Root) and (k := _de_e(u.radicand)) is not None:
        return limpio(A.Div(k, A.Num(Fraction(u.degree))))
    return u.exponent if isinstance(u, A.Pow) and isinstance(u.base, A.Const) and u.base.name == "e" else None


def _en(f: A.Expr, x: str, a: A.Expr) -> A.Expr:
    """f(a), con las cuentas hechas también dentro de e^… y ln …"""
    def exp(k: A.Expr) -> A.Expr:
        menos = isinstance(k, A.Neg)
        u = k.arg if menos else k
        if isinstance(u, A.Call) and u.name == "ln":        # e^(ln b) = b
            return A.Div(A.Num(Fraction(1)), u.args[0]) if menos else u.args[0]
        return limpio(A.Pow(A.Const("e"), k))

    def dentro(n: A.Expr) -> A.Expr:
        if isinstance(n, (A.Add, A.Sub, A.Mul, A.Div)):
            return type(n)(dentro(n.left), dentro(n.right))
        if isinstance(n, A.Neg):
            return A.Neg(dentro(n.arg))
        if isinstance(n, A.Pow):
            k = reducida(limpio(n.exponent))
            if isinstance(n.base, A.Const) and n.base.name == "e":
                return exp(k)
            return limpio(A.Pow(dentro(n.base), k))
        if isinstance(n, A.Root):
            return limpio(A.Root(n.degree, reducida(limpio(dentro(n.radicand)))))
        if isinstance(n, A.Call):
            args = tuple(reducida(limpio(dentro(u))) for u in n.args)
            if n.name == "ln" and (k := _de_e(args[0])) is not None:
                return k
            return exp(args[0]) if n.name == "exp" else limpio(A.Call(n.name, args))
        return n

    return presentable(limpio(dentro(mvexpr_walk.substitute(f, x, a))))


def _tipo(f: A.Expr, x: str, donde: A.Expr, letras: list[str]) -> str | None:
    """Mirando la función a los dos lados con números en las letras; None si no siempre sale lo mismo."""
    vistos: set[str] = set()
    for i in range(12):
        env = _numeros(letras, i)
        a = _valor(donde, env)
        if a is None:
            continue
        h = 1e-3 * max(abs(a), 0.1)
        y, izq, der = (_valor(f, {**env, x: v}) for v in (a, a - h, a + h))
        if None in (y, izq, der):
            continue
        vistos.add("máximo" if y > izq and y > der else "mínimo" if y < izq and y < der else "")
    return vistos.pop() if len(vistos) == 1 else None


def _a_trozos(e: A.Expr, x: str) -> list[A.Expr]:
    from academic_core.domain.circuits.mathlab.tramos_con_letras import _trozos

    return _trozos(e, x)


def _con_letras_positivas(e: A.Expr) -> A.Expr:
    from academic_core.domain.circuits.mathlab.tramos_con_letras import _sin_cuadrados

    return _sin_cuadrados(e)


def _onda(f: A.Expr, x: str) -> tuple[list[str], list[str]] | None:
    """A·sen(ω·x + φ) + C: los máximos y los mínimos se repiten en cada vuelta. None si f no es eso."""
    from academic_core.domain.circuits.mathlab.cuasipolinomios import _lineal

    ondas = {n for n in mvexpr_walk._walk(f) if isinstance(n, A.Call) and n.name in ("sin", "cos") and mvexpr_walk.depends(n, x)}
    if len(ondas) != 1:
        return None
    (o,) = ondas
    dentro, fuera = _lineal(o.args[0], x), _lineal(_cambia_onda(f, o), "zz")
    if dentro is None or fuera is None or mvexpr_walk.depends(fuera[0], x) or mvexpr_walk.depends(fuera[1], x):
        return None
    (w, fase), (a, c) = dentro, fuera
    letras = sorted(mvexpr_walk.variables(f) - {x})
    signos = {(_valor(a, e) or 0) > 0 for e in (_numeros(letras, i) for i in range(12))}
    if len(signos) != 1:
        return None
    medio = A.Div(A.Const("pi"), A.Num(Fraction(2)))
    arriba, abajo = (medio, A.Neg(medio)) if o.name == "sin" else (_CERO, A.Const("pi"))
    if not signos.pop():
        arriba, abajo = abajo, arriba
    alto = A.Neg(a) if isinstance(limpio(a), A.Neg) else a
    salen = []
    for tipo, u, y in (("máximo", arriba, A.Add(c, alto)), ("mínimo", abajo, A.Sub(c, alto))):
        vuelta = A.Mul(A.Mul(A.Num(Fraction(2)), A.Const("pi")), A.Sym("n"))
        numerador = limpio(A.Sub(A.Add(u, vuelta), fase))
        donde = f"({_p(numerador)})/{_p(w)}" if w != A.Num(Fraction(1)) and isinstance(numerador, A.Add | A.Sub) else _p(limpio(A.Div(numerador, w)))
        salen.append(f"{tipo} relativo en ({donde}, {_p(presentable(limpio(y)))})")
    return salen, ["Con n entero cualquiera", f"Se toma{'n' if len(letras) > 1 else ''} {', '.join(letras)} > 0"]


def _cambia_onda(f: A.Expr, onda: A.Expr) -> A.Expr:
    from academic_core.domain.circuits.mathlab.estudio_diferenciabilidad import _mapea

    return _mapea(f, lambda n: A.Sym("zz") if n == onda else n)


def extremos(f: A.Expr, x: str, trace: Trace) -> tuple[list[str], list[str]]:
    """(«máximo relativo en (L/2, L²/4)»…, condiciones)."""
    from academic_core.domain.circuits.mathlab.calculadoras_ecuaciones import _despeja

    d = limpio(derive_mv.differentiate(f, x))
    trace.regla("estudio.letras.derivada", f"f'({x}) = {_p(presentable(d))}", why="en un extremo relativo, si hay derivada, vale 0")
    if (onda := _onda(f, x)) is not None:
        return onda
    try:
        factores = _factores(d, x)
    except (_NoEs, UnsupportedError):                       # con raíces o logaritmos: los factores del numerador, tal cual
        from academic_core.domain.circuits.mathlab.limite_con_letras import _fraccion

        try:
            _pide(f, x)                                     # sin saber dónde existe no se dice que no haya extremos
            factores = _a_trozos(_fraccion(reducida(d))[0], x)
        except AcademicCoreError:
            raise UnsupportedError("no sé resolver f′ = 0 con esas letras: dales un número") from None
    letras = sorted(mvexpr_walk.variables(f) - {x})
    puntos: list[A.Expr] = []
    condiciones: list[str] = []
    for q in factores:
        r = _despeja(q, x, trace)
        if r is None or not isinstance(r[0], list):
            raise UnsupportedError("no sé resolver f′ = 0 con esas letras: dales un número")
        puntos += [mvexpr_parser.parse(t.split(" = ", 1)[1]) for t in r[0]]
        condiciones += [c for c in r[2] if "≠" in c]
    fuera = []
    if grado_dos := _parabola(f, x):
        a, xv = grado_dos
        yv = _p(presentable(reducida(limpio(mvexpr_walk.substitute(f, x, xv)))))
        if (k := _valor(a, {})) is not None:
            return [f"{'mínimo' if k > 0 else 'máximo'} relativo en ({_p(xv)}, {yv})"], condiciones
        menos = isinstance(a, A.Neg)
        return [f"en ({_p(xv)}, {yv}): {'máximo' if menos else 'mínimo'} si {_p(a.arg if menos else a)} > 0 y {'mínimo' if menos else 'máximo'} si {_p(a.arg if menos else a)} < 0"], []
    for a in puntos:
        if all((v := _valor(a, env)) is None or _valor(f, {**env, x: v}) is None for env in (_numeros(letras, i) for i in range(12))):
            continue                                        # no es real, o ahí la función no existe
        tipo = _tipo(f, x, a, letras)
        if tipo is None:
            raise UnsupportedError(f"en {x} = {_p(a)} el tipo depende de los números que lleven las letras: dales un valor")
        if tipo:
            fuera.append(f"{tipo} relativo en ({_p(presentable(limpio(_con_letras_positivas(a))))}, {_p(presentable(limpio(_con_letras_positivas(_en(f, x, a)))))})")
    condiciones.append(f"Se toma{'n' if len(letras) > 1 else ''} {', '.join(letras)} > 0")
    return fuera or ["ninguno"], condiciones


def _parabola(f: A.Expr, x: str) -> tuple[A.Expr, A.Expr] | None:
    from academic_core.domain.circuits.mathlab.primitivas_con_letras import _coeficientes

    c = _coeficientes(f, x)
    if not c or max(c) != 2 or not c[2]:
        return None
    a = P.ordenado(c[2])
    b = P.ordenado(c[1]) if c.get(1) else _CERO
    return a, presentable(reducida(A.Neg(A.Div(b, A.Mul(A.Num(Fraction(2)), a)))))


def _pide(f: A.Expr, x: str) -> list[tuple[A.Expr, str]]:
    """Lo que tiene que cumplirse para que f exista: (u, «>=»), (u, «>») o (u, «≠»)."""
    out: list[tuple[A.Expr, str]] = []
    for n in mvexpr_walk._walk(f):
        if isinstance(n, A.Root) and n.degree % 2 == 0 and mvexpr_walk.depends(n.radicand, x):
            out.append((n.radicand, ">="))
        elif isinstance(n, A.Call) and n.name in ("ln", "log", "log10") and mvexpr_walk.depends(n.args[0], x):
            out.append((n.args[0], ">"))
        elif isinstance(n, A.Div) and mvexpr_walk.depends(n.right, x):
            out.append((n.right, "≠"))
        elif isinstance(n, A.Pow) and mvexpr_walk.depends(n.base, x) and (_valor(n.exponent, {}) is None or _valor(n.exponent, {}) != int(_valor(n.exponent, {})) or _valor(n.exponent, {}) < 0):
            raise UnsupportedError("no sé dar el dominio de esa potencia con letras: dales un número")
        elif isinstance(n, A.Call) and n.name not in ("exp", "sin", "cos", "abs", "atan", "sinh", "cosh", "tanh") and mvexpr_walk.depends(n, x):
            raise UnsupportedError(f"no sé dar el dominio de {n.name} con letras: dales un número")
    # 1/√u: u > 0
    juntos = [(u.radicand, ">") if s == "≠" and isinstance(u, A.Root) and u.degree == 2 else (u, s) for u, s in out]
    return [(u, s) for i, (u, s) in enumerate(juntos) if (u, s) not in juntos[:i] and not (s == ">=" and (u, ">") in juntos)]


def dominio(f: A.Expr, x: str, trace: Trace) -> list[str]:
    from academic_core.domain.circuits.mathlab.calculadoras_ecuaciones import _despeja

    pide = _pide(f, x)
    if not pide:
        return ["ℝ"]
    if len(pide) > 1:
        raise UnsupportedError("hay varias condiciones a la vez y con letras no sé juntarlas: dales un número")
    (u, signo), = pide
    trace.regla("estudio.letras.dominio", f"Hace falta {_p(u)} {signo.replace('>=', '≥')} {0}", why={"≠": "no se puede dividir entre 0", ">=": "la raíz cuadrada pide algo que no sea negativo", ">": "el logaritmo pide algo positivo"}[signo])
    if signo != "≠":
        cs = desigualdad_con_letras.casos(u, _CERO, signo, x, trace)
        ok, detalle = desigualdad_con_letras.comprueba(cs, [(u, _CERO, signo)], x)
        if not ok:
            raise UnsupportedError(f"no se ha podido comprobar el dominio: {detalle}")
        return desigualdad_con_letras.escribe(cs, x)
    r = _despeja(u, x, trace)
    if r is None or not isinstance(r[0], list):
        raise UnsupportedError("no sé cuándo es 0 el denominador con esas letras: dales un número")
    reales = [c for c in r[2] if "eales" in c]
    letras = sorted(mvexpr_walk.variables(u) - {x})
    if reales and not any(_valor(mvexpr_parser.parse(t.split(" = ", 1)[1]), {v: k * (-1) ** (i >> j) for j, (v, k) in enumerate(_numeros(letras, i).items())}) is not None for t in r[0] for i in range(24)):
        return [f"ℝ (si {_p(presentable(limpio(mvexpr_walk.substitute(u, x, _CERO))))} ≠ 0)"]                       # x² + a²: nunca es 0
    donde = " y ".join(t.replace(" = ", " ≠ ") for t in r[0])
    return [donde + (f" ({'; '.join(r[2])})" if reales else "")]


def estudia(f: A.Expr, x: str, pide: str, trace: Trace) -> tuple[dict[str, str], list[str]]:
    """Lo que se sepa decir, con lo pedido delante; si lo pedido no sale, se dice por qué. ``pide`` lleva los comienzos de las filas separados por «|»."""
    from academic_core.domain.circuits.mathlab import recorrido_con_letras as R
    from academic_core.domain.circuits.mathlab import tramos_con_letras as T

    letras = sorted(mvexpr_walk.variables(f) - {x})
    positivas = f"Se toma{'n' if len(letras) > 1 else ''} {', '.join(letras)} > 0"

    def el_dominio():
        try:
            general = "; ".join(dominio(f, x, trace))
            try:
                if not general.startswith("ℝ") and T.dominio(f, x, trace) == "ℝ":
                    return {"Dominio": f"ℝ con {', '.join(letras)} > 0; en general, {general}"}, []
            except UnsupportedError:
                pass
            return {"Dominio": general}, []
        except UnsupportedError:                            # varias condiciones a la vez: con las letras positivas
            return {"Dominio": T.dominio(f, x, trace)}, [positivas]

    def los_extremos():
        textos, condiciones = extremos(f, x, trace)
        return {"Extremos relativos": "; ".join(textos)}, condiciones

    partes = (
        (("dominio",), el_dominio),
        (("simetría",), lambda: ({"Simetría": T.simetria(f, x)}, [])),
        (("cortes",), lambda: ({"Cortes": T.cortes(f, x, trace)}, [positivas])),
        (("asíntotas",), lambda: ({"Asíntotas": T.asintotas(f, x, trace)}, [positivas])),
        (("crece", "decrece"), lambda: (T.crecimiento(f, x, trace), [positivas])),
        (("extremos",), los_extremos),
        (("recorrido",), lambda: ({"Recorrido": R.recorrido(f, x, trace)}, [positivas])),
        (("cóncava", "puntos de inflexión"), lambda: (T.curvatura(f, x, trace), [positivas])),
    )
    quiere = tuple(q for q in pide.split("|") if q)
    fuera: dict[str, str] = {}
    avisos: list[str] = []
    faltan: list[str] = []
    fallo: AcademicCoreError | None = None
    for nombres, hace in partes:
        antes = len(trace.steps)
        try:
            filas, condiciones = hace()
        except AcademicCoreError as exc:
            if set(nombres) & set(quiere):
                raise
            fallo = fallo or exc
            faltan.append({"crece": "el crecimiento", "cóncava": "la curvatura", "dominio": "el dominio", "recorrido": "el recorrido"}.get(nombres[0], f"l{'a' if nombres[0] == 'asíntotas' else 'o'}s {nombres[0]}"))
            del trace.steps[antes:]
            continue
        fuera |= filas
        avisos += condiciones
    if quiere and not any(k.lower().startswith(quiere) for k in fuera):
        raise UnsupportedError(f"con letras no sé dar {' ni '.join(quiere)}: dales un número")
    if set(fuera) <= {"Simetría"} and fallo is not None:
        raise fallo
    if quiere:
        fuera = dict(sorted(fuera.items(), key=lambda t: not t[0].lower().startswith(quiere)))
    if faltan:
        avisos.append(f"Con esas letras no ha salido: {', '.join(faltan)}")
    return fuera, list(dict.fromkeys(avisos))


__all__ = ["dominio", "estudia", "extremos"]
