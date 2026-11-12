# SPDX-License-Identifier: MIT
"""§13.5 ola 5: el panel de control con las 3 vistas coordinadas
(``ui/control.py``).

El dominio F8-P1 ya produce todo lo que se dibuja: el lugar de las raíces y
los polos de lazo cerrado (``plots.sample_locus``), el escalón
(``plots.step_curve``), el Bode (``plots.bode_sweep``) y el Nyquist
(``plots.nyquist_curve``), la narrativa regla a regla (``locus_steps``), el
Routh del lazo cerrado (``routh_of_tf``) y los márgenes (``margins``). Esta ola
es solo el dibujo: ``mapea`` es la transformación pura de coordenadas, los
``pinta_*`` pintan sobre un ``QPainter`` y ``ControlPage`` ata el deslizador de
``K`` a las cuatro vistas.

Caso dorado (§13.10.4): ``L = K/(s(s+1)(s+2))`` → cruce ``ω = √2``, ``K = 6``;
lazo cerrado estable para ``0 < K < 6`` y marginal justo en ``K = 6`` (el motor
lo declara, aquí no se inventa ningún número).
"""

from __future__ import annotations

import math
import os
from decimal import Decimal

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QImage, QPainter, QPixmap

from academic_core.domain.circuits.control import plots as P
from academic_core.domain.circuits.control.errors import ControlStatus
from academic_core.domain.circuits.control.tf import make_tf
from academic_core.ui.control import (
    ControlPage, Lienzo, mapea, pinta_bode, pinta_escalon, pinta_nyquist,
    pinta_plano_s,
)


# ---------------------------------------------------------------------------
# Datos dorados (directamente del dominio; la UI no recalcula nada)
# ---------------------------------------------------------------------------

def _base():
    return make_tf(("1",), ("1", "3", "2", "0"))


def _sp(k="1"):
    return P.sample_locus(_base(), gain=Decimal(k))


def _esc(k="1"):
    return P.step_curve(_base(), Decimal(k))


def _bode():
    return P.bode_sweep(make_tf(("1",), ("1", "3", "2", "0")))


def _nyq():
    return P.nyquist_curve(make_tf(("1",), ("1", "3", "2", "0")))


def _imagen(ancho: int = 380, alto: int = 260) -> QImage:
    img = QImage(ancho, alto, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.white)
    return img


def _casi(valor, ref, tol) -> bool:
    return abs(float(valor) - float(ref)) <= float(tol)


# ---------------------------------------------------------------------------
# mapea (puro)
# ---------------------------------------------------------------------------

def test_mapea_las_esquinas():
    rect = QRectF(0, 0, 100, 50)
    # (xmin, ymin) -> abajo-izquierda; (xmax, ymax) -> arriba-derecha.
    assert mapea(rect, 0, 10, 0, 20, 0, 0) == (0.0, 50.0)
    assert mapea(rect, 0, 10, 0, 20, 10, 20) == (100.0, 0.0)


def test_mapea_invierte_la_y():
    rect = QRectF(10, 20, 200, 100)
    px_abajo = mapea(rect, -1, 1, -1, 1, 0.0, -1.0)
    px_arriba = mapea(rect, -1, 1, -1, 1, 0.0, 1.0)
    assert px_abajo[1] > px_arriba[1]      # +y hacia arriba
    assert px_abajo[0] == px_arriba[0]


def test_mapea_el_centro():
    rect = QRectF(0, 0, 100, 100)
    assert mapea(rect, 0, 10, 0, 10, 5, 5) == (50.0, 50.0)


# ---------------------------------------------------------------------------
# pinta_* sobre un QImage (con datos dorados y vacíos)
# ---------------------------------------------------------------------------

def test_pinta_plano_s_con_datos(qtbot):
    sp = _sp()
    img = _imagen()
    p = QPainter(img)
    pinta_plano_s(p, QRectF(0, 0, 380, 260), polos=sp.polos, ceros=sp.ceros,
                  ramas=sp.ramas, cerrado=sp.cerrado, cruces=sp.cruces, gain=sp.gain)
    p.end()
    assert not img.isNull()


def test_pinta_plano_s_vacio_no_rompe(qtbot):
    img = _imagen()
    p = QPainter(img)
    pinta_plano_s(p, QRectF(0, 0, 380, 260))
    p.end()
    assert not img.isNull()


def test_pinta_escalon_con_datos(qtbot):
    esc = _esc()
    img = _imagen()
    p = QPainter(img)
    pinta_escalon(p, QRectF(0, 0, 380, 260),
                  tiempos=esc.tiempos, valores=esc.valores)
    p.end()
    assert not img.isNull()


def test_pinta_escalon_vacio_no_rompe(qtbot):
    img = _imagen()
    p = QPainter(img)
    pinta_escalon(p, QRectF(0, 0, 380, 260))
    p.end()
    assert not img.isNull()


def test_pinta_bode_con_datos(qtbot):
    bo = _bode()
    img = _imagen()
    p = QPainter(img)
    pinta_bode(p, QRectF(0, 0, 380, 260), omega=bo.omega,
               magnitud_db=bo.magnitud_db, fase_deg=bo.fase_deg)
    p.end()
    assert not img.isNull()


def test_pinta_bode_vacio_no_rompe(qtbot):
    img = _imagen()
    p = QPainter(img)
    pinta_bode(p, QRectF(0, 0, 380, 260))
    p.end()
    assert not img.isNull()


def test_pinta_nyquist_con_datos_y_resaltado(qtbot):
    ny = _nyq()
    img = _imagen()
    p = QPainter(img)
    pinta_nyquist(p, QRectF(0, 0, 380, 260), puntos=ny.puntos,
                  marcador=ny.marcador, n=ny.n, p=ny.p, resaltado=len(ny.puntos) // 2)
    p.end()
    assert not img.isNull()


def test_pinta_nyquist_vacio_no_rompe(qtbot):
    img = _imagen()
    p = QPainter(img)
    pinta_nyquist(p, QRectF(0, 0, 380, 260))
    p.end()
    assert not img.isNull()


# ---------------------------------------------------------------------------
# Lienzo y ControlPage
# ---------------------------------------------------------------------------

def test_lienzo_construye_y_pinta(qtbot):
    lienzo = Lienzo()
    qtbot.addWidget(lienzo)
    assert lienzo.minimumSizeHint().width() > 0
    lienzo.set_pintor(lambda painter, rect: pinta_plano_s(painter, rect))
    pm = QPixmap(300, 200)
    lienzo.render(pm)
    assert not pm.isNull()
    assert callable(lienzo.pintor())


def test_control_page_construye(qtbot):
    page = ControlPage()
    qtbot.addWidget(page)
    assert page.presets.count() >= 2
    assert page.slider.maximum() > page.slider.minimum()
    for lienzo in (page.lienzo_s, page.lienzo_escalon, page.lienzo_bode,
                   page.lienzo_nyquist):
        assert isinstance(lienzo, Lienzo)


# ---------------------------------------------------------------------------
# Caso dorado coordinado
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def pagina(qapp):
    # Una sola página para todo el módulo: cada prueba fija la K que necesita.
    # (2026-11-12) Se destruye al acabar el módulo: si sobrevivía a la QApplication,
    # el intérprete abortaba al salir en ~1 de cada 3 pasadas («malloc_consolidate():
    # unaligned fastbin chunk detected», código 134, con todas las pruebas pasadas).
    from PySide6.QtCore import QCoreApplication, QEvent
    page = ControlPage()
    page.set_loop(("1",), ("1", "3", "2", "0"))
    yield page
    page.close()
    page.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def test_golden_cruce_en_k6(pagina):
    pagina.set_gain("6")
    sp = pagina.ultimo_splane
    assert sp is not None
    assert sp.status == ControlStatus.COMPLETED
    # El cruce con jω es (ω = √2, K = 6), idéntico al del motor.
    assert len(sp.cruces) == 1
    omega, ganancia = sp.cruces[0]
    assert _casi(omega, math.sqrt(2.0), 1e-6)
    assert _casi(ganancia, "6", 1e-6)
    # Los polos de lazo cerrado en K = 6 caen sobre ±j√2.
    assert sp.cerrado
    assert any(abs(float(re)) < 1e-6 and _casi(im, math.sqrt(2.0), 1e-6)
               for re, im in sp.cerrado)
    # El Nyquist del motor da un veredicto estable en el límite (n=0, p=0, z=0)
    # y el Bode/Nyquist abiertos sí tienen datos.
    assert pagina.ultimo_nyquist.estable
    assert "estable" in pagina.veredicto.text()
    assert pagina.ultimo_bode.omega
    assert pagina.ultimo_nyquist.puntos
    # El escalón de lazo cerrado, marginal, se declara en vez de inventarse.
    assert pagina.ultimo_escalon.status != ControlStatus.COMPLETED


def test_veredicto_estable_y_vistas_coordinadas(pagina):
    pagina.set_gain("1")
    # La ganancia 1 cae dentro de 0 < K < 6: Routh del lazo cerrado estable.
    assert pagina.ultimo_routh is not None
    assert pagina.ultimo_routh.verdict == "STABLE"
    assert "STABLE" in pagina.veredicto.text()
    # Las tres vistas coordinadas tienen datos para la misma K.
    assert pagina.ultimo_escalon.valores           # no vacío
    assert pagina.ultimo_bode.omega                # no vacío
    assert pagina.ultimo_nyquist.puntos            # no vacío


def test_en_el_limite_el_motor_lo_declara(pagina):
    # En K = 6 el lazo cerrado es marginal: el escalón se declara, no se inventa.
    pagina.set_gain("6")
    assert pagina.ultimo_escalon.status != ControlStatus.COMPLETED
    assert pagina.ultimo_escalon.valores == ()
    assert "marginal" in pagina.ultimo_escalon.detail.lower()


def test_mover_k_actualiza_los_polos_cerrados(pagina):
    pagina.set_gain("1")
    antes = list(pagina.ultimo_splane.cerrado)
    pagina.set_gain("2")
    despues = list(pagina.ultimo_splane.cerrado)
    assert antes and despues
    assert antes != despues          # los polos de lazo cerrado se mueven con K
    # Todos los polos cerrados son los del motor a la K mostrada.
    assert pagina.ultimo_splane.gain == str(Decimal("2"))


def test_denominador_invalido_se_declara(pagina):
    pagina.set_loop(("1",), ("1", "oops"))
    texto = pagina.veredicto.text().lower()
    assert "invalid" in texto                    # el estado del motor, tal cual
    assert pagina.lienzo_s.pintor() is None      # el lienzo queda en blanco
    assert pagina.ultimo_splane is None
    # Se puede recuperar un estado válido sin excepción.
    pagina.set_loop(("1",), ("1", "3", "2", "0"))
    pagina.set_gain("1")
    assert pagina.ultimo_splane is not None


# ---------------------------------------------------------------------------
# Panel «Ver el paso»
# ---------------------------------------------------------------------------

def test_panel_pasos_lista_las_reglas(pagina):
    pagina.set_gain("1")
    pasos = pagina.ultimo_pasos
    assert pasos is not None
    reglas = [paso.regla for paso in pasos.steps]
    assert reglas[:3] == ["ramas", "simetria", "eje_real"]
    texto = pagina.panel_pasos.toPlainText()
    for regla in ("ramas", "asintotas", "ruptura", "cruce_jw", "modulo"):
        assert regla in texto


def test_panel_pasos_oculto_sigue_calculando(pagina):
    assert not pagina.boton_pasos.isChecked()
    pagina.set_gain("1")
    assert pagina.ultimo_splane is not None
    assert pagina.panel_pasos.toPlainText()          # computa aunque esté oculto
    pagina.boton_pasos.setChecked(True)
    assert pagina.panel_pasos.isVisibleTo(pagina)
    pagina.boton_pasos.setChecked(False)
    assert not pagina.panel_pasos.isVisibleTo(pagina)
