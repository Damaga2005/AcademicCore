# SPDX-License-Identifier: MIT
"""CI-9 (ola 10): la realimentacion negativa (§10.7).

El motor del dominio resuelve, en aritmetica exacta ✓:

- la **clasificacion de la topologia** ✓ — lo que se muestrea en la salida
  (tension o corriente ✓) y lo que se resta en la entrada (serie o
  paralelo ✓) — con el nombre del temario ✓;
- las **ecuaciones** ✓: ``T = Aβ`` ✓, ``Af = A/(1+T)`` ✓, la ganancia ideal
  ``1/β`` ✓ y el **error** frente a ella ✓;
- la **desensibilizacion** ``1/(1+T)`` ✓, que es el mismo factor que reduce
  la distorsion y el ruido interno ✓;
- las **impedancias** ✓ con ``×(1+T)`` o ``÷(1+T)`` segun la conexion ✓ y
  el **ancho de banda** ``×(1+T)`` ✓.

El oraculo es el del libro ✓: ``A = 10⁵`` ✓ y ``β = 0,01`` ✓ dan
``T = 1000`` ✓, ``Af = 99,90`` ✓ (ideal 100 ✓) y un error del **0,1 %** ✓.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.realimentacion import (
    MEZCLAS,
    MUESTREOS,
    TOPOLOGIAS,
    clasificar_topologia,
    solve_realimentacion,
)


def _lazo(**cambios):
    """El lazo del libro ✓ (A = 10⁵ ✓, β = 0,01 ✓), con los cambios pedidos ✓."""
    valores = dict(a=Decimal("1e5"), beta=Decimal("0.01"), mezcla="serie",
                   muestreo="tension", ri=Decimal("10000"),
                   ro=Decimal("1000"), bw=Decimal("10000"))
    valores.update(cambios)
    return solve_realimentacion(**valores)


def _cerca(valor, esperado, relativo="1e-20"):
    return abs(valor - Decimal(esperado)) <= abs(Decimal(esperado)) * Decimal(relativo)


# -- la clasificacion ------------------------------------------------------

def test_las_cuatro_topologias_del_temario():
    # Las cuatro combinaciones ✓ y sus nombres ✓ (mezcla-muestreo ✓).
    assert clasificar_topologia("serie", "tension") == "serie-paralelo"
    assert clasificar_topologia("paralelo", "tension") == "paralelo-paralelo"
    assert clasificar_topologia("serie", "corriente") == "serie-serie"
    assert clasificar_topologia("paralelo", "corriente") == "paralelo-serie"
    # Y son exactamente las cuatro declaradas ✓.
    vistas = {clasificar_topologia(m, s) for m in MEZCLAS for s in MUESTREOS}
    assert vistas == set(TOPOLOGIAS)


def test_el_nombre_dice_que_se_muestrea_y_que_se_resta():
    # La tension se toma en **paralelo** con la carga ✓ y la corriente en
    # **serie** con ella ✓: el nombre del temario lo refleja ✓.
    assert _lazo().nombre == "serie-paralelo (tension-tension)"
    assert _lazo(muestreo="corriente").nombre == "serie-serie (transconductancia)"
    assert _lazo(mezcla="paralelo").nombre == "paralelo-paralelo (transresistencia)"
    assert (_lazo(mezcla="paralelo", muestreo="corriente").nombre
            == "paralelo-serie (corriente-corriente)")


def test_una_topologia_que_no_existe_se_declara():
    with pytest.raises(EntradaInvalida):
        clasificar_topologia("mixta", "tension")
    with pytest.raises(EntradaInvalida):
        clasificar_topologia("serie", "potencia")


# -- las ecuaciones --------------------------------------------------------

def test_el_ejemplo_canonico_del_temario():
    # T = A·β = 10⁵·0,01 = 1000 ✓; Af = 10⁵/1001 = 99,90 ✓; ideal 1/β = 100 ✓.
    lazo = _lazo()
    assert lazo.t == Decimal("1000")
    assert _cerca(lazo.af, "99.9000999000999000999001", "1e-18")
    assert lazo.af_ideal == Decimal("100")
    # El error es del 0,1 % ✓.
    assert _cerca(lazo.error, "0.000999000999000999", "1e-12")
    assert _cerca(lazo.error * 100, "0.0999", "1e-3")


def test_la_desensibilizacion_es_uno_sobre_uno_mas_t():
    # dAf/Af = dA/(A·(1+T)) ✓: con T = 1000 ✓ el factor es 1/1001 ✓.
    lazo = _lazo()
    assert _cerca(lazo.sensibilidad,
                  "0.000999000999000999000999000999000999", "1e-30")
    assert _cerca(lazo.sensibilidad, str(Decimal(1) / Decimal(1001)))
    # Mas ganancia de lazo ⇒ menos sensibilidad ✓ (monotona ✓).
    mas = _lazo(beta=Decimal("0.1"))
    assert mas.sensibilidad < lazo.sensibilidad
    assert mas.error < lazo.error


def test_el_lazo_tiene_que_ser_negativo():
    # Aβ > 0 ✓ es la condicion de realimentacion negativa ✓.
    with pytest.raises(EntradaInvalida):
        _lazo(a=Decimal("-1e5"))
    with pytest.raises(EntradaInvalida):
        _lazo(a=Decimal("0"))
    with pytest.raises(EntradaInvalida):
        _lazo(beta=Decimal("0"))


def test_las_impedancias_por_topologia():
    # Con T = 1000 ✓, 1+T = 1001 ✓, Ri = 10 kΩ ✓ y Ro = 1 kΩ ✓:
    #   serie-paralelo  (tension-tension)     Rif ×1001 ✓, Rof ÷1001 ✓
    #   paralelo-paralelo (transresistencia)  Rif ÷1001 ✓, Rof ÷1001 ✓
    #   serie-serie      (transconductancia)  Rif ×1001 ✓, Rof ×1001 ✓
    #   paralelo-serie   (corriente-corriente) Rif ÷1001 ✓, Rof ×1001 ✓
    factores = {
        "serie-paralelo": ("10010000", "0.999000999000999"),
        "paralelo-paralelo": ("9.99000999000999", "0.999000999000999"),
        "serie-serie": ("10010000", "1001000"),
        "paralelo-serie": ("9.99000999000999", "1001000"),
    }
    for mezcla in MEZCLAS:
        for muestreo in MUESTREOS:
            lazo = _lazo(mezcla=mezcla, muestreo=muestreo)
            rif, rof = factores[lazo.topologia]
            assert _cerca(lazo.rif, rif, "1e-12"), lazo.topologia
            assert _cerca(lazo.rof, rof, "1e-12"), lazo.topologia


def test_la_impedancia_es_exacta():
    # 10 kΩ·1001 = 10 010 000 Ω ✓, sin redondear ✓.
    assert _lazo().rif == Decimal("10010000")
    assert _lazo(muestreo="corriente").rof == Decimal("1001000")
    # Y 1 kΩ/1001 ✓ es el valor exacto de la division ✓.
    assert _cerca(_lazo().rof,
                  str(Decimal(1) / Decimal(1001) * Decimal(1000)), "1e-25")


def test_el_ancho_de_banda_se_multiplica_por_uno_mas_t():
    # BWf = BW·(1+T) ✓ = 10 kHz·1001 = 10,01 MHz ✓ (con A de un polo ✓).
    lazo = _lazo()
    assert lazo.bw_f == Decimal("10010000")
    # Sin ancho de banda no se inventa ✓: la columna queda vacia ✓.
    assert _lazo(bw=None).bw_f is None


def test_las_magnitudes_opcionales_se_pueden_omitir():
    # El lazo se estudia sin impedancias ni BW ✓: quedan a None ✓.
    lazo = _lazo(ri=None, ro=None, bw=None)
    assert lazo.rif is None and lazo.rof is None and lazo.bw_f is None
    assert lazo.t == Decimal("1000")  # (las ganancias siguen ✓)
    # Y la traza explica cada paso ✓.
    assert len(lazo.pasos) == 9
    assert lazo.convencion


# -- el servicio y la vista ------------------------------------------------

def test_el_servicio_resuelve_el_lazo():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()

    vista = app.engineering.realimentacion("1e5", "0.01", "serie", "tension",
                                           "10000", "1000", "10000")
    assert vista.estado == "SOLVED", vista.motivo
    assert vista.topologia == "serie-paralelo"
    assert _cerca(vista.af, "99.9000999000999000999001", "1e-18")
    assert vista.rif == Decimal("10010000")
    assert vista.pasos and vista.convencion


def test_el_servicio_declara_una_entrada_mala():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()

    malo = app.engineering.realimentacion("no es un numero", "0.01",
                                          "serie", "tension")
    assert malo.estado == "INVALID_INPUT" and malo.motivo

    positivo = app.engineering.realimentacion("1e5", "0.01", "serie",
                                              "tension")
    assert positivo.estado == "SOLVED"
    assert positivo.rif is None and positivo.rof is None


def test_el_panel_muestra_las_magnitudes(qtbot):
    from academic_core.ui.realimentacion import RealimentacionPanel

    panel = RealimentacionPanel()
    qtbot.addWidget(panel)
    panel.fijar(_lazo())
    assert panel.tabla.rowCount() == 11
    assert panel.tabla.item(0, 0).text() == "Topología"
    assert "serie-paralelo" in panel.tabla.item(0, 1).text()
    assert "Ganancia realimentada" in panel.tabla.item(4, 0).text()
    assert "Impedancia de entrada" in panel.tabla.item(8, 0).text()
    assert "1/(1+T)" in panel.etiqueta.text()


def test_el_panel_muestra_el_motivo_cuando_no_se_puede(qtbot):
    from academic_core.ui.realimentacion import RealimentacionPanel

    class _Mala:
        estado = "INVALID_INPUT"
        motivo = "la realimentacion debe ser negativa (Aβ > 0)"

    panel = RealimentacionPanel()
    qtbot.addWidget(panel)
    panel.fijar(_Mala())
    assert panel.tabla.rowCount() == 0
    assert "negativa" in panel.etiqueta.text()


def test_el_panel_de_ingenieria_ofrece_el_boton():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.engineering import EngineeringPanel
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    panel = EngineeringPanel(app)
    assert panel.btn_realimentacion.text().startswith("Realimentación")
    assert panel.btn_realimentacion.toolTip()
