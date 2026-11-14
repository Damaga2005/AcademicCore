# SPDX-License-Identifier: MIT
"""CI-7 ola 47 (§7.5): acoplo térmico opcional `Tj = Ta + Rθ·P`.

Oráculos independientes del punto fijo:

* resistencia con TC1 en **corriente**: `x = (a + c)/(1 − α·c)` (forma cerrada,
  `x = Tj − Tnom`, `a = Ta − Tnom`, `c = Rθ·I²·R₀`), y `G = α·c`;
* resistencia con TC1 en **tensión**: raíz de `α·x² + (1 − α·a)·x − a − k = 0`
  (`k = Rθ·V²/R₀`), y `G = −Rθ·V²·α/(R₀·(1 + α·x)²)`;
* resistencia con TC2 en tensión (G < −1, hace falta relajar): raíz de la
  cúbica con `mpmath.findroot`;
* diodo en corriente: Is(T) de SPICE reescrito en `mpmath` y `findroot`;
* BJT: metamórfica, la solución cumple `Tj − Ta = Rθ·P` con un OP isotérmico
  aparte a `Tj` (`sim_parametrico.aplica`).
"""

from __future__ import annotations

from decimal import Decimal as D

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import acoplo_termico as A
from academic_core.domain.circuits.circuits import sim_parametrico as P
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.units import parse_quantity as q

MT_DIODO = {"tnom": 27, "xti": 3, "eg": "1.11"}


@pytest.fixture(autouse=True)
def _precision_mpmath():
    with mp.workdps(60):
        yield


def _r_en_corriente(i="0.1 A", r="100 ohm"):
    c = Circuit("i")
    c.add(Component("I1", "I", q(i), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q(r), {"1": "a", "2": "0"}))
    return c


def _r_en_tension(v="10 V", r="100 ohm"):
    c = Circuit("v")
    c.add(Component("V1", "V", q(v), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q(r), {"1": "a", "2": "0"}))
    return c


def _op(c, rtheta, ta="25", modelo_t=None, **extra):
    spec = {"rtheta": rtheta, "ta": ta, **extra}
    if modelo_t is not None:
        spec["modelo_t"] = modelo_t
    return corre(c, Analisis("OP", {"acoplo_termico": spec}))


@pytest.mark.parametrize("rth", ["0.5", "10", "50", "150"])
def test_resistencia_en_corriente_forma_cerrada(rth):
    alfa, a = D("0.004"), D(25) - 27
    r = _op(_r_en_corriente(), {"R1": rth}, modelo_t={"tc": {"R1": ("0.004", "0")}})
    at = r.medidas["acoplo_termico"]
    c = D(rth) * D("0.01") * 100
    x = (a + c) / (1 - alfa * c)
    assert abs(at["tj"]["R1"] - (27 + x)) < D("1e-5")
    assert abs(at["potencias"]["R1"] - D("0.01") * 100 * (1 + alfa * x)) < D("1e-6")
    assert abs(at["ganancia_lazo"]["R1"]["R1"] - alfa * c) < D("1e-9")
    assert at["estable"] is True and at["omega"] == 1 and at["residuo_k"] < D("1e-5")
    # la tensión del nudo es la de R(Tj)·I
    assert abs(dict(r.puntos)["a"] - D("0.1") * 100 * (1 + alfa * (at["tj"]["R1"] - 27))) \
        < D("1e-6")


@pytest.mark.parametrize("rth", ["5", "50", "500"])
def test_resistencia_en_tension_cuadratica(rth):
    alfa, a = mp.mpf("0.004"), mp.mpf(-2)
    k = mp.mpf(rth) * 100 / 100
    x = (-(1 - alfa * a) + mp.sqrt((1 - alfa * a) ** 2 + 4 * alfa * (a + k))) / (2 * alfa)
    at = _op(_r_en_tension(), {"R1": rth},
             modelo_t={"tc": {"R1": ("0.004", "0")}}).medidas["acoplo_termico"]
    assert abs(float(at["tj"]["R1"]) - float(27 + x)) < 1e-5
    g = -mp.mpf(rth) * 100 * alfa / (100 * (1 + alfa * x) ** 2)
    assert abs(float(at["ganancia_lazo"]["R1"]["R1"]) - float(g)) < 1e-6
    assert g < 0 and at["estable"] is True


def test_relajacion_cuando_la_ganancia_es_menor_que_menos_uno():
    beta = mp.mpf("0.01")
    x = mp.findroot(lambda x: (x + 2) * (1 + beta * x ** 2) - 100, 20)
    at = _op(_r_en_tension(), {"R1": "100"},
             modelo_t={"tc": {"R1": ("0", "0.01")}}).medidas["acoplo_termico"]
    assert at["omega"] < 1                                   # con ω = 1 oscila
    assert abs(float(at["tj"]["R1"]) - float(27 + x)) < 1e-5
    g = -100 * 100 * (2 * beta * x) / (100 * (1 + beta * x ** 2) ** 2)
    assert abs(float(at["ganancia_lazo"]["R1"]["R1"]) - float(g)) < 1e-5
    assert at["ganancia_lazo"]["R1"]["R1"] < -1 and at["estable"] is True


@pytest.mark.parametrize("rth", ["250", "300", "1000"])
def test_fuga_termica_en_corriente(rth):
    # α·c = 0,004·Rθ·1 ≥ 1: no hay punto con R > 0 y la iteración sube sin tope
    with pytest.raises(A.FugaTermica, match="posible fuga térmica") as e:
        _op(_r_en_corriente(), {"R1": rth}, modelo_t={"tc": {"R1": ("0.004", "0")}})
    assert e.value.code == "AC-SIM-007"
    assert str(e.value).startswith("Tj pasa de 1000") and "No se ha hallado" in str(e.value)


def test_justo_por_debajo_de_la_fuga_converge():
    at = _op(_r_en_corriente(), {"R1": "200"}, t_max="2000",
             modelo_t={"tc": {"R1": ("0.004", "0")}}).medidas["acoplo_termico"]
    assert abs(at["tj"]["R1"] - (27 + D(198) / D("0.2"))) < D("1e-4")      # 1017 °C


def test_punto_por_encima_del_tope_no_se_afirma_como_fuga():
    # Rθ = 200: el punto existe (1017 °C, G = 0,8 < 1) pero queda por encima de 1000 °C
    with pytest.raises(A.FugaTermica, match="o un punto de trabajo por encima del tope"):
        _op(_r_en_corriente(), {"R1": "200"}, modelo_t={"tc": {"R1": ("0.004", "0")}})


def test_t_max_corta_antes():
    with pytest.raises(A.FugaTermica, match="pasa de 500"):
        _op(_r_en_corriente(), {"R1": "200"}, t_max="500",
            modelo_t={"tc": {"R1": ("0.004", "0")}})


def test_modelo_que_deja_de_valer_no_se_llama_fuga():
    # TC1 negativo en tensión: P sube al bajar R; sin raíz real y R(T) llega a 0
    with pytest.raises(A.FugaTermica) as e:
        _op(_r_en_tension(), {"R1": "60"}, modelo_t={"tc": {"R1": ("-0.01", "0")}})
    assert not str(e.value).startswith("Tj pasa de")
    assert "no se afirma que haya fuga" in str(e.value) and "R(T) ≤ 0" in str(e.value)


def test_diodo_en_corriente_contra_mpmath():
    c = Circuit("d")
    c.add(Component("I1", "I", q("10 mA"), {"+": "a", "-": "0"}))
    c.add(Component("D1", "D", None, {"A": "a", "K": "0"},
                    {"Is": q("1e-14 A"), "n": q("1.5"), "Vt": q("25.85 mV")}))
    at = _op(c, {"D1": "2000"}, modelo_t=MT_DIODO).medidas["acoplo_termico"]
    kq = mp.mpf("1.380649e-23") / mp.mpf("1.602176634e-19")
    tn, n = mp.mpf(27) + mp.mpf("273.15"), mp.mpf("1.5")

    def vd(t):
        tk = t + mp.mpf("273.15")
        vt = kq * tk
        i_s = mp.mpf("1e-14") * (tk / tn) ** (3 / n) * mp.exp((tk / tn - 1) * mp.mpf("1.11")
                                                              / (n * vt))
        return n * vt * mp.log(mp.mpf("0.01") / i_s + 1)
    t = mp.findroot(lambda t: 25 + 2000 * mp.mpf("0.01") * vd(t) - t, 30)
    assert abs(float(at["tj"]["D1"]) - float(t)) < 1e-6
    assert abs(float(at["potencias"]["D1"]) - float(mp.mpf("0.01") * vd(t))) < 1e-9
    g = 2000 * mp.mpf("0.01") * mp.diff(vd, t)
    assert abs(float(at["ganancia_lazo"]["D1"]["D1"]) - float(g)) < 1e-6


def _bjt():
    b = Circuit("q")
    b.add(Component("V1", "V", q("10 V"), {"+": "vcc", "-": "0"}))
    b.add(Component("V2", "V", q("0.65 V"), {"+": "b", "-": "0"}))
    b.add(Component("R1", "R", q("100 ohm"), {"1": "vcc", "2": "c"}))
    b.add(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "0"},
                    {"polarity": "NPN", "Is": q("1e-14 A"), "Bf": q("100"), "Br": q("1"),
                     "Nf": q("1"), "Nr": q("1"), "Vt": q("25.85 mV")}))
    return b


def test_bjt_cumple_el_balance_con_un_op_isotermico_aparte():
    b = _bjt()
    r = _op(b, {"Q1": "400"}, modelo_t=MT_DIODO)
    at = r.medidas["acoplo_termico"]
    tj = at["tj"]["Q1"]
    assert tj > 25 and at["ganancia_lazo"]["Q1"]["Q1"] > 0         # realimentación positiva
    # V y R sin TC no dependen de T: todo el circuito a Tj es lo mismo que solo Q1 a Tj
    iso = corre(P.aplica(b, "TEMP", tj, MT_DIODO), Analisis("OP"))
    p_iso = iso.medidas["dispositivos"]["Q1"]["P"]
    assert abs((tj - 25) - 400 * p_iso) < D("1e-5")
    frio = corre(P.aplica(b, "TEMP", D(25), MT_DIODO), Analisis("OP"))
    assert r.medidas["dispositivos"]["Q1"]["Ic"] > frio.medidas["dispositivos"]["Q1"]["Ic"]


def test_bjt_fuga_termica():
    with pytest.raises(A.FugaTermica, match="posible fuga térmica"):
        _op(_bjt(), {"Q1": "5000"}, modelo_t=MT_DIODO)


def test_rtheta_cero_es_el_op_a_ta():
    b = _bjt()
    r = _op(b, {"Q1": "0"}, ta="60", modelo_t=MT_DIODO)
    iso = corre(P.aplica(b, "TEMP", D(60), MT_DIODO), Analisis("OP"))
    assert r.medidas["acoplo_termico"]["tj"]["Q1"] == 60
    for (n1, v1), (n2, v2) in zip(r.puntos, iso.puntos):
        assert n1 == n2 and abs(v1 - v2) < D("1e-30")


def test_sin_la_clave_el_op_no_cambia():
    c = _r_en_corriente()
    r = corre(c, Analisis("OP"))
    assert "acoplo_termico" not in r.medidas and dict(r.puntos)["a"] == 10


def test_dos_piezas_sin_acoplo_mutuo():
    c = Circuit("2")
    c.add(Component("I1", "I", q("0.1 A"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("100 ohm"), {"1": "a", "2": "b"}))
    c.add(Component("R2", "R", q("50 ohm"), {"1": "b", "2": "0"}))
    at = _op(c, {"R1": "50", "R2": "20"},
             modelo_t={"tc": {"R1": ("0.004", "0"), "R2": ("0.002", "0")}}
             ).medidas["acoplo_termico"]
    for ref, r0, alfa, rth in (("R1", 100, D("0.004"), 50), ("R2", 50, D("0.002"), 20)):
        cc = rth * D("0.01") * r0
        assert abs(at["tj"][ref] - (27 + (-2 + cc) / (1 - alfa * cc))) < D("1e-5")
    g = at["ganancia_lazo"]
    assert abs(g["R1"]["R2"]) < D("1e-12") and abs(g["R2"]["R1"]) < D("1e-12")
    assert at["estable"] is None                   # con varias no se afirma (depende de Cθ)


def test_traza_y_medidas():
    r = _op(_r_en_corriente(), {"R1": "10"}, modelo_t={"tc": {"R1": ("0.004", "0")}})
    reglas = [p.regla for p in r.traza.pasos]
    assert reglas[0] == "análisis pedido"                   # la traza de corre va delante
    assert reglas[-1].startswith("acoplo térmico") and "Tj(R1)" in r.traza.pasos[-1].despues
    assert set(r.medidas["acoplo_termico"]) == {"tj", "ta", "rtheta", "potencias",
                                                "iteraciones", "omega", "residuo_k",
                                                "ganancia_lazo", "estable"}


@pytest.mark.parametrize("spec, msg", [
    ({"rtheta": {"R9": "1"}}, "no hay esa pieza"),
    ({"rtheta": {"I1": "1"}}, "no disipa"),
    ({"rtheta": {"R1": "-1"}}, "≥ 0"),
    ({"rtheta": {"R1": 1.5}}, "float"),
    ({"rtheta": {"R1": "x"}}, "no es un número"),
    ({"rtheta": {"R1": "inf"}}, "finito"),
    ({"rtheta": {}}, "al menos una"),
    ({"rtheta": {"R1": "1"}, "ta": "-300"}, "cero absoluto"),
    ({"rtheta": {"R1": "1"}, "ta": "25", "t_max": "20"}, "t_max"),
    ({"rtheta": {"R1": "1"}, "tol": "0"}, "tol"),
    ({"rtheta": {"R1": "1"}, "rθ": "1"}, "claves desconocidas"),
    ({"rtheta": {"R1": "1"}, "modelo_t": {"xtq": 1}}, "claves desconocidas"),
    ("R1", "un dict"),
])
def test_entradas_invalidas(spec, msg):
    with pytest.raises(EntradaInvalida, match=msg):
        corre(_r_en_corriente(), Analisis("OP", {"acoplo_termico": spec}))


def test_no_se_combina_con_otros_parametros_del_op():
    with pytest.raises(EntradaInvalida, match="no se combinan"):
        corre(_r_en_corriente(), Analisis("OP", {"acoplo_termico": {"rtheta": {"R1": "1"}},
                                                 "nodeset": {"a": "1"}}))


def test_si_algun_omega_no_llega_al_tope_no_se_habla_de_fuga(monkeypatch):
    # con 3 iteraciones, ω = 1 pasa de 1000 °C pero los ω pequeños se quedan sin
    # iteraciones: no consta que todos se escapen, así que no se dice «fuga»
    monkeypatch.setattr(A, "MAX_ITER", 3)
    with pytest.raises(A.FugaTermica) as e:
        _op(_r_en_corriente(), {"R1": "300"}, modelo_t={"tc": {"R1": ("0.004", "0")}})
    texto = str(e.value)
    assert texto.startswith("acoplo térmico: el punto fijo no converge")
    # Ta = 25 °C: x₁ = −2 + 300·(1 + 0,004·x₀)… da 1108,26 °C en la tercera iteración
    assert "ω = 1: R1 1108.26 °C en la iteración 3" in texto and "3 iteraciones" in texto
