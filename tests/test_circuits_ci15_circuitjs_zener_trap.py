# SPDX-License-Identifier: MIT
"""CI-15 §18.2 fila 2.10: **zéner, LED** y la integración **trapezoidal** de CircuitJS ejecutado (2026-11-27).

Lo que ``test_circuits_ci15_circuitjs_transitorio`` dejaba fuera. Es el mismo CircuitJS (compilado del
commit ``8ac55f22`` del corpus), con su API de JavaScript; lo leído está en
``fixtures/circuitjs_zener_trap_2026-11-27.json``, con el SHA-256 de cada texto.

* **Zéner y LED:** el importador rehusaba ``z`` (zéner) y ``162`` (LED). Ahora los importa con el modelo
  de ``Diode.ts``: la tensión de zéner pasa al ZENER del motor, con Iz = Is, Vz = ``zoffset`` (5 mA a la
  tensión de zéner) y nz = 1. El LED, con ``fwdrop`` 2,1024259 V. Los modelos con nombre que CircuitJS trae
  de serie (``default-zener``, ``default-led`` con Rs = 0,042 Ω en serie, ``spice-default``) también.
  Son 30 circuitos de ``genera_falstad`` con 1–3 de esas piezas en los dos sentidos, leídos a t = 5 ms:
  motor = CircuitJS a 1e-8 (peor medido, 3,3e-13).
* **Trapezoidal:** los 30 de ``genera_falstad_transitorio`` con la bandera 0 en C y L (el trapecio de
  CircuitJS), 60 pasos de 5 µs desde reposo. Hallado: CircuitJS arranca la historia del trapecio con
  i_C = 0 (y v_L = 0), no con la de t = 0⁺, y su primer paso es un BE de h/2. El TR del motor desde
  reposo difiere hasta 2e-2 V, un error que decae con τ. Reproduciendo ese arranque (``_trapecio_motor``),
  la diferencia baja a 1e-9 (peor medido, 3,9e-12).

Qué **no** demuestra: los demás modelos con nombre de CircuitJS (``1N5711``…: siguen con aviso), zéner o
LED en transitorio, ni el paso adaptativo.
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
    ABS,
    PASOS,
    H,
    genera_falstad_transitorio,
)

from academic_core.domain.circuits.circuits.importa_falstad import importa_falstad
from academic_core.domain.circuits.circuits.sim_transitorio import integra
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre

FIXTURE = pathlib.Path(__file__).parent / "fixtures" / "circuitjs_zener_trap_2026-11-27.json"
REL_Z, REL_TRAP = 1e-8, 1e-9
PIEZAS = ["z 0 3.3", "z 0 5.6", "z 0 9.1", "z 1 0.7 4.7", "z 2 default-zener", "162 0 1 0 0 0.01",
          "162 2 default-led 0 1 0 0.01", "d 2 spice-default", "d 2 default-zener"]


def genera_falstad_zener(semilla: int):
    texto, redes, _plan = genera_falstad(semilla)
    r = random.Random(6700 + semilla)
    lineas, nuevas = [], []
    for j in range(r.randint(1, 3)):
        red, dj = r.choice(redes), f"z{j}"
        x, y = 1440 + 320 * j, 160 * r.randint(0, 5)
        lineas += [f"r {x} {y} {x} {y + 64} 0 {r.choice(['1000.0', '470.0', '220.0'])}",
                   f"207 {x} {y} {x + 32} {y} 0 {red}", f"207 {x} {y + 64} {x + 32} {y + 64} 0 {dj}"]
        letra, *resto = r.choice(PIEZAS).split()
        flags, cola = resto[0], " ".join(resto[1:])
        a, b = ((x + 160, y), (x + 160, y + 64)) if r.random() < 0.5 else ((x + 160, y + 64), (x + 160, y))
        lineas += [f"{letra} {a[0]} {a[1]} {b[0]} {b[1]} {flags} {cola}".rstrip(),
                   f"207 {x + 160} {y} {x + 192} {y} 0 {dj}", f"g {x + 160} {y + 64} {x + 160} {y + 96} 0"]
        nuevas.append(dj)
    return texto + "\n".join(lineas) + "\n", redes + nuevas


def _datos():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def _cerca(x, y, rel):
    return abs(x - y) <= max(ABS, rel * max(abs(x), abs(y)))


def test_el_fixture_cubre_las_piezas():
    d = _datos()
    assert "8ac55f22a03606579b822b3dccd4dc10de1ddc5b" in d["origen"]
    assert sorted(d["zener"]) == sorted(str(s) for s in range(30)) and sorted(d["trap"]) == sorted(d["zener"])
    usadas = {ln.split()[0] + " " + " ".join(ln.split()[5:7]) for s in range(30)
              for ln in genera_falstad_zener(s)[0].splitlines() if ln.split()[0] in ("z", "162", "d")}
    assert len(usadas) >= 7
    # en algún caso un zéner está en ruptura (la red de su cátodo, negativa respecto al ánodo, > 2 V)
    assert any(abs(v) > 2 for c in d["zener"].values() for k, v in c["v"].items() if k.startswith("z"))


@pytest.mark.parametrize("semilla", range(30))
def test_zener_y_led_del_motor_son_los_de_circuitjs(semilla):
    caso = _datos()["zener"][str(semilla)]
    texto, _redes = genera_falstad_zener(semilla)
    assert hashlib.sha256(texto.encode()).hexdigest() == caso["sha256_texto"]
    imp = importa_falstad(texto, f"z{semilla}")
    assert not any("por defecto del editor" in a for a in imp.avisos), imp.avisos
    out = dict(corre(imp.circuito, Analisis("OP")).puntos)
    for red, v in caso["v"].items():
        assert _cerca(float(out[red]), v, REL_Z), (semilla, red, out[red], v)


def _trapecio_motor(semilla, metodo="TR"):
    """El trapecio de CircuitJS con el motor. CircuitJS arranca la historia del trapecio con la
    corriente de cada C (y la tensión de cada L) a **0** (``CapacitorElm.reset``: ``current = 0``),
    no con la de t = 0⁺; con fuentes de continua, ese primer paso es **exactamente un paso de BE de
    h/2** (misma resistencia compañera 2C/h y misma fuente de historia). Después, trapecio normal
    desde ese estado: su corriente es ya la coherente. El motor hace eso con dos ``integra``: BE de
    h/2 un paso desde reposo y TR de paso h con esas condiciones iniciales."""
    texto, redes = genera_falstad_transitorio(semilla, bandera=0)
    circ = importa_falstad(texto, f"tr{semilla}").circuito
    h = Decimal(H)
    r1 = integra(circ, tstop=h / 2, metodo="BE", h=h / 2, inicio="reposo", motor="exacto", checkpoints=1)
    ic = {}
    for c in circ.components:
        if c.type == "C":
            v = lambda red: r1["nudos"][red][-1] if red in r1["nudos"] else Decimal(0)
            ic[c.ref] = v(c.pins["1"]) - v(c.pins["2"])
        elif c.type == "L":
            ic[c.ref] = r1["corrientes"][c.ref][-1]
    r = integra(circ, tstop=h * (PASOS - 1), metodo=metodo, h=h, inicio="reposo", ic=ic, motor="exacto",
               checkpoints=1)                # sin trozos que partan el paso
    out = {}
    for red in redes:
        uno = float(r1["nudos"][red][-1]) if red in r1["nudos"] else 0.0
        resto = [float(x) for x in r["nudos"][red][1:]] if red in r["nudos"] else [0.0] * (PASOS - 1)
        out[red] = [uno] + resto
    return out


@pytest.mark.parametrize("semilla", range(30))
def test_trapecio_del_motor_es_el_de_circuitjs(semilla):
    caso = _datos()["trap"][str(semilla)]
    texto, _redes = genera_falstad_transitorio(semilla, bandera=0)
    assert hashlib.sha256(texto.encode()).hexdigest() == caso["sha256_texto"]
    m = _trapecio_motor(semilla)
    for k, t in enumerate(caso["t"], start=1):
        assert abs(t - k * 5e-6) < 1e-15
        for red, serie in caso["v"].items():
            assert _cerca(m[red][k - 1], serie[k - 1], REL_TRAP), (semilla, red, k, m[red][k - 1], serie[k - 1])


def test_trapecio_desde_t0_mas_no_es_el_de_circuitjs():
    """Con el TR del motor desde reposo sin más (historia coherente en t = 0⁺), CircuitJS no coincide:
    la diferencia del arranque (hasta 2e-2 V) decae con τ y se ve con esta tolerancia."""
    malos = 0
    for s in range(30):
        caso = _datos()["trap"][str(s)]
        texto, _ = genera_falstad_transitorio(s, bandera=0)
        r = integra(importa_falstad(texto, "x").circuito, tstop=Decimal(PASOS) * Decimal(H), metodo="TR",
                    h=Decimal(H), inicio="reposo", motor="rapido")
        k_de = {round(float(t) / 5e-6): i for i, t in enumerate(r["tiempos"])}
        malos += any(not _cerca(float(r["nudos"][red][k_de[k]]) if red in r["nudos"] else 0.0, serie[k - 1], REL_TRAP)
                     for red, serie in caso["v"].items() for k in range(1, PASOS + 1))
    assert malos >= 15


def test_el_trapecio_no_es_euler():
    """BE y TR de CircuitJS difieren de verdad: con BE del motor, el trapecio de CircuitJS no coincide."""
    malos = 0
    for s in range(30):
        caso = _datos()["trap"][str(s)]
        texto, _ = genera_falstad_transitorio(s, bandera=0)
        r = integra(importa_falstad(texto, "x").circuito, tstop=Decimal(PASOS) * Decimal(H), metodo="BE",
                    h=Decimal(H), inicio="reposo", motor="rapido")
        k_de = {round(float(t) / 5e-6): i for i, t in enumerate(r["tiempos"])}
        malos += any(not _cerca(float(r["nudos"][red][k_de[k]]) if red in r["nudos"] else 0.0, serie[k - 1], REL_TRAP)
                     for red, serie in caso["v"].items() for k in range(1, PASOS + 1))
    assert malos >= 15


if __name__ == "__main__":
    # 1) py -3.12 este_fichero casos <dir>: <dir>/casos.json para la página de CircuitJS
    # 2) tras ejecutarlo, py -3.12 este_fichero fixture <resultado.json>
    import sys
    if sys.argv[1] == "casos":
        casos = {"tran": {}, "diodo": {}}
        for s in range(30):
            texto, redes = genera_falstad_transitorio(s, bandera=0)
            casos["tran"][str(s)] = {"texto": texto, "redes": redes}
            texto, redes = genera_falstad_zener(s)
            casos["diodo"][str(s)] = {"texto": texto, "redes": redes}
        pathlib.Path(sys.argv[2], "casos.json").write_text(json.dumps(casos), encoding="utf-8")
    else:
        res = json.loads(pathlib.Path(sys.argv[2]).read_text(encoding="utf-8"))
        out = {"trap": res["tran"], "zener": res["diodo"]}
        for s, c in out["trap"].items():
            c["sha256_texto"] = hashlib.sha256(genera_falstad_transitorio(int(s), bandera=0)[0].encode()).hexdigest()
        for s, c in out["zener"].items():
            c["sha256_texto"] = hashlib.sha256(genera_falstad_zener(int(s))[0].encode()).hexdigest()
        FIXTURE.write_text(json.dumps({
            "origen": "CircuitJS compilado del commit 8ac55f22a03606579b822b3dccd4dc10de1ddc5b del corpus "
                      "(npm run build), API CircuitJS1 con ontimestep", "fecha": "2026-11-27", **out},
            ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        print("ok")
