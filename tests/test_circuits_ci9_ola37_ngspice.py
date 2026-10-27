# SPDX-License-Identifier: MIT
"""CI-9 ola 37: osciladores reales contra **ngspice 42** (``external``).

- **Punto Q** del Colpitts real (`.op` con el Gummel-Poon de ngspice reducido
  a Ebers-Moll: `VAF`, `IKF` infinitos) frente a `punto_q`.
- **Amplitud estabilizada**: Colpitts y Hartley con BJT real, emisor
  desacoplado y tirado por una fuente de corriente, 3000 ciclos de
  transitorio; la componente fundamental de `v(b)` en los últimos 50 ciclos
  frente a la función descriptiva del dominio. La cota (2 %) es la de la
  aproximación de primer armónico; lo observado se imprime.
- **Arranque con parásitos**: el modelo de pequeña señal con `rπ`, `ro`,
  `Cπ`, `Cμ` a 0,98 y 1,02 veces la `gm` crítica del dominio: la envolvente
  decae y crece con la tasa del polo del dominio.
- **Pierce con Q ≈ 1,6·10⁵**: la tasa de crecimiento de la envolvente.

Los netlists se escriben aquí desde el esquema de libro, no con los
constructores del dominio.
"""

from __future__ import annotations

import math
import os
import shutil
import subprocess
import tempfile
from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits import osciladores_rf as O
from academic_core.domain.engineering.circuits import osciladores_rf_real as R
from academic_core.domain.engineering.circuits.contrato import con_precision
from academic_core.domain.engineering.circuits.osciladores import (
    disena_colpitts,
    disena_cristal,
    disena_hartley,
)

np = pytest.importorskip("numpy")
_NGSPICE = shutil.which("ngspice_con") or shutil.which("ngspice")

pytestmark = [
    pytest.mark.external,
    pytest.mark.skipif(_NGSPICE is None, reason="ngspice no está instalado"),
]

_T = 300.15
_TEMP_C = _T - 273.15


def _corre(texto: str, vectores: str) -> list:
    with tempfile.TemporaryDirectory() as d:
        ruta, datos = os.path.join(d, "o.cir"), os.path.join(d, "o.dat")
        texto = texto.replace("@DATOS@", f"wrdata {datos} {vectores}")
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write(texto)
        subprocess.run([_NGSPICE, "-b", "-o", os.path.join(d, "o.log"), ruta],
                       capture_output=True, text=True, timeout=900)
        return np.loadtxt(datos, ndmin=2)


def _armonico(t, v, desde, n=1):
    m = t >= desde
    tt, vv = t[m], v[m] - v[m].mean()
    zc = tt[1:][(vv[:-1] <= 0) & (vv[1:] > 0)]
    f = (len(zc) - 1) / (zc[-1] - zc[0])
    # Ventana de un número entero de periodos para la proyección.
    t0, t1 = zc[0], zc[-1]
    w = (tt >= t0) & (tt <= t1)
    a = 2 * abs(np.trapezoid(vv[w] * np.exp(-2j * np.pi * n * f * tt[w]), tt[w])) / (t1 - t0)
    return f, a


def _fundamental(t, v, desde):
    return _armonico(t, v, desde, 1)


def _envolvente(t, v, desde):
    """Tasa de crecimiento: recta por ln(pico) de cada ciclo."""
    m = t >= desde
    tt, vv = t[m], v[m]
    k = np.where((vv[1:-1] > vv[:-2]) & (vv[1:-1] >= vv[2:]) & (vv[1:-1] > 0))[0] + 1
    tp, vp = [], []
    for i in k:
        den = vv[i - 1] - 2 * vv[i] + vv[i + 1]
        d = 0.5 * (vv[i - 1] - vv[i + 1]) / den
        tp.append(tt[i] + d * (tt[i + 1] - tt[i]))
        vp.append(vv[i] - 0.25 * (vv[i - 1] - vv[i + 1]) * d)
    return np.polyfit(tp, np.log(vp), 1)[0]


# ---------------------------------------------------------------------------
# Punto Q
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("beta", ["50", "100", "400"])
def test_punto_q_contra_ngspice_op(beta):
    with con_precision():
        q = R.punto_q("10", "1000", "1e-3", "1e5", beta=beta)
    filas = _corre(f"""q
.model qn npn(IS=1e-15 BF={beta} BR=1 NF=1 NR=1)
VCC vcc 0 10
R1 vcc c 1000
RB b 0 1e5
Q1 c b e qn
IE e 0 1e-3
.options temp={_TEMP_C} tnom={_TEMP_C} reltol=1e-9 abstol=1e-18 vntol=1e-12 gmin=1e-25
.control
op
@DATOS@
.endc
.end
""", "v(c) v(b) v(e)")
    # gmin: ngspice pone 1e-12 S en paralelo con cada unión; con −9 V en la
    # BC son ~9 pA de base que en 100 kΩ mueven la base ~1 µV.
    vc, vb, ve = filas[0][1], filas[0][3], filas[0][5]
    ic = (10 - vc) / 1000
    assert abs(float(q.ic) / ic - 1) < 1e-6
    assert abs(float(q.vbe) - (vb - ve)) < 1e-6
    assert abs(float(q.vce) - (vc - ve)) < 1e-6


# ---------------------------------------------------------------------------
# Amplitud estabilizada
# ---------------------------------------------------------------------------

def _colpitts_bjt(l, c1, c2, r, i, bf, rb):
    f0 = 1 / (2 * math.pi * math.sqrt(l * c1 * c2 / (c1 + c2)))
    return f0, f"""colpitts
.model qn npn(IS=1e-15 BF={bf} VAF=1e9)
VCC vcc 0 10
R1 vcc c {r}
C1 c 0 {c1}
C2 b 0 {c2}
L1 c m {l}
CB m b 1u
RB b 0 {rb}
Q1 c b e qn
IE e vee {i}
VEE vee 0 -5
CE e 0 100n
IK 0 b pulse(0 1e-4 0 1n 1n 20n 1)
.options temp={_TEMP_C} tnom={_TEMP_C} reltol=1e-6 abstol=1e-15 vntol=1e-9
.tran {1 / f0 / 200} {3000 / f0} {2900 / f0} {1 / f0 / 200}
.control
run
@DATOS@
.endc
.end
"""


@pytest.mark.parametrize("i,bf,rb", [(3e-4, 1e5, 1e7), (1e-3, 1e5, 1e7),
                                     (3e-4, 100, 47e3)])
def test_amplitud_colpitts_contra_ngspice(i, bf, rb):
    l, c1, c2, r = 10e-6, 1e-9, 4e-9, 1000.0
    f0, net = _colpitts_bjt(l, c1, c2, r, i, bf, rb)
    d = _corre(net, "v(b) v(c)")
    t, vb, vc = d[:, 0], d[:, 1], d[:, 3]
    f_ng, a_b = _fundamental(t, vb, t[-1] - 50 / f0)
    _f, a_c = _fundamental(t, vc, t[-1] - 50 / f0)
    with con_precision():
        osc = disena_colpitts(str(l), str(c1), str(c2))
        a = R.amplitud_estabilizada(
            osc, str(r), str(i), temperatura=str(_T),
            beta=None if bf > 1e4 else str(bf),
            r_base=None if rb > 1e6 else str(rb))
    print(f"vb: ngspice {a_b:.6g} V, dominio {float(a.v_base):.6g} V; "
          f"vc: {a_c:.6g} / {float(a.v_colector):.6g}; f {f_ng:.6g} / {float(a.f):.6g}")
    _f, a2 = _armonico(t, vb, t[-1] - 50 / f0, 2)
    print(f"2º armónico en la base: ngspice {a2 / a_b:.4g}, dominio "
          f"{float(a.armonicos[0][1]):.4g}")
    assert all(ok for _t, ok, _d in a.verificacion)
    assert abs(float(a.v_base) / a_b - 1) < 0.02
    assert abs(float(a.v_colector) / a_c - 1) < 0.02
    assert abs(float(a.f) / f_ng - 1) < 1e-3
    # La estimación de validez (armónicos inyectados en la red pasiva) es la
    # que da ngspice para el 2º armónico, al 20 % de su propio valor.
    assert abs(float(a.armonicos[0][1]) / (a2 / a_b) - 1) < 0.2


def test_hartley_fuera_del_primer_armonico_falla_cerrado():
    """Hallazgo: en el Hartley los armónicos del colector llegan a la base por
    C (en el Colpitts, C2 los deriva a masa). El dominio estima un 7,5 % de
    armónicos en la base y **no da por buena** la amplitud; ngspice, con el
    mismo esquema de polarización que el Colpitts, no llega a esa amplitud:
    la oscilación crece, satura el colector y se bloquea («squegging»)."""
    l1, l2, c, m, r, i = 10e-6, 5e-6, 1e-9, 2e-6, 1000.0, 1e-4
    with con_precision():
        osc = disena_hartley(str(l1), str(l2), str(c), str(m))
        a = R.amplitud_estabilizada(osc, str(r), str(i), temperatura=str(_T))
    filas = {t: ok for t, ok, _d in a.verificacion}
    assert filas["la aproximación de primer armónico vale (armónicos en la base ≤ 5 %)"] is False
    f0 = float(osc.f0)
    k = m / math.sqrt(l1 * l2)
    d = _corre(f"""hartley
.model qn npn(IS=1e-15 BF=1e5 VAF=1e9)
VCC vcc 0 10
R1 vcc c {r}
L2 b 0 {l2}
L1 vcc c {l1}
K1 L2 L1 {k}
C1 b c {c}
Q1 c b e qn
IE e vee {i}
VEE vee 0 -5
CE e 0 100n
IK 0 b pulse(0 1e-4 0 1n 1n 20n 1)
.options temp={_TEMP_C} tnom={_TEMP_C} reltol=1e-6 abstol=1e-15 vntol=1e-9
.tran {1 / f0 / 200} {60e-6} 0 {1 / f0 / 200}
.control
run
@DATOS@
.endc
.end
""", "v(b) v(c) v(e)")
    vc, ve = d[:, 3], d[:, 5]
    # El colector llega a saturar (VCE < 0,3 V) y el emisor se carga hasta
    # cortar la unión base-emisor: no hay régimen de primer armónico.
    assert (vc - ve).min() < 0.3
    assert ve.max() > 0


# ---------------------------------------------------------------------------
# Arranque con parásitos: tasa de la envolvente
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("factor", [0.98, 1.02])
def test_envolvente_con_parasitos_contra_ngspice(factor):
    l, c1, c2, r = 10e-6, 1e-9, 4e-9, 1000.0
    rpi, ro, cpi, cmu = 2600.0, 1e5, 10e-12, 2e-12
    tr = O.Transistor(rpi=Decimal("2600"), ro=Decimal("100000"),
                      cpi=Decimal("10e-12"), cmu=Decimal("2e-12"))
    with con_precision():
        osc = disena_colpitts(str(l), str(c1), str(c2))
        a = R.arranque_real(osc, str(r), tr)
        gm = a.gm_critica * Decimal(str(factor))
        p, _ = O._par_dominante(O.circuito_colpitts(osc, gm, Decimal(r),
                                                    transistor=tr),
                                Decimal(2) * Decimal(str(math.pi)) * osc.f0)
    f = float(a.f_critica)
    d = _corre(f"""ps
L1 b c {l} ic=1e-6
C2 b 0 {c2} ic=0
C1 c 0 {c1} ic=0
R1 c 0 {r}
G1 c 0 b 0 {float(gm)}
RPI b 0 {rpi}
RO c 0 {ro}
CPI b 0 {cpi} ic=0
CMU b c {cmu}
.options reltol=1e-9 abstol=1e-18 vntol=1e-15
.tran {1 / f / 400} {200 / f} 0 {1 / f / 400} uic
.control
run
@DATOS@
.endc
.end
""", "v(b)")
    t, vb = d[:, 0], d[:, 1]
    sigma = _envolvente(t, vb, 20 / f)
    print(f"σ: ngspice {sigma:.6g} 1/s, dominio {float(p.re):.6g} 1/s")
    assert (sigma > 0) == (factor > 1)
    assert abs(sigma / float(p.re) - 1) < 0.02


# ---------------------------------------------------------------------------
# Pierce con su Q real
# ---------------------------------------------------------------------------

def test_pierce_crecimiento_contra_ngspice():
    ls, cs, c0, rs = 0.0254, 2.5e-14, 6e-12, 20.0
    c1, c2, r = 33e-12, 33e-12, 2000.0
    with con_precision():
        osc = disena_cristal(str(ls), str(cs), str(c0), str(rs))
        w0 = Decimal(2) * Decimal(str(math.pi)) * osc.f0
        gm_c, _f, _ppm, _m = O._pierce(osc, (str(c1), str(c2), str(r)), str(rs), w0)
        gm = gm_c * 2
        p, _ = O._par_dominante(O._circuito_pierce(
            osc, Decimal(str(c1)), Decimal(str(c2)), Decimal(str(r)),
            Decimal(str(rs)), gm), w0)
    f = float(p.im) / (2 * math.pi)
    d = _corre(f"""pierce
C1 a 0 {c1} ic=0
C2 b 0 {c2} ic=0
R1 b 0 {r}
C0 a b {c0}
LS a x {ls} ic=1e-6
RS x y {rs}
CS y b {cs} ic=0
G1 b 0 a 0 {float(gm)}
.options reltol=1e-9 abstol=1e-18 vntol=1e-15
.tran {1 / f / 200} {400 / f} 0 {1 / f / 200} uic
.control
run
@DATOS@
.endc
.end
""", "v(a)")
    t, va = d[:, 0], d[:, 1]
    sigma = _envolvente(t, va, 40 / f)
    print(f"Pierce σ: ngspice {sigma:.6g} 1/s, dominio {float(p.re):.6g} 1/s")
    assert abs(sigma / float(p.re) - 1) < 0.02
