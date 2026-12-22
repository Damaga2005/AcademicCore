# SPDX-License-Identifier: MIT
"""Mapa del cálculo: de qué datos y pasos sale cada resultado, para cualquier operación.

No es un dibujo del montaje físico: es el grafo de dependencias de los pasos que el motor ejecuta.
Una flecha significa «este nombre aparece en la fórmula de aquel»; nada se deduce de fuera.
"""

from __future__ import annotations

import ast

from academic_core.domain.circuits.physics import correccion_resultados as resultados
from academic_core.domain.circuits.physics import simbolos_nombres as simbolos
from academic_core.domain.circuits.physics.corrector_procedimiento import _referencia
from academic_core.domain.circuits.physics.esquemas_lienzo import (
    ANCHO, AZUL, GRIS, NEGRO, VERDE, Esquema, Lienzo, numero)

#: cajas como mucho en una columna; el resto se cuenta, no se dibuja
MAX_FILAS = 22
_ANCHO_CAJA, _PASO = 148, 34


def _nombres(expresion: str) -> set[str]:
    try:
        arbol = ast.parse(expresion, mode="eval")
    except SyntaxError:
        return set()
    return {n.id for n in ast.walk(arbol) if isinstance(n, ast.Name)}


def grafo(resultado):
    """(nodos, aristas): ``nodos`` es nombre → (columna, rótulo, valor); columnas 0 datos … 3 resultados."""
    pasos = [p for p in _referencia(resultado.operacion, resultado.entrada) if not p["comprueba"]]
    valores = {p["nombre"].split("#")[0]: p for p in pasos}  # el último de cada nombre
    finales = resultados.pedidas(resultados.aplanar(resultado.valores, resultado.unidades), resultado.entrada)
    nodos: dict[str, tuple[int, str, float]] = {}
    aristas: set[tuple[str, str]] = set()
    for nombre, v in resultado.entrada.items():
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            nodos[nombre] = (0, simbolos.texto(nombre), float(v))

    def del_enunciado(usado: str, valor: float) -> str:
        """El motor suele renombrar un dato («T_H» → «TH»): es el mismo, no otra caja."""
        iguales = [n for n, (col, _, v) in nodos.items() if col == 0 and n in resultado.entrada and v == valor]
        parecidos = [n for n in iguales if simbolos.texto(n)[:1].lower() == simbolos.texto(usado)[:1].lower()]
        return parecidos[0] if parecidos else iguales[0] if len(iguales) == 1 else usado

    profundidad: dict[str, int] = {}
    for p in pasos:
        nombre = p["nombre"].split("#")[0]
        hondo = 0
        for usado in sorted(_nombres(p["expresion"])):
            if usado == nombre or simbolos.es_constante(usado):
                continue
            if usado not in nodos:
                if usado not in p["antes"] or not isinstance(p["antes"][usado], (int, float)):
                    continue
                igual = del_enunciado(usado, float(p["antes"][usado]))
                if igual == usado:
                    nodos[usado] = (0, simbolos.texto(usado), float(p["antes"][usado]))
                usado = igual
            aristas.add((usado, nombre))
            hondo = max(hondo, profundidad[usado] if usado in profundidad else 0)
        profundidad[nombre] = hondo + 1
        nodos[nombre] = (min(profundidad[nombre], 2), simbolos.texto(nombre), float(p["valor"]))

    # los resultados van a la última columna, unidos al paso que los calcula
    tomados: set[str] = set()
    for clave, v, _ in finales:
        origen = next((n for n, p in valores.items() if n not in tomados and n in nodos
                       and abs(p["valor"] - v) <= 1e-9 * max(abs(v), 1e-300)), None)
        if origen is not None:
            tomados.add(origen)
            nodos[origen] = (3, simbolos.texto(origen), v)
        else:
            nodos[f"={clave}"] = (3, simbolos.texto(clave), v)
    return nodos, aristas


def mapa(resultado) -> Esquema | None:
    nodos, aristas = grafo(resultado)
    if not any(col == 3 for col, _, _ in nodos.values()):
        return None
    # los resultados y lo que los alimenta; de lo demás, solo los datos del enunciado
    utiles = {n for n, (col, _, _) in nodos.items() if col == 3}
    for _ in range(len(nodos)):
        utiles |= {a for a, b in aristas if b in utiles}
    utiles |= {n for n, (col, _, _) in nodos.items() if col == 0 and n in resultado.entrada}
    # un dato que ya se ve con otro nombre no se repite
    vistos: set[tuple[str, float]] = set()
    for n in sorted(utiles, key=lambda n: (n not in {a for a, _ in aristas}, n)):
        col, rotulo, valor = nodos[n]
        if col == 0:
            if n not in {a for a, _ in aristas} and any(v == valor for _, v in vistos):
                utiles = utiles - {n}
            vistos.add((rotulo, valor))
    columnas: dict[int, list[str]] = {0: [], 1: [], 2: [], 3: []}
    for nombre, (col, _, _) in nodos.items():
        if nombre in utiles:
            columnas[col].append(nombre)
    usadas = [c for c in range(4) if columnas[c]]
    filas = min(MAX_FILAS, max(len(columnas[c]) for c in usadas))
    alto = max(220, 92 + _PASO * filas)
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
            lienzo.fijo(x + _ANCHO_CAJA / 2, alto - 24, f"y {len(columnas[c]) - MAX_FILAS} más", GRIS, 11,
                        "middle")
    for a, b in sorted(aristas):
        if a in sitio and b in sitio:
            (xa, ya), (xb, yb) = sitio[a], sitio[b]
            if xb > xa:
                lienzo.flecha(xa + _ANCHO_CAJA, ya + 13, xb, yb + 13, "#b5b5b5", grosor=1.0, nombre=f"{a}>{b}")
            else:  # misma columna: por el borde izquierdo
                lienzo.curva([(xa, ya + 13), (xa - 6, (ya + yb) / 2 + 13), (xb, yb + 13)], "#b5b5b5", 1.0,
                             nombre=f"{a}>{b}")
    colores = {0: AZUL, 1: GRIS, 2: GRIS, 3: VERDE}
    unidos = {b for _, b in aristas}
    for nombre, (x, y) in sitio.items():
        col, rotulo, valor = nodos[nombre]
        # a trazos: el motor no expone de dónde sale este resultado
        lienzo.rect(x, y, _ANCHO_CAJA, 27, "#ffffff", colores[col], 1.6, nombre=nombre,
                    trazos=col == 3 and nombre not in unidos)
        texto = f"{rotulo} = {numero(valor)}"
        tam = 12 if len(texto) <= 21 else max(8.0, 12 * 21 / len(texto))
        if len(texto) > 31:
            texto = texto[:30] + "…"
        lienzo.fijo(x + _ANCHO_CAJA / 2, y + 18, texto, NEGRO, tam, "middle")
    cuantos = sum(1 for n in utiles if nodos[n][0] == 3)
    return lienzo.esquema("Cómo se calcula", f"Mapa del cálculo: {sum(1 for n in utiles if nodos[n][0] == 0)} "
                          f"datos, {sum(1 for n in utiles if nodos[n][0] in (1, 2))} pasos intermedios y "
                          f"{cuantos} resultados.",
                          "Flecha: entra en la fórmula. Borde a trazos: sin paso visible del motor. No es el montaje.")
