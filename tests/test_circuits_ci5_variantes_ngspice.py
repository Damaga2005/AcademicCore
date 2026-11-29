# SPDX-License-Identifier: MIT
"""CI-5 §7.6.3: las variantes `ltspice`/`pspice` simuladas por ngspice en modo compatible.

ngspice 42 tiene modos que imitan a otros simuladores (`set ngbehavior=lt`
y `set ngbehavior=ps` en `.spiceinit`). Aquí el netlist de cada variante se
simula en su modo y se compara con el netlist **original** simulado por
ngspice normal (y, para los dispositivos hechos en el editor, con el motor).

Qué demuestra: que la traducción no cambia el circuito **tal como lo lee
ngspice imitando** a LTspice o PSpice, en estos casos. Qué **no** demuestra:
que LTspice o PSpice reales lo acepten y den lo mismo — no se han ejecutado.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import spice as SP
from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc

pytestmark = [
    pytest.mark.external,
    pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está instalado"),
]

_MODO = {"ngspice": None, "ltspice": "lt", "pspice": "ps"}


def _version_ngspice() -> int | None:
    """Versión mayor del ngspice instalado, leída de su propia salida (``ngspice -v``)."""
    exe = shutil.which("ngspice_con") or shutil.which("ngspice")
    if exe is None:
        return None
    r = subprocess.run([exe, "-v"], capture_output=True, text=True, timeout=30, check=False)
    m = re.search(r"ngspice-(\d+)", r.stdout + r.stderr)
    return int(m.group(1)) if m else None


# El exportador ``pspice`` escribe el área del diodo posicional (``D1 2 0 DM 2``), que es la sintaxis
# de PSpice (rechaza ``AREA=``; GATE-CIRCUITS-LAB-CI4-16.md, medido con ngspice 47 y PSpice 16.6).
# ngspice 42 rechaza esa forma en todos sus modos (comprobado 2026-11-29: «Error on line 3»), así
# que con ngspice < 47 el caso no es comparable: fallo esperado, no un error de la traducción.
_AREA_POSICIONAL_NO_ADMITIDA = (_version_ngspice() or 0) < 47
_ESTRICTO = ".options reltol=1e-9 vntol=1e-12 abstol=1e-18"


def _op(netlist: str, nudos: list[str], modo: str | None) -> dict[str, float]:
    cuerpo = netlist.strip()
    if cuerpo.lower().endswith(".end"):
        cuerpo = cuerpo[: -len(".end")].rstrip()
    control = "\n".join([_ESTRICTO, ".control", "set numdgt=15", "op"]
                        + [f"print v({n})" for n in nudos] + ["quit", ".endc", ".end"])
    with tempfile.TemporaryDirectory() as d:
        if modo:
            (Path(d) / ".spiceinit").write_text(f"set ngbehavior={modo}\n", encoding="utf-8")
        ruta = Path(d) / "c.cir"
        ruta.write_text(cuerpo + "\n" + control + "\n", encoding="utf-8")
        r = subprocess.run([shutil.which("ngspice_con") or "ngspice", "-b", str(ruta)], capture_output=True, text=True,
                           timeout=60, cwd=d, check=False)
    salida = r.stdout + r.stderr
    assert "error" not in salida.lower() or "no error" in salida.lower(), salida
    valores = {}
    for n in nudos:
        m = re.search(rf"v\({re.escape(n)}\)\s*=\s*([-+0-9.eE]+)", salida, re.IGNORECASE)
        assert m, f"ngspice ({modo or 'normal'}) no imprimió v({n}):\n{salida}"
        valores[n] = float(m.group(1))
    return valores


CASOS = {
    "nmos_sin_wl": ("nmos\nVDD vdd 0 DC 10\nRD vdd d 4.7k\nVG g 0 DC 3\nM1 d g s s NM\n"
                    "RS s 0 1k\n.model NM NMOS(LEVEL=1 KP=50u VTO=1 LAMBDA=0.02)\n.end\n",
                    ["d", "s"]),
    "nmos_w_l": ("nmos\nVDD vdd 0 DC 10\nRD vdd d 4.7k\nVG g 0 DC 3\nM1 d g s s NM W=20u L=2u\n"
                 "RS s 0 1k\n.model NM NMOS(LEVEL=1 KP=50u VTO=1 LAMBDA=0.02)\n.end\n",
                 ["d", "s"]),
    "diodo": ("d\nV1 1 0 DC 5\nR1 1 2 1k\nD1 2 0 DM AREA=2\n"
              ".model DM D(IS=2e-14 N=1.5 RS=10)\n.end\n", ["2"]),
    "bjt": ("b\nVCC vcc 0 DC 12\nRB vcc b 470k\nRC vcc c 2.2k\nQ1 c b e QN\nRE e 0 1k\n"
            ".model QN NPN(IS=1e-15 BF=150 BR=2 RB=50)\n.end\n", ["b", "c", "e"]),
    "jfet": ("j\nVDD vdd 0 DC 15\nRD vdd d 2k\nJ1 d 0 s JN\nRS s 0 500\n"
             ".model JN NJF(BETA=1m VTO=-2.5 LAMBDA=0.01)\n.end\n", ["d", "s"]),
    "k_y_subckt": ("k\n.param RA=1k\nV1 1 0 DC 2\nX1 1 2 DIV\nR3 2 0 {RA}\n"
                   ".subckt DIV a b\nR1 a b 1k\n.ends\n.end\n", ["2"]),
}


@pytest.mark.parametrize("variante", ["ltspice", "pspice"])
@pytest.mark.parametrize("caso", sorted(CASOS))
def test_variante_en_modo_compatible_da_lo_mismo_que_el_original(caso, variante, request):
    if caso == "diodo" and variante == "pspice" and _AREA_POSICIONAL_NO_ADMITIDA:
        request.applymarker(pytest.mark.xfail(
            strict=True, raises=AssertionError,
            reason="ngspice < 47 no admite el área posicional del diodo que escribe PSpice"))
    net, nudos = CASOS[caso]
    c, _ = SP.parse_spice(net)
    texto, _ = SP.genera_spice_informe(c, variante)
    original = _op(net, nudos, None)
    traducido = _op(texto, nudos, _MODO[variante])
    for n in nudos:
        assert abs(original[n] - traducido[n]) <= 1e-9 + 1e-9 * abs(original[n]), \
            (n, original, traducido, texto)


@pytest.mark.parametrize("variante", ["ngspice", "ltspice", "pspice"])
@pytest.mark.parametrize("caso", ["nmos_sin_wl", "jfet", "diodo"])
def test_dispositivo_del_editor_en_cada_destino_da_lo_del_motor(caso, variante):
    net, nudos = CASOS[caso]
    c0, _ = SP.parse_spice(net)
    c = Circuit("editor")
    for x in c0.components:                  # sin .MODEL ni metadatos: como dibujado
        c.add(Component(x.ref, x.type, x.value, dict(x.pins), dict(x.parameters)))
    r = solve_nonlinear_dc(c)
    assert r.status.name == "CONVERGED"
    motor = {nv.node: float(nv.voltage.to_base()) for nv in r.node_voltages}
    texto, _ = SP.genera_spice_informe(c, variante)
    ng = _op(texto, [n for n in nudos if n in motor], _MODO[variante])
    for n, v in ng.items():
        assert abs(motor[n] - v) < 1e-5, (n, motor[n], v, texto)


@pytest.mark.parametrize("variante", ["ngspice", "ltspice", "pspice"])
def test_jerarquia_en_subckt_simula_lo_del_motor(variante):
    """Bloques anidados exportados como `.subckt`: ngspice lee la jerarquía con su
    propio analizador y da el punto del circuito aplanado resuelto por el motor."""
    from academic_core.domain.circuits.circuits.bloques import aplanar
    from test_circuits_ci5_variantes import _jerarquia
    top, bib = _jerarquia()
    r = solve_nonlinear_dc(aplanar(top, bib))
    assert r.status.name == "CONVERGED"
    motor = {nv.node: float(nv.voltage.to_base()) for nv in r.node_voltages}
    texto, _ = SP.genera_spice_jerarquico(top, bib, variante)
    assert ".subckt" in texto
    ng = _op(texto, ["in", "out", "x1.int"], _MODO[variante])
    assert abs(motor["out"] - ng["out"]) < 1e-5 and abs(motor["X1_int"] - ng["x1.int"]) < 1e-5, \
        (motor, ng)
