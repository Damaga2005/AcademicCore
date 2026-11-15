# SPDX-License-Identifier: MIT
"""MIT OCW 6.012 (otono 2005 en OCW): examen final de primavera 2001, solucion manuscrita ``final_spr01_soln.pdf``.

Fuente: https://ocw.mit.edu/courses/6-012-microelectronic-devices-and-circuits-fall-2005/ (CC BY-NC-SA 4.0). PDF no versionados;
huellas en docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md (solucion y enunciado ``final_spr01.pdf``). Solucion escaneada, leida como
imagen a 72 dpi.

Alcance y limites (AGENTS.md):
- Probado: P1(b) (gm/VDS -> mu Cox; VT = 0,7 V se lee de la grafica del enunciado), P2 (BiCMOS: potencia, cota de RD y excursion de VO2),
  P3 (amplificador bipolar de dos etapas: parametros de los dos puertos y Ai, contra un analisis nodal exacto propio),
  P5 (amplificador CMOS complementario: VGG, ganancia cargada, constantes de tiempo, ancho de banda y excursion, contra un analisis
  nodal exacto en frecuencia propio).
- NO probado: P1(a) (croquis de gm), P4 (tabla cualitativa de ancho de banda), P3(a)(b) dibujos de los modelos de dos puertos.
- Las respuestas impresas usan aproximaciones (circuito abierto de constantes de tiempo, Rs >> Rin1, etc.); el analisis exacto
  muestra cuanto se alejan.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

INVENTARIO = {
    "P1(b)": "probado (VT leida de la grafica)", "P1(a)": "no probado: croquis", "P2(a)(b)(c)": "probado",
    "P3(a)(b)(c)": "probado (nodal exacto vs aproximacion impresa)", "P4": "no probado: tabla cualitativa",
    "P5(a)-(d)": "probado (nodal exacto en frecuencia)",
}
VT = 0.025


def test_p1b_mu_cox_desde_gm_en_el_primer_trazo_lineal():
    """gm = (W/L) mu Cox VDS con VDS = 0,25 V, gm ≈ 0,7 mS, W/L = 46,5/1,5 = 31: mu Cox = 9,0e-5 A/V^2 = 90 uA/V^2 (impreso 9e-5)."""
    gm, vds, wl = 0.7e-3, 0.25, 46.5 / 1.5
    mu_cox = gm / (wl * vds)
    assert wl == pytest.approx(31.0) and mu_cox == pytest.approx(9.03e-5, rel=0.001) and abs(mu_cox - 9e-5) / 9e-5 < 0.01


def test_p2_bicmos_potencia_cota_de_rd_y_excursion():
    """(2a) P = (VCC - VEE)(I1 + I2) = 10 V * 6 mA = 60 mW; (2b) RD < (2/I1)(VCC + VT - VICMmax) = 6 kohm; (2c) RD = 5 kohm: VO2min = 2,0 V, VO2max = 3 V, excursion 1 V (impresos)."""
    vcc, vee, i1, i2, vt = 5.0, -5.0, 1e-3, 5e-3, 1.0
    assert (vcc - vee) * (i1 + i2) == pytest.approx(60e-3)
    rd_max = 2 / i1 * (vcc + vt - 3.0)
    assert rd_max == pytest.approx(6e3)
    # oraculo: los M1/M2 se mantienen en saturacion si VD = VCC - (I1/2) RD > VICM - VT; con RD < 6k y VICM = 3 V se cumple
    assert vcc - i1 / 2 * 5e3 > 3.0 - vt and not (vcc - i1 / 2 * 7e3 > 3.0 - vt)         # 5k cumple, 7k no
    # (2c) con RD = 5 kohm: base de Q1/Q2 = VD = 2,5 V; Q satura si VC < VB - VBEon + VCEsat
    rd, rc, vbe_on, vce_sat = 5e3, 1e3, 0.7, 0.2
    vb = vcc - rd * i1 / 2
    assert vb == pytest.approx(2.5)
    vc_min = vb - vbe_on + vce_sat                                                       # tension de colector minima sin saturar
    assert vc_min == pytest.approx(2.0)
    # VO2min: toda la corriente I2 = 5 mA por Q2 daria 0 V (<2): lo limita la saturacion de Q2 -> VO2min = 2,0 V
    assert vcc - i2 * rc < vc_min
    # VO2max: cuanto menos corriente por Q2 mas sube; limita que Q1 no sature: IC1 <= (VCC - vc_min)/RC = 3 mA -> IC2 >= 2 mA
    ic1_max = (vcc - vc_min) / rc
    ic2_min = i2 - ic1_max
    assert ic1_max == pytest.approx(3e-3) and ic2_min == pytest.approx(2e-3)
    vo2_max = vcc - ic2_min * rc
    assert vo2_max == pytest.approx(3.0) and vo2_max - vc_min == pytest.approx(1.0)


def _ai_exacto(rs=2.5e3, rl=2.5e3):
    """Analisis nodal exacto del amplificador de corriente de dos etapas (Q1 base comun, Q2 emisor comun): gm = 40 mS, rpi = 2,5 k, ro = 50 k."""
    gm, rpi, ro = 40e-3, 2.5e3, 50e3
    # nudos: e1, c1 (= b2), c2
    g = np.zeros((3, 3))
    # Q1 (base a masa): rpi entre emisor y masa; ro entre colector y emisor; fuente gm*vbe con vbe = -v_e1, de colector a emisor
    g[0, 0] += 1 / rs + 1 / rpi + 1 / ro
    g[0, 1] += -1 / ro
    g[1, 1] += 1 / ro
    g[1, 0] += -1 / ro
    # fuente gm vbe (vbe = -ve): del colector al emisor dentro del dispositivo: sale del colector (-gm ve) y entra en el emisor
    g[1, 0] += -gm
    g[0, 0] += gm
    # Q2 (emisor a masa): rpi entre c1 y masa; gm*v_c1 del colector c2 a masa; ro entre c2 y masa; RL en c2
    g[1, 1] += 1 / rpi
    g[2, 2] += 1 / ro + 1 / rl
    g[2, 1] += gm
    b = np.array([1.0, 0.0, 0.0])                                                          # is = 1 A inyectada en e1
    v = np.linalg.solve(g, b)
    iout = v[2] / rl
    return v, iout


def test_p3_amplificador_de_corriente_de_dos_etapas_parametros_y_ganancia():
    """gm = 40 mS, rpi = 2,5 k, ro = 50 k; Rin1 = 1/gm = 25 ohm; Rout1 = ro1 [1 + gm1 (rpi1 || Rs)] = 2,55 Mohm (impreso 2,6); etapa 2: Rin2 = rpi = 2,5 k,
    Gmo2 = 40 mS, Rout2 = 50 k; Ai = Gmo2 Rin2 = 100 (impresos, con Rs >> Rin1, Rout1 >> Rin2, Rout2 >> RL). Contraste: nodal exacto."""
    vt, ic, beta, va = VT, 1e-3, 100.0, 50.0
    gm = ic / vt
    rpi, ro = beta / gm, va / ic
    assert (gm, rpi, ro) == pytest.approx((0.04, 2500.0, 50000.0))
    assert 1 / gm == pytest.approx(25.0)
    rout1 = ro * (1 + gm * (1 / (1 / rpi + 1 / 2.5e3)))
    assert rout1 == pytest.approx(2.55e6, rel=1e-9) and abs(rout1 - 2.6e6) / 2.6e6 < 0.03 and (1 / (1 / rpi + 1 / 2.5e3)) == pytest.approx(1250.0)
    assert gm * rpi == pytest.approx(100.0)                                                # Ai impreso
    _, iout = _ai_exacto()
    # el nodal exacto da |Ai| = 93,3 (el signo depende del sentido de iout): la aproximacion impresa (100) sobreestima ≈ 7 %
    # (ignora que Q1 pierde parte de la corriente por rpi: alfa = beta/(beta + 1) y el reparto Rs, Rin1)
    assert abs(iout) == pytest.approx(93.3, abs=0.2)
    assert 0.05 < (100.0 - abs(iout)) / 100.0 < 0.09


def test_p3_contraejemplo_con_rs_pequena_la_aproximacion_impresa_falla():
    """Si Rs no fuera >> Rin1 (p. ej. 25 ohm) la corriente se reparte y Ai cae bien por debajo de 100."""
    _, iout = _ai_exacto(rs=25.0)
    assert abs(iout) < 70.0


def test_p5a_vgg_para_vout_cero_en_el_amplificador_cmos_simetrico():
    """Wn mu_n Cox = 4*50 = 200 y Wp mu_p Cox = 8*25 = 200 uA/V^2, VTn = -VTp: simetrico -> VGG = 0 V (impreso). Oraculo: Idn = Idp con vout = 0."""
    kn, kp, vtn, vtp, lam = 4 * 50e-6, 8 * 25e-6, 1.0, -1.0, 0.1
    vdd, vss = 5.0, -5.0
    f = lambda vgg: 0.5 * kn * (vgg - vss - vtn) ** 2 * (1 + lam * (0 - vss)) - 0.5 * kp * (vdd - vgg + vtp) ** 2 * (1 + lam * (vdd - 0))
    lo, hi = -3.0, 3.0
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if f(lo) * f(mid) <= 0:
            hi = mid
        else:
            lo = mid
    assert 0.5 * (lo + hi) == pytest.approx(0.0, abs=1e-9)
    # polarizacion: Id = 0,5 kn (VGS - VT)^2 = 1,6 mA, gm = kn (VGS - VT) = 0,8 mS por transistor -> Gmo = 1,6 mS (dado)
    vgs = 0.0 - vss
    idd = 0.5 * kn * (vgs - vtn) ** 2
    gm = kn * (vgs - vtn)
    assert idd == pytest.approx(1.6e-3) and 2 * gm == pytest.approx(1.6e-3)
    # Rout = 1/((lam_n + lam_p) Id) = 3,125 kohm (dado: 3,1 k)
    assert 1 / (2 * lam * idd) == pytest.approx(3125.0) and abs(1 / (2 * lam * idd) - 3100) / 3100 < 0.01


def _respuesta_cmos(w):
    """Nodal exacto: gate g (Rs desde vs), salida o (Rout || RL, Cdb total). Cgs total = 18 fF (g-masa), Cgd total = 3 fF (g-o)."""
    rs, rl, rout, gmo = 1e3, 1e3, 3.1e3, 1.6e-3
    cgs, cgd, cdb = 18e-15, 3e-15, 15e-15
    s = 1j * w
    y = np.array([[1 / rs + s * (cgs + cgd), -s * cgd],
                  [-s * cgd + gmo, 1 / rout + 1 / rl + s * (cdb + cgd)]], dtype=complex)
    return np.linalg.solve(y, np.array([1 / rs, 0.0], dtype=complex))[1]


def test_p5b_ganancia_cargada():
    """Av = -Gmo (Rout || RL) = -1,6 mS * 756 ohm = -1,2 (impreso)."""
    av = -1.6e-3 * (1 / (1 / 3.1e3 + 1 / 1e3))
    assert av == pytest.approx(-1.21, abs=0.005) and abs(av + 1.2) < 0.02
    assert _respuesta_cmos(1.0).real == pytest.approx(av, rel=1e-6)                       # el nodal en continua da lo mismo (gate sin corriente)


def test_p5c_constantes_de_tiempo_y_ancho_de_banda():
    """tau_gsn = Rs Cgsn = 6 ps, tau_gsp = 12 ps; tau_gdn = Rs Cgdn (1 + |Av|) = 2,2 ps, tau_gdp = 4,4 ps; tau_dbn = Cdbn (Rout||RL) = 3,8 ps, tau_dbp = 7,6 ps;
    wH = 1/sum(tau) = 2,8e10 rad/s -> fH = 4,4 GHz (impresos). Contraste: nodal exacto de la funcion de transferencia."""
    rs, av = 1e3, 1.21
    r_out = 1 / (1 / 3.1e3 + 1 / 1e3)
    taus = {"gsn": rs * 6e-15, "gsp": rs * 12e-15, "gdn": rs * 1e-15 * (1 + av), "gdp": rs * 2e-15 * (1 + av),
            "dbn": 5e-15 * r_out, "dbp": 10e-15 * r_out}
    assert taus["gsn"] == pytest.approx(6e-12) and taus["gsp"] == pytest.approx(12e-12)
    assert taus["gdn"] == pytest.approx(2.2e-12, rel=0.02) and taus["gdp"] == pytest.approx(4.4e-12, rel=0.02)
    assert taus["dbn"] == pytest.approx(3.8e-12, rel=0.01) and taus["dbp"] == pytest.approx(7.6e-12, rel=0.01)
    wh = 1 / sum(taus.values())
    assert wh == pytest.approx(2.8e10, rel=0.03) and wh / (2 * math.pi) == pytest.approx(4.4e9, rel=0.04)
    # exacto: frecuencia a la que |H| cae 3 dB respecto a continua
    h0 = abs(_respuesta_cmos(1.0))
    lo, hi = 1e8, 1e13
    for _ in range(200):
        mid = math.sqrt(lo * hi)
        if abs(_respuesta_cmos(mid)) > h0 / math.sqrt(2):
            lo = mid
        else:
            hi = mid
    f3 = math.sqrt(lo * hi) / (2 * math.pi)
    # la estimacion por constantes de tiempo de circuito abierto es conservadora: el exacto es mayor o del mismo orden
    assert 0.8 * 4.4e9 < f3 < 2.0 * 4.4e9


def test_p5d_excursion_del_nodo_de_salida_con_carga():
    """El NMOS entra en triodo cuando VD = VT: dVin = VT/(1 + |Av|) = 0,46 V; bajada en la salida = |Av| dVin = 0,55 V; excursion total = 1,1 V (impresos)."""
    av, vt = 1.2, 1.0
    dvin = vt / (1 + av)
    assert dvin == pytest.approx(0.4545, abs=1e-3) and abs(dvin - 0.46) < 0.01
    assert av * dvin == pytest.approx(0.545, abs=2e-3) and abs(av * dvin - 0.55) < 0.01
    assert 2 * av * dvin == pytest.approx(1.09, abs=0.01) and abs(2 * av * dvin - 1.1) < 0.02
