# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.012 quiz 2 de otono 2005 (``q2_soln.pdf``; huella en docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md): P3 (escalado de rd y Cd de un diodo de base corta) y P4 (energia de
conmutacion del inversor CMOS) resueltos por el MOTOR (``calc_is_diodo``, ``calc_capacidad_difusion`` y Math Lab ``integrar``) y comparados con lo impreso (regla 11).

Sustituye pruebas heredadas con modelo propio. P3: base rd = 25 ohm y Cd = 40 pF (tau_T = 1 ns). Se da al motor una base corta con D = 10 cm2/s y W' tal que W'^2/(2D) = 1 ns
(W' = 1,4142 um, dato derivado de tau = 1 ns, no del resultado); las variantes (area x2, dopaje x2, espesor x2) se pasan al motor; la corriente a misma tension sale de ``calc_is_diodo``.
Los esperados (rd, Cd) son los impresos, salvo (3a) corriente-misma que es derivado (25 ohm, 40 pF; no impreso). Tolerancia: 1 % (W' redondeada a 5 cifras).
P4: E = CL VDD^2/2 (impreso 1,3e-12 J: la solucion redondea) y por ciclo 2 E; P = f * 2 E = 0,25 mW a 100 MHz.
"""
from __future__ import annotations

import pytest

import academic_core.domain.circuits.mathlab as ML
from academic_core.domain.circuits.circuits import dispositivos_ext as X

CATALOGO = {
    "P3 (b)(c)(d)(e)(f) escalado de rd y Cd": ("12,5/80; 25/40; 50/20; 25/160; 50/80", "motor: calc_is_diodo + calc_capacidad_difusion"),
    "P4 energia de conmutacion": ("E = 1,3e-12 J; 2,5e-12 J por ciclo; 0,25 mW", "motor: mathlab integrar"),
}
D = "10 cm2/s"
W0 = 1.4142                                       # um: W'^2/(2D) = 1 ns


def _i(na="1e17 cm^-3", area="1e-8 cm2", w=W0):
    r = X.calc_is_diodo(D, D, "100 um", "100 um", na, "1e20 cm^-3", area, ni="1e10 cm^-3", wp=f"{w} um", wn="100 um", v="0.5 V")
    assert r.sello.veredicto == "verificado"
    return float(r.valor["I"])


def _rd_cd(corriente, w):
    r = X.calc_capacidad_difusion(None, f"{corriente!r} A", ancho_neutro=f"{w} um", d=D)
    assert r.sello.veredicto == "verificado"
    return float(r.valor["rd"]), float(r.valor["Cd"])


_VT_I = None


@pytest.mark.parametrize("caso,kw,w_factor,rd_c,cd_c,rd_v,cd_v", [
    ("area x2", dict(area="2e-8 cm2"), 1, 25.0, 40.0, 12.5, 80.0),
    ("dopaje x2", dict(na="2e17 cm^-3"), 1, 25.0, 40.0, 50.0, 20.0),
    ("espesor x2", dict(w=2 * W0), 2, 25.0, 160.0, 50.0, 80.0),
])
def test_p3_escalado_del_diodo(caso, kw, w_factor, rd_c, cd_c, rd_v, cd_v):
    from academic_core.domain.circuits.circuits.dispositivos_ext import calc_capacidad_difusion as ccd
    vt = float(ccd(None, "1 mA", ancho_neutro=f"{W0} um", d=D).valor["VT"])
    i_base = vt / 25.0                                                                  # rd base = 25 ohm
    rd_b, cd_b = _rd_cd(i_base, W0)
    esc_rd, esc_cd = 25.0 / rd_b, 40e-12 / cd_b
    # misma tension: la corriente de la variante sale de calc_is_diodo
    i_v = i_base * _i(**kw) / _i()
    rd, cd = _rd_cd(i_v, W0 * w_factor)
    assert rd * esc_rd == pytest.approx(rd_v, rel=0.01) and cd * esc_cd * 1e12 == pytest.approx(cd_v, rel=0.01)
    # misma corriente
    rd, cd = _rd_cd(i_base, W0 * w_factor)
    assert rd * esc_rd == pytest.approx(rd_c, rel=0.01) and cd * esc_cd * 1e12 == pytest.approx(cd_c, rel=0.01)


def test_p4_inversor_cmos_energia_y_potencia():
    r = ML.calcular(ML.Peticion("integrar", {"expr": "0.1*x", "var": "x", "a": "0", "b": "5"}))      # E = integral de CL v dv, CL = 0,1 pF, VDD = 5 V (energia en pJ)
    assert r.sello.verdict == "verificado"
    ec = float(r.aproximado.real) * 1e-12
    assert ec == pytest.approx(1.25e-12, rel=1e-9) and abs(ec - 1.3e-12) / 1.3e-12 < 0.04      # impreso 1,3e-12 J
    assert 2 * ec == pytest.approx(2.5e-12, rel=1e-9)                                         # por ciclo
    assert 100e6 * 2 * ec == pytest.approx(0.25e-3, rel=1e-9)                                 # impreso 0,25 mW


def test_regresion_integrar_con_denominador_1e13():
    """HALLAZGO ARREGLADO: antes devolvia 2,5e-12 con sello verificado (tolerancia absoluta en la comprobacion). Ver tests/test_mathlab_escala_pequena.py."""
    r = ML.calcular(ML.Peticion("integrar", {"expr": "x/10000000000000", "var": "x", "a": "0", "b": "5"}))
    assert float(r.aproximado.real) == pytest.approx(1.25e-12, rel=1e-9)


def test_catalogo_cuenta_honestamente():
    assert all(v[1].startswith("motor") for v in CATALOGO.values()) and len(CATALOGO) == 2
