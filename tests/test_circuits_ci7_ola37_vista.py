# SPDX-License-Identifier: MIT
"""CI-7 ola 37 (§8.9.1, §8.9.3): vista del osciloscopio — lin/log, carriles
apilados con eje de tiempo enlazado, carril digital y marcadores de evento.

Oráculos: los de ``test_circuits_ci7_ola37_carriles`` para el dominio; aquí la
vista se comprueba contra el modelo que se le pasa (senoide de 1 kHz, 1 V,
con flancos conocidos en forma cerrada) y contra la geometría pura del núcleo.
"""

from __future__ import annotations

import math
import os
from decimal import Decimal as D

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from academic_core.domain.circuits.lab.model import ScopeChannelData, ScopeData
from academic_core.ui.scope import MAX_EVENTOS, ScopePlot


def _canal(nombre, f=1000.0, a=1.0, n=801, tf=0.004, desfase=0.0):
    t = tuple(D(k) * D(str(tf)) / (n - 1) for k in range(n))
    v = tuple(D(repr(a * math.sin(2 * math.pi * f * float(x) + desfase))) for x in t)
    return ScopeChannelData(nombre, t, v, v, v, tuple(False for _ in t), "V")


def _scope(n_canales=2):
    return ScopeData(tuple(_canal(f"c{i + 1}", a=1.0 + i, desfase=0.3 * i)
                           for i in range(n_canales)), (D(0), D("0.004")))


@pytest.fixture
def w(qtbot):
    p = ScopePlot()
    qtbot.addWidget(p)
    p.fijar(_scope())
    return p


def _elige(caja, dato):
    caja.setCurrentIndex(caja.findData(dato))


def test_por_defecto_sigue_superpuesto_y_lineal(w):
    assert w.pila.currentIndex() == 0 and w._carriles == []
    assert not w.grafica.ejes.x_log and not w.grafica.ejes.y_log
    assert len(w.grafica.curvas) == 2 and w.grafica.marcadores == ()


def test_apilado_hace_un_carril_por_canal_con_su_curva(w):
    _elige(w.disposicion, "apilado")
    assert w.pila.currentIndex() == 1 and len(w._carriles) == 2
    assert [len(c.curvas) for c in w._carriles] == [1, 1]
    assert [c.curvas[0].nombre for c in w._carriles] == ["c1", "c2"]
    # los datos exactos son los de cada canal
    assert w._carriles[1].curvas[0].puntos[100][1] == _scope().channels[1].coupled[100]
    _elige(w.disposicion, "superpuesto")
    assert w.pila.currentIndex() == 0 and w._carriles == []


def test_apilado_con_cuatro_canales_y_digital(qtbot):
    p = ScopePlot()
    qtbot.addWidget(p)
    p.fijar(_scope(4))
    _elige(p.disposicion, "apilado")
    p.digital.setChecked(True)
    assert len(p._carriles) == 5                    # 4 analógicos + 1 digital
    assert p._carriles[-1].curvas[0].nombre == "digital"
    assert p._carriles[-1].ejes.etiqueta_izq == "digital"


def test_el_zoom_de_un_carril_se_copia_a_los_demas_y_a_la_principal(w):
    _elige(w.disposicion, "apilado")
    vistas = []
    w.vista_cambiada.connect(vistas.append)
    w._carriles[0].rueda(1)
    assert w._carriles[0].zoom == pytest.approx(1.2)
    assert w._carriles[1].zoom == w.grafica.zoom == w._carriles[0].zoom
    assert vistas and vistas[-1] == w._carriles[0].vista_x()
    w._carriles[1].desplazar(30)
    assert w._carriles[0].desplazamiento == w._carriles[1].desplazamiento
    w._carriles[1].reiniciar_vista()
    assert (w._carriles[0].zoom, w._carriles[0].desplazamiento) == (1.0, 0.0)
    # la geometría pura de los dos carriles muestra el mismo tramo de tiempo
    assert w._carriles[0].trazo().eje_x == w._carriles[1].trazo().eje_x


def test_el_zoom_se_conserva_al_repintar(w):
    _elige(w.disposicion, "apilado")
    w._carriles[0].rueda(1)
    w.fijar(*w._ultimo)
    assert w._carriles[1].zoom == pytest.approx(1.2)


def test_digital_superpuesto_va_en_el_eje_derecho_fijo(w):
    w.digital.setChecked(True)
    dig = [c for c in w.grafica.curvas if c.nombre == "digital"][0]
    assert dig.eje == "der"
    assert w.grafica.ejes.y_der_min == D("-0.25") and w.grafica.ejes.y_der_max == D("1.5")
    assert {y for _, y in dig.puntos} == {0, 1}
    # senoide de 1 kHz, 1 V, 4 ms, canal 1: umbral automático = punto medio de
    # las muestras (≈ 0); los cruces de 0 caen en k·0,5 ms (forma cerrada)
    assert abs(w.digital_ab.alto) < D("1e-3")
    flancos = [float(x) for x, _ in w.digital_ab.flancos if x > D("1e-5")]
    assert flancos[:6] == pytest.approx([0.0005 * k for k in range(1, 7)], abs=2e-5)
    tipos = [t for x, t in w.digital_ab.flancos if x > D("1e-5")]
    assert tipos[:4] == ["baja", "sube", "baja", "sube"]
    assert "flanco(s)" in w.etiqueta_carriles.text()


def test_digital_con_umbral_e_histeresis_a_mano(w):
    w.digital.setChecked(True)
    w.umbral_digital.setText("0,5")
    w.histeresis_digital.setText("0.2")
    w.umbral_digital.editingFinished.emit()
    res = w.digital_ab
    assert (res.alto, res.bajo) == (D("0.5"), D("0.3"))
    # ↑ al alcanzar 0,5 V: sin(2π·1000·t) = 0,5 → t = 1/12 ms
    assert float(res.flancos[0][0]) == pytest.approx(1 / 12000, abs=2e-6)
    assert res.flancos[0][1] == "sube"
    # y el ↓ al alcanzar 0,3 V por la bajada: t = (180° − asin(0,3))/360° ms
    assert float(res.flancos[1][0]) == pytest.approx(
        (math.pi - math.asin(0.3)) / (2 * math.pi) / 1000, abs=2e-6)


def test_digital_con_datos_malos_lo_dice_y_no_se_cae(w):
    w.digital.setChecked(True)
    w.umbral_digital.setText("abc")
    w.umbral_digital.editingFinished.emit()
    assert w.digital_ab is None and "no válidos" in w.etiqueta_carriles.text()
    w.umbral_digital.setText("0")
    w.histeresis_digital.setText("-1")
    w.histeresis_digital.editingFinished.emit()
    assert w.digital_ab is None and "no válidos" in w.etiqueta_carriles.text()
    w.histeresis_digital.setText("NaN")
    w.histeresis_digital.editingFinished.emit()
    assert w.digital_ab is None


def test_eventos_de_la_senoide(w):
    w.eventos.setChecked(True)
    ev = w.eventos_ab
    baja = sorted(float(e.x) for e in ev if e.tipo == "baja")
    assert baja == pytest.approx([0.0005, 0.0015, 0.0025, 0.0035], abs=2e-6)
    assert len(w.grafica.marcadores) == len(ev)
    assert {m.etiqueta.split()[0] for m in w.grafica.marcadores} >= {"↓", "máx", "mín"}
    assert f"eventos: {len(ev)}" in w.etiqueta_carriles.text()


def test_los_eventos_se_acotan_y_se_dice(qtbot):
    p = ScopePlot()
    qtbot.addWidget(p)
    # ruido rápido: miles de cruces
    n = 4001
    t = tuple(D(k) / 1000 for k in range(n))
    v = tuple(D(1 if k % 2 else -1) for k in range(n))
    p.fijar(ScopeData((ScopeChannelData("c1", t, v, v, v, tuple(False for _ in t), "V"),),
                      (D(0), D(4))))
    p.eventos.setChecked(True)
    assert len(p.eventos_ab) > MAX_EVENTOS
    assert len(p.grafica.marcadores) == MAX_EVENTOS
    assert f"primeros {MAX_EVENTOS}" in p.etiqueta_carriles.text()


def test_eventos_apilado_solo_en_el_carril_del_canal_de_los_cursores(w):
    _elige(w.disposicion, "apilado")
    w.canal_cursores.setCurrentIndex(1)
    w.eventos.setChecked(True)
    assert w._carriles[0].marcadores == () and len(w._carriles[1].marcadores) > 0


def test_log_filtra_lo_no_positivo_y_lo_dice(w):
    _elige(w.escala_y, True)
    assert w.grafica.ejes.y_log
    for c in w.grafica.curvas:
        assert all(y > 0 for _, y in c.puntos) and 0 < len(c.puntos) < 801
    assert "punto(s) ≤ 0" in w.etiqueta_carriles.text()
    # la geometría pura no aplasta nada contra el borde: todo lo pintado es > 0
    tr = w.grafica.trazo()
    assert not tr.vacio and tr.eje_izq[0] > 0
    # la tabla de datos y el modelo del dominio conservan los puntos
    assert len(w._puntos_cursores()) == 801
    _elige(w.escala_y, False)
    assert len(w.grafica.curvas[0].puntos) == 801
    assert w.etiqueta_carriles.text() == ""


def test_log_en_el_tiempo_omite_t_cero(w):
    _elige(w.escala_x, True)
    assert w.grafica.ejes.x_log
    assert all(x > 0 for c in w.grafica.curvas for x, _ in c.puntos)
    assert len(w.grafica.curvas[0].puntos) == 800


def test_log_sin_ningun_positivo_no_revienta(qtbot):
    p = ScopePlot()
    qtbot.addWidget(p)
    t = tuple(D(k) / 100 for k in range(5))
    v = tuple(D(-1) for _ in t)
    p.fijar(ScopeData((ScopeChannelData("c1", t, v, v, v, (False,) * 5, "V"),), (D(0), D("0.04"))))
    _elige(p.escala_y, True)
    assert p.grafica.curvas[0].puntos == ()
    p.grafica.trazo()          # no lanza


def test_apilado_con_log_filtra_en_cada_carril(w):
    _elige(w.disposicion, "apilado")
    _elige(w.escala_y, True)
    assert all(y > 0 for c in w._carriles for cu in c.curvas for _, y in cu.puntos)
    assert all(c.ejes.y_log for c in w._carriles)
