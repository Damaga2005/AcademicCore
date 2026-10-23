# SPDX-License-Identifier: MIT
"""CI-9 (ola 7): materiales optoelectronicos y LED (§9.7).

El motor del dominio resuelve, en aritmetica exacta ✓:

- la **longitud de onda** del gap ``λ[µm] = 1,24/Eg[eV]`` ✓, que es
  ``hc/(q·Eg)`` con las constantes exactas ✓ (el 1,24 del libro es su forma
  redondeada ✓);
- los **saltos de banda** de una heterounion por la regla de Anderson ✓
  (``ΔEc = |χ1 − χ2|`` ✓, ``ΔEv = |(χ1+Eg1) − (χ2+Eg2)|`` ✓), con la
  **comprobacion de rango** que pide el §9.7 ✓ (``ΔEc + ΔEv = ΔEg`` ✓);
- el **potencial interno** ``q·Vbi = Eg1 − (χ1 − χ2) − δ1 − δ2`` ✓, que en una
  homounion se reduce a la formula clasica ``Eg − δ1 − δ2`` ✓;
- el **LED**: ``η_int = τ_nr/(τ_r + τ_nr)`` ✓, ``η_ext = η_int·extracción`` ✓,
  ``P = η_ext·(I_F/q)·Eg`` ✓ y ``R = (Vs − V_F)/I_F`` ✓.

Los oraculos son la fisica del libro ✓ (GaAs 870 nm ✓, AlGaAs/GaAs 0,33 y
0,044 eV ✓, 6,47 mW con 20 mA ✓).
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.optoelectronica import (
    LAMBDA_UM_EV,
    LAMBDA_UM_EV_LIBRO,
    energia_de_gap,
    heterounion,
    longitud_de_onda,
    solve_led,
    voltaje_termico,
)

UN_MILLON = Decimal(1_000_000)


def _cerca(valor, esperado, relativo):
    return abs(valor - esperado) <= abs(esperado) * relativo


def test_el_uno_coma_dos_cuatro_del_libro_sale_de_las_constantes_exactas():
    # hc/q = 1,239841984... eV·µm ✓: el 1,24 del libro es esa constante
    # redondeada a tres cifras ✓ (se declara ✓).
    assert _cerca(LAMBDA_UM_EV, Decimal("1.239841984"), Decimal("1e-9"))
    assert abs(LAMBDA_UM_EV - LAMBDA_UM_EV_LIBRO) / LAMBDA_UM_EV < Decimal("1.5e-4")


def test_la_longitud_de_onda_de_los_materiales_conocidos():
    # Silicio (1,12 eV) infrarrojo cercano ✓, GaAs (1,424 eV) 870 nm ✓ y GaN
    # (2,7 eV) azul ✓.
    assert _cerca(longitud_de_onda(Decimal("1.12")), Decimal("1.107001771725"),
                  Decimal("1e-10"))
    assert _cerca(longitud_de_onda(Decimal("1.424")), Decimal("0.870675550795"),
                  Decimal("1e-10"))
    assert _cerca(longitud_de_onda(Decimal("2.7")), Decimal("0.459200734938"),
                  Decimal("1e-10"))


def test_la_vuelta_del_gap_a_la_longitud_de_onda_cierra():
    # La ida y la vuelta cierran con el error de redondeo del contexto (50
    # cifras ✓), no con aproximaciones del modelo ✓.
    for eg in ("0.7", "1.12", "1.424", "2.7", "3.4"):
        assert _cerca(energia_de_gap(longitud_de_onda(Decimal(eg))),
                      Decimal(eg), Decimal("1e-45"))


def test_los_saltos_de_banda_de_algaas_sobre_gaas():
    # Al(0,3)Ga(0,7)As (Eg 1,798 eV, χ 3,74 eV) sobre GaAs (1,424 eV,
    # 4,07 eV): ΔEc = 0,33 eV ✓ y ΔEv = 0,044 eV ✓ — los del libro ✓.
    union = heterounion(Decimal("1.798"), Decimal("3.74"), Decimal("1.424"),
                        Decimal("4.07"))
    assert union.d_ec == Decimal("0.33")
    assert union.d_ev == Decimal("0.044")
    assert union.d_eg == Decimal("0.374")


def test_la_comprobacion_de_rango_del_spec_cierra_exacta():
    # ΔEc + ΔEv = ΔEg ✓ (el §9.7 lo pide de forma explicita ✓).
    union = heterounion(Decimal("1.798"), Decimal("3.74"), Decimal("1.424"),
                        Decimal("4.07"))
    assert union.comprobacion == 0
    assert union.d_ec + union.d_ev == union.d_eg


def test_la_homounion_reduce_el_potencial_a_la_formula_clasica():
    # Sin salto de banda (ΔEc = 0 ✓): q·Vbi = Eg − δ1 − δ2 ✓.
    union = heterounion(Decimal("1.12"), Decimal("4.05"), Decimal("1.12"),
                        Decimal("4.05"), delta1=Decimal("0.2"),
                        delta2=Decimal("0.2"))
    assert union.d_ec == 0
    assert union.d_ev == 0
    assert union.vbi == Decimal("0.72")


def test_el_potencial_interno_de_la_heterounion():
    # q·Vbi = Eg1 − (χ1 − χ2) − δ1 − δ2 ✓ = 1,798 + 0,33 − 0,4 ✓.
    union = heterounion(Decimal("1.798"), Decimal("3.74"), Decimal("1.424"),
                        Decimal("4.07"), delta1=Decimal("0.2"),
                        delta2=Decimal("0.2"))
    assert union.vbi == Decimal("1.728")


def test_una_heterounion_que_no_reparte_el_gap_se_declara():
    # Si los dos saltos van en el mismo sentido, ΔEc + ΔEv ≠ ΔEg y el modelo
    # no aplica ✓: se declara, no se aproxima ✓.
    with pytest.raises(EntradaInvalida):
        heterounion(Decimal("2.0"), Decimal("4.2"), Decimal("1.0"),
                    Decimal("3.9"))
    with pytest.raises(EntradaInvalida):
        heterounion(Decimal("0"), Decimal("4.0"), Decimal("1.0"),
                    Decimal("4.1"))
    with pytest.raises(EntradaInvalida):
        longitud_de_onda(Decimal("0"))


def test_las_eficiencias_del_led():
    # τ_r = 10 ns ✓ y τ_nr = 100 ns ✓ → η_int = 100/110 ✓ y con extracción
    # 0,25 → η_ext = 0,2272... ✓.
    led = solve_led(Decimal("1.424"), Decimal("10e-9"), Decimal("100e-9"),
                    Decimal("0.25"), Decimal("20e-3"), Decimal("2"),
                    Decimal("5"))
    assert _cerca(led.eta_int, Decimal("0.9090909090"), Decimal("1e-9"))
    assert _cerca(led.eta_ext, Decimal("0.2272727272"), Decimal("1e-9"))


def test_la_potencia_optica_y_la_resistencia_limitadora_del_led():
    # P = η_ext·(I/q)·Eg = 6,47 mW ✓ y R = (5 − 2)/20 mA = 150 Ω ✓.
    led = solve_led(Decimal("1.424"), Decimal("10e-9"), Decimal("100e-9"),
                    Decimal("0.25"), Decimal("20e-3"), Decimal("2"),
                    Decimal("5"))
    assert _cerca(led.potencia, Decimal("6.472727e-3"), Decimal("1e-6"))
    assert led.r_limitadora == Decimal("150")
    assert _cerca(led.lam_um, Decimal("0.87067555"), Decimal("1e-8"))


def test_un_led_imposible_se_declara():
    with pytest.raises(EntradaInvalida):
        solve_led(Decimal("1.424"), Decimal("10e-9"), Decimal("100e-9"),
                  Decimal("0.25"), Decimal("20e-3"), Decimal("5"),
                  Decimal("5"))
    with pytest.raises(EntradaInvalida):
        solve_led(Decimal("1.424"), Decimal("10e-9"), Decimal("100e-9"),
                  Decimal("1.5"), Decimal("20e-3"), Decimal("2"),
                  Decimal("5"))
    with pytest.raises(EntradaInvalida):
        solve_led(Decimal("1.424"), Decimal("0"), Decimal("100e-9"),
                  Decimal("0.25"), Decimal("20e-3"), Decimal("2"),
                  Decimal("5"))


def test_el_voltaje_termico_a_trescientos_kelvin():
    # VT = k·T/q = 25,852 mV ✓ (el valor de los calculos del laboratorio ✓).
    assert _cerca(voltaje_termico(), Decimal("0.025852"), Decimal("1e-4"))


def test_el_servicio_aplana_las_dos_vistas():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()

    union = app.engineering.heterounion("1.798", "3.74", "1.424", "4.07",
                                        "0.2", "0.2")
    assert union.estado == "SOLVED", union.motivo
    assert union.d_ec == Decimal("0.33")
    assert union.comprobacion == 0
    assert union.vbi == Decimal("1.728")
    assert union.convencion

    led = app.engineering.led("1.424", "10 ns", "100 ns", "0.25", "20 mA",
                              "2 V", "5 V")
    assert led.estado == "SOLVED", led.motivo
    assert led.r_limitadora == Decimal("150")
    assert _cerca(led.potencia, Decimal("6.472727e-3"), Decimal("1e-6"))
    assert led.convencion


def test_el_servicio_declara_una_entrada_mala():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()

    malo = app.engineering.heterounion("1.798", "3.74", "1.424", "4.07",
                                       "no es un nivel", "0.2")
    assert malo.estado == "INVALID_INPUT"
    assert malo.motivo

    imposible = app.engineering.led("1.424", "10 ns", "100 ns", "0.25",
                                    "20 mA", "9 V", "5 V")
    assert imposible.estado == "INVALID_INPUT"
    assert imposible.motivo


def test_los_paneles_muestran_las_magnitudes(qtbot):
    from academic_core.ui.optoelectronica import HeterounionPanel, LedPanel

    union = heterounion(Decimal("1.798"), Decimal("3.74"), Decimal("1.424"),
                        Decimal("4.07"), delta1=Decimal("0.2"),
                        delta2=Decimal("0.2"))
    panel = HeterounionPanel()
    qtbot.addWidget(panel)
    panel.fijar(union)
    assert panel.tabla.rowCount() == 5
    assert "ΔEc" in panel.tabla.item(0, 0).text()
    assert panel.tabla.item(3, 0).text().startswith("Comprobación")
    assert "ΔEc + ΔEv = ΔEg" in panel.etiqueta.text()

    led = solve_led(Decimal("1.424"), Decimal("10e-9"), Decimal("100e-9"),
                    Decimal("0.25"), Decimal("20e-3"), Decimal("2"),
                    Decimal("5"))
    panel_led = LedPanel()
    qtbot.addWidget(panel_led)
    panel_led.fijar(led)
    assert panel_led.tabla.rowCount() == 5
    assert "Longitud de onda" in panel_led.tabla.item(0, 0).text()
    assert "1,24/Eg" in panel_led.etiqueta.text()


def test_los_paneles_muestran_el_motivo_cuando_no_se_puede(qtbot):
    from academic_core.ui.optoelectronica import HeterounionPanel, LedPanel

    class _Mala:
        estado = "INVALID_INPUT"
        motivo = "la fuente no supera la tensión del LED"

    panel = HeterounionPanel()
    qtbot.addWidget(panel)
    panel.fijar(_Mala())
    assert panel.tabla.rowCount() == 0
    assert "no supera" in panel.etiqueta.text()

    panel_led = LedPanel()
    qtbot.addWidget(panel_led)
    panel_led.fijar(_Mala())
    assert panel_led.tabla.rowCount() == 0
    assert "no supera" in panel_led.etiqueta.text()


def test_el_panel_de_ingenieria_ofrece_los_botones():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.engineering import EngineeringPanel
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    panel = EngineeringPanel(app)
    assert panel.btn_heterounion.text().startswith("Heterounión")
    assert panel.btn_led.text().startswith("LED")
    assert panel.btn_heterounion.toolTip() and panel.btn_led.toolTip()
