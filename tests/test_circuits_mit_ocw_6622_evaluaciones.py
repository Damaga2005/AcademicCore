# SPDX-License-Identifier: MIT
"""MIT OCW 6.622 Power Electronics (primavera 2023): evaluaciones 1-8 y 10 con la solucion manuscrita oficial.

Fuente: https://ocw.mit.edu/courses/6-622-power-electronics-spring-2023/ (CC BY-NC-SA 4.0). PDF no versionados (huellas en
docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md: ``mit6_622_s23_assess{01..08,10}_sol.pdf`` y los enunciados ``..._assessment{NN}.pdf``).
Las soluciones son manuscritas y escaneadas (sin texto): se leyeron como imagen (60-70 dpi) y se contrastaron con el
enunciado. Cada prueba usa un oraculo independiente de la solucion impresa (integracion numerica, simulacion conmutada,
algebra simbolica o el solver AC del motor).

Inventario (AGENTS.md):
- A1 rectificador de corriente parcial: P, factor de potencia, distorsion y desplazamiento -> probado (integracion numerica).
- A2 convertidor zeta: solo el balance volt-segundo con las relaciones impresas (la topologia de la figura NO se reconstruye): parcial.
- A3 transformador de tres devanados -> probado (circuito magnetico simbolico con reluctancia -> 0).
- A4 inductor con toma: relacion V2/V1 y rango de D -> parcial (balance volt-segundo impreso; el circuito equivalente es un dibujo).
- A5 modelo termico: aritmetica de la solucion; Rth,jc = 0,27 C/W sale de la grafica del fabricante: no verificable.
- A6 inversor de fuente de corriente: angulos de conmutacion sin tercer armonico -> probado (Fourier); (b) implementacion de interruptores: cualitativo, no probado.
- A7 inversor trifasico PWM seno-triangulo -> probado (simulacion PWM + aritmetica).
- A8 convertidor del patente US 6.551.233: modelo promediado -> probado (simulacion conmutada exacta).
- A10 filtro de entrada: valores L, C, R impresos contra el solver AC del motor; rE de potencia constante -> probado.
- A9 (enunciado sin solucion en el curso) y partes con dibujos o respuestas de texto: no probados.
"""

from __future__ import annotations

import math

import numpy as np
import pytest
import sympy as sp

from academic_core.domain.circuits.ac.solver import solve_ac
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.units import parse_quantity as q

INVENTARIO = {
    "A1": "probado", "A2": "parcial: balance volt-segundo impreso", "A3": "probado", "A4": "parcial: balance volt-segundo y signos",
    "A5": "aritmetica (Rth,jc de grafica del fabricante: no verificado)", "A6(a)": "probado", "A6(b)": "no probado: cualitativo",
    "A7": "probado", "A8": "probado", "A10": "probado", "A9": "sin solucion publicada",
}


# ----------------------------------- A1 -----------------------------------------------------------------
@pytest.mark.parametrize("beta", [0.0, 0.3, math.pi / 6, math.pi / 4, 1.2])
def test_a1_rectificador_de_corriente_parcial(beta):
    """P = (G Vs^2/2)(pi - 2 beta + sin 2 beta)/pi; kp = kd = sqrt((pi - 2 beta + sin 2 beta)/pi); k_theta = 1 (impresos). Oraculo: integracion numerica."""
    G, Vs, N = 0.7, 3.0, 400000
    wt = (np.arange(N) + 0.5) * 2 * np.pi / N
    v = Vs * np.sin(wt)
    cond = ((wt > beta) & (wt < np.pi - beta)) | ((wt > np.pi + beta) & (wt < 2 * np.pi - beta))
    i = np.where(cond, G * Vs * np.sin(wt), 0.0)
    P = np.mean(v * i)
    Vrms, Irms = np.sqrt(np.mean(v ** 2)), np.sqrt(np.mean(i ** 2))
    a1 = 2 * np.mean(i * np.sin(wt))                      # fundamental en fase con v
    b1 = 2 * np.mean(i * np.cos(wt))                      # fundamental en cuadratura (debe ser 0)
    I1rms = np.hypot(a1, b1) / np.sqrt(2)
    f = (np.pi - 2 * beta + np.sin(2 * beta)) / np.pi
    assert abs(P - G * Vs ** 2 / 2 * f) < 2e-4                 # error de cuadratura de una onda con saltos
    kp, kd, kth = P / (Vrms * Irms), I1rms / Irms, math.cos(math.atan2(b1, a1))
    assert abs(kp - math.sqrt(f)) < 1e-4 and abs(kd - math.sqrt(f)) < 1e-4
    assert abs(kth - 1) < 1e-9 and abs(kp - kd * kth) < 1e-4     # kp = kd * k_theta


def test_a1_contraejemplo_beta_cero_da_factor_de_potencia_uno_y_beta_grande_lo_reduce():
    f = lambda b: (math.pi - 2 * b + math.sin(2 * b)) / math.pi
    assert f(0.0) == pytest.approx(1.0) and f(1.2) < f(0.3) < 1.0


# ----------------------------------- A2, A4: balances volt-segundo --------------------------------------
def test_a2_zeta_balance_volt_segundo_impreso():
    """<vL2> = D (V1 - V2 - VC1) + (1-D)(-V2) = 0 con VC1 = -V2 -> V2/V1 = D/(1-D); solo con V1 > 0 (diodo de cuerpo, texto de la solucion)."""
    D, V1, V2, VC1 = sp.symbols("D V1 V2 VC1")
    sol = sp.solve([sp.Eq(VC1, -V2), sp.Eq(D * (V1 - V2 - VC1) + (1 - D) * (-V2), 0)], [V2, VC1], dict=True)[0]
    assert sp.simplify(sol[V2] / V1 - D / (1 - D)) == 0
    assert sp.simplify(sol[VC1] + sol[V2]) == 0
    assert sp.limit(sol[V2] / V1, D, 0) == 0                                # D -> 0: V2 -> 0 (el convertidor apagado)


def test_a4_inductor_con_toma_conversion_y_rango_de_d():
    """D (V1 - V2) + (1-D)(N1/N2) V2 = 0 -> V2/V1 = D/((1 + N1/N2) D - N1/N2); con N1 = N2: D/(2D - 1) < 0 <=> 0 < D < 1/2 (impreso)."""
    D, V1, V2, n = sp.symbols("D V1 V2 n", positive=True)
    sol = sp.solve(sp.Eq(D * (V1 - V2) + (1 - D) * n * V2, 0), V2)[0]
    assert sp.simplify(sol / V1 - D / ((1 + n) * D - n)) == 0
    razon = lambda d: sp.simplify((sol / V1).subs({D: d, n: 1}))
    assert all(razon(sp.Rational(k, 100)) < 0 for k in (1, 10, 25, 49))      # D < 0,5: V2 < 0 con V1 > 0
    assert all(razon(sp.Rational(k, 100)) > 0 for k in (51, 75, 99))         # D > 0,5: V2 > 0 (viola la polaridad del diodo impresa)
    assert razon(sp.Rational(1, 2)) == sp.zoo                                 # D = 0,5: divergencia (denominador nulo)


# ----------------------------------- A3 ----------------------------------------------------------------
def test_a3_transformador_de_tres_devanados_con_nucleo_de_reluctancia_nula():
    """I3 = (N3/R)(V1/N1 + V2/N2) (impreso). Oraculo: mmf N_k i_k = U + Rl phi_k, phi1 + phi2 + phi3 = 0, v_k = j w N_k phi_k; v3 = -R i3 (signos de la figura)."""
    N1, N2, N3, R, V1, V2, Rl, w = sp.symbols("N1 N2 N3 R V1 V2 Rl w", positive=True)
    p1, p2, p3, U, i1, i2, i3 = sp.symbols("p1 p2 p3 U i1 i2 i3")
    eqs = [sp.Eq(N1 * i1, U + Rl * p1), sp.Eq(N2 * i2, U + Rl * p2), sp.Eq(N3 * i3, U + Rl * p3),
           sp.Eq(p1 + p2 + p3, 0), sp.Eq(V1, sp.I * w * N1 * p1), sp.Eq(V2, sp.I * w * N2 * p2),
           sp.Eq(-R * i3, sp.I * w * N3 * p3)]
    sol = sp.solve(eqs, [p1, p2, p3, U, i1, i2, i3], dict=True)[0]
    i3_ideal = sp.limit(sol[i3], Rl, 0)
    # el signo depende de la orientacion de los devanados en la figura: la amplitud es la impresa
    assert sp.simplify(sp.Abs(i3_ideal) - N3 / R * (V1 / N1 + V2 / N2)) == 0 or sp.simplify(i3_ideal + N3 / R * (V1 / N1 + V2 / N2)) == 0 \
        or sp.simplify(i3_ideal - N3 / R * (V1 / N1 + V2 / N2)) == 0


# ----------------------------------- A5 ---------------------------------------------------------------
def test_a5_modelo_termico_aritmetica_impresa():
    """Rth,cs = 4,0 C cm^2/W / 2,5 cm^2 = 1,6 C/W; con Rth,jc = 0,27 (grafica del fabricante), Rth,sa = 10: dT = 6 W * 11,87 = 71,22 C; Tj = 141,22 C (impreso)."""
    rcs = 4.0 / 2.5
    assert rcs == pytest.approx(1.6)
    rjc, rsa, p, ta = 0.27, 10.0, 6.0, 70.0
    dt = p * (rjc + rcs + rsa)
    assert dt == pytest.approx(71.22) and ta + dt == pytest.approx(141.22)
    assert rjc + rcs + rsa == pytest.approx(11.87)
    # contraejemplo: olvidar la almohadilla (Rcs) daria 70 + 6*10.27 = 131.6 C, no 141.2 C
    assert abs(ta + p * (rjc + rsa) - 141.22) > 9


# ----------------------------------- A6 ---------------------------------------------------------------
def test_a6_inversor_de_fuente_de_corriente_sin_tercer_armonico():
    """iL = +Idc en (pi/6, 5pi/6), -Idc en (-5pi/6, -pi/6), 0 fuera (impreso): armonicos impares b_h = 4 Idc cos(h pi/6)/(pi h); el 3o se anula."""
    N, Idc = 600000, 2.0
    wt = (np.arange(N) + 0.5) * 2 * np.pi / N - np.pi
    i = np.where((wt > np.pi / 6) & (wt < 5 * np.pi / 6), Idc, np.where((wt < -np.pi / 6) & (wt > -5 * np.pi / 6), -Idc, 0.0))
    for h in (1, 3, 5, 7, 9, 11):
        bh = 2 * np.mean(i * np.sin(h * wt))
        assert abs(bh - 4 * Idc * math.cos(h * math.pi / 6) / (math.pi * h)) < 2e-5, h
    assert abs(2 * np.mean(i * np.sin(3 * wt))) < 2e-5
    assert all(abs(2 * np.mean(i * np.cos(h * wt))) < 2e-5 for h in (1, 3, 5))        # impar en el tiempo: sin cosenos
    # contraejemplo: con otro angulo (por ejemplo pi/4) el tercer armonico NO se anula
    j = np.where((wt > np.pi / 4) & (wt < 3 * np.pi / 4), Idc, np.where((wt < -np.pi / 4) & (wt > -3 * np.pi / 4), -Idc, 0.0))
    assert abs(2 * np.mean(j * np.sin(3 * wt))) > 0.1


# ----------------------------------- A7 ---------------------------------------------------------------
def test_a7_inversor_trifasico_pwm_seno_triangulo():
    """Vdc = 600 V, m = 1: pico de la fundamental de linea a neutro = Vdc/2 = 300 V; rms 212 V; con P = 75 kW y k_theta = 0,9: I = P/(3 k Vrms) = 131 A (impresos)."""
    vdc, m, nport, fm = 600.0, 1.0, 20000, 1
    n = 4000000
    t = (np.arange(n) + 0.5) / n
    ref = m * np.sin(2 * np.pi * fm * t)
    tri = 2 * np.abs(2 * ((t * nport / 1) % 1) - 1) - 1                      # triangular de -1 a 1
    leg = np.where(ref > tri, vdc / 2, -vdc / 2)                             # tension de rama respecto del punto medio del bus
    pico = 2 * np.mean(leg * np.sin(2 * np.pi * fm * t))
    assert abs(pico - 300) < 1.0
    vrms = 300 / math.sqrt(2)
    assert abs(vrms - 212.13) < 0.01
    irms = 75e3 / (3 * 0.9 * vrms)
    assert abs(irms - 130.9) < 0.1 and abs(irms - 131) < 0.2


# ----------------------------------- A8 ---------------------------------------------------------------
@pytest.mark.parametrize("d", [0.6, 0.75, 0.9])
def test_a8_modelo_promediado_del_convertidor_del_patente(d):
    """L di/dt = vC (2q - 1), C dvC/dt = iL (1 - 2q): promediado: di/dt = (2D-1) vC/L, dvC/dt = (1-2D) iL/C (impreso).
    Oraculo: integracion EXACTA del sistema conmutado (rotaciones de 2x2 por fase) con T << 2 pi sqrt(LC) frente al promediado."""
    L, C, V0 = 1e-3, 1e-6, 100.0
    w0 = 1 / math.sqrt(L * C)
    T = 2 * math.pi / w0 / 2000                                               # T << 2 pi sqrt(LC)

    def avanzar(x, dt, signo):                                                # fase con q = 1 (signo +) o q = 0 (signo -)
        i, v = x
        c, s = math.cos(w0 * dt), math.sin(w0 * dt)
        # q = 1: L i' = v, C v' = -i  -> oscilador; q = 0: L i' = -v, C v' = +i -> oscilador invertido
        z = math.sqrt(L / C)
        if signo > 0:
            return (i * c + v / z * s, v * c - i * z * s)
        return (i * c - v / z * s, v * c + i * z * s)
    x = (0.0, V0)
    t = 0.0
    t_fin = (math.pi / 2) / (abs(2 * d - 1) * w0)                              # cuando el promediado da vC = 0
    muestras = []
    while t < t_fin:
        x = avanzar(x, d * T, +1)
        x = avanzar(x, (1 - d) * T, -1)
        t += T
        muestras.append((t, x))
    w = abs(2 * d - 1) * w0
    for tt, (i, v) in muestras[::max(1, len(muestras) // 20)]:
        assert abs(v - V0 * math.cos(w * tt)) < 0.02 * V0
        assert abs(i - (V0 / math.sqrt(L / C)) * math.sin(w * tt) * np.sign(2 * d - 1)) < 0.03 * V0 / math.sqrt(L / C)
    assert abs(muestras[-1][1][1]) < 0.03 * V0                                 # vC ≈ 0 al final (modelo promediado)


# ----------------------------------- A10 --------------------------------------------------------------
def _filtro(r, l, c, frecuencia):
    """R en paralelo con L entre la fuente y el nudo x, C de x a masa; iX = 1 A sacada de x. Devuelve |iY/iX| y |Zout| a la frecuencia."""
    circ = Circuit("a10")
    for ref, tipo, val, pines in (("V1", "V", "0 V", {"+": "y", "-": "0"}), ("R1", "R", r, {"1": "y", "2": "x"}),
                                  ("L1", "L", l, {"1": "y", "2": "x"}), ("C1", "C", c, {"1": "x", "2": "0"}),
                                  ("I1", "I", "1 A", {"+": "x", "-": "0"})):
        circ.add(Component(ref, tipo, q(val), pines))
    sol = solve_ac(circ, frecuencia)
    assert sol.status.name == "SOLVED", sol.diagnostics
    ir = sol.current_of("R1")
    il = sol.current_of("L1")
    return abs(complex(float(ir.re), float(ir.im)) + complex(float(il.re), float(il.im)))


def test_a10_filtro_de_entrada_valores_impresos_contra_el_solver_ac_del_motor():
    """R = 1 ohm, C = 100/(R wsw) = 15,91 uF, L = 4 R^2 C = 63,7 uH (impresos): |iY/iX| a 1 MHz ≈ 0,01; Q0 = 1/2, wn = 3,14e4 rad/s."""
    wsw = 2 * math.pi * 1e6
    r, c = 1.0, 100 / (1.0 * wsw)
    ind = 4 * r ** 2 * c
    assert abs(c - 15.91e-6) < 0.01e-6 and abs(ind - 63.7e-6) < 0.1e-6
    z_n = math.sqrt(ind / c)
    assert z_n == pytest.approx(2.0) and r / z_n == pytest.approx(0.5)
    assert abs(1 / math.sqrt(ind * c) - 3.14e4) < 0.01e4
    atenuacion = _filtro("1 ohm", f"{ind:.12e} H", f"{c:.12e} F", "1 MHz")
    assert abs(atenuacion - 0.01) / 0.01 < 0.06                                # «approximately 40 dB»
    # pico moderado: |iY/iX| < 10 dB en toda la banda (impreso: bien amortiguado)
    barrido = [_filtro("1 ohm", f"{ind:.12e} H", f"{c:.12e} F", f"{f:.6e} Hz") for f in np.logspace(2, 7, 16)]
    assert max(barrido) < 10 ** (10 / 20) and 1.0 <= max(barrido) < 1.1548      # pico 2/sqrt(3) con Q0 = 1/2


def _h(q0, w):
    """|Hi(jw)| normalizado (w0 = 1): Hi = (s + R/L)/(R C s^2 + s + R/L) con R/L = Q0 w0 y R C = Q0/w0 (impreso)."""
    s = 1j * w
    return abs((s + q0) / (q0 * s * s + s + q0))


def test_a10_analitica_del_filtro_modulo_en_w0_y_umbral_de_q():
    """|Hi(j w0)| = sqrt(1 + Q0^2) (impreso); |Hi|max < sqrt(2) justo cuando Q0 < 0,92 (impreso; umbral exacto 0,9239)."""
    for q0 in (0.5, 1.0, 2.0):
        assert abs(_h(q0, 1.0) - math.sqrt(1 + q0 ** 2)) < 1e-12
    ws = np.logspace(-3, 3, 60001)
    pico = lambda q0: max(_h(q0, w) for w in ws)
    assert pico(0.5) == pytest.approx(2 / math.sqrt(3), abs=1e-4)             # Q0 = 1/2: pico 1,155 (1,25 dB), no 1
    assert pico(0.92) < math.sqrt(2) < pico(0.93)
    assert pico(0.92) < pico(1.0) < pico(1.5)                                  # el pico crece con Q0


def test_a10_b_carga_de_potencia_constante_resistencia_equivalente():
    """P = V I constante: rE = dV/dI = -V^2/P = -40 ohm (impreso); R || rE = R rE/(R + rE) = -40/(1 - 40) = 1,026 ohm (impreso 1,02)."""
    po, vx = 10.0, 20.0
    ix = po / vx
    re = -vx / ix
    assert ix == 0.5 and re == pytest.approx(-40.0) and re == pytest.approx(-vx ** 2 / po)
    paralelo = 1.0 * re / (1.0 + re)
    assert abs(paralelo - 1.026) < 1e-3
    # derivada numerica de la caracteristica I(V) = P/V
    h = 1e-6
    assert abs((po / (vx + h) - po / (vx - h)) / (2 * h) - 1 / re) < 1e-6
