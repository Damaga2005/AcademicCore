# SPDX-License-Identifier: MIT
"""CI-15 §18.2 fila 2.10: corrección de lo que importa ``importa_kicad``, sin KiCad (2026-11-23).

La prueba contra ``kicad-cli`` (``test_circuits_ci7_ola46_kicad.py``) compara solo la **partición** de
pines en redes y se salta si KiCad no está instalado. Aquí se cubre el otro tramo, de principio a fin:
conectividad **y** valores **y** resolución.

* Se generan 30 esquemas ``.kicad_sch`` con semilla, con el generador de la ola 46. Ese generador no
  comparte código con el importador: escribe el fichero y calcula la posición de cada pin por su cuenta.
  Llevan una fuente y resistencias en ángulos de 0/90/180/270° y espejo x/y, valores en notación de
  KiCad (``4k7``, ``1R5``, ``2.2k``, ``1M``…), redes por ``label`` y ``global_label`` puestas sobre el
  pin, y tierra por el símbolo ``power:GND``.
* **Oráculo:** análisis nodal **exacto** con ``Fraction``, sobre la red que el generador *quiso*
  dibujar y con los valores de una tabla escrita aparte. No pasa por el importador ni por el motor.
* Las tensiones de nudo del circuito importado, resuelto por ``solve_nonlinear_dc``, deben coincidir
  con las del oráculo a 1e-25 relativo. El motor trabaja en ``Decimal`` de alta precisión; la cota
  absorbe solo el redondeo.

Qué **no** demuestra: que KiCad lea igual el fichero (eso es la ola 46, con ``kicad-cli``, que aquí se
salta), cables con esquinas, semiconductores ni esquemas jerárquicos.
"""

from __future__ import annotations

import random
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuits.importa_kicad import importa_kicad
from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
from test_circuits_ci7_ola46_kicad import _esquema, _pin_xy

#: notación de KiCad → valor exacto, escrito a mano (no con ``valor_kicad``)
VALORES = {"10k": F(10000), "4k7": F(4700), "1R5": F(3, 2), "470": F(470), "2.2k": F(2200),
           "1M": F(10**6), "330R": F(330), "68k": F(68000), "1k2": F(1200)}
FUENTES = {"dc 5": F(5), "12": F(12), "3.3": F(33, 10), "dc 9V": F(9)}


def _genera(semilla: int):
    r = random.Random(9100 + semilla)
    random.seed(9100 + semilla)                       # los uuid de `_esquema`
    redes = ["a"] + r.sample(["b", "c", "d", "e"], r.randint(1, 3))
    vtxt = r.choice(sorted(FUENTES))
    ramas = []                                        # (ref, red del pin 1, red del pin 2, valor)
    conocidas = ["a", "GND"]
    for red in redes[1:]:                             # árbol: toda red con camino a «a» o a tierra
        ramas.append((red, r.choice(conocidas)))
        conocidas.append(red)
    for _ in range(r.randint(0, 3)):
        p, q = r.sample(redes + ["GND"], 2)
        ramas.append((p, q))
    celdas = r.sample([(x, y) for x in range(8) for y in range(6)], len(ramas) + 1)
    simbolos, etiquetas, plan = [], [], []

    def coloca(lib, ref, valor, celda, redes_pin):
        x, y = 25.4 + 25.4 * celda[0], 25.4 + 25.4 * celda[1]
        ang, esp = r.choice([0, 90, 180, 270]), r.choice(["", "", "x", "y"])
        simbolos.append((lib, ref, valor, x, y, ang, esp, 1))
        for num, red in redes_pin.items():
            px, py = _pin_xy(lib, num, x, y, ang, esp)
            if red == "GND":
                simbolos.append(("power:GND", f"#PWR{len(simbolos):02d}", "GND", px, py, 0, "", 1))
            else:
                etiquetas.append((r.choice(["label", "global_label"]), red, px, py))

    coloca("Simulation_SPICE:VDC", "V1", vtxt, celdas[0], {"1": "a", "2": "GND"})
    for i, (p, q) in enumerate(ramas, 1):
        val = r.choice(sorted(VALORES))
        if r.random() < 0.5:
            p, q = q, p
        coloca("Device:R", f"R{i}", val, celdas[i], {"1": p, "2": q})
        plan.append((p, q, VALORES[val]))
    return _esquema(simbolos, (), etiquetas), redes, FUENTES[vtxt], plan


def _nodal(redes, vs, plan) -> dict:
    """V de cada red por nodal exacto: «a» fijada a ``vs``, tierra a 0."""
    libres = [n for n in redes if n != "a"]
    idx = {n: i for i, n in enumerate(libres)}
    m = [[F(0)] * (len(libres) + 1) for _ in libres]
    fijo = {"a": vs, "GND": F(0)}
    for p, q, rr in plan:
        g = 1 / rr
        for u, v in ((p, q), (q, p)):
            if u in idx:
                m[idx[u]][idx[u]] += g
                if v in idx:
                    m[idx[u]][idx[v]] -= g
                else:
                    m[idx[u]][-1] += g * fijo[v]
    n = len(libres)
    for c in range(n):                                # Gauss-Jordan exacto
        piv = next(f for f in range(c, n) if m[f][c] != 0)
        m[c], m[piv] = m[piv], m[c]
        for f in range(n):
            if f != c and m[f][c] != 0:
                k = m[f][c] / m[c][c]
                m[f] = [a - k * b for a, b in zip(m[f], m[c])]
    sol = {nombre: m[i][-1] / m[i][i] for nombre, i in idx.items()}
    sol["a"] = vs
    return sol


@pytest.mark.parametrize("semilla", range(30))
def test_esquema_kicad_importado_da_las_tensiones_del_nodal_exacto(semilla):
    texto, redes, vs, plan = _genera(semilla)
    imp = importa_kicad(texto, f"k{semilla}")
    c = imp.circuito
    assert len([x for x in c.components if x.ref.startswith("R")]) == len(plan)
    res = solve_nonlinear_dc(c)
    assert res.status.name == "CONVERGED", res.status
    v = {nv.node: F(nv.voltage.value) for nv in res.node_voltages}
    esperado = _nodal(redes, vs, plan)
    for red, ve in esperado.items():
        assert red in v, (semilla, red, sorted(v))
        assert abs(v[red] - ve) <= F(1, 10**25) * max(1, abs(vs)), (semilla, red, float(v[red]), float(ve))


def test_el_generador_ejercita_giros_espejos_y_notaciones():
    vistos_ang, vistos_esp, vistos_val, clases = set(), set(), set(), set()
    for s in range(30):
        texto = _genera(s)[0]
        vistos_val |= {k for k in VALORES if f'"Value" "{k}"' in texto}
        vistos_ang |= {a for a in (0, 90, 180, 270) if f" {a})" in texto}
        vistos_esp |= {e for e in "xy" if f"(mirror {e})" in texto}
        clases |= {k for k in ("(label ", "(global_label ") if k in texto}
    assert vistos_val == set(VALORES) and vistos_ang == {0, 90, 180, 270}
    assert vistos_esp == {"x", "y"} and len(clases) == 2


def test_una_etiqueta_cambiada_la_detecta_el_oraculo():
    """Mutación: mover una resistencia a otra red cambia alguna tensión (la prueba no es ciega).

    Medido el 2026-11-23: se detectan 15 de 20. En las 5 restantes la mutación es equivalente: la
    resistencia movida colgaba de una red sin camino a tierra, no llevaba corriente y quitarla no
    cambia nada. Se comprobaron 3 a mano (semillas 2, 12 y 26).
    """
    detectadas = 0
    for s in range(30):
        texto, redes, vs, plan = _genera(s)
        if len(redes) < 2:
            continue
        otra = redes[1]
        mutado = texto.replace(f'(label "{otra}"', '(label "zz"', 1)
        if mutado == texto:
            continue
        res = solve_nonlinear_dc(importa_kicad(mutado, "m").circuito)
        if res.status.name != "CONVERGED":
            detectadas += 1
            continue
        v = {nv.node: F(nv.voltage.value) for nv in res.node_voltages}
        esp = _nodal(redes, vs, plan)
        if any(abs(v.get(n, F(10**9)) - e) > F(1, 10**6) for n, e in esp.items()):
            detectadas += 1
    assert detectadas >= 5
