# SPDX-License-Identifier: MIT
"""L14 (2026-11-09, octava tanda): offset de DC de los op-amps
(`sintesis_opamp.offset_opamp`).

Oráculos **a mano** (no usan el MNA del motor), en racionales exactos. Convenio:
v+ efectiva = v+ + Vos; Ib+ e Ib− **entran** en el op-amp; Ib = (Ib+ + Ib−)/2 e
Ios = Ib+ − Ib−.

* no inversor (Rp en la entrada +, Rin de − a masa, Rf de la salida a −), O ideal:
  V = (1 + Rf/Rin)·(Vos − Ib+·Rp) + Ib−·Rf;
* el mismo con A0 finita: V = A0·(v+ − v−) y la KCL en −,
  −v−/Rin + (V − v−)/Rf = Ib−, resueltas por Cramer;
* dos etapas (no inversora y luego inversora): la de la primera se multiplica
  por −Rf2/Ri2 y se suma la de la segunda;
* peor caso: el máximo de |V| a mano en las 2^(3n) combinaciones de signos (no usa
  los coeficientes del motor).

No cubre: deriva térmica, saturación, slew rate, ruido.
"""

from __future__ import annotations

from fractions import Fraction as F
from itertools import product

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import sintesis_opamp as SO
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.units import parse_quantity as q


def no_inversor(rp, rin, rf, vin="1 V"):
    c = Circuit("ni")
    c.add(Component("V1", "V", q(vin), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q(f"{rp} ohm"), {"1": "in", "2": "p"}))
    c.add(Component("O1", "O", None, {"+": "p", "-": "m", "o": "out"}))
    c.add(Component("R2", "R", q(f"{rin} ohm"), {"1": "m", "2": "0"}))
    c.add(Component("R3", "R", q(f"{rf} ohm"), {"1": "out", "2": "m"}))
    return c


def v_ni(rp, rin, rf, vos, ibp, ibm):
    rp, rin, rf = F(rp), F(rin), F(rf)
    return (1 + rf / rin) * (vos - ibp * rp) + ibm * rf


def _ib(ib, ios):
    return ib + ios / 2, ib - ios / 2


CASOS = [(2000, 1000, 9000), (900, 1000, 9000), (470, 100, 4700), (1, 3300, 3300)]


@pytest.mark.parametrize("rp,rin,rf", CASOS)
def test_no_inversor_ideal_a_mano(rp, rin, rf):
    r = SO.offset_opamp(no_inversor(rp, rin, rf), "out", vos=F(1, 1000), ib=F(1, 10 ** 7),
                        ios=F(1, 10 ** 8))
    # coeficientes: ∂V/∂Vos, ∂V/∂Ib, ∂V/∂Ios por las derivadas de la fórmula
    gp, gm = -(1 + F(rf, rin)) * rp, F(rf)
    assert r.coeficientes[("O1", "vos")] == 1 + F(rf, rin)
    assert r.coeficientes[("O1", "ib")] == gp + gm
    assert r.coeficientes[("O1", "ios")] == (gp - gm) / 2
    # peor caso contra las 8 combinaciones a mano
    peor = max(abs(v_ni(rp, rin, rf, sv * F(1, 1000), *_ib(si * F(1, 10 ** 7), so * F(1, 10 ** 8))))
               for sv, si, so in product((-1, 1), repeat=3))
    assert r.peor == peor


def test_compensacion_rp_igual_a_rin_paralelo_rf():
    """Con Rp = Rin‖Rf la Ib se cancela (clásico): ∂V/∂Ib = 0 y queda Ios·Rf."""
    rin, rf = 1000, 9000
    rp = F(rin * rf, rin + rf)                         # 900
    r = SO.offset_opamp(no_inversor(rp, rin, rf), "out", ib=F(1, 10 ** 6))
    assert r.coeficientes[("O1", "ib")] == 0
    assert r.coeficientes[("O1", "ios")] == -rf
    assert r.peor == 0                                 # solo Ib (Vos = Ios = 0)


def test_la_senal_no_cuenta():
    a = SO.offset_opamp(no_inversor(2000, 1000, 9000, "1 V"), "out", vos=F(1, 1000))
    b = SO.offset_opamp(no_inversor(2000, 1000, 9000, "7 V"), "out", vos=F(1, 1000))
    assert a.coeficientes == b.coeficientes and a.peor == b.peor == F(1, 100)
    c = no_inversor(2000, 1000, 9000)
    c.add(Component("I1", "I", q("1 mA"), {"+": "0", "-": "m"}))       # fuente I de señal
    assert SO.offset_opamp(c, "out", vos=F(1, 1000)).peor == F(1, 100)


@pytest.mark.parametrize("a0", [F(1000), F(200000), F(37)])
def test_no_inversor_con_a0_finita_por_cramer(a0):
    rp, rin, rf = F(2000), F(1000), F(9000)
    vos, ib, ios = F(1, 1000), F(1, 10 ** 7), F(3, 10 ** 8)

    def v(vo, bp, bm):
        # incógnitas (V, v−): V − A0·(vp − v−) = 0 con vp = vo − bp·Rp → V + A0·v− = A0·vp
        #                     V/Rf − v−(1/Rin + 1/Rf) = bm
        vp = vo - bp * rp
        a11, a12, b1 = F(1), a0, a0 * vp
        a21, a22, b2 = 1 / rf, -(1 / rin + 1 / rf), bm
        det = a11 * a22 - a12 * a21
        return (b1 * a22 - a12 * b2) / det
    for gbw in (None, F(10 ** 6), F(3 * 10 ** 6)):              # A0/GBW no decimal: igual en DC
        opamp = (a0, gbw)
        r = SO.offset_opamp(no_inversor(rp, rin, rf), "out", vos=vos, ib=ib, ios=ios, opamp=opamp)
        gp, gm = v(0, 1, 0), v(0, 0, 1)
        assert r.coeficientes[("O1", "vos")] == v(1, 0, 0)
        assert r.coeficientes[("O1", "ib")] == gp + gm
        assert r.coeficientes[("O1", "ios")] == (gp - gm) / 2
        peor = max(abs(v(sv * vos, *_ib(si * ib, so * ios)))
                   for sv, si, so in product((-1, 1), repeat=3))
        assert r.peor == peor
    ideal = SO.offset_opamp(no_inversor(rp, rin, rf), "out", vos=vos)
    assert abs(r.coeficientes[("O1", "vos")]) < abs(ideal.coeficientes[("O1", "vos")])


def dos_etapas():
    c = no_inversor(2000, 1000, 9000)            # O1: salida «out» → aquí «v1»
    c2 = Circuit("dos")
    for comp in c.components:
        pins = {k: ("v1" if n == "out" else n) for k, n in comp.pins.items()}
        c2.add(Component(comp.ref, comp.type, comp.value, pins))
    c2.add(Component("R4", "R", q("1 kohm"), {"1": "v1", "2": "m2"}))   # Ri2
    c2.add(Component("R5", "R", q("4.7 kohm"), {"1": "out", "2": "m2"}))  # Rf2
    c2.add(Component("R6", "R", q("820 ohm"), {"1": "p2", "2": "0"}))    # Rp2
    c2.add(Component("O2", "O", None, {"+": "p2", "-": "m2", "o": "out"}))
    return c2


def _v_dos(o1, o2):
    """o_i = (Vos, Ib+, Ib−). Segunda etapa: KCL en m2 = v+2 (ideal):
    (v1 − v)/Ri2 + (V − v)/Rf2 = Ib2−, v = Vos2 − Ib2+·Rp2."""
    ri2, rf2, rp2 = F(1000), F(4700), F(820)
    v1 = v_ni(2000, 1000, 9000, *o1)
    vm = o2[0] - o2[1] * rp2
    return rf2 * (o2[2] - (v1 - vm) / ri2) + vm


def test_dos_etapas_por_opamp_a_mano():
    po = {"O2": {"vos": F(5, 10 ** 4), "ios": F(0)}}
    r = SO.offset_opamp(dos_etapas(), "out", vos=F(1, 1000), ib=F(1, 10 ** 7), ios=F(2, 10 ** 8),
                        por_opamp=po)
    vals = {"O1": (F(1, 1000), F(1, 10 ** 7), F(2, 10 ** 8)),
            "O2": (F(5, 10 ** 4), F(1, 10 ** 7), F(0))}
    peor = F(0)
    for sg in product((-1, 1), repeat=6):
        o = []
        for k, ref in enumerate(("O1", "O2")):
            vv, bb, oo = vals[ref]
            o.append((sg[3 * k] * vv, *_ib(sg[3 * k + 1] * bb, sg[3 * k + 2] * oo)))
        v = _v_dos(*o)
        peor = max(peor, abs(v))
        signos = {(ref, kk): sg[3 * k + j] for k, ref in enumerate(("O1", "O2"))
                  for j, kk in enumerate(("vos", "ib", "ios"))}
        assert r.salida_con(signos) == v                    # cada combinación, exacta
    assert r.peor == peor
    assert r.coeficientes[("O1", "vos")] == F(-47, 10) * 10   # la del O1, por −Rf2/Ri2
    assert r.valores[("O2", "vos")] == F(5, 10 ** 4)


def test_integrador_sin_camino_de_dc_se_rehusa():
    c = Circuit("int")
    c.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "m"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "out", "2": "m"}))
    c.add(Component("O1", "O", None, {"+": "0", "-": "m", "o": "out"}))
    with pytest.raises(EntradaInvalida, match="sin camino de DC"):
        SO.offset_opamp(c, "out", vos=F(1, 1000))
    # con una R en paralelo con la C sí hay DC: V = Vos·(1 + Rf/R1)
    c.add(Component("R2", "R", q("10 kohm"), {"1": "out", "2": "m"}))
    assert SO.offset_opamp(c, "out", vos=F(1, 1000)).peor == F(11, 1000)


def test_entradas_invalidas():
    c = no_inversor(2000, 1000, 9000)
    with pytest.raises(EntradaInvalida, match="≥ 0"):
        SO.offset_opamp(c, "out", vos=F(-1, 1000))
    with pytest.raises(EntradaInvalida, match="float"):
        SO.offset_opamp(c, "out", vos=0.001)
    with pytest.raises(EntradaInvalida, match="no es decimal finito"):
        SO.offset_opamp(c, "out", vos=F(1, 3))
    with pytest.raises(EntradaInvalida, match="O2 no es un O"):
        SO.offset_opamp(c, "out", por_opamp={"O2": {"vos": F(1)}})
    with pytest.raises(EntradaInvalida, match="claves de"):
        SO.offset_opamp(c, "out", por_opamp={"O1": {"a0": F(1)}})
    sin = Circuit("r")
    sin.add(Component("V1", "V", q("1 V"), {"+": "a", "-": "0"}))
    sin.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "0"}))
    with pytest.raises(EntradaInvalida, match="no tiene op-amps"):
        SO.offset_opamp(sin, "a", vos=F(1, 1000))
    c2 = no_inversor(2000, 1000, 9000)
    c2.add(Component("R9", "R", q("1 kohm"), {"1": "O1_os", "2": "0"}))
    with pytest.raises(EntradaInvalida, match="ya existe"):
        SO.offset_opamp(c2, "out", vos=F(1, 1000))


# --- decimotercera tanda: deriva térmica -------------------------------------
# Con deriva lineal x(T) = x₀ + tc·(T − T₀), |T − T₀| ≤ ΔT, el máximo de |x| es
# x₀ + |tc|·ΔT; el peor caso a mano recorre las combinaciones de signos de x en
# su rango (no usa los coeficientes del motor).

def test_deriva_termica_no_inversor_a_mano():
    rp, rin, rf = 2000, 1000, 9000
    vos, tcv, ib, tci, dt = F(1, 1000), F(5, 10 ** 6), F(1, 10 ** 7), F(-2, 10 ** 9), F(50)
    r = SO.offset_opamp(no_inversor(rp, rin, rf), "out", vos=vos, ib=ib, tc_vos=tcv,
                        tc_ib=tci, delta_t=dt)
    vmax, imax = vos + abs(tcv) * dt, ib + abs(tci) * dt
    assert r.valores[("O1", "vos")] == vmax and r.valores[("O1", "ib")] == imax
    peor = max(abs(v_ni(rp, rin, rf, sv * vmax, *_ib(si * imax, F(0))))
               for sv, si in product((-1, 1), repeat=2))
    assert r.peor == peor
    # sin ΔT no cambia nada; con ΔT el peor caso crece
    r0 = SO.offset_opamp(no_inversor(rp, rin, rf), "out", vos=vos, ib=ib, tc_vos=tcv,
                         tc_ib=tci)
    assert r0.peor < r.peor
    assert r0.peor == SO.offset_opamp(no_inversor(rp, rin, rf), "out", vos=vos, ib=ib).peor


def test_deriva_por_opamp_y_entradas():
    po = {"O2": {"tc_vos": F(1, 10 ** 5)}}
    r = SO.offset_opamp(dos_etapas(), "out", vos=F(1, 1000), tc_vos=F(2, 10 ** 6),
                        delta_t=F(25), por_opamp=po)
    assert r.valores[("O1", "vos")] == F(1, 1000) + F(2, 10 ** 6) * 25
    assert r.valores[("O2", "vos")] == F(1, 1000) + F(1, 10 ** 5) * 25
    with pytest.raises(EntradaInvalida, match="delta_t ≥ 0"):
        SO.offset_opamp(dos_etapas(), "out", vos=F(1, 1000), delta_t=F(-1))
    with pytest.raises(EntradaInvalida, match="claves de"):
        SO.offset_opamp(dos_etapas(), "out", por_opamp={"O1": {"tc_x": F(1)}})
