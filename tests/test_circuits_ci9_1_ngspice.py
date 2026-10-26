# SPDX-License-Identifier: MIT
"""CI-9.1 (ola 33): ``C_j(V)`` con FC contra el diodo de **ngspice** (``external``).

El dominio calcula ``C_j0`` y ``V_bi`` desde la física y aplica la ley de
potencia o, por encima de ``FC·V_bi``, la recta de SPICE. ngspice recibe esos
``CJO``, ``VJ``, ``M`` y ``FC`` (sin ``TT`` ni ``RS``, para que no haya
capacidad de difusión ni caída serie) y su análisis de alterna da la
admitancia del diodo polarizado: ``C = Im(Y)/ω``. Independiente en la
implementación del modelo de capacidad y en el solucionador; no en los
parámetros, que salen del dominio.
"""

from __future__ import annotations

import math
import os
import shutil
import subprocess
import tempfile

import pytest

from academic_core.domain.engineering.circuits.fisica_semiconductores import (
    calc_union_perfil,
)

_NGSPICE = shutil.which("ngspice_con") or shutil.which("ngspice")

pytestmark = [
    pytest.mark.external,
    pytest.mark.skipif(_NGSPICE is None, reason="ngspice no está instalado"),
]


def _c_ngspice(cj0: float, vj: float, m: float, fc: float, v: float) -> float:
    f = 1e6
    texto = (
        "cj\nV1 a 0 DC {v!r} AC 1\nD1 a 0 DM\n"
        ".model DM D(IS=1e-30 CJO={cj0!r} VJ={vj!r} M={m!r} FC={fc!r} TT=0 RS=0)\n"
        ".control\nset numdgt=15\nac lin 1 {f} {f}\nprint i(V1)\n.endc\n.end\n"
    ).format(v=v, cj0=cj0, vj=vj, m=m, fc=fc, f=f)
    with tempfile.TemporaryDirectory() as d:
        ruta, log = os.path.join(d, "c.cir"), os.path.join(d, "c.log")
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write(texto)
        subprocess.run([_NGSPICE, "-b", "-o", log, ruta], capture_output=True,
                       text=True, timeout=60)
        with open(log, encoding="utf-8", errors="replace") as fh:
            lineas = [x for x in fh.read().splitlines() if x.strip().startswith("i(v1)")]
    assert lineas, "ngspice no imprimió i(v1)"
    # «i(v1) = re,im»: la corriente entra por el + de V1; la admitancia es −I.
    re, im = (float(x) for x in lineas[0].split("=")[1].split(","))
    return -im / (2 * math.pi * f)


@pytest.mark.parametrize("perfil,v", [("abrupta", -5.0), ("abrupta", 0.2),
                                      ("abrupta", 0.6), ("gradual", -2.0),
                                      ("gradual", 0.5)])
def test_cj_del_dominio_contra_el_diodo_de_ngspice(perfil, v):
    kw = dict(a="1e20 cm-4") if perfil == "gradual" else {}
    r = calc_union_perfil(perfil, "1e17 cm-3", "1e16 cm-3", v=f"{v} V", fc="0.5",
                          area="1e-4 cm2", ni="1e10 cm-3", **kw)
    assert r.sello.ok
    c = _c_ngspice(float(r.valor["Cj0"]), float(r.valor["Vbi"]),
                   float(r.valor["m"]), 0.5, v)
    assert c == pytest.approx(float(r.valor["Cj"]), rel=1e-6)
