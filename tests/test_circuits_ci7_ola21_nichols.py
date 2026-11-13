# SPDX-License-Identifier: MIT
"""CI-7 ola 21 (§8.9.1): Nichols del laboratorio con rejilla M/N, desde la traza.

Oráculos que no son el código probado:

* cada punto de un contorno M cumple ``|L/(1 + L)| = M`` y cada punto de uno N
  cumple ``∠L/(1 + L) = N``, comprobado con `mpmath` reconstruyendo L desde
  ``(fase, dB)``;
* el pico de resonancia del lazo de segundo orden
  ``L = ωn²/(s(s + 2ζωn))``: ``M_r = 1/(2ζ√(1 − ζ²))`` en
  ``ω_r = ωn·√(1 − 2ζ²)`` (fórmula de libro); con la muestra exacta en ω_r se
  reproduce, y con una rejilla gruesa queda por debajo (cota inferior
  declarada).
"""

from __future__ import annotations

import os
from decimal import Decimal
from types import SimpleNamespace as NS

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import mpmath
import pytest

from academic_core.domain.circuits.circuits.nichols_traza import (
    AVISO_LAZO,
    contorno_m,
    contorno_n,
    nichols_desde_bode,
)

D = Decimal


@pytest.fixture(autouse=True)
def _precision_mpmath():
    # otros ficheros cambian mpmath.mp.dps: aquí se fija en cada prueba
    with mpmath.workdps(50):
        yield


def _l_de(fase, db):
    return mpmath.mpf(10) ** (mpmath.mpf(str(db)) / 20) * mpmath.expjpi(
        mpmath.mpf(str(fase)) / 180)


@pytest.mark.parametrize("m_db", [D(-3), D(0), D("0.5"), D(3), D(6)])
def test_cada_punto_del_contorno_m_tiene_lazo_cerrado_m(m_db):
    pts = contorno_m(m_db)
    assert len(pts) > 100
    m = mpmath.mpf(10) ** (mpmath.mpf(str(m_db)) / 20)
    for fase, db in pts:
        assert -360 < fase <= 0
        l_ = _l_de(fase, db)
        assert abs(abs(l_ / (1 + l_)) - m) < mpmath.mpf("1e-30")
    assert list(pts) == sorted(pts)


@pytest.mark.parametrize("n", [D(-150), D(-90), D(-30), D(-10)])
def test_cada_punto_del_contorno_n_tiene_fase_n(n):
    pts = contorno_n(n)
    assert len(pts) > 100
    for fase, db in pts:
        l_ = _l_de(fase, db)
        ang = mpmath.arg(l_ / (1 + l_)) * 180 / mpmath.pi
        assert abs(ang - mpmath.mpf(str(n))) < mpmath.mpf("1e-28")


def _bode_segundo_orden(zeta, wn, ws):
    pts = []
    for w in ws:
        s = 1j * w
        l_ = wn ** 2 / (s * (s + 2 * zeta * wn))
        fase = mpmath.arg(l_)
        if fase > 0:
            fase -= 2 * mpmath.pi                # desenvuelta: (−180°, −90°)
        pts.append(NS(frequency_hz=D(mpmath.nstr(w / (2 * mpmath.pi), 45)),
                      db=D(mpmath.nstr(20 * mpmath.log10(abs(l_)), 45)),
                      unwrapped_rad=D(mpmath.nstr(fase, 45))))
    return NS(points=tuple(pts))


def test_m_r_del_segundo_orden_con_la_muestra_exacta():
    zeta, wn = mpmath.mpf("0.3"), mpmath.mpf(1000)
    wr = wn * mpmath.sqrt(1 - 2 * zeta ** 2)
    ws = sorted([wn * mpmath.mpf(10) ** (mpmath.mpf(k) / 20) for k in range(-40, 41)] + [wr])
    n = nichols_desde_bode(_bode_segundo_orden(zeta, wn, ws))
    mr = 20 * mpmath.log10(1 / (2 * zeta * mpmath.sqrt(1 - zeta ** 2)))
    assert abs(mpmath.mpf(str(n.m_r_db)) - mr) < mpmath.mpf("1e-25")
    assert abs(mpmath.mpf(str(n.f_m_r)) - wr / (2 * mpmath.pi)) < mpmath.mpf("1e-30")


def test_con_rejilla_gruesa_m_r_es_cota_inferior():
    zeta, wn = mpmath.mpf("0.3"), mpmath.mpf(1000)
    ws = [wn * mpmath.mpf(10) ** (mpmath.mpf(k) / 3) for k in range(-6, 7)]
    n = nichols_desde_bode(_bode_segundo_orden(zeta, wn, ws))
    mr = 20 * mpmath.log10(1 / (2 * zeta * mpmath.sqrt(1 - zeta ** 2)))
    assert mpmath.mpf(str(n.m_r_db)) < mr
    assert any("cota inferior" in a for a in n.avisos)


def test_la_curva_es_fase_desenvuelta_en_grados_y_db():
    bode = NS(points=(NS(frequency_hz=D(1), db=D(-2), unwrapped_rad=D("-3.14159265358979323846264338327950288419716939937510")),
                      NS(frequency_hz=D(2), db=D(-5), unwrapped_rad=D(-7)),
                      NS(frequency_hz=D(3), db=None, unwrapped_rad=D(-1))))
    n = nichols_desde_bode(bode, m_db=(), n_grados=())
    assert n.curva[0] == (D(-180), D(-2))
    assert abs(float(n.curva[1][0]) - (-7 * 180 / 3.141592653589793)) < 1e-9   # no se envuelve
    assert len(n.curva) == 2 and n.frecuencias == (D(1), D(2))
    assert n.contornos_m == () and AVISO_LAZO in n.avisos


def test_l_igual_a_menos_uno_se_avisa():
    pi = D("3.14159265358979323846264338327950288419716939937510")
    bode = NS(points=(NS(frequency_hz=D(1), db=D(0), unwrapped_rad=-pi),
                      NS(frequency_hz=D(2), db=D(-6), unwrapped_rad=-pi)))
    n = nichols_desde_bode(bode, m_db=(), n_grados=())
    assert any("no acotado" in a for a in n.avisos) or n.m_r_db > 100


def test_traza_vacia():
    n = nichols_desde_bode(NS(points=()))
    assert n.curva == () and "no hay Nichols" in n.avisos[0]
    assert nichols_desde_bode(None).curva == ()


# ---------------------------------------------------------------------------
# la vista y la página
# ---------------------------------------------------------------------------

@pytest.fixture
def vista(qtbot):
    from academic_core.ui.nichols import NicholsPlot
    v = NicholsPlot()
    qtbot.addWidget(v)
    return v


def _bode_demo():
    zeta, wn = mpmath.mpf("0.3"), mpmath.mpf(1000)
    return _bode_segundo_orden(zeta, wn, [wn * mpmath.mpf(10) ** (mpmath.mpf(k) / 10)
                                          for k in range(-20, 21)])


def test_sin_lazo_no_hay_rejilla_y_se_dice(vista):
    vista.fijar(_bode_demo())
    assert [c.nombre for c in vista.grafica.curvas] == ["L(jω)"]
    assert "es ganancia de lazo" in vista.etiqueta.text()
    assert "M_r" not in vista.etiqueta.text().split("\n")[0]
    (m,) = vista.grafica.marcadores
    assert (m.x, m.y, m.etiqueta) == (D(-180), D(0), "−1")


def test_con_lazo_rejilla_y_m_r(vista):
    vista.fijar(_bode_demo())
    vista.es_lazo.setChecked(True)
    nombres = [c.nombre for c in vista.grafica.curvas]
    assert nombres[0] == "L(jω)"
    assert sum(n.startswith("M = ") for n in nombres) == 7
    assert sum(n.startswith("N = ") for n in nombres) == 6
    assert "M_r ≈" in vista.etiqueta.text()
    assert vista.grafica.ejes.x_min == -360 and vista.grafica.ejes.x_max == 0


def test_la_pagina_pinta_el_nichols_con_el_barrido_ac(qtbot, tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path)
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.simulation import SimulationPanel
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    panel = SimulationPanel(app)
    qtbot.addWidget(panel)
    assert panel.nichols.isHidden()                         # sin corrida, oculto
    panel._on_result(panel._execute("AC_SWEEP", "", None, None))
    assert not panel.nichols.isHidden()
    assert len(panel.nichols.nichols.curva) == 3            # 100 Hz, 1 kHz, 10 kHz
    panel._on_result(panel._execute("OP", "", None, None))
    assert panel.nichols.isHidden()
