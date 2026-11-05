# SPDX-License-Identifier: MIT
"""CI-4 §7.3: la parte dinámica importada contra el `.ac` de **ngspice, LTspice y PSpice** (externo).

Cada circuito se importa, se resuelve con el AC de pequeña señal del motor y se
compara la tensión compleja de un nudo con el `.ac` del programa real (ngspice
con el netlist original; LTspice y PSpice con el que exporta el laboratorio en
su variante). Tres implementaciones ajenas del mismo modelo de SPICE.

Tolerancia: 2e-4 relativa en el fasor. La diferencia de punto de trabajo entre
programas (PSpice: Vt un 2,86e-5 menor, ver `test_circuits_ci5_traduccion_real`)
entra en gd y gm en esa proporción; una capacidad mal puesta o mal escalada
cambia el fasor en órdenes de magnitud más (lo muestran las mutaciones).

Qué **no** demuestra: el transitorio (no hecho), ni modelos fuera de B.6.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

from academic_core.domain.circuits.ac.small_signal import solve_small_signal_ac
from academic_core.domain.circuits.circuits import spice as SP

import circuits_ltspice as LT
import circuits_pspice as PS

pytestmark = pytest.mark.external

PROGRAMAS = [
    pytest.param("ngspice", marks=pytest.mark.skipif(shutil.which("ngspice") is None,
                                                     reason="ngspice no está")),
    pytest.param("ltspice", marks=pytest.mark.skipif(not LT.LANZADOR, reason="sin ACORE_LTSPICE")),
    pytest.param("pspice", marks=pytest.mark.skipif(not PS.PSPICE, reason="sin ACORE_PSPICE")),
]

_NUM = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"


def _sin_analisis(net: str) -> str:
    return re.sub(r"(?im)^\.(op|end)\s*$", "", net).rstrip()


def _ngspice(net: str, nudo: str, f: float) -> complex:
    with tempfile.TemporaryDirectory() as d:
        ruta = Path(d) / "c.cir"
        ruta.write_text(f"{_sin_analisis(net)}\n.options reltol=1e-9 abstol=1e-18 vntol=1e-12\n"
                        f".control\nset numdgt=15\nac lin 1 {f} {f}\n"
                        f"print vr({nudo}) vi({nudo})\n.endc\n.end\n", encoding="utf-8")
        r = subprocess.run([shutil.which("ngspice_con") or "ngspice", "-b", str(ruta)], capture_output=True, text=True,
                           timeout=60, cwd=d, check=False)
    s = r.stdout + r.stderr
    re_ = re.search(rf"vr\({re.escape(nudo)}\)\s*=\s*({_NUM})", s, re.I)
    im_ = re.search(rf"vi\({re.escape(nudo)}\)\s*=\s*({_NUM})", s, re.I)
    assert re_ and im_, s
    return complex(float(re_.group(1)), float(im_.group(1)))


def _ltspice(net: str, nudo: str, f: float) -> complex:
    log, raw = LT.ltspice_crudo(f"{_sin_analisis(net)}\n.ac lin 1 {f} {f}")
    assert raw is not None and "error" not in log.lower(), log
    cab, valores = raw.split("Values:", 1)
    nombres = [m.group(1).lower() for m in re.finditer(r"^\s*\d+\s+(\S+)\s+\S+\s*$",
                                                        cab.split("Variables:", 1)[1], re.M)]
    pares = re.findall(rf"({_NUM}),({_NUM})", valores)
    k = nombres.index(f"v({nudo.lower()})")
    return complex(float(pares[k][0]), float(pares[k][1]))


T_VT_SI = 300.15 * (1.380649e-23 / 1.602176634e-19) / (1.3806226e-23 / 1.6021918e-19) - 273.15


def _pspice(net: str, nudo: str, f: float) -> complex:
    # PSpice 16.6 usa k y q anteriores al SI 2019 (Vt un 2,86e-5 menor); con la Ic
    # exponencial eso da ~7e-4 en la ganancia del BJT. TNOM = TEMP sube T lo justo
    # para que kT/q sea el del SI sin escalar nada con la temperatura.
    out = PS.pspice_crudo(f"{_sin_analisis(net)}\n.OPTIONS TNOM={T_VT_SI}\n.TEMP {T_VT_SI}\n"
                          f".AC LIN 1 {f} {f}\n"
                          # entre corchetes: si no, PSpice toma «d» o «c» por un dispositivo
                          f".PRINT AC VR([{nudo}]) VI([{nudo}])")
    assert not PS.errores(out), PS.errores(out)
    tramo = out.split("AC ANALYSIS", 1)[1]
    fila = re.search(rf"^\s*({_NUM})\s+({_NUM})\s+({_NUM})\s*$", tramo, re.M)
    assert fila, tramo[:1500]
    return complex(float(fila.group(2)), float(fila.group(3)))


def _real(programa, net, nudo, f):
    if programa == "ngspice":
        return _ngspice(net, nudo, f)
    c, _ = SP.parse_spice(net)
    texto, _ = SP.genera_spice_informe(c, programa)
    return (_ltspice if programa == "ltspice" else _pspice)(texto, nudo, f)


CASOS = {
    # solo CJO y TT: VJ, M y FC salen de los valores por defecto de cada programa
    "diodo_por_defecto": ("d\nV1 1 0 DC -3 AC 1\nR1 1 2 10k\nD1 2 0 DM\n"
                          ".model DM D(IS=1e-14 CJO=10p TT=5n)\n", "2"),
    "diodo_directa": ("d\nV1 1 0 DC 0.7 AC 1\nR1 1 2 1k\nD1 2 0 DM AREA=2\n"
                      ".model DM D(IS=1e-14 N=1.2 CJO=5p VJ=0.8 M=0.4 TT=10n FC=0.5)\n", "2"),
    "diodo_inversa_rs": ("d\nV1 1 0 DC -5 AC 1\nR1 1 2 10k\nD1 2 0 DM\n"
                         ".model DM D(IS=1e-14 RS=20 CJO=20p VJ=0.7 M=0.5 TT=5n)\n", "2"),
    "diodo_tramo_fc": ("d\nV1 1 0 DC 0.62 AC 1\nR1 1 2 100\nD1 2 0 DM\n"
                       ".model DM D(IS=1e-12 CJO=10p VJ=0.5 M=0.33 FC=0.3)\n", "2"),
    "bjt_emisor_comun": ("q\nVCC vcc 0 DC 12\nV1 in 0 DC 0.66 AC 1\nRS in b 1k\nRC vcc c 2.2k\n"
                         "Q1 c b 0 QN AREA=2\n"
                         ".model QN NPN(IS=1e-15 BF=150 BR=2 RB=50 RC=5 RE=1 CJE=2p VJE=0.7 "
                         "MJE=0.35 CJC=1p VJC=0.6 MJC=0.4 TF=0.4n TR=20n CJS=3p VJS=0.7 "
                         "MJS=0.3)\n", "c"),
    "pnp": ("p\nVEE vee 0 DC -10\nV1 in 0 DC -0.66 AC 1\nRS in b 1k\nRC vee c 2.2k\n"
            "Q1 c b 0 QP\n.model QP PNP(IS=1e-15 BF=80 CJE=3p CJC=2p TF=1n TR=30n)\n",
            "c"),
    "nmos": ("m\nVDD vdd 0 DC 10\nRD vdd d 4.7k\nVG in 0 DC 3 AC 1\nRG in g 10k\n"
             "M1 d g s 0 NM W=20u L=2u\nRS s 0 1k\n"
             ".model NM NMOS(LEVEL=1 KP=50u VTO=1 LAMBDA=0.02 GAMMA=0.4 PHI=0.65 CGSO=1n "
             "CGDO=2n CGBO=3n CBD=1p CBS=2p PB=0.8 MJ=0.5)\n", "d"),
    "pmos": ("m\nVSS vss 0 DC -10\nRD vss d 4.7k\nVG in 0 DC -3 AC 1\nRG in g 10k\n"
             "M1 d g 0 0 PM W=10u L=1u\n"
             ".model PM PMOS(LEVEL=1 KP=20u VTO=-1 CGSO=1n CGDO=1n CBD=2p CBS=2p)\n", "d"),
    "jfet": ("j\nVDD vdd 0 DC 15\nRD vdd d 2k\nV1 in 0 DC -0.5 AC 1\nRG in g 100k\n"
             "J1 d g s JN AREA=2\nRS s 0 200\n"
             ".model JN NJF(BETA=1m VTO=-2.5 LAMBDA=0.01 CGS=3p CGD=1p PB=0.9)\n", "d"),
}


@pytest.mark.parametrize("programa", PROGRAMAS)
@pytest.mark.parametrize("caso", sorted(CASOS))
@pytest.mark.parametrize("f", [1e6, 1e8])
def test_ac_con_capacidades_da_lo_del_simulador(programa, caso, f):
    net, nudo = CASOS[caso]
    c, inf = SP.parse_spice(net + ".end\n")
    assert any("entran en el AC" in a for a in inf.avisos), inf.avisos
    assert not any("ngspice 47" in a or "LTspice 26 la pone" in a for a in inf.avisos)
    r = solve_small_signal_ac(c, f"{f} Hz")
    assert r.status.name == "SOLVED", r.diagnostics
    v = r.voltage_of(nudo)
    motor = complex(float(v.re), float(v.im))
    real = _real(programa, net, nudo, f)
    assert abs(motor - real) <= 2e-4 * abs(real) + 1e-12, (motor, real)


@pytest.mark.parametrize("programa", PROGRAMAS)
def test_sin_capacidades_el_simulador_da_otra_cosa(programa):
    """Testigo: a 100 MHz el AC sin la parte dinámica no se parece al del simulador
    (si la prueba de arriba pasara también sin ella, no estaría probando nada)."""
    net, nudo = CASOS["bjt_emisor_comun"]
    c, _ = SP.parse_spice(net + ".end\n")
    for x in c.components:
        (x.metadata or {}).pop("dinamica", None)
    v = solve_small_signal_ac(c, "100 MHz").voltage_of(nudo)
    real = _real(programa, net, nudo, 1e8)
    assert abs(complex(float(v.re), float(v.im)) - real) > 0.1 * abs(real)


def _motor(net, nudo, f):
    c, _ = SP.parse_spice(net + ".end\n")
    v = solve_small_signal_ac(c, f"{f} Hz").voltage_of(nudo)
    return complex(float(v.re), float(v.im))


def _cerca(a, b):
    return abs(a - b) <= 2e-4 * abs(b) + 1e-12


#: donde los programas no están de acuerdo, el motor sigue a uno y se avisa
PNP_CJS = ("p\nVEE vee 0 DC -10\nV1 in 0 DC -0.66 AC 1\nRS in b 1k\nRC vee c 2.2k\n"
           "Q1 c b 0 QP\n.model QP PNP(IS=1e-15 BF=80 CJE=3p CJC=2p TF=1n CJS=5p VJS=0.6 "
           "MJS=0.5)\n")
JFET_M = CASOS["jfet"][0].replace("PB=0.9)", "PB=0.9 M=0.3)")


@pytest.mark.parametrize("programa", PROGRAMAS)
def test_pnp_con_cjs_sigue_a_ngspice_lateral(programa):
    _c, inf = SP.parse_spice(PNP_CJS + ".end\n")
    assert any("CJS va a la base" in a for a in inf.avisos)
    motor, real = _motor(PNP_CJS, "c", 1e8), _real(programa, PNP_CJS, "c", 1e8)
    assert _cerca(motor, real) == (programa == "ngspice"), (motor, real)


@pytest.mark.parametrize("programa", PROGRAMAS)
def test_jfet_m_lo_usa_el_motor_y_ngspice_no(programa):
    _c, inf = SP.parse_spice(JFET_M + ".end\n")
    assert any("ngspice 47 lo ignora" in a for a in inf.avisos)
    motor, real = _motor(JFET_M, "d", 1e8), _real(programa, JFET_M, "d", 1e8)
    assert _cerca(motor, real) == (programa != "ngspice"), (motor, real)