# SPDX-License-Identifier: MIT
"""Tecnología electrónica: baterías, EMC, acoplamientos, filtros EMI y fiabilidad (CI-PW-21/22/23/24/25).

Segundos caminos: integración numérica del estado de carga, transmisión exacta de una lámina conductora,
MNA de CA de producción para el acoplamiento y el filtro, resonancia de condensadores reales por el cero
de la parte imaginaria, y enumeración de todos los estados para la fiabilidad.
"""

from __future__ import annotations

from decimal import Decimal
from itertools import product

from academic_core.domain.circuits.circuits._complejos import Z
from academic_core.domain.circuits.circuits.calc_dispositivos import K_B, Q_C, _num, _q
from academic_core.domain.circuits.circuits.calculadoras import CALC, Calculadora, _res, registra
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, Traza, con_precision
from academic_core.domain.circuits.circuits.etapas import _cerca
from academic_core.domain.circuits.math.trig import decimal_cos, decimal_pi, decimal_sin, decimal_sqrt

D0 = Decimal(0)
MU0 = 4 * Decimal("3.14159265358979323846264338327950288419716939937510") * Decimal("1e-7")
ETA0 = Decimal("376.730313668")
SIGMA_CU = Decimal("5.8e7")


# ---------------------------------------------------------------------------
# PW-21: baterías
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-bateria", "potencia", "Batería: Peukert, estado de carga y autonomía",
    (("puntos", "2×(I, t)"), ("k", "1"), ("C_H", "Ah"), ("H", "h"), ("I", "A"), ("perfil", "lista (I, Δt)"),
     ("Q", "Ah"), ("SOC0", "1"), ("DoD", "1")),
    ("k", "Cp", "t", "autonomia", "SOC_final", "Vterminal"),
    "Peukert: C_p = I^k·t ⇒ t = C_p/I^k, k = ln(t₁/t₂)/ln(I₂/I₁); SOC(t) = SOC₀ − (1/Q)∫I dt",
    "k constante; sin dependencia de temperatura ni envejecimiento; V_oc lineal en el SOC si se da",
    "integración RK4 de dSOC/dt = −I/Q y búsqueda por bisección del instante de descarga completa", "PW"))


def calc_bateria(puntos: list | None = None, k: str | None = None, c_h: str | None = None, h: str = "20",
                 i: str | None = None, perfil: list | None = None, q: str | None = None, soc0: str = "1",
                 dod: str = "0.8", rint: str | None = None, voc_lleno: str | None = None,
                 voc_vacio: str | None = None):
    """Constante de Peukert, autonomía a una corriente y estado de carga al final de un perfil."""
    calc = CALC["CI-CALC-bateria"]
    tr = Traza()
    out: dict = {}
    ok, partes = True, []
    DoD, S0 = _num(dod, "DoD"), _num(soc0, "SOC0")
    if not (0 < DoD <= 1) or not (0 <= S0 <= 1):
        raise EntradaInvalida("0 < DoD ≤ 1 y 0 ≤ SOC0 ≤ 1")
    with con_precision():
        K = Cp = None
        if puntos is not None:
            if len(puntos) != 2:
                raise EntradaInvalida("puntos: dos pares (I, t) en amperios y horas")
            (i1, t1), (i2, t2) = ((_num(str(a), "I"), _num(str(b), "t")) for a, b in puntos)
            if min(i1, t1, i2, t2) <= 0 or i1 == i2 or (i2 - i1) * (t1 - t2) <= 0:
                raise EntradaInvalida("I y t > 0, corrientes distintas y a más corriente menos tiempo")
            K = (t1 / t2).ln() / (i2 / i1).ln()
            Cp = i1 ** K * t1
            ok = ok and _cerca(i2 ** K * t2, Cp, Decimal("1e-30"))
            partes.append("C_p = I^k·t igual en los dos puntos")
        elif k is not None and c_h is not None:
            K, CH, H = _num(k, "k"), _num(c_h, "C_H"), _num(h, "H")
            if min(CH, H) <= 0 or K < 1:
                raise EntradaInvalida("k ≥ 1, C_H > 0 y H > 0")
            Cp = (CH / H) ** K * H
        if K is not None:
            out.update({"k": K, "Cp": Cp})
            tr.anade("peukert", "C_p = I^k·t", despues=f"k = {K}, C_p = {Cp}", motivo="a más corriente, menos capacidad útil")
        if i is not None:
            if Cp is None:
                raise EntradaInvalida("para la autonomía hacen falta puntos o (k, C_H)")
            I = _q(i, "A", "I")
            if I <= 0:
                raise EntradaInvalida("I debe ser > 0")
            t = Cp / I ** K
            out.update({"t": t, "autonomia": DoD * t, "capacidad_efectiva_Ah": I * t})
            tr.anade("autonomia", "t = C_p/I^k; t_útil = DoD·t", despues=f"t = {t} h, útil {DoD * t} h",
                     motivo="la profundidad de descarga limita el uso para no dañar la batería")
            # segundo camino: instante en que el SOC corregido por Peukert llega a 0 (bisección sobre una descarga RK4)
            if q is not None:
                Q = _num(q, "Q")
                Iref = Q / _num(h, "H")
                rate = lambda I_: I_ ** K / Iref ** (K - 1)
                lo, hi = D0, t * 3
                for _ in range(200):
                    mid = (lo + hi) / 2
                    if S0 - rate(I) * mid / Q > 0:
                        lo = mid
                    else:
                        hi = mid
                if c_h is not None and _num(c_h, "C_H") == Q:
                    ok = ok and _cerca((lo + hi) / 2, S0 * t, Decimal("1e-20"))
                    partes.append("el SOC corregido por Peukert llega a 0 en t = SOC₀·C_p/I^k")
        if perfil is not None:
            if q is None:
                raise EntradaInvalida("el perfil necesita la capacidad Q (Ah)")
            Q = _num(q, "Q")
            if Q <= 0:
                raise EntradaInvalida("Q debe ser > 0")
            pasos = []
            for pr in perfil:
                if len(pr) != 2:
                    raise EntradaInvalida("cada tramo es (I, Δt en horas)")
                pasos.append((_q(str(pr[0]), "A", "I"), _num(str(pr[1]), "Δt")))
            if any(dt < 0 for _, dt in pasos):
                raise EntradaInvalida("Δt ≥ 0")
            soc = S0 - sum((I_ * dt for I_, dt in pasos), D0) / Q
            out.update({"SOC_final": soc, "carga_extraida_Ah": sum((I_ * dt for I_, dt in pasos), D0)})
            if soc < 0:
                ok = False
                partes.append("FUERA DE RANGO: el perfil descarga más que la capacidad (SOC < 0)")
            # segundo camino: RK4 de dSOC/dt = −I/Q con pasos fijos por tramo
            x = S0
            for I_, dt in pasos:
                n = 200
                hh = dt / n
                for _ in range(n):
                    f = lambda s_: -I_ / Q
                    k1 = f(x); k2 = f(x + hh / 2 * k1); k3 = f(x + hh / 2 * k2); k4 = f(x + hh * k3)
                    x += hh / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
            if soc >= 0:
                ok = ok and _cerca(x, soc, Decimal("1e-30"))
                partes.append("RK4 de dSOC/dt = −I/Q coincide")
            tr.anade("soc", "SOC = SOC₀ − (1/Q)∫I dt", despues=f"SOC final = {soc}",
                     motivo="contaje de culombios: la carga extraída entre la capacidad")
            if rint is not None and voc_lleno is not None and voc_vacio is not None and pasos:
                Rt, V1, V0 = _q(rint, "ohm", "Rint"), _q(voc_lleno, "V", "Voc_lleno"), _q(voc_vacio, "V", "Voc_vacio")
                voc = V0 + (V1 - V0) * max(D0, min(Decimal(1), soc))
                out["Vterminal"] = voc - pasos[-1][0] * Rt
        if not out:
            raise EntradaInvalida("no hay nada que calcular")
    det = "; ".join(partes) if partes else "fórmulas directas"
    return _res(calc, "C_p = I^k·t", out, "batería", tr, ok, det, "h",
                hipotesis=("k constante", "sin temperatura ni envejecimiento"))


# ---------------------------------------------------------------------------
# PW-21 (cont.): ecuación de Nernst y modelo de Thévenin R0 + R1‖C1
# ---------------------------------------------------------------------------

N_A = Decimal("6.02214076e23")            # Avogadro (exacta SI)
R_GAS = N_A * K_B                         # 8.314462618… J/(mol·K), exacta por definición
F_FARADAY = N_A * Q_C                     # 96485.33212… C/mol, exacta por definición

registra(Calculadora(
    "CI-CALC-nernst", "potencia", "Ecuación de Nernst: potencial de una celda fuera del estado estándar",
    (("E0", "V"), ("n", "1"), ("T", "K"), ("Q", "1"), ("productos", "lista (a, ν)"), ("reactivos", "lista (a, ν)")),
    ("E", "E0_celda", "Q", "pendiente_decada", "dG", "dG0", "K"),
    "E°celda = E°cátodo − E°ánodo; E = E° − (R·T/(n·F))·ln Q, Q = Π a_prod^ν / Π a_reac^ν; "
    "por década de Q: −R·T·ln10/(n·F); ΔG° = −n·F·E°, K = exp(n·F·E°/(R·T))",
    "actividades dadas (sin coeficientes de actividad calculados); equilibrio en el electrodo; E° a la T dada",
    "energía libre: ΔG = −n·F·E° + R·T·ln Q y E = −ΔG/(n·F)", "PW"))


def calc_nernst(e0: str | None = None, n: str = "1", t: str = "298.15 K", q: str | None = None,
                productos: list | None = None, reactivos: list | None = None,
                e0_catodo: str | None = None, e0_anodo: str | None = None):
    """Potencial de Nernst ``E = E° − (RT/nF)·ln Q`` con ``Q`` dado o desde actividades y coeficientes.

    ``E°`` se da directamente o como ``E°cátodo − E°ánodo`` (potenciales estándar de reducción de las
    dos semirreacciones). Devuelve también ``ΔG°``, ``ΔG`` y la constante de equilibrio ``K``.
    """
    calc = CALC["CI-CALC-nernst"]
    if (e0 is None) == (e0_catodo is None or e0_anodo is None):
        raise EntradaInvalida("da E0 o bien E0_catodo y E0_anodo (una de las dos formas)")
    if e0 is not None and (e0_catodo is not None or e0_anodo is not None):
        raise EntradaInvalida("da E0 o bien E0_catodo y E0_anodo, no ambas")
    N, T = _num(n, "n"), _q(t, "K", "T")
    if e0 is not None:
        E0 = _q(e0, "V", "E0")
    else:
        E0 = _q(e0_catodo, "V", "E0_catodo") - _q(e0_anodo, "V", "E0_anodo")
    if N <= 0 or N != N.to_integral_value():
        raise EntradaInvalida("n (electrones intercambiados) debe ser un entero > 0")
    if T <= 0:
        raise EntradaInvalida("T debe ser > 0 K")
    if q is not None and (productos is not None or reactivos is not None):
        raise EntradaInvalida("da Q o bien las listas de productos/reactivos (a, ν), no ambas")
    tr = Traza()
    with con_precision():
        if q is not None:
            Q = _num(q, "Q")
        elif productos is None and reactivos is None:
            Q = Decimal(1)                          # estado estándar: E = E°
        else:
            Q = Decimal(1)
            for lista, signo in ((productos or [], 1), (reactivos or [], -1)):
                for par in lista:
                    if len(par) != 2:
                        raise EntradaInvalida("cada especie es (actividad, coeficiente ν)")
                    a, nu = _num(str(par[0]), "a"), _num(str(par[1]), "ν")
                    if a <= 0 or nu <= 0:
                        raise EntradaInvalida("actividades y coeficientes deben ser > 0")
                    Q = Q * a ** nu if signo > 0 else Q / a ** nu
        if Q <= 0:
            raise EntradaInvalida("el cociente de reacción Q debe ser > 0")
        kt = R_GAS * T / (N * F_FARADAY)
        E = E0 - kt * Q.ln()
        pend = kt * Decimal(10).ln()
        tr.anade("nernst", "E = E° − (RT/nF)·ln Q", despues=f"Q = {Q}, RT/nF = {kt} V, E = {E} V",
                 motivo="las actividades distintas de 1 desplazan el potencial del valor estándar")
        # segundo camino: energía libre de Gibbs
        dG0 = -N * F_FARADAY * E0
        dG = dG0 + R_GAS * T * Q.ln()
        E_g = -dG / (N * F_FARADAY)
        ok = _cerca(E_g, E, Decimal("1e-40"))
        K = (E0 / kt).exp()                         # ΔG° = −RT·ln K
        ok = ok and _cerca(-R_GAS * T * K.ln(), dG0, Decimal("1e-40"))
        out = {"E": E, "E0_celda": E0, "Q": Q, "RT_nF": kt, "pendiente_decada": pend, "dG": dG, "dG0": dG0,
               "K": K}
    det = f"ΔG = ΔG° + RT·ln Q ⇒ E = −ΔG/(nF) = {E_g} V" + ("" if ok else " DIFIERE")
    return _res(calc, "E = E° − (RT/nF)·ln Q", out, "Nernst", tr, ok, det, "V",
                hipotesis=("actividades dadas", "E° a la temperatura dada"))


registra(Calculadora(
    "CI-CALC-pila-concentracion", "potencia",
    "Pila de concentración M | M^{n+}(c_a) ‖ M^{n+}(c_c) | M: potencial y equilibrio por balance de materia",
    (("c_anodo", "M"), ("c_catodo", "M"), ("n", "1"), ("T", "K"), ("V_anodo", "L"), ("V_catodo", "L")),
    ("E_inicial", "E_equilibrio", "c_equilibrio", "avance_mol", "carga_C"),
    "E = −(RT/nF)·ln(c_a/c_c); la pila funciona (ξ mol de M pasan a iones en el ánodo y se depositan en el cátodo) "
    "hasta c_a + ξ/V_a = c_c − ξ/V_c, donde E = 0",
    "actividades = concentraciones; volúmenes constantes (por defecto iguales); los electrodos no se agotan",
    "bisección de E(ξ) = 0 sobre el avance ξ con la ecuación de Nernst", "PW"))


def calc_pila_concentracion(c_anodo: str, c_catodo: str, n: str = "2", t: str = "298.15 K",
                            v_anodo: str | None = None, v_catodo: str | None = None):
    """Potencial inicial y estado de equilibrio de una pila de concentración (mismo par en las dos semiceldas).

    Sin volúmenes se suponen iguales (es lo que hacen los libros cuando no los dan; queda en las hipótesis)."""
    calc = CALC["CI-CALC-pila-concentracion"]
    ca, cc = _num(c_anodo, "c_ánodo"), _num(c_catodo, "c_cátodo")
    N, T = _num(n, "n"), _q(t, "K", "T")
    if (v_anodo is None) != (v_catodo is None):
        raise EntradaInvalida("da los dos volúmenes o ninguno")
    Va = _num(v_anodo.replace("L", "").strip(), "V_ánodo") if v_anodo else Decimal(1)
    Vc = _num(v_catodo.replace("L", "").strip(), "V_cátodo") if v_catodo else Decimal(1)
    if min(ca, cc, N, T, Va, Vc) <= 0 or N != N.to_integral_value():
        raise EntradaInvalida("concentraciones, volúmenes y T > 0; n entero > 0")
    tr = Traza()
    with con_precision():
        kt = R_GAS * T / (N * F_FARADAY)
        E0 = -kt * (ca / cc).ln()
        # balance: ca + ξ/Va = cc − ξ/Vc ⇒ ξ = (cc − ca)/(1/Va + 1/Vc)
        xi = (cc - ca) / (1 / Va + 1 / Vc)
        ceq = ca + xi / Va
        carga = N * F_FARADAY * abs(xi)
        tr.anade("inicial", "E = −(RT/nF)·ln(c_a/c_c)", despues=f"E = {E0} V",
                 motivo="mismo E° en las dos semiceldas: solo cuenta el cociente de concentraciones")
        tr.anade("equilibrio", "c_a + ξ/V_a = c_c − ξ/V_c", despues=f"ξ = {xi} mol, c = {ceq} M, E = 0 V",
                 motivo="la pila deja de dar tensión cuando las dos concentraciones se igualan")
        # segundo camino: bisección de E(ξ) = 0 con Nernst
        # se ancla en ξ = 0, donde E tiene el signo de E inicial, y se busca el cambio de signo hacia ξ
        e = lambda x: -kt * ((ca + x / Va) / (cc - x / Vc)).ln()   # noqa: E731
        a, b, signo = Decimal(0), xi * 2, E0 > 0
        if xi == 0:
            a = b = Decimal(0)
        for _ in range(200):
            m = (a + b) / 2
            if abs(cc - m / Vc) == 0 or (cc - m / Vc) < 0 or (ca + m / Va) <= 0:
                b = m
                continue
            if (e(m) > 0) == signo and e(m) != 0:
                a = m
            else:
                b = m
        ok = _cerca((a + b) / 2, xi, Decimal("1e-40"))
    if ca == cc:
        tr.anade("aviso", "c_a = c_c", despues="ya está en equilibrio", motivo="E = 0 desde el principio")
    return _res(calc, "E = −(RT/nF)·ln(c_a/c_c)",
                {"E_inicial": E0, "E_equilibrio": Decimal(0), "c_equilibrio": ceq, "avance_mol": xi,
                 "carga_C": carga}, f"c_a={c_anodo}, c_c={c_catodo}, n={n}", tr, ok,
                "bisección de E(ξ) = 0 con Nernst sobre el avance", "V",
                hipotesis=("actividades = concentraciones",
                           "volúmenes iguales" if v_anodo is None else "volúmenes dados"))


registra(Calculadora(
    "CI-CALC-bateria-thevenin", "potencia", "Batería: modelo de Thévenin R0 + R1‖C1 con V_oc(SOC)",
    (("Q", "Ah"), ("R0", "ohm"), ("R1", "ohm"), ("C1", "F"), ("perfil", "lista (I, Δt en s)"), ("SOC0", "1"),
     ("Voc_lleno", "V"), ("Voc_vacio", "V"), ("E0", "V"), ("n", "1"), ("T", "K"), ("celdas", "1"), ("V_RC0", "V")),
    ("SOC_final", "V_RC_final", "Vterminal_final", "Vterminal_min", "tramos"),
    "dSOC/dt = −I/(3600·Q); dV_RC/dt = I/C1 − V_RC/(R1·C1); V = V_oc(SOC) − I·R0 − V_RC. Con I constante en "
    "cada tramo: SOC lineal y V_RC = I·R1 + (V_RC,k − I·R1)·e^{−Δt/τ}, τ = R1·C1. V_oc lineal en el SOC o de "
    "Nernst: V_oc = celdas·[E° + (RT/nF)·ln(SOC/(1−SOC))]",
    "I > 0 descarga; corriente constante a tramos; R0, R1, C1 y Q constantes (sin T, SOC ni envejecimiento); "
    "sin histéresis ni autodescarga; la V_oc de Nernst solo existe con 0 < SOC < 1",
    "integración RK4 del sistema [SOC, V_RC] en Decimal con paso h ≤ τ/20 (al menos 400 por tramo; sin concluir si Δt > 10⁴·τ)", "PW"))


def _voc_bateria(soc: Decimal, modelo: tuple) -> Decimal:
    if modelo[0] == "lineal":
        _, v1, v0 = modelo
        return v0 + (v1 - v0) * soc
    _, e0, kt, celdas = modelo
    return celdas * (e0 + kt * (soc / (1 - soc)).ln())


def calc_bateria_thevenin(q: str, r0: str, r1: str, c1: str, perfil: list, soc0: str = "1",
                          voc_lleno: str | None = None, voc_vacio: str | None = None,
                          e0: str | None = None, n: str = "1", t: str = "298.15 K", celdas: str = "1",
                          v_rc0: str = "0 V"):
    """Tensión en bornes con el modelo de Thévenin de primer orden y un perfil de corriente a tramos."""
    calc = CALC["CI-CALC-bateria-thevenin"]
    Q, R0, R1, C1 = _num(q, "Q"), _q(r0, "ohm", "R0"), _q(r1, "ohm", "R1"), _q(c1, "F", "C1")
    S0, VRC0 = _num(soc0, "SOC0"), _q(v_rc0, "V", "V_RC0")
    if Q <= 0 or R0 < 0 or R1 <= 0 or C1 <= 0:
        raise EntradaInvalida("Q, R1 y C1 deben ser > 0 y R0 ≥ 0")
    if not (0 <= S0 <= 1):
        raise EntradaInvalida("0 ≤ SOC0 ≤ 1")
    lineal = voc_lleno is not None and voc_vacio is not None
    if lineal == (e0 is not None):
        raise EntradaInvalida("da V_oc lineal (Voc_lleno y Voc_vacio) o de Nernst (E0, n, T), una de las dos")
    if not perfil:
        raise EntradaInvalida("el perfil necesita al menos un tramo (I, Δt)")
    pasos = []
    for pr in perfil:
        if len(pr) != 2:
            raise EntradaInvalida("cada tramo es (I en A, Δt en s)")
        pasos.append((_q(str(pr[0]), "A", "I"), _q(str(pr[1]), "s", "Δt")))
    if any(dt <= 0 for _, dt in pasos):
        raise EntradaInvalida("Δt > 0 en cada tramo")
    tr = Traza()
    ok, partes = True, []
    with con_precision():
        if lineal:
            V1, V0 = _q(voc_lleno, "V", "Voc_lleno"), _q(voc_vacio, "V", "Voc_vacio")
            if V1 <= V0:
                raise EntradaInvalida("Voc_lleno debe ser mayor que Voc_vacio")
            modelo = ("lineal", V1, V0)
        else:
            E0, N, T, NC = _q(e0, "V", "E0"), _num(n, "n"), _q(t, "K", "T"), _num(celdas, "celdas")
            if N <= 0 or T <= 0 or NC <= 0 or NC != NC.to_integral_value():
                raise EntradaInvalida("n > 0, T > 0 y celdas entero > 0")
            modelo = ("nernst", E0, R_GAS * T / (N * F_FARADAY), NC)
        tau = R1 * C1
        qc = 3600 * Q                              # capacidad en culombios
        soc, vrc = S0, VRC0
        tramos = []
        vmin = None
        for k_, (I_, dt) in enumerate(pasos):
            soc_f = soc - I_ * dt / qc
            if modelo[0] == "nernst" and not (0 < soc < 1 and 0 < soc_f < 1):
                raise EntradaInvalida(f"tramo {k_ + 1}: la V_oc de Nernst exige 0 < SOC < 1 "
                                      f"(SOC {soc} → {soc_f}); fuera de ese intervalo diverge")
            if not (0 <= soc_f <= 1):
                ok = False
                partes.append(f"FUERA DE RANGO: el tramo {k_ + 1} lleva el SOC a {soc_f}")
            v_ini = _voc_bateria(soc, modelo) - I_ * R0 - vrc       # justo tras el escalón de corriente
            vrc_f = I_ * R1 + (vrc - I_ * R1) * (-dt / tau).exp()
            v_fin = _voc_bateria(soc_f, modelo) - I_ * R0 - vrc_f
            # mínimo dentro del tramo: V(t) es monótona salvo que V_oc y V_RC tiren en sentidos opuestos;
            # se toma el mínimo de los extremos y de una malla de 64 puntos (declarado como muestreo)
            muestras = [v_ini, v_fin]
            for j in range(1, 64):
                tt = dt * j / 64
                s_ = soc - I_ * tt / qc
                vr = I_ * R1 + (vrc - I_ * R1) * (-tt / tau).exp()
                muestras.append(_voc_bateria(s_, modelo) - I_ * R0 - vr)
            vmin = min([vmin] + muestras if vmin is not None else muestras)
            tramos.append({"I": I_, "dt": dt, "SOC": soc_f, "V_RC": vrc_f, "V_inicio": v_ini, "V_fin": v_fin})
            soc, vrc = soc_f, vrc_f
        out = {"SOC_final": soc, "V_RC_final": vrc, "Vterminal_final": tramos[-1]["V_fin"],
               "Vterminal_min": vmin, "tau": tau, "tramos": tramos}
        tr.anade("thevenin", "V = V_oc(SOC) − I·R0 − V_RC",
                 despues=f"τ = {tau} s; SOC final = {soc}; V final = {tramos[-1]['V_fin']} V",
                 motivo="R0 da la caída instantánea; R1‖C1 la relajación lenta de la polarización")
        # segundo camino: RK4 del sistema acoplado
        # paso h ≤ τ/20 (error global de RK4 ≲ (h/τ)⁴/120·e⁻¹ ≈ 2e-8 relativo a la escala) y al menos 400;
        # un tramo que pida más de 200 000 pasos (Δt > 10⁴ τ) deja el segundo camino sin concluir
        x_soc, x_vrc = S0, VRC0
        concluyente = True
        for I_, dt in pasos:
            m = max(400, int((20 * dt / tau).to_integral_value(rounding="ROUND_CEILING")))
            if m > 200_000:
                concluyente = False
                break
            h_ = dt / m
            fs = -I_ / qc
            f_ = lambda vr: I_ / C1 - vr / tau
            for _ in range(m):
                k1 = f_(x_vrc); k2 = f_(x_vrc + h_ / 2 * k1); k3 = f_(x_vrc + h_ / 2 * k2); k4 = f_(x_vrc + h_ * k3)
                x_vrc += h_ / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
                x_soc += h_ * fs
        if not concluyente:
            ok = False
            partes.append("SIN VERIFICAR: un tramo dura más de 10⁴·τ y el RK4 de paso τ/20 no se ejecuta "
                          "(trocea el perfil o comprueba a mano que V_RC = I·R1 en ese tramo)")
        else:
            escala = max(abs(VRC0), max(abs(I_ * R1) for I_, _ in pasos), Decimal(1))
            bien = _cerca(x_vrc / escala, vrc / escala, Decimal("1e-7")) and _cerca(x_soc, soc, Decimal("1e-30"))
            ok = ok and bien
            partes.append(f"RK4 (h ≤ τ/20, ≥ 400 pasos por tramo): SOC = {x_soc}, V_RC = {x_vrc}"
                          + ("" if bien else " DIFIERE"))
    det = "; ".join(partes)
    return _res(calc, "V = V_oc(SOC) − I·R0 − V_RC", out, "batería (Thévenin)", tr, ok, det, "V",
                hipotesis=("parámetros constantes", "corriente constante a tramos", "sin histéresis"))


# ---------------------------------------------------------------------------
# PW-22: dB en EMC y blindaje
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-emc-db", "potencia", "dB en EMC: conversiones, suma de fuentes, margen y blindaje",
    (("niveles", "lista dBµV"), ("fases", "lista °"), ("limite", "dBµV"), ("f", "Hz"), ("t", "m"), ("sigma", "S/m")),
    ("suma_nocoherente", "suma_coherente", "margen", "delta", "A", "R", "B", "SE"),
    "dBµV = dBm + 107 (50 Ω); suma no coherente 10·log Σ10^(L/10); δ = 1/√(πfμ₀σ); A = 8,686·t/δ; SE = A + R + B",
    "misma impedancia de referencia para todos los niveles; lámina plana en campo lejano de onda plana",
    "transmisión exacta de una lámina conductora (T = 4η₀Z_m e^{−γt}/[(η₀+Z_m)² − (η₀−Z_m)² e^{−2γt}])", "PW"))


def calc_emc_db(niveles: list | None = None, fases: list | None = None, limite: str | None = None,
                f: str | None = None, t: str | None = None, sigma: str = "5.8e7", mur: str = "1"):
    """Suma de niveles en dB (coherente o no), margen frente al límite y eficacia de blindaje de una lámina."""
    calc = CALC["CI-CALC-emc-db"]
    tr = Traza()
    out: dict = {}
    ok, partes = True, []
    with con_precision():
        if niveles is not None:
            Ls = [_num(str(x), "nivel") for x in niveles]
            if len(Ls) < 1:
                raise EntradaInvalida("faltan niveles")
            pot = [Decimal(10) ** (L / 10) for L in Ls]
            out["suma_nocoherente"] = 10 * sum(pot, D0).log10()
            if fases is not None:
                if len(fases) != len(Ls):
                    raise EntradaInvalida("hay un nivel por fase")
                pi = decimal_pi()
                re = sum((Decimal(10) ** (L / 20) * decimal_cos(_num(str(p_), "fase") * pi / 180) for L, p_ in zip(Ls, fases)), D0)
                im = sum((Decimal(10) ** (L / 20) * decimal_sin(_num(str(p_), "fase") * pi / 180) for L, p_ in zip(Ls, fases)), D0)
                m2 = re * re + im * im
                if m2 <= Decimal("1e-30") * sum((Decimal(10) ** (L / 20) for L in Ls), D0) ** 2:
                    raise EntradaInvalida("los fasores se anulan: nivel coherente −∞ dB")
                out["suma_coherente"] = 10 * m2.log10()
                ok = ok and out["suma_coherente"] <= 20 * sum((Decimal(10) ** (L / 20) for L in Ls), D0).log10() + Decimal("1e-30")
                partes.append("coherente ≤ suma aritmética de amplitudes")
            # dos niveles iguales: no coherente = +3,01 dB; coherente en fase = +6,02 dB
            ok = ok and out["suma_nocoherente"] >= max(Ls) - Decimal("1e-30")
            partes.append("suma no coherente ≥ máximo")
            if limite is not None:
                lim = _num(limite, "limite")
                out["margen"] = lim - out["suma_nocoherente"]
            tr.anade("suma", "10·log Σ10^(L/10)", despues=f"{out['suma_nocoherente']} dB", motivo="las potencias no coherentes se suman")
        # conversión dBm ↔ dBµV con 50 Ω
        out["dBuV_menos_dBm"] = 90 + (50 * Decimal(1)).log10() * 10
        if f is not None and t is not None:
            ff, tt, sg, mr = _q(f, "Hz", "f"), _q(t, "m", "t"), _num(sigma, "sigma"), _num(mur, "mur")
            if min(ff, tt, sg, mr) <= 0:
                raise EntradaInvalida("f, t, σ y μr deben ser > 0")
            mu = MU0 * mr
            delta = 1 / decimal_sqrt(decimal_pi() * ff * mu * sg)
            A = Decimal("8.686") * tt / delta
            w = 2 * decimal_pi() * ff
            zm = Z(1, 1) * decimal_sqrt(w * mu / (2 * sg))              # Z_m = (1+j)√(ωμ/2σ)
            R = 20 * (ETA0 / (4 * zm.abs())).log10()
            g = Z(1, 1) / delta
            gam_r = (Z(ETA0) - zm) / (Z(ETA0) + zm)
            B = 20 * (1 - gam_r * gam_r * (-(g * (2 * tt))).exp()).abs().log10()
            SE = A + R + B
            out.update({"delta": delta, "delta_um": delta * Decimal("1e6"), "A": A, "R": R, "B": B, "SE": SE})
            tr.anade("blindaje", "SE = A + R + B", despues=f"δ = {delta} m, A = {A} dB, R = {R} dB, B = {B} dB, SE = {SE} dB",
                     motivo="absorción dentro del metal + reflexión en las interfaces + reflexiones múltiples")
            # segundo camino: transmisión exacta de la lámina
            e0 = Z(ETA0)
            ee = (-(g * tt)).exp()
            den = (e0 + zm) * (e0 + zm) - (e0 - zm) * (e0 - zm) * ee * ee
            T = (4 * e0 * zm * ee) / den
            SE_exacta = -20 * T.abs().log10()
            out["SE_exacta"] = SE_exacta
            ok = ok and abs(SE_exacta - SE) <= Decimal("0.05") + Decimal("0.01") * SE
            partes.append(f"transmisión exacta de la lámina: SE = {SE_exacta} dB")
        if not (niveles or (f and t)):
            raise EntradaInvalida("da niveles o (f, t)")
    det = "; ".join(partes) if ok and partes else ("DIFIERE: " + "; ".join(partes) if partes else "fórmulas directas")
    return _res(calc, "SE = A + R + B", out, "EMC", tr, ok, det, "dB", hipotesis=("onda plana", "lámina plana"))


# ---------------------------------------------------------------------------
# PW-23: acoplamientos
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-acoplamiento", "potencia", "Acoplamiento capacitivo e inductivo y par trenzado",
    (("V", "V"), ("f", "Hz"), ("Cm", "F"), ("Cg", "F"), ("R", "ohm"), ("M", "H"), ("I", "A"), ("areas", "lista")),
    ("Vn_cap", "fase_cap", "Vn_ind", "residuo_trenzado"),
    "V_n = jωC_mR·V/(1 + jωR(C_m+C_g)) (paso alto); V = jωM·I; par trenzado: residuo = |Σ ±A_k|/Σ A_k",
    "acoplamiento lineal de un solo condensador/inductancia mutua; áreas alternando signo",
    "MNA de CA de producción (divisor C_m–R∥C_g y red en T de la inductancia mutua)", "PW"))


def calc_acoplamiento(v: str | None = None, f: str = "1 MHz", cm: str | None = None, cg: str = "0 F",
                      r: str | None = None, m: str | None = None, i: str | None = None,
                      areas: list | None = None, la: str = "1 H"):
    """Ruido inducido capacitiva e inductivamente y cancelación en un par trenzado."""
    from academic_core.domain.circuits.ac import magnitude, solve_ac
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.units import Quantity, parse_unit
    calc = CALC["CI-CALC-acoplamiento"]
    ff = _q(f, "Hz", "f")
    if ff <= 0:
        raise EntradaInvalida("f debe ser > 0")
    P = lambda x, u: Quantity(x, parse_unit(u))
    tr = Traza()
    out: dict = {}
    ok, partes = True, []
    with con_precision():
        w = 2 * decimal_pi() * ff
        if cm is not None:
            if v is None or r is None:
                raise EntradaInvalida("el acoplamiento capacitivo necesita V y R")
            V, Cm, Cg, R = _q(v, "V", "V"), _q(cm, "F", "Cm"), _q(cg, "F", "Cg"), _q(r, "ohm", "R")
            if min(V, Cm, R) <= 0 or Cg < 0:
                raise EntradaInvalida("V, Cm, R > 0 y Cg ≥ 0")
            num = Z(0, w * Cm * R * V)
            den = Z(1, w * R * (Cm + Cg))
            Vn = num / den
            out["Vn_cap"], out["fase_cap_grados"] = Vn.abs(), decimal_atan(Vn) * 180 / decimal_pi()
            out["Vn_cap_baja_frecuencia"] = w * Cm * R * V
            out["corte_paso_alto_Hz"] = 1 / (2 * decimal_pi() * R * (Cm + Cg))
            tr.anade("capacitivo", "V_n = jωC_mR·V/(1 + jωR(C_m+C_g))", despues=f"|V_n| = {Vn.abs()} V",
                     motivo="un condensador parásito deriva la señal: el ruido crece con la frecuencia hasta el corte")
            c = Circuit("cap")
            c.add(Component("V1", "V", P(V, "V"), {"+": "a", "-": "0"}))
            c.add(Component("C1", "C", P(Cm, "F"), {"1": "a", "2": "o"}))
            c.add(Component("R1", "R", P(R, "ohm"), {"1": "o", "2": "0"}))
            if Cg > 0:
                c.add(Component("C2", "C", P(Cg, "F"), {"1": "o", "2": "0"}))
            try:
                vm = magnitude(solve_ac(c, P(ff, "Hz")).voltage_of("o"))
                ok = ok and _cerca(vm, Vn.abs(), Decimal("1e-20"))
                partes.append(f"MNA de CA: |V_n| = {vm} V")
            except Exception as exc:
                ok = False
                partes.append(f"el MNA de CA falló: {exc}")
        if m is not None:
            if i is None:
                raise EntradaInvalida("el acoplamiento inductivo necesita I")
            M, I = _q(m, "H", "M"), _q(i, "A", "I")
            LA = _q(la, "H", "La")
            if min(M, I) <= 0 or LA <= M:
                raise EntradaInvalida("M, I > 0 y La > M (para la red en T equivalente)")
            Vi = w * M * I
            out["Vn_ind"] = Vi
            tr.anade("inductivo", "V = jωM·I", despues=f"|V| = {Vi} V", motivo="el flujo variable de la línea agresora atraviesa el lazo víctima")
            c = Circuit("ind")
            c.add(Component("I1", "I", P(I, "A"), {"+": "a", "-": "0"}))
            c.add(Component("L1", "L", P(LA - M, "H"), {"1": "a", "2": "x"}))
            c.add(Component("L2", "L", P(M, "H"), {"1": "x", "2": "0"}))
            c.add(Component("L3", "L", P(LA - M, "H"), {"1": "x", "2": "o"}))
            c.add(Component("R1", "R", P(Decimal("1e12"), "ohm"), {"1": "o", "2": "0"}))
            try:
                vm = magnitude(solve_ac(c, P(ff, "Hz")).voltage_of("o"))
                ok = ok and _cerca(vm, Vi, Decimal("1e-9"))
                partes.append(f"red en T de la inductancia mutua (MNA de CA): |V| = {vm} V")
            except Exception as exc:
                ok = False
                partes.append(f"el MNA de CA falló: {exc}")
        if areas is not None:
            A = [_num(str(a), "área") for a in areas]
            if len(A) < 2:
                raise EntradaInvalida("el par trenzado necesita al menos 2 vueltas")
            signos = [(-1) ** k for k in range(len(A))]
            neto = sum((s * a for s, a in zip(signos, A)), D0)
            tot = sum((abs(a) for a in A), D0)
            out["residuo_trenzado"] = abs(neto) / tot if tot else D0
            out["areas_netas"] = neto
            tr.anade("trenzado", "Σ(−1)^k·A_k", despues=f"residuo = {out['residuo_trenzado']}",
                     motivo="cada vuelta invierte el sentido del lazo: los ruidos inducidos de vueltas vecinas se restan")
            # segundo camino: la FEM total con un campo uniforme B(t) es jωB·A_neto: lineal en el área neta
            ok = ok and (len(A) % 2 == 0 and all(a == A[0] for a in A)) <= (out["residuo_trenzado"] == 0)
            partes.append("áreas iguales y número par de vueltas ⇒ residuo 0")
        if not out:
            raise EntradaInvalida("no hay nada que calcular")
    det = "; ".join(partes) if partes else "fórmulas directas"
    return _res(calc, "V_n = jωC_mRV/(1+jωR(C_m+C_g))", out, "acoplamiento", tr, ok, det, "V",
                hipotesis=("acoplamiento lineal",))


def decimal_atan(z: Z) -> Decimal:
    from academic_core.domain.circuits.math.trig import decimal_atan2
    return decimal_atan2(z.i, z.r)


# ---------------------------------------------------------------------------
# PW-24: filtros EMI y condensadores reales
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-filtro-emi", "potencia", "Filtro EMI LC y condensadores reales (ESR/ESL, anti-resonancia)",
    (("L", "H"), ("C", "F"), ("Rs", "ohm"), ("RL", "ohm"), ("f", "Hz"), ("condensadores", "lista (C, ESR, ESL)")),
    ("fc", "pendiente", "IL", "f_autoresonancia", "f_antiresonancia", "Zpico"),
    "f_c = 1/(2π√(LC)) con 40 dB/déc; IL = 20 log|(A·R_L + B + C·R_sR_L + D·R_s)/(R_s+R_L)|; "
    "f_r = 1/(2π√(ESL·C)); anti-resonancia en Im Z = 0",
    "LC ideal en L (o con ESR/ESL de la C si se da); condensadores en paralelo sin acoplo",
    "MNA de CA de producción del filtro; anti-resonancia de dos condensadores sin pérdidas con su fórmula cerrada", "PW"))


def calc_filtro_emi(l: str | None = None, c: str | None = None, rs: str = "50 ohm", rl: str = "50 ohm",
                    f: str | None = None, condensadores: list | None = None, f_barrido: list | None = None):
    """Pérdida de inserción del filtro LC y resonancias de condensadores reales en paralelo."""
    from academic_core.domain.circuits.ac import magnitude, solve_ac
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.units import Quantity, parse_unit
    calc = CALC["CI-CALC-filtro-emi"]
    P = lambda x, u: Quantity(x, parse_unit(u))
    tr = Traza()
    out: dict = {}
    ok, partes = True, []
    with con_precision():
        pi = decimal_pi()
        if l is not None and c is not None:
            L, C, Rs, RL = _q(l, "H", "L"), _q(c, "F", "C"), _q(rs, "ohm", "Rs"), _q(rl, "ohm", "RL")
            if min(L, C, Rs, RL) <= 0:
                raise EntradaInvalida("L, C, Rs y RL deben ser > 0")
            fc = 1 / (2 * pi * decimal_sqrt(L * C))
            out.update({"fc": fc, "pendiente_dB_dec": Decimal(40)})
            if f is not None:
                ff = _q(f, "Hz", "f")
                if ff <= 0:
                    raise EntradaInvalida("f debe ser > 0")
                w = 2 * pi * ff
                # ABCD de L serie y C paralelo: [[1, jωL],[0,1]]·[[1,0],[jωC,1]]
                A = Z(1 - w * w * L * C); B = Z(0, w * L); Cc = Z(0, w * C); Dd = Z(1)
                T = (A * RL + B + Cc * Rs * RL + Dd * Rs) / (Rs + RL)
                IL = 20 * T.abs().log10()
                out["IL"] = IL
                tr.anade("IL", "IL = 20 log|…|", despues=f"IL({ff} Hz) = {IL} dB (f_c = {fc} Hz)",
                         motivo="por encima de f_c cada década aporta 40 dB; cerca de f_c puede haber amplificación")
                c_ = Circuit("emi")
                c_.add(Component("V1", "V", P(Decimal(1), "V"), {"+": "s", "-": "0"}))
                c_.add(Component("R1", "R", P(Rs, "ohm"), {"1": "s", "2": "a"}))
                c_.add(Component("L1", "L", P(L, "H"), {"1": "a", "2": "o"}))
                c_.add(Component("C1", "C", P(C, "F"), {"1": "o", "2": "0"}))
                c_.add(Component("R2", "R", P(RL, "ohm"), {"1": "o", "2": "0"}))
                try:
                    vo = magnitude(solve_ac(c_, P(ff, "Hz")).voltage_of("o"))
                    sin_filtro = RL / (Rs + RL)
                    IL_mna = 20 * (sin_filtro / vo).log10()
                    ok = ok and _cerca(IL_mna, IL, Decimal("1e-20"))
                    partes.append(f"MNA de CA: IL = {IL_mna} dB")
                except Exception as exc:
                    ok = False
                    partes.append(f"el MNA de CA falló: {exc}")
        if condensadores is not None:
            caps = []
            for cc in condensadores:
                if len(cc) != 3:
                    raise EntradaInvalida("cada condensador es (C, ESR, ESL)")
                C_, E_, L_ = _q(str(cc[0]), "F", "C"), _q(str(cc[1]), "ohm", "ESR"), _q(str(cc[2]), "H", "ESL")
                if C_ <= 0 or E_ < 0 or L_ <= 0:
                    raise EntradaInvalida("C > 0, ESR ≥ 0 y ESL > 0")
                caps.append((C_, E_, L_))
            srf = [1 / (2 * pi * decimal_sqrt(l_ * c_)) for c_, _, l_ in caps]
            out["f_autoresonancia"] = srf

            def Zpar(freq):
                w = 2 * pi * freq
                y = Z(0)
                for c_, e_, l_ in caps:
                    y = y + 1 / (Z(e_, w * l_ - 1 / (w * c_)))
                return 1 / y

            if len(caps) == 2:
                srf_s = sorted(srf)
                lo, hi = srf_s[0] * Decimal("1.0001"), srf_s[1] * Decimal("0.9999")
                sin_perdidas = all(e_ == 0 for _, e_, _ in caps)

                def imY(freq):
                    w = 2 * pi * freq
                    y = Z(0)
                    for c_, e_, l_ in caps:
                        y = y + 1 / (Z(e_, w * l_ - 1 / (w * c_)))
                    return y.i
                a, b = lo, hi
                if sin_perdidas:
                    # sin pérdidas, Y es imaginaria pura y tiene un único cero entre las dos autorresonancias
                    hay = imY(a) * imY(b) < 0
                    if hay:
                        for _ in range(200):
                            mid = (a * b).sqrt()
                            if imY(a) * imY(mid) <= 0:
                                b = mid
                            else:
                                a = mid
                        fa = (a * b).sqrt()
                else:
                    # con ESR el pico de |Z| (anti-resonancia) se localiza en una rejilla logarítmica y se afina
                    N_ = 600
                    # La rejilla es geométrica: se construye multiplicando por la razón
                    # (una sola potencia) en vez de elevar a Decimal(k)/N_ 601 veces.
                    # Cada paso redondea a 50 cifras; el máximo se afina después por
                    # sección áurea y la salida coincide en las pruebas (ver docs).
                    razon_ = (hi / lo) ** (Decimal(1) / N_)
                    fr_ = [lo]
                    for _ in range(N_):
                        fr_.append(fr_[-1] * razon_)
                    fr_[-1] = hi
                    zz = [Zpar(x_).abs() for x_ in fr_]
                    k_ = max(range(N_ + 1), key=lambda j: zz[j])
                    hay = 0 < k_ < N_
                    if hay:
                        a, b = fr_[k_ - 1], fr_[k_ + 1]
                        gr = (decimal_sqrt(Decimal(5)) - 1) / 2
                        for _ in range(120):
                            c1_, c2_ = b - gr * (b - a), a + gr * (b - a)
                            if Zpar(c1_).abs() > Zpar(c2_).abs():
                                b = c2_
                            else:
                                a = c1_
                        fa = (a + b) / 2
                if hay:
                    out["f_antiresonancia"] = fa
                    out["Zpico"] = Zpar(fa).abs() if not sin_perdidas else None
                    tr.anade("antiresonancia", "pico de |Z| (Im Y = 0) entre las dos autorresonancias", despues=f"f_ar = {fa} Hz, |Z| = {out['Zpico']} Ω",
                             motivo="por debajo de su resonancia un condensador es capacitivo y el otro inductivo: forman un circuito resonante paralelo")
                    # sin pérdidas: ω² = (C1+C2)/(C1C2(L1+L2))
                    (c1, e1, l1), (c2, e2, l2) = caps
                    if e1 == 0 and e2 == 0:
                        wf = decimal_sqrt((c1 + c2) / (c1 * c2 * (l1 + l2)))
                        ok = ok and _cerca(fa, wf / (2 * pi), Decimal("1e-20"))
                        partes.append("anti-resonancia coincide con ω² = (C₁+C₂)/(C₁C₂(L₁+L₂))")
                    else:
                        partes.append("con ESR: pico de |Z| localizado en rejilla y afinado (sin fórmula cerrada)")
                else:
                    out["f_antiresonancia"] = None
                    partes.append("no hay anti-resonancia entre las autorresonancias (una domina)")
            if f_barrido is not None:
                out["Z_barrido"] = [(fb, Zpar(_q(str(fb), "Hz", "f")).abs()) for fb in f_barrido]
        if not out:
            raise EntradaInvalida("da (L, C) o condensadores")
    det = "; ".join(partes) if partes else "fórmulas directas"
    return _res(calc, "IL = 20 log|…| | f_r = 1/(2π√(ESL·C))", out, "filtro EMI", tr, ok, det, "dB",
                hipotesis=("sin acoplo entre condensadores",))


# ---------------------------------------------------------------------------
# PW-25: fiabilidad
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-fiabilidad", "potencia", "Fiabilidad serie/paralelo y aceleración de Arrhenius",
    (("estructura", "árbol (serie/paralelo/λ)"), ("t", "h"), ("Ea", "eV"), ("Tu", "K"), ("Ts", "K")),
    ("R", "MTBF", "lambda_equiv", "AF"),
    "R(t) = e^{−λt}; MTBF = 1/λ; serie ΠR_i; paralelo 1 − Π(1−R_i); FIT = 10⁻⁹/h; AF = exp[(E_a/k)(1/T_u − 1/T_s)]",
    "tasas de fallo constantes (parte plana de la bañera), fallos independientes, sin reparación",
    "enumeración de todos los estados de los componentes y MTBF como ∫R(t)dt", "PW"))


def _hojas(est, acc):
    if isinstance(est, tuple) and est[0] in ("serie", "paralelo"):
        for h in est[1]:
            _hojas(h, acc)
    else:
        acc.append(est)
    return acc


def _R(est, t, lam):
    """Fiabilidad del árbol; hoja = nombre/valor de λ (h⁻¹)."""
    if isinstance(est, tuple):
        tipo, hijos = est
        rs = [_R(h, t, lam) for h in hijos]
        if tipo == "serie":
            p = Decimal(1)
            for r in rs:
                p *= r
            return p
        p = Decimal(1)
        for r in rs:
            p *= 1 - r
        return 1 - p
    return (-lam[est] * t).exp()


def _poli_r(est, hojas, idx):
    """R(t) como polinomio en ``r_i = e^{−λ_i t}``: ``{exponentes: coeficiente}``."""
    cero = tuple(0 for _ in hojas)
    if not isinstance(est, tuple):
        e = [0] * len(hojas)
        e[idx[est]] = 1
        return {tuple(e): Decimal(1)}
    tipo, hijos = est
    partes = [_poli_r(h, hojas, idx) for h in hijos]

    def multiplica(a, b):
        out = {}
        for ka, ca in a.items():
            for kb, cb in b.items():
                k = tuple(x + y for x, y in zip(ka, kb))
                out[k] = out.get(k, Decimal(0)) + ca * cb
        return out

    if tipo == "serie":
        out = {cero: Decimal(1)}
        for parte in partes:
            out = multiplica(out, parte)
        return out
    # paralelo: 1 − Π(1 − R_i)
    prod_ = {cero: Decimal(1)}
    for parte in partes:
        q = {k: -v for k, v in parte.items()}
        q[cero] = q.get(cero, Decimal(0)) + 1
        prod_ = multiplica(prod_, q)
    out = {k: -v for k, v in prod_.items()}
    out[cero] = out.get(cero, Decimal(0)) + 1
    return out


def _mtbf_exacto(est, lam) -> Decimal:
    """``∫₀^∞ R(t)dt`` exacta: se expande ``R`` en exponenciales y se integra término a término.

    La cuadratura de Gauss que había antes necesitaba 400 intervalos para acercarse a
    este valor y aun así se desviaba con tasas de fallo de escalas muy distintas (la
    integral se vuelve un escalón). La expansión es exacta para cualquier árbol y
    cuesta una fracción del tiempo: 2ⁿ términos como mucho (n ≤ 14).
    """
    hojas = list(dict.fromkeys(_hojas(est, [])))
    idx = {h: i for i, h in enumerate(hojas)}
    poli = _poli_r(est, hojas, idx)
    cero = tuple(0 for _ in hojas)
    if poli.get(cero, Decimal(0)) != 0:
        raise EntradaInvalida("R(t) no decae a 0: el MTBF sería infinito")
    tot = Decimal(0)
    for exp, c in poli.items():
        s = Decimal(0)
        for e, h in zip(exp, hojas):
            if e:
                s += e * lam[h]
        if s:
            tot += c / s
    return tot


def _R_estados(est, t, lam):
    """Fiabilidad por enumeración de los 2ⁿ estados (independiente de las fórmulas serie/paralelo)."""
    hojas = _hojas(est, [])
    uniq = list(dict.fromkeys(hojas))
    tot = D0
    def vive(e, estado):
        if isinstance(e, tuple):
            res = [vive(h, estado) for h in e[1]]
            return all(res) if e[0] == "serie" else any(res)
        return estado[e]
    for bits in product((0, 1), repeat=len(uniq)):
        estado = dict(zip(uniq, bits))
        if vive(est, estado):
            p = Decimal(1)
            for h in uniq:
                r = (-lam[h] * t).exp()
                p *= r if estado[h] else 1 - r
            tot += p
    return tot


def _en_tuplas(nodo):
    """El árbol tal como llega de una pantalla o de JSON (listas), en tuplas."""
    return tuple(_en_tuplas(x) for x in nodo) if isinstance(nodo, list | tuple) else nodo


def calc_fiabilidad(estructura, lambdas: dict, t: str, ea: str | None = None, tu: str | None = None,
                    ts: str | None = None, unidad: str = "FIT"):
    """Fiabilidad de un sistema serie/paralelo de componentes con tasa de fallo constante."""
    calc = CALC["CI-CALC-fiabilidad"]
    un = unidad.strip().upper()
    if un not in ("FIT", "1/H"):
        raise EntradaInvalida("unidad de λ: FIT o 1/h")
    T = _num(t.replace("h", "").strip(), "t")
    if T < 0:
        raise EntradaInvalida("t ≥ 0")
    estructura = _en_tuplas(estructura)
    hojas = list(dict.fromkeys(_hojas(estructura, [])))
    if len(hojas) > 14:
        raise EntradaInvalida("máximo 14 componentes distintos para la enumeración de estados")
    lam = {}
    with con_precision():
        for h in hojas:
            if h not in lambdas:
                raise EntradaInvalida(f"falta λ del componente {h!r}")
            v = _num(str(lambdas[h]), f"λ({h})")
            if v <= 0:
                raise EntradaInvalida(f"λ({h}) debe ser > 0")
            lam[h] = v * Decimal("1e-9") if un == "FIT" else v
        tr = Traza()
        R = _R(estructura, T, lam)
        out = {"R": R, "lambdas_h": lam}
        # MTBF = ∫R(t)dt exacta: R es un polinomio en e^{−λ_i t} y cada término se integra
        # en cerrado. La cuadratura anterior (400 intervalos de Gauss) era aproximada y se
        # desviaba mucho con tasas de escalas muy distintas.
        mtbf = _mtbf_exacto(estructura, lam)
        out["MTBF"] = mtbf
        if isinstance(estructura, tuple) and estructura[0] == "serie" and all(not isinstance(h, tuple) for h in estructura[1]):
            out["lambda_equiv"] = sum((lam[h] for h in estructura[1]), D0)
            out["MTBF_serie_exacta"] = 1 / out["lambda_equiv"]
        tr.anade("R", "R(t) del árbol", despues=f"R({T} h) = {R}", motivo="serie: producto; paralelo: 1 − Π(1−R_i)")
        AF = None
        if ea is not None:
            Ea, Tu, Ts = _num(ea.replace("eV", "").strip(), "Ea"), _num(tu, "Tu"), _num(ts, "Ts")
            if min(Ea, Tu, Ts) <= 0:
                raise EntradaInvalida("Ea, Tu y Ts deben ser > 0")
            AF = ((Ea * Q_C / K_B) * (1 / Tu - 1 / Ts)).exp()
            out["AF"] = AF
            tr.anade("arrhenius", "AF = exp[(E_a/k)(1/T_u − 1/T_s)]", despues=f"AF = {AF}",
                     motivo="a más temperatura de ensayo, los mecanismos térmicos se aceleran")
        # segundo camino
        R2 = _R_estados(estructura, T, lam)
        ok = _cerca(R, R2, Decimal("1e-30"))
        det = "R por enumeración de los estados coincide"
        if "MTBF_serie_exacta" in out:
            ok = ok and abs(mtbf - out["MTBF_serie_exacta"]) <= Decimal("1e-8") * out["MTBF_serie_exacta"]
            det += "; MTBF = ∫R dt coincide con 1/Σλ"
        if AF is not None:
            ok = ok and _cerca(AF * ((Ea * Q_C / K_B) * (1 / Ts - 1 / Tu)).exp(), Decimal(1), Decimal("1e-30"))
            det += "; AF(Tu,Ts)·AF(Ts,Tu) = 1"
    return _res(calc, "R(t) del sistema", out, "fiabilidad", tr, ok, det if ok else "DIFIERE", "",
                hipotesis=("λ constante", "fallos independientes"))


# ---------------------------------------------------------------------------
# PW-24 (cont.): filtro de modo común con choke acoplado
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-filtro-modo-comun", "potencia", "Filtro EMI con choke de modo común (dos devanados acoplados)",
    (("L", "H"), ("k", "1"), ("Cy", "F"), ("Cx", "F"), ("Rs", "ohm"), ("RL", "ohm"), ("Rw", "ohm"), ("f", "Hz")),
    ("L_cm", "L_dm", "fc_cm", "fc_dm", "IL_cm", "IL_dm"),
    "dos devanados idénticos de autoinducción L con acoplo k (M = kL): en modo común cada devanado ve "
    "L_cm = L(1+k); en diferencial, L_dm = L(1−k) por línea (la dispersión). Por línea: L en serie (con Rw), "
    "C a masa: Cy en común; Cy + 2·Cx en diferencial (Cx entre líneas, punto medio a masa). "
    "IL = 20 log|(A·R_L + B + C·R_sR_L + D·R_s)/(R_s+R_L)| de cada circuito por línea",
    "excitación simétrica (modo común o diferencial puros) y línea simétrica con Rs y RL por línea a masa; "
    "choke lineal sin saturación, sin pérdidas de núcleo, sin capacidad entre devanados ni parásitas de C; "
    "k constante con la frecuencia",
    "MNA de CA de producción del circuito de dos líneas con el choke como T-equivalente "
    "(L_dispersión = (1−k)L en serie + L_m = kL sobre un transformador ideal 1:1)", "PW"))


def _il_linea(w: Decimal, l_serie: Decimal, rw: Decimal, c_masa: Decimal, rs: Decimal, rl: Decimal) -> Decimal:
    """Pérdida de inserción (dB) del circuito por línea: (Rw + jωL) en serie y C a masa."""
    zs, y = Z(rw, w * l_serie), Z(0, w * c_masa)
    a = Z(1) + zs * y
    t = (a * rl + zs + y * rs * rl + Z(1) * rs) / (rs + rl)
    return 20 * t.abs().log10()


def _choke_mna(l: Decimal, k: Decimal, cy: Decimal, cx: Decimal, rs: Decimal, rl: Decimal, rw: Decimal,
               ff: Decimal, modo: str) -> Decimal:
    """IL (dB) del circuito completo de dos líneas en el MNA de CA, con el choke como T-equivalente."""
    from academic_core.domain.circuits.ac import magnitude, solve_ac
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.units import Quantity, parse_unit
    P = lambda x, u: Quantity(x, parse_unit(u))
    ci = Circuit("choke-modo-comun")
    n = {"r": 0, "l": 0, "c": 0}

    def add(tipo, a, b, valor, unidad):
        n[tipo.lower()] += 1
        ci.add(Component(f"{tipo}{n[tipo.lower()]}", tipo, P(valor, unidad), {"1": a, "2": b}))

    one = P(Decimal(1), "V")
    ci.add(Component("V1", "V", one, {"+": "s1", "-": "0"},
                     parameters={"ac_mag": one, "ac_phase": Decimal(0)}))
    if modo == "cm":
        ci.add(Component("V2", "V", one, {"+": "s2", "-": "0"},
                         parameters={"ac_mag": one, "ac_phase": Decimal(0)}))
    else:                                         # diferencial: la línea 2 recibe −1 V
        ci.add(Component("V2", "V", one, {"+": "0", "-": "s2"},
                         parameters={"ac_mag": one, "ac_phase": Decimal(0)}))
    add("R", "s1", "in1", rs, "ohm")
    add("R", "s2", "in2", rs, "ohm")
    ll, lm = (1 - k) * l, k * l
    ent = {1: "in1", 2: "in2"}
    for i in (1, 2):                              # Rw y L de dispersión en serie por línea
        serie = ([("R", rw, "ohm")] if rw > 0 else []) + ([("L", ll, "H")] if ll > 0 else [])
        for j, (tipo, valor, unidad) in enumerate(serie):
            fin = f"out{i}" if lm == 0 and j == len(serie) - 1 else f"x{i}{j}"
            add(tipo, ent[i], fin, valor, unidad)
            ent[i] = fin
    if lm > 0:
        # L_m sobre el primario y transformador ideal 1:1 (primario ent1→out1, secundario ent2→out2)
        add("L", ent[1], "out1", lm, "H")
        ci.add(Component("T1", "T", P(Decimal(1), "1"), {"1": ent[1], "2": "out1", "3": ent[2], "4": "out2"}))
    add("C", "out1", "0", cy, "F")
    add("C", "out2", "0", cy, "F")
    if cx > 0:
        add("C", "out1", "out2", cx, "F")
    add("R", "out1", "0", rl, "ohm")
    add("R", "out2", "0", rl, "ohm")
    vo = magnitude(solve_ac(ci, P(ff, "Hz")).voltage_of("out1"))
    return 20 * ((rl / (rs + rl)) / vo).log10()


def calc_filtro_modo_comun(l: str, k: str, cy: str, rs: str = "50 ohm", rl: str = "50 ohm",
                           f: str | None = None, cx: str = "0 F", rw: str = "0 ohm"):
    """Filtro de modo común con choke: ``L_cm = L(1+k)``, ``L_dm = L(1−k)``, ``f_c`` e ``IL`` de cada modo."""
    calc = CALC["CI-CALC-filtro-modo-comun"]
    L, K, Cy, Rs, RL = _q(l, "H", "L"), _num(k, "k"), _q(cy, "F", "Cy"), _q(rs, "ohm", "Rs"), _q(rl, "ohm", "RL")
    Cx, Rw = _q(cx, "F", "Cx"), _q(rw, "ohm", "Rw")
    if min(L, Cy, Rs, RL) <= 0 or Cx < 0 or Rw < 0:
        raise EntradaInvalida("L, Cy, Rs y RL deben ser > 0; Cx y Rw ≥ 0")
    if not (0 <= K <= 1):
        raise EntradaInvalida("el acoplo k debe cumplir 0 ≤ k ≤ 1")
    tr = Traza()
    out: dict = {}
    ok, partes = True, []
    with con_precision():
        pi = decimal_pi()
        l_cm, l_dm = L * (1 + K), L * (1 - K)
        c_cm, c_dm = Cy, Cy + 2 * Cx
        fc_cm = 1 / (2 * pi * decimal_sqrt(l_cm * c_cm))
        fc_dm = None if l_dm == 0 else 1 / (2 * pi * decimal_sqrt(l_dm * c_dm))
        out.update({"L_cm": l_cm, "L_dm": l_dm, "L_dm_total": 2 * l_dm, "L_dispersion": l_dm,
                    "L_magnetizante": K * L, "C_cm": c_cm, "C_dm": c_dm, "fc_cm": fc_cm, "fc_dm": fc_dm})
        tr.anade("choke", "M = kL; L_cm = L + M, L_dm = L − M",
                 despues=f"L_cm = {l_cm} H por línea, L_dm = {l_dm} H por línea (dispersión)",
                 motivo="en modo común los flujos se suman y el choke es grande; en diferencial se restan: "
                        "solo actúa la inductancia de dispersión")
        tr.anade("corte", "f_c = 1/(2π√(L·C)) de cada modo",
                 despues=f"f_c,cm = {fc_cm} Hz, f_c,dm = {fc_dm if fc_dm is not None else 'sin dispersión (k = 1)'} Hz",
                 motivo="Cy filtra el modo común; en diferencial se suma 2·Cx (punto medio de Cx a masa)")
        if f is not None:
            ff = _q(f, "Hz", "f")
            if ff <= 0:
                raise EntradaInvalida("f debe ser > 0")
            w = 2 * pi * ff
            il_cm = _il_linea(w, l_cm, Rw, c_cm, Rs, RL)
            il_dm = _il_linea(w, l_dm, Rw, c_dm, Rs, RL)
            out.update({"IL_cm": il_cm, "IL_dm": il_dm})
            tr.anade("IL", "IL = 20 log|…| por línea",
                     despues=f"IL_cm({ff} Hz) = {il_cm} dB, IL_dm = {il_dm} dB",
                     motivo="el choke atenúa mucho más el modo común que el diferencial si k ≈ 1")
            for modo, il in (("cm", il_cm), ("dm", il_dm)):
                try:
                    il_mna = _choke_mna(L, K, Cy, Cx, Rs, RL, Rw, ff, modo)
                    bien = _cerca(il_mna, il, Decimal("1e-15"))
                    ok = ok and bien
                    partes.append(f"MNA de CA ({modo}): IL = {il_mna} dB" + ("" if bien else " DIFIERE"))
                except Exception as exc:
                    ok = False
                    partes.append(f"el MNA de CA ({modo}) falló: {exc}")
    det = "; ".join(partes) if partes else "fórmulas directas (sin frecuencia: sin segundo camino)"
    return _res(calc, "L_cm = L(1+k), L_dm = L(1−k)", out, "filtro de modo común", tr, ok, det, "dB",
                hipotesis=("excitación simétrica", "choke lineal sin capacidad entre devanados", "k constante"))


__all__ = ["calc_bateria", "calc_bateria_thevenin", "calc_nernst", "calc_emc_db", "calc_acoplamiento", "calc_filtro_emi", "calc_filtro_modo_comun",
           "calc_fiabilidad"]
