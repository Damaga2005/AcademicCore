# SPDX-License-Identifier: MIT
"""CI-6 §8.9.4: medidas de tiempo (`sim_medidas.mide_completo`).

Oráculos: señales sintéticas con forma cerrada (exponencial de 1.er orden,
2.º orden subamortiguado, seno, cuadrada con duty, pulso con flancos lineales)
muestreadas densamente; las tolerancias son las del muestreo (O(h²)).
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.sim_medidas import mide_completo
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre

TAU = 1e-3


def muestras(f, t1, n=20001, t0=0.0):
    xs = [D(repr(t0 + (t1 - t0) * k / (n - 1))) for k in range(n)]
    return xs, [D(repr(f(float(x)))) for x in xs]


def cerca(a, b, rel=1e-4):
    return abs(float(a) - b) <= rel * abs(b)


def test_primer_orden_tr_td_tsettle():
    xs, ys = muestras(lambda t: 5 * (1 - math.exp(-t / TAU)), 12 * TAU)
    m = mide_completo(xs, ys, t0=0)
    assert cerca(m["tr"], TAU * math.log(9))
    assert cerca(m["td"], TAU * math.log(2))
    assert cerca(m["tsettle"], TAU * math.log(50))
    m5 = mide_completo(xs, ys, t0=0, banda="0.05")
    assert cerca(m5["tsettle"], TAU * math.log(20))
    assert m["sobreoscilacion"] == 0
    assert cerca(m["sr"], 5 / TAU, 1e-3)                 # pendiente en t = 0


def test_segundo_orden_sobreoscilacion():
    z, wn = 0.3, 2 * math.pi * 1000
    wd = wn * math.sqrt(1 - z * z)
    phi = math.acos(z)

    def y(t):
        return 1 - math.exp(-z * wn * t) * math.sin(wd * t + phi) / math.sqrt(1 - z * z)
    xs, ys = muestras(y, 0.02, 40001)
    m = mide_completo(xs, ys)
    mp_ = math.exp(-z * math.pi / math.sqrt(1 - z * z))
    assert cerca(m["sobreoscilacion"], mp_, 1e-3)
    # tras el pico, el primer valle queda Mp² por debajo del final
    assert cerca(m["infraoscilacion"], mp_ ** 2, 1e-2)


def test_seno_periodo_frecuencia_rms_y_factores():
    f0 = 50.0
    xs, ys = muestras(lambda t: 3 * math.sin(2 * math.pi * f0 * t), 0.1)   # 5 periodos
    m = mide_completo(xs, ys)
    assert cerca(m["periodo"], 1 / f0, 1e-6) and cerca(m["frecuencia"], f0, 1e-6)
    assert cerca(m["rms"], 3 / math.sqrt(2), 1e-6)
    assert cerca(m["factor_cresta"], math.sqrt(2), 1e-6)
    assert cerca(m["factor_forma"], math.pi / (2 * math.sqrt(2)), 1e-5)
    assert cerca(m["pico_a_pico"], 6, 1e-6)
    assert abs(m["media"]) < D("1e-9")
    assert cerca(m["duty"], 0.5, 1e-5)


def test_cuadrada_con_duty_y_pulso_con_flancos():
    # trapecio periódico: subida 0,1 ms, alto 0,6 ms, bajada 0,2 ms, bajo 0,1 ms (T = 1 ms)
    def tr_(t):
        u = t % 1e-3
        if u < 1e-4:
            return u / 1e-4
        if u < 7e-4:
            return 1.0
        if u < 9e-4:
            return 1 - (u - 7e-4) / 2e-4
        return 0.0
    xs, ys = muestras(tr_, 5e-3, 50001)
    m = mide_completo(xs, ys)
    assert cerca(m["periodo"], 1e-3, 1e-6)
    # por el nivel medio: sube en 0,05 ms y baja en 0,8 ms → 0,75 del periodo
    assert cerca(m["duty"], 0.75, 1e-4)
    assert cerca(m["tf"], 0.8 * 2e-4, 1e-4)


def test_tpd_entre_entrada_y_salida():
    xs, ent = muestras(lambda t: 0.0 if t < 1e-3 else 1.0, 10 * TAU, 100001)
    _, sal = muestras(lambda t: 0.0 if t < 1e-3 else 2 * (1 - math.exp(-(t - 1e-3) / TAU)),
                      10 * TAU, 100001)
    m = mide_completo(xs, sal, entrada=ent)
    # la entrada cruza el 50 % entre dos muestras del salto (1e-3 ± h/2)
    assert abs(float(m["tpd"]) - TAU * math.log(2)) < 1e-6


def test_energia_y_potencia_media():
    xs, ys = muestras(lambda t: 10 * math.sin(2 * math.pi * 100 * t), 0.02)
    m = mide_completo(xs, ys, r_carga="50")
    assert cerca(m["potencia_media"], 100 / (2 * 50), 1e-6)
    assert cerca(m["energia"], 1.0 * 0.02, 1e-6)
    m2 = mide_completo(xs, ys, corriente=[y / 50 for y in ys])
    assert abs(m2["energia"] - m["energia"]) < D("1e-20")


def test_lo_que_no_aplica_no_sale():
    xs, ys = muestras(lambda t: 2.0, 1.0, 11)
    m = mide_completo(xs, ys)
    for k in ("tr", "tf", "periodo", "duty", "tsettle", "sobreoscilacion"):
        assert k not in m
    with pytest.raises(EntradaInvalida):
        mide_completo([D(0)], [D(1)])
    with pytest.raises(EntradaInvalida):
        mide_completo([D(0), D(0)], [D(1), D(2)])
    with pytest.raises(EntradaInvalida, match="banda"):
        mide_completo([D(0), D(1)], [D(0), D(1)], banda="2")


def test_las_medidas_llegan_por_corre():
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.units import parse_quantity as q
    k = Circuit("rc")
    k.add(Component("V1", "V", q("0 V"), {"+": "in", "-": "0"},
                    {"wave": {"type": "step", "v1": q("0 V"), "v2": q("5 V"),
                              "t0": D("0.001")}}, {}))
    k.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}, {}, {}))
    k.add(Component("C1", "C", q("1 uF"), {"1": "out", "2": "0"}, {}, {}))
    r = corre(k, Analisis("TRAN", {"mira": "out", "tstop": "0.009", "h": "0.000005",
                                   "t0": "0.001", "entrada_nudo": "in"}))
    t = r.medidas["tiempo"]
    assert cerca(t["td"], TAU * math.log(2), 1e-3)
    # en el quiebro la traza guarda el límite por la izquierda (0 V): la entrada
    # que salta cruza su 50 % interpolado en t0 + h/2 (declarado en sim_transitorio)
    assert abs(float(t["tpd"]) - (TAU * math.log(2) - 2.5e-6)) < 1e-3 * TAU
    # los niveles 10/90 % son del valor final de la ventana, 5·(1 − e⁻⁸), no de 5
    fin = 1 - math.exp(-8)
    tr_ventana = TAU * (math.log(1 - 0.1 * fin) - math.log(1 - 0.9 * fin))
    assert cerca(t["tr"], tr_ventana, 1e-4)


def test_tf_busca_el_10_por_ciento_despues_del_90():
    # arranca a media altura y baja (cruza el 10 % de bajada) antes del flanco alto
    def f(t):
        if t < 1e-3:
            return 0.5 - 0.5 * t / 1e-3
        if t < 2e-3:
            return (t - 1e-3) / 1e-3
        if t < 3e-3:
            return 1.0
        return max(0.0, 1 - (t - 3e-3) / 4e-4)
    xs, ys = muestras(f, 5e-3, 50001)
    m = mide_completo(xs, ys)
    assert cerca(m["tf"], 0.8 * 4e-4, 1e-4)
