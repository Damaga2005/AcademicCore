# SPDX-License-Identifier: MIT
"""CI-9 (ola 13): filtros activos paso bajo (§10.11).

Se comprueban los tres caminos del dominio:

- el orden y los polos de Butterworth, Chebyshev I y Bessel;
- las componentes de Sallen-Key y MFB, con su `f0` y su `Q` recuperados del
  denominador de la etapa;
- el Bode, el retardo de grupo y el escalón que calcula el motor de control.

El oráculo de orden es el del temario: `Ap = 1 dB`, `As = 40 dB`,
`fs/fp = 2` ⇒ Butterworth `n = 8`. El de Sallen-Key es el ejemplo
`f0 = 1023 Hz`, `Q = 0,707`, `R = 10 kΩ`, `C1 = 22 nF`, `C2 = 11 nF`.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits.filtros import (
    TIPOS,
    disena_filtro,
)
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.math.trig import decimal_pi


def _cerca(valor, esperado, relativo="1e-9") -> bool:
    if valor is None:
        return False
    return (abs(Decimal(valor) - Decimal(esperado))
            <= abs(Decimal(esperado)) * Decimal(relativo))


def _q_de_etapa(etapa) -> tuple:
    """Recupera `f0` y `Q` del denominador de la etapa realizada."""
    a2, a1, _a0 = etapa.tf.den.coeffs
    w0 = Decimal(1) / a2.sqrt()
    q = Decimal(1) / (a1 * w0)
    return w0 / (Decimal(2) * decimal_pi()), q


# -- 1. síntesis -----------------------------------------------------------

def test_butterworth_1db_40db_ratio_2_da_orden_8():
    assert TIPOS == ("butterworth", "chebyshev1", "chebyshev2", "eliptico",
                     "bessel")
    filtro = disena_filtro("butterworth", "1", "1", "2", "40")
    assert filtro.tipo == "butterworth"
    assert filtro.orden == 8
    assert len(filtro.polos) == 8
    assert len(filtro.secciones) == 4
    assert _cerca(filtro.ap_real, "1", "1e-12")
    assert filtro.as_real >= Decimal("40")
    assert any("n mínimo exacto" in fila[0] for fila in filtro.filas)
    assert all(ok for _nombre, ok, _detalle in filtro.verificacion)


def test_butterworth_de_orden_2_tiene_q_de_butterworth():
    filtro = disena_filtro(
        "butterworth", "1000", "3.010299956639811952", "2000", "40", n=2)
    assert filtro.orden == 2
    assert len(filtro.secciones) == 1
    seccion = filtro.secciones[0]
    assert _cerca(seccion.f0, "1000", "1e-12")
    assert _cerca(seccion.q, "0.7071067811865475244", "1e-12")
    assert _cerca(filtro.etapas[0].q, seccion.q)


def test_chebyshev_i_1db_40db_ratio_2_da_orden_5():
    filtro = disena_filtro("chebyshev1", "1", "1", "2", "40")
    assert filtro.orden == 5
    assert _cerca(filtro.ap_real, "1", "1e-12")
    assert filtro.as_real >= Decimal("40")
    # Orden impar: un polo real (RC) y dos biquads.
    assert [e.topologia for e in filtro.etapas].count("rc") == 1
    assert len(filtro.secciones) == 3
    assert all(ok for _nombre, ok, _detalle in filtro.verificacion)


def test_bessel_necesita_orden_explicito_y_cae_3db_en_fp():
    with pytest.raises(EntradaInvalida):
        disena_filtro("bessel", "1", "1", "2", "40")
    filtro = disena_filtro("bessel", "1", "1", "2", "40", n=4)
    assert filtro.tipo == "bessel"
    assert filtro.orden == 4
    assert _cerca(filtro.ap_real, "3.010299956639812", "1e-10")
    assert len(filtro.polos) == 4
    assert all(p.re < 0 for p in filtro.polos)
    # Bessel no promete el rechazo de Butterworth/Chebyshev a la misma
    # frecuencia; la verificación lo dice en vez de esconderlo.
    assert any(not ok and "fs" in nombre
               for nombre, ok, _detalle in filtro.verificacion)


# -- 2. topologías ---------------------------------------------------------

def test_sallen_key_del_ejemplo_del_temario():
    filtro = disena_filtro(
        "butterworth", "1023", "3.010299956639811952", "2046", "40",
        n=2, c="11e-9")
    etapa = filtro.etapas[0]
    assert etapa.topologia == "sallen-key"
    valores = etapa.magnitudes
    assert _cerca(valores["R1"], "10000.847731239515", "1e-9")
    assert _cerca(valores["R2"], valores["R1"], "1e-15")
    assert _cerca(valores["C1"], "22e-9", "1e-12")
    assert _cerca(valores["C2"], "11e-9", "1e-12")
    f0, q = _q_de_etapa(etapa)
    assert _cerca(f0, "1023", "1e-9")
    assert _cerca(q, "0.7071067811865475", "1e-9")


def test_mfb_para_q_alto_y_su_q_recuperada():
    # Chebyshev de orden 8, 1 dB: la última sección supera Q = 10 y va a MFB.
    filtro = disena_filtro("chebyshev1", "1000", "1", "2000", "40", n=8)
    mfb = [e for e in filtro.etapas if e.topologia == "mfb"]
    assert len(mfb) == 1
    etapa = mfb[0]
    assert etapa.q > Decimal("10")
    assert etapa.magnitudes["C1"] > etapa.magnitudes["C2"]
    f0, q = _q_de_etapa(etapa)
    assert _cerca(f0, etapa.f0, "1e-9")
    assert _cerca(q, etapa.q, "1e-9")


def test_las_etapas_se_ordenan_por_q_creciente():
    filtro = disena_filtro("chebyshev1", "1000", "1", "2000", "40", n=5)
    qs = [s.q for s in filtro.secciones if s.q is not None]
    assert qs == sorted(qs)


# -- 3. respuesta ----------------------------------------------------------

def test_bode_y_escalon_de_butterworth_de_orden_2():
    filtro = disena_filtro(
        "butterworth", "1000", "3.010299956639811952", "2000", "40", n=2)
    assert len(filtro.bode) == 25
    assert all(p.retardo_s >= 0 for p in filtro.bode)
    assert _cerca(filtro.ap_real, "3.010299956639812", "1e-10")
    assert filtro.metricas.final == Decimal("1")
    assert Decimal("3") < filtro.metricas.sobreimpulso_pct < Decimal("6")
    assert filtro.metricas.tiempo_subida is not None
    assert filtro.metricas.tiempo_asentamiento is not None
    assert filtro.metricas.tiempo_subida < filtro.metricas.tiempo_asentamiento


def test_gbw_se_compara_con_20_f0_q():
    alto = disena_filtro(
        "butterworth", "1000", "3.010299956639811952", "2000", "40",
        n=2, gbw="10e6")
    bajo = disena_filtro(
        "butterworth", "1000", "3.010299956639811952", "2000", "40",
        n=2, gbw="10e3")
    assert any(nombre.startswith("la GBW") and ok
               for nombre, ok, _detalle in alto.verificacion)
    assert any(nombre.startswith("la GBW") and not ok
               for nombre, ok, _detalle in bajo.verificacion)
    assert any(fila[0] == "GBW necesaria" for fila in alto.filas)


# -- 4. entradas y servicio ------------------------------------------------

def test_entradas_invalidas_del_dominio():
    for args in (
            ("butterworth", "2", "1", "1", "40"),   # fs <= fp
            ("butterworth", "1", "40", "2", "1"),   # As <= Ap
            ("desconocido", "1", "1", "2", "40")):
        with pytest.raises(EntradaInvalida):
            disena_filtro(*args)
    with pytest.raises(EntradaInvalida):
        disena_filtro("butterworth", "1", "1", "2", "40", n=0)


def _app():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


def test_el_servicio_acepta_unidades_y_devuelve_el_filtro():
    app = _app()
    vista = app.engineering.filtro(
        "butterworth", fp="1 kHz", ap_db="1 dB", fs="2 kHz",
        as_db="40 dB", n="", gbw="10 MHz", c="10 nF")
    assert vista.estado == "SOLVED"
    assert vista.tipo == "butterworth"
    assert vista.orden == 8
    assert vista.filas and vista.bode and vista.etapas
    assert vista.metricas is not None
    assert all(ok for _nombre, ok, _detalle in vista.verificacion)
    assert "filtro paso bajo" in vista.convencion


def test_el_servicio_declara_el_error_de_bessel_sin_orden():
    app = _app()
    vista = app.engineering.filtro(
        "bessel", fp="1 kHz", ap_db="1", fs="2 kHz", as_db="40", n="")
    assert vista.estado == "INVALID_INPUT"
    assert "Bessel" in vista.motivo
    mal = app.engineering.filtro(
        "butterworth", fp="1 kHz", ap_db="1", fs="2 kHz", as_db="40",
        n="2,5")
    assert mal.estado == "INVALID_INPUT"
    assert "entero" in mal.motivo


# -- 5. panel y botón ------------------------------------------------------

def test_el_panel_muestra_diseno_bode_y_verificacion(qtbot):
    from academic_core.ui.filtros import FiltroPanel

    filtro = disena_filtro(
        "butterworth", "1000", "3.010299956639811952", "2000", "40", n=2)
    panel = FiltroPanel()
    qtbot.addWidget(panel)
    panel.fijar(filtro)
    assert panel.tabla.rowCount() == len(filtro.filas)
    assert panel.bode.rowCount() == len(filtro.bode)
    assert panel.tabla.columnCount() == 4
    assert panel.bode.columnCount() == 4
    assert "✔" in panel.verificacion.text()
    assert "Escalón" in panel.verificacion.text()
    assert "filtro paso bajo" in panel.etiqueta.text()


def test_el_panel_muestra_el_motivo_cuando_no_se_puede(qtbot):
    from academic_core.ui.filtros import FiltroPanel

    class _Mala:
        estado = "INVALID_INPUT"
        motivo = "fs tiene que ser mayor que fp"

    panel = FiltroPanel()
    qtbot.addWidget(panel)
    panel.fijar(_Mala())
    assert panel.tabla.rowCount() == 0
    assert panel.bode.rowCount() == 0
    assert "fs" in panel.etiqueta.text()


def test_el_panel_de_ingenieria_ofrece_el_boton(qtbot):
    app = _app()
    from academic_core.ui.engineering import EngineeringPanel
    panel = EngineeringPanel(app)
    assert panel.btn_filtros.text().startswith("Filtros")
    assert "Bessel" in panel.btn_filtros.toolTip()
