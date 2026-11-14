# SPDX-License-Identifier: MIT
"""Ola 44 (§9.5.2, «inversión débil exponencial opcional»): la calculadora de
subumbral.

Oráculos: la exponencial con ``mpmath`` a 60 cifras; ``g_m`` como derivada de
``mpmath.diff``; la pendiente como ``ΔV_GS/Δlog₁₀ I_D`` entre dos puntos
calculados aquí. El segundo camino de la propia calculadora es el EKV del motor
(otro código), y aquí se comprueba que su sello cae a DIFIERE si el motor se
estropea.
"""

from __future__ import annotations

import random
from decimal import Decimal as D

import mpmath
import pytest

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.dispositivos_ext import calc_mos_subumbral

mpmath.mp.dps = 60


@pytest.fixture(autouse=True)
def _precision_mpmath():
    """Otras pruebas de la misma sesión cambian ``mpmath.mp.dps`` (global): el
    oráculo trabaja a 60 cifras pase lo que pase antes."""
    with mpmath.workdps(60):
        yield


def test_contra_mpmath():
    r = random.Random(441)
    for _ in range(60):
        i0 = D(r.randint(1, 999)) * D(10) ** -r.randint(6, 12)
        vt = D(r.randint(300, 1200)) / 1000
        vgs = vt - D(r.randint(1, 600)) / 1000
        n = D(r.randint(100, 250)) / 100
        res = calc_mos_subumbral(f"{i0} A", f"{vgs} V", f"{vt} V", str(n))
        f = lambda v: mpmath.mpf(str(i0)) * mpmath.exp((v - mpmath.mpf(str(vt)))    # noqa: E731
                                                       / (mpmath.mpf(str(n)) * mpmath.mpf("0.025852")))
        ref = f(mpmath.mpf(str(vgs)))
        assert abs(mpmath.mpf(str(res.valor["ID"])) - ref) <= mpmath.mpf("1e-40") * ref
        gm = mpmath.diff(f, mpmath.mpf(str(vgs)))
        assert abs(mpmath.mpf(str(res.valor["gm"])) - gm) <= mpmath.mpf("1e-35") * gm
        # S de dos puntos separados 0,1 V: exacto en una exponencial
        s = mpmath.mpf("0.1") / mpmath.log10(f(mpmath.mpf(str(vgs)) + mpmath.mpf("0.1")) / ref)
        assert abs(mpmath.mpf(str(res.valor["S"])) - s) <= mpmath.mpf("1e-40")
        assert res.valor["gm_ID"] * n * D("0.025852") == pytest.approx(D(1), abs=D("1e-45"))
        assert res.sello.veredicto == "verificado"


def test_valores_de_libro():
    # n = 1, 300 K: S ≈ 59,5 mV/década; n = 1,5: ≈ 89,3 mV/década
    assert float(calc_mos_subumbral("1e-7 A", "0.5 V", "0.7 V", "1").valor["S"]) == pytest.approx(0.0595, abs=1e-4)
    r = calc_mos_subumbral("1e-7 A", "0.4 V", "0.7 V", "1.5")
    assert float(r.valor["S"]) == pytest.approx(0.08929, abs=1e-5)
    # 0,3 V por debajo con S = 89,3 mV/déc: 3,36 décadas
    assert float(r.valor["decadas_bajo_Vt"]) == pytest.approx(0.3 / 0.0892896, rel=1e-6)


def test_dominio_y_avisos():
    for args in (("1e-7 A", "0.7 V", "0.7 V"), ("1e-7 A", "0.9 V", "0.7 V"), ("0 A", "0.4 V", "0.7 V"),
                 ("1e-7 A", "0.4 V", "0.7 V", "0.9"), ("1e-7 A", "0.4 V", "0 V")):
        with pytest.raises(EntradaInvalida):
            calc_mos_subumbral(*args)
    cerca = calc_mos_subumbral("1e-7 A", "0.65 V", "0.7 V", "1.5")
    assert any("inversión moderada" in h for h in cerca.hipotesis)
    lejos = calc_mos_subumbral("1e-7 A", "0.3 V", "0.7 V", "1.5")
    assert not any("moderada" in h for h in lejos.hipotesis)


def test_el_sello_cae_si_el_segundo_camino_no_cuadra(monkeypatch):
    import academic_core.domain.circuits.mna.mosfet as m
    original = m._ekv_operating_point

    def estropeado(vgs, vds, vsb, p, ctx):
        r = list(original(vgs, vds, vsb, p, ctx))
        r[2] = r[2] * D("1.01")                       # gm un 1 % mayor
        return tuple(r)
    monkeypatch.setattr(m, "_ekv_operating_point", estropeado)
    r = calc_mos_subumbral("1e-7 A", "0.4 V", "0.7 V", "1.5")
    assert r.sello.veredicto != "verificado"


def test_laboratorio_ci9():
    from academic_core.application.ci9_lab import CALCULOS, calcula
    assert "mos_subumbral" in CALCULOS
    v = calcula("mos_subumbral", {"i0": "1e-7 A", "vgs": "0.4 V", "vt": "0.7 V", "n": "1.5"})
    assert v.estado == "SOLVED"
    assert calcula("mos_subumbral", {"i0": "1e-7 A", "vgs": "0.8 V", "vt": "0.7 V"}).estado == "INVALID_INPUT"
