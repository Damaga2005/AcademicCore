# SPDX-License-Identifier: MIT
"""JFET de Sydney (`B`, `PB` de ngspice) en el motor y en la importación SPICE (2026-12-10).

Oráculo: **ngspice real** (modelo `jfet` de nivel 1 con `B ≠ 1`, el de la Universidad de Sydney).
El laboratorio importa la tarjeta, resuelve con su Newton y se comparan las tensiones de nudo en
saturación, triodo, modo inverso, canal P y autopolarización. Además: jacobiano analítico contra
diferencias finitas, `B = 1` igual a la ley cuadrática, rechazos y exportación.

Modo inverso (VDS < 0): el motor intercambia drenador y fuente, como ngspice. Antes la ley
cuadrática se evaluaba con VDS < 0 tal cual y no coincidía con λ ≠ 0 ni en saturación inversa;
`INVERSOS` es la regresión de ese defecto. Fuera del modelo: la corriente de la unión de puerta,
así que todos los casos tienen VGS y VGD en inversa. No prueba todo el
modelo: valida estos casos.
"""
from __future__ import annotations

import shutil
import sys
from decimal import Decimal as D
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuits import spice as SP
from academic_core.domain.circuits.circuits.spice_modelos import EntradaInvalida, aplica
from academic_core.domain.circuits.math.trig import make_context
from academic_core.domain.circuits.mna import jfet as J

sys.path.insert(0, str(Path(__file__).parent))
from test_circuits_spice_temperatura import _lab, _ngspice  # noqa: E402

_ng = pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está instalado")

CASOS = {
    "saturacion_n": ("t\nVDD d 0 12\nRD d dd 1k\nVG g 0 -0.8\nJ1 dd g 0 JN\n"
                     ".model JN NJF(VTO=-2 BETA=1e-3 LAMBDA=0.02 B=0.5 PB=0.8)\n.end", ["dd"]),
    "triodo_n": ("t\nVDD d 0 5\nRD d dd 10k\nVG g 0 -0.5\nJ1 dd g 0 JN\n"
                 ".model JN NJF(VTO=-2 BETA=1e-3 LAMBDA=0.01 B=1.5 PB=1.2)\n.end", ["dd"]),
    "inverso_n": ("t\nVDD d 0 -3\nRD d dd 2k\nVG g 0 -1\nJ1 dd g 0 JN\n"
                  ".model JN NJF(VTO=-2.5 BETA=5e-4 B=0.3)\n.end", ["dd"]),
    "saturacion_p": ("t\nVDD d 0 -12\nRD d dd 1k\nVG g 0 0.7\nJ1 dd g 0 JP\n"
                     ".model JP PJF(VTO=-2 BETA=1e-3 LAMBDA=0.02 B=0.7 PB=0.9)\n.end", ["dd"]),
    "autopolarizado_n": ("t\nVDD d 0 15\nRD d dd 2k\nJ1 dd 0 s JN\nRS s 0 500\n"
                         ".model JN NJF(VTO=-3 BETA=4e-4 LAMBDA=0.005 B=2 PB=0.6)\n.end",
                         ["dd", "s"]),
}

INVERSOS = {  # VGD < 0 (la unión de puerta no conduce); "sin B" es la ley cuadrática
    f"{nombre}{etq}": (f"t\nVDD d 0 {vdd}\nRD d dd {rd}\nVG g 0 {vg}\nJ1 dd g 0 JN\n"
                       f".model JN {tipo}(VTO=-2.5 BETA=5e-4 LAMBDA={lam}{b})\n.end", ["dd"])
    for nombre, vdd, vg, rd, lam, tipo in (
        ("sat_inversa_lambda_", "-12", "-4", "8k", "0.05", "NJF"),
        ("sat_inversa_", "-12", "-4", "8k", "0", "NJF"),
        ("triodo_inverso_lambda_", "-6", "-2.5", "1k", "0.03", "NJF"),
        ("sat_inversa_p_", "12", "4", "8k", "0.04", "PJF"))
    for etq, b in (("sin_b", ""), ("b06", " B=0.6 PB=0.9"), ("b18", " B=1.8"))
}
CASOS.update({f"inv_{k}": v for k, v in INVERSOS.items()})


@_ng
@pytest.mark.external
@pytest.mark.parametrize("caso", sorted(CASOS))
def test_punto_de_trabajo_coincide_con_ngspice(caso):
    net, nudos = CASOS[caso]
    lab, inf = _lab(net)
    ng = _ngspice(net, nudos)
    for n in nudos:
        # 1e-6 V: el residuo medido es ≤ 3e-8 V (GMIN de ngspice entre nudos y tierra)
        assert abs(lab[n] - ng[n]) < 1e-6, (caso, n, lab[n], ng[n])
    assert not any("desconocid" in a or "B =" in a for a in inf.avisos), inf.avisos


@_ng
@pytest.mark.external
def test_lo_exportado_con_b_simula_igual_en_ngspice():
    net, nudos = CASOS["autopolarizado_n"]
    c, _ = SP.parse_spice(net)
    texto = SP.genera_spice(c)
    assert "B=2" in texto and "PB=0.6" in texto
    a, b = _ngspice(net, nudos), _ngspice(texto, nudos)
    for n in nudos:
        assert abs(a[n] - b[n]) < 1e-6, (n, a, b)


def _p(pol="NCHAN", b=D("0.5"), pb=D("0.8")):
    return J.JFETParams(pol, D("4e-3"), D(2), D("0.02"), b, pb)


PUNTOS = [(D(10), D("-0.8"), D(0)), (D("0.3"), D("-0.5"), D(0)), (D("-0.4"), D("-0.6"), D(0)),
          (D("1.2"), D("-1.1"), D("0.1")), (D("-2"), D("-0.2"), D(0))]


@pytest.mark.parametrize("b", [D("0.3"), D("0.5"), D("1.7")])
@pytest.mark.parametrize("v", PUNTOS)
def test_jacobiano_contra_diferencias_finitas(b, v):
    ctx = make_context()
    p = _p(b=b)
    jac = J.jfet_jacobian(*v, p, ctx)
    h = D("1e-9")
    for k in range(3):
        mas = list(v)
        menos = list(v)
        mas[k] += h
        menos[k] -= h
        fd = (J.jfet_terminal_currents(*mas, p, ctx)[0]
              - J.jfet_terminal_currents(*menos, p, ctx)[0]) / (2 * h)
        # tolerancia relativa 1e-6: error O(h²) de la diferencia central, muy por debajo
        assert abs(fd - jac[0][k]) <= D("1e-6") * (abs(fd) + D("1e-12")), (k, fd, jac[0][k])
    idc, ig, is_ = J.jfet_terminal_currents(*v, p, ctx)
    assert ig == 0 and idc + is_ == 0


@pytest.mark.parametrize("v", PUNTOS)
def test_b_igual_a_1_es_la_ley_cuadratica(v):
    ctx = make_context()
    a = J.jfet_terminal_currents(*v, _p(b=D(1)), ctx)
    b = J.jfet_terminal_currents(*v, _p(b=None, pb=None), ctx)
    assert abs(a[0] - b[0]) < D("1e-25"), (a, b)


def test_continuidad_en_el_borde_de_saturacion():
    ctx = make_context()
    p = _p(b=D("0.4"))
    vgs = D("-0.7")
    vsat = vgs + p.Vp
    e = D("1e-12")
    a = J.jfet_terminal_currents(vsat - e, vgs, D(0), p, ctx)[0]
    b = J.jfet_terminal_currents(vsat + e, vgs, D(0), p, ctx)[0]
    assert abs(a - b) < D("1e-13")


def test_canal_p_es_el_espejo_del_n():
    ctx = make_context()
    n = J.jfet_terminal_currents(D(5), D("-0.6"), D(0), _p(), ctx)[0]
    p = J.jfet_terminal_currents(D(-5), D("0.6"), D(0), _p("PCHAN"), ctx)[0]
    assert abs(n + p) < D("1e-25") and n > 0


BASE = {"VTO": "-2", "BETA": "1e-3"}


def test_tarjeta_b_y_pb():
    p, _s, av = aplica("J", "J1", {"tipo": "NJF", "params": {**BASE, "B": "0.5", "PB": "0.7"}}, {})
    assert p["B"].to_base() == D("0.5") and p["Pb"].to_base() == D("0.7")
    assert not av, av
    p, _s, av = aplica("J", "J1", {"tipo": "NJF", "params": {**BASE, "B": "0.5"}}, {})
    assert p["Pb"].to_base() == D(1)  # PB de defecto de ngspice
    p, _s, av = aplica("J", "J1", {"tipo": "NJF", "params": {**BASE, "B": "1", "PB": "0.7"}}, {})
    assert "B" not in p and any("PB" in a for a in av)  # B = 1: PB solo dinámica


@pytest.mark.parametrize("extra", [{"B": "0"}, {"B": "-1"}, {"B": "0.5", "PB": "0"}])
def test_tarjeta_rechaza_b_y_pb_no_positivos(extra):
    with pytest.raises(EntradaInvalida):
        aplica("J", "J1", {"tipo": "NJF", "params": {**BASE, **extra}}, {})


def test_temperatura_con_b_que_el_motor_no_puede_representar_falla_cerrado():
    # Pb' = PB + Vp(TNOM) − Vp(T) = 0,1 + 2 − 2,58 < 0 (VTOTC = −10 mV/K, 58 K)
    with pytest.raises(EntradaInvalida):
        aplica("J", "J1", {"tipo": "NJF", "params": {**BASE, "B": "0.5", "PB": "0.1",
                                                      "VTOTC": "-0.01"}}, {}, temp_c=85)


def test_sensibilidad_con_b_falla_cerrado():
    from academic_core.domain.circuits.mna import sensitivity as S
    with pytest.raises(S._Undefined):
        S._jfet_partial("Idss", D(10), D("-0.8"), D(0), _p(), make_context())
