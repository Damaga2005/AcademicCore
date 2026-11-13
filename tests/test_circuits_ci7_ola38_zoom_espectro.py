# SPDX-License-Identifier: MIT
"""CI-7 ola 38 (§8.9.3): zoom sincronizado v(t) + espectro.

Oráculos (no son el código probado):

* ``recorta``: selección por fuerza bruta con ``Fraction``.
* Espectro del tramo visible: una señal de **dos mitades** conocidas (200 Hz en
  la primera, 600 Hz en la segunda). El pico del espectro del tramo visible tiene
  que estar en la frecuencia de ese tramo (a ± Δf = fs/N), y el de la otra
  mitad tiene que quedar muy por debajo.
"""

from __future__ import annotations

import math
import os
from decimal import Decimal as D
from fractions import Fraction as F

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.ventana_tiempo import recorta


# -- dominio -------------------------------------------------------------------
@pytest.mark.parametrize("lo,hi", [(0, 99), (10, 20), (10.5, 20.5), (-5, 3), (95, 200),
                                   (None, 7), (42, None), (None, None), (30, 30)])
def test_recorta_contra_fuerza_bruta(lo, hi):
    ts = tuple(D(k) for k in range(100))
    vs = tuple(D(k * k) for k in range(100))
    lo_d = None if lo is None else D(str(lo))
    hi_d = None if hi is None else D(str(hi))
    esperado = [k for k in range(100)
                if (lo is None or F(k) >= F(str(lo))) and (hi is None or F(k) <= F(str(hi)))]
    t, v, motivo = recorta(ts, vs, lo_d, hi_d, minimo=2)
    if len(esperado) < 2:
        assert t is None and v is None and "muestra" in motivo
        return
    assert [int(x) for x in t] == esperado and [int(y) for y in v] == [k * k for k in esperado]
    assert motivo == ""


def test_recorta_extremos_inclusivos_y_orden_de_lo_hi():
    ts = tuple(D(k) for k in range(20))
    t, _, _ = recorta(ts, ts, 5, 9, minimo=2)
    assert t[0] == 5 and t[-1] == 9 and len(t) == 5
    t2, _, _ = recorta(ts, ts, 9, 5, minimo=2)      # lo > hi: se intercambian
    assert t2 == t


def test_recorta_pocas_muestras_y_errores():
    ts = tuple(D(k) for k in range(20))
    t, v, motivo = recorta(ts, ts, 5, 9)            # 5 < 8 por defecto
    assert t is None and v is None and "5 muestra" in motivo and "al menos 8" in motivo
    with pytest.raises(EntradaInvalida):
        recorta(ts, ts[:-1], 0, 5)
    with pytest.raises(EntradaInvalida):
        recorta(ts, ts, 0, 5, minimo=1)
    with pytest.raises(EntradaInvalida):
        recorta(ts, ts, 0.5, 5)                     # float
    with pytest.raises(EntradaInvalida):
        recorta(ts, ts, "NaN", 5)
    assert recorta((), (), 0, 1) == (None, None, "el tramo visible solo tiene 0 muestra(s); "
                                                   "hacen falta al menos 8")


# -- vista del espectro ----------------------------------------------------------
FS, N = 2560, 256                   # Δf = 10 Hz; 0,1 s; N = TOPO_ESPECTRO (sin diezmar)


def _dos_mitades():
    t = tuple(D(k) / FS for k in range(N))
    v = tuple(D(repr(math.sin(2 * math.pi * (200 if k < N // 2 else 600) * k / FS)))
              for k in range(N))
    return t, v


def _pico(curva):
    f, y = max(curva.puntos, key=lambda p: p[1])
    return float(f), float(y)


def _y_en(curva, f0):
    """Amplitud (dB) del bin más cercano a f0."""
    f, y = min(curva.puntos, key=lambda p: abs(float(p[0]) - f0))
    return float(y)


@pytest.fixture
def esp(qtbot):
    from academic_core.ui.spectrum import SpectrumPlot
    p = SpectrumPlot()
    qtbot.addWidget(p)
    p.ventana.setCurrentText("hann")
    p.fijar_onda(*_dos_mitades())
    return p


def test_sin_zoom_se_ven_las_dos_frecuencias(esp):
    c = esp.grafica.curvas[0]
    assert _y_en(c, 200) > -20 and _y_en(c, 600) > -20
    assert esp.etiqueta_tramo.text() == ""


def test_el_espectro_sigue_al_tramo_visible(esp):
    # primera mitad: 0 … 49,95 ms → solo 1 kHz
    esp.fijar_vista((0, 0.0497))
    c = esp.grafica.curvas[0]
    f, y = _pico(c)
    assert f == pytest.approx(200, abs=2 * 20) and y > -10
    assert _y_en(c, 600) < y - 40
    assert "tramo visible" in esp.etiqueta_tramo.text() and "de 256 muestras" in esp.etiqueta_tramo.text()
    # segunda mitad: solo 3 kHz
    esp.fijar_vista((0.05, 0.0999))
    c = esp.grafica.curvas[0]
    f, y = _pico(c)
    assert f == pytest.approx(600, abs=2 * 20) and _y_en(c, 200) < y - 40
    # reiniciar la vista (None) vuelve a las dos frecuencias
    esp.fijar_vista(None)
    assert _y_en(esp.grafica.curvas[0], 200) > -20 and _y_en(esp.grafica.curvas[0], 600) > -20


def test_resolucion_del_tramo_es_la_de_su_longitud(esp):
    # Δf = fs/N del tramo: con 128 muestras, 20 Hz (lo dice la etiqueta del RBW)
    esp.fijar_vista((0, 0.0497))
    assert float(esp.espectro.delta_f) == pytest.approx(20.0, rel=1e-3)


def test_si_no_sigue_el_zoom_lo_ignora(esp):
    esp.sigue_zoom.setChecked(False)
    esp.fijar_vista((0, 0.0497))
    assert _y_en(esp.grafica.curvas[0], 600) > -20
    assert esp.etiqueta_tramo.text() == ""
    esp.sigue_zoom.setChecked(True)             # al volver a seguirlo, se aplica el tramo guardado
    assert _y_en(esp.grafica.curvas[0], 600) < -30


def test_tramo_demasiado_corto_lo_dice_y_no_da_espectro(esp):
    esp.fijar_vista((0, 0.0016))                # 5 muestras
    assert esp.espectro is None
    assert "al menos 8" in esp.etiqueta.text()
    esp.fijar_vista((0, 0.0032))                # 9 muestras: da espectro (menos de 4 daría error propio)
    assert esp.espectro is not None


def test_thd_usa_el_mismo_tramo(esp):
    # el THD exige un número entero de ciclos de f0: n muestras · dt · f0 (200 Hz:
    # 128 muestras = 10 ciclos, 192 = 15 ciclos; 127 no es entero)
    esp.fundamental.setText("200")
    esp.fijar_vista((0, 0.0497))                # 128 muestras de 200 Hz puro: THD ≈ 0
    esp.fundamental.editingFinished.emit()
    assert esp.thd is not None and esp.thd["thd"] < D("0.01")
    esp.fijar_vista((0, 0.0747))                # 192 muestras: 10 ciclos de 200 Hz y 5 de 600 Hz
    assert esp.thd is not None and esp.thd["thd"] > D("0.3")
    esp.fijar_vista((0, 0.0493))                # 127 muestras = 9,92 ciclos: no se puede, y lo dice
    assert esp.thd is None and "ciclos" in esp.etiqueta_thd.text()


def test_justo_el_minimo_de_muestras_basta():
    ts = tuple(D(k) for k in range(8))
    t, v, motivo = recorta(ts, ts, 0, 7)            # exactamente 8 = el mínimo
    assert t is not None and len(t) == 8 and motivo == ""


def test_desmarcar_seguir_el_zoom_devuelve_el_espectro_completo(esp):
    esp.fijar_vista((0, 0.0497))
    assert _y_en(esp.grafica.curvas[0], 600) < -30
    esp.sigue_zoom.setChecked(False)               # mismo tramo guardado, pero ya no se sigue
    assert _y_en(esp.grafica.curvas[0], 600) > -20
    assert esp.etiqueta_tramo.text() == ""
