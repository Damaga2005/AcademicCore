# SPDX-License-Identifier: MIT
"""Balance armónico del Colpitts, del Hartley y del Pierce (gates CI9-47, CI9-48, CI9-49).

`amplitud_balance_armonico` resuelve la amplitud y la frecuencia con los
armónicos de vbe, que la función descriptiva no ve (efecto Groszkowski,
gate CI9-46). Pruebas sin ngspice (cierre, aliasing, N = 1 = descriptiva,
dominio) y contra ngspice 42 (`external`): la amplitud y la frecuencia de
ngspice con CB = 10 µF quedan más cerca del balance que de la descriptiva.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from academic_core.domain.engineering.circuits import osciladores_rf_real as R
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida, con_precision
from academic_core.domain.engineering.circuits.osciladores import (
    disena_colpitts,
    disena_cristal,
    disena_hartley,
)


def _osc():
    with con_precision():
        return disena_colpitts("10e-6", "1e-9", "4e-9")


@pytest.mark.parametrize("i", ["3e-4", "5.5e-4"])
def test_cierra_y_se_comprueba(i):
    b = R.amplitud_balance_armonico(_osc(), "1000", i, r_base="1000", beta="1e5",
                                    temperatura="300.15")
    assert all(ok for _t, ok, _d in b.verificacion), b.verificacion
    # la cuadratura existe y baja la frecuencia; la amplitud sube
    assert b.g_compleja[1] < 0
    assert b.f < b.f_descriptiva and b.x > b.x_descriptiva
    # h2 de ~1 %, como mide ngspice
    assert 0.005 < float(b.armonicos[0][2]) < 0.02


def test_un_armonico_es_la_descriptiva():
    b = R.amplitud_balance_armonico(_osc(), "1000", "3e-4", r_base="1000", beta="1e5",
                                    temperatura="300.15", armonicos=1, puntos=64)
    assert abs(b.x / b.x_descriptiva - 1) < 1e-20 and abs(b.f / b.f_descriptiva - 1) < 1e-20
    assert b.armonicos == () and abs(b.g_compleja[1] / b.g_compleja[0]) < 1e-20


def test_dominio():
    for kw in ({"armonicos": 0}, {"armonicos": 21}, {"puntos": 31}, {"puntos": 20},
               {"r_emisor": "1000"}):                     # RE sin CE
        with pytest.raises(EntradaInvalida):
            R.amplitud_balance_armonico(_osc(), "1000", "3e-4", r_base="1000", beta="1e5", **kw)
    with con_precision():
        cristal = disena_cristal("10e-3", "25e-15", "5e-12", "20")
    with pytest.raises(EntradaInvalida):               # cristal sin (C1, C2, Rs)
        R.amplitud_balance_armonico(cristal, "1000", "3e-4")
    with pytest.raises(EntradaInvalida):               # (C1, C2, Rs) sin cristal
        R.amplitud_balance_armonico(_osc(), "1000", "3e-4", cristal=("1e-10", "1e-10", "20"))


def _medida_ngspice(t, vbe):
    import math

    import numpy as np
    vt = 1.380649e-23 * 300.15 / 1.602176634e-19
    y = vbe - vbe.mean()
    k = np.where((y[:-1] < 0) & (y[1:] >= 0))[0]
    tc = t[k] - y[k] * (t[k + 1] - t[k]) / (y[k + 1] - y[k])
    sel = (t >= tc[1]) & (t < tc[-1])
    f_ng = (len(tc) - 2) / (tc[-1] - tc[1])
    w = 2 * math.pi * f_ng
    tt, v = t[sel], y[sel]
    x_ng = math.hypot(2 * np.mean(v * np.cos(w * tt)), 2 * np.mean(v * np.sin(w * tt))) / vt
    return x_ng, f_ng


@pytest.mark.external
@pytest.mark.parametrize("i, cb, ce", [(3e-4, None, None), (5.5e-4, None, None),
                                       (3e-4, "10e-6", "3e-7"), (5.5e-4, "100e-9", "3e-7")])
def test_contra_ngspice(i, cb, ce):
    # ngspice con el montaje del squegging (CB y CE reales; con CB = 10 µF
    # cuando la red del balance no lleva CB).
    sys.path.insert(0, str(Path(__file__).parent))
    from test_circuits_ci9_cierre_squegging_ngspice import _NGSPICE, _onda_vbe_ic
    if _NGSPICE is None:
        pytest.skip("ngspice no está instalado")
    t, vbe, _ic = _onda_vbe_ic(i, float(cb) if cb else 10e-6)
    x_ng, f_ng = _medida_ngspice(t, vbe)
    b = R.amplitud_balance_armonico(_osc(), "1000", repr(i), r_base="1000", beta="1e5",
                                    temperatura="300.15", cb=cb, ce=ce)
    assert all(ok for _t, ok, _d in b.verificacion), b.verificacion
    ex_b, ex_d = x_ng / float(b.x) - 1, x_ng / float(b.x_descriptiva) - 1
    ef_b, ef_d = f_ng / float(b.f) - 1, f_ng / float(b.f_descriptiva) - 1
    print(f"I {i}, CB {cb}, CE {ce}: x {ex_b:+.4%} (descriptiva {ex_d:+.4%}); "
          f"f {ef_b:+.5%} (descriptiva {ef_d:+.4%})")
    if cb is None:
        # sin CB ni CE en la red: lo que queda es su efecto (~0,01 %)
        assert abs(ex_b) < 5e-4 and abs(ef_b) < 3e-4, (ex_b, ef_b)
        assert abs(ex_d) > 4 * abs(ex_b) and abs(ef_d) > 2 * abs(ef_b)
    else:
        assert abs(ex_b) < 1e-4 and abs(ef_b) < 1e-5, (ex_b, ef_b)
        assert abs(ex_d) > 10 * abs(ex_b)


# -- Hartley ------------------------------------------------------------------

def _hartley():
    with con_precision():
        return disena_hartley("10e-6", "5e-6", "1e-9", "2e-6")


def test_hartley_truncacion_falla_cerrado_con_pocos_armonicos():
    # Los armónicos del Hartley son fuertes (h2 ≈ 5 %, h3 ≈ 3 %): con 4 la
    # comprobación de truncación sale «no»; con 12, «sí».
    cuatro = R.amplitud_balance_armonico(_hartley(), "1000", "1e-4", beta="1e5",
                                         temperatura="300.15", ce="3e-9", armonicos=4)
    trunc = {t: ok for t, ok, _d in cuatro.verificacion}
    assert trunc["truncación: con 4 armónicos más, x y f cambian < 1e-4"] is False
    doce = R.amplitud_balance_armonico(_hartley(), "1000", "1e-4", beta="1e5",
                                       temperatura="300.15", ce="3e-9", armonicos=12, puntos=256)
    assert all(ok for _t, ok, _d in doce.verificacion), doce.verificacion
    assert 0.03 < float(doce.armonicos[0][2]) < 0.08
    with pytest.raises(EntradaInvalida):
        R.amplitud_balance_armonico(_hartley(), "1000", "1e-4", cb="1e-6")


@pytest.mark.external
@pytest.mark.parametrize("ce", ["3e-9", "1e-9"])
def test_hartley_contra_ngspice(ce):
    # Hartley de la ola 37 con VCC = 30 V (sin saturar) y CE pequeño (con
    # 10 nF hay squegging; con 300 pF no arranca). La descriptiva falla un
    # 0,8 % (3 nF) y un 6 % (1 nF) en x; el balance, < 0,01 %.
    import math
    import os
    import subprocess
    import tempfile

    import numpy as np
    sys.path.insert(0, str(Path(__file__).parent))
    from test_circuits_ci9_cierre_squegging_ngspice import _NGSPICE
    if _NGSPICE is None:
        pytest.skip("ngspice no está instalado")
    l1, l2, c, m = 10e-6, 5e-6, 1e-9, 2e-6
    f0 = 1 / (2 * math.pi * math.sqrt((l1 + l2 + 2 * m) * c))
    texto = f"""hartley
.model qn npn(IS=1e-15 BF=1e5 VAF=1e9)
VCC vcc 0 30
R1 vcc c 1000
L2 b 0 {l2}
L1 vcc c {l1}
K1 L2 L1 {m / math.sqrt(l1 * l2)}
C1 b c {c}
Q1 c b e qn
IE e vee 1e-4
VEE vee 0 -5
CE e 0 {ce}
IK 0 b pulse(0 1e-4 0 1n 1n 20n 1)
.options temp=27.0 tnom=27.0 reltol=1e-6 abstol=1e-15 vntol=1e-9
.tran {1 / f0 / 400} {3000 / f0} {2900 / f0} {1 / f0 / 400}
.control
run
linearize
wrdata @D@ v(b) v(e)
.endc
.end
"""
    with tempfile.TemporaryDirectory() as d:
        ruta, datos = os.path.join(d, "o.cir"), os.path.join(d, "o.dat")
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write(texto.replace("@D@", datos))
        subprocess.run([_NGSPICE, "-b", "-o", os.path.join(d, "o.log"), ruta],
                       capture_output=True, text=True, timeout=900)
        mm = np.loadtxt(datos, ndmin=2)
    x_ng, f_ng = _medida_ngspice(mm[:, 0], mm[:, 1] - mm[:, 3])
    b = R.amplitud_balance_armonico(_hartley(), "1000", "1e-4", beta="1e5", temperatura="300.15",
                                    ce=ce, armonicos=12, puntos=256)
    assert all(ok for _t, ok, _d in b.verificacion), b.verificacion
    ex_b, ex_d = x_ng / float(b.x) - 1, x_ng / float(b.x_descriptiva) - 1
    ef_b = f_ng / float(b.f) - 1
    print(f"Hartley CE {ce}: x {ex_b:+.4%} (descriptiva {ex_d:+.3%}); f {ef_b:+.5%}")
    assert abs(ex_b) < 1e-4 and abs(ef_b) < 5e-5, (ex_b, ef_b)
    assert abs(ex_d) > 50 * abs(ex_b)


# -- Cristal (Pierce con BJT) -------------------------------------------------

_PIERCE = dict(beta="1e5", r_base="1e6", temperatura="300.15",
               cristal=("100e-12", "100e-12", "160"))


def _cristal():
    # fs ≈ 1,0066 MHz, Q ≈ 990 (Rs = 160 Ω): ngspice llega al régimen en ~3000 ciclos.
    with con_precision():
        return disena_cristal("25e-3", "1e-12", "5e-12", "160")


@pytest.mark.parametrize("ce", [None, "10e-9"])
def test_cristal_cierra_y_se_comprueba(ce):
    b = R.amplitud_balance_armonico(_cristal(), "2000", "4e-5", ce=ce, **_PIERCE)
    filas = {t: ok for t, ok, _d in b.verificacion}
    assert all(filas.values()), [t for t, ok in filas.items() if not ok]
    # con un armónico y sin CE, el Newton da la descriptiva de la bisección de polos
    uno = R.amplitud_balance_armonico(_cristal(), "2000", "4e-5", ce=ce, armonicos=1,
                                      puntos=64, **_PIERCE)
    if ce is None:
        assert {t: ok for t, ok, _d in uno.verificacion}[
            "un armónico sin CB ni CE: es la función descriptiva"]
    # los armónicos bajan la amplitud un ~2,5–4 % y suben f unas decenas de ppm
    assert -0.06 < float(b.x / b.x_descriptiva - 1) < -0.02
    assert 5e-5 < float(b.f / b.f_descriptiva - 1) < 3e-4
    assert 0.005 < float(b.armonicos[0][2]) < 0.03


def test_cristal_dominio():
    with pytest.raises(EntradaInvalida):
        R.amplitud_balance_armonico(_cristal(), "2000", "4e-5", **{**_PIERCE, "cristal": ("1e-10", "1e-10")})
    with pytest.raises(EntradaInvalida):
        R.amplitud_balance_armonico(_cristal(), "2000", "4e-5", **{**_PIERCE, "cristal": ("1e-10", "0", "160")})
    with pytest.raises(EntradaInvalida):               # sin CB en el Pierce
        R.amplitud_balance_armonico(_cristal(), "2000", "4e-5", cb="1e-6", **_PIERCE)
    with pytest.raises(EntradaInvalida, match="no arranca"):
        R.amplitud_balance_armonico(_cristal(), "2000", "1e-7", **_PIERCE)


@pytest.mark.external
def test_cristal_contra_ngspice():
    # Pierce con BJT: C1 = C2 = 100 pF, R = 2 kΩ, RB = 1 MΩ, I = 40 µA,
    # CE = 10 nF. La frecuencia de ngspice depende del paso (trapezoidal,
    # error ∝ h²: 400 puntos por ciclo dan −20 ppm); se extrapola por
    # Richardson con 800 y 1600 puntos por ciclo. Exploración: x de ngspice
    # 4,10204 (balance 4,10209, descriptiva 4,2828); f 1 016 271,38 Hz
    # (balance 1 016 271,37; descriptiva −160 ppm).
    import math
    import os
    import subprocess
    import tempfile

    import numpy as np
    sys.path.insert(0, str(Path(__file__).parent))
    from test_circuits_ci9_cierre_squegging_ngspice import _NGSPICE
    if _NGSPICE is None:
        pytest.skip("ngspice no está instalado")
    ls, cs, c0, rs = 25e-3, 1e-12, 5e-12, 160
    fs = 1 / (2 * math.pi * math.sqrt(ls * cs))

    def corre(ppc, ciclos=3000, cola=300):
        per = 1 / fs
        texto = f"""pierce
.model qn npn(IS=1e-15 BF=1e5 VAF=1e9)
VCC vcc 0 10
R1 vcc c 2000
C1 b 0 100e-12
C2 c 0 100e-12
C0 b c {c0}
LS b x {ls}
RS x y {rs}
CS y c {cs}
RB b 0 1e6
Q1 c b e qn
IE e vee 4e-5
VEE vee 0 -5
CE e 0 10e-9
IK 0 b pulse(0 1e-5 0 1n 1n 100n 1)
.options temp=27.0 tnom=27.0 reltol=1e-7 abstol=1e-15 vntol=1e-10
.tran {per / ppc} {ciclos * per} {(ciclos - cola) * per} {per / ppc}
.control
run
linearize
wrdata @D@ v(b) v(e)
.endc
.end
"""
        with tempfile.TemporaryDirectory() as d:
            ruta, datos = os.path.join(d, "o.cir"), os.path.join(d, "o.dat")
            with open(ruta, "w", encoding="utf-8") as fh:
                fh.write(texto.replace("@D@", datos))
            subprocess.run([_NGSPICE, "-b", "-o", os.path.join(d, "o.log"), ruta],
                           capture_output=True, text=True, timeout=1800)
            m = np.loadtxt(datos, ndmin=2)
        return _medida_ngspice(m[:, 0], m[:, 1] - m[:, 3])

    (x8, f8), (x16, f16) = corre(800), corre(1600)
    f_ng, x_ng = f16 + (f16 - f8) / 3, x16 + (x16 - x8) / 3
    b = R.amplitud_balance_armonico(_cristal(), "2000", "4e-5", ce="10e-9", **_PIERCE)
    assert all(ok for _t, ok, _d in b.verificacion), b.verificacion
    ex_b, ex_d = x_ng / float(b.x) - 1, x_ng / float(b.x_descriptiva) - 1
    ef_b, ef_d = f_ng / float(b.f) - 1, f_ng / float(b.f_descriptiva) - 1
    print(f"Pierce: x {ex_b:+.4%} (descriptiva {ex_d:+.3%}); f {ef_b:+.3e} "
          f"(descriptiva {ef_d:+.3e}); corrección de Richardson {(f16 - f8) / 3 / f16:.2e}")
    assert abs(ex_b) < 1e-4 and abs(ef_b) < 1e-6, (ex_b, ef_b)
    assert abs(ex_d) > 0.03 and abs(ef_d) > 1e-4
