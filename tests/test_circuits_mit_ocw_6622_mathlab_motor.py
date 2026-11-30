# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.622 (primavera 2023) Assessments A1, A2, A4, A5, A6 y A10(b): resueltos por el MOTOR (Math Lab ``integrar``/``resolver``/``fourier``/``derivar`` y ``resolver_dc``) y
comparados con lo impreso en las soluciones (regla 11). Huellas en docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md.

Sustituye a las pruebas heredadas con numpy/sympy de ``test_circuits_mit_ocw_6622_evaluaciones.py``. El motor integra, resuelve, desarrolla en serie de Fourier y deriva; los esperados son las
expresiones/cifras impresas. Tolerancias: 1e-9 relativa en expresiones exactas; las cifras impresas redondeadas, a media unidad de la ultima cifra.
Limites: A3 (transformador de tres devanados), A7 (PWM trifasico), A8 (modelo promediado) y los barridos de A10 siguen con oraculo propio (NO SOPORTADO, ver CATALOGO).
"""
from __future__ import annotations

import math

import pytest

import academic_core.domain.circuits.mathlab as ML
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.units import parse_quantity as q

CATALOGO = {
    "A1 rectificador de corriente parcial": ("P = G Vs^2 (pi-2b+sin2b)/(2pi); kp = kd = sqrt((pi-2b+sin2b)/pi)", "PARCIAL: mathlab integrar sobre la ecuacion/formula que escribe la prueba (o con valores elegidos)"),
    "A2 zeta": ("V2/V1 = D/(1-D)", "PARCIAL: mathlab resolver sobre la ecuacion/formula que escribe la prueba (o con valores elegidos)"),
    "A4 inductor con toma": ("V2/V1 = D/((1+n)D-n)", "PARCIAL: mathlab resolver sobre la ecuacion/formula que escribe la prueba (o con valores elegidos)"),
    "A5 modelo termico": ("dT = 71,22 C; Tj = 141,22 C", "PARCIAL: resolver_dc (analogia termoelectrica) sobre la ecuacion/formula que escribe la prueba (o con valores elegidos)"),
    "A6 inversor de fuente de corriente": ("b_h = 4 Idc cos(h pi/6)/(pi h)", "PARCIAL: mathlab fourier serie sobre la ecuacion/formula que escribe la prueba (o con valores elegidos)"),
    "A10(b) carga de potencia constante": ("rE = -V^2/P = -40 ohm", "PARCIAL: mathlab derivar sobre la ecuacion/formula que escribe la prueba (o con valores elegidos)"),
    "A3": ("tres devanados", "EN OTRO FICHERO: test_circuits_mit_ocw_6622_evaluaciones_motor.py (motor, 2026-11-30)"),
    "A7, A8, A10 (analitica)": ("PWM trifasico, promediado, pico del filtro", "NO SOPORTADO: sin entrada que resuelva estas ecuaciones con estos oraculos"),
}


def _calc(op, entrada):
    r = ML.calcular(ML.Peticion(op, entrada))
    assert r.sello.verdict == "verificado", (r.exacto, r.sello)
    return r


def _int(expr, a, b):
    return float(_calc("integrar", {"expr": expr, "var": "x", "a": a, "b": b}).aproximado.real)


@pytest.mark.parametrize("beta", [0.0, 0.3, math.pi / 6, math.pi / 4, 1.2])
def test_a1_rectificador_de_corriente_parcial_parcial(beta):
    G, Vs = 0.7, 3.0
    # conduce en (beta, pi - beta) y (pi + beta, 2pi - beta); i = G v. <sin^2> sobre un ciclo = 2 * integral de una ventana / (2 pi)
    i2 = _int("sin(x)^2", f"{beta!r}", f"pi-{beta!r}")                                 # integral de sin^2 en una ventana (la calcula el motor)
    P = G * Vs ** 2 * i2 / math.pi
    Vrms, Irms = Vs / math.sqrt(2), G * Vs * math.sqrt(i2 / math.pi)
    I1rms = (2 * G * Vs * i2 / math.pi) / math.sqrt(2)                                  # fundamental en fase con v: a1 = 2<i sin>, b1 = 2<i cos> = 0 por simetria
    f = (math.pi - 2 * beta + math.sin(2 * beta)) / math.pi
    assert P == pytest.approx(G * Vs ** 2 / 2 * f, abs=1e-9)                            # impreso
    assert P / (Vrms * Irms) == pytest.approx(math.sqrt(f), abs=1e-9)                   # kp impreso
    assert I1rms / Irms == pytest.approx(math.sqrt(f), abs=1e-9)                        # kd impreso
    assert _int("sin(x)*cos(x)", f"{beta!r}", f"pi-{beta!r}") == pytest.approx(0.0, abs=1e-9)    # b1 = 0: k_theta = 1 impreso


def test_a2_zeta_balance_volt_segundo_parcial():
    # <vL2> = D (V1 - V2 - VC1) + (1-D)(-V2) = 0 con VC1 = -V2 (impreso) -> D V1 - (1-D) V2 = 0
    sol = _calc("resolver", {"ecuacion": "D*V1-(1-D)*V2=0", "var": "V2"}).exacto
    e = mx.parse(sol[0].split("=", 1)[1].replace("·", "*") if isinstance(sol, list) else sol.strip("[]'").split("=", 1)[1].replace("·", "*"))
    for D in (0.1, 0.4, 0.5, 0.8):
        assert mx.valor_real(e, {"D": D, "V1": 1.0}) == pytest.approx(D / (1 - D), rel=1e-9)


def test_a4_inductor_con_toma_conversion_y_rango_de_d_parcial():
    r = _calc("resolver", {"ecuacion": "D*(V1-V2)+(1-D)*n*V2=0", "var": "V2"})
    texto = r.exacto if isinstance(r.exacto, str) else str(r.exacto)
    e = mx.parse(texto.strip("[]'").split("=", 1)[1].replace("·", "*"))
    for D in (0.1, 0.3, 0.7, 0.9):
        for n in (0.5, 1.0, 2.0):
            assert mx.valor_real(e, {"D": D, "V1": 1.0, "n": n}) == pytest.approx(D / ((1 + n) * D - n), rel=1e-9)
    # impreso: con N1 = N2 la razon es negativa solo para D < 1/2
    for D, signo in ((0.1, -1), (0.25, -1), (0.49, -1), (0.51, 1), (0.9, 1)):
        assert math.copysign(1, mx.valor_real(e, {"D": D, "V1": 1.0, "n": 1.0})) == signo


def test_a5_modelo_termico_parcial():
    """Rth,cs = 4,0/2,5 = 1,6; Rth,jc = 0,27 (grafica del fabricante, dato impreso), Rth,sa = 10 C/W; 6 W: dT = 71,22 C; Tj = 141,22 C con Ta = 70 C (impresos)."""
    c = Circuit("termico")
    c.add(Component("I1", "I", q("6 A"), {"+": "tj", "-": "0"}))                         # 6 W (1 A = 1 W); la fuente I del motor lleva la corriente de '-' a '+'
    for ref, a, b, v in (("R1", "tj", "tc", "0.27"), ("R2", "tc", "ts", f"{4.0 / 2.5:.12g}"), ("R3", "ts", "0", "10")):
        c.add(Component(ref, "R", q(f"{v} ohm"), {"1": a, "2": b}))
    inf = resolver_dc(c)
    assert inf.sello.ok
    dt = float(inf.solucion.tensiones["tj"])
    assert dt == pytest.approx(71.22, abs=1e-9) and 70.0 + dt == pytest.approx(141.22, abs=1e-9)


@pytest.mark.parametrize("h", [1, 3, 5, 7, 9, 11])
def test_a6_inversor_de_fuente_de_corriente_sin_tercer_armonico_parcial(h):
    r = _calc("fourier", {"calculo": "serie", "tramos": [["0", "-pi", "-5*pi/6"], ["-2", "-5*pi/6", "-pi/6"], ["0", "-pi/6", "pi/6"],
                                                         ["2", "pi/6", "5*pi/6"], ["0", "5*pi/6", "pi"]]})              # Idc = 2 A (dato)
    campos = {c.split("=", 1)[0].strip(): c.split("=", 1)[1].strip() for c in r.exacto.split(";") if "=" in c}
    bn = mx.parse(campos["bₙ"].replace("·", "*"))
    an = mx.parse(campos["aₙ"].replace("·", "*"))
    assert mx.valor_real(bn, {"n": h}) == pytest.approx(4 * 2.0 * math.cos(h * math.pi / 6) / (math.pi * h), abs=1e-9)   # impreso
    assert (mx.valor_real(an, {"n": h}) or 0.0) == pytest.approx(0.0, abs=1e-12)                                          # sin cosenos
    if h == 3:
        assert mx.valor_real(bn, {"n": 3}) == pytest.approx(0.0, abs=1e-9)                                                # el tercer armonico se anula


def test_a10_b_carga_de_potencia_constante_resistencia_equivalente_parcial():
    # I(V) = P/V; rE = dV/dI = 1/(dI/dV); impreso: rE = -V^2/P = -40 ohm con P = 10 W, V = 20 V
    d = _calc("derivar", {"expr": "P/V", "var": "V"})
    didv = mx.valor_real(mx.parse(d.exacto.replace("·", "*")), {"P": 10.0, "V": 20.0})
    re = 1 / didv
    assert re == pytest.approx(-40.0, rel=1e-9)
    assert 1.0 * re / (1.0 + re) == pytest.approx(1.026, abs=1e-3)                        # R || rE impreso 1,026 ohm


def test_catalogo_cuenta_honestamente():
    ok = [k for k, v in CATALOGO.items() if v[1].startswith("motor")]
    ns = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    par = [k for k, v in CATALOGO.items() if v[1].startswith("PARCIAL")]
    assert (len(ok), len(par), len(ns)) == (0, 6, 1)
