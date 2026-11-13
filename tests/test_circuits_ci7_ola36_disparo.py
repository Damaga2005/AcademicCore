# SPDX-License-Identifier: MIT
"""CI-7 ola 36 (§8.10): disparo del osciloscopio normal / auto / single.

Oráculo independiente: el escalón RC del banco (V 0→1 V en t = 1 ms, R = 1 kΩ,
C = 1 µF) cruza el nivel L subiendo en  t = 1 ms + RC·ln(1/(1−L))  (forma
cerrada); se compara el disparo del dominio con ese valor, no con el propio
algoritmo de cruces.
"""

from __future__ import annotations

import math
import os
import sys
from decimal import Decimal as D

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(__file__))

import pytest

from academic_core.domain.circuits.lab import (
    InstrumentSpec, LabConfigError, ScopeChannel, TriggerSpec, VoltageProbe,
    create_session,
)
from f8n_lab_common import rc_step, run_ok, transient_definition


def _corre(level, mode, pre="0", post="0.002", slope="rising"):
    d = transient_definition(
        probes=(("v", VoltageProbe("out", "0")),),
        instruments=(("scope", InstrumentSpec(
            "oscilloscope", channels=(ScopeChannel("v", D(1), D(0), "DC"),),
            trigger=TriggerSpec("v", D(level), slope, D(pre), D(post), D(0), mode),
            sample_count=50)),))
    _, run, _ = run_ok(create_session("t36", rc_step()), d)
    return run.readings[0]


@pytest.mark.parametrize("mode", ["normal", "single", "auto"])
@pytest.mark.parametrize("level", ["0.25", "0.5", "0.8"])
def test_con_cruce_el_disparo_es_el_analitico(mode, level):
    lectura = _corre(level, mode)
    assert lectura.status == "OK"
    esperado = 0.001 + 0.001 * math.log(1 / (1 - float(level)))
    assert float(lectura.data.trigger_time) == pytest.approx(esperado, abs=2e-5)
    assert lectura.data.free_run is False
    assert lectura.data.window[1] - lectura.data.window[0] == D("0.002")


def test_auto_con_cruce_es_igual_a_normal():
    a, n = _corre("0.5", "auto").data, _corre("0.5", "normal").data
    assert a.window == n.window and a.trigger_time == n.trigger_time
    assert a.channels[0].raw == n.channels[0].raw


@pytest.mark.parametrize("mode", ["normal", "single"])
def test_sin_cruce_normal_y_single_no_capturan(mode):
    lectura = _corre("5", mode)
    assert lectura.status == "NO_TRIGGER" and lectura.data is None
    if mode == "single":
        assert "single" in lectura.reason


def test_auto_sin_cruce_captura_libre_desde_el_inicio():
    lectura = _corre("5", "auto")
    assert lectura.status == "OK"
    datos = lectura.data
    assert datos.free_run is True and datos.trigger_time is None
    assert datos.window == (D(0), D("0.002"))
    # la traza es la del circuito en [0, 2 ms]: 0 V antes del escalón (1 ms)
    t, v = datos.channels[0].times, datos.channels[0].raw
    assert v[0] == 0 and all(abs(x) < D("1e-9") for x, tt in zip(v, t) if tt < D("0.001"))
    assert float(v[-1]) == pytest.approx(1 - math.exp(-1), abs=2e-3)


def test_auto_sin_cruce_ancho_cero_usa_todo_el_tramo():
    datos = _corre("5", "auto", post="0").data
    assert datos.window == (D(0), D("0.005"))


def test_flanco_descendente_sin_cruce_en_un_escalon_que_solo_sube():
    assert _corre("0.5", "normal", slope="falling").status == "NO_TRIGGER"
    assert _corre("0.5", "auto", slope="falling").data.free_run is True


def test_modo_desconocido_es_error():
    with pytest.raises(LabConfigError):
        TriggerSpec("v", mode="free")


def test_por_defecto_es_normal():
    assert TriggerSpec("v").mode == "normal"


def test_ida_y_vuelta_de_free_run():
    from academic_core.domain.circuits.lab import serialize as S
    lectura = _corre("5", "auto")
    doc = S._reading_doc(lectura)
    otra = S._reading_from_doc(doc)
    assert otra.data.free_run is True and otra.data.window == lectura.data.window
    doc["data"].pop("free_run", None)          # documentos anteriores a la ola 36
    assert S._reading_from_doc(doc).data.free_run is False


def test_trigger_from_doc_lee_el_modo_y_el_por_defecto():
    from academic_core.domain.circuits.lab import serialize as S
    assert S._trigger_from_doc({"source_probe_key": "v", "mode": "auto"}).mode == "auto"
    assert S._trigger_from_doc({"source_probe_key": "v"}).mode == "normal"
    with pytest.raises(LabConfigError):
        S._trigger_from_doc({"source_probe_key": "v", "mode": "x"})


def test_vista_construye_el_disparo(qapp):
    from academic_core.ui.scope import ScopePlot
    w = ScopePlot()
    assert w.disparo("vout", D("0.005")) is None            # ventana fija
    i = w.disparo_modo.findData("auto")
    w.disparo_modo.setCurrentIndex(i)
    w.disparo_nivel.setText("0,25")
    t = w.disparo("vout", D("0.005"))
    assert (t.mode, t.level, t.post, t.slope) == ("auto", D("0.25"), D("0.0025"), "rising")
    w.disparo_nivel.setText("abc")
    assert w.disparo("vout", D("0.005")) is None
    assert "no numérico" in w.etiqueta_disparo.text()
    w.disparo_nivel.setText("NaN")
    assert w.disparo("vout", D("0.005")) is None


def test_vista_dice_que_paso_con_el_disparo(qapp):
    from academic_core.ui.scope import ScopePlot
    w = ScopePlot()
    w.disparo_modo.setCurrentIndex(w.disparo_modo.findData("auto"))
    w.fijar_estado_disparo(_corre("5", "auto").data)
    assert "captura libre" in w.etiqueta_disparo.text()
    w.fijar_estado_disparo(_corre("0.5", "auto").data)
    assert "cruce en t" in w.etiqueta_disparo.text()
    w.disparo_modo.setCurrentIndex(w.disparo_modo.findData("single"))
    w.fijar_estado_disparo(None, _corre("5", "single"))
    assert "NO_TRIGGER" in w.etiqueta_disparo.text()


def _panel(qtbot, tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.simulation import SimulationPanel
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    panel = SimulationPanel(app)
    qtbot.addWidget(panel)
    return panel


def _simula(panel):
    panel._on_result(panel._execute("TRANSIENT", "t_stop=0.005 s", None, (None, False)))


def test_la_pagina_dispara_en_modo_normal(qtbot, tmp_path):
    panel = _panel(qtbot, tmp_path)
    panel.scope.disparo_modo.setCurrentIndex(panel.scope.disparo_modo.findData("normal"))
    panel.scope.disparo_nivel.setText("0.05")
    _simula(panel)
    assert panel.scope.isVisibleTo(panel)
    datos = panel.scope._ultimo[0]
    tc = float(datos.trigger_time)
    # oráculo: la señal que se ve cruza 0,05 V subiendo justo en tc (la rejilla
    # tiene ~100 µs de paso: se comprueba con las dos muestras que lo encierran)
    canal = datos.channels[0]
    t = [float(x) for x in canal.times]
    v = [float(x) for x in canal.raw]
    k = max(i for i in range(len(t)) if t[i] <= tc)
    assert v[k] <= 0.05 + 1e-6 and v[k + 1] >= 0.05 - 1e-6
    assert float(datos.window[0]) == pytest.approx(tc, abs=1e-12)
    assert "cruce en t" in panel.scope.etiqueta_disparo.text()
    assert panel.scope.disparo_nivel.text() == "0.05"


def test_la_pagina_sin_cruce_en_normal_deja_el_osciloscopio_visible(qtbot, tmp_path):
    panel = _panel(qtbot, tmp_path)
    panel.scope.disparo_modo.setCurrentIndex(panel.scope.disparo_modo.findData("normal"))
    panel.scope.disparo_nivel.setText("5")
    _simula(panel)
    # sin captura, pero el usuario puede cambiar el modo y volver a simular
    assert panel.scope.isVisibleTo(panel)
    assert "NO_TRIGGER" in panel.scope.etiqueta_disparo.text()
    panel.scope.disparo_modo.setCurrentIndex(panel.scope.disparo_modo.findData("auto"))
    _simula(panel)
    assert panel.scope._ultimo[0].free_run is True
    assert "captura libre" in panel.scope.etiqueta_disparo.text()


def test_la_pagina_por_defecto_sigue_con_ventana_fija(qtbot, tmp_path):
    panel = _panel(qtbot, tmp_path)
    _simula(panel)
    datos = panel.scope._ultimo[0]
    assert datos.trigger_time is None and datos.free_run is False
    assert datos.window == (D(0), D("0.005"))
