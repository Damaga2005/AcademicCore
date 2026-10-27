# SPDX-License-Identifier: MIT
"""CI-9.10 (ola 35): el análisis de ruido contra el ``.noise`` de **ngspice**.

El circuito (no inversor con fuente de Rs y un RC de salida) se escribe dos
veces: como `Circuit` del dominio con el op-amp ideal `O`, y como netlist de
ngspice con una `E` de 10⁹ (sin ruido). ngspice integra la densidad de
ruido de salida de las resistencias (4kT/R a `temp`) en la banda; el
dominio lo hace por MNA en `s` y Gauss-Legendre. Independiente en el
solucionador y en la integración; la tolerancia (1e-3) es la de la
integración de ngspice sobre su rejilla. ``external``.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits.ruido_circuito import analiza_ruido
from academic_core.domain.engineering.units import Quantity, parse_unit

_NGSPICE = shutil.which("ngspice_con") or shutil.which("ngspice")

pytestmark = [
    pytest.mark.external,
    pytest.mark.skipif(_NGSPICE is None, reason="ngspice no está instalado"),
]


def _q(v, u):
    return Quantity(Decimal(str(v)), parse_unit(u))


@pytest.mark.parametrize("rs,r1,r2,c", [(1000, 1000, 99000, 1e-9), (50, 10000, 10000, 1e-8),
                                        (10000, 2000, 18000, 2.2e-10)])
def test_ruido_de_salida_contra_ngspice(rs, r1, r2, c):
    f1, f2 = 10.0, 1e6
    circ = Circuit("ruido")
    circ.add(Component("V1", "V", _q(0, "V"), {"+": "s", "-": "0"}))
    circ.add(Component("R1", "R", _q(rs, "ohm"), {"1": "s", "2": "p"}))
    circ.add(Component("R2", "R", _q(r1, "ohm"), {"1": "n", "2": "0"}))
    circ.add(Component("R3", "R", _q(r2, "ohm"), {"1": "n", "2": "o"}))
    circ.add(Component("O1", "O", None, {"+": "p", "-": "n", "o": "o"}))
    circ.add(Component("R4", "R", _q(1000, "ohm"), {"1": "o", "2": "f"}))
    circ.add(Component("C1", "C", _q(c, "F"), {"1": "f", "2": "0"}))
    a = analiza_ruido(circ, "f", f1, f2, temperatura="300", por_decada=10)
    assert a.certificado
    texto = (
        "ruido\nV1 s 0 DC 0 AC 1\n"
        f"R1 s p {rs}\nR2 n 0 {r1}\nR3 n o {r2}\nE1 o 0 p n 1e9\n"
        f"R4 o f 1000\nC1 f 0 {c!r}\n"
        ".options temp=26.85\n.control\nset numdgt=12\n"
        f"noise v(f) V1 dec 400 {f1} {f2}\nsetplot noise2\nprint onoise_total\n.endc\n.end\n")
    with tempfile.TemporaryDirectory() as d:
        ruta, log = os.path.join(d, "n.cir"), os.path.join(d, "n.log")
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write(texto)
        subprocess.run([_NGSPICE, "-b", "-o", log, ruta], capture_output=True,
                       text=True, timeout=120)
        with open(log, encoding="utf-8", errors="replace") as fh:
            salida = fh.read()
    lineas = [x for x in salida.splitlines() if x.strip().startswith("onoise_total")]
    assert lineas, salida
    total = float(lineas[0].split("=")[1])
    assert total == pytest.approx(float(a.total_rms), rel=1e-3)
