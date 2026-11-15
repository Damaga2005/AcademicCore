# SPDX-License-Identifier: MIT
"""MIT OCW 6.012 (otono 2005): examen final, solucion manuscrita ``final_soln.pdf``.

Fuente: https://ocw.mit.edu/courses/6-012-microelectronic-devices-and-circuits-fall-2005/ (CC BY-NC-SA 4.0). PDF no versionados;
huellas en docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md. Solucion escaneada, leida como imagen a 72 dpi.

Alcance y limites (AGENTS.md):
- HALLAZGO DE FUENTE: el enunciado ``final.pdf`` del zip NO coincide con esta solucion en P2 (el texto da Cox = 6,9e-7, VT = 0,11 V,
  gamma = 0,26; la solucion reproduce un enunciado con tox = 15 nm, Cox = 2,3e-7, gamma = 0,79 V^1/2, VT = 0,6 V, L = 0,15 um,
  W = 10 um, Dn = 20 cm^2/s). Se usan los datos que muestra la propia solucion; P1, P3 y P4 si coinciden con el texto.
- Probado: P1 (amplificador de dos etapas 50 ohm: R, I1, I2, ganancia, ancho de banda; contraste con nodal exacto), P2(c)-(g) (BJT lateral),
  P3(c)-(f) (amplificador CMOS con espejos; circuito de la figura no reconstruido: solo las cifras impresas con los datos del texto),
  P4 (DRAM: escritura de 1, reparto de carga en lectura, tiempo al 80 %, con integracion numerica propia).
- NO probado: P1(a)(b)(i) y P2(a)(b)(h)(i) (explicaciones/dibujos), P3(a)(b)(g) (trazado, listas y excursion: (3g) no se leyo),
  P4(a)(b)(f)(g)(h)(i) (regimenes: texto). 
"""

from __future__ import annotations

import math

import numpy as np
import pytest

INVENTARIO = {
    "P1(c)-(h)": "probado (nodal exacto)", "P1(a)(b)(i)": "no probado: texto/dibujo", "P2(c)-(g)": "probado (enunciado de la solucion, no del zip)",
    "P3(c)(d)(e)(f)": "probado (cifras impresas)", "P3(g)": "no leido", "P4(c)(d)(e)(j)": "probado", "P4 regimenes": "no probado: texto",
}
Q, ES, NI, VT = 1.6e-19, 1.05e-12, 1e10, 0.025


# ----------------------------- P1: amplificador de 50 ohm de dos etapas (base comun + seguidor) -----------------------------
def _modelo(s, r=5e3, i1=0.5e-3, i2=1e-3, beta=200.0, rs=50.0, rl=50.0, cpi=1e-12, cmu=0.1e-12):
    gm1, gm2 = i1 / VT, i2 / VT
    rpi1, rpi2 = beta / gm1, beta / gm2
    yb = np.zeros((3, 3), dtype=complex)           # nudos: e1, c1 (= b2), e2
    yb[0, 0] = 1 / rs + 1 / rpi1 + s * cpi + gm1
    yb[1, 0] = -gm1
    yb[1, 1] = 1 / r + s * 2 * cmu + 1 / rpi2 + s * cpi
    yb[1, 2] = -1 / rpi2 - s * cpi
    yb[2, 1] = -1 / rpi2 - s * cpi - gm2
    yb[2, 2] = 1 / rl + 1 / rpi2 + s * cpi + gm2
    return yb


def test_p1_resistencia_de_entrada_y_corriente_i1():
    """Rin = 1/gm1 = Vth/I1 -> I1 = 0,025/50 = 0,5 mA (impreso); el nodal exacto da Rin = 49,75 ohm (rpi1 en paralelo)."""
    assert VT / 50.0 == pytest.approx(0.5e-3)
    yb = _modelo(0.0)
    e = np.linalg.solve(yb, np.array([1 / 50.0, 0, 0], dtype=complex))        # vin = 1 V a traves de Rs
    iin = (1.0 - e[0]) / 50.0
    rin = (e[0] / iin).real
    assert rin == pytest.approx(49.75, abs=0.05) and abs(rin - 50) / 50 < 0.01


def test_p1_resistencia_de_salida_ganancia_y_valores_de_diseno():
    """Rout = R/beta + 1/gm2 = 5k/200 + 25 = 50 ohm con I2 = 1 mA; ganancia = R/200 = 25 con R = 5 kohm (impresos). Nodal exacto contrastado."""
    r, i2 = 5e3, 1e-3
    assert r / 200 == pytest.approx(25.0)                                      # ganancia impresa R/200 = 25 -> R = 5 kohm
    assert r / 200.0 + VT / i2 == pytest.approx(50.0)                          # Rout impreso (R/beta + Vth/I2) = 25 + 25
    yb = _modelo(0.0)
    # Rout: sin vin, 1 A inyectada en e2 sin RL
    yo = yb.copy()
    yo[2, 2] -= 1 / 50.0                                                       # quitar RL
    zo = np.linalg.solve(yo, np.array([0, 0, 1.0], dtype=complex))[2].real
    assert zo == pytest.approx(49.9, abs=0.2)
    # ganancia vout/vin con RL = Rs = 50
    e = np.linalg.solve(yb, np.array([1 / 50.0, 0, 0], dtype=complex))
    av = e[2].real
    assert av == pytest.approx(24.6, abs=0.5) and abs(av - 25) / 25 < 0.03


def test_p1h_ancho_de_banda_estimado_y_exacto():
    """tau_pi1 = Cpi1 (Rs || Rin) = 25 ps; R_mu = R || (rpi2 + beta RL) = 3,75 k -> tau_mu = 0,2 pF * 3,75 k = 750 ps;
    R_pi2 = rpi2 || (R+RL)/(1 + gm2 RL) = 1,25 k -> tau_pi2 = 1,25 ns; suma ≈ 2 ns; f = 79 MHz (impresos). Contraste: |H| exacto a -3 dB."""
    rs, rin, beta, rl, r = 50.0, 50.0, 200.0, 50.0, 5e3
    gm2 = 1e-3 / VT
    rpi2 = beta / gm2
    tpi1 = 1e-12 * (rs * rin / (rs + rin))
    r_mu = 1 / (1 / r + 1 / (rpi2 + beta * rl))
    tmu = 0.2e-12 * r_mu
    r_pi2 = 1 / (1 / rpi2 + (1 + gm2 * rl) / (r + rl))
    tpi2 = 1e-12 * r_pi2
    assert tpi1 == pytest.approx(25e-12) and r_mu == pytest.approx(3.75e3) and tmu == pytest.approx(750e-12)
    assert r_pi2 == pytest.approx(1.25e3, rel=0.02) and tpi2 == pytest.approx(1.25e-9, rel=0.02)
    f_estim = 1 / (2 * math.pi * (tpi1 + tmu + tpi2))
    assert f_estim == pytest.approx(79e6, rel=0.02)
    # exacto
    h = lambda f: abs(np.linalg.solve(_modelo(2j * math.pi * f), np.array([1 / 50.0, 0, 0], dtype=complex))[2])
    h0 = h(1.0)
    lo, hi = 1e5, 1e10
    for _ in range(200):
        mid = math.sqrt(lo * hi)
        if h(mid) > h0 / math.sqrt(2):
            lo = mid
        else:
            hi = mid
    f3 = math.sqrt(lo * hi)
    # la estimacion de constantes de tiempo de circuito abierto es conservadora (< exacto) y del mismo orden
    assert 0.5 * f_estim < f3 < 3.0 * f_estim


# ----------------------------- P2: BJT lateral (datos de la solucion) -----------------------------
def test_p2_bjt_lateral_banda_plana_corriente_y_tiempo_de_transito():
    """(2c) VFB = -(phi_n+ - phi_p) = -0,95 V; (2d) Ic = q AE ni^2 Dn/(Na WB) e^{VBE/Vt} = 1,4e-7 A; (2e) tau = L^2/(2 Dn) = 5,6 ps (impresos)."""
    php = -VT * math.log(1e17 / NI)
    assert php == pytest.approx(-0.403, abs=1e-3)
    vfb = -(0.55 - php)
    assert vfb == pytest.approx(-0.95, abs=0.005)
    xj, w, wb, dn = 0.25e-4, 10e-4, 0.15e-4, 20.0
    ae = xj * w
    ic = Q * ae * NI ** 2 * dn / (1e17 * wb) * math.exp(0.6 / VT)
    assert ic == pytest.approx(1.4e-7, rel=0.03)
    assert wb ** 2 / (2 * dn) == pytest.approx(5.6e-12, rel=0.01)


def test_p2fg_vaciamiento_bajo_la_puerta_y_tension_umbral_con_efecto_cuerpo():
    """(2f) xd = (eps/Cox)[sqrt(1 + 4(phi_0 + VBS)/gamma^2) - 1] = 0,037 um; AE' = W (xj - xd) = 2,1e-8 cm^2; Ic ≈ 0,13 uA (impreso);
    (2g) VT' = VT + gamma [sqrt(-2 phi_p - VBS) - sqrt(-2 phi_p)] = 0,25 V con VBS = 0,6 V."""
    cox, gamma, vt0 = 2.3e-7, 0.79, 0.6
    xd = ES / cox * (math.sqrt(1 + 4 * (0.95 - 0.61) / gamma ** 2) - 1)
    assert xd == pytest.approx(3.7e-6, rel=0.05)                                 # impreso 0,037 um (calculo propio 0,036 um)
    ae2 = 10e-4 * (0.25e-4 - xd)
    assert ae2 == pytest.approx(2.1e-8, rel=0.03)
    ic_2d = 1.4e-7
    ic_2f = ic_2d * ae2 / (10e-4 * 0.25e-4)
    assert ic_2f == pytest.approx(0.13e-6, rel=0.10)                           # 0,12-0,13 uA: el impreso redondea AE
    vt_cuerpo = vt0 + gamma * (math.sqrt(0.8 - 0.6) - math.sqrt(0.8))
    assert vt_cuerpo == pytest.approx(0.25, abs=0.005)


# ----------------------------- P3: amplificador CMOS con espejos (cifras impresas) -----------------------------
def test_p3_polarizacion_espejo_y_gm6():
    """VBIAS = VDD - VSG6, VSG6 = sqrt(2 L I/(W mu_p Cox)) + |VTp| = sqrt(2*100/(50*50)) + 1 = 1,28 V -> VBIAS = 1,22 V; M13 = 2 W/L(M1) = 16/1 para 200 uA;
    gm6 = sqrt(2 (W/L) mu_p Cox I) = 707 uS; ro = 1/(lambda I) = 1 Mohm (impresos)."""
    vsg6 = math.sqrt(2 * 1.0 * 100e-6 / (50 * 50e-6)) + 1.0
    assert vsg6 == pytest.approx(1.283, abs=0.002) and 2.5 - vsg6 == pytest.approx(1.22, abs=0.005)
    assert 8 * (200 / 100) == 16                                                # W/L de M13 = 8 * (200 uA / 100 uA)
    gm6 = math.sqrt(2 * 50 * 50e-6 * 100e-6)
    assert gm6 == pytest.approx(707e-6, rel=1e-3)
    assert 1 / (0.01 * 100e-6) == pytest.approx(1e6)
    # coherencia: con VSG6 el transistor de 50/1 conduce 100 uA
    assert 0.5 * 50 * 50e-6 * (vsg6 - 1.0) ** 2 == pytest.approx(100e-6, rel=1e-9)


def test_p3_hallazgo_gm8_impresa_frente_al_calculo():
    """HALLAZGO (comprobado en un recorte a 150 dpi): la solucion imprime gm8 = sqrt(2*8*100*100) = 40 uS, pero sqrt(160000) = 400, es decir 400 uS.
    Con la cifra impresa Rocc = 40 Mohm y Av = gm6 (Rocc || gm7 ro7 ro6) = 2,7e4 (impreso); con 400 uS Rocc = 400 Mohm y Av ≈ 1,8e5."""
    gm8 = math.sqrt(2 * 8 * 100e-6 * 100e-6)
    assert gm8 == pytest.approx(4.0e-4, rel=1e-9) and abs(gm8 - 40e-6) / 40e-6 > 8               # el impreso es 10 veces menor
    gm6, ro = math.sqrt(2 * 50 * 50e-6 * 100e-6), 1e6
    cascodo_sup = gm6 * ro * ro                                                                  # gm7 ro7 ro6 = 707 Mohm
    av_impreso = gm6 / (1 / 40e6 + 1 / cascodo_sup)
    av_exacto = gm6 / (1 / (gm8 * ro * ro) + 1 / cascodo_sup)
    assert av_impreso == pytest.approx(2.7e4, rel=0.03)
    assert av_exacto == pytest.approx(1.8e5, rel=0.05) and av_exacto / av_impreso > 6


def test_p3f_resistencia_de_salida_del_seguidor_de_fuente():
    """Rout = 1/gm12, gm12 = sqrt(2 (W/L) mu_n Cox Io) = sqrt(2*25*100e-6*200e-6) = 1 mS -> 1 kohm (impreso)."""
    gm12 = math.sqrt(2 * 25 * 100e-6 * 200e-6)
    assert gm12 == pytest.approx(1e-3, rel=1e-9) and 1 / gm12 == pytest.approx(1e3)


# ----------------------------- P4: celda DRAM -----------------------------
def test_p4_celda_dram_escritura_de_un_1_carga_y_tension_final():
    """(4c) Vs(inf) = VDD - VT = 2,3 V; (4d) Qs = Cs Vs = 115 fC (impreso 0,12 pC); (4e) t(80 %) = 4 Cs/(K (VDD - VT)) = 0,87 ns con K = (W/2L) mu Cox (impresos)."""
    vdd, vt, cs, k = 3.3, 1.0, 50e-15, (4 / (2 * 1)) * 50e-6
    assert vdd - vt == pytest.approx(2.3)
    assert cs * (vdd - vt) == pytest.approx(115e-15) and abs(cs * 2.3 - 0.12e-12) / 0.12e-12 < 0.05
    assert 4 * cs / (k * (vdd - vt)) == pytest.approx(0.87e-9, rel=0.01)
    # oraculo independiente: integracion numerica de Cs dVs/dt = K (VDD - Vs - VT)^2 (saturado) hasta 80 % de 2,3 V
    vs, t, dt = 0.0, 0.0, 1e-13
    while vs < 0.8 * 2.3:
        vs += dt * k / cs * (vdd - vs - vt) ** 2
        t += dt
    assert t == pytest.approx(0.87e-9, rel=0.01)
    # la ecuacion no llega a 2,3 V en tiempo finito: tras 100 ns sigue por debajo (limite asintotico)
    vs2, t2 = vs, t
    while t2 < 100e-9:
        vs2 += 1e-12 * k / cs * (vdd - vs2 - vt) ** 2
        t2 += 1e-12
    assert 2.0 < vs2 < 2.3


def test_p4j_lectura_de_un_1_reparto_de_carga_en_la_linea_de_bit():
    """Qs = Cs Vs = 0,12 pC reparto entre Cs y CB: Vb = Qs/(Cs + CB) = 0,22 V (impreso 0,22; con 115 fC exactos 0,209 V); el transistor sigue encendido (VGS > VT)."""
    cs, cb, vs = 50e-15, 500e-15, 2.3
    vb = cs * vs / (cs + cb)
    assert vb == pytest.approx(0.209, abs=0.001) and abs(vb - 0.22) < 0.015
    assert 3.3 - vb > 1.0                                                       # VGS = VDD - Vb > VT: sigue conduciendo hasta igualar tensiones
    # contraejemplo: si CB fuera igual a Cs la tension de lectura seria 1,15 V (50 % de Vs): la relacion Cs/CB manda
    assert cs * vs / (cs + cs) == pytest.approx(1.15)
