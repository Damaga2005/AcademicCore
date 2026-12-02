# SPDX-License-Identifier: MIT
"""CI-6 §8.1/§8.2/§8.5: los cortes de punto de control del transitorio no
cambian el resultado (2026-12-02).

Defecto hallado al contrastar el régimen permanente en conducción discontinua
con la fuerza bruta: `sim_transitorio.integra` parte el intervalo en
`checkpoints` trozos para poder cortar y reanudar, y cada trozo **reiniciaba**
el integrador del motor exacto (BDF2 con un paso de Euler hacia atrás, TR con
i_C/v_L recalculadas). El resultado dependía de dónde caían los cortes: un
periodo integrado solo no daba lo mismo que ese periodo dentro de una corrida
larga, y el disparo y la fuerza bruta llegaban a estados distintos (1,5·10⁻⁴
relativo en el buck en discontinua con BDF2).

Arreglo: `TransientConfig.continuation` (motor) lleva la historia del
integrador de un trozo al siguiente en los cortes de control, y con paso fijo
los cortes caen en la rejilla de h. En los quiebros de las fuentes se sigue
reiniciando (como SPICE en sus breakpoints).

Oráculo: la misma integración sin cortes de control (`checkpoints=1`). Con
paso fijo tiene que ser **idéntica** (igualdad de Decimal, no tolerancia).
Con paso adaptativo un corte obliga a acabar un paso en él, así que solo se
exige cercanía (se declara y se mide).
"""

from __future__ import annotations

import sys
from decimal import Decimal as D
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import sim_transitorio as ST
from academic_core.domain.circuits.mna import transient as MT
from academic_core.domain.circuits.mna.errors import InvalidCircuitError
from academic_core.domain.circuits.units import parse_quantity as q

sys.path.insert(0, str(Path(__file__).parent))
from test_circuits_ci6_estacionario import T, buck_diodo  # noqa: E402


def rlc() -> Circuit:
    c = Circuit("rlc")
    c.add(Component("V1", "V", q("0 V"), {"+": "i", "-": "0"},
                    {"wave": {"type": "sine", "vo": q("1 V"), "va": q("1 V"),
                              "freq": D(20000), "td": D(0)}}, {}))
    c.add(Component("R1", "R", q("50 ohm"), {"1": "i", "2": "a"}))
    c.add(Component("L1", "L", q("1 mH"), {"1": "a", "2": "out"}))
    c.add(Component("C1", "C", q("100 nF"), {"1": "out", "2": "0"}))
    return c


def _igual(r1, r2):
    assert r1["tiempos"] == r2["tiempos"]
    for net in r1["nudos"]:
        assert r1["nudos"][net] == r2["nudos"][net], net
    for ref in r1["corrientes"]:
        assert r1["corrientes"][ref] == r2["corrientes"][ref], ref


@pytest.mark.parametrize("metodo", ["BE", "TR", "BDF2"])
def test_paso_fijo_lineal_identico_con_y_sin_cortes(metodo):
    c = rlc()
    base = ST.integra(c, tstop=D("1e-4"), h=D("1e-6"), metodo=metodo, checkpoints=1)
    for n in (7, 10):
        r = ST.integra(c, tstop=D("1e-4"), h=D("1e-6"), metodo=metodo, checkpoints=n)
        assert len(r["limites"]) > len(base["limites"])
        _igual(base, r)


@pytest.mark.parametrize("metodo", ["BE", "BDF2"])
def test_paso_fijo_no_lineal_identico_con_y_sin_cortes(metodo):
    c = buck_diodo("10 uH")
    base = ST.integra(c, tstop=T * 2, h=T / 100, metodo=metodo, checkpoints=1)
    r = ST.integra(c, tstop=T * 2, h=T / 100, metodo=metodo, checkpoints=10)
    assert len(r["limites"]) > len(base["limites"])
    _igual(base, r)


def test_un_periodo_solo_igual_que_dentro_de_una_corrida_larga():
    """La consecuencia que destapó el defecto: Φ (un periodo desde un estado)
    es la misma aplicación que un periodo dentro de la corrida larga."""
    c = buck_diodo("10 uH")
    h = T / 100
    largo = ST.integra(c, tstop=T * 3, h=h, metodo="BDF2")
    i = largo["tiempos"].index(T * 2)
    x2 = {"C1": largo["nudos"]["out"][i], "L1": largo["corrientes"]["L1"][i]}
    solo = ST.integra(c, tstop=T, h=h, metodo="BDF2", ic={k: str(v) for k, v in x2.items()})
    fin = ST._estado_de(c, solo, ["C1", "L1"])
    # el periodo 3 de la larga empieza en un quiebro (el interruptor en t = 2T):
    # ahí las dos reinician igual, así que el final tiene que coincidir (a las 28
    # cifras del contexto con que `_estado_de` resta las tensiones de la C)
    assert abs(fin[0] - largo["nudos"]["out"][-1]) <= D("1e-25")
    assert abs(fin[1] - largo["corrientes"]["L1"][-1]) <= D("1e-30")


def test_adaptativo_con_cortes_cerca_de_sin_cortes():
    c = rlc()
    kw = dict(tstop=D("5e-5"), h=D("2e-6"), metodo="BDF2", adaptativo=True,
              reltol=D("1e-4"), abstol=D("1e-8"))
    base = ST.integra(c, checkpoints=1, **kw)
    r = ST.integra(c, checkpoints=10, **kw)
    # mismo instante final; los valores, dentro de la tolerancia pedida
    assert r["tiempos"][-1] == base["tiempos"][-1]
    assert abs(r["nudos"]["out"][-1] - base["nudos"]["out"][-1]) < D("1e-3")


def test_la_continuacion_de_otro_metodo_se_rehusa():
    c = rlc()
    res = MT.solve_transient(c, ST._config("BE", D("1e-5"), D("1e-6"), False, D("1e-3"),
                                           D("1e-12"), D(0)))
    assert res.continuation is not None and res.continuation.method == "BE"
    with pytest.raises(InvalidCircuitError, match="cannot continue"):
        ST._config("TR", D("1e-5"), D("1e-6"), False, D("1e-3"), D("1e-12"), D(0),
                   res.continuation)


def test_la_continuacion_de_otro_circuito_falla_cerrado():
    c = rlc()
    res = MT.solve_transient(c, ST._config("BE", D("1e-5"), D("1e-6"), False, D("1e-3"),
                                           D("1e-12"), D(0)))
    otro = Circuit("rc")
    otro.add(Component("V1", "V", q("1 V"), {"+": "i", "-": "0"}))
    otro.add(Component("R1", "R", q("1 kohm"), {"1": "i", "2": "out"}))
    otro.add(Component("C1", "C", q("1 nF"), {"1": "out", "2": "0"}))
    r2 = MT.solve_transient(otro, ST._config("BE", D("1e-5"), D("1e-6"), False, D("1e-3"),
                                             D("1e-12"), D(0), res.continuation))
    assert r2.status == MT.TransientStatus.INVALID
    assert "does not match" in r2.diagnostics[-1]


def test_sin_continuacion_el_motor_no_cambia():
    """`continuation=None` (por defecto) deja el motor como estaba: la misma
    integración de un trozo con la configuración de siempre."""
    c = rlc()
    a = MT.solve_transient(c, MT.TransientConfig("TR", D("1e-5"), D("1e-6"), D("1e-6"),
                                                 D("1e-6"), D("1e-9"), D("1e-12"), False))
    b = MT.solve_transient(c, MT.TransientConfig("TR", D("1e-5"), D("1e-6"), D("1e-6"),
                                                 D("1e-6"), D("1e-9"), D("1e-12"), False,
                                                 continuation=None))
    assert a.times == b.times and a.node_trajectories == b.node_trajectories
    assert "continues" not in " ".join(a.diagnostics)
