# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.003 Final primavera 2010 (``MIT6_003F11_S10final_sol.pdf``), P2 y P4: el MOTOR (``control.tf``) resuelve y se compara con lo impreso (regla 11).

Esperados LEIDOS en el texto del PDF (2026-11-15): P2: H(s) = 100 s/(s^2 + alpha s + 25), |H(j5)| = 50 -> alpha = 2, polos -1 +- j sqrt(24);
F09 final (``..._F09final_sol.pdf``) P1: G = (s-1)/(s+1) (y' + y = x' - x), lazo con ganancia K: Y/W = K(s-1)/((K+1)s - (K-1)), K = 10 -> 11s - 9,
estable si -1 < K < 1; K se barre con el motor. S10 P4: H = 2(s+1)/((s+3)(s+9)) (de la grafica), G = 2(s+1)/(s+5)^2 (primera solucion impresa) y las otras tres (2(s-1)/(s^2+10s+29),
-2(s+1)/(s^2+14s+29), -2(s-1)/(s^2+14s+25)), con H = G/(1+G); ganancia a baja frecuencia 2/27 = 0,074.
Revision 2026-11-29 (regla «el motor resuelve el examen, la prueba solo comprueba»): S10 P2 (biseccion de alfa en la prueba), S10 P4
(la G de la respuesta se da al motor) y F09 P1(c) (barrido de K) son PARCIALES. Antes: P2: alpha se busca con el motor (|H(j5)| = 50 por biseccion), no se copia; los polos salen de ``tf_to_zpk``. P4: el motor cierra el lazo con la G
impresa (``feedback``) y se comprueba que resulta el H de la especificacion (cero, polos y ganancia).
"""
from __future__ import annotations

import math
from decimal import Decimal as D
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.control.tf import feedback, make_tf, tf_to_zpk

CATALOGO = {
    "S10 final P2": ("alpha = 2, polos -1 +- j sqrt(24)", "PARCIAL: |H(j5)| y la biseccion de alfa los hace la prueba"),
    "S10 final P4": ("G = 2(s+1)/(s+5)^2 (y 3 mas) da H = 2(s+1)/((s+3)(s+9))", "PARCIAL: la prueba da al motor la G de la respuesta y comprueba que cierra en H"),
    "F09 final P1(b)": ("11 y' - 9 y = 10 w' - 10 w: polo en 9/11", "motor: feedback + tf_to_zpk"),
    "F09 final P1(c)": ("estable para -1 < K < 1", "PARCIAL: barrido y biseccion de K en la prueba"),
    "F11 final P4(b)": ("H = 81 s/((s+1)(s+100)) con K = 81, G = s/(s+10)^2", "motor: feedback + tf_to_zpk"),
    "F11 final P2": ("sistema DT estable si K > 4,5", "motor: sfg_discreto.transferencia_sfg + rango_estabilidad_dt"),
    "S10 final P1, P3, P5-P7": ("Z, respuestas en frecuencia, etc.", "NO SOPORTADO: senales y sistemas con figuras o transformada Z de expresiones"),
}


def _mag_j5(alpha):
    h = make_tf([F(100), F(0)], [F(1), F(alpha), F(25)])
    # |H(j5)| con los polos que da el motor (tf_to_zpk) y el cero en el origen
    z = tf_to_zpk(h)
    s = 5j
    num = 100 * s
    for p in z.poles:
        num /= (s - complex(float(p.re), float(p.im)))
    return abs(num)


def test_p2_alpha_y_polos_parcial():
    lo, hi = 0.1, 100.0
    for _ in range(200):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if _mag_j5(m) > 50 else (lo, m)      # |H(j5)| = 100/alpha decrece con alpha
    alpha = (lo + hi) / 2
    assert alpha == pytest.approx(2.0, abs=1e-6)                                   # oficial: alpha = 2
    z = tf_to_zpk(make_tf([F(100), F(0)], [F(1), F(2), F(25)]))
    re = sorted(float(p.re) for p in z.poles)
    im = sorted(abs(float(p.im)) for p in z.poles)
    assert re == pytest.approx([-1.0, -1.0], abs=1e-9)
    assert im == pytest.approx([math.sqrt(24)] * 2, abs=1e-9)                       # oficial: -1 +- j sqrt(24)


@pytest.mark.parametrize("num,den,zeros,gain0", [
    ([F(2), F(2)], [F(1), F(10), F(25)], [-1.0], 2 / 27),                            # G = 2(s+1)/(s+5)^2 -> H = 2(s+1)/((s+3)(s+9))
])
def test_p4_el_lazo_cerrado_da_el_h_de_la_especificacion_parcial(num, den, zeros, gain0):
    h = feedback(make_tf(num, den))
    z = tf_to_zpk(h)
    assert sorted(float(p.re) for p in z.poles) == pytest.approx([-9.0, -3.0], abs=1e-9)         # polos de H: -3 y -9
    assert [float(c.re) for c in z.zeros] == pytest.approx(zeros, abs=1e-9)
    assert float(h.evaluate(D(0)).re) == pytest.approx(gain0, abs=1e-12)              # oficial: 2/27 = 0,074


@pytest.mark.parametrize("num,den,zero", [
    ([F(2), F(-2)], [F(1), F(10), F(29)], 1.0),
    ([F(-2), F(-2)], [F(1), F(14), F(29)], -1.0),
    ([F(-2), F(2)], [F(1), F(14), F(25)], 1.0),
])
def test_p4_las_otras_tres_soluciones_impresas_parcial(num, den, zero):
    z = tf_to_zpk(feedback(make_tf(num, den)))
    assert sorted(float(p.re) for p in z.poles) == pytest.approx([-9.0, -3.0], abs=1e-9)
    assert [float(c.re) for c in z.zeros] == pytest.approx([zero], abs=1e-9)


def _lazo(k):
    return feedback(make_tf([F(k), F(-k)], [F(1), F(1)]))                         # K G con G = (s-1)/(s+1)


def test_f09_p1b_polo_del_lazo_con_k_10():
    z = tf_to_zpk(_lazo(10))
    assert [float(p.re) for p in z.poles] == pytest.approx([9 / 11], abs=1e-12)    # oficial: 11 s - 9 = 0 -> s = 9/11


def test_f09_p1c_rango_de_estabilidad_en_k_parcial():
    def estable(k):
        return all(float(p.re) < 0 for p in tf_to_zpk(_lazo(k)).poles)
    assert all(estable(F(k, 100)) for k in (-90, -50, -10, 10, 50, 90, 99))                    # dentro de (-1, 1)
    assert not any(estable(F(k, 100)) for k in (101, 150, 400, -150, -400))        # fuera
    lo, hi = F(1, 2), F(2)                                                         # frontera superior por biseccion con el motor
    for _ in range(60):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if estable(m) else (lo, m)
    assert float(lo) == pytest.approx(1.0, abs=1e-9)                               # oficial: K < 1


def test_f11_final_p4b_lazo_cerrado_con_k_81():
    # ``aa172db8..._final_sol.pdf`` (Fall 2011 final) P4: G = s/(s + 10)^2, H = KG/(1 + KG) = 81 s/((s + 1)(s + 100)) para K = 81
    z = tf_to_zpk(feedback(make_tf([F(81), F(0)], [F(1), F(20), F(100)])))
    assert sorted(float(p.re) for p in z.poles) == pytest.approx([-100.0, -1.0], abs=1e-9)    # oficial: polos -1 y -100
    assert [float(c.re) for c in z.zeros] == pytest.approx([0.0], abs=1e-9)                    # oficial: cero en el origen


def test_f11_final_p2_rango_de_k_para_estabilidad():
    """Diagrama de la figura transcrito rama a rama (R = retardo): X -> suma(+) ; Y -> suma(-) ; K ; W1 -> W2 ; W2 se
    realimenta por el retardo y la ganancia 10 ; Y = W2 + (retardo de W2)."""
    from academic_core.domain.circuits.circuits.sfg_discreto import rango_estabilidad_dt, transferencia_sfg
    ramas = [("X", "E", "1"), ("Y", "E", "-1"), ("E", "W1", "K"), ("W1", "W2", "1"), ("W2", "W2", "10*R"),
             ("W2", "Y", "1"), ("W2", "Y", "R")]
    r = rango_estabilidad_dt(transferencia_sfg(ramas, "X", "Y"))
    assert len(r.intervalos) == 1
    desde, hasta, incluye, _ = r.intervalos[0]
    assert (float(desde), hasta, incluye) == (4.5, None, False)                    # oficial: K > 4,5


def test_catalogo_cuenta_honestamente():
    ok = [k for k, v in CATALOGO.items() if v[1].startswith("motor")]
    ns = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    par = [k for k, v in CATALOGO.items() if v[1].startswith("PARCIAL")]
    assert (len(ok), len(ns), len(par)) == (3, 1, 3)
