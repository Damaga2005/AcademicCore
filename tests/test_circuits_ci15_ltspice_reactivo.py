# SPDX-License-Identifier: MIT
"""CI-15 §18.2 fila 2.10: ``.asc`` con **condensadores, bobinas y diodos** contra LTspice ejecutado.

Lo que ``test_circuits_ci15_ltspice_ejecutado`` dejaba fuera (solo ``res`` y ``voltage``). El
2026-11-27 se dieron a **LTspice 26.1.1** 30 ``.asc`` de ``genera_asc_reactivo``:

* a cada resistencia, al azar, nada, un ``cap`` en paralelo o un ``ind`` en serie, con ``Rser`` sin
  poner, ``Rser=0``, ``0.5`` o ``2m``;
* uno o dos diodos ``D`` (el modelo por defecto de LTspice) con su resistencia, en los dos sentidos.

Lo leído está en ``fixtures/ltspice_reactivo_2026-11-27.json``, con el SHA-256 de cada ``.asc``.

Al ejecutarlo aparecieron **dos fallos** del importador, ya corregidos:

1. LTspice pone **1 mΩ en serie** a toda bobina sin ``Rser`` (con 1 Ω de carga, 0,999 V en lugar de
   1 V). El importador la tomaba ideal y además ignoraba ``Rser``. Ahora la Rser, la dada o la de
   por defecto, entra como resistencia propia, con aviso.
2. El diodo ``D`` llevaba la Vt del editor (25,85 mV), y LTspice usa la de 27 °C con las constantes
   de CODATA 1998 (k/q = 8,617342e-5, deducido de su ``.raw``). La diferencia era de 6e-4 relativo
   en la tensión del diodo. Ahora el modelo ``D`` es el de LTspice; otros nombres siguen con aviso.

Comparaciones, con la tolerancia de la prueba resistiva (1e-8 relativo, 1e-12 V; LTspice con
``reltol=1e-9``):

* la partición de pines de la netlist de LTspice;
* la tensión de cada red.

``test_sin_rser_no_coincide`` comprueba que la tolerancia detecta el fallo 1.

Qué **no** demuestra: modelos de diodo con nombre (``1N4148``: no vienen en el ``.asc``), el
transitorio (solo el punto de trabajo), otras versiones de LTspice, ni macOS.
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import random

import pytest
from test_circuits_ci15_asc_falstad_nodal import GIROS_ASC, R_SPICE, V_SPICE, planea
from test_circuits_ci15_ltspice_ejecutado import (
    DIRECTIVAS,
    LTSPICE,
    _igual,
    _particion,
    ejecuta_ltspice,
)

from academic_core.domain.circuits.circuits.importa_ltspice import importa_ltspice
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre

FIXTURE = pathlib.Path(__file__).parent / "fixtures" / "ltspice_reactivo_2026-11-27.json"
#: pines de los .asy, escritos aquí (copias públicas de spicelib); la netlist de LTspice los contrasta
PINES = {"res": ((16, 16), (16, 96)), "voltage": ((0, 16), (0, 96)), "cap": ((16, 0), (16, 64)),
         "ind": ((16, 16), (16, 96)), "diode": ((16, 0), (16, 64))}
RSER = [None, "Rser=0", "Rser=0.5", "Rser=2m"]


def _pin(sim, k, x, y, giro):
    px, py = PINES[sim][k]
    (a, b), (c, d) = GIROS_ASC[giro]
    return x + a * px + b * py, y + c * px + d * py


def genera_asc_reactivo(semilla: int, rser_cero: bool = False) -> str:
    r = random.Random(7700 + semilla)
    redes, plan = planea(r, R_SPICE, V_SPICE)
    piezas, cuenta = [], {}

    def pon(sim, letra, valor, p, q, linea=None):
        cuenta[letra] = cuenta.get(letra, 0) + 1
        piezas.append((sim, f"{letra}{cuenta[letra]}", valor, p, q, linea))
    for k, (tipo, p, q, txt) in enumerate(plan):
        if tipo == "V":
            pon("voltage", "V", txt, p, q)
            continue
        que = r.choice(["nada", "C", "L"])
        if que == "L":
            rs = r.choice(RSER)                   # se sortea siempre: el mismo circuito
            pon("ind", "L", "1m", p, f"x{k}", "Rser=0" if rser_cero else rs)
            pon("res", "R", txt, f"x{k}", q)
        else:
            pon("res", "R", txt, p, q)
            if que == "C":
                pon("cap", "C", "1u", p, q)
    for j in range(r.randint(1, 2)):
        red = r.choice(redes)
        pon("res", "R", r.choice(["1k", "470", "2.2k"]), red, f"d{j}")
        pon("diode", "D", "D", *((f"d{j}", "0") if r.random() < 0.5 else ("0", f"d{j}")))
    celdas = r.sample([(x, y) for x in range(9) for y in range(7)], len(piezas))
    lineas = ["Version 4", "SHEET 1 2400 1800"]
    for (sim, inst, valor, p, q, linea), (cx, cy) in zip(piezas, celdas):
        x, y, giro = 256 * cx, 256 * cy, r.choice(sorted(GIROS_ASC))
        lineas += [f"SYMBOL {sim} {x} {y} {giro}", f"SYMATTR InstName {inst}", f"SYMATTR Value {valor}"]
        if linea:
            lineas.append(f"SYMATTR SpiceLine {linea}")
        for k, red in enumerate((p, q)):
            lineas.append("FLAG {} {} {}".format(*_pin(sim, k, x, y, giro), red))
    return "\n".join(lineas) + "\n" + DIRECTIVAS


def _datos():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def _del_importador(imp) -> dict:
    orden = {"+": "1", "-": "2", "1": "1", "2": "2", "A": "1", "K": "2"}
    return {f"{ref}:{orden[p]}": red for (ref, p), red in imp.redes_por_pin.items()}


def test_hay_30_casos_que_cubren_c_l_d_y_las_rser():
    d = _datos()
    assert sorted(int(k) for k in d["casos"]) == list(range(30)) and "LTspice 26.1.1" in d["origen"]
    textos = [genera_asc_reactivo(s) for s in range(30)]
    for sim in ("cap", "ind", "diode"):
        assert sum(f"SYMBOL {sim} " in t for t in textos) >= 10, sim
    lineas = {ln for t in textos for ln in t.splitlines()}
    for rs in RSER[1:]:
        assert f"SYMATTR SpiceLine {rs}" in lineas
    assert sum("SYMBOL ind" in t and t.count("SpiceLine") < t.count("SYMBOL ind") for t in textos) >= 5


@pytest.mark.parametrize("semilla", range(30))
def test_el_importador_da_lo_que_dio_ltspice(semilla):
    caso = _datos()["casos"][str(semilla)]
    texto = genera_asc_reactivo(semilla)
    assert hashlib.sha256(texto.encode()).hexdigest() == caso["sha256_asc"]
    imp = importa_ltspice(texto, f"ltx{semilla}")
    assert _particion(_del_importador(imp)) == _particion(caso["red"])
    out = dict(corre(imp.circuito, Analisis("OP")).puntos)
    for red, v_lt in caso["v"].items():
        assert _igual(float(out[red]), v_lt), (semilla, red, out[red], v_lt)


def test_sin_rser_no_coincide():
    """Con todas las bobinas ideales (Rser=0 en el .asc) el motor ya no da lo de LTspice en
    algún caso: la Rser de 1 mΩ por defecto se ve con esta tolerancia."""
    malos = 0
    for s in range(30):
        texto = genera_asc_reactivo(s, rser_cero=True)
        if texto == genera_asc_reactivo(s):
            continue
        out = dict(corre(importa_ltspice(texto, "z").circuito, Analisis("OP")).puntos)
        malos += any(not _igual(float(out[red]), v) for red, v in _datos()["casos"][str(s)]["v"].items())
    assert malos >= 5


@pytest.mark.external
@pytest.mark.skipif(not LTSPICE.lower().endswith(".exe"), reason="sin ACORE_LTSPICE (LTspice.exe)")
@pytest.mark.parametrize("semilla", range(30))
def test_ltspice_de_hoy_da_lo_del_fixture(semilla):
    caso = _datos()["casos"][str(semilla)]
    hoy = ejecuta_ltspice(LTSPICE, genera_asc_reactivo(semilla))
    assert _particion(hoy["red"]) == _particion(caso["red"])
    for red, v in caso["v"].items():
        assert _igual(hoy["v"][red], v)


if __name__ == "__main__":     # regenera el fixture: ACORE_LTSPICE=…\LTspice.exe py -3.12 este_fichero
    casos = {}
    for s in range(30):
        t = genera_asc_reactivo(s)
        casos[str(s)] = {"sha256_asc": hashlib.sha256(t.encode()).hexdigest(), **ejecuta_ltspice(LTSPICE, t)}
    FIXTURE.write_text(json.dumps({
        "origen": "LTspice 26.1.1 para Windows (winget AnalogDevices.LTspice), -netlist y -b -ascii",
        "fecha": "2026-11-27", "casos": casos}, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8", newline="\n")
    print(len(casos))
