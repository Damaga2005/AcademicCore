# SPDX-License-Identifier: MIT
"""L14 (2026-11-09, décima tanda): saturación y slew rate del op-amp
(`sintesis_opamp.con_limites`, `dc_con_limites`, `transitorio_con_limites`).

Oráculos **a mano** (formas cerradas en mpmath a 40 cifras; no usan el MNA ni el
transitorio del motor):

* DC, no inversor de ganancia 1 + Rf/Rin con A0 finita: lineal
  V = A0·v_in/(1 + A0·β), β = Rin/(Rin + Rf); saturado, V = Vsat± (asimétrica
  también);
* escalón en el no inversor con el polo (C = A0/(2·GBW), R del polo 2 Ω):
  v(t) = V_f·(1 − e^{−t/τ}), V_f = A0·v_in/(1 + A0·β), τ = 2C/(1 + A0·β), hasta
  t* = −τ·ln(1 − Vsat/V_f); después, Vsat;
* escalón en el seguidor con slew rate: rampa SR·t mientras (a − c)/2 > SR·C, es
  decir hasta c₁ = (A0·v_in − 2·SR·C)/(A0 + 1) en t₁ = c₁/SR; después,
  v_f + (c₁ − v_f)·e^{−(t − t₁)/τ}, v_f = A0·v_in/(A0 + 1), τ = 2C/(A0 + 1).

El transitorio va a 50 cifras (no exacto) y el DC a 28 (el resolver de CI-1): las
tolerancias lo dicen. No cubre: la recuperación de saturación con retardo, la
saturación con `polo2`/`rin`/`rout`, la deriva térmica, varios O con límites en
el tiempo.
"""

from __future__ import annotations

from fractions import Fraction as F

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import sintesis_opamp as SO
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.units import parse_quantity as q


def no_inversor(vin, rin="1 kohm", rf="9 kohm"):
    c = Circuit("ni")
    c.add(Component("V1", "V", q(f"{vin} V"), {"+": "in", "-": "0"}))
    c.add(Component("O1", "O", None, {"+": "in", "-": "m", "o": "out"}))
    c.add(Component("R1", "R", q(rf), {"1": "out", "2": "m"}))
    c.add(Component("R2", "R", q(rin), {"1": "m", "2": "0"}))
    return c


def seguidor(vin):
    c = Circuit("seg")
    c.add(Component("V1", "V", q(f"{vin} V"), {"+": "in", "-": "0"}))
    c.add(Component("O1", "O", None, {"+": "in", "-": "out", "o": "out"}))
    c.add(Component("R1", "R", q("10 kohm"), {"1": "out", "2": "0"}))
    return c


def _mp(x):
    x = F(x)
    return mp.mpf(x.numerator) / x.denominator


@pytest.mark.parametrize("vin,vneg,esperado", [
    ("0.5", None, None), ("-0.7", None, None), ("2", None, 12), ("-3", None, -12),
    ("-3", -5, -5), ("1.1", None, None), ("1.3", None, 12)])
def test_dc_lineal_y_saturado_a_mano(vin, vneg, esperado):
    a0 = F(10 ** 5)
    m, s = SO.dc_con_limites(no_inversor(vin), a0, vsat=12, vsat_neg=vneg)
    v = F(s.solucion.tensiones["out"])
    with mp.workdps(40):
        lineal = _mp(a0) * _mp(vin) / (1 + _mp(a0) / 10)
        if esperado is None:
            assert abs(lineal) < 12
            assert abs(_mp(v) - lineal) <= mp.mpf("1e-26") * abs(lineal), (vin, v)
            assert all(e == "OFF" for e in s.estados.values())
        else:
            assert v == esperado
            assert list(s.estados.values()).count("ON") == 1


def test_transitorio_saturacion_contra_la_forma_cerrada():
    a0, g, vin = F(1000), F(10 ** 6), F(2)
    m, s = SO.transitorio_con_limites(no_inversor("2"), "O1", F(1, 1000), a0, g, vsat=12)
    with mp.workdps(40):
        cp = _mp(a0) / (2 * _mp(g))
        den = 1 + _mp(a0) / 10
        vf, tau = _mp(a0) * _mp(vin) / den, 2 * cp / den
        ts = -tau * mp.log(1 - 12 / vf)
        cortes = [_mp(t.t_ini) for t in s.tramos[1:]]
        # el cruce: medido 1,7·10⁻³⁰ relativo (saturación); cota 10⁻²⁸
        assert len(cortes) == 1 and abs(cortes[0] - ts) < mp.mpf("1e-28") * ts, cortes
        for t in (ts / 100, ts / 3, ts * mp.mpf("0.999"), ts * mp.mpf("1.001"), 5 * ts,
                  mp.mpf("0.0009")):
            ref = vf * (1 - mp.e ** (-t / tau)) if t < ts else mp.mpf(12)
            got = _mp(s.evalua(F(mp.nstr(t, 45))))
            # el instante pasa a 45 cifras: |dv/dt|·Δt < 10⁻³⁰
            assert abs(got - ref) < mp.mpf("1e-30"), (t, got, ref)
    assert not s.exacto


def test_sin_saturacion_coincide_con_el_polo_de_con_opamp_real():
    """Con Vsat lejos, la salida es la del polo único: la misma exponencial."""
    a0, g = F(1000), F(10 ** 6)
    m, s = SO.transitorio_con_limites(no_inversor("1"), "O1", F(1, 10 ** 4), a0, g, vsat=100)
    assert len(s.tramos) == 1
    with mp.workdps(40):
        den = 1 + _mp(a0) / 10
        vf, tau = _mp(a0) / den, 2 * (_mp(a0) / (2 * _mp(g))) / den
        for t in ("0.000001", "0.00001", "0.0001"):
            ref = vf * (1 - mp.e ** (-_mp(t) / tau))
            assert abs(_mp(s.evalua(F(t))) - ref) < mp.mpf("1e-30"), t


@pytest.mark.slow
def test_transitorio_slew_rate_contra_la_forma_cerrada():
    a0, g, sr = F(1000), F(10 ** 6), F(10 ** 5)
    m, s = SO.transitorio_con_limites(seguidor("1"), "O1", F(1, 10 ** 4), a0, g, vsat=12,
                                      slew=sr)
    with mp.workdps(40):
        cp = _mp(a0) / (2 * _mp(g))
        vs = _mp(sr) * cp
        c1 = (_mp(a0) - 2 * vs) / (_mp(a0) + 1)
        t1 = c1 / _mp(sr)
        vf, tau = _mp(a0) / (_mp(a0) + 1), 2 * cp / (_mp(a0) + 1)
        cortes = [_mp(t.t_ini) for t in s.tramos[1:]]
        # el cruce: medido 1,7·10⁻³⁰ relativo (saturación); cota 10⁻²⁸
        assert len(cortes) == 1 and abs(cortes[0] - t1) < mp.mpf("1e-28") * t1, cortes
        for t in (t1 / 9, t1 / 2, t1 * mp.mpf("0.999"), t1 * mp.mpf("1.01"), 3 * t1,
                  mp.mpf("0.00009")):
            ref = _mp(sr) * t if t < t1 else vf + (c1 - vf) * mp.e ** (-(t - t1) / tau)
            got = _mp(s.evalua(F(mp.nstr(t, 45))))
            assert abs(got - ref) < mp.mpf("1e-30"), (t, got, ref)
    # discrimina: sin slew la salida a t₁/2 ya está casi en el final
    with mp.workdps(40):
        sin = vf * (1 - mp.e ** (-(t1 / 2) / tau))
        assert abs(sin - _mp(sr) * t1 / 2) > mp.mpf("0.4")


def test_entradas_invalidas():
    c = no_inversor("1")
    # 2026-11-28: basta Vsat− < Vsat+ (alimentación única); iguales o al revés, no
    with pytest.raises(EntradaInvalida, match="Vsat− < Vsat\\+"):
        SO.con_limites(c, F(1000), F(10 ** 6), vsat=12, vsat_neg=12)
    with pytest.raises(EntradaInvalida, match="Vsat− < Vsat\\+"):
        SO.con_limites(c, F(1000), vsat=0)
    with pytest.raises(EntradaInvalida, match="Vsat− < Vsat\\+"):
        SO.con_limites(c, F(1000), vsat=2, vsat_neg=5)
    with pytest.raises(EntradaInvalida, match="slew rate exige GBW"):
        SO.con_limites(c, F(1000), vsat=12, slew=F(10 ** 5))
    with pytest.raises(EntradaInvalida, match="slew > 0"):
        SO.con_limites(c, F(1000), F(10 ** 6), vsat=12, slew=F(0))
    with pytest.raises(EntradaInvalida, match="no es decimal finito"):
        SO.con_limites(c, F(1000), F(3 * 10 ** 6), vsat=12)          # A0/(2·GBW) = 1/6000
    with pytest.raises(EntradaInvalida, match="A0 > 0"):
        SO.con_limites(c, F(0), vsat=12)
    with pytest.raises(EntradaInvalida, match="float"):
        SO.con_limites(c, F(1000), vsat=12.0)
    with pytest.raises(EntradaInvalida, match="O2 no es un O"):
        SO.transitorio_con_limites(c, "O2", F(1, 1000), F(1000), F(10 ** 6), vsat=12)
    with pytest.raises(EntradaInvalida, match="condición inicial de C7"):
        SO.transitorio_con_limites(c, "O1", F(1, 1000), F(1000), F(10 ** 6), vsat=12,
                                   iniciales={"C7": 1})
    sin = Circuit("r")
    sin.add(Component("V1", "V", q("1 V"), {"+": "a", "-": "0"}))
    sin.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "0"}))
    with pytest.raises(EntradaInvalida, match="no tiene op-amps"):
        SO.con_limites(sin, F(1000), vsat=12)


def test_el_modelo_sin_limites_activos_tiene_la_a_de_un_polo():
    """El circuito de `con_limites` con los diodos quitados (abiertos) da la misma
    H(jω) que `con_opamp_real`: R del polo 2 Ω con C = A0/(2·GBW)."""
    from academic_core.domain.circuits.circuits import sintesis_tolerancias as ST
    a0, g = F(1000), F(10 ** 6)
    m = SO.con_limites(no_inversor("1"), a0, g, vsat=12, slew=F(10 ** 5))
    abierto = Circuit("abierto")
    for comp in m.circuito.components:
        if comp.type != "D":
            abierto.add(comp)
    ref, _, _ = SO.con_opamp_real(no_inversor("1"), a0, g)
    ws = (F(1000), F(10 ** 5), F(3 * 10 ** 6))
    assert ST._h_en(abierto, "out", {}, ws) == ST._h_en(ref, "out", {}, ws)


def test_salida_inicial_del_opamp():
    """``iniciales={"O1": v0}``: v(t) = V_f + (v0 − V_f)·e^{−t/τ} (sin saturar)."""
    a0, g = F(1000), F(10 ** 6)
    m, s = SO.transitorio_con_limites(no_inversor("1"), "O1", F(1, 10 ** 4), a0, g, vsat=100,
                                      iniciales={"O1": F(-5)})
    with mp.workdps(40):
        den = 1 + _mp(a0) / 10
        vf, tau = _mp(a0) / den, 2 * (_mp(a0) / (2 * _mp(g))) / den
        for t in ("0", "0.000001", "0.00001"):
            ref = vf + (-5 - vf) * mp.e ** (-_mp(t) / tau)
            assert abs(_mp(s.evalua(F(t))) - ref) < mp.mpf("1e-30"), t


# --- undécima tanda: Rout con saturación y varios O con límites ----------------

def _con_carga(c, rl):
    c.add(Component("R7", "R", q(rl), {"1": "out", "2": "0"}))
    return c


@pytest.mark.parametrize("vin", ["0.3", "-0.8", "3", "-4"])
def test_dc_con_rout_y_carga_a_mano(vin):
    """Con Rout y carga, la interna c es la sujeta; V = k·c, k = Rt/(Rt + Rout),
    Rt = (Rin + Rf) ‖ RL. Lineal: V = k·A0·v_in/(1 + k·A0·β); saturado: V = k·Vsat."""
    a0, rout = F(10 ** 5), F(100)
    rt = 1 / (F(1, 10000) + F(1, 1000))
    k = rt / (rt + rout)
    m, s = SO.dc_con_limites(_con_carga(no_inversor(vin), "1 kohm"), a0, vsat=12, rout=rout)
    v = F(s.solucion.tensiones["out"])
    lineal = k * a0 * F(vin) / (1 + k * a0 / 10)
    if abs(lineal) < 12 * k:
        assert abs(v - lineal) <= F(1, 10 ** 26) * abs(lineal), (vin, v)
    else:
        sat = 12 * k * (1 if lineal > 0 else -1)
        assert abs(v - sat) <= F(1, 10 ** 26), (vin, v, sat)
        assert abs(v) < 12                                   # satura por debajo de Vsat


def dos_seguidores(vin):
    c = Circuit("dos")
    c.add(Component("V1", "V", q(f"{vin} V"), {"+": "in", "-": "0"}))
    c.add(Component("O1", "O", None, {"+": "in", "-": "m", "o": "m"}))
    c.add(Component("O2", "O", None, {"+": "m", "-": "out", "o": "out"}))
    c.add(Component("R1", "R", q("10 kohm"), {"1": "out", "2": "0"}))
    return c


def test_dos_opamps_con_saturacion_en_cascada_a_mano():
    """O1 satura a 12 V en t*; O2 lo sigue. Con el mismo τ en las dos etapas,
    c₂ = (β/α)·V₁·(1 − e^{−αt}) − β·V₁·t·e^{−αt} hasta t* y después relaja a
    (β/α)·12, α = (A0 + 1)/(2C), β = A0/(2C)."""
    a0, g = F(1000), F(10 ** 6)
    m, s = SO.transitorio_con_limites(dos_seguidores("15"), "O2", F(1, 10 ** 4), a0, g, vsat=12)
    with mp.workdps(40):
        cp = _mp(a0) / (2 * _mp(g))
        al, be = (_mp(a0) + 1) / (2 * cp), _mp(a0) / (2 * cp)
        v1 = _mp(a0) * 15 / (_mp(a0) + 1)
        ts = -mp.log(1 - 12 / v1) / al

        def c2(t):
            if t <= ts:
                return (be / al) * v1 * (1 - mp.e ** (-al * t)) - be * v1 * t * mp.e ** (-al * t)
            return (be / al) * 12 + (c2(ts) - (be / al) * 12) * mp.e ** (-al * (t - ts))
        cortes = [_mp(t.t_ini) for t in s.tramos[1:]]
        assert len(cortes) == 1 and abs(cortes[0] - ts) < mp.mpf("1e-28") * ts, cortes
        for t in (ts / 10, ts / 2, ts * mp.mpf("0.999"), ts * mp.mpf("1.001"), 4 * ts,
                  mp.mpf("0.00009")):
            got = _mp(s.evalua(F(mp.nstr(t, 45))))
            assert abs(got - c2(t)) < mp.mpf("1e-28"), (t, got, c2(t))
        assert c2(mp.mpf("0.00009")) < 12                       # O2 no satura
    # O1, el mismo transitorio pedido por su salida: satura a 12 en t*
    m1, s1 = SO.transitorio_con_limites(dos_seguidores("15"), "O1", F(1, 10 ** 4), a0, g, vsat=12)
    assert s1.evalua(F(5, 10 ** 5)) == 12


# --- duodécima tanda: saturación con segundo polo y con Rin -------------------

def test_sin_limites_activos_con_polo2_y_rin_es_con_opamp_real():
    from academic_core.domain.circuits.circuits import sintesis_tolerancias as ST
    a0, g, p2, rin = F(1000), F(10 ** 6), F(4 * 10 ** 6), F(50000)
    m = SO.con_limites(no_inversor("1"), a0, g, vsat=12, polo2=p2, rin=rin)
    abierto = Circuit("abierto")
    for comp in m.circuito.components:
        if comp.type != "D":
            abierto.add(comp)
    ref, _, _ = SO.con_opamp_real(no_inversor("1"), a0, g, polo2=p2, rin=rin)
    ws = (F(1000), F(10 ** 5), F(3 * 10 ** 6), F(10 ** 7))
    assert ST._h_en(abierto, "out", {}, ws) == ST._h_en(ref, "out", {}, ws)


def _gauss(m, v):
    n = len(v)
    a = [list(f) + [x] for f, x in zip(m, v)]
    for i in range(n):
        p = next(r for r in range(i, n) if a[r][i] != 0)
        a[i], a[p] = a[p], a[i]
        for r in range(n):
            if r != i and a[r][i] != 0:
                f = a[r][i] / a[i][i]
                a[r] = [x - f * y for x, y in zip(a[r], a[i])]
    return [a[i][n] / a[i][i] for i in range(n)]


def no_inversor_con_rs(vin):
    c = Circuit("rs")
    c.add(Component("V1", "V", q(f"{vin} V"), {"+": "src", "-": "0"}))
    c.add(Component("R3", "R", q("10 kohm"), {"1": "src", "2": "in"}))
    c.add(Component("O1", "O", None, {"+": "in", "-": "m", "o": "out"}))
    c.add(Component("R1", "R", q("9 kohm"), {"1": "out", "2": "m"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "m", "2": "0"}))
    return c


@pytest.mark.parametrize("vin", ["0.5", "-0.9", "2", "-3"])
def test_dc_con_rin_y_resistencia_de_fuente_a_mano(vin):
    """Incógnitas (v+, v−, V): KCL en + y en − con Rin entre ellas, V = A0·(v+ − v−)
    sin saturar; saturada, V = ±Vsat y v± del divisor con V fija."""
    a0, rs, rin, rf, rg = F(1000), F(10000), F(20000), F(9000), F(1000)
    vi = F(vin)
    m, s = SO.dc_con_limites(no_inversor_con_rs(vin), a0, vsat=12, rin=rin)
    v = F(s.solucion.tensiones["out"])
    vp, vm, vo = _gauss([[1 / rs + 1 / rin, -1 / rin, 0],
                         [-1 / rin, 1 / rin + 1 / rf + 1 / rg, -1 / rf],
                         [-a0, a0, 1]], [vi / rs, 0, 0])
    if abs(vo) < 12:
        assert abs(v - vo) <= F(1, 10 ** 25) * abs(vo), (vin, v, vo)
        assert abs(F(s.solucion.tensiones["in"]) - vp) <= F(1, 10 ** 25)
    else:
        sat = 12 if vo > 0 else -12
        assert v == sat
        # con V fija: v+ y v− del divisor (dos incógnitas)
        vp, vm = _gauss([[1 / rs + 1 / rin, -1 / rin], [-1 / rin, 1 / rin + 1 / rf + 1 / rg]],
                        [vi / rs, F(sat) / rf])
        assert abs(F(s.solucion.tensiones["in"]) - vp) <= F(1, 10 ** 25)
    # discrimina: sin Rin la v+ es la de la fuente (no hay corriente en Rs)
    m0, s0 = SO.dc_con_limites(no_inversor_con_rs(vin), a0, vsat=12)
    assert F(s0.solucion.tensiones["in"]) == vi


@pytest.mark.slow
def test_transitorio_con_polo2_y_saturacion_por_expm():
    """Fase 1 (sin sujetar): 2C·c' = A0·(v_in − β·p) − c, p' = ω₂·(c − p), lineal:
    x(t) = x_f + e^{At}(x0 − x_f); t* por findroot de c(t) = 12. Fase 2: c = 12 y
    p = 12 + (p* − 12)·e^{−ω₂(t − t*)}. Se pide la salida (la C de ω₂)."""
    a0, g, w2, vin = F(1000), F(10 ** 6), F(4 * 10 ** 6), F(2)
    m, s = SO.transitorio_con_limites(no_inversor("2"), "O1", F(1, 10 ** 4), a0, g, vsat=12,
                                      polo2=w2)
    with mp.workdps(45):
        cp = _mp(a0) / (2 * _mp(g))
        A = mp.matrix([[-1 / (2 * cp), -_mp(a0) / 10 / (2 * cp)], [_mp(w2), -_mp(w2)]])
        bv = mp.matrix([_mp(a0) * _mp(vin) / (2 * cp), 0])
        xf = -(mp.inverse(A) * bv)

        def x(t):
            return xf + mp.expm(A * t) * (mp.matrix([0, 0]) - xf)
        # primer cruce de c con 12: se acota muestreando y se afina
        t, dt = mp.mpf(0), mp.mpf("1e-7")
        while x(t + dt)[0] < 12:
            t += dt
        ts = mp.findroot(lambda u: x(u)[0] - 12, (t, t + dt), solver="bisect")
        ps = x(ts)[1]

        def p(t):
            return x(t)[1] if t < ts else 12 + (ps - 12) * mp.e ** (-_mp(w2) * (t - ts))
        cortes = [_mp(tr.t_ini) for tr in s.tramos[1:]]
        assert len(cortes) == 1 and abs(cortes[0] - ts) < mp.mpf("1e-25") * ts, (cortes, ts)
        for t in (ts / 5, ts * mp.mpf("0.999"), ts * mp.mpf("1.001"), 3 * ts, mp.mpf("0.00009")):
            got = _mp(s.evalua(F(mp.nstr(t, 45))))
            assert abs(got - p(t)) < mp.mpf("1e-25"), (t, got, p(t))
        assert all(abs(_mp(s.evalua(F(k, 10 ** 6)))) <= 12 for k in range(1, 90, 7))


def test_entradas_de_polo2_y_rin():
    c = no_inversor("1")
    with pytest.raises(EntradaInvalida, match="segundo polo exige GBW"):
        SO.con_limites(c, F(1000), vsat=12, polo2=F(10 ** 6))
    with pytest.raises(EntradaInvalida, match="polo2 > 0"):
        SO.con_limites(c, F(1000), F(10 ** 6), vsat=12, polo2=F(0))
    with pytest.raises(EntradaInvalida, match="rin > 0"):
        SO.con_limites(c, F(1000), vsat=12, rin=F(-1))
    with pytest.raises(EntradaInvalida, match="no es decimal finito"):
        SO.con_limites(c, F(1000), F(10 ** 6), vsat=12, polo2=F(3 * 10 ** 6))   # 1/ω₂


@pytest.mark.parametrize("vin,vneg,vpos,esperado", [
    ("1.5", 0, 10, 10), ("0.5", 0, 10, None), ("-0.5", 0, 10, 0), ("0.05", 0, 10, None), ("0.05", 1, 10, 1), ("2", 1, 10, 10)])
def test_alimentacion_unica(vin, vneg, vpos, esperado):
    """2026-11-28: rieles en [0, 10] o [1, 10] (alimentación única). No inversor de ganancia 10 con
    A0 = 1e5: lineal, V = A0·v/(1 + A0/10) ≈ 10·v; fuera, el riel."""
    a0 = F(10 ** 5)
    _m, s = SO.dc_con_limites(no_inversor(vin), a0, vsat=vpos, vsat_neg=vneg)
    v = F(s.solucion.tensiones["out"])
    if esperado is None:
        assert v == a0 * F(vin) / (1 + a0 / 10)
    else:
        assert v == esperado
