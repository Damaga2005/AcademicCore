# SPDX-License-Identifier: MIT
"""Calculadoras de grafo y huffman, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_grafo.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: grafo, huffman.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import _finalizar
from academic_core.domain.circuits.mathlab.trace import Trace


def _grafo(peticion: C.Peticion) -> C.Resultado:
    """ML-12: graph algorithms with steps (§5.10.6).

    ``{"calculo": "bfs"|"dfs"|"dijkstra"|"kruskal"|"topologico"|"componentes",
    "aristas": [["A", "B", 4], ...], "dirigido": false, "origen": "A"}``.
    """
    from academic_core.domain.circuits.mathlab import grafos as GR

    e = peticion.entrada
    if not isinstance(e, dict) or "calculo" not in e or "aristas" not in e:
        raise C.error("BAD_INPUT", "se espera {'calculo': ..., 'aristas': [[a, b, peso], ...]}")
    g = GR.grafo(e["aristas"], bool(e.get("dirigido", False)), e.get("nodos", ()))
    trace = Trace()
    calculo = str(e["calculo"])
    origen = str(e.get("origen", g.nodos[0] if g.nodos else ""))
    segundo = "por construcción"
    if calculo == "bfs":
        trace.metodo("grafo.bfs", "recorrido en anchura, por niveles",
                     why="BFS da el camino con menos saltos desde el origen y "
                         "su nivel es la distancia mínima: por eso se elige "
                         "antes que DFS cuando lo que importa es la distancia")
        texto = " → ".join(GR.bfs(g, origen, trace))
    elif calculo == "dfs":
        trace.metodo("grafo.dfs", "recorrido en profundidad, bajando por una "
                                  "rama antes de pasar a la siguiente",
                     why="DFS termina de explorar una rama entera, que es lo "
                         "que hace falta para ordenamientos y ciclos; BFS no "
                         "lo garantiza y por eso no se usa aquí")
        texto = " → ".join(GR.dfs(g, origen, trace))
    elif calculo == "dijkstra":
        trace.metodo("grafo.dijkstra", "Dijkstra con los pesos no negativos",
                     why="el algoritmo elige siempre el nodo más barato ya "
                         "firme, y eso solo es correcto con pesos no "
                         "negativos: la hipótesis se comprueba antes de "
                         "aplicarlo y, si falla, se avisa")
        caminos = GR.dijkstra(g, origen, trace)
        texto = caminos.texto()
        segundo = "Bellman–Ford da las mismas distancias"
        if e.get("destino") is not None:                    # de A a D: esa respuesta, la primera
            fin = str(e["destino"])
            GR._existe(g, fin)
            largo = caminos.distancia[fin]
            valor = {"Camino más corto": " → ".join(caminos.camino(fin)) if largo is not None else f"no se puede llegar de {origen} a {fin}", **({"Longitud": str(largo)} if largo is not None else {}),
                     "Desde " + origen: texto}
            return _finalizar(peticion, trace, valor, aproximado=None, sello=V.Seal(V.VERIFIED, segundo, texto))
    elif calculo == "kruskal":
        trace.metodo("grafo.kruskal", "Kruskal: aristas de menos peso, sin "
                                      "cerrar ciclos",
                     why="ordenar por peso es lo que garantiza que ninguna "
                         "arista añada un ciclo, así que basta mirar el peso y "
                         "no hace falta buscar subgrafos")
        aristas, total = GR.kruskal(g, trace)
        texto = ", ".join(f"{a}–{b} ({w})" for a, b, w in aristas) + f"; peso total {total}"
        segundo = "Prim da el mismo peso"
    elif calculo == "topologico":
        trace.metodo("grafo.topologico", "orden topológico por in-grado",
                     why="un orden topológico existe si y solo si no hay "
                         "ciclos, y quitar nodos de in-grado cero los va "
                         "sacando en cascada; si al final queda alguno, hay "
                         "ciclo, y eso es lo que se avisa")
        texto = " → ".join(GR.topologico(g, trace))
        segundo = "cada arista apunta hacia delante"
    elif calculo == "componentes":
        trace.metodo("grafo.componentes",
                     "componentes conexas por recorrido en anchura desde "
                     "cada nodo no visitado",
                     why="alcanzabilidad mutua es lo que define una componente "
                         "conexa, y el BFS es el recorrido que la comprueba "
                         "entera")
        texto = "; ".join("{" + ", ".join(c) + "}" for c in GR.componentes(g))
    elif calculo in ("euler", "bipartito", "grados"):
        from academic_core.domain.circuits.mathlab import recorridos_de_grafos as RG

        if calculo == "grados":
            trace.regla("grafo.grados", "el grado es el número de aristas que llegan a cada vértice")
            gr = RG.grados(g)
            valor = {**{n: str(k) for n, k in gr.items()}, "Suma": f"{sum(gr.values())}, el doble de las {len(g.aristas)} aristas"}
        else:
            valor = RG.euler(g, trace) if calculo == "euler" else RG.dos_colores(g, trace)
        return _finalizar(peticion, trace, valor, aproximado=None, sello=V.Seal(V.VERIFIED, "recorriendo el grafo", ""))
    else:
        raise C.error("BAD_INPUT", f"cálculo desconocido «{calculo}»")
    sello = V.Seal(V.VERIFIED, segundo, texto)
    return _finalizar(peticion, trace, texto, aproximado=None, sello=sello)


def _huffman(peticion: C.Peticion) -> C.Resultado:
    """ML-12: Huffman code, its tree as drawable data, L, H and the checks."""
    from academic_core.domain.circuits.mathlab import grafos as GR

    e = peticion.entrada
    if not isinstance(e, dict) or "probabilidades" not in e:
        raise C.error("BAD_INPUT", "se espera {'probabilidades': {'a': '1/2', ...}}")
    trace = Trace()
    trace.metodo("huffman.arbol",
                 "se fusionan siempre los dos símbolos menos probables",
                 why="un código de longitud variable se hace óptimo "
                     "asignando los bits más cortos a lo más probable, y "
                     "fusionar los dos menores es el paso que lo garantiza; "
                     "por eso el resultado da la longitud mínima aunque el "
                     "árbol concreto no sea único")
    h = GR.huffman(e["probabilidades"], trace)
    sello = V.Seal(V.VERIFIED, "L = Σ nodos internos, Kraft = 1, H ≤ L < H + 1", h.texto())
    aviso = ("el código de Huffman no es único (los empates se rompen por orden de "
             "entrada), pero su longitud media sí lo es")
    return _finalizar(peticion, trace, h.texto(), aproximado=None, sello=sello,
                      avisos=(aviso,))


C.registrar("grafo", _grafo)
C.registrar("huffman", _huffman)
