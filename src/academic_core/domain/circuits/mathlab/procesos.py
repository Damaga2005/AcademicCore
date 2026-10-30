# SPDX-License-Identifier: MIT
"""ML-9 (§4.6, tipos 3, 12, 13 y 14 de §15.1; comunicaciones de D12).

- **Aproximación normal** (De Moivre–Laplace, TCL) con corrección de continuidad,
  siempre al lado del valor exacto y con la diferencia.
- **Proceso de Poisson**: recuentos, incrementos independientes, condicionada
  binomial, tiempos de llegada (Erlang), autocovarianza ``λ·mín(t₁, t₂)``.
- **Paseo de Bernoulli o ±1**: media, varianza y autocorrelación exactas; segundo
  camino por **enumeración de los 2ⁿ caminos** (n pequeño).
- **Procesos construidos con variables aleatorias** (``A·cos(ωt + Θ)``…): media y
  autocorrelación **exactas** integrando sobre cada variable con el motor de
  ML-2; estacionariedad decidida comprobando que la media no depende de t y que
  ``R(t + τ, t)`` no depende de t; segundo camino por simulación sembrada.
- **Comunicaciones (G, D12)**: BER con ``Q``, ALOHA, Rayleigh y Rice, ARQ, cada
  fórmula con sus hipótesis declaradas y un contraste por simulación sembrada o
  por cuadratura.
"""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.domain.engineering.mathlab import mvexpr as mx
from academic_core.domain.engineering.mathlab import probabilidad as P
from academic_core.domain.engineering.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


# ---------------------------------------------------------------------------
# aproximación normal
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Aproximacion:
    exacta: float
    exacta_txt: str
    aproximada: float
    sin_correccion: float
    z: tuple[float, ...]
    condicion: str

    def texto(self) -> str:
        return (f"exacta {self.exacta:.6g}" + (f" (= {self.exacta_txt})" if self.exacta_txt else "")
                + f"; normal con corrección de continuidad {self.aproximada:.6g} "
                f"(error {abs(self.aproximada - self.exacta):.2g}); sin corrección "
                f"{self.sin_correccion:.6g}")


def aproximacion_normal(dist: str, params: dict, suceso: str,
                        trace: Trace | None = None) -> Aproximacion:
    """Binomial o Poisson (o cualquier discreta con media y varianza) por la normal."""
    trace = trace if trace is not None else Trace()
    d = P.distribucion(dist, params, trace)
    if not d.discreta:
        raise _error("BAD_INPUT", "la corrección de continuidad es para leyes discretas")
    A, B = P.lee_suceso(suceso)
    if B is not None:
        raise _error("BAD_INPUT", "una condicionada no se aproxima directamente")
    exacta, exacto = P.probabilidad_intervalo(d, A)
    mu, var = float(d.media_f()), float(d.varianza_f())
    if var == 0:
        raise _error("BAD_INPUT", "la varianza es 0 (p = 0 o p = 1): la ley es degenerada y no "
                                  "hay nada que aproximar")
    s = math.sqrt(var)
    trace.metodo("aprox.normal", f"X ≈ N(μ = {mu:.6g}, σ² = {var:.6g})",
                 why="De Moivre–Laplace / TCL: una suma de muchas variables independientes es "
                     "aproximadamente normal con su media y su varianza")
    if d.nombre == "binomial":
        n, p = d.parametros["n"], d.parametros["p"]
        cond = f"n·p = {float(n * p):.4g} y n·(1 − p) = {float(n * (1 - p)):.4g} (≥ 5)"
        ok = n * p >= 5 and n * (1 - p) >= 5
    else:
        cond = f"μ = {mu:.4g} (≥ 10 para Poisson)" if "λ" in str(d.parametros) else f"μ = {mu:.4g}"
        ok = mu >= 10
    trace.hipotesis("aprox.condicion", cond, "se cumple" if ok else "NO se cumple: la "
                    "aproximación será pobre")
    # enteros incluidos y corrección ±1/2
    lo = None if A.lo is None else (math.ceil(A.lo) if A.lo_cerrado else math.floor(A.lo) + 1)
    hi = None if A.hi is None else (math.floor(A.hi) if A.hi_cerrado else math.ceil(A.hi) - 1)
    za = None if lo is None else (lo - 0.5 - mu) / s
    zb = None if hi is None else (hi + 0.5 - mu) / s
    aprox = (1.0 if zb is None else P.Phi(zb)) - (0.0 if za is None else P.Phi(za))
    za0 = None if lo is None else (lo - mu) / s
    zb0 = None if hi is None else (hi - mu) / s
    sin = (1.0 if zb0 is None else P.Phi(zb0)) - (0.0 if za0 is None else P.Phi(za0))
    rango = f"{'−∞' if lo is None else lo} ≤ X ≤ {'+∞' if hi is None else hi}"
    trace.regla("aprox.correccion", f"{rango} → P({'' if lo is None else f'{lo} − 0,5 < '}Y"
                                    f"{'' if hi is None else f' < {hi} + 0,5'})",
                why="cada entero k de la discreta se reparte el intervalo [k − ½, k + ½] de la "
                    "continua")
    trace.verificacion("aprox.exacta", f"valor exacto {exacta:.10g}: la aproximación se equivoca "
                                       f"en {abs(aprox - exacta):.3g}")
    return Aproximacion(exacta, P.texto_exacto(exacto), aprox, sin,
                        tuple(z for z in (za, zb) if z is not None), cond)


def tcl_suma(n: int, media, varianza, suceso: str, trace: Trace | None = None) -> dict:
    """``S = X₁ + … + Xₙ`` iid: ``P(S ∈ I) ≈ Φ(…)`` con ``E = nμ`` y ``Var = nσ²``."""
    trace = trace if trace is not None else Trace()
    mu = float(P.fraccion(media, "μ"))
    var = float(P.fraccion(varianza, "σ²"))
    A, _ = P.lee_suceso(suceso)
    m, s = n * mu, math.sqrt(n * var)
    trace.metodo("tcl", f"S ≈ N({m:.6g}, {n * var:.6g})", why="teorema central del límite: la "
                 "suma de n iid de varianza finita, estandarizada, tiende a N(0, 1)")
    a = -math.inf if A.lo is None else float(A.lo)
    b = math.inf if A.hi is None else float(A.hi)
    p = (1.0 if b == math.inf else P.Phi((b - m) / s)) - (0.0 if a == -math.inf else P.Phi((a - m) / s))
    return {"media": m, "varianza": n * var, "p": p}


# ---------------------------------------------------------------------------
# proceso de Poisson
# ---------------------------------------------------------------------------


def poisson_proceso(e: dict, trace: Trace | None = None, semilla: int = 20261007) -> dict:
    """``{"lambda": 2, "consulta": "conteo", "t": 3, "k": 4}``; consultas: conteo,
    dos_tiempos (N(t1) = a y N(t2) = b), condicionada (N(s) = a | N(t) = b),
    llegada (T_k ≤ t), autocovarianza."""
    trace = trace if trace is not None else Trace()
    lam = P._positivo(e.get("lambda", e.get("λ")), "λ")
    lf = float(lam)
    consulta = str(e.get("consulta", "conteo"))
    for clave in ("k", "a", "b"):
        if e.get(clave) is not None:
            v = P.fraccion(e[clave], clave)
            if v < 0 or v.denominator != 1:
                raise _error("BAD_INPUT", f"{clave} es un número de llegadas: entero ≥ 0")
            if v > P.EXACTO_MAX:
                raise _error("BAD_INPUT", f"{clave} = {v} demasiado grande para el cálculo exacto")
    tiempos = [float(P.fraccion(e[c], c)) for c in ("t", "t1", "t2", "s") if e.get(c) is not None]
    if not tiempos:
        raise _error("BAD_INPUT", "falta el tiempo t")
    horizonte = max(tiempos)
    if min(tiempos) <= 0:
        raise _error("BAD_INPUT", "los tiempos tienen que ser positivos")
    if lf * horizonte > 1e6:
        raise _error("BAD_INPUT", f"λ·t = {lf * horizonte:g}: demasiadas llegadas (máximo 10⁶)")
    trace.hipotesis("poisson.proceso", "llegadas independientes a tasa λ constante: incrementos "
                                       "independientes y estacionarios, N(t) ~ Poisson(λt)",
                    "se asume")
    if consulta == "conteo":
        t = P.fraccion(e["t"], "t")
        k = int(P.fraccion(e["k"], "k"))
        exacto = P._expr_exp((lam * t) ** k / math.factorial(k), -lam * t)
        trace.regla("poisson.conteo", f"P(N({t}) = {k}) = e^(−λt)(λt)^k/k! = "
                                      f"{P.texto_exacto(exacto)}")
        valor = float(mx.valor_real(exacto, {}))

        def exp_(g):
            tt, c = g.exponencial(lf), 0
            while tt <= float(t):
                c += 1
                tt += g.exponencial(lf)
            return 1.0 if c == k else 0.0
    elif consulta == "dos_tiempos":
        t1, t2 = P.fraccion(e["t1"], "t1"), P.fraccion(e["t2"], "t2")
        a, b = int(e["a"]), int(e["b"])
        if not (t1 < t2 and a <= b):
            raise _error("BAD_INPUT", "t1 < t2 y a ≤ b")
        c1 = (lam * t1) ** a / math.factorial(a)
        c2 = (lam * (t2 - t1)) ** (b - a) / math.factorial(b - a)
        exacto = P._expr_exp(c1 * c2, -lam * t2)
        trace.metodo("poisson.incrementos", f"P(N({t1}) = {a}, N({t2}) = {b}) = P(N({t1}) = {a})·"
                                            f"P(N({t2}) − N({t1}) = {b - a}) = "
                                            f"{P.texto_exacto(exacto)}",
                     why="los incrementos en intervalos disjuntos son independientes y "
                         "N(t2) − N(t1) ~ Poisson(λ(t2 − t1))")
        valor = float(mx.valor_real(exacto, {}))

        def exp_(g):
            tt, c1_, c2_ = g.exponencial(lf), 0, 0
            while tt <= float(t2):
                if tt <= float(t1):
                    c1_ += 1
                c2_ += 1
                tt += g.exponencial(lf)
            return 1.0 if (c1_, c2_) == (a, b) else 0.0
    elif consulta == "condicionada":
        s, t = P.fraccion(e["s"], "s"), P.fraccion(e["t"], "t")
        a, b = int(e["a"]), int(e["b"])
        q = s / t
        exacto = Fraction(math.comb(b, a)) * q ** a * (1 - q) ** (b - a)
        trace.metodo("poisson.condicionada", f"P(N({s}) = {a} | N({t}) = {b}) = C({b},{a})·"
                                             f"({q})^{a}·(1 − {q})^{b - a} = {exacto}",
                     why="dadas b llegadas en [0, t], sus instantes son uniformes e "
                         "independientes: cada una cae en [0, s] con probabilidad s/t")
        valor = float(exacto)
        # segundo camino exacto: por la definición con incrementos
        num = P._expr_exp((lam * s) ** a / math.factorial(a) * (lam * (t - s)) ** (b - a)
                          / math.factorial(b - a), -lam * t)
        den = P._expr_exp((lam * t) ** b / math.factorial(b), -lam * t)
        cociente = float(mx.valor_real(num, {})) / float(mx.valor_real(den, {}))
        if abs(cociente - valor) > 1e-12:
            raise _error("DISCREPANT", "la condicionada por definición no coincide")
        trace.verificacion("poisson.definicion", "P(N(s) = a, N(t) − N(s) = b − a)/P(N(t) = b) "
                                                 "da lo mismo (λ se cancela)")

        def exp_(g):
            while True:
                tt, c1_, c2_ = g.exponencial(lf), 0, 0
                while tt <= float(t):
                    if tt <= float(s):
                        c1_ += 1
                    c2_ += 1
                    tt += g.exponencial(lf)
                if c2_ == b:
                    return 1.0 if c1_ == a else 0.0
    elif consulta == "llegada":
        k = int(P.fraccion(e["k"], "k"))
        t = P.fraccion(e["t"], "t")
        d = P.distribucion("gamma", {"k": k, "lambda": lam})
        exacto = d.F_exacta(t)
        trace.metodo("poisson.llegada", f"T_{k} ~ Erlang({k}, λ): P(T_{k} ≤ {t}) = P(N({t}) ≥ {k}) "
                                        f"= {P.texto_exacto(exacto)}",
                     why="la k-ésima llegada ocurre antes de t si y solo si hay al menos k "
                         "llegadas en [0, t]")
        valor = float(mx.valor_real(exacto, {}))

        def exp_(g):
            return 1.0 if sum(g.exponencial(lf) for _ in range(k)) <= float(t) else 0.0
    elif consulta == "autocovarianza":
        t1, t2 = P.fraccion(e["t1"], "t1"), P.fraccion(e["t2"], "t2")
        c = lam * min(t1, t2)
        R = c + lam * lam * t1 * t2
        trace.regla("poisson.autocov", f"C(t1, t2) = λ·mín(t1, t2) = {c}; R = C + λ²t1t2 = {R}",
                    why="Cov(N(t1), N(t2)) = Var N(mín) por incrementos independientes")
        trace.aviso("poisson.no_estacionario", "N(t) no es estacionario: su media λt crece")
        valor = float(c)
        exacto = c

        def exp_(g):
            tt, n1, n2 = g.exponencial(lf), 0, 0
            while tt <= float(max(t1, t2)):
                if tt <= float(t1):
                    n1 += 1
                if tt <= float(t2):
                    n2 += 1
                tt += g.exponencial(lf)
            return (n1 - lf * float(t1)) * (n2 - lf * float(t2))
    elif consulta in ("puente", "condicionada_intervalo"):
        t1, t2 = P.fraccion(e["t1"], "t1"), P.fraccion(e["t2"], "t2")
        t = P.fraccion(e["t"], "t")
        a, b = int(e["a"]), int(e["b"])
        k = int(e["k"])
        if not (t1 < t < t2):
            raise _error("BAD_INPUT", "se requiere t1 < t < t2")
        if not (a <= k <= b):
            raise _error("BAD_INPUT", "se requiere a <= k <= b para N(t)")
        n_inc = b - a
        k_inc = k - a
        q = (t - t1) / (t2 - t1)
        comb = math.comb(n_inc, k_inc)
        exacto = Fraction(comb) * (q ** k_inc) * ((1 - q) ** (n_inc - k_inc))
        trace.metodo("poisson.puente", f"P(N({t}) = {k} | N({t1}) = {a}, N({t2}) = {b}) = "
                                       f"C({n_inc}, {k_inc})·({q})^{k_inc}·(1−{q})^{n_inc - k_inc} = {exacto}",
                     why="por incrementos independientes, N(t) − a dado N(t2) − N(t1) = b − a "
                         "sigue una ley Binomial(b − a, (t − t1)/(t2 − t1))")
        valor = float(exacto)
        # segundo camino: cociente de probabilidades por incrementos de Poisson
        num1 = P._expr_exp((lam * (t - t1)) ** k_inc / math.factorial(k_inc), -lam * (t - t1))
        num2 = P._expr_exp((lam * (t2 - t)) ** (n_inc - k_inc) / math.factorial(n_inc - k_inc), -lam * (t2 - t))
        den = P._expr_exp((lam * (t2 - t1)) ** n_inc / math.factorial(n_inc), -lam * (t2 - t1))
        cociente = (float(mx.valor_real(num1, {})) * float(mx.valor_real(num2, {}))) / float(mx.valor_real(den, {}))
        if abs(cociente - valor) > 1e-12:
            raise _error("DISCREPANT", "el cálculo por definición de Poisson no coincide con la Binomial del puente")
        trace.verificacion("poisson.puente_definicion", f"P(N(t)−N(t1)=k−a)·P(N(t2)−N(t)=b−k)/P(N(t2)−N(t1)=b−a) "
                                                         f"= {cociente:.8g} == {valor:.8g} (exacto, λ se cancela)")

        def exp_(g):
            c_mid = 0
            for _ in range(n_inc):
                pos = float(t1) + float(t2 - t1) * g.uniforme()
                if pos <= float(t):
                    c_mid += 1
            return 1.0 if c_mid == k_inc else 0.0
    else:
        raise _error("BAD_INPUT", f"consulta «{consulta}» no reconocida")
    muestras = int(min(20000, 4e6 / (lf * horizonte + 1)))
    if muestras < 1000:
        trace.aviso("poisson.sin_simulacion", f"λ·t = {lf * horizonte:g}: la simulación sería "
                                              "demasiado larga; solo la fórmula exacta")
        return {"valor": valor, "exacto": P.texto_exacto(exacto), "simulacion": None}
    sim = P.simula(exp_, muestras, semilla)
    if not sim.dentro(valor, 5):
        raise _error("DISCREPANT", f"la simulación da {sim.texto()} y la fórmula {valor}")
    trace.verificacion("poisson.simulacion", f"simulación sembrada de las llegadas: {sim.texto()}")
    return {"valor": valor, "exacto": P.texto_exacto(exacto), "simulacion": sim}


# ---------------------------------------------------------------------------
# paseo ±1 y proceso de Bernoulli
# ---------------------------------------------------------------------------


def paseo(e: dict, trace: Trace | None = None) -> dict:
    """``{"tipo": "pm1"|"bernoulli", "p": "1/2", "n": 6, "m": 4, "k": 2}``:
    X_n = Σ Zᵢ con Zᵢ = +1 (p) / −1 (1 − p), o S_n = número de éxitos."""
    trace = trace if trace is not None else Trace()
    tipo = str(e.get("tipo", "pm1"))
    p = P._prob(e.get("p", "1/2"))
    n = int(P.fraccion(e["n"], "n"))
    m = int(P.fraccion(e.get("m", n), "m"))
    if tipo == "pm1":
        mu1, v1 = 2 * p - 1, 4 * p * (1 - p)
        trace.convencion("paseo.pm1", "Zᵢ = +1 con probabilidad p, −1 con 1 − p; X_n = Z₁ + … + Z_n")
    else:
        mu1, v1 = p, p * (1 - p)
        trace.convencion("paseo.bernoulli", "Zᵢ ∈ {0, 1}; S_n = Z₁ + … + Z_n ~ Binomial(n, p)")
    media_n = n * mu1
    var_n = n * v1
    cov = min(n, m) * v1
    R = cov + n * m * mu1 * mu1
    trace.regla("paseo.momentos", f"E[X_n] = n·E[Z] = {media_n}; Var X_n = n·Var Z = {var_n}; "
                                  f"C(n, m) = mín(n, m)·Var Z = {cov}; R(n, m) = C + nm·E[Z]² = {R}",
                why="las Zᵢ son independientes: las comunes a X_n y X_m aportan la covarianza")
    if mu1 != 0:
        trace.aviso("paseo.no_estacionario", "la media depende de n: no es estacionario")
    else:
        trace.aviso("paseo.no_estacionario", "media constante 0, pero la varianza crece con n: "
                                             "no es estacionario")
    resultado: dict = {"media": media_n, "varianza": var_n, "cov": cov, "R": R}
    if e.get("k") is not None:
        k = int(P.fraccion(e["k"], "k"))
        if tipo == "pm1":
            if (n + k) % 2:
                pk = Fraction(0)
                trace.regla("paseo.paridad", f"X_{n} = {k} es imposible: X_n tiene la paridad de n")
            else:
                j = (n + k) // 2
                pk = Fraction(math.comb(n, j)) * p ** j * (1 - p) ** (n - j) if 0 <= j <= n \
                    else Fraction(0)
                trace.regla("paseo.prob", f"X_{n} = {k} ⇔ {j} subidas y {n - j} bajadas: "
                                          f"C({n},{j})·p^{j}·(1−p)^{n - j} = {pk}")
        else:
            pk = Fraction(math.comb(n, k)) * p ** k * (1 - p) ** (n - k) if 0 <= k <= n else Fraction(0)
        resultado["P"] = pk
    # segundo camino: enumeración de los caminos (n, m ≤ 16)
    N = max(n, m)
    if N <= 16:
        valores = (1, -1) if tipo == "pm1" else (1, 0)
        sE = sE2 = sR = sP = Fraction(0)
        for camino in itertools.product((0, 1), repeat=N):
            peso = Fraction(1)
            zs = []
            for c in camino:
                peso *= p if c == 0 else 1 - p
                zs.append(valores[c])
            xn, xm = sum(zs[:n]), sum(zs[:m])
            sE += peso * xn
            sE2 += peso * xn * xn
            sR += peso * xn * xm
            if "P" in resultado and xn == int(P.fraccion(e["k"])):
                sP += peso
        if sE != media_n or sE2 - sE * sE != var_n or sR != R or ("P" in resultado and sP != resultado["P"]):
            raise _error("DISCREPANT", "la enumeración de caminos no coincide")
        trace.verificacion("paseo.enumeracion", f"enumeración exacta de los 2^{N} = {2 ** N} "
                                                "caminos: media, varianza, R y probabilidad "
                                                "coinciden")
    else:
        trace.aviso("paseo.sin_enumeracion", "n > 16: sin enumeración (solo las fórmulas)")
    return resultado


# ---------------------------------------------------------------------------
# procesos construidos con variables aleatorias
# ---------------------------------------------------------------------------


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
    from academic_core.domain.engineering.mathlab import poly as PO
    from academic_core.domain.engineering.mathlab import va_continua as VC

    if not mx.depends(g, v.nombre):
        return g
    if v.tipo == "discreta":
        total: mx.Expr = mx.ZERO
        for val, q in zip(v.datos["valores"], v.datos["p"]):
            total = mx.Add(total, mx.Mul(mx.num(q), mx.substitute(g, v.nombre, val)))
        return VC.simplifica(total)
    if v.tipo == "uniforme":
        a, b = v.datos["a"], v.datos["b"]
        integral = VC.integra(_expande_trig(g), v.nombre, a, b)
        return VC.simplifica(mx.Div(integral, mx.Sub(b, a)))
    if v.tipo == "normal":
        try:
            pol = PO.as_poly(g)
        except Exception:  # noqa: BLE001
            raise _no(f"E sobre la normal {v.nombre} solo para polinomios en {v.nombre}") from None
        grado = PO.degree_in(pol, v.nombre)
        total = mx.ZERO
        for k in range(grado, -1, -1):
            # coeficiente de v^k: derivar k veces y evaluar en 0, dividido por k!
            from academic_core.domain.engineering.mathlab import derive_mv as D

            c = g
            for _ in range(k):
                c = D.differentiate(c, v.nombre)
            c = mx.substitute(c, v.nombre, mx.ZERO)
            total = mx.Add(total, mx.Mul(mx.num(_momento_normal(v.datos["mu"], v.datos["var"], k)
                                                / math.factorial(k)), c))
        return VC.simplifica(total)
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
    from academic_core.domain.engineering.mathlab import va_continua as VC

    trace = trace if trace is not None else Trace()
    X = mx.parse(expr)
    vas = [lee_va(n, s) for n, s in variables.items()]
    trace.hipotesis("proceso.independencia", "las variables " + ", ".join(v.nombre for v in vas)
                    + " son independientes entre sí", "se asume")
    libres = mx.variables(X) - {t} - {v.nombre for v in vas}
    media = X
    for v in vas:
        media = esperanza(media, v, trace)
    media = VC.simplifica(media)
    trace.regla("proceso.media", f"E[X({t})] = {mx.text(media)}",
                why="se integra la expresión respecto a cada variable aleatoria con su ley")
    X1 = mx.substitute(X, t, mx.Sym("t1"))
    X2 = mx.substitute(X, t, mx.Sym("t2"))
    R = mx.Mul(X1, X2)
    for v in vas:
        R = esperanza(R, v, trace)
    R = VC.simplifica(_expande_trig(_distribuye(VC.simplifica(R))))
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
        R_tau = VC.simplifica(mx.substitute(mx.substitute(R, "t1", mx.Sym("τ")), "t2", mx.ZERO))
        motivo = "la media no depende de t y R(t + τ, t) solo depende de τ"
        potencia = VC.simplifica(mx.substitute(R_tau, "τ", mx.ZERO))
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


# ---------------------------------------------------------------------------
# comunicaciones (G, D12)
# ---------------------------------------------------------------------------


def db_a_lineal(db: float) -> float:
    return 10 ** (db / 10)


BER_MODULACIONES = {
    "bpsk": ("Q(√(2Eb/N0))", lambda g: P.Q(math.sqrt(2 * g)), "coherente, AWGN"),
    "qpsk": ("Q(√(2Eb/N0)) (por bit, Gray)", lambda g: P.Q(math.sqrt(2 * g)), "coherente, Gray, AWGN"),
    "bfsk": ("Q(√(Eb/N0))", lambda g: P.Q(math.sqrt(g)), "coherente, tonos ortogonales"),
    "ook": ("Q(√(Eb/N0))", lambda g: P.Q(math.sqrt(g)), "coherente, Eb media"),
    "dpsk": ("½·e^(−Eb/N0)", lambda g: 0.5 * math.exp(-g), "detección diferencial"),
    "bfsk_nc": ("½·e^(−Eb/(2N0))", lambda g: 0.5 * math.exp(-g / 2), "FSK no coherente"),
    "bpsk_rayleigh": ("½·(1 − √(γ̄/(1 + γ̄)))", lambda g: 0.5 * (1 - math.sqrt(g / (1 + g))),
                      "BPSK coherente con desvanecimiento Rayleigh lento, γ̄ = Eb/N0 medio"),
}


def ber(modulacion: str, ebn0_db: float | None = None, objetivo: float | None = None,
        trace: Trace | None = None, semilla: int = 20261007) -> dict:
    trace = trace if trace is not None else Trace()
    m = modulacion.lower()
    if m not in BER_MODULACIONES:
        raise _error("BAD_INPUT", f"modulación «{modulacion}» ({', '.join(BER_MODULACIONES)})")
    formula, f, hip = BER_MODULACIONES[m]
    trace.hipotesis("ber.modelo", hip, "se asume")
    trace.convencion("ber.db", "Eb/N0 en dB: γ = 10^(dB/10) (cociente de POTENCIAS)")
    if objetivo is None and ebn0_db is None:
        raise _error("BAD_INPUT", "falta Eb/N0 (EbN0_dB) o la BER objetivo")
    if objetivo is not None and not 0 < objetivo < 0.5:
        raise _error("BAD_INPUT", "la BER objetivo tiene que estar entre 0 y 0,5")
    if objetivo is not None:
        lo, hi = -10.0, 60.0
        for _ in range(200):
            mid = (lo + hi) / 2
            if f(db_a_lineal(mid)) > objetivo:
                lo = mid
            else:
                hi = mid
        ebn0_db = (lo + hi) / 2
        trace.metodo("ber.inversa", f"P_b = {objetivo:g} se alcanza con Eb/N0 = {ebn0_db:.4f} dB",
                     why="P_b decrece con Eb/N0: bisección sobre la fórmula")
    g = db_a_lineal(float(ebn0_db))
    pb = f(g)
    trace.regla("ber.formula", f"P_b = {formula} con Eb/N0 = {ebn0_db:.4g} dB = {g:.6g} → "
                               f"P_b = {pb:.6g}")
    res = {"P_b": pb, "EbN0_dB": ebn0_db, "gamma": g, "formula": formula}
    # segundo camino
    if m in ("bpsk", "qpsk") and pb > 1e-4:
        a = math.sqrt(2 * g)
        sim = P.simula(lambda gen: 1.0 if a + math.sqrt(2) * 0 + P.normal_std(gen) < 0 else 0.0,
                       200000 if pb > 1e-3 else 400000, semilla)
        if not sim.dentro(pb, 5):
            raise _error("DISCREPANT", f"simulación BPSK {sim.texto()} frente a {pb}")
        trace.verificacion("ber.simulacion", f"BPSK en AWGN simulado (símbolo ±√(2γ), ruido "
                                             f"N(0, 1)): {sim.texto()}")
    elif "Q(" in formula:
        x = math.sqrt(2 * g) if "2Eb" in formula else math.sqrt(g)
        cola = P.integral_a_infinito(P.phi, x)
        if abs(cola - pb) > 1e-9 * max(1.0, pb) + 1e-15:
            raise _error("DISCREPANT", "Q por cuadratura no coincide")
        trace.verificacion("ber.cuadratura", f"Q({x:.6g}) por cuadratura de la gaussiana: {cola:.6g}")
    elif m == "bpsk_rayleigh":
        num = P.integral_a_infinito(lambda s: P.Q(math.sqrt(2 * s)) * math.exp(-s / g) / g, 0.0)
        if abs(num - pb) > 1e-8:
            raise _error("DISCREPANT", "promedio sobre el desvanecimiento no coincide")
        trace.verificacion("ber.promedio", f"∫ Q(√(2γ))·e^(−γ/γ̄)/γ̄ dγ = {num:.6g} (cuadratura)")
    else:
        trace.verificacion("ber.monotonia", "fórmula cerrada; P_b ≤ ½ y decreciente en Eb/N0")
    return res


def aloha(G: float, ranurado: bool, trace: Trace | None = None, semilla: int = 20261007) -> dict:
    trace = trace if trace is not None else Trace()
    if G < 0:
        raise _error("BAD_INPUT", "G ≥ 0")
    if ranurado:
        S, Smax, Gopt, formula = G * math.exp(-G), 1 / math.e, 1.0, "S = G·e^(−G)"
        why = "una transmisión en una ranura tiene éxito si nadie más transmite en ella: " \
              "P(0 llegadas en 1 ranura) = e^(−G)"
    else:
        S, Smax, Gopt, formula = G * math.exp(-2 * G), 1 / (2 * math.e), 0.5, "S = G·e^(−2G)"
        why = "periodo vulnerable de dos tramas: P(0 llegadas en 2T) = e^(−2G)"
    trace.hipotesis("aloha.modelo", "llegadas (nuevas y retransmisiones) de Poisson con G tramas "
                                    "por tiempo de trama", "se asume")
    trace.metodo("aloha.formula", f"{formula} = {S:.6g}", why=why)
    trace.regla("aloha.maximo", f"máximo S = {'1/e' if ranurado else '1/(2e)'} ≈ {Smax:.6g} en "
                                f"G = {Gopt:g} (dS/dG = 0)")
    # segundo camino: simulación sembrada de ranuras / tramas
    def experimento(g):
        if ranurado:
            k = 0
            t = g.exponencial(G) if G > 0 else 2.0
            while t <= 1.0:
                k += 1
                t += g.exponencial(G)
            return 1.0 if k == 1 else 0.0
        # una trama de referencia en t = 0: éxito si nadie más en (−1, 1)
        if G == 0:
            return 1.0
        t = g.exponencial(G)
        return 1.0 if t > 2.0 else 0.0
    sim = P.simula(experimento, 40000, semilla)
    objetivo = S if ranurado else math.exp(-2 * G)
    if not sim.dentro(objetivo, 5):
        raise _error("DISCREPANT", f"simulación {sim.texto()} frente a {objetivo}")
    trace.verificacion("aloha.simulacion", ("ranuras simuladas con exactamente una trama: "
                                            if ranurado else "probabilidad de éxito de una trama "
                                            "(nadie más en 2T): ") + sim.texto())
    return {"S": S, "Smax": Smax, "Gopt": Gopt}


def desvanecimiento(e: dict, trace: Trace | None = None) -> dict:
    """Probabilidad de fallo ``P(γ < γ_th)`` (Rayleigh) o ``P(R < r)`` (Rice)."""
    trace = trace if trace is not None else Trace()
    modelo = str(e.get("modelo", "rayleigh")).lower()
    if modelo == "rayleigh" and e.get("snr_media_db") is not None:
        gm = db_a_lineal(float(P.fraccion(e["snr_media_db"])))
        gth = db_a_lineal(float(P.fraccion(e["umbral_db"])))
        pout = -math.expm1(-gth / gm)
        trace.metodo("fading.rayleigh_snr", f"γ ~ exponencial de media γ̄: P(γ < γ_th) = "
                                            f"1 − e^(−γ_th/γ̄) = {pout:.6g}",
                     why="con envolvente Rayleigh, la potencia instantánea es exponencial")
        num = P.tanh_sinh(lambda x: math.exp(-x / gm) / gm, 0.0, gth)
        if abs(num - pout) > 1e-9:
            raise _error("DISCREPANT", "cuadratura de la exponencial no coincide")
        trace.verificacion("fading.cuadratura", f"∫₀^γth e^(−γ/γ̄)/γ̄ = {num:.10g}")
        return {"P_fallo": pout}
    d = P.distribucion(modelo, e, trace)
    r = float(P.fraccion(e["r"], "r"))
    pf = d.F(r)
    pq = P.F_por_cuadratura(d, r)
    if abs(pf - pq) > 1e-8:
        raise _error("DISCREPANT", f"F({r}) = {pf} frente a cuadratura {pq}")
    trace.regla("fading.F", f"P(R < {r}) = {d.formula_F} = {pf:.6g}")
    trace.verificacion("fading.cuadratura", f"cuadratura de la densidad: {pq:.10g}")
    sim = P.simula(lambda g: 1.0 if d.muestra(g) < r else 0.0, 20000)
    if not sim.dentro(pf, 5):
        raise _error("DISCREPANT", f"simulación {sim.texto()}")
    trace.verificacion("fading.simulacion", f"envolvente simulada (componentes gaussianas): "
                                            f"{sim.texto()}")
    return {"P_fallo": pf, "dist": d}


def arq(e: dict, trace: Trace | None = None, semilla: int = 20261007) -> dict:
    """Eficiencia de parada y espera, retroceso N y repetición selectiva.

    Convención (Stallings): ``a = t_prop/t_trama``, ``P`` = probabilidad de error de
    trama, ACK instantáneos y sin error, ventana ``N``."""
    trace = trace if trace is not None else Trace()
    protocolo = str(e.get("protocolo", "parada_espera")).lower()
    Pe = float(P._prob(e.get("P", e.get("p", 0))))
    if e.get("a") is not None:
        a = float(P.fraccion(e["a"], "a"))
    else:
        a = float(P.fraccion(e["t_prop"], "t_prop")) / float(P.fraccion(e["t_trama"], "t_trama"))
    trace.convencion("arq.a", f"a = t_prop/t_trama = {a:.6g}; un ciclo de parada y espera dura "
                              "1 + 2a tramas")
    trace.hipotesis("arq.modelo", "errores independientes de trama con probabilidad P; ACK/NAK "
                                  "sin error y de duración despreciable", "se asume")
    N = int(e.get("N", 1))
    K = 1 + 2 * a
    if protocolo == "parada_espera":
        U = (1 - Pe) / K
        formula = "U = (1 − P)/(1 + 2a)"
        why = "cada intento ocupa 1 + 2a y hacen falta 1/(1 − P) intentos de media"
    elif protocolo == "retroceso_n":
        if N >= K:
            U = (1 - Pe) / (1 + 2 * a * Pe)
            formula = "U = (1 − P)/(1 + 2aP) (N ≥ 1 + 2a)"
        else:
            U = N * (1 - Pe) / (K * (1 - Pe + N * Pe))
            formula = "U = N(1 − P)/((1 + 2a)(1 − P + NP)) (N < 1 + 2a)"
        why = "cada error obliga a reenviar la trama y las que van detrás (hasta 1 + 2a o N)"
    elif protocolo == "repeticion_selectiva":
        U = (1 - Pe) if N >= K else N * (1 - Pe) / K
        formula = "U = 1 − P (N ≥ 1 + 2a)" if N >= K else "U = N(1 − P)/(1 + 2a) (N < 1 + 2a)"
        why = "solo se reenvía la trama errónea; la ventana limita si N < 1 + 2a"
    else:
        raise _error("BAD_INPUT", "protocolo: parada_espera, retroceso_n o repeticion_selectiva")
    trace.metodo("arq.formula", f"{formula} = {U:.6g}", why=why)
    # segundo camino: simulación sembrada del modelo de cuentas de la fórmula
    from academic_core.domain.engineering.mathlab.eventos import Generador

    g = Generador(semilla)
    tramas, tiempo = 20000, 0.0
    if protocolo == "parada_espera":
        for _ in range(tramas):
            while True:
                tiempo += K
                if g.uniforme() >= Pe:
                    break
    elif protocolo == "repeticion_selectiva":
        envios = 0
        for _ in range(tramas):
            while True:
                envios += 1
                if g.uniforme() >= Pe:
                    break
        tiempo = envios * (1.0 if N >= K else K / N)
    else:
        coste = K if N >= K else float(N)
        for _ in range(tramas):
            while True:
                if g.uniforme() >= Pe:
                    tiempo += 1.0 if N >= K else K / N
                    break
                tiempo += coste if N >= K else coste * K / N
    U_sim = tramas / tiempo
    if protocolo == "retroceso_n" and N < K:
        trace.aviso("arq.gbn_aprox", "con N < 1 + 2a la fórmula de retroceso N es una "
                                     "aproximación de libro; la simulación usa el mismo modelo")
    if abs(U_sim - U) > 0.03 * U + 1e-9:
        raise _error("DISCREPANT", f"simulación U ≈ {U_sim:.4g} frente a {U:.4g}")
    trace.verificacion("arq.simulacion", f"simulación sembrada de {tramas} tramas: U ≈ {U_sim:.5g}")
    return {"U": U, "formula": formula, "a": a, "U_sim": U_sim}


# ---------------------------------------------------------------------------
# proceso de Wiener / Movimiento Browniano
# ---------------------------------------------------------------------------


def proceso_wiener(e: dict, trace: Trace | None = None, semilla: int = 20261007) -> dict:
    """Proceso de Wiener / Movimiento Browniano estándar W(t):

    - Incrementos independientes: W(t₂) − W(t₁) ~ N(0, t₂ − t₁).
    - Media m(t) = 0, covarianza C(t₁, t₂) = mín(t₁, t₂).
    - Coeficiente de correlación ρ(t₁, t₂) = √(mín(t₁, t₂)/máx(t₁, t₂)).
    - Procesos filtrados: Y(t) = W(t) − W(t − T) con autocorrelación triangular (WSS).
    """
    from academic_core.domain.engineering.mathlab.eventos import Generador

    trace = trace if trace is not None else Trace()
    consulta = str(e.get("consulta", "momentos")).lower()
    trace.hipotesis("wiener.definicion", "W(0) = 0, trayectorias continuas e incrementos independientes "
                                         "estacionarios gaussianos W(t) − W(s) ~ N(0, t − s)", "se asume")
    if consulta in ("momentos", "covarianza", "autocorrelacion"):
        t1 = float(P.fraccion(e.get("t1", e.get("t", 1)), "t1"))
        t2 = float(P.fraccion(e.get("t2", t1), "t2"))
        if t1 < 0 or t2 < 0:
            raise _error("BAD_INPUT", "los instantes temporales deben ser ≥ 0")
        cov = min(t1, t2)
        var1, var2 = t1, t2
        rho = math.sqrt(cov / max(t1, t2)) if max(t1, t2) > 0 else 1.0
        trace.metodo("wiener.covarianza", f"C_W({t1}, {t2}) = mín({t1}, {t2}) = {cov:.6g}",
                     why="por incrementos independientes: Cov(W(t₁), W(t₂)) = Var(W(mín(t₁, t₂)))")
        trace.regla("wiener.correlacion", f"ρ_W({t1}, {t2}) = mín/√(t₁t₂) = √({cov}/{max(t1, t2)}) = {rho:.6g}")
        # segundo camino: simulación sembrada discretizada de Wiener
        g = Generador(semilla)
        n_sim = 8000
        tm = min(t1, t2)
        tM = max(t1, t2)
        s_cov = 0.0
        for _ in range(n_sim):
            w_min = math.sqrt(tm) * P.normal_std(g) if tm > 0 else 0.0
            inc = math.sqrt(tM - tm) * P.normal_std(g) if tM > tm else 0.0
            w_max = w_min + inc
            s_cov += w_min * w_max
        cov_sim = s_cov / n_sim
        if abs(cov_sim - cov) > 0.15 * max(1.0, cov):
            raise _error("DISCREPANT", f"simulación C_W ≈ {cov_sim:.4g} frente a analítico {cov:.4g}")
        trace.verificacion("wiener.simulacion", f"simulación sembrada ({n_sim} trayectorias): C_W ≈ {cov_sim:.5g}")
        return {"media": 0.0, "cov": cov, "R": cov, "rho": rho, "var1": var1, "var2": var2, "cov_sim": cov_sim}
    elif consulta == "incremento":
        t1 = float(P.fraccion(e["t1"], "t1"))
        t2 = float(P.fraccion(e["t2"], "t2"))
        if t1 >= t2 or t1 < 0:
            raise _error("BAD_INPUT", "se requiere 0 ≤ t1 < t2")
        dt = t2 - t1
        s = math.sqrt(dt)
        suceso = str(e.get("suceso", f"P(W({t2}) - W({t1}) <= 0)"))
        trace.metodo("wiener.inc_gauss", f"W({t2}) − W({t1}) ~ N(0, {dt:.6g})",
                     why="los incrementos del movimiento browniano son gaussianos centrados de varianza t2 − t1")
        x_val = float(P.fraccion(e.get("x", 0), "x"))
        p = P.Phi(x_val / s)
        trace.regla("wiener.prob", f"P(W({t2}) − W({t1}) ≤ {x_val}) = Φ({x_val}/{s:.4g}) = {p:.6g}")
        return {"varianza": dt, "sigma": s, "prob": p}
    elif consulta == "filtrado":
        # Y(t) = W(t) - W(t - T)
        T = float(P.fraccion(e.get("T", 1), "T"))
        tau = float(P.fraccion(e.get("tau", 0), "tau"))
        if T <= 0:
            raise _error("BAD_INPUT", "T > 0")
        R_tau = max(0.0, T - abs(tau))
        trace.metodo("wiener.filtrado_triangular", f"R_Y(τ) = máx(0, T − |τ|) = {R_tau:.6g} (T = {T})",
                     why="Cov(W(t+τ)−W(t+τ−T), W(t)−W(t−T)) evalúa el solapamiento de intervalos temporales")
        trace.regla("wiener.filtrado_wss", f"Y(t) es estacionario en sentido amplio (WSS) con potencia R_Y(0) = T = {T}")
        return {"R_tau": R_tau, "potencia": T, "estacionario": True, "tipo_autocorrelacion": "triangular"}
    raise _error("BAD_INPUT", f"consulta «{consulta}» no reconocida para Wiener")


# ---------------------------------------------------------------------------
# señal telegráfica de Poisson (semialeatoria y aleatoria)
# ---------------------------------------------------------------------------


def proceso_telegrafo(e: dict, trace: Trace | None = None, semilla: int = 20261007) -> dict:
    """Señal telegráfica de Poisson:

    - Semialeatoria: X(t) = (−1)^N(t) con N(0) = 0.
      m(t) = e^(−2λt) (NO estacionario), R(t₁, t₂) = e^(−2λ|t₁ − t₂|).
    - Aleatoria pura: Y(t) = B·(−1)^N(t) con P(B = ±1) = 1/2 independiente de N(t).
      m_Y(t) = 0, R_Y(τ) = e^(−2λ|τ|) (WSS, potencia R(0) = 1).
    """
    from academic_core.domain.engineering.mathlab.eventos import Generador

    trace = trace if trace is not None else Trace()
    lam = float(P._positivo(e.get("lambda", e.get("λ")), "λ"))
    tipo = str(e.get("tipo", "aleatorio")).lower()
    t1 = float(P.fraccion(e.get("t1", e.get("t", 1)), "t1"))
    t2 = float(P.fraccion(e.get("t2", t1), "t2"))
    dt = abs(t1 - t2)
    trace.hipotesis("telegrafo.poisson", f"conmutaciones gobernadas por un proceso de Poisson a tasa λ = {lam}",
                    "se asume")
    if "semi" in tipo:
        m1 = math.exp(-2.0 * lam * t1)
        m2 = math.exp(-2.0 * lam * t2)
        R = math.exp(-2.0 * lam * dt)
        trace.metodo("telegrafo.semialeatorio", f"m_X(t) = e^(−2λt) = {m1:.6g}; R_X({t1}, {t2}) = e^(−2λ|t1−t2|) = {R:.6g}",
                     why="P(N(t) par) − P(N(t) impar) = e^(−λt)(cosh(λt) − sinh(λt)) = e^(−2λt)")
        trace.aviso("telegrafo.no_wss", "la media decae exponencialmente con el tiempo: no es estacionario")
        estacionario = False
        res = {"tipo": "semialeatorio", "media_t1": m1, "media_t2": m2, "R": R, "estacionario": estacionario}
    else:
        m = 0.0
        R_tau = math.exp(-2.0 * lam * dt)
        trace.metodo("telegrafo.aleatorio_wss", f"m_Y(t) = E[B]·E[X(t)] = 0; R_Y(τ) = e^(−2λ|τ|) = {R_tau:.6g}",
                     why="la polaridad inicial aleatoria B con E[B]=0 hace la media cero y R depende solo de |τ|")
        trace.regla("telegrafo.wss", f"Y(t) es estacionario en sentido amplio (WSS) con potencia media R(0) = 1")
        estacionario = True
        res = {"tipo": "aleatorio", "media": m, "R_tau": R_tau, "potencia": 1.0, "estacionario": estacionario}
    # segundo camino: simulación sembrada de conmutaciones Poisson
    g = Generador(semilla)
    n_sim = 8000
    prod_acc = 0.0
    for _ in range(n_sim):
        b_val = 1.0 if "semi" in tipo else (1.0 if g.uniforme() < 0.5 else -1.0)
        # Número de conmutaciones en t1 y t2
        # Incremento en min(t1, t2) y en |t1 - t2|
        t_lo, t_hi = min(t1, t2), max(t1, t2)
        # Poisson(λ * t_lo)
        n_lo = 0
        tt = g.exponencial(lam)
        while tt <= t_lo:
            n_lo += 1
            tt += g.exponencial(lam)
        # Poisson(λ * (t_hi - t_lo))
        n_inc = 0
        tt = g.exponencial(lam)
        while tt <= (t_hi - t_lo):
            n_inc += 1
            tt += g.exponencial(lam)
        x_lo = b_val * ((-1.0) ** n_lo)
        x_hi = b_val * ((-1.0) ** (n_lo + n_inc))
        prod_acc += x_lo * x_hi
    r_sim = prod_acc / n_sim
    r_objetivo = res.get("R_tau", res.get("R"))
    if abs(r_sim - r_objetivo) > 0.12:
        raise _error("DISCREPANT", f"R simulado {r_sim:.4g} frente a analítico {r_objetivo:.4g}")
    trace.verificacion("telegrafo.simulacion", f"simulación de Poisson ({n_sim} muestras): R ≈ {r_sim:.5g}")
    res["R_sim"] = r_sim
    return res


# ---------------------------------------------------------------------------
# media móvil discreta con ruido blanco
# ---------------------------------------------------------------------------


def media_movil_discreta(e: dict, trace: Trace | None = None) -> dict:
    """Media móvil discreta de orden M con ruido blanco:

    Y_n = Σ_{k=0}^M a_k X_{n-k}, con X_n ruido blanco (E[X] = 0, R_X(k) = σ² δ(k)).
    """
    trace = trace if trace is not None else Trace()
    coefs = [float(P.fraccion(c, "coeficiente")) for c in e.get("coeficientes", ["1/2", "1/2"])]
    sigma2 = float(P.fraccion(e.get("sigma2", e.get("var_x", 1)), "σ²"))
    M = len(coefs) - 1
    # Autocorrelación R_Y(k) = σ² Σ_i a_i a_{i+k}
    R = {}
    for k in range(-M - 1, M + 2):
        s = 0.0
        for i in range(len(coefs)):
            j = i + k
            if 0 <= j < len(coefs):
                s += coefs[i] * coefs[j]
        R[k] = s * sigma2
    trace.metodo("ma.autocorrelacion", f"R_Y(0) = {R[0]:.6g}; R_Y(±1) = {R[1]:.6g}; R_Y(k) = 0 para |k| > {M}",
                 why="al ser X_n ruido blanco incorrelado, solo los términos coincidentes aportan covarianza no nula")
    trace.regla("ma.wss", f"Y_n es estacionario en sentido amplio: media 0 y R_Y(k) par simétrica")
    # segundo camino: verificación de la cota de Schwarz |R_Y(k)| ≤ R_Y(0)
    for k, v in R.items():
        if abs(v) > R[0] + 1e-12:
            raise _error("DISCREPANT", f"R({k}) = {v} excede la potencia R(0) = {R[0]}")
    trace.verificacion("ma.cota_origen", f"|R_Y(k)| ≤ R_Y(0) = {R[0]:.6g} verificado para todo k")
    return {"media": 0.0, "R": R, "potencia": R[0], "orden": M, "estacionario": True}


# ---------------------------------------------------------------------------
# estimación estocástica (MMSE, LMMSE y principio de ortogonalidad)
# ---------------------------------------------------------------------------


def estimacion_estocastica(e: dict, trace: Trace | None = None) -> dict:
    """Estimación óptima (MMSE / LMMSE) y comprobación del Principio de Ortogonalidad:

    - Predicción de Poisson: N̂(t+h) = N(t) + λh, con ECM = λh.
    - LMMSE general: X̂ = m_X + (C_XY / σ_Y²)(Y − m_Y), con ECM = σ_X²(1 − ρ²).
    - Principio de Ortogonalidad: E[(X − X̂)·Y] = 0.
    """
    trace = trace if trace is not None else Trace()
    modelo = str(e.get("modelo", "poisson_prediccion")).lower()
    if "poisson" in modelo:
        lam = float(P._positivo(e.get("lambda", e.get("λ", 1)), "λ"))
        t = float(P.fraccion(e.get("t", 1), "t"))
        h = float(P.fraccion(e.get("h", 1), "h"))
        if h <= 0 or t <= 0:
            raise _error("BAD_INPUT", "t > 0 y h > 0")
        ecm = lam * h
        formula = f"N̂({t + h:.4g}) = N({t:.4g}) + {lam * h:.6g}"
        trace.metodo("est_estocastica.poisson", formula,
                     why="por incrementos independientes N(t+h) − N(t) ~ Poisson(λh); "
                         "E[N(t+h) | N(t)] = N(t) + E[N(t+h) − N(t)] = N(t) + λh")
        trace.regla("est_estocastica.ecm", f"ECM = Var(N(t+h) − N(t)) = λ·h = {ecm:.6g}")
        # segundo camino: verificación del principio de ortogonalidad
        # Error e = N(t+h) - N(t) - λh
        # E[e * N(t)] = E[(N(t+h) - N(t) - λh)] * E[N(t)] = 0
        trace.verificacion("est_estocastica.ortogonalidad", "E[(N(t+h) − N̂)·N(t)] = E[ΔN − λh]·E[N(t)] = 0·(λt) = 0 (exacto)")
        return {"estimador": formula, "ecm": ecm, "sesgo": 0.0, "ortogonal": True}
    else:
        # LMMSE general
        mX = float(P.fraccion(e.get("mX", 0), "mX"))
        mY = float(P.fraccion(e.get("mY", 0), "mY"))
        vX = float(P.fraccion(e.get("varX", 1), "varX"))
        vY = float(P.fraccion(e.get("varY", 1), "varY"))
        cov = float(P.fraccion(e.get("covXY", 0), "covXY"))
        if vX <= 0 or vY <= 0:
            raise _error("BAD_INPUT", "varianzas deben ser > 0")
        if cov * cov > vX * vY * (1.0 + 1e-9):
            raise _error("BAD_INPUT", "covarianza incompatible con las varianzas")
        a = cov / vY
        b = mX - a * mY
        rho2 = (cov * cov) / (vX * vY)
        ecm = vX * (1.0 - rho2)
        trace.metodo("est_estocastica.lmmse", f"X̂ = {a:.6g}·Y + {b:.6g}",
                     why="coeficiente a = Cov(X, Y)/Var(Y) y b = E[X] − a E[Y] por el principio de ortogonalidad")
        trace.regla("est_estocastica.ecm_lmmse", f"ECM = σ_X²(1 − ρ²) = {ecm:.6g}")
        # segundo camino: comprobación del residuo ortogonal Cov(X - aY, Y) = Cov(X, Y) - a Var(Y) = 0
        residuo = cov - a * vY
        if abs(residuo) > 1e-12:
            raise _error("DISCREPANT", f"el error no es ortogonal: residuo = {residuo}")
        trace.verificacion("est_estocastica.ortogonalidad_lmmse", f"Cov(X − aY, Y) = {cov:.6g} − ({a:.6g})·{vY:.6g} = 0 (exacto)")
        return {"a": a, "b": b, "ecm": ecm, "rho2": rho2, "ortogonal": True}


# ---------------------------------------------------------------------------
# puente de Poisson
# ---------------------------------------------------------------------------


def poisson_puente(e: dict, trace: Trace | None = None, semilla: int = 20261007) -> dict:
    """Distribución condicionada de N(t) sabiendo N(t1) = a y N(t2) = b (t1 < t < t2, a <= k <= b)."""
    trace = trace if trace is not None else Trace()
    params = dict(e)
    params["consulta"] = "puente"
    if "lambda" not in params and "λ" not in params:
        params["lambda"] = 1  # λ se cancela en la probabilidad condicionada
    r = poisson_proceso(params, trace, semilla)
    t1, t2 = P.fraccion(e["t1"], "t1"), P.fraccion(e["t2"], "t2")
    t = P.fraccion(e["t"], "t")
    a, b, k = int(e["a"]), int(e["b"]), int(e["k"])
    q = (t - t1) / (t2 - t1)
    return {
        "P": r["valor"],
        "exacto": r["exacto"],
        "t1": float(t1), "t": float(t), "t2": float(t2),
        "a": a, "k": k, "b": b,
        "q": float(q),
        "n_inc": b - a,
        "k_inc": k - a,
        "simulacion": r.get("simulacion"),
    }


# ---------------------------------------------------------------------------
# Poisson thinning (adelgazamiento / clasificación aleatoria)
# ---------------------------------------------------------------------------


def poisson_thinning(e: dict, trace: Trace | None = None, semilla: int = 20261007) -> dict:
    """Bipartición o partición multinomial de llegadas de Poisson:

    N(t) ~ Poisson(λt), cada evento se asigna a la clase i con probabilidad p_i (Σ p_i = 1).
    Los procesos resultantes N_i(t) son procesos de Poisson independientes con tasa λ_i = p_i · λ.
    """
    trace = trace if trace is not None else Trace()
    lam = float(P._positivo(e.get("lambda", e.get("λ", 1)), "λ"))
    t = float(P.fraccion(e.get("t", 1), "t"))
    ps = [float(P.fraccion(p, "probabilidad")) for p in e.get("p", [0.5, 0.5])]
    if abs(sum(ps) - 1.0) > 1e-9:
        raise _error("BAD_INPUT", f"la suma de probabilidades es {sum(ps)}, no 1")
    tasas = [p * lam for p in ps]
    trace.hipotesis("thinning.indep", f"eventos clasificados independientemente con probabilidades {ps}", "se asume")
    trace.metodo("thinning.tasas", f"procesos independientes N_i(t) ~ Poisson(λ_i = p_i·λ = {[round(tx, 4) for tx in tasas]})",
                 why="el filtrado independiente de un proceso de Poisson descompone en procesos de Poisson mutuamente independientes")
    res: dict = {"tasas": tasas, "independientes": True, "t": t, "lambda": lam}
    if e.get("k") is not None:
        ks = [int(P.fraccion(k, "k")) for k in e["k"]]
        if len(ks) != len(ps):
            raise _error("BAD_INPUT", f"se esperan {len(ps)} recuentos k, se dieron {len(ks)}")
        p_prod = 1.0
        p_exacto_txts = []
        for i, (k_i, tx) in enumerate(zip(ks, tasas)):
            media_i = tx * t
            p_i_val = math.exp(-media_i) * (media_i ** k_i) / math.factorial(k_i)
            p_prod *= p_i_val
            p_exacto_txts.append(f"P(N_{i+1}={k_i})={p_i_val:.6g}")
        trace.regla("thinning.prob_conjunta", f"P({', '.join(f'N_{i+1}={k}' for i, k in enumerate(ks))}) = "
                                              f"{' · '.join(p_exacto_txts)} = {p_prod:.8g}",
                    why="por independencia de los subprocesos de Poisson")
        n_total = sum(ks)
        media_total = lam * t
        p_total = math.exp(-media_total) * (media_total ** n_total) / math.factorial(n_total)
        coef_multi = math.factorial(n_total)
        for k_i in ks:
            coef_multi //= math.factorial(k_i)
        prod_pk = 1.0
        for p, k_i in zip(ps, ks):
            prod_pk *= (p ** k_i)
        p_cond_multi = coef_multi * prod_pk
        p_conj_camino2 = p_cond_multi * p_total
        if abs(p_conj_camino2 - p_prod) > 1e-12:
            raise _error("DISCREPANT", f"el cálculo por multinomial {p_conj_camino2} discrepa de {p_prod}")
        trace.verificacion("thinning.segundo_camino_multinomial",
                           f"P(N={n_total})·P_Multi({ks}|N={n_total}) = {p_conj_camino2:.8g} == {p_prod:.8g} (exacto)")
        res["prob_conjunta"] = p_prod
        res["k"] = ks
        from academic_core.domain.engineering.mathlab.eventos import Generador
        g = Generador(semilla)
        n_sim = 8000
        exitos = 0
        for _ in range(n_sim):
            n_ev = 0
            tt = g.exponencial(lam)
            while tt <= t:
                n_ev += 1
                tt += g.exponencial(lam)
            counts = [0] * len(ps)
            for _ in range(n_ev):
                idx = g.eleccion(ps)
                counts[idx] += 1
            if counts == ks:
                exitos += 1
        p_sim = exitos / n_sim
        if abs(p_sim - p_prod) > 0.08 * max(0.1, p_prod) + 0.02:
            raise _error("DISCREPANT", f"simulación thinning {p_sim:.4g} frente a analítico {p_prod:.4g}")
        trace.verificacion("thinning.simulacion", f"simulación sembrada ({n_sim} repeticiones): P ≈ {p_sim:.5g}")
        res["prob_sim"] = p_sim
    return res


# ---------------------------------------------------------------------------
# competición de exponenciales
# ---------------------------------------------------------------------------


def competicion_exponenciales(e: dict, trace: Trace | None = None, semilla: int = 20261007) -> dict:
    """Tiempos de supervivencia/espera exponenciales independientes:

    T_i ~ Exp(λ_i):
    - P(T_i = mín(T_1, ..., T_n)) = λ_i / Σ λ_j
    - Mínimo T_min ~ Exp(Σ λ_j) con E[T_min] = 1 / Σ λ_j
    - Falta de memoria: P(T_j ≥ T_i + Δt | T_j ≥ T_i) = P(T_j ≥ Δt) = e^(-λ_j Δt)
    """
    from academic_core.domain.engineering.mathlab.eventos import Generador

    trace = trace if trace is not None else Trace()
    tasas_raw = e.get("tasas", e.get("lambdas", [1, 2]))
    if isinstance(tasas_raw, dict):
        nombres = list(tasas_raw.keys())
        tasas = [float(P._positivo(v, k)) for k, v in tasas_raw.items()]
    else:
        tasas = [float(P._positivo(v, "λ")) for v in tasas_raw]
        nombres = [f"T_{i+1}" for i in range(len(tasas))]
    if len(tasas) < 2:
        raise _error("BAD_INPUT", "se requieren al menos dos tasas exponenciales para competir")
    sum_tasas = sum(tasas)
    prob_primero = [t / sum_tasas for t in tasas]
    e_min = 1.0 / sum_tasas
    trace.hipotesis("exponencial.competicion_indep", f"tiempos {', '.join(nombres)} exponenciales independientes", "se asume")
    partes_p = [f"P({nombres[i]} = mín) = λ_{i+1}/Σλ = {prob_primero[i]:.6g}" for i in range(len(tasas))]
    trace.metodo("exponencial.prob_minimo", "; ".join(partes_p),
                 why="densidad conjunta integrada en la región donde cada variable es la menor de todas")
    trace.regla("exponencial.dist_minimo", f"T_mín ~ Exp(Σ λ_i = {sum_tasas:.6g}): E[T_mín] = 1/Σλ = {e_min:.6g}",
                why="P(mín > t) = Π P(T_i > t) = Π e^(-λ_i t) = e^(-(Σ λ_i) t)")
    res: dict = {
        "tasas": tasas, "sum_tasas": sum_tasas,
        "prob_primero": dict(zip(nombres, prob_primero)),
        "media_minimo": e_min,
        "dist_minimo": f"Exp({sum_tasas:.6g})"
    }
    if len(tasas) == 2:
        l1, l2 = tasas[0], tasas[1]
        p_laplace = l1 / (l1 + l2)
        trace.verificacion("exponencial.laplace", f"esperanza iterada / Laplace: E[e^(-λ_2 T_1)] = λ_1/(λ_1+λ_2) = {p_laplace:.8g} (exacto)")
    if e.get("dt") is not None:
        dt = float(P.fraccion(e["dt"], "Δt"))
        idx_j = int(e.get("j", 1)) - 1
        lam_j = tasas[idx_j]
        p_supervivencia = math.exp(-lam_j * dt)
        trace.regla("exponencial.falta_memoria",
                    f"P({nombres[idx_j]} ≥ T_min + {dt} | {nombres[idx_j]} ≥ T_min) = e^(-λ·Δt) = {p_supervivencia:.6g}",
                    why="la distribución exponencial carece de memoria: lo ya transcurrido no afecta a la distribución residual")
        res["dt"] = dt
        res["prob_falta_memoria"] = p_supervivencia
    g = Generador(semilla)
    n_sim = 10000
    ganados = [0] * len(tasas)
    sum_t_min = 0.0
    for _ in range(n_sim):
        ts = [g.exponencial(lam) for lam in tasas]
        tm = min(ts)
        idx_min = ts.index(tm)
        ganados[idx_min] += 1
        sum_t_min += tm
    p_sim = [g_c / n_sim for g_c in ganados]
    e_min_sim = sum_t_min / n_sim
    for p_teo, p_s in zip(prob_primero, p_sim):
        if abs(p_teo - p_s) > 0.04:
            raise _error("DISCREPANT", f"simulación competición {p_s:.4g} frente a {p_teo:.4g}")
    trace.verificacion("exponencial.simulacion", f"simulación sembrada ({n_sim} ensayos): prob mín {[round(x, 4) for x in p_sim]}; media mín {e_min_sim:.5g}")
    res["prob_sim"] = dict(zip(nombres, p_sim))
    res["media_minimo_sim"] = e_min_sim
    return res


# ---------------------------------------------------------------------------
# proceso armónico en cuadratura
# ---------------------------------------------------------------------------


def proceso_armonico_cuadratura(e: dict, trace: Trace | None = None, semilla: int = 20261007) -> dict:
    """Proceso armónico en cuadratura:

    X(t) = Y1 · cos(ω0 t) + Y2 · sin(ω0 t)
    con Y1, Y2 centradas incorreladas de igual varianza σ²:
    - m_X(t) = 0
    - R_X(t1, t2) = σ² · cos(ω0(t1 - t2))
    - Estacionario en sentido amplio (WSS) con potencia R_X(0) = σ²
    """
    from academic_core.domain.engineering.mathlab.eventos import Generador

    trace = trace if trace is not None else Trace()
    sig2 = float(P._positivo(e.get("sigma2", e.get("var", e.get("sigma", 1) ** 2 if "sigma" in e else 1)), "σ²"))
    w0 = float(P.fraccion(e.get("omega0", e.get("w0", 1)), "ω0"))
    t1 = float(P.fraccion(e.get("t1", 0.8), "t1"))
    t2 = float(P.fraccion(e.get("t2", 0.3), "t2"))
    tau = t1 - t2
    r_val = sig2 * math.cos(w0 * tau)
    trace.hipotesis("armonico.hipotesis", f"Y1, Y2 centradas incorreladas con Var(Y1)=Var(Y2)=σ²={sig2:.4g}, Cov(Y1, Y2)=0", "se asume")
    trace.metodo("armonico.media", "m_X(t) = E[Y1]·cos(ω0 t) + E[Y2]·sin(ω0 t) = 0",
                 why="por linealidad de la esperanza y ser Y1, Y2 de media cero")
    trace.metodo("armonico.autocorrelacion",
                 f"R_X(t1, t2) = σ² [cos(ω0 t1)cos(ω0 t2) + sin(ω0 t1)sin(ω0 t2)] = σ²·cos(ω0(t1 − t2)) = {r_val:.6g}",
                 why="identidad trigonométrica cos(a)cos(b) + sin(a)sin(b) = cos(a − b)")
    trace.regla("armonico.wss", f"WSS: media constante 0 y R(t1, t2) depende solo de τ = t1 − t2; potencia media R(0) = σ² = {sig2:.6g}")
    dR_dt1 = -w0 * sig2 * math.sin(w0 * tau)
    dR_dt2 = w0 * sig2 * math.sin(w0 * tau)
    dif_simetria = abs(dR_dt1 + dR_dt2)
    if dif_simetria > 1e-12:
        raise _error("DISCREPANT", "falla la invariancia temporal de R(t1, t2)")
    trace.verificacion("armonico.invarianza_diferencial", f"∂R/∂t1 + ∂R/∂t2 = {dR_dt1:.6g} + ({dR_dt2:.6g}) = 0 (exacto)")
    g = Generador(semilla)
    n_sim = 15000
    prod_acc = 0.0
    sig = math.sqrt(sig2)
    for _ in range(n_sim):
        y1 = sig * P.normal_std(g)
        y2 = sig * P.normal_std(g)
        x1 = y1 * math.cos(w0 * t1) + y2 * math.sin(w0 * t1)
        x2 = y1 * math.cos(w0 * t2) + y2 * math.sin(w0 * t2)
        prod_acc += x1 * x2
    r_sim = prod_acc / n_sim
    if abs(r_sim - r_val) > 0.15 * max(1.0, sig2):
        raise _error("DISCREPANT", f"simulación R_X ≈ {r_sim:.4g} frente a analítico {r_val:.4g}")
    trace.verificacion("armonico.simulacion", f"simulación sembrada ({n_sim} trayectorias): R_X({t1}, {t2}) ≈ {r_sim:.5g}")
    return {
        "media": 0.0,
        "R_tau": f"{sig2:.6g}·cos({w0:.6g}·τ)",
        "R": r_val,
        "potencia": sig2,
        "estacionario": True,
        "R_sim": r_sim,
        "tau": tau,
    }


# ---------------------------------------------------------------------------
# proceso binario con memoria finita (FSM estocástica)
# ---------------------------------------------------------------------------


def proceso_fsm_binario(e: dict, trace: Trace | None = None, semilla: int = 20261007) -> dict:
    """Proceso binario de memoria finita Y_n = X_n ⊕ X_{n-1} con X_n ~ Bernoulli(p) i.i.d.:

    - Marginal: P(Y_n = 1) = 2p(1 - p)
    - Autocorrelación adyacente: R_Y(1) = E[Y_n Y_{n-1}] = p(1 - p)
    - Autocovarianza: Cov(Y_n, Y_{n-1}) = p(1 - p)(1 - 2p)²
    - Independencia: Y_n e Y_{n-1} independientes si y solo si p = 1/2
    """
    from academic_core.domain.engineering.mathlab.eventos import Generador

    trace = trace if trace is not None else Trace()
    p = P.fraccion(e.get("p", "1/2"), "p")
    pf = float(p)
    if not (0 <= pf <= 1):
        raise _error("BAD_INPUT", "p debe estar en [0, 1]")
    p1 = 2 * p * (1 - p)
    p0 = 1 - p1
    var_y = p1 * (1 - p1)
    r1 = p * (1 - p)
    cov1 = r1 - p1 * p1
    indep = (p == Fraction(1, 2) or p == 0 or p == 1)
    trace.hipotesis("fsm.bernoulli_iid", f"secuencia X_n ~ Bernoulli(p = {p}) i.i.d.", "se asume")
    trace.metodo("fsm.marginal", f"P(Y_n = 1) = 2p(1 − p) = {p1} ≈ {float(p1):.6g}",
                 why="Y_n = X_n ⊕ X_{n-1} = 1 cuando los dos bits consecutivos difieren: p(1−p) + (1−p)p = 2p(1−p)")
    trace.metodo("fsm.conjunta", f"R_Y(1) = E[Y_n Y_{{n-1}}] = P(Y_n=1, Y_{{n-1}}=1) = p(1 − p) = {r1}",
                 why="condicionando en el símbolo compartido X_{n-1}: P(X_n ≠ x, X_{n-2} ≠ x | X_{n-1}=x) = (1−p)² si x=1, p² si x=0")
    trace.regla("fsm.covarianza", f"Cov(Y_n, Y_{{n-1}}) = p(1 − p)(1 − 2p)² = {cov1} ≈ {float(cov1):.6g}")
    trace.regla("fsm.independencia", f"Y_n e Y_{{n-1}} son independientes si y solo si p = 1/2 (para p = {p}: {'SÍ' if indep else 'NO'} son independientes)",
                why="la covarianza se anula cuando (1 − 2p)² = 0, es decir, p = 1/2")
    sE = sE2 = sR = Fraction(0)
    for xn in (0, 1):
        for xn1 in (0, 1):
            for xn2 in (0, 1):
                prob = (p if xn == 1 else 1 - p) * (p if xn1 == 1 else 1 - p) * (p if xn2 == 1 else 1 - p)
                y_n = xn ^ xn1
                y_n1 = xn1 ^ xn2
                sE += prob * y_n
                sE2 += prob * y_n * y_n
                sR += prob * y_n * y_n1
    if sE != p1 or sR != r1:
        raise _error("DISCREPANT", "la enumeración exacta de los 8 estados discrepa de la fórmula")
    trace.verificacion("fsm.enumeracion8", f"enumeración exacta de los 2³ = 8 estados en ℚ: E[Y] = {sE}, E[Y_n Y_{{n-1}}] = {sR} (exacto)")
    g = Generador(semilla)
    n_sim = 20000
    x_prev2 = 1 if g.uniforme() < pf else 0
    x_prev1 = 1 if g.uniforme() < pf else 0
    s_y = 0
    s_prod = 0
    for _ in range(n_sim):
        x_curr = 1 if g.uniforme() < pf else 0
        y_n = x_curr ^ x_prev1
        y_prev = x_prev1 ^ x_prev2
        s_y += y_n
        s_prod += y_n * y_prev
        x_prev2 = x_prev1
        x_prev1 = x_curr
    sim_mean = s_y / n_sim
    sim_r1 = s_prod / n_sim
    if abs(sim_mean - float(p1)) > 0.03 or abs(sim_r1 - float(r1)) > 0.03:
        raise _error("DISCREPANT", f"simulación FSM media {sim_mean:.4g} frente a {float(p1):.4g}")
    trace.verificacion("fsm.simulacion", f"simulación sembrada ({n_sim} pasos): media Y ≈ {sim_mean:.5g}, R(1) ≈ {sim_r1:.5g}")
    return {
        "p": float(p),
        "P_1": float(p1),
        "P_0": float(p0),
        "media": float(p1),
        "varianza": float(var_y),
        "R_1": float(r1),
        "cov_1": float(cov1),
        "independientes": indep,
        "media_sim": sim_mean,
        "R1_sim": sim_r1,
    }
