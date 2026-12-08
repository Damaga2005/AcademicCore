# SPDX-License-Identifier: MIT
"""AE centro de presiones por Barrowman: hoja resuelta de la Universidad de Minnesota, AEM 1905 (regla 11).

**Fuente.** University of Minnesota, Department of Aerospace Engineering and Mechanics, AEM 1905
«High-Power Rocketry», *Homework — Fall 2016*, «Center of Gravity and Center of Pressure Calculation
Spreadsheet», hoja «Name SAMPLE» (1 página). Descargada el 2026-12-08 de
<https://dept.aem.umn.edu/~./faculty/flaten/AEM1905RocketrySampleDocuments/CG_and_CP_spreadsheet_sample_calc.pdf>.
Las diapositivas del curso (``CG_and_CP_Slides.pdf``) citan el método: J. Barrowman, *Technical Information
Report 33*, Centuri Engineering Company, 1966.

**Enunciado (tal como lo da la hoja, en pulgadas).**
- Ojiva cónica maciza de 4.00 in de longitud y 2.00 in de diámetro; tubo de 2.00 in; sin transición.
- 4 aletas: cuerda raíz a = 3.00 in, cuerda de punta b = 2.00 in, flecha m = 1.00 in, semienvergadura
  s = 2.00 in, cuerda media l = 2.06 in; radio del cuerpo r = 1.00 in.
- Borde de ataque de las aletas a 11.00 in de la punta.

Se piden el coeficiente del conjunto de aletas, el factor de interferencia, C_N y estación de cada pieza y el CP total.

**Motor.** ``problems.centro_de_presiones`` (sin transición: se omiten sus cuatro datos). El test solo
transcribe los datos y las cifras impresas. Tolerancia: una unidad del último dígito impreso (la hoja
redondea a 2 decimales).

**Excluidos.**
- Productos «CP station × normal coeff» (5.33, 112.42) y su suma 117.75: pasos intermedios.
- Centro de gravedad (7.83 in) y margen estático (1.30 calibres, «Stable»): el CG es suma de pesos de piezas,
  fuera del alcance de AS-18.
- La segunda tabla rotula la ojiva «Ogive nose cone», pero su estación (2.66 = 0,666 · 4.00) es la de la ojiva
  cónica de la primera tabla; se transcribe «cónica».
"""

from __future__ import annotations

import decimal
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.orbital import problems as P


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


def hoja():
    return P.centro_de_presiones(nose="cónica", fins=4, l_nose="4.00 in", d="2.00 in", c_root="3.00 in",
                                 c_tip="2.00 in", span="2.00 in", l_mid_chord="2.06 in", r_body="1.00 in",
                                 x_r="1.00 in", x_b="11.00 in")


CASES = [
    ("coef_aletas", lambda x: x.cn_fins_isolated, "6.97"),
    ("interferencia", lambda x: x.fin_interference, "1.33"),
    ("CN_ojiva", lambda x: x.cn_nose, "2.00"),
    ("X_ojiva", lambda x: x.x_nose_in, "2.66"),
    ("CN_aletas", lambda x: x.cn_fins, "9.29"),
    ("X_aletas", lambda x: x.x_fins_in, "12.10"),
    ("CN_total", lambda x: x.cn_total, "11.29"),
    ("CP", lambda x: x.x_cp_in, "10.43"),
]


def _tol(o):
    return D(1).scaleb(D(o).as_tuple().exponent)


@pytest.mark.parametrize("cid,get,official", CASES, ids=[c[0] for c in CASES])
def test_umn_barrowman(cid, get, official):
    x = hoja()
    assert x.verified
    assert (D(get(x)) - D(official)).copy_abs() <= _tol(official), (cid, get(x), official)


def test_sin_transicion_cn_nulo():
    assert hoja().cn_transition == 0


def test_transicion_parcial_rechazada():
    from academic_core.domain.circuits.control.errors import ControlError
    with pytest.raises(ControlError):
        P.centro_de_presiones(nose="cónica", fins=4, l_nose="4 in", d="2 in", d_front="2 in", c_root="3 in",
                              c_tip="2 in", span="2 in", l_mid_chord="2.06 in", r_body="1 in", x_r="1 in",
                              x_b="11 in")


def test_recuento():
    assert len(CASES) == 8
