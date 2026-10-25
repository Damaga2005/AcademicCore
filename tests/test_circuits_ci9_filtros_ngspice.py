# SPDX-License-Identifier: MIT
"""CI-9 (olas 21–23): los netlists de los filtros contra **ngspice real**.

ngspice es una implementación independiente del MNA del proyecto. Se le
pasa el mismo netlist (escrito aquí, sin pasar por el dominio) y se compara
`V(out)` en alterna con la `H(s)` de diseño. El op-amp ideal `O` se escribe
como una fuente `E` de ganancia 1e9 (ngspice no tiene nulor), así que la
tolerancia es 1e-6 relativa; las escaleras LC y los OTA (`G`) no la
necesitan. ``external``: no bloquea la suite normal.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits.contrato import con_precision
from academic_core.domain.engineering.circuits.filtros import (
    circuito_etapa,
    disena_filtro,
)
from academic_core.domain.engineering.circuits.filtros_lc import (
    circuito_escalera,
    desnormaliza,
    factor_terminaciones,
    sintetiza_escalera,
)
from academic_core.domain.engineering.circuits.filtros_aprox import prototipo
from academic_core.domain.engineering.circuits.filtros_topologias import disena_etapa
from academic_core.domain.engineering.math.decimal_complex import DecimalComplex
from academic_core.domain.engineering.math.trig import decimal_pi

pytestmark = [
    pytest.mark.external,
    pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está instalado"),
]


def _spice(circuito) -> str:
    lineas = ["filtro"]
    for c in circuito.components:
        t = c.type
        if t in ("R", "L", "C"):
            lineas.append(f"{c.ref} {c.pins['1']} {c.pins['2']} {c.value.to_base():.17e}")
        elif t == "V":
            ac = " AC 1" if c.ref == "V1" else ""
            lineas.append(f"{c.ref} {c.pins['+']} {c.pins['-']} DC 0{ac}")
        elif t in ("E", "G"):
            # ngspice: G inyecta en n− (sale de n+); el dominio inyecta en «+».
            a, b = c.pins["+"], c.pins["-"]
            if t == "G":
                a, b = b, a
            lineas.append(f"{c.ref} {a} {b} {c.parameters['cp']} "
                          f"{c.parameters['cn']} {c.value.to_base():.17e}")
        elif t == "O":
            lineas.append(f"E{c.ref} {c.pins['o']} 0 {c.pins['+']} {c.pins['-']} 1e9")
        else:
            raise AssertionError(f"tipo sin traducir: {t}")
    return "\n".join(lineas) + "\n"


def _ngspice(circuito, f: Decimal) -> complex:
    texto = _spice(circuito) + (
        ".control\nset numdgt=15\n"
        f"ac lin 1 {f} {f}\nprint vr(out) vi(out)\n.endc\n.end\n")
    with tempfile.TemporaryDirectory() as d:
        ruta = os.path.join(d, "f.cir")
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write(texto)
        log = os.path.join(d, "f.log")
        # `-o`: ngspice 47 en Windows no escribe `print` en stdout con `-b`.
        subprocess.run(["ngspice", "-b", "-o", log, ruta], capture_output=True,
                       text=True, timeout=60)
        with open(log, encoding="utf-8", errors="replace") as fh:
            salida = fh.read()
    valores = {}
    for linea in salida.splitlines():
        for clave in ("vr(out)", "vi(out)"):
            if linea.strip().startswith(clave):
                valores[clave] = float(linea.split("=")[1])
    return complex(valores["vr(out)"], valores["vi(out)"])


def _h(tf, f) -> complex:
    with con_precision():
        v = tf.evaluate(DecimalComplex(Decimal(0), 2 * decimal_pi() * Decimal(f)))
    return complex(float(v.re), float(v.im))


@pytest.mark.parametrize("tecnologia,forma,q", [
    ("ota", "pb", "0.8"), ("ota", "pbanda", "6"), ("gic", "pbanda", "6"),
    ("gic", "pa", "2"), ("rc", "pb", "0.7"),
])
def test_etapas_contra_ngspice(tecnologia, forma, q):
    with con_precision():
        etapa = disena_etapa(forma, Decimal(1000), Decimal(q), Decimal("1e-8"),
                             tecnologia=tecnologia)
        circuito = circuito_etapa(etapa)
    for f in (Decimal(300), Decimal(1000), Decimal(2700)):
        esperado = _h(etapa.tf, f)
        obtenido = _ngspice(circuito, f)
        assert abs(obtenido - esperado) <= 1e-6 * abs(esperado), (f, obtenido, esperado)


@pytest.mark.parametrize("tipo,n", [("chebyshev1", 5), ("eliptico", 5), ("bessel", 4)])
def test_escalera_lc_contra_ngspice(tipo, n):
    filtro = disena_filtro(tipo, "1000", "1", "2000", "40", n=n)
    with con_precision():
        escalera = sintetiza_escalera(prototipo(tipo, n, Decimal(1), Decimal(40),
                                                Decimal(2)))
        ramas, rs, rl = desnormaliza(escalera, "paso_bajo",
                                     2 * decimal_pi() * Decimal(1000), None, None,
                                     Decimal(50))
        circuito = circuito_escalera(ramas, rs, rl)
        factor = float(factor_terminaciones(rs, rl))
    for f in (Decimal(400), Decimal(1000), Decimal(3000)):
        esperado = _h(filtro.tf, f)
        obtenido = _ngspice(circuito, f) * factor
        assert abs(obtenido - esperado) <= 1e-9 * max(abs(esperado), 1e-3), f


def test_excursion_real_del_opamp_contra_barrido_denso_de_ngspice():
    """Ola 31: el pico exacto del netlist real contra el máximo de ngspice.

    Independiente en el **solucionador y la búsqueda del máximo** (ngspice
    barre 7001 puntos en 50–400 Hz; el dominio resuelve la función de red
    exacta y la deriva); **no** en el macromodelo, que ambos reciben del
    mismo `circuito_etapa(etapa, OpAmpReal)`. Un Sallen-Key n=2, un caso.
    """
    from academic_core.domain.engineering.circuits.filtros_opamp import analiza_opamps
    from academic_core.domain.engineering.circuits.filtros_topologias import OpAmpReal

    opamp = OpAmpReal(Decimal("1e5"), Decimal("1e5"), None,
                      Decimal("10000"), Decimal("100"))
    rejilla = tuple(Decimal(10) * Decimal(2) ** i for i in range(13))
    with con_precision():
        etapa = disena_etapa("pb", Decimal(1000), Decimal("0.7"), Decimal("1e-8"))
        res = analiza_opamps((etapa,), circuito_etapa, rejilla,
                             ajuste=Decimal(1), vin_pico=Decimal(1),
                             vos=None, ib=None, en=None, opamp=opamp)
        circuito = circuito_etapa(etapa, opamp, fuentes=True)
    _e, pico, _f = res.excursion_real[0]
    texto = _spice(circuito) + (
        ".control\nset numdgt=15\nac lin 7001 50 400\n"
        "let m = vecmax(mag(v(out)))\nprint m\n.endc\n.end\n")
    with tempfile.TemporaryDirectory() as d:
        ruta, log = os.path.join(d, "f.cir"), os.path.join(d, "f.log")
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write(texto)
        subprocess.run(["ngspice", "-b", "-o", log, ruta], capture_output=True,
                       text=True, timeout=120)
        with open(log, encoding="utf-8", errors="replace") as fh:
            salida = fh.read()
    medidas = [float(x.split("=")[1]) for x in salida.splitlines()
               if x.strip().startswith("m =")]
    assert len(medidas) == 1, salida
    assert medidas[0] == pytest.approx(float(pico), rel=1e-6)
