# SPDX-License-Identifier: MIT
"""CI-15 §18.2 fila 2.10: **transitorio** y **diodos** de Falstad contra CircuitJS ejecutado (2026-11-27).

Lo que ``test_circuits_ci15_circuitjs_ejecutado`` dejaba fuera. CircuitJS es el **compilado del commit
del corpus** (``8ac55f22``, ``npm run build``), con su API de JavaScript; ``ontimestep`` recoge la
tensión de cada red tras cada paso. Lo leído está en ``fixtures/circuitjs_transitorio_2026-11-27.json``,
con el SHA-256 de cada texto.

* **Transitorio:** 30 circuitos de ``genera_falstad_transitorio`` (C en serie y L en paralelo con su
  resistencia, Euler hacia atrás, paso fijo de 5 µs, desde reposo), los 60 primeros pasos (0 a 3 τ). El motor corre
  ``TRAN`` con el **mismo método y el mismo paso** (``BE``, ``h = 5e-6``). Las dos integraciones
  discretas son la misma recurrencia y deben coincidir punto a punto. Tolerancia: 1e-9 relativa
  (1e-9 V absolutos); el peor medido es 5,1e-13 relativo (semilla 28) y 1,7e-10 V absolutos.
* **Diodos:** 30 circuitos de ``genera_falstad`` con uno o dos diodos más (cada uno con su resistencia,
  en los dos sentidos), con el modelo por defecto (``fwdrop`` 0,805904783), ``fwdrop`` dado (bandera 1)
  y el modelo con nombre ``default`` (bandera 2). Se leen a t = 5 ms. Antes el importador les ponía los
  parámetros del editor (N = 1, Vt = 25,85 mV), y el punto de trabajo no coincidía (se avisaba). Ahora
  importa el modelo de CircuitJS: Is de ``fwdrop``, N = 2 y Vt = 0,025865 V. Tolerancia: 1e-8; el
  peor medido es 1,9e-13 relativo.

Qué **no** demuestra: diodos con otro nombre de modelo (``1N4148``…, siguen con aviso), zéner y LED,
diodos en transitorio, la integración trapezoidal de CircuitJS (con ella, ver la otra prueba, una
bobina sin amortiguar no se asienta), ni el paso adaptativo (bandera 64).
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import random

import pytest
from test_circuits_ci15_asc_falstad_nodal import (
    I_FALSTAD,
    R_FALSTAD,
    V_FALSTAD,
    _linea_falstad,
    genera_falstad,
    planea,
)

from academic_core.domain.circuits.circuits.importa_falstad import importa_falstad
from academic_core.domain.circuits.circuits.sim_transitorio import integra
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre

FIXTURE = pathlib.Path(__file__).parent / "fixtures" / "circuitjs_transitorio_2026-11-27.json"
PASOS, H = 60, "5e-6"
REL_TRAN, REL_DIODO, ABS = 1e-9, 1e-8, 1e-9
DIODOS = ["0", "1 0.6", "1 0.7", "2 default"]


def genera_falstad_transitorio(semilla: int, bandera: int = 2):
    """La red de ``planea`` y, a cada resistencia, al azar: nada, un condensador **en serie** por una
    red intermedia «xk» (C = 1e-4/R) o una bobina **en paralelo** (L = R·1e-4). Así el reposo es un
    estado inicial coherente: un C no queda en paralelo con una fuente de tensión ni una L en serie
    con una de corriente (con ``genera_falstad_reactivo`` desde reposo, el motor falla cerrado en esos
    casos, «inconsistent initial conditions», y CircuitJS integra igual). Euler hacia atrás (bandera 2)
    en C y L. → (texto, redes)."""
    r = random.Random(6300 + semilla)
    redes, plan = planea(r, R_FALSTAD, V_FALSTAD, I_FALSTAD)
    celdas = iter(r.sample([(x, y) for x in range(10) for y in range(8)], 2 * len(plan)))
    lineas, todas = [], list(redes)

    def etiqueta(px, py, red):
        return f"g {px} {py} {px} {py + 32} 0" if red == "0" else f"207 {px} {py} {px + 32} {py} 0 {red}"

    def pieza(linea_de, p, q):
        cx, cy = next(celdas)
        x, y = 160 * cx, 160 * cy
        fin = r.choice([(x + 64, y), (x, y + 64), (x - 64, y), (x, y - 64)])
        lineas.append(linea_de(x, y, *fin))
        lineas.append(etiqueta(x, y, p))
        lineas.append(etiqueta(fin[0], fin[1], q))

    for k, (tipo, p, q, txt) in enumerate(plan):
        if tipo == "R":
            valor_r = float(R_FALSTAD[txt])
            que = r.choice(["nada", "C", "L"])
            if que == "C":
                xk = f"x{k}"
                todas.append(xk)
                pieza(lambda *c, v=txt: _linea_falstad("R", *c, v), p, xk)
                pieza(lambda x1, y1, x2, y2, rv=valor_r: f"c {x1} {y1} {x2} {y2} {bandera} {1e-4 / rv!r} 0", xk, q)
            else:
                pieza(lambda *c, v=txt: _linea_falstad("R", *c, v), p, q)
                if que == "L":
                    pieza(lambda x1, y1, x2, y2, rv=valor_r: f"l {x1} {y1} {x2} {y2} {bandera} {rv * 1e-4!r} 0", p, q)
        else:                                       # V: + en el 2.º punto; I: entrega por el 2.º
            pieza(lambda *c, t=tipo, v=txt: _linea_falstad(t, *c, v), q, p)
    r.shuffle(lineas)
    return "$ 1 5.0E-6 10 63 10.0 62\n" + "\n".join(lineas) + "\n", todas


def genera_falstad_diodo(semilla: int):
    """``genera_falstad`` y uno o dos diodos, cada uno de una red a «dj» por una resistencia, y de
    «dj» a tierra (en un sentido o en el otro). → (texto, redes)."""
    texto, redes, _plan = genera_falstad(semilla)
    r = random.Random(6100 + semilla)
    lineas, nuevas = [], []
    for j in range(r.randint(1, 2)):
        red, dj = r.choice(redes), f"d{j}"
        x, y = 1440 + 320 * j, 160 * r.randint(0, 5)
        lineas += [f"r {x} {y} {x} {y + 64} 0 {r.choice(['1000.0', '470.0', '4700.0'])}",
                   f"207 {x} {y} {x + 32} {y} 0 {red}", f"207 {x} {y + 64} {x + 32} {y + 64} 0 {dj}"]
        a, b = ((x + 160, y), (x + 160, y + 64)) if r.random() < 0.5 else ((x + 160, y + 64), (x + 160, y))
        lineas += [f"d {a[0]} {a[1]} {b[0]} {b[1]} {r.choice(DIODOS)}",       # ánodo en (x1, y1)
                   f"207 {x + 160} {y} {x + 192} {y} 0 {dj}", f"g {x + 160} {y + 64} {x + 160} {y + 96} 0"]
        nuevas.append(dj)
    return texto + "\n".join(lineas) + "\n", redes + nuevas


def _datos():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def _cerca(x, y, rel):
    return abs(x - y) <= max(ABS, rel * max(abs(x), abs(y)))


def test_el_fixture_es_del_corpus_y_cubre_los_casos():
    d = _datos()
    assert "8ac55f22a03606579b822b3dccd4dc10de1ddc5b" in d["origen"]
    assert sorted(d["tran"]) == sorted(str(s) for s in range(30))
    assert sorted(d["diodo"]) == sorted(str(s) for s in range(30))
    usados = {ln.split()[5] if ln.split()[5] != "2" else "default"
              for s in range(30) for ln in genera_falstad_diodo(s)[0].splitlines() if ln.startswith("d ")}
    assert usados == {"0", "1", "default"}


_TRAN = {}


def _tran_motor(semilla):
    """Las muestras del motor (``integra``, el integrador de ``corre("TRAN")``, BE de paso fijo
    h = 5 µs desde reposo, motor exacto) de todas las redes. ``corre`` añade el segundo camino
    BE/2, que con h = τ/20 avisa, con razón, de que el paso no da 1e-3; aquí se compara la
    recurrencia discreta, que es lo que integra CircuitJS."""
    from decimal import Decimal
    if semilla not in _TRAN:
        texto, redes = genera_falstad_transitorio(semilla)
        r = integra(importa_falstad(texto, f"t{semilla}").circuito, tstop=Decimal(PASOS) * Decimal(H),
                    metodo="BE", h=Decimal(H), inicio="reposo", motor="exacto")
        k_de = {round(float(t) / 5e-6): i for i, t in enumerate(r["tiempos"])}
        _TRAN[semilla] = {red: {k: float(r["nudos"][red][i]) if red in r["nudos"] else 0.0
                                for k, i in k_de.items()} for red in redes}
    return _TRAN[semilla]


@pytest.mark.parametrize("semilla", range(30))
def test_transitorio_del_motor_es_el_de_circuitjs(semilla):
    caso = _datos()["tran"][str(semilla)]
    texto, redes = genera_falstad_transitorio(semilla)
    assert hashlib.sha256(texto.encode()).hexdigest() == caso["sha256_texto"]
    assert set(caso["v"]) == set(redes)
    motor = _tran_motor(semilla)
    assert len(caso["t"]) == PASOS
    for k, t in enumerate(caso["t"], start=1):
        assert abs(t - k * 5e-6) < 1e-15
        for red, serie in caso["v"].items():
            assert _cerca(motor[red][k], serie[k - 1], REL_TRAN), (semilla, red, k, motor[red][k], serie[k - 1])


def test_el_transitorio_no_es_trivial():
    """En algún caso las redes cambian de verdad entre el paso 1 y el 60 (si no, comparar un
    transitorio sería comparar dos puntos de trabajo)."""
    cambian = sum(any(abs(s[0] - s[-1]) > 1e-3 * max(1, abs(s[-1])) for s in c["v"].values())
                  for c in _datos()["tran"].values())
    assert cambian >= 15


@pytest.mark.parametrize("semilla", range(30))
def test_diodos_del_motor_son_los_de_circuitjs(semilla):
    caso = _datos()["diodo"][str(semilla)]
    texto, redes = genera_falstad_diodo(semilla)
    assert hashlib.sha256(texto.encode()).hexdigest() == caso["sha256_texto"]
    assert set(caso["v"]) == set(redes)
    imp = importa_falstad(texto, f"d{semilla}")
    assert not any("por defecto del editor" in a for a in imp.avisos)
    out = dict(corre(imp.circuito, Analisis("OP")).puntos)
    for red, v in caso["v"].items():
        assert _cerca(float(out[red]), v, REL_DIODO), (semilla, red, out[red], v)


def test_con_el_modelo_del_editor_los_diodos_no_coinciden():
    """Con los parámetros de antes (N = 1, Vt = 25,85 mV) la tolerancia lo detecta."""
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.circuits.importa_kicad import _parametros
    malos = 0
    for s in range(30):
        texto, _redes = genera_falstad_diodo(s)
        c0 = importa_falstad(texto, "m").circuito
        c = Circuit("m")
        for comp in c0.components:
            c.add(Component(comp.ref, comp.type, comp.value, dict(comp.pins),
                            _parametros("D", "") if comp.type == "D" else comp.parameters))
        out = dict(corre(c, Analisis("OP")).puntos)
        malos += any(not _cerca(float(out[red]), v, REL_DIODO) for red, v in _datos()["diodo"][str(s)]["v"].items())
    assert malos >= 20


if __name__ == "__main__":
    # 1) py -3.12 este_fichero casos <dir>: escribe <dir>/casos.json para la página de CircuitJS
    # 2) tras ejecutarlo en CircuitJS, py -3.12 este_fichero fixture <resultado.json>
    import sys
    if sys.argv[1] == "casos":
        casos = {"tran": {}, "diodo": {}}
        for s in range(30):
            texto, redes = genera_falstad_transitorio(s)
            casos["tran"][str(s)] = {"texto": texto, "redes": redes}
            texto, redes = genera_falstad_diodo(s)
            casos["diodo"][str(s)] = {"texto": texto, "redes": redes}
        pathlib.Path(sys.argv[2], "casos.json").write_text(json.dumps(casos), encoding="utf-8")
    else:
        res = json.loads(pathlib.Path(sys.argv[2]).read_text(encoding="utf-8"))
        for grupo, gen in (("tran", lambda s: genera_falstad_transitorio(s)[0]), ("diodo", lambda s: genera_falstad_diodo(s)[0])):
            for s, c in res[grupo].items():
                c["sha256_texto"] = hashlib.sha256(gen(int(s)).encode()).hexdigest()
        FIXTURE.write_text(json.dumps({
            "origen": "CircuitJS compilado del commit 8ac55f22a03606579b822b3dccd4dc10de1ddc5b del corpus "
                      "(npm run build), API CircuitJS1 con ontimestep", "fecha": "2026-11-27", **res},
            ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        print("ok")
