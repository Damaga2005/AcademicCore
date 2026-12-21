# SPDX-License-Identifier: MIT
"""DL-10: formatos de intercambio (PLA, CSV, BLIF) y la conversión BLIF ↔ diseño.

Evidencia y sus límites:

- PLA y CSV: ida y vuelta exacta (la ``TruthTable`` releída es la misma) en tablas
  aleatorias con semilla fija, y la semántica de cada ``.type`` en casos pequeños escritos a
  mano según espresso(5). Errores: ON ∩ OFF, filas sin especificar en ``fdr``, símbolos y
  palabras clave no admitidos, límites.
- BLIF: **dos evaluadores independientes**. ``formatos.blif.evaluar`` evalúa las cubiertas
  tal cual; el diseño importado se evalúa con el simulador del editor
  (``DigitalDesign.evaluar`` o ``evaluar_secuencial``), que no ve el BLIF. Se comparan en
  **todas** las combinaciones de entrada de redes BLIF aleatorias (cubiertas ON y OFF,
  constantes, varios niveles). La ida diseño → BLIF → diseño se comprueba con
  ``equivalencia_de_circuitos`` (miter) y el BLIF escrito, con su propio evaluador.
- Secuencial: diseños con DFF/TFF/JK/DLATCH aleatorios, exportados, comparados con el paso
  a paso del BLIF (evaluador propio) en secuencias de entradas con semilla fija.
- Entradas hostiles: texto aleatorio y mutaciones de BLIF/PLA válidos solo pueden dar
  ``ValidationError`` (nunca otra excepción ni un resultado silencioso de algo inválido).

No se demuestra: equivalencia general fuera de las instancias generadas; compatibilidad con
herramientas externas (SIS, ABC, Espresso no están instalados: no se han ejecutado); la
semántica de latches sin reloj (la especificación la deja abierta: se elige DFF ascendente
con un reloj nuevo y se avisa).
"""

from __future__ import annotations

import itertools
import random

import pytest

from academic_core.application.digital_design import TRISTATE, DigitalDesign
from academic_core.application.digital_intercambio import (
    blif_a_diseno,
    csv_a_tabla,
    diseno_a_blif,
    pla_a_tabla,
    tabla_a_csv,
    tabla_a_pla,
)
from academic_core.domain.digital.boolean.equiv import equivalencia_de_circuitos
from academic_core.domain.digital.boolean.truth import TruthTable
from academic_core.domain.digital.drc import pines_biestable
from academic_core.domain.digital.formatos import blif as B
from academic_core.domain.digital.formatos import pla as P
from academic_core.domain.digital.formatos.tabla_csv import leer_tabla_csv
from academic_core.errors import ValidationError

NOMBRES = "ABCDEFGHIJKL"


def _tabla_aleatoria(rng, n, m):
    full = (1 << (1 << n)) - 1
    unos, dcs = [], []
    for _ in range(m):
        d = rng.getrandbits(1 << n) & rng.getrandbits(1 << n) if rng.random() < .6 else 0
        unos.append(rng.getrandbits(1 << n) & ~d & full)
        dcs.append(d & full)
    return TruthTable(tuple(NOMBRES[:n]), tuple(f"F{j}" for j in range(m)), tuple(unos),
                      tuple(dcs))


# ------------------------------------------------------------------------------- PLA
@pytest.mark.parametrize("tipo", ["fd", "fr"])
@pytest.mark.parametrize("minimizar", [False, True])
def test_pla_ida_y_vuelta_exacta(tipo, minimizar):
    rng = random.Random(f"pla{tipo}{minimizar}")
    for _ in range(40):
        t = _tabla_aleatoria(rng, rng.randint(1, 6), rng.randint(1, 3))
        texto = tabla_a_pla(t, tipo=tipo, minimizar=minimizar)
        t2, avisos = pla_a_tabla(texto)
        assert t2 == t and avisos == ()


def test_pla_minimizado_es_mas_corto():
    rng = random.Random(7)
    t = _tabla_aleatoria(rng, 6, 1)
    assert len(tabla_a_pla(t, minimizar=True)) < len(tabla_a_pla(t))


def _pla(tipo, *cubos, i=2):
    return P.leer_pla(f".i {i}\n.o 1\n.type {tipo}\n" + "\n".join(cubos) + "\n.e\n").tabla


@pytest.mark.parametrize("tipo, cubos, unos, indif", [
    # espresso(5): con f solo cuenta el ON; «-» y «0» no significan nada
    ("f", ["11 1", "00 -", "01 0"], {3}, set()),
    # fd: «-» es DC; un mintérmino en ON y DC es DC
    ("fd", ["11 1", "1- -"], set(), {2, 3}),
    ("fd", ["0- 1", "11 -"], {0, 1}, {3}),
    # fr: lo que no es ON ni OFF es DC
    ("fr", ["11 1", "00 0"], {3}, {1, 2}),
    # r: el ON es el complemento del OFF
    ("r", ["11 0", "00 1"], {0, 1, 2}, set()),
    # dr: OFF y DC dados, ON el resto
    ("dr", ["11 0", "10 -"], {0, 1}, {2}),
    # fdr: todo especificado
    ("fdr", ["11 1", "10 -", "0- 0"], {3}, {2}),
    # «~» no significa nada en ningún tipo; «4» = 1, «2» = «-», «3» = «~»
    ("fd", ["11 ~", "01 4", "10 2", "00 3"], {1}, {2}),
])
def test_pla_semantica_de_cada_tipo(tipo, cubos, unos, indif):
    t = _pla(tipo, *cubos)
    assert set(t.minterms("f1")) == unos
    assert set(t.dont_cares("f1")) == indif


@pytest.mark.parametrize("texto, mensaje", [
    (".i 2\n.o 1\n.type fr\n1- 1\n11 0\n", "ON-set y en el OFF-set"),
    (".i 2\n.o 1\n.type fdr\n11 1\n", "sin especificar"),
    (".i 2\n.o 1\n.type dr\n11 0\n1- -\n", "DC-set y en el OFF-set"),
    (".i 2\n.o 1\n.mv 3 2 2 2\n", "no se admite"),
    (".i 2\n.o 1\n.pair 1 (a b)\n", "no se admite"),
    (".i 2\n.o 1\n.raro\n", "desconocida"),
    (".i 2\n.o 1\n1x 1\n", "plano de entrada"),
    (".i 2\n.o 1\n11 7\n", "plano de salida"),
    (".i 2\n.o 1\n111 1\n", "símbolos"),
    ("11 1\n", "faltan .i y .o"),
    (".i 17\n.o 1\n", ".i entre"),
    (".i 2\n.o 65\n", ".o entre"),
    (".i 2\n.i 2\n.o 1\n", "repetido"),
    (".i 2\n.o 1\n.ilb a\n", "lleva 2 nombres"),
    (".i 2\n.o 1\n11 1\n.type f\n", "antes de los cubos"),
    (".i 2\n.o 1\n.type q\n", ".type"),
    (".i 2\n.o 1\n.phase 11\n", ".phase"),
])
def test_pla_falla_cerrado(texto, mensaje):
    with pytest.raises(ValidationError, match="INVALID_PLA") as e:
        P.leer_pla(texto)
    assert mensaje in str(e.value)


def test_pla_limites():
    with pytest.raises(ValidationError, match="demasiado grande"):
        P.leer_pla("#" * (P.MAX_TEXTO + 1))
    muchos = ".i 16\n.o 1\n" + "1" * 16 + " 1\n" * 1
    assert P.leer_pla(muchos).tabla.n == 16
    with pytest.raises(ValidationError, match="más de"):
        P.leer_pla(".i 2\n.o 1\n" + "11 1\n" * (P.MAX_CUBOS + 1))


def test_pla_nombres_no_validos_se_renombran_con_aviso():
    p = P.leer_pla(".i 2\n.o 1\n.ilb carry_in b\n.ob s\n11 1\n")
    assert p.entradas == ("x1", "b") and len(p.avisos) == 1 and "carry_in" in p.avisos[0]


def test_pla_espresso5_ejemplo1_sumador():
    """espresso(5), «Example 1»: el sumador de 2 bits en mintérminos (descriptivo: no trae
    resultado que comprobar; se comprueba contra la suma entera)."""
    filas = ["0000 000", "0001 001", "0010 010", "0011 011", "0100 001", "0101 010",
             "0110 011", "0111 100", "1000 010", "1001 011", "1010 100", "1011 101",
             "1100 011", "1101 100", "1110 101", "1111 110"]
    t = P.leer_pla(".i 4\n.o 3\n.ilb a1 a0 b1 b0\n.ob s2 s1 s0\n.p 16\n"
                   + "\n".join(filas) + "\n.e\n").tabla
    for m in range(16):
        s = (m >> 2) + (m & 3)
        assert [int(m in t.minterms(o)) for o in t.outputs] == [s >> 2 & 1, s >> 1 & 1, s & 1]


# ------------------------------------------------------------------------------- CSV
def test_csv_ida_y_vuelta_exacta():
    rng = random.Random("csv")
    for _ in range(60):
        t = _tabla_aleatoria(rng, rng.randint(1, 7), rng.randint(1, 4))
        assert csv_a_tabla(tabla_a_csv(t)) == t
        assert csv_a_tabla(t.to_csv("gray"), t.n) == t


@pytest.mark.parametrize("texto, mensaje", [
    ("", "vacío"),
    ("a,b\n", "fila"),
    ("fila,A,F\n0,0,1\n1,1,0\n2,1,0\n", "2^n"),
    ("fila,A,F\n0,0,1\n", "de 1 a"),
    ("fila,A,F\n0,0,1\n0,0,1\n", "repetida"),
    ("fila,A,F\n0,0,1\n1,1,2\n", "valor de salida"),
    ("fila,A,F\n1,0,1\n0,1,0\n", "«fila» dice"),
    ("fila,A,F\n0,0,1\n1,1\n", "columnas"),
    ("fila,A,F\n0,0,1\n1,x,0\n", "0 o 1"),
    ("fila,A\n0,0\n1,1\n", "al menos una salida"),
    ("fila,A,A\n0,0,1\n1,1,0\n", "repetidos"),
])
def test_csv_falla_cerrado(texto, mensaje):
    with pytest.raises(ValidationError, match="INVALID_CSV") as e:
        leer_tabla_csv(texto)
    assert mensaje in str(e.value)


# ------------------------------------------------------------------------------- BLIF
def test_blif_continuacion_comentarios_y_constantes():
    r = B.leer_blif(".model m  # comentario\n.inputs a \\\n b\n.outputs c k0 k1\n"
                    ".names a b c\n11 1\n.names k0\n.names k1\n1\n.end\n")
    assert r.entradas == ("a", "b") and r.salidas == ("c", "k0", "k1")
    v = B.evaluar(r, {"a": 1, "b": 1})
    assert (v["c"], v["k0"], v["k1"]) == (1, 0, 1)


def test_blif_cubierta_del_off_set():
    r = B.leer_blif(".model m\n.inputs a b\n.outputs y\n.names a b y\n11 0\n.end\n")
    assert [B.evaluar(r, {"a": a, "b": b})["y"] for a in (0, 1) for b in (0, 1)] == [1, 1, 1, 0]


def test_blif_subcircuitos_anidados():
    texto = """.model top
.inputs a b c
.outputs y
.subckt and2 x=a y=b z=t
.subckt and2 x=t y=c z=y
.end
.model and2
.inputs x y
.outputs z
.subckt inv i=n o=z
.names x y n
11 0
.end
.model inv
.inputs i
.outputs o
.names i o
0 1
.end
"""
    r = B.leer_blif(texto)
    for a, b, c in itertools.product((0, 1), repeat=3):
        assert B.evaluar(r, {"a": a, "b": b, "c": c})["y"] == (a & b & c)


@pytest.mark.parametrize("texto, mensaje", [
    (".model m\n.inputs a\n.outputs y\n.names a y\n1 1\n0 0\n.end", "mezcla"),
    (".model m\n.inputs a\n.outputs y\n.names a b y\n11 1\n.end", "sin definir"),
    (".model m\n.inputs a\n.outputs y\n.names a y\n1 1\n.names a y\n0 1\n.end",
     "dos conductores"),
    (".model m\n.inputs a\n.outputs y\n.names a y\n1 1\n.latch a y re a 0\n.end",
     "dos conductores"),
    (".model m\n.inputs a\n.outputs y\n.names a z y\n11 1\n.names y z\n1 1\n.end",
     "ciclo combinacional"),
    (".model m\n.inputs a\n.outputs y\n.gate and2 a=a b=a O=y\n.end", "no se admite"),
    (".model m\n.inputs a\n.outputs y\n.latch a y as a 0\n.end", "asíncronos"),
    (".model m\n.inputs a\n.outputs y\n.latch a y re a 5\n.end", "valor inicial"),
    (".model m\n.inputs a\n.outputs y\n.latch a y xx a 0\n.end", "tipo de latch"),
    (".model m\n.inputs a\n.outputs y\n.subckt nada x=a\n.end", "no definido"),
    (".model m\n.inputs a\n.outputs y\n.subckt m a=a y=y\n.end", "se contiene"),
    ((".model m\n.inputs a\n.outputs y\n.subckt s q=a\n.end\n.model s\n.inputs x\n"
      ".outputs z\n.names x z\n1 1\n.end"), "no tiene los terminales"),
    ((".model m\n.inputs a\n.outputs y\n.subckt s\n.end\n.model s\n.inputs x\n"
      ".outputs z\n.names x z\n1 1\n.end"), "sin conectar"),
    (".model m\n.inputs a\n.outputs y\n.names a y\n1x 1\n.end", "plano de entrada"),
    (".model m\n.inputs a\n.outputs y\n.names a y\n1 2\n.end", "plano de salida"),
    (".model m\n.inputs a\n.outputs y\n.names y\n11\n.end", "constante"),
    ("11 1\n", "fuera de una cubierta"),
    (".model m\n.raro\n.end", "desconocida"),
    (".model m\n.end\n.model m\n.end", "repetido"),
    (".model m\n.inputs a a\n.outputs a\n.end", "repetidas"),
    (".model m\n.inputs a\n.outputs y\n.names a y\n1 1\n.exdc\n.names b y\n1 1\n.end",
     "entrada primaria"),
    ("", "ningún modelo"),
])
def test_blif_falla_cerrado(texto, mensaje):
    with pytest.raises(ValidationError, match="INVALID_BLIF") as e:
        B.leer_blif(texto)
    assert mensaje in str(e.value)


def test_blif_limites():
    with pytest.raises(ValidationError, match="demasiado grande"):
        B.leer_blif("#" * (B.MAX_TEXTO + 1))
    ins = " ".join(f"a{k}" for k in range(B.MAX_ENTRADAS_NODO + 1))
    with pytest.raises(ValidationError, match="más de"):
        B.leer_blif(f".model m\n.inputs {ins}\n.outputs y\n.names {ins} y\n.end")
    # jerarquía demasiado profunda (cadena de modelos)
    k = B.MAX_PROFUNDIDAD + 2
    texto = "".join(f".model m{i}\n.inputs a\n.outputs y\n.subckt m{i + 1} a=a y=y\n.end\n"
                    for i in range(k)) + f".model m{k}\n.inputs a\n.outputs y\n.names a y\n1 1\n.end\n"
    with pytest.raises(ValidationError, match="jerarquía"):
        B.leer_blif(texto)
    # explosión exponencial al aplanar: cada nivel instancia el siguiente dos veces
    texto = "".join(f".model m{i}\n.inputs a\n.outputs y z\n.subckt m{i + 1} a=a y=y z=p\n"
                    f".subckt m{i + 1} a=a y=z z=q\n.end\n" for i in range(7))
    texto += ".model m7\n.inputs a\n.outputs y z\n" + "".join(
        f".names a t{j}\n1 1\n" for j in range(40)) + ".names a y\n1 1\n.names a z\n0 1\n.end\n"
    with pytest.raises(ValidationError, match="nodos al aplanar"):
        B.leer_blif(texto)


# ------------------------------------------------------------- BLIF aleatorio → diseño
def _blif_aleatorio(rng, n_in, n_nodos, n_out):
    ins = [f"i{k}" for k in range(n_in)]
    redes = list(ins)
    lineas = [".model r", ".inputs " + " ".join(ins)]
    cuerpo = []
    for k in range(n_nodos):
        nombre = f"n{k}" if rng.random() < .8 else f"n.{k}[x]"     # nombres a sanear
        a = rng.randint(0, min(5, len(redes)))
        ent = rng.sample(redes, a)
        cuerpo.append(".names " + " ".join([*ent, nombre]))
        if a == 0:
            if rng.random() < .5:
                cuerpo.append("1")
        else:
            sal = rng.choice("01")
            for _ in range(rng.randint(0, 4)):
                cuerpo.append("".join(rng.choice("01--") for _ in ent) + " " + sal)
        redes.append(nombre)
    outs = rng.sample(redes[n_in:], min(n_out, n_nodos))
    if rng.random() < .3:
        outs.append(ins[0])                                    # salida que es una entrada
    lineas.append(".outputs " + " ".join(outs))
    return "\n".join([*lineas, *cuerpo, ".end"]) + "\n", ins, outs


@pytest.mark.parametrize("semilla", range(12))
def test_blif_importado_coincide_con_el_evaluador_blif(semilla):
    """Diferencial: cubiertas evaluadas tal cual frente al simulador del editor sobre el
    diseño importado, en **todas** las combinaciones de entrada."""
    rng = random.Random(semilla)
    for _ in range(15):
        texto, ins, outs = _blif_aleatorio(rng, rng.randint(1, 5), rng.randint(1, 12),
                                           rng.randint(1, 4))
        red = B.leer_blif(texto)
        imp = blif_a_diseno(texto)
        d = imp.diseno
        assert d.problems() == []
        for bits in itertools.product((0, 1), repeat=len(ins)):
            x = dict(zip(ins, bits))
            esperado = B.evaluar(red, x)
            obtenido = d.evaluar({imp.nombres[k]: v for k, v in x.items()})
            for o in outs:
                oid = imp.nombres.get(f"{o}#salida", imp.nombres[o])
                assert obtenido[oid] == esperado[o], (texto, x, o)


@pytest.mark.parametrize("semilla", range(6))
def test_blif_ida_y_vuelta_por_el_diseno(semilla):
    """BLIF → diseño → BLIF: el segundo BLIF, con su propio evaluador, da lo mismo."""
    rng = random.Random(100 + semilla)
    for _ in range(10):
        texto, ins, outs = _blif_aleatorio(rng, rng.randint(1, 5), rng.randint(1, 10), 3)
        red = B.leer_blif(texto)
        imp = blif_a_diseno(texto)
        red2 = B.leer_blif(diseno_a_blif(imp.diseno))
        for bits in itertools.product((0, 1), repeat=len(ins)):
            x = dict(zip(ins, bits))
            v1 = B.evaluar(red, x)
            v2 = B.evaluar(red2, {imp.nombres[k]: v for k, v in x.items()})
            for o in outs:
                assert v2[imp.nombres.get(f"{o}#salida", imp.nombres[o])] == v1[o]


# ------------------------------------------------------------- diseño aleatorio → BLIF
def _diseno_aleatorio(rng, n_in, n_puertas, n_out):
    d = DigitalDesign("aleatorio")
    fuentes = [d.add_input() for _ in range(n_in)]
    if rng.random() < .3:
        fuentes.append(d.add_const(rng.randint(0, 1)))
    for _ in range(n_puertas):
        t = rng.choice(["NOT", "AND", "OR", "XOR", "NAND", "NOR", "XNOR"])
        g = d.add_gate(t)
        n = 1 if t == "NOT" else rng.randint(2, 4)
        if t != "NOT":
            d.set_arity(g, n)
        for p in range(n):
            d.connect(rng.choice(fuentes), g, p)
        fuentes.append(g)
    for _ in range(n_out):
        o = d.add_output()
        d.connect(rng.choice(fuentes[n_in:] or fuentes), o, 0)
    return d


@pytest.mark.parametrize("semilla", range(10))
def test_diseno_blif_diseno_es_equivalente(semilla):
    rng = random.Random(f"dis{semilla}")
    for _ in range(10):
        d = _diseno_aleatorio(rng, rng.randint(1, 5), rng.randint(1, 15), rng.randint(1, 3))
        texto = diseno_a_blif(d)
        imp = blif_a_diseno(texto)
        r = equivalencia_de_circuitos(d.datos_planos(), imp.diseno.datos_planos())
        assert r.equivalentes, (texto, r)
        # y el BLIF escrito, con su propio evaluador, frente al simulador del editor
        red = B.leer_blif(texto)
        ins = list(red.entradas)
        for bits in itertools.product((0, 1), repeat=len(ins)):
            x = dict(zip(ins, bits))
            v = d.evaluar(x)
            e = B.evaluar(red, x)
            assert all(v[o] == e[o] for o in red.salidas)


def test_equivalencia_detecta_una_puerta_cambiada():
    """Control negativo: cambiar una puerta del diseño importado tiene que notarse."""
    rng = random.Random(5)
    d = _diseno_aleatorio(rng, 3, 6, 2)
    imp = blif_a_diseno(diseno_a_blif(d))
    d2 = imp.diseno
    puerta = next(e for e, x in d2.elements.items() if x["type"] in ("AND", "OR"))
    d2.elements[puerta]["type"] = "OR" if d2.elements[puerta]["type"] == "AND" else "AND"
    vistas = 0
    for bits in itertools.product((0, 1), repeat=3):
        x = dict(zip(sorted(e for e, v in d.elements.items() if v["type"] == "INPUT"), bits))
        a, b = d.evaluar(x), d2.evaluar(x)
        vistas += any(a[o] != b[o] for o in a if d.elements.get(o, {}).get("type") == "OUTPUT")
    r = equivalencia_de_circuitos(d.datos_planos(), d2.datos_planos())
    assert r.equivalentes == (vistas == 0)


def test_arbol_para_mas_de_ocho_literales():
    ins = [f"a{k}" for k in range(12)]
    texto = (".model m\n.inputs " + " ".join(ins) + "\n.outputs y z\n.names "
             + " ".join(ins) + " y\n" + "1" * 12 + " 1\n" + ".names " + " ".join(ins)
             + " z\n" + "\n".join("-" * k + "1" + "-" * (11 - k) + " 0" for k in range(12))
             + "\n.end\n")
    imp = blif_a_diseno(texto)
    assert all(x.get("n", 1) <= 8 for x in imp.diseno.elements.values())
    red = B.leer_blif(texto)
    rng = random.Random(1)
    puntos = [[1] * 12, [0] * 12] + [[rng.randint(0, 1) for _ in ins] for _ in range(200)]
    for bits in puntos:
        x = dict(zip(ins, bits))
        v = imp.diseno.evaluar(x)
        e = B.evaluar(red, x)
        assert (v["y"], v["z"]) == (e["y"], e["z"])


@pytest.mark.parametrize("que, mensaje", [
    ("od", "drenador abierto"),
    ("tri", "no se puede exportar"),
    ("sr", "SR"),
    ("async", "asíncronas"),
    ("suelto", "sin conectar"),
])
def test_exportar_falla_cerrado(que, mensaje):
    d = DigitalDesign("x")
    a, b = d.add_input(), d.add_input()
    o = d.add_output()
    if que == "od":
        g = d.add("NAND_OD")
        d.connect(a, g, 0)
        d.connect(b, g, 1)
    elif que == "tri":
        g = d.add_gate(min(TRISTATE))
        d.connect(a, g, 0)
        d.connect(b, g, 1)
    elif que in ("sr", "async"):
        g = d.add_gate("SRFF" if que == "sr" else "DFF")
        if que == "async":
            d.set_flipflop(g, asincronas=True)
        for p in range(len(pines_biestable(d.elements[g]))):
            d.connect(a if p != 1 else b, g, p)
    else:
        g = d.add_gate("AND")
        d.connect(a, g, 0)
    d.connect(g, o, 0)
    with pytest.raises(ValidationError) as e:
        diseno_a_blif(d)
    assert mensaje in str(e.value)


# ------------------------------------------------------------------------------- secuencial
def _paso_blif(red, x_antes, x, estado):
    """Un instante del BLIF con retardo 0: los latches de flanco capturan el valor de su
    entrada **antes** del instante si su control tiene el flanco; los transparentes siguen
    a su entrada mientras están activos (sin lazos por ellos en estas pruebas)."""
    antes = B.evaluar(red, x_antes, estado)
    nuevo = dict(estado)
    for la in red.latches:
        c0, c1 = antes[la.control], B.evaluar(red, x, estado)[la.control]
        if la.tipo == "re" and (c0, c1) == (0, 1) or la.tipo == "fe" and (c0, c1) == (1, 0):
            nuevo[la.salida] = antes[la.entrada]
    for _ in range(len(red.latches) + 1):
        v = B.evaluar(red, x, nuevo)
        for la in red.latches:
            if la.tipo in ("ah", "al") and v[la.control] == (la.tipo == "ah"):
                nuevo[la.salida] = v[la.entrada]
    return nuevo


def _depende_de_flanco(d, ref, flanco):
    """¿Depende ``ref`` (por la lógica combinacional) de un biestable de ese flanco?"""
    vistos, pila = set(), [ref]
    while pila:
        e = pila.pop()
        if e in vistos:
            continue
        vistos.add(e)
        x = d.elements[e]
        if x["type"] in ("DFF", "TFF", "JKFF") and x["flanco"] == flanco:
            return True
        if x["type"] in ("AND", "OR", "XOR", "NAND", "NOT", "NOR", "XNOR"):
            pila += [s for s, dst, _p in d.wires if dst == e]
    return False


def _secuencial_aleatorio(rng):
    d = DigitalDesign("seq")
    datos = [d.add_input() for _ in range(rng.randint(1, 3))]
    clk = d.add_input()
    fuentes = list(datos)
    ffs = []
    for _ in range(rng.randint(1, 3)):
        t = rng.choice(["DFF", "TFF", "JKFF", "DFF"])
        f = d.add_gate(t)
        d.set_flipflop(f, flanco=rng.choice(["asc", "desc"]), inicial=rng.randint(0, 1))
        ffs.append((f, t))
        fuentes.append(f)
    for _ in range(rng.randint(1, 5)):
        t = rng.choice(["AND", "OR", "XOR", "NAND"])
        g = d.add_gate(t)
        for p in range(2):
            d.connect(rng.choice(fuentes), g, p)
        fuentes.append(g)
    for f, t in ffs:
        npin = {"DFF": 1, "TFF": 1, "JKFF": 2}[t]
        for p in range(npin):
            d.connect(rng.choice([s for s in fuentes if s != f]), f, p)
        d.connect(clk, f, npin)
    if rng.random() < .5:                                    # un latch transparente
        lt = d.add_gate("DLATCH")
        d.set_flipflop(lt, flanco=rng.choice(["asc", "desc"]), inicial=0)
        # su dato puede salir de entradas, puertas o biestables de flanco (nada depende aún
        # del latch: no hay lazo a través de él), salvo de lo que cambia en el flanco que
        # cierra el latch: eso es una carrera con retardo 0 (el simulador da «X», ver
        # test_carrera_del_latch_da_x)
        cierre = "desc" if d.elements[lt]["flanco"] == "asc" else "asc"
        d.connect(rng.choice([f for f in fuentes if not _depende_de_flanco(d, f, cierre)]),
                  lt, 0)
        d.connect(clk, lt, 1)
        fuentes.append(lt)
    for s in rng.sample(fuentes[len(datos):], min(3, len(fuentes) - len(datos))):
        o = d.add_output()
        d.connect(s, o, 0)
    return d, datos, clk


@pytest.mark.parametrize("semilla", range(16))
def test_secuencial_exportado_sigue_al_simulador(semilla):
    rng = random.Random(f"seq{semilla}")
    for _ in range(4):
        d, datos, clk = _secuencial_aleatorio(rng)
        texto = diseno_a_blif(d)
        red = B.leer_blif(texto)
        assert clk in red.relojes
        historia = []
        x = {**{e: 0 for e in datos}, clk: 0}
        estado = {la.salida: la.inicial for la in red.latches}
        historia.append(dict(x))
        for _ in range(6):
            pasos = [{**x, **{e: rng.randint(0, 1) for e in datos}}]
            pasos.append({**pasos[-1], clk: 1})
            pasos.append({**pasos[-1], clk: 0})
            for nx in pasos:
                estado = _paso_blif(red, x, nx, estado)
                x = nx
                historia.append(dict(x))
                sim = d.evaluar_secuencial(historia)
                v = B.evaluar(red, x, estado)
                for o in red.salidas:
                    assert sim[o] == str(v[o]), (texto, historia, o)


_SIN_RELOJ = (".model m\n.inputs d c\n.outputs q p r s t\n.latch d q 1\n"
              ".latch d p fe c 0\n.latch d r ah c 2\n.latch d s al c 3\n"
              ".latch d t re NIL 0\n.end\n")


@pytest.mark.parametrize("texto", [_SIN_RELOJ, ".inputs d\n.outputs q\n.latch d q 0\n.end\n",
                                   ".inputs d\n.outputs q\n.latch d q re NIL 0\n.end\n"])
def test_latch_sin_reloj_se_rechaza_por_defecto(texto):
    """El reloj global de BLIF no está definido: sin pedirlo, no se inventa (falla cerrado)."""
    with pytest.raises(ValidationError, match="reloj global"):
        blif_a_diseno(texto)
    with pytest.raises(ValidationError):
        blif_a_diseno(texto, reloj_global="sí")
    assert blif_a_diseno(".inputs d c\n.outputs q\n.latch d q re c 0\n.end\n").avisos == ()


def test_latch_sin_reloj_y_tipos():
    r = blif_a_diseno(_SIN_RELOJ, reloj_global=True)
    els = r.diseno.elements
    q, p, rr, s, t = (r.nombres[k] for k in "qprst")
    assert (els[q]["type"], els[q]["flanco"], els[q]["inicial"]) == ("DFF", "asc", 1)
    assert (els[p]["type"], els[p]["flanco"]) == ("DFF", "desc")
    assert (els[rr]["type"], els[rr]["flanco"], els[rr]["inicial"]) == ("DLATCH", "asc", "X")
    assert (els[s]["type"], els[s]["flanco"]) == ("DLATCH", "desc")
    assert els[t]["type"] == "DFF"
    assert any("reloj" in a for a in r.avisos)
    assert r.diseno.source_of(q, 1) == r.diseno.source_of(t, 1)
    texto = diseno_a_blif(r.diseno)
    assert ".latch d r ah c 3" in texto.replace(r.nombres["r"], "r")


def test_exdc_se_ignora_con_aviso():
    r = blif_a_diseno(".model a\n.inputs x y\n.outputs j\n.names x y j\n11 1\n.exdc\n"
                      ".names x j\n1 1\n.end\n")
    assert any(".exdc" in a for a in r.avisos)


# ------------------------------------------------------------------------------- hostiles
def test_texto_hostil_solo_da_errores_de_validacion():
    rng = random.Random("hostil")
    base_blif = (".model m\n.inputs a b\n.outputs y\n.latch y q re a 0\n.names a b q y\n"
                 "1-1 1\n01- 1\n.subckt s x=a\n.end\n.model s\n.inputs x\n.outputs z\n"
                 ".names x z\n0 1\n.end\n")
    base_pla = ".i 3\n.o 2\n.ilb a b c\n.ob f g\n.type fr\n1-0 10\n0-- 01\n.e\n"
    alfabeto = list(".\\#-01~ \n=abxyz") + [".names", ".latch", ".subckt", ".model", ".end",
                                             ".i", ".o", ".type", "re", "\x00", "é"]
    for base, leer in ((base_blif, B.leer_blif), (base_pla, P.leer_pla),
                       (base_blif, blif_a_diseno)):
        for _ in range(400):
            s = list(base)
            for _ in range(rng.randint(1, 6)):
                k = rng.randrange(len(s) + 1)
                op = rng.random()
                if op < .4 and s:
                    del s[min(k, len(s) - 1)]
                else:
                    s.insert(k, rng.choice(alfabeto))
            try:
                leer("".join(s))
            except ValidationError:
                pass
    for _ in range(200):
        basura = "".join(rng.choice(alfabeto) for _ in range(rng.randint(0, 80)))
        for leer in (B.leer_blif, P.leer_pla, leer_tabla_csv):
            try:
                leer(basura)
            except ValidationError:
                pass


def test_control_negativo_del_diferencial_secuencial():
    """Si el BLIF exportado tuviera el flanco cambiado, el paso a paso lo notaría (si no,
    la comparación secuencial no estaría mirando los biestables)."""
    rng = random.Random("neg")
    notadas = probadas = 0
    for _ in range(20):
        d, datos, clk = _secuencial_aleatorio(rng)
        texto = diseno_a_blif(d)
        cambiado = texto.replace(" re ", " XX ").replace(" fe ", " re ").replace(" XX ", " fe ")
        if cambiado == texto:
            continue
        red = B.leer_blif(cambiado)
        probadas += 1
        x = {**{e: 0 for e in datos}, clk: 0}
        estado = {la.salida: la.inicial for la in red.latches}
        historia, distinto = [dict(x)], False
        for _ in range(6):
            pasos = [{**x, **{e: rng.randint(0, 1) for e in datos}}]
            pasos += [{**pasos[-1], clk: 1}, {**pasos[-1], clk: 0}]
            for nx in pasos:
                estado = _paso_blif(red, x, nx, estado)
                x = nx
                historia.append(dict(x))
                sim = d.evaluar_secuencial(historia)
                v = B.evaluar(red, x, estado)
                distinto |= any(sim[o] != str(v[o]) for o in red.salidas)
        notadas += distinto
    assert probadas >= 15 and notadas >= probadas * 2 // 3, (probadas, notadas)


def test_carrera_del_latch_da_x():
    """Latch transparente a 1 cuyo dato lo cambia un biestable de flanco de bajada: al bajar
    el reloj, el latch se cierra y su dato cambia en el mismo instante (retardo 0). El
    simulador del editor da «X» (conservador); el BLIF no tiene tiempos para decidirlo, así
    que estas carreras quedan fuera de la comparación secuencial (declarado en la matriz)."""
    d = DigitalDesign("carrera")
    a, clk = d.add_input(), d.add_input()
    f = d.add_gate("TFF")
    d.set_flipflop(f, flanco="desc", inicial=0)
    d.connect(a, f, 0)
    d.connect(clk, f, 1)
    lt = d.add_gate("DLATCH")
    d.set_flipflop(lt, flanco="asc", inicial=0)
    d.connect(f, lt, 0)
    d.connect(clk, lt, 1)
    d.connect(lt, d.add_output(), 0)
    h = [{a: 1, clk: 0}, {a: 1, clk: 1}, {a: 1, clk: 0}]
    assert d.evaluar_secuencial(h)[lt] == "X"



# ------------------------------------------------ secuencial con carreras y lazos por latches
# Modelo de referencia del simulador del editor con retardo nulo, escrito aquí a partir de su
# semántica declarada (ciclos delta) y no del motor: la parte combinacional se evalúa con el
# BLIF exportado y el estado es un **conjunto de valores posibles** por biestable.
#
# - Flanco: Q⁺ con los datos de antes del instante, salvo un dato cableado directamente a una
#   entrada que cambia a la vez que el reloj (mismo ciclo delta): ese dato vale «antes» o
#   «ahora» (carrera). Un dato que llega por puertas, latches o biestables cambia en un ciclo
#   delta posterior: el flanco ya vio el de antes.
# - Latch transparente: punto fijo (admite lazos); si no lo hay, oscila (error).
# - Latch que se cierra mientras su dato puede cambiar en el instante (su cono tiene una
#   entrada o un biestable que cambia): carrera; Q⁺ ∈ {Q de antes, D de antes, D de ahora}.
#   Es una sobreaproximación: el editor da X solo si la red de D llega a cambiar. Si el
#   cono pasa por otro latch transparente en ese instante, Q⁺ ∈ {0, 1}.
# - Lazo por un latch transparente con algo que cambia en el instante (se abre, cambia una
#   entrada o un biestable del cono): el valor final depende del transitorio entre ciclos
#   delta; el modelo admite cualquier punto fijo (y lo cuenta como carrera). Lo mismo con
#   lazos a través de varios latches transparentes. Oscila seguro solo si no hay ningún
#   punto fijo; en carrera, el editor puede además dar error (no asentarse).
_SIG = {"DFF": lambda q, p: p[0], "TFF": lambda q, p: p[0] ^ q,
        "JKFF": lambda q, p: p[0] & (1 - q) | (1 - p[1]) & q}


class _Oscila(Exception):
    pass


def _completar(estado):
    claves = sorted(estado)
    for vals in itertools.product(*(sorted(estado[k]) for k in claves)):
        yield dict(zip(claves, vals))


def _posibles(red, x, estado):
    """Valor posible de cada nodo: conjunto de 0/1 sobre todas las completaciones."""
    out = {}
    for e in _completar(estado):
        for k, v in B.evaluar(red, x, e).items():
            out.setdefault(k, set()).add(v)
    return out


def _cono(d, eid, memo=None):
    """Fuentes primarias y biestables de los que depende ``eid`` (cruza puertas)."""
    memo = {} if memo is None else memo
    if eid in memo:
        return memo[eid]
    memo[eid] = set()
    el = d.elements[eid]
    if el["type"] == "INPUT" or el["type"] in ("DFF", "TFF", "JKFF", "DLATCH"):
        memo[eid] = {eid}
        return memo[eid]
    r = set()
    for s, t, _p in d.wires:
        if t == eid:
            r |= _cono(d, s, memo)
    memo[eid] = r
    return r


def _paso_modelo(d, red, clk, x0, x, estado, arranque=False):
    """Un paso del modelo. Devuelve (estado nuevo, ¿hubo carrera?); :class:`_Oscila` si el
    punto fijo de los latches transparentes no existe en ninguna completación, y
    ``ValueError`` si existe solo en algunas (el editor puede dar las dos cosas)."""
    antes = _posibles(red, x0, estado)
    pin = {}
    for s, t, p in d.wires:
        pin[(t, p)] = s
    cambian = {e for e in x if x[e] != x0[e]}
    nuevo = {k: set(v) for k, v in estado.items()}
    carrera = False
    for eid, el in d.elements.items():
        if el["type"] not in _SIG:
            continue
        npin = 2 if el["type"] == "JKFF" else 1
        activo = (0, 1) if el.get("flanco", "asc") == "asc" else (1, 0)
        if (x0[clk], x[clk]) != activo:
            continue
        opciones = []
        for p in range(npin):
            s = pin[(eid, p)]
            o = set(antes[s])
            if s in cambian:
                o.add(x[s])
                carrera = True
            opciones.append(sorted(o))
        nuevo[eid] = {_SIG[el["type"]](q, ps) for q in estado[eid]
                      for ps in itertools.product(*opciones)}
    latches = [k for k, el in d.elements.items() if el["type"] == "DLATCH"]
    transparentes = {k for k in latches
                     if x[clk] == (1 if d.elements[k].get("flanco", "asc") == "asc" else 0)}
    # hasta un punto fijo: un latch que se cierra con el dato tomado de otro latch que también
    # se cierra en carrera (cambia en este paso) también está en carrera, en cualquier orden
    # de recorrido (antes solo se veía si el otro iba primero)
    while True:
        cambia_estado = {k for k in estado if nuevo[k] != estado[k]}
        previo = {k: set(v) for k, v in nuevo.items()}
        for k in latches:
            el = d.elements[k]
            activo = 1 if el.get("flanco", "asc") == "asc" else 0
            if x0[clk] == activo and x[clk] != activo:          # se cierra
                cono = _cono(d, pin[(k, 0)])
                if cono & (transparentes - {k}):
                    # su dato pasa por otro latch que ahora es transparente y puede cambiar
                    # en el instante: carrera, y su valor final aún no se conoce aquí
                    carrera = True
                    nuevo[k] = {0, 1}
                elif cono & (cambian | cambia_estado):
                    carrera = True
                    ahora = _posibles(red, x, nuevo)[pin[(k, 0)]]
                    nuevo[k] = nuevo[k] | set(estado[k]) | antes[pin[(k, 0)]] | ahora
        if nuevo == previo:
            break
    # latches transparentes: punto fijo por completación
    abiertos = [k for k in latches
                if x[clk] == (1 if d.elements[k].get("flanco", "asc") == "asc" else 0)]
    if not abiertos:
        return nuevo, carrera
    # lazos entre latches transparentes (directos o a través de otros transparentes): si
    # alguno se abre ahora o su cono cambia, el valor final depende del transitorio entre
    # ciclos delta y vale **cualquier** punto fijo; solo si no hay ninguno, oscila seguro
    dep = {k: _cono(d, pin[(k, 0)]) & set(abiertos) for k in abiertos}

    def ciclo(k):
        pila, vistos = list(dep[k]), set()
        while pila:
            u = pila.pop()
            if u == k:
                return True
            if u not in vistos:
                vistos.add(u)
                pila += dep[u]
        return False

    abre = x0[clk] != x[clk]
    transitorio = [k for k in abiertos if ciclo(k) and (
        arranque or abre or _cono(d, pin[(k, 0)]) & (cambian | cambia_estado))]
    for k in transitorio:
        nuevo[k], carrera = {0, 1}, True
    finales, oscilan, total = {}, 0, 0
    for e in _completar(nuevo):
        total += 1
        if transitorio:
            fijos = []
            for vals in itertools.product((0, 1), repeat=len(abiertos)):
                f = {**e, **dict(zip(abiertos, vals))}
                v = B.evaluar(red, x, f)
                if all(f[k] == v[pin[(k, 0)]] for k in abiertos):
                    fijos.append(f)
            if not fijos:
                oscilan += 1
                for k in abiertos:          # esta posibilidad no se asienta: cualquier valor
                    finales.setdefault(k, set()).update((0, 1))
                for k, val in e.items():
                    if k not in abiertos:
                        finales.setdefault(k, set()).add(val)
            for f in fijos:
                for k, val in f.items():
                    finales.setdefault(k, set()).add(val)
            continue
        vistos = set()
        while True:                    # sin transitorio: se asienta desde el estado actual
            v = B.evaluar(red, x, e)
            sig = dict(e)
            for k in abiertos:
                sig[k] = v[pin[(k, 0)]]
            if sig == e:
                for k, val in e.items():
                    finales.setdefault(k, set()).add(val)
                break
            clave = tuple(sorted(sig.items()))
            if clave in vistos:
                oscilan += 1
                for k, val in e.items():    # no se asienta: los abiertos, cualquier valor
                    finales.setdefault(k, set()).update((0, 1) if k in abiertos else (val,))
                break
            vistos.add(clave)
            e = sig
    if oscilan == total:
        raise _Oscila
    # si oscila solo en algunas posibilidades, esas dan cualquier valor (y es carrera)
    return finales, carrera or bool(oscilan)


def _secuencial_libre(rng):
    """Como :func:`_secuencial_aleatorio`, sin evitar carreras: datos cableados directamente
    a entradas que cambian con el reloj, latch con dato de cualquier fuente (también de los
    biestables del flanco que lo cierra) y, la mitad de las veces, lazo por el latch."""
    d = DigitalDesign("libre")
    datos = [d.add_input() for _ in range(rng.randint(1, 3))]
    clk = d.add_input()
    fuentes = list(datos)
    ffs = []
    for _ in range(rng.randint(1, 3)):
        t = rng.choice(["DFF", "TFF", "JKFF"])
        f = d.add_gate(t)
        d.set_flipflop(f, flanco=rng.choice(["asc", "desc"]), inicial=rng.randint(0, 1))
        ffs.append((f, t))
        fuentes.append(f)
    for _ in range(rng.randint(1, 4)):
        g = d.add_gate(rng.choice(["AND", "OR", "XOR", "NAND"]))
        for p in range(2):
            d.connect(rng.choice(fuentes), g, p)
        fuentes.append(g)
    lt = d.add_gate("DLATCH")
    d.set_flipflop(lt, flanco=rng.choice(["asc", "desc"]), inicial=rng.randint(0, 1))
    d.connect(clk, lt, 1)
    if rng.random() < .5:                                    # lazo por el latch
        g = d.add_gate(rng.choice(["AND", "OR", "XOR", "NAND"]))
        d.connect(lt, g, 0)
        d.connect(rng.choice(fuentes), g, 1)
        d.connect(g, lt, 0)
        fuentes.append(g)
    else:
        d.connect(rng.choice(fuentes), lt, 0)
    fuentes.append(lt)
    for f, t in ffs:
        npin = {"DFF": 1, "TFF": 1, "JKFF": 2}[t]
        for p in range(npin):
            d.connect(rng.choice([s for s in fuentes if s != f]), f, p)
        d.connect(clk, f, npin)
    for s in rng.sample(fuentes[len(datos):], min(3, len(fuentes) - len(datos))):
        d.connect(s, d.add_output(), 0)
    return d, datos, clk


_CUENTA_CARRERAS = {"exactos": 0, "sanos": 0, "x": 0, "oscila": 0, "oscila_al_arrancar": 0,
                    "error_tras_carrera": 0, "arranque_error": 0, "arranque_u": 0}
_SEMILLAS_CARRERAS: set[int] = set()   # las que han terminado en este proceso


@pytest.mark.parametrize("semilla", range(24))
def test_secuencial_con_carreras_y_lazos(semilla):
    """Datos que cambian con el reloj, latches que se cierran con su dato cambiando y lazos
    por el latch transparente, frente al modelo de referencia de arriba.

    Afirmaciones: (1) mientras no ha habido ninguna carrera, el editor da **exactamente** el
    valor del modelo (definido); (2) siempre, un 0/1 del editor es uno de los valores
    posibles del modelo (nunca afirma un valor imposible); (3) una X del editor solo aparece
    tras alguna carrera; (4) si el lazo por el latch oscila en todas las posibilidades, el
    editor da ``INVALID_CYCLE``, y si no oscila en ninguna, no lo da."""
    from academic_core.domain.entities import DomainError
    rng = random.Random(f"libre{semilla}")
    for _ in range(4):
        d, datos, clk = _secuencial_libre(rng)
        red = B.leer_blif(diseno_a_blif(d))
        x = {**{e: 0 for e in datos}, clk: 0}
        estado = {k: {el.get("inicial", 0)} for k, el in d.elements.items()
                  if el["type"] in ("DFF", "TFF", "JKFF", "DLATCH")}
        historia, hubo = [], False
        nx = dict(x)
        # al arrancar, un latch transparente dentro de su propio lazo no tiene valor
        # conocido para el modelo de conjuntos: {0, 1} y carrera
        for k, el in d.elements.items():
            if el["type"] == "DLATCH" and k in _cono(d, next(s for s, t, p in d.wires
                                                             if t == k and p == 0)) and \
                    x[clk] == (1 if el.get("flanco", "asc") == "asc" else 0):
                estado[k], hubo = {0, 1}, True
        for paso in range(15):
            if paso:
                nx = dict(x)
                for e in datos:
                    if rng.random() < .4:
                        nx[e] = 1 - nx[e]
                if rng.random() < .5:
                    nx[clk] = 1 - nx[clk]
            historia.append(dict(nx))
            try:
                estado, c = _paso_modelo(d, red, clk, x, nx, estado, arranque=paso == 0)
            except _Oscila:
                if not hubo:            # con estado conocido, el lazo tiene que dar error
                    _CUENTA_CARRERAS["oscila"] += 1
                    with pytest.raises(DomainError, match="INVALID_CYCLE"):
                        d.evaluar_secuencial(historia)
                elif paso == 0:
                    # Al arrancar hay dos desenlaces declarados, sin depender del orden de la
                    # cola (test_lazo_que_oscila_al_arrancar_no_depende_del_orden):
                    # - si el valor inicial del latch recorre el lazo, oscila: INVALID_CYCLE;
                    # - si la U del arranque lo cubre (una puerta del lazo aún en U), el
                    #   latch queda desconocido.
                    # Nunca un 0/1 inventado.
                    _CUENTA_CARRERAS["oscila_al_arrancar"] += 1
                    try:
                        sim = d.evaluar_secuencial(historia)
                    except DomainError as e:
                        assert "INVALID_CYCLE" in str(e), e
                        _CUENTA_CARRERAS["arranque_error"] += 1
                    else:
                        latch = next(k for k, el in d.elements.items()
                                     if el["type"] == "DLATCH")
                        assert sim[latch] not in ("0", "1"), (diseno_a_blif(d), sim)
                        _CUENTA_CARRERAS["arranque_u"] += 1
                break
            hubo |= c
            x = nx
            try:
                sim = d.evaluar_secuencial(historia)
            except DomainError:
                assert hubo, (diseno_a_blif(d), historia)   # solo tras una carrera
                _CUENTA_CARRERAS["error_tras_carrera"] += 1
                break
            posibles = _posibles(red, x, estado)
            for o in red.salidas:
                if not hubo:
                    _CUENTA_CARRERAS["exactos"] += 1
                    assert sim[o] in ("0", "1") and {int(sim[o])} == posibles[o], (
                        diseno_a_blif(d), historia, o, sim[o])
                elif sim[o] in ("0", "1"):
                    _CUENTA_CARRERAS["sanos"] += 1
                    assert int(sim[o]) in posibles[o], (diseno_a_blif(d), historia, o)
                else:
                    _CUENTA_CARRERAS["x"] += 1
    _SEMILLAS_CARRERAS.add(semilla)


def test_carreras_y_lazos_cubren_los_casos():
    """Que la prueba anterior no pase por vacío: tiene que haber pasado por todos los casos
    (se ejecuta después). Con ``pytest -n`` este proceso puede haber visto solo algunas
    semillas: se ejecutan aquí las que falten, para contar siempre las 24."""
    for s in sorted(set(range(24)) - _SEMILLAS_CARRERAS):
        test_secuencial_con_carreras_y_lazos(s)
    c = _CUENTA_CARRERAS
    assert c["exactos"] > 500 and c["sanos"] > 100 and c["x"] > 20 and c["oscila"] >= 3, c
    assert c["oscila_al_arrancar"] >= 1, c



@pytest.mark.parametrize("tipo", ["fd", "fr"])
@pytest.mark.parametrize("minimizar", [False, True])
def test_pla_sin_cubos_lleva_un_cubo_neutro(tipo, minimizar):
    """Regresión, encontrada con Espresso 2.3 real, que rechaza un PLA sin cubos («Unable to
    find PLA»): la función 0 (en fd) y la toda indiferente (en fr) salen con un cubo
    «-…- ~…~» que no aporta nada, y se releen igual."""
    for unos, dcs in (((0, 0), (0, 0)), ((0, 0), (15, 15))):
        t = TruthTable(("A", "B"), ("F", "G"), unos, dcs)
        texto = P.escribir_pla(t, tipo=tipo, minimizar=minimizar)
        cubos = [ln for ln in texto.splitlines() if ln and ln[0] in "01-"]
        assert cubos, texto
        assert P.leer_pla(texto).tabla == t


_PINES = {"DFF": 1, "TFF": 1, "JKFF": 2, "DLATCH": 1}


@pytest.mark.parametrize("tipo", ["DFF", "TFF", "JKFF", "DLATCH"])
@pytest.mark.parametrize("por_puerta", [False, True])
def test_biestable_aislado_exhaustivo(tipo, por_puerta):
    """Enumeración **exhaustiva** en un alcance finito: un biestable aislado de cada tipo,
    los dos flancos, Q inicial 0 y 1, y **todas** las transiciones de un paso (datos y
    reloj de antes y de ahora, 2^(2·(pines+1)) combinaciones), con los datos cableados
    directamente a entradas o a través de una puerta (NOT NOT: dos ciclos delta más tarde).
    Esperado según la regla escrita aquí, no según el motor:

    - flanco activo: Q⁺ = f(Q, datos), donde un dato directo que cambia a la vez vale «antes» o
      «ahora» (X si dan distinto) y uno por puertas vale «antes»;
    - latch: transparente ahora → D de ahora; se cierra y su D cambia en el instante → X;
      si no, conserva Q (que, si estaba transparente, es el D de antes).

    Total: 4 tipos × 2 cableados × 2 flancos × 2 iniciales × todas las transiciones."""
    from academic_core.application.digital_design import DigitalDesign
    n = _PINES[tipo]
    casos = 0
    for flanco in ("asc", "desc"):
        for q0 in (0, 1):
            d = DigitalDesign("aislado")
            datos = [d.add_input() for _ in range(n)]
            clk = d.add_input()
            f = d.add_gate(tipo)
            d.set_flipflop(f, flanco=flanco, inicial=q0)
            for p, e in enumerate(datos):
                src = e
                if por_puerta:
                    for _ in range(2):
                        g = d.add_gate("NOT")
                        d.connect(src, g, 0)
                        src = g
                d.connect(src, f, p)
            d.connect(clk, f, n)
            d.connect(f, d.add_output(), 0)
            activo = 1 if flanco == "asc" else 0
            for bits in itertools.product((0, 1), repeat=2 * (n + 1)):
                x0 = dict(zip([*datos, clk], bits[:n + 1]))
                x1 = dict(zip([*datos, clk], bits[n + 1:]))
                # Q tras el arranque (t = 0)
                if tipo == "DLATCH" and x0[clk] == activo:
                    q = x0[datos[0]]
                else:
                    q = q0
                if tipo == "DLATCH":
                    if x1[clk] == activo:
                        esperado = {x1[datos[0]]}
                    elif x0[clk] == activo and x0[datos[0]] != x1[datos[0]]:
                        esperado = {0, 1}
                    else:
                        esperado = {q}
                elif (x0[clk], x1[clk]) == ((0, 1) if flanco == "asc" else (1, 0)):
                    ops = [sorted({x0[e], x1[e]}) if not por_puerta else [x0[e]]
                           for e in datos]
                    esperado = {_SIG[tipo](q, ps) for ps in itertools.product(*ops)}
                else:
                    esperado = {q}
                sim = d.evaluar_secuencial([x0, x1])[f]
                casos += 1
                if len(esperado) == 1:
                    assert sim == str(esperado.pop()), (tipo, flanco, q0, x0, x1, sim)
                else:
                    assert sim == "X", (tipo, flanco, q0, x0, x1, sim)
    assert casos == 2 * 2 * (1 << (2 * (n + 1)))


_TIPOS_FF = ("DFF", "TFF", "JKFF", "DLATCH")


def _dos_biestables():
    for t1, t2 in itertools.product(_TIPOS_FF, repeat=2):
        for f1, f2 in itertools.product(("asc", "desc"), repeat=2):
            for s1 in itertools.product(("a", "na", "otro"), repeat=_PINES[t1]):
                for s2 in itertools.product(("a", "na", "otro"), repeat=_PINES[t2]):
                    yield (t1, f1, s1), (t2, f2, s2)


def _construir_dos(spec, ini):
    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign("dos")
    a, clk = d.add_input(), d.add_input()
    na = d.add_gate("NOT")
    d.connect(a, na, 0)
    ids = []
    for (t, f, _s), q in zip(spec, ini):
        e = d.add_gate(t)
        d.set_flipflop(e, flanco=f, inicial=q)
        ids.append(e)
    for k, (t, _f, src) in enumerate(spec):
        for p, s in enumerate(src):
            d.connect({"a": a, "na": na, "otro": ids[1 - k]}[s], ids[k], p)
        d.connect(clk, ids[k], _PINES[t])
    for e in ids:
        d.connect(e, d.add_output(), 0)
    return d, a, clk


@pytest.mark.parametrize("primero", [0, 1])
def test_modelo_cadena_de_latches_que_se_cierran_a_la_vez(primero):
    """Regresión del modelo de referencia. L1 = latch(a) y L2 = latch(L1), transparentes con
    reloj 1. Con (a, reloj) de (0, 1) a (1, 0), L1 se cierra en carrera con su dato, y L2 se
    cierra a la vez con el dato tomado de L1: con desfase, L1 puede pasar a 1 y llegar a L2
    antes de que se cierre. L2 tiene que valer {0, 1} y contar como carrera. Antes solo
    pasaba si L1 se recorría primero; ``primero`` cambia el orden de creación."""
    spec = [("DLATCH", "asc", ("a",)), ("DLATCH", "asc", ("otro",))]
    if primero:
        spec = spec[::-1]
    d, a, clk = _construir_dos(tuple(spec), (0, 0))
    red = B.leer_blif(diseno_a_blif(d))
    ids = [k for k, el in d.elements.items() if el["type"] == "DLATCH"]
    l2 = ids[1 - primero]
    estado = {k: {0} for k in ids}
    x0, x1 = {a: 0, clk: 1}, {a: 1, clk: 0}
    estado, _ = _paso_modelo(d, red, clk, x0, x0, estado, arranque=True)
    estado, carrera = _paso_modelo(d, red, clk, x0, x1, estado)
    assert carrera and estado[l2] == {0, 1}, estado


@pytest.mark.parametrize("t1", _TIPOS_FF)
def test_dos_biestables_exhaustivo(t1):
    """Enumeración **exhaustiva** en un alcance finito: todos los circuitos de dos biestables
    (DFF, TFF, JKFF o DLATCH cada uno, los dos flancos) con reloj común, cada pin de dato
    cableado a la entrada ``a``, a NOT(``a``) o al otro biestable (1296 circuitos), sus 4
    estados iniciales y **todas** las historias de dos pasos de (``a``, reloj) (64), frente al
    modelo de referencia: exacto sin carrera, un 0/1 del editor siempre posible, X solo tras
    una carrera. Los lazos (latch transparente que se alimenta del otro) se cuentan aparte
    (con oscilación el modelo para; ver ``test_secuencial_con_carreras_y_lazos``)."""
    from academic_core.domain.entities import DomainError
    cuenta = dict.fromkeys(("circuitos", "exactos", "sanos", "x", "x_un_valor", "lazo",
                            "lazo_error", "error_tras_carrera"), 0)
    for spec in _dos_biestables():
        if spec[0][0] != t1:
            continue
        cuenta["circuitos"] += 1
        for ini in itertools.product((0, 1), repeat=2):
            d, a, clk = _construir_dos(spec, ini)
            red = B.leer_blif(diseno_a_blif(d))
            for bits in itertools.product((0, 1), repeat=6):
                xs = [{a: bits[2 * i], clk: bits[2 * i + 1]} for i in range(3)]
                estado = {k: {el["inicial"]} for k, el in d.elements.items()
                          if el["type"] in _PINES}
                hubo = False
                try:
                    estado, c = _paso_modelo(d, red, clk, xs[0], xs[0], estado,
                                             arranque=True)
                    hubo |= c
                    for i in (1, 2):
                        estado, c = _paso_modelo(d, red, clk, xs[i - 1], xs[i], estado)
                        hubo |= c
                except _Oscila:
                    cuenta["lazo"] += 1
                    if not hubo:            # oscila en todas las posibilidades, estado conocido
                        cuenta["lazo_error"] += 1
                        with pytest.raises(DomainError, match="INVALID_CYCLE"):
                            d.evaluar_secuencial(xs)
                    continue
                try:
                    sim = d.evaluar_secuencial(xs)
                except DomainError:
                    # con un lazo en carrera el editor puede no asentarse: error (falla
                    # cerrado), nunca un valor; sin carrera no se admite
                    assert hubo, (spec, ini, xs)
                    cuenta["error_tras_carrera"] += 1
                    continue
                pos = _posibles(red, xs[2], estado)
                for o in red.salidas:
                    if not hubo:
                        cuenta["exactos"] += 1
                        assert sim[o] in ("0", "1") and {int(sim[o])} == pos[o], (
                            spec, ini, xs, o, sim[o], pos[o])
                    elif sim[o] in ("0", "1"):
                        cuenta["sanos"] += 1
                        assert int(sim[o]) in pos[o], (spec, ini, xs, o, sim[o], pos[o])
                    else:
                        cuenta["x"] += 1
                        # X pesimista: el modelo de conjuntos (sobreaproximación) admite un
                        # solo valor. Solo se mide; no es un error de solidez
                        cuenta["x_un_valor"] += len(pos[o]) == 1
    print(t1, cuenta)
    assert cuenta["circuitos"] == {"JKFF": 648}.get(t1, 216)     # 3·216 + 648 = 1296
    assert cuenta["exactos"] > 1000 and cuenta["sanos"] > 100 and cuenta["x"] > 100
