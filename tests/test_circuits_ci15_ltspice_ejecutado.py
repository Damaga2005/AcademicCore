# SPDX-License-Identifier: MIT
"""CI-15 §18.2 fila 2.10: el importador de ``.asc`` contra **LTspice ejecutado** (2026-11-27).

Los 30 ``.asc`` de ``genera_asc`` (con ``.op`` y tolerancias estrictas añadidas como directivas) se
dan a **LTspice 26.1.1 para Windows** (``LTspice.exe -netlist`` y ``-b -ascii``). De LTspice se toman
dos cosas: la **netlist** que escribe del esquema (qué pin va a qué red) y la **tensión de cada red**
de su ``.raw``. Lo medido el 2026-11-27 está en ``fixtures/ltspice_ejecutado_2026-11-27.json`` con el
SHA-256 de cada ``.asc``; así la comparación corre también donde no hay LTspice (la CI).

* Conectividad: la partición de pines en redes del importador = la de la netlist de LTspice.
* Tensiones: motor = LTspice a 1e-8 relativo (1e-12 V absolutos). LTspice corre con ``reltol=1e-9``,
  ``vntol=1e-12`` y ``gmin`` anulado; el ``.raw`` ASCII trae 16 cifras.
* Con ``ACORE_LTSPICE`` apuntando a ``LTspice.exe``, la prueba ``external`` vuelve a ejecutar LTspice
  y compara con el fixture: si LTspice cambiase, se vería.

Qué **no** demuestra: piezas distintas de ``res``/``voltage`` (``cap``/``ind``/``diode`` solo contra
los ``.net`` del corpus en la ola 48), versiones de LTspice anteriores a 26.1.1, ni macOS.
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
import subprocess
import tempfile

import pytest

from academic_core.domain.circuits.circuits.importa_ltspice import importa_ltspice
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from test_circuits_ci15_asc_falstad_nodal import R_SPICE, V_SPICE, genera_asc, mna_exacto

FIXTURE = pathlib.Path(__file__).parent / "fixtures" / "ltspice_ejecutado_2026-11-27.json"
LTSPICE = os.environ.get("ACORE_LTSPICE", "")
DIRECTIVAS = ("TEXT 0 -200 Left 2 !.op\n"
              "TEXT 0 -240 Left 2 !.options reltol=1e-9 abstol=1e-18 vntol=1e-12 gmin=1e-30\n")
REL, ABS = 1e-8, 1e-12


def asc_para_ltspice(semilla: int) -> str:
    return genera_asc(semilla)[0] + DIRECTIVAS


def ejecuta_ltspice(exe: str, texto: str) -> dict:
    """→ {"red": {(ref, nodo k): red}, "v": {red: tensión}} según LTspice."""
    with tempfile.TemporaryDirectory() as d:
        asc = pathlib.Path(d) / "c.asc"
        asc.write_text(texto, encoding="utf-8", newline="\n")
        subprocess.run([exe, "-netlist", str(asc)], capture_output=True, timeout=120, check=False)
        subprocess.run([exe, "-b", "-ascii", str(asc)], capture_output=True, timeout=120, check=False)
        net = (pathlib.Path(d) / "c.net").read_bytes()
        raw = (pathlib.Path(d) / "c.raw").read_bytes()
    net = net.decode("utf-16-le" if b"\0" in net[:20] else "utf-8")
    raw = raw.decode("utf-16-le" if b"\0" in raw[:20] else "utf-8")
    red = {}
    for linea in net.splitlines():
        m = re.match(r"^([RV]\d+)\s+(\S+)\s+(\S+)\s", linea)
        if m:
            red[f"{m.group(1)}:1"], red[f"{m.group(1)}:2"] = m.group(2), m.group(3)
    cab, valores = raw.split("Values:", 1)
    nombres = re.findall(r"^\s*\d+\s+(\S+)\s+\S+\s*$", cab.rsplit("Variables:", 1)[1], re.MULTILINE)
    nums = re.findall(r"[-+]?\d+(?:\.\d+)?(?:e[-+]?\d+)?", valores)[1:]   # el primero es el n.º de punto
    assert len(nums) == len(nombres), (nombres, nums)
    v = {}
    for nombre, x in zip(nombres, nums):
        mm = re.fullmatch(r"V\((.+)\)", nombre, re.IGNORECASE)
        if mm:
            v[mm.group(1).lower()] = float(x)
    return {"red": red, "v": v}


def _datos():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def _particion(pares: dict) -> set:
    grupos = {}
    for pin, red in pares.items():
        grupos.setdefault(red, set()).add(pin)
    return {frozenset(g) for g in grupos.values()}


def _igual(x, y):
    return abs(x - y) <= max(ABS, REL * max(abs(x), abs(y)))


def _del_importador(imp) -> dict:
    """{(«R1:1»|«V1:1»…): red}: pin 1/2 de R y +/− de V, como los ordena la netlist de LTspice."""
    orden = {"+": "1", "-": "2", "1": "1", "2": "2"}
    return {f"{ref}:{orden[p]}": red for (ref, p), red in imp.redes_por_pin.items()}


def test_hay_30_casos_con_su_origen():
    d = _datos()
    assert sorted(int(k) for k in d["casos"]) == list(range(30))
    assert "LTspice 26.1.1" in d["origen"]


@pytest.mark.parametrize("semilla", range(30))
def test_el_importador_da_lo_que_dio_ltspice(semilla):
    caso = _datos()["casos"][str(semilla)]
    texto = asc_para_ltspice(semilla)
    assert hashlib.sha256(texto.encode()).hexdigest() == caso["sha256_asc"]
    imp = importa_ltspice(texto, f"lt{semilla}")
    assert _particion(_del_importador(imp)) == _particion(caso["red"])
    out = dict(corre(imp.circuito, Analisis("OP")).puntos)
    for red, v_lt in caso["v"].items():
        assert _igual(float(out[red]), v_lt), (semilla, red, out[red], v_lt)


@pytest.mark.parametrize("semilla", range(30))
def test_ltspice_coincide_con_el_mna_exacto(semilla):
    _, redes, plan = genera_asc(semilla)
    exacto = mna_exacto(redes, plan, {"R": R_SPICE, "V": V_SPICE})
    v = _datos()["casos"][str(semilla)]["v"]
    for red in redes:
        assert _igual(float(exacto[red]), v[red]), (semilla, red, exacto[red], v[red])


@pytest.mark.external
@pytest.mark.skipif(not LTSPICE.lower().endswith(".exe"), reason="sin ACORE_LTSPICE (LTspice.exe)")
@pytest.mark.parametrize("semilla", range(30))
def test_ltspice_de_hoy_da_lo_del_fixture(semilla):
    caso = _datos()["casos"][str(semilla)]
    hoy = ejecuta_ltspice(LTSPICE, asc_para_ltspice(semilla))
    assert _particion(hoy["red"]) == _particion(caso["red"])
    for red, v in caso["v"].items():
        assert _igual(hoy["v"][red], v)


if __name__ == "__main__":     # regenera el fixture: ACORE_LTSPICE=…\LTspice.exe py -3.12 este_fichero
    casos = {}
    for s in range(30):
        t = asc_para_ltspice(s)
        r = ejecuta_ltspice(LTSPICE, t)
        casos[str(s)] = {"sha256_asc": hashlib.sha256(t.encode()).hexdigest(), **r}
    FIXTURE.write_text(json.dumps({
        "origen": "LTspice 26.1.1 para Windows (winget AnalogDevices.LTspice), -netlist y -b -ascii",
        "fecha": "2026-11-27", "casos": casos}, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8", newline="\n")
    print(len(casos))
