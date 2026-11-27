# SPDX-License-Identifier: MIT
"""CI-15 §18.2 fila 2.10: **todos los modelos de diodo** de CircuitJS y **diodos en transitorio** (2026-11-27).

Lo que ``test_circuits_ci15_circuitjs_zener_trap`` dejaba fuera. Es el mismo CircuitJS (compilado del
commit ``8ac55f22`` del corpus); lo leído está en ``fixtures/circuitjs_modelos_2026-11-27.json``.

* **Modelos:** el importador conoce ahora los 15 modelos que CircuitJS trae de serie (``1N5711``,
  ``1N4148``, ``BAT85``, ``1N4004``…, con Rs y ruptura), y lee los que el propio texto define con líneas
  ``34 nombre flags Is Rs N BV``. Antes rehusaba esas líneas. Son 30 circuitos con 2–4 diodos, zéner o LED
  de esos modelos (de serie y ``34`` aleatorios), leídos a t = 5 ms: motor = CircuitJS a 1e-8.
* **Transitorio con diodos:** los de ``genera_falstad_transitorio`` (Euler hacia atrás) con 1–2 diodos,
  zéner o LED. Son 60 pasos de 5 µs desde reposo contra ``integra`` (BE, mismo h, motor exacto).
  Tolerancia: **2e-3** relativa (y 2e-3 V absolutos). En cada paso, CircuitJS da el Newton de un diodo
  por convergido cuando su tensión cambia menos de **0,01 V** entre iteraciones (``Diode.doStep``). Con
  convergencia cuadrática, eso deja un error de hasta ~δ²/(2·N·Vt) ≈ 1e-3 V por paso, que pasa al estado
  de los condensadores. El peor medido es 7,8e-4 en los primeros pasos y 9,8e-5 en el último. En
  continua no se ve (a t = 5 ms CircuitJS lleva miles de pasos refinando la solución, y coincide a
  1e-8). ``test_con_el_diodo_del_editor_no_coincide`` comprueba que la tolerancia sigue viendo un modelo
  equivocado.

Qué **no** demuestra: diodos en el trapecio de CircuitJS (su arranque con i = 0 se probó sin diodos),
el paso adaptativo, ni modelos de otros elementos (transistores, ``32``).
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import random
from decimal import Decimal

import pytest
from test_circuits_ci15_asc_falstad_nodal import genera_falstad
from test_circuits_ci15_circuitjs_transitorio import (
    PASOS,
    H,
    genera_falstad_transitorio,
)
from test_circuits_ci15_circuitjs_zener_trap import PIEZAS

from academic_core.domain.circuits.circuits.importa_falstad import importa_falstad
from academic_core.domain.circuits.circuits.sim_transitorio import integra
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre

FIXTURE = pathlib.Path(__file__).parent / "fixtures" / "circuitjs_modelos_2026-11-27.json"
#: los nombres de los modelos de serie de CircuitJS (``DiodeModel.createModelMap``), escritos aquí
DE_SERIE = ["spice-default", "default", "default-zener", "old-default-led", "default-led",
            "default-optocoupler-led", "1N5711", "1N5712", "BAT85", "1N34", "1N4004", "1N4148",
            "x2n2646-emitter", "~tl431ed-d_ed", "~lm317-dz"]
REL_OP, REL_TRAN, ABS_TRAN = 1e-8, 2e-3, 2e-3


def _rama(r, x, y, red, dj, pieza):
    letra, *resto = pieza.split()
    a, b = ((x + 160, y), (x + 160, y + 64)) if r.random() < 0.5 else ((x + 160, y + 64), (x + 160, y))
    return [f"r {x} {y} {x} {y + 64} 0 {r.choice(['1000.0', '470.0', '220.0'])}",
            f"207 {x} {y} {x + 32} {y} 0 {red}", f"207 {x} {y + 64} {x + 32} {y + 64} 0 {dj}",
            f"{letra} {a[0]} {a[1]} {b[0]} {b[1]} {' '.join(resto)}",
            f"207 {x + 160} {y} {x + 192} {y} 0 {dj}", f"g {x + 160} {y + 64} {x + 160} {y + 96} 0"]


def genera_modelos(semilla: int):
    texto, redes, _plan = genera_falstad(semilla)
    r = random.Random(7100 + semilla)
    lineas, nuevas = [], []
    for j in range(r.randint(2, 4)):
        if r.random() < 0.3:                       # un modelo del propio texto
            nombre = f"cj{j}"
            lineas.append(f"34 {nombre} 0 {r.choice(['1e-12', '4e-9', '2e-7'])} {r.choice(['0', '0.5', '3'])} "
                          f"{r.choice(['1', '1.6', '2.2'])} {r.choice(['0', '0', '4.3', '12'])}")
        else:
            nombre = r.choice(DE_SERIE)
        letra = r.choice(["d", "d", "z", "162"])
        pieza = f"{letra} 2 {nombre}" + (" 1 0 0 0.01" if letra == "162" else "")
        lineas += _rama(r, 1440 + 320 * j, 160 * r.randint(0, 5), r.choice(redes), f"m{j}", pieza)
        nuevas.append(f"m{j}")
    return texto + "\n".join(lineas) + "\n", redes + nuevas


def genera_tran_diodo(semilla: int):
    texto, redes = genera_falstad_transitorio(semilla)
    r = random.Random(7300 + semilla)
    lineas, nuevas = [], []
    for j in range(r.randint(1, 2)):
        lineas += _rama(r, 1760 + 320 * j, 160 * r.randint(0, 6), r.choice(redes), f"q{j}", r.choice(PIEZAS))
        nuevas.append(f"q{j}")
    return texto + "\n".join(lineas) + "\n", redes + nuevas


def _datos():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def _cerca(x, y, rel, ab):
    return abs(x - y) <= max(ab, rel * max(abs(x), abs(y)))


def test_el_fixture_cubre_los_modelos():
    d = _datos()
    assert "8ac55f22a03606579b822b3dccd4dc10de1ddc5b" in d["origen"]
    assert sorted(d["modelos"]) == sorted(str(s) for s in range(30)) == sorted(d["tran"])
    usados = {tok for s in range(30) for ln in genera_modelos(s)[0].splitlines()
              if ln.split()[:1] in (["d"], ["z"], ["162"]) for tok in ln.split()[6:7]}
    assert len(usados & set(DE_SERIE)) >= 12 and any(u.startswith("cj") for u in usados)


@pytest.mark.parametrize("semilla", range(30))
def test_modelos_del_motor_son_los_de_circuitjs(semilla):
    caso = _datos()["modelos"][str(semilla)]
    texto, _redes = genera_modelos(semilla)
    assert hashlib.sha256(texto.encode()).hexdigest() == caso["sha256_texto"]
    imp = importa_falstad(texto, f"m{semilla}")
    assert not any("por defecto del editor" in a for a in imp.avisos), imp.avisos
    out = dict(corre(imp.circuito, Analisis("OP")).puntos)
    for red, v in caso["v"].items():
        assert _cerca(float(out[red]), v, REL_OP, 1e-9), (semilla, red, out[red], v)


_TRAN = {}


def _tran_motor(semilla):
    if semilla not in _TRAN:
        texto, redes = genera_tran_diodo(semilla)
        r = integra(importa_falstad(texto, f"q{semilla}").circuito, tstop=Decimal(PASOS) * Decimal(H), metodo="BE",
                    h=Decimal(H), inicio="reposo", motor="exacto")
        k_de = {round(float(t) / 5e-6): i for i, t in enumerate(r["tiempos"])}
        _TRAN[semilla] = {red: {k: float(r["nudos"][red][i]) if red in r["nudos"] else 0.0 for k, i in k_de.items()}
                          for red in redes}
    return _TRAN[semilla]


@pytest.mark.parametrize("semilla", range(30))
def test_transitorio_con_diodos_es_el_de_circuitjs(semilla):
    caso = _datos()["tran"][str(semilla)]
    texto, _redes = genera_tran_diodo(semilla)
    assert hashlib.sha256(texto.encode()).hexdigest() == caso["sha256_texto"]
    m = _tran_motor(semilla)
    for k, t in enumerate(caso["t"], start=1):
        assert abs(t - k * 5e-6) < 1e-15
        for red, serie in caso["v"].items():
            assert _cerca(m[red][k], serie[k - 1], REL_TRAN, ABS_TRAN), (semilla, red, k, m[red][k], serie[k - 1])


if __name__ == "__main__":
    import sys
    if sys.argv[1] == "casos":
        casos = {"tran": {}, "diodo": {}}
        for s in range(30):
            texto, redes = genera_tran_diodo(s)
            casos["tran"][str(s)] = {"texto": texto, "redes": redes}
            texto, redes = genera_modelos(s)
            casos["diodo"][str(s)] = {"texto": texto, "redes": redes}
        pathlib.Path(sys.argv[2], "casos.json").write_text(json.dumps(casos), encoding="utf-8")
    else:
        res = json.loads(pathlib.Path(sys.argv[2]).read_text(encoding="utf-8"))
        out = {"tran": res["tran"], "modelos": res["diodo"]}
        for s, c in out["tran"].items():
            c["sha256_texto"] = hashlib.sha256(genera_tran_diodo(int(s))[0].encode()).hexdigest()
        for s, c in out["modelos"].items():
            c["sha256_texto"] = hashlib.sha256(genera_modelos(int(s))[0].encode()).hexdigest()
        FIXTURE.write_text(json.dumps({
            "origen": "CircuitJS compilado del commit 8ac55f22a03606579b822b3dccd4dc10de1ddc5b del corpus "
                      "(npm run build), API CircuitJS1 con ontimestep", "fecha": "2026-11-27", **out},
            ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        print("ok")


def test_con_el_diodo_del_editor_no_coincide():
    """Con el modelo de diodo de antes (el del editor: N = 1, Vt = 25,85 mV), la tolerancia de 2e-3 lo ve."""
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.circuits.importa_kicad import _parametros
    malos = 0
    for s in range(30):
        texto, _redes = genera_tran_diodo(s)
        c0 = importa_falstad(texto, "e").circuito
        c = Circuit("e")
        for comp in c0.components:
            c.add(Component(comp.ref, comp.type, comp.value, dict(comp.pins),
                            _parametros("D", "") if comp.type == "D" else comp.parameters))
        r = integra(c, tstop=Decimal(PASOS) * Decimal(H), metodo="BE", h=Decimal(H), inicio="reposo", motor="exacto")
        k_de = {round(float(t) / 5e-6): i for i, t in enumerate(r["tiempos"])}
        caso = _datos()["tran"][str(s)]
        malos += any(not _cerca(float(r["nudos"][red][k_de[k]]) if red in r["nudos"] else 0.0, serie[k - 1],
                                REL_TRAN, ABS_TRAN) for red, serie in caso["v"].items() for k in range(1, PASOS + 1))
    assert malos >= 15
