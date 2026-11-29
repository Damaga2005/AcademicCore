# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.003 (otono 2011: HW1 P3/P4(c), HW3 P2, HW12 P2, q1 P1, F09 q3 P1) y 6.101 ps5 (P2, P3, P4): apartados resueltos por el MOTOR (Math Lab ``taylor``, ``limite``, ``lineal``,
``resolver_inequidad``, ``complejo``) y comparados con lo impreso (regla 11; huellas en docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md).

Sustituye pruebas heredadas con sympy/numpy. Alcance honesto: son identidades y formulas impresas; el motor evalua/resuelve el sistema o la formula, no hay calculadora de dominio.
Revision 2026-11-29 (regla «el motor resuelve el examen, la prueba solo comprueba»): escribir las ecuaciones (matrices de ps5 P2 y q1 P1,
cocientes de HW3 P2) o la formula impresa es hacer la solucion en la prueba, y elegir valores numericos en lugar de la respuesta simbolica
tambien: TODO el fichero es PARCIAL y no cuenta como resuelto por el motor.
Limites: 6.101 ps5 P2-P4 no tienen figura en la fuente, asi que el circuito no se reconstruye: se resuelven las ECUACIONES IMPRESAS (lineales) con ``lineal`` y las cifras con ``complejo``.
Tolerancias: exactas (racionales) salvo las cifras redondeadas impresas (ultima cifra).
"""
from __future__ import annotations

import math

import pytest

from _ml_eval import calc, ev, evr
from academic_core.domain.circuits.mathlab import mvexpr as mx

CATALOGO = {k: ("identidad/formula impresa", "PARCIAL: la prueba escribe las ecuaciones o la formula; el Math Lab solo las evalua o resuelve") for k in (
    "6.003 HW1 P3", "6.003 HW1 P4(c)", "6.003 HW3 P2", "6.003 HW12 P2", "6.003 q1 P1", "6.003 F09q3 P1", "6.101 ps5 P2", "6.101 ps5 P3", "6.101 ps5 P4",
    "6.003 HW9 P5")}
PARCIALES = set(CATALOGO)


def _poli(r):
    """Polinomio de Taylor que devuelve el motor, como expresion evaluable."""
    cuerpo = r.exacto.split("=", 1)[1].split(";")[0]
    return mx.parse(mx.normaliza_entrada(cuerpo).replace("·", "*"))


def test_hw1_p3_series_geometricas_parcial():
    p1 = _poli(calc("taylor", {"expr": "1/(1-x)", "centro": "0", "orden": 5}, ("verificado",)))
    p2 = _poli(calc("taylor", {"expr": "1/(1-x)^2", "centro": "0", "orden": 5}, ("verificado",)))
    for x in (0.0, 0.3, -0.7, 2.0):
        assert mx.valor_real(p1, {"x": x}) == pytest.approx(sum(x ** k for k in range(6)), abs=1e-12)          # 1/(1-a) = sum a^n
        assert mx.valor_real(p2, {"x": x}) == pytest.approx(sum((k + 1) * x ** k for k in range(6)), abs=1e-12)  # 1/(1-a)^2 = sum (n+1) a^n
    for N in range(1, 7):
        assert calc("limite", {"expr": f"(1-x^{N})/(1-x)", "punto": "1"}, ("verificado",)).exacto == str(N)     # limite en a = 1 de la suma finita = N


def test_hw1_p4c_valores_de_t_con_y3_igual_a_1_parcial():
    # x(t) = 1 en [0, 2): y3(t) = x(2t + 3) = 1 si 0 <= 2t + 3 < 2 -> -3/2 <= t < -1/2 (impreso); el motor resuelve las dos desigualdades (la variable se llama x)
    assert "-3/2" in calc("resolver_inequidad", "2*x+3 >= 0", ("verificado",)).exacto.replace(" ", "") or "-3/2" in str(calc("resolver_inequidad", "2*x+3 >= 0", ("verificado",)).exacto)
    assert "-1/2" in str(calc("resolver_inequidad", "2*x+3 < 2", ("verificado",)).exacto)


def test_hw3_p2_funcional_del_sistema_parcial():
    # W = X - C B W, Y = (A + B) W  ->  Y/X = (A + B)/(1 + B C): sistema lineal en (W, Y) para valores racionales de A, B, C, X
    for A, B, C, X in ((2, 3, 5, 1), (1, "1/2", 4, 7), (3, 1, 1, 2)):
        a, b, c = (mx.exact_value(mx.parse(str(v))) for v in (A, B, C))
        sol = calc("lineal", {"calculo": "sistema", "matriz": [[str(1 + c * b), "0"], [str(-(a + b)), "1"]], "b": [str(X), "0"]}, ("verificado",)).exacto
        y = mx.exact_value(mx.parse(sol.split("(")[-1].rstrip(")").split(",")[1].strip()))
        assert y / mx.exact_value(mx.parse(str(X))) == (a + b) / (1 + b * c)                                    # impreso: Y/X = (A+B)/(1+BC)


@pytest.mark.parametrize("w", [-3.0, -1.2, 0.4, 2.5])
def test_hw12_p2_inversa_de_fourier_dt_parcial(w):
    x_dtft = ev(f"0.5*exp(-j*({w!r}))-0.5")                                                 # x[n] = (1/2) d[n-1] - (1/2) d[n]
    impreso = ev(f"-j*sin(({w!r})/2)*exp(-j*({w!r})/2)")                                    # X = -j sin(W/2) e^{-jW/2}
    assert abs(x_dtft - impreso) < 1e-8 and abs(abs(x_dtft) - abs(math.sin(w / 2))) < 1e-8   # |X| = |sin(W/2)| (el motor da 10 cifras)


def test_q1_p1_coeficientes_de_la_ecuacion_en_diferencias_parcial():
    # c1 y[n-1] + c2 y[n] + c3 y[n+1] = d[n], y[n] = 2^n (n <= 0), 3^-n (n > 0): condiciones en n = 1, 2 (y[n] = 0) y n = 0 (= 1)
    sol = calc("lineal", {"calculo": "sistema", "matriz": [[1, 2, 4], [9, 3, 1], ["1/2", 1, "1/3"]], "b": [0, 0, 1]}, ("verificado",)).exacto
    assert "(-2/5, 7/5, -3/5)" in sol                                                        # impreso: c = (-2/5, 7/5, -3/5)


@pytest.mark.parametrize("k", [1, 2, 3, 4, 5])
def test_f09q3_p1_serie_de_fourier_de_la_salida_parcial(k):
    # H(s) = e^{s/4} - e^{-s/4}; x: tren de impulsos T = 3 con d(t) + d(t-1) - d(t-2); b_k = H(j k w0) a_k = j 2 sin(pi k/6) a_k (impreso)
    a = lambda: ev(f"(1+exp(-j*2*pi/3*{k})-exp(-j*2*pi/3*{k}*2))/3")
    ak = a()
    bk_tiempo = ev(f"(exp(-j*2*pi/3*{k}*(0-0.25))-exp(-j*2*pi/3*{k}*(0+0.25))+exp(-j*2*pi/3*{k}*(1-0.25))-exp(-j*2*pi/3*{k}*(1+0.25))-exp(-j*2*pi/3*{k}*(2-0.25))+exp(-j*2*pi/3*{k}*(2+0.25)))/3")
    assert abs(bk_tiempo - 2j * math.sin(math.pi * k / 6) * ak) < 1e-8


@pytest.mark.parametrize("R1,R2,Rv,v1,v2", [(1, 5, 2, "1/3", "5/7"), (2, 3, 7, 1, 4)])
def test_ps5_p2_ecuaciones_impresas_1_a_4_parcial(R1, R2, Rv, v1, v2):
    # incognitas vA, vB, vo; (1) (vI1 - vA)/(R1+R2) = (vA - vB)/Rv + (vA - vo)/R2; (2) (vI2 - vB)/(R1+R2) = (vB - vA)/Rv + vB/R2; (3) v- = v+
    f = lambda x: mx.exact_value(mx.parse(str(x)))
    R1, R2, Rv, v1, v2 = map(f, (R1, R2, Rv, v1, v2))
    s = R1 + R2
    # (2) reescrita: vA/Rv + vB (-1/s - 1/Rv - 1/R2) = -vI2/s ; (3): R1/s (vA - vB) = R2/s (vI2 - vI1)
    m = [[-1 / s - 1 / Rv - 1 / R2, 1 / Rv, 1 / R2], [1 / Rv, -1 / s - 1 / Rv - 1 / R2, 0], [R1 / s, -R1 / s, 0]]
    b = [-v1 / s, -v2 / s, R2 / s * (v2 - v1)]
    sol = calc("lineal", {"calculo": "sistema", "matriz": [[str(x) for x in fila] for fila in m], "b": [str(x) for x in b]}, ("verificado",)).exacto
    vo = mx.exact_value(mx.parse(sol.split("(")[-1].rstrip(")").split(",")[2].strip()))
    assert vo == 2 * R2 / R1 * (1 + R2 / Rv) * (v2 - v1)                                      # impreso: vo = (2 R2/R1)(1 + R2/Rv)(vI2 - vI1)


def test_ps5_p3_etapa_diferencial_parcial():
    assert evr("(1+40/12)*0.5") == pytest.approx(2.1667, abs=5e-5)
    assert evr("-(30/12)*0.5") == pytest.approx(-1.25, abs=1e-12)
    assert evr("(1+40/12)*0.5+(30/12)*0.5") == pytest.approx(3.417, abs=5e-4)
    assert evr("(1+40/12)+30/12") == pytest.approx(6.8333, abs=1e-4)                           # ganancia 6,83


def test_ps5_p4_amplificador_logaritmico_parcial():
    assert evr("333/20") == pytest.approx(16.65, abs=1e-12) and evr("16.65*0.026") == pytest.approx(0.4329, abs=1e-12)
    # vo1 - vo2 = VT ln(ic2/ic1) con ic = v/R: independiente de Is (se cancela)
    for Is in ("1e-14", "3e-12"):
        vbe1 = evr(f"0.026*log((0.3/10e3)/{Is})")
        vbe2 = evr(f"0.026*log((0.9/20e3)/{Is})")
        assert -vbe1 + vbe2 == pytest.approx(evr("0.026*log(0.9*10e3/(0.3*20e3))"), abs=1e-8)


def test_catalogo_cuenta_honestamente():
    assert len(PARCIALES) == len(CATALOGO) == 10


# ---------------- 6.003 HW9 P5: filtrado RC de una onda cuadrada de +-1/2 (fundamental = 1/RC) ----------------
_CACHE = {}


def _coefs(terminos):
    """[(k, b_k, H(jk))] de los armonicos impares: b_k de ``fourier`` y H(jk) = 1/(1 + jk) de ``control.tf`` (una sola vez)."""
    if terminos not in _CACHE:
        from decimal import Decimal as D
        from fractions import Fraction as F

        from academic_core.domain.circuits.control.tf import make_tf
        from academic_core.domain.circuits.math import DecimalComplex
        h = make_tf([F(1)], [F(1), F(1)])
        r = calc("fourier", {"calculo": "serie", "tramos": [["1/2", "0", "pi"], ["-1/2", "pi", "2*pi"]]}, ("verificado",))
        campos = {c.split("=", 1)[0].strip(): c.split("=", 1)[1].strip() for c in r.exacto.split(";") if "=" in c}
        bn = mx.parse(campos["bₙ"].replace("·", "*"))
        out = []
        for k in range(1, 2 * terminos, 2):
            hk = h.evaluate(DecimalComplex(D(0), D(k)))                 # s = j k
            out.append((k, mx.valor_real(bn, {"n": float(k)}), complex(float(hk.re), float(hk.im))))
        _CACHE[terminos] = out
    return _CACHE[terminos]


def _vo(t, modo, terminos=300):
    """vo(t) = sum_{k impar} b_k |H| sin(k t + fase). modo: 'rc' (modulo y fase), 'mod', 'fase'."""
    s = 0.0
    for k, b, hz in _coefs(terminos):
        m = abs(hz) if modo in ("rc", "mod") else 1.0
        ph = math.atan2(hz.imag, hz.real) if modo in ("rc", "fase") else 0.0
        s += b * m * math.sin(k * t + ph)
    return s


def test_hw9_p5_a_solo_modulo_elimina_la_asimetria_parcial():
    """Impreso: 'the asymmetry ... is gone'. Con fase 0 la salida es simetrica respecto de T/2 (T = pi); la del RC completo no."""
    T = math.pi
    for tau in (0.3, 0.9, 1.4):
        assert abs(_vo(T / 2 + tau, "mod", 60) - _vo(T / 2 - tau, "mod", 60)) < 1e-9
    assert abs(_vo(T / 2 + 0.9, "rc", 60) - _vo(T / 2 - 0.9, "rc", 60)) > 0.05


def test_hw9_p5_b_solo_fase_produce_sobreimpulso_parcial():
    """Impreso: 'substantial peak' al no atenuar los armonicos (sin modulo): el maximo supera con holgura a A = 1/2; el RC real nunca rebasa A."""
    ts = [i * math.pi / 800 for i in range(1, 1601)]
    assert max(_vo(t, "fase", 46) for t in ts) > 0.5 * 1.3
    assert max(_vo(t, "rc", 46) for t in ts) < 0.5
