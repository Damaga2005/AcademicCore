# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.013 (primavera 2009): PS3.1(c), PS3.3 relativista, PS3.4(c), PS6.1(a), Quiz 1 P4 (nucleo parcial) y Quiz 2 P2/P3, evaluados por el MOTOR y comparados con lo impreso (regla 11).

Honestidad sobre el alcance: el motor NO tiene calculadora de dominio para estos apartados; las formulas impresas en las soluciones se evaluan con el evaluador complejo del Math Lab
(``mathlab.calcular('complejo', ...)``: aritmetica exacta/compleja del motor, con notacion cientifica) y, en el Quiz 1 P4, con ``autoinduccio_geometries_canoniques`` (L lineal en Km).
Es evidencia de que las CIFRAS IMPRESAS salen de las FORMULAS IMPRESAS con los datos del enunciado; no valida una calculadora de dominio. Fuentes: ``sol_pset03``, ``sol_pset06``,
``sol_quiz01``, ``sol_quiz02`` (huellas en docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md). Tolerancias: la de la ultima cifra impresa.
"""
from __future__ import annotations

import math

import pytest

import academic_core.domain.circuits.mathlab as ML
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.physics.calculadoras import calcular

CATALOGO = {
    "PS3.1(c) motor electrostatico": ("R = 159,16 m; 5,53e-11 Ebd^2 -> 55,3 W", "PARCIAL: evaluador del Math Lab (formula impresa); la formula (o Km) la escribe la prueba"),
    "PS3.3 relativista": ("v = 2,8e8 m/s; alcance ~7e8 m", "PARCIAL: evaluador del Math Lab (formula impresa); la formula (o Km) la escribe la prueba"),
    "PS3.4(c)": ("L(d) = N^2 A/(D/mu + d/mu0); error relativo de la aproximacion", "PARCIAL: evaluador del Math Lab (formula impresa); la formula (o Km) la escribe la prueba"),
    "PS6.1(a)": ("W = 3,77 um (Z0 = 50 ohm)", "PARCIAL: evaluador del Math Lab (formula impresa); la formula (o Km) la escribe la prueba"),
    "Quiz1 P4 nucleo parcial": ("L' = 10,99 L", "PARCIAL: autoinduccio_geometries_canoniques con Km del Math Lab; la formula (o Km) la escribe la prueba"),
    "Quiz2 P2": ("lambda = 10 cm; alpha = -pi/10 /m", "PARCIAL: evaluador del Math Lab (formula impresa); la formula (o Km) la escribe la prueba"),
    "Quiz2 P3": ("w = 0,8 c = 2,4e8 rad/s", "PARCIAL: evaluador del Math Lab (formula impresa); la formula (o Km) la escribe la prueba"),
}
MU0 = "4*pi*1e-7"


def _v(expr):
    r = ML.calcular(ML.Peticion("complejo", expr))
    assert r.sello.verdict in ("verificado", "solo_numerico"), (expr, r.sello)
    if r.aproximado is not None:
        return complex(r.aproximado)
    txt = r.exacto if isinstance(r.exacto, str) else str(r.exacto)
    if "≈" in txt:                                   # «forma exacta ≈ a + b·i»: el valor numerico que da el propio motor
        import re
        m = re.search(r"≈\s*([-+0-9.eE]+)(?:\s*([+-])\s*([0-9.eE]+)·i)?\s*$", txt)
        return complex(float(m.group(1)), (1 if m.group(2) != "-" else -1) * float(m.group(3) or 0))
    from fractions import Fraction
    return complex(float(Fraction(txt)))


def test_ps3_1_c_motor_electrostatico_parcial():
    # d = 0,5 mm, w = 2 mm, volumen 1e-3 m3, eps0 = 8,85e-12, Vmax = 100 V; R = vol/(8 pi d^2) + 4 d; N = 500014 (impreso, redondeado); P/Ebd^2 = (2 w R - w^2) N eps0 d Vmax/(16 R)
    R = _v("1e-3/(8*pi*(5e-4)^2)+4*5e-4").real
    assert R == pytest.approx(159.16, abs=0.01)                                         # impreso: R = 159,16 m
    p = _v("(2*2e-3*159.16-(2e-3)^2)*500014*8.85e-12*5e-4*100/(16*159.16)").real
    assert p == pytest.approx(5.53e-11, abs=5e-13) and p * 1e12 == pytest.approx(55.3, abs=0.5)   # impreso: 55,3 W con Ebd = 1e6 V/m


def test_ps3_3_relativista_parcial():
    me, c, ek = "9.1e-31", "3e8", "1e6*1.6e-19"
    g = round(_v(f"1+{ek}/({me}*{c}^2)").real, 6)                         # gamma a 6 decimales: con el flotante completo el evaluador exacto del motor no termina (hallazgo de rendimiento)
    v = round(_v(f"{c}*sqrt(1-1/({g!r})^2)").real, -3)
    assert v == pytest.approx(2.8e8, abs=0.05e8)                                        # impreso: v = 2,8e8 m/s
    # alcance 2 R con R = gamma m v/(e B), B = mu0 H = 1,26e-6 * 1e-5 (lectura del impreso)
    alcance = _v(f"2*({g!r})*{me}*({v!r})/(1.6e-19*1.26e-6*1e-5)").real
    assert alcance == pytest.approx(7e8, rel=0.1)                                       # impreso: ~7e8 m (su calculo propio da 7,5e8)


def test_ps3_4_c_aproximacion_del_entrehierro_parcial():
    # L(d) = N^2 A/(D/mu + d/mu0) frente a mu0 N^2 A/d; error relativo exacto = D mu0/(mu d)
    for kmu, d in ((1000, "1e-3"), (1e5, "1e-2"), (1e5, "1e-3")):
        N, A, D = "100", "1e-4", "0.5"
        ld = _v(f"{N}^2*{A}/({D}/({kmu}*{MU0})+{d}/({MU0}))").real
        aprox = _v(f"{MU0}*{N}^2*{A}/{d}").real
        err = _v(f"{D}*{MU0}/({kmu}*{MU0}*{d})").real
        assert aprox / ld == pytest.approx(1 + err, rel=1e-8)             # el motor da 10 cifras significativas
    assert _v(f"0.5*{MU0}/(1000*{MU0}*1e-3)").real == pytest.approx(0.5, rel=1e-8)    # con mu = 1000 mu0 y d = 1 mm sobreestima L un 50 %


def test_ps6_1_a_ancho_de_la_linea_de_50_ohm_parcial():
    eta = _v("sqrt(4*pi*1e-7/(4*8.8541878128e-12))").real                               # mu = mu0, eps = 4 eps0
    assert eta == pytest.approx(188.5, abs=0.2)                                         # la solucion redondea eta0 a 377 ohm
    assert _v("sqrt(4*pi*1e-7/(4*8.8541878128e-12))*1e-6/50*1e6").real == pytest.approx(3.77, abs=0.01)   # impreso: W = 3,77 um


def test_quiz1_p4_nucleo_parcial_parcial():
    km = _v("0.01*1000+0.99").real                                                      # 1 % de la seccion con hierro (mu = 1000 mu0)
    assert km == pytest.approx(10.99, abs=1e-12)
    base = calcular({"operacion": "autoinduccio_geometries_canoniques", "entrada": {"tipo": "solenoide", "N": 50.0, "l": math.pi * 0.2, "area": 1e-4, "Km": 1.0}}).valores["L_H"]
    parcial = calcular({"operacion": "autoinduccio_geometries_canoniques", "entrada": {"tipo": "solenoide", "N": 50.0, "l": math.pi * 0.2, "area": 1e-4, "Km": km}}).valores["L_H"]
    assert parcial / base == pytest.approx(10.99, rel=1e-9)                              # impreso: L' = 10,99 L


def test_quiz2_p2_linea_con_epsilon_complejo_parcial():
    k = _v("3*2*pi*1e9/(1/sqrt(4*pi*1e-7*8.854187817e-12))*sqrt(1+0.01*j)")
    assert 2 * math.pi / (_v("3*2*pi*1e9/(1/sqrt(4*pi*1e-7*8.854187817e-12))").real) == pytest.approx(0.1, abs=1e-3)   # impreso: lambda = 10 cm
    alpha = -k.imag                                                                     # |V| = e^{Im(k) z} = e^{-alpha z}
    assert alpha < 0 and alpha == pytest.approx(-math.pi / 10, rel=0.01)                # impreso: alpha = -pi/10 = -0,314 /m (amplifica)


def test_quiz2_p3_onda_tm_parcial():
    ko2 = _v("1+(0.6*j)^2")
    assert ko2 == pytest.approx(0.64)
    assert _v("sqrt(1+(0.6*j)^2)*3e8").real == pytest.approx(2.4e8, abs=1)               # impreso: w = 0,8 c = 2,4e8 rad/s


def test_catalogo_cuenta_honestamente():
    assert len(CATALOGO) == 7 and all(v[1].startswith("PARCIAL") for v in CATALOGO.values())
