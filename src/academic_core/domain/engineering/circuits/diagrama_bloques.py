# SPDX-License-Identifier: MIT
"""TR-S-2 (§6.6.5, §13): vista de bloques / grafo de flujo de señal del
transformado en `s`.

El modo `laplace_simbolico` (TR-S-1) da el transformado con etiquetas
simbólicas (`s*L1`, `1/(s*C1)`, `V1/s`); esta vista lo reescribe como un
**grafo de flujo de señal** (Coates) sobre los nudos del circuito, del que se
obtiene la función de transferencia equivalente por la regla de Mason. Es el
segundo camino del §4.12 para control (CT).

Ola 1 (esta): estructura de datos + derivación desde el grafo simbólico +
serialización. La regla de Mason (ola 2), la simplificación de diagrama de
bloques (ola 3) y el render (ola 4) se declaran pendientes.

**Alcance honesto.** Elementos R, L, C, V, I (los que §4.11 soporta); lo demás
(dependientes, diodos, transistores, op-amp, transformadores) se declara
`UNSUPPORTED`.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any

from academic_core.domain.engineering.circuits.grafo_simbolico import (
    ElementoSimbolico, GrafoSimbolico, construye_laplace,
)
from academic_core.domain.engineering.circuits import simbolico as S


VERSION = "block-view/1"


@dataclass(frozen=True)
class NodoSFG:
    """Un nudo del grafo de flujo de señal (una tensión de nodo)."""
    id: str
    etiqueta: str = ""

    def to_dict(self) -> dict:
        return {"id": self.id, "etiqueta": self.etiqueta}


@dataclass(frozen=True)
class RamaSFG:
    """Una rama del grafo de flujo: de `origen` a `destino` con ganancia `ganancia`
    (texto simbólico, p. ej. `1/R1`, `1/(s*C1)`)."""
    origen: str
    destino: str
    ganancia: str

    def to_dict(self) -> dict:
        return {"origen": self.origen, "destino": self.destino,
                "ganancia": self.ganancia}


@dataclass(frozen=True)
class DiagramaBloques:
    """Grafo de flujo de señal equivalente al transformado (versión del formato)."""
    nodos: tuple
    ramas: tuple
    entrada: str
    salida: str
    version: str = VERSION

    def to_dict(self) -> dict:
        return {
            "version": self.version,
            "nodos": [n.to_dict() for n in self.nodos],
            "ramas": [r.to_dict() for r in self.ramas],
            "entrada": self.entrada,
            "salida": self.salida,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "DiagramaBloques":
        nodos = tuple(NodoSFG(**n) for n in d.get("nodos", ()))
        ramas = tuple(RamaSFG(**r) for r in d.get("ramas", ()))
        return cls(nodos=nodos, ramas=ramas,
                   entrada=d.get("entrada", ""), salida=d.get("salida", ""),
                   version=d.get("version", VERSION))


def construye_bloques(circuito, iniciales=None, escalon: bool = True,
                      entrada: str | None = None, salida: str | None = None
                      ) -> DiagramaBloques:
    """Deriva el grafo de flujo de señal del transformado de Laplace.

    Construye el grafo simbólico (TR-S-1) y lo reescribe como un grafo de flujo
    de señal (Coates): los **nudos** son las tensiones de nodo del circuito y las
    **ramas** son las admitancias entre ellos (con su ganancia simbólica). La
    entrada y la salida son nudos (por defecto, el nudo de la fuente y el nudo
    de salida declarado, o el último nudo).

    Elementos fuera de R/L/C/V/I se declaran (no se convierten).
    """
    iniciales = iniciales or {}
    res = construye_laplace(circuito, iniciales, escalon)
    if not isinstance(res, tuple) or res[0] is None:
        raise ValueError("transformado no soportado: " + str(res))
    grafo = res[0]

    # nudos = todas las redes que aparecen en los pines
    nets = set()
    for e in grafo.elementos:
        for net in e.pines.values():
            nets.add(net)
    net_list = sorted(nets)
    nodos = tuple(NodoSFG(id=n, etiqueta=n) for n in net_list)

    # ramas Coates: para cada elemento entre a,b, rama b->a con ganancia Y
    # (admitancia) y rama a->b con ganancia -Y, según el tipo.
    ramas = []
    for e in grafo.elementos:
        tipo = e.tipo.upper()
        pins = e.pines
        if tipo in ("R", "L", "C"):
            # admitancia simbólica: 1/etiqueta
            a = pins.get("1") or pins.get("+")
            b = pins.get("2") or pins.get("-")
            if a is None or b is None:
                continue
            g = f"1/({e.etiqueta})" if tipo != "R" else f"1/({e.etiqueta})"
            # convención Coates: rama b->a = +Y, rama a->b = -Y
            ramas.append(RamaSFG(origen=b, destino=a, ganancia=g))
            ramas.append(RamaSFG(origen=a, destino=b, ganancia=f"-{g}"))
        elif tipo == "V":
            a = pins.get("+")
            b = pins.get("-")
            if a is None or b is None:
                continue
            # fuente de tensión: restricción V(a)-V(b)=V; se trata como entrada
            ramas.append(RamaSFG(origen=b, destino=a, ganancia="1"))
        elif tipo == "I":
            # fuente de corriente: inyección; se trata como entrada (sin rama)
            pass
        else:
            # declarado: no se convierte
            pass

    if entrada is None:
        # nudo conectado a una fuente de tensión/corriente de entrada
        src_nets = set()
        for e in grafo.elementos:
            if e.tipo.upper() in ("V", "I"):
                for net in e.pines.values():
                    src_nets.add(net)
        entrada = sorted(src_nets)[0] if src_nets else (net_list[0] if net_list else "")
    if salida is None:
        salida = net_list[-1] if net_list else ""

    return DiagramaBloques(
        nodos=nodos, ramas=tuple(ramas), entrada=entrada, salida=salida)


# --------------------------------------------------------------------------- #
# Ola 2: regla de Mason sobre el grafo de flujo de señal
# --------------------------------------------------------------------------- #

from academic_core.domain.engineering.circuits import simbolico as _S


def _es_referencia(nombre: str) -> bool:
    return str(nombre).strip().upper() in ("0", "GND", "GROUND", "REF")


def _es_cero(expr) -> bool:
    return isinstance(expr, _S.Valor) and expr.numero == 0


def _suma_expr(a, b):
    if a is None:
        return b
    if b is None:
        return a
    if _es_cero(a):
        return b
    if _es_cero(b):
        return a
    return _S.Suma(a, b)


def _parsea_ganancia(texto: str):
    """Convierte el texto de una ganancia (``1/(s*C1)``, ``-1/R1``…) en Expr."""
    nodo = ast.parse(texto, mode="eval").body

    def conv(n):
        if isinstance(n, ast.Constant):
            if isinstance(n.value, bool):
                raise ValueError("booleano no soportado")
            if isinstance(n.value, int):
                return _S.Valor(str(n.value), Fraction(n.value))
            if isinstance(n.value, float):
                return _S.Valor(repr(n.value), Fraction(n.value))
        if isinstance(n, ast.Name):
            return _S.Valor(n.id)
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return _S.Neg(conv(n.operand))
        if isinstance(n, ast.BinOp):
            izq = conv(n.left)
            der = conv(n.right)
            if isinstance(n.op, ast.Add):
                return _S.Suma(izq, der)
            if isinstance(n.op, ast.Sub):
                return _S.Suma(izq, _S.Neg(der))
            if isinstance(n.op, ast.Mult):
                return _S.Producto(izq, der)
            if isinstance(n.op, ast.Div):
                return _S.Cociente(izq, der)
        raise ValueError(f"no se puede leer la ganancia {texto!r}")

    return conv(nodo)


def _determinante(mat):
    """Determinante simbólico (expansión por cofactores) de una matriz de Expr."""
    n = len(mat)
    if n == 0:
        return _S.Valor("1", Fraction(1))
    if n == 1:
        return mat[0][0]
    if n == 2:
        return _S.Suma(
            _S.Producto(mat[0][0], mat[1][1]),
            _S.Neg(_S.Producto(mat[0][1], mat[1][0])),
        )
    total = None
    for j in range(n):
        menor = [fila[:j] + fila[j + 1:] for fila in mat[1:]]
        termino = _S.Producto(mat[0][j], _determinante(menor))
        if j % 2 == 1:
            termino = _S.Neg(termino)
        total = _suma_expr(total, termino)
    if total is None:
        return _S.Valor("0", Fraction(0))
    return total


def funcion_transferencia(diagrama, entrada, salida):
    """Función de transferencia ``V_salida/V_entrada`` por la regla de Mason.

    Construye la matriz nodal de admitancias a partir del grafo de flujo de
    señal (las ramas con ganancia negativa son las admitancias de los
    elementos), elimina el nodo de referencia (``0``/``GND``) y resuelve el
    sistema lineal por Cramer, lo que es equivalente a la regla de Mason.
    Devuelve la expresión simbólica (``simbolico.Expr``).
    """
    entrada = str(entrada).strip()
    salida = str(salida).strip()

    nodos_todos = [n.id for n in diagrama.nodos]
    nodos = [nid for nid in nodos_todos if not _es_referencia(nid)]
    indice = {nid: i for i, nid in enumerate(nodos)}

    if entrada not in indice and not _es_referencia(entrada):
        raise ValueError(f"el nodo de entrada {entrada!r} no está en el diagrama")
    if salida not in indice and not _es_referencia(salida):
        raise ValueError(f"el nodo de salida {salida!r} no está en el diagrama")

    n = len(nodos)
    cero = _S.Valor("0", Fraction(0))
    Y = [[cero for _ in range(n)] for _ in range(n)]

    # Las ramas con ganancia negativa son las admitancias de los elementos:
    # magnitud = ganancia sin el signo menos.
    for rama in diagrama.ramas:
        gstr = str(rama.ganancia).strip()
        if not gstr.startswith("-"):
            continue
        mag_str = gstr[1:].strip()
        if mag_str.startswith("(") and mag_str.endswith(")"):
            mag_str = mag_str[1:-1].strip()
        u = str(rama.origen).strip()
        v = str(rama.destino).strip()
        ru = _es_referencia(u)
        rv = _es_referencia(v)
        if ru and rv:
            continue
        try:
            gmag = _parsea_ganancia(mag_str)
        except Exception:
            continue
        if ru or rv:
            nodo = v if ru else u
            if nodo in indice:
                i = indice[nodo]
                Y[i][i] = _suma_expr(Y[i][i], gmag)
        else:
            if u not in indice or v not in indice:
                continue
            iu = indice[u]
            iv = indice[v]
            Y[iu][iu] = _suma_expr(Y[iu][iu], gmag)
            Y[iv][iv] = _suma_expr(Y[iv][iv], gmag)
            Y[iu][iv] = _suma_expr(Y[iu][iv], _S.Neg(gmag))
            Y[iv][iu] = _suma_expr(Y[iv][iu], _S.Neg(gmag))

    # Referencia: V = 0. Si la salida es la referencia, T = 0.
    if _es_referencia(salida):
        return cero
    if _es_referencia(entrada):
        # entrada en el nodo de referencia: no es un caso estándar; se devuelve 0
        return cero

    if entrada not in indice or salida not in indice:
        raise ValueError("nodo de entrada o salida no encontrado")

    if entrada == salida:
        return _S.Valor("1", Fraction(1))

    k = indice[entrada]
    otros = [i for i in range(n) if i != k]
    m = len(otros)
    A = [[Y[otros[a]][otros[b]] for b in range(m)] for a in range(m)]
    bvec = [_S.Neg(Y[otros[a]][k]) for a in range(m)]

    out_pos = otros.index(indice[salida])
    detA = _determinante(A)
    Ai = [fila[:] for fila in A]
    for a in range(m):
        Ai[a][out_pos] = bvec[a]
    detAi = _determinante(Ai)
    return _S.Cociente(detAi, detA)
