# SPDX-License-Identifier: MIT
"""Coeficientes térmicos de las resistencias parásitas con `.temp` (2026-12-11).

Antes, con `.temp`, `TRS1`/`TRS2` del diodo se guardaban como «sin efecto en DC» y
`TRB`, `TRC`, `TRE` y `TRM` del BJT como desconocidos. Ninguno entraba, aunque ngspice sí
los aplica. Ahora la importación escala cada resistencia en serie (y `Rbm`) con
R(T) = R·(1 + TR1·ΔT + TR2·ΔT²), ΔT = T − TNOM. La regla se midió con ngspice 42: coincide en
todos los casos de abajo.

Oráculo independiente: **ngspice 42 real**, con `gmin=1e-30` (el motor no tiene GMIN).
Residuo medido ≤ 7e-12 V; la tolerancia es 1e-9 V. El control (los mismos circuitos sin
coeficientes, en ngspice) difiere > 1e-3 V, así que la prueba distingue el efecto.

Valida estos circuitos, no todo ngspice. No hay ejercicio oficial con estos coeficientes.
"""

from __future__ import annotations

import re
import shutil
import sys
from decimal import Decimal as D
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.spice_modelos import aplica

sys.path.insert(0, str(Path(__file__).parent))
from test_circuits_spice_temperatura import _lab, _ngspice  # noqa: E402

_ng = pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está instalado")

_D = ("t\nV1 in 0 DC 5\nR1 in a 100\nD1 a 0 DM\n.model DM D(IS=1e-14 N=1.1 RS=20 {c})\n"
      ".options gmin=1e-30\n.temp {t}\n.end\n", ["a"])
_Q = ("t\nVCC vcc 0 DC 10\nRC vcc c 2k\nRB vcc b 200k\nQ1 c b e QN\nRE e 0 100\n"
      ".model QN NPN(IS=1e-15 BF=100 RB=5k RBM=50 IRB=1e-5 RC=50 RE=20 {c})\n"
      ".options gmin=1e-30\n.temp {t}\n.end\n", ["b", "c", "e"])

CASOS = {
    "diodo_trs1_trs2": (_D, "TRS1=5e-3 TRS2=1e-5"),
    "diodo_alias_trs": (_D, "TRS=5e-3"),
    "diodo_tnom_50": (_D, "TRS1=5e-3 TNOM=50"),
    "bjt_trb": (_Q, "TRB1=4e-3 TRB2=1e-5"),
    "bjt_alias_trb": (_Q, "TRB=4e-3"),
    "bjt_trc_tre": (_Q, "TRC1=6e-3 TRE1=3e-3 TRE2=2e-5"),
    "bjt_trm": (_Q, "TRM1=8e-3 TRM2=-1e-5"),
}


@_ng
@pytest.mark.external
@pytest.mark.parametrize("temp", ["-40", "85", "150"])
@pytest.mark.parametrize("caso", sorted(CASOS))
def test_coincide_con_ngspice(caso, temp):
    (plantilla, nudos), coef = CASOS[caso]
    net = plantilla.format(c=coef, t=temp)
    v, inf = _lab(net)
    assert not any("desconocidos" in a for a in inf.avisos), inf.avisos
    ng = _ngspice(net, nudos)
    for n in nudos:
        assert abs(v[n] - ng[n]) < 1e-9, (caso, temp, n, v[n], ng[n])


@_ng
@pytest.mark.external
@pytest.mark.parametrize("caso", ["diodo_trs1_trs2", "bjt_trb", "bjt_trc_tre", "bjt_trm"])
def test_sin_los_coeficientes_ngspice_da_otro_punto(caso):
    # control: los coeficientes cambian el punto de ngspice más de lo que la prueba tolera
    (plantilla, nudos), coef = CASOS[caso]
    con = _ngspice(plantilla.format(c=coef, t="150"), nudos)
    sin = _ngspice(plantilla.format(c="", t="150"), nudos)
    assert max(abs(con[n] - sin[n]) for n in nudos) > 1e-3


def _q(params, t, extra=None):
    return aplica("Q", "Q1", {"tipo": "NPN", "params": params}, extra or {}, temp_c=D(t),
                  modula_base=True)


def test_regla_y_casos_limite():
    base = {"IS": "1e-15", "BF": "100", "RB": "1k", "RBM": "10", "RC": "10", "TRB1": "1e-2",
            "TRB2": "1e-4", "TRM1": "2e-2", "TRC1": "-1e-3"}
    p, s, av = _q(base, "77")           # ΔT = 50
    assert s["B"] == 1000 * (1 + D("0.5") + D("0.25"))
    assert s["C"] == 10 * (1 - D("0.05"))
    assert p["Rbm"].to_base() == 10 * (1 + D(1))
    assert not any("TRB" in a for a in av if "desconocidos" in a)
    # a TNOM (27 °C) no cambia nada
    _p, s0, _av = _q(base, "27")
    assert s0["B"] == 1000 and s0["C"] == 10
    # AREA divide antes de escalar
    _p, s2, _av = _q(base, "77", {"AREA": "2"})
    assert s2["B"] == 500 * (1 + D("0.5") + D("0.25"))


def test_fallos_cerrados():
    base = {"IS": "1e-15", "BF": "100", "RB": "1k"}
    with pytest.raises(EntradaInvalida, match="≤ 0"):
        _q({**base, "TRB1": "-0.02"}, "77")         # 1 − 0,02·50 = 0
    with pytest.raises(EntradaInvalida, match="alias"):
        _q({**base, "TRB1": "1e-3", "TRB": "2e-3"}, "77")


def test_sin_temp_se_guardan_como_de_temperatura():
    _p, _s, av = aplica("Q", "Q1", {"tipo": "NPN", "params": {"IS": "1e-15", "RB": "1k",
                                                                 "TRB1": "1e-3"}}, {})
    texto = " ".join(av)
    assert "TRB1" in texto and not re.search(r"TRB1[^:]*: parámetros desconocidos", texto)
