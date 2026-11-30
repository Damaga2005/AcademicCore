# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.622 (primavera 2023): PS0.1(c), PS3.1(e), PS3.2(b)(c), PS6.4, A3, A8 y A10 (analitica) resueltos por el MOTOR (``magneticos.calc_inductor``, Math Lab ``lineal``, ``edo``,
``extremos_absolutos``, ``complejo``) y comparados con lo impreso en las soluciones (regla 11; huellas en docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md).

Revision 2026-11-29 (regla «el motor resuelve el examen, la prueba solo comprueba»): TODO el fichero es PARCIAL (formulas, sistemas
y EDO de la solucion escritas en la prueba); PS3.2(b) (N y Bpk) la resuelve el motor en ``..._mathlab2_motor.py``.
Alcance honesto: PS0.1(c), PS3.1(e), PS3.2(c) y PS6.4 son formulas impresas evaluadas por el Math Lab (sin calculadora de dominio); A3 (sistema lineal de reluctancia nula), A8 (modelo
promediado) y A10 (pico del filtro) las resuelve el motor como sistema lineal / EDO / extremos. A8 se contrasta con la integracion exacta de la conmutacion (oraculo independiente en
python: rotaciones de 2x2 por fase). A7 (PWM trifasico seno-triangulo) NO tiene entrada y sigue con su prueba heredada. Tolerancias: ultima cifra impresa.
"""
from __future__ import annotations

import math

import pytest

from _ml_eval import calc, ev, evr
from academic_core.domain.circuits.circuits import magneticos as MG
from academic_core.domain.circuits.mathlab import mvexpr as mx

CATALOGO = {k: ("formula/sistema impreso", "PARCIAL: la prueba escribe la formula, el sistema o la EDO de la solucion") for k in (
    "PS0.1(c) escalado", "PS3.1(e) entrehierro", "PS3.2(c) diseno del inductor", "PS6.4 energia minima", "A3 tres devanados", "A8 modelo promediado", "A10 pico del filtro", "A7 PWM trifasico")}


def test_ps0_1_c_escalado_lineal_de_la_corriente_con_vx_parcial():
    for vx in (900.0, 450.0, 123.0):
        assert evr(f"{vx!r}/((1/sqrt(11e-6*180e-6))*11e-6)") == pytest.approx(evr(f"{vx!r}*sqrt(180e-6/11e-6)"), rel=1e-8)
    assert evr("450*sqrt(180e-6/11e-6)") == pytest.approx(1820, abs=3)                       # impreso: 1820 A con 450 V


@pytest.mark.parametrize("f,impreso", [(50.0, 0.80), (60.0, 0.66)])
def test_ps6_4_energia_minima_del_microinversor_parcial(f, impreso):
    assert evr(f"250/(2*pi*{f!r})") == pytest.approx(impreso, abs=0.006)                     # P = 250 W, fp = 1: Ec,pp = P/(2 pi f)


def test_ps3_1_e_entrehierro_inductancia_corriente_de_saturacion_y_energia_parcial():
    rgap = evr("250e-6/(4*pi*1e-7*100.3e-6)")
    assert rgap == pytest.approx(19.83e5, rel=5e-3)                                           # impreso: 19,83e5
    ln = evr("100/(250e-6/(4*pi*1e-7*100.3e-6)+1/2.8e-6)")
    assert ln == pytest.approx(42.8e-6, rel=5e-3)                                             # impreso: L = 42,8 uH
    assert evr("12.4/10") == pytest.approx(1.24)                                              # (N I)max = 12,4 A.turn sin entrehierro
    is_gap = evr("100.3e-6*(12.4*2.8e-6/100.3e-6)*(250e-6/(4*pi*1e-7*100.3e-6)+1/2.8e-6)/10")
    assert is_gap == pytest.approx(8.18, abs=0.1)                                             # impreso: IS = 8,18 A
    e_g, e_u = evr(f"0.5*{ln!r}*8.18^2"), evr("0.5*10*10*2.8e-6*1.24^2")
    assert e_g == pytest.approx(1.43e-3, abs=0.03e-3) and e_u == pytest.approx(0.22e-3, abs=0.01e-3) and e_g / e_u == pytest.approx(6.6, abs=0.2)


def test_ps3_2_b_c_diseno_del_inductor_parcial():
    assert evr("3e-6*(5.333333/2)/(2*86.6e-6)") == pytest.approx(46.2e-3, abs=5e-4)          # Bac,pk impreso 46,2 mT
    assert evr("11/(pi*2.31e-3^2/4*1e4)") == pytest.approx(263, abs=3)                       # J = 263 A/cm2
    assert evr("2*2.31^2*pi/4/50.6") == pytest.approx(0.17, abs=5e-3)                        # 17 % de la ventana
    rw = evr("104e-6*5.04")
    assert rw == pytest.approx(0.524e-3, abs=1e-6)
    assert evr(f"((100/12)^2+5.333333^2/12)*{rw!r}") == pytest.approx(37.6e-3, abs=0.2e-3)   # Pwire = 37,6 mW
    assert evr("110e-6/86.6e-6") == pytest.approx(1.27, abs=5e-3) and evr("110e-6/121e-6") == pytest.approx(0.909, abs=1e-3)   # N minimo por nucleo


@pytest.mark.parametrize("n1,n2,n3,R,v1,v2", [(10, 20, 5, 2, 7, 3), (3, 4, 6, 5, 1, 9)])
def test_a3_transformador_de_tres_devanados_con_nucleo_de_reluctancia_nula_parcial(n1, n2, n3, R, v1, v2):
    # incognitas psi1, psi2, psi3 (= j w phi_k), U, i1, i2, i3; v_k = N_k psi_k; N_k i_k = U (Rl = 0); psi1 + psi2 + psi3 = 0; v3 = -R i3
    m = [["1", "0", "0", "0", "0", "0", "0"], ["0", "1", "0", "0", "0", "0", "0"], ["1", "1", "1", "0", "0", "0", "0"],
         ["0", "0", "0", "-1", str(n1), "0", "0"], ["0", "0", "0", "-1", "0", str(n2), "0"], ["0", "0", "0", "-1", "0", "0", str(n3)],
         ["0", "0", str(n3), "0", "0", "0", str(R)]]
    b = [f"{v1}/{n1}", f"{v2}/{n2}", "0", "0", "0", "0", "0"]
    sol = calc("lineal", {"calculo": "sistema", "matriz": m, "b": b}, ("verificado",)).exacto
    x = [mx.exact_value(mx.parse(t.strip())) for t in sol.split("x = (")[1].split(")")[0].split(",")]
    i3 = x[6]
    assert abs(i3) == abs(mx.exact_value(mx.parse(f"{n3}/{R}*({v1}/{n1}+{v2}/{n2})")))      # impreso: I3 = (N3/R)(V1/N1 + V2/N2) (el signo depende de la figura)


@pytest.mark.parametrize("d", ["3/5", "3/4", "9/10"])
def test_a8_modelo_promediado_del_convertidor_parcial(d):
    # promediado: L di/dt = (2D-1) vC, C dvC/dt = (1-2D) iL; el motor da e^(At); vC(t) = V0 cos(w t), w = |2D-1|/sqrt(LC) (impreso). L = 1 mH, C = 1 uF
    dd = mx.exact_value(mx.parse(d))
    A = [[0, str((2 * dd - 1) / mx.exact_value(mx.parse("1/1000")))], [str((1 - 2 * dd) / mx.exact_value(mx.parse("1/1000000"))), 0]]
    r = calc("edo", {"calculo": "sistema", "A": [[str(x) for x in fila] for fila in A]}, ("verificado",))
    expo = r.exacto.split("e^(At) = [")[1].split("]")[0]
    filas = [f.split(",") for f in expo.split(";")]
    e11 = mx.parse(filas[1][1].strip().replace("·", "*"))
    w = abs(float(2 * dd - 1)) / math.sqrt(1e-3 * 1e-6)
    for t in (1e-5, 5e-5, 2e-4):
        assert mx.valor_real(e11, {"t": t}) == pytest.approx(math.cos(w * t), abs=1e-9)       # vC(t)/V0 con iL(0) = 0
    # oraculo independiente: integracion exacta de la conmutacion (rotaciones por fase) con T << 2 pi sqrt(LC)
    L, C, V0 = 1e-3, 1e-6, 100.0
    w0 = 1 / math.sqrt(L * C)
    T = 2 * math.pi / w0 / 2000
    z = math.sqrt(L / C)
    x = (0.0, V0)
    tt = 0.0
    dflt = float(dd)
    while tt < 5e-5:
        for dt, signo in ((dflt * T, 1), ((1 - dflt) * T, -1)):
            i, v = x
            c, s = math.cos(w0 * dt), math.sin(w0 * dt)
            x = (i * c + signo * v / z * s, v * c - signo * i * z * s)
        tt += T
    assert abs(x[1] - V0 * math.cos(w * tt)) < 0.03 * V0                                     # el promediado sigue a la conmutacion exacta


def test_a10_pico_del_filtro_y_umbral_de_q_parcial():
    for q0, esperado in ((0.5, 1.0), (1.0, 2.0), (2.0, 5.0)):
        assert evr(f"1+{q0}^2") == pytest.approx(1 + q0 ** 2)                                  # |Hi(j w0)|^2 = 1 + Q0^2
    def pico(q0):
        r = calc("extremos_absolutos", {"expr": f"(w^2+{q0}^2)/(({q0}-{q0}*w^2)^2+w^2)", "var": "w", "a": "0", "b": "10"}, ("verificado",))
        return float(ev(r.exacto.split("máximo absoluto ")[1].split(" en x")[0]).real) if "≈" in r.exacto else mx.valor_real(mx.parse(r.exacto.split("máximo absoluto ")[1].split(" en x")[0].replace("·", "*")), {})
    assert evr("sqrt(4/3)") == pytest.approx(2 / math.sqrt(3), rel=1e-9)
    assert pico(0.5) == pytest.approx(4 / 3, rel=1e-9)                                         # Q0 = 1/2: |H|max = 2/sqrt3 = 1,155 (1,25 dB), no 1
    assert pico(0.92) < 2.0 < pico(0.93)                                                       # |H|max < sqrt2 justo cuando Q0 < 0,92 (impreso)


def test_a7_inversor_trifasico_pwm_seno_triangulo_parcial():
    # una rama del inversor trifasico = medio puente con Vdc = 600 V, ma = 1: fundamental de rama a punto medio del bus = ma Vdc/2 = 300 V (impreso); mf = 400 (cualquier mf >= 9)
    from academic_core.domain.circuits.circuits import potencia_ac as PA
    r = PA.calc_spwm("medio_puente", "600 V", "1", "400")
    assert r.sello.veredicto == "verificado"
    assert float(r.valor["Vo1"]) == pytest.approx(300.0, abs=1.0)                              # impreso: 300 V de pico
    vrms = evr(f"{float(r.valor['Vo1'])!r}/sqrt(2)")
    assert vrms == pytest.approx(212.13, abs=0.01)                                             # impreso: 212 V
    assert evr(f"75e3/(3*0.9*{vrms!r})") == pytest.approx(131, abs=0.2)                        # impreso: I = P/(3 k Vrms) = 131 A


def test_catalogo_cuenta_honestamente():
    assert len(CATALOGO) == 8 and all(v[1].startswith("PARCIAL") for v in CATALOGO.values())
