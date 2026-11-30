# SPDX-License-Identifier: MIT
"""2026-11-29: el MNA simbólico con las fuentes **activas** (``solucion_mna``), Thévenin/Norton
literales (``equivalente_literal``), la relación lineal entre excitaciones (``relacion_lineal``),
el rango sin saturar de los op-amp (``sintesis_opamp.rango_lineal``) y las entradas nuevas de los
cálculos de dispositivo (K desde μCox·W/L, área como producto de cotas, kT/q y V_FB como datos).

Oráculos: el motor numérico exacto (``resolver_dc``) en puntos **distintos** de los que usa el
segundo camino interno (otros valores, elegidos aquí), cuentas a mano de circuitos de libro (divisor,
puente) y ``dc_con_limites`` para la saturación. Límites: DC lineal; el segundo camino es por
muestreo (tres juegos de valores) y por eso se contrasta además aquí con otros.
"""

from __future__ import annotations

from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import calc_dispositivos as D
from academic_core.domain.circuits.circuits import dispositivos_ext as X
from academic_core.domain.circuits.circuits import mna_simbolico as M
from academic_core.domain.circuits.circuits import sintesis_opamp as SO
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.simbolico import simbolo
from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.units import parse_quantity as q


def _c(*els):
    c = Circuit("t")
    for ref, tipo, valor, pines in els:
        c.add(Component(ref, tipo, q(valor) if valor else None, pines))
    return c


def _puente():
    return _c(("V1", "V", "10 V", {"+": "a", "-": "0"}), ("R1", "R", "1 kohm", {"1": "a", "2": "b"}),
              ("R2", "R", "2 kohm", {"1": "b", "2": "0"}), ("R3", "R", "3 kohm", {"1": "a", "2": "c"}),
              ("R4", "R", "4 kohm", {"1": "c", "2": "0"}), ("R5", "R", "5 kohm", {"1": "b", "2": "c"}),
              ("I1", "I", "2 mA", {"+": "c", "-": "0"}))


@pytest.mark.parametrize("valores", [dict(Vs=F(7), Is=F(-3, 1000), Ra=F(470)), dict(Vs=F(-1, 2), Is=F(1, 100), Ra=F(33))])
def test_solucion_literal_coincide_con_el_motor_numerico_en_otros_puntos(valores):
    simb = {"V1": "Vs", "I1": "Is", "R1": "Ra"}
    s = M.solucion_mna(_puente(), simb)
    assert s.estado == "SOLVED", s.comprobacion
    num = _c(("V1", "V", f"{float(valores['Vs'])} V", {"+": "a", "-": "0"}),
             ("R1", "R", f"{int(valores['Ra'])} ohm", {"1": "a", "2": "b"}),
             ("R2", "R", "2 kohm", {"1": "b", "2": "0"}), ("R3", "R", "3 kohm", {"1": "a", "2": "c"}),
             ("R4", "R", "4 kohm", {"1": "c", "2": "0"}), ("R5", "R", "5 kohm", {"1": "b", "2": "c"}),
             ("I1", "I", f"{float(valores['Is'])} A", {"+": "c", "-": "0"}))
    ref = resolver_dc(num).solucion
    for n in ("a", "b", "c"):
        assert s.tensiones[n].evalua(valores) == F(ref.tensiones[n])
    for r in ("R1", "R2", "R5", "V1", "I1"):
        assert s.corrientes[r].evalua(valores) == F(ref.corrientes[r]), r


def test_divisor_literal_y_multiplo_de_simbolo():
    c = _c(("V1", "V", "1 V", {"+": "a", "-": "0"}), ("R1", "R", "2 ohm", {"1": "a", "2": "b"}),
           ("R2", "R", "1 ohm", {"1": "b", "2": "0"}))
    s = M.solucion_mna(c, {"V1": "V", "R1": "2*R", "R2": "R"})
    assert s.estado == "SOLVED"
    for v, r in ((F(3), F(5)), (F(-6), F(1, 7))):
        assert s.tensiones["b"].evalua({"V": v, "R": r}) == v / 3            # a mano: V·R/(2R + R)
        assert s.corrientes["R1"].evalua({"V": v, "R": r}) == v / (3 * r)


def test_fuente_de_corriente_entra_por_el_mas():
    c = _c(("I1", "I", "1 A", {"+": "n", "-": "0"}), ("R1", "R", "5 ohm", {"1": "n", "2": "0"}))
    s = M.solucion_mna(c, {"I1": "I"})
    assert s.tensiones["n"].evalua({"I": F(2)}) == 10 and s.corrientes["I1"].evalua({"I": F(2)}) == -2


@pytest.mark.parametrize("txt, esperado", [("Rx", (1, "Rx")), ("2*Rx", (2, "Rx")), ("Rx/4", (F(1, 4), "Rx")),
                                           ("1.5*L_1", (F(3, 2), "L_1"))])
def test_simbolo_admite_multiplos(txt, esperado):
    assert simbolo(txt) == esperado


@pytest.mark.parametrize("txt", ["Rx+1", "2*Rx*Ry", "0*Rx", "", "Rx^2"])
def test_simbolo_rehusa_lo_demas(txt):
    with pytest.raises(ValueError):
        simbolo(txt)


def test_fuera_de_alcance_devuelve_none():
    c = _c(("V1", "V", "1 V", {"+": "a", "-": "0"}), ("R1", "R", "1 ohm", {"1": "a", "2": "b"}),
           ("D1", "D", None, {"A": "b", "K": "0"}))
    assert M.solucion_mna(c) is None
    assert M.solucion_mna(_puente(), {"R1": "1+R"}) is None                 # símbolo mal formado: no se adivina
    assert M.solucion_mna(_puente(), referencia="zz") is None


def test_equivalente_literal_de_un_divisor():
    c = _c(("V1", "V", "1 V", {"+": "a", "-": "0"}), ("R1", "R", "1 ohm", {"1": "a", "2": "b"}),
           ("R2", "R", "1 ohm", {"1": "b", "2": "0"}))
    e = M.equivalente_literal(c, "b", "0", {"V1": "V", "R1": "Ra", "R2": "Rb"})
    assert e.estado == "SOLVED"
    j = {"V": F(9), "Ra": F(2), "Rb": F(7)}
    assert e.vth.evalua(j) == F(7)                                            # V·Rb/(Ra+Rb)
    assert M.evalua(e.rth, j) == F(14, 9)                                     # Ra‖Rb
    assert e.i_norton.evalua(j) == F(9, 2)                                    # V/Ra


def test_relacion_lineal():
    c = _c(("V1", "V", "1 V", {"+": "a", "-": "0"}), ("R1", "R", "1 ohm", {"1": "a", "2": "m"}),
           ("V2", "V", "1 V", {"+": "b", "-": "0"}), ("R2", "R", "1 ohm", {"1": "b", "2": "m"}),
           ("R3", "R", "1 ohm", {"1": "m", "2": "0"}))
    s = M.solucion_mna(c, {"V1": "Va", "V2": "Vb"})
    r = M.relacion_lineal(s.tensiones["m"], 2)                                # V(m) = (Va + Vb)/3
    assert (r.coeficientes, r.termino, r.texto) == ({"Va": 1, "Vb": 1}, 6, "Va + Vb = 6")


def test_relacion_lineal_rehusa_lo_no_lineal():
    c = _c(("V1", "V", "1 V", {"+": "a", "-": "0"}), ("R1", "R", "1 ohm", {"1": "a", "2": "b"}),
           ("R2", "R", "1 ohm", {"1": "b", "2": "0"}))
    s = M.solucion_mna(c, {"V1": "V", "R1": "Ra"})
    with pytest.raises(ValueError):
        M.relacion_lineal(s.tensiones["b"], 1)                                # V/(Ra+1): no lineal
    s2 = M.solucion_mna(c)
    with pytest.raises(ValueError):
        M.relacion_lineal(s2.tensiones["b"], 1)                               # sin símbolos


def _inversor():
    return _c(("V1", "V", "1 V", {"+": "vi", "-": "0"}), ("R1", "R", "1 kohm", {"1": "vi", "2": "m"}),
              ("R2", "R", "3 kohm", {"1": "m", "2": "vo"}), ("O1", "O", None, {"+": "0", "-": "m", "o": "vo"}))


def test_rango_lineal_del_inversor():
    r = SO.rango_lineal(_inversor(), "V1", vsat=12, vsat_neg=-12)             # Vo = −3 Vi
    assert (r.minimo, r.maximo) == (-4, 4) and r.comprobacion.startswith("coincide")


def test_rango_lineal_entradas_invalidas():
    with pytest.raises(EntradaInvalida):
        SO.rango_lineal(_inversor(), "R1", vsat=12, vsat_neg=-12)
    with pytest.raises(EntradaInvalida):
        SO.rango_lineal(_inversor(), "V1", vsat=-12, vsat_neg=12)
    sin_o = _c(("V1", "V", "1 V", {"+": "a", "-": "0"}), ("R1", "R", "1 ohm", {"1": "a", "2": "0"}))
    with pytest.raises(EntradaInvalida, match="op-amps"):
        SO.rango_lineal(sin_o, "V1", vsat=1, vsat_neg=-1)
    fija = _c(("V1", "V", "1 V", {"+": "vi", "-": "0"}), ("V2", "V", "20 V", {"+": "p", "-": "0"}),
              ("R9", "R", "1 ohm", {"1": "vi", "2": "0"}), ("O1", "O", None, {"+": "p", "-": "vo", "o": "vo"}))
    with pytest.raises(EntradaInvalida, match="satura para todo"):
        SO.rango_lineal(fija, "V1", vsat=12, vsat_neg=-12)


def test_mos_ps_con_mucox_y_wl_es_el_mismo_que_con_k():
    a = D.calc_mos_ps("100 uA", None, "1 V", mu_cox="50u", w_l="50")
    b = D.calc_mos_ps("100 uA", "1.25m", "1 V")
    assert a.valor["gm"] == b.valor["gm"] and a.valor["K"] == b.valor["K"]
    assert float(a.valor["Vgs"]) == pytest.approx(1 + (100e-6 / 1.25e-3) ** 0.5, rel=1e-12)
    assert float(a.valor["Rout_seguidor"]) == pytest.approx(1 / float(a.valor["gm"]), rel=1e-12)


@pytest.mark.parametrize("kw", [dict(k=None), dict(k=None, mu_cox="50u"), dict(k="1m", mu_cox="50u", w_l="2"),
                                dict(k=None, mu_cox="-50u", w_l="2")])
def test_mos_ps_rehusa_k_mal_dado(kw):
    k = kw.pop("k")
    with pytest.raises(EntradaInvalida):
        D.calc_mos_ps("100 uA", k, "1 V", **kw)


def test_area_como_producto_y_kt_q_como_dato():
    base = ("20 cm2/s", "1 cm2/s", "10 um", "10 um", "1e17 cm^-3", "1e20 cm^-3")
    a = X.calc_is_diodo(*base, "0.25 um * 10 um", ni="1e10 cm^-3", vt="25 mV")
    b = X.calc_is_diodo(*base, "2.5e-8 cm2", ni="1e10 cm^-3", vt="25 mV")
    assert a.valor["IS"] == b.valor["IS"] and a.valor["VT"] == b.valor["VT"] and float(a.valor["VT"]) == 0.025
    c = X.calc_is_diodo(*base, "0.25 um × 10 um", ni="1e10 cm^-3")
    assert c.valor["IS"] == a.valor["IS"] and c.valor["VT"] != a.valor["VT"]
    for mal in ("1 um * 2 um * 3 um", "1 um * 2 cm2"):
        with pytest.raises(EntradaInvalida):
            X.calc_is_diodo(*base, mal, ni="1e10 cm^-3")
    with pytest.raises(EntradaInvalida):
        X.calc_is_diodo(*base, "2.5e-8 cm2", ni="1e10 cm^-3", vt="0 V")


def test_vaciamiento_con_vfb_resta_el_motor():
    a = X.calc_mos_vaciamiento("2.3e-7 F/cm2", "0.79", "-0.6 V", eps_s="11.9", vfb="-0.95 V")
    b = X.calc_mos_vaciamiento("2.3e-7 F/cm2", "0.79", "0.35 V", eps_s="11.9")
    assert abs(a.valor["xd"] - b.valor["xd"]) < 1e-40
    with pytest.raises(EntradaInvalida):
        X.calc_mos_vaciamiento("2.3e-7 F/cm2", "0.79", "-1 V", vfb="-0.95 V")    # acumulación
