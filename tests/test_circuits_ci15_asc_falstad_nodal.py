# SPDX-License-Identifier: MIT
"""CI-15 §18.2 fila 2.10: LTspice ``.asc`` y Falstad contra una forma cerrada **aleatoria** (2026-11-27).

Hasta hoy esos dos importadores solo tenían formas cerradas escritas a mano (divisor, escalera) y la
partición de redes contra el corpus. Aquí, como en ``test_circuits_ci15_kicad_nodal.py``:

* Se generan esquemas con semilla: redes ``a…e`` en árbol (toda red llega a tierra por resistencias),
  ramas extra al azar, una o dos fuentes de tensión a tierra y, en Falstad, una fuente de corriente.
  Cada pieza va en su celda, con orientación al azar (LTspice: las 6 admitidas; Falstad: horizontal o
  vertical y en los dos sentidos); cada terminal se une a su red por una **bandera** (``FLAG``) o una
  **etiqueta** (``207``) puesta sobre él, y a tierra por ``FLAG … 0`` o ``g``.
* El generador escribe el texto y calcula la posición de cada pin **por su cuenta** (tabla de pines y
  giros escrita aquí, no la del importador; para LTspice, la de los ``.asy`` y la convención fijada en la
  ola 48 contra los ``.net`` que escribió LTspice).
* **Oráculo:** MNA **exacto** con ``Fraction`` sobre la red planeada y valores de una tabla escrita aparte.
  No pasa por el importador ni por el motor. Cota: 1e-25 relativo (el motor trabaja en ``Decimal``).

Qué **no** demuestra: que LTspice o CircuitJS lean igual el fichero (para eso, la ola 48 con los ``.net``
de LTspice y ``test_circuits_ci15_circuitjs_ejecutado.py`` con CircuitJS ejecutado), cables con esquinas,
semiconductores ni reactivos.
"""

from __future__ import annotations

import random
from decimal import Decimal
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuits.importa_falstad import importa_falstad
from academic_core.domain.circuits.circuits.importa_ltspice import importa_ltspice
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre

#: valor escrito → valor exacto, a mano
R_SPICE = {"1k": F(1000), "4.7k": F(4700), "1.5": F(3, 2), "470": F(470), "2.2k": F(2200),
           "1meg": F(10**6), "330": F(330), "68k": F(68000), "1.2k": F(1200)}
V_SPICE = {"5": F(5), "12": F(12), "3.3": F(33, 10), "9": F(9), "-2.5": F(-5, 2)}
R_FALSTAD = {"1000.0": F(1000), "4700.0": F(4700), "1.5": F(3, 2), "470.0": F(470),
             "2200.0": F(2200), "1000000.0": F(10**6), "330.0": F(330), "68000.0": F(68000)}
V_FALSTAD = {"5.0": F(5), "12.0": F(12), "3.3": F(33, 10), "9.0": F(9), "-2.5": F(-5, 2)}
I_FALSTAD = {"0.01": F(1, 100), "0.001": F(1, 1000), "-0.002": F(-1, 500)}

TOL = Decimal("1e-25")


# -- la red planeada y su MNA exacto ------------------------------------------------------------
def planea(r: random.Random, valores_r, valores_v, valores_i=None):
    """[(tipo, red p, red q, valor)]: R entre redes, V con el + en p y el − en tierra, I de q a p."""
    redes = ["a"] + r.sample(["b", "c", "d", "e"], r.randint(1, 4))
    ramas = []
    conocidas = ["a", "0"]
    for red in redes[1:]:
        ramas.append(("R", red, r.choice(conocidas), r.choice(sorted(valores_r))))
        conocidas.append(red)
    for _ in range(r.randint(0, 3)):
        p, q = r.sample(redes + ["0"], 2)
        ramas.append(("R", p, q, r.choice(sorted(valores_r))))
    ramas.append(("R", "a", "0", r.choice(sorted(valores_r))))   # «a» nunca queda solo con la fuente
    fuentes = [("V", "a", "0", r.choice(sorted(valores_v)))]
    if len(redes) > 2 and r.random() < 0.5:
        fuentes.append(("V", redes[-1], "0", r.choice(sorted(valores_v))))
    if valores_i and r.random() < 0.7:
        p, q = r.sample(redes + ["0"], 2)
        fuentes.append(("I", p, q, r.choice(sorted(valores_i))))
    return redes, ramas + fuentes


def mna_exacto(redes, plan, tabla) -> dict:
    """Tensiones de nudo por MNA con ``Fraction``; ``tabla[tipo][texto]`` da el valor exacto."""
    idx = {n: i for i, n in enumerate(redes)}
    vs = [p for p in plan if p[0] == "V"]
    n = len(redes) + len(vs)
    a = [[F(0)] * (n + 1) for _ in range(n)]
    for tipo, p, q, txt in plan:
        if tipo == "R":
            g = 1 / tabla["R"][txt]
            for u, v in ((p, q), (q, p)):
                if u in idx:
                    a[idx[u]][idx[u]] += g
                    if v in idx:
                        a[idx[u]][idx[v]] -= g
        elif tipo == "I":                       # entra en p, sale de q
            i = tabla["I"][txt]
            if p in idx:
                a[idx[p]][n] += i
            if q in idx:
                a[idx[q]][n] -= i
    for k, (_, p, q, txt) in enumerate(vs):
        f = len(redes) + k
        a[f][idx[p]] = F(1)
        a[idx[p]][f] = F(1)
        a[f][n] = tabla["V"][txt]
    for c in range(n):                          # Gauss-Jordan exacto
        piv = next(f for f in range(c, n) if a[f][c] != 0)
        a[c], a[piv] = a[piv], a[c]
        for f in range(n):
            if f != c and a[f][c] != 0:
                k = a[f][c] / a[c][c]
                a[f] = [x - k * y for x, y in zip(a[f], a[c])]
    return {red: a[i][n] / a[i][i] for red, i in idx.items()}


def _cerca(motor: Decimal, exacto: F) -> bool:
    e = Decimal(exacto.numerator) / Decimal(exacto.denominator)
    return abs(motor - e) <= TOL * max(Decimal(1), abs(e))


# -- LTspice ------------------------------------------------------------------------------------
#: pines de los .asy (res: 16,16 / 16,96; voltage: + 0,16 / − 0,96), escritos aquí
PINES_ASC = {"res": ((16, 16), (16, 96)), "voltage": ((0, 16), (0, 96))}
#: giros de LTspice en coordenadas de pantalla (y hacia abajo), escritos aquí
GIROS_ASC = {"R0": ((1, 0), (0, 1)), "R90": ((0, -1), (1, 0)), "R180": ((-1, 0), (0, -1)),
             "R270": ((0, 1), (-1, 0)), "M0": ((-1, 0), (0, 1)), "M180": ((1, 0), (0, -1))}


def _pin_asc(sim, k, x, y, giro):
    px, py = PINES_ASC[sim][k]
    (a, b), (c, d) = GIROS_ASC[giro]
    return x + a * px + b * py, y + c * px + d * py


def genera_asc(semilla: int):
    r = random.Random(4800 + semilla)
    redes, plan = planea(r, R_SPICE, V_SPICE)
    celdas = r.sample([(x, y) for x in range(8) for y in range(6)], len(plan))
    lineas = ["Version 4", "SHEET 1 2400 1800"]
    cuenta = {"R": 0, "V": 0}
    for (tipo, p, q, txt), (cx, cy) in zip(plan, celdas):
        sim = "res" if tipo == "R" else "voltage"
        x, y, giro = 256 * cx, 256 * cy, r.choice(sorted(GIROS_ASC))
        if tipo == "R" and r.random() < 0.5:
            p, q = q, p
        cuenta[tipo] += 1
        lineas += [f"SYMBOL {sim} {x} {y} {giro}", f"SYMATTR InstName {tipo}{cuenta[tipo]}",
                   f"SYMATTR Value {txt}"]
        for k, red in enumerate((p, q)):
            lineas.append("FLAG {} {} {}".format(*_pin_asc(sim, k, x, y, giro), red))
    r.shuffle(lineas[2:])                       # el orden de las líneas no importa
    return "\n".join(lineas) + "\n", redes, plan


@pytest.mark.parametrize("semilla", range(30))
def test_asc_aleatorio_da_las_tensiones_del_mna_exacto(semilla):
    texto, redes, plan = genera_asc(semilla)
    imp = importa_ltspice(texto, f"asc{semilla}")
    out = dict(corre(imp.circuito, Analisis("OP")).puntos)
    exacto = mna_exacto(redes, plan, {"R": R_SPICE, "V": V_SPICE})
    for red in redes:
        assert _cerca(out[red], exacto[red]), (semilla, red, out[red], exacto[red], texto)


# -- Falstad ------------------------------------------------------------------------------------
LETRA = {"R": "r", "V": "v", "I": "i"}


def _linea_falstad(tipo, x1, y1, x2, y2, txt):
    if tipo == "R":
        return f"r {x1} {y1} {x2} {y2} 0 {txt}"
    if tipo == "V":                             # continua: forma 0, maxVoltage, bias 0
        return f"v {x1} {y1} {x2} {y2} 0 0 40.0 {txt} 0.0 0.0 0.5"
    return f"i {x1} {y1} {x2} {y2} 0 {txt}"


def genera_falstad(semilla: int):
    """Texto de CircuitJS; terminales: (x1,y1) y (x2,y2). V: + en (x2,y2). I: entrega por (x2,y2)."""
    r = random.Random(4900 + semilla)
    redes, plan = planea(r, R_FALSTAD, V_FALSTAD, I_FALSTAD)
    celdas = r.sample([(x, y) for x in range(8) for y in range(6)], len(plan))
    lineas = []
    for (tipo, p, q, txt), (cx, cy) in zip(plan, celdas):
        x, y = 160 * cx, 160 * cy
        fin = r.choice([(x + 64, y), (x, y + 64), (x - 64, y), (x, y - 64)])
        if tipo == "R" and r.random() < 0.5:
            p, q = q, p
        # V e I: el segundo punto es el «+» / por donde entrega → p; el primero, q
        a, b = ((x, y), fin)
        lineas.append(_linea_falstad(tipo, *a, *b, txt))
        primero, segundo = (p, q) if tipo == "R" else (q, p)
        for (px, py), red in ((a, primero), (b, segundo)):
            if red == "0":
                lineas.append(f"g {px} {py} {px} {py + 32} 0")
            else:
                lineas.append(f"207 {px} {py} {px + 32} {py} 0 {red}")
    r.shuffle(lineas)
    return "$ 1 5.0E-6 10 63 10.0 62\n" + "\n".join(lineas) + "\n", redes, plan


@pytest.mark.parametrize("semilla", range(30))
def test_falstad_aleatorio_da_las_tensiones_del_mna_exacto(semilla):
    texto, redes, plan = genera_falstad(semilla)
    imp = importa_falstad(texto, f"f{semilla}")
    out = dict(corre(imp.circuito, Analisis("OP")).puntos)
    exacto = mna_exacto(redes, plan, {"R": R_FALSTAD, "V": V_FALSTAD, "I": I_FALSTAD})
    for red in redes:
        assert _cerca(out[red], exacto[red]), (semilla, red, out[red], exacto[red], texto)


def test_el_oraculo_no_es_trivial():
    """El MNA exacto da el divisor de la ola 49 (10 V, 1k/3k → 7,5 V) y la generación varía."""
    plan = [("V", "a", "0", "10"), ("R", "a", "b", "1k"), ("R", "b", "0", "3k")]
    t = {"R": {"1k": F(1000), "3k": F(3000)}, "V": {"10": F(10)}}
    assert mna_exacto(["a", "b"], plan, t) == {"a": F(10), "b": F(15, 2)}
    tensiones = {tuple(sorted(mna_exacto(*genera_falstad(s)[1:],
                                         {"R": R_FALSTAD, "V": V_FALSTAD, "I": I_FALSTAD}).items()))
                 for s in range(30)}
    assert len(tensiones) == 30
    assert sum("I" in {p[0] for p in genera_falstad(s)[2]} for s in range(30)) >= 10
    assert len({g for s in range(30) for g in genera_asc(s)[0].split() if g in GIROS_ASC}) == 6


# -- Falstad con reactivos (2026-11-27) ---------------------------------------------------------
def genera_falstad_reactivo(semilla: int):
    """Como ``genera_falstad``, y a cada resistencia, al azar: un condensador en paralelo
    (C = 1e-4/R) o una bobina en serie por una red intermedia «xk» (L = R·1e-4); τ = 0,1 ms en
    cada rama, y **Euler hacia atrás** en CircuitJS (bandera 2): con la trapezoidal, una bobina en
    serie con una fuente de corriente sin resistencia que la amortigüe alterna de signo paso a paso y
    no se asienta (medido el 2026-11-27: 88 V de error en la semilla 19). En continua C es abierto y L un corto: el MNA exacto es el del circuito sin ellos
    y «xk» vale lo que su extremo. → (texto, redes, plan, intermedias {xk: red})."""
    r = random.Random(5900 + semilla)
    redes, plan = planea(r, R_FALSTAD, V_FALSTAD, I_FALSTAD)
    celdas = r.sample([(x, y) for x in range(10) for y in range(8)], 2 * len(plan))
    lineas, intermedias = [], {}
    ocupadas = iter(celdas)

    def etiqueta(px, py, red):
        return f"g {px} {py} {px} {py + 32} 0" if red == "0" else f"207 {px} {py} {px + 32} {py} 0 {red}"

    def pieza(letra, p, q, valor, extra="", flags=0):
        cx, cy = next(ocupadas)
        x, y = 160 * cx, 160 * cy
        fin = r.choice([(x + 64, y), (x, y + 64), (x - 64, y), (x, y - 64)])
        lineas.append(f"{letra} {x} {y} {fin[0]} {fin[1]} {flags} {valor}{extra}")
        lineas.append(etiqueta(x, y, p))
        lineas.append(etiqueta(fin[0], fin[1], q))

    for k, (tipo, p, q, txt) in enumerate(plan):
        if tipo == "R":
            valor_r = R_FALSTAD[txt]
            que = r.choice(["nada", "C", "L"])
            if que == "L":
                xk = f"x{k}"
                intermedias[xk] = p
                pieza("l", p, xk, repr(float(valor_r) * 1e-4), " 0", flags=2)
                pieza("r", xk, q, txt)
            else:
                pieza("r", p, q, txt)
                if que == "C":
                    pieza("c", p, q, repr(1e-4 / float(valor_r)), " 0", flags=2)
        elif tipo == "V":
            pieza("v", q, p, "0 40.0 " + txt + " 0.0 0.0 0.5")
        else:
            pieza("i", q, p, txt)
    r.shuffle(lineas)
    return "$ 1 5.0E-6 10 63 10.0 62\n" + "\n".join(lineas) + "\n", redes, plan, intermedias


@pytest.mark.parametrize("semilla", range(30))
def test_falstad_reactivo_da_las_tensiones_del_mna_exacto(semilla):
    texto, redes, plan, inter = genera_falstad_reactivo(semilla)
    imp = importa_falstad(texto, f"fr{semilla}")
    assert any(c.type in ("C", "L") for c in imp.circuito.components)
    out = dict(corre(imp.circuito, Analisis("OP")).puntos)
    exacto = mna_exacto(redes, plan, {"R": R_FALSTAD, "V": V_FALSTAD, "I": I_FALSTAD})
    exacto["0"] = F(0)
    for red in redes + list(inter):
        e = exacto[inter.get(red, red)]
        assert _cerca(out[red], e), (semilla, red, out[red], e, texto)
