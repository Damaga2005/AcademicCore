# SPDX-License-Identifier: MIT
"""CI-7 ola 17 (§8.10): la sonda del osciloscopio y la C del voltímetro cargan.

Oráculos que no son el código probado:

* OP: el condensador es abierto; la sonda ×1 (1 MΩ) sobre R_th = 1 MΩ divide
  por 2 exactamente (`Fraction`);
* AC: ``H = Z_p/(R + Z_p)`` con ``Z_p = R_p/(1 + jωR_pC_p)`` evaluada con
  `mpmath` a 60 cifras, aparte del MNA;
* TRANSITORIO: escalón por R sobre la sonda, ``v(t) = V·R_p/(R+R_p)·(1 −
  e^{−t/τ})`` con ``τ = (R∥R_p)·C_p``, en forma cerrada (la tolerancia es la
  del integrador, declarada).
"""

from __future__ import annotations

import os
from decimal import Decimal
from fractions import Fraction

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import mpmath
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.instrumentos import OSCILOSCOPIO
from academic_core.domain.circuits.lab import realismo as rl
from academic_core.domain.circuits.lab.model import (
    AnalysisKind,
    AnalysisSpec,
    CurrentProbe,
    InstrumentKind,
    InstrumentSpec,
    ScopeChannel,
    VoltageProbe,
)
from academic_core.domain.circuits.units import parse_quantity as q


@pytest.fixture(scope="module")
def servicio(tmp_path_factory):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path_factory.mktemp("db"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app.simulation


def _fuente_r(r="1 Mohm", v="1 V", onda=None):
    c = Circuit("fr")
    extra = {"ac_mag": q("1 V")} if onda is None else {"wave": onda}
    c.add(Component("V1", "V", q(v), {"+": "in", "-": "0"}, extra))
    c.add(Component("R1", "R", q(r), {"1": "in", "2": "out"}, {}))
    return c


_VOUT = (("vout", VoltageProbe("out", "0")),)
_VOLT = (("m", InstrumentSpec(InstrumentKind.VOLTMETER.value, probe="vout")),)


def _lectura(servicio, circuito, analisis, sondas=_VOUT, inst=_VOLT):
    r = servicio.run_analysis("t", circuito, analisis, probes=sondas, instruments=inst)
    (lectura,) = r.run.readings
    assert lectura.status == "OK"
    return lectura.data.value


def _cerca(a, b, rel):
    a, b = Fraction(str(a)), Fraction(str(b))
    return abs(a - b) <= Fraction(str(rel)) * max(abs(b), Fraction(1, 10**40))


# ---------------------------------------------------------------------------
# construcción
# ---------------------------------------------------------------------------

def test_los_valores_de_sonda_son_los_del_modulo_de_intrusismo():
    for clave in ("x1", "x10"):
        assert rl.SONDAS[clave] == OSCILOSCOPIO[clave]
    assert rl.SONDAS["x1"][1] == Decimal("1E-10")          # «≈ 100 pF» del §8.10


def test_la_sonda_es_r_en_paralelo_con_c_y_no_toca_el_original():
    c = _fuente_r()
    antes = [(x.ref, dict(x.pins)) for x in c.components]
    cargado, carga = rl.con_sonda(c, "out", "0", "x1")
    assert [(x.ref, dict(x.pins)) for x in c.components] == antes
    nuevos = {x.ref: x for x in cargado.components}
    r, cap = nuevos[carga.ref], nuevos[carga.ref_c]
    assert r.type == "R" and cap.type == "C"
    assert r.pins == cap.pins == {"1": "out", "2": "0"}
    assert carga.ref == "R2" and carga.ref_c == "C1"
    assert carga.ohmios == Decimal("1000000") and carga.faradios == Decimal("1E-10")
    assert r.metadata["instrumento"] == cap.metadata["instrumento"] == "sonda x1"


def test_refs_libres_con_condensadores_previos():
    c = _fuente_r()
    c.add(Component("C7", "C", q("1 nF"), {"1": "out", "2": "0"}, {}))
    cargado, carga = rl.con_sonda(c, "out", "0", "x10")
    assert carga.ref_c == "C8"
    cargado, carga2 = rl.con_sonda(cargado, "in", "0", "x10")
    assert (carga2.ref, carga2.ref_c) == ("R3", "C9")


@pytest.mark.parametrize("args, mensaje", [
    (("out", "0", "x100"), "x1 o x10"),
    (("out", "out", "x1"), "distintas"),
    (("nada", "0", "x1"), "no está"),
])
def test_la_sonda_rehusa_lo_que_no_sabe(args, mensaje):
    with pytest.raises(rl.RealismoError, match=mensaje):
        rl.con_sonda(_fuente_r(), *args)


@pytest.mark.parametrize("c_mal", [Decimal(0), Decimal(-1), Decimal("NaN"), 1e-12, True])
def test_la_capacidad_del_voltimetro_se_valida(c_mal):
    with pytest.raises(rl.RealismoError):
        rl.con_voltimetro(_fuente_r(), "out", "0", rl.R_VOLTIMETRO, c_mal)


def test_el_voltimetro_sin_c_no_añade_condensador():
    cargado, carga = rl.con_voltimetro(_fuente_r(), "out")
    assert carga.ref_c is None and carga.faradios is None
    assert not [x for x in cargado.components if x.type == "C"]


def test_carga_instrumentos_pone_una_sonda_por_canal():
    sondas = (("a", VoltageProbe("out", "0")), ("b", VoltageProbe("in", "0")))
    scope = (("s", InstrumentSpec(InstrumentKind.OSCILLOSCOPE.value,
                                  channels=(ScopeChannel("a"), ScopeChannel("b")),
                                  window=(Decimal(0), Decimal(1)))),)
    c = _fuente_r()
    _, sin = rl.carga_instrumentos(c, sondas, scope)
    assert sin == ()                                      # sin sonda: no carga
    cargado, cargas = rl.carga_instrumentos(c, sondas, scope, sonda="x1")
    assert [k.entre for k in cargas] == [("out", "0"), ("in", "0")]
    assert sum(1 for x in cargado.components if x.type == "C") == 2
    # multímetro apagado + sonda: solo las sondas
    con_m = scope + _VOLT
    _, cargas = rl.carga_instrumentos(c, sondas + _VOUT, con_m, multimetro=False,
                                      sonda="x10")
    assert all(k.instrumento == "sonda x10" for k in cargas)


def test_canal_sobre_sonda_de_corriente_se_rehusa():
    sondas = (("i", CurrentProbe("R1")),)
    scope = (("s", InstrumentSpec(InstrumentKind.OSCILLOSCOPE.value,
                                  channels=(ScopeChannel("i"),),
                                  window=(Decimal(0), Decimal(1)))),)
    with pytest.raises(rl.RealismoError, match="no es de tensión"):
        rl.carga_instrumentos(_fuente_r(), sondas, scope, sonda="x1")


# ---------------------------------------------------------------------------
# el motor resuelve la copia: oráculos
# ---------------------------------------------------------------------------

def test_op_la_sonda_x1_divide_por_dos(servicio):
    cargado, _ = rl.con_sonda(_fuente_r(), "out", "0", "x1")
    v = _lectura(servicio, cargado, AnalysisSpec(kind=AnalysisKind.OP.value))
    assert _cerca(v, Fraction(1, 2), Fraction(1, 10**6))   # lectura OP a 7 cifras


@pytest.mark.parametrize("sonda, f", [("x1", "1 kHz"), ("x1", "100 kHz"),
                                      ("x10", "1 kHz"), ("x10", "1 MHz")])
def test_ac_contra_la_forma_cerrada(servicio, sonda, f):
    cargado, _ = rl.con_sonda(_fuente_r(), "out", "0", sonda)
    fz = q(f).value * q(f).unit.factor
    v = _lectura(servicio, cargado, AnalysisSpec(kind=AnalysisKind.AC_POINT.value,
                                                 frequency=q(f)))
    rp, cp = rl.SONDAS[sonda]
    with mpmath.workdps(60):
        w = 2 * mpmath.pi * mpmath.mpf(str(fz))
        zp = mpmath.mpf(str(rp)) / (1 + 1j * w * mpmath.mpf(str(rp)) * mpmath.mpf(str(cp)))
        h = zp / (mpmath.mpf(10**6) + zp)
        assert abs(mpmath.mpf(str(v.re)) - h.real) < mpmath.mpf("1e-40")
        assert abs(mpmath.mpf(str(v.im)) - h.imag) < mpmath.mpf("1e-40")


def test_ac_la_c_del_voltimetro_tambien_carga(servicio):
    c = _fuente_r()
    cargado, (carga,) = rl.carga_instrumentos(c, _VOUT, _VOLT,
                                              c_voltimetro=Decimal("1E-10"))
    assert carga.faradios == Decimal("1E-10")
    v = _lectura(servicio, cargado, AnalysisSpec(kind=AnalysisKind.AC_POINT.value,
                                                 frequency=q("1 kHz")))
    with mpmath.workdps(60):
        w = 2 * mpmath.pi * 1000
        zp = mpmath.mpf(10**7) / (1 + 1j * w * mpmath.mpf(10**7) * mpmath.mpf("1e-10"))
        h = zp / (mpmath.mpf(10**6) + zp)
        assert abs(mpmath.mpf(str(v.re)) - h.real) < mpmath.mpf("1e-40")
        assert abs(mpmath.mpf(str(v.im)) - h.imag) < mpmath.mpf("1e-40")


def test_transitorio_escalon_contra_la_exponencial(servicio):
    from academic_core.domain.circuits.mna.transient import TransientConfig
    onda = {"type": "step", "v1": q("0 V"), "v2": q("1 V"), "t0": Decimal("0.00001")}
    cargado, _ = rl.con_sonda(_fuente_r(v="0 V", onda=onda), "out", "0", "x1")
    tstop = Decimal("0.0003")
    scope = (("s", InstrumentSpec(InstrumentKind.OSCILLOSCOPE.value,
                                  channels=(ScopeChannel("vout"),),
                                  window=(Decimal(0), tstop), sample_count=61)),)
    analisis = AnalysisSpec(kind=AnalysisKind.TRANSIENT.value, transient=TransientConfig(
        "TR", tstop, Decimal("1E-7"), Decimal("1E-15"), Decimal("2E-6"),
        Decimal("1E-5"), Decimal("1E-8")))
    r = servicio.run_analysis("tr", cargado, analisis, probes=_VOUT, instruments=scope)
    (lectura,) = r.run.readings
    assert lectura.status == "OK"
    (canal,) = lectura.data.channels
    tau = 5e-5                                   # (1 MΩ ∥ 1 MΩ)·100 pF
    comprobados = 0
    for t, v in zip(canal.times, canal.raw):
        t = float(t) - 1e-5
        if t <= 2e-6:                            # el flanco del escalón no se compara
            continue
        esperado = 0.5 * (1 - mpmath.e ** (-t / tau))
        assert abs(float(v) - float(esperado)) < 1e-5, (t, v, esperado)  # medido: 3,3e-7
        comprobados += 1
    assert comprobados >= 50
    assert abs(float(canal.raw[-1]) - 0.5 * (1 - float(mpmath.e ** (-29 / 5)))) < 1e-5


def test_compara_lecturas_de_ac_por_modulo(servicio):
    c = _fuente_r()
    cargado, cargas = rl.con_sonda(c, "out", "0", "x1")
    an = AnalysisSpec(kind=AnalysisKind.AC_POINT.value, frequency=q("1 kHz"))
    ideal = servicio.run_analysis("i", c, an, probes=_VOUT, instruments=_VOLT)
    real = servicio.run_analysis("r", cargado, an, probes=_VOUT, instruments=_VOLT)
    (fila,) = rl.compara_lecturas(ideal.run.readings, real.run.readings, (cargas,))
    clave, vi, vr, desv, detalle = fila
    assert clave == "|m|"
    with mpmath.workdps(60):
        x = 2 * mpmath.pi * 1000 * mpmath.mpf("1e-4")  # ωR_pC_p
        modulo = 1 / mpmath.sqrt(4 + x * x)            # |1/(2 + jx)|
        assert abs(mpmath.mpf(str(vr)) - modulo) < mpmath.mpf("1e-40")
    assert vi == 1
    assert "sonda x1" in detalle


# ---------------------------------------------------------------------------
# la página
# ---------------------------------------------------------------------------

@pytest.fixture
def panel(qtbot, tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path)
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.simulation import SimulationPanel
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    p = SimulationPanel(app)
    qtbot.addWidget(p)
    return p


def test_el_combo_de_sonda(panel):
    combo = panel.scope.sonda
    assert [combo.itemData(i) for i in range(combo.count())] == [None, "x1", "x10"]
    assert panel.scope.sonda_real() is None
    combo.setCurrentIndex(1)
    assert panel.scope.sonda_real() == "x1"


def test_el_transitorio_con_sonda_x1_baja_el_maximo(panel):
    real, comparacion = panel._execute("TRANSIENT", "", None, (None, False, "x1"))
    filas = {c[0]: c for c in comparacion}
    assert "vmax" in filas
    _, ideal, cargada, desv, detalle = filas["vmax"]
    # RC de 1 kΩ y 1 µF con 1 MΩ en paralelo: el final tiende a 1000/1001
    assert cargada < ideal
    assert desv is not None and desv < 0
    assert "sonda x1" in detalle
    panel._on_result((real, comparacion))
    assert "vmax" in panel.scope.etiqueta_sonda.text()


def test_sin_sonda_ni_multimetro_una_sola_corrida(panel):
    _, comparacion = panel._execute("TRANSIENT", "", None, (None, False, None))
    assert comparacion == ()
    _, comparacion = panel._execute("TRANSIENT", "", None, (None, False))
    assert comparacion == ()


def test_la_sonda_flotante_pone_r_y_c_entre_sus_dos_puntas():
    cargado, carga = rl.con_sonda(_fuente_r(), "in", "out", "x10")
    nuevos = {x.ref: x for x in cargado.components}
    assert nuevos[carga.ref].pins == nuevos[carga.ref_c].pins == {"1": "in", "2": "out"}
    assert carga.entre == ("in", "out")
