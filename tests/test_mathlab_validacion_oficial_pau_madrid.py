# SPDX-License-Identifier: MIT
"""PAU de Matemáticas II, universidades públicas de Madrid, curso 2025-2026: tres exámenes modelo con sus soluciones publicadas.

Cada apartado se escribe como en el enunciado y pasa por lo mismo que usa la pantalla: «Detectar» y la calculadora. Se compara con la
respuesta del documento «MATEMÁTICAS II–SOLUCIONES (Documento de trabajo orientativo)» que acompaña a cada examen.

- ``resuelto``: el enunciado tal cual, y el motor da lo que se pide.
- ``parcial``: la prueba hace algún paso (traducir el problema a ecuaciones, 1 − p, qué se integra…). No cuenta como resuelto.
- ``no``: el motor no lo resuelve; se dice qué falta.

Tolerancias: texto exacto cuando la respuesta es exacta; media unidad de la última cifra impresa si es decimal, salvo la 4.2 b) de la UCM,
donde el propio documento da por buenas 0,0019 y 0,002 y se admite 1e-4.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import pytest

from academic_core.application import math_detect, math_solver

UAH = "UAH, modelo orientativo PAU 2026"
UAM = "UAM, matematicas-ii-rep1"
UCM = "UCM, matemáticas-ii-25"

A_UAH, B_UAH = "A = [2a,-2; a,1]", "B = [1,2; -1,2]"
UAM_3 = "A = [1,0,1; 0,1,0; 0,2,1], B = [2,-1; 1,0; -1,-2]"
SISTEMA = "x+2y-z=2, 2x+λy+z=7, x+2y+λz=2"
RS = "la recta que pasa por A(1,2,-5) y B(2,4,-11) y la recta x-2y+3z=3, x-y=0"
SUCESOS = "P(no A)=0.6, P(A∪B)=0.75 y P(B|A)=0.375"
DRON = "Sean los puntos A(1, 0, 2) y C(0, −3, 1) y el plano π: x + y + 2z + 1 = 0. Sea α el plano paralelo a π que pasa por A."
CUBO = "Se consideran el punto P (1, 2, 1) y el plano de ecuación 2x − 2y + z = 1. Se traza un cubo con una cara en el plano y un vértice en el punto P."
TRIANGULO = "Sean las rectas r1 ≡ (x, y, z) = (1 + t, 1, 0) y r2 ≡ (x, y, z) = (1 + s, s, 0), t, s ∈ R. Halle una recta r3 tal que las intersecciones de r1, r2 y r3 formen un triángulo rectángulo, cuya hipotenusa esté contenida en r2 y tenga longitud √2."
ACEITUNAS = "Una envasadora de aceitunas comercializa bolsas con 12 aceitunas. La cosecha de este año ha sido atacada por el hongo Sphaeropsis dalmatica y una de cada veinte aceitunas presenta la enfermedad escudete."
INSTITUTO = "El 85 % de los alumnos de un instituto viven en la misma localidad en la que se sitúa el centro educativo y el resto en pueblos de alrededor. El 75 % de los alumnos que acuden al instituto desde fuera de la localidad llegan puntuales a clase por la mañana y el 5 % de los alumnos que viven en la misma localidad que el centro llegan tarde a primera hora."
NFL = "La NFL es la principal liga profesional de fútbol americano de los Estados Unidos. En un partido de la NFL se pueden anotar puntos de diversas formas, siendo las más comunes las siguientes: touchdown, field goal y extra point al que solo se puede optar después de anotar un touchdown. Según la normativa de la liga, un touchdown vale 6 puntos, un field goal 3 puntos y un extra point 1 punto. De uno de los dos equipos de un partido finalizado de la NFL se sabe que solo ha conseguido puntos mediante touchdown, field goal y extra point. Además se sabe que: Ha anotado 63 puntos. El doble de field goals anotados coincidió con el número de touchdowns conseguidos. La suma del número de touchdowns y field goals anotados fue cuatro veces el número de extra points conseguidos."
UENO = "En los barrios de Tokio se considera el reciclaje y la clasificación de la basura una obligación ciudadana. Si no se clasifican los residuos de forma correcta para que sean retirados por la empresa de recogida de basuras, estos no son recogidos y el barrio puede ser penalizado por el ayuntamiento. En el barrio de Ueno, el 82.5 % de los hogares realizan esta tarea de forma adecuada."
BOLZANO = "Sea la función: f(x) = (-8+cos(x))/2 si 0≤x<π/2, a·sen(x)+4 si π/2≤x<π, 2·sen(2x)+b si π≤x≤2π. Halle los valores de a y b para que se verifiquen las hipótesis del Teorema de Bolzano en [0, 2π]."
PARALELA = "Sea la función f(x) = x²+bx. ¿Es cierto que para cualquier valor de b existe una recta tangente a la gráfica de la función f(x) que sea paralela a la recta y = x − 1? Justifique la respuesta."

#: (examen, apartado, estado, [(lo que se escribe, etiqueta de la fila, respuesta oficial)], lo que falta)
CASOS: tuple[tuple[str, str, str, tuple, str], ...] = (
    (UAH, "1a", "resuelto", (("distancia del punto (1,0,2) al plano x+y+2z+1=0", "Distancia", "√6"), ("plano paralelo a x+y+2z+1=0 que pasa por (1,0,2)", "Plano", "x + y + 2·z - 5 = 0")), ""),
    (UAH, "1b1", "parcial", ((f"{DRON} Halle una ecuación de la recta que pasa por A y el punto de α más cercano a C", "RECTA", ((1, 0, 2), (0, -2, 1))),), "que el plano de vuelo es el paralelo a π por A lo pone la prueba"),
    (UAH, "1b2", "parcial", ((f"{DRON} Sea P la proyección de A sobre π y sea M el punto medio de A y P. Calcule el ángulo formado por el plano π y la recta que pasa por C y M", "ÁNGULO", 28.71),), "que A′, a la mitad de la distancia, es el punto medio de A y su proyección lo pone la prueba"),
    (UAH, "2a", "resuelto", (("paridad de (x²+1)/(|x|+1)", "Simetría", "par: f(−x) = f(x), simétrica respecto del eje Y"),
                            ("extremos relativos de (x²+1)/(|x|+1)", "Extremos relativos", "mínimo relativo en (1 - √2, 2·√2 - 2); mínimo relativo en (-1 + √2, 2·√2 - 2); máximo relativo en (0, 1)")), ""),
    (UAH, "2b", "resuelto", (("integral de (x²+1)/(|x|+1) entre -1 y 0", "", "2·ln(2) - 1/2"),), ""),
    (UAH, "3a", "resuelto", ((f"{ACEITUNAS} Calcular la probabilidad de que una bolsa no tenga aceitunas con la enfermedad.", "≈", 0.5404),), ""),
    (UAH, "3b", "resuelto", ((f"{ACEITUNAS} Los controles sanitarios han fallado y se han distribuido 100 bolsas de aceitunas de esta cosecha. Calcular, aproximando por una distribución normal adecuada, la probabilidad de que al menos el 60% de las bolsas distribuidas tenga alguna aceituna con escudete.", "≈", 0.0033),), ""),
    (UAH, "4.1a", "resuelto", ((f"{A_UAH}: calcula los valores de a tales que la matriz AA^t sea una matriz diagonal", "", "a = -1 o a = 1"),), ""),
    (UAH, "4.1b", "resuelto", ((f"{A_UAH}, {B_UAH}: calcula los valores de a tales que (A-B)(A+B) = A²-B²", "", "a = 1"),), ""),
    (UAH, "4.2a", "resuelto", ((f"discute el sistema {SISTEMA} en función del parámetro real λ", "Si λ ≠ -1 y λ ≠ 4", "compatible determinado"), (f"discute el sistema {SISTEMA} en función del parámetro real λ", "Si λ = -1", "compatible indeterminado"),
                              (f"discute el sistema {SISTEMA} en función del parámetro real λ", "Si λ = 4", "incompatible")), ""),
    (UAH, "4.2b", "resuelto", ((f"resuelve el sistema {SISTEMA.replace('λy', '-1y').replace('+λz', '-1z').replace('+-', '-')}", "RECTA", ((16 / 5, -3 / 5, 0), (1, -3, -5))),), ""),
    (UAH, "5.1a", "resuelto", ((BOLZANO, "Continua con", "a = -8, b = 4"), (BOLZANO, "f(0)", "-7/2, negativo"), (BOLZANO, "f(2·π)", "4, positivo"), (BOLZANO, "EMPIEZA Teorema de Bolzano", "se cumplen las hipótesis")), ""),
    (UAH, "5.1b", "resuelto", ((f"{BOLZANO} Justifique razonadamente que la función f(x) tiene una única raíz en el intervalo (0, 2π) y calcule dicha raíz.", "Dónde vale 0", "x = 5·π/6"),
                               (f"{BOLZANO} Justifique razonadamente que la función f(x) tiene una única raíz en el intervalo (0, 2π) y calcule dicha raíz.", "Cuántas veces", "una sola")), ""),
    (UAH, "5.2a", "resuelto", (("f(x) = ln(x²+1)/x si x≠0, 0 si x=0, es continua", "Continua", "en todo su dominio"),), ""),
    (UAH, "5.2b", "resuelto", (("f(x) = ln(x²+1)/x si x≠0, 0 si x=0. Determinar si f(x) es derivable en el punto x = 0 y, si existe, calcular la ecuación de la recta tangente a la gráfica de f(x) para x = 0", "Derivable", "en todo su dominio"),
                               ("f(x) = ln(x²+1)/x si x≠0, 0 si x=0. Determinar si f(x) es derivable en el punto x = 0 y, si existe, calcular la ecuación de la recta tangente a la gráfica de f(x) para x = 0", "Recta tangente en x = 0", "y = x")), ""),
    (UAM, "1a", "resuelto", ((f"{INSTITUTO} Calcule el porcentaje de alumnos del instituto que llegan tarde a primera hora.", "≈", 0.08),), ""),
    (UAM, "1b", "resuelto", ((f"{INSTITUTO} Se elige un alumno del centro al azar. Halle la probabilidad de que sea de un pueblo de alrededor si se sabe que ha llegado puntual a clase por la mañana.", "≈", 0.1223),), ""),
    (UAM, "2", "parcial", (("área entre la curva y=2-∛x y la recta y=2 entre x=0 y x=8", "Área", "12"), ("máximo de x(2-∛x)", "Extremos relativos", "máximo relativo en (27/8, 27/16)")), "plantear qué se integra y qué se hace máximo lo pone la prueba; el área roja, 37/16, es una resta que no se hace"),
    (UAM, "3a", "resuelto", ((f"{UAM_3}. Resuelve la ecuación matricial AX + X = B", "X", "[3/2, 0; 1/2, 0; -1, -1]"),), ""),
    (UAM, "3b1", "resuelto", (("C = [1,0,0; -1,1,0; 0,-1,1]. Calcula el determinante de la matriz (2C)^100", "POTENCIA", 2 ** 300),), ""),
    (UAM, "3b2", "resuelto", ((f"{UAM_3}. ¿Es A invertible?", "SÍ O NO", "Sí"), (f"{UAM_3}. ¿Es AB invertible?", "SÍ O NO", "No")), ""),
    (UAM, "4.1a", "resuelto", (("posición relativa de las rectas (x,y,z)=(1+t,1,0) y (x,y,z)=(1+s,s,0)", "Posición", "se cortan"), ("posición relativa de las rectas (x,y,z)=(1+t,1,0) y (x,y,z)=(1+s,s,0)", "Punto de corte", "(2, 1, 0)")), ""),
    (UAM, "4.1b", "resuelto", tuple((TRIANGULO, etiqueta, oficial) for etiqueta, oficial in (("Solución 1", "x = 1, y = t, z = 0"), ("Solución 2", "x = 3, y = 2 + t, z = 0"))), ""),
    (UAM, "4.2a", "resuelto", ((f"{CUBO} Determine la longitud del lado de dicho cubo y su volumen.", "Lado", "2/3"), (f"{CUBO} Determine la longitud del lado de dicho cubo y su volumen.", "Volumen", "8/27")), ""),
    (UAM, "4.2b", "resuelto", ((f"{CUBO} Halle otro vértice del cubo.", "Otro vértice", "(13/9, 14/9, 11/9)"),), ""),
    (UAM, "5.1", "resuelto", (("estudia x/ln(x)", "Dominio", "(0, 1) ∪ (1, +∞)"), ("estudia x/ln(x)", "Decrece en", "(0, 1) ∪ (1, e)"), ("estudia x/ln(x)", "Crece en", "(e, +∞)"), ("estudia x/ln(x)", "Extremos relativos", "mínimo relativo en (e, e)")), ""),
    (UAM, "5.2", "resuelto", (("halla el valor real a tal que la integral de 0 a π/3 de (x-a)·sen(3x) dx = 2π/9", "", "a = -1/6·π"),), ""),
    (UCM, "1", "resuelto", tuple((f"{NFL} Halle el número de touchdowns, field goals y extra points anotados por el equipo.", que, oficial) for que, oficial in (("Touchdowns", "8"), ("Field goals", "4"), ("Extra points", "3"))), ""),
    (UCM, "2a", "resuelto", (("extremos relativos de |x²-6x+5|", "Extremos relativos", "máximo relativo en (3, 4); mínimo relativo en (1, 0); mínimo relativo en (5, 0)"),), ""),
    (UCM, "2b", "resuelto", (("área del recinto delimitado por la gráfica de la función |x²-6x+5|, el eje de abscisas y las rectas x = 3 y x = 6", "Área", "23/3"),), ""),
    (UCM, "3a", "resuelto", ((f"posición relativa de {RS}", "Posición", "se cortan"),), ""),
    (UCM, "3b1", "resuelto", (("Sea r la recta que pasa por A(1, 2, −5) y B(2, 4, −11), sea s la recta dada por la intersección de los planos x − 2y + 3z = 3, x − y = 0, y sea t la recta paralela a s que pasa por C(1, 0, 0). Halle la distancia entre s y t", "Distancia", "√646/19"),), ""),
    (UCM, "3b2", "resuelto", ((f"coseno del ángulo entre {RS}", "Coseno del ángulo", "3·√779/779"),), ""),
    (UCM, "4.1a", "resuelto", ((f"{SUCESOS}. Calcular P(B)", "P(B)", "1/2"),), ""),
    (UCM, "4.1b", "resuelto", ((f"{SUCESOS}. Calcular P(no A|B)", "P(no A|B)", "7/10"),), ""),
    (UCM, "4.2a", "resuelto", ((f"{UENO} Se analizan los residuos de diez hogares de este barrio. Calcule la probabilidad de que a lo sumo uno de ellos no clasifique correctamente sus residuos.", "≈", 0.4559),), ""),
    (UCM, "4.2b", "resuelto", ((f"{UENO} El ayuntamiento selecciona una muestra aleatoria de 200 hogares en este barrio y si el porcentaje de familias que comete errores en la clasificación de sus residuos es superior o igual al 10 %, el barrio es penalizado. Calcule, aproximando por una distribución normal adecuada, la probabilidad de que los vecinos de Ueno no sean sancionados.", "≈", (0.0019, 1e-4)),), ""),
    (UCM, "5.1a", "resuelto", (("valores de b para que la recta y = x-1 sea tangente a la gráfica de la función f(x) = x²+bx", "ETIQUETAS", {"b = -1", "b = 3"}),), ""),
    (UCM, "5.1b", "resuelto", ((PARALELA, "ETIQUETAS", {"x = (1 - b)/2", "¿Hay siempre, para cualquier valor de b?"}), (PARALELA, "¿Hay siempre, para cualquier valor de b?", "Sí")), ""),
    (UCM, "5.2a", "resuelto", (("límite de √(x²+3x)-x cuando x→+∞", "", "3/2"),), ""),
    (UCM, "5.2b", "resuelto", (("límite de (e^(3x)-1)/ln(1+2x) cuando x→0", "", "3/2"),), ""),
)
PIDE = [(ex, ap, *p) for ex, ap, _estado, ps, _falta in CASOS for p in ps]


@pytest.mark.parametrize("examen, apartado, texto, fila, oficial", PIDE, ids=[f"{p[0].split(',')[0]}-{p[1]}-{i}" for i, p in enumerate(PIDE)])
def test_la_respuesta_es_la_oficial(examen, apartado, texto, fila, oficial):
    g = math_detect.detect(texto)[0]
    r = math_solver.solve(g.op, g.entry)
    assert r.seal["id"] == "ok"
    filas = {f["label"]: f["text"] for f in r.rows} | dict(f["text"].split(" = ", 1) for f in r.rows if not f["label"] and f["text"][1:4] == " = ")
    if fila == "≈":
        valor, tolerancia = oficial if isinstance(oficial, tuple) else (oficial, 5e-5)
        assert float(r.approx.replace(",", ".")) == pytest.approx(valor, abs=tolerancia)
    elif fila == "ETIQUETAS":
        assert set(filas) == oficial
    elif fila.startswith("EMPIEZA "):                       # el oficial da la conclusión; el motor añade el porqué
        assert filas[fila.removeprefix("EMPIEZA ")].startswith(oficial)
    elif fila == "SÍ O NO":
        assert next(iter(filas)) == oficial or next(iter(filas.values())).startswith(oficial)
    elif fila == "POTENCIA":                                # 8^100 y 2^300 son el mismo número
        base, k = r.rows[0]["text"].split("^")
        assert int(base) ** int(k) == oficial
    elif fila == "ÁNGULO":                                  # el oficial, en grados con dos decimales
        assert float(re.search(r"≈ ([\d,]+)°", next(iter(filas.values())))[1].replace(",", ".")) == pytest.approx(oficial, abs=5e-3)
    elif fila == "RECTA" and "Paramétricas" in filas:       # la oficial y la nuestra, punto a punto
        punto, v = oficial
        sale = [c.split(" = ")[1].replace("·", "*") for c in filas["Paramétricas"].split(", ")]
        for t in (-2, 0, 1.5):
            assert [eval(c, {"__builtins__": {}}, {"t": t}) for c in sale] == pytest.approx([a + t * b for a, b in zip(punto, v, strict=True)])
    elif fila == "RECTA":                                   # la misma recta con otro parámetro
        punto, v = oficial
        for t in (-2, 0, 1.5):
            z = punto[2] + t * v[2]
            for nombre, i in (("x", 0), ("y", 1)):
                assert eval(filas[nombre].replace("·", "*"), {"__builtins__": {}}, {"z": z}) == pytest.approx(punto[i] + t * v[i])
    else:
        sale = filas[fila]
        if fila in ("Distancia", "Coseno del ángulo", "Área", "Lado", "Volumen"):
            sale = sale.split(" = ")[-1].split(" ≈ ")[0]
        assert sale == oficial or fila.startswith("Si ") and sale.startswith(oficial + " (")


def test_el_catalogo_dice_lo_mismo():
    n = Counter(c[2] for c in CASOS)
    assert len({(c[0], c[1]) for c in CASOS}) == len(CASOS)
    assert all(bool(c[4]) == (c[2] != "resuelto") for c in CASOS) and all(bool(c[3]) == (c[2] != "no") for c in CASOS)
    catalogo = (Path(__file__).resolve().parents[1] / "docs/labs/MATHLAB_VALIDACION_OFICIAL.md").read_text(encoding="utf-8")
    assert f"{len(CASOS)} apartados en alcance: {n['resuelto']} resueltos por el motor y coinciden, {n['parcial']} parciales, {n['no']} no resueltos, 0 discrepancias" in catalogo
    for examen in (UAH, UAM, UCM):
        k = Counter(c[2] for c in CASOS if c[0] == examen)
        assert f"| {examen} | {sum(k.values())} | {k['resuelto']} | {k['parcial']} | {k['no']} |" in catalogo
