# SPDX-License-Identifier: MIT
"""Gate CI9-54 contra ngspice 42 (``external``): el Colpitts nº 3 de la familia (−0,10 %).

CI9-53 §4 midió el umbral lineal del nº 3 con ngspice (rampa de CE y ajuste de una
sinusoide amortiguada a la envolvente) a +0,108 % del Floquet del dominio, sin explicar.
Con un tercer método, el **shooting** (`circuits_shooting`: monodromía de la EDO, sin
truncación), el umbral del dominio queda a −6·10⁻⁶ (`test_circuits_ci9_54_shooting`);
quien se desviaba era la medida. Aquí:

1. **Protocolo limpio**: ngspice arranca con `uic` sobre la órbita exacta del shooting más
   una perturbación pequeña (2·10⁻³) en la dirección propia lenta; σ y la frecuencia de
   la envolvente frente a las del shooting en CE·(0,99; 1; 1,01).
2. **Dependencia de la amplitud**: el mismo protocolo con una perturbación de 1,0 mide una
   σ mucho menor: el ajuste de la envolvente tras un transitorio grande mide la relajación
   no lineal, no el exponente de Floquet (la causa del sesgo del protocolo antiguo).
3. **Gemelo** (`slow`, sin ngspice): la EDO integrada con LSODA a 10⁻¹⁰ y el protocolo
   antiguo exacto (continua + patada, rampa de CE de 4000 ciclos, mismo muestreo y ajuste)
   da σ ≈ −4 1/s en el umbral (exacto: +0,03 1/s); ngspice con ese protocolo dio −4,17
   (ejecutado en el gate CI9-54, 40 000 ciclos, 100 ppc).

Exploración (CE = umbral del dominio, 6,409490e-7 F; σ en 1/s; ngspice 100 ppc):
  shooting     σ(0,99) = −53,134   σ(1) = +0,033   σ(1,01) = +52,171
  ngspice uic  σ(0,99) = −53,364   σ(1) = −0,047   σ(1,01) = +52,110  (eps = 2e-3)
  ngspice uic, CE = umbral: eps 2e-4 → +0,086; 2e-2 → −0,174; 6e-2 → −0,210;
                            0,3 → −1,156; 1,0 → −9,299.
La resolución del propio ajuste con la órbita sin perturbar más allá de eso es ~0,5 1/s
(el gemelo en scipy da +0,44 con eps = 2e-3 donde la σ exacta es +0,033): ±0,5 1/s son
±6·10⁻⁵ en CE, ±0,01 %.
"""

from __future__ import annotations

import math
import shutil
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("numpy")
pytest.importorskip("scipy")
sys.path.insert(0, str(Path(__file__).parent))
import circuits_gp_ngspice as N  # noqa: E402
import circuits_shooting as S  # noqa: E402
import circuits_umbral_lineal_ngspice as U  # noqa: E402

_NGSPICE = shutil.which("ngspice_con") or shutil.which("ngspice")
pytestmark = [pytest.mark.external,
              pytest.mark.skipif(_NGSPICE is None, reason="ngspice no está instalado")]

_C3 = dict(l=6.322e-06, c1=8.732e-10, c2=3.839e-09, i=0.0006866, rc=778.2)
_PER = 2 * math.pi * math.sqrt(_C3["l"] * _C3["c1"] * _C3["c2"] / (_C3["c1"] + _C3["c2"]))
_UMBRAL = 6.409490521764327e-07            # Floquet del dominio (CI9-53 §4, 6 armónicos)


def _orbita(ce, ini=None):
    s = S.colpitts_em(**_C3, ce=ce, beta=1e5)
    if ini is None:
        x0 = S.punto_inicial_colpitts(i=_C3["i"], beta=1e5, rc=_C3["rc"])
        ini = (S.asienta(S.colpitts_em(**_C3, ce=4.7e-7, beta=1e5), x0, 2000 * _PER), _PER)
    x, t, phi = S.orbita(s, ini[0], ini[1], escala=np.maximum(np.abs(ini[0]), 1e-3))
    return s, x, t, phi


def _perturbada(ce, eps):
    """Órbita exacta y un punto a distancia relativa `eps` en la dirección propia lenta."""
    _s, x, t, phi = _orbita(ce)
    mu, v = np.linalg.eig(phi)
    sg = np.log(mu.astype(complex)) / t
    lento = S.mayor_sin_fase(sg)
    k = int(np.argmin(np.abs(sg - lento)))
    d = np.real(v[:, k])
    esc = np.maximum(np.abs(x), 1e-3)
    d = d / np.max(np.abs(d / esc)) * eps
    return x, t, x + d * 1.0, lento


def _ngspice_uic(ce, xi, t, ciclos=20000, ppc=100):
    vc, vb, il, vcb, ve = xi
    txt = f"""colpitts uic
.model qn npn(IS=1e-15 BF=1e5 VAF=1e9)
VCC vcc 0 15
R1 vcc c {_C3['rc']}
C1 c 0 {_C3['c1']} ic={vc}
C2 b 0 {_C3['c2']} ic={vb}
L1 c m {_C3['l']} ic={il}
CB m b 100e-9 ic={vcb}
RB b 0 1000
Q1 c b e qn
IE e vee {_C3['i'] * (1 + 1e-5)}
VEE vee 0 -5
CE e 0 {ce} ic={ve}
.ic v(c)={vc} v(b)={vb} v(e)={ve} v(m)={vb + vcb}
.options temp=27 tnom=27 reltol=1e-7 abstol=1e-15 vntol=1e-10
.tran {t / ppc} {ciclos * t} 0 {t / ppc} uic
.control
run
linearize
wrdata @D@ v(b)
.endc
.end
"""
    m = U.corre(txt)
    return m[:, 0], m[:, 1]


def _sigma_ng(ce, eps):
    x, t, xi, lento = _perturbada(ce, eps)
    tt, vb = _ngspice_uic(ce, xi, t)
    f = U.frecuencia(tt[-len(tt) // 4:], vb[-len(vb) // 4:])
    e = U.envolvente(tt, vb, f)
    sg, fe, res = U.ajusta((np.arange(len(e)) / f)[::5], e[::5], lento.imag / (2 * math.pi))
    return sg, fe, res, lento


@pytest.mark.parametrize("k", [0.99, 1.0, 1.01])
def test_protocolo_limpio_coincide_con_el_shooting(k):
    sg, fe, res, lento = _sigma_ng(k * _UMBRAL, 2e-3)
    print(f"k = {k}: shooting σ = {lento.real:+.3f}, ngspice σ = {sg:+.3f} 1/s; "
          f"f_env {lento.imag / (2 * math.pi):.2f} / {fe:.2f} Hz; residuo {res:.3f}")
    assert res < 0.05
    assert abs(sg - lento.real) < 0.6                       # 1/s ≈ 7·10⁻⁵ en CE
    assert abs(fe - lento.imag / (2 * math.pi)) < 1.0       # Hz


def test_el_sesgo_del_protocolo_antiguo_es_dependencia_de_la_amplitud():
    chico, _f, _r, lento = _sigma_ng(_UMBRAL, 2e-3)
    grande, _f, _r, _l = _sigma_ng(_UMBRAL, 1.0)
    print(f"σ(2e-3) = {chico:+.3f}, σ(1,0) = {grande:+.3f}; exacto {lento.real:+.3f}")
    assert abs(chico - lento.real) < 0.6
    assert grande < chico - 5                                # la relajación no lineal


@pytest.mark.slow
def test_gemelo_scipy_reproduce_el_protocolo_antiguo_sin_ngspice():
    from scipy.integrate import solve_ivp
    ciclos, rampa, tk, ppc = 40000, 4000, 6000, 100
    vt = S.vt_de(300.15)
    ie = _C3["i"] * (1 + 1e-5)
    ce0 = 0.6 * _UMBRAL

    def f(t, x, kick):
        vc, vb, il, vcb, ve = x
        ce = ce0 + (_UMBRAL - ce0) * min(max(t / (rampa * _PER), 0), 1)
        ebe, ebc = math.exp((vb - ve) / vt), math.exp((vb - vc) / vt)
        icc = 1e-15 * (ebe - ebc) - 1e-15 * (ebc - 1)
        ibb = 1e-15 * 1e-5 * (ebe - 1) + 1e-15 * (ebc - 1)
        return [((15 - vc) / _C3["rc"] - il - icc) / _C3["c1"],
                (il - vb / 1000 - ibb + kick) / _C3["c2"], (vc - vb - vcb) / _C3["l"],
                il / 100e-9, (icc + ibb - ie) / ce]
    x0 = S.punto_inicial_colpitts(i=_C3["i"], beta=1e5, rc=_C3["rc"], amplitud=0.0)
    s1 = solve_ivp(lambda t, x: f(t, x, 1e-4), (0, 22e-9), x0, method="LSODA",
                   rtol=1e-10, atol=1e-14)
    rejilla = np.arange(0, ciclos * _PER, _PER / ppc)
    tt = np.concatenate([[22e-9], rejilla[rejilla > 22e-9]])
    s2 = solve_ivp(lambda t, x: f(t, x, 0.0), (22e-9, tt[-1]), s1.y[:, -1], method="LSODA",
                   rtol=1e-10, atol=1e-13, t_eval=tt)
    sel = s2.t >= (tk - 600) * _PER
    t, vb = s2.t[sel], s2.y[1][sel]
    fr = U.frecuencia(t[-len(t) // 4:], vb[-len(t) // 4:])
    e = U.envolvente(t, vb, fr)
    sg, _fe, res = U.ajusta((np.arange(len(e)) / fr)[::5], e[::5], 1208.0)
    print(f"gemelo, protocolo antiguo (40 000 ciclos): σ = {sg:+.3f} 1/s, residuo {res:.3f}")
    assert res < 0.05
    assert -5.0 < sg < -3.0                    # ngspice dio −4,17; exacto +0,033


# -- Gummel–Poon en dos Colpitts más (CI9-53 §3 lo contrastó en uno) ------------------------
# Régimen con CE = 0,2 µF (estable): la fundamental de v(b) − v(e) exteriores y la frecuencia
# de ngspice con el `.model` nativo, a 200 y 400 puntos por ciclo y extrapolados en h²
# (Richardson), frente al balance GP del dominio (12 armónicos) y al shooting en el tiempo.
#   A: dominio 0,45427351 V / 1 781 608,758 Hz; shooting 0,45427513 / 1 781 607,198;
#      ngspice 200 / 400 ppc 0,45425102 / 0,45426167 V; 1 781 537,9 / 1 781 575,9 Hz
#   B: dominio 0,21716764 V / 2 371 693,836 Hz; shooting 0,21716811 / 2 371 693,813;
#      ngspice 200 / 400 ppc 0,21713379 / 0,21715777 V; 2 371 558,0 / 2 371 647,2 Hz
_GP_CASOS = {
    "A": dict(c=dict(l=10e-6, c1=1e-9, c2=4e-9, rc=1000.0, i=1e-3, beta=150.0),
              par=dict(is_="1e-15", tf="0.8e-9", cje="10e-12", cjc="4e-12", rb="50", rbm="5",
                       irb="5e-5"),
              dominio=(0.45427351, 1781608.758)),
    "B": dict(c=dict(l=6.322e-6, c1=0.8732e-9, c2=3.839e-9, rc=778.2, i=0.6866e-3, beta=100.0),
              par=dict(is_="1e-15", tf="0.3e-9", cje="15e-12", cjc="6e-12", rb="80", rbm="8",
                       irb="2e-4"),
              dominio=(0.21716764, 2371693.836)),
}


@pytest.mark.parametrize("nombre", ["A", "B"])
def test_gp_regimen_en_dos_colpitts_mas_frente_a_ngspice(nombre):
    k = _GP_CASOS[nombre]
    res = {}
    for ppc in (200, 400):
        t, vb, ve, _vc = N.colpitts(2e-7, par=k["par"], beta=k["c"]["beta"], i=k["c"]["i"],
                                    l=k["c"]["l"], c1=k["c"]["c1"], c2=k["c"]["c2"],
                                    rc=k["c"]["rc"], ciclos=3000, desde=2500, ppc=ppc)
        v1, f, _m, deriva = N.fundamental(t, vb - ve)
        assert deriva < 1e-5, deriva                        # en régimen
        res[ppc] = (v1, f)
    v_ext = res[400][0] + (res[400][0] - res[200][0]) / 3   # el error del paso es O(h²)
    f_ext = res[400][1] + (res[400][1] - res[200][1]) / 3
    dv, df = k["dominio"][0] / v_ext - 1, k["dominio"][1] / f_ext - 1
    print(f"{nombre}: ngspice (Richardson) {v_ext:.8f} V, {f_ext:.3f} Hz; dominio {dv:+.2e}, {df:+.2e}")
    assert abs(dv) < 3e-5 and abs(df) < 2e-5
    # el error de ngspice baja con el paso hacia el dominio: 200 ppc > 400 ppc > Richardson
    e200, e400 = (abs(k["dominio"][1] / res[p][1] - 1) for p in (200, 400))
    assert e200 > e400 > abs(df), (e200, e400, df)
