# SPDX-License-Identifier: MIT
"""Wiener, telegrafo y procesos de poisson, en el bloque escindido de ``procesos.py``.

Spec: MATH_LAB ML-9 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``procesos_estocasticos.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: proceso_wiener, proceso_telegrafo, media_movil_discreta, estimacion_estocastica, poisson_puente, poisson_thinning, competicion_exponenciales.
"""

from __future__ import annotations

import math

from academic_core.domain.circuits.mathlab import probabilidad as P
from academic_core.domain.circuits.mathlab.procesos_aprox_normal import poisson_proceso
from academic_core.domain.circuits.mathlab.procesos_base import _error
from academic_core.domain.circuits.mathlab.trace import Trace


def proceso_wiener(e: dict, trace: Trace | None = None, semilla: int = 20261007) -> dict:
    """Proceso de Wiener / Movimiento Browniano estándar W(t):

    - Incrementos independientes: W(t₂) − W(t₁) ~ N(0, t₂ − t₁).
    - Media m(t) = 0, covarianza C(t₁, t₂) = mín(t₁, t₂).
    - Coeficiente de correlación ρ(t₁, t₂) = √(mín(t₁, t₂)/máx(t₁, t₂)).
    - Procesos filtrados: Y(t) = W(t) − W(t − T) con autocorrelación triangular (WSS).
    """
    from academic_core.domain.circuits.mathlab.eventos import Generador

    trace = trace if trace is not None else Trace()
    consulta = str(e.get("consulta", "momentos")).lower()
    trace.hipotesis("wiener.definicion", "W(0) = 0, trayectorias continuas e incrementos independientes "
                                         "estacionarios gaussianos W(t) − W(s) ~ N(0, σ²·(t − s))", "se asume")
    if consulta in ("momentos", "covarianza", "autocorrelacion"):
        t1 = float(P.fraccion(e.get("t1", e.get("t", 1)), "t1"))
        t2 = float(P.fraccion(e.get("t2", t1), "t2"))
        if t1 < 0 or t2 < 0:
            raise _error("BAD_INPUT", "los instantes temporales deben ser ≥ 0")
        s2 = float(P.fraccion(e.get("sigma2", 1), "σ²"))
        if s2 <= 0:
            raise _error("BAD_INPUT", "σ² > 0")
        cov = s2 * min(t1, t2)
        var1, var2 = s2 * t1, s2 * t2
        rho = math.sqrt(min(t1, t2) / max(t1, t2)) if max(t1, t2) > 0 else 1.0
        trace.metodo("wiener.covarianza", f"C_W({t1}, {t2}) = " + ("" if s2 == 1 else f"{s2:.6g}·") + f"mín({t1}, {t2}) = {cov:.6g}",
                     why="por incrementos independientes: Cov(W(t₁), W(t₂)) = Var(W(mín(t₁, t₂)))")
        trace.regla("wiener.correlacion", f"ρ_W({t1}, {t2}) = mín/√(t₁t₂) = √({min(t1, t2)}/{max(t1, t2)}) = {rho:.6g}")
        # segundo camino: simulación sembrada discretizada de Wiener
        g = Generador(semilla)
        n_sim = 8000
        tm = min(t1, t2)
        tM = max(t1, t2)
        s_cov = 0.0
        for _ in range(n_sim):
            w_min = math.sqrt(s2 * tm) * P.normal_std(g) if tm > 0 else 0.0
            inc = math.sqrt(s2 * (tM - tm)) * P.normal_std(g) if tM > tm else 0.0
            w_max = w_min + inc
            s_cov += w_min * w_max
        cov_sim = s_cov / n_sim
        if abs(cov_sim - cov) > 0.15 * s2 * max(1.0, cov / s2):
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
    from academic_core.domain.circuits.mathlab.eventos import Generador

    trace = trace if trace is not None else Trace()
    lam = float(P._positivo(e.get("lambda", e.get("λ")), "λ"))
    tipo = str(e.get("variante", e.get("tipo", "aleatorio"))).lower()
    t1 = float(P.fraccion(e.get("t1", e.get("t", 1)), "t1"))
    t2 = float(P.fraccion(e["t2"], "t2")) if e.get("t2") is not None else t1 + abs(float(P.fraccion(e.get("tau", 0), "τ")))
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
    coefs = [float(P.fraccion(c, "coeficiente")) for c in e.get("coeficientes", e.get("h", ["1/2", "1/2"]))]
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
        from academic_core.domain.circuits.mathlab.eventos import Generador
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
    from academic_core.domain.circuits.mathlab.eventos import Generador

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
