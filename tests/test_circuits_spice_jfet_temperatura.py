# SPDX-License-Identifier: MIT
"""`.temp` en el canal del JFET importado de SPICE (VTOTC, TCV, BETATCE, BEX; 2026-12-11).

Oráculo: **ngspice real**. Antes, con cualquiera de esos coeficientes ≠ 0, la importación fallaba
cerrado. Las reglas se midieron en ngspice 42 invirtiendo ID = β(VGS − VTO)² en saturación, con
dos VGS:
- VTO(T) = VTO + VTOTC·ΔT si se da VTOTC; si no, VTO − TCV·ΔT;
- β(T) = β·1,01^(BETATCE·ΔT) si se da BETATCE; si no, β·(T/Tn)^BEX;
- con `B ≠ 1` (Sydney), F = (1 − B)/(PB − VTO) usa PB y VTO **sin escalar**. Escalar PB como VJ
  difería ~1e-2 V; esto coincide ≤ 2e-8 V.

Se comparan las tensiones de nudo de un JFET autopolarizado a −40, 85 y 150 °C, con cada
coeficiente, con todos a la vez, con TNOM y con Sydney. Residuo medido ≤ 2e-8 V; tolerancia
1e-6 V. No prueba todo el modelo: valida estos casos.
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from test_circuits_spice_temperatura import _lab, _ngspice  # noqa: E402

_ng = pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está instalado")

MODELOS = {
    "sin_coeficientes": "",
    "vtotc": "VTOTC=-2m",
    "tcv": "TCV=2m",
    "betatce": "BETATCE=0.5",
    "bex": "BEX=-1.5",
    "vtotc_gana_a_tcv_betatce_a_bex": "VTOTC=-2m TCV=3m BETATCE=0.5 BEX=-1",
    "tnom50": "VTOTC=1m TNOM=50",
    "sydney_b06": "B=0.6 PB=0.8",
    "sydney_b15_vtotc": "B=1.5 VTOTC=1m",
    "sydney_b06_pb05_vtotc": "B=0.6 PB=0.5 VTOTC=-2m",
    "sydney_b06_betatce": "B=0.6 BETATCE=0.5",
}
CASOS = {f"{k}_{t}": (m, t) for k, m in MODELOS.items() for t in ("-40", "85", "150")}


@_ng
@pytest.mark.external
@pytest.mark.parametrize("caso", sorted(CASOS))
def test_jfet_autopolarizado_a_otra_temperatura_coincide_con_ngspice(caso):
    m, t = CASOS[caso]
    net = (f"t\nVDD d 0 12\nRD d dd 2k\nJ1 dd 0 s JN\nRS s 0 500\n"
           f".model JN NJF(VTO=-2.5 BETA=6e-4 LAMBDA=0.01 {m})\n.temp {t}\n.end")
    lab, _inf = _lab(net)
    ng = _ngspice(net, ["dd", "s"])
    for n in ("dd", "s"):
        assert abs(lab[n] - ng[n]) < 1e-6, (caso, n, lab[n], ng[n])
