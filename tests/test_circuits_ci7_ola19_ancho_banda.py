# SPDX-License-Identifier: MIT
"""CI-7 ola 19 (§8.10): ancho de banda finito del osciloscopio y del generador.

Oráculos que no son el código probado:

* canal del osciloscopio: respuesta al escalón ``1 − e^{−t/τ}`` y a la rampa
  ``s·(t − τ + τ·e^{−t/τ})`` en forma cerrada (`mpmath`); la senoide en régimen
  sale con ``|H| = 1/√(1 + (f/BW)²)``; el tiempo de subida 10–90 % es
  ``τ·ln 9`` (≈ 0,35/BW);
* generador: el motor resuelve la copia con RC + búfer; en AC se compara con
  ``1/(1 + j f/BW)`` (y con Rout y carga, el divisor) a 60 cifras; en
  transitorio, con la exponencial.
"""

from __future__ import annotations

import os
from decimal import Decimal, localcontext

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import mpmath
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.ancho_banda import (
    filtra_canal,
    tau_de,
    tiempo_subida,
)
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.lab import realismo as rl
from academic_core.domain.circuits.lab.model import (
    AnalysisKind,
    AnalysisSpec,
    InstrumentKind,
    InstrumentSpec,
    ScopeChannel,
    ScopeChannelData,
    ScopeData,
    VoltageProbe,
)
from academic_core.domain.circuits.units import parse_quantity as q

D = Decimal


# ---------------------------------------------------------------------------
# el canal del osciloscopio
# ---------------------------------------------------------------------------

def test_tau_y_tiempo_de_subida():
    with mpmath.workdps(50):
        tau = 1 / (2 * mpmath.pi * 10**6)
        assert abs(mpmath.mpf(str(tau_de(D(10**6)))) - tau) < mpmath.mpf("1e-45")
        assert abs(mpmath.mpf(str(tiempo_subida(D(10**6)))) - tau * mpmath.log(9)) \
            < mpmath.mpf("1e-45")
    assert abs(float(tiempo_subida(D(10**6))) * 1e6 - 0.35) < 0.001   # ≈ 0,35/BW


def test_escalon_exacto_aun_con_paso_irregular():
    bw = D(1000)
    tau = tau_de(bw)
    ts = [D(0), D("1e-9")] + [D(k) * D("0.00001") + D(k * k) * D("1e-8") for k in range(1, 80)]
    xs = [D(0)] + [D(1)] * (len(ts) - 1)
    ys = filtra_canal(ts, xs, bw)
    with mpmath.workdps(50):
        # entre 0 y 1 ns la entrada es una rampa de 1 V/ns: la solución cerrada
        s, h = mpmath.mpf(10**9), mpmath.mpf("1e-9")
        t_ = mpmath.mpf(str(tau))
        y1 = s * (h - t_ + t_ * mpmath.e ** (-h / t_))
        assert abs(mpmath.mpf(str(ys[1])) - y1) < mpmath.mpf("1e-30")
        for t, y in zip(ts[2:], ys[2:]):
            # después, escalón desde y1 en t = 1 ns
            dt = mpmath.mpf(str(t)) - h
            esperado = 1 + (y1 - 1) * mpmath.e ** (-dt / t_)
            assert abs(mpmath.mpf(str(y)) - esperado) < mpmath.mpf("1e-30")


def test_rampa_exacta():
    bw = D(5000)
    ts = [D(k) * D("0.00002") for k in range(0, 60)]
    xs = [D(3) * t for t in ts]
    ys = filtra_canal(ts, xs, bw)
    with mpmath.workdps(50):
        tau = mpmath.mpf(str(tau_de(bw)))
        for t, y in zip(ts, ys):
            tt = mpmath.mpf(str(t))
            esperado = 3 * (tt - tau + tau * mpmath.e ** (-tt / tau))
            assert abs(mpmath.mpf(str(y)) - esperado) < mpmath.mpf("1e-30")


def test_senoide_en_regimen_atenuada_como_un_polo():
    bw, f = D(1000), 2000
    n = 4000
    ts = [D(k) / D(200000) for k in range(n)]          # 20 periodos, 100 muestras/periodo
    with mpmath.workdps(30):
        xs = [D(str(mpmath.sin(2 * mpmath.pi * f * mpmath.mpf(str(t))))) for t in ts]
    ys = filtra_canal(ts, xs, bw)
    pico = max(abs(float(y)) for y in ys[n // 2:])
    esperado = 1 / (1 + (f / 1000) ** 2) ** 0.5
    # la interpolación lineal entre muestras recorta un poco el pico (declarado)
    assert abs(pico - esperado) < 2e-3


def test_sin_limite_devuelve_la_traza():
    assert filtra_canal([D(0), D(1)], [D(1), D(2)], None) == (D(1), D(2))
    assert filtra_canal([], [], D(10)) == ()


@pytest.mark.parametrize("ts, xs, bw, mensaje", [
    ([D(0), D(0)], [D(0), D(1)], D(10), "crecientes"),
    ([D(1), D(0)], [D(0), D(1)], D(10), "crecientes"),
    ([D(0)], [D(0), D(1)], D(10), "longitud"),
    ([D(0), D(1)], [D(0), D(1)], D(0), "positivo"),
    ([D(0), D(1)], [D(0), D(1)], D(-5), "positivo"),
    ([D(0), D(1)], [D(0), D(1)], D("NaN"), "positivo"),
])
def test_rechazos(ts, xs, bw, mensaje):
    with pytest.raises(EntradaInvalida, match=mensaje):
        filtra_canal(ts, xs, bw)


# ---------------------------------------------------------------------------
# el generador con ancho de banda (lo resuelve el motor)
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def servicio(tmp_path_factory):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path_factory.mktemp("db"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app.simulation


def _carga(r="1 kohm", onda=None):
    c = Circuit("g")
    extra = {"ac_mag": q("1 V")} if onda is None else {"wave": onda}
    c.add(Component("V1", "V", q("1 V" if onda is None else "0 V"),
                    {"+": "out", "-": "0"}, extra))
    c.add(Component("R1", "R", q(r), {"1": "out", "2": "0"}, {}))
    return c


_VOUT = (("vout", VoltageProbe("out", "0")),)
_VOLT = (("m", InstrumentSpec(InstrumentKind.VOLTMETER.value, probe="vout")),)


def _ac(servicio, c, f):
    r = servicio.run_analysis("a", c, AnalysisSpec(kind=AnalysisKind.AC_POINT.value,
                                                   frequency=q(f)),
                              probes=_VOUT, instruments=_VOLT)
    (lectura,) = r.run.readings
    assert lectura.status == "OK"
    return lectura.data.value


@pytest.mark.parametrize("f_hz", [100, 1000, 10000, 1000000])
def test_ac_del_generador_es_un_polo(servicio, f_hz):
    c, carga = rl.con_ancho_banda(_carga(), "V1", D(1000))
    v = _ac(servicio, c, f"{f_hz} Hz")
    with mpmath.workdps(60):
        h = 1 / (1 + 1j * mpmath.mpf(f_hz) / 1000)
        assert abs(mpmath.mpf(str(v.re)) - h.real) < mpmath.mpf("1e-40")
        assert abs(mpmath.mpf(str(v.im)) - h.imag) < mpmath.mpf("1e-40")


def test_ac_con_rout_el_bufer_no_cambia_la_impedancia_de_salida(servicio):
    c, _ = rl.con_rout(_carga("50 ohm"), "V1")
    c, _ = rl.con_ancho_banda(c, "V1", D(1000))
    v = _ac(servicio, c, "1 kHz")
    with mpmath.workdps(60):
        h = mpmath.mpf(1) / 2 / (1 + 1j)                # divisor 50/(50+50) y el polo en f = BW
        assert abs(mpmath.mpf(str(v.re)) - h.real) < mpmath.mpf("1e-40")
        assert abs(mpmath.mpf(str(v.im)) - h.imag) < mpmath.mpf("1e-40")


def test_op_el_generador_con_bw_da_la_continua(servicio):
    c, _ = rl.con_ancho_banda(_carga(), "V1", D(1000))
    r = servicio.run_analysis("o", c, AnalysisSpec(kind=AnalysisKind.OP.value),
                              probes=_VOUT, instruments=_VOLT)
    assert r.run.readings[0].data.value == 1


def test_transitorio_escalon_del_generador(servicio):
    from academic_core.domain.circuits.mna.transient import TransientConfig
    onda = {"type": "step", "v1": q("0 V"), "v2": q("1 V"), "t0": D("0.00001")}
    c, _ = rl.con_ancho_banda(_carga(onda=onda), "V1", D(10000))
    tstop = D("0.0002")
    scope = (("s", InstrumentSpec(InstrumentKind.OSCILLOSCOPE.value,
                                  channels=(ScopeChannel("vout"),),
                                  window=(D(0), tstop), sample_count=41)),)
    an = AnalysisSpec(kind=AnalysisKind.TRANSIENT.value, transient=TransientConfig(
        "TR", tstop, D("1E-8"), D("1E-15"), D("1E-6"), D("1E-5"), D("1E-8")))
    r = servicio.run_analysis("t", c, an, probes=_VOUT, instruments=scope)
    (lectura,) = r.run.readings
    assert lectura.status == "OK"
    (canal,) = lectura.data.channels
    tau = float(tau_de(D(10000)))
    comprobados = 0
    for t, v in zip(canal.times, canal.raw):
        dt = float(t) - 1e-5
        if dt <= 1e-6:
            continue
        assert abs(float(v) - (1 - float(mpmath.e ** (-dt / tau)))) < 1e-4, (t, v)
        comprobados += 1
    assert comprobados >= 30


def test_construccion_y_rechazos_del_generador():
    c = _carga()
    nuevo, carga = rl.con_ancho_banda(c, "V1", D(1000))
    assert [x.ref for x in c.components] == ["V1", "R1"]          # original intacto
    por_ref = {x.ref: x for x in nuevo.components}
    e = next(x for x in nuevo.components if x.type == "E")
    assert e.pins == {"+": "out", "-": "0"}
    assert e.parameters["cn"] == "0"
    assert por_ref["V1"].pins["+"] != "out"
    assert carga.ref_c and por_ref[carga.ref_c].pins["2"] == "0"
    with mpmath.workdps(50):
        c_esp = 1 / (2 * mpmath.pi * 1000 * 1000)
        assert abs(mpmath.mpf(str(carga.faradios)) - c_esp) < mpmath.mpf("1e-45")
    for mal in (D(0), D(-1), D("Infinity"), 1000, True):
        with pytest.raises(rl.RealismoError):
            rl.con_ancho_banda(c, "V1", mal)
    c.add(Component("I1", "I", q("1 mA"), {"+": "out", "-": "0"}, {}))
    with pytest.raises(rl.RealismoError, match="fuente V"):
        rl.con_ancho_banda(c, "I1", D(10))


# ---------------------------------------------------------------------------
# las vistas
# ---------------------------------------------------------------------------

def _indice(combo, valor):
    (i,) = [k for k in range(combo.count()) if combo.itemData(k) == valor]
    return i


def _scope_escalon():
    ts = tuple(D(k) * D("0.0001") for k in range(50))
    vs = (D(0),) + (D(1),) * 49
    canal = ScopeChannelData("vout", ts, vs, vs, vs, (False,) * 50, "V")
    return ScopeData((canal,), (ts[0], ts[-1]))


def test_el_osciloscopio_filtra_la_traza_al_elegir_bw(qtbot):
    from academic_core.ui.scope import ScopePlot
    vista = ScopePlot()
    qtbot.addWidget(vista)
    vista.fijar(_scope_escalon())
    (curva,) = vista.grafica.curvas
    assert curva.puntos[1][1] == 1                                  # sin límite
    vista.ancho_banda.setCurrentIndex(_indice(vista.ancho_banda, D(1000)))
    (curva,) = vista.grafica.curvas
    escalon = _scope_escalon().channels[0]
    assert tuple(p[1] for p in curva.puntos) == filtra_canal(escalon.times,
                                                             escalon.coupled, D(1000))
    assert 0 < curva.puntos[1][1] < 1
    assert "sin filtrar" in vista.etiqueta_bw.text()
    assert "1 kHz" in vista.ancho_banda.currentText()


def test_el_generador_ofrece_bw(qtbot):
    from academic_core.ui.generador import GeneradorPanel
    g = GeneradorPanel()
    qtbot.addWidget(g)
    assert g.bw() is None
    g.ancho_banda.setCurrentIndex(_indice(g.ancho_banda, D(1000)))
    assert g.bw() == D(1000)


def test_la_pagina_simula_el_generador_con_bw(qtbot, tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path)
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.simulation import SimulationPanel
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    panel = SimulationPanel(app)
    qtbot.addWidget(panel)
    ideal, _ = panel._execute("AC_POINT", "", None, (None, False, None, None))
    lento, _ = panel._execute("AC_POINT", "", None, (None, False, None, D(1000)))
    vi, vl = ideal.run.readings[0].data.value, lento.run.readings[0].data.value
    with localcontext() as c:
        c.prec = 50
        mi = (vi.re ** 2 + vi.im ** 2).sqrt()
        ml = (vl.re ** 2 + vl.im ** 2).sqrt()
        cociente = ml / mi
    # a 1 kHz con BW = 1 kHz el generador pierde 1/√2
    with mpmath.workdps(50):
        assert abs(mpmath.mpf(str(cociente)) - 1 / mpmath.sqrt(2)) < mpmath.mpf("1e-40")
