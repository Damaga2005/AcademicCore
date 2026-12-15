# SPDX-License-Identifier: MIT
"""Aproximacion normal, tcl, poisson y paseo aleatorio, en el bloque escindido de ``procesos.py``.

Spec: MATH_LAB ML-9 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``procesos_aprox_normal.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: aproximacion_normal, tcl_suma, poisson_proceso, paseo.
"""

from __future__ import annotations

import itertools
import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import probabilidad as P
from academic_core.domain.circuits.mathlab.procesos_base import Aproximacion, _error
from academic_core.domain.circuits.mathlab.trace import Trace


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
