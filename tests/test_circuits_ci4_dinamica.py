# SPDX-License-Identifier: MIT
"""CI-4 §7.3: la parte dinámica de las tarjetas `.MODEL` importadas en el AC.

Oráculo independiente: la forma cerrada escrita aquí en `float` (capacidad de
unión de SPICE, difusión TT·gd, divisor RC) con el punto de trabajo del motor.
El contraste con simuladores reales está en `test_circuits_ci4_dinamica_real.py`.

Qué **no** se prueba aquí (ni se ha hecho): el transitorio con cargas no
lineales; la dinámica de las piezas del editor o de la biblioteca `.lib`.
"""

from __future__ import annotations

import cmath
import math

import pytest

from academic_core.domain.circuits.ac import capacidades as CAP
from academic_core.domain.circuits.ac.small_signal import solve_small_signal_ac
from academic_core.domain.circuits.circuits import spice as SP
from academic_core.domain.circuits.circuits import spice_modelos as SM
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida


def _cj(c0, v, vj, m, fc):
    if v < fc * vj:
        return c0 * (1 - v / vj) ** (-m)
    return c0 / (1 - fc) ** (1 + m) * (1 - fc * (1 + m) + m * v / vj)


def _ac(net, f):
    c, inf = SP.parse_spice(net)
    r = solve_small_signal_ac(c, f)
    assert r.status.name == "SOLVED", r.diagnostics
    return c, inf, r


def _v(r, nudo):
    v = r.voltage_of(nudo)
    return complex(float(v.re), float(v.im))


@pytest.mark.parametrize("vdc", ["0.6", "-5", "0.3"])
@pytest.mark.parametrize("f", [1e3, 1e6, 1e8])
def test_diodo_union_y_difusion_contra_forma_cerrada(vdc, f):
    net = (f"d\nV1 1 0 DC {vdc} AC 1\nR1 1 2 1k\nD1 2 0 DM AREA=2\n"
           ".model DM D(IS=1e-14 N=1.2 CJO=5p VJ=0.8 M=0.4 TT=10n FC=0.5)\n.end\n")
    c, inf, r = _ac(net, f"{f} Hz")
    assert any("entran en el AC" in a for a in inf.avisos)
    dp = r.diode_parameters[0]
    vd, gd = float(dp.v_d0), float(dp.g_d)
    cap = _cj(10e-12, vd, 0.8, 0.4, 0.5) + 10e-9 * gd
    zd = 1 / (gd + 2j * math.pi * f * cap)
    esperado = zd / (1e3 + zd)
    assert _v(r, "2") == pytest.approx(esperado, rel=1e-9, abs=1e-15)
    assert r.kcl_max_residual < 1e-30
    # la corriente del diodo lleva la capacitiva
    i = r.current_of("D1")
    assert complex(float(i.re), float(i.im)) == pytest.approx(esperado / zd, rel=1e-9)


def test_sin_dinamica_el_ac_no_cambia():
    base = "d\nV1 1 0 DC 0.6 AC 1\nR1 1 2 1k\nD1 2 0 DM\n.model DM D(IS=1e-14{})\n.end\n"
    c0, _, r0 = _ac(base.format(""), "1 MHz")
    _c1, _, r1 = _ac(base.format(" CJO=0 TT=0"), "1 MHz")
    assert "dinamica" not in next(x for x in c0.components if x.ref == "D1").metadata
    assert "capacidades" not in r0.provenance and "capacidades" not in r1.provenance
    assert _v(r0, "2") == _v(r1, "2")


def test_union_tramo_lineal_y_continuidad_en_fc():
    from decimal import Decimal as D
    c0, vj, m, fc = D("1e-12"), D("0.7"), D("0.5"), D("0.5")
    v = fc * vj
    izq = CAP.union(c0, v - D("1e-12"), vj, m, fc)
    der = CAP.union(c0, v, vj, m, fc)
    assert abs(izq - der) / der < D("1e-9")
    assert float(CAP.union(c0, D("2"), vj, m, fc)) == pytest.approx(
        _cj(1e-12, 2.0, 0.7, 0.5, 0.5), rel=1e-12)
    assert CAP.union(D(0), D(5), vj, m, fc) == 0


def test_bjt_cbe_cbc_y_sustrato_contra_forma_cerrada():
    """Emisor común, C y E a tierra en AC: Y en la base = gπ + jω(Cbe + Cbc); la del
    colector se mide por su corriente."""
    net = ("q\nVB b 0 DC 0.65 AC 1\nVC c 0 DC 5\nQ1 c b 0 QN\n"
           ".model QN NPN(IS=1e-15 BF=100 BR=2 CJE=2p VJE=0.7 MJE=0.35 CJC=1p VJC=0.6 "
           "MJC=0.4 TF=0.4n TR=20n CJS=3p VJS=0.7 MJS=0.3)\n.end\n")
    c, _, r = _ac(net, "10 MHz")
    bp = r.bjt_parameters[0]
    vbe, vbc, vc = float(bp.v_be0), float(bp.v_b0 - bp.v_c0), float(bp.v_c0)
    gf, gr = float(bp.g_F), float(bp.g_R)
    cbe = _cj(2e-12, vbe, 0.7, 0.35, 0.5) + 0.4e-9 * gf
    cbc = _cj(1e-12, vbc, 0.6, 0.4, 0.5) + 20e-9 * gr
    w = 2 * math.pi * 1e7
    ib = r.current_of("Q1:B")
    ib = complex(float(ib.re), float(ib.im))
    jac_bb = float(bp.jacobian[1][1])
    assert ib == pytest.approx(jac_bb + 1j * w * (cbe + cbc), rel=1e-9)
    caps = {(a, b): float(x) for _r, a, b, x in
            [(x[0], x[1], x[2], x[3]) for x in r.provenance["capacidades"]]}
    assert caps[("C", "0")] == pytest.approx(3e-12 * (1 + vc / 0.7) ** -0.3, rel=1e-12)
    # KCL del propio transistor (CJS no lleva corriente: C está a tierra en AC)
    tot = sum(complex(float(r.current_of(f"Q1:{p}").re), float(r.current_of(f"Q1:{p}").im))
              for p in "BCE")
    assert abs(tot) < 1e-12 * abs(ib)


def test_mos_solapes_escalan_con_w_y_l():
    net = ("m\nVG g 0 DC 3 AC 1\nVD d 0 DC 5\nM1 d g 0 0 NM W=20u L=2u\n"
           ".model NM NMOS(LEVEL=1 KP=50u VTO=1 CGSO=1n CGDO=2n CGBO=3n CBD=1p CBS=2p PB=0.8 "
           "MJ=0.5)\n.end\n")
    c, _, r = _ac(net, "1 MHz")
    caps = {(x[1], x[2]): float(x[3]) for x in r.provenance["capacidades"]}
    assert caps[("G", "S")] == pytest.approx(20e-6 * 1e-9, rel=1e-12)
    assert caps[("G", "D")] == pytest.approx(20e-6 * 2e-9, rel=1e-12)
    assert caps[("G", "B")] == pytest.approx(2e-6 * 3e-9, rel=1e-12)
    assert caps[("B", "D")] == pytest.approx(1e-12 * (1 + 5 / 0.8) ** -0.5, rel=1e-12)
    w = 2 * math.pi * 1e6
    ig = r.current_of("M1:G")
    # puerta: solo capacidades (G–S, G–B a tierra en AC; G–D con D a tierra en AC)
    assert complex(float(ig.re), float(ig.im)) == pytest.approx(
        1j * w * (20e-15 + 40e-15 + 6e-15), rel=1e-9)


def test_jfet_cgs_cgd():
    net = ("j\nVG g 0 DC -1 AC 1\nVD d 0 DC 10\nJ1 d g 0 JN AREA=2\n"
           ".model JN NJF(BETA=1m VTO=-2.5 CGS=3p CGD=1p PB=0.9 M=0.45)\n.end\n")
    c, _, r = _ac(net, "1 MHz")
    caps = {(x[1], x[2]): float(x[3]) for x in r.provenance["capacidades"]}
    assert caps[("G", "S")] == pytest.approx(6e-12 * (1 + 1 / 0.9) ** -0.45, rel=1e-12)
    assert caps[("G", "D")] == pytest.approx(2e-12 * (1 + 11 / 0.9) ** -0.45, rel=1e-12)


@pytest.mark.parametrize("tarjeta,motivo", [
    ("NPN(IS=1e-15 CJC=1p XCJC=0.5 RB=100)", "XCJC"),
])
def test_lo_que_no_se_modela_no_se_importa_y_se_dice(tarjeta, motivo):
    c, inf = SP.parse_spice(f"q\nVB b 0 DC 0.65 AC 1\nVC c 0 DC 5\nQ1 c b 0 QN\n"
                            f".model QN {tarjeta}\n.end\n")
    q1 = next(x for x in c.components if x.ref == "Q1")
    assert "dinamica" not in q1.metadata
    assert any("parte dinámica no importada" in a and motivo in a for a in inf.avisos)


def test_xtf_se_importa():
    """Desde 2026-12-26 entra también en alterna (contra ngspice: `test_circuits_uniones_ngspice.py`)."""
    c, inf = SP.parse_spice("q\nVB b 0 DC 0.65 AC 1\nVC c 0 DC 5\nQ1 c b 0 QN\n.model QN NPN(IS=1e-15 TF=1n XTF=2)\n.end\n")
    q1 = next(x for x in c.components if x.ref == "Q1")
    assert q1.parameters["Xtf"].value == 2
    assert not any("no importada" in a for a in inf.avisos)


def test_mos_con_tox_importa_meyer_y_dinamica():
    from decimal import Decimal

    # desde 2026-12-15 el TOX de nivel 1 entra (Meyer en transitorio y AC):
    # la dinamica se importa y el Tox queda en los parametros del motor
    c, inf = SP.parse_spice("m\nVG g 0 DC 3\nVD d 0 DC 5\nM1 d g 0 0 NM\n"
                            ".model NM NMOS(LEVEL=1 KP=50u VTO=1 TOX=20n CGSO=1n)\n.end\n")
    m1 = next(x for x in c.components if x.ref == "M1")
    assert "dinamica" in m1.metadata
    assert m1.parameters["Tox"].to_base() == Decimal("2e-8")


def test_valores_imposibles_fallan_cerrado():
    with pytest.raises(EntradaInvalida):
        SM.dinamica("D", "D1", {"tipo": "D", "params": {"CJO": "1p", "VJ": "0"}}, {})
    with pytest.raises(EntradaInvalida):
        SM.dinamica("D", "D1", {"tipo": "D", "params": {"CJO": "1p", "FC": "1"}}, {})
    c, inf = SP.parse_spice("d\nV1 1 0 DC 1\nR1 1 2 1k\nD1 2 0 DM\n"
                            ".model DM D(IS=1e-14 CJO=-1p)\n.end\n")
    assert any("parte dinámica no importada" in a for a in inf.avisos)


def test_alias_de_ngspice():
    din, _ = SM.dinamica("D", "D1", {"tipo": "D", "params": {"CJ0": "2p", "MJ": "0.3",
                                                            "PB": "0.6"}}, {"AREA": "3"})
    assert float(din["CJ0"]) == pytest.approx(6e-12, rel=1e-15)
    assert (din["VJ"], din["M"], din["TT"], din["FC"]) == ("0.6", "0.3", "0", "0.5")


def test_la_dinamica_se_conserva_al_guardar_el_circuito():
    from academic_core.domain.circuits.circuit import Circuit
    c, _ = SP.parse_spice("d\nV1 1 0 DC 0.6 AC 1\nR1 1 2 1k\nD1 2 0 DM\n"
                          ".model DM D(IS=1e-14 CJO=5p TT=10n)\n.end\n")
    c2 = Circuit.from_storage(c.to_storage(), c.name)
    antes, despues = solve_small_signal_ac(c, "1 MHz"), solve_small_signal_ac(c2, "1 MHz")
    assert "capacidades" in despues.provenance
    assert _v(antes, "2") == _v(despues, "2")
