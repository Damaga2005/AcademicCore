# SPDX-License-Identifier: MIT
"""CI-7 ola 40 (§8.9.3): las anotaciones y las líneas de especificación en el
espectro, el barrido, la I-V, el trazador, el Nyquist y la carta de Smith.

Oráculos: un tono de 1 kHz en un bin exacto (pico a 1 kHz y −6,02 dB re 1 V
para 0,5 V de pico: ``20·log₁₀(0,5)``); barridos y familias con los extremos
puestos a mano; Nyquist de ``1/(1+jω)`` (dista 1 de −1); Smith con el ejemplo
CI-RF-06 del spec (ROE = 3,48).
"""

from __future__ import annotations

import math
import os
from decimal import Decimal as D
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest


# ── espectro ────────────────────────────────────────────────────────────────


@pytest.fixture
def espectro(qtbot):
    from academic_core.ui.spectrum import SpectrumPlot
    w = SpectrumPlot()
    qtbot.addWidget(w)
    fs, n = 8000, 256                       # Δf = 31,25 Hz: 1 kHz es el bin 32
    ts = [D(k) / D(fs) for k in range(n)]
    vs = [D(repr(0.5 * math.sin(2 * math.pi * 1000 * k / fs))) for k in range(n)]
    w.fijar_onda(ts, vs)
    return w


def test_espectro_pico_dominante(espectro):
    assert espectro.pico is not None
    assert float(espectro.pico.x) == pytest.approx(1000.0)
    assert float(espectro.pico.y) == pytest.approx(20 * math.log10(0.5), abs=0.01)
    assert "pico dominante" in espectro.etiqueta_pico.text()
    assert not any(m.etiqueta == "pico" for m in espectro.grafica.marcadores)
    espectro.marca_pico.setChecked(True)
    assert any(m.etiqueta == "pico" for m in espectro.grafica.marcadores)


def test_espectro_mascara(espectro):
    esp = espectro.especificacion
    esp.tipo.setCurrentIndex(1)                       # y ≤ nivel
    esp.nivel.setText("-3")
    esp.nivel.editingFinished.emit()
    assert esp.ultimo is not None and esp.ultimo.cumple       # −6,02 dB ≤ −3
    assert "CUMPLE" in esp.resultado.text() and "dB re 1 V" in esp.resultado.text()
    esp.nivel.setText("-10")
    esp.nivel.editingFinished.emit()
    assert not esp.ultimo.cumple
    assert float(esp.ultimo.peor_x) == pytest.approx(1000.0)
    nombres = [c.nombre for c in espectro.grafica.curvas]
    assert any(n.startswith("especificación ≤ -10") for n in nombres)
    # la máscara solo en un tramo que no tiene el tono: cumple
    esp.x_lo.setText("2000")
    esp.x_hi.setText("3000")
    esp.x_hi.editingFinished.emit()
    assert esp.ultimo.cumple
    # la unidad sigue a la escala
    espectro.escala.setCurrentIndex(1)
    assert esp._unidad_y == "V (pico)"


# ── barrido ─────────────────────────────────────────────────────────────────


def _barrido(valores, fallos=()):
    from academic_core.domain.circuits.lab.model import SweepData
    return SweepData(axis=tuple(D(i) for i in range(len(valores))),
                     values=tuple(None if i in fallos else D(str(v))
                                  for i, v in enumerate(valores)),
                     statuses=(), axis_label="V1 (V)", unit_label="V (n2)")


@pytest.fixture
def barrido(qtbot):
    from academic_core.ui.sweep import SweepPlot
    w = SweepPlot()
    qtbot.addWidget(w)
    return w


def test_barrido_extremos_y_especificacion(barrido):
    barrido.fijar(_barrido([1, 4, 9, 2, -3, 5], fallos=(2,)))   # el 9 es un fallo
    e = barrido.extremos
    assert (e.x_max, e.y_max, e.x_min, e.y_min) == (D(5), D(5), D(4), D(-3))
    etiquetas = [m.etiqueta for m in barrido.grafica.marcadores]
    assert "máx" in etiquetas and "mín" in etiquetas
    esp = barrido.especificacion
    esp.nivel.setText("-2")                            # y ≥ −2
    esp.nivel.editingFinished.emit()
    assert esp.ultimo is not None and not esp.ultimo.cumple
    assert esp.ultimo.peor_x == D(4) and esp.ultimo.margen == D(-1)
    assert "V (n2)" in esp.resultado.text()
    esp.x_lo.setText("0")
    esp.x_hi.setText("3")
    esp.x_hi.editingFinished.emit()
    assert esp.ultimo.cumple                            # el fallo no se comprueba


# ── I-V ─────────────────────────────────────────────────────────────────────


def test_iv_especificacion(qtbot):
    from academic_core.ui.iv import IvPlot
    w = IvPlot()
    qtbot.addWidget(w)
    sol = SimpleNamespace(
        puntos=tuple(SimpleNamespace(entrada=D(i) / 1000, salida=D(i) / 10) for i in range(6)),
        recta=((D(0), D(1)), (D("0.005"), D(0))), interseccion=(D("0.003"), D("0.3")))
    w.fijar(sol)
    w.especificacion.tipo.setCurrentIndex(1)            # v ≤ 0,45 V
    w.especificacion.nivel.setText("0.45")
    w.especificacion.nivel.editingFinished.emit()
    res = w.especificacion.ultimo
    assert not res.cumple and res.peor_x == D("0.005") and res.margen == D("-0.05")
    assert any(m.etiqueta == "punto de trabajo" for m in w.grafica.marcadores)
    assert any(m.etiqueta == "peor punto" for m in w.grafica.marcadores)


# ── trazador ────────────────────────────────────────────────────────────────


def _vista_trazador():
    from academic_core.application.circuits import TrazadorView
    return TrazadorView(
        "SOLVED", dispositivo="bjt", eje_x="Vce (V)", eje_y="Ic (A)",
        curvas=(("Ib = 10 µA", ((D(0), D(0)), (D(1), D("0.001")), (D(5), D("0.0011"))), None),
                ("Ib = 20 µA", ((D(0), D(0)), (D(1), D("0.002")), (D(5), D("0.0022"))), None),
                ("Ib = 40 µA", ((D(0), D(0)), (D(1), D("0.004"))), (D(1), D("0.004")))),
        hiperbola=((D(1), D("0.004")), (D(5), D("0.0008"))), p_max=D("0.004"))


def test_trazador_familia(qtbot):
    from academic_core.ui.trazador import TrazadorPanel
    p = TrazadorPanel()
    qtbot.addWidget(p)
    p.fijar(_vista_trazador())
    esp = p.especificacion
    assert esp._unidad_y == "A"
    esp.tipo.setCurrentIndex(1)                         # Ic ≤ 3 mA
    esp.nivel.setText("0.003")
    esp.nivel.editingFinished.emit()
    assert esp.ultimo.veredicto == "NO CUMPLE" and esp.ultimo.peor_curva == "Ib = 40 µA"
    assert "Ib = 40 µA" in esp.resultado.text()
    # tramo 2–5 V: la curva de 40 µA se cortó en 1 V (P_max) y no se comprueba
    esp.x_lo.setText("2")
    esp.x_hi.setText("5")
    esp.x_hi.editingFinished.emit()
    assert esp.ultimo.veredicto == "SIN VERIFICAR"
    assert esp.ultimo.sin_comprobar == ("Ib = 40 µA",)
    assert "SIN VERIFICAR" in esp.resultado.text()
    # la hipérbola no entra en la comprobación
    assert all(n != f"P_max = {D('0.004')} W" for n, _r in esp.ultimo.por_curva)


# ── Nyquist ─────────────────────────────────────────────────────────────────


def _nyquist_primer_orden():
    from academic_core.domain.circuits.circuits.nyquist import nyquist_desde_bode
    from academic_core.domain.circuits.lab.model import BodeData, BodePointData
    pts = []
    for k in range(1201):
        f = 10 ** (-4 + 8 * k / 1200)
        h = 1 / (1 + 1j * 2 * math.pi * f)
        pts.append(BodePointData(D(repr(f)), D(repr(20 * math.log10(abs(h)))), None,
                                 D(repr(math.atan2(h.imag, h.real)))))
    return nyquist_desde_bode(BodeData(tuple(pts), None, None, None, "1/(1+jω)"))


def test_nyquist_margen_y_especificacion(qtbot):
    from academic_core.ui.nyquist import NyquistPlot
    w = NyquistPlot()
    qtbot.addWidget(w)
    w.fijar(_nyquist_primer_orden())
    assert float(w.margen.distancia) == pytest.approx(1.0, abs=1e-3)
    assert "Ms = 1/d" in w.etiqueta_margen.text()
    assert any(m.etiqueta.startswith("d mín") for m in w.grafica.marcadores)
    w.d_min.setText("0,5")
    w.d_min.editingFinished.emit()
    assert w.margen.cumple and "CUMPLE" in w.etiqueta_margen.text()
    circulo = [c for c in w.grafica.curvas if "alrededor de −1" in c.nombre]
    assert len(circulo) == 1
    assert all(abs(math.hypot(float(x) + 1, float(y)) - 0.5) < 1e-12 for x, y in circulo[0].puntos)
    w.d_min.setText("1.5")
    w.d_min.editingFinished.emit()
    assert w.margen.cumple is False and "NO CUMPLE" in w.etiqueta_margen.text()
    w.d_min.setText("-1")
    w.d_min.editingFinished.emit()
    assert "no válida" in w.etiqueta_margen.text() and w.margen.cumple is None


# ── Smith ───────────────────────────────────────────────────────────────────


def _gamma(z, z0=50):
    from academic_core.domain.circuits.math.decimal_complex import DecimalComplex
    g = (z - z0) / (z + z0)
    return DecimalComplex(D(repr(g.real)), D(repr(g.imag)))


def test_smith_roe(qtbot):
    from academic_core.ui.smith import SmithDialog
    d = SmithDialog(None, _gamma(complex(15, -10)), "Z_L = 15 − j10")
    qtbot.addWidget(d)
    g = d.grafica
    assert "ROE = 3.479" in g.etiqueta_roe.text()
    assert g.trazo().especificacion is None
    d.roe_max.setText("4")
    d.roe_max.editingFinished.emit()
    assert g.resultado_roe.cumple and "CUMPLE" in g.etiqueta_roe.text()
    cx, cy, r = g.trazo().unidad
    ex, ey, er = g.trazo().especificacion
    assert (ex, ey) == (cx, cy) and er == pytest.approx(0.6 * r)
    d.roe_max.setText("3")
    d.roe_max.editingFinished.emit()
    assert g.resultado_roe.cumple is False and "NO CUMPLE" in g.etiqueta_roe.text()
    d.roe_max.setText("0.5")
    d.roe_max.editingFinished.emit()
    assert "no válida" in g.etiqueta_roe.text() and g.trazo().especificacion is None
    d.roe_max.setText("")
    d.roe_max.editingFinished.emit()
    assert g.trazo().especificacion is None and "CUMPLE" not in g.etiqueta_roe.text()
