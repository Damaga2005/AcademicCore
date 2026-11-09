# SPDX-License-Identifier: MIT
"""CI-2, límite L6 (2026-11-09): el `r=` (repetición) del PWL.

Antes, el PWL no admitía `r`. Ahora ``{"type": "pwl", "points": ..., "r": t_r}``
(con `t_r` uno de los instantes y anterior al último) repite `[t_r, t_n]` desde
`t_n` con periodo `t_n − t_r`, como SPICE. En un tramo con final se parte en las
repeticiones; en uno sin final va por el mapa de un periodo (`transitorio_periodico`).

Oráculos independientes: la **EDO** del RC integrada por `mpmath.odefun`
trozo a trozo con la fuente **escrita a mano** (no con `pwl_tiempo_base`), y
el evaluador de ondas en instantes elegidos a mano.

No cubre: el `td=` del PWL (va en `test_circuits_pwl_retardo.py`), el
lector SPICE (guarda las formas como texto y no las simula), la UI.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import transitorio as T
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.math.trig import make_context
from academic_core.domain.circuits.mna.errors import InvalidCircuitError
from academic_core.domain.circuits.mna.transient import _validate_wave, _wave_value
from academic_core.domain.circuits.units import parse_quantity as q

mp = pytest.importorskip("mpmath")
D, F = Decimal, Fraction


def comp(ref, tipo, valor, pines, par=None):
    return Component(ref, tipo, q(valor), pines, par or {})


def rc(onda):
    k = Circuit("rc")
    k.add(comp("V1", "V", "0 V", {"+": "a", "-": "0"}, {"wave": onda}))
    k.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "b"}))
    k.add(comp("C1", "C", "1 uF", {"1": "b", "2": "0"}))
    return k


TRIANGULO = {"type": "pwl", "points": ((D(0), q("0 V")), (D("0.001"), q("5 V")),
                                        (D("0.002"), q("0 V"))), "r": D(0)}
# repite [1, 3] ms: salta de 1 V a 2 V en cada vuelta
SIERRA = {"type": "pwl", "points": ((D(0), q("0 V")), (D("0.001"), q("2 V")),
                                     (D("0.002"), q("-1 V")), (D("0.003"), q("1 V"))),
          "r": D("0.001")}


def tri(t):
    u = t % mp.mpf("0.002")
    return 5000 * u if u < mp.mpf("0.001") else 5 - 5000 * (u - mp.mpf("0.001"))


def sierra(t):
    if t < mp.mpf("0.003"):
        u = t
    else:
        u = mp.mpf("0.001") + (t - mp.mpf("0.003")) % mp.mpf("0.002")
    if u < mp.mpf("0.001"):
        return 2000 * u
    if u < mp.mpf("0.002"):
        return 2 - 3000 * (u - mp.mpf("0.001"))
    return -1 + 2000 * (u - mp.mpf("0.002"))


def _edo(vs, bordes, muestras):
    """`v_C` por odefun trozo a trozo (la fuente es suave dentro de cada trozo)."""
    out, y = {}, [mp.mpf(0)]
    for a, b in zip(bordes, bordes[1:]):
        sol = mp.odefun(lambda t, x: [(vs(t) - x[0]) / mp.mpf("0.001")], a, y)
        for m in muestras:
            if a < m <= b:
                out[m] = sol(m)[0]
        y = sol(b)
    return out


def test_evaluador_con_r_a_mano():
    ctx = make_context()
    spec = _validate_wave(comp("V1", "V", "0 V", {"+": "a", "-": "0"}, {"wave": SIERRA}))
    # 3,5 ms → 1,5 ms (0,5 V); 4,5 → 2,5 (0 V); 5 → fin de vuelta (1 V); 5,2 → 1,2 (1,4 V)
    casos = {"0.0005": 1, "0.003": 1, "0.0035": D("0.5"), "0.0045": 0, "0.005": 1,
             "0.0052": D("1.4"), "0.0105": 0}
    for t, v in casos.items():
        assert _wave_value(spec, D(0), D(t), ctx) == D(v), t


def test_r_mal_puesto_se_rehusa():
    for r in (D("0.0015"), D("0.003"), D("0.009")):
        with pytest.raises(InvalidCircuitError, match="pwl r"):
            _validate_wave(comp("V1", "V", "0 V", {"+": "a", "-": "0"},
                                {"wave": {**SIERRA, "r": r}}))


@pytest.mark.parametrize("onda,vs", [(TRIANGULO, tri), (SIERRA, sierra)])
@pytest.mark.parametrize("final", [D("0.0115"), None])
def test_rc_con_pwl_que_se_repite_contra_la_edo(onda, vs, final):
    # (2026-11-09) workdps: antes `mp.mp.dps = 25` sin restaurar dejaba 25 cifras a
    # las pruebas siguientes (falló así `test_circuits_twin_t_notch_mpmath.py`)
    with mp.workdps(25):
        s = T.solve_transitorio([T.Tramo(rc(onda), F(0), None if final is None else F(final))],
                                "C1", T.EstadoInicial("valor", F(0)), Traza())
        bordes = [mp.mpf(k) / 1000 for k in range(0, 13)]
        muestras = [mp.mpf(x) for x in ("0.0004", "0.0031", "0.0068", "0.0099", "0.0113")]
        ref = _edo(vs, bordes, muestras)
        for m in muestras:
            v = mp.mpf(str(s.evalua(D(str(m)))))
            assert abs(v - ref[m]) < mp.mpf("1e-15") * max(1, abs(ref[m])), (float(m), v, ref[m])
