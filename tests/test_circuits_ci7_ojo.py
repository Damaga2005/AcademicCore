# SPDX-License-Identifier: MIT
"""CI-7 (ola 11): el diagrama de ojo.

El ojo superpone los tramos de **un periodo** de la señal ✓: cuanto mas se abre
el ojo, mejor ✓.

El oráculo es la **geometria** ✓: con una señal cuadrada de periodo ``T`` los
tramos son rectas horizontales a dos niveles ✓, y el tiempo de cada tramo va
de 0 a ``T`` ✓ (todos los tramos empiezan en el origen ✓, que es lo que hace
que el ojo se vea ✓).
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits.simulacion import diagrama_ojo


def _cuadrada(periodo, n=40, niveles=(Decimal("-1"), Decimal(1)), periodos=3):
    """Una onda cuadrada de periodo dado ✓ (muestras parejas ✓)."""
    dt = periodo / Decimal(n)
    tiempos = [dt * i for i in range(n * periodos)]
    valores = []
    for t in tiempos:
        valores.append(niveles[0] if (t % periodo) < periodo / 2 else niveles[1])
    return tiempos, valores


def test_los_tramos_duran_un_periodo():
    periodo = Decimal("0.001")
    tiempos, valores = _cuadrada(periodo)
    resultado = diagrama_ojo(tiempos, valores, periodo)
    assert resultado.status == "SOLVED"
    assert len(resultado.tramos) >= 2
    # Cada tramo empieza en el origen ✓ (es lo que superpone los ojos ✓).
    for tramo in resultado.tramos:
        assert tramo[0][0] == Decimal(0)
    # Y nadie pasa del periodo ✓.
    for tramo in resultado.tramos:
        assert tramo[-1][0] < periodo


def test_la_onda_cuadrada_da_dos_niveles():
    periodo = Decimal("0.001")
    tiempos, valores = _cuadrada(periodo)
    resultado = diagrama_ojo(tiempos, valores, periodo)
    niveles = {v for tramo in resultado.tramos for _t, v in tramo}
    assert niveles == {Decimal("-1"), Decimal(1)}


def test_el_tope_de_tramos_se_declara():
    # 12 periodos de muestras con un tope de 4 -> se toman 4 y se dice ✓.
    periodo = Decimal("0.001")
    tiempos, valores = _cuadrada(periodo, n=400, periodos=12)
    resultado = diagrama_ojo(tiempos, valores, periodo, max_tramos=4)
    assert len(resultado.tramos) == 4
    assert "tope" in resultado.detalle


def test_una_senal_menor_que_un_periodo_se_declara():
    from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
    with pytest.raises(EntradaInvalida):
        diagrama_ojo([Decimal(0), Decimal("0.0001")], [Decimal(0), Decimal(1)],
                     Decimal("0.001"))


def test_un_periodo_no_positivo_se_declara():
    from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
    with pytest.raises(EntradaInvalida):
        diagrama_ojo([Decimal(0), Decimal("0.001")], [Decimal(0), Decimal(1)],
                     Decimal(0))


# --------------------------------------------------------------------------- #
# La vista
# --------------------------------------------------------------------------- #

def test_la_vista_dibuja_el_ojo(qtbot):
    from academic_core.ui.eye import EyePlot
    periodo = Decimal("0.001")
    tiempos, valores = _cuadrada(periodo)
    widget = EyePlot()
    qtbot.addWidget(widget)
    widget.fijar((tiempos, valores), periodo=periodo)
    assert not widget.grafica.trazo().vacio
    assert len(widget.grafica.curvas) >= 2
    assert "tramos" in widget.etiqueta.text()


def test_cambiar_el_periodo_recalcula(qtbot):
    from academic_core.ui.eye import EyePlot
    periodo = Decimal("0.001")
    tiempos, valores = _cuadrada(periodo)
    widget = EyePlot()
    qtbot.addWidget(widget)
    widget.fijar((tiempos, valores), periodo=periodo)
    antes = len(widget.grafica.curvas)
    widget.caja_periodo.setValue(periodo * 2)
    assert len(widget.grafica.curvas) != antes
