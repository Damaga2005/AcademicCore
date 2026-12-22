# SPDX-License-Identifier: MIT
"""Mapa del cálculo: de qué datos y pasos sale cada resultado, para cualquier operación.

No es un dibujo del montaje físico. Hay dos clases de flecha y ninguna se deduce de fuera: la continua dice
«este nombre aparece en la fórmula de aquel» (pasos que ejecuta el motor); la de trazos, «al cambiar este
dato, este resultado cambia» (se comprueba volviendo a calcular).
"""

from __future__ import annotations

import ast

from academic_core.domain.circuits.physics import correccion_causas as causas
from academic_core.domain.circuits.physics import correccion_resultados as resultados
from academic_core.domain.circuits.physics import esquemas_dependencias as deps
from academic_core.domain.circuits.physics import simbolos_nombres as simbolos
from academic_core.domain.circuits.physics.corrector_procedimiento import _referencia
from academic_core.domain.circuits.physics.esquemas_lienzo import (
    ANCHO, AZUL, GRIS, NEGRO, VERDE, Esquema, Lienzo, numero)

#: cajas como mucho en una columna; el resto se cuenta, no se dibuja
MAX_FILAS = 30
#: fórmulas como mucho debajo del mapa
MAX_FORMULAS = 24
_ANCHO_CAJA, _PASO = 148, 34


def _nombres(expresion: str) -> set[str]:
    try:
        arbol = ast.parse(expresion, mode="eval")
    except SyntaxError:
        return set()
    return {n.id for n in ast.walk(arbol) if isinstance(n, ast.Name)}


def _legible(texto: str) -> str:
    return texto.replace("math.pi", "π").replace("math.", "").replace("^2", "²").replace("^3", "³")


#: funciones que se pueden leer en una fórmula; cualquier otra es programa, no matemáticas
_LEGIBLES = frozenset("abs fabs cos sin tan asin acos atan atan2 sqrt log log10 exp hypot max min round copysign "
                      "tanh sinh cosh erfc radians degrees float".split())


def presentable(expresion: str) -> bool:
    """¿Se puede escribir como fórmula? Sin bucles, índices, textos ni funciones internas."""
    try:
        arbol = ast.parse(expresion, mode="eval")
    except SyntaxError:
        return False
    for n in ast.walk(arbol):
        if isinstance(n, (ast.comprehension, ast.Subscript, ast.IfExp, ast.BoolOp, ast.Compare, ast.Lambda)):
            return False
        if isinstance(n, ast.Attribute) and not (isinstance(n.value, ast.Name) and n.value.id == "math"):
            return False  # campos de un objeto del programa (mat.nc, z.real)
        if isinstance(n, ast.Constant) and not isinstance(n.value, (int, float)):
            return False
        if isinstance(n, ast.Call) and ast.unparse(n.func).rsplit(".", 1)[-1] not in _LEGIBLES:
            return False
    return True


def _pedidas(resultado):
    sueltas = resultados.aplanar(resultado.valores, resultado.unidades)
    return (resultados.pedidas(sueltas, resultado.entrada)
            or resultados.extremos(resultado.valores, resultado.unidades) or sueltas)


def grafo(resultado):
    """(nodos, aristas, fórmulas).

    ``nodos``: nombre → (columna, rótulo, texto del valor); columnas 0 datos, 1 y 2 pasos, 3 resultados.
    ``aristas``: (origen, destino) → «formula» o «dato». ``formulas``: nombre → expresión del paso.
    """
    pasos = [p for p in _referencia(resultado.operacion, resultado.entrada) if not p["comprueba"]]
    valores = {p["nombre"].split("#")[0]: p for p in pasos}  # el último de cada nombre
    nodos: dict[str, tuple[int, str, str]] = {}
    numeros: dict[str, float] = {}
    aristas: dict[tuple[str, str], str] = {}
    formulas: dict[str, str] = {}
    for nombre, v in resultado.entrada.items():
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            nodos[nombre] = (0, simbolos.texto(nombre), numero(v))
            numeros[nombre] = float(v)

    def del_enunciado(usado: str, valor: float) -> str:
        """El motor suele renombrar un dato («T_H» → «TH»): es el mismo, no otra caja."""
        iguales = [n for n, v in numeros.items() if n in resultado.entrada and v == valor]
        parecidos = [n for n in iguales if simbolos.texto(n)[:1].lower() == simbolos.texto(usado)[:1].lower()]
        return parecidos[0] if parecidos else iguales[0] if len(iguales) == 1 else usado

    profundidad: dict[str, int] = {}
    for p in pasos:
        nombre = p["nombre"].split("#")[0]
        if nombre in resultado.entrada:
            continue
        hondo = 0
        for usado in sorted(_nombres(p["expresion"])):
            if usado == nombre or simbolos.es_constante(usado):
                continue
            if usado not in nodos:
                if usado not in p["antes"] or not isinstance(p["antes"][usado], (int, float)):
                    continue
                igual = del_enunciado(usado, float(p["antes"][usado]))
                if igual == usado:
                    nodos[usado] = (0, simbolos.texto(usado), numero(p["antes"][usado]))
                    numeros[usado] = float(p["antes"][usado])
                usado = igual
            aristas[(usado, nombre)] = "formula"
            hondo = max(hondo, profundidad[usado] if usado in profundidad else 0)
        profundidad[nombre] = hondo + 1
        nodos[nombre] = (min(profundidad[nombre], 2), simbolos.texto(nombre), numero(p["valor"]))
        numeros[nombre] = float(p["valor"])
        if any(destino == nombre for _, destino in aristas):
            formulas[nombre] = p["expresion"]

    # los resultados van a la última columna, unidos al paso que los calcula si lo hay
    tomados: set[str] = set()
    sin_paso: list[str] = []
    for clave, v, unidad in _pedidas(resultado):
        candidatos = [n for n, p in valores.items() if n not in tomados and n in nodos and nodos[n][0] != 0
                      and abs(p["valor"] - v) <= 1e-9 * max(abs(v), 1e-300)]
        origen = clave if clave in candidatos else candidatos[0] if candidatos else None
        texto = _legible(numero(v, "" if unidad == "1" else unidad))
        if origen is not None:
            tomados.add(origen)
            nodos[origen] = (3, simbolos.texto(origen), texto)
            if not any(destino == origen for _, destino in aristas):
                sin_paso.append(f"{origen}\x00{clave}")
        else:
            nodos[f"={clave}"] = (3, simbolos.texto(clave), texto)
            sin_paso.append(f"={clave}\x00{clave}")

    if sin_paso:  # lo que la traza no explica se le pregunta al motor
        cambian = deps.dependencias(resultado.operacion, resultado.entrada)
        for par in sin_paso:
            nodo, clave = par.split("\x00")
            for dato in sorted(cambian[clave] if clave in cambian else ()):
                if dato not in nodos:
                    v = resultado.entrada[dato]
                    nodos[dato] = (0, simbolos.texto(dato), numero(v) if isinstance(v, (int, float)) else "(varios)")
                if dato != nodo:
                    aristas[(dato, nodo)] = "dato"
    return nodos, aristas, formulas


def _ordenar(columnas: dict[int, list[str]], aristas) -> None:
    """Menos cruces: cada caja, cerca de la media de las que se conectan con ella (tres pasadas)."""
    for _ in range(3):
        for columna in (1, 2, 3, 0):
            altura = {n: i / max(len(c) - 1, 1) for c in columnas.values() for i, n in enumerate(c)}

            def media(n):
                otros = [altura[a if b == n else b] for a, b in aristas
                         if n in (a, b) and a in altura and b in altura]
                return sum(otros) / len(otros) if otros else altura[n]

            columnas[columna].sort(key=media)


#: a partir de tantas flechas, el mapa entero no se lee y se abre por un resultado
DENSO = 40


def destinos(g) -> list[tuple[str, str]]:
    """(nodo, rótulo) de cada resultado del grafo, para elegir cuál mirar."""
    return [(n, rotulo) for n, (col, rotulo, _) in g[0].items() if col == 3]


def foco_inicial(g) -> str | None:
    """El resultado por el que abrir un mapa denso: el primero que tenga de dónde venir."""
    if len(g[1]) <= DENSO:
        return None
    unidos = {b for _, b in g[1]}
    return next((n for n, _ in destinos(g) if n in unidos), None)


def mapa(resultado, foco: str | None = None, g=None) -> Esquema | None:
    """El mapa entero o, con ``foco``, solo ese resultado y lo que lo alimenta."""
    nodos, aristas, formulas = g or grafo(resultado)
    if not any(col == 3 for col, _, _ in nodos.values()):
        return None
    # los resultados, lo que los alimenta y los datos del enunciado
    utiles = {foco} if foco in nodos else {n for n, (col, _, _) in nodos.items() if col == 3}
    for _ in range(len(nodos)):
        utiles |= {a for a, b in aristas if b in utiles}
    if foco not in nodos:
        utiles |= {n for n, (col, _, _) in nodos.items() if col == 0 and n in resultado.entrada}
    columnas: dict[int, list[str]] = {0: [], 1: [], 2: [], 3: []}
    for nombre, (col, _, _) in nodos.items():
        if nombre in utiles:
            columnas[col].append(nombre)
    _ordenar(columnas, aristas)
    usadas = [c for c in range(4) if columnas[c]]
    filas = min(MAX_FILAS, max(len(columnas[c]) for c in usadas))
    propias = [(n, e) for n, e in formulas.items() if n in utiles]
    listadas = [(n, e) for n, e in propias if presentable(e)][:MAX_FORMULAS]
    omitidas = len(propias) - len(listadas)
    alto_mapa = max(150, 62 + _PASO * filas)
    alto = max(220, alto_mapa + (26 + 16 * (len(listadas) + bool(omitidas)) if propias else 0) + 30)
    lienzo = Lienzo(alto)
    hueco = (ANCHO - 16 - _ANCHO_CAJA) / max(len(usadas) - 1, 1)
    titulos = {0: "Datos", 1: "Pasos", 2: "Pasos siguientes", 3: "Resultados"}
    sitio: dict[str, tuple[float, float]] = {}
    for i, c in enumerate(usadas):
        x = 8 + i * hueco if len(usadas) > 1 else (ANCHO - _ANCHO_CAJA) / 2
        lienzo.fijo(x + _ANCHO_CAJA / 2, 44, titulos[c], GRIS, 12, "middle")
        for k, nombre in enumerate(columnas[c][:MAX_FILAS]):
            sitio[nombre] = (x, 54 + _PASO * k)
        if len(columnas[c]) > MAX_FILAS:
            lienzo.fijo(x + _ANCHO_CAJA / 2, 54 + _PASO * MAX_FILAS + 8, f"y {len(columnas[c]) - MAX_FILAS} más",
                        GRIS, 11, "middle")
    for (a, b), clase in sorted(aristas.items()):
        if a not in sitio or b not in sitio:
            continue
        (xa, ya), (xb, yb) = sitio[a], sitio[b]
        color, trazos = ("#9a9a9a", False) if clase == "formula" else ("#8fb0e0", True)
        if xb > xa:
            lienzo.flecha(xa + _ANCHO_CAJA, ya + 13, xb, yb + 13, color, grosor=1.0, trazos=trazos,
                          nombre=f"{a}>{b}")
        else:  # misma columna: por el borde izquierdo
            lienzo.curva([(xa, ya + 13), (xa - 6, (ya + yb) / 2 + 13), (xb, yb + 13)], color, 1.0, trazos,
                         nombre=f"{a}>{b}")
    colores = {0: AZUL, 1: GRIS, 2: GRIS, 3: VERDE}
    unidos = {b for _, b in aristas}
    for nombre, (x, y) in sitio.items():
        col, rotulo, valor = nodos[nombre]
        lienzo.rect(x, y, _ANCHO_CAJA, 27, "#ffffff", colores[col], 1.6, nombre=nombre,
                    trazos=col == 3 and nombre not in unidos)
        texto = f"{rotulo} = {valor}"
        tam = 12 if len(texto) <= 21 else max(8.0, 12 * 21 / len(texto))
        if len(texto) > 31:
            texto = texto[:30] + "…"
        lienzo.fijo(x + _ANCHO_CAJA / 2, y + 18, texto, NEGRO, tam, "middle")
    if listadas:
        lienzo.fijo(12, alto_mapa + 16, "Fórmulas", NEGRO, 13, negrita=True)
        for i, (nombre, expresion) in enumerate(listadas):
            linea = f"{nodos[nombre][1]} = {_legible(causas.formula_legible(expresion))}"
            lienzo.fijo(12, alto_mapa + 34 + 16 * i, linea if len(linea) <= 105 else linea[:104] + "…", NEGRO, 11)
    if omitidas:
        if not listadas:
            lienzo.fijo(12, alto_mapa + 16, "Fórmulas", NEGRO, 13, negrita=True)
        lienzo.fijo(12, alto_mapa + 34 + 16 * len(listadas), f"{omitidas} paso(s) más del motor no caben o no "
                    "se escriben como una fórmula: están en el paso a paso.", GRIS, 11)
    cuenta = {c: sum(1 for n in utiles if n in nodos and nodos[n][0] in c) for c in ((0,), (1, 2), (3,))}
    return lienzo.esquema("Cómo se calcula", f"Mapa del cálculo: {cuenta[(0,)]} datos, {cuenta[(1, 2)]} pasos "
                          f"intermedios y {cuenta[(3,)]} resultado{'s' if cuenta[(3,)] != 1 else ''}.",
                          "Línea continua: entra en la fórmula. A trazos: al cambiar el dato cambia el resultado.")
