# SPDX-License-Identifier: MIT
"""CI-15 §18.2 fila 2.10: el **transitorio** de ``.asc`` contra LTspice 26.1.1 ejecutado (2026-11-27).

30 ``.asc`` de ``genera_asc_transitorio``: la red de ``planea`` con fuentes de continua y, a cada
resistencia, nada, un ``cap`` en serie por una red intermedia «xk» (C = 1e-4/R) o un ``ind`` en paralelo
(L = R·1e-4, ``Rser=0``). Así el reposo es un estado coherente. Ninguna bobina cierra un lazo de fuentes y
bobinas: LTspice rechaza esos lazos sin resistencia («over-defined circuit matrix», «in a loop involving
inductor», medido en las semillas 5, 20 y 23 de la primera versión).

LTspice corre ``.tran 0 3e-4 0 2e-7 uic`` (trapecio, ``reltol=1e-7``); de su ``.raw`` se guardan unos
100 puntos por caso en ``fixtures/ltspice_transitorio_2026-11-27.json``, con el SHA-256 de cada ``.asc``.
El punto t = 0 no se guarda: con ``uic``, LTspice lo escribe con todas las tensiones a 0, sin resolver
el circuito, y su primer paso ya da las tensiones que fijan las fuentes.

El motor importa el mismo ``.asc`` y lo integra con ``sim_transitorio.integra``: trapecio de paso fijo
h = 0,1 µs (τ/1000) desde reposo. Su curva se interpola linealmente en los instantes de LTspice. Son dos
integraciones distintas de la misma ecuación, así que no se pide igualdad.
Tolerancia: 1e-5·máx(1 V, |v|); el peor medido es 2,0e-6. Con Euler hacia atrás en lugar del trapecio
(mismo h), fallan los casos que ``test_be_no_coincide`` cuenta: la tolerancia distingue el método.

**Anomalía de LTspice, registrada (no oculta):** en la semilla 4, todas las redes están fijas a 9 V por
dos fuentes. LTspice encoge una y otra vez el paso por debajo de 2e-12 s y, en esos puntos, escribe picos
de hasta 0,15 V que desaparecen en el punto siguiente. El motor da 9 V constantes (a 2e-12), que es lo
exacto. Los puntos con paso de LTspice < ``PASO_COLAPSADO`` se excluyen de la comparación en todas las
semillas, y ``test_la_anomalia_es_de_ltspice`` comprueba que solo en la 4 se desvían.

Qué **no** demuestra: diodos ni otros no lineales en transitorio, fuentes con forma de onda (``PULSE``…,
que el importador rehúsa) ni otras versiones de LTspice.
"""

from __future__ import annotations

import bisect
import hashlib
import json
import pathlib
import random
import subprocess
import tempfile
from decimal import Decimal

import pytest
from test_circuits_ci15_asc_falstad_nodal import GIROS_ASC, R_SPICE, V_SPICE, planea
from test_circuits_ci15_ltspice_ejecutado import LTSPICE
from test_circuits_ci15_ltspice_reactivo import _pin

from academic_core.domain.circuits.circuits.importa_ltspice import importa_ltspice
from academic_core.domain.circuits.circuits.importa_raw import lee_raw
from academic_core.domain.circuits.circuits.sim_transitorio import integra

FIXTURE = pathlib.Path(__file__).parent / "fixtures" / "ltspice_transitorio_2026-11-27.json"
TOL = 1e-5
DIRECTIVAS = ("TEXT 0 -200 Left 2 !.tran 0 3e-4 0 2e-7 uic\n"
              "TEXT 0 -240 Left 2 !.options reltol=1e-7 abstol=1e-15 vntol=1e-12 gmin=1e-30 "
              "plotwinsize=0 numdgt=15\n")


def genera_asc_transitorio(semilla: int):
    r = random.Random(8800 + semilla)
    redes, plan = planea(r, R_SPICE, V_SPICE)
    raiz = {}                       # uniones de las redes por fuentes y bobinas: sin lazos de ellas

    def busca(x):
        while raiz.get(x, x) != x:
            x = raiz[x]
        return x
    for t, p, q, _v in plan:
        if t == "V":
            raiz[busca(p)] = busca(q)
    piezas, cuenta, todas = [], {}, list(redes)

    def pon(sim, letra, valor, p, q, linea=None):
        cuenta[letra] = cuenta.get(letra, 0) + 1
        piezas.append((sim, f"{letra}{cuenta[letra]}", valor, p, q, linea))
    for k, (tipo, p, q, txt) in enumerate(plan):
        if tipo == "V":
            pon("voltage", "V", txt, p, q)
            continue
        rv = float(R_SPICE[txt])
        que = r.choice(["nada", "C", "L"])
        if que == "L":
            if busca(p) == busca(q):    # cerraría un lazo de fuentes y bobinas
                que = "nada"
            else:
                raiz[busca(p)] = busca(q)
        if que == "C":
            pon("res", "R", txt, p, f"x{k}")
            pon("cap", "C", repr(1e-4 / rv), f"x{k}", q)
            todas.append(f"x{k}")
        else:
            pon("res", "R", txt, p, q)
            if que == "L":
                pon("ind", "L", repr(rv * 1e-4), p, q, "Rser=0")
    celdas = r.sample([(x, y) for x in range(9) for y in range(7)], len(piezas))
    lineas = ["Version 4", "SHEET 1 2400 1800"]
    for (sim, inst, valor, p, q, linea), (cx, cy) in zip(piezas, celdas):
        x, y, giro = 256 * cx, 256 * cy, r.choice(sorted(GIROS_ASC))
        lineas += [f"SYMBOL {sim} {x} {y} {giro}", f"SYMATTR InstName {inst}", f"SYMATTR Value {valor}"]
        if linea:
            lineas.append(f"SYMATTR SpiceLine {linea}")
        for k, red in enumerate((p, q)):
            lineas.append("FLAG {} {} {}".format(*_pin(sim, k, x, y, giro), red))
    return "\n".join(lineas) + "\n" + DIRECTIVAS, todas


def ejecuta(exe: str, texto: str, redes) -> dict:
    """→ {"t": [...], "v": {red: [...]}}: unos 100 puntos del .raw de LTspice, sin t = 0."""
    with tempfile.TemporaryDirectory() as d:
        asc = pathlib.Path(d) / "c.asc"
        asc.write_text(texto, encoding="utf-8", newline="\n")
        subprocess.run([exe, "-b", "-ascii", str(asc)], capture_output=True, timeout=300, check=False)
        raw = (pathlib.Path(d) / "c.raw").read_bytes()
    raw = raw.decode("utf-16-le" if b"\0" in raw[:20] else "utf-8")
    g = lee_raw(raw.encode("utf-8"))[0]
    nombres = [n.lower() for n, _ in g.variables]
    paso = max(1, (g.puntos - 1) // 100)
    idx = list(range(1, g.puntos, paso)) + ([g.puntos - 1] if (g.puntos - 1) % paso else [])
    return {"t": [float(g.columnas[0][i]) for i in idx],
            "v": {red: [float(g.columnas[nombres.index(f"v({red})")][i]) for i in idx] for red in redes}}


def _datos():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


_MOTOR = {}


def _motor(semilla):
    if semilla not in _MOTOR:
        texto, redes = genera_asc_transitorio(semilla)
        imp = importa_ltspice(texto, f"lt{semilla}")
        r = integra(imp.circuito, tstop=Decimal("3e-4"), metodo="TR", h=Decimal("1e-7"), inicio="reposo",
                    motor="rapido")
        _MOTOR[semilla] = ([float(t) for t in r["tiempos"]],
                           {red: [float(v) for v in r["nudos"][red]] for red in redes})
    return _MOTOR[semilla]


#: paso de LTspice (s) por debajo del cual un punto es de un paso colapsado (ver la docstring)
PASO_COLAPSADO = 2e-12


def _desvios(semilla, colapsados: bool) -> list:
    """Errores relativos en los puntos normales (``colapsados=False``) o en los de paso colapsado."""
    ts, ys = _motor(semilla)
    caso, out = _datos()["casos"][str(semilla)], []
    for red, serie in caso["v"].items():
        for k, (t, v) in enumerate(zip(caso["t"], serie)):
            if (k > 0 and t - caso["t"][k - 1] < PASO_COLAPSADO) != colapsados:
                continue
            i = min(max(bisect.bisect_left(ts, t), 1), len(ts) - 1)
            y = ys[red][i - 1] + (ys[red][i] - ys[red][i - 1]) * (t - ts[i - 1]) / (ts[i] - ts[i - 1])
            out.append(abs(y - v) / max(1.0, abs(v)))
    return out


def _error(semilla) -> float:
    return max(_desvios(semilla, False))


def test_hay_30_casos_con_c_y_l_y_que_cambian():
    d = _datos()
    assert sorted(int(k) for k in d["casos"]) == list(range(30)) and "LTspice 26.1.1" in d["origen"]
    textos = [genera_asc_transitorio(s)[0] for s in range(30)]
    assert sum("SYMBOL cap" in t for t in textos) >= 15 and sum("SYMBOL ind" in t for t in textos) >= 10
    cambian = sum(any(abs(s[0] - s[-1]) > 1e-2 for s in c["v"].values()) for c in d["casos"].values())
    assert cambian >= 15


@pytest.mark.parametrize("semilla", range(30))
def test_el_transitorio_del_motor_es_el_de_ltspice(semilla):
    caso = _datos()["casos"][str(semilla)]
    texto, redes = genera_asc_transitorio(semilla)
    assert hashlib.sha256(texto.encode()).hexdigest() == caso["sha256_asc"]
    assert set(caso["v"]) == set(redes)
    assert _error(semilla) <= TOL, _error(semilla)


def test_la_anomalia_es_de_ltspice():
    """Los puntos de paso colapsado se desvían solo en la semilla 4, donde el motor da 9 V exactos."""
    con_desvio = [s for s in range(30) if any(e > TOL for e in _desvios(s, True))]
    assert con_desvio == [4]
    assert max(_desvios(4, True)) > 1e-3
    _ts, ys = _motor(4)
    assert all(abs(v - 9) < 1e-11 for serie in ys.values() for v in serie[1:])


@pytest.mark.external
@pytest.mark.skipif(not LTSPICE.lower().endswith(".exe"), reason="sin ACORE_LTSPICE (LTspice.exe)")
@pytest.mark.parametrize("semilla", range(30))
def test_ltspice_de_hoy_da_lo_del_fixture(semilla):
    caso = _datos()["casos"][str(semilla)]
    texto, redes = genera_asc_transitorio(semilla)
    hoy = ejecuta(LTSPICE, texto, redes)
    assert hoy["t"] == pytest.approx(caso["t"], rel=1e-12)
    for red in redes:
        assert hoy["v"][red] == pytest.approx(caso["v"][red], rel=1e-9, abs=1e-12)


if __name__ == "__main__":     # regenera el fixture: ACORE_LTSPICE=…\LTspice.exe py -3.12 este_fichero
    casos = {}
    for s in range(30):
        texto, redes = genera_asc_transitorio(s)
        casos[str(s)] = {"sha256_asc": hashlib.sha256(texto.encode()).hexdigest(), **ejecuta(LTSPICE, texto, redes)}
    FIXTURE.write_text(json.dumps({
        "origen": "LTspice 26.1.1 para Windows (winget AnalogDevices.LTspice), -b -ascii, .tran uic",
        "fecha": "2026-11-27", "casos": casos}, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print("peor", max(_error(s) for s in range(30)))


def test_be_no_coincide():
    """Con Euler hacia atrás (mismo h), el error supera la tolerancia en muchos casos (18 de 30 el
    2026-11-27): la comparación ve el método de integración, no solo el estado final."""
    malos = 0
    for s in range(30):
        texto, redes = genera_asc_transitorio(s)
        r = integra(importa_ltspice(texto, "be").circuito, tstop=Decimal("3e-4"), metodo="BE", h=Decimal("1e-7"),
                    inicio="reposo", motor="rapido")
        guardado = _MOTOR.get(s)
        _MOTOR[s] = ([float(t) for t in r["tiempos"]], {red: [float(v) for v in r["nudos"][red]] for red in redes})
        try:
            malos += _error(s) > TOL
        finally:
            if guardado is None:
                del _MOTOR[s]
            else:
                _MOTOR[s] = guardado
    assert malos >= 10
