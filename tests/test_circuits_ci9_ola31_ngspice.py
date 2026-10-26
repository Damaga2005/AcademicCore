# SPDX-License-Identifier: MIT
"""CI-9 ola 31: pico real de cada etapa de la cascada contra **ngspice**.

Complementa `test_circuits_ci9_ola31_oraculos.py` (sympy exacto, topologías
de un op-amp) con las topologías de **varios** op-amps (KHN, Tow-Thomas,
GIC) y cascadas largas, donde escribir el esquema a mano sería repetir el
constructor del netlist.

Independiente en el **solucionador** (ngspice) y en la **búsqueda del
máximo** (barrido logarítmico denso y refinado lineal alrededor del máximo,
leídos de `wrdata`); **no** en el netlist ni en el macromodelo, que ngspice
recibe de `circuito_cascada(etapas, OpAmpReal)`. El máximo de ngspice es un
muestreo: nunca puede superar al exacto y tiene que quedarse a 1e-6.

``external``: no bloquea la suite normal.
"""

from __future__ import annotations

import math
import os
import shutil
import subprocess
import tempfile
from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits.contrato import con_precision
from academic_core.domain.engineering.circuits.filtros import (
    circuito_cascada,
    circuito_etapa,
    disena_filtro,
)
from academic_core.domain.engineering.circuits.filtros_opamp import analiza_opamps
from academic_core.domain.engineering.circuits.filtros_topologias import OpAmpReal

_NGSPICE = shutil.which("ngspice_con") or shutil.which("ngspice")

pytestmark = [
    pytest.mark.external,
    pytest.mark.skipif(_NGSPICE is None, reason="ngspice no está instalado"),
]

_REJILLA = tuple(Decimal(10) * Decimal(2) ** i for i in range(13))   # 10 Hz … 40,96 kHz
_MODELO = OpAmpReal(Decimal("1e5"), Decimal("1e5"), Decimal("3e5"),
                    Decimal("5000"), Decimal("300"))


def _spice(circuito) -> str:
    lineas = ["cascada"]
    for c in circuito.components:
        t = c.type
        if t in ("R", "L", "C"):
            lineas.append(f"{c.ref} {c.pins['1']} {c.pins['2']} "
                          f"{c.value.to_base():.17e}")
        elif t == "V":
            ac = " AC 1" if c.ref == "V1" else ""
            lineas.append(f"{c.ref} {c.pins['+']} {c.pins['-']} DC 0{ac}")
        elif t in ("E", "G"):
            a, b = c.pins["+"], c.pins["-"]
            if t == "G":   # ngspice: G inyecta en n−; el dominio, en «+»
                a, b = b, a
            lineas.append(f"{c.ref} {a} {b} {c.parameters['cp']} "
                          f"{c.parameters['cn']} {c.value.to_base():.17e}")
        elif t == "O":
            lineas.append(f"E{c.ref} {c.pins['o']} 0 {c.pins['+']} "
                          f"{c.pins['-']} 1e9")
        else:
            raise AssertionError(f"tipo sin traducir: {t}")
    return "\n".join(lineas) + "\n"


def _barrido(netlist: str, analisis: str, nudos: list) -> list:
    """`[(f, |V(n1)|, |V(n2)|, …)]` de ngspice con `wrdata`."""
    with tempfile.TemporaryDirectory() as d:
        ruta, datos = os.path.join(d, "c.cir"), os.path.join(d, "c.dat")
        vectores = " ".join(f"mag(v({n}))" for n in nudos)
        texto = netlist + (
            ".control\nset wr_singlescale\nset wr_vecnames\nset numdgt=16\n"
            f"{analisis}\nwrdata {datos} {vectores}\n.endc\n.end\n")
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write(texto)
        subprocess.run([_NGSPICE, "-b", "-o", os.path.join(d, "c.log"), ruta],
                       capture_output=True, text=True, timeout=300)
        with open(datos, encoding="utf-8") as fh:
            filas = [linea.split() for linea in fh.read().splitlines()[1:] if linea.strip()]
    return [tuple(float(x) for x in fila) for fila in filas]


def _maximo_ngspice(netlist: str, nudo: str, peso: bool) -> float:
    f_lo, f_hi = float(min(_REJILLA)), float(max(_REJILLA))
    grueso = _barrido(netlist, f"ac dec 2000 {f_lo} {f_hi}", [nudo])

    def valor(fila):
        return fila[1] * (2 * math.pi * fila[0] if peso else 1.0)

    k = max(range(len(grueso)), key=lambda i: valor(grueso[i]))
    a = grueso[max(k - 1, 0)][0]
    b = grueso[min(k + 1, len(grueso) - 1)][0]
    if b <= a:
        return valor(grueso[k])
    fino = _barrido(netlist, f"ac lin 4001 {a} {b}", [nudo])
    return max(max(valor(fila) for fila in fino), valor(grueso[k]))


CASOS = [
    # (tipo, respuesta y bordes, opciones del diseño) → topologías
    ("eliptico", dict(fp="1000", ap_db="1", fs="2000", as_db="40"), {}),        # KHN
    ("chebyshev1", dict(fp="1000", ap_db="1", fs="1300", as_db="40"),
     {"alta_q": "tow-thomas"}),                                              # Tow-Thomas
    ("butterworth", dict(fp="1000", ap_db="3.0103", fs="4000", as_db="60", n=5),
     {}),                                                                    # SK×2 + RC
]


@pytest.mark.parametrize("tipo,bordes,opciones", CASOS)
def test_pico_real_de_cada_etapa_contra_ngspice(tipo, bordes, opciones):
    filtro = disena_filtro(tipo, **bordes, **opciones)
    etapas = filtro.etapas
    assert len(etapas) >= 2
    with con_precision():
        res = analiza_opamps(etapas, circuito_etapa, _REJILLA,
                             ajuste=Decimal(1), vin_pico=Decimal(1),
                             vos=None, ib=None, en=None, opamp=_MODELO,
                             circuito_cascada=circuito_cascada)
        netlist = _spice(circuito_cascada(etapas, _MODELO))
    assert res.real_motivo == "", res.real_motivo
    assert len(res.excursion_real) == len(etapas)
    slews = []
    for etapa_i, amp, _f in res.excursion_real:
        nudo = "out" if etapa_i == len(etapas) else f"s{etapa_i}"
        muestra = _maximo_ngspice(netlist, nudo, peso=False)
        assert muestra <= float(amp) * (1 + 1e-9), (etapa_i, muestra, amp)
        assert muestra == pytest.approx(float(amp), rel=1e-6), (etapa_i, muestra, amp)
        slews.append(_maximo_ngspice(netlist, nudo, peso=True))
    assert max(slews) == pytest.approx(float(res.sr_real), rel=1e-6)
