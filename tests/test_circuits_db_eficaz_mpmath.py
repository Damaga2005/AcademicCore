# SPDX-License-Identifier: MIT
"""CI-RF-01 (dB, dBm, Np, suma de potencias) y CI-PW-01 (Vmed, Vrms, FF, CF).

Contraste con `mpmath` a 50 dígitos, que no comparte código con el dominio:

- dB/dBm/dBW/dBV/dBu/dBµV y Np: valores calculados con `mpmath.log10`/`exp`.
- Suma de potencias: suma exacta con `Fraction` y nivel con `mpmath`.
- Valor medio rectificado, eficaz, factor de forma y de cresta: cuadratura
  `mpmath.quad` de la forma de onda, no la fórmula cerrada del dominio.

Alcance: formas seno, cuadrada, triangular, diente y PWM (D en (0,1)) con
simetría ideal; el sello del PWM se da cuando la malla alineada con D cabe en
``PWM_N_MAX`` puntos (si no, falla cerrado); dBu con la referencia 0,775 V que declara el dominio. No cubre
ondas medidas, ruido ni formas definidas a trozos por el usuario.
"""

from __future__ import annotations

import time
from decimal import Decimal
from fractions import Fraction

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuits import calc_tiempo, calc_unidades
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

mp.mp.dps = 50


def _mp(d) -> mp.mpf:
    return mp.mpf(str(d))


def _rel(obtenido, esperado, tol) -> bool:
    return abs(_mp(obtenido) - esperado) <= abs(esperado) * tol


# -- CI-RF-01: razones y referencias ---------------------------------------

@pytest.mark.parametrize("razon", ["1e-12", "0.001", "0.5", "1", "2", "10", "123.456", "1e12"])
def test_razon_a_db_amplitud_y_potencia_contra_mpmath(razon):
    x = mp.mpf(razon)
    for modo, k in (("amplitud", 20), ("potencia", 10)):
        r = calc_tiempo.calc_db(modo, razon)
        assert r.sello.ok
        esperado = k * mp.log10(x)
        if esperado == 0:
            assert abs(_mp(r.valor["dB"])) < mp.mpf("1e-30")
        else:
            assert _rel(r.valor["dB"], esperado, mp.mpf("1e-25")), (modo, razon)


@pytest.mark.parametrize("db", ["-120", "-3", "0", "3", "20", "26.0206", "120"])
def test_db_a_razon_contra_mpmath(db):
    for modo, k in (("amplitud", 20), ("potencia", 10)):
        r = calc_tiempo.calc_db(modo, db, direccion="a_valor")
        assert r.sello.ok
        assert _rel(r.valor["valor"], mp.mpf(10) ** (mp.mpf(db) / k), mp.mpf("1e-25"))


@pytest.mark.parametrize("modo,valor,ref,k", [
    ("dbm", "1 mW", "0.001", 10), ("dbm", "2 W", "0.001", 10),
    ("dbm", "10 uW", "0.001", 10), ("dbw", "100 W", "1", 10),
    ("dbv", "0.5 V", "1", 20), ("dbv", "10 V", "1", 20),
    ("dbu", "1 V", "0.775", 20), ("dbuv", "1 mV", "0.000001", 20),
])
def test_niveles_con_referencia_contra_mpmath(modo, valor, ref, k):
    magnitud = mp.mpf(valor.split()[0]) * {"W": 1, "mW": mp.mpf("1e-3"), "uW": mp.mpf("1e-6"),
                                           "V": 1, "mV": mp.mpf("1e-3")}[valor.split()[1]]
    r = calc_tiempo.calc_db(modo, valor)
    assert r.sello.ok
    esperado = k * mp.log10(magnitud / mp.mpf(ref))
    if esperado == 0:
        assert abs(_mp(r.valor["dB"])) < mp.mpf("1e-30")
    else:
        assert _rel(r.valor["dB"], esperado, mp.mpf("1e-25"))


@pytest.mark.parametrize("modo,nivel,ref,k", [
    ("dbm", "-30", "0.001", 10), ("dbm", "30", "0.001", 10), ("dbw", "-10", "1", 10),
    ("dbv", "-6.0206", "1", 20), ("dbu", "0", "0.775", 20),
])
def test_nivel_a_magnitud_contra_mpmath(modo, nivel, ref, k):
    r = calc_tiempo.calc_db(modo, nivel, direccion="a_valor")
    assert r.sello.ok
    assert _rel(r.valor["valor"], mp.mpf(ref) * mp.mpf(10) ** (mp.mpf(nivel) / k), mp.mpf("1e-25"))


def test_dbm_de_0_w_se_rechaza_y_no_da_menos_infinito():
    with pytest.raises(EntradaInvalida):
        calc_tiempo.calc_db("dbm", "0 W")


# -- CI-RF-01: suma de potencias --------------------------------------------

@pytest.mark.parametrize("terminos", [
    ["10 mW", "10 mW"], ["1 W", "1 mW"], ["1 kW", "1 mW", "1 uW"],
    ["0 mW", "1 mW"], ["1 mW"], ["3 mW"] * 7,
])
def test_suma_de_potencias_contra_suma_exacta_y_mpmath(terminos):
    exacto = sum(Fraction(str(mp.mpf(t.split()[0]) * {"W": 1, "mW": mp.mpf("1e-3"),
                                                     "uW": mp.mpf("1e-6"), "kW": 1000}[t.split()[1]]))
                 for t in terminos)
    r = calc_tiempo.calc_db("suma", "+".join(terminos))
    assert r.sello.ok
    esperado = 10 * mp.log10(mp.mpf(exacto.numerator) / mp.mpf(exacto.denominator) / mp.mpf("0.001"))
    if esperado == 0:
        assert abs(_mp(r.valor["dBm"])) < mp.mpf("1e-30")
    else:
        assert _rel(r.valor["dBm"], esperado, mp.mpf("1e-25"))


def test_el_caso_del_spec_10_mw_mas_10_mw_son_13_01_dbm():
    r = calc_tiempo.calc_db("suma", "10 mW+10 mW")
    assert round(float(r.valor["dBm"]), 2) == 13.01


def test_los_db_no_se_suman_dos_veces_el_mismo_nivel_sube_3_db_no_el_doble():
    uno = calc_tiempo.calc_db("suma", "1 mW")
    dos = calc_tiempo.calc_db("suma", "1 mW+1 mW")
    assert _rel(dos.valor["dBm"] - uno.valor["dBm"], 10 * mp.log10(2), mp.mpf("1e-25"))


@pytest.mark.parametrize("entrada", ["", "1 mW+", "+1 mW", "-1 mW+2 mW", "0 W+0 W",
                                     "5 V+1 mW", "abc", "1 mW+x"])
def test_suma_con_entradas_malas_se_rechaza_con_motivo(entrada):
    with pytest.raises(EntradaInvalida):
        calc_tiempo.calc_db("suma", entrada)


@pytest.mark.parametrize("modo,valor", [("foo", "1"), ("", "1"), ("amplitud", "0"),
                                        ("amplitud", "-3"), ("potencia", "0"),
                                        ("potencia", "abc")])
def test_modo_o_razon_invalidos_se_rechazan_no_se_tratan_como_potencia(modo, valor):
    with pytest.raises(EntradaInvalida):
        calc_tiempo.calc_db(modo, valor)


# -- CI-RF-01: neper ---------------------------------------------------------

@pytest.mark.parametrize("np_", ["0", "0.1", "1", "1.73", "100"])
def test_neper_a_db_contra_mpmath(np_):
    r = calc_unidades.calc_neper(np_)
    assert r.sello.ok
    esperado = mp.mpf(np_) * 20 * mp.log10(mp.e)
    if esperado == 0:
        assert _mp(r.valor["valor"]) == 0
    else:
        assert _rel(r.valor["valor"], esperado, mp.mpf("1e-25"))


def test_neper_del_spec_1_73_np_son_15_03_db_y_vuelta():
    ida = calc_unidades.calc_neper("1.73")
    assert round(float(ida.valor["valor"]), 2) == 15.03
    vuelta = calc_unidades.calc_neper("15.03", direccion="a_np")
    assert _rel(vuelta.valor["valor"], mp.mpf("15.03") / (20 * mp.log10(mp.e)), mp.mpf("1e-25"))


def test_neper_negativo_o_direccion_mala_se_rechaza():
    with pytest.raises(EntradaInvalida):
        calc_unidades.calc_neper("-1")
    with pytest.raises(EntradaInvalida):
        calc_unidades.calc_neper("1", direccion="sideways")


# -- CI-PW-01: valor medio rectificado, eficaz, FF y CF ----------------------

def _onda(forma, d=None):
    """Forma de onda de pico 1 sobre un periodo [0, 1], definida aparte."""
    if forma == "seno":
        return lambda t: mp.sin(2 * mp.pi * t)
    if forma == "cuadrada":
        return lambda t: mp.mpf(1) if t < mp.mpf("0.5") else mp.mpf(-1)
    if forma == "triangular":
        return lambda t: 4 * t - 1 if t < mp.mpf("0.5") else 3 - 4 * t
    if forma == "diente":
        return lambda t: 2 * t - 1
    if forma == "pwm":
        return lambda t: mp.mpf(1) if t < d else mp.mpf(0)
    raise AssertionError(forma)


def _cuadratura(forma, d=None):
    f = _onda(forma, d)
    puntos = {"seno": [0, 0.25, 0.5, 0.75, 1], "cuadrada": [0, 0.5, 1],
              "triangular": [0, 0.25, 0.5, 0.75, 1], "diente": [0, 0.5, 1],
              "pwm": [0, d, 1]}[forma]
    puntos = [mp.mpf(p) for p in puntos]
    vmed = mp.quad(lambda t: abs(f(t)), puntos)
    vrms = mp.sqrt(mp.quad(lambda t: f(t) ** 2, puntos))
    return vmed, vrms, vrms / vmed, 1 / vrms


@pytest.mark.parametrize("forma,duty", [("seno", None), ("cuadrada", None),
                                        ("triangular", None), ("diente", None),
                                        ("pwm", "0.25"), ("pwm", "0.5"),
                                        ("pwm", "0.9"), ("pwm", "0.123")])
@pytest.mark.parametrize("pico", ["1", "10", "311"])
def test_medio_eficaz_ff_y_fc_contra_cuadratura_de_la_forma_de_onda(forma, duty, pico):
    r = calc_tiempo.calc_valor_eficaz(forma, f"{pico} V", duty=duty)
    assert r.sello.ok
    vmed, vrms, ff, fc = _cuadratura(forma, None if duty is None else mp.mpf(duty))
    vp = mp.mpf(pico)
    assert _rel(r.valor["Vmed"], vmed * vp, mp.mpf("1e-20"))
    assert _rel(r.valor["Vrms"], vrms * vp, mp.mpf("1e-20"))
    assert _rel(r.valor["Ff"], ff, mp.mpf("1e-20"))
    assert _rel(r.valor["Fc"], fc, mp.mpf("1e-20"))


def test_onda_completa_del_spec_311_v_da_198_220_y_ff_1_111():
    r = calc_tiempo.calc_valor_eficaz("seno", "311 V")
    assert round(float(r.valor["Vmed"]), 0) == 198
    assert round(float(r.valor["Vrms"]), 0) == 220
    assert round(float(r.valor["Ff"]), 3) == 1.111


def test_ff_y_fc_son_numeros_y_no_el_texto_de_la_formula():
    r = calc_tiempo.calc_valor_eficaz("triangular", "5 V")
    assert isinstance(r.valor["Ff"], Decimal) and isinstance(r.valor["Fc"], Decimal)
    assert r.valor["Ff_forma"] == "2/√3"


@pytest.mark.parametrize("forma,vp,duty", [
    ("seno", "0 V", None), ("seno", "-5 V", None), ("seno", "abc", None),
    ("pwm", "10 V", None), ("pwm", "10 V", "0"), ("pwm", "10 V", "1"),
    ("pwm", "10 V", "-0.1"), ("pwm", "10 V", "1.5"), ("sierra", "10 V", None),
])
def test_entradas_malas_de_eficaz_se_rechazan(forma, vp, duty):
    with pytest.raises(EntradaInvalida):
        calc_tiempo.calc_valor_eficaz(forma, vp, duty=duty)


# Regresión: con la malla fija de 2000 puntos, cualquier D fuera de ella
# (no múltiplo de 1/2000) y por debajo de ~0,5 se quedaba sin sello: 2000 de
# los 9999 valores 0,0001…0,9999. Ahora la malla se alinea con D.
@pytest.mark.parametrize("duty", ["0.0001", "0.0004", "0.00051", "0.0006",
                                  "0.0123", "0.3996", "0.4999", "0.33333",
                                  "0.99999", "0.00001"])
def test_pwm_fuera_de_la_malla_de_2000_puntos_se_verifica(duty):
    r = calc_tiempo.calc_valor_eficaz("pwm", "10 V", duty=duty)
    assert r.sello.ok, r.sello
    vmed, vrms, ff, fc = _cuadratura("pwm", mp.mpf(duty))
    assert _rel(r.valor["Vmed"], vmed * 10, mp.mpf("1e-20"))
    assert _rel(r.valor["Vrms"], vrms * 10, mp.mpf("1e-20"))
    assert _rel(r.valor["Ff"], ff, mp.mpf("1e-20"))
    assert _rel(r.valor["Fc"], fc, mp.mpf("1e-20"))


def test_pwm_en_el_borde_de_la_malla_maxima():
    # 0,0000005 = 1/2 000 000 ⇒ n = 2·10⁶ > máximo; 0,000005 ⇒ n = 200 000 = máximo
    assert calc_tiempo.calc_valor_eficaz("pwm", "10 V", duty="0.000005").sello.ok
    r = calc_tiempo.calc_valor_eficaz("pwm", "10 V", duty="0.0000005")
    assert not r.sello.ok and "SIN VERIFICAR" in r.sello.detalle
    # el valor cerrado sigue saliendo (y es el correcto); solo falta el sello
    assert _rel(r.valor["Vrms"], 10 * mp.sqrt(mp.mpf("0.0000005")), mp.mpf("1e-20"))


@pytest.mark.parametrize("duty", ["0.123456", "0.1234567", "0.0000001"])
def test_pwm_con_d_que_no_cabe_en_la_malla_maxima_no_se_da_por_verificado(duty):
    # D·n entero pide más de PWM_N_MAX puntos: no se muestrea y falla cerrado
    r = calc_tiempo.calc_valor_eficaz("pwm", "10 V", duty=duty)
    assert not r.sello.ok
    assert "SIN VERIFICAR" in r.sello.detalle and str(calc_tiempo.PWM_N_MAX) in r.sello.detalle


@pytest.mark.perf
def test_el_valor_eficaz_del_seno_baja_de_50_ms():
    """F13 (§19.3): la comprobación muestreada del seno usaba 2 000 senos a 50
    cifras para un contraste que acepta 1e-3; con 400 puntos el medio se desvía
    2,1e-5 y el eficaz sigue exacto. Las cifras publicadas salen de las formas
    cerradas y no cambian. En esta máquina (2026-12-03) la entrada de seno tardaba
    124 ms en `HEAD` y queda en 21,5 ms; se toma el mejor de 3.
    """
    mejor = float("inf")
    for _ in range(3):
        t0 = time.perf_counter()
        calc_tiempo.calc_valor_eficaz("seno", "311 V")
        mejor = min(mejor, time.perf_counter() - t0)
    assert mejor < 0.050, mejor


@pytest.mark.perf
def test_el_valor_eficaz_del_pwm_en_el_borde_baja_de_50_ms():
    """F13 (§19.3): la entrada PWM de 200 000 puntos (D = 0,000005) era la que
    fijaba el peor tiempo de la tabla de referencia (197 ms). La comprobación
    muestreada solo necesita el número de unos, que se calcula en O(1) sobre la
    malla alineada; ya no se construyen ni se suman 200 000 valores. En esta
    máquina (2026-12-03) pasó de 365 ms a 0,07 ms. Se toma el mejor de 3.
    """
    mejor = float("inf")
    for _ in range(3):
        t0 = time.perf_counter()
        calc_tiempo.calc_valor_eficaz("pwm", "10 V", duty="0.000005")
        mejor = min(mejor, time.perf_counter() - t0)
    assert mejor < 0.050, mejor
