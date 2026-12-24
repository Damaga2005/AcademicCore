# SPDX-License-Identifier: MIT
"""Calculadoras revisadas al llevarlas a la app nueva: fallos encontrados y contraste con cuentas independientes."""

from __future__ import annotations

import cmath
import math

import pytest

from academic_core.application import circuit_tools as T
from academic_core.domain.circuits.circuits.convenciones_ac import calc_convencion_rms_pico
from academic_core.domain.circuits.circuits.limites_dispositivos import calc_limites_soa
from academic_core.domain.circuits.circuits.magneticos import calc_balance_flujo
from academic_core.domain.circuits.circuits.potencia_avanzada import (
    calc_compensador_dcdc,
    calc_cuk_sepic_real,
)


@pytest.mark.parametrize("forma, duty, eficaz, media", [
    ("senoidal", None, 1 / math.sqrt(2), 2 / math.pi), ("cuadrada", None, 1, 1),
    ("triangular", None, 1 / math.sqrt(3), 0.5), ("pulsos", "0.25", 0.5, 0.25)])
def test_factor_de_forma_es_eficaz_entre_media(forma, duty, eficaz, media):
    """Salía al revés: 0,900 en el seno."""
    v = calc_convencion_rms_pico("1", "pico", "rms", forma, duty=duty).valor
    assert float(v["factor_forma"]) == pytest.approx(eficaz / media, rel=1e-12)
    assert float(v["rms"] / v["medio_rectificado"]) == pytest.approx(eficaz / media, rel=1e-12)


@pytest.mark.parametrize("fase, sale", [("30", 120), ("90", 180), ("-270", 180), ("1000000000", 1000000090 % 360 - 360)])
def test_fase_grande_no_se_queda_dando_vueltas(fase, sale):
    v = calc_convencion_rms_pico("1", "pico", "rms", fase_deg=fase, referencia_destino="sin").valor
    out = float(v["fase_destino_deg"])
    assert -180 < out <= 180 and (out - sale) % 360 == 0


def test_push_pull_dice_el_ciclo_en_que_satura():
    """La deriva sola tardaría 62,5 ciclos; con el pico de cada semiciclo se llega en el 24."""
    kw = dict(vin="24 V", d1="0.40", d2="0.39", f="50 kHz", n="10", ae="1 cm2", bsat="0.3")
    v = calc_balance_flujo(**kw, ciclos="40").valor
    swing, net = 24 * .40 / 50e3 / (10 * 1e-4), 24 * .01 / 50e3 / (10 * 1e-4)
    first = next(k for k in range(1, 100) if (k - 1) * net + swing >= 0.3 - 1e-12)
    assert v["satura"] and v["ciclo_satura"] == first == 24
    assert calc_balance_flujo(**kw, ciclos="20").valor["ciclo_satura"] is None


@pytest.mark.parametrize("extra", [{}, dict(v_sb="3 V", i_sb="3 A"), dict(v_sb="30 V", i_sb="1 A"), dict(v_sb="30 V", i_sb="9 A")])
def test_las_esquinas_del_soa_cumplen_todos_los_limites(extra):
    """Con la segunda ruptura por debajo del codo de potencia, la esquina de V_máx no la tenía en cuenta."""
    base = dict(i_max="10 A", v_max="60 V", p_max="62.5 W", **extra)
    v = calc_limites_soa("1 V", "1 A", **base).valor
    corners = [(float(a), float(b)) for a, b in v["esquinas_soa"]]
    assert corners == sorted(corners, key=lambda c: c[0]) and corners[-1] == (60, 0)
    for volts, amps in corners[1:-1]:
        assert calc_limites_soa(f"{volts} V", f"{amps * 0.9999} A", **base).valor["dentro_soa"]
        assert not calc_limites_soa(f"{volts} V", f"{amps * 1.001} A", **base).valor["dentro_soa"]


@pytest.mark.parametrize("tipo, fase", [("tipo2", "-90"), ("tipo3", "-150")])
def test_compensador_por_sus_impedancias(tipo, fase):
    """Con las R y C que da, Z_f/Z_i tiene en f_c la ganancia que falta y la subida de fase pedida."""
    v = {k: float(x) for k, x in calc_compensador_dcdc("10 kHz", fase, "-10", tipo=tipo).valor.items() if hasattr(x, "as_tuple")}
    s = 2j * math.pi * 1e4
    par = lambda a, b: a * b / (a + b)  # noqa: E731
    zf = par(v["r2"] + 1 / (s * v["c1"]), 1 / (s * v["c2"]))
    zi = v["r1"] if tipo == "tipo2" else par(v["r1"], v["r3"] + 1 / (s * v["c3"]))
    assert 20 * math.log10(abs(zf / zi)) == pytest.approx(10, abs=1e-9)
    assert math.degrees(cmath.phase(zf / zi)) + 90 == pytest.approx(60 - float(fase) - 90, abs=1e-9)


@pytest.mark.parametrize("topologia", ["cuk", "sepic"])
def test_cuk_y_sepic_por_voltios_segundo(topologia):
    """Balance escrito aparte para cada bobina, resuelto por bisección."""
    d, r, vg, rl, ron, vf = 0.6, 10, 12, 0.05, 0.03, 0.5
    v = calc_cuk_sepic_real(topologia, "12 V", "0.6", "10 ohm", "200 uH", "200 uH", "100 kHz", "0.05 ohm", "0.05 ohm", "0.03 ohm", "0.5 V").valor

    def l2(vo):
        i2 = vo / r
        i1 = d / (1 - d) * i2
        blocked = (vg - i1 * rl - d * (i1 + i2) * ron) / (1 - d) - vf       # lo que aguanta en el corte
        if topologia == "cuk":
            return d * (blocked - (i1 + i2) * ron) - vo - (1 - d) * vf - i2 * rl
        return d * (blocked - vo - (i1 + i2) * ron) - (1 - d) * (vo + vf) - i2 * rl

    lo, hi = 0.0, 100.0
    for _ in range(100):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if l2(mid) > 0 else (lo, mid)
    assert float(v["vo_mag"]) == pytest.approx(lo, rel=1e-12)


# -- lo que se caía, no acababa nunca o calculaba con otro dato ---------------------------------------------
@pytest.mark.parametrize(("tool", "changes"), [
    ("adc", {"n": "1e30"}), ("armonico-pulsos", {"n": "1e30"}), ("armonico-pulsos", {"n": "2.7"}), ("lazo-4-20", {"n_bits": "1e30"}),
    ("interruptor-sh", {"n_bits": "1e30"}), ("rebotes", {"n": "1e30"}), ("linea-inversa", {"ramas": "1e30"}), ("spwm", {"m_max": "1e30"}),
    ("spwm", {"mf": "1e30"}), ("diseno-adc-dac", {"sqnr_obj": "1e30"}), ("dcdc", {"vf": "1e30"}), ("zener-peor-caso", {"rs": "-3"}), ("perdidas-magneticos", {"a": "0.5"})])
def test_un_dato_imposible_se_rechaza(tool, changes):
    area = next(a for a in T.AREAS if tool in T.AREAS[a].examples)
    assert T.run(tool, T.example(area, tool) | changes).error


def test_cero_con_prefijo_y_pulso_sin_longitud():
    assert T.run("prefijos", {"valor": "0", "unidad": "F"}).error == ""
    r = T.run("pulso-linea", T.example("rf", "pulso-linea") | {"l": ""})
    assert r.error == "" and r.checked


def test_spwm_con_una_sola_portadora_compara_solo_lo_que_calcula():
    assert T.run("spwm", T.example("power", "spwm") | {"m_max": "1"}).checked
