# SPDX-License-Identifier: MIT
"""Máquinas de estados finitos (§8.3): Moore y Mealy, síncronas y deterministas.

Modelo:

- ``entradas`` son bits con nombre; una **combinación** es un entero con la primera entrada
  como bit de más peso (``"10"`` con entradas (A, B) es A = 1, B = 0). Sin entradas hay una
  sola combinación (0).
- ``siguiente[(estado, combinación)]`` es el estado tras el flanco. La máquina es completa
  y determinista por construcción: :func:`desde_arcos` **rechaza** un diagrama mal formado
  (arcos que se solapan o que no cubren todas las combinaciones) y :func:`diagnosticar`
  dice por qué, sin lanzar.
- Moore: ``salida[estado]``; Mealy: ``salida[(estado, combinación)]``. Una salida es una
  cadena de bits, una por nombre de ``salidas``.

Minimización (dos métodos que no comparten código):

- :func:`minimizar` — refinamiento de particiones (Moore 1956): P0 agrupa por salida; cada
  ronda separa los estados cuyos siguientes caen en clases distintas; para cuando no cambia.
- :func:`tabla_implicacion` — la tabla de pares de los libros: X inicial donde las salidas
  difieren, condiciones (pares de siguientes) en el resto y rondas de marcado hasta que no
  cambia; los pares sin X son equivalentes.

Equivalencia: :func:`distinguir` recorre en anchura la máquina producto y devuelve la
secuencia de entradas **más corta** (y la primera en orden de combinaciones) que da salidas
distintas, o ``None``.
"""

from __future__ import annotations

import math
import re
import sys
from collections import deque
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field

from academic_core.domain.digital.mensajes import Compuesto, con_detalle, registrar
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import error as _err
from academic_core.domain.digital.mensajes import m as _m
from academic_core.errors import ValidationError

from . import _distinguir_extraido as _X

#: textos de las máquinas de estados (DL-13 corte 20)
TEXTOS = {
    "fsm.e.nombre": "{que} «{x}» no es un nombre válido (1–32 letras, cifras o _.'+-)",
    "fsm.e.bits": "{que} «{s}» tiene que tener {n} símbolos 0 o 1",
    "fsm.e.bits_guiones": "{que} «{s}» tiene que tener {n} símbolos 0, 1 o -",
    "fsm.que.entrada": "la entrada",
    "fsm.que.salida": "la salida",
    "fsm.que.estado": "el estado",
    "fsm.que.inicial": "el estado inicial",
    "fsm.que.condicion": "la condición",
    "fsm.que.salida_arco": "la salida del arco",
    "fsm.que.salida_de": "la salida de {e}",
    "fsm.e.comb": "combinación de entrada fuera de rango: {x}",
    "fsm.e.tipo": "tipo desconocido {x}: moore o mealy",
    "fsm.e.repetidas_entradas": "hay entradas repetidas",
    "fsm.e.repetidas_salidas": "hay salidas repetidas",
    "fsm.e.repetidas_estados": "hay estados repetidos",   # antes «repetidas» (errata)
    "fsm.e.max_entradas": "como mucho {n} entradas",
    "fsm.e.sin_estados": "hace falta al menos un estado",
    "fsm.e.max_estados": "como mucho {n} estados",
    "fsm.e.inicial": "el estado inicial «{e}» no está entre los estados",
    "fsm.e.arco": "arco con un estado desconocido: {o} → {d}",
    "fsm.d.falta": "{e}: ningún arco para la entrada {c} (no exhaustivo)",
    "fsm.d.solape": "{e}: {n} arcos para la entrada {c} (→ {lista}; no excluyentes)",
    "fsm.d.sin_salida": "{e}: salida sin definir",
    "fsm.d.sin_salida_arco": "{e}: salida sin definir en el arco {cond}",
    "fsm.d.inalcanzable": "{e}: inalcanzable desde {i} (aviso)",
    "fsm.e.mal_formado": "diagrama mal formado: {lista}",
    "fsm.e.fila": "la fila de {e} tiene que tener {n} siguientes",
    "fsm.e.fila_salida": "la salida de {e} tiene que tener {n} valores",
    "fsm.e.estado": "estado desconocido «{e}»",
    "fsm.p.p0": "P0 (por salida): {p}",
    "fsm.p.fin": "P{k} = P{j}: no cambia, fin",
    "fsm.p.pk": "P{k}: {p}",
    "fsm.p.x0": "X inicial (salidas distintas): {lista}",
    "fsm.p.ninguno": "ninguno",
    "fsm.p.ronda_fin": "ronda {k}: nada nuevo, fin",
    "fsm.p.ronda": "ronda {k}: X en {lista}",
    "fsm.p.equivalentes": "equivalentes: {lista}",
    "fsm.e.dimensiones": "las dos máquinas tienen que tener el mismo número de entradas y salidas",
    "fsm.e.partida": "estado de partida desconocido",
    "fsm.e.mealy_entrada": "en Mealy hace falta al menos una entrada",
    "fsm.e.solo_moore": "solo para Moore",
    "fsm.e.longitud": "longitud fuera de rango (como mucho 2^16 secuencias)",
    "fsm.e.n_estados": "el número de estados tiene que ser un entero ≥ 1",
    "fsm.e.enteros": "hacen falta enteros ≥ 1",
    "fsm.e.enteros0": "bits, entradas y salidas tienen que ser enteros ≥ 0",
    "fsm.e.composicion": "las salidas de la primera tienen que ser tantas como las entradas de "
                         "la segunda",
    "fsm.e.demasiados": "demasiados estados en la composición",
    "fsm.e.chocan": "los nombres compuestos chocan (acórtalos)",
    # añadidas con el convertidor (DL-13 corte 21)
    "fsm.a.respuesta_distinguir_no_confirma": "la respuesta de distinguir no se confirma (error interno)",
    "fsm.a.busqueda_distinguir_no_termino": "la búsqueda de distinguir no terminó (error interno)",
}
registrar(TEXTOS)

TIPOS = ("moore", "mealy")
MAX_ESTADOS = 4096
MAX_ENTRADAS = 12
_NOMBRE = re.compile(r"[A-Za-z0-9_.'+-]{1,32}\Z")


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_FSM: {msg}"), msg)


def _nombre(x, que: str) -> str:
    s = str(x).strip()
    if not _NOMBRE.match(s):
        raise _bad(_m("fsm.e.nombre", que=que, x=_campo(x)))
    return s


def _bits(s, n: int, que: str, guiones: bool = False) -> str:
    s = str(s).replace(" ", "")
    ok = "01-" if guiones else "01"
    if len(s) != n or any(c not in ok for c in s):
        raise _bad(_m("fsm.e.bits_guiones" if guiones else "fsm.e.bits", que=que, s=s, n=n))
    return s


@dataclass
class FSM:
    tipo: str
    entradas: tuple[str, ...]
    salidas: tuple[str, ...]
    estados: tuple[str, ...]
    inicial: str
    siguiente: dict = field(repr=False)
    salida: dict = field(repr=False)

    @property
    def n_comb(self) -> int:
        return 1 << len(self.entradas)

    def combinacion(self, x) -> int:
        """Entero de una combinación dada como entero o como cadena de bits."""
        if isinstance(x, str):
            return int(_bits(x, len(self.entradas), _m("fsm.que.entrada")), 2) if self.entradas else 0
        if isinstance(x, bool) or not isinstance(x, int) or not 0 <= x < self.n_comb:
            raise _bad(_m("fsm.e.comb", x=_campo(x, repr)))
        return x

    def texto_comb(self, c: int) -> str:
        n = len(self.entradas)
        return format(c, f"0{n}b") if n else "—"

    def sal(self, estado: str, comb: int) -> str:
        return self.salida[estado] if self.tipo == "moore" else self.salida[(estado, comb)]

    def firma_salida(self, estado: str) -> tuple:
        if self.tipo == "moore":
            return (self.salida[estado],)
        return tuple(self.salida[(estado, c)] for c in range(self.n_comb))


@dataclass(frozen=True)
class Arco:
    origen: str
    condicion: str            # patrón con 0/1/- sobre las entradas
    destino: str
    salida: str | None = None  # Mealy


@dataclass
class Diagnostico:
    bien_formada: bool
    solapes: list = field(default_factory=list)    # (estado, comb, destinos)
    faltan: list = field(default_factory=list)     # (estado, comb)
    inalcanzables: tuple = ()
    sin_salida_definida: list = field(default_factory=list)
    mensajes: list = field(default_factory=list)


def _patron_cubre(patron: str, comb: int, n: int) -> bool:
    for k, ch in enumerate(patron):
        b = (comb >> (n - 1 - k)) & 1
        if ch != "-" and int(ch) != b:
            return False
    return True


def _cabecera(tipo, entradas, salidas, estados, inicial):
    tipo = str(tipo).lower()
    if tipo not in TIPOS:
        raise _bad(_m("fsm.e.tipo", x=_campo(tipo, repr)))
    entradas = tuple(_nombre(e, _m("fsm.que.entrada")) for e in entradas)
    salidas = tuple(_nombre(s, _m("fsm.que.salida")) for s in salidas)
    estados = tuple(_nombre(e, _m("fsm.que.estado")) for e in estados)
    for que, xs in (("entradas", entradas), ("salidas", salidas), ("estados", estados)):
        if len(set(xs)) != len(xs):
            raise _bad(_m(f"fsm.e.repetidas_{que}"))
    if len(entradas) > MAX_ENTRADAS:
        raise _bad(_m("fsm.e.max_entradas", n=MAX_ENTRADAS))
    if not estados:
        raise _bad(_m("fsm.e.sin_estados"))
    if len(estados) > MAX_ESTADOS:
        raise _bad(_m("fsm.e.max_estados", n=MAX_ESTADOS))
    inicial = _nombre(inicial, _m("fsm.que.inicial"))
    if inicial not in estados:
        raise _bad(_m("fsm.e.inicial", e=inicial))
    return tipo, entradas, salidas, estados, inicial


def diagnosticar(tipo, entradas, salidas, estados, inicial, arcos: Iterable[Arco],
                 salidas_moore: Mapping[str, str] | None = None) -> Diagnostico:
    """¿Está bien formado el diagrama? Arcos de cada estado mutuamente excluyentes y
    colectivamente exhaustivos, salidas definidas. No lanza por eso (sí por nombres o
    patrones inválidos)."""
    tipo, entradas, salidas, estados, inicial = _cabecera(tipo, entradas, salidas, estados,
                                                          inicial)
    n, ns = len(entradas), len(salidas)
    destinos: dict = {(e, c): [] for e in estados for c in range(1 << n)}
    d = Diagnostico(True)
    for a in arcos:
        if a.origen not in estados or a.destino not in estados:
            raise _bad(_m("fsm.e.arco", o=a.origen, d=a.destino))
        pat = _bits(a.condicion, n, _m("fsm.que.condicion"), guiones=True) if n else ""
        if tipo == "mealy":
            if a.salida is None:
                d.sin_salida_definida.append((a.origen, a.condicion))
            else:
                _bits(a.salida, ns, _m("fsm.que.salida_arco"))
        for c in range(1 << n):
            if _patron_cubre(pat, c, n):
                destinos[(a.origen, c)].append((a.destino, a.salida))
    fmt = (lambda c: format(c, f"0{n}b")) if n else (lambda c: "—")
    for (e, c), ds in destinos.items():
        if not ds:
            d.faltan.append((e, c))
            d.mensajes.append(_m("fsm.d.falta", e=e, c=fmt(c)))
        elif len(ds) > 1:
            d.solapes.append((e, c, tuple(x for x, _ in ds)))
            d.mensajes.append(_m("fsm.d.solape", e=e, n=len(ds), c=fmt(c),
                                 lista=", ".join(x for x, _ in ds)))
    if tipo == "moore":
        sm = dict(salidas_moore or {})
        for e in estados:
            if e not in sm:
                d.sin_salida_definida.append((e, None))
            else:
                _bits(sm[e], ns, _m("fsm.que.salida_de", e=e))
    for e, cond in d.sin_salida_definida:
        d.mensajes.append(_m("fsm.d.sin_salida_arco", e=e, cond=cond) if cond
                          else _m("fsm.d.sin_salida", e=e))
    d.bien_formada = not (d.faltan or d.solapes or d.sin_salida_definida)
    if d.bien_formada:
        alc = {inicial}
        pila = [inicial]
        while pila:
            e = pila.pop()
            for c in range(1 << n):
                x = destinos[(e, c)][0][0]
                if x not in alc:
                    alc.add(x)
                    pila.append(x)
        d.inalcanzables = tuple(e for e in estados if e not in alc)
        for e in d.inalcanzables:
            d.mensajes.append(_m("fsm.d.inalcanzable", e=e, i=inicial))
    return d


def desde_arcos(tipo, entradas, salidas, estados, inicial, arcos: Iterable[Arco],
                salidas_moore: Mapping[str, str] | None = None) -> FSM:
    """FSM desde un diagrama; si no está bien formado, ``ValidationError`` con los motivos."""
    arcos = list(arcos)
    d = diagnosticar(tipo, entradas, salidas, estados, inicial, arcos, salidas_moore)
    if not d.bien_formada:
        raise _bad(_m("fsm.e.mal_formado", lista=Compuesto(d.mensajes, "; ")))
    tipo, entradas, salidas, estados, inicial = _cabecera(tipo, entradas, salidas, estados,
                                                          inicial)
    n = len(entradas)
    sig, sal = {}, {}
    for a in arcos:
        pat = a.condicion.replace(" ", "") if n else ""
        for c in range(1 << n):
            if _patron_cubre(pat, c, n):
                sig[(a.origen, c)] = a.destino
                if tipo == "mealy":
                    sal[(a.origen, c)] = a.salida.replace(" ", "")
    if tipo == "moore":
        sal = {e: str(salidas_moore[e]).replace(" ", "") for e in estados}
    return FSM(tipo, entradas, salidas, estados, inicial, sig, sal)


def desde_tabla(tipo, entradas, salidas, estados, inicial,
                siguiente: Mapping[str, Sequence[str]],
                salida: Mapping[str, str | Sequence[str]]) -> FSM:
    """FSM desde la tabla de estados: ``siguiente[e][c]`` y ``salida[e]`` (Moore) o
    ``salida[e][c]`` (Mealy), con c en orden de combinaciones."""
    tipo, entradas, salidas, estados, inicial = _cabecera(tipo, entradas, salidas, estados,
                                                          inicial)
    n = len(entradas)
    arcos = []
    for e in estados:
        fila = list(siguiente.get(e, ()))
        if len(fila) != 1 << n:
            raise _bad(_m("fsm.e.fila", e=e, n=1 << n))
        for c, x in enumerate(fila):
            cond = format(c, f"0{n}b") if n else ""
            s = None
            if tipo == "mealy":
                ss = list(salida.get(e, ()))
                if len(ss) != 1 << n:
                    raise _bad(_m("fsm.e.fila_salida", e=e, n=1 << n))
                s = ss[c]
            arcos.append(Arco(e, cond, x, s))
    return desde_arcos(tipo, entradas, salidas, estados, inicial, arcos,
                       salida if tipo == "moore" else None)


# --- simulación ----------------------------------------------------------------------

@dataclass(frozen=True)
class PasoSim:
    ciclo: int
    estado: str
    entrada: int
    salida: str
    siguiente: str


def simular(m: FSM, secuencia: Iterable, estado: str | None = None) -> tuple[list[PasoSim], str]:
    """Pasos (estado, entrada, salida, siguiente) y el estado final. En Moore la salida de
    cada paso es la del estado actual; la del final es ``m.salida[final]``."""
    e = m.inicial if estado is None else estado
    if e not in m.estados:
        raise _bad(_m("fsm.e.estado", e=e))
    pasos = []
    for k, x in enumerate(secuencia):
        c = m.combinacion(x)
        s = m.siguiente[(e, c)]
        pasos.append(PasoSim(k, e, c, m.sal(e, c), s))
        e = s
    return pasos, e


def alcanzables(m: FSM, desde: Iterable[str] | None = None) -> tuple[str, ...]:
    ini = [m.inicial] if desde is None else list(desde)
    vistos = set(ini)
    cola = deque(ini)
    while cola:
        e = cola.popleft()
        for c in range(m.n_comb):
            x = m.siguiente[(e, c)]
            if x not in vistos:
                vistos.add(x)
                cola.append(x)
    return tuple(e for e in m.estados if e in vistos)


# --- minimización por particiones ----------------------------------------------------

@dataclass
class Minimizacion:
    particiones: list            # lista de listas de bloques (tuplas de estados), P0, P1, …
    clases: tuple                # bloques finales, en orden de su primer estado
    representante: dict          # estado → primer estado de su clase
    reducida: FSM
    pasos: list


def minimizar(m: FSM) -> Minimizacion:
    orden = {e: i for i, e in enumerate(m.estados)}

    def bloques(clase_de):
        agrup: dict = {}
        for e in m.estados:
            agrup.setdefault(clase_de[e], []).append(e)
        return sorted((tuple(b) for b in agrup.values()), key=lambda b: orden[b[0]])

    firma = {e: m.firma_salida(e) for e in m.estados}
    ids: dict = {}
    clase = {e: ids.setdefault(firma[e], len(ids)) for e in m.estados}
    parts = [bloques(clase)]
    pasos = [_m("fsm.p.p0", p=_txt_part(parts[0]))]
    while True:
        claves: dict = {}
        nueva = {}
        for e in m.estados:
            k = (clase[e], tuple(clase[m.siguiente[(e, c)]] for c in range(m.n_comb)))
            nueva[e] = claves.setdefault(k, len(claves))
        p = bloques(nueva)
        if len(p) == len(parts[-1]):
            pasos.append(_m("fsm.p.fin", k=len(parts), j=len(parts) - 1))
            break
        parts.append(p)
        pasos.append(_m("fsm.p.pk", k=len(parts) - 1, p=_txt_part(p)))
        clase = nueva
    finales = parts[-1]
    rep = {e: b[0] for b in finales for e in b}
    estados = tuple(b[0] for b in finales)
    sig = {(r, c): rep[m.siguiente[(r, c)]] for r in estados for c in range(m.n_comb)}
    if m.tipo == "moore":
        sal = {r: m.salida[r] for r in estados}
    else:
        sal = {(r, c): m.salida[(r, c)] for r in estados for c in range(m.n_comb)}
    red = FSM(m.tipo, m.entradas, m.salidas, estados, rep[m.inicial], sig, sal)
    return Minimizacion(parts, tuple(finales), rep, red, pasos)


def _txt_part(p) -> str:
    return " ".join("{" + ", ".join(b) + "}" for b in p)


# --- tabla de implicación ------------------------------------------------------------

@dataclass
class TablaImplicacion:
    pares: tuple                       # (Si, Sj) con i < j en el orden de los estados
    x_inicial: frozenset               # pares con salidas distintas
    condiciones: dict                  # par → tupla de (siguiente de Si, siguiente de Sj) por comb
    rondas: list                       # pares marcados en cada ronda (la 0 es x_inicial)
    marcados: frozenset
    equivalentes: tuple                # pares sin marcar
    pasos: list


def tabla_implicacion(m: FSM) -> TablaImplicacion:
    est = m.estados
    pares = tuple((est[i], est[j]) for j in range(len(est)) for i in range(j))
    pos = {e: i for i, e in enumerate(est)}

    def norm(a, b):
        return (a, b) if pos[a] < pos[b] else (b, a)

    x0 = frozenset(p for p in pares if m.firma_salida(p[0]) != m.firma_salida(p[1]))
    cond = {p: tuple((m.siguiente[(p[0], c)], m.siguiente[(p[1], c)]) for c in range(m.n_comb))
            for p in pares if p not in x0}
    pasos = [_m("fsm.p.x0", lista=", ".join("(" + ",".join(p) + ")"
                                         for p in sorted(x0, key=pares.index))
                or _m("fsm.p.ninguno"))]
    marcados = set(x0)
    rondas = [frozenset(x0)]
    while True:
        nuevos = set()
        for p, cs in cond.items():
            if p in marcados:
                continue
            for a, b in cs:
                if a != b and norm(a, b) in marcados:
                    nuevos.add(p)
                    break
        if not nuevos:
            pasos.append(_m("fsm.p.ronda_fin", k=len(rondas)))
            break
        marcados |= nuevos
        rondas.append(frozenset(nuevos))
        pasos.append(_m("fsm.p.ronda", k=len(rondas) - 1,
                        lista=", ".join("(" + ",".join(p) + ")" for p in pares if p in nuevos)))
    eq = tuple(p for p in pares if p not in marcados)
    pasos.append(_m("fsm.p.equivalentes",
                    lista=", ".join("(" + ",".join(p) + ")" for p in eq) or _m("fsm.p.ninguno")))
    return TablaImplicacion(pares, x0, cond, rondas, frozenset(marcados), eq, pasos)


def clases_desde_pares(estados: Sequence[str], pares_eq: Iterable[tuple[str, str]]) -> tuple:
    """Clases de equivalencia (cierre) a partir de pares equivalentes."""
    padre = {e: e for e in estados}

    def raiz(x):
        while padre[x] != x:
            padre[x] = padre[padre[x]]
            x = padre[x]
        return x

    for a, b in pares_eq:
        ra, rb = raiz(a), raiz(b)
        if ra != rb:
            padre[rb] = ra
    grupos: dict = {}
    for e in estados:
        grupos.setdefault(raiz(e), []).append(e)
    orden = {e: i for i, e in enumerate(estados)}
    return tuple(sorted((tuple(g) for g in grupos.values()), key=lambda g: orden[g[0]]))


# --- equivalencia --------------------------------------------------------------------

def _compatibles(a: FSM, b: FSM) -> None:
    if len(a.entradas) != len(b.entradas) or len(a.salidas) != len(b.salidas):
        raise _bad(_m("fsm.e.dimensiones"))


def distinguir(a: FSM, b: FSM, ea: str | None = None, eb: str | None = None) -> list[int] | None:
    """Secuencia más corta que distingue (a desde ea) de (b desde eb), o ``None``.

    Moore: se comparan las salidas de los estados alcanzados (también el de partida, con
    la secuencia vacía). Mealy (o mezcla): las salidas de cada paso.

    Cada respuesta se comprueba antes de devolverla con :func:`verificar_distincion` (otro
    código, sin la búsqueda): ``None`` con un conjunto de pares cerrado por las transiciones
    y con salidas iguales (prueba por inducción de que ninguna secuencia distingue); una
    secuencia, simulándola y con las capas de pares alcanzables por secuencias más cortas
    (prueba de que es la más corta). Si la comprobación falla, error (falla cerrado).

    Búsqueda, comprobador y especificación están demostrados en Coq
    (``formal/coq/Distinguir.v``) y el código que se ejecuta es la extracción de esas
    definiciones (``_distinguir_extraido``): la comprobación no falla nunca y la respuesta es
    la de la definición de libro. Base de confianza restante: ``formal/README.md``."""
    cx, pares = _distinguir_bfs(a, b, ea, eb)
    ea = a.inicial if ea is None else ea
    eb = b.inicial if eb is None else eb
    if not verificar_distincion(a, b, ea, eb, cx, pares):
        raise _err(ValidationError, "INTERNAL_FSM", _m("fsm.a.respuesta_distinguir_no_confirma"))
    return cx


def _distinguir_bfs(a: FSM, b: FSM, ea, eb):
    """Búsqueda en anchura por capas sobre la máquina producto: **es la extracción** de
    ``bfs`` de ``formal/coq/Distinguir.v`` (``_distinguir_extraido``), donde está demostrado
    que termina, que su secuencia distingue y es de las más cortas y que, si no hay ninguna,
    devuelve exactamente los pares alcanzables. Aquí solo se valida la entrada y se pasan las
    máquinas a tablas y el resultado a nombres (:func:`_a_tablas`)."""
    _compatibles(a, b)
    ea = a.inicial if ea is None else ea
    eb = b.inicial if eb is None else eb
    if ea not in a.estados or eb not in b.estados:
        raise _bad(_m("fsm.e.partida"))
    comun, pa, pb = _a_tablas(a, b)
    r = _ejecuta(_X.tabla_bfs, *comun, _nat(len(a.estados)), _nat(len(b.estados)),
                 ("Pair", _nat(pa[ea]), _nat(pb[eb])))
    if r[0] == "BSeq":
        return [_de_nat(c) for c in _de_lista(r[1])], None
    if r[0] == "BEq":
        return None, frozenset((a.estados[_de_nat(e[1][1])], b.estados[_de_nat(e[1][2])])
                               for e in _de_lista(r[1]))
    # imposible (bfs_termina); si pasara, falla cerrado
    raise _err(ValidationError, "INTERNAL_FSM", _m("fsm.a.busqueda_distinguir_no_termino"))


# --- puente con el código extraído de Coq --------------------------------------------
# Lo único escrito a mano entre la demostración y el resultado: pasar de FSM a tablas de
# enteros (índices de estado en el orden de ``estados``; cada salida distinta, un entero
# distinto) y de enteros de Python a los naturales de Coq (tuplas), y vuelta.

def _nat(k: int):
    r = ("O",)
    for _ in range(k):
        r = ("S", r)
    return r


def _de_nat(t) -> int:
    k = 0
    while t[0] == "S":
        k, t = k + 1, t[1]
    return k


def _lista(xs):
    r = ("Nil",)
    for x in reversed(list(xs)):
        r = ("Cons", x, r)
    return r


def _de_lista(t) -> list:
    out = []
    while t[0] == "Cons":
        out.append(t[1])
        t = t[2]
    return out


def _a_tablas(a: FSM, b: FSM):
    n = a.n_comb
    ids: dict = {}

    def i(v):
        return ids.setdefault(v, len(ids))

    def tab(m):
        pos = {e: k for k, e in enumerate(m.estados)}
        d = [pos[m.siguiente[(e, c)]] for e in m.estados for c in range(n)]
        mo = [i(m.salida[e]) if m.tipo == "moore" else 0 for e in m.estados]
        st = [i(m.sal(e, c)) for e in m.estados for c in range(n)]
        return d, mo, st, pos
    (dA, mA, sA, pa), (dB, mB, sB, pb) = tab(a), tab(b)
    moore = ("True",) if a.tipo == b.tipo == "moore" else ("False",)
    comun = [_nat(n), moore] + [_lista(_nat(x) for x in t) for t in (dA, dB, mA, mB, sA, sB)]
    return comun, pa, pb


def _ejecuta(f, *args):
    """``f(a1)(a2)…``: el código extraído es recursivo (una llamada por elemento de lista o
    por unidad de un natural), así que se sube el límite de recursión mientras corre."""
    viejo = sys.getrecursionlimit()
    sys.setrecursionlimit(max(viejo, 1_000_000))
    try:
        r = f
        for x in args:
            r = r(x)
        return r
    finally:
        sys.setrecursionlimit(viejo)


# Demostración de :func:`verificar_distincion` (corrección y completitud).
#
# Notación: δ*(e, s) el estado tras la secuencia s; «s distingue» si, en Moore (las dos
# máquinas), las salidas de δa*(ea, s) y δb*(eb, s) difieren, y en Mealy o mezcla, si s no es
# vacía y la salida del último paso (desde el estado anterior, con la última entrada) difiere.
#
# 1. Rama «equivalentes» (cx None). Si se acepta P: (ea, eb) ∈ P, P es cerrado por las
#    transiciones y en cada par las salidas coinciden. Por inducción sobre |s|, el par
#    (δa*(ea, s), δb*(eb, s)) está en P para toda s; en Moore sus salidas coinciden, y en Mealy
#    el par anterior al último paso está en P y la salida de ese paso coincide. Ninguna s
#    distingue: **correcta**. Completitud: si ninguna s distingue, el conjunto R de pares
#    alcanzables desde (ea, eb) contiene el inicial, es cerrado, y en cada par de R las
#    salidas coinciden (si no, la secuencia que lo alcanza —más una entrada, en Mealy—
#    distinguiría): R se acepta (es el que da la búsqueda).
# 2. Rama «secuencia». Las capas L0 = {(ea, eb)}, L(k+1) = sucesores de Lk son exactamente los
#    pares alcanzados por las secuencias de longitud k (inducción). Si se acepta cx: en Moore,
#    toda capa Lk con k < |cx| tiene salidas iguales, así que ninguna secuencia de longitud
#    < |cx| distingue; en Mealy, las capas Lk con k < |cx| − 1 tienen iguales las salidas de
#    todas las entradas, así que ninguna secuencia de longitud ≤ |cx| − 1 distingue; y la
#    simulación final ve la diferencia: cx distingue y es de las más cortas. Completitud: si
#    s distingue y es de longitud mínima m, ninguna capa anterior tiene diferencias (si no,
#    habría una secuencia más corta), así que s se acepta. Es decir:
#    acepta(s) ⇔ s distingue ∧ |s| = m.
#
# La comprobación exhaustiva en un alcance finito (todas las máquinas de 1 y 2 estados, 0 y 1
# bits de entrada, 1 bit de salida, Moore, Mealy y mezcla; todos los conjuntos de pares y
# todas las secuencias hasta |Qa|·|Qb|) está en ``tests/test_dl8b_distinguir_exhaustivo.py``.
# Demostración mecanizada (Coq 8.18, sin cota de tamaño): ``formal/coq/Distinguir.v``, con la
# especificación igualada a la de libro (misma sucesión de salidas con toda sucesión de
# entradas). El comprobador y la búsqueda que se ejecutan **son la extracción** de esas
# definiciones (``tools/coq_a_python.py`` → ``_distinguir_extraido.py``); lo que queda sin
# demostrar (núcleo y extracción de Coq, traductor, este puente, CPython) y cómo se contrasta
# está en ``formal/README.md`` y ``tests/test_dl8b_distinguir_coq.py``.


def verificar_distincion(a: FSM, b: FSM, ea: str, eb: str, cx, pares) -> bool:
    """Comprueba una respuesta de :func:`distinguir` sin repetir la búsqueda: **es la
    extracción** de ``check_none``/``check_seq`` de ``formal/coq/Distinguir.v``.

    - ``cx`` None: ``pares`` contiene (ea, eb), está cerrado por las transiciones y en cada
      par las salidas coinciden. Entonces ninguna secuencia distingue.
    - ``cx`` secuencia: al simularla, las salidas difieren en el último paso, y ninguna
      secuencia más corta distingue.

    Aquí solo se rechaza lo que no se puede pasar a Coq (estados desconocidos, símbolos que no
    son enteros o fuera de rango: ``False``, como haría el comprobador)."""
    comun, pa, pb = _a_tablas(a, b)
    if ea not in pa or eb not in pb:
        return False
    p0 = ("Pair", _nat(pa[ea]), _nat(pb[eb]))
    if cx is None:
        if pares is None:
            return False
        try:
            ps = [("Pair", _nat(pa[x]), _nat(pb[y])) for x, y in pares]
        except (KeyError, TypeError, ValueError):
            return False
        r = _ejecuta(_X.tabla_check_none, *comun, _nat(len(a.estados)), _nat(len(b.estados)),
                     p0, _lista(ps))
        return r == ("True",)
    if any(not isinstance(c, int) or not 0 <= c < a.n_comb for c in cx):
        return False
    r = _ejecuta(_X.tabla_check_seq, *comun, p0, _lista(_nat(c) for c in cx))
    return r == ("True",)


def equivalentes(a: FSM, b: FSM) -> bool:
    return distinguir(a, b) is None


# --- preguntas de diagrama -----------------------------------------------------------

def estados_previos(m: FSM, secuencia: Sequence, salida_final: str) -> tuple[str, ...]:
    """Estados desde los que, tras ``secuencia``, la máquina (Moore) muestra
    ``salida_final``; en Mealy, la salida del último paso."""
    if not secuencia and m.tipo == "mealy":
        raise _bad(_m("fsm.e.mealy_entrada"))
    out = []
    for e in m.estados:
        pasos, fin = simular(m, secuencia, e)
        s = m.salida[fin] if m.tipo == "moore" else pasos[-1].salida
        if s == salida_final:
            out.append(e)
    return tuple(out)


def secuencias_desde_cualquier_estado(m: FSM, longitud: int, salida_final: str) -> list[str]:
    """Secuencias de ``longitud`` entradas que, **desde cualquier estado**, dejan la
    salida (Moore) en ``salida_final`` (p. ej. la combinación de una cerradura)."""
    if m.tipo != "moore":
        raise _bad(_m("fsm.e.solo_moore"))
    if not 0 <= longitud <= 12 or longitud * len(m.entradas) > 16:
        raise _bad(_m("fsm.e.longitud"))
    out = []
    n = len(m.entradas)
    for k in range(m.n_comb ** longitud):
        seq = [(k >> (n * (longitud - 1 - i))) & (m.n_comb - 1) for i in range(longitud)]
        if all(m.salida[simular(m, seq, e)[1]] == salida_final for e in m.estados):
            out.append(" ".join(m.texto_comb(c) for c in seq))
    return out


# --- dimensionado y composición ------------------------------------------------------

def bits_estado(n_estados: int) -> int:
    """Biestables mínimos para ``n_estados`` (codificación binaria; 1 estado → 0 bits)."""
    if isinstance(n_estados, bool) or not isinstance(n_estados, int) or n_estados < 1:
        raise _bad(_m("fsm.e.n_estados"))
    return (n_estados - 1).bit_length()


def cota_estados(componentes: Iterable[int]) -> int:
    """Cota superior de estados de una máquina hecha de varias interconectadas: el
    producto (cada una puede estar en cualquiera de los suyos)."""
    xs = list(componentes)
    if not xs or any(isinstance(x, bool) or not isinstance(x, int) or x < 1 for x in xs):
        raise _bad(_m("fsm.e.enteros"))
    return math.prod(xs)


def tamano_rom(bits: int, n_entradas: int, n_salidas: int) -> tuple[int, int, int]:
    """(posiciones, anchura, bits totales) de la ROM de una FSM con registro de estado:
    dirección = estado + entradas; dato = siguiente estado + salidas."""
    for v in (bits, n_entradas, n_salidas):
        if isinstance(v, bool) or not isinstance(v, int) or v < 0:
            raise _bad(_m("fsm.e.enteros0"))
    pos = 1 << (bits + n_entradas)
    ancho = bits + n_salidas
    return pos, ancho, pos * ancho


def serie(a: FSM, b: FSM) -> FSM:
    """La salida de ``a`` alimenta la entrada de ``b``; solo los estados alcanzables desde
    (inicial_a, inicial_b). Moore si las dos lo son; si no, Mealy."""
    if len(a.salidas) != len(b.entradas):
        raise _bad(_m("fsm.e.composicion"))
    tipo = "moore" if a.tipo == b.tipo == "moore" else "mealy"
    ini = (a.inicial, b.inicial)
    vistos = [ini]
    idx = {ini: 0}
    sig = {}
    sal = {}

    def nom(p):
        return f"{p[0]}.{p[1]}"[:32]

    i = 0
    while i < len(vistos):
        x, y = vistos[i]
        i += 1
        for c in range(a.n_comb):
            oa = int(a.sal(x, c), 2) if a.salidas else 0
            nxt = (a.siguiente[(x, c)], b.siguiente[(y, oa)])
            if nxt not in idx:
                idx[nxt] = len(vistos)
                vistos.append(nxt)
                if len(vistos) > MAX_ESTADOS:
                    raise _bad(_m("fsm.e.demasiados"))
            sig[(nom((x, y)), c)] = nom(nxt)
            if tipo == "mealy":
                sal[(nom((x, y)), c)] = b.sal(y, oa)
        if tipo == "moore":
            sal[nom((x, y))] = b.salida[y]
    estados = tuple(nom(p) for p in vistos)
    if len(set(estados)) != len(estados):
        raise _bad(_m("fsm.e.chocan"))
    return FSM(tipo, a.entradas, b.salidas, estados, nom(ini), sig, sal)
