# SPDX-License-Identifier: MIT
"""CI-7 (ola 10): el espectro de una onda.

El oráculo es la **física** ✓: el espectro de una senoide de frecuencia ``f``
tiene su máximo en ``f`` ✓, y la frecuencia de muestreo es la que fija la
resolución ✓.

El dominio reutiliza la **DFT del mathlab** ✓ (`mathlab.senales.dft` ✓, que ya
trae su comprobación con Parseval ✓) ✓.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import math
from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits.simulacion import espectro_de_onda


def _senoide(frecuencia, fs, n, amplitud=1):
    """Las muestras de una senoide ✓ (Decimal ✓)."""
    dt = Decimal(1) / Decimal(str(fs))
    periodo = Decimal(1) / Decimal(str(frecuencia))
    tiempos = [dt * i for i in range(n)]
    valores = []
    for t in tiempos:
        # sin(2*pi*f*t) con la trigonometria exacta del repo ✓
        from academic_core.domain.engineering.math.trig import (
            decimal_cos,
            decimal_pi,
            decimal_sin,
            make_context,
        )
        ctx = make_context()
        angulo = decimal_pi(ctx) * 2 * Decimal(str(frecuencia)) * t
        valores.append(Decimal(str(amplitud)) * decimal_sin(angulo, ctx))
    return tiempos, valores


def _pico(espectro):
    return max(espectro.puntos, key=lambda p: p[1])


def test_el_espectro_tiene_el_pico_en_la_frecuencia_de_la_senoide():
    fs, f, n = 10000, 1000, 512
    tiempos, valores = _senoide(f, fs, n)
    espectro = espectro_de_onda(tiempos, valores)
    assert espectro.status == "SOLVED"
    # 512 muestras con tope 256: se filtran y se diezman; 1 kHz queda dentro
    # de la banda que se muestra.
    assert Decimal(f) < espectro.f_max
    ancho = espectro.fs / Decimal(espectro.n_usadas)
    assert abs(_pico(espectro)[0] - Decimal(f)) < ancho


def test_la_frecuencia_de_muestreo_se_deduce_del_paso():
    fs, f, n = 10000, 1000, 256
    tiempos, valores = _senoide(f, fs, n)
    espectro = espectro_de_onda(tiempos, valores)
    assert abs(espectro.fs - Decimal(fs)) < Decimal("1e-9")


def test_solo_se_devuelve_la_mitad_positiva_hasta_nyquist():
    # una señal real tiene el espectro simétrico: la otra mitad no se muestra
    fs, f, n = 8000, 1000, 64
    tiempos, valores = _senoide(f, fs, n)
    espectro = espectro_de_onda(tiempos, valores)
    assert len(espectro.puntos) == n // 2 + 1
    assert espectro.puntos[-1][0] == Decimal(fs) / 2 == espectro.f_max


@pytest.mark.parametrize("n", [64, 128, 256])
@pytest.mark.parametrize("amplitud, db", [(1, 0), (2, Decimal("6.0206"))])
def test_la_amplitud_no_depende_del_numero_de_muestras(n, amplitud, db):
    # Auditoría 2026-10-23: la misma senoide de amplitud 1 daba 30,1 dB con 64
    # muestras y 42,1 dB con 256. Ahora es la amplitud de pico (en un bin).
    tiempos, valores = _senoide(1000, 8000, n, amplitud=amplitud)
    pico = _pico(espectro_de_onda(tiempos, valores))
    assert pico[0] == 1000
    assert abs(pico[1] - Decimal(db)) < Decimal("1e-3")


def test_al_decimar_la_frecuencia_de_muestreo_es_la_efectiva():
    fs, f, n = 10000, 100, 1000
    tiempos, valores = _senoide(f, fs, n)
    espectro = espectro_de_onda(tiempos, valores, max_puntos=128)
    # 1000 muestras con tope 128 -> una de cada 8, menos las que se come el
    # filtro en los bordes
    paso = 8
    assert 4 <= espectro.n_usadas <= 128
    assert abs(espectro.fs - Decimal(fs) / Decimal(paso)) < Decimal("1e-9")
    assert espectro.f_max == espectro.fs * Decimal("0.3")
    ancho = espectro.fs / Decimal(espectro.n_usadas)
    assert abs(_pico(espectro)[0] - Decimal(f)) < ancho


@pytest.mark.parametrize("f, fs, n", [(3000, 8000, 2560), (900, 10000, 4000)])
def test_diezmar_no_crea_picos_falsos(f, fs, n):
    # Auditoría 2026-10-23: sin filtro, 3 kHz salía como un pico en 200 Hz y
    # 900 Hz en 275 Hz. Ahora la senoide queda fuera de la banda mostrada, no
    # aparece plegada dentro, y se dice que su potencia no se representa.
    tiempos, valores = [], []
    for i in range(n):
        tiempos.append(Decimal(i) / Decimal(fs))
        valores.append(Decimal(str(math.sin(2 * math.pi * f * i / fs))))
    espectro = espectro_de_onda(tiempos, valores)
    assert Decimal(f) > espectro.f_max
    assert _pico(espectro)[1] < Decimal(-60)
    assert espectro.potencia_fuera > Decimal("0.99")
    assert "no se representa" in espectro.detalle


def test_la_potencia_fuera_de_banda_se_cuantifica():
    # 1 V a 100 Hz (dentro) + 0,5 V a 3 kHz (fuera): fuera queda 0,125/0,625 = 20 %
    fs, n = 8000, 2560
    tiempos, valores = [], []
    for i in range(n):
        t = i / fs
        tiempos.append(Decimal(i) / Decimal(fs))
        valores.append(Decimal(str(math.sin(2 * math.pi * 100 * t)
                                   + 0.5 * math.sin(2 * math.pi * 3000 * t))))
    espectro = espectro_de_onda(tiempos, valores)
    assert abs(espectro.potencia_fuera - Decimal("0.2")) < Decimal("0.01")
    assert abs(_pico(espectro)[0] - 100) < espectro.fs / espectro.n_usadas


def test_las_muestras_de_mas_se_deciman_y_se_dice():
    fs, f, n = 10000, 1000, 1000
    tiempos, valores = _senoide(f, fs, n)
    espectro = espectro_de_onda(tiempos, valores, max_puntos=128)
    assert espectro.n_muestras == 1000
    assert espectro.n_usadas <= 128
    assert "antialiasing" in espectro.detalle


def test_un_paso_de_muestreo_no_uniforme_se_declara():
    from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
    tiempos = [Decimal(x) for x in ("0", "0.001", "0.002", "0.004", "0.005")]
    with pytest.raises(EntradaInvalida, match="uniforme"):
        espectro_de_onda(tiempos, [Decimal(1)] * 5)


def test_una_onda_demasiado_corta_se_declara():
    from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
    with pytest.raises(EntradaInvalida):
        espectro_de_onda([Decimal(0), Decimal("0.001")], [Decimal(0), Decimal(1)])


def test_muestras_sin_avance_en_el_tiempo_se_declaran():
    from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
    with pytest.raises(EntradaInvalida):
        espectro_de_onda([Decimal(0)] * 8, [Decimal(1)] * 8)


# --------------------------------------------------------------------------- #
# La vista
# --------------------------------------------------------------------------- #

def test_la_vista_pinta_el_espectro(qtbot):
    from academic_core.ui.spectrum import SpectrumPlot
    fs, f, n = 10000, 1000, 256
    tiempos, valores = _senoide(f, fs, n)
    espectro = espectro_de_onda(tiempos, valores)
    widget = SpectrumPlot()
    qtbot.addWidget(widget)
    widget.fijar(espectro)
    assert not widget.grafica.trazo().vacio
    assert widget.grafica.ejes.x_log is True
    assert "Hz" in widget.etiqueta.text()
    assert "una cara" in widget.etiqueta.text()      # la convención se ve


def test_la_vista_dice_por_que_no_hay_espectro(qtbot):
    from academic_core.ui.spectrum import SpectrumPlot
    widget = SpectrumPlot()
    qtbot.addWidget(widget)
    widget.sin_espectro("el paso de muestreo no es uniforme")
    assert widget.grafica.trazo().vacio
    assert "Sin espectro" in widget.etiqueta.text()
