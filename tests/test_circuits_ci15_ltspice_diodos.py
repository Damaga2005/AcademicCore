# SPDX-License-Identifier: MIT
"""CI-15 §18.2 fila 2.10: diodos de ``.asc`` **con nombre de modelo** contra LTspice 26.1.1 (2026-11-27).

Antes el importador ponía a todo diodo con nombre (``1N4148``) los parámetros del editor, con aviso.
Ahora busca el modelo en las directivas ``.model`` del ``.asc`` y en las ``bibliotecas=`` que se le den
(p. ej. ``standard.dio`` de LTspice). Lo lee con el lector de CI-4 (``importa_lib``) y añade lo que el
diodo del motor no tiene: ``Rs`` como resistencia propia en serie y la Vt de LTspice (27 °C, CODATA
1998). Un modelo con parámetros que cambian la continua y el motor no tiene (``BV``, ``IKF``, ``ISR``…)
se importa **con aviso de aproximado**.

* Sin LTspice: 30 ``.asc`` con un ``.model`` aleatorio cada uno (Is, N, Rs y, a veces, BV o IKF),
  ejecutados el 2026-11-27 (``fixtures/ltspice_diodos_2026-11-27.json``). Los no marcados coinciden
  con LTspice a 1e-8. Los marcados tienen que estarlo: ``test_la_marca_es_honesta`` lo comprueba.
* ``external``: **todos** los diodos de ``standard.dio`` (``ACORE_LTSPICE_LIB``, no redistribuible) en un
  circuito, contra LTspice. Los no marcados coinciden a 1e-8, y los que difieren tienen que estar marcados.

Qué **no** demuestra: la dinámica del diodo (Cjo, tt), temperaturas distintas de 27 °C ni ``.lib``
de subcircuitos.
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import random
import re

import pytest
from test_circuits_ci15_ltspice_ejecutado import DIRECTIVAS, LTSPICE, ejecuta_ltspice

from academic_core.domain.circuits.circuits.importa_ltspice import importa_ltspice
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre

FIXTURE = pathlib.Path(__file__).parent / "fixtures" / "ltspice_diodos_2026-11-27.json"
CARPETA_LIB = os.environ.get("ACORE_LTSPICE_LIB", "")
REL = 1e-8


def _asc(diodos, extra=""):
    """``diodos``: [(modelo, R, sentido)]: cada uno, de «a» (5 V) a «mk» por R y diodo a tierra."""
    lineas = ["Version 4", "SHEET 1 4000 4000", "SYMBOL voltage 0 0 R0", "SYMATTR InstName V1",
              "SYMATTR Value 5", "FLAG 0 16 a", "FLAG 0 96 0"]
    for k, (modelo, r, sentido) in enumerate(diodos, start=1):
        x = 200 * k
        lineas += [f"SYMBOL res {x} 0 R0", f"SYMATTR InstName R{k}", f"SYMATTR Value {r}",
                   f"FLAG {x + 16} 16 a", f"FLAG {x + 16} 96 m{k}",
                   f"SYMBOL diode {x} 200 R0", f"SYMATTR InstName D{k}", f"SYMATTR Value {modelo}"]
        a, b = (f"m{k}", "0") if sentido else ("0", f"m{k}")
        lineas += [f"FLAG {x + 16} 200 {a}", f"FLAG {x + 16} 264 {b}"]
    return "\n".join(lineas) + "\n" + DIRECTIVAS + extra


def genera_asc_diodo(semilla: int):
    """Un diodo con un ``.model`` propio. → (texto, ¿lleva BV o IKF?)."""
    r = random.Random(9100 + semilla)
    params = [f"Is={r.choice(['1e-14', '2.52n', '1e-9', '0.1u'])}", f"N={r.choice(['1', '1.5', '1.752', '2'])}"]
    if r.random() < 0.7:
        params.append(f"Rs={r.choice(['0.568', '2.2', '10', '0'])}")
    raro = r.random() < 0.3
    if raro:
        params.append(r.choice(["BV=3 IBV=1m", "IKF=1m", "BV=2.5"]))
    if r.random() < 0.5:
        params.append("Cjo=4p tt=20n")
    nombre = f"DM{semilla}"
    sentido = r.random() < 0.7
    texto = _asc([(nombre, r.choice(["1k", "470", "100"]), sentido)],
                 f"TEXT 0 -280 Left 2 !.model {nombre} D({' '.join(params)})\n")
    return texto, raro


def _datos():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def _motor(texto, bibliotecas=()):
    imp = importa_ltspice(texto, "d", bibliotecas=bibliotecas)
    out = dict(corre(imp.circuito, Analisis("OP")).puntos)
    marcados = set()
    for a in imp.avisos:
        if a.startswith(("aproximado:", "parámetros por defecto del editor")):   # las dos marcas
            marcados |= set(re.findall(r"\b(D\d+) \(", a))
    return {k: float(v) for k, v in out.items()}, marcados


def test_hay_30_casos_y_algunos_con_bv_o_ikf():
    d = _datos()
    assert sorted(int(k) for k in d["casos"]) == list(range(30)) and "LTspice 26.1.1" in d["origen"]
    assert 5 <= sum(genera_asc_diodo(s)[1] for s in range(30)) <= 20
    assert sum("Rs=" in genera_asc_diodo(s)[0] and "Rs=0)" not in genera_asc_diodo(s)[0] for s in range(30)) >= 10


@pytest.mark.parametrize("semilla", range(30))
def test_diodo_con_model_propio(semilla):
    caso = _datos()["casos"][str(semilla)]
    texto, raro = genera_asc_diodo(semilla)
    assert hashlib.sha256(texto.encode()).hexdigest() == caso["sha256_asc"]
    v, marcados = _motor(texto)
    assert (marcados == {"D1"}) == raro
    if not raro:
        assert abs(v["m1"] - caso["v"]["m1"]) <= REL * abs(caso["v"]["m1"]), (v["m1"], caso["v"]["m1"])


def test_la_marca_es_honesta():
    """Los marcados (BV o IKF) difieren de LTspice en algún caso: la marca no sobra."""
    difieren = 0
    for s in range(30):
        texto, raro = genera_asc_diodo(s)
        if raro:
            v, _ = _motor(texto)
            m = _datos()["casos"][str(s)]["v"]["m1"]
            difieren += abs(v["m1"] - m) > REL * abs(m)
    assert difieren >= 1


def test_sin_rs_ni_vt_de_ltspice_no_coincide():
    """Con el diodo del editor (lo de antes: sin .model), los casos no coinciden."""
    malos = 0
    for s in range(30):
        texto, raro = genera_asc_diodo(s)
        if raro:
            continue
        sin = re.sub(r"(?m)^TEXT .*!\.model .*\n", "", texto)
        imp = importa_ltspice(sin, "x")
        v = float(dict(corre(imp.circuito, Analisis("OP")).puntos)["m1"])
        m = _datos()["casos"][str(s)]["v"]["m1"]
        malos += abs(v - m) > REL * abs(m)
    assert malos >= 15


@pytest.mark.external
@pytest.mark.skipif(not (LTSPICE.lower().endswith(".exe") and CARPETA_LIB
                         and pathlib.Path(CARPETA_LIB, "standard.dio").exists()),
                    reason="sin ACORE_LTSPICE y ACORE_LTSPICE_LIB")
def test_todos_los_diodos_de_standard_dio():
    datos = pathlib.Path(CARPETA_LIB, "standard.dio").read_bytes()
    texto_lib = datos.decode("utf-16-le" if b"\0" in datos[:20] else "latin-1")
    nombres = sorted({m.group(1) for m in re.finditer(r"(?im)^\s*\.model\s+(\S+)\s+D\b", texto_lib)})
    assert len(nombres) > 100
    exactos = n_marcados = 0
    for i in range(0, len(nombres), 200):          # el motor admite hasta 2000 piezas por circuito
        bloque = nombres[i:i + 200]
        texto = _asc([(n, "1k", True) for n in bloque])
        lt = ejecuta_ltspice(LTSPICE, texto)["v"]
        v, marcados = _motor(texto, bibliotecas=[datos])
        n_marcados += len(marcados)
        for k, n in enumerate(bloque, start=1):
            a, b = v[f"m{k}"], lt[f"m{k}"]
            if f"D{k}" not in marcados:            # sin marca: tiene que coincidir con LTspice
                assert abs(a - b) <= REL * abs(b), (n, a, b)
                exactos += 1
    assert exactos > 50
    marcados = range(n_marcados)
    print(f"\nstandard.dio: {len(nombres)} diodos; {exactos} sin marca y = LTspice a 1e-8; "
          f"{len(marcados)} marcados aproximados")


if __name__ == "__main__":     # regenera el fixture: ACORE_LTSPICE=…\LTspice.exe py -3.12 este_fichero
    casos = {}
    for s in range(30):
        t, _raro = genera_asc_diodo(s)
        r = ejecuta_ltspice(LTSPICE, t)
        casos[str(s)] = {"sha256_asc": hashlib.sha256(t.encode()).hexdigest(), "v": {"m1": r["v"]["m1"]}}
    FIXTURE.write_text(json.dumps({
        "origen": "LTspice 26.1.1 para Windows (winget AnalogDevices.LTspice), -b -ascii",
        "fecha": "2026-11-27", "casos": casos}, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8", newline="\n")
    print(len(casos))
