# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.622 (primavera 2023) PS3, PS5, PS6, PS7, PS9 y PS10: apartados resueltos por el MOTOR (``magneticos.calc_inductor`` y Math Lab ``integrar``/``resolver``/
``extremos_absolutos``/``fourier``/``igualdad``) y comparados con las cifras impresas en las soluciones (regla 11; huellas en docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md).

Sustituye pruebas heredadas con numpy/aritmetica propia. Esperados = lo impreso. Tolerancias: 1e-9 relativa en expresiones exactas; cifras impresas redondeadas, a media unidad de la
ultima cifra impresa. PS3.2: ``le`` = 40 mm y ``mur`` = 2000 NO son datos del ejercicio; no influyen en N ni en B (solo en el entrehierro, que aqui no se compara).
Revision 2026-11-29 (regla «el motor resuelve el examen, la prueba solo comprueba»): el Math Lab evalua o resuelve la formula/ecuacion
que escribe la prueba: PARCIAL; solo PS3.2(b) (calc_inductor con los datos del enunciado) cuenta como resuelto por el motor.
Limites: ver CATALOGO (lo que no esta aqui sigue sin motor).
"""
from __future__ import annotations

import math

import pytest

import academic_core.domain.circuits.mathlab as ML
from academic_core.domain.circuits.circuits import magneticos as MG
from academic_core.domain.circuits.mathlab import mvexpr as mx

CATALOGO = {
    "PS3.2(b) N, Bpk": ("N = 2 (minimo 1,27), Bpk = 0,19 T", "motor: magneticos.calc_inductor"),
    "PS5.3 corriente de pico y RSA": ("Ipk = 14,89 A; RSA = 5,64 (impreso 5,84 = 11,0 W)", "PARCIAL: mathlab resolver sobre la formula o la ecuacion que escribe la prueba"),
    "PS6.2 THD del PWM": ("THD = sqrt(4/(pi k) - 1)", "PARCIAL: mathlab integrar sobre la formula o la ecuacion que escribe la prueba"),
    "PS6.3 armonicos eliminados": ("corchete = 4 sin(n pi/2) sin(n pi/3) cos(n pi/10)", "PARCIAL: mathlab igualdad sobre la formula o la ecuacion que escribe la prueba"),
    "PS6.4 energia de desacoplo": ("integral = P/w", "PARCIAL: mathlab integrar sobre la formula o la ecuacion que escribe la prueba"),
    "PS7.1 factor de potencia": ("PF3 = 3/pi = 0,955; PF1 = 2 sqrt2/pi = 0,900", "PARCIAL: mathlab integrar sobre la formula o la ecuacion que escribe la prueba"),
    "PS7.4 tercer armonico": ("d1 <= 1 hasta m = 2/sqrt3; tension de linea sin 3.er armonico", "PARCIAL: mathlab extremos_absolutos/igualdad sobre la formula o la ecuacion que escribe la prueba"),
    "PS9.1 rampa de compensacion": ("Mc > 368 kA/s", "PARCIAL: mathlab resolver sobre la formula o la ecuacion que escribe la prueba"),
    "PS10.1 fundamental de la corriente": ("Ix1 = 6,36 A, maximo en D = 0,5", "PARCIAL: mathlab fourier/extremos_absolutos sobre la formula o la ecuacion que escribe la prueba"),
    "PS10.3(c) resonancia": ("w = 1/sqrt(Lc Cf); inductivo por encima", "PARCIAL: mathlab resolver sobre la formula o la ecuacion que escribe la prueba"),
    "PS3.1(e)": ("entrehierro por AL", "EN OTRO FICHERO: test_circuits_mit_ocw_6622_ps03_ps07_motor.py (motor: calc_nucleo)"),
    "PS3.2(c) cobre/ventana, PS6.4 aritmetica": ("perdidas, J, N minimo por nucleo", "NO SOPORTADO: sin entrada con estos datos"),
}


def _calc(op, entrada):
    r = ML.calcular(ML.Peticion(op, entrada))
    assert r.sello.verdict in ("verificado", "solo_numerico"), (r.exacto, r.sello)
    return r


def _int(expr, a, b):
    r = _calc("integrar", {"expr": expr, "var": "x", "a": a, "b": b})
    assert r.sello.verdict == "verificado"
    return float(r.aproximado.real) if r.aproximado is not None else mx.valor_real(r.exacto_expr, {})


def _raices(ecuacion):
    r = _calc("resolver", ecuacion)
    assert r.sello.verdict == "verificado"
    return sorted(mx.valor_real(mx.parse(t.replace("·", "*")), {}) for t in r.exacto)


def test_ps3_2_b_espiras_y_densidad_de_flujo():
    r = MG.calc_inductor("3 uH", "11 A", "86.6 mm2", "0.3", "40 mm", "2000", "1")
    assert r.sello.veredicto == "verificado"
    assert float(r.valor["N_ideal"]) == pytest.approx(1.27, abs=5e-3)                  # impreso: N minimo 1,27
    assert float(r.valor["N"]) == 2                                                    # impreso: N = 2
    assert float(r.valor["B_con_N"]) == pytest.approx(0.19, abs=5e-3)                  # impreso: Bpk = 0,19 T


def test_ps5_3_corriente_de_pico_y_discrepancia_de_rsa_parcial():
    assert _raices("x^2*1.8*0.25=100")[1] == pytest.approx(14.89, abs=0.03)             # Ipk^2 Ron Zjc = Tj - Tc (impreso 14,89 A)
    rsa = _raices("100/(x+3.25)=11.25")[0]
    assert rsa == pytest.approx(5.64, abs=5e-3)                                         # con el Pdiss impreso (11,25 W) sale 5,64
    assert abs(rsa - 5.84) > 0.1                                                        # el 5,84 impreso no sale (equivale a 11,0 W): discrepancia de la fuente
    assert _raices("x*(5.84+3.25)=100")[0] == pytest.approx(11.0, abs=0.01)


@pytest.mark.parametrize("k", [0.3, 0.6, 1.0])
def test_ps6_2_thd_del_pwm_parcial(k):
    # modelo promediado: v = sign(sin) con ciclo de trabajo d = k |sin x| -> <v^2> = <d>, fundamental = 2 <d sign(sin) sin>
    d2 = _int(f"{k}*abs(sin(x))", "0", "2*pi") / (2 * math.pi)
    fund = _int(f"{k}*sin(x)^2", "0", "2*pi") / math.pi                                  # 2 <d sign(sin) sin> = (1/pi) integral de k sin^2
    assert d2 == pytest.approx(2 * k / math.pi, rel=1e-9) and fund == pytest.approx(k, rel=1e-9)
    assert math.sqrt(d2 / (fund ** 2 / 2) - 1) == pytest.approx(math.sqrt(4 / (math.pi * k) - 1), rel=1e-9)   # impreso


def test_ps6_3_armonicos_eliminados_parcial():
    assert _calc("igualdad", {"a": "cos(n*pi/15)+cos(4*n*pi/15)-cos(11*n*pi/15)-cos(14*n*pi/15)",
                              "b": "4*sin(n*pi/2)*sin(n*pi/3)*cos(n*pi/10)"}).exacto is True      # factorizacion impresa
    corchete = mx.parse("cos(n*pi/15)+cos(4*n*pi/15)-cos(11*n*pi/15)-cos(14*n*pi/15)")
    val = lambda n: mx.valor_real(corchete, {"n": float(n)})
    assert all(abs(val(n)) < 1e-12 for n in list(range(2, 40, 2)) + list(range(3, 40, 3)) + list(range(5, 40, 10)))
    assert [n for n in range(2, 40) if abs(val(n)) > 1e-9][:4] == [7, 11, 13, 17]       # impreso: 7.o, 11.o, 13.o, 17.o


@pytest.mark.parametrize("p,f", [(100.0, 50.0), (250.0, 60.0)])
def test_ps6_4_energia_de_desacoplo_parcial(p, f):
    w = 2 * math.pi * f
    e = _int(f"{p}*cos(2*{w!r}*x)", f"-{math.pi / (4 * w)!r}", f"{math.pi / (4 * w)!r}")
    assert e == pytest.approx(p / w, rel=1e-9)                                          # impreso: Ec,pp = P/w


def test_ps7_1_factor_de_potencia_de_los_puentes_parcial():
    # trifasico: i = +Id en (pi/6, 5pi/6), -Id en (7pi/6, 11pi/6); vs = sin
    p3 = (_int("sin(x)", "pi/6", "5*pi/6") - _int("sin(x)", "7*pi/6", "11*pi/6")) / (2 * math.pi)
    irms3 = math.sqrt((2 * (4 * math.pi / 6)) / (2 * math.pi))
    pf3 = p3 / ((1 / math.sqrt(2)) * irms3)
    assert pf3 == pytest.approx(3 / math.pi, rel=1e-9) and pf3 == pytest.approx(0.955, abs=5e-4)
    pf1 = (_int("abs(sin(x))", "0", "2*pi") / (2 * math.pi)) / (1 / math.sqrt(2))      # monofasico: i = Id sign(vs)
    assert pf1 == pytest.approx(2 * math.sqrt(2) / math.pi, rel=1e-9) and pf1 == pytest.approx(0.900, abs=5e-4)
    assert pf3 > pf1                                                                    # impreso


def test_ps7_4_tercer_armonico_y_frontera_de_distorsion_parcial():
    crit = 2 / math.sqrt(3)
    d = lambda m: f"1/2+{m!r}/2*sin(t)+{m!r}/12*sin(3*t)"
    mx_crit = _calc("extremos_absolutos", {"expr": d(crit), "var": "t", "a": "0", "b": "2*pi"}).exacto
    maximo = lambda t: [mx.valor_real(mx.parse(v.replace("·", "*").replace("√3", "sqrt(3)")), {}) if k == 0 else v for k, v in enumerate(t.split(";")[0].removeprefix("máximo absoluto ").split(" en t = "))]
    valor, donde = maximo(mx_crit)
    assert valor == pytest.approx(1, rel=1e-9) and donde.startswith("1/3·π")           # d1 <= 1 hasta m = 2/sqrt3, maximo en t = pi/3
    assert maximo(_calc("extremos_absolutos", {"expr": d(crit * 1.01), "var": "t", "a": "0", "b": "2*pi"}).exacto)[0] > 1   # m > 2/sqrt3 satura
    assert _calc("igualdad", {"a": "(m/2*sin(t)+m/12*sin(3*t))-(m/2*sin(t-2*pi/3)+m/12*sin(3*t))", "b": "m*sqrt(3)/2*sin(t+pi/6)"}).exacto is True   # vab sin 3.er armonico (sello numerico)


def test_ps9_1_rampa_de_compensacion_parcial():
    # M2 - Mc = M1 + Mc con M1 = (Vin - Vout)/L, M2 = Vout/L en Vin = 15 V (borde); impreso 368 kA/s
    mc = _raices("10/0.0000068-x=5/0.0000068+x")[0]
    assert mc / 1e3 == pytest.approx(368, abs=1)


def test_ps10_1_fundamental_de_la_corriente_del_buck_parcial():
    r = _calc("fourier", {"calculo": "serie", "tramos": [["10", "0", "1/2"], ["0", "1/2", "1"]]})     # IL = 10 A con D = 0,5
    campos = {c.split("=", 1)[0].strip(): c.split("=", 1)[1].strip() for c in r.exacto.split(";") if "=" in c}
    b1 = mx.valor_real(mx.parse(campos["bₙ"].replace("·", "*")), {"n": 1})
    assert b1 == pytest.approx(6.36, abs=0.01)                                          # impreso: Ix,1 = 2 IL sin(pi D)/pi = 6,36 A
    assert "máximo absoluto 1 en D = 1/2;" in _calc("extremos_absolutos", {"expr": "sin(pi*D)", "var": "D", "a": "0.01", "b": "0.99"}).exacto   # maximo en D = 0,5


def test_ps10_3_c_sin_resistencia_la_transicion_es_directa_parcial():
    # Zb(w) = 1/(j w Cf) + j w Lc con Rc = 0 (Cf = 10 uF, Lc = 10 nH): resonancia serie en w^2 Lc Cf = 1
    w_c = _raices("x^2*0.00001*0.00000001=1")[1]
    assert w_c == pytest.approx(1 / math.sqrt(10e-9 * 10e-6), rel=1e-9)                # impreso: 1/sqrt(Lc Cf)
    x = lambda w: w * 10e-9 - 1 / (w * 10e-6)                                           # reactancia de Zb (parte imaginaria)
    assert abs(x(w_c)) < 1e-9 and x(10 * w_c) > 0 > x(w_c / 10)                         # inductivo por encima, capacitivo por debajo


def test_catalogo_cuenta_honestamente():
    ok = [k for k, v in CATALOGO.items() if v[1].startswith("motor")]
    ns = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    par = [k for k, v in CATALOGO.items() if v[1].startswith("PARCIAL")]
    assert (len(ok), len(par), len(ns)) == (1, 9, 1)
