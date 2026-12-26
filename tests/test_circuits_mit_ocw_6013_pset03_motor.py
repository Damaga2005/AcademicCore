# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.013 PS3 (``MIT6_013S09_sol_pset03.pdf``): el MOTOR DE FISICA resuelve y se compara con lo impreso (regla 11).

El PDF se leyo entero en texto el 2026-11-16. Los tests antiguos de PS3 en ``test_circuits_mit_ocw_6013_ampliacion.py`` usan sympy/aritmetica propia, NO el
motor (la auditoria estatica los cuenta como «sin motor»): este fichero pasa PS3.1(a), PS3.2 y PS3.3 por ``physics.calculadoras.calcular``.
Esperados impresos: PS3.1(a) f = V^2 eps0 b L/(2 d^2); PS3.2: V = 2,4e6 V, f = 801,6e6 N, P = 5,76e12 W (con V redondeado a 2,4e6); PS3.3: 5,38e8 m (no relativista,
con mu0 H = 1,26e-6 * 1e-5), v = 2,8e8 m/s y 7e8 m (relativista).
Tolerancias: PS3.2 0,5 % (el impreso redondea V a 2 cifras antes de calcular f y P); PS3.3 1 % (constantes redondeadas impresas).
Limites: PS3.1(b) (fuerza lateral), PS3.1(c)(d)(e) (motor electrostatico), no tienen calculadora. PS3.4 (a)(b)(c)(e): ``magnetico_literal`` (2026-11-30).
"""
from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.physics.calculadoras import calcular

CATALOGO = {
    "PS3.1(a)": ("f = V^2 eps0 b L / (2 d^2)", "motor: magnetico_literal.fuerza_electrostatica_literal (literal)"),
    "PS3.1(b)": ("f = V^2 eps0 L / (2 d)", "motor: magnetico_literal.fuerza_electrostatica_literal (literal)"),
    "PS3.1(c)(d)(e)": ("motor electrostatico (55,3 W, R = 159,16 m)", "NO SOPORTADO: diseno abierto («cleverly designed», a un factor 2)"),
    "PS3.2": ("V = 2,4e6 V; f = 801,6e6 N; P = 5,76e12 W", "PARCIAL: B = mu0 H lo calcula la prueba"),
    "PS3.3 (B = mu0 H)": ("5,38e8 m", "PARCIAL: v = sqrt(2E/m) y el alcance 2R los calcula la prueba"),
    "PS3.3 (B = 1e-5 T)": ("5,38e8 m con el enunciado literal B = 1e-5 T", "PARCIAL; DISCREPANCIA: el motor da 674 m (v y 2R los calcula la prueba)"),
    "PS3.3 relativista": ("v = 2,8e8 m/s; 7e8 m", "NO SOPORTADO: el motor no es relativista"),
    "PS3.4(a)(b)(c)(e)": ("L = mu0 N^2 A/d; f = mu0 N^2 A i^2/(2 d^2); L = mu N^2 A/D; V = -i mu0 N^2 A/(d tau (1 + t/tau)^2)",
                          "motor: magnetico_literal (inductancia, fuerza y tension literales)"),
    "PS3.4(d)": ("croquis de B fuera del toro", "NO SOPORTADO: respuesta en dibujo"),
}

E, ME, MU0 = 1.6e-19, 9.1e-31, 1.26e-6                      # constantes redondeadas como en el impreso


def _placas():
    """Enunciado: placas de anchura L solapadas una distancia b a separacion d, con tension V: C = eps0 b L / d."""
    return ML.razon("eps0*b*L", "d")


def test_ps3_1_a_fuerza_perpendicular_literal():
    v = {"eps0": _Fr(3), "b": _Fr(1, 5), "L": _Fr(2, 7), "d": _Fr(1, 100), "V": _Fr(13)}
    f = ML.fuerza_electrostatica_literal(_placas(), "d")
    oficial = lambda V, eps0, b, L, d: V ** 2 * eps0 * b * L / (2 * d ** 2)          # noqa: E731
    assert -f.evalua(v) == oficial(**v)                                               # oficial (f < 0: atrae, reduce d)


def test_ps3_1_b_fuerza_paralela_literal():
    v = {"eps0": _Fr(3), "b": _Fr(1, 5), "L": _Fr(2, 7), "d": _Fr(1, 100), "V": _Fr(13)}
    f = ML.fuerza_electrostatica_literal(_placas(), "b")
    oficial = lambda V, eps0, L, d, **_: V ** 2 * eps0 * L / (2 * d)                   # noqa: E731
    assert f.evalua(v) == oficial(**v)                                                # oficial (f > 0: aumenta el solape)


def test_ps3_1_a_fuerza_entre_placas_parcial():
    A, d, V, eps0 = 1e-4, 1e-3, 10.0, 8.854187812800001e-12
    r = calcular({"operacion": "energia_densitat_i_forca_condensador",
                  "entrada": {"area": A, "d0": d, "v0": V, "regimen": "conectat", "d_final": 0.0035}})
    esperado = V ** 2 * eps0 * A / (2 * d ** 2)             # oficial: f = V^2 eps0 b L / (2 d^2), con b L = A
    assert r.valores["fuerza_atraccion_N"] == pytest.approx(esperado, rel=1e-9)


def test_ps3_2_io_fuerza_y_potencia_parcial():
    B, d, v, R = 1e-4, 3340e3, 7200.0, 1.0                  # mu0 H = 1e-4 T; ancho de Io 3340 km; R = 1 ohm
    r = calcular({"operacion": "fem_moviment_vareta_rails_frenat", "entrada": {"B": B, "l": d, "v": v, "R": R, "m": 1.0}}).valores
    assert r["fem_V"] == pytest.approx(2.4e6, rel=5e-3)               # oficial: 2,4e6 V
    assert r["forca_frenat_N"] == pytest.approx(801.6e6, rel=5e-3)    # oficial: 801,6e6 N
    assert r["potencia_W"] == pytest.approx(5.76e12, rel=5e-3)        # oficial: 5,76e12 W


def _rango(B):
    v = math.sqrt(2 * 1e6 * E / ME)                          # no relativista
    r = calcular({"operacion": "moviment_carrega_camp_magnetic",
                  "entrada": {"m": ME, "q": E, "B": B, "v": v, "theta_deg": 90.0},
                  "convenciones": {"velocidades": "clasicas"}}).valores      # la solución oficial hace la cuenta clásica, aunque v > c
    return 2 * r["radi_orbita_m"]


def test_ps3_3_alcance_con_mu0_h_parcial():
    assert _rango(MU0 * 1e-5) == pytest.approx(5.38e8, rel=1e-2)    # oficial: 5,38e8 m (usa mu0 H = 1,26e-6 * 1e-5)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="DISCREPANCIA: el PDF dice B = 1e-5 T pero calcula con mu0 H = 1,26e-11 T; con B = 1e-5 T el motor da 674 m")
def test_ps3_3_alcance_con_b_literal_del_enunciado_parcial():
    assert _rango(1e-5) == pytest.approx(5.38e8, rel=1e-2)


# PS3.4 (2026-11-30): toro de hierro (mu, longitud D, area A) con un entrehierro d y N espiras con corriente i. El enunciado
# dice que «el entrehierro almacena casi toda la energia»: se transcribe como el limite mu -> infinito del tramo de hierro.
# (e): d pasa a 2d en tau segundos con i constante: d(t) = d (1 + t/tau). Las respuestas impresas son literales: se comparan
# evaluandolas en valores racionales (la prueba no resuelve nada).
from fractions import Fraction as _Fr  # noqa: E402

from academic_core.domain.circuits.circuits import magnetico_literal as ML  # noqa: E402

_V = {"N": _Fr(7), "A": _Fr(3, 100), "mu0": _Fr(5, 4), "mu": _Fr(900), "d": _Fr(1, 50), "D": _Fr(2), "i": _Fr(3),
      "tau": _Fr(1, 5), "t": _Fr(1, 13)}


def _toro(con_gap=True):
    tramos = [("D", "A", "mu")] + ([("d", "A", "mu0")] if con_gap else [])
    return ML.inductancia_literal(tramos, "N", limites={"mu": "inf"} if con_gap else None)


def test_ps3_4_a_inductancia():
    v = _V
    assert _toro().evalua(v) == v["mu0"] * v["N"] ** 2 * v["A"] / v["d"]                       # oficial: L = mu0 N^2 A/d


def test_ps3_4_b_fuerza_que_cierra_el_entrehierro():
    v = _V
    f = ML.fuerza_literal(_toro(), "d")
    assert -f.evalua(v) == v["mu0"] * v["N"] ** 2 * v["A"] * v["i"] ** 2 / (2 * v["d"] ** 2)   # oficial (f < 0: cierra)


def test_ps3_4_c_sin_entrehierro():
    v = _V
    assert _toro(con_gap=False).evalua(v) == v["mu"] * v["N"] ** 2 * v["A"] / v["D"]          # oficial: L = mu N^2 A/D


def test_ps3_4_e_tension_al_abrir_el_entrehierro():
    v = _V
    tension = ML.tension_literal(_toro(), "d", ML.razon("d*tau + d*t", "tau"))
    oficial = lambda i, mu0, N, A, d, tau, t, **_: -i * mu0 * N ** 2 * A / (d * tau * (1 + t / tau) ** 2)  # noqa: E731
    assert tension.evalua(v) == oficial(**v)                                                    # oficial: ec. (8)


def test_catalogo_cuenta_honestamente():
    par = [k for k, x in CATALOGO.items() if x[1].startswith("PARCIAL")]
    ns = [k for k, x in CATALOGO.items() if x[1].startswith("NO SOPORTADO")]
    ok = [k for k, x in CATALOGO.items() if x[1].startswith("motor")]
    assert (len(ok), len(par), len(ns)) == (3, 3, 3) and len(CATALOGO) == 9
