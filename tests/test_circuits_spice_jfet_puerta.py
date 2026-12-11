# SPDX-License-Identifier: MIT
"""Uniones de puerta del JFET (`IS` de ngspice) en el motor y en la importación SPICE (2026-12-10).

Oráculo: **ngspice real**. Antes el motor no tenía corriente de puerta y la importación solo
avisaba de `IS`. Ahora la importación da `Is·AREA`, `N = 1` y el Vt del JFET. Ese Vt se ha medido
en ngspice 42: kT/q con las constantes CODATA 2014. Se comparan las tensiones de nudo con la puerta
en directa (también en modo inverso), con AREA, con canal P y Sydney, y con `.temp` (EG/XTI por
defecto y explícitos, TNOM). Además: jacobiano completo contra diferencias finitas y KCL.
No prueba todo el modelo: valida estos casos.

Medido y fijado aquí: ngspice 42 ignora `N` en el JFET, y sin `XTI` no aplica ese término.
Residuo medido ≤ 1e-8 V; la tolerancia es 1e-6 V.
"""
from __future__ import annotations

import shutil
import sys
from decimal import Decimal as D
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuits import spice as SP
from academic_core.domain.circuits.circuits.spice_modelos import (
    VT_JFET_TNOM, EntradaInvalida, aplica)
from academic_core.domain.circuits.math.trig import make_context
from academic_core.domain.circuits.mna import jfet as J

sys.path.insert(0, str(Path(__file__).parent))
from test_circuits_spice_temperatura import _lab, _ngspice  # noqa: E402

_ng = pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está instalado")

_POL = "t\nVDD d 0 10\nRD d dd 1k\nVG g x 2\nRG x 0 10k\nJ1 dd g 0 JN{inst}\n"
CASOS = {
    # puerta en directa en modo inverso (antes el motor difería en voltios)
    "inverso_vgd_directa": ("t\nVDD d 0 -12\nRD d dd 1k\nVG g 0 -0.2\nJ1 dd g 0 JN\n"
                            ".model JN NJF(VTO=-2.5 BETA=5e-4 LAMBDA=0.05)\n.end", ["dd"]),
    "inverso_vgd_directa_2": ("t\nVDD d 0 -12\nRD d dd 1k\nVG g 0 -1.5\nJ1 dd g 0 JN\n"
                              ".model JN NJF(VTO=-2.5 BETA=5e-4)\n.end", ["dd"]),
    "vgs_directa": (_POL.format(inst="") + ".model JN NJF(VTO=-2 BETA=1e-3 IS=1e-12)\n.end",
                    ["dd", "g"]),
    "vgs_directa_area": (_POL.format(inst=" 3") + ".model JN NJF(VTO=-2 BETA=1e-3 IS=1e-12)\n.end",
                         ["dd", "g"]),
    "canal_p_sydney": ("t\nVDD d 0 -10\nRD d dd 1k\nVG g x -1.5\nRG x 0 1k\nJ1 dd g 0 JP\n"
                       ".model JP PJF(VTO=-2 BETA=1e-3 IS=1e-13 B=0.6)\n.end", ["dd", "g"]),
    "n_ignorado_por_ngspice": (_POL.format(inst="") + ".model JN NJF(VTO=-2 BETA=1e-3 IS=1e-12 N=2)\n"
                               ".end", ["dd", "g"]),
}
for _t in ("-40", "85", "150"):
    for _etq, _extra in (("defecto", ""), ("eg_xti", " EG=1.2 XTI=2"), ("tnom50", " TNOM=50"),
                         ("xti3", " XTI=3")):
        CASOS[f"temp_{_t}_{_etq}"] = (
            _POL.format(inst="") + f".model JN NJF(VTO=-2 BETA=1e-3 IS=1e-12{_extra})\n"
            f".temp {_t}\n.end", ["dd", "g"])


@_ng
@pytest.mark.external
@pytest.mark.parametrize("caso", sorted(CASOS))
def test_punto_de_trabajo_coincide_con_ngspice(caso):
    net, nudos = CASOS[caso]
    lab, _inf = _lab(net)
    ng = _ngspice(net, nudos)
    for n in nudos:
        assert abs(lab[n] - ng[n]) < 1e-6, (caso, n, lab[n], ng[n])


@_ng
@pytest.mark.external
def test_lo_exportado_con_is_simula_igual_en_ngspice():
    net, nudos = CASOS["vgs_directa_area"]
    c, _ = SP.parse_spice(net)
    texto = SP.genera_spice(c)
    assert "IS=" in texto.upper()
    a, b = _ngspice(net, nudos), _ngspice(texto, nudos)
    for n in nudos:
        assert abs(a[n] - b[n]) < 1e-6, (n, a, b)


def test_vt_del_jfet_es_el_medido_en_ngspice():
    # 0,02586491700 V: invertido de I(VG) y V(G) impresos por ngspice 42 con 15 cifras
    assert abs(VT_JFET_TNOM - D("0.0258649170071574")) < D("1e-15")


def _p(pol="NCHAN", b=None, pb=None):
    return J.JFETParams(pol, D("4e-3"), D(2), D("0.02"), b, pb, D("1e-12"), D("1.5"), D("0.025"))


PUNTOS = [(D(5), D("0.6"), D(0)), (D("0.3"), D("0.55"), D(0)), (D("-0.4"), D("-0.6"), D(0)),
          (D("-0.3"), D("0.2"), D(0)), (D(5), D("-1"), D(0))]


@pytest.mark.parametrize("pol", ["NCHAN", "PCHAN"])
@pytest.mark.parametrize("b", [None, D("0.6")])
@pytest.mark.parametrize("v", PUNTOS)
def test_jacobiano_completo_contra_diferencias_finitas_y_kcl(pol, b, v):
    ctx = make_context()
    if pol == "PCHAN":
        v = tuple(-x for x in v)
    p = _p(pol, b, D("0.8") if b is not None else None)
    jac = J.jfet_jacobian(*v, p, ctx)
    h = D("1e-9")
    for k in range(3):
        mas, menos = list(v), list(v)
        mas[k] += h
        menos[k] -= h
        im, il = J.jfet_terminal_currents(*mas, p, ctx), J.jfet_terminal_currents(*menos, p, ctx)
        for fila in range(3):
            fd = (im[fila] - il[fila]) / (2 * h)
            # 1e-6 relativo: error O(h²) de la diferencia central
            assert abs(fd - jac[fila][k]) <= D("1e-6") * (abs(fd) + D("1e-12")), (fila, k, fd, jac)
    i = J.jfet_terminal_currents(*v, p, ctx)
    assert abs(sum(i)) < D("1e-24")
    for fila in jac:
        assert abs(sum(fila)) < D("1e-20")


def test_sin_is_la_puerta_no_conduce():
    ctx = make_context()
    p = J.JFETParams("NCHAN", D("4e-3"), D(2), D("0.02"))
    assert J.jfet_terminal_currents(D(5), D("0.7"), D(0), p, ctx)[1] == 0
    assert J.jfet_jacobian(D(5), D("0.7"), D(0), p, ctx)[1] == (0, 0, 0)


def test_extraccion_exige_is_n_vt_juntos():
    from academic_core.domain.circuits.circuit import Component
    from academic_core.domain.circuits.mna.errors import InvalidCircuitError
    from academic_core.domain.circuits.circuits.spice_modelos import _q
    q = lambda v, u: _q(D(v), u)  # noqa: E731
    base = {"polarity": "NCHAN", "Idss": q("4e-3", "A"), "Vp": q("2", "V"),
            "Lambda": q("0", "1/V")}
    def comp(**extra):
        return Component(ref="J1", type="J", value=None, pins={"D": "d", "G": "g", "S": "s"},
                         parameters={**base, **extra})
    ok = J.extract_jfet_params(comp(Is=q("1e-14", "A"), N=q("1", "1"), Vt=q("0.025", "V")))
    assert ok.Is == D("1e-14")
    for malo in ({"Is": q("1e-14", "A")}, {"Is": q("1e-14", "A"), "N": q("1", "1")},
                 {"Is": q("-1e-14", "A"), "N": q("1", "1"), "Vt": q("0.025", "V")},
                 {"Is": q("1e-14", "A"), "N": q("0", "1"), "Vt": q("0.025", "V")}):
        with pytest.raises(InvalidCircuitError):
            J.extract_jfet_params(comp(**malo))


BASE = {"VTO": "-2", "BETA": "1e-3"}


def test_tarjeta_da_is_por_area_y_vt_del_jfet():
    p, _s, av = aplica("J", "J1", {"tipo": "NJF", "params": {**BASE}}, {"AREA": "2"})
    assert p["Is"].to_base() == D("2e-14") and p["N"].to_base() == 1
    assert p["Vt"].to_base() == VT_JFET_TNOM
    assert not any("IS" in a for a in av), av
    _p2, _s, av = aplica("J", "J1", {"tipo": "NJF", "params": {**BASE, "N": "2"}}, {})
    assert any("N:" in a and "ignora" in a for a in av)
    with pytest.raises(EntradaInvalida):
        aplica("J", "J1", {"tipo": "NJF", "params": {**BASE, "IS": "0"}}, {})


def test_temperatura_que_deja_vto_positivo_falla_cerrado():
    # VTO(85 °C) = −2 + 0,05·58 > 0: ya no es un JFET de vaciamiento (los coeficientes
    # del canal se escalan desde el 2026-12-11: tests/test_circuits_spice_jfet_temperatura.py)
    with pytest.raises(EntradaInvalida):
        aplica("J", "J1", {"tipo": "NJF", "params": {**BASE, "VTOTC": "0.05"}}, {}, temp_c=85)


def test_sensibilidad_con_is_falla_cerrado():
    from academic_core.domain.circuits.mna import sensitivity as S
    with pytest.raises(S._Undefined):
        S._jfet_partial("Idss", D(10), D("-0.8"), D(0), _p(), make_context())
