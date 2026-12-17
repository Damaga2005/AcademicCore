# SPDX-License-Identifier: MIT
"""Retardos de los componentes de DL-9: análisis de tiempos simbólico y fórmulas de libro.

Dos cosas distintas:

1. **Análisis de tiempos estructural** (:func:`sta`): una red de bloques (puertas, sumadores
   completos, multiplexores…) en orden topológico, cada tipo con un retardo con nombre
   (``t_puerta``, ``t_FA``, ``t_MUX``). El tiempo de llegada a cada nodo es el máximo de
   las llegadas a sus entradas más su retardo. Se calcula **simbólicamente**: cada llegada
   es una combinación lineal de los retardos con coeficientes racionales, y el máximo de
   varias se guarda como el conjunto de las que no están dominadas (``a`` domina a ``b`` si
   cada coeficiente de ``a`` es ≥ que el de ``b``, que con retardos ≥ 0 asegura a ≥ b). Si
   queda una sola, el retardo es esa fórmula; si quedan varias, depende de los valores
   (con valores, :meth:`Retardo.valor` da el número). No hay más supuestos que retardos
   fijos y ≥ 0 por tipo de bloque y que todos los caminos cuentan (no se buscan caminos
   falsos: es una cota superior que en estas redes se alcanza).
2. **Fórmulas del libro** (Harris & Harris, *DDCA*, ec. 5.1, 5.6 y 5.11): el modelo con el
   que el texto estima los retardos del sumador de rizado, del de anticipación y del de
   prefijos a partir de t_FA, t_pg, t_pg_block, t_AND_OR, t_pg_prefix y t_XOR.

Las redes de bloques de este módulo (:func:`red_rizado`, :func:`red_cla_bloques`,
:func:`red_prefijo`, :func:`red_divisor`) son las arquitecturas de esos sumadores y del
divisor en matriz como las dibuja el libro, a nivel de puertas de 2 entradas y bloques.

:func:`camino_critico` aplica el mismo análisis, numérico, a la red de puertas de un
:class:`~academic_core.domain.digital.msi.Componente`.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.msi_retardos.retardo_depende_valores_varias": "el retardo depende de los valores (varias fórmulas no "
                                                      "comparables): {v}",
    "dd.msi_retardos.tiene_ser_numero": "{k} tiene que ser un número",
    "dd.msi_retardos.no_puede_ser_negativo": "{k} no puede ser negativo",
    "dd.msi_retardos.falta_valor": "falta el valor de {k}",
    "dd.msi_retardos.nodo_repetido": "nodo repetido {id}",
    "dd.msi_retardos.tipo_bloque_desconocido": "tipo de bloque desconocido {tipo}",
    "dd.msi_retardos.bloque_sin_entradas": "{id}: bloque sin entradas",
    "dd.msi_retardos.entrada_no_esta_antes": "{id}: la entrada {i} no está antes en la red",
    "dd.msi_retardos.salida_desconocida": "salida desconocida {s}",
    "dd.msi_retardos.k_tiene_dividir_n": "k tiene que dividir a n",
    "dd.msi_retardos.n_tiene_ser_potencia": "n tiene que ser potencia de 2",
    "dd.msi_retardos.tipo_bloque_desconocido_2": "tipo de bloque desconocido {tipo}",
    "dd.msi_retardos.sin_etapa_entero_0": "{id}: sin etapa (un entero ≥ 0)",
    "dd.msi_retardos.entrada_no_esta_antes_2": "{id}: la entrada {i} no está antes en la red",
    "dd.msi_retardos.etapa_lee_etapa": "{id} (etapa {k}) lee {i}, de la etapa {v}",
    "dd.msi_retardos.salida_desconocida_2": "salida desconocida {x}",
    "dd.msi_retardos.tiempo_secuencia_no_puede": "el tiempo de secuencia no puede ser negativo",
    "dd.msi_retardos.periodo_nulo": "periodo nulo",
    "dd.msi_retardos.numero_etapas_tiene_ser": "el número de etapas tiene que ser un entero ≥ 1",
    "dd.msi_retardos.n_tiene_ser_entero": "n tiene que ser un entero de 1 a 128",
    "dd.msi_retardos.k_tiene_dividir_n_2": "k tiene que dividir a n",
    "dd.msi_retardos.n_tiene_ser_potencia_2": "n tiene que ser potencia de 2",
    "dd.msi_retardos.retardo_no_valido": "retardo de {t} no válido",
}
registrar(TEXTOS)


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_RETARDO: {msg}"), msg)


# --- combinaciones lineales y su máximo ------------------------------------------------------

def _lin(d: Mapping[str, Fraction]) -> tuple[tuple[str, Fraction], ...]:
    return tuple(sorted((k, Fraction(v)) for k, v in d.items() if v != 0))


def _domina(a, b) -> bool:
    da, db = dict(a), dict(b)
    return all(da.get(k, 0) >= db.get(k, 0) for k in set(da) | set(db))


@dataclass(frozen=True)
class Retardo:
    """Máximo de combinaciones lineales no dominadas entre sí."""

    terminos: frozenset

    @staticmethod
    def de(**coef) -> Retardo:
        return Retardo(frozenset([_lin(coef)]))

    @staticmethod
    def cero() -> Retardo:
        return Retardo(frozenset([()]))

    def mas(self, otro: Retardo) -> Retardo:
        out = set()
        for a in self.terminos:
            for b in otro.terminos:
                d = dict(a)
                for k, v in b:
                    d[k] = d.get(k, 0) + v
                out.add(_lin(d))
        return Retardo(_poda(out))

    def max(self, otro: Retardo) -> Retardo:
        return Retardo(_poda(set(self.terminos) | set(otro.terminos)))

    @property
    def cerrado(self) -> bool:
        """¿Es una sola fórmula (no depende de cuál de varias es mayor)?"""
        return len(self.terminos) == 1

    @property
    def coeficientes(self) -> dict[str, Fraction]:
        if not self.cerrado:
            raise _bad(_m("dd.msi_retardos.retardo_depende_valores_varias", v=_v(self.texto())))
        return dict(next(iter(self.terminos)))

    def valor(self, **t) -> Fraction:
        for k, v in t.items():
            if isinstance(v, bool) or not isinstance(v, (int, Fraction)) and not hasattr(v, "as_integer_ratio"):
                raise _bad(_m("dd.msi_retardos.tiene_ser_numero", k=_v(k)))
        vals = {k: Fraction(v) for k, v in t.items()}
        for k, v in vals.items():
            if v < 0:
                raise _bad(_m("dd.msi_retardos.no_puede_ser_negativo", k=_v(k)))
        mejor = None
        for term in self.terminos:
            tot = Fraction(0)
            for k, c in term:
                if k not in vals:
                    raise _bad(_m("dd.msi_retardos.falta_valor", k=_v(k)))
                tot += c * vals[k]
            mejor = tot if mejor is None or tot > mejor else mejor
        return mejor

    def texto(self) -> str:
        def uno(term):
            if not term:
                return "0"
            return " + ".join(f"{c}·{k}" if c != 1 else k for k, c in term)
        ts = sorted(uno(t) for t in self.terminos)
        return ts[0] if len(ts) == 1 else "max(" + ", ".join(ts) + ")"


def _poda(ts: set) -> frozenset:
    return frozenset(t for t in ts if not any(o != t and _domina(o, t) for o in ts))


# --- análisis de tiempos sobre una red de bloques -------------------------------------------

#: Retardo de cada tipo de bloque, con el nombre de la variable.
TIPOS = {"puerta": "t_puerta", "FA": "t_FA", "MUX": "t_MUX"}


@dataclass(frozen=True)
class Nodo:
    id: str
    tipo: str                 # "puerta", "FA", "MUX" (o "entrada": llega en 0)
    entradas: tuple[str, ...]


def sta(nodos: Sequence[Nodo], salidas: Sequence[str]) -> tuple[Retardo, dict[str, Retardo]]:
    """Llegada a cada nodo y el máximo sobre ``salidas``. Los nodos van en orden
    topológico; una entrada que no es nodo de la red no se admite."""
    llega: dict[str, Retardo] = {}
    for nd in nodos:
        if nd.id in llega:
            raise _bad(_m("dd.msi_retardos.nodo_repetido", id=_v(nd.id)))
        if nd.tipo == "entrada":
            llega[nd.id] = Retardo.cero()
            continue
        if nd.tipo not in TIPOS:
            raise _bad(_m("dd.msi_retardos.tipo_bloque_desconocido", tipo=_campo(nd.tipo, repr)))
        if not nd.entradas:
            raise _bad(_m("dd.msi_retardos.bloque_sin_entradas", id=_v(nd.id)))
        t = None
        for i in nd.entradas:
            if i not in llega:
                raise _bad(_m("dd.msi_retardos.entrada_no_esta_antes", id=_v(nd.id), i=_v(i)))
            t = llega[i] if t is None else t.max(llega[i])
        llega[nd.id] = t.mas(Retardo.de(**{TIPOS[nd.tipo]: 1}))
    tot = None
    for s in salidas:
        if s not in llega:
            raise _bad(_m("dd.msi_retardos.salida_desconocida", s=_v(s)))
        tot = llega[s] if tot is None else tot.max(llega[s])
    return tot, llega


def _entradas(nombre: str, n: int) -> list[Nodo]:
    return [Nodo(f"{nombre}{i}", "entrada", ()) for i in range(n)]


def red_rizado(n: int) -> tuple[list[Nodo], list[str]]:
    """n sumadores completos en cadena; salidas: S_0 … S_{n-1} y Cout."""
    _n(n)
    nodos = _entradas("a", n) + _entradas("b", n) + [Nodo("c0", "entrada", ())]
    for i in range(n):
        ins = (f"a{i}", f"b{i}", f"c{i}")
        nodos += [Nodo(f"s{i}", "FA", ins), Nodo(f"c{i + 1}", "FA", ins)]
    return nodos, [f"s{i}" for i in range(n)] + [f"c{n}"]


def red_cla_bloques(n: int, k: int) -> tuple[list[Nodo], list[str]]:
    """Anticipación de acarreo por bloques de k bits como Harris & Harris (fig. 5.6): en
    cada bloque, g_i = a_i·b_i y p_i = a_i + b_i (una puerta), G del bloque en cadena de
    AND-OR (g_{k-1} + p_{k-1}(… (g_1 + p_1·g_0))), P del bloque con un árbol de AND de 2
    entradas, acarreo de salida C_out = G + P·C_in (AND y OR) y sumas con k sumadores
    completos en rizado desde C_in. n tiene que ser múltiplo de k."""
    _n(n)
    if isinstance(k, bool) or not isinstance(k, int) or not 1 <= k <= n or n % k:
        raise _bad(_m("dd.msi_retardos.k_tiene_dividir_n"))
    nodos = _entradas("a", n) + _entradas("b", n) + [Nodo("C0", "entrada", ())]
    salidas = []
    cin = "C0"
    for j in range(n // k):
        base = j * k
        for i in range(base, base + k):
            nodos += [Nodo(f"g{i}", "puerta", (f"a{i}", f"b{i}")),
                      Nodo(f"p{i}", "puerta", (f"a{i}", f"b{i}"))]
        t = f"g{base}"
        for i in range(base + 1, base + k):
            nodos += [Nodo(f"x{i}", "puerta", (f"p{i}", t)), Nodo(f"G{base}_{i}", "puerta", (f"g{i}", f"x{i}"))]
            t = f"G{base}_{i}"
        # P del bloque: árbol de AND de 2 entradas
        capa = [f"p{i}" for i in range(base, base + k)]
        m = 0
        while len(capa) > 1:
            nueva = []
            for q in range(0, len(capa) - 1, 2):
                nodos.append(Nodo(f"P{base}_{m}", "puerta", (capa[q], capa[q + 1])))
                nueva.append(f"P{base}_{m}")
                m += 1
            if len(capa) % 2:
                nueva.append(capa[-1])
            capa = nueva
        pblk = capa[0]
        # sumas en rizado desde el acarreo de entrada del bloque
        c = cin
        for i in range(base, base + k):
            ins = (f"a{i}", f"b{i}", c)
            nodos.append(Nodo(f"s{i}", "FA", ins))
            salidas.append(f"s{i}")
            if i < base + k - 1:
                nodos.append(Nodo(f"ci{i + 1}", "FA", ins))
                c = f"ci{i + 1}"
        nodos += [Nodo(f"y{j}", "puerta", (pblk, cin)),
                  Nodo(f"C{j + 1}", "puerta", (t, f"y{j}"))]
        cin = f"C{j + 1}"
    return nodos, salidas + [cin]


def red_prefijo(n: int) -> tuple[list[Nodo], list[str]]:
    """Sumador de prefijos de Harris & Harris (fig. 5.7, Sklansky) con n potencia de 2:
    g_i, p_i con una puerta; G_{-1} = Cin; log2(n) niveles de celdas negras (G = G_i +
    P_i·G_j con AND y OR; P = P_i·P_j con un AND) sobre las posiciones −1 … n−2; sumas
    s_i = p_i ⊕ G_{i-1:-1} con una puerta."""
    _n(n)
    if n & (n - 1):
        raise _bad(_m("dd.msi_retardos.n_tiene_ser_potencia"))
    nodos = _entradas("a", n) + _entradas("b", n) + [Nodo("G_-1", "entrada", ())]
    G = {-1: "G_-1"}
    P = {-1: None}
    for i in range(n):
        nodos += [Nodo(f"g{i}", "puerta", (f"a{i}", f"b{i}")),
                  Nodo(f"p{i}", "puerta", (f"a{i}", f"b{i}"))]
        G[i], P[i] = f"g{i}", f"p{i}"
    pos = list(range(-1, n - 1))                 # posiciones del prefijo
    nivel = 0
    while (1 << nivel) < len(pos):
        d = 1 << nivel
        NG, NP = dict(G), dict(P)
        for q, i in enumerate(pos):
            if (q >> nivel) & 1:
                jq = ((q >> (nivel + 1)) << (nivel + 1)) + d - 1
                j = pos[jq]
                tag = f"L{nivel}_{i}"
                nodos += [Nodo(f"{tag}y", "puerta", (P[i], G[j])),
                          Nodo(f"{tag}G", "puerta", (G[i], f"{tag}y"))]
                NG[i] = f"{tag}G"
                if P[j] is not None:
                    nodos.append(Nodo(f"{tag}P", "puerta", (P[i], P[j])))
                    NP[i] = f"{tag}P"
                else:
                    NP[i] = None
        G, P = NG, NP
        nivel += 1
    for i in range(n):
        nodos.append(Nodo(f"s{i}", "puerta", (f"p{i}", G[i - 1])))
    return nodos, [f"s{i}" for i in range(n)]


def etapas(nodos: Sequence[Nodo], salidas: Sequence[str],
           etapa: Mapping[str, int]) -> list[Retardo]:
    """Retardo de cada etapa de una red **segmentada**: ``etapa`` da la etapa de cada
    bloque (las entradas, antes de la 0). Entre etapas hay registros, así que un camino
    empieza en 0 al entrar en una etapa; dentro de ella se suma como en :func:`sta`. Un
    bloque que lee de una etapa posterior a la suya es un error."""
    llega: dict[str, Retardo] = {}
    et: dict[str, int] = {}
    for nd in nodos:
        if nd.tipo == "entrada":
            llega[nd.id], et[nd.id] = Retardo.cero(), -1
            continue
        if nd.tipo not in TIPOS:
            raise _bad(_m("dd.msi_retardos.tipo_bloque_desconocido_2", tipo=_campo(nd.tipo, repr)))
        k = etapa.get(nd.id)
        if not isinstance(k, int) or isinstance(k, bool) or k < 0:
            raise _bad(_m("dd.msi_retardos.sin_etapa_entero_0", id=_v(nd.id)))
        t = Retardo.cero()
        for i in nd.entradas:
            if i not in llega:
                raise _bad(_m("dd.msi_retardos.entrada_no_esta_antes_2", id=_v(nd.id), i=_v(i)))
            if et[i] > k:
                raise _bad(_m("dd.msi_retardos.etapa_lee_etapa", id=_v(nd.id), k=_v(k), i=_v(i), v=_v(et[i])))
            if et[i] == k:
                t = t.max(llega[i])
        llega[nd.id], et[nd.id] = t.mas(Retardo.de(**{TIPOS[nd.tipo]: 1})), k
    for x in salidas:
        if x not in llega:
            raise _bad(_m("dd.msi_retardos.salida_desconocida_2", x=_v(x)))
    n = max(et.values()) + 1
    out = [Retardo.cero() for _ in range(n)]
    for i, k in et.items():
        if k >= 0:
            out[k] = out[k].max(llega[i])
    return out


def ciclo_segmentado(nodos: Sequence[Nodo], salidas: Sequence[str], etapa: Mapping[str, int],
                     t_secuencia, **t) -> tuple[Fraction, Fraction]:
    """Periodo mínimo y frecuencia máxima de la red segmentada: Tc = la etapa más lenta +
    t_secuencia (t_pcq + t_setup del registro); f = 1/Tc. Con los retardos en ps, la
    frecuencia sale en GHz (1000/Tc)."""
    t_secuencia = Fraction(t_secuencia)
    if t_secuencia < 0:
        raise _bad(_m("dd.msi_retardos.tiempo_secuencia_no_puede"))
    lenta = max(e.valor(**t) for e in etapas(nodos, salidas, etapa))
    tc = lenta + t_secuencia
    if tc <= 0:
        raise _bad(_m("dd.msi_retardos.periodo_nulo"))
    return tc, Fraction(1000) / tc


def etapas_prefijo(n: int) -> dict[str, int]:
    """Registros entre cada fila de :func:`red_prefijo` (H&H 5.41(d)): fila de g/p en la
    etapa 0, la fila k de celdas negras en la k + 1 y las sumas en la última."""
    nodos, _ = red_prefijo(n)
    filas = 1 + max((int(m.group(1)) for x in nodos
                     if (m := re.fullmatch(r"L(\d+)_-?\d+[yGP]", x.id))), default=-1)
    out = {}
    for x in nodos:
        if x.tipo == "entrada":
            continue
        m = re.fullmatch(r"L(\d+)_-?\d+[yGP]", x.id)
        out[x.id] = int(m.group(1)) + 1 if m else (filas + 1 if x.id.startswith("s") else 0)
    return out


def celdas_prefijo(n: int) -> tuple[frozenset[str], ...]:
    """Las celdas negras de :func:`red_prefijo` por niveles, como en las figuras del libro:
    ``"i:j"`` es la celda que da G_{i:j} (y P_{i:j}). Se leen de la propia red: el tramo
    de cada G sale de sus entradas (G_i y el G_j que entra por la AND), no se recalcula."""
    nodos, _ = red_prefijo(n)
    por_id = {x.id: x for x in nodos}
    tramo: dict[str, tuple[int, int]] = {"G_-1": (-1, -1)}
    niveles: dict[int, set[str]] = {}
    for x in nodos:
        if re.fullmatch(r"g-?\d+", x.id):
            i = int(x.id[1:])
            tramo[x.id] = (i, i)
        m = re.fullmatch(r"L(\d+)_(-?\d+)G", x.id)
        if m:
            alto, y = x.entradas
            _p, bajo = por_id[y].entradas
            t = (tramo[alto][0], tramo[bajo][1])
            tramo[x.id] = t
            niveles.setdefault(int(m.group(1)), set()).add(f"{t[0]}:{t[1]}")
    return tuple(frozenset(niveles[k]) for k in sorted(niveles))


def red_divisor(n: int) -> tuple[list[Nodo], list[str]]:
    """Divisor en matriz de Harris & Harris (fig. 5.20): n filas; en cada una, n celdas con
    un sumador completo que resta (el préstamo va en rizado del bit 0 al n−1) y un
    multiplexor que elige la diferencia o el resto anterior según el préstamo final de la
    fila. La fila i recibe los restos de la fila anterior (la primera, el dividendo)."""
    _n(n)
    nodos = _entradas("a", n) + _entradas("b", n) + [Nodo("cero", "entrada", ())]
    resto = [f"a{n - 1}"] + ["cero"] * (n - 1)
    salidas = []
    for f in range(n):
        if f:
            resto = [f"a{n - 1 - f}"] + resto[:-1]
        bo = "cero"
        dif = []
        for j in range(n):
            ins = (resto[j], f"b{j}", bo)
            nodos += [Nodo(f"d{f}_{j}", "FA", ins), Nodo(f"bo{f}_{j + 1}", "FA", ins)]
            dif.append(f"d{f}_{j}")
            bo = f"bo{f}_{j + 1}"
        salidas.append(bo)                      # cociente de la fila
        nuevo = []
        for j in range(n):
            nodos.append(Nodo(f"m{f}_{j}", "MUX", (bo, dif[j], resto[j])))
            nuevo.append(f"m{f}_{j}")
        resto = nuevo
    return nodos, salidas + resto


def por_etapas(nodos: Sequence[Nodo], salidas: Sequence[str], etapas: int) -> Retardo:
    """Modelo por etapas en serie: ``etapas`` copias de una etapa cuyo retardo es su camino
    más largo con todas sus entradas llegando a la vez (en 0). Es una cota superior del
    camino exacto (no aprovecha las entradas que llegan antes) y es como razona el libro
    fila a fila en el divisor en matriz."""
    if isinstance(etapas, bool) or not isinstance(etapas, int) or etapas < 1:
        raise _bad(_m("dd.msi_retardos.numero_etapas_tiene_ser"))
    t, _ = sta(nodos, salidas)
    tot = Retardo.cero()
    for _ in range(etapas):
        tot = tot.mas(t)
    return tot


def red_fila_divisor(n: int) -> tuple[list[Nodo], list[str]]:
    """Una fila del divisor en matriz (ver :func:`red_divisor`): n restas en rizado y n
    multiplexores gobernados por el préstamo final; salidas: los n restos y el préstamo."""
    _n(n)
    nodos = _entradas("r", n) + _entradas("b", n) + [Nodo("cero", "entrada", ())]
    bo = "cero"
    dif = []
    for j in range(n):
        ins = (f"r{j}", f"b{j}", bo)
        nodos += [Nodo(f"d{j}", "FA", ins), Nodo(f"bo{j + 1}", "FA", ins)]
        dif.append(f"d{j}")
        bo = f"bo{j + 1}"
    for j in range(n):
        nodos.append(Nodo(f"m{j}", "MUX", (bo, dif[j], f"r{j}")))
    return nodos, [f"m{j}" for j in range(n)] + [bo]


def _n(n) -> None:
    if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 128:
        raise _bad(_m("dd.msi_retardos.n_tiene_ser_entero"))


# --- fórmulas del libro (Harris & Harris, DDCA, §5.2.1) --------------------------------------

def formula_rizado(n: int) -> Retardo:
    """Ec. 5.1: t_ripple = N·t_FA."""
    _n(n)
    return Retardo.de(t_FA=n)


def formula_cla(n: int, k: int) -> Retardo:
    """Ec. 5.6: t_CLA = t_pg + t_pg_block + (N/k − 1)·t_AND_OR + k·t_FA."""
    _n(n)
    if isinstance(k, bool) or not isinstance(k, int) or not 1 <= k <= n or n % k:
        raise _bad(_m("dd.msi_retardos.k_tiene_dividir_n_2"))
    return Retardo.de(t_pg=1, t_pg_block=1, t_AND_OR=Fraction(n, k) - 1, t_FA=k)


def formula_prefijo(n: int) -> Retardo:
    """Ec. 5.11: t_PA = t_pg + log2(N)·t_pg_prefix + t_XOR."""
    _n(n)
    if n & (n - 1):
        raise _bad(_m("dd.msi_retardos.n_tiene_ser_potencia_2"))
    return Retardo.de(t_pg=1, t_pg_prefix=n.bit_length() - 1, t_XOR=1)


def en_puertas(r: Retardo, k: int) -> Retardo:
    """Las magnitudes del libro en puertas de 2 entradas iguales (t_puerta), como las
    redes de este módulo: t_pg = t_XOR = 1, t_AND_OR = t_pg_prefix = 2 y t_pg_block (la
    cadena AND-OR de un bloque de k bits) = 2(k − 1). t_FA se conserva."""
    eq = {"t_pg": 1, "t_XOR": 1, "t_AND_OR": 2, "t_pg_prefix": 2, "t_pg_block": 2 * (k - 1)}
    out = set()
    for term in r.terminos:
        d: dict[str, Fraction] = {}
        for nombre, c in term:
            if nombre in eq:
                d["t_puerta"] = d.get("t_puerta", 0) + c * eq[nombre]
            else:
                d[nombre] = d.get(nombre, 0) + c
        out.add(_lin(d))
    return Retardo(_poda(out))


# --- camino crítico de un componente de puertas ----------------------------------------------

def camino_critico(c, retardos: Mapping[str, object] | None = None, comun: object = 1
                   ) -> tuple[Fraction, list[str]]:
    """Mayor tiempo de llegada a una salida del componente y su camino (de una entrada a la
    salida), con un retardo por tipo de puerta (``retardos``) o el común; las salidas,
    entradas, constantes y biestables no suman. Es la cota del análisis de tiempos: todos
    los caminos cuentan."""
    from academic_core.domain.digital.msi import _orden

    def r_de(t):
        v = (retardos or {}).get(t, comun)
        if isinstance(v, bool) or Fraction(v) < 0:
            raise _bad(_m("dd.msi_retardos.retardo_no_valido", t=_v(t)))
        return Fraction(v)
    llega: dict[str, Fraction] = {}
    previo: dict[str, str | None] = {}
    for eid, e in c.elements.items():
        if e["type"] not in ("AND", "OR", "XOR", "NAND", "NOR", "XNOR", "NOT", "OUTPUT"):
            llega[eid] = Fraction(0)
            previo[eid] = None
    for eid, t, ins in _orden(c):
        mejor = max(ins, key=lambda i: llega[i])
        llega[eid] = llega[mejor] + (0 if t == "OUTPUT" else r_de(t))
        previo[eid] = mejor
    outs = [i for p in c.salidas for i in c.bits(p.nombre)]
    fin = max(outs, key=lambda i: llega[i])
    camino = [fin]
    while previo[camino[-1]] is not None:
        camino.append(previo[camino[-1]])
    return llega[fin], camino[::-1]
