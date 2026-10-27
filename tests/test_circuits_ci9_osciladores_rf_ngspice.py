# SPDX-License-Identifier: MIT
"""CI-9 ola 32: osciladores de RF y cristal contra **ngspice** (``external``).

- Colpitts y Hartley de **pequeña señal** en transitorio (ngspice, `uic`,
  corriente inicial en la bobina) en la `gm` crítica del dominio: la
  frecuencia por cruces por cero tiene que ser la de la fórmula. El Hartley
  con mutuo usa el acoplamiento `K` de ngspice, que el motor F8-L no tiene:
  es el transitorio que el dominio declara no disponible.
- Un **Colpitts con BJT real** (Gummel-Poon de ngspice, polarizado por
  divisor, `RE` sin desacoplar, sin capacidades de unión): oscila, crece
  hasta que la no linealidad limita la amplitud, y su frecuencia en régimen
  queda a menos del 1 % de la fórmula (la cota es la del modelo físico: la
  carga de `rπ` y de la polarización sobre `C2`).
- El **cristal** BVD en alterna: el mínimo de `|Z|` en `fs` y el máximo en
  `fp`, refinados por barrido lineal.

Independencia: ngspice resuelve con su propio integrador y su propio MNA; los
netlists de pequeña señal se escriben aquí a partir del esquema de libro, no
con los constructores del dominio.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits.contrato import con_precision
from academic_core.domain.engineering.circuits.osciladores import (
    disena_colpitts,
    disena_cristal,
    disena_hartley,
)

_NGSPICE = shutil.which("ngspice_con") or shutil.which("ngspice")

pytestmark = [
    pytest.mark.external,
    pytest.mark.skipif(_NGSPICE is None, reason="ngspice no está instalado"),
]


def _corre(texto: str, vectores: str) -> list:
    with tempfile.TemporaryDirectory() as d:
        ruta, datos = os.path.join(d, "o.cir"), os.path.join(d, "o.dat")
        texto = texto.replace("@DATOS@", f"wrdata {datos} {vectores}")
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write(texto)
        subprocess.run([_NGSPICE, "-b", "-o", os.path.join(d, "o.log"), ruta],
                       capture_output=True, text=True, timeout=600)
        with open(datos, encoding="utf-8") as fh:
            return [tuple(float(x) for x in linea.split())
                    for linea in fh.read().splitlines() if linea.strip()]


def _frecuencia(filas: list, desde: float) -> float:
    """Frecuencia por cruces ascendentes (sin la media) desde `desde` s."""
    datos = [(t, v) for t, v in filas if t >= desde]
    media = sum(v for _t, v in datos) / len(datos)
    cruces = []
    for (t0, v0), (t1, v1) in zip(datos, datos[1:]):
        a, b = v0 - media, v1 - media
        if a <= 0 < b:
            cruces.append(t0 - a * (t1 - t0) / (b - a))
    assert len(cruces) >= 10, len(cruces)
    return (len(cruces) - 1) / (cruces[-1] - cruces[0])


@pytest.mark.parametrize("l,c1,c2", [("10e-6", "1e-9", "1e-9"),
                                     ("10e-6", "1e-9", "4e-9")])
def test_colpitts_pequena_senal_en_la_gm_critica(l, c1, c2):
    with con_precision():
        osc = disena_colpitts(l, c1, c2)
    r = 1000.0
    gm = float(osc.ganancia_minima) / r
    f0 = float(osc.f0)
    paso = 1 / (f0 * 2000)
    netlist = (
        "colpitts ps\n"
        f"L1 b c {l} ic=1e-6\nC2 b 0 {c2}\nC1 c 0 {c1}\nR1 c 0 {r}\n"
        f"G1 c 0 b 0 {gm!r}\n"
        f".options reltol=1e-9 abstol=1e-18 vntol=1e-12\n.control\n"
        f"tran {paso!r} {30 / f0!r} 0 {paso!r} uic\n@DATOS@\n.endc\n.end\n")
    f = _frecuencia(_corre(netlist, "v(b)"), 10 / f0)
    assert f == pytest.approx(f0, rel=1e-5)


def test_hartley_acoplado_con_k_en_la_gm_critica():
    l1, l2, c, m = "10e-6", "5e-6", "1e-9", "2e-6"
    with con_precision():
        osc = disena_hartley(l1, l2, c, m)
    r = 1000.0
    gm = float(osc.ganancia_minima) / r
    f0 = float(osc.f0)
    k = float(m) / (float(l1) * float(l2)) ** 0.5
    paso = 1 / (f0 * 2000)
    # Acoplamiento aditivo: los puntos en b y en la toma de L1 (b → toma → c).
    netlist = (
        "hartley ps\n"
        f"L2 b 0 {l2} ic=1e-6\nL1 0 c {l1} ic=-1e-6\nK1 L2 L1 {k!r}\n"
        f"C1 b c {c}\nR1 c 0 {r}\nG1 c 0 b 0 {gm!r}\n"
        ".options reltol=1e-9 abstol=1e-18 vntol=1e-12\n.control\n"
        f"tran {paso!r} {30 / f0!r} 0 {paso!r} uic\n@DATOS@\n.endc\n.end\n")
    f = _frecuencia(_corre(netlist, "v(b)"), 10 / f0)
    assert f == pytest.approx(f0, rel=1e-5)


def test_colpitts_con_bjt_real_oscila_cerca_de_la_formula():
    with con_precision():
        osc = disena_colpitts("10e-6", "1e-9", "1e-9")
    netlist = (
        "colpitts bjt\nVCC vcc 0 DC 12\nRB1 vcc b 47k\nRB2 b 0 10k\n"
        "RE e 0 470\nRC vcc c 2.2k\nC1 c 0 1n\nL1 c t 10u ic=10u\n"
        "C2 t 0 1n\nCC t b 10n\nQ1 c b e QN\n"
        ".model QN NPN(IS=1e-15 BF=150 VAF=100)\n"
        ".control\ntran 1n 150u 0 1n\n@DATOS@\n.endc\n.end\n")
    filas = _corre(netlist, "v(c)")
    f = _frecuencia(filas, 120e-6)
    assert f == pytest.approx(float(osc.f0), rel=0.01)
    # Oscila de verdad: la excursión en régimen no es un residuo numérico.
    final = [v for t, v in filas if t >= 120e-6]
    assert max(final) - min(final) > 1.0


def test_cristal_minimo_y_maximo_de_z_en_alterna():
    ls, cs, c0, rs = "0.0254", "2.5e-14", "6e-12", "20"
    with con_precision():
        osc = disena_cristal(ls, cs, c0, rs)
        fs = float(osc.f0)
        fp = float(osc.magnitudes["fp"])

    def extremo(centro: float, busca_max: bool) -> float:
        a, b = centro * (1 - 2e-4), centro * (1 + 2e-4)
        for _ in range(3):
            netlist = (
                "cristal\nI1 0 a DC 0 AC 1\n"
                f"L1 a x {ls}\nR1 x y {rs}\nC1 y 0 {cs}\nC2 a 0 {c0}\n"
                ".control\n"
                f"ac lin 2001 {a!r} {b!r}\n@DATOS@\n.endc\n.end\n")
            filas = _corre(netlist, "mag(v(a))")
            k = (max if busca_max else min)(range(len(filas)), key=lambda i: filas[i][1])
            a, b = filas[max(k - 2, 0)][0], filas[min(k + 2, len(filas) - 1)][0]
        return (a + b) / 2

    assert extremo(fs, False) == pytest.approx(fs, rel=1e-7)
    assert extremo(fp, True) == pytest.approx(fp, rel=1e-7)
