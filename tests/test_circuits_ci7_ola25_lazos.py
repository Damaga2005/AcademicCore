# SPDX-License-Identifier: MIT
"""CI-7 ola 25 (§8.9.1): suma vectorial en cualquier lazo (base de lazos fundamentales).

Oráculos que no son el código probado:

* topología (sin motor, componentes sintéticos): número de lazos =
  ``ramas − redes + componentes conexas`` (número ciclomático); cada lazo es un
  **camino cerrado** que se comprueba siguiendo pines; cada cuerda está en un
  solo lazo (independencia);
* fasores: análisis de **mallas** del circuito de dos mallas con `mpmath` a 60
  cifras (las caídas acumuladas y el cierre);
* KVL: el residuo de cada lazo, en redes RLC aleatorias resueltas por el motor.
"""

from __future__ import annotations

import os
import random
from decimal import Decimal
from types import SimpleNamespace as NS

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import mpmath
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.fasorial import (
    diagrama_fasorial,
    lazos_fundamentales,
    texto_diagrama,
)
from academic_core.domain.circuits.units import parse_quantity as q

D = Decimal


@pytest.fixture(autouse=True)
def _precision_mpmath():
    with mpmath.workdps(60):
        yield


def _cierra(comps, lazo):
    """Sigue los pines: el lazo debe ser un camino cerrado."""
    por_ref = {c.ref: c for c in comps}
    red = inicio = None
    for ref, signo in lazo:
        (_pa, a), (_pb, b) = list(por_ref[ref].pins.items())
        desde, hasta = (a, b) if signo > 0 else (b, a)
        if red is None:
            inicio = desde
        elif red != desde:
            return False
        red = hasta
    return red == inicio


def _conexas(comps):
    padre = {}

    def raiz(x):
        while padre.setdefault(x, x) != x:
            x = padre[x]
        return x
    for c in comps:
        a, b = list(c.pins.values())
        padre[raiz(a)] = raiz(b)
    redes = {r for c in comps for r in c.pins.values()}
    return len(redes), len({raiz(r) for r in redes})


def _grafo(semilla, redes=6, ramas=11):
    azar = random.Random(semilla)
    comps = []
    for i in range(ramas):
        a = azar.randrange(redes)
        b = azar.randrange(redes)
        while b == a:
            b = azar.randrange(redes)
        tipo = "V" if i == 0 else azar.choice("RLC")
        pins = {"+": f"n{a}", "-": f"n{b}"} if tipo == "V" else {"1": f"n{a}", "2": f"n{b}"}
        comps.append(NS(ref=f"{tipo}{i}", type=tipo, pins=pins))
    return comps


@pytest.mark.parametrize("semilla", range(12))
def test_base_de_lazos_en_grafos_aleatorios(semilla):
    comps = _grafo(semilla)
    lazos, ignorados = lazos_fundamentales(NS(components=comps))
    n_redes, n_conexas = _conexas(comps)
    assert len(lazos) == len(comps) - n_redes + n_conexas
    assert ignorados == ()
    for lazo in lazos:
        assert _cierra(comps, lazo), lazo
        refs = [r for r, _s in lazo]
        assert len(refs) == len(set(refs))                 # sin repetir rama
        if "V0" in refs:                                   # la fuente, última y de − a +
            assert refs[-1] == "V0" and lazo[-1][1] == -1
    # independencia: cada lazo tiene una rama (su cuerda) que no está en ningún otro
    conjuntos = [{r for r, _s in lz} for lz in lazos]
    for i, s in enumerate(conjuntos):
        otros = set().union(*(c for j, c in enumerate(conjuntos) if j != i))
        assert s - otros, i


def test_ramas_en_paralelo_y_elementos_de_mas_terminales():
    comps = [NS(ref="R1", type="R", pins={"1": "a", "2": "b"}),
             NS(ref="R2", type="R", pins={"1": "b", "2": "a"}),
             NS(ref="Q1", type="Q", pins={"c": "a", "b": "b", "e": "0"})]
    lazos, ignorados = lazos_fundamentales(NS(components=comps))
    assert ignorados == ("Q1",) and len(lazos) == 1
    assert _cierra(comps, lazos[0]) and {r for r, _s in lazos[0]} == {"R1", "R2"}


def test_un_arbol_no_tiene_lazos():
    comps = [NS(ref="R1", type="R", pins={"1": "a", "2": "b"}),
             NS(ref="R2", type="R", pins={"1": "b", "2": "c"})]
    assert lazos_fundamentales(NS(components=comps)) == ((), ())


def _dos_mallas():
    c = Circuit("dos")
    c.add(Component("V1", "V", q("3 V"), {"+": "a", "-": "0"}, {}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "m"}, {}))
    c.add(Component("C1", "C", q("100 nF"), {"1": "m", "2": "0"}, {}))
    c.add(Component("L1", "L", q("50 mH"), {"1": "m", "2": "b"}, {}))
    c.add(Component("V2", "V", q("1 V"), {"+": "b", "-": "0"}, {}))
    return c


def test_dos_mallas_contra_el_analisis_de_mallas():
    d = diagrama_fasorial(_dos_mallas(), "2 kHz")
    w = 2 * mpmath.pi * 2000
    zr, zc, zl = mpmath.mpf(1000), 1 / (1j * w * mpmath.mpf("1e-7")), 1j * w * mpmath.mpf("0.05")
    # mallas (horario): i1 por V1-R1-C1, i2 por C1-L1-V2
    m = mpmath.matrix([[zr + zc, -zc], [-zc, zc + zl]])
    i1, i2 = mpmath.lu_solve(m, mpmath.matrix([3, -1]))
    v = {"R1": zr * i1, "C1": zc * (i1 - i2), "L1": zl * i2, "V1": mpmath.mpc(3), "V2": mpmath.mpc(1)}
    assert len(d.lazos) == 2
    for lz in d.lazos:
        assert lz.residuo < D("1e-35")
        acum = mpmath.mpc(0)
        for (ref, signo), (ref2, re, im) in zip(lz.elementos, lz.pasos):
            assert ref == ref2
            acum += int(signo) * v[ref]
            assert abs(mpmath.mpc(str(re), str(im)) - acum) < mpmath.mpf("1e-35"), (lz.nombre, ref)
        ult, s = lz.elementos[-1]
        assert ult in ("V1", "V2") and s == -1
        assert abs(mpmath.mpc(str(lz.cierre[0]), str(lz.cierre[1])) - v[ult]) < mpmath.mpf("1e-35")
    assert any("lazos fundamentales" in a for a in d.avisos)


def test_un_solo_lazo_coincide_con_la_cadena_de_la_ola_23():
    c = Circuit("rlc")
    c.add(Component("V1", "V", q("2 V"), {"+": "a", "-": "0"}, {}))
    c.add(Component("R1", "R", q("100 ohm"), {"1": "a", "2": "b"}, {}))
    c.add(Component("L1", "L", q("10 mH"), {"1": "b", "2": "c"}, {}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "0", "2": "c"}, {}))     # al revés
    d = diagrama_fasorial(c, "1 kHz")
    assert len(d.lazos) == 1
    lz = d.lazos[0]
    assert lz.pasos == d.cadena and lz.elementos[-1] == ("V1", -1)
    assert lz.cierre == d.fuente_lazo
    assert abs(d.cadena[-1][1] - lz.cierre[0]) < D("1e-35")


@pytest.mark.parametrize("semilla", range(6))
def test_kvl_en_redes_rlc_aleatorias(semilla):
    azar = random.Random(100 + semilla)
    c = Circuit("red")
    c.add(Component("V1", "V", q("1 V"), {"+": "n1", "-": "0"}, {}))
    redes = ["0", "n1", "n2", "n3", "n4"]
    # un camino que conecta todo y ramas extra
    pares = [("n1", "n2"), ("n2", "n3"), ("n3", "n4"), ("n4", "0")]
    for _ in range(4):
        a, b = azar.sample(redes, 2)
        pares.append((a, b))
    valores = {"R": ("100 ohm", "1 kohm", "4.7 kohm"), "L": ("1 mH", "10 mH"),
               "C": ("100 nF", "1 uF")}
    for i, (a, b) in enumerate(pares):
        t = "R" if i < 4 else azar.choice("RLC")
        c.add(Component(f"{t}{i}", t, q(azar.choice(valores[t])), {"1": a, "2": b}, {}))
    d = diagrama_fasorial(c, "3 kHz")
    if not d.fasores:
        pytest.skip(f"el motor no resolvió esta red: {d.avisos}")
    assert len(d.lazos) == len(c.components) - len({r for x in c.components
                                                    for r in x.pins.values()}) + 1
    for lz in d.lazos:
        assert lz.residuo < D("1e-30"), lz.nombre
    assert "lazo" in texto_diagrama(d)


def test_transformador_por_devanados_y_operacional_fuera():
    # antes (ola 23) el transformador quedaba fuera de fasores y potencias:
    # Tellegen no sumaba 0 en un circuito con él
    c = Circuit("trafo")
    c.add(Component("V1", "V", q("1 V"), {"+": "a", "-": "0"}, {}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "0"}, {}))
    c.add(Component("E1", "E", q("2"), {"+": "b", "-": "0"}, {"cp": "a", "cn": "0"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "b", "2": "0"}, {}))
    c.add(Component("T1", "T", q("2"), {"1": "a", "2": "0", "3": "s", "4": "0"}))
    c.add(Component("R3", "R", q("100 ohm"), {"1": "s", "2": "0"}, {}))
    c.add(Component("O1", "O", None, {"+": "s", "-": "y", "o": "y"}, {}))
    c.add(Component("R4", "R", q("1 kohm"), {"1": "y", "2": "0"}, {}))
    d = diagrama_fasorial(c, "1 kHz")
    assert d.fasores, d.avisos
    assert abs(d.tellegen[0]) < D("1e-35") and abs(d.tellegen[1]) < D("1e-35")
    pot = {r: p for r, p, _q in d.potencias}
    assert abs(pot["T1:1"] + pot["T1:2"]) < D("1e-35")          # el ideal no consume
    assert pot["T1:2"] < 0                                      # entrega a R3
    assert any("O1" in a and "dos terminales" in a for a in d.avisos)
    nombres = {tuple(r for r, _s in lz.elementos) for lz in d.lazos}
    assert ("T1:1", "V1") in nombres and ("R3", "T1:2") in nombres and ("R2", "E1") in nombres
    assert all(lz.residuo < D("1e-35") for lz in d.lazos)


def test_un_lazo_sin_tension_del_motor_se_dice():
    from types import SimpleNamespace
    from unittest import mock
    import academic_core.domain.circuits.ac.solver as solver
    real = solver.solve_ac

    def sin_r2(circ, f):
        s = real(circ, f)
        return SimpleNamespace(status=s.status, diagnostics=s.diagnostics,
                               branch_voltages=tuple(b for b in s.branch_voltages
                                                     if b.ref != "C1"),
                               branch_currents=s.branch_currents)
    with mock.patch.object(solver, "solve_ac", sin_r2):
        d = diagrama_fasorial(_dos_mallas(), "2 kHz")
    # en esta base solo el lazo 1 pasa por C1: ese no se dibuja y se dice
    assert [lz.nombre.split(":")[0] for lz in d.lazos] == ["lazo 2"]
    assert sum("lazo 1 sin dibujar" in a and "C1" in a for a in d.avisos) == 1


# ---------------------------------------------------------------------------
# vista
# ---------------------------------------------------------------------------

def test_la_vista_elige_el_lazo(qtbot):
    from academic_core.ui.fasorial import FasorialPlot
    v = FasorialPlot()
    qtbot.addWidget(v)
    d = diagrama_fasorial(_dos_mallas(), "2 kHz")
    v.fijar(d)
    assert v.lazo.count() == 2 and v.lazo.isEnabled()
    for i in range(2):
        v.lazo.setCurrentIndex(i)
        lz = d.lazos[i]
        curvas = {c.nombre: c for c in v.grafica.curvas}
        assert curvas["suma de caídas"].puntos[1:] == tuple((re, im) for _r, re, im in lz.pasos)
        assert curvas["cierre"].puntos[1] == lz.cierre
        assert lz.nombre in v.etiqueta.text() and "residuo KVL" in v.etiqueta.text()
    sin = diagrama_fasorial(Circuit("vacío"), "1 kHz")
    v.fijar(sin)
    assert v.lazo.count() == 0 and not v.lazo.isEnabled()
    assert "suma de caídas" not in [c.nombre for c in v.grafica.curvas]


def _perturbado(dv_im):
    """Diagrama del circuito de dos mallas con la tensión de C1 desplazada
    ``j·dv_im`` (KVL rota a propósito)."""
    from types import SimpleNamespace
    from unittest import mock
    import academic_core.domain.circuits.ac.solver as solver
    real = solver.solve_ac

    def roto(circ, f):
        s = real(circ, f)
        bv = tuple(SimpleNamespace(ref=b.ref, voltage=SimpleNamespace(
            re=b.voltage.re, im=b.voltage.im + (dv_im if b.ref == "C1" else type(b.voltage.im)(0))))
            for b in s.branch_voltages)
        return SimpleNamespace(status=s.status, diagnostics=s.diagnostics,
                               branch_voltages=bv, branch_currents=s.branch_currents)
    with mock.patch.object(solver, "solve_ac", roto):
        return diagrama_fasorial(_dos_mallas(), "2 kHz")


def test_el_residuo_detecta_kvl_rota_tambien_en_la_parte_imaginaria():
    d = _perturbado(D("0.001"))
    por_nombre = {lz.nombre.split(":")[0]: lz for lz in d.lazos}
    assert abs(por_nombre["lazo 1"].residuo - D("0.001")) < D("1e-35")   # pasa por C1
    assert por_nombre["lazo 2"].residuo < D("1e-35")                     # no pasa


def test_la_vista_dibuja_el_cierre_aparte_de_la_cadena(qtbot):
    from academic_core.ui.fasorial import FasorialPlot
    v = FasorialPlot()
    qtbot.addWidget(v)
    d = _perturbado(D("0.1"))
    v.fijar(d)
    lz = d.lazos[0]
    curvas = {c.nombre: c for c in v.grafica.curvas}
    assert curvas["cierre"].puntos[1] == lz.cierre
    assert curvas["cierre"].puntos[1] != curvas["suma de caídas"].puntos[-1]
    assert "residuo KVL 0.1 V" in v.etiqueta.text()
