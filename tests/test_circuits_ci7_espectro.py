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


def test_el_espectro_tiene_el_pico_en_la_frecuencia_de_la_senoide():
    fs, f, n = 10000, 1000, 512
    tiempos, valores = _senoide(f, fs, n)
    espectro = espectro_de_onda(tiempos, valores)
    assert espectro.status == "SOLVED"
    # El pico cae en el bin mas cercano a la frecuencia de la senoide ✓.
    # La senal es real ✓, asi que su espectro es simetrico ✓: el pico aparece
    # tambien en la frecuencia negativa (el bin N-k ✓) ✓; se busca en la
    # mitad de las frecuencias positivas ✓.
    positivos = list(espectro.puntos)[:len(espectro.puntos) // 2]
    pico = max(positivos, key=lambda p: p[1])
    # Con la decimacion (512 -> 256 muestras ✓) la frecuencia de muestreo
    # efectiva es la mitad ✓ y el bin mas cercano a 1 kHz ✓.
    ancho = espectro.fs / Decimal(len(espectro.puntos))
    assert abs(pico[0] - Decimal(f)) < ancho


def test_la_frecuencia_de_muestreo_se_deduce_del_paso():
    fs, f, n = 10000, 1000, 256
    tiempos, valores = _senoide(f, fs, n)
    espectro = espectro_de_onda(tiempos, valores)
    assert abs(espectro.fs - Decimal(fs)) < Decimal("1e-9")


def test_al_decimar_la_frecuencia_de_muestreo_es_la_efectiva():
    # Decimar cambia el paso de muestreo: la frecuencia efectiva baja ✓ y las
    # frecuencias del espectro salen de ella ✓ (si no, saldrian mal ✓).
    # La senoide se elige por debajo de la mitad de la frecuencia efectiva ✓
    # para que no se aliase ✓.
    fs, f, n = 10000, 100, 1000
    tiempos, valores = _senoide(f, fs, n)
    espectro = espectro_de_onda(tiempos, valores, max_puntos=128)
    # 1000 muestras con tope 128 -> se toma una de cada 8 -> 125 muestras ✓.
    assert espectro.n_usadas == 125
    paso = n // espectro.n_usadas
    assert abs(espectro.fs - Decimal(fs) / Decimal(paso)) < Decimal("1e-9")
    # Y el pico sigue estando en la frecuencia de la senoide ✓.
    positivos = list(espectro.puntos)[:len(espectro.puntos) // 2]
    pico = max(positivos, key=lambda p: p[1])
    ancho = espectro.fs / Decimal(len(espectro.puntos))
    assert abs(pico[0] - Decimal(f)) < ancho


def test_las_muestras_de_mas_se_deciman_y_se_dice():
    fs, f, n = 10000, 1000, 1000
    tiempos, valores = _senoide(f, fs, n)
    espectro = espectro_de_onda(tiempos, valores, max_puntos=128)
    assert espectro.n_muestras == 1000
    assert espectro.n_usadas <= 128
    assert "decimadas" in espectro.detalle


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
