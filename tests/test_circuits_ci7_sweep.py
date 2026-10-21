# SPDX-License-Identifier: MIT
"""CI-7 (ola 3): la curva de un barrido.

El parámetro barrido contra el observable. Los puntos fallidos vienen como
``None`` y **no se dibujan** (un fallo no es un cero ✓).
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal

import pytest

from academic_core.domain.engineering.lab.model import SweepData
from academic_core.ui.sweep import SweepPlot


def _barrido(valores, fallos=()):
    return SweepData(axis=tuple(Decimal(str(v)) for v in range(len(valores))),
                     values=tuple(None if i in fallos else Decimal(str(v))
                                  for i, v in enumerate(valores)),
                     statuses=(),
                     axis_label="V1 (V)",
                     unit_label="V (n2)")


@pytest.fixture()
def barrido(qtbot):
    w = SweepPlot()
    qtbot.addWidget(w)
    return w


def test_la_curva_dibuja_los_puntos_validos(barrido):
    barrido.fijar(_barrido([0, 1, 2, 3]))
    assert not barrido.grafica.trazo().vacio
    curva = barrido.grafica.curvas[0]
    assert len(curva.puntos) == 4
    assert "puntos: 4 de 4" in barrido.etiqueta_estado.text()


def test_los_puntos_fallidos_no_se_dibujan(barrido):
    barrido.fijar(_barrido([0, 1, 2, 3], fallos=(1, 2)))
    curva = barrido.grafica.curvas[0]
    assert len(curva.puntos) == 2
    assert "fallidos: 2" in barrido.etiqueta_estado.text()
    # los que quedan son el 0 y el 3 ✓
    assert curva.puntos[0][0] == Decimal(0)
    assert curva.puntos[1][0] == Decimal(3)


def test_los_ejes_llevan_sus_etiquetas(barrido):
    barrido.fijar(_barrido([0, 1]))
    assert barrido.grafica.ejes.etiqueta_x == "V1 (V)"
    assert barrido.grafica.ejes.etiqueta_izq == "V (n2)"


def test_un_barrido_sin_puntos_no_dibuja(barrido):
    barrido.fijar(_barrido([0, 1], fallos=(0, 1)))
    assert barrido.grafica.curvas == ()
    assert barrido.grafica.trazo().vacio


def test_la_tabla_de_datos_solo_tiene_los_validos(barrido):
    barrido.fijar(_barrido([0, 1, 2], fallos=(1,)))
    tabla = barrido.grafica.tabla_datos()
    assert tabla.rowCount() == 2


# --------------------------------------------------------------------------- #
# El cableado: la corrida del barrido trae la curva
# --------------------------------------------------------------------------- #

def test_la_corrida_del_barrido_trae_la_curva(tmp_path):
    # La prueba de que el flujo funciona de punta a punta: el servicio pide el
    # visor del barrido y la lectura trae el SweepData ✓.
    import os
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.domain.engineering.lab.model import (
        AnalysisKind,
        AnalysisSpec,
        InstrumentKind,
        InstrumentSpec,
        VoltageProbe,
    )
    from academic_core.domain.engineering.mna.analysis import (
        GridSpec,
        ObservableSpec,
        ParamAddress,
        SweepConfig,
    )
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    servicio = app.simulation
    analisis = AnalysisSpec(
        kind=AnalysisKind.DC_SWEEP.value,
        sweep=SweepConfig(
            ParamAddress("V1", "value"),
            GridSpec.linear(Decimal(0), Decimal(5), Decimal(1)),
            observables=(ObservableSpec("node_voltage", "n2"),)))
    resultado = servicio.run_analysis(
        "sim-ci7", servicio.demo_divider(), analisis,
        probes=(("vout", VoltageProbe("n2", "0")),),
        instruments=(("sweep", InstrumentSpec(
            InstrumentKind.SWEEP_VIEWER.value, probe="vout")),),
        verify=True)
    assert resultado.run.status == "COMPLETED"
    lecturas = [r for r in resultado.run.readings
                if isinstance(getattr(r, "data", None), SweepData)]
    assert lecturas, "la corrida no trajo la curva del barrido"
    datos = lecturas[0].data
    assert len(datos.axis) == len(datos.values)
    # el divisor: al doblar V1 se duplica la tension de salida ✓
    assert datos.values[0] == Decimal(0)
    assert datos.values[-1] == Decimal("2.5")
