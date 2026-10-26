# SPDX-License-Identifier: MIT
"""CI-9 (ola 15): transitorio, FFT y Monte Carlo de los osciladores (10.10).

La verificación es un segundo camino: no copia la fórmula de diseño. Para los
osciladores con lazo se usa ``control.response``; para las formas de relajación
se generan los tramos exactos y se transforman con ``dsp.fft``. El Monte Carlo
es sembrado y perturba las componentes de la fórmula, no el circuito completo.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.osciladores import (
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
from academic_core.domain.engineering.circuits.osciladores_verificacion import (
    monte_carlo,
    verifica_oscilador,
)


def _cerca(valor, esperado, relativo="1e-6") -> bool:
    if valor is None:
        return False
    return (abs(Decimal(valor) - Decimal(esperado))
            <= abs(Decimal(esperado)) * Decimal(relativo))


# -- 1. sinusoidales: transitorio y FFT -------------------------------------


def test_wien_transitorio_y_fft():
    osc = disena_wien("10000", "16e-9", "10000")
    assert osc.lazo is not None
    ver = verifica_oscilador(osc, muestras=256, mc_muestras=40)
    assert ver.tipo == "wien"
    assert _cerca(ver.f_cruces, osc.f0, "1e-6")
    assert _cerca(ver.f_fft, ver.f_cruces, "1e-12")
    assert ver.error_cruces is not None
    assert abs(ver.error_cruces) < Decimal("1e-6")
    assert ver.thd_fft is not None and ver.thd_fft < Decimal("1e-3")
    assert ver.thd_teorica == 0
    assert ver.montecarlo is not None
    assert all(ok for _n, ok, _d in ver.verificacion)


def test_cuadratura_transitorio_y_fft():
    osc = disena_cuadratura("10000", "10e-9")
    ver = verifica_oscilador(osc, muestras=256, mc_muestras=40)
    assert _cerca(ver.f_cruces, osc.f0, "1e-6")
    assert ver.thd_fft is not None and ver.thd_fft < Decimal("1e-3")
    assert ver.montecarlo is not None


def test_desfase_rc_transitorio_y_fft():
    osc = disena_desfase_rc("10000", "10e-9")
    ver = verifica_oscilador(osc, muestras=256, mc_muestras=40)
    assert _cerca(ver.f_cruces, osc.f0, "1e-6")
    assert ver.thd_fft is not None and ver.thd_fft < Decimal("1e-3")
    # El Monte Carlo de desfase RC tiene que usar la raíz de 6, no 1/(2πRC).
    assert _cerca(ver.montecarlo.media, osc.f0, "0.02")


# -- 2. relajación: tramos exactos, cruces y FFT ----------------------------


def test_schmitt_transitorio_y_fft():
    osc = disena_schmitt("10000", "10e-9", "10000", "10000", "15")
    ver = verifica_oscilador(osc, muestras=256, mc_muestras=40)
    assert _cerca(ver.f_cruces, osc.f0, "1e-12")
    assert ver.thd_fft is not None
    assert ver.thd_teorica is not None
    assert abs(ver.thd_fft - ver.thd_teorica) < Decimal("0.03")
    assert len(ver.armonicos_fft) >= 3
    assert ver.armonicos_fft[0][0] == 1


def test_triangular_transitorio_y_fft():
    osc = disena_triangular("10000", "10e-9", "10000", "10000", "15")
    ver = verifica_oscilador(osc, muestras=256, mc_muestras=40)
    assert _cerca(ver.f_cruces, osc.f0, "1e-12")
    assert abs(ver.thd_fft - ver.thd_teorica) < Decimal("0.01")
    assert ver.armonicos_fft[0][0] == 1


def test_555_astable_transitorio_y_fft():
    osc = disena_555_astable("4700", "10000", "10e-9", "5")
    ver = verifica_oscilador(osc, muestras=256, mc_muestras=40)
    assert _cerca(ver.f_cruces, osc.f0, "1e-12")
    assert ver.thd_fft is not None and ver.thd_teorica is not None
    assert abs(ver.thd_fft - ver.thd_teorica) < Decimal("0.03")
    assert ver.armonicos_fft[0][0] == 1


def test_555_monostable_comprueba_el_pulso_y_no_inventa_fft():
    osc = disena_555_monostable("10000", "10e-6")
    ver = verifica_oscilador(osc, mc_muestras=40)
    assert ver.pulso == osc.periodo
    assert ver.f_cruces is None
    assert ver.f_fft is None
    assert ver.thd_fft is None
    assert any("pulso" in nombre for nombre, _ok, _d in ver.verificacion)


# -- 3. RF y cristal: polos y transitorio (ola 32), Monte Carlo sí ----------


def test_rf_y_cristal_se_verifican_por_polos_y_transitorio():
    """Ola 32: antes se declaraba «sin transitorio»; ahora hay dos caminos."""
    casos = (
        disena_colpitts("10e-6", "1e-9", "1e-9", "10", "1000"),
        disena_hartley("100e-6", "100e-6", "100e-12", "0", "10", "1000"),
        disena_cristal("1e-3", "0.01e-12", "1e-12", "10"),
    )
    for osc in casos:
        ver = verifica_oscilador(osc, mc_muestras=40)
        nombres = {n for n, _ok, _d in ver.verificacion}
        assert all(ok for _n, ok, _d in ver.verificacion), ver.verificacion
        assert ver.f_fft is None
        assert ver.montecarlo is not None
        assert _cerca(ver.montecarlo.media, osc.f0, "0.05")
        if osc.tipo == "cristal":
            assert ver.f_cruces is None and "sin transitorio" in ver.motivo
            assert "fs es la frecuencia natural con los terminales en corto" in nombres
            assert "el Q de los polos con Rs coincide con ωs·Ls/Rs" in nombres
        else:
            assert ver.f_cruces is not None
            assert _cerca(ver.f_cruces, osc.f0, "1e-4")
            assert "el arranque que dice la condición es el que dan los polos" in nombres


# -- 4. Monte Carlo: semilla, histograma y errores --------------------------


def test_monte_carlo_es_reproducible_y_el_histograma_suma():
    osc = disena_wien("10000", "16e-9", "10000")
    a = monte_carlo(osc, muestras=80, semilla=123, tolerancia="0.05")
    b = monte_carlo(osc, muestras=80, semilla=123, tolerancia="0.05")
    assert a.media == b.media
    assert a.desviacion == b.desviacion
    assert a.histograma == b.histograma
    assert sum(cuentas for _centro, cuentas in a.histograma) == a.muestras
    assert a.muestras == 80
    assert Decimal(0) <= a.dentro_5 <= Decimal(1)
    assert a.minimo <= a.media <= a.maximo


def test_monte_carlo_con_otra_semilla_cambia_la_muestra():
    osc = disena_wien("10000", "16e-9", "10000")
    a = monte_carlo(osc, muestras=40, semilla=1)
    b = monte_carlo(osc, muestras=40, semilla=2)
    assert a.media != b.media


def test_monte_carlo_rechaza_semilla_y_tolerancia_invalidas():
    osc = disena_wien("10000", "16e-9", "10000")
    for semilla in (-1, True, 1.5, "3"):
        with pytest.raises(EntradaInvalida):
            monte_carlo(osc, muestras=10, semilla=semilla)
    with pytest.raises(EntradaInvalida):
        monte_carlo(osc, muestras=10, tolerancia="0")
    with pytest.raises(EntradaInvalida):
        monte_carlo(osc, muestras=10, tolerancia="1")


def test_verificacion_rechaza_fft_no_potencia_de_dos():
    osc = disena_wien("10000", "16e-9", "10000")
    with pytest.raises(EntradaInvalida):
        verifica_oscilador(osc, muestras=100)


# -- 5. servicio y panel ----------------------------------------------------


def test_servicio_y_panel_de_verificacion():
    from PySide6.QtWidgets import QApplication

    from academic_core.application.engineering import EngineeringService
    from academic_core.ui.osciladores import OsciladorPanel

    class _StubRepo:
        pass

    app = QApplication.instance() or QApplication([])
    servicio = EngineeringService(_StubRepo())
    vista = servicio.verifica_oscilador("wien", mc_muestras="40")
    assert vista.estado == "SOLVED"
    assert vista.f_cruces is not None
    assert vista.mc_media is not None
    assert vista.filas
    panel = OsciladorPanel()
    panel.fijar(servicio.oscilador("wien"))
    panel.fijar_verificacion(vista)
    assert panel.verif_tabla.rowCount() == len(vista.filas)
    assert panel.chequeos.rowCount() == len(vista.verificacion)
    assert panel.mc_tabla.rowCount() == len(vista.mc_histograma)
    assert app is not None


def test_servicio_de_verificacion_declara_tipo_invalido():
    from academic_core.application.engineering import EngineeringService

    class _StubRepo:
        pass

    vista = EngineeringService(_StubRepo()).verifica_oscilador("no-existe")
    assert vista.estado == "INVALID_INPUT"
    assert "desconocido" in vista.motivo
