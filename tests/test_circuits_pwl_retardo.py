# SPDX-License-Identifier: MIT
"""CI-2, límite L6 (2026-11-09): el `td=` (retardo) del PWL de ngspice.

Antes el PWL no admitía `td`. Ahora ``{"type": "pwl", "points": ..., "td": d}``
retrasa toda la onda `d` segundos (antes del primer punto retardado vale el
primer valor) y, con `r`, la repetición también se retrasa. Se aplica al validar
(los puntos y `r` se desplazan, exacto en Decimal) y no queda en la spec.

Oráculos: el evaluador en instantes elegidos a mano; una relación metamórfica
(retardar = desplazar los puntos a mano); la **EDO** del RC por `mpmath.odefun`
con la fuente escrita a mano.

No cubre: el lector SPICE (guarda las formas como texto y no las simula), la UI.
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


def comp(onda):
    return Component("V1", "V", q("0 V"), {"+": "a", "-": "0"}, {"wave": onda})


def rc(onda):
    k = Circuit("rc")
    k.add(comp(onda))
    k.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "b"}))
    k.add(Component("C1", "C", q("1 uF"), {"1": "b", "2": "0"}))
    return k


PUNTOS = ((D(0), q("1 V")), (D("0.001"), q("3 V")), (D("0.002"), q("-1 V")))


def test_evaluador_con_td_a_mano():
    ctx = make_context()
    s = _validate_wave(comp({"type": "pwl", "points": PUNTOS, "td": D("0.0005")}))
    assert "td" not in s
    casos = {"0": 1, "0.0004": 1, "0.0005": 1, "0.001": 2, "0.0015": 3,
             "0.002": 1, "0.0025": -1, "0.01": -1}
    for t, v in casos.items():
        assert _wave_value(s, D(0), D(t), ctx) == D(v), t
    # con r = 0: repite [0,5; 2,5] ms desde 2,5 ms
    s = _validate_wave(comp({"type": "pwl", "points": PUNTOS, "r": D(0), "td": D("0.0005")}))
    for t, v in {"0.003": 2, "0.0045": -1, "0.005": 2, "0.0065": -1}.items():
        assert _wave_value(s, D(0), D(t), ctx) == D(v), t


@pytest.mark.parametrize("r", [None, D(0), D("0.001")])
@pytest.mark.parametrize("td", [D(0), D("0.0003"), D("0.00125")])
def test_retardar_es_desplazar_los_puntos(r, td):
    ctx = make_context()
    base = {"type": "pwl", "points": PUNTOS}
    if r is not None:
        base["r"] = r
    con = _validate_wave(comp({**base, "td": td}))
    movido = {"type": "pwl", "points": tuple((t + td, v) for t, v in PUNTOS)}
    if r is not None:
        movido["r"] = r + td
    sin = _validate_wave(comp(movido))
    for k in range(0, 120):
        t = D(k) / 10000
        assert _wave_value(con, D(0), t, ctx) == _wave_value(sin, D(0), t, ctx), (r, td, t)


@pytest.mark.parametrize("td", [D("-0.001"), 0.001, D("Infinity")])
def test_td_mal_puesto_se_rehusa(td):
    with pytest.raises(InvalidCircuitError, match="td"):
        _validate_wave(comp({"type": "pwl", "points": PUNTOS, "td": td}))


def fuente(t):
    """La onda con td = 0,5 ms y r = 1 ms, escrita a mano (sin `pwl_tiempo_base`)."""
    if t < mp.mpf("0.0005"):
        return mp.mpf(1)
    u = t - mp.mpf("0.0005")
    if u >= mp.mpf("0.002"):
        u = mp.mpf("0.001") + (u - mp.mpf("0.002")) % mp.mpf("0.001")
    if u < mp.mpf("0.001"):
        return 1 + 2000 * u
    return 3 - 4000 * (u - mp.mpf("0.001"))


@pytest.mark.parametrize("final", [D("0.006"), None])
def test_rc_con_pwl_retardado_contra_la_edo(final):
    onda = {"type": "pwl", "points": PUNTOS, "r": D("0.001"), "td": D("0.0005")}
    with mp.workdps(25):
        s = T.solve_transitorio([T.Tramo(rc(onda), F(0), None if final is None else F(final))],
                                "C1", T.EstadoInicial("valor", F(0)), Traza())
        bordes = [mp.mpf(k) / 2000 for k in range(0, 13)]       # cada 0,5 ms
        muestras = [mp.mpf(x) for x in ("0.0003", "0.0011", "0.0026", "0.0042", "0.0059")]
        out, y = {}, [mp.mpf(0)]
        for a, b in zip(bordes, bordes[1:]):
            sol = mp.odefun(lambda t, x: [(fuente(t) - x[0]) / mp.mpf("0.001")], a, y)
            for m in muestras:
                if a < m <= b:
                    out[m] = sol(m)[0]
            y = sol(b)
        for m in muestras:
            v = mp.mpf(str(s.evalua(D(str(m)))))
            assert abs(v - out[m]) < mp.mpf("1e-15") * max(1, abs(out[m])), (float(m), v, out[m])
