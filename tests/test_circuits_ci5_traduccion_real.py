# SPDX-License-Identifier: MIT
"""CI-5 §7.6.3: `spice.TRADUCCION` fila a fila contra **LTspice y PSpice reales** (externo).

Cada fila de la tabla de traducción tiene aquí su prueba con los programas de
verdad: `ACORE_LTSPICE` (LTspice.exe o un lanzador, ver `circuits_ltspice.py`)
y `ACORE_PSPICE` (`psp_cmd.exe`, ver `circuits_pspice.py`); la columna de
ngspice, con `ngspice` en el PATH (la versión de consola). Contrastado con
LTspice 26.0.2, PSpice 16.6 Lite (Cadence SPB 16.6) y ngspice 47, Windows 11.

Además, los netlists que **exporta** el laboratorio en sus variantes
`ltspice` y `pspice` (los casos de `test_circuits_ci5_variantes_ngspice.py`,
la jerarquía y `Circuito 2`) se simulan en el programa de destino y se
comparan con el motor exacto.

Qué **no** demuestra: otras versiones (PSpice completo, LTspice < 26), ni
análisis que no sean `.OP`; ni cada netlist posible: los casos de abajo.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import spice as SP
from academic_core.domain.circuits.circuits import spice_modelos as SM
from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
from academic_core.domain.circuits.units import parse_quantity as q

import circuits_ltspice as LT
import circuits_pspice as PS

pytestmark = pytest.mark.external

con_lt = pytest.mark.skipif(not LT.LANZADOR, reason="sin ACORE_LTSPICE")
con_ps = pytest.mark.skipif(not PS.PSPICE, reason="sin ACORE_PSPICE")
con_ng = pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está")
PROGRAMAS = [pytest.param("ltspice", marks=con_lt), pytest.param("pspice", marks=con_ps)]

FIXTURE = Path(__file__).parent / "fixtures" / "cce_pspice" / "Circuito 2.cir"


def _op(programa: str, netlist: str) -> dict[str, float]:
    """{nudo en minúsculas: V} del `.OP` en el programa real; falla si da error."""
    cuerpo = re.sub(r"(?im)^\.(op|end)\s*$", "", netlist).rstrip() + "\n.op"
    if programa == "pspice":
        return PS.pspice(cuerpo)
    # LTspice nombra `x1:int` el nudo interno que PSpice y ngspice llaman `x1.int`
    return {k[2:-1].replace(":", "."): v[0] for k, v in LT.ltspice(cuerpo).items()
            if k.startswith("v(")}


def _ngspice(netlist: str, nudo: str) -> tuple[float | None, str]:
    with tempfile.TemporaryDirectory() as d:
        ruta = Path(d) / "c.cir"
        cuerpo = re.sub(r"(?im)^\.(op|end)\s*$", "", netlist).rstrip()
        ruta.write_text(f"{cuerpo}\n.control\nop\nprint v({nudo})\n.endc\n.end\n",
                        encoding="utf-8")
        r = subprocess.run([shutil.which("ngspice_con") or "ngspice", "-b", str(ruta)], capture_output=True, text=True,
                           timeout=60, cwd=d, check=False)
    salida = r.stdout + r.stderr
    m = re.search(rf"v\({re.escape(nudo)}\)\s*=\s*([-+0-9.eE]+)", salida, re.IGNORECASE)
    return (float(m.group(1)) if m else None), salida


def _motor(c: Circuit) -> dict[str, float]:
    r = solve_nonlinear_dc(c)
    assert r.status.name == "CONVERGED"
    return {nv.node.lower(): float(nv.voltage.to_base()) for nv in r.node_voltages}


#: PSpice 16.6 usa k y q anteriores al SI 2019: su Vt a 27 °C es un 2,86e-5
#: relativo menor (k/q = 1,3806226e-23/1,6021918e-19), y la tensión de cada unión
#: se mueve en esa proporción. LTspice 26 y el motor usan las del SI 2019.
REL = {"ltspice": 1e-5, "pspice": 4e-5}


def _igual_que_el_motor(programa, c, texto, nudos, rel=None):
    rel = rel or REL[programa]
    real, motor = _op(programa, texto), _motor(c)
    for n in nudos:
        assert real[n.lower()] == pytest.approx(motor[n.lower()], rel=rel, abs=1e-7), \
            (n, real, motor, texto)


def _sin_origen(c: Circuit) -> Circuit:
    n = Circuit(c.name)
    for x in c.components:
        n.add(Component(x.ref, x.type, x.value, dict(x.pins), dict(x.parameters)))
    return n


# ------------------------------------------------------------ fila 1: W y L ----

NMOS = ("nmos\nVDD vdd 0 DC 10\nRD vdd d 4.7k\nVG g 0 DC 3\nM1 d g s s NM\nRS s 0 1k\n"
        ".model NM NMOS(LEVEL=1 KP=50u VTO=1 LAMBDA=0.02)\n.end\n")


@pytest.mark.parametrize("programa", PROGRAMAS)
def test_fila_wl_el_defecto_del_programa_es_100u(programa):
    """Con LD = 10 µm la L efectiva es L − 20 µm: solo L = 100 µm da Id = 125 µA."""
    base = ("m\nVDD vdd 0 10\nRD vdd d 10k\nVG g 0 3\nM1 d g 0 0 NM{}\n"
            ".model NM NMOS(LEVEL=1 KP=50u VTO=1 LD=10u)\n")
    sin, con = _op(programa, base.format("")), _op(programa, base.format(" W=100u L=100u"))
    assert sin["d"] == pytest.approx(10 - 10e3 * 125e-6, rel=1e-6)
    assert sin["d"] == pytest.approx(con["d"], rel=1e-7)


@pytest.mark.parametrize("programa", PROGRAMAS)
def test_fila_wl_el_mos_importado_sin_wl_da_lo_del_motor(programa):
    c, _ = SP.parse_spice(NMOS)
    texto, _ = SP.genera_spice_informe(c, programa)
    assert "W=100u L=100u" in texto
    _igual_que_el_motor(programa, c, texto, ["d", "s"])


# ---------------------------------------------- fila 2: LAMBDA, GAMMA y PHI ----

@pytest.mark.parametrize("programa", PROGRAMAS)
def test_fila_lambda_gamma_valen_cero_por_defecto(programa):
    """Saturación (LAMBDA) y fuente a 0,54 V del sustrato (GAMMA): omitirlos = 0."""
    base = ("m\nVDD vdd 0 10\nRD vdd d 10k\nVG g 0 3\nM1 d g 0 0 NM\nM2 vdd g s2 0 NM\n"
            "RS s2 0 10k\n.model NM NMOS(LEVEL=1 KP=50u VTO=1{})\n")
    sin, cero = _op(programa, base.format("")), _op(programa, base.format(" LAMBDA=0 GAMMA=0"))
    assert sin["s2"] > 0.5
    for n in ("d", "s2"):
        assert sin[n] == pytest.approx(cero[n], rel=1e-7)


@pytest.mark.parametrize("programa", PROGRAMAS)
def test_fila_lambda_gamma_el_mos_del_editor_sin_nulos_da_lo_del_motor(programa):
    c = _sin_origen(SP.parse_spice(NMOS.replace(" LAMBDA=0.02", ""))[0])
    texto, _ = SP.genera_spice_informe(c, programa)
    assert "LAMBDA" not in texto and "GAMMA" not in texto
    _igual_que_el_motor(programa, c, texto, ["d", "s"])


# ------------------------------- fila 3: parámetros de .MODEL, nombre a nombre ----

_BASE = {"D": ("V1 1 0 5\nR1 1 2 1k\nD1 2 0 XX", "D", ""),
         "Q": ("VCC vcc 0 12\nRB vcc b 470k\nRC vcc c 2.2k\nQ1 c b 0 XX", "NPN", ""),
         "M": ("VDD vdd 0 10\nRD vdd d 4.7k\nVG g 0 3\nM1 d g 0 0 XX", "NMOS", " VTO=1"),
         "J": ("VDD vdd 0 15\nRD vdd d 2k\nJ1 d 0 s XX\nRS s 0 500", "NJF", " VTO=-2")}
#: valor de prueba: el nombre es lo que se mide (LD y WD con 0,5 dejarían L < 0)
_VAL = {"LEVEL": "1", "MFG": "acme", "TYPE": "silicon", "DIOLEV": "1", "LD": "0.1u",
        "WD": "0.1u"}
_NOMBRES = [(letra, n) for letra in "DQMJ"
            for n in sorted(set(SM.DEFECTOS[letra]) | set(SM.CAMBIAN_DC[letra])
                            | set(SM.SIN_EFECTO_DC[letra]))]


@pytest.mark.parametrize("programa", PROGRAMAS)
@pytest.mark.parametrize("letra,nombre", _NOMBRES)
def test_fila_model_cada_nombre_lo_lee_el_programa_como_dice_no_lee(programa, letra, nombre):
    net, tipo, extra = _BASE[letra]
    valor = _VAL.get(nombre, "1" if nombre == "VTO" and letra == "M" else
                     "-2" if nombre == "VTO" else "0.5")
    texto = f"t\n{net}\n.model XX {tipo}({nombre}={valor}{extra if nombre != 'VTO' else ''})\n.op"
    no_lo_lee = nombre in SP.NO_LEE[programa].get(letra, set())
    if programa == "pspice":
        errores = PS.errores(PS.pspice_crudo(texto))
        assert any("not a model parameter name" in e for e in errores) == no_lo_lee, errores
        assert no_lo_lee or not errores, errores
    else:
        log, raw = LT.ltspice_crudo(texto)
        assert raw is not None, log
        assert ("unknown model parameter" in log.lower()) == no_lo_lee, log


@pytest.mark.parametrize("programa", PROGRAMAS)
def test_fila_model_tarjeta_de_biblioteca_ltspice_exportada(programa):
    """Una tarjeta con datos de catálogo (`mfg`, `Vpk`…) como las de LTspice: en
    PSpice se quitan y simula; en LTspice se dejan. Da lo del motor (sin RS)."""
    net = ("d\nV1 1 0 DC 5\nR1 1 2 1k\nD1 2 0 DX\n"
           ".model DX D(IS=2e-14 N=1.5 CJO=2p VJ=0.7 M=0.4 TT=5n Vpk=100 Iave=1 "
           "mfg=Acme type=silicon)\n.end\n")
    c, _ = SP.parse_spice(net)
    texto, avisos = SP.genera_spice_informe(c, programa)
    assert ("MFG=" in texto.upper()) == (programa == "ltspice")
    assert any("catálogo" in a for a in avisos) == (programa == "pspice")
    _igual_que_el_motor(programa, c, texto, ["2"])


@pytest.mark.parametrize("programa", PROGRAMAS)
def test_fila_model_lo_que_no_lee_se_avisa_con_su_nombre(programa):
    c, _ = SP.parse_spice("d\nV1 1 0 DC 5\nR1 1 2 1k\nD1 2 0 DX\n"
                          ".model DX D(IS=2e-14 PB=0.7 TT1=1e-3)\n.end\n")
    texto, avisos = SP.genera_spice_informe(c, programa)
    assert any("PB" in a and "TT1" in a and ("rechaza" if programa == "pspice" else "ignora")
               in a for a in avisos), avisos
    if programa == "pspice":
        assert any("not a model parameter" in e
                   for e in PS.errores(PS.pspice_crudo(texto)))


# ------------------------------------------------- fila 4: extras de R, C, L ----

@pytest.mark.parametrize("programa", PROGRAMAS)
def test_fila_extras_tc_no_cambia_el_op_a_27_grados(programa):
    c, _ = SP.parse_spice("t\nV1 1 0 DC 5\nR1 1 2 1k TC=0.01\nR2 2 0 1k\n.end\n")
    texto, _ = SP.genera_spice_informe(c, programa)
    assert "TC=0.01" in texto
    _igual_que_el_motor(programa, c, texto, ["2"], rel=1e-6)


@pytest.mark.parametrize("programa", PROGRAMAS)
@pytest.mark.parametrize("pieza,nudo,esperado", [
    ("C1 2 0 1u IC=1", "2", 1.0),          # el C se queda a 1 V
    ("L1 2 0 1m IC=1m", "2", 1.0),         # 1 mA forzado por L1: 5 V − 1k·4 mA
])
def test_fila_extras_ic_entra_en_el_op_del_programa_y_no_en_ngspice(programa, pieza, nudo,
                                                                     esperado):
    net = f"t\nV1 1 0 DC 5\nR1 1 2 1k\n{pieza}\n.end\n"
    c, _ = SP.parse_spice(net)
    texto, avisos = SP.genera_spice_informe(c, programa)
    assert any("IC=" in a and "punto de trabajo" in a for a in avisos), avisos
    real = _op(programa, texto)
    if pieza.startswith("L"):
        esperado = 5 - 1e3 * 1e-3            # la L lleva 1 mA: V(2) = 5 − 1 = 4 V
    assert real[nudo] == pytest.approx(esperado, abs=2e-5), real
    if shutil.which("ngspice"):
        v, salida = _ngspice(net, nudo)
        assert v is not None and v != pytest.approx(esperado, abs=1e-3), salida


# --------------------------------------------- fila 5: nudo con una conexión ----

UNA = "u\nV1 1 0 DC 5\nR1 1 2 1k\nR2 2 0 1k\nR3 2 colgado 1k\n.end\n"


@con_lt
def test_fila_una_conexion_ltspice_la_resuelve():
    assert _op("ltspice", UNA)["colgado"] == pytest.approx(2.5, rel=1e-9)


@con_ng
def test_fila_una_conexion_ngspice_la_resuelve():
    v, salida = _ngspice(UNA, "colgado")
    assert v == pytest.approx(2.5, rel=1e-9), salida


@con_ps
def test_fila_una_conexion_pspice_la_rechaza_y_se_avisa():
    c, _ = SP.parse_spice(UNA)
    texto, avisos = SP.genera_spice_informe(c, "pspice")
    assert any("Less than 2 connections" in a for a in avisos)
    errores = PS.errores(PS.pspice_crudo(texto))
    assert any("less than 2 connections at node colgado" in e.lower() for e in errores), errores


# ------------------------------------------- fila 6: nudo sin camino DC a tierra ----

def _isla() -> Circuit:
    c = Circuit("f")
    c.add(Component("V1", "V", q("5 V"), {"+": "1", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "1", "2": "0"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "1", "2": "isla"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "isla", "2": "isla2"}))
    c.add(Component("C2", "C", q("1 uF"), {"1": "isla2", "2": "0"}))
    return c


@con_lt
def test_fila_flotante_ltspice_avisa_y_resuelve():
    texto, avisos = SP.genera_spice_informe(_isla(), "ltspice")
    assert any("Node … is floating" in a for a in avisos), avisos
    log, raw = LT.ltspice_crudo(texto.replace(".OP", ".op"))
    assert raw is not None and re.search(r"node isla2? is floating", log, re.I), log


@con_ng
def test_fila_flotante_ngspice_da_matriz_singular():
    texto, avisos = SP.genera_spice_informe(_isla(), "ngspice")
    assert any("ngspice no podrá resolverlo" in a for a in avisos)
    _v, salida = _ngspice(texto, "isla")
    assert "singular matrix" in salida.lower(), salida


@con_ps
def test_fila_flotante_pspice_lo_rechaza():
    texto, avisos = SP.genera_spice_informe(_isla(), "pspice")
    assert any("pspice no podrá resolverlo" in a for a in avisos)
    errores = PS.errores(PS.pspice_crudo(texto))
    assert any(re.search(r"node isla2? is floating", e, re.I) for e in errores), errores


# --------------------------------------------- fila 7: op-amp ideal y transformador ----

@pytest.mark.parametrize("programa", PROGRAMAS)
def test_fila_ideales_salen_como_comentario_que_el_programa_acepta(programa):
    c = Circuit("o")
    c.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "out", "2": "0"}))
    c.add(Component("O1", "O", None, {"+": "out", "-": "0", "o": "x"}))
    c.add(Component("R3", "R", q("1 kohm"), {"1": "x", "2": "0"}))
    texto, avisos = SP.genera_spice_informe(c, programa)
    assert "* O1 op-amp ideal" in texto and any("O1" in a for a in avisos)
    # sin O1, x queda con una sola conexión (R3): PSpice lo rechaza y se avisa
    # (defecto hallado aquí: el aviso contaba el pin del op-amp comentado)
    una = any("nudo x: una sola conexión" in a for a in avisos)
    if programa == "pspice":
        assert una, avisos
        errores = PS.errores(PS.pspice_crudo(texto))
        assert any("less than 2 connections at node x" in e.lower() for e in errores), errores
    else:
        assert not una
        assert _op(programa, texto)["out"] == pytest.approx(0.5, rel=1e-7)


# ------------------------------------------------------------ fila 8: GND → 0 ----

@pytest.mark.parametrize("programa", PROGRAMAS)
def test_fila_gnd_sale_como_0(programa):
    c = Circuit("g")
    c.add(Component("V1", "V", q("6 V"), {"+": "a", "-": "GND"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "b"}))
    c.add(Component("R2", "R", q("2 kohm"), {"1": "b", "2": "GND"}))
    texto, _ = SP.genera_spice_informe(c, programa)
    assert "GND" not in texto
    assert _op(programa, texto)["b"] == pytest.approx(4.0, rel=1e-7)


# ------------------------------------------------------- fila 9: sufijos M y MEG ----

@pytest.mark.parametrize("programa", PROGRAMAS)
@pytest.mark.parametrize("valor,i,esperado", [
    ("1 Mohm", "1 uA", 1.0), ("1 mohm", "1 A", 1e-3), ("4.7 Mohm", "1 uA", 4.7),
    ("1 kohm", "2 mA", 2.0), ("1 ohm", "1 fA", 1e-15)])
def test_fila_sufijos_los_valores_exportados_valen_lo_mismo(programa, valor, i, esperado):
    c = Circuit("s")
    c.add(Component("I1", "I", q(i), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q(valor), {"1": "a", "2": "0"}))
    texto, _ = SP.genera_spice_informe(c, programa)
    # 1e-5: RELTOL=1e-6 y 8 cifras de PSpice; un sufijo mal leído es un factor ≥ 1000
    assert abs(_op(programa, texto)["a"]) == pytest.approx(esperado, rel=1e-5)
    assert abs(_motor(c)["a"]) == pytest.approx(esperado, rel=1e-12)


# --------------------------------- netlists exportados: lo mismo que el motor ----

CASOS = {
    "diodo": ("d\nV1 1 0 DC 5\nR1 1 2 1k\nD1 2 0 DM AREA=2\n"
              ".model DM D(IS=2e-14 N=1.5 RS=10)\n.end\n", ["2"]),
    "bjt": ("b\nVCC vcc 0 DC 12\nRB vcc b 470k\nRC vcc c 2.2k\nQ1 c b e QN\nRE e 0 1k\n"
            ".model QN NPN(IS=1e-15 BF=150 BR=2 RB=50)\n.end\n", ["b", "c", "e"]),
    "jfet": ("j\nVDD vdd 0 DC 15\nRD vdd d 2k\nJ1 d 0 s JN\nRS s 0 500\n"
             ".model JN NJF(BETA=1m VTO=-2.5 LAMBDA=0.01)\n.end\n", ["d", "s"]),
    "nmos_w_l": (NMOS.replace("M1 d g s s NM", "M1 d g s s NM W=20u L=2u"), ["d", "s"]),
    "diodo_area_posicional": ("d\nV1 1 0 DC 5\nR1 1 2 1k\nD1 2 0 DM 3\n"
                              ".model DM D(IS=2e-14 N=1.5)\n.end\n", ["2"]),
    "bjt_area_expr": ("b\n.param ar=3\nVCC vcc 0 DC 12\nRB vcc b 470k\nRC vcc c 2.2k\n"
                      "Q1 c b 0 QN area={ar}\n.model QN NPN(IS=1e-15 BF=150 BR=2)\n.end\n",
                      ["b", "c"]),
    "subckt": ("k\n.param RA=1k\nV1 1 0 DC 2\nX1 1 2 DIV\nR3 2 0 {RA}\n"
               ".subckt DIV a b\nR1 a b 1k\n.ends\n.end\n", ["2"]),
}


@pytest.mark.parametrize("programa", PROGRAMAS)
@pytest.mark.parametrize("caso,editor", [(k, False) for k in sorted(CASOS)]
                         + [(k, True) for k in sorted(CASOS) if k != "subckt"])
def test_exportado_da_lo_del_motor(programa, caso, editor):
    """`editor`: el mismo circuito sin `.MODEL` (como dibujado); el subcircuito
    importado no tiene versión de editor."""
    net, nudos = CASOS[caso]
    c, _ = SP.parse_spice(net)
    if editor:
        c = _sin_origen(c)
    texto, _ = SP.genera_spice_informe(c, programa)
    _igual_que_el_motor(programa, c, texto, nudos)


@pytest.mark.parametrize("programa", PROGRAMAS)
def test_jerarquia_exportada_da_lo_del_aplanado(programa):
    from academic_core.domain.circuits.circuits.bloques import aplanar
    from test_circuits_ci5_variantes import _jerarquia
    top, bib = _jerarquia()
    texto, _ = SP.genera_spice_jerarquico(top, bib, programa)
    if programa == "ltspice":             # LTspice no guarda los nudos internos sin .save
        texto = texto.replace(".OP", ".save v(out) v(x1:int)\n.OP")
    real, motor = _op(programa, texto), _motor(aplanar(top, bib))
    assert real["out"] == pytest.approx(motor["out"], rel=REL[programa])
    assert real["x1.int"] == pytest.approx(motor["x1_int"], rel=REL[programa])


@pytest.mark.parametrize("programa", PROGRAMAS)
def test_circuito2_de_la_practica_ida_y_vuelta(programa):
    c, _ = SP.parse_spice(FIXTURE.read_text(encoding="latin-1"))
    texto, _ = SP.genera_spice_informe(c, programa)
    real = _op(programa, texto)
    # valores del .out de PSpice Lite que aportó el usuario (Numdgt=8)
    for n, v in (("1", -4.24999997), ("3", 7.05923877), ("4", 11.17771630),
                 ("6", 13.53032530), ("7", 10.88364020)):
        assert real[n] == pytest.approx(v, rel=1e-7), (n, real)


@con_ps
def test_pspice_model_largo_se_corta_en_lineas_de_continuacion():
    """Defecto hallado con PSpice 16.6: «Line too long. Limit is 132 characters»."""
    tarjeta = ("IS=1e-15 BF=150 BR=2 NF=1 NR=1 RB=50 RC=1 RE=0.5 CJE=1p VJE=0.75 MJE=0.33 "
               "CJC=1p VJC=0.75 MJC=0.33 TF=0.3n TR=10n XTF=1 ITF=0.1 VTF=10 FC=0.5 XTB=1.5")
    c, _ = SP.parse_spice("q\nVCC vcc 0 DC 12\nRB vcc b 470k\nRC vcc c 2.2k\nQ1 c b 0 QN\n"
                          f".model QN NPN({tarjeta})\n.end\n")
    texto, _ = SP.genera_spice_informe(c, "pspice")
    assert max(map(len, texto.splitlines())) <= SP.ANCHO_PSPICE
    assert any(x.startswith("+ ") for x in texto.splitlines())
    _igual_que_el_motor("pspice", c, texto, ["b", "c"])
    c2, inf = SP.parse_spice(texto)                    # y el laboratorio lo vuelve a leer
    assert not inf.ignoradas and _motor(c2)["c"] == pytest.approx(_motor(c)["c"], rel=1e-12)
