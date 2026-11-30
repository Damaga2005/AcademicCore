# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""Análisis de Circuitos II (UPC, EPSEVG): tres exámenes de teoría con solución manuscrita.

Fuentes (UPCommons, descargadas el 2026-11-15 con sesión UPC; los PDF **no** están en el
repositorio). Los tres llevan en la ficha de UPCommons «con solución(es)» y a Jorge García
como autor; el PDF tiene el enunciado y páginas manuscritas con la puntuación por apartado:

=========  ==========================================  ==============  =========================
handle     examen                                      fichero         SHA-256 de mi copia
=========  ==========================================  ==============  =========================
2117/142525  final de teoría, enero de 2007 (pr. 1 y 2)  ``22170.pdf``   ``b7bdedfa…0dc4``
2117/142870  parcial de teoría, noviembre de 2006        ``22482.pdf``   ``a74e252b…1eef``
2117/155171  primer parcial 2000/01-2, 27-3-2001         ``30423.pdf``   ``02754dc4…49f7``
=========  ==========================================  ==============  =========================

El SHA-256 es el de la copia descargada: UPCommons le antepone una portada con la fecha y el
usuario de la descarga, así que **no es reproducible** entre descargas. Lo estable es el handle.

Qué es la «solución oficial» aquí: lo que la ficha declara («amb solucions») y lo que se ve en
el PDF. **No se ha comprobado quién escribió la letra manuscrita** (profesor o alumno) ni que sea
la pauta de corrección del tribunal. La puntuación en rojo/círculos apunta a corrección, no lo
prueba. Para el criterio (b) cuenta como «solución impresa declarada», igual que Altet.

Alcance (3 exámenes, 8 apartados con resultado verificable):

* **Examen A, problema 1** (22170, 5 pt): RC de primer orden con condición inicial: ecuaciones
  nodales, polo natural, ``T(s)``, ``v_o(t)`` con su descomposición.
* **Examen A, problema 2** (22170, 5 pt): Bode asintótico de ``T(s) = (s+200)/(s²+50s+25·10⁴)``.
* **Examen B** (22482, 10 pt): RC con ``R‖C`` en serie con ``R``; mismos cuatro apartados.
* **Examen C, problema 1** (30423): polos y ceros de ``X(s)``, ``Y(s)``, estabilidad de ``T(s)`` y
  teorema del valor final con cancelación polo-cero (solo sympy: no hay motor que ejercitar).
* **Examen C, problema 2** (30423): circuito con dos bobinas acopladas y un interruptor:
  condiciones iniciales, mallas con ``M``, ``V_o(s)`` (estado nulo + entrada nula), estabilidad.

Cómo se comprueba (ninguna comprobación usa el procedimiento del examen):

* El motor (``resolver_laplace``, ``resolver_laplace_acoplado``, ``bode``) se compara con la fórmula
  **impresa** y con ella evaluada en varios juegos de valores (no solo uno).
* Oráculo 1, sympy: análisis por **mallas** con la condición inicial como fuente en serie (el
  examen y el motor usan nodal con fuente de corriente ``C·v(0⁻)``); en el examen C, el nodal con
  ``M`` directas de ``test_circuits_laplace_acoplado``.
* Oráculo 2, **ngspice real** (externo): transitorio con ``uic`` y, en el examen C, interruptor
  PWL y elemento ``K``; sin motor ni fórmula del examen.
* Comprobaciones físicas que no dependen de nadie: continuidad ``v_o(0⁺) = a − v_C(0)``, valor final
  por divisor en continua, KCL en ``t = 0⁺``.
* Mutaciones: cada fórmula impresa se compara también con una **errónea** (constante de tiempo,
  signo, ``M`` con signo contrario) para demostrar que la prueba puede fallar.

Límites (lo que **no** está probado):

* La transcripción de las figuras es manual. La polaridad de ``M`` (puntos) en el examen C se lee
  de la figura ampliada y coincide con el ``+2M`` de las mallas impresas; no hay otra verificación.
* Problema 1 del examen C: solo sympy, ni motor ni ngspice.
* La solución impresa de ``i_L2(0)`` en el examen C está **cortada por el borde del escaneo**
  (``DISCREPANCIAS``): el término ``s·R₂(L₁L₂−M²)`` no se lee entero.
* No se contrasta que el dibujo a papel semilogarítmico del examen A (problema 2) esté bien hecho,
  solo los números escritos (ganancia, esquinas, picos, fases A, B y C).
* El motor da una fase asintótica distinta de la impresa para el par subamortiguado
  (``DISCREPANCIAS``, hueco **abierto**: no se ha cambiado el motor).
* Que el motor reproduzca estos 3 exámenes prueba estos circuitos y fórmulas, no el análisis de
  circuitos en general ni CCE.
"""

from __future__ import annotations

import cmath
import math
import random
import shutil
from fractions import Fraction as F

import mpmath as mp
import numpy as np
import pytest
import sympy as sp

from academic_core.domain.circuits.circuits import acoplos as A
from academic_core.domain.circuits.circuits import bode as B
from academic_core.domain.circuits.circuits import laplace_circuito as LC
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from tests.test_circuits_altet_ngspice import SW, _ngspice, _num
from tests.test_circuits_laplace_acoplado import circuito, oraculo

mp.mp.dps = 50
s = sp.Symbol("s")

#: 2026-11-29 (regla 11 revisada): lo que no resuelve el motor.
PARCIALES = {
    "C-P1": "polos, ceros, estabilidad y valor final de X(s), Y(s) y T(s): solo sympy, sin motor (no hay circuito)",
}

DISCREPANCIAS = {
    "C-i2": "examen C, apartado d, «respuesta a entrada nula»: el corchete de i_L2(0) se corta en el "
            "borde del escaneo («R1R2M + sR2(L1L2−M…»). La derivación exacta da R1R2M − sR2(L1L2−M²); "
            "el signo de ese segundo término no se puede leer y no se afirma que el impreso lo tenga "
            "mal. El signo «−» es el único compatible con la KCL en 0⁺ (test_c_kcl_en_0_mas)",
    "A-fase": "examen A, problema 2: la fase asintótica impresa (A = 63°, salto de −180° en ω₀ = 500, "
              "C = −90° en 2000) usa un salto brusco para el par con ζ = 0,05. `bode.fase_asintotica` "
              "ignora Q y reparte −90°/polo en [ω/10, 10ω]: da −54° en 2000 rad/s. La fase exacta de "
              "T(jω) es ≈ −94°: la impresa se equivoca ≈ 4°, el motor ≈ 40°. Hueco abierto del motor",
    "A-200": "examen A, problema 2: la marca «−59 dB» en ω = 200 es la corrección de +3 dB del cero "
             "sola sobre −62 dB; el valor exacto de T(j200) es ≈ −57,4 dB (el par también sube). La "
             "convención del examen ignora el efecto del par por debajo de ω₀",
}


def _q(x) -> sp.Rational:
    x = F(x)
    return sp.Rational(x.numerator, x.denominator)


def _vs(inf) -> sp.Expr:
    return sp.cancel(sp.sympify(inf.vs_texto.replace("^", "**"), locals={"s": s}))


def _mpf(x) -> mp.mpf:
    """mp.mpf no acepta Fraction: numerador/denominador a 50 cifras."""
    x = F(x)
    return mp.mpf(x.numerator) / mp.mpf(x.denominator)


def _igual(inf, otro) -> bool:
    """V(s) del motor == `otro`: exacto si el motor lo es; si no (Λ, D no decimales), 10⁻³⁵ relativo en tres s."""
    mio = _vs(inf)
    if inf.exacto:
        return sp.cancel(mio - otro) == 0
    return all(abs(mp.mpf(str(sp.N(mio.subs(s, v), 50))) - mp.mpf(str(sp.N(otro.subs(s, v), 50))))
               <= mp.mpf("1e-35") * abs(mp.mpf(str(sp.N(otro.subs(s, v), 50)))) for v in (sp.Rational(3), sp.Rational(7, 2), sp.Rational(11)))


def _xt(inf, t) -> mp.mpf:
    return mp.mpf(str(inf.evalua(F(t))))


# --------------------------------------------------------------------------------------------
# Examen A (22170), problema 1: RC con v_C(0⁻) ≠ 0
# --------------------------------------------------------------------------------------------
# Figura 1: Vi — R — nudo o; R y C en paralelo entre o y masa; v_o = tensión del condensador.
# (R, C, a, v0)
CASOS_A = [
    (F(2), F(1, 2), F(3), F(5)),        # v0 > a/2
    (F(1), F(1), F(2), F(0)),           # reposo: solo estado cero
    (F(3), F(1, 5), F(4), F(2)),        # v0 = a/2: la respuesta natural total se anula
    (F(5), F(1, 10), F(0), F(3)),       # a = 0: solo entrada nula
    (F(2), F(1, 4), F(-1), F(-7, 2)),   # signos negativos
    (F(1, 2), F(2), F(6), F(6)),        # v0 = a
]


def _red_a(R, C):
    return [("V1", "V", F(1), "a", "0"), ("R1", "R", R, "a", "o"), ("R2", "R", R, "o", "0"),
            ("C1", "C", C, "o", "0")]


def _red_a_con_a(R, C, a):
    r = _red_a(R, C)
    r[0] = ("V1", "V", a, "a", "0")
    return r


def _impreso_a(R, C, a, v0):
    """Lo escrito en la solución: E2(s), T(s), polo y v_o(t) con su descomposición."""
    G = _q(1) / _q(R)
    Cq, aq, v0q = _q(C), _q(a), _q(v0)
    E2 = (aq / s * G + Cq * v0q) / (2 * G + Cq * s)
    T = G / (2 * G + Cq * s)
    polo = -2 * G / Cq
    return E2, T, polo


def _mallas_a(R, C, a, v0):
    """Oráculo por mallas: fuente en serie con el condensador, no Norton ni nodal."""
    I1, I2 = sp.symbols("I1 I2")
    R, C, a, v0 = _q(R), _q(C), _q(a), _q(v0)
    sol = sp.solve([sp.Eq(R * I1 + R * (I1 - I2), a / s),
                    sp.Eq(R * (I1 - I2), I2 / (s * C) + v0 / s)], [I1, I2])
    return sp.cancel(R * (sol[I1] - sol[I2]))


@pytest.mark.parametrize("R,C,a,v0", CASOS_A)
def test_a1_ecuaciones_polo_y_T_del_motor_son_las_impresas(R, C, a, v0):
    inf = LC.resolver_laplace(circuito(_red_a_con_a(R, C, a)), "o", {"C1": v0})
    assert inf.ok
    E2, _T, polo = _impreso_a(R, C, a, v0)
    assert _iguales(_vs(inf), sp.cancel(E2))                 # apartado a), c) y d) en s
    assert _iguales(_mallas_a(R, C, a, v0), sp.cancel(E2))   # oráculo independiente
    # b) polo natural −2/(RC) y estabilidad. El polo del circuito es raíz del denominador de E2 salvo
    # que la c.i. lo cancele: eso pasa exactamente cuando v0 = a/2 (el numerador se anula en el polo)
    G, Cq = 1 / _q(R), _q(C)
    den = oficial(s * (2 * G + Cq * s))                                       # escalón (s) × determinante del circuito
    num = oficial(_q(a) * G + Cq * _q(v0) * s)
    assert _iguales(E2, oficial(num / den))
    assert sp.simplify(den.subs(s, polo)) == 0
    assert (sp.simplify(num.subs(s, polo)) == 0) == (v0 == a / 2)
    assert polo < 0                                                  # estable


@pytest.mark.parametrize("R,C,a,v0", CASOS_A)
def test_a1_vo_de_t_es_la_impresa_con_su_descomposicion(R, C, a, v0):
    inf = LC.resolver_laplace(circuito(_red_a_con_a(R, C, a)), "o", {"C1": v0})
    tau = oficial(_mpf(R) * _mpf(C) / 2)                                  # 1/|polo| = RC/2
    for t in (F(0), F(1, 10), F(1, 2), F(3), F(20)):
        impreso = oficial(_mpf(a) / 2 + (_mpf(v0) - _mpf(a) / 2) * mp.e ** (-_mpf(t) / tau))
        assert _cerca_mp(_xt(inf, t), impreso, "1e-30")
    # descomposición impresa: forzada a/2; estado cero a/2·(1−e^{−t/τ}); entrada nula v0·e^{−t/τ}
    t = F(1, 3)
    ez = oficial(mp.e ** (-_mpf(t) / tau))
    zsr, zir, forz = oficial((_mpf(a) / 2 * (1 - ez), _mpf(v0) * ez, _mpf(a) / 2))
    assert _cerca_mp(_xt(inf, t), oficial(zsr + zir), "1e-30")
    assert F(inf.final) == a / 2                                    # x(∞): la respuesta forzada impresa
    assert F(inf.inicial) == v0                                     # x(0⁺) = v_C(0⁻)
    assert _cerca_mp(forz, mp.mpf(str(inf.evalua(F(10 ** 6)))), "1e-30")   # forzada = x(∞)


@pytest.mark.parametrize("R,C,a,v0", CASOS_A)
def test_a1_mutaciones_la_prueba_distingue_formulas_erroneas_oraculo(R, C, a, v0):
    """Si la fórmula impresa se estropea, la comparación de arriba tiene que fallar."""
    inf = LC.resolver_laplace(circuito(_red_a_con_a(R, C, a)), "o", {"C1": v0})
    tau = oficial(_mpf(R) * _mpf(C) / 2)
    t = mp.mpf(1) / 4
    bueno = _mpf(a) / 2 + (_mpf(v0) - _mpf(a) / 2) * mp.e ** (-t / tau)
    x = _xt(inf, F(1, 4))
    assert _cerca_mp(x, bueno, "1e-30")
    if v0 != F(a, 2):  # sin natural no hay constante de tiempo que equivocar
        assert abs(x - (_mpf(a) / 2 + (_mpf(v0) - _mpf(a) / 2) * mp.e ** (-t / (2 * tau)))) > mp.mpf("1e-6")  # τ·2
        assert abs(x - (_mpf(a) / 2 - (_mpf(v0) - _mpf(a) / 2) * mp.e ** (-t / tau))) > mp.mpf("1e-6")      # signo K2
    assert abs(x - (_mpf(a) / 2 + (_mpf(v0) - _mpf(a)) * mp.e ** (-t / tau))) > mp.mpf("1e-6") or v0 == a / 2 or a == 0   # a/2 → a


def test_a1_polo_y_T_simbolicos():
    """Apartados b) y c) con R y C simbolicos: T(s) = G/(2G + C s) y el polo -2G/C; los resuelve el MOTOR (Math Lab ``igualdad`` y ``resolver``)."""
    from academic_core.domain.circuits.mathlab import mvexpr as mx
    from tests._ml_eval import calc
    assert calc("igualdad", {"a": "(1/R)/(2/R+C*s)", "b": "1/(2+R*C*s)"}, ("verificado", "solo_numerico")).exacto is True
    raiz = calc("resolver", {"ecuacion": "2/R+C*s=0", "var": "s"}, ("verificado",)).exacto[0]
    e = mx.parse(raiz.split("=", 1)[1].replace("·", "*"))
    assert mx.valor_real(e, {"R": 3.0, "C": 0.5}) == pytest.approx(-2 / (3.0 * 0.5), rel=1e-12)      # polo = -2/(R C)


# --- ngspice --------------------------------------------------------------------------------
ngspice = pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está instalado")


@pytest.mark.external
@ngspice
@pytest.mark.parametrize("R,C,a,v0", CASOS_A[:4])
def test_a1_ngspice_transitorio_coincide_con_la_impresa_oraculo(R, C, a, v0):
    cuerpo = f"V1 a 0 DC {float(a)}\nR1 a o {float(R)}\nR2 o 0 {float(R)}\nC1 o 0 {float(C)} ic={float(v0)}\n" \
             f".ic v(a)={float(a)} v(o)={float(v0)}\n"
    tau = oficial(float(R) * float(C) / 2)
    ts = [0.2 * tau, tau, 3 * tau]
    ctl = [f"tran {tau / 400:.6g} {4 * tau:.6g} uic"] + [f"meas tran x{i} find v(o) at={t:.9g}" for i, t in enumerate(ts)]
    out = _ngspice(cuerpo, ctl)
    for i, t in enumerate(ts):
        impreso = oficial(float(a) / 2 + (float(v0) - float(a) / 2) * math.exp(-t / tau))
        assert abs(_num(out, f"x{i}") - impreso) < 1e-4 * max(1.0, abs(impreso))


# --------------------------------------------------------------------------------------------
# Examen A (22170), problema 2: Bode de T(s) = (s+200)/(s²+50s+25·10⁴)
# --------------------------------------------------------------------------------------------
def _T(w: float) -> complex:
    jw = 1j * w
    return (jw + 200) / (jw ** 2 + 50 * jw + 25e4)


def _db(x: float) -> float:
    return 20 * math.log10(x)


FORMA_A2 = B.forma_de_raices(1, ceros=(-200,), pares_polos=((50, 250000),))   # enunciado: (s+200)/(s²+50s+25·10⁴)


def test_a2_ganancia_cero_polos_y_pico_impresos():
    h = FORMA_A2                                                     # del motor (forma_de_raices)
    assert h.k == oficial(F(8, 10000))                               # a) y_RPC = a·T(0) = 8·10⁻⁴·a
    assert float(B.magnitud_asintotica(h, F(1))) == pytest.approx(-62, abs=0.1)   # K0 = −62 dB
    par = next(e for e in h.esquinas if e.orden == 2)
    assert par.w == 500 and par.q == oficial(1 / (2 * F(5, 100)))   # ω₀ = 5·10², ζ = 0,05 ⇔ Q = 10
    assert B.errores(h)[(F(500), 2, False)][1] == 20                 # pico aislado: −20·log 2ζ = 20 dB
    assert B.magnitud_asintotica(h, F(100)) == pytest.approx(B.magnitud_asintotica(h, F(1)), abs=1e-9)
    assert float(B.magnitud_asintotica(h, F(500))) == pytest.approx(-54, abs=0.1)   # impreso: −54 dB
    assert float(B.magnitud_asintotica(h, F(5000))) == pytest.approx(oficial(-54 - 20), abs=0.1)  # −20 dB/dec
    assert float(B.magnitud_real(h, F(500))[0]) == pytest.approx(-34, abs=1.0)      # marca «×−34 dB» (exacto −33,33)


def test_a2_marca_en_200_es_solo_la_correccion_del_cero():
    exacto = float(B.magnitud_real(FORMA_A2, F(200))[0])
    assert exacto == pytest.approx(-57.4, abs=0.1)
    assert exacto != pytest.approx(oficial(-59), abs=1.0)             # DISCREPANCIAS["A-200"]


def test_a2_fases_impresas_a_b_c():
    cero = B.forma_de_raices(1, ceros=(-200,))                       # la fase del cero solo, del motor
    assert float(B.fase_asintotica(cero, F(500))) == pytest.approx(62.9, abs=0.1)   # el punto A impreso (63°)
    assert B.fase_asintotica(cero, F(20)) == 0
    assert float(B.magnitud_real(FORMA_A2, F(2000))[1]) == pytest.approx(-90, abs=5)   # C impreso (exacta −94,2°)
    assert float(B.magnitud_real(FORMA_A2, F(200000))[1]) == pytest.approx(-90, abs=0.1)


def test_a2_motor_difiere_en_la_fase_del_par_subamortiguado():
    """DISCREPANCIAS["A-fase"]: se fija el valor actual para que arreglar el motor obligue a revisarlo."""
    exacta = float(B.magnitud_real(FORMA_A2, F(2000))[1])
    motor = float(B.fase_asintotica(FORMA_A2, F(2000)))
    assert motor == pytest.approx(-54, abs=0.5)                       # el motor: −54,2°
    assert exacta == pytest.approx(oficial(-90.0), abs=5)             # la impresa ≈ 4° de la exacta
    assert motor != pytest.approx(exacta, abs=30)                     # el motor, ≈ 40°
    assert float(B.fase_asintotica(FORMA_A2, F(1))) == pytest.approx(0, abs=1e-9)
    assert float(B.fase_asintotica(FORMA_A2, F(10 ** 6))) == pytest.approx(-90, abs=1e-9)




# --------------------------------------------------------------------------------------------
# Examen B (22482): R1‖C en serie con R2; v_C(0⁻) = v_a − v_o
# --------------------------------------------------------------------------------------------
# (R1, R2, C, a, vc0)
CASOS_B = [
    (F(2), F(4), F(1, 2), F(3), F(0)),
    (F(2), F(4), F(1, 2), F(3), F(1)),       # vc0 = a·G2/(G1+G2): la natural se anula
    (F(1), F(1), F(1), F(2), F(3)),
    (F(5), F(1, 2), F(1, 10), F(4), F(4)),   # vc0 = a: v_o(0⁺) = 0
    (F(3), F(3), F(1, 5), F(-2), F(1, 2)),
    (F(1, 4), F(2), F(2), F(1), F(-1)),
]


def _red_b(R1, R2, C, a):
    return [("V1", "V", a, "a", "0"), ("R1", "R", R1, "a", "o"), ("C1", "C", C, "a", "o"),
            ("R2", "R", R2, "o", "0")]


def _impreso_b(R1, R2, C, a, vc0):
    G1, G2, Cq, aq, vq = _q(1) / _q(R1), _q(1) / _q(R2), _q(C), _q(a), _q(vc0)
    E2 = (aq / s * (G1 + Cq * s) - Cq * vq) / (G1 + G2 + Cq * s)
    T = (G1 + Cq * s) / (G1 + G2 + Cq * s)
    polo = -(G1 + G2) / Cq
    return E2, T, polo


def _mallas_b(R1, R2, C, a, vc0):
    """Oráculo por mallas: R1 ‖ C como ramas de una malla exterior, c.i. como fuente en serie."""
    I1, Ic = sp.symbols("I1 Ic")
    R1, R2, C, a, vc0 = map(_q, (R1, R2, C, a, vc0))
    sol = sp.solve([sp.Eq(R1 * (I1 - Ic), Ic / (s * C) + vc0 / s),
                    sp.Eq(a / s, R1 * (I1 - Ic) + R2 * I1)], [I1, Ic])
    return sp.cancel(R2 * sol[I1])


@pytest.mark.parametrize("R1,R2,C,a,vc0", CASOS_B)
def test_b_ecuaciones_T_y_polo_del_motor_son_los_impresos(R1, R2, C, a, vc0):
    inf = LC.resolver_laplace(circuito(_red_b(R1, R2, C, a)), "o", {"C1": vc0})
    assert inf.ok
    E2, T, polo = _impreso_b(R1, R2, C, a, vc0)
    assert _iguales(_vs(inf), sp.cancel(E2))
    assert _iguales(_mallas_b(R1, R2, C, a, vc0), sp.cancel(E2))
    assert polo < 0                                                    # estable
    # T(s) sin condición inicial ni escalón: Vo/Vi con vc0 = 0 y entrada 1/s·s
    inf_t = LC.resolver_laplace(circuito(_red_b(R1, R2, C, F(1))), "o", {})
    assert _iguales(_vs(inf_t), oficial(sp.cancel(T) / s))         # el motor da la respuesta al escalón: T/s


@pytest.mark.parametrize("R1,R2,C,a,vc0", CASOS_B)
def test_b_vo_de_t_es_la_impresa_y_cumple_continuidad_y_continua(R1, R2, C, a, vc0):
    inf = LC.resolver_laplace(circuito(_red_b(R1, R2, C, a)), "o", {"C1": vc0})
    G1, G2 = oficial((mp.mpf(1) / _mpf(R1), mp.mpf(1) / _mpf(R2)))
    Cm, am, vm = _mpf(C), _mpf(a), _mpf(vc0)
    for t in (F(0), F(1, 10), F(1, 2), F(3), F(30)):
        impreso = oficial(am * G1 / (G1 + G2) + (am * G2 / (G1 + G2) - vm) * mp.e ** (-_mpf(t) * (G1 + G2) / Cm))
        assert _cerca_mp(_xt(inf, t), impreso, "1e-30")


@pytest.mark.parametrize("R1,R2,C,a,vc0", CASOS_B)
def test_b_continuidad_y_continua_oraculo(R1, R2, C, a, vc0):
    """No es la comparación oficial: comprobaciones físicas independientes de la fórmula impresa."""
    inf = LC.resolver_laplace(circuito(_red_b(R1, R2, C, a)), "o", {"C1": vc0})
    am, vm = _mpf(a), _mpf(vc0)
    assert _cerca_mp(_xt(inf, F(0)), (am - vm), "1e-30")                       # v_o(0⁺) = a − v_C(0)
    assert _cerca_mp(_xt(inf, F(10 ** 6)), am * _mpf(R2) / (_mpf(R1) + _mpf(R2)), "1e-30")   # C abierto: divisor


@pytest.mark.parametrize("R1,R2,C,a,vc0", CASOS_B)
def test_b_mutaciones_oraculo(R1, R2, C, a, vc0):
    inf = LC.resolver_laplace(circuito(_red_b(R1, R2, C, a)), "o", {"C1": vc0})
    G1, G2 = oficial((mp.mpf(1) / _mpf(R1), mp.mpf(1) / _mpf(R2)))
    Cm, am, vm, t = _mpf(C), _mpf(a), _mpf(vc0), mp.mpf(1) / 10
    x = _xt(inf, F(1, 10))
    k = am * G2 / (G1 + G2) - vm
    exp = mp.e ** (-t * (G1 + G2) / Cm)
    assert _cerca_mp(x, (am * G1 / (G1 + G2) + k * exp), "1e-30")
    if k != 0:
        assert abs(x - (am * G1 / (G1 + G2) - k * exp)) > mp.mpf("1e-6")               # signo de K2
        assert abs(x - (am * G1 / (G1 + G2) + k * mp.e ** (-t * G1 / Cm))) > mp.mpf("1e-6")   # polo con solo G1
        assert abs(x - (am * G1 / (G1 + G2) + (am * G2 / (G1 + G2) + vm) * exp)) > mp.mpf("1e-6") or vm == 0   # signo de vc0


@pytest.mark.external
@ngspice
@pytest.mark.parametrize("R1,R2,C,a,vc0", CASOS_B[:4])
def test_b_ngspice_transitorio_coincide_con_la_impresa_oraculo(R1, R2, C, a, vc0):
    cuerpo = f"V1 a 0 DC {float(a)}\nR1 a o {float(R1)}\nC1 a o {float(C)} ic={float(vc0)}\nR2 o 0 {float(R2)}\n" \
             f".ic v(a)={float(a)} v(o)={float(a) - float(vc0)}\n"
    G1, G2 = oficial((1 / float(R1), 1 / float(R2)))
    tau = oficial(float(C) / (G1 + G2))
    ts = [0.2 * tau, tau, 3 * tau]
    ctl = [f"tran {tau / 400:.6g} {4 * tau:.6g} uic"] + [f"meas tran x{i} find v(o) at={t:.9g}" for i, t in enumerate(ts)]
    out = _ngspice(cuerpo, ctl)
    for i, t in enumerate(ts):
        impreso = oficial(float(a) * G1 / (G1 + G2) + (float(a) * G2 / (G1 + G2) - float(vc0)) * math.exp(-t / tau))
        assert abs(_num(out, f"x{i}") - impreso) < 1e-4 * max(1.0, abs(impreso))


# --------------------------------------------------------------------------------------------
# Examen C (30423), problema 1: polos, ceros, estabilidad de T(s) y valor final de Y(s)
# --------------------------------------------------------------------------------------------
def _c1(a, b, c, al, be, k):
    X = (s + c) / ((s + al) ** 2 + be ** 2)
    T = k / ((s + a) * (s + b) * (s + c))
    return X, T, sp.cancel(T * X)


def _polos(expr):
    return sp.Poly(sp.fraction(sp.cancel(expr))[1], s).nroots()


@pytest.mark.parametrize("a,b,c,al,be,k", [(1, 2, -3, 1, 2, 5), (3, 1, -1, 2, 1, 4), (2, 2, -5, 1, 3, 7),
                                           (F(1, 2), 4, -F(3, 2), 1, 1, 2)])
def test_c1_estabilidad_cancelacion_y_valor_final_parcial(a, b, c, al, be, k):
    """a) X: polos -al +- j be y cero en -c > 0; Y = T X cancela el polo -c de T con el cero de X; b) T inestable; c) Y estable y valor final 0 (todo por ``control.tf``)."""
    from decimal import Decimal as D

    import numpy as np

    from academic_core.domain.circuits.control.tf import make_tf, series, tf_to_zpk
    a, b, c, al, be, k = map(F, (a, b, c, al, be, k))
    X = make_tf([F(1), c], [F(1), 2 * al, al * al + be * be])
    den = oficial([F(1), a + b + c, a * b + (a + b) * c, a * b * c])
    T = make_tf([k], den)
    zx, zt, zy = tf_to_zpk(X), tf_to_zpk(T), tf_to_zpk(series(T, X))
    assert -c > 0
    assert [round(float(q.re), 9) for q in zx.zeros] == [float(-c)]                                           # cero de X en -c
    assert sorted(round(float(p.re), 9) for p in zx.poles) == pytest.approx([float(-al), float(-al)], abs=1e-9)
    # la cancelacion: Y tiene el polo -c (de T) y el cero -c (de X) en el mismo punto: quedan -a, -b, -al +- j be
    assert any(abs(float(p.re) - float(-c)) < 1e-9 and abs(float(p.im)) < 1e-9 for p in zy.poles) and [round(float(q.re), 9) for q in zy.zeros] == [float(-c)]
    restantes = sorted(round(float(p.re), 9) for p in zy.poles if abs(float(p.re) - float(-c)) > 1e-6)
    assert restantes == pytest.approx(sorted([float(-a), float(-b), float(-al), float(-al)]), abs=1e-9)
    assert any(float(p.re) > 0 for p in zt.poles)                                                              # b) T inestable por el polo en -c > 0
    # c) valor final de Y = lim s Y(s) = 0 tras cancelar: la parte restante de Y es estable (polos en -a, -b, -al +- j be)
    h_est = make_tf([k], [F(1), a + b, a * b])                                                                 # T sin el polo -c
    Xs = make_tf([F(1)], [F(1), 2 * al, al * al + be * be])
    Yr = series(h_est, Xs)
    assert all(float(p.re) < 0 for p in tf_to_zpk(Yr).poles)
    assert abs(float(Yr.evaluate(D("1e-12")).re) * 1e-12) < 1e-9                                               # s Y(s) -> 0


def test_c1_si_no_hay_cancelacion_el_valor_final_no_existe_parcial():
    """Contraste: con X sin el cero en −c, Y conserva el polo en s = 3 > 0 y y(t) crece."""
    a, b, c, al, be, k = map(_q, (1, 2, -3, 1, 2, 5))
    Y_sin = sp.cancel(k / ((s + a) * (s + b) * (s + c)) * (1 / ((s + al) ** 2 + be ** 2)))
    assert any(float(sp.re(p)) > 0 for p in _polos(Y_sin))              # no se puede usar el TVF


def test_c1_con_c_positivo_el_circuito_es_estable_parcial():
    from academic_core.domain.circuits.control.tf import make_tf, tf_to_zpk
    a, b, c, k = F(1), F(2), F(3), F(5)
    T = make_tf([k], [F(1), a + b + c, a * b + (a + b) * c, a * b * c])
    assert all(float(p.re) < 0 for p in tf_to_zpk(T).poles)


# --------------------------------------------------------------------------------------------
# Examen C (30423), problema 2: bobinas acopladas con interruptor que se cierra en t = 0
# --------------------------------------------------------------------------------------------
# Figura: E — L1 — nudo n; desde n: L2 hacia R1 hacia masa; R2 desde n hacia masa (interruptor
# cerrado para t ≥ 0). Puntos de acoplamiento: extremo de L1 hacia n y extremo de L2 hacia R1: las
# corrientes i1 (e→n) e i2 (n→m) entran por el mismo lado ⇒ M > 0 y «+2M» en la malla A.
CASOS_C = [
    # (E, R1, R2, L1, L2, M)
    (F(12), F(3), F(6), F(2), F(1), F(1)),
    (F(10), F(2), F(5), F(1), F(1), F(1, 2)),
    (F(6), F(1), F(4), F(3), F(2), F(2)),
    (F(9), F(3), F(3), F(1), F(1), F(1)),       # |k| = 1: det de L nula
    (F(5), F(2), F(1), F(4), F(1), F(-1)),      # M < 0: contraste (no es la figura)
]


def _red_c(E, R1, R2, L1, L2):
    return [("V1", "V", E, "e", "0"), ("L1", "L", L1, "e", "n"), ("L2", "L", L2, "n", "m"),
            ("R1", "R", R1, "m", "0"), ("R2", "R", R2, "n", "0")]


def _pc(R1, R2, L1, L2, M):
    r1, r2, l1, l2, m = map(_q, (R1, R2, L1, L2, M))
    return r1 * r2 + s * (r1 * l1 + r2 * l2 + 2 * r2 * m + r2 * l1) + s ** 2 * (l1 * l2 - m ** 2)


def _mallas_impresas(E, R1, R2, L1, L2, M, i1, i2):
    """Las dos ecuaciones de malla tal como están escritas en la solución, resueltas con sympy."""
    e, r1, r2, l1, l2, m, j1, j2 = map(_q, (E, R1, R2, L1, L2, M, i1, i2))
    IA, IB = sp.symbols("IA IB")
    sol = sp.solve([sp.Eq(IA * (s * l1 + s * l2 + 2 * s * m + r1) + IB * (-r1 - s * l2 - s * m),
                          e / s + l1 * j1 + m * j2 + l2 * j2 + m * j1),
                    sp.Eq(IA * (-r1 - s * l2 - s * m) + IB * (r1 + r2 + s * l2), -l2 * j2 - m * j1)], [IA, IB])
    return sp.cancel(r2 * sol[IB])


@pytest.mark.parametrize("E,R1,R2,L1,L2,M", CASOS_C)
def test_c2_motor_coincide_con_las_mallas_impresas_y_con_el_nodal_con_M_directas(E, R1, R2, L1, L2, M):
    i0 = oficial(E / R1)                                                         # a) i_L1(0) = i_L2(0) = E/R1
    inf = A.resolver_laplace_acoplado(circuito(_red_c(E, R1, R2, L1, L2)), "n", [("L1", "L2", M)],
                                      {"L1": i0, "L2": i0})
    assert inf.ok
    impreso = oficial(_mallas_impresas(E, R1, R2, L1, L2, M, i0, i0))
    assert _igual(inf, impreso)                                          # b), c), d): motor = mallas impresas
    nodal = oraculo(_red_c(E, R1, R2, L1, L2), [("L1", "L2", M)], {"L1": i0, "L2": i0}, "n")
    assert _iguales(nodal, impreso)                               # oráculo independiente (nodal, M directas)


@pytest.mark.parametrize("E,R1,R2,L1,L2,M", CASOS_C)
def test_c2_estado_nulo_y_denominador_impresos(E, R1, R2, L1, L2, M):
    """Respuesta a estado nulo impresa y su denominador: los da el MOTOR (``resolver_laplace_acoplado`` con corrientes iniciales nulas), no un solve de sympy."""
    r1, r2, l1, l2, m = map(_q, (R1, R2, L1, L2, M))
    inf = A.resolver_laplace_acoplado(circuito(_red_c(E, R1, R2, L1, L2)), "n", [("L1", "L2", M)], {"L1": F(0), "L2": F(0)})
    assert inf.ok
    zs_impreso = oficial((_q(E) / s) * (r1 * r2 + s * r2 * (l2 + m)) / _pc(R1, R2, L1, L2, M))
    assert _igual(inf, sp.cancel(zs_impreso))                            # respuesta a estado nulo impresa
    if inf.exacto:
        den = sp.fraction(sp.cancel(_vs(inf)))[1]                    # el denominador del motor
        assert _proporcionales(den, oficial(s * _pc(R1, R2, L1, L2, M)))   # el denominador es el impreso por el escalon 1/s (salvo constante)


@pytest.mark.parametrize("E,R1,R2,L1,L2,M", CASOS_C[:3])
def test_c2_entrada_nula_i1_impreso_y_i2_derivado(E, R1, R2, L1, L2, M):
    """Respuesta a entrada nula con i1(0) = j1, i2(0) = j2: el MOTOR (``resolver_laplace_acoplado``, E = 0) frente al numerador impreso
    j1 (R1R2L1 + s R2 (L1L2 - M^2)) + j2 (R1R2M - s R2 (L1L2 - M^2)) sobre el polinomio caracteristico (el signo «-» del segundo corchete es el derivado: DISCREPANCIAS['C-i2'])."""
    r1, r2, l1, l2, m = map(_q, (R1, R2, L1, L2, M))
    j1, j2 = F(3), F(-2)
    inf = A.resolver_laplace_acoplado(circuito(_red_c(F(0), R1, R2, L1, L2)), "n", [("L1", "L2", M)], {"L1": j1, "L2": j2})
    assert inf.ok
    det = oficial(l1 * l2 - m * m)
    num = oficial(_q(j1) * (r1 * r2 * l1 + s * r2 * det) + _q(j2) * (r1 * r2 * m - s * r2 * det))
    assert _igual(inf, sp.cancel(oficial(num / _pc(R1, R2, L1, L2, M))))


@pytest.mark.parametrize("E,R1,R2,L1,L2,M", CASOS_C[:3])    # |k| = 1 aparte: un modo nulo salta en 0 sin impulso
def test_c_kcl_en_0_mas_oraculo(E, R1, R2, L1, L2, M):
    """i_R2(0⁺) = i1(0) − i2(0) = 0 (las corrientes de bobina son continuas): v_o(0⁺) = 0. Física pura."""
    i0 = oficial(E / R1)
    inf = A.resolver_laplace_acoplado(circuito(_red_c(E, R1, R2, L1, L2)), "n", [("L1", "L2", M)],
                                      {"L1": i0, "L2": i0})
    assert abs(mp.mpf(str(inf.evalua(F(0))))) < mp.mpf("1e-30")
    # con i1 ≠ i2 (no físico en este circuito, pero define la fórmula general) v_o(0⁺) = R2·(i1 − i2)
    inf2 = A.resolver_laplace_acoplado(circuito(_red_c(E, R1, R2, L1, L2)), "n", [("L1", "L2", M)],
                                       {"L1": i0, "L2": i0 / 2})
    assert _cerca_mp(mp.mpf(str(inf2.evalua(F(0)))), _mpf(R2) * _mpf(i0 / 2), "1e-30")
    # el signo «+» en el término de s del corchete de i2(0) rompería la KCL: contraste
    r1, r2, l1, l2, m = map(_q, (R1, R2, L1, L2, M))
    pc = _pc(R1, R2, L1, L2, M)
    mal = _q(i0) * (r1 * r2 * l1 + s * r2 * (l1 * l2 - m ** 2)) + _q(i0) * (r1 * r2 * m + s * r2 * (l1 * l2 - m ** 2))
    v0_mal = sp.limit(s * sp.cancel(mal / pc), s, sp.oo)
    assert v0_mal != 0 or l1 * l2 == m ** 2


@pytest.mark.parametrize("E,R1,R2,L1,L2,M", CASOS_C[:3])
def test_c2_mutaciones_signo_de_M_oraculo(E, R1, R2, L1, L2, M):
    i0 = oficial(E / R1)
    bueno = A.resolver_laplace_acoplado(circuito(_red_c(E, R1, R2, L1, L2)), "n", [("L1", "L2", M)],
                                        {"L1": i0, "L2": i0})
    otro = A.resolver_laplace_acoplado(circuito(_red_c(E, R1, R2, L1, L2)), "n", [("L1", "L2", -M)],
                                       {"L1": i0, "L2": i0})
    assert sp.cancel(_vs(bueno) - _vs(otro)) != 0
    assert _igual(otro, _mallas_impresas(E, R1, R2, L1, L2, -M, i0, i0))   # con −M coincide con mallas −M


def test_c2_estabilidad_polinomio_caracteristico_oraculo():
    """e): estable <=> L1L2 > M^2: los polos de la funcion de transferencia con el polinomio caracteristico impreso los da el MOTOR (``control.tf``)."""
    from academic_core.domain.circuits.control.tf import make_tf, tf_to_zpk
    rng = random.Random(30423)
    n_inest = 0
    for _ in range(120):
        r1, r2, l1, l2 = (F(rng.randint(1, 100), 10) for _ in range(4))
        m = F(rng.randint(-150, 150), 100) * F(int((l1 * l2) ** F(1, 2) * 1000), 1000)
        coef = [l1 * l2 - m * m, r1 * l1 + r2 * l2 + 2 * r2 * m + r2 * l1, r1 * r2]
        if coef[0] == 0:
            continue
        polos = tf_to_zpk(make_tf([F(1)], coef)).poles
        estable = all(float(p.re) < 0 for p in polos)
        assert estable == (l1 * l2 > m * m)
        n_inest += not estable
        if l1 * l2 > m * m:
            assert coef[1] > 0
    assert n_inest > 0


def test_c2_el_motor_rechaza_el_acoplamiento_no_realizable():
    el = _red_c(F(12), F(3), F(6), F(1), F(1))
    with pytest.raises(EntradaInvalida):
        A.resolver_laplace_acoplado(circuito(el), "n", [("L1", "L2", F(3, 2))], {"L1": F(4), "L2": F(4)})


@pytest.mark.external
@ngspice
@pytest.mark.parametrize("E,R1,R2,L1,L2,M", CASOS_C[:3])
def test_c2_ngspice_transitorio_con_interruptor_y_K_oraculo(E, R1, R2, L1, L2, M):
    """a) i(0⁻) = E/R1 sale del punto de trabajo de ngspice con el interruptor abierto; v_o(t) contra el motor."""
    k = float(M) / math.sqrt(float(L1) * float(L2))
    cuerpo = (f"V1 e 0 {float(E)}\nL1 e n {float(L1)}\nL2 n m {float(L2)}\nK1 L1 L2 {k:.12g}\nR1 m 0 {float(R1)}\n"
              f"S1 n kx ctl 0 SW\nR2 kx 0 {float(R2)}\nVC ctl 0 PWL(0 0 1n 0 2n 1)\nBo vo 0 V=V(n)\n" + SW)
    i0 = oficial(E / R1)
    inf = A.resolver_laplace_acoplado(circuito(_red_c(E, R1, R2, L1, L2)), "n", [("L1", "L2", M)],
                                      {"L1": i0, "L2": i0})
    tau = oficial(float(L1 + L2) / float(R1 + R2))
    ts = [0.1 * tau, 0.5 * tau, tau, 3 * tau]
    ctl = [f"tran {tau / 200:.6g} {6 * tau:.6g} 0 {tau / 5000:.6g}", "meas tran i0 find i(L1) at=0.5n"] + \
          [f"meas tran v{j} find v(vo) at={1.5e-9 + t:.12g}" for j, t in enumerate(ts)]
    out = _ngspice(cuerpo, ctl)
    assert abs(_num(out, "i0") - float(i0)) < 1e-9                         # a) condiciones iniciales
    for j, t in enumerate(ts):
        esperado = float(inf.evalua(F(t).limit_denominator(10 ** 9)))
        assert abs(_num(out, f"v{j}") - esperado) < 2e-4 * max(1.0, abs(esperado))


def oficial(x):
    """Marca la expresión que **imprime la solución** (no es una cuenta de la prueba)."""
    return x


def _iguales(a, b) -> bool:
    """Igualdad simbólica exacta (sympy cancela la diferencia)."""
    return sp.cancel(sp.sympify(a) - sp.sympify(b)) == 0


def _proporcionales(a, b) -> bool:
    """``a`` y ``b`` son el mismo polinomio salvo una constante."""
    return sp.cancel(sp.sympify(a) / sp.sympify(b)).is_number


def _cerca_mp(a, b, tol="1e-30") -> bool:
    return abs(mp.mpf(a) - mp.mpf(b)) < mp.mpf(tol)


def test_a2_marca_impresa_es_asintota_mas_20_oraculo():
    """No es del motor: la marca −34 dB de la resolución es −54 + 20 (asíntota + pico aislado)."""
    assert abs(float(B.magnitud_asintotica(FORMA_A2, F(500))) + 20 - (-34)) < 0.1


def test_a2_marca_en_200_corresponde_al_cero_solo_oraculo():
    """No es del motor: la marca impresa (−59 dB) es −62 + 3 dB (la corrección del cero solo)."""
    assert abs((_db(abs(_T(0))) + 3.0103) - (-59)) < 0.1


def test_a2_construccion_de_las_fases_impresas_oraculo():
    """No es del motor: la construcción de la resolución, A = 45·log(500/20), B = A − 180°, C = B + 45·log(4)."""
    A_ = 45 * math.log10(500 / 20)
    assert abs(A_ - 63) < 0.2
    assert abs((63 - 180) + 45 * math.log10(2000 / 500) - (-90)) < 0.2


def test_a2_errores_de_esquina_del_motor_coinciden_con_la_curva_exacta_oraculo():
    """`bode.errores` = curva exacta − asíntota en cada esquina; se recalcula con cmath, sin el motor.

    El motor marca ``ok = False`` en las dos: el 3 dB del cero y el 20 dB del par valen solo para esquinas
    aisladas, y aquí el otro factor desplaza la curva (DISCREPANCIAS['A-200'])."""
    errs = B.errores(FORMA_A2)
    for (w, orden, cero), (err, _esperado, ok) in errs.items():
        exacto = _db(abs(_T(float(w)))) - float(B.magnitud_asintotica(FORMA_A2, w))
        assert abs(float(err) - exacto) < 0.01, (w, err, exacto)
        assert not ok
    assert abs(float(errs[(F(500), 2, False)][0]) - 20) < 1
    assert abs(float(errs[(F(200), 1, True)][0]) - 3) > 1
