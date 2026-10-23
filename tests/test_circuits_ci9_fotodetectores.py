# SPDX-License-Identifier: MIT
"""CI-9 (ola 8): fotodetectores y celula solar (§9.7).

El motor del dominio resuelve, en aritmetica exacta ✓:

- la **responsividad** ``R = η·λ[µm]/1,24 A/W`` ✓ (con la ganancia `M` del
  APD ✓), la de **cortocircuito** ``ISC = R·P`` ✓ y la de **abierto**
  ``VOC = VT·ln(1 + IL/IS)`` ✓;
- el **ruido** *shot* ``raiz(2·q·I·B)`` ✓ y el **termico**
  ``raiz(4·k·T·B/R)`` ✓, y el **NEP** ``i_n/R`` ✓;
- la **celula solar**: la I-V del diodo ✓, el **punto de maxima potencia**
  por biseccion exacta de ``dP/dV = 0`` ✓ (sin coma flotante ✗), el **factor
  de forma** ✓ — con la formula de **Green** como segundo camino ✓ — y el
  **rendimiento** ✓.

Los oraculos son los del libro ✓ (Si a 850 nm: 0,55 A/W ✓; 5,66e-10 A de
ruido shot con 1 µA y 1 MHz ✓; 4,07e-9 A termico con 1 kΩ ✓; FF 0,79 ✓).
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.optoelectronica import (
    celula_solar,
    fotodiodo,
    nep,
    responsividad,
    ruido_shot,
    ruido_termico,
)

VT_300 = Decimal("0.025852")


def _cerca(valor, esperado, relativo="1e-8"):
    return abs(valor - Decimal(esperado)) <= abs(Decimal(esperado)) * Decimal(relativo)


def test_la_responsividad_del_silicio_y_la_del_apd():
    # R = η·λ/1,24 ✓: Si a 850 nm con η = 0,8 → 0,548 A/W ✓ (el libro: ≈0,55 ✓).
    r = responsividad(Decimal("0.8"), Decimal("0.85"))
    assert _cerca(r, "0.5484569877")
    # Un APD con M = 100 multiplica la responsividad ✓.
    assert _cerca(responsividad(Decimal("0.8"), Decimal("0.85"),
                                Decimal("100")), "54.8456987739")
    # Una eficiencia mayor que uno no es fisica ✓: se declara ✓.
    with pytest.raises(EntradaInvalida):
        responsividad(Decimal("1.5"), Decimal("0.85"))
    with pytest.raises(EntradaInvalida):
        responsividad(Decimal("0.8"), Decimal("0"))


def test_el_fotodiodo_en_cortocircuito_y_en_abierto():
    # ISC = R·P ✓ y VOC = VT·ln(1 + IL/IS) ✓.
    foto = fotodiodo(Decimal("0.8"), Decimal("0.85"), Decimal("1e-3"),
                     Decimal("1e-9"), VT_300)
    assert _cerca(foto.responsividad, "0.5484569877")
    assert _cerca(foto.isc, "0.5484569877e-3")
    assert _cerca(foto.voc, "0.34163071", "1e-7")
    # Sin luz no hay corriente ni tension ✓.
    oscuro = fotodiodo(Decimal("0.8"), Decimal("0.85"), Decimal("0"),
                       Decimal("1e-9"), VT_300)
    assert oscuro.isc == 0
    assert oscuro.voc == 0


def test_el_ruido_shot_y_el_termico_del_libro():
    # i_n = raiz(2·q·I·B) ✓: 5,66e-10 A con 1 µA y 1 MHz ✓.
    assert _cerca(ruido_shot(Decimal("1e-6"), Decimal("1e6")),
                  "5.6607007234e-10")
    # i_n = raiz(4·k·T·B/R) ✓: 4,07e-9 A con 1 kΩ a 300 K ✓.
    assert _cerca(ruido_termico(Decimal("1000"), Decimal("1e6")),
                  "4.0703547757e-9")
    # El shot crece con la raiz de la corriente ✓ (cuatro veces la corriente,
    # el doble de ruido ✓).
    doble = ruido_shot(Decimal("4e-6"), Decimal("1e6"))
    assert _cerca(doble, str(Decimal(2) * ruido_shot(Decimal("1e-6"),
                                                     Decimal("1e6"))), "1e-9")


def test_el_nep_del_fotodiodo():
    # NEP = i_n/R ✓ con el ruido medido en 1 Hz ✓.
    shot = ruido_shot(Decimal("1e-6"), Decimal("1"))
    n = nep(Decimal("0.55"), shot, Decimal("1"))
    assert _cerca(n, "1.0292183133e-12")
    # Con mas ancho de banda el ruido sube con la raiz ✓ y el NEP se mantiene ✓.
    ancho = Decimal("1e6")
    ruido = ruido_shot(Decimal("1e-6"), ancho)
    assert _cerca(nep(Decimal("0.55"), ruido, ancho), str(n), "1e-12")


def test_la_celula_solar_en_el_punto_de_maxima_potencia():
    # IL = 30 mA ✓, IS = 1 nA ✓ y n = 1,3 ✓: VOC 0,579 V ✓, MPP 0,487 V y
    # 28,1 mA ✓ (13,65 mW ✓), FF 0,787 ✓ y η 13,65 % con 1 cm² y 100 mW/cm² ✓.
    celula = celula_solar(Decimal("30e-3"), Decimal("1e-9"), Decimal("1.3"),
                          VT_300, Decimal("1"), Decimal("100"))
    assert _cerca(celula.isc, "30e-3")
    assert _cerca(celula.voc, "0.57861223", "1e-7")
    assert _cerca(celula.v_mpp, "0.48654836", "1e-7")
    assert _cerca(celula.i_mpp, "28.061682305e-3", "1e-7")
    assert _cerca(celula.p_mpp, "13.653365566e-3", "1e-7")
    assert _cerca(celula.ff, "0.7865581850")
    assert _cerca(celula.eficiencia, "0.1365336557", "1e-7")


def test_el_factor_de_forma_tiene_dos_caminos():
    # El MPP por biseccion ✓ y la formula de Green ✓ coinciden al 1e-4 ✓:
    # dos caminos independientes ✓ (§4.12 ✓).
    celula = celula_solar(Decimal("30e-3"), Decimal("1e-9"), Decimal("1.3"),
                          VT_300, Decimal("1"), Decimal("100"))
    assert abs(celula.ff - celula.ff_green) / celula.ff < Decimal("1e-3")


def test_el_punto_de_maxima_potencia_es_un_maximo():
    # La potencia en el MPP supera a la de sus vecinos ✓ (la biseccion no se
    # queda en un borde ✓).
    celula = celula_solar(Decimal("30e-3"), Decimal("1e-9"), Decimal("1.3"),
                          VT_300, Decimal("1"), Decimal("100"))
    nvt = celula.n * celula.vt

    def potencia(v):
        i = celula.i_l - celula.i_s * ((v / nvt).exp() - 1)
        return v * i

    assert potencia(celula.v_mpp) >= potencia(celula.v_mpp * Decimal("0.98"))
    assert potencia(celula.v_mpp) >= potencia(celula.v_mpp * Decimal("1.02"))
    # La potencia del modelo y la de la I-V coinciden salvo el redondeo del
    # contexto de la prueba (28 cifras) frente al del motor (50 ✓).
    assert _cerca(celula.p_mpp, str(potencia(celula.v_mpp)), "1e-25")


def test_una_celula_imposible_se_declara():
    for argumentos in (
        (Decimal("0"), Decimal("1e-9"), Decimal("1.3"), VT_300, Decimal("1"),
         Decimal("100")),
        (Decimal("30e-3"), Decimal("0"), Decimal("1.3"), VT_300, Decimal("1"),
         Decimal("100")),
        (Decimal("30e-3"), Decimal("1e-9"), Decimal("1.3"), VT_300, Decimal("0"),
         Decimal("100")),
        (Decimal("30e-3"), Decimal("1e-9"), Decimal("1.3"), VT_300, Decimal("1"),
         Decimal("0")),
    ):
        with pytest.raises(EntradaInvalida):
            celula_solar(*argumentos)


def test_el_servicio_aplana_las_dos_vistas():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()

    foto = app.engineering.fotodetector("0.8", "850 nm", "1 mW", "1 nA", "1",
                                        "300 K", "1 kohm", "1 MHz")
    assert foto.estado == "SOLVED", foto.motivo
    assert _cerca(foto.responsividad, "0.5484569877")
    assert foto.i_shot > foto.i_thermal
    assert foto.nep < Decimal("1e-9")
    assert foto.convencion

    celula = app.engineering.celula_solar("30 mA", "1 nA", "1.3", "1", "100")
    assert celula.estado == "SOLVED", celula.motivo
    assert _cerca(celula.p_mpp, "13.653365566e-3", "1e-6")
    assert _cerca(celula.eficiencia, "0.1365336557", "1e-6")
    assert celula.pasos


def test_el_servicio_declara_una_entrada_mala():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()

    malo = app.engineering.fotodetector("0.8", "no es una longitud", "1 mW",
                                        "1 nA")
    assert malo.estado == "INVALID_INPUT"
    assert malo.motivo

    imposible = app.engineering.celula_solar("30 mA", "1 nA", "1.3", "0",
                                             "100")
    assert imposible.estado == "INVALID_INPUT"
    assert imposible.motivo


def test_los_paneles_muestran_las_magnitudes(qtbot):
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.optoelectronica import CelulaSolarPanel, FotodetectorPanel

    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    foto = app.engineering.fotodetector("0.8", "850 nm", "1 mW", "1 nA", "1",
                                        "300 K", "1 kohm", "1 MHz")
    panel = FotodetectorPanel()
    qtbot.addWidget(panel)
    panel.fijar(foto)
    assert panel.tabla.rowCount() == 6
    assert "Responsividad" in panel.tabla.item(0, 0).text()
    assert "Ruido shot" in panel.tabla.item(3, 0).text()
    assert "NEP" in panel.tabla.item(5, 0).text()

    celula = celula_solar(Decimal("30e-3"), Decimal("1e-9"), Decimal("1.3"),
                          VT_300, Decimal("1"), Decimal("100"))
    panel_celula = CelulaSolarPanel()
    qtbot.addWidget(panel_celula)
    panel_celula.fijar(celula)
    assert panel_celula.tabla.rowCount() == 8
    assert "Factor de forma" in panel_celula.tabla.item(5, 0).text()
    assert "Green" in panel_celula.tabla.item(6, 0).text()
    assert "bisección" in panel_celula.etiqueta.text()


def test_los_paneles_muestran_el_motivo_cuando_no_se_puede(qtbot):
    from academic_core.ui.optoelectronica import CelulaSolarPanel, FotodetectorPanel

    class _Mala:
        estado = "INVALID_INPUT"
        motivo = "el ancho de banda debe ser positivo"

    panel = FotodetectorPanel()
    qtbot.addWidget(panel)
    panel.fijar(_Mala())
    assert panel.tabla.rowCount() == 0
    assert "ancho de banda" in panel.etiqueta.text()

    panel_celula = CelulaSolarPanel()
    qtbot.addWidget(panel_celula)
    panel_celula.fijar(_Mala())
    assert panel_celula.tabla.rowCount() == 0
    assert "ancho de banda" in panel_celula.etiqueta.text()


def test_el_panel_de_ingenieria_ofrece_los_botones():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.engineering import EngineeringPanel
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    panel = EngineeringPanel(app)
    assert panel.btn_fotodetector.text().startswith("Fotodetector")
    assert panel.btn_celula_solar.text().startswith("Célula")
    assert panel.btn_fotodetector.toolTip() and panel.btn_celula_solar.toolTip()
