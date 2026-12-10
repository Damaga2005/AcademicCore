# SPDX-License-Identifier: MIT
"""Calculadoras de dispositivos del 2026-12-10: exceso de portadores, diseño de JFET, ajuste
de diodo por dos puntos, cargas del MOS sin μ y unidades compuestas de ``_num``.
Oráculos: datos sintéticos de parámetros conocidos, ida y vuelta con la calculadora
directa, fórmulas cerradas y límites."""

from __future__ import annotations

from decimal import Decimal

import pytest

from academic_core.domain.circuits.circuits import calc_dispositivos as D
from academic_core.domain.circuits.circuits import calc_dispositivos_fisica as P
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida


def test_exceso_limites_y_rechazos():
    r = D.calc_exceso_portadores("1e18", "1e-6", t="0 s")       # t = 0: aún no ha decaído
    assert r.valor["exceso"] == Decimal("1e12") == r.valor["exceso_t"]
    assert D.calc_exceso_portadores("0", "1e-6").valor["exceso"] == 0
    # alta inyección: exceso comparable a los mayoritarios → se avisa
    alta = D.calc_exceso_portadores("1e26", "1e-4", na="1e20", ni="1e16")
    assert alta.valor["baja_inyeccion"] is False
    for kw in ({"g": "-1", "tau": "1 s"}, {"g": "1", "tau": "0 s"},
               {"g": "1", "tau": "1 s", "t": "-1 s"}, {"g": "1 furlong", "tau": "1 s"}):
        with pytest.raises(EntradaInvalida):
            D.calc_exceso_portadores(**kw)


def test_exceso_decae_una_e_por_tau():
    r = D.calc_exceso_portadores("1e20", "2 us", t="2 us")
    assert abs(r.valor["exceso_t"] * Decimal(1).exp() - r.valor["exceso"]) <= r.valor["exceso"] * Decimal("1e-30")


def test_jfet_diseno_ida_y_vuelta_y_limites():
    # el diseño, metido en el punto Q directo, da la ID pedida y la VD pedida
    for frac in ("1/4", "1/2", "9/10"):
        d = D.calc_jfet_diseno("10 mA", "4 V", "15 V", "10 V", fraccion_idss=frac)
        q = D.calc_jfet("10 mA", "4 V", str(d.valor["RS"]), str(d.valor["RD"]), "15 V")
        assert abs(q.valor["ID"] - d.valor["ID"]) <= d.valor["ID"] * Decimal("1e-20")
        assert abs(15 - q.valor["ID"] * d.valor["RD"] - 10) <= Decimal("1e-20")
    # VP con su signo de canal N o en módulo: lo mismo
    a = D.calc_jfet_diseno("10 mA", "-4 V", "15 V", "10 V", id_="5 mA")
    b = D.calc_jfet_diseno("10 mA", "4 V", "15 V", "10 V", id_="5 mA")
    assert a.valor == b.valor
    # ID = IDSS: VGS = 0 y RS = 0
    z = D.calc_jfet_diseno("10 mA", "4 V", "15 V", "10 V", fraccion_idss="1")
    assert z.valor["VGS"] == 0 and z.valor["RS"] == 0
    for kw in ({"id_": "11 mA"}, {"id_": "0 A"}, {}, {"id_": "5 mA", "fraccion_idss": "1/2"}):
        with pytest.raises(EntradaInvalida):
            D.calc_jfet_diseno("10 mA", "4 V", "15 V", "10 V", **kw)
    with pytest.raises(EntradaInvalida):                       # VD por debajo de VS
        D.calc_jfet_diseno("10 mA", "4 V", "15 V", "0.1 V", id_="5 mA")


def test_diodo_ajuste_recupera_parametros_conocidos():
    # puntos generados con m = 2 e I0 = 1 nA (VT = 25 mV) con el «−1»: el ajuste los recupera
    m0, i00, vt = Decimal(2), Decimal("1e-9"), Decimal("0.025")
    i = lambda v: i00 * ((Decimal(v) / (m0 * vt)).exp() - 1)          # noqa: E731
    r = D.calc_diodo_ajuste(str(i("0.5")), "0.5 V", str(i("0.8")), "0.8 V", "25 mV")
    # (los puntos van con 28 cifras, el contexto por defecto: el error del ajuste es de ese orden)
    assert abs(r.valor["m"] - m0) < Decimal("1e-25") and abs(r.valor["I0"] - i00) < i00 * Decimal("1e-23")
    # despreciando el «−1» la m es aproximada pero muy cercana en directa
    r2 = D.calc_diodo_ajuste(str(i("0.5")), "0.5 V", str(i("0.8")), "0.8 V", "25 mV",
                             despreciar_uno=True)
    assert abs(r2.valor["m"] - m0) < Decimal("1e-3")
    # la recta pasa por los dos puntos
    assert abs(r.valor["Vgamma"] + r.valor["Rf"] * i("0.8") - Decimal("0.8")) < Decimal("1e-25")
    for args in (("1 mA", "0.7 V", "1 mA", "0.8 V"), ("2 mA", "0.7 V", "1 mA", "0.8 V"),
                 ("1 mA", "0.8 V", "2 mA", "0.7 V"), ("0 A", "0.7 V", "1 mA", "0.8 V")):
        with pytest.raises(EntradaInvalida):
            D.calc_diodo_ajuste(*args)


def test_mos_canal_sin_mu_y_con_vds_sat():
    con = P.calc_mos_canal("3.5e-3", "50 um", "10 um", "0.05", "6 V", "2.5 V", vt="1 V")
    sin = P.calc_mos_canal("3.5e-3", "50 um", "10 um", None, "6 V", "2.5 V", vt="1 V")
    sat = P.calc_mos_canal("3.5e-3", "50 um", "10 um", None, None, "2.5 V", vt="1 V", vds_sat="5 V")
    for k in ("Qn0", "QnL", "qN0", "qNL", "region"):
        assert con.valor[k] == sin.valor[k] == sat.valor[k]
    assert sin.valor["qN0"] == -Decimal("3.5e-3") * 5 and "ID" not in sin.valor
    # en saturación la carga en el drenador es 0
    assert P.calc_mos_canal("3.5e-3", "1 um", "1 um", None, "2 V", "5 V", vt="1 V").valor["qNL"] == 0
    with pytest.raises(EntradaInvalida):            # sin μ no se despeja Vt desde ID
        P.calc_mos_canal("3.5e-3", "1 um", "1 um", None, "2 V", "5 V", id_="1 mA")
    with pytest.raises(EntradaInvalida):            # VGS y VDS,sat a la vez
        P.calc_mos_canal("3.5e-3", "1 um", "1 um", None, "2 V", "5 V", vt="1 V", vds_sat="1 V")


def test_unidades_compuestas_de_num():
    assert D._num("1e10 cm^-3", "x") == D._num("1e16", "x")
    assert D._num("3.5e-13 F/cm", "x") == Decimal("3.5e-11")
    assert D._num("1350 cm^2/(V*s)", "x") == Decimal("0.135")
    assert D._num("1e12 cm^-3s^-1", "x") == Decimal("1e18")
    with pytest.raises(EntradaInvalida):
        D._num("3 furlong", "x")
