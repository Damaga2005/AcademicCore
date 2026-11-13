# SPDX-License-Identifier: MIT
"""CI-7 ola 27 (§6.6.5 TR-PH-5): corrección del factor de potencia.

Oráculos que no son el código probado:

* la fórmula de libro en **eficaces**: ``Q_C = P·(tan φ₁ − tan φ₂)`` y
  ``C = Q_C/(ω·V_ef²)`` con ``V_ef = V_p/√2``, evaluada con `mpmath` a 60 cifras
  sobre la carga R-L en forma cerrada;
* el ``cos φ`` corregido por **admitancias** con `mpmath`:
  ``S = ½·|V|²·Y*`` con ``Y = 1/Z + jωC``;
* el **motor** resolviendo la copia con el condensador (lo que la función llama
  verificación), y que sin esa confirmación el resultado no cuenta.
"""

from __future__ import annotations

import os
from decimal import Decimal

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import mpmath
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import fasorial as F
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.fasorial import (
    correccion_fp,
    diagrama_fasorial,
    texto_correccion,
)
from academic_core.domain.circuits.units import parse_quantity as q

D = Decimal


@pytest.fixture(autouse=True)
def _precision_mpmath():
    with mpmath.workdps(60):
        yield


def _carga(r="10 ohm", l="50 mH", v="325 V", extra=()):
    c = Circuit("carga")
    c.add(Component("V1", "V", q(v), {"+": "a", "-": "0"}, {}))
    c.add(Component("R1", "R", q(r), {"1": "a", "2": "b"}, {}))
    c.add(Component("L1", "L", q(l), {"1": "b", "2": "0"}, {}))
    for comp in extra:
        c.add(comp)
    return c


def _m(x):
    return mpmath.mpf(str(x))


@pytest.mark.parametrize("objetivo", ["0.8", "0.9", "0.95", "0.99", "1"])
@pytest.mark.parametrize("r, l, f", [("10 ohm", "50 mH", 50), ("4.7 ohm", "2 mH", 400)])
def test_contra_la_formula_de_libro_y_las_admitancias(objetivo, r, l, f):
    c = _carga(r, l)
    res = correccion_fp(c, f"{f} Hz", objetivo)
    w = 2 * mpmath.pi * f
    rr = _m(q(r).value * q(r).unit.factor)
    ll = _m(q(l).value * q(l).unit.factor)
    z = rr + 1j * w * ll
    vp = mpmath.mpf(325)
    i = vp / z
    p = abs(i) ** 2 * rr / 2
    qq = abs(i) ** 2 * w * ll / 2
    c2 = _m(objetivo)
    tan1, tan2 = qq / p, mpmath.sqrt(1 - c2 ** 2) / c2
    vef = vp / mpmath.sqrt(2)
    c_libro = p * (tan1 - tan2) / (w * vef ** 2)
    assert abs(_m(res.faradios) - c_libro) < mpmath.mpf("1e-30") * c_libro
    y = 1 / z + 1j * w * c_libro
    s = vp ** 2 * mpmath.conj(y) / 2
    assert abs(_m(res.cos_despues) - s.real / abs(s)) < mpmath.mpf("1e-25")
    assert abs(_m(res.cos_antes) - p / mpmath.sqrt(p ** 2 + qq ** 2)) < mpmath.mpf("1e-30")
    assert res.verificado and res.avisos == ()
    assert "comprobado con el motor" in texto_correccion(res)


def test_la_copia_lleva_la_bateria_y_el_original_no_cambia():
    otra = Component("C1", "C", q("1 nF"), {"1": "a", "2": "0"}, {})
    c = _carga(extra=(otra,))
    antes = [x.ref for x in c.components]
    res = correccion_fp(c, "50 Hz", "0.9")
    assert [x.ref for x in c.components] == antes
    assert res.ref == "C2"
    bat = next(x for x in res.circuito.components if x.ref == "C2")
    assert bat.pins == {"1": "a", "2": "0"} and "correccion_fp" in bat.metadata
    assert bat.value.value == res.faradios and bat.value.unit.factor == 1
    # la P de la fuente no cambia (fuente ideal)
    assert abs(res.diagrama.p_fuentes - diagrama_fasorial(c, "50 Hz").p_fuentes) < D("1e-30")


def test_sin_confirmacion_del_motor_no_cuenta(monkeypatch):
    monkeypatch.setattr(F, "TOLERANCIA_FP", D(0))
    res = correccion_fp(_carga(), "50 Hz", "0.9")
    assert res.faradios is not None and not res.verificado
    assert "SIN VERIFICAR" in texto_correccion(res) and "sin verificar" in res.avisos[0]


@pytest.mark.parametrize("circuito, objetivo, aviso", [
    (lambda: _carga(), "0.5", "ya alcanza"),                      # cos φ ≈ 0,537
    (lambda: _carga(l="1 pH"), "0.99", "ya alcanza"),            # casi resistiva
])
def test_nada_que_corregir(circuito, objetivo, aviso):
    res = correccion_fp(circuito(), "50 Hz", objetivo)
    assert res.faradios is None and any(aviso in a for a in res.avisos)
    assert aviso in texto_correccion(res)


def test_carga_capacitiva_o_sin_activa():
    c = Circuit("rc")
    c.add(Component("V1", "V", q("10 V"), {"+": "a", "-": "0"}, {}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "b"}, {}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "b", "2": "0"}, {}))
    res = correccion_fp(c, "50 Hz", "0.99")
    assert res.faradios is None and "bobina" in res.avisos[0]
    pura = Circuit("l")
    pura.add(Component("V1", "V", q("10 V"), {"+": "a", "-": "0"}, {}))
    pura.add(Component("L1", "L", q("1 mH"), {"1": "a", "2": "0"}, {}))
    assert "potencia activa" in correccion_fp(pura, "50 Hz", "0.9").avisos[0]


def test_dos_fuentes_o_una_de_corriente():
    c = _carga(extra=(Component("I1", "I", q("1 mA"), {"+": "b", "-": "0"}, {}),))
    assert "una sola fuente" in correccion_fp(c, "50 Hz", "0.9").avisos[0]


def test_circuito_que_el_motor_no_resuelve():
    c = Circuit("mal")
    c.add(Component("V1", "V", q("1 V"), {"+": "a", "-": "0"}, {}))
    c.add(Component("V2", "V", q("2 V"), {"+": "a", "-": "0"}, {}))
    res = correccion_fp(c, "50 Hz", "0.9")
    assert res.faradios is None and "no resolvió" in res.avisos[0]


@pytest.mark.parametrize("objetivo", ["0", "-0.5", "1.01", "abc", "NaN", None])
def test_objetivo_no_valido(objetivo):
    with pytest.raises(EntradaInvalida, match="cos φ objetivo"):
        correccion_fp(_carga(), "50 Hz", objetivo)


# ---------------------------------------------------------------------------
# vista y página
# ---------------------------------------------------------------------------

def test_la_vista_calcula_la_bateria_y_dibuja_el_triangulo_corregido(qtbot):
    from academic_core.ui.fasorial import FasorialPlot
    v = FasorialPlot()
    qtbot.addWidget(v)
    c = _carga()
    d = diagrama_fasorial(c, "50 Hz")
    v.fijar(d)
    assert not v.btn_corregir.isEnabled()                  # sin circuito
    v.fijar(d, c)
    assert v.btn_corregir.isEnabled()
    v.cos_objetivo.setText("0,9")
    v.corregir()
    r = v.correccion
    assert r.verificado and "comprobado con el motor" in v.texto_fp.text()
    nombres = [x.nombre for x in v.triangulo.curvas]
    assert nombres == ["P", "Q", "S", "S corregida"]
    p2, q2 = v.triangulo.curvas[3].puntos[1]
    tan2 = (1 - D("0.81")).sqrt() / D("0.9")
    assert abs(q2 - p2 * tan2) < D("1e-25") * p2
    v.cos_objetivo.setText("2")
    v.corregir()
    assert v.correccion is None and "como mucho 1" in v.texto_fp.text()
    assert [x.nombre for x in v.triangulo.curvas] == ["P", "Q", "S"]
    v.fijar(d, c)                                          # un diagrama nuevo borra la anterior
    assert v.texto_fp.text() == ""


def test_la_pagina_pasa_su_circuito_al_fasorial(qtbot, tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path)
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.simulation import SimulationPanel
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    panel = SimulationPanel(app)
    qtbot.addWidget(panel)
    panel._on_result(panel._execute("AC_POINT", "", None, None))
    assert panel.fasorial.circuito is not None and panel.fasorial.btn_corregir.isEnabled()
    panel.fasorial.corregir()                              # la demo es un RC: capacitiva
    assert "bobina" in panel.fasorial.texto_fp.text()
    panel._on_result(panel._execute("AC_POINT", "", (_carga(), "b", "V1"), None))
    panel.fasorial.cos_objetivo.setText("0.95")
    panel.fasorial.corregir()
    assert panel.fasorial.correccion.verificado


def test_con_la_fuente_flotante_la_bateria_va_a_sus_bornes():
    # el − de la fuente no es tierra: la batería va entre sus dos bornes, no a 0
    c = Circuit("flotante")
    c.add(Component("V1", "V", q("325 V"), {"+": "a", "-": "m"}, {}))
    c.add(Component("R1", "R", q("10 ohm"), {"1": "a", "2": "b"}, {}))
    c.add(Component("L1", "L", q("50 mH"), {"1": "b", "2": "m"}, {}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "m", "2": "0"}, {}))   # referencia
    res = correccion_fp(c, "50 Hz", "0.9")
    bat = next(x for x in res.circuito.components if x.ref == res.ref)
    assert bat.pins == {"1": "a", "2": "m"} and res.verificado


def test_si_el_motor_cambia_p_no_cuenta(monkeypatch):
    from dataclasses import replace
    real = F.diagrama_fasorial
    llamadas = []

    def con_otra_p(circ, f):
        d = real(circ, f)
        llamadas.append(1)
        return replace(d, p_fuentes=d.p_fuentes * 2) if len(llamadas) == 2 else d
    monkeypatch.setattr(F, "diagrama_fasorial", con_otra_p)
    res = correccion_fp(_carga(), "50 Hz", "0.9")
    assert len(llamadas) == 2 and not res.verificado
