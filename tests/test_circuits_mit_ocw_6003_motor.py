# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.003 (otono 2011), problemas con circuito/lazo: el MOTOR resuelve y se compara con la solucion oficial (regla 11).

Esperados: cifras y formulas impresas en ``*_sol07.pdf`` (HW7 P3) y ``*_sol04.pdf`` (HW4 P6), tal como las transcribio
``test_circuits_mit_ocw_6003.py`` (retirado el 2026-11-29: repetia estos apartados y HW9 P5 era un oraculo propio). CONTRASTADO el 2026-11-15 con el texto de sol07 (K = 8, T = 3,63 ms y 36,3 ms, w = sqrt(3)/RC) y sol04 (vo = vi/2, H(s) = 1/(1 + sL/R + s^2 LC)): coinciden. Ningun esperado sale del motor.
Revision 2026-11-29 (regla «el motor resuelve el examen, la prueba solo comprueba»): la version anterior escribia a mano la planta
1/(RCs + 1)^3 desarrollada, comparaba HW4 P6(b) y (d) con valores de R, L y C ELEGIDOS por la prueba (respuesta simbolica sustituida por
numeros) y pasaba por SymPy. Ahora el motor monta el circuito de la figura (tres RC separadas por seguidores de ganancia 1:
``transferencia_tf``) y da las expresiones simbolicas (``solucion_mna``, ``transferencia_mna``), que se comparan con las impresas en 6 juegos
de valores (comparacion, no solucion).

El resto de 6.003 (HW1, HW3, HW5, HW6 P2/P5, HW8, HW11, HW12, quizzes y finales) es senales y sistemas abstractos
(convoluciones, series, transformada Z de expresiones): el motor de circuitos no tiene entrada para ellos y consta como NO SOPORTADO.
"""

from __future__ import annotations

import math
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import mna_simbolico as MS
from academic_core.domain.circuits.control.pid import ultimate_gain_routh
from academic_core.domain.circuits.control.tf import feedback, tf_to_zpk
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.units import parse_quantity as q

CATALOGO = {
    "HW7 P3(a)": ("K = 8; T = 3,63 ms (RC = 1 ms) y 36,3 ms (RC = 10 ms)", "motor: transferencia_tf + ultimate_gain_routh"),
    "HW7 P3(b)": ("polos a lazo cerrado en el eje jw con K = 8, w = sqrt(3)/RC", "motor: transferencia_tf + feedback + tf_to_zpk"),
    "HW4 P6(a)(b)": ("vo = vi/2; vo/vi = R2R3/(R1R2+R1R3+R2R3)", "motor: solucion_mna simbolico"),
    "HW4 P6(d)(e)": ("H(s) = 1/(1 + sL/R + s^2 LC)", "motor: transferencia_mna simbolico"),
    "HW4 P6(c)": ("ecuacion diferencial vi = vo + (L/R) vo' + LC vo''", "motor: ecuacion_diferencial_mna simbolico"),
    "HW9 P5": ("filtrado RC de onda cuadrada: asimetria, sobreimpulso", "NO SOPORTADO: respuestas graficas/cualitativas sobre series de Fourier"),
    "HW4 P4": ("teoremas de valor inicial/final (tabla de 6 transformadas)", "motor: laplace_valores.valores_inicial_final"),
    "resto de HW, quizzes, finales": ("senales y sistemas abstractos", "NO SOPORTADO: fuera del motor de circuitos"),
}


def _hp(rc_ms: str, k: str | None = None):
    """Figura de HW7 P3: (ganancia K) y tres secciones R-C separadas por amplificadores de ganancia 1 (R = 1 k; C = 1 o 10 uF)."""
    c = Circuit("hp")
    c.add(Component("V1", "V", q("1 V"), {"+": "i", "-": "0"}))
    prev = "i"
    if k is not None:
        c.add(Component("E9", "E", q(k), {"+": "k", "-": "0"}, {"cp": "i", "cn": "0"}))
        prev = "k"
    for k in range(1, 4):
        c.add(Component(f"R{k}", "R", q("1 kohm"), {"1": prev, "2": f"n{k}"}))
        c.add(Component(f"C{k}", "C", q("1 uF" if rc_ms == "1" else "10 uF"), {"1": f"n{k}", "2": "0"}))
        c.add(Component(f"E{k}", "E", q("1"), {"+": f"b{k}", "-": "0"}, {"cp": f"n{k}", "cn": "0"}))
        prev = f"b{k}"
    return MS.transferencia_tf(c, "i", "b3", "0")


@pytest.mark.parametrize("rc,periodo_impreso", [("1", 3.63e-3), ("10", 36.3e-3)])
def test_hw7_p3a_el_motor_da_ganancia_critica_y_periodo(rc, periodo_impreso):
    u = ultimate_gain_routh(_hp(rc))
    assert F(u.ku) == 8                                                         # oficial: K = 8
    assert float(u.period_u) == pytest.approx(periodo_impreso, rel=2e-3)        # oficial redondeado a 3 cifras


@pytest.mark.parametrize("rc,rc_s", [("1", 1e-3), ("10", 1e-2)])
def test_hw7_p3b_polos_del_lazo_cerrado_en_el_eje_jw(rc, rc_s):
    k = ultimate_gain_routh(_hp(rc)).ku                                        # la K del motor en (a)
    z = tf_to_zpk(feedback(_hp(rc, k=str(k))))                                 # con realimentacion unitaria (figura)
    oscilantes = [p for p in z.poles if abs(float(p.im)) > 1e-6]
    assert len(oscilantes) == 2
    for p in oscilantes:
        assert abs(float(p.re)) < 1e-6 / rc_s                                    # sobre el eje jw
        assert abs(float(p.im)) == pytest.approx(math.sqrt(3) / rc_s, rel=1e-9)  # oficial: w = sqrt(3)/RC


def _igual(texto_motor: str, oficial, variables, juegos=6):
    """Comparacion de la expresion del motor con la impresa en varios juegos de valores (no resuelve nada)."""
    import random
    e = mx.parse(texto_motor)
    rnd = random.Random(11)
    for _ in range(juegos):
        env = {v: rnd.uniform(0.5, 7.0) for v in variables}
        assert mx.valor_real(e, env) == pytest.approx(oficial(**env), rel=1e-9), env


def _divisor(r1="4 ohm", r2="12 ohm", r3="6 ohm"):
    c = Circuit("div")
    c.add(Component("V1", "V", q("1 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q(r1), {"1": "a", "2": "o"}))
    c.add(Component("R2", "R", q(r2), {"1": "o", "2": "0"}))
    c.add(Component("R3", "R", q(r3), {"1": "o", "2": "0"}))
    return c


def test_hw4_p6a_divisor_con_los_valores_de_la_figura():
    s = MS.solucion_mna(_divisor(), {"V1": "vi"})
    assert s.estado == "SOLVED" and s.tensiones["o"].texto == "1/2*vi"           # oficial: vo = vi/2


def test_hw4_p6b_divisor_literal():
    s = MS.solucion_mna(_divisor(), {"V1": "v_i", "R1": "R1", "R2": "R2", "R3": "R3"})   # v_i: un solo nombre para el Math Lab
    assert s.estado == "SOLVED"
    _igual(s.tensiones["o"].texto, lambda v_i, R1, R2, R3: v_i * R2 * R3 / (R1 * R2 + R1 * R3 + R2 * R3),   # oficial
           ("v_i", "R1", "R2", "R3"))


def test_hw4_p6de_rlc_literal():
    c = Circuit("rlc")
    c.add(Component("V1", "V", q("1 V"), {"+": "a", "-": "0"}))
    c.add(Component("L1", "L", q("1 H"), {"1": "a", "2": "n"}))
    c.add(Component("R1", "R", q("1 ohm"), {"1": "n", "2": "0"}))
    c.add(Component("C1", "C", q("1 F"), {"1": "n", "2": "0"}))
    h = MS.transferencia_mna(c, "a", "n", "0", {"L1": "L", "R1": "R", "C1": "C"})
    assert h.estado == "SOLVED"
    _igual(h.texto, lambda s, L, R, C: 1 / (1 + s * L / R + s ** 2 * L * C), ("s", "L", "R", "C"))   # oficial: H(s)


def test_hw4_p6c_ecuacion_diferencial_literal():
    c = Circuit("rlc")
    c.add(Component("V1", "V", q("1 V"), {"+": "a", "-": "0"}))
    c.add(Component("L1", "L", q("1 H"), {"1": "a", "2": "n"}))
    c.add(Component("R1", "R", q("1 ohm"), {"1": "n", "2": "0"}))
    c.add(Component("C1", "C", q("1 F"), {"1": "n", "2": "0"}))
    e = MS.ecuacion_diferencial_mna(c, "a", "n", "0", {"L1": "L", "R1": "R", "C1": "C"}, nombres=("vi", "vo"))
    assert e.estado == "SOLVED"
    assert list(e.entrada) == [0] and e.entrada[0].texto == "1"                    # oficial: vi (coeficiente 1) =
    assert sorted(e.salida) == [0, 1, 2]
    _igual(e.salida[0].texto, lambda L, R, C: 1, ("L", "R", "C"))                   # oficial: vo
    _igual(e.salida[1].texto, lambda L, R, C: L / R, ("L", "R", "C"))               # oficial: + (L/R) vo'
    _igual(e.salida[2].texto, lambda L, R, C: L * C, ("L", "R", "C"))               # oficial: + LC vo''


# HW4 P4 (sol04, p. 11): las 6 transformadas del enunciado tal como se escriben (polinomios sin desarrollar; e^{-sT}
# como retardo T > 0). Tabla oficial: (x(0), x(inf)); None = «X» (el teorema no se aplica).
_HW4_P4 = [
    ([("1", "s", "0"), ("-1", "s", "T")], (1, 0)),
    ([("1", "s", "T")], (0, 1)),
    ([("1", "s*(s+1)**2", "0")], (0, 1)),
    ([("1", "s**2*(s+1)", "0")], (0, None)),
    ([("1", "s**2+1", "0")], (0, None)),
    ([("(s+1)**2-1", "((s+1)**2+1)**2", "0")], (0, 0)),
]


@pytest.mark.parametrize(("terminos", "oficial"), _HW4_P4, ids=["X1", "X2", "X3", "X4", "X5", "X6"])
def test_hw4_p4_valores_inicial_y_final(terminos, oficial):
    from academic_core.domain.circuits.circuits.laplace_valores import valores_inicial_final
    r = valores_inicial_final(terminos)
    assert (r.inicial, r.final) == oficial                                          # oficial: tabla de HW4 P4


def test_catalogo_cuenta_honestamente():
    ok = [k for k, v in CATALOGO.items() if v[1].startswith("motor")]
    ns = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    assert len(CATALOGO) == len(ok) + len(ns) and (len(ok), len(ns)) == (6, 2)
