# SPDX-License-Identifier: MIT
"""Ola 53 (§9.4.1, opcional): «β(IC) con curva de caída a alta inyección (tabla)».

``calc_bjt_q`` acepta ``beta_ic`` («1 mA: 100, 10 mA: 120, 100 mA: 60»): la β
del punto Q es la de la tabla **en el IC del propio punto Q** (punto fijo).

Oráculos:

- **Punto fijo**: con la β que da, el IC cumple ``IC = (Vth − 0,7)/(Rth/β +
  (β+1)·RE/β)``, y esa β es la interpolación (lineal en log IC, con
  ``math.log`` en coma flotante) de la tabla en ese IC.
- **Metamórfica**: una tabla plana a 100 da lo mismo que ``beta = 100``.
- **Ebers-Moll** del motor con esa β (el sello de la calculadora).
- Una tabla con **dos** puntos fijos se rehúsa (falla cerrado).
"""

from __future__ import annotations

import math
import time

import pytest

from academic_core.domain.circuits.circuits import calc_dispositivos as K
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

TABLA = "0.1 mA: 80, 1 mA: 110, 10 mA: 120, 50 mA: 90, 200 mA: 40"


def _interp(tabla, ic):
    pts = sorted(tabla)
    if ic <= pts[0][0]:
        return pts[0][1]
    if ic >= pts[-1][0]:
        return pts[-1][1]
    for (x0, b0), (x1, b1) in zip(pts, pts[1:]):
        if x0 <= ic <= x1:
            t = (math.log(ic) - math.log(x0)) / (math.log(x1) - math.log(x0))
            return b0 + t * (b1 - b0)


PTS = [(1e-4, 80), (1e-3, 110), (1e-2, 120), (5e-2, 90), (2e-1, 40)]


@pytest.mark.parametrize(("r1", "r2", "rc", "re"), [
    ("10 kohm", "2.2 kohm", "220 ohm", "100 ohm"),      # IC ≈ 13 mA: β ya cae
    ("47 kohm", "10 kohm", "2.2 kohm", "470 ohm"),      # IC ≈ 2,8 mA
    ("2.2 kohm", "1 kohm", "20 ohm", "10 ohm"),         # alta inyección
    ("100 kohm", "10 kohm", "4.7 kohm", "1 kohm"),      # poca corriente
])
def test_el_punto_q_es_un_punto_fijo_de_la_tabla(r1, r2, rc, re):
    r = K.calc_bjt_q("12 V", r1, r2, rc, re, beta_ic=TABLA)
    ic, beta = float(r.valor["IC"]), float(r.valor["beta"])
    assert beta == pytest.approx(_interp(PTS, ic), rel=1e-9)
    R1, R2, RE = (float(K._q(x, "ohm", "x")) for x in (r1, r2, re))
    vth, rth = 12 * R2 / (R1 + R2), R1 * R2 / (R1 + R2)
    assert ic == pytest.approx((vth - 0.7) / (rth / beta + (beta + 1) * RE / beta), rel=1e-9)
    assert r.valor["region"] == "activa"
    assert r.sello.ok, r.sello.detalle


def test_tabla_plana_igual_que_beta_constante():
    a = K.calc_bjt_q("12 V", "47 kohm", "10 kohm", "2.2 kohm", "470 ohm", beta="100")
    b = K.calc_bjt_q("12 V", "47 kohm", "10 kohm", "2.2 kohm", "470 ohm",
                     beta_ic="1 uA: 100, 1 A: 100")
    for k in ("IC", "VCE", "region"):
        assert a.valor[k] == b.valor[k]


def test_la_caida_a_alta_inyeccion_baja_la_corriente():
    """Con la misma red, la β que cae da menos IC que la β de pico."""
    pico = K.calc_bjt_q("12 V", "2.2 kohm", "1 kohm", "20 ohm", "10 ohm", beta="120")
    tabla = K.calc_bjt_q("12 V", "2.2 kohm", "1 kohm", "20 ohm", "10 ohm", beta_ic=TABLA)
    assert tabla.valor["beta"] < 120 and tabla.valor["IC"] < pico.valor["IC"]


def test_fuera_de_la_tabla_se_usa_el_extremo_y_se_avisa():
    r = K.calc_bjt_q("12 V", "47 kohm", "10 kohm", "2.2 kohm", "470 ohm",
                     beta_ic="10 mA: 100, 100 mA: 50")
    assert r.valor["beta"] == 100
    assert any("fuera de la tabla" in a for a in r.valor["avisos"])


def test_dos_puntos_q_se_rehusa():
    # RE = 0: IC = (Vth − 0,7)·β/Rth = 1e-5·β; la tabla cruza IC = 1e-5·β dos veces
    with pytest.raises(EntradaInvalida, match="varios puntos Q"):
        K.calc_bjt_q("17 V", "1 Mohm", "62.5 kohm", "100 ohm", "0 ohm",
                     beta_ic="1 mA: 100, 2 mA: 400, 4 mA: 250")


@pytest.mark.parametrize(("tabla", "msg"), [
    ("1 mA: 100", "dos puntos"),
    ("1 mA 100, 2 mA: 50", "IC: β"),
    ("1 mA: 100, 1 mA: 50", "repetido"),
    ("1 mA: -100, 2 mA: 50", "positivas"),
    ("0 A: 100, 2 mA: 50", "positivas"),
])
def test_tablas_malas(tabla, msg):
    with pytest.raises(EntradaInvalida, match=msg):
        K.calc_bjt_q("12 V", "47 kohm", "10 kohm", "2.2 kohm", "470 ohm", beta_ic=tabla)


def test_sin_tabla_todo_igual_que_antes():
    a = K.calc_bjt_q("12 V", "47 kohm", "10 kohm", "2.2 kohm", "470 ohm", beta="150")
    b = K.calc_bjt_q("12 V", "47 kohm", "10 kohm", "2.2 kohm", "470 ohm", beta="150",
                     beta_ic="  ")
    assert a.valor == b.valor and "beta" not in a.valor


def test_en_corte_no_hace_falta_la_tabla():
    r = K.calc_bjt_q("12 V", "1 Mohm", "10 kohm", "2.2 kohm", "470 ohm", beta_ic=TABLA)
    assert r.valor["region"] == "corte"


@pytest.mark.perf
def test_el_punto_q_con_tabla_baja_de_50_ms():
    """F13 (§19.3): el peor caso de las pruebas (tabla de cinco puntos, IC ≈ 13 mA) tardaba
    **92 ms** en la pasada de referencia. El coste era doble: el muestreo del punto fijo
    recalculaba tres logaritmos por muestra (los de los extremos del tramo son constantes y
    el del muestreo ya se conoce al construir x = exp(...)), y el contraste de Ebers-Moll
    arrancaba Newton en cero (14 iteraciones). Ahora el muestreo reutiliza los logaritmos y
    Newton arranca en las tensiones del divisor, con vuelta al arranque en cero si no
    converge. En esta máquina (2026-12-04) pasó de **108,3 a 45,8 ms**; los valores
    publicados son idénticos y el VCE del sello Ebers-Moll solo cambia en los últimos dígitos.
    Se toma el mejor de 3.
    """
    mejor = float("inf")
    for _ in range(3):
        t0 = time.perf_counter()
        K.calc_bjt_q("12 V", "10 kohm", "2.2 kohm", "220 ohm", "100 ohm", beta_ic=TABLA)
        mejor = min(mejor, time.perf_counter() - t0)
    assert mejor < 0.050, mejor
