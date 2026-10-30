# SPDX-License-Identifier: MIT
"""Shooting en el dominio del tiempo (gate CI9-54): el oráculo independiente del balance armónico.

`circuits_shooting` integra la EDO del circuito y la ecuación variacional (monodromía)
y saca los exponentes de Floquet sin truncar armónicos. Aquí se prueba **el propio
oráculo** antes de usarlo para juzgar al dominio:

* forma normal de Hopf (solución analítica): radio `√μ`, periodo `2π/ω`, exponentes
  de Floquet `0` y `−2μ`; mismo resultado por el camino descriptor `M(x)·ẋ = f`
  con `M` constante y con `M` dependiente de `x`;
* el jacobiano por paso complejo frente al analítico (10⁻¹⁴);
* falla cerrado: sin órbita periódica, Newton cerraba el equilibrio (defecto encontrado
  por esta prueba: ahora exige velocidad no nula y `Φ·g = g`) y lanza `RuntimeError`;
* mutación: un jacobiano sin el término cruzado ±ω da otro exponente o no converge;
* el Colpitts nº 3 de la familia (CI9-53 §4) frente a `_Floquet` del dominio:
  exponentes a 10⁻⁵ y umbral a 2·10⁻⁵ (el dominio tiene su truncación a 6 armónicos).
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("scipy")
sys.path.insert(0, str(Path(__file__).parent))
import circuits_shooting as S  # noqa: E402

MU, W = 0.8, 3.0


def _hopf_f(x):
    u, v = x
    r2 = u * u + v * v
    return np.array([MU * u - W * v - u * r2, W * u + MU * v - v * r2], dtype=x.dtype)


def _hopf_jac(x):
    u, v = x
    return np.array([[MU - 3 * u * u - v * v, -W - 2 * u * v],
                     [W - 2 * u * v, MU - u * u - 3 * v * v]])


def _orbita_hopf(sis):
    x, t, phi = S.orbita(sis, np.array([0.95, 0.1]), 2 * math.pi / W * 1.01,
                         escala=np.array([1.0, 1.0]))
    return x, t, phi


def test_jacobiano_por_paso_complejo_es_el_analitico():
    sis = S.Sistema(_hopf_f)
    for x in ([0.3, -0.7], [1.1, 0.2], [-0.4, 0.9]):
        assert np.max(np.abs(sis.jac(np.array(x)) - _hopf_jac(np.array(x)))) < 1e-13


@pytest.mark.parametrize("variante", ["identidad", "escala", "masa_de_x"])
def test_hopf_orbita_periodo_y_exponentes_analiticos(variante):
    if variante == "identidad":
        sis = S.Sistema(_hopf_f)
    elif variante == "escala":                       # M = 2·I, f = 2·f_hopf: la misma dinámica
        sis = S.Sistema(lambda x: 2 * _hopf_f(x), lambda x: 2 * np.eye(2, dtype=x.dtype))
    else:                                            # M(x) = [[1, a(x)], [0, 1]], f = M·f_hopf
        def masa(x):
            m = np.array([[1.0 + 0 * x[0], 0.3 * x[0] ** 2 + 0.1], [0 * x[0], 1.0 + 0 * x[0]]],
                         dtype=x.dtype)
            return m
        sis = S.Sistema(lambda x: masa(x) @ _hopf_f(x), masa)
    x, t, phi = _orbita_hopf(sis)
    assert abs(math.hypot(*x) - math.sqrt(MU)) < 1e-9          # radio √μ
    assert abs(t - 2 * math.pi / W) < 1e-9                       # periodo 2π/ω
    ex = S.exponentes(phi, t)
    assert abs(ex[S.modo_de_fase(ex)]) < 1e-8                    # el modo de fase: 0
    resto = S.mayor_sin_fase(ex)
    assert abs(resto.real - (-2 * MU)) < 1e-8 and abs(resto.imag) < 1e-6    # −2μ


def test_exponentes_con_multiplicador_cero_son_menos_infinito_sin_avisos(recwarn):
    """Un multiplicador exactamente 0 (modo rígido que decae del todo) da −∞ explícito, sin
    `log(0)` ni NaN; el resto de exponentes no cambia y −∞ queda el último."""
    phi = np.diag([0.0, 1.0, 0.5 * math.e ** -2.0])
    s = S.exponentes(phi, 2.0)
    assert not [w for w in recwarn.list if issubclass(w.category, RuntimeWarning)]
    assert not np.isnan(s).any()
    assert s[-1].real == -np.inf and s[-1].imag == 0
    assert abs(s[0]) < 1e-15                                   # μ = 1 → 0
    assert abs(s[1] - (math.log(0.5) - 2.0) / 2.0) < 1e-15
    assert S.modo_de_fase(s) == 0
    assert abs(S.mayor_sin_fase(s) - s[1]) < 1e-15


def test_falla_cerrado_sin_orbita_periodica():
    # Sistema lineal amortiguado: no hay órbita periódica; el único «cierre» es el equilibrio.
    sis = S.Sistema(lambda x: np.array([-x[0] - 2 * x[1], 2 * x[0] - x[1]], dtype=x.dtype))
    with pytest.raises(RuntimeError):
        S.orbita(sis, np.array([1.0, 0.0]), 3.0, escala=np.array([1.0, 1.0]), pasos=12)


def test_mutacion_jacobiano_sin_termino_cruzado_se_detecta():
    sis = S.Sistema(_hopf_f)
    _x, t, phi = _orbita_hopf(sis)
    bueno = S.mayor_sin_fase(S.exponentes(phi, t)).real
    original = S.Sistema.jac

    def sin_cruzado(self, x):
        j = original(self, x)
        j[0, 1] = j[1, 0] = 0.0                       # mutante: se pierde el acoplo ±ω
        return j
    S.Sistema.jac = sin_cruzado
    try:
        x, t2, phi2 = S.orbita(sis, np.array([0.95, 0.1]), 2 * math.pi / W * 1.01,
                               escala=np.array([1.0, 1.0]), pasos=60)
        malo = S.mayor_sin_fase(S.exponentes(phi2, t2)).real
    except RuntimeError:                              # no converge: también es detectarlo
        malo = None
    finally:
        S.Sistema.jac = original
    assert malo is None or abs(malo - bueno) > 1e-3, (bueno, malo)
    assert abs(bueno - (-2 * MU)) < 1e-8


# -- Colpitts nº 3 de la familia (CI9-53 §4) -------------------------------------------

_C3 = dict(l=6.322e-06, c1=8.732e-10, c2=3.839e-09, i=0.0006866, rc=778.2)
_PER3 = 2 * math.pi * math.sqrt(_C3["l"] * _C3["c1"] * _C3["c2"] / (_C3["c1"] + _C3["c2"]))
# Floquet del dominio (6 armónicos, `estabilidad_amplitud(modelo="floquet")`, CI9-53 §4):
_DOM_UMBRAL3 = 6.409490521764327e-07
# a CE = 0,47 µF, medidos por el dominio en esta sesión (osciladores_rf_real, 6 armónicos):
_DOM_EXP_047 = -1898.9904284402362 + 8626.443281271531j


def _orbita_colpitts(ce, ini=None):
    s = S.colpitts_em(**_C3, ce=ce, beta=1e5)
    if ini is None:
        x0 = S.punto_inicial_colpitts(i=_C3["i"], beta=1e5, rc=_C3["rc"])
        ini = (S.asienta(S.colpitts_em(**_C3, ce=4.7e-7, beta=1e5), x0, 2000 * _PER3), _PER3)
    x, t, phi = S.orbita(s, ini[0], ini[1], escala=np.maximum(np.abs(ini[0]), 1e-3))
    return (x, t), phi


def test_colpitts_nro3_exponentes_del_dominio_a_1e5():
    (x, t), phi = _orbita_colpitts(4.7e-7)
    ex = S.exponentes(phi, t)
    assert abs(ex[S.modo_de_fase(ex)]) < 1e-3                    # 1/s; ω_env ~ 8·10³
    lento = S.mayor_sin_fase(ex)
    assert abs(lento - _DOM_EXP_047) / abs(_DOM_EXP_047) < 1e-5, lento


def test_colpitts_nro3_umbral_por_shooting_frente_al_dominio():
    """σ(CE) por shooting y su cruce por 0 (secante): el dominio (6 armónicos) a < 2·10⁻⁵.
    Antes, por el ajuste de la envolvente de ngspice tras una rampa, −0,108 % (el sesgo es
    del protocolo: `test_circuits_ci9_54_ngspice`)."""
    ini, _ = _orbita_colpitts(4.7e-7)
    pts = {}
    for ce in (6.40e-7, 6.41e-7):
        ini, phi = _orbita_colpitts(ce, ini)
        pts[ce] = S.mayor_sin_fase(S.exponentes(phi, ini[1])).real
    a, b = 6.40e-7, 6.41e-7
    assert pts[a] < 0 < pts[b]
    fa, fb = pts[a], pts[b]
    for _ in range(5):
        m = a + (b - a) * (-fa) / (fb - fa)
        ini, phi = _orbita_colpitts(m, ini)
        fm = S.mayor_sin_fase(S.exponentes(phi, ini[1])).real
        if fm < 0:
            a, fa = m, fm
        else:
            b, fb = m, fm
    assert abs(m / _DOM_UMBRAL3 - 1) < 2e-5, m / _DOM_UMBRAL3 - 1
    # y no a −0,108 % (ngspice con la rampa): el shooting está del lado del dominio
    assert abs(m / 6.41642e-7 - 1) > 5e-4
