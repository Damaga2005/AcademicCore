# SPDX-License-Identifier: MIT
"""Variables y procesos aleatorios discretos, en el bloque escindido de ``procesos.py``.

Spec: MATH_LAB ML-9 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``procesos_va.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: VA, lee_va, esperanza, ProcesoVA, proceso_va.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import probabilidad as P
from academic_core.domain.circuits.mathlab.procesos_base import _error, _no
from academic_core.domain.circuits.mathlab.trace import Trace


@dataclass
class VA:
    nombre: str
    tipo: str                 # "uniforme", "discreta", "normal", "densidad"
    datos: dict = field(default_factory=dict)

    def muestra(self, g) -> float:
        if self.tipo == "uniforme":
            a, b = float(self.datos["a"]), float(self.datos["b"])
            return a + (b - a) * g.uniforme()
        if self.tipo == "discreta":
            i = g.eleccion([float(q) for q in self.datos["p"]])
            return float(self.datos["valores"][i])
        if self.tipo == "normal":
            return float(self.datos["mu"]) + math.sqrt(float(self.datos["var"])) * P.normal_std(g)
        raise _no("muestreo de esta variable")


def lee_va(nombre: str, spec) -> VA:
    if isinstance(spec, dict):
        tipo = str(spec.get("tipo", "uniforme")).lower()
        if tipo == "uniforme":
            return VA(nombre, "uniforme", {"a": mx.parse(str(spec["a"])), "b": mx.parse(str(spec["b"]))})
        if tipo == "discreta":
            vals = [mx.parse(str(v)) for v in spec["valores"]]
            ps = [P.fraccion(q, "p") for q in spec["p"]]
            if sum(ps, Fraction(0)) != 1:
                raise _error("BAD_INPUT", f"las probabilidades de {nombre} no suman 1")
            return VA(nombre, "discreta", {"valores": vals, "p": ps})
        if tipo == "normal":
            return VA(nombre, "normal", {"mu": P.fraccion(spec.get("mu", 0), "μ"),
                                         "var": P.fraccion(spec.get("var", spec.get("sigma2", 1)), "σ²")})
    raise _error("BAD_INPUT", f"variable «{nombre}»: tipo uniforme, discreta o normal")


def _momento_normal(mu: Fraction, var: Fraction, k: int) -> Fraction:
    m = [Fraction(1), mu]
    for j in range(2, k + 1):
        m.append(mu * m[j - 1] + (j - 1) * var * m[j - 2])
    return m[k]


def esperanza(g: mx.Expr, v: VA, trace: Trace) -> mx.Expr:
    """``E_v[g]`` exacto (las demás letras quedan como parámetros)."""
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as PO
    from academic_core.domain.circuits.mathlab import va_expresiones

    if not mx.depends(g, v.nombre):
        return g
    if v.tipo == "discreta":
        total: mx.Expr = mx.ZERO
        for val, q in zip(v.datos["valores"], v.datos["p"]):
            total = mx.Add(total, mx.Mul(mx.num(q), mx.substitute(g, v.nombre, val)))
        return va_expresiones.simplifica(total)
    if v.tipo == "uniforme":
        a, b = v.datos["a"], v.datos["b"]
        integral = va_expresiones.integra(_expande_trig(g), v.nombre, a, b)
        return va_expresiones.simplifica(mx.Div(integral, mx.Sub(b, a)))
    if v.tipo == "normal":
        try:
            pol = PO.as_poly(g)
        except Exception:  # noqa: BLE001
            raise _no(f"E sobre la normal {v.nombre} solo para polinomios en {v.nombre}") from None
        grado = PO.degree_in(pol, v.nombre)
        total = mx.ZERO
        for k in range(grado, -1, -1):
            # coeficiente de v^k: derivar k veces y evaluar en 0, dividido por k!
            from academic_core.domain.circuits.mathlab import derive_mv as D

            c = g
            for _ in range(k):
                c = D.differentiate(c, v.nombre)
            c = mx.substitute(c, v.nombre, mx.ZERO)
            total = mx.Add(total, mx.Mul(mx.num(_momento_normal(v.datos["mu"], v.datos["var"], k)
                                                / math.factorial(k)), c))
        return va_expresiones.simplifica(total)
    raise _no(f"tipo de variable «{v.tipo}»")


def _expande_trig(g: mx.Expr) -> mx.Expr:
    """``cos(a)·cos(b)`` → ``½[cos(a − b) + cos(a + b)]`` (y seno con seno, seno con
    coseno), que el integrador de ML-2 sí sabe hacer."""
    if isinstance(g, (mx.Add, mx.Sub)):
        return type(g)(_expande_trig(g.left), _expande_trig(g.right))
    if isinstance(g, mx.Neg):
        return mx.Neg(_expande_trig(g.arg))
    if isinstance(g, mx.Div):
        return mx.Div(_expande_trig(g.left), g.right)
    if not isinstance(g, (mx.Mul, mx.Pow)):
        return g
    factores: list[mx.Expr] = []

    def plano(x):
        if isinstance(x, mx.Mul):
            plano(x.left)
            plano(x.right)
        elif isinstance(x, mx.Pow) and mx.exact_value(x.exponent) is not None and \
                Fraction(mx.exact_value(x.exponent)).denominator == 1 and \
                2 <= mx.exact_value(x.exponent) <= 6 and isinstance(x.base, mx.Call) and \
                x.base.name in ("cos", "sin", "sen"):
            for _ in range(int(mx.exact_value(x.exponent))):
                factores.append(x.base)
        else:
            factores.append(x)
    plano(g)
    trig = [f for f in factores if isinstance(f, mx.Call) and f.name in ("cos", "sin", "sen")]
    if len(trig) < 2:
        return g
    resto = [f for f in factores if f not in trig or factores.count(f) and False]
    resto = []
    usados = 0
    for f in factores:
        if isinstance(f, mx.Call) and f.name in ("cos", "sin", "sen") and usados < 2:
            usados += 1
            continue
        resto.append(f)
    u, w = trig[0], trig[1]
    a, b = u.args[0], w.args[0]
    nu, nw = ("sin" if u.name == "sen" else u.name), ("sin" if w.name == "sen" else w.name)
    medio = mx.num(Fraction(1, 2))
    if nu == "cos" and nw == "cos":
        prod = mx.Mul(medio, mx.Add(mx.Call("cos", (mx.Sub(a, b),)), mx.Call("cos", (mx.Add(a, b),))))
    elif nu == "sin" and nw == "sin":
        prod = mx.Mul(medio, mx.Sub(mx.Call("cos", (mx.Sub(a, b),)), mx.Call("cos", (mx.Add(a, b),))))
    else:
        s_, c_ = (a, b) if nu == "sin" else (b, a)
        prod = mx.Mul(medio, mx.Add(mx.Call("sin", (mx.Add(s_, c_),)), mx.Call("sin", (mx.Sub(s_, c_),))))
    r: mx.Expr = prod
    for f in resto:
        r = mx.Mul(f, r)
    return _expande_trig(_distribuye(r))


def _distribuye(e: mx.Expr) -> mx.Expr:
    if isinstance(e, mx.Mul):
        l, r = _distribuye(e.left), _distribuye(e.right)
        if isinstance(r, (mx.Add, mx.Sub)):
            return type(r)(_distribuye(mx.Mul(l, r.left)), _distribuye(mx.Mul(l, r.right)))
        if isinstance(l, (mx.Add, mx.Sub)):
            return type(l)(_distribuye(mx.Mul(l.left, r)), _distribuye(mx.Mul(l.right, r)))
        return mx.Mul(l, r)
    if isinstance(e, (mx.Add, mx.Sub)):
        return type(e)(_distribuye(e.left), _distribuye(e.right))
    if isinstance(e, mx.Neg):
        return mx.Neg(_distribuye(e.arg))
    return e


@dataclass
class ProcesoVA:
    expr: mx.Expr
    media: mx.Expr
    R: mx.Expr                       # R(t1, t2)
    R_tau: mx.Expr | None            # R(τ) si es estacionario en sentido amplio
    estacionario: bool
    motivo: str
    potencia: mx.Expr | None = None


def proceso_va(expr: str, variables: dict, t: str = "t", trace: Trace | None = None,
               semilla: int = 20261007) -> ProcesoVA:
    """``X(t) = expr`` con las variables aleatorias de ``variables`` (independientes)."""
    from academic_core.domain.circuits.mathlab import va_expresiones

    trace = trace if trace is not None else Trace()
    X = mx.parse(expr)
    vas = [lee_va(n, s) for n, s in variables.items()]
    trace.hipotesis("proceso.independencia", "las variables " + ", ".join(v.nombre for v in vas)
                    + " son independientes entre sí", "se asume")
    libres = mx.variables(X) - {t} - {v.nombre for v in vas}
    media = X
    for v in vas:
        media = esperanza(media, v, trace)
    media = va_expresiones.simplifica(media)
    trace.regla("proceso.media", f"E[X({t})] = {mx.text(media)}",
                why="se integra la expresión respecto a cada variable aleatoria con su ley")
    X1 = mx.substitute(X, t, mx.Sym("t1"))
    X2 = mx.substitute(X, t, mx.Sym("t2"))
    R = mx.Mul(X1, X2)
    for v in vas:
        R = esperanza(R, v, trace)
    R = va_expresiones.simplifica(_expande_trig(_distribuye(va_expresiones.simplifica(R))))
    trace.regla("proceso.autocorrelacion", f"R(t1, t2) = E[X(t1)·X(t2)] = {mx.text(R)}",
                why="producto de dos instantes y esperanza respecto a las variables")
    # decidir: media constante y R(t + τ, t) sin t, comprobado numéricamente
    pruebas_p = {n: 0.7 + 0.31 * i for i, n in enumerate(sorted(libres))}
    medias = [mx.valor_real(media, {**pruebas_p, t: tv}) for tv in (0.0, 0.37, 1.9, 4.2)]
    media_cte = all(m is not None and abs(m - medias[0]) < 1e-9 for m in medias)
    Rv = {}
    for tau in (0.0, 0.53):
        Rv[tau] = [mx.valor_real(R, {**pruebas_p, "t1": tv + tau, "t2": tv})
                   for tv in (0.0, 0.41, 1.3, 3.7)]
    R_dep = all(all(x is not None and abs(x - vs[0]) < 1e-9 for x in vs) for vs in Rv.values())
    est = media_cte and R_dep
    if est:
        R_tau = va_expresiones.simplifica(mx.substitute(mx.substitute(R, "t1", mx.Sym("τ")), "t2", mx.ZERO))
        motivo = "la media no depende de t y R(t + τ, t) solo depende de τ"
        potencia = va_expresiones.simplifica(mx.substitute(R_tau, "τ", mx.ZERO))
        trace.regla("proceso.estacionario", f"estacionario en sentido amplio: R(τ) = "
                                            f"{mx.text(R_tau)}; potencia R(0) = {mx.text(potencia)}")
    else:
        R_tau = None
        potencia = None
        motivo = ("la media depende de t" if not media_cte else
                  "R(t + τ, t) depende de t, no solo de τ")
        trace.regla("proceso.no_estacionario", f"no es estacionario en sentido amplio: {motivo}")
    # segundo camino: simulación sembrada de E[X(t)] y E[X(t1)X(t2)]
    t1v, t2v = 0.8, 0.3
    if not any(v.tipo not in ("uniforme", "discreta", "normal") for v in vas):
        def valores(g):
            env = dict(pruebas_p)
            for v in vas:
                d = dict(v.datos)
                if v.tipo == "uniforme":
                    a = float(mx.valor_real(d["a"], env))
                    b = float(mx.valor_real(d["b"], env))
                    env[v.nombre] = a + (b - a) * g.uniforme()
                elif v.tipo == "discreta":
                    i = g.eleccion([float(q) for q in d["p"]])
                    env[v.nombre] = float(mx.valor_real(d["valores"][i], env))
                else:
                    env[v.nombre] = v.muestra(g)
            return env

        def prod(g):
            env = valores(g)
            return float(mx.valor_real(X, {**env, t: t1v})) * float(mx.valor_real(X, {**env, t: t2v}))
        sim = P.simula(prod, 20000, semilla)
        objetivo = float(mx.valor_real(R, {**pruebas_p, "t1": t1v, "t2": t2v}))
        if not sim.dentro(objetivo, 5):
            raise _error("DISCREPANT", f"R({t1v}, {t2v}) = {objetivo} y la simulación "
                                       f"{sim.texto()}")
        trace.verificacion("proceso.simulacion", f"R({t1v}, {t2v}) = {objetivo:.6g}; simulación "
                                                 f"sembrada {sim.texto()}"
                           + (f" (con {', '.join(f'{k} = {v:.4g}' for k, v in pruebas_p.items())})"
                              if pruebas_p else ""))
    return ProcesoVA(X, media, R, R_tau, est, motivo, potencia)
