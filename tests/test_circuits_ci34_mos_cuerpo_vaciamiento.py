# SPDX-License-Identifier: MIT
"""2026-11-28: ``calc_mos_vaciamiento``, ``calc_vt_cuerpo`` y ``calc_umbral_mos`` con V_SB < 0.

Oráculos: las formas cerradas evaluadas aparte en coma flotante (``math``) y, entre calculadoras, la
coherencia de ``calc_umbral_mos`` (física: N_A, t_ox) con ``calc_vt_cuerpo`` alimentada con su propio
V_T0, γ y 2φ_F (relación metamórfica). Fronteras: V_GB − V_FB ≤ 0 y 2φ_F − V_BS ≤ 0 se rehúsan.
"""

from __future__ import annotations

import math
import time

import pytest

from academic_core.domain.circuits.circuits import dispositivos_ext as X
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

EPS_SI = 11.7 * 8.8541878128e-12


@pytest.mark.parametrize("cox, gamma, v", [("2.3e-7 F/cm2", "0.79", "0.35 V"), ("6.9e-3 F/m2", "0.26", "1 V"),
                                           ("0.0023", "0.5", "0.01 V"), ("1e-7 F/cm2", "2", "5 V")])
def test_vaciamiento_contra_la_forma_cerrada(cox, gamma, v):
    c = float(cox.split()[0]) * (1e4 if "cm" in cox else 1)
    g, vv = float(gamma), float(v.split()[0])
    xd = EPS_SI / c * (math.sqrt(1 + 4 * vv / g ** 2) - 1)
    phis = (g / 2 * (math.sqrt(1 + 4 * vv / g ** 2) - 1)) ** 2
    r = X.calc_mos_vaciamiento(cox, gamma, v)
    assert r.sello.veredicto == "verificado"
    assert float(r.valor["xd"]) == pytest.approx(xd, rel=1e-12)
    assert float(r.valor["phis"]) == pytest.approx(phis, rel=1e-12)
    assert float(r.valor["phis"]) + g * math.sqrt(float(r.valor["phis"])) == pytest.approx(vv, rel=1e-12)


@pytest.mark.parametrize("v", ["0 V", "-0.2 V"])
def test_sin_vaciamiento_se_rehusa(v):
    with pytest.raises(EntradaInvalida, match="vaciamiento"):
        X.calc_mos_vaciamiento("2.3e-7 F/cm2", "0.79", v)


@pytest.mark.parametrize("malo", ["2.3e-7 F", "abc", "-1e-7 F/cm2", "0"])
def test_cox_mal_escrita(malo):
    with pytest.raises(EntradaInvalida):
        X.calc_mos_vaciamiento(malo, "0.79", "0.35 V")


@pytest.mark.parametrize("vbs", ["0.6 V", "0 V", "-1 V", "-5 V", "0.79 V"])
def test_vt_cuerpo_contra_la_forma_cerrada(vbs):
    v = float(vbs.split()[0])
    esperado = 0.6 + 0.79 * (math.sqrt(0.8 - v) - math.sqrt(0.8))
    r = X.calc_vt_cuerpo("0.6 V", "0.79", "0.8 V", vbs)
    assert r.sello.veredicto == "verificado" and float(r.valor["Vt"]) == pytest.approx(esperado, abs=1e-12)
    assert (float(r.valor["dVt"]) < 0) == (v > 0)


@pytest.mark.parametrize("vbs", ["0.8 V", "1 V"])
def test_vt_cuerpo_fuera_del_modelo(vbs):
    with pytest.raises(EntradaInvalida, match="2φ_F − V_BS"):
        X.calc_vt_cuerpo("0.6 V", "0.79", "0.8 V", vbs)


@pytest.mark.parametrize("vsb", ["-0.6 V", "-0.3 V", "0 V", "2 V"])
def test_umbral_fisico_coherente_con_el_efecto_cuerpo(vsb):
    f = X.calc_umbral_mos("1e17 cm-3", "15 nm", vsb, vfb="-0.95 V", ni="1e10 cm-3")
    assert f.sello.veredicto == "verificado"
    c = X.calc_vt_cuerpo(f"{f.valor['Vt0']} V", str(f.valor["gamma"]), f"{2 * f.valor['phiF']} V",
                         f"{-float(vsb.split()[0])} V")
    assert float(c.valor["Vt"]) == pytest.approx(float(f.valor["Vt"]), abs=1e-12)


def test_umbral_fisico_con_vsb_demasiado_negativo():
    with pytest.raises(EntradaInvalida, match="2φ_F \\+ V_SB"):
        X.calc_umbral_mos("1e17 cm-3", "15 nm", "-1 V", ni="1e10 cm-3")


@pytest.mark.perf
def test_el_efecto_cuerpo_baja_de_50_ms():
    """F13 (§19.3): las 10 llamadas de las pruebas tardaban hasta **216 ms** en la pasada de
    referencia. El coste era una doble bisección de 250×200 iteraciones fijas para comprobar el
    resultado; a partir de ~166 pasos el intervalo ya es menor que un ulp del contexto de 50
    cifras, así que las iteraciones sobrantes no mejoraban nada. Ahora cada bucle para al llegar
    a 1e-20 relativo (cinco órdenes por debajo de la tolerancia 1e-15 del veredicto). En esta
    máquina (2026-12-04) la peor de las 10 llamadas pasó de **372,7 a 35,6 ms**; los 10
    resultados de las pruebas son idénticos (valor, veredicto y detalle). Se toma el mejor de 3.
    """
    mejor = float("inf")
    for _ in range(3):
        t0 = time.perf_counter()
        X.calc_vt_cuerpo("0.6 V", "0.79", "0.8 V", "-5 V")
        mejor = min(mejor, time.perf_counter() - t0)
    assert mejor < 0.050, mejor
