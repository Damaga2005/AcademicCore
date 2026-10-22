# SPDX-License-Identifier: MIT
"""CI-9 (ola 9): los laseres de semiconductor (§9.7).

El motor del dominio resuelve, en aritmetica exacta ✓:

- la **cavidad de Fabry-Perot** ✓: ``λ[µm] = 2·n·L/m`` ✓ y
  ``Δλ = λ²/(2·n·L)`` ✓;
- la **condicion de umbral** ✓ (ganancia = perdidas ✓):
  ``Γ·g_th = α_i + α_m`` ✓ con ``α_m = ln(1/(R1·R2))/(2L)`` ✓;
- el **balance de portadores** en el umbral ✓
  (``η_i·I/(q·V) = N/τ`` ✓) → ``I_th = q·V·N_th/τ`` ✓;
- el **balance de fotones** ✓ → la **eficiencia diferencial** ✓
  (``η_d = η_i·α_m/(α_i+α_m)`` ✓) y la **pendiente** ✓
  (``dP/dI = η_d·(hc/λ)/q`` ✓), con la **L-I** ✓ ``P = dP/dI·(I − I_th)`` ✓.

Los oraculos son los del libro ✓: un laser de 300 µm con `n = 3,5` da
1,000 µm ✓ y 0,476 nm de separacion ✓, umbral 15,8 mA ✓, `η_d` 0,633 ✓ y
0,785 W/A ✓ (66 mW con 100 mA ✓).
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.optoelectronica import (
    modo_de_cavidad,
    separacion_modal,
    solve_laser,
)


def _cerca(valor, esperado, relativo="1e-8"):
    return abs(valor - Decimal(esperado)) <= abs(Decimal(esperado)) * Decimal(relativo)


def _laser(**cambios):
    """El laser del libro ✓, con los cambios que pida la prueba ✓."""
    valores = dict(
        n=Decimal("3.5"), L_um=Decimal("300"), m=Decimal("2100"),
        r1=Decimal("0.32"), r2=Decimal("0.32"), alpha_i=Decimal("10"),
        gamma=Decimal("0.3"), a_cm2=Decimal("2.5e-16"),
        n_tr=Decimal("1e18"), tau_s=Decimal("2e-9"), eta_i=Decimal("0.8"),
        w_um=Decimal("2"), d_um=Decimal("0.2"), i=Decimal("0.1"))
    valores.update(cambios)
    return solve_laser(**valores)


def test_el_modo_de_la_cavidad():
    # λ = 2·n·L/m ✓: con n = 3,5 ✓, L = 300 µm ✓ y m = 2100 ✓ → 1,000 µm ✓.
    assert modo_de_cavidad(Decimal("3.5"), Decimal("300"),
                           Decimal("2100")) == Decimal("1.0000000")
    # El doble de orden es la mitad de longitud de onda ✓.
    assert modo_de_cavidad(Decimal("3.5"), Decimal("300"),
                           Decimal("4200")) == Decimal("0.5000000")


def test_la_separacion_entre_modos():
    # Δλ = λ²/(2·n·L) ✓ = 1/(2·3,5·300) µm ✓ = 0,476 nm ✓.
    d = separacion_modal(Decimal("3.5"), Decimal("300"), Decimal("1"))
    assert _cerca(d * 1000, "0.4761904761", "1e-9")


def test_las_perdidas_del_espejo():
    # α_m = ln(1/(R1·R2))/(2L) ✓: 37,98 cm⁻¹ con R = 0,32 ✓ y L = 0,03 cm ✓.
    laser = _laser()
    assert _cerca(laser.alpha_m, "37.9811427729")
    # Con espejos perfectos no hay perdidas de espejo ✓.
    ideal = _laser(r1=Decimal("1"), r2=Decimal("1"))
    assert _cerca(ideal.alpha_m, "0", "1e-9") or abs(ideal.alpha_m) < Decimal("1e-30")


def test_la_condicion_de_umbral():
    # Γ·g_th = α_i + α_m ✓ → g_th = (10 + 37,98)/0,3 ✓ = 159,94 cm⁻¹ ✓.
    laser = _laser()
    assert _cerca(laser.g_th, "159.9371425764")
    # Con todo el confinamiento (Γ = 1 ✓) la ganancia necesaria es menor ✓.
    confinado = _laser(gamma=Decimal("1"))
    assert _cerca(confinado.g_th, "47.9811427729")


def test_la_corriente_de_umbral():
    # N_th = N_tr + g_th/a ✓ e I_th = q·V·N_th/τ ✓ = 15,8 mA ✓.
    laser = _laser()
    assert _cerca(laser.n_th, "1.6397485703e18", "1e-8")
    assert _cerca(laser.i_th, "0.0157630010")
    # El doble de vida media es la mitad de corriente de umbral ✓.
    lento = _laser(tau_s=Decimal("4e-9"))
    assert _cerca(lento.i_th, str(laser.i_th / 2), "1e-9")


def test_la_eficiencia_diferencial():
    # η_d = η_i·α_m/(α_i + α_m) ✓ = 0,8·37,98/47,98 ✓ = 0,633 ✓.
    assert _cerca(_laser().eta_d, "0.6332678311")


def test_la_pendiente_y_la_potencia_de_salida():
    # dP/dI = η_d·(hc/λ)/q ✓ = 0,633·1,24 V ✓ = 0,785 W/A ✓.
    laser = _laser()
    assert _cerca(laser.pendiente, "0.7851520443")
    # P = dP/dI·(I − I_th) ✓ = 66,1 mW con 100 mA ✓.
    assert _cerca(laser.potencia, "0.0661388519")
    assert laser.encendido


def test_por_debajo_del_umbral_no_hay_emision():
    # Sin emision estimulada la potencia de salida es nula ✓ (declarado ✓).
    laser = _laser(i=Decimal("0.010"))
    assert laser.potencia == 0
    assert not laser.encendido
    # En el umbral, justo, tampoco ✓.
    en_el_umbral = _laser(i=Decimal("0.0157630010"))
    assert en_el_umbral.potencia == 0


def test_un_laser_imposible_se_declara():
    for cambio in (dict(gamma=Decimal("1.5")), dict(r1=Decimal("1.2")),
                   dict(eta_i=Decimal("1.2")), dict(tau_s=Decimal("0")),
                   dict(m=Decimal("0")), dict(L_um=Decimal("0"))):
        with pytest.raises(EntradaInvalida):
            _laser(**cambio)


def test_el_servicio_aplana_la_vista():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()

    vista = app.engineering.laser("3.5", "300 um", "2100", "0.32", "0.32",
                                  "10", "0.3", "2.5e-16", "1e18", "2 ns",
                                  "0.8", "2 um", "0.2 um", "100 mA")
    assert vista.estado == "SOLVED", vista.motivo
    assert _cerca(vista.lam_um, "1")
    assert _cerca(vista.i_th, "0.0157630010")
    assert _cerca(vista.potencia, "0.0661388519")
    assert vista.encendido
    assert vista.convencion and vista.pasos


def test_el_servicio_declara_una_entrada_mala():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()

    malo = app.engineering.laser("3.5", "no es una longitud", "2100", "0.32",
                                 "0.32", "10", "0.3", "2.5e-16", "1e18",
                                 "2 ns", "0.8", "2 um", "0.2 um", "100 mA")
    assert malo.estado == "INVALID_INPUT"
    assert malo.motivo

    imposible = app.engineering.laser("3.5", "300 um", "2100", "0.32", "0.32",
                                      "10", "2", "2.5e-16", "1e18", "2 ns",
                                      "0.8", "2 um", "0.2 um", "100 mA")
    assert imposible.estado == "INVALID_INPUT"
    assert imposible.motivo


def test_el_panel_muestra_las_magnitudes(qtbot):
    from academic_core.ui.optoelectronica import LaserPanel

    panel = LaserPanel()
    qtbot.addWidget(panel)
    panel.fijar(_laser())
    assert panel.tabla.rowCount() == 9
    assert "Modo de la cavidad" in panel.tabla.item(0, 0).text()
    assert "Ganancia de umbral" in panel.tabla.item(3, 0).text()
    assert "Potencia de salida" in panel.tabla.item(8, 0).text()
    assert "por encima del umbral" in panel.etiqueta.text()


def test_el_panel_muestra_el_motivo_cuando_no_se_puede(qtbot):
    from academic_core.ui.optoelectronica import LaserPanel

    class _Mala:
        estado = "INVALID_INPUT"
        motivo = "el confinamiento es una fracción y no pasa de 1"

    panel = LaserPanel()
    qtbot.addWidget(panel)
    panel.fijar(_Mala())
    assert panel.tabla.rowCount() == 0
    assert "confinamiento" in panel.etiqueta.text()


def test_el_panel_de_ingenieria_ofrece_el_boton():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.engineering import EngineeringPanel
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    panel = EngineeringPanel(app)
    assert panel.btn_laser.text().startswith("Láser")
    assert panel.btn_laser.toolTip()
