# SPDX-License-Identifier: MIT
"""Tests de enumeración de regiones FET, EKV de vaciamiento, BJT híbrido-π/T con r_b/r_c/C_π/C_μ y buscador CALC."""

from __future__ import annotations

from decimal import Decimal

import pytest

from academic_core.domain.circuits.circuit import Component
from academic_core.domain.circuits.circuits import calculadoras as C
from academic_core.domain.circuits.circuits.etapas import calc_bjt_modelos
from academic_core.domain.circuits.circuits.tramos_fet import (
    calc_caracteristica_fet,
    calc_regiones_fet,
)
from academic_core.domain.circuits.math.trig import make_context
from academic_core.domain.circuits.mna.mosfet import (
    KP_DIM,
    REGION_SATURATION,
    extract_mosfet_params,
    mos_operating_point,
)
from academic_core.domain.circuits.units import (
    DIMENSIONLESS,
    Quantity,
    Unit,
    parse_quantity as q,
)


def test_regiones_mosfet_corte_saturacion_triodo():
    # CORTE: Vg = 0.5 V < Vth = 1 V
    r_c = calc_regiones_fet("MOSFET", "10 V", "0.5 V", "2 kohm", "0 ohm", "0.5e-3", "1 V")
    assert r_c.sello.ok and r_c.valor["region"] == "CORTE"
    assert r_c.valor["ID"] == Decimal(0)
    assert set(r_c.valor["regiones_probadas"]) == {"CORTE", "SATURACION", "TRIODO"}

    # SATURACION: Vg = 3 V, Vth = 1 V -> Vov = 2 V, Id = 0.5e-3 * 4 = 2 mA, Vds = 10 - 2k*2m = 6 V >= 2 V
    r_s = calc_regiones_fet("MOSFET", "10 V", "3 V", "2 kohm", "0 ohm", "0.5e-3", "1 V")
    assert r_s.sello.ok and r_s.valor["region"] == "SATURACION"
    assert abs(r_s.valor["ID"] - Decimal("2e-3")) < Decimal("1e-12")
    assert abs(r_s.valor["VDS"] - Decimal("6")) < Decimal("1e-12")

    # TRIODO: Vg = 6 V, Vth = 1 V -> Vov = 5 V; en sat sería 12.5 mA -> Vds < 0 -> cae a TRIODO
    r_t = calc_regiones_fet("MOSFET", "10 V", "6 V", "2 kohm", "0 ohm", "0.5e-3", "1 V")
    assert r_t.sello.ok and r_t.valor["region"] == "TRIODO"
    assert Decimal(0) < r_t.valor["VDS"] < Decimal(5)


def test_regiones_mosfet_vaciamiento_y_jfet():
    # MOSFET de vaciamiento (Vth = -2 V <= 0) con Vg = 0 V conduce en saturación
    r_dep = calc_regiones_fet("MOSFET", "12 V", "0 V", "1 kohm", "0 ohm", "1e-3", "-2 V")
    assert r_dep.sello.ok and r_dep.valor["region"] == "SATURACION"
    assert abs(r_dep.valor["ID"] - Decimal("4e-3")) < Decimal("1e-12")

    # JFET canal N (Idss = 10 mA, Vp = -4 V) con autopolarización Rs = 500 ohm, Vg = 0 V
    r_j = calc_regiones_fet("JFET", "15 V", "0 V", "1 kohm", "500 ohm", "10 mA", "-4 V")
    assert r_j.sello.ok and r_j.valor["region"] == "SATURACION"
    assert Decimal(0) < r_j.valor["ID"] < Decimal("10e-3")
    assert r_j.valor["VGS"] < Decimal(0)


def test_caracteristica_transferencia_fet():
    r_m = calc_caracteristica_fet("MOSFET", "10 V", "2 kohm", "0.5e-3", "1 V")
    assert r_m.sello.ok
    assert r_m.valor["v_in_corte_sat"] == Decimal("1")
    # K*Rd = 1 -> Vov^2 + Vov - 10 = 0 -> Vov = (-1 + sqrt(41))/2 ≈ 2.701562
    assert abs(r_m.valor["v_out_sat_triodo"] - Decimal("2.7015621187")) < Decimal("1e-6")
    assert abs(r_m.valor["v_in_sat_triodo"] - Decimal("3.7015621187")) < Decimal("1e-6")

    r_j = calc_caracteristica_fet("JFET", "12 V", "1 kohm", "8 mA", "-4 V")
    assert r_j.sello.ok
    assert r_j.valor["v_in_corte_sat"] == Decimal("-4")
    assert r_j.valor["v_in_sat_triodo"] > Decimal("-4")


def test_ekv_vaciamiento_vto_no_positivo():
    kp_u = Unit("A/V2", "A", "", KP_DIM, Decimal(1))
    dl_u = Unit("1", "1", "", DIMENSIONLESS, Decimal(1))
    comp = Component(
        "M1",
        "M",
        None,
        {"D": "d", "G": "g", "S": "0", "B": "0"},
        {
            "polarity": "NMOS",
            "Model": "EKV",
            "Kp": Quantity(Decimal("2e-4"), kp_u),
            "Vto": q("-1.5 V"),
            "N": Quantity(Decimal("1.2"), dl_u),
            "Ut": q("25.852 mV"),
        },
    )
    p = extract_mosfet_params(comp)
    assert p.model == "EKV" and p.Vto == Decimal("-1.5")
    ctx = make_context(50)
    region, id_val, *_ = mos_operating_point(Decimal("3"), Decimal("0"), Decimal("0"), Decimal("0"), p, ctx)
    assert region == REGION_SATURATION
    assert id_val > Decimal("1e-4")


def test_bjt_modelos_con_rb_rc_cpi_cmu():
    res = calc_bjt_modelos(
        ic="2 mA", beta="100", vt="25 mV", va="100 V",
        rb="50 ohm", rc="10 ohm", cpi="10 pF", cmu="2 pF",
    )
    assert res.sello.ok
    assert res.valor["rb"] == Decimal("50")
    assert res.valor["rc"] == Decimal("10")
    assert res.valor["Rin_base"] == Decimal("50") + res.valor["r_pi"]
    # f_T = gm / (2*pi*(12 pF)), gm = 0.08 S -> f_T ≈ 1.061 GHz, f_beta = f_T / 100
    assert abs(res.valor["f_T"] / Decimal("100") - res.valor["f_beta"]) < Decimal("1e-6")
    assert any(p.regla == "alta_frecuencia" for p in res.traza.pasos)


def test_calculadoras_nuevas_registradas_y_buscables():
    import academic_core.domain.circuits.circuits  # noqa: F401

    esperadas = {
        "CI-CALC-limites-soa",
        "CI-CALC-calibracion-patron",
        "CI-CALC-trazabilidad-metrologica",
        "CI-CALC-reciprocidad",
        "CI-CALC-convencion-rms-pico",
        "CI-CALC-pll-sintesis",
        "CI-CALC-diseno-adc-dac",
        "CI-CALC-sc-no-ideal",
        "CI-CALC-microstrip-dispersion",
        "CI-CALC-guia-dispersion",
        "CI-CALC-cuk-sepic-real",
        "CI-CALC-compensador-dcdc",
        "CI-CALC-saturacion-suave",
        "CI-CALC-aislado-no-ideal",
        "CI-CALC-maximo-algebraico-filtro",
        "CI-CALC-serie-e-optimo-global",
        "CI-CALC-regiones-fet",
        "CI-CALC-caracteristica-fet",
    }
    faltan = esperadas - set(C.CALC)
    assert faltan == set(), f"Faltan en CALC: {faltan}"
    # Comprobar buscador de calculadoras (el que usa la UI)
    assert any(c.id == "CI-CALC-limites-soa" for c in C.busca("SOA"))
    assert any(c.id == "CI-CALC-regiones-fet" for c in C.busca("JFET"))
    assert any(c.id == "CI-CALC-trazabilidad-metrologica" for c in C.busca("trazabilidad"))


@pytest.mark.parametrize("filtro, kd, ko, n, t1, t2", [
    ("atraso_adelanto", "0.4", "1e5", "10", "1 ms", "0.05 ms"), ("atraso_adelanto", "1", "2e4", "1", "2 ms", "0.5 ms"),
    ("pi", "0.4", "1e6", "100", "0.1 ms", "0.2 ms")])
def test_pll_ancho_de_banda_por_el_lazo_abierto(filtro, kd, ko, n, t1, t2):
    """El atraso-adelanto salía con el numerador del PI: 511,5 Hz donde son 454,7."""
    import math

    from academic_core.domain.circuits.circuits.pll_sintesis import calc_pll_sintesis
    r = calc_pll_sintesis(kd=kd, ko=ko, n_div=n, filtro=filtro, tau1=t1, tau2=t2)
    kv = float(kd) * float(ko) / float(n)
    a, b = (float(x.split()[0]) * 1e-3 for x in (t1, t2))

    def h(w):
        s = 1j * w
        g = kv * (1 + b * s) / (s * s * a if filtro == "pi" else s * (1 + (a + b) * s))
        return abs(g / (1 + g)) ** 2

    lo, hi = 1.0, 1e7
    for _ in range(200):
        mid = math.sqrt(lo * hi)
        lo, hi = (mid, hi) if h(mid) > 0.5 else (lo, mid)
    assert float(r.valor["bw_3db_rad"]) == pytest.approx(lo, rel=1e-9) and r.sello.veredicto == "verificado"
