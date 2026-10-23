# SPDX-License-Identifier: MIT
"""CI-9 (ola 11): la estabilidad del lazo realimentado (§10.8).

El motor del dominio resuelve, con el motor `control/` ya certificado:

- el **diagnóstico** (estable / marginal / inestable) con la tabla de
  **Routh-Hurwitz** de `1 + T(s) = 0`, contrastada con las **raíces** de
  `1 + T`;
- el **rango de K** y la **K crítica** por Routh, y la misma `K` crítica por
  el **cruce con el eje jω** (segundo camino independiente);
- los **márgenes** de fase y de ganancia con sus frecuencias de cruce;
- las **asíntotas, el centroide, las rupturas y los cruces** del LGR;
- el **escalón** (sobreimpulso y asentamiento) y su relación con `ζ` y con el
  margen de fase.

El oráculo es el del temario: `T(s) = 1000/[(1+s/ω1)(1+s/ω2)]`, `f1 = 1 kHz`
y `f2 = 1 MHz` ⇒ cruce a **786 kHz**, `MF ≈ 52°`, `ζ ≈ 0,52` y sobreimpulso
**≈ 15 %**; y el lazo de tres polos iguales, cuya `K` crítica es **8**.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.estabilidad import (
    DIAGNOSTICOS,
    solve_estabilidad,
)
from academic_core.domain.engineering.circuits.pasos import Traza
from academic_core.domain.engineering.math.logarithm import make_context
from academic_core.domain.engineering.math.trig import decimal_pi


def _lazo(**cambios):
    """El lazo del temario (§10.8): K = 1000, f1 = 1 kHz y f2 = 1 MHz."""
    valores = dict(k=Decimal("1000"), polos=(Decimal("1e3"), Decimal("1e6")))
    valores.update(cambios)
    return solve_estabilidad(**valores)


def _tercer_orden(k="1"):
    """Tres polos iguales en 1 kHz: la `K` crítica es exactamente 8."""
    return solve_estabilidad(k, ("1e3", "1e3", "1e3"))


def _cerca(valor, esperado, relativo="1e-9"):
    return abs(valor - Decimal(esperado)) <= abs(Decimal(esperado)) * Decimal(relativo)


# -- el ejemplo del temario -------------------------------------------------

def test_el_ejemplo_del_temario_es_estable():
    lazo = _lazo()
    assert lazo.diagnostico == "ESTABLE"
    assert lazo.estable
    assert lazo.diagnostico in DIAGNOSTICOS
    assert lazo.routh_veredicto == "STABLE"
    assert lazo.routh_cambios == 0


def test_el_cruce_cae_en_786_khz():
    # |T(jωc)| = 1 alrededor de 786 kHz (el spec dice «≈ 786 kHz»).
    lazo = _lazo()
    ctx = make_context()
    dos_pi = ctx.multiply(Decimal(2), decimal_pi(ctx))
    fc = ctx.divide(lazo.omega_cruce_ganancia, dos_pi)
    assert _cerca(fc, "786134", "1e-3")
    # Y el margen de fase es el del temario (≈ 52°).
    assert _cerca(lazo.margen_fase, "51.90019003", "1e-6")


def test_el_margen_de_fase_y_el_amortiguamiento_cuentan_lo_mismo():
    lazo = _lazo()
    # ζ de los polos ≈ 0,50; MF/100 ≈ 0,519: la relación MF ≈ 100·ζ es
    # aproximada y así se declara.
    assert _cerca(lazo.zeta, "0.5002499", "1e-6")
    assert _cerca(lazo.zeta_mf, "0.5190019", "1e-6")
    nombre, ok, detalle = lazo.verificacion[1]
    assert nombre == "margen de fase frente a ζ"
    assert ok, detalle


def test_el_escalon_comprueba_el_sobreimpulso():
    lazo = _lazo()
    # El especificado por el temario es ≈ 15 %; el medido es 16,28 % y el
    # teórico de ζ sale del mismo par de polos (coinciden al 1e-7).
    assert Decimal("15") < lazo.sobreimpulso < Decimal("17")
    assert _cerca(lazo.sobreimpulso, lazo.sobreimpulso_teorico, "1e-6")
    nombre, ok, detalle = lazo.verificacion[3]
    assert "sobreimpulso" in nombre
    assert ok, detalle
    assert lazo.asentamiento > 0


def test_routh_y_las_raices_coinciden():
    lazo = _lazo()
    nombre, ok, detalle = lazo.verificacion[0]
    assert nombre == "Routh frente a las raíces de 1+T"
    assert ok, detalle
    assert len(lazo.polos_cerrados) == 2


# -- la K crítica y el rango de K -------------------------------------------

def test_la_k_critica_del_tercer_orden_es_ocho():
    lazo = _tercer_orden()
    # (1+s/ω)³ + K = 0 es estable para 0 < K < 8.
    assert lazo.rango_k == ("0 < K < 8.000000000000000000000000001",)
    assert _cerca(lazo.k_critico, "8", "1e-20")
    # Y Bode da la misma K crítica (relativa 1e-12): segundo camino.
    assert _cerca(lazo.k_critico_bode, "8", "1e-9")
    nombre, ok, detalle = lazo.verificacion[2]
    assert nombre == "K crítica por Routh frente a Bode"
    assert ok, detalle


def test_el_cruce_con_el_eje_jw_da_la_frecuencia_de_oscilacion():
    lazo = _tercer_orden()
    assert len(lazo.cruces) == 1
    omega, k_critica = lazo.cruces[0]
    # Con tres polos en ω0, el cruce es ω0·√3 y la K crítica, 8.
    assert _cerca(omega, str(Decimal(1000) * Decimal(2) * decimal_pi(make_context())
                             * Decimal(3).sqrt()), "1e-6")
    assert _cerca(k_critica, "8", "1e-9")
    assert _cerca(lazo.margen_ganancia, "8", "1e-9")
    assert _cerca(lazo.margen_ganancia_db, "18.061799", "1e-6")


def test_pasada_la_k_critica_el_lazo_es_inestable():
    lazo = _tercer_orden(k="100")
    assert lazo.diagnostico == "INESTABLE"
    assert lazo.routh_veredicto == "UNSTABLE"
    assert lazo.routh_cambios == 2
    positivos = [re for re, _im in lazo.polos_cerrados
                 if Decimal(re) > 0]
    assert len(positivos) == 2
    assert lazo.sobreimpulso is None  # no se mide un escalón divergente


def test_un_cero_de_compensacion_quita_la_k_critica():
    # Un cero en la misma frecuencia que los polos deja un lazo de segundo
    # orden: ya no hay cruce con el eje jω ni K crítica finita (§10.8).
    con_cero = solve_estabilidad("1", ("1e3", "1e3", "1e3"), ("1e3",))
    assert con_cero.rango_k == ("0 < K < inf",)
    assert con_cero.k_critico is None
    assert con_cero.k_critico_bode is None
    assert con_cero.cruces == ()


# -- el LGR ----------------------------------------------------------------

def test_las_asintotas_del_lgr():
    lazo = _lazo()
    centroide_re, centroide_im, angulos = lazo.asintotas
    # Dos polos reales: centroide en su punto medio y asíntotas a ±90°.
    ctx = make_context()
    esperado = ctx.divide(
        ctx.add(ctx.multiply(Decimal(2) * decimal_pi(ctx), Decimal("1e3")),
                ctx.multiply(Decimal(2) * decimal_pi(ctx), Decimal("1e6"))),
        Decimal(-2))
    assert _cerca(Decimal(centroide_re), esperado, "1e-12")
    assert abs(Decimal(centroide_im)) < Decimal("1e-80")
    assert angulos == ("90", "270")


def test_la_ruptura_cae_entre_los_dos_polos():
    lazo = _lazo()
    assert lazo.rupturas
    punto, k = lazo.rupturas[0]
    ctx = make_context()
    pi = decimal_pi(ctx)
    w1 = ctx.multiply(Decimal(2), ctx.multiply(pi, Decimal("1e3")))
    w2 = ctx.multiply(Decimal(2), ctx.multiply(pi, Decimal("1e6")))
    esperado = ctx.divide(ctx.add(w1, w2), Decimal(-2))
    assert _cerca(Decimal(punto), esperado, "1e-12")
    assert Decimal(k) > 0


# -- guardas ---------------------------------------------------------------

def test_las_guardas_del_lazo():
    with pytest.raises(EntradaInvalida):
        solve_estabilidad("0", ("1e3",))
    with pytest.raises(EntradaInvalida):
        solve_estabilidad("-1", ("1e3",))
    with pytest.raises(EntradaInvalida):
        solve_estabilidad("1", ())
    with pytest.raises(EntradaInvalida):
        solve_estabilidad("1", ("0",))
    with pytest.raises(EntradaInvalida):
        solve_estabilidad("1", ("1e3",), ("1e3", "1e4"))


def test_la_traza_explica_los_pasos():
    traza = Traza()
    solve_estabilidad("1000", ("1e3", "1e6"), traza=traza)
    assert len(traza) == 8
    fases = [paso.fase for paso in traza.pasos]
    assert fases.count("SOLVE") == 6
    assert fases.count("VERIFY") == 1


def test_el_motor_es_determinista():
    uno = _lazo()
    otro = _lazo()
    assert uno.margen_fase == otro.margen_fase
    assert uno.k_critico_bode == otro.k_critico_bode
    assert uno.sobreimpulso == otro.sobreimpulso


# -- el servicio y la vista ------------------------------------------------

def test_el_servicio_resuelve_el_lazo_con_unidades():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()

    vista = app.engineering.estabilidad("1000", "1 kHz, 1 MHz")
    assert vista.estado == "SOLVED", vista.motivo
    assert vista.diagnostico == "ESTABLE"
    assert _cerca(vista.margen_fase, "51.90019003", "1e-6")
    assert vista.rango_k == ("0 < K < inf",)
    assert vista.pasos and vista.convencion
    assert vista.verificacion


def test_el_servicio_declara_una_entrada_mala():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()

    for k, polos, ceros in (
            ("0", "1 kHz", ""),
            ("1000", "", ""),
            ("1000", "0 Hz", ""),
            ("1000", "1 kHz", "1 kHz, 10 kHz")):
        vista = app.engineering.estabilidad(k, polos, ceros)
        assert vista.estado == "INVALID_INPUT", (k, polos, ceros)
        assert vista.motivo


# -- el panel y el botón ---------------------------------------------------

def test_el_panel_muestra_el_diagnostico_y_routh(qtbot):
    from academic_core.ui.estabilidad import EstabilidadPanel

    panel = EstabilidadPanel()
    qtbot.addWidget(panel)
    panel.fijar(_lazo())
    assert panel.tabla.rowCount() == 17
    assert panel.tabla.item(0, 0).text() == "Diagnóstico"
    assert panel.tabla.item(0, 1).text() == "ESTABLE"
    assert panel.tabla.item(2, 0).text().startswith("Routh")
    assert "STABLE" in panel.tabla.item(2, 1).text()
    assert panel.tabla.item(6, 0).text() == "Margen de fase"
    assert panel.tabla_routh.rowCount() == 3  # s², s¹, s⁰
    assert "✔" in panel.verificacion.text()
    assert "MF ≈ 100·ζ" in panel.etiqueta.text()


def test_el_panel_muestra_el_motivo_cuando_no_se_puede(qtbot):
    from academic_core.ui.estabilidad import EstabilidadPanel

    class _Mala:
        estado = "INVALID_INPUT"
        motivo = "T(s) necesita al menos un polo"

    panel = EstabilidadPanel()
    qtbot.addWidget(panel)
    panel.fijar(_Mala())
    assert panel.tabla.rowCount() == 0
    assert panel.tabla_routh.rowCount() == 0
    assert "al menos un polo" in panel.etiqueta.text()


def test_el_panel_de_ingenieria_ofrece_el_boton():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.engineering import EngineeringPanel
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    panel = EngineeringPanel(app)
    assert panel.btn_estabilidad.text().startswith("Estabilidad")
    assert panel.btn_estabilidad.toolTip()
