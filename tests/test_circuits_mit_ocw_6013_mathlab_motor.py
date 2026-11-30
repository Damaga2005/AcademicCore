# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.013 (primavera 2009) pset03 P3.1(a)(b) y P3.4: fuerzas por derivacion de la energia, derivadas por el MOTOR (Math Lab ``derivar``) y comparadas con lo impreso (regla 11).

Fuente: ``sol_pset03`` (huella en docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md). Esperados: f_perp = V^2 eps b L/(2 d^2), f_par = V^2 eps L/(2 d) (P3.1); L = mu N^2 A/d,
f = mu N^2 A i^2/(2 d^2) y V(t) = -i mu N^2 A/(d tau (1 + t/tau)^2) (P3.4). El motor deriva la energia/capacidad; la sustitucion de Q = C V la hace el propio test
numericamente en varios puntos (tolerancia 1e-9 relativa). Limites: lo que no es una derivada (P3.1(c), P3.2, P3.3 y P3.4(c)) no esta aqui; ver CATALOGO.
"""
from __future__ import annotations

import math

import pytest

import academic_core.domain.circuits.mathlab as ML
from academic_core.domain.circuits.mathlab import mvexpr as mx

CATALOGO = {
    "PS3.1(a) f_perp": ("V^2 eps b L/(2 d^2)", "PARCIAL: la prueba escribe w(Q, d) y elige valores en lugar de la respuesta simbolica"),
    "PS3.1(b) f_par": ("V^2 eps L/(2 d)", "PARCIAL: la prueba escribe w(Q, b) y elige valores"),
    "PS3.4 fuerza a flujo fijo": ("mu N^2 A i^2/(2 d^2)", "PARCIAL: la prueba escribe w(lambda, d) y elige valores"),
    "PS3.4 tension con entrehierro creciente": ("-i mu N^2 A/(d tau (1+t/tau)^2)", "PARCIAL: la prueba escribe el flujo y elige valores"),
    "PS3.1(c), PS3.2, PS3.3, PS3.4(c), PS4.3(a)(c), Quiz1 P4": ("aritmetica de datos", "NO SOPORTADO: sin calculadora con esas constantes (PS3.3 ya esta en pset03_motor)"),
    "Quiz2 P2/P3": ("alpha = -pi/10; TM, omega = 2,4e8", "EN OTRO FICHERO: test_circuits_mit_ocw_6013_quizzes_motor.py (motor, 2026-11-30)"),
}


def _d(expr, var, exige_sello=True):
    r = ML.calcular(ML.Peticion("derivar", {"expr": expr, "var": var}))
    if exige_sello:
        assert r.sello.verdict == "verificado"
    return mx.parse(r.exacto.replace("·", "*").replace("²", "^2"))


@pytest.mark.parametrize("V,eps,b,L,d", [(10.0, 8.85e-12, 0.02, 0.05, 1e-3), (3.0, 2.0, 0.5, 1.5, 0.2)])
def test_ps3_1_ab_fuerzas_del_condensador_parcial(V, eps, b, L, d):
    # w = Q^2 d/(2 eps b L) (a Q fijo): f_perp = dw/dd, f_par = -dw/db; despues Q = eps b L V/d
    q = eps * b * L * V / d
    f_perp = mx.valor_real(_d("Q^2*d/(2*E*b*L)", "d"), {"Q": q, "E": eps, "b": b, "L": L})
    f_par = -mx.valor_real(_d("Q^2*d/(2*E*b*L)", "b", exige_sello=True), {"Q": q, "E": eps, "d": d, "b": b, "L": L})
    assert f_perp == pytest.approx(V ** 2 * eps * b * L / (2 * d ** 2), rel=1e-9)
    assert f_par == pytest.approx(V ** 2 * eps * L / (2 * d), rel=1e-9)


def test_regresion_el_sello_de_derivar_respecto_de_b_es_verificado():
    """HALLAZGO ARREGLADO: la diferencia finita de paso fijo daba 'discrepa' (2,4e-5) cerca de b ~ 0; ahora el paso es proporcional a |x|."""
    r = ML.calcular(ML.Peticion("derivar", {"expr": "Q^2*d/(2*E*b*L)", "var": "b"}))
    assert r.sello.verdict == "verificado"


@pytest.mark.parametrize("mu,N,A,d,i", [(4e-7 * math.pi, 100.0, 1e-4, 1e-3, 2.0), (2.0, 3.0, 5.0, 0.7, 1.5)])
def test_ps3_4_fuerza_a_flujo_fijo_parcial(mu, N, A, d, i):
    # w = lambda^2/(2 L(d)), L(d) = mu N^2 A/d: f = dw/dd con lambda = L i
    Lg = mu * N ** 2 * A / d
    f = mx.valor_real(_d("K^2*d/(2*M*N^2*A)", "d"), {"K": Lg * i, "M": mu, "N": N, "A": A})
    assert f == pytest.approx(mu * N ** 2 * A * i ** 2 / (2 * d ** 2), rel=1e-9)


@pytest.mark.parametrize("t", [0.0, 0.3, 1.0, 4.0])
def test_ps3_4_tension_con_entrehierro_creciente_parcial(t):
    mu, N, A, d, i, tau = 2.0, 3.0, 5.0, 0.7, 1.5, 0.9
    v = _d("M*N^2*A*J/(d*(1+t/T))", "t")
    assert mx.valor_real(v, {"M": mu, "N": N, "A": A, "d": d, "J": i, "T": tau, "t": t}) == pytest.approx(
        -i * mu * N ** 2 * A / (d * tau * (1 + t / tau) ** 2), rel=1e-9)


def test_catalogo_cuenta_honestamente():
    par = [k for k, v in CATALOGO.items() if v[1].startswith("PARCIAL")]
    ns = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    assert (len(par), len(ns)) == (4, 1)
