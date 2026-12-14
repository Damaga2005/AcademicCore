# SPDX-License-Identifier: MIT
"""CI-6 §8.15: el motor rápido (`mna.rapido`) con dispositivos no lineales.

Oráculo: el motor exacto certificado (`corre` con OP no lineal de `sim_op`,
que usa el Newton en `Decimal` de `mna.nonlinear`). El rápido debe dar las
mismas tensiones de nudo en coma flotante (tolerancia 1e-6) y ser órdenes de
magnitud más rápido en circuitos grandes (un transitorio exacto de 1000
pasos con 10 diodos tardaba 222,9 s el 2026-12-14; el OP exacto de una
escalera de 50 diodos, 1,29 s).
"""

from __future__ import annotations

import time
from decimal import Decimal as D

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.mna import rapido as R
from academic_core.domain.circuits.mna.analysis import KP_DIM, LAMBDA_DIM, _unit1
from academic_core.domain.circuits.units import Quantity
from academic_core.domain.circuits.units import parse_quantity as q

VT = "25.85 mV"


def _diodo(c, ref, a, k, extra=None):
    params = {"Is": q("1e-14 A"), "n": q("1"), "Vt": q(VT)}
    if extra:
        params.update(extra)
    c.add(Component(ref, "D", None, {"A": a, "K": k}, params))


def _serie_diodo():
    c = Circuit("d")
    c.add(Component("V1", "V", q("5 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "b"}))
    _diodo(c, "D1", "b", "0")
    return c


def _escalera_diodos(n, escalon=False):
    c = Circuit(f"escD{n}")
    c.add(Component("V1", "V", q("5 V"), {"+": "n0", "-": "0"},
                    {"wave": {"type": "step", "v1": q("0 V"), "v2": q("5 V"),
                              "t0": D(0)}} if escalon else {}, {}))
    for i in range(n):
        c.add(Component(f"R{i + 1}", "R", q("1 kohm"), {"1": f"n{i}", "2": f"m{i}"}))
        _diodo(c, f"D{i + 1}", f"m{i}", f"n{i + 1}")
    c.add(Component(f"R{9000 + n}", "R", q("10 kohm"), {"1": f"n{n}", "2": "0"}))
    return c


def _bjt_ec(extra=None):
    c = Circuit("bjt")
    c.add(Component("V1", "V", q("10 V"), {"+": "vcc", "-": "0"}))
    c.add(Component("R1", "R", q("2 kohm"), {"1": "vcc", "2": "c"}))
    c.add(Component("R2", "R", q("200 kohm"), {"1": "vcc", "2": "b"}))
    c.add(Component("R3", "R", q("1 kohm"), {"1": "e", "2": "0"}))
    params = {"Is": q("1e-16 A"), "Bf": q("100"), "Br": q("1"), "Nf": q("1"),
              "Nr": q("1"), "Vt": q(VT), "polarity": "NPN"}
    if extra:
        params.update(extra)
    c.add(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "e"}, params))
    return c


def _mos_cs():
    c = Circuit("mos")
    c.add(Component("V1", "V", q("5 V"), {"+": "vdd", "-": "0"}))
    c.add(Component("V2", "V", q("2 V"), {"+": "g", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "vdd", "2": "d"}))
    c.add(Component("M1", "M", None, {"D": "d", "G": "g", "S": "0", "B": "0"},
                    {"polarity": "NMOS", "Kp": Quantity(D("1e-3"), _unit1(KP_DIM)),
                     "Vto": q("1 V"), "Lambda": Quantity(D("0.01"), _unit1(LAMBDA_DIM)),
                     "Phi": q("0.6 V"), "Gamma": q("0")}))
    return c


def _jfet_cs():
    c = Circuit("jfet")
    c.add(Component("V1", "V", q("5 V"), {"+": "vdd", "-": "0"}))
    c.add(Component("V2", "V", q("-1 V"), {"+": "g", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "vdd", "2": "d"}))
    c.add(Component("J1", "J", None, {"D": "d", "G": "g", "S": "0"},
                    {"polarity": "NCHAN", "Idss": q("4 mA"), "Vp": q("2 V"),
                     "Lambda": Quantity(D("0.01"), _unit1(LAMBDA_DIM))}))
    return c


def _op_rapido(c):
    sis = R.ensambla(c)
    return sis, R.op(sis)


def _compara(c, redes, tol=1e-6):
    sis, x = _op_rapido(c)
    ex = corre(c, Analisis("OP"))
    puntos = dict(ex.puntos)
    for red in redes:
        esperado = float(puntos[red])
        obtenido = sis.tension(x, red)
        assert abs(obtenido - esperado) <= tol * max(1.0, abs(esperado)), (
            f"{red}: rápido {obtenido} frente a exacto {esperado}")


def test_op_diodo_rapido_contra_exacto():
    _compara(_serie_diodo(), ["a", "b"])


def test_op_bjt_rapido_contra_exacto():
    _compara(_bjt_ec(), ["c", "b", "e"])


def test_op_bjt_gummel_poon_rapido_contra_exacto():
    _compara(_bjt_ec({"Vaf": q("50 V"), "Ikf": q("1 mA"), "Ise": q("1e-13 A"),
                      "Ne": q("2")}), ["c", "b", "e"])


def test_op_mos_rapido_contra_exacto():
    _compara(_mos_cs(), ["d", "g"])


def test_op_jfet_rapido_contra_exacto():
    _compara(_jfet_cs(), ["d", "g"])


def test_op_escalera_50_diodos_rapida_y_exacta():
    c = _escalera_diodos(50)
    t0 = time.perf_counter()
    sis, x = _op_rapido(c)
    t = time.perf_counter() - t0
    assert t < 1.0, f"OP rápido de 50 diodos tardó {t:.2f} s"
    ex = corre(c, Analisis("OP"))
    puntos = dict(ex.puntos)
    for red in ("n1", "n25", "n50"):
        esperado = float(puntos[red])
        assert abs(sis.tension(x, red) - esperado) <= 1e-6 * max(1.0, abs(esperado))

def _tran_diodo():
    c = Circuit("td")
    c.add(Component("V1", "V", q("5 V"), {"+": "a", "-": "0"},
                    {"wave": {"type": "step", "v1": q("0 V"), "v2": q("5 V"),
                              "t0": D(0)}}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "b"}))
    _diodo(c, "D1", "b", "out")
    c.add(Component("C1", "C", q("1 uF"), {"1": "out", "2": "0"}))
    c.add(Component("R2", "R", q("10 kohm"), {"1": "out", "2": "0"}))
    return c


def test_tran_diodo_rapido_contra_exacto():
    c = _tran_diodo()
    rap = corre(c, Analisis("TRAN", {"mira": "out", "tstop": "1e-3", "h": "1e-5",
                                     "motor": "rapido"}))
    assert rap.medidas["motor"] == "rapido"
    ex = corre(c, Analisis("TRAN", {"mira": "out", "tstop": "1e-3", "h": "1e-5",
                                    "motor": "exacto"}))
    assert len(rap.puntos) == len(ex.puntos)
    for k in (0, len(ex.puntos) // 2, len(ex.puntos) - 1):
        esperado = float(ex.puntos[k][1])
        obtenido = float(rap.puntos[k][1])
        assert abs(obtenido - esperado) <= 1e-4 * max(1.0, abs(esperado)), (
            f"punto {k}: rápido {obtenido} frente a exacto {esperado}")


def test_tran_escalera_25_diodos_rapida():
    c = _escalera_diodos(25, escalon=True)
    for i in range(25):
        c.add(Component(f"C{i + 1}", "C", q("1 nF"), {"1": f"n{i + 1}", "2": "0"}))
    t0 = time.perf_counter()
    rap = corre(c, Analisis("TRAN", {"mira": "n25", "tstop": "1e-4", "h": "1e-7",
                                     "motor": "rapido"}))
    t = time.perf_counter() - t0
    assert rap.medidas["motor"] == "rapido"
    assert len(rap.puntos) == 1001
    # cota anti-regresión holgada (el exacto tardaba >200 s por 1000 pasos);
    # la puerta a escala de §8.15 (10⁴ pasos, 50 nodos) está en ci6_perf
    assert t < 4.0, f"TRAN rápido 25 diodos/1000 pasos tardó {t:.2f} s"

def _mos_ac():
    c = Circuit("mosac")
    c.add(Component("V1", "V", q("5 V"), {"+": "vdd", "-": "0"}))
    c.add(Component("V2", "V", q("2 V"), {"+": "g", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "vdd", "2": "d"}))
    c.add(Component("C1", "C", q("10 nF"), {"1": "d", "2": "0"}))
    c.add(Component("M1", "M", None, {"D": "d", "G": "g", "S": "0", "B": "0"},
                    {"polarity": "NMOS", "Kp": Quantity(D("1e-3"), _unit1(KP_DIM)),
                     "Vto": q("1 V"), "Lambda": Quantity(D("0.01"), _unit1(LAMBDA_DIM)),
                     "Phi": q("0.6 V"), "Gamma": q("0")}))
    return c


def test_ac_mos_rapido_contra_exacto():
    c = _mos_ac()
    params = {"f1": "10", "f2": "1e6", "n": 10, "fuente": "V2",
              "entrada": "g", "salida": "d"}
    rap = corre(c, Analisis("AC", dict(params, motor="rapido")))
    assert rap.medidas["motor"] == "rapido"
    ex = corre(c, Analisis("AC", dict(params, motor="exacto")))
    assert len(rap.puntos) == len(ex.puntos)
    for (fr, mr), (_fe, me) in zip(rap.puntos, ex.puntos):
        assert abs(float(mr) - float(me)) <= 1e-3, (
            f"a {fr} Hz: rápido {mr} dB frente a exacto {me} dB")


def test_mc_diodo_rapido_contra_exacto():
    # mismo plan y semilla por el mismo camino de muestreo (sim_mc): lo que
    # se compara es el OP por muestra, no dos secuencias aleatorias distintas
    from academic_core.domain.circuits.circuits.sim_mc import medida_nudo, monte_carlo
    vars_ = {"R1": {"tipo": "uniforme", "min": 990, "max": 1010}}
    rap = monte_carlo(_serie_diodo(), vars_, medida_nudo("b", motor="rapido"),
                      n=50, semilla=3)
    ex = monte_carlo(_serie_diodo(), vars_, medida_nudo("b", motor="exacto"),
                     n=50, semilla=3)
    media_r, media_e = float(rap["media"]), float(ex["media"])
    assert abs(media_r - media_e) <= 1e-9 * max(1.0, abs(media_e)), (
        f"media rápida {media_r} frente a exacta {media_e}")
    # y por corre el MC rápido corre entero (motor elegido y declarado)
    r = corre(_serie_diodo(), Analisis("MC", {"vars": vars_, "n": 20, "semilla": 3,
                                              "mira": ["b"], "motor": "rapido"}))
    assert r.medidas["motor"] == "rapido"

def test_op_corre_arranca_desde_el_flotante_en_grandes():
    # el sello sigue siendo el exacto; el flotante solo es el arranque
    c = _escalera_diodos(50)
    r = corre(c, Analisis("OP"))
    reglas = [getattr(p, "regla", "") for p in r.traza.pasos]
    assert any("flotante" in x for x in reglas), reglas
    sis, x = _op_rapido(c)
    for red in ("n25", "n50"):
        esperado = float(dict(r.puntos)[red])
        assert abs(sis.tension(x, red) - esperado) <= 1e-6 * max(1.0, abs(esperado))

def _bjt_rbm(extra=None):
    c = Circuit("bjt-rbm")
    c.add(Component("V1", "V", q("10 V"), {"+": "vcc", "-": "0"}))
    c.add(Component("R1", "R", q("2 kohm"), {"1": "vcc", "2": "c"}))
    c.add(Component("R2", "R", q("200 kohm"), {"1": "vcc", "2": "x"}))
    c.add(Component("R3", "R", q("10 kohm"), {"1": "x", "2": "b"}))
    c.add(Component("R4", "R", q("1 kohm"), {"1": "e", "2": "0"}))
    params = {"Is": q("1e-16 A"), "Bf": q("100"), "Br": q("1"), "Nf": q("1"),
              "Nr": q("1"), "Vt": q(VT), "polarity": "NPN", "Rbm": q("100 ohm")}
    if extra:
        params.update(extra)
    c.add(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "e"}, params))
    return c


def test_op_bjt_rbm_rapido_contra_exacto():
    _compara(_bjt_rbm(), ["c", "b", "e", "x"])


def test_op_bjt_irb_rapido_contra_exacto():
    _compara(_bjt_rbm({"Irb": q("1e-5 A")}), ["c", "b", "e", "x"])


def test_dc_diodo_rapido_contra_exacto():
    c = _serie_diodo()
    params = {"barre": "V1", "desde": "0", "hasta": "5", "paso": "0.5",
              "mira": ["b"]}
    rap = corre(c, Analisis("DC", dict(params, motor="rapido")))
    ex = corre(c, Analisis("DC", dict(params, motor="exacto")))
    assert len(rap.puntos) == len(ex.puntos)
    for (xr, yr), (_xe, ye) in zip(rap.puntos, ex.puntos):
        assert abs(float(yr) - float(ye)) <= 1e-6 * max(1.0, abs(float(ye))), (
            f"DC rápido {yr} frente a exacto {ye} en {xr}")