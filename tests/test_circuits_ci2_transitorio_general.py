# SPDX-License-Identifier: MIT
"""CI-2, límites L5/L6/L10: senoidal y diodos con N almacenadores.

`transitorio_general` resuelve un tramo lineal con N almacenadores por
superposición (régimen senoidal por fasores + Laplace con el estado de todos) y,
con diodos, por segmentos entre cambios de estado localizados por bisección.

Oráculos independientes del motor (mpmath, 30 cifras):

* la **EDO integrada** por `mpmath.odefun` (Taylor) con las ecuaciones de estado
  escritas a mano;
* los **instantes de cambio** del rectificador y del enclavamiento resueltos con
  `mpmath.findroot` sobre las condiciones del diodo escritas a mano.

No cubre (aquí): Zener y ondas `step`/`pulse` (están en
`test_circuits_ci2_transitorio_ondas.py`), cambios de estado que entran y salen
entre dos muestras del barrido (se declaran), la UI.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import transitorio as T
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
from academic_core.domain.circuits.circuits.transitorio_senoidal import (
    solve_transitorio_senoidal,
)
from academic_core.domain.circuits.mna.errors import UnsupportedElementError
from academic_core.domain.circuits.units import parse_quantity as q

F = Fraction
mp = pytest.importorskip("mpmath")


def comp(ref, tipo, valor, pines, par=None):
    return Component(ref, tipo, q(valor) if valor else None, pines, par or {})


def seno(va, f, vo=0):
    return {"wave": {"type": "sine", "vo": q(f"{vo} V"), "va": q(f"{va} V"),
                     "freq": Decimal(f), "td": Decimal(0)}}


def valores(**kw):
    return T.EstadoInicial("valores", valores={k: F(v) for k, v in kw.items()})


def cerca(x, y, rel="1e-12"):
    return abs(mp.mpf(str(x)) - y) <= mp.mpf(rel) * max(1, abs(y))


@pytest.fixture(autouse=True)
def _dps():
    mp.mp.dps = 30


# --------------------------------------------------------------------------- #
# Senoidal con N almacenadores
# --------------------------------------------------------------------------- #

def test_rlc_serie_senoidal_contra_la_edo():
    c = Circuit("rlc")
    c.add(comp("V1", "V", "0 V", {"+": "a", "-": "0"}, seno(10, 1000)))
    c.add(comp("R1", "R", "100 ohm", {"1": "a", "2": "b"}))
    c.add(comp("L1", "L", "10 mH", {"1": "b", "2": "c"}))
    c.add(comp("C1", "C", "1 uF", {"1": "c", "2": "0"}))
    tr = Traza()
    sc = solve_transitorio_senoidal(c, "C1", valores(C1=1, L1=0), tr)
    sl = solve_transitorio_senoidal(c, "L1", valores(C1=1, L1=0))
    assert sc.almacenadores == 2 and not sc.exacto
    assert any("contra transitorio numérico" in p.regla for p in tr.pasos)
    R, L, C, w = 100, mp.mpf("0.01"), mp.mpf("1e-6"), 2 * mp.pi * 1000
    edo = mp.odefun(lambda t, y: [y[1] / C, (10 * mp.sin(w * t) - R * y[1] - y[0]) / L],
                    0, [1, 0])
    for t in ("0.0001", "0.0007", "0.003"):
        y = edo(mp.mpf(t))
        assert cerca(sc.evalua(F(t)), y[0]), t
        assert cerca(sl.evalua(F(t)), y[1]), t


def test_escalera_rc_con_dos_frecuencias_y_offset():
    """Antes: dos almacenadores y dos frecuencias se rehusaban."""
    c = Circuit("dos-f")
    c.add(comp("V1", "V", "0 V", {"+": "a", "-": "m"}, seno(5, 200, vo=2)))
    c.add(comp("V2", "V", "0 V", {"+": "m", "-": "0"}, seno(3, 1500)))
    c.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "b"}))
    c.add(comp("C1", "C", "1 uF", {"1": "b", "2": "0"}))
    c.add(comp("R2", "R", "2 kohm", {"1": "b", "2": "d"}))
    c.add(comp("C2", "C", "470 nF", {"1": "d", "2": "0"}))
    s = solve_transitorio_senoidal(c, "C2", valores(C1="0.5", C2=-1))
    r1, r2, c1, c2 = 1000, 2000, mp.mpf("1e-6"), mp.mpf("470e-9")

    def vs(t):
        return 2 + 5 * mp.sin(2 * mp.pi * 200 * t) + 3 * mp.sin(2 * mp.pi * 1500 * t)

    edo = mp.odefun(lambda t, y: [((vs(t) - y[0]) / r1 - (y[0] - y[1]) / r2) / c1,
                                  ((y[0] - y[1]) / r2) / c2], 0, [mp.mpf("0.5"), -1])
    for t in ("0.0004", "0.002", "0.009"):
        assert cerca(s.evalua(F(t)), edo(mp.mpf(t))[1]), t


def test_primer_orden_a_una_frecuencia_sigue_por_tres_constantes():
    c = Circuit("rc")
    c.add(comp("V1", "V", "0 V", {"+": "a", "-": "0"}, seno(5, 100)))
    c.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "b"}))
    c.add(comp("C1", "C", "1 uF", {"1": "b", "2": "0"}))
    s = solve_transitorio_senoidal(c, "C1", T.EstadoInicial("valor", F(0)))
    assert s.tau == F(1, 1000)          # el camino de siempre (SolucionSenoidal)


def test_resonancia_y_condiciones_que_faltan_se_rehusan():
    lc = Circuit("lc")
    lc.add(comp("V1", "V", "0 V", {"+": "a", "-": "0"}, seno(1, 1000)))
    lc.add(comp("L1", "L", "1 mH", {"1": "a", "2": "b"}))
    lc.add(comp("C1", "C", "1 uF", {"1": "b", "2": "c"}))
    # f0 = 1/(2π√(LC)) ≈ 5033 Hz; a 1 kHz no hay resonancia, falta la de C1
    with pytest.raises(EntradaInvalida, match="faltan condiciones"):
        solve_transitorio_senoidal(lc, "C1", valores(L1=0))
    with pytest.raises(EntradaInvalida, match="sola no basta"):
        solve_transitorio_senoidal(lc, "C1", T.EstadoInicial("valor", F(0)))


# --------------------------------------------------------------------------- #
# Diodos: rectificador (antes la senoide se ignoraba en silencio)
# --------------------------------------------------------------------------- #

def test_rectificador_media_onda_con_filtro_contra_findroot():
    va, vg, r, c, f = 10, mp.mpf("0.7"), 1000, mp.mpf("100e-6"), 50
    w = 2 * mp.pi * f
    circ = Circuit("rect")
    circ.add(comp("V1", "V", "0 V", {"+": "a", "-": "0"}, seno(va, f)))
    circ.add(Component("D1", "D", None, {"A": "a", "K": "b"}))
    circ.add(comp("C1", "C", "100 uF", {"1": "b", "2": "0"}))
    circ.add(comp("R1", "R", "1 kohm", {"1": "b", "2": "0"}))
    s = T.solve_con_diodos([T.Tramo(circ, F(0), F(1, 25))], "C1",
                           {"D1": ModeloDiodo("D1", "VGAMMA", F(7, 10))},
                           T.EstadoInicial("valor", F(0)), Traza())
    estados = [r_.estados["D1"] for r_ in s.tramos]
    assert estados[:4] == ["OFF", "ON", "OFF", "ON"]
    # a mano: conduce cuando va·sin(ωt) = Vγ; corta cuando
    # i = C·va·ω·cos(ωt) + (va·sin(ωt) − Vγ)/R = 0; vuelve cuando
    # va·sin(ωt) − Vγ = v_off·e^{−(t − t_off)/(RC)}
    t_on = mp.asin(vg / va) / w
    t_off = mp.findroot(lambda t: c * va * w * mp.cos(w * t) + (va * mp.sin(w * t) - vg) / r,
                        (mp.mpf("0.005"), mp.mpf("0.006")), solver="anderson")
    v_off = va * mp.sin(w * t_off) - vg
    t_on2 = mp.findroot(lambda t: va * mp.sin(w * t) - vg - v_off * mp.exp(-(t - t_off) / (r * c)),
                        (mp.mpf("0.02"), mp.mpf("0.025")), solver="anderson")
    for dado, esperado in zip((s.tramos[1].t_ini, s.tramos[2].t_ini, s.tramos[3].t_ini),
                              (t_on, t_off, t_on2)):
        assert abs(mp.mpf(str(dado)) - esperado) < mp.mpf("1e-20"), (dado, esperado)
    # y los valores: subiendo con la fuente, y la descarga exponencial
    assert cerca(s.evalua(F(3, 1000)), va * mp.sin(w * mp.mpf("0.003")) - vg)
    t = mp.mpf("0.015")
    assert cerca(s.evalua(F(15, 1000)), v_off * mp.exp(-(t - t_off) / (r * c)))


def test_diodo_con_senoide_y_tramo_infinito_se_cierra_por_periodos():
    """Antes se rehusaba pidiendo t_fin; ahora cierra el periodo (se repite).

    Oráculo independiente: t_off por findroot de i_D = C·dv/dt + v/R = 0
    tras el pico y descarga cerrada v(t_off)·e^{-(t-t_off)/RC}.
    """
    circ = Circuit("rect")
    circ.add(comp("V1", "V", "0 V", {"+": "a", "-": "0"}, seno(10, 50)))
    circ.add(Component("D1", "D", None, {"A": "a", "K": "b"}))
    circ.add(comp("C1", "C", "100 uF", {"1": "b", "2": "0"}))
    circ.add(comp("R1", "R", "1 kohm", {"1": "b", "2": "0"}))
    tz = Traza()
    s = T.solve_con_diodos([T.Tramo(circ, F(0), None)], "C1",
                           {"D1": ModeloDiodo("D1", "VGAMMA", F(7, 10))},
                           T.EstadoInicial("valor", F(0)), tz)
    assert s.tramos[-1].t_fin is None
    assert any("se repite" in p.regla for p in tz.pasos)
    with mp.workdps(30):
        w = 2 * mp.pi * 50
        th = mp.findroot(lambda x: mp.mpf("1e-3") * w * mp.cos(x)
                         + (10 * mp.sin(x) - mp.mpf("0.7")) / 1000,
                         mp.pi / 2 + mp.mpf("0.0003"))
        t_off, v0 = th / w, 10 * mp.sin(th) - mp.mpf("0.7")
        for t in ("0.0123", "1000.0123", "123456.0123"):
            ref = v0 * mp.exp(-(mp.mpf(t) - mp.mpf("0.02") * mp.floor(mp.mpf(t) / mp.mpf("0.02"))
                                - t_off) / mp.mpf("0.1"))
            assert abs(mp.mpf(str(s.evalua(Decimal(t)))) - ref) < mp.mpf("1e-20"), t


# --------------------------------------------------------------------------- #
# Diodos con dos almacenadores y DC
# --------------------------------------------------------------------------- #

def test_escalera_rc_con_enclavamiento_en_el_segundo_condensador():
    """5 V → R1 → C1 → R2 → C2, con D1 de C2 a masa (Vγ = 0,7): C2 se clava."""
    circ = Circuit("clamp2")
    circ.add(comp("V1", "V", "5 V", {"+": "a", "-": "0"}))
    circ.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "b"}))
    circ.add(comp("C1", "C", "1 uF", {"1": "b", "2": "0"}))
    circ.add(comp("R2", "R", "1 kohm", {"1": "b", "2": "d"}))
    circ.add(comp("C2", "C", "1 uF", {"1": "d", "2": "0"}))
    circ.add(Component("D1", "D", None, {"A": "d", "K": "0"}))
    modelos = {"D1": ModeloDiodo("D1", "VGAMMA", F(7, 10))}
    s1 = T.solve_con_diodos([T.Tramo(circ, F(0), None)], "C1", modelos,
                            valores(C1=0, C2=0), Traza())
    s2 = T.solve_con_diodos([T.Tramo(circ, F(0), None)], "C2", modelos,
                            valores(C1=0, C2=0), Traza())
    assert [r.estados["D1"] for r in s2.tramos] == ["OFF", "ON"]
    # a mano: OFF, x' = A x + b con A = [[−2000, 1000], [1000, −1000]], b = [5000, 0]
    A = mp.matrix([[-2000, 1000], [1000, -1000]])
    b = mp.matrix([5000, 0])
    xinf = -(A ** -1) * b

    def x(t):
        return mp.expm(A * t) * (-xinf) + xinf

    ts = mp.findroot(lambda t: x(t)[1] - mp.mpf("0.7"), (mp.mpf("1e-5"), mp.mpf("0.002")),
                     solver="anderson")
    assert abs(mp.mpf(str(s2.tramos[1].t_ini)) - ts) < mp.mpf("1e-20")
    # ON: v2 = 0,7 fijo; v1' = (5 − v1)/(R1 C1) − (v1 − 0,7)/(R2 C1): τ = 0,5 ms, v1∞ = 2,85
    v1s = x(ts)[0]
    for t in ("0.001", "0.004"):
        tt = mp.mpf(t)
        v1 = mp.mpf("2.85") + (v1s - mp.mpf("2.85")) * mp.exp(-(tt - ts) / mp.mpf("0.0005"))
        assert cerca(s1.evalua(F(t)), v1), t
        assert cerca(s2.evalua(F(t)), mp.mpf("0.7")), t
    for t in ("0.0001", "0.0003"):
        assert cerca(s1.evalua(F(t)), x(mp.mpf(t))[0]), t


def test_un_almacenador_con_dc_sigue_por_el_camino_exacto():
    c = Circuit("clamp")
    c.add(comp("V1", "V", "5 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "n1", "2": "n2"}))
    c.add(comp("C1", "C", "1 uF", {"1": "n2", "2": "0"}))
    c.add(Component("D1", "D", None, {"A": "n2", "K": "0"}))
    s = T.solve_con_diodos([T.Tramo(c, F(0), None)], "C1",
                           {"D1": ModeloDiodo("D1", "VGAMMA", F(7, 10))},
                           T.EstadoInicial("valor", F(0)), Traza())
    assert s.almacenadores == 1 and s.tramos[0].tau == F(1, 1000)


def test_una_onda_pulse_mal_formada_se_sigue_rehusando():
    # 2026-11-07: el Zener ya entra en el transitorio (test_circuits_ci2_transitorio_ondas)
    p = Circuit("p")
    p.add(comp("V1", "V", "0 V", {"+": "a", "-": "0"},
               {"wave": {"type": "pulse", "v1": q("0 V"), "v2": q("1 V")}}))
    p.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "b"}))
    p.add(comp("C1", "C", "1 uF", {"1": "b", "2": "0"}))
    p.add(comp("C2", "C", "1 uF", {"1": "a", "2": "b"}))
    with pytest.raises((UnsupportedElementError, EntradaInvalida)):
        solve_transitorio_senoidal(p, "C1", valores(C1=0, C2=0))
