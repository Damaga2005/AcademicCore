# SPDX-License-Identifier: MIT
"""MOS de nivel 1 importado de SPICE: LD, RD, RS, RSH·NRD/NRS (2026-12-10).

Antes se avisaba de que cambiaban el punto de trabajo y no se modelaban. Ahora:
- `LD` da `L_ef = L − 2·LD` en `Kp = KP·W/L_ef`;
- `RD`/`RS`, o `RSH·NRD`/`RSH·NRS` si no se dan (cuadrados de la instancia, 1 por defecto), entran
  como resistencias en serie con nodos internos.

Oráculo: ngspice real, que lee el netlist original. Cada parámetro mueve V(d) de 57 a 295 mV en
ngspice (comprobado aquí mismo), así que la coincidencia a < 1e-5 V no es trivial. `WD` no cambia
la continua del nivel 1 de ngspice: se comprueba y ya no se avisa como si la cambiara.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuits import spice as SP

sys.path.insert(0, str(Path(__file__).parent))
from test_circuits_spice_temperatura import _lab, _ngspice  # noqa: E402

BASE = ("m\nVDD vdd 0 DC 10\nRD1 vdd d 4.7k\nVG g 0 DC 3\nM1 d g s 0 NM W=20u L=2u{inst}\nRS1 s 0 1k\n"
        ".model NM NMOS(LEVEL=1 KP=50u VTO=1 LAMBDA=0.02 GAMMA=0.3 {mod})\n.end\n")
CASOS = [("", "LD=0.2u"), ("", "RD=200 RS=100"), (" NRD=3 NRS=2", "RSH=50"), ("", "RSH=50"),
         (" NRD=3", "RSH=50 RD=10"), ("", "LD=0.1u RD=50 RS=20")]
PMOS = ("p\nVDD vdd 0 DC 5\nM1 d g vdd vdd PM W=10u L=1u NRS=4\nVG g 0 DC 2\nRD1 d 0 10k\n"
        ".model PM PMOS(KP=20u VTO=-0.8 GAMMA=0.4 PHI=0.65 LD=50n RSH=25)\n.end\n")

_ng = pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está instalado")


@_ng
@pytest.mark.external
@pytest.mark.parametrize("inst, mod", CASOS)
def test_parasitas_del_mos_coinciden_con_ngspice(inst, mod):
    net = BASE.format(inst=inst, mod=mod)
    v, inf = _lab(net)
    assert not any("cambia el punto" in a for a in inf.avisos), inf.avisos
    ng = _ngspice(net, ["d", "s"])
    for n in ("d", "s"):
        assert abs(v[n] - ng[n]) < 1e-5, (mod, n, v[n], ng)
    # y el parámetro se nota en ngspice
    sin = _ngspice(BASE.format(inst="", mod=""), ["d"])
    assert abs(ng["d"] - sin["d"]) > 0.01


@_ng
@pytest.mark.external
def test_pmos_con_ld_y_rsh_coincide_con_ngspice():
    v, _ = _lab(PMOS)
    ng = _ngspice(PMOS, ["d"])
    assert abs(v["d"] - ng["d"]) < 1e-5, (v["d"], ng)


@_ng
@pytest.mark.external
def test_wd_no_cambia_la_continua_ni_se_avisa_como_si_la_cambiara():
    net = BASE.format(inst="", mod="WD=1u")
    v, inf = _lab(net)
    assert not any("WD" in a and "cambia" in a for a in inf.avisos)
    assert _ngspice(net, ["d"])["d"] == _ngspice(BASE.format(inst="", mod=""), ["d"])["d"]
    assert abs(v["d"] - _ngspice(net, ["d"])["d"]) < 1e-5


def test_rechazos():
    for mod in ("LD=1u", "LD=1.5u", "RD=-5"):
        c, inf = SP.parse_spice(BASE.format(inst="", mod=mod))
        assert next(x for x in c.components if x.type == "M").parameters == {}, mod
    # NRD/NRS ya no se avisan como «guardados, no simulados»
    _c, inf = SP.parse_spice(BASE.format(inst=" NRD=3", mod="RSH=50"))
    assert not any("NRD" in a and "no simulados" in a for a in inf.avisos)
