# SPDX-License-Identifier: MIT
"""CI-9 (ola 14): osciladores y generadores de señal (§10.10).

Los oráculos son los ejemplos del temario y las identidades de cada red:

- Wien: ``R=10 kΩ``, ``C=16 nF`` ⇒ ``f0=994,7 Hz`` y ``β=1/3``;
- desfase RC: ``R=10 kΩ``, ``C=10 nF`` ⇒ ``f0=650 Hz`` y ``Av=29``;
- Colpitts: ``L=10 µH``, ``C1=C2=1 nF`` ⇒ ``f0=2,25 MHz``;
- 555: ``RA=4,7 kΩ``, ``RB=10 kΩ``, ``C=10 nF`` ⇒ ``f≈5,83 kHz`` y
  ``duty≈59,5 %``.

La comprobación de Barkhausen de Wien, cuadratura y desfase RC se hace con el
motor certificado ``control.tf``, no con una segunda fórmula copiada.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.osciladores import (
    TIPOS,
    disena_555_astable,
    disena_555_monostable,
    disena_colpitts,
    disena_cristal,
    disena_cuadratura,
    disena_desfase_rc,
    disena_hartley,
    disena_schmitt,
    disena_triangular,
    disena_wien,
)
from academic_core.domain.engineering.math.logarithm import (
    decimal_ln10,
    decimal_log10,
)
from academic_core.domain.engineering.math.trig import decimal_pi, decimal_sqrt


def _cerca(valor, esperado, relativo="1e-9") -> bool:
    if valor is None:
        return False
    return (abs(Decimal(valor) - Decimal(esperado))
            <= abs(Decimal(esperado)) * Decimal(relativo))


# -- 1. sinusoidales -------------------------------------------------------

def test_tipos_de_la_ola():
    assert TIPOS == (
        "wien", "cuadratura", "desfase_rc", "colpitts", "hartley",
        "cristal", "schmitt", "triangular", "555_astable", "555_monostable")


def test_wien_del_ejemplo():
    osc = disena_wien("10000", "16e-9", "10000")
    assert osc.tipo == "wien"
    assert _cerca(osc.f0, "994.7183943243458", "1e-12")
    assert _cerca(osc.omega0, "6250", "1e-12")
    assert _cerca(osc.periodo, "0.0010053096491487338", "1e-12")
    assert osc.ganancia_minima == Decimal(3)
    assert _cerca(osc.ganancia, "3.1", "1e-12")
    assert _cerca(osc.margen, "0.033333333333333333", "1e-12")
    assert _cerca(osc.magnitudes["β(jω0)"], "0.3333333333333333", "1e-12")
    assert osc.magnitudes["Rf mínimo"] == Decimal(20000)
    assert len(osc.componentes) == 6
    assert all(ok for _nombre, ok, _detalle in osc.verificacion)
    assert "Wien" in osc.convencion


def test_wien_rf_exactamente_en_el_minimo_no_da_margen():
    osc = disena_wien("10000", "16e-9", "10000", "20000")
    assert osc.margen == 0
    assert osc.magnitudes["Rf mínimo"] == Decimal(20000)
    assert dict((n, ok) for n, ok, _d in osc.verificacion)[
        "Rf supera 2Rg"] is False
    malo = disena_wien("10000", "16e-9", "10000", "19000")
    assert malo.margen < 0


def test_cuadratura_del_ejemplo():
    osc = disena_cuadratura("10000", "10e-9")
    assert _cerca(osc.f0, "1591.5494309189534", "1e-12")
    assert osc.ganancia_minima == 1
    assert osc.margen == 0
    assert osc.magnitudes["Desfase entre salidas"] == Decimal(90)
    assert all(ok for _nombre, ok, _detalle in osc.verificacion)
    con_margen = disena_cuadratura("10000", "10e-9", "1.2")
    assert _cerca(con_margen.margen, "0.2", "1e-12")


def test_desfase_rc_del_ejemplo():
    osc = disena_desfase_rc("10000", "10e-9")
    assert _cerca(osc.f0, "649.7473343613968", "1e-12")
    assert osc.ganancia_minima == Decimal(29)
    assert osc.margen == 0
    assert _cerca(osc.magnitudes["|H(jω0)|"], "0.034482758620689655", "1e-12")
    assert all(ok for _nombre, ok, _detalle in osc.verificacion)
    assert "paso alto" in osc.convencion


def test_desfase_rc_con_av_insuficiente():
    osc = disena_desfase_rc("10000", "10e-9", "20")
    assert osc.margen < 0
    assert dict((n, ok) for n, ok, _d in osc.verificacion)[
        "Av alcanza el mínimo"] is False


# -- 2. RF y cristal -------------------------------------------------------

def test_colpitts_del_ejemplo():
    osc = disena_colpitts("10e-6", "1e-9", "1e-9", "10e-3", "1000")
    assert _cerca(osc.f0, "2250790.790392765", "1e-12")
    assert _cerca(osc.magnitudes["C equivalente"], "0.5e-9", "1e-12")
    assert _cerca(osc.ganancia, "10", "1e-12")
    assert _cerca(osc.margen, "9", "1e-12")
    assert all(ok for _nombre, ok, _detalle in osc.verificacion)


def test_colpitts_sin_gm_solo_declara_la_condicion():
    osc = disena_colpitts("10e-6", "1e-9", "1e-9")
    assert osc.ganancia is None
    assert osc.margen is None
    assert _cerca(osc.ganancia_minima, "1", "1e-12")
    assert all(ok for _nombre, ok, _detalle in osc.verificacion)


def test_hartley_del_ejemplo():
    osc = disena_hartley(
        "100e-6", "100e-6", "100e-12", "0", "10e-3", "1000")
    assert _cerca(osc.f0, "1125395.3951963826", "1e-12")
    assert _cerca(osc.magnitudes["L efectiva"], "200e-6", "1e-12")
    assert _cerca(osc.margen, "9", "1e-12")
    assert all(ok for _nombre, ok, _detalle in osc.verificacion)
    con_m = disena_hartley("100e-6", "100e-6", "100e-12", "10e-6")
    assert con_m.f0 < osc.f0


def test_cristal_separa_serie_y_paralelo():
    osc = disena_cristal("1", "0.01e-12", "5e-12", "10", "10e-12")
    assert osc.tipo == "cristal"
    assert _cerca(osc.f0, "1591549.4309189534", "1e-12")
    assert _cerca(osc.magnitudes["fp"], "1593140.1853699382", "1e-12")
    assert _cerca(osc.magnitudes["Separación relativa"],
                  "999.5004993758737", "1e-12")
    assert _cerca(osc.magnitudes["Q serie"],
                  "999999.9999999999", "1e-9")
    assert osc.magnitudes["fL con carga"] > osc.f0
    assert all(ok for _nombre, ok, _detalle in osc.verificacion)


# -- 3. relajación y 555 ---------------------------------------------------

def test_schmitt_del_temario():
    osc = disena_schmitt("10000", "10e-9", "10000", "20000", "10", "1e6")
    assert _cerca(osc.f0, "7213.475204444817", "1e-12")
    assert _cerca(osc.periodo, "0.00013862943611198906", "1e-12")
    assert _cerca(osc.magnitudes["β"], "0.3333333333333333", "1e-12")
    assert _cerca(osc.amplitud, "3.333333333333333", "1e-12")
    assert osc.duty == Decimal("0.5")
    assert _cerca(osc.thd, "0.4834258476086791", "1e-12")
    assert len(osc.armonicos) == 5
    assert all(ok for _nombre, ok, _detalle in osc.verificacion)


def test_schmitt_avisa_si_el_slew_rate_es_bajo():
    osc = disena_schmitt("10000", "10e-9", "10000", "20000", "10", "1e5")
    assert dict((n, ok) for n, ok, _d in osc.verificacion)[
        "el slew-rate no limita la frecuencia"] is False


def test_triangular_cuadrada_del_temario():
    osc = disena_triangular("10000", "10e-9", "10000", "20000", "10", "1e5")
    assert _cerca(osc.f0, "5000", "1e-12")
    assert _cerca(osc.periodo, "0.0002", "1e-12")
    assert _cerca(osc.amplitud, "5", "1e-12")
    assert _cerca(osc.thd, "0.12115292651930474", "1e-12")
    assert all(ok for _nombre, ok, _detalle in osc.verificacion)


def test_triangular_avisa_si_el_slew_rate_es_bajo():
    osc = disena_triangular("10000", "10e-9", "10000", "20000", "10", "9e4")
    assert dict((n, ok) for n, ok, _d in osc.verificacion)[
        "el slew-rate no limita la frecuencia"] is False


def test_555_astable_del_ejemplo():
    osc = disena_555_astable("4700", "10000", "10e-9", "5")
    assert _cerca(osc.f0, "5840.8706108864915", "1e-12")
    assert _cerca(osc.magnitudes["f (1,44)"], "5829.95951417004", "1e-12")
    assert _cerca(osc.t_alto, "0.00010189263554231196", "1e-12")
    assert _cerca(osc.t_bajo, "0.00006931471805599453", "1e-12")
    assert _cerca(osc.duty, "0.5951417004048583", "1e-12")
    assert all(ok for _nombre, ok, _detalle in osc.verificacion)


def test_555_monostable():
    osc = disena_555_monostable("10000", "10e-6")
    assert _cerca(osc.periodo, "0.11", "1e-12")
    assert _cerca(osc.f0, "9.090909090909092", "1e-12")
    assert all(ok for _nombre, ok, _detalle in osc.verificacion)


# -- 4. entradas inválidas y servicio --------------------------------------

def test_entradas_invalidas_del_dominio():
    for fn, args in (
            (disena_wien, ("0", "1e-9", "1000")),
            (disena_cuadratura, ("1000", "0")),
            (disena_desfase_rc, ("1000", "1e-9", "0")),
            (disena_colpitts, ("1e-6", "1e-9", "0")),
            (disena_hartley, ("1e-6", "1e-6", "1e-12", "-1e-6")),
            (disena_cristal, ("0", "1e-12", "1e-12")),
            (disena_schmitt, ("1000", "1e-9", "0", "1000")),
            (disena_triangular, ("1000", "1e-9", "0", "1000")),
            (disena_555_astable, ("0", "1000", "1e-9")),
            (disena_555_monostable, ("1000", "0"))):
        with pytest.raises(EntradaInvalida):
            fn(*args)
    with pytest.raises(EntradaInvalida):
        disena_colpitts("1e-6", "1e-9", "1e-9", "1e-3", None)
    with pytest.raises(EntradaInvalida):
        disena_schmitt("1000", "1e-9", "1000", "1000", None, "1e6")
    with pytest.raises(EntradaInvalida):
        disena_triangular("1000", "1e-9", "1000", "1000", None, "1e6")


def _app():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


def test_el_servicio_acepta_unidades_y_devuelve_wien():
    app = _app()
    vista = app.engineering.oscilador(
        "wien", r="10 kohm", c="16 nF", rg="10 kohm", rf="")
    assert vista.estado == "SOLVED"
    assert vista.tipo == "wien"
    assert _cerca(vista.f0, "994.7183943243458", "1e-12")
    assert vista.filas and vista.verificacion
    assert "Wien" in vista.convencion


def test_el_servicio_acepta_555_y_slew_rate_con_unidad():
    app = _app()
    vista = app.engineering.oscilador(
        "555_astable", ra="4.7 kohm", rb="10 kohm", c="10 nF",
        vcc="5 V")
    assert vista.estado == "SOLVED"
    assert _cerca(vista.duty, "0.5951417004048583", "1e-12")
    schmitt = app.engineering.oscilador(
        "schmitt", r="10 kohm", c="10 nF", r1="10 kohm", r2="20 kohm",
        vsat="10 V", sr="1 V/us")
    assert schmitt.estado == "SOLVED"
    assert schmitt.magnitudes["SR"] == Decimal(1_000_000)


def test_el_servicio_declara_el_tipo_desconocido():
    app = _app()
    vista = app.engineering.oscilador("desconocido")
    assert vista.estado == "INVALID_INPUT"
    assert "desconocido" in vista.motivo


# -- 5. panel y botón ------------------------------------------------------

def test_el_panel_muestra_diseno_armonicos_y_verificacion(qtbot):
    from academic_core.ui.osciladores import OsciladorPanel

    osc = disena_schmitt("10000", "10e-9", "10000", "20000", "10", "1e6")
    panel = OsciladorPanel()
    qtbot.addWidget(panel)
    panel.fijar(osc)
    assert panel.tabla.rowCount() == len(osc.filas)
    assert panel.armonicos.rowCount() == len(osc.armonicos)
    assert panel.tabla.columnCount() == 4
    assert panel.armonicos.columnCount() == 2
    assert "✔" in panel.verificacion.text()
    assert "THD" in panel.verificacion.text()
    assert "Schmitt" in panel.etiqueta.text()


def test_el_panel_muestra_el_motivo_cuando_no_se_puede(qtbot):
    from academic_core.ui.osciladores import OsciladorPanel

    class _Mala:
        estado = "INVALID_INPUT"
        motivo = "el slew-rate no es un numero"

    panel = OsciladorPanel()
    qtbot.addWidget(panel)
    panel.fijar(_Mala())
    assert panel.tabla.rowCount() == 0
    assert panel.armonicos.rowCount() == 0
    assert "slew-rate" in panel.etiqueta.text()


def test_el_panel_de_ingenieria_ofrece_el_boton():
    app = _app()
    from academic_core.ui.engineering import EngineeringPanel
    panel = EngineeringPanel(app)
    assert panel.btn_osciladores.text().startswith("Osciladores")
    assert "Wien" in panel.btn_osciladores.toolTip()
