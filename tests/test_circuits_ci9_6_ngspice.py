# SPDX-License-Identifier: MIT
"""CI-9.6 (ola 34): el op-amp real contra **ngspice** (``external``).

El netlist se escribe aquí (no con el dominio): el macromodelo de un polo
(`E` de A0, polo RC en `GBW/A0`, búfer y `Ro`), el montaje y, para la
continua, `Vos` en serie con la entrada no inversora y las corrientes de
polarización como fuentes `I`. ngspice da el corte de −3 dB (`meas`), la
impedancia de salida en 1 kHz y la tensión de salida en continua; se
comparan con `analiza_opamp_real`.
"""

from __future__ import annotations

import math
import os
import shutil
import subprocess
import tempfile

import pytest

from academic_core.domain.engineering.circuits.opamp_lab import OPAMPS, analiza_opamp_real

_NGSPICE = shutil.which("ngspice_con") or shutil.which("ngspice")

pytestmark = [
    pytest.mark.external,
    pytest.mark.skipif(_NGSPICE is None, reason="ngspice no está instalado"),
]


def _corre(texto: str) -> str:
    with tempfile.TemporaryDirectory() as d:
        ruta, log = os.path.join(d, "o.cir"), os.path.join(d, "o.log")
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write(texto)
        subprocess.run([_NGSPICE, "-b", "-o", log, ruta], capture_output=True,
                       text=True, timeout=120)
        with open(log, encoding="utf-8", errors="replace") as fh:
            return fh.read()


def _valor(salida: str, nombre: str) -> float:
    for linea in salida.splitlines():
        t = linea.strip()
        if t.lower().startswith(nombre.lower()) and "=" in t:
            return float(t.split("=")[1].split()[0].split(",")[0])
    raise AssertionError(f"{nombre} no está en la salida:\n{salida}")


def _macro(d: dict, mas: str, menos: str) -> str:
    a0, gbw, ro = float(d["a0"]), float(d["gbw"]), float(d["ro"])
    c = 1 / (2 * math.pi * gbw / a0 * 1000)
    return (f"EA x 0 {mas} {menos} {a0!r}\nRP x y 1000\nCP y 0 {c!r}\n"
            f"EB z 0 y 0 1\nRO z o {ro!r}\n")


@pytest.mark.parametrize("nombre", sorted(OPAMPS))
@pytest.mark.parametrize("montaje", ["inversor", "no_inversor"])
def test_fh_y_zout_contra_ngspice(nombre, montaje):
    d = OPAMPS[nombre]
    a = analiza_opamp_real(montaje, "1k", "99k", opamp=nombre, f_impedancia="1 kHz")
    entrada = ("R1 i n 1k\n" if montaje == "inversor" else "R1 n 0 1k\n")
    mas = "0" if montaje == "inversor" else "i"
    base = "op\nVIN i 0 DC 0 AC 1\n" + entrada + "RF n o 99k\n" + _macro(d, mas, "n")
    gbw = float(d["gbw"])
    with tempfile.TemporaryDirectory() as dd:
        datos = os.path.join(dd, "g.dat")
        _corre(base + (
            ".control\nset numdgt=16\nset wr_singlescale\n"
            f"ac dec 4000 {gbw / float(d['a0']) / 100!r} {gbw * 10!r}\n"
            f"wrdata {datos} mag(v(o))\n.endc\n.end\n"))
        with open(datos, encoding="utf-8") as fh_:
            filas = [tuple(float(x) for x in l.split()) for l in fh_ if l.strip()]
    g0 = filas[0][1]
    objetivo = g0 / math.sqrt(2)
    fh = None
    for (f0_, g_a), (f1_, g_b) in zip(filas, filas[1:]):
        if g_a >= objetivo > g_b:
            t = (g_a - objetivo) / (g_a - g_b)
            fh = math.exp(math.log(f0_) + t * (math.log(f1_) - math.log(f0_)))
            break
    assert fh is not None
    assert fh == pytest.approx(float(a.mna_fh), rel=1e-4)
    # Impedancia de salida en 1 kHz: Vin = 0 y 1 A en la salida.
    z = (base.replace("AC 1", "AC 0") + "IT 0 o DC 0 AC 1\n"
         ".control\nset numdgt=15\nac lin 1 1000 1000\nprint mag(v(o))\n.endc\n.end\n")
    zout = _valor(_corre(z), "mag(v(o))")
    assert zout == pytest.approx(float(a.ro_f), rel=1e-3)
    assert zout == pytest.approx(float(a.mna_ro), rel=1e-9)


@pytest.mark.parametrize("nombre", sorted(OPAMPS))
@pytest.mark.parametrize("montaje", ["inversor", "no_inversor"])
def test_error_de_continua_contra_ngspice(nombre, montaje):
    """Vos, IB+ e IB− con R+ = R1∥Rf: ngspice frente a las contribuciones."""
    d = OPAMPS[nombre]
    a = analiza_opamp_real(montaje, "1k", "99k", opamp=nombre, r_mas="comp")
    vos, ib, ios = float(d["vos"]), float(d["ib"]), float(d["ios"])
    ib_mas, ib_menos = ib + ios / 2, ib - ios / 2
    rm = 1000 * 99000 / 100000
    entrada = ("R1 i n 1k\nVIN i 0 DC 0\n" if montaje == "inversor" else "R1 n 0 1k\nVIN i 0 DC 0\n")
    # V+ real = nudo q; R+ de q a la señal (masa o i), Vos de q a la entrada del op-amp.
    senal = "0" if montaje == "inversor" else "i"
    texto = ("dc\n" + entrada + "RF n o 99k\n"
             f"RM q {senal} {rm!r}\nVOS pp q DC {vos!r}\n"
             f"IBP q 0 DC {ib_mas!r}\nIBN n 0 DC {ib_menos!r}\n"
             + _macro(d, "pp", "n").replace("RO z o", "RO z o") +
             ".control\nset numdgt=15\nop\nprint v(o)\n.endc\n.end\n")
    vo = _valor(_corre(texto), "v(o)")
    # El macromodelo tiene A0 y Ro finitas: el error ideal (las contribuciones)
    # se cumple salvo por el error de ganancia, que se acota.
    esperado = sum(float(v) for n, v in a.contribuciones[:3])
    assert vo == pytest.approx(esperado, rel=5e-3, abs=1e-9)
