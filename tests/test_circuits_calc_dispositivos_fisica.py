# SPDX-License-Identifier: MIT
"""Calculadoras de física de dispositivos (calc_dispositivos_fisica): dominio, errores y consistencia.

Evidencia: casos nombrados. NO prueba corrección general; la validación contra soluciones oficiales
esta en test_circuits_mit_ocw_6012_q1_*_motor.py (AGENTS.md, regla 11).
"""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.circuits import calc_dispositivos_fisica as F
from academic_core.domain.circuits.circuits.calculadoras import CALC
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida


def test_registradas():
    for cid in ("CI-CALC-pn-potenciales", "CI-CALC-mos-estructura", "CI-CALC-mos-punto", "CI-CALC-campo-lineal",
                "CI-CALC-mos-lineal", "CI-CALC-vfb", "CI-CALC-barra", "CI-CALC-transporte"):
        assert cid in CALC


@pytest.mark.parametrize("llamada", [
    lambda: F.calc_pn_potenciales("0", "1e22"),
    lambda: F.calc_pn_potenciales("1e23", "1e22", v_inv="-1 V"),
    lambda: F.calc_pn_potenciales("1e23", "1e22", vt="0 V"),
    lambda: F.calc_mos_estructura("1e10", "5e-9"),                 # Na <= ni (no es sustrato p)
    lambda: F.calc_mos_estructura("1e23", "0"),
    lambda: F.calc_mos_punto("1e22", "5e-8"),                       # falta dato
    lambda: F.calc_mos_punto("1e22", "5e-8", qs="1e-3", c="1e-4"),  # sobran datos
    lambda: F.calc_mos_punto("1e22", "5e-8", c="1"),                # C > Cox
    lambda: F.calc_mos_punto("1e22", "5e-8", phi_s="5"),            # fuera de vaciamiento
    lambda: F.calc_campo_lineal("0:1"),                              # un punto
    lambda: F.calc_campo_lineal("1:1;0:0"),                          # x no creciente
    lambda: F.calc_mos_lineal("6.9e-3", "1e-5", "1e-6", "0.02", "0.4 V", "0.1 V", "0.55 V"),   # VGS < Vt
    lambda: F.calc_mos_lineal("6.9e-3", "1e-5", "1e-6", "0.02", "1 V", "0.9 V", "0.55 V"),     # saturacion
    lambda: F.calc_barra("1 V", "0 A", "1e-6", "1e-6", "1e-5"),
    lambda: F.calc_transporte("0"),
    lambda: F.calc_vfb("1e26", "x", "1e23", "n"),
])
def test_entradas_invalidas_se_rechazan(llamada):
    with pytest.raises(EntradaInvalida):
        llamada()


def test_vfb_signo_y_simetria():
    res_n = F.calc_vfb("1e26", "n", "1e23", "p", vt="0.025 V", ni="1e16")
    assert res_n.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-vfb
    n = res_n.valor["VFB"]
    mismo = F.calc_vfb("1e26", "n", "1e26", "n", vt="0.025 V", ni="1e16").valor["VFB"]
    assert n < -0.9 and abs(mismo) < 1e-30            # n+ sobre p: ≈ -1 V; mismo dopado y tipo: 0


def test_umbral_crece_con_el_dopado_y_el_espesor():
    kw = dict(phi_g="0.55 V", vt="0.026 V", ni="1e16")
    a = F.calc_mos_estructura("1e23", "5e-9", **kw).valor["Vt"]
    b = F.calc_mos_estructura("6e23", "5e-9", **kw).valor["Vt"]
    c = F.calc_mos_estructura("6e23", "10e-9", **kw).valor["Vt"]
    assert a < b < c
