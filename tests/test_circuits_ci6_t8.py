# SPDX-License-Identifier: MIT
"""CI-6 §8.16: T8-8 (multímetro con carga) y T8-9 (CSV ida y vuelta).

T8-8: punto con `R_th = 1 MΩ`, voltímetro de `R_v = 10 MΩ`: error previsto
`−R_th/(R_th + R_v) = −1/11 = −9,09 %`. Dos caminos: la calculadora de
intrusismo de CI-7/CI-8 y una simulación OP con la `R_v` añadida al circuito.
"""

from __future__ import annotations

from decimal import Decimal as D
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import sim_csv
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.units import parse_quantity as q


def test_t8_8_voltimetro_con_carga_menos_9_1_por_ciento():
    from academic_core.domain.circuits.circuits.instrumentos import calc_intrusismo
    r = calc_intrusismo("voltimetro", "5 V", "1 Mohm", "10 Mohm")
    eps = r.valor["error_relativo"]
    assert r.sello.ok                                   # su propio segundo camino (MNA)
    assert abs(float(eps) * 100 - (-100 / 11)) < 1e-9
    assert abs(float(eps) * 100 - (-9.1)) <= 0.1
    # segundo camino: la simulación con la R_v en paralelo con el punto
    c = Circuit("med")
    c.add(Component("V1", "V", q("5 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 Mohm"), {"1": "a", "2": "p"}))
    sin = corre(c, Analisis("OP"))
    c.add(Component("R9", "R", q("10 Mohm"), {"1": "p", "2": "0"}))
    con = corre(c, Analisis("OP"))
    v0, v1 = dict(sin.puntos)["p"], dict(con.puntos)["p"]
    assert (v1 - v0) / v0 == D(-1) / 11 or abs((v1 - v0) / v0 + D(1) / 11) < D("1e-25")


def _rc():
    c = Circuit("rc")
    c.add(Component("V1", "V", q("0 V"), {"+": "in", "-": "0"},
                    {"wave": {"type": "step", "v1": q("0 V"), "v2": q("5 V"), "t0": D(0)}}, {}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "out", "2": "0"}))
    return c


@pytest.mark.parametrize("analisis", [
    Analisis("TRAN", {"mira": "out", "tstop": "0.002"}),
    Analisis("OP"),
    Analisis("AC", {"f1": 10, "f2": 1000, "n": 5, "fuente": "V1", "entrada": "in",
                    "salida": "out"}),
])
def test_t8_9_csv_exporta_y_reimporta_la_misma_traza(analisis):
    c = _rc()
    if analisis.tipo == "AC":
        c = Circuit("rc2")
        c.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
        c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}))
        c.add(Component("C1", "C", q("1 uF"), {"1": "out", "2": "0"}))
    r = corre(c, analisis)
    tipo, ex, ey, puntos = sim_csv.importa_csv(sim_csv.exporta_csv(r))
    assert (tipo, ex, ey) == (r.tipo, r.etiqueta_x, r.etiqueta_y)
    assert puntos == [tuple(p) for p in r.puntos]          # idéntico, Decimal a Decimal


def test_csv_de_grafica_y_errores():
    texto = 'x,curva,y\n1,"V(out), medida",2.5\n2,"V(out), medida",3\n1,ref,0\n'
    assert sim_csv.curvas_de_csv(texto) == {"V(out), medida": [(D(1), D("2.5")), (D(2), D(3))],
                                            "ref": [(D(1), D(0))]}
    with pytest.raises(EntradaInvalida):
        sim_csv.curvas_de_csv("a,b\n")
    with pytest.raises(EntradaInvalida):
        sim_csv.importa_csv("x,y\n1,2\n")
    with pytest.raises(EntradaInvalida, match="fila 3"):
        sim_csv.importa_csv("# tipo,TRAN\nx[s],y[V]\n1\n")
