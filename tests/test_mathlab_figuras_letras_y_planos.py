# SPDX-License-Identifier: MIT
"""Figuras con sus datos, letras en vectores y rectas, tres planos y rectángulos inscritos.

Los oráculos son otros: las medidas se rehacen con decimales desde otras dos medidas, los vectores con SymPy y los planos con sus rangos en SymPy.
"""

from __future__ import annotations

import itertools
import math
import random
import re

import pytest
import sympy as sp

from academic_core.application import math_solver
from academic_core.application.math_detect import detect
from academic_core.errors import AcademicCoreError


def _pide(texto):
    g = detect(texto)
    assert g, texto
    r = math_solver.solve(g[0].op, g[0].entry)
    assert r.seal["id"] == "ok"
    return {f["label"]: f["text"] for f in r.rows}


def _numero(t):
    t = t.split(" ≈ ")[0].replace("·", "*").replace("π", "pi")
    return float(sp.N(sp.sympify(re.sub(r"√\((.+?)\)|√(\d+)", lambda m: f"sqrt({m[1] or m[2]})", t))))


# nombre → (medidas con decimales a partir de las básicas)
_CUERPOS = {
    "rectángulo": lambda b, h: {"base": b, "altura": h, "perímetro": 2 * (b + h), "área": b * h, "diagonal": math.hypot(b, h)},
    "triángulo isósceles": lambda b, a: {"base": b, "lado igual": a, "perímetro": b + 2 * a, "altura": math.sqrt(a * a - b * b / 4), "área": b * math.sqrt(a * a - b * b / 4) / 2},
    "cilindro": lambda r, h: {"radio": r, "altura": h, "área lateral": 2 * math.pi * r * h, "área": 2 * math.pi * r * (r + h), "volumen": math.pi * r * r * h},
    "cono": lambda r, h: {"radio": r, "altura": h, "generatriz": math.hypot(r, h), "área lateral": math.pi * r * math.hypot(r, h), "volumen": math.pi * r * r * h / 3},
    "rombo": lambda d, e: {"diagonal": d, "otra diagonal": e, "lado": math.hypot(d, e) / 2, "perímetro": 2 * math.hypot(d, e), "área": d * e / 2},
}


@pytest.mark.parametrize("nombre", _CUERPOS)
def test_cualquier_dato_con_una_medida_basica_da_las_demas(nombre):
    basica = next(iter(_CUERPOS[nombre](6, 8)))
    todas = _CUERPOS[nombre](6, 8)
    for otra in list(todas)[1:]:
        dato = todas[otra]
        escrito = f"{round(dato / math.pi)}*pi" if abs(dato / math.pi - round(dato / math.pi)) < 1e-9 else str(round(dato)) if abs(dato - round(dato)) < 1e-9 else f"sqrt({round(dato * dato)})"
        r = math_solver.solve("geometria", {"calculo": "figura", "figura": nombre, "datos": {basica: 6, otra: escrito}})
        filas = {f["label"].lower(): f["text"] for f in r.rows}
        assert len(filas) >= len(todas) - 2
        for k, v in todas.items():
            if k not in (basica, otra):
                assert _numero(filas[k]) == pytest.approx(v), (nombre, otra, k)


@pytest.mark.parametrize(("texto", "etiqueta", "vale"), [
    ("Un rectángulo tiene perímetro 20 y base 4, halla el área", "Área", 24),
    ("El perímetro de un rectángulo es 20 cm y su base mide 4 cm. ¿Cuánto mide su diagonal?", "Diagonal", math.sqrt(52)),
    ("el área de un círculo es 25π, halla su longitud", "Longitud", 10 * math.pi),
    ("una circunferencia mide 10π. calcula su radio", "Radio", 5),
    ("Un cono tiene 5 cm de radio y 13 cm de generatriz. Calcula su volumen", "Volumen", 100 * math.pi),
    ("¿Cuál es el área de un triángulo rectángulo de catetos 3 y 4?", "Área", 6),
    ("Las diagonales de un rombo miden 6 y 8. Halla su perímetro", "Perímetro", 20),
    ("pirámide de base cuadrada de lado 6 y altura 4, calcula su volumen", "Volumen", 48),
    ("un cubo tiene un volumen de 27, halla su diagonal", "Diagonal", math.sqrt(27)),
])
def test_figuras_contadas(texto, etiqueta, vale):
    filas = _pide(texto)
    assert next(iter(filas)) == etiqueta and _numero(filas[etiqueta]) == pytest.approx(vale)


@pytest.mark.parametrize("texto", [
    "un rectángulo tiene base 4, halla el área",                            # falta un dato
    "un rectángulo de base 4 cm y altura 3 m, halla su área",               # dos unidades
    "un rectángulo tiene base 4, altura 3 y perímetro 20, halla el área",   # sobra uno
    "un rectángulo azul tiene base 4 y altura 3, halla el área",            # algo que no se conoce
    "rectángulo de área máxima inscrito bajo la curva y=12-x²-x con la base en el eje x",      # no es simétrica
])
def test_si_algo_no_cuadra_no_se_propone_una_figura(texto):
    assert not [g for g in detect(texto) if isinstance(g.entry, dict) and g.entry.get("calculo") in ("figura", "optimiza")]


@pytest.mark.parametrize("datos", [{"perímetro": 4, "área": 12}, {"diagonal": 3, "base": 4}])
def test_figuras_imposibles(datos):
    with pytest.raises(AcademicCoreError, match="no hay ningún rectángulo"):
        math_solver.solve("geometria", {"calculo": "figura", "figura": "rectángulo", "datos": datos})


def test_si_salen_dos_figuras_no_se_elige_una():
    with pytest.raises(AcademicCoreError, match="hay más de un"):
        math_solver.solve("geometria", {"calculo": "figura", "figura": "triángulo isósceles", "datos": {"perímetro": 16, "área": 12}})


k = sp.Symbol("k", real=True)


def _valores(t):
    return {sp.nsimplify(sp.sympify(re.sub(r"√(\d+)", r"sqrt(\1)", p.split(" = ")[1].replace("·", "*")))) for p in t.split(" o ")} if " = " in t else set()


@pytest.mark.parametrize("semilla", range(20))
def test_la_letra_de_los_vectores_contra_sympy(semilla):
    azar = random.Random(semilla)
    n = azar.choice([2, 3])
    u, v = ([sp.Integer(azar.randint(-4, 4)) for _ in range(n)] for _ in range(2))
    u[azar.randrange(n)] = azar.choice([k, 2 * k, k + 1])
    v[azar.randrange(n)] = azar.choice([k, sp.Integer(azar.randint(1, 5))])
    if not any(u) or not any(v):
        pytest.skip("un vector nulo")
    escribe = [[str(c) for c in w] for w in (u, v)]
    for que in ("perpendiculares", "dependientes"):
        r = math_solver.solve("vectores", {"calculo": "letra", "que": que, "vectores": escribe, "letra": "k"})
        dice = r.rows[0]["text"]
        ceros = [sp.expand(sum(a * b for a, b in zip(u, v, strict=True)))] if que == "perpendiculares" else [sp.expand(sp.Matrix([u, v]).extract([0, 1], list(c)).det()) for c in itertools.combinations(range(n), 2)]
        if not any(ceros):
            assert dice.startswith("cualquier valor")
            continue
        esperados = set.intersection(*[set(sp.solve(c, k)) for c in ceros if c])
        if que == "perpendiculares":
            esperados = {s for s in esperados if all(any(sp.sympify(c).subs(k, s) for c in w) for w in (u, v))}
        assert _valores(dice) == esperados, (u, v, que, dice)


@pytest.mark.parametrize(("texto", "etiqueta", "dice"), [
    ("halla los valores de k para que las rectas y=kx+1 e y=2x-3 sean perpendiculares", "Perpendiculares con", "k = -1/2"),
    ("¿Para qué valores de m son paralelas las rectas 2x+my=3 y mx+8y=6?", "Paralelas con", "m = -4 o m = 4"),
    ("halla m para que las rectas 2x+my=3 y mx+8y=6 se corten", "Se cortan con", "cualquier m que no sea -4 ni 4"),
    ("halla m para que las rectas 2x+my=3 y mx+8y=6 sean coincidentes", "Coincidentes con", "m = 4"),
    ("halla m para que los planos x+my+z=1 y 2x+4y+2z=3 sean paralelos", "Paralelos con", "m = 2"),
    ("halla a para que los vectores (1,2,3), (a,1,0) y (0,1,1) sean linealmente dependientes", "Dependientes con", "a = -1"),
    ("halla los valores de a para que el vector (a, 3) tenga módulo 5", "Módulo 5 con", "a = -4 o a = 4"),
    ("halla k para que u=(1,k) y v=(2,-3) sean ortogonales", "Perpendiculares con", "k = 2/3"),
])
def test_letras_en_rectas_y_vectores(texto, etiqueta, dice):
    assert _pide(texto)[etiqueta] == dice


@pytest.mark.parametrize("semilla", range(30))
def test_tres_planos_contra_los_rangos_de_sympy(semilla):
    azar = random.Random(semilla)
    a, b = ([azar.randint(-2, 2) for _ in range(3)] for _ in range(2))
    c = azar.choice([[azar.randint(-2, 2) for _ in range(3)], [x + y for x, y in zip(a, b, strict=True)], [2 * x for x in a]])
    if not all(map(any, (a, b, c))):
        pytest.skip("no es un plano")
    ds = [azar.randint(-1, 1) for _ in range(3)]
    r = math_solver.solve("geometria", {"calculo": "tres_planos"} | {f"plano{i or ''}": f"{n[0]}*x + {n[1]}*y + {n[2]}*z = {d}" for i, n, d in zip(("", 2, 3), (a, b, c), ds, strict=True)})
    filas = {f["label"]: f["text"] for f in r.rows}
    m = sp.Matrix([a, b, c])
    ra, rb = m.rank(), m.row_join(sp.Matrix(ds)).rank()
    assert filas["Rangos"] == f"{ra} y {rb}"
    parejas = [sp.Matrix([p, q]).rank() for p, q in itertools.combinations((a, b, c), 2)]
    if ra == 3:
        assert sp.sympify(filas["Punto común"]) == tuple(m.LUsolve(sp.Matrix(ds)))
    assert ("prisma" in filas["Posición"]) == (ra == 2 and rb == 3 and set(parejas) == {2})
    assert ("Recta común" in filas) == (ra == rb == 2)
    if "Recta común" in filas:
        t, x, y, z = sp.symbols("t x y z")
        punto = {s: sp.sympify(p.split(" = ")[1].replace("·", "*"), locals={"t": t}) for s, p in zip((x, y, z), filas["Recta común"].split(", "), strict=True)}
        assert all(sp.expand(n[0] * punto[x] + n[1] * punto[y] + n[2] * punto[z] - d) == 0 for n, d in zip((a, b, c), ds, strict=True))


@pytest.mark.parametrize(("texto", "area"), [
    ("Halla el rectángulo de mayor área con un vértice en el origen, dos lados sobre los ejes y el vértice opuesto en la recta x+2y=8", 8),
    ("área máxima de un rectángulo con un vértice en el origen y el opuesto en la curva y=2-∛x", 27 / 16),
    ("rectángulo de área máxima inscrito bajo la parábola y=12-x² con la base en el eje x", 32),
])
def test_rectangulos_inscritos(texto, area):
    assert _numero(_pide(texto)["Área máxima"]) == pytest.approx(area)


@pytest.mark.parametrize(("texto", "suma"), [("suma de los 20 primeros términos de 3, 7, 11", sum(3 + 4 * i for i in range(20))), ("suma de los 10 primeros términos de 2, 6, 18", sum(2 * 3**i for i in range(10)))])
def test_suma_de_una_lista(texto, suma):
    assert str(suma) in " ".join(_pide(texto).values())


def test_para_que_el_sistema_no_tenga_solucion():
    filas = _pide("halla el valor de m para que el sistema x+y=1, x+my=2 no tenga solución")
    assert filas["Si m = 1"].startswith("incompatible")


def test_distancia_del_origen_con_letras():
    assert _pide("distancia del origen a la recta a·x+b·y+c=0")["Distancia"] == "|c|/√(a² + b²)"


@pytest.mark.parametrize(("matriz", "filas"), [
    ("[1,2;k,4]", {"Si k = 2": "rango 1", "En los demás casos": "rango 2"}),
    ("[k,0;0,k-1]", {"Si k = 0": "rango 1", "Si k = 1": "rango 1", "En los demás casos": "rango 2"}),
    ("[1,k;k,-4]", {"Con cualquier valor": "rango 2"}),                     # k² + 4 no se anula
    ("[1,2,3;2,4,6;1,0,k]", {"Con cualquier valor": "rango 2"}),
])
def test_el_rango_con_una_letra_se_dice_por_casos(matriz, filas):
    assert _pide(f"rango de {matriz} según k") == filas
