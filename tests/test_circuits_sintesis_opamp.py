# SPDX-License-Identifier: MIT
"""L14 (2026-11-09, cuarta tanda): op-amps reales (A0, GBW) en la síntesis.

Oráculos **a mano** (no usan el MNA del motor), en racionales exactos:

* seguidor: H = A/(1 + A) con A(s) = A0/(1 + s·A0/GBW);
* Sallen-Key de ganancia 1 (de `materializa`, Q = 5): con el op-amp en seguidor
  v_o = k·v_b, k = A/(1 + A); nudos a (R1-R2-C1) y b (R2-C2-«+»):
  b·sC2 = (a − b)/R2 → a = b(1 + sR2C2);
  (v_in − a)/R1 + (b − a)/R2 + (k·b − a)·sC1 = 0 → b y v_o = k·b;
* solo A0 (sin GBW): k = A0/(1 + A0) constante.
* propiedades: A0 → ∞ tiende al ideal; la sensibilidad a tolerancias con op-amp
  real sigue siendo exacta (Möbius en cada R, C) y las R y C internas del
  macromodelo no llevan tolerancia.

No cubre: saturación, slew rate, offset. (Impedancias finitas y segundo polo,
desde la quinta tanda; sensibilidad exacta a A0/GBW/ω₂, sexta; op-amps distintos
y tolerancias por op-amp, séptima: abajo.)
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import bode as B
from academic_core.domain.circuits.circuits import sintesis as S
from academic_core.domain.circuits.circuits import sintesis_opamp as SO
from academic_core.domain.circuits.circuits import sintesis_tolerancias as ST
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.math.rational import RationalComplex as RC
from academic_core.domain.circuits.units import parse_quantity as q

UNO = RC.one()
WS = (F(100), F(1000), F(3000), F(100000))


def _r(x) -> RC:
    return RC(F(x), F(0))


def _a(s: RC, a0, gbw) -> RC:
    a0 = _r(a0)
    return a0 if gbw is None else a0 / (UNO + s * a0 / _r(gbw))


def seguidor():
    c = Circuit("seg")
    c.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    c.add(Component("O1", "O", None, {"+": "in", "-": "out", "o": "out"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "out", "2": "0"}))
    return c


@pytest.mark.parametrize("a0,gbw", [(F(10 ** 5), F(2 * 10 ** 6)), (F(1000), F(10 ** 4)),
                                    (F(200), None)])
def test_seguidor_a_mano(a0, gbw):
    e = SO.efecto_opamp(seguidor(), "out", a0, gbw, WS)
    assert e.exacto
    for w, h in zip(WS, e.real):
        a = _a(RC(F(0), w), a0, gbw)
        assert h == a / (UNO + a)                       # igualdad exacta
    assert all(h == UNO for h in e.ideal)
    assert all(d < 0 for d in e.desvio_db)              # |A/(1+A)| < 1


def _sk():
    h = B.FormaBode(F(1), (B.Esquina(F(1000), 2, False, F(5)),))
    return S.materializa(h)


def _valor(m, ref):
    return F(next(Decimal(c.value.to_base()) for c in m.circuito.components if c.ref == ref))


@pytest.mark.parametrize("a0,gbw", [(F(10 ** 5), F(2 * 10 ** 6)), (F(100), F(10 ** 5)),
                                    (F(50), None)])
def test_sallen_key_contra_las_ecuaciones_de_nudos_a_mano(a0, gbw):
    m = _sk()
    r1, r2, c1, c2 = (_valor(m, x) for x in ("R1", "R2", "C1", "C2"))
    e = SO.efecto_opamp(m.circuito, m.salida, a0, gbw, WS)
    for w, h in zip(WS, e.real):
        s = RC(F(0), w)
        a = _a(s, a0, gbw)
        k = a / (UNO + a)
        den = ((UNO + s * _r(r2 * c2)) * (_r(1 / r1 + 1 / r2) + s * _r(c1))
               - _r(1 / r2) - k * s * _r(c1))
        assert h == k * (_r(1 / r1) / den), w          # igualdad exacta
    # el pico de Q = 5 es sensible al op-amp: con A0 = 50 se nota a ω0
    if gbw is None:
        assert abs(e.desvio_db[1]) > Decimal("0.1")


def test_con_a0_enorme_tiende_al_ideal():
    m = _sk()
    e = SO.efecto_opamp(m.circuito, m.salida, F(10 ** 15), F(10 ** 20), WS)
    assert e.peor_db < Decimal("1e-8")
    assert all(abs(f) < Decimal("1e-8") for f in e.desvio_fase)
    e2 = SO.efecto_opamp(m.circuito, m.salida, F(10 ** 3), F(10 ** 6), WS)
    assert e2.peor_db > e.peor_db


def test_tolerancias_con_opamp_real():
    m = _sk()
    tol = {"R": F(1, 100), "C": F(1, 20)}
    ideal = ST.sensibilidad_tolerancias(m.circuito, m.salida, tol, WS)
    real = ST.sensibilidad_tolerancias(m.circuito, m.salida, tol, WS, opamp=(F(100), F(10 ** 5)))
    # mismas R y C del diseño, ninguna interna del macromodelo
    assert set(real.sensibilidades) == set(ideal.sensibilidades) == {"R1", "R2", "C1", "C2"}
    assert real.nominal != ideal.nominal
    assert any("op-amps reales" in n for n in real.comprobaciones)
    # la sensibilidad exacta contra el cociente incremental exacto (Möbius: el de
    # tres puntos es exacto; aquí se comprueba solo el orden de la derivada)
    x0 = _valor(m, "R1")
    circ, _, _ = SO.con_opamp_real(m.circuito, F(100), F(10 ** 5))
    e = F(1, 10 ** 12)
    (hp,) = ST._h_en(circ, m.salida, {"R1": x0 * (1 + e)}, (F(1000),))
    (hm,) = ST._h_en(circ, m.salida, {"R1": x0 * (1 - e)}, (F(1000),))
    (h0,) = ST._h_en(circ, m.salida, {}, (F(1000),))
    aprox = (hp - hm) / (h0 * _r(2 * e))
    s = real.sensibilidades["R1"][1]
    dif = (aprox - s).squared_modulus()
    assert dif < F(1, 10 ** 18) * max(s.squared_modulus(), F(1)), (aprox, s)
    _, _, internos = SO.con_opamp_real(m.circuito, F(100), F(10 ** 5))
    assert internos == {"E1", "E2", "R3", "C3"}
    with pytest.raises(EntradaInvalida, match="R3"):
        ST.sensibilidad_tolerancias(m.circuito, m.salida, {"R3": F(1, 100)}, WS,
                                    opamp=(F(100), F(10 ** 5)))


def test_entradas_invalidas():
    with pytest.raises(EntradaInvalida, match="float"):
        SO.con_opamp_real(seguidor(), 1e5, None)
    with pytest.raises(EntradaInvalida, match="A0 > 0"):
        SO.con_opamp_real(seguidor(), F(0), None)
    with pytest.raises(EntradaInvalida, match="GBW > 0"):
        SO.con_opamp_real(seguidor(), F(10), F(-1))
    with pytest.raises(EntradaInvalida, match="decimal finito"):
        SO.con_opamp_real(seguidor(), F(1, 3), None)
    sin = Circuit("r")
    sin.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    sin.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "0"}))
    with pytest.raises(EntradaInvalida, match="no tiene op-amps"):
        SO.con_opamp_real(sin, F(10), None)


def test_a0_entre_gbw_no_decimal_va_redondeado_y_se_dice():
    c, exacto, _ = SO.con_opamp_real(seguidor(), F(10), F(3))
    assert not exacto
    e = SO.efecto_opamp(seguidor(), "out", F(10), F(3), WS)
    assert not e.exacto and "50 cifras" in e.comprobaciones[0]


# --- quinta tanda (2026-11-09): segundo polo, Rin y Rout ---------------------

def _a2(s: RC, a0, gbw, p2) -> RC:
    a = _a(s, a0, gbw)
    return a if p2 is None else a / (UNO + s / _r(p2))


@pytest.mark.parametrize("a0,gbw,p2,rin,rout", [
    (F(10 ** 5), F(2 * 10 ** 6), F(10 ** 7), None, None),
    (F(1000), F(10 ** 4), F(5 * 10 ** 4), F(10 ** 4), F(75)),
    (F(200), None, None, F(2000), None),
    (F(500), F(10 ** 5), None, None, F(50)),
])
def test_seguidor_con_polo2_rin_rout_a_mano(a0, gbw, p2, rin, rout):
    """Nudo de salida a mano (carga RL = 1 kΩ, entrada ideal):
    (A·(v_in − v_o) − v_o)/Rout + (v_in − v_o)/Rin = v_o/RL; sin Rout, v_o = A·(v_in − v_o)."""
    e = SO.efecto_opamp(seguidor(), "out", a0, gbw, WS, polo2=p2, rin=rin, rout=rout)
    assert e.exacto
    rl = _r(1000)
    for w, h in zip(WS, e.real):
        a = _a2(RC(F(0), w), a0, gbw, p2)
        gi = _r(0) if rin is None else UNO / _r(rin)
        if rout is None:
            esperado = a / (UNO + a)
        else:
            go = UNO / _r(rout)
            esperado = (a * go + gi) / (a * go + go + gi + UNO / rl)
        assert h == esperado, w                             # igualdad exacta


@pytest.mark.parametrize("p2", [F(10 ** 6), F(3 * 10 ** 5)])
def test_sallen_key_con_segundo_polo(p2):
    m = _sk()
    r1, r2, c1, c2 = (_valor(m, x) for x in ("R1", "R2", "C1", "C2"))
    a0, gbw = F(10 ** 4), F(10 ** 6)
    e = SO.efecto_opamp(m.circuito, m.salida, a0, gbw, WS, polo2=p2)
    e1 = SO.efecto_opamp(m.circuito, m.salida, a0, gbw, WS)
    for w, h in zip(WS, e.real):
        s = RC(F(0), w)
        a = _a2(s, a0, gbw, p2)
        k = a / (UNO + a)
        den = ((UNO + s * _r(r2 * c2)) * (_r(1 / r1 + 1 / r2) + s * _r(c1))
               - _r(1 / r2) - k * s * _r(c1))
        esperado = k * (_r(1 / r1) / den)
        if e.exacto:
            assert h == esperado, w                         # igualdad exacta
        else:   # 1/ω₂ no decimal: la C va a 50 cifras
            d = (h - esperado).squared_modulus()
            assert d < F(1, 10 ** 80) * esperado.squared_modulus(), w
    assert e.exacto == (p2 == F(10 ** 6))
    # el segundo polo cambia H en cada ω (no se ignora)
    assert all(a != b for a, b in zip(e.real, e1.real))


def test_opamp_dict_en_tolerancias_y_entradas_invalidas():
    m = _sk()
    tol = {"R": F(1, 100), "C": F(1, 20)}
    op = {"a0": F(100), "gbw": F(10 ** 5), "polo2": F(10 ** 6), "rin": F(10 ** 6), "rout": F(50)}
    t = ST.sensibilidad_tolerancias(m.circuito, m.salida, tol, WS, opamp=op)
    assert set(t.sensibilidades) == {"R1", "R2", "C1", "C2"}
    circ, ex, internos = SO.aplica_opamp(m.circuito, op)
    assert ex and len(internos) == 2 + 3 + 3 + 1         # Rin, E, 2×(R, C, E), Rout
    assert any("polo2" in n for n in t.comprobaciones)
    (h,) = ST._h_en(circ, m.salida, {}, (F(1000),))
    assert t.nominal[1] == h
    with pytest.raises(EntradaInvalida, match="exige GBW"):
        SO.con_opamp_real(seguidor(), F(10), None, polo2=F(5))
    with pytest.raises(EntradaInvalida, match="polo2 > 0"):
        SO.con_opamp_real(seguidor(), F(10), F(100), polo2=F(0))
    with pytest.raises(EntradaInvalida, match="rin > 0"):
        SO.con_opamp_real(seguidor(), F(10), None, rin=F(-1))
    with pytest.raises(EntradaInvalida, match="rout > 0"):
        SO.con_opamp_real(seguidor(), F(10), None, rout=F(0))      # frontera
    with pytest.raises(EntradaInvalida, match="rout = 1/3"):
        SO.con_opamp_real(seguidor(), F(10), None, rout=F(1, 3))
    with pytest.raises(EntradaInvalida, match="float"):
        SO.con_opamp_real(seguidor(), F(10), None, rout=50.0)
    with pytest.raises(EntradaInvalida, match="claves"):
        SO.aplica_opamp(seguidor(), {"a0": F(10), "slew": F(1)})
    c, ex, _ = SO.con_opamp_real(seguidor(), F(10), F(100), polo2=F(3))
    assert not ex                                         # 1/3 F no es decimal finito


# --- sexta tanda (2026-11-09): Monte Carlo con tolerancias de A0 y GBW --------
# Oráculo (seguidor, sin Rin/Rout): 1/H = 1 + 1/A0 + jω/GBW, así que
# |1/H|² = (1 + 1/A0)² + (ω/GBW)² y ΔdB(A0, GBW) es creciente en los dos. Con
# A0 = a(1 + t_a·u), GBW = g(1 + t_g·v), u y v uniformes en [−1, 1]:
# P(ΔdB ≤ d) = ∫ P_u(u ≤ u*(v)) dv/2 por mp.quad (u* despejado a mano).

def _p_seguidor(d, w, a, g, ta, tg):
    import mpmath as mp
    with mp.workdps(40):
        h0 = (1 + 1 / a) ** 2 + (w / g) ** 2          # |1/H0|²
        y = h0 / mp.power(10, d / 10)                 # |1/H|² en la frontera

        def pu(v):
            gg = g * (1 + tg * v)
            r = y - (w / gg) ** 2
            if r <= 1:
                return mp.mpf(1)      # (1 + 1/A0)² > 1 ≥ r: |1/H|² > y, ΔdB < d siempre
            aa = 1 / (mp.sqrt(r) - 1)                 # ΔdB ≤ d ⇔ A0 ≤ aa
            u = (aa / a - 1) / ta
            return min(mp.mpf(1), max(mp.mpf(0), (u + 1) / 2))
        return mp.quad(pu, [-1, 1]) / 2 if tg else pu(mp.mpf(0))


def test_monte_carlo_tolerancia_de_a0_y_gbw_en_el_seguidor():
    import mpmath as mp
    a0, gbw = F(200), F(10 ** 5)
    ws = (F(1000), F(20000))
    tol = {"A0": F(1, 2), "GBW": F(3, 10)}
    mc = ST.monte_carlo_tolerancias(seguidor(), "out", tol, ws, n=1200, semilla=4,
                                    alfa=F(1, 10 ** 6), opamp=(a0, gbw))
    eps = mp.mpf(str(mc.epsilon))
    peor = mp.mpf(0)
    for i, w in enumerate(ws):
        for p in (F(1, 10), F(1, 3), F(1, 2), F(2, 3), F(9, 10)):
            d = mc.cuantil(i, p)
            for dd in (d, d - Decimal("1e-4"), d + Decimal("1e-4")):
                real = _p_seguidor(mp.mpf(str(dd)), mp.mpf(int(w)), mp.mpf(200),
                                   mp.mpf(10 ** 5), mp.mpf("0.5"), mp.mpf("0.3"))
                c = mc.cdf(i, dd)
                emp = mp.mpf(c.numerator) / c.denominator
                peor = max(peor, abs(emp - real))
                assert abs(emp - real) <= eps + mp.mpf("1e-5"), (w, dd, emp, real)
    assert peor < eps / 2
    nota = next(n for n in mc.comprobaciones if "mismo valor en todos los O" in n)
    assert " 0 muestra(s)" not in nota          # GBW·(1 + t·k): A0/GBW casi nunca es decimal
    # discrimina: sin la tolerancia de GBW la distribución a 20000 rad/s es otra
    solo = ST.monte_carlo_tolerancias(seguidor(), "out", {"A0": F(1, 2)}, ws, n=1200,
                                      semilla=4, opamp=(a0, gbw))
    assert max(solo.muestras_db[1]) - min(solo.muestras_db[1]) < \
        max(mc.muestras_db[1]) - min(mc.muestras_db[1])


def test_monte_carlo_tolerancias_de_opamp_entradas():
    with pytest.raises(EntradaInvalida, match="sin `opamp=`"):
        ST.monte_carlo_tolerancias(seguidor(), "out", {"A0": F(1, 10)}, WS, n=3, semilla=1)
    with pytest.raises(EntradaInvalida, match="POLO2 sin polo2"):
        ST.monte_carlo_tolerancias(seguidor(), "out", {"POLO2": F(1, 10)}, WS, n=3, semilla=1,
                                   opamp=(F(100), F(10 ** 5)))
    with pytest.raises(EntradaInvalida, match=r"\[0, 1\)"):
        ST.monte_carlo_tolerancias(seguidor(), "out", {"A0": F(1)}, WS, n=3, semilla=1,
                                   opamp=(F(100), F(10 ** 5)))


# --- sexta tanda: sensibilidad exacta a A0, GBW y ω₂ --------------------------
# Oráculos a mano. Seguidor: 1/H = 1 + 1/A0 + jω/GBW, así que S_A0 = H/A0 y
# S_GBW = H·jω/GBW. Dos seguidores en cascada: H = k², k = A/(1 + A), y
# ∂ln k/∂ln A = 1/(1 + A); con A = A0/((1 + sA0/G)(1 + s/ω₂)):
# ∂ln A/∂ln A0 = 1/(1 + sA0/G), ∂ln A/∂ln G = (sA0/G)/(1 + sA0/G),
# ∂ln A/∂ln ω₂ = (s/ω₂)/(1 + s/ω₂). H es de grado 2 en el parámetro: ejercita el
# ajuste racional de grado n.

def dos_seguidores():
    c = Circuit("dos")
    c.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    c.add(Component("O1", "O", None, {"+": "in", "-": "m", "o": "m"}))
    c.add(Component("O2", "O", None, {"+": "m", "-": "out", "o": "out"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "out", "2": "0"}))
    return c


def test_sensibilidad_a0_gbw_del_seguidor_a_mano():
    a0, g = F(200), F(10 ** 5)
    ws = (F(100), F(1000), F(20000))
    r = ST.sensibilidad_tolerancias(seguidor(), "out", {"A0": F(1, 10), "GBW": F(1, 10)}, ws,
                                    opamp=(a0, g))
    for i, w in enumerate(ws):
        jw = RC(F(0), w / g)
        h = UNO / (UNO + _r(1 / a0) + jw)
        assert r.nominal[i] == h
        assert r.sensibilidades["A0"][i] == _r(1 / a0) * h           # igualdad exacta
        assert r.sensibilidades["GBW"][i] == jw * h
    assert any("grado ≤ 1" in n for n in r.comprobaciones)


@pytest.mark.parametrize("clave", ["A0", "GBW", "POLO2"])
def test_sensibilidad_de_dos_seguidores_grado_2_a_mano(clave):
    a0, g, p2 = F(300), F(10 ** 5), F(4 * 10 ** 5)
    ws = (F(1000), F(30000))
    op = {"a0": a0, "gbw": g, "polo2": p2}
    r = ST.sensibilidad_tolerancias(dos_seguidores(), "out", {clave: F(1, 20)}, ws, opamp=op)
    assert set(r.sensibilidades) == {clave}
    for i, w in enumerate(ws):
        s = RC(F(0), w)
        u = s * _r(a0 / g)
        a = _r(a0) / ((UNO + u) * (UNO + s / _r(p2)))
        dlk = UNO / (UNO + a)
        dla = {"A0": UNO / (UNO + u), "GBW": u / (UNO + u),
               "POLO2": (s / _r(p2)) / (UNO + s / _r(p2))}[clave]
        assert r.sensibilidades[clave][i] == _r(2) * dlk * dla, (clave, w)   # exacta
    assert any("grado ≤ 2" in n for n in r.comprobaciones)


def test_peor_caso_con_a0_y_gbw_contra_las_esquinas_a_mano():
    a0, g, t = F(200), F(10 ** 5), F(1, 10)
    ws = (F(1000), F(20000))
    r = ST.sensibilidad_tolerancias(seguidor(), "out", {"A0": t, "GBW": t}, ws,
                                    opamp=(a0, g), exhaustivo=True)
    assert any("50 cifras" in n for n in r.comprobaciones)          # GBW·(1 ± t)
    from academic_core.domain.circuits.circuits.contrato import con_precision
    for i, w in enumerate(ws):
        dbs = []
        for sa in (-1, 1):
            for sg in (-1, 1):
                h = UNO / (UNO + _r(1 / (a0 * (1 + sa * t))) + RC(F(0), w / (g * (1 + sg * t))))
                with con_precision():                      # la resta, a 50 cifras
                    dbs.append(+(ST._db(h) - ST._db(r.nominal[i])))
        with con_precision():
            assert abs(r.sube_db[i] - max(dbs)) < Decimal("1e-40")
            assert abs(r.baja_db[i] - min(dbs)) < Decimal("1e-40")


def test_sensibilidad_opamp_entradas():
    with pytest.raises(EntradaInvalida, match="sin `opamp=`"):
        ST.sensibilidad_tolerancias(seguidor(), "out", {"GBW": F(1, 10)}, WS)
    with pytest.raises(EntradaInvalida, match="POLO2 sin polo2"):
        ST.sensibilidad_tolerancias(seguidor(), "out", {"POLO2": F(1, 10)}, WS,
                                    opamp=(F(100), F(10 ** 5)))
    with pytest.raises(EntradaInvalida, match="no hay ajuste exacto"):
        ST.sensibilidad_tolerancias(seguidor(), "out", {"GBW": F(1, 10)}, WS,
                                    opamp=(F(100), F(3)))           # A0/GBW = 100/3


def test_esquina_de_primer_orden_con_a0_y_gbw():
    """Seguidor: Re S_A0 > 0 y Re S_GBW > 0, así que la esquina que sube |H| es
    (A0·(1 + t), GBW·(1 + t)) y la que la baja, (1 − t, 1 − t)."""
    from academic_core.domain.circuits.circuits.contrato import con_precision
    a0, g, t = F(200), F(10 ** 5), F(1, 10)
    ws = (F(1000), F(20000))
    r = ST.sensibilidad_tolerancias(seguidor(), "out", {"A0": t, "GBW": t}, ws, opamp=(a0, g))
    for i, w in enumerate(ws):
        assert r.sensibilidades["A0"][i].re > 0 and r.sensibilidades["GBW"][i].re > 0
        for s, dato in ((1, r.sube_db[i]), (-1, r.baja_db[i])):
            h = UNO / (UNO + _r(1 / (a0 * (1 + s * t))) + RC(F(0), w / (g * (1 + s * t))))
            with con_precision():
                assert abs(dato - (ST._db(h) - ST._db(r.nominal[i]))) < Decimal("1e-40")


# --- séptima tanda: op-amps distintos y tolerancias por op-amp ----------------
# Oráculo a mano: dos seguidores en cascada con O1 y O2 de parámetros distintos,
# H = k1·k2, k_i = A_i/(1 + A_i). Con un parámetro de un solo O, H es de Möbius en
# él (∂ln H/∂ln p = ∂ln k_i/∂ln p = 1/(1 + A_i)·∂ln A_i/∂ln p). Identidad
# (regla de la cadena) independiente del ajuste: con O1 = O2, la S del lote es la
# suma de las dos S por O.

def _k(s, a0, gbw, polo2):
    a = _r(a0) / ((UNO + s * _r(a0) / _r(gbw)) * (UNO + s / _r(polo2)))
    return a, a / (UNO + a)


def _dla(s, a0, g, p2, clave):
    u = s * _r(a0) / _r(g)
    return {"A0": UNO / (UNO + u), "GBW": u / (UNO + u),
            "POLO2": (s / _r(p2)) / (UNO + s / _r(p2))}[clave]


P1 = {"a0": F(300), "gbw": F(10 ** 5), "polo2": F(4 * 10 ** 5)}
P2 = {"a0": F(150), "gbw": F(5 * 10 ** 4), "polo2": F(10 ** 6)}
OP_DISTINTOS = {**P1, "por_opamp": {"O2": P2}}


def test_por_opamp_dos_seguidores_distintos_a_mano():
    circ, ex, _ = SO.aplica_opamp(dos_seguidores(), OP_DISTINTOS)
    assert ex
    ws = (F(1000), F(30000), F(200000))
    hs = ST._h_en(circ, "out", {}, ws)
    for h, w in zip(hs, ws):
        s = RC(F(0), w)
        assert h == _k(s, **P1)[1] * _k(s, **P2)[1]                     # exacta
    # discrimina: sin el O2 propio da otra H
    igual, _, _ = SO.aplica_opamp(dos_seguidores(), P1)
    assert ST._h_en(igual, "out", {}, ws) != hs
    # None quita el valor común en ese O (O2 sin polos: A2 = A0 de O2)
    sin, _, _ = SO.aplica_opamp(dos_seguidores(), {**P1, "por_opamp": {"O2": {"gbw": None,
                                                                                "polo2": None}}})
    s = RC(F(0), ws[0])
    assert ST._h_en(sin, "out", {}, ws[:1])[0] == _k(s, **P1)[1] * (_r(300) / _r(301))


@pytest.mark.parametrize("clave", ["O1:A0", "O2:A0", "O1:GBW", "O2:GBW", "O1:POLO2", "O2:POLO2"])
def test_sensibilidad_por_opamp_a_mano(clave):
    ws = (F(1000), F(30000))
    r = ST.sensibilidad_tolerancias(dos_seguidores(), "out", {clave: F(1, 20)}, ws,
                                    opamp=OP_DISTINTOS)
    assert set(r.sensibilidades) == {clave}
    ref, par = clave.split(":")
    p = P1 if ref == "O1" else P2
    for i, w in enumerate(ws):
        s = RC(F(0), w)
        a, _ = _k(s, **p)
        assert r.sensibilidades[clave][i] == (UNO / (UNO + a)) * _dla(s, p["a0"], p["gbw"],
                                                                     p["polo2"], par), w
    assert any("por O" in n and "grado 1" in n for n in r.comprobaciones)


@pytest.mark.parametrize("par", ["A0", "GBW", "POLO2"])
def test_la_s_del_lote_es_la_suma_de_las_s_por_opamp(par):
    ws = (F(1000), F(30000))
    lote = ST.sensibilidad_tolerancias(dos_seguidores(), "out", {par: F(1, 20)}, ws, opamp=P1)
    cada = ST.sensibilidad_tolerancias(dos_seguidores(), "out",
                                       {f"O1:{par}": F(1, 20), f"O2:{par}": F(1, 20)}, ws,
                                       opamp=P1)
    for i in range(len(ws)):
        assert lote.sensibilidades[par][i] == (cada.sensibilidades[f"O1:{par}"][i]
                                               + cada.sensibilidades[f"O2:{par}"][i])
        assert cada.sensibilidades[f"O1:{par}"][i] == cada.sensibilidades[f"O2:{par}"][i]


def test_peor_caso_por_opamp_contra_las_esquinas_a_mano():
    from academic_core.domain.circuits.circuits.contrato import con_precision
    t1, t2 = F(1, 10), F(1, 5)
    ws = (F(1000), F(30000))
    r = ST.sensibilidad_tolerancias(dos_seguidores(), "out", {"O1:A0": t1, "O2:GBW": t2}, ws,
                                    opamp=OP_DISTINTOS, exhaustivo=True)
    for i, w in enumerate(ws):
        s = RC(F(0), w)
        dbs = []
        for s1 in (-1, 1):
            for s2 in (-1, 1):
                p1 = {**P1, "a0": P1["a0"] * (1 + s1 * t1)}
                p2 = {**P2, "gbw": P2["gbw"] * (1 + s2 * t2)}
                h = _k(s, **p1)[1] * _k(s, **p2)[1]
                with con_precision():
                    dbs.append(+(ST._db(h) - ST._db(r.nominal[i])))
        with con_precision():
            assert abs(r.sube_db[i] - max(dbs)) < Decimal("1e-40")
            assert abs(r.baja_db[i] - min(dbs)) < Decimal("1e-40")
        assert max(dbs) > 0 > min(dbs)


def test_monte_carlo_por_opamp_muestra_a_muestra():
    """Reproduce el muestreo (misma semilla, una u por clave en orden: O1:A0, O2:GBW)
    y compara cada ΔdB con la H a mano: valores independientes en cada O."""
    import random
    from academic_core.domain.circuits.circuits.contrato import con_precision
    t1, t2, K = F(1, 10), F(1, 5), 10 ** 6
    ws = (F(1000), F(30000))
    mc = ST.monte_carlo_tolerancias(dos_seguidores(), "out", {"O2:GBW": t2, "O1:A0": t1}, ws,
                                    n=40, semilla=7, opamp=OP_DISTINTOS)
    rng = random.Random(7)
    distintas = 0
    for j in range(40):
        u1 = F(rng.randrange(2 * K + 1) - K, K)
        u2 = F(rng.randrange(2 * K + 1) - K, K)
        distintas += u1 != u2
        p1 = {**P1, "a0": P1["a0"] * (1 + t1 * u1)}
        p2 = {**P2, "gbw": P2["gbw"] * (1 + t2 * u2)}
        for i, w in enumerate(ws):
            s = RC(F(0), w)
            h0 = _k(s, **P1)[1] * _k(s, **P2)[1]
            h = _k(s, **p1)[1] * _k(s, **p2)[1]
            with con_precision():
                assert abs(mc.muestras_db[i][j] - (ST._db(h) - ST._db(h0))) < Decimal("1e-40")
    assert distintas == 40
    assert any("O1:A0, O2:GBW" in n for n in mc.comprobaciones)


def test_por_opamp_entradas_invalidas():
    c = dos_seguidores()
    with pytest.raises(EntradaInvalida, match="O3 no es un O"):
        ST.sensibilidad_tolerancias(c, "out", {"O3:A0": F(1, 10)}, WS, opamp=P1)
    with pytest.raises(EntradaInvalida, match="tras «:»"):
        ST.sensibilidad_tolerancias(c, "out", {"O1:R": F(1, 10)}, WS, opamp=P1)
    with pytest.raises(EntradaInvalida, match="de lote y por O a la vez"):
        ST.sensibilidad_tolerancias(c, "out", {"A0": F(1, 10), "O1:A0": F(1, 10)}, WS, opamp=P1)
    with pytest.raises(EntradaInvalida, match="propio en `por_opamp`"):
        ST.sensibilidad_tolerancias(c, "out", {"GBW": F(1, 10)}, WS, opamp=OP_DISTINTOS)
    with pytest.raises(EntradaInvalida, match="O2:GBW sin gbw"):
        ST.sensibilidad_tolerancias(c, "out", {"O2:GBW": F(1, 10)}, WS,
                                    opamp={**P1, "por_opamp": {"O2": {"gbw": None, "polo2": None}}})
    with pytest.raises(EntradaInvalida, match=r"\[0, 1\)"):
        ST.monte_carlo_tolerancias(c, "out", {"O1:A0": F(1)}, WS, n=2, semilla=1, opamp=P1)
    with pytest.raises(EntradaInvalida, match="O9 no es un O"):
        SO.aplica_opamp(c, {**P1, "por_opamp": {"O9": {"a0": F(10)}}})
    with pytest.raises(EntradaInvalida, match="claves de"):
        SO.aplica_opamp(c, {**P1, "por_opamp": {"O1": {"zz": F(10)}}})
    with pytest.raises(EntradaInvalida, match="A0 > 0"):
        SO.aplica_opamp(c, {**P1, "por_opamp": {"O2": {"a0": F(0)}}})
