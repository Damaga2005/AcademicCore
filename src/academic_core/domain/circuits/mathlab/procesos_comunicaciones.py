# SPDX-License-Identifier: MIT
"""Comunicaciones: ber, aloha, desvanecimiento, arq, en el bloque escindido de ``procesos.py``.

Spec: MATH_LAB ML-9 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``procesos_comunicaciones.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: db_a_lineal, ber, aloha, desvanecimiento, arq.
"""

from __future__ import annotations

import math

from academic_core.domain.circuits.mathlab import probabilidad as P
from academic_core.domain.circuits.mathlab.procesos_base import _error
from academic_core.domain.circuits.mathlab.trace import Trace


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
    from academic_core.domain.circuits.mathlab.eventos import Generador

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
