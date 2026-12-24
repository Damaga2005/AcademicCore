# SPDX-License-Identifier: MIT
"""Circuitos asíncronos en **modo fundamental** (DL-14 corte 1, §22.3-A).

Modelo (el de los libros: Mano, cap. 9; Roth, cap. 23–26):

- Un circuito tiene entradas ``x`` y variables de estado ``y`` (secundarias). La parte
  combinacional es ideal y cada variable tiene un **retardo concentrado**: ``Y = f(x, y)`` es
  su excitación y ``y`` toma el valor de ``Y`` al cabo de un tiempo desconocido, distinto para
  cada variable. Un **estado total** ``(y, x)`` es **estable** si ``Y = y``.
- Modo fundamental: las entradas cambian de una en una y solo con el circuito estable.
- **Carreras** (:func:`destinos`): con la entrada fija, desde ``y`` puede cambiar
  cualquier subconjunto no vacío de las variables excitadas (``Y_i ≠ y_i``), en cualquier
  orden y con cualquier retardo (modelo «multiple winner»: también varias a la vez). Los
  **destinos** son los finales a los que se puede llegar: un estado estable o un ciclo sin
  salida (oscilación). Más de un destino es una carrera **crítica**; dos o más variables
  excitadas con un solo destino estable, una carrera **no crítica**.

Además, sobre una **tabla de flujo** (estados con nombre, una columna por combinación de
entrada, siguiente y salidas con «-» para lo no especificado):

- :func:`reducir`: estados compatibles (tabla de implicación con indiferencias), compatibles
  máximos y la **cubierta cerrada mínima** por búsqueda exacta (se dan todas las mínimas);
- :func:`asignar`: asignación binaria **sin carreras** con el mínimo de variables: cada
  transición cambia una variable cada vez, pasando si hace falta por códigos libres o por
  filas cuya entrada en esa columna no está especificada (ciclos); se comprueba después con
  :func:`destinos` (:func:`verificar_asignacion`);
- :func:`riesgos_esenciales`: prueba de Unger (un cambio de entrada frente a tres);
- :func:`ecuaciones`: excitación de cada variable (QM; con ``sin_riesgos`` la cubierta mínima
  que cubre cada par de unos adyacentes, sin riesgos estáticos de 1) y de las salidas, y
  :func:`excitacion_sr` para realizarlo con latches SR (``S·R = 0`` comprobado).

Límites: como mucho :data:`MAX_ENTRADAS` entradas, :data:`MAX_VARIABLES` variables y
:data:`MAX_ESTADOS` estados; la asignación busca hasta :data:`MAX_BITS` bits solo con pasos
de una variable (no usa carreras no críticas a propósito ni divide estados); los retardos de
las puertas y de los cables (riesgos dentro de la parte combinacional) no están en el modelo
de carreras: para eso, :func:`ecuaciones` con ``sin_riesgos`` y ``digital2.carreras``.
"""

from __future__ import annotations

import itertools
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from academic_core.domain.digital.boolean.expr import (
    BoolExpr,
    Const,
    Not,
    Var,
    and_,
    evaluate,
    or_,
    variables,
)
from academic_core.domain.digital.boolean.parse import parse_expr
from academic_core.domain.digital.boolean.qm import (
    Implicante,
    primos_de,
    quine_mccluskey,
)
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import con_detalle, detalle, registrar
from academic_core.domain.digital.mensajes import m as _m
from academic_core.errors import ValidationError

#: textos (DL-14 corte 1)
TEXTOS = {
    "fund.e.nombre": "«{x}» no es un nombre válido (una letra y, si acaso, cifras)",
    "fund.e.repetidos": "hay nombres repetidos",
    "fund.e.max_entradas": "como mucho {n} entradas",
    "fund.e.max_variables": "como mucho {n} variables de estado",
    "fund.e.max_estados": "como mucho {n} estados",
    "fund.e.sin_variables": "hace falta al menos una variable de estado",
    "fund.e.sin_estados": "hace falta al menos un estado",
    "fund.e.ecuacion": "la ecuación de {y}: {msg}",
    "fund.e.falta_ecuacion": "falta la ecuación de {y}",
    "fund.e.sobra_ecuacion": "{y} no es una variable de estado",
    "fund.e.raras": "la ecuación de {y} usa nombres que no son entradas ni variables: {lista}",
    "fund.e.columnas": "las columnas tienen que ser las {n} combinaciones de {k} bits, sin repetir",
    "fund.e.fila": "la fila {e} tiene {n} casillas; se esperaban {k}",
    "fund.e.casilla": "casilla «{c}» de la fila {e}: se espera «estado» o «estado, salidas»",
    "fund.e.destino": "la fila {e} va a «{d}», que no es un estado",
    "fund.e.bits_salida": "las salidas de la casilla «{c}» de la fila {e} tienen que ser {n} símbolos 0, 1 o -",
    "fund.e.latch": "tipo de latch desconocido «{x}»: NOR o NAND",
    "fund.e.bits": "{n} bits está fuera del rango 1–{k}",
    "fund.e.asignacion": "la asignación tiene que dar un código distinto de {k} bits a cada estado",
}
registrar(TEXTOS)

MAX_ENTRADAS = 6
MAX_VARIABLES = 6
MAX_ESTADOS = 12
MAX_BITS = 4
#: tope de nodos de la búsqueda de la cubierta cerrada mínima
MAX_NODOS_CUBIERTA = 200_000


def _bad(msg) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_ASYNC: {msg}"), msg)


def _nombre(x) -> str:
    s = str(x).strip()
    if not (1 <= len(s) <= 8 and s[0].isalpha() and s.isalnum() and s.isascii()):
        raise _bad(_m("fund.e.nombre", x=_campo(s)))
    return s


def _pop(v: int) -> int:
    return v.bit_count()


# -- 1. excitación: ecuaciones Y = f(x, y) ----------------------------------------------------

@dataclass(frozen=True)
class Excitacion:
    """Entradas, variables de estado (de más peso la primera) y la excitación de cada una;
    salidas opcionales (expresiones sobre entradas y variables)."""

    entradas: tuple[str, ...]
    variables: tuple[str, ...]
    ecuaciones: tuple[BoolExpr, ...]
    salidas: tuple[tuple[str, BoolExpr], ...] = ()

    def env(self, codigo: int, comb: int) -> dict[str, int]:
        k, n = len(self.variables), len(self.entradas)
        e = {v: (codigo >> (k - 1 - i)) & 1 for i, v in enumerate(self.variables)}
        e.update({x: (comb >> (n - 1 - i)) & 1 for i, x in enumerate(self.entradas)})
        return e

    def siguiente(self, codigo: int, comb: int) -> int:
        e = self.env(codigo, comb)
        out = 0
        for f in self.ecuaciones:
            out = (out << 1) | evaluate(f, e)
        return out

    def salida(self, codigo: int, comb: int) -> str:
        e = self.env(codigo, comb)
        return "".join(str(evaluate(f, e)) for _n, f in self.salidas)

    def codigo_texto(self, codigo: int) -> str:
        return format(codigo, f"0{len(self.variables)}b")


def _expr(x, y: str) -> BoolExpr:
    if isinstance(x, BoolExpr):
        return x
    try:
        return parse_expr(str(x))
    except ValidationError as exc:
        raise _bad(_m("fund.e.ecuacion", y=y, msg=detalle(exc))) from None


def _cabecera(entradas, variables_) -> tuple[tuple[str, ...], tuple[str, ...]]:
    ent = tuple(_nombre(e) for e in entradas)
    var = tuple(_nombre(v) for v in variables_)
    if len(ent) > MAX_ENTRADAS:
        raise _bad(_m("fund.e.max_entradas", n=MAX_ENTRADAS))
    if not var:
        raise _bad(_m("fund.e.sin_variables"))
    if len(var) > MAX_VARIABLES:
        raise _bad(_m("fund.e.max_variables", n=MAX_VARIABLES))
    if len(set(ent + var)) != len(ent) + len(var):
        raise _bad(_m("fund.e.repetidos"))
    return ent, var


def excitacion(entradas: Sequence[str], variables_: Sequence[str], ecuaciones: Mapping[str, object],
               salidas: Mapping[str, object] | None = None) -> Excitacion:
    """``ecuaciones[y]`` es la excitación ``Y`` de la variable ``y`` (texto o ``BoolExpr``)."""
    ent, var = _cabecera(entradas, variables_)
    for y in ecuaciones:
        if y not in var:
            raise _bad(_m("fund.e.sobra_ecuacion", y=_campo(y)))
    conocidas = set(ent) | set(var)
    fs = []
    for y in var:
        if y not in ecuaciones:
            raise _bad(_m("fund.e.falta_ecuacion", y=y))
        f = _expr(ecuaciones[y], y)
        raras = set(variables(f)) - conocidas
        if raras:
            raise _bad(_m("fund.e.raras", y=y, lista=", ".join(sorted(raras))))
        fs.append(f)
    sal = []
    for n, x in (salidas or {}).items():
        f = _expr(x, str(n))
        raras = set(variables(f)) - conocidas
        if raras:
            raise _bad(_m("fund.e.raras", y=_campo(n), lista=", ".join(sorted(raras))))
        sal.append((_nombre(n), f))
    return Excitacion(ent, var, tuple(fs), tuple(sal))


#: tipos de latch: ``NOR`` (S y R activas a 1, ``Y = S + R'·y``, prohibido ``S·R``) y
#: ``NAND`` (S' y R' activas a 0 escritas como S y R del libro, ``Y = S' + R·y``,
#: prohibido ``S'·R'``)
LATCHES = ("NOR", "NAND")


@dataclass(frozen=True)
class Prohibida:
    """Estado total en que un latch recibe la combinación prohibida."""

    variable: str
    codigo: int
    comb: int


def desde_latches(entradas: Sequence[str], latches: Mapping[str, tuple[object, object]],
                  tipo: str = "NOR", salidas: Mapping[str, object] | None = None
                  ) -> tuple[Excitacion, tuple[Prohibida, ...]]:
    """Análisis de un circuito con latches SR: ``latches[y] = (S, R)`` (expresiones sobre
    entradas y variables). Da la excitación ``Y = S + R'·y`` (NOR) o ``Y = S' + R·y`` (NAND,
    con S y R las entradas activas a 0) y los estados totales que violan ``S·R = 0`` (NOR) o
    ``S'·R' = 0`` (NAND)."""
    t = str(tipo).upper()
    if t not in LATCHES:
        raise _bad(_m("fund.e.latch", x=_campo(tipo)))
    ent, var = _cabecera(entradas, list(latches))
    sr = {}
    ecs = {}
    conocidas = set(ent) | set(var)
    for y in var:
        s, r = (_expr(v, y) for v in latches[y])
        for f in (s, r):
            raras = set(variables(f)) - conocidas
            if raras:
                raise _bad(_m("fund.e.raras", y=y, lista=", ".join(sorted(raras))))
        sr[y] = (s, r)
        ecs[y] = or_(s, and_(Not(r), Var(y))) if t == "NOR" else or_(Not(s), and_(r, Var(y)))
    ex = excitacion(ent, var, ecs, salidas)
    malas = []
    for codigo in range(1 << len(var)):
        for comb in range(1 << len(ent)):
            e = ex.env(codigo, comb)
            for y in var:
                s, r = (evaluate(f, e) for f in sr[y])
                if (t == "NOR" and s and r) or (t == "NAND" and not s and not r):
                    malas.append(Prohibida(y, codigo, comb))
    return ex, tuple(malas)


# -- 2. carreras ------------------------------------------------------------------------------

@dataclass(frozen=True)
class Destinos:
    """Finales posibles desde ``origen`` con la entrada ``comb`` fija."""

    origen: int
    comb: int
    excitadas: int                  # cuántas variables están excitadas en el origen
    estables: tuple[int, ...]       # códigos estables a los que se puede llegar
    ciclos: tuple[tuple[int, ...], ...]   # ciclos sin salida (oscilaciones)
    caminos: tuple[tuple[int, ...], ...]  # un camino de ejemplo a cada final (estables y ciclos)
    carrera: bool = False           # algún estado alcanzable tiene dos o más variables excitadas

    @property
    def critica(self) -> bool:
        return len(self.estables) + len(self.ciclos) > 1

    @property
    def oscila(self) -> bool:
        return bool(self.ciclos)

    @property
    def tipo(self) -> str:
        """``estable`` (no cambia nada), ``directa`` (cambia una variable y ya es estable),
        ``ciclo`` (una variable cada vez, por estados inestables intermedios), ``no_critica``
        (dos o más variables excitadas a la vez, un solo final), ``critica`` (más de un final)
        u ``oscila`` (un solo final, que es un ciclo)."""
        if self.excitadas == 0:
            return "estable"
        if self.critica:
            return "critica"
        if self.oscila:
            return "oscila"
        if self.carrera:
            return "no_critica"
        return "directa" if len(self.caminos[0]) == 2 else "ciclo"


def destinos(siguiente, origen: int, comb: int) -> Destinos:
    """Exploración de todas las órdenes de cambio desde ``origen`` (``siguiente(código,
    comb)`` da la excitación)."""
    exc0 = siguiente(origen, comb) ^ origen
    vistos = {origen: None}
    orden = [origen]
    succ: dict[int, list[int]] = {}
    carrera = False
    i = 0
    while i < len(orden):
        y = orden[i]
        i += 1
        e = siguiente(y, comb) ^ y
        carrera = carrera or _pop(e) >= 2
        hijos = []
        sub = e
        while sub:
            z = y ^ sub
            hijos.append(z)
            if z not in vistos:
                vistos[z] = y
                orden.append(z)
            sub = (sub - 1) & e
        succ[y] = hijos
    # componentes fuertemente conexas (Tarjan iterativo) y las terminales
    indice, bajo, pila, en_pila, comp = {}, {}, [], set(), {}
    contador = [0]
    ncomp = [0]
    for raiz in orden:
        if raiz in indice:
            continue
        trabajo = [(raiz, 0)]
        while trabajo:
            v, j = trabajo.pop()
            if j == 0:
                indice[v] = bajo[v] = contador[0]
                contador[0] += 1
                pila.append(v)
                en_pila.add(v)
            recursa = False
            hs = succ[v]
            while j < len(hs):
                w = hs[j]
                j += 1
                if w not in indice:
                    trabajo.append((v, j))
                    trabajo.append((w, 0))
                    recursa = True
                    break
                if w in en_pila:
                    bajo[v] = min(bajo[v], indice[w])
            if recursa:
                continue
            if bajo[v] == indice[v]:
                while True:
                    w = pila.pop()
                    en_pila.discard(w)
                    comp[w] = ncomp[0]
                    if w == v:
                        break
                ncomp[0] += 1
            if trabajo:
                u = trabajo[-1][0]
                bajo[u] = min(bajo[u], bajo[v])
    miembros: dict[int, list[int]] = {}
    for v, c in comp.items():
        miembros.setdefault(c, []).append(v)
    estables, ciclos, caminos = [], [], []
    for c, vs in sorted(miembros.items(), key=lambda it: min(it[1])):
        if any(comp[w] != c for v in vs for w in succ[v]):
            continue                         # tiene salida: no es final
        if len(vs) == 1 and not succ[vs[0]]:
            estables.append(vs[0])
        else:
            ciclos.append(tuple(sorted(vs)))
    for fin in [*estables, *(min(cs) for cs in ciclos)]:
        cam = [fin]
        while vistos[cam[-1]] is not None:
            cam.append(vistos[cam[-1]])
        caminos.append(tuple(reversed(cam)))
    return Destinos(origen, comb, _pop(exc0), tuple(sorted(estables)), tuple(ciclos), tuple(caminos),
                    carrera)


@dataclass(frozen=True)
class Transicion:
    """Un cambio de entrada (modo fundamental) desde un estado total estable."""

    codigo: int
    comb: int                # la combinación en que era estable
    nueva: int               # la combinación tras cambiar una entrada
    entrada: str             # la entrada que cambia
    destinos: Destinos


@dataclass(frozen=True)
class Analisis:
    """Tabla de transición, estados estables, columnas sin estable y transiciones de modo
    fundamental con su tipo de carrera."""

    excitacion: Excitacion | None    # None si viene de una tabla de transición
    tabla: dict              # (código, comb) → código siguiente
    estables: tuple[tuple[int, int], ...]
    columnas_sin_estable: tuple[int, ...]
    transiciones: tuple[Transicion, ...]

    @property
    def criticas(self) -> tuple[Transicion, ...]:
        return tuple(t for t in self.transiciones if t.destinos.critica)

    @property
    def no_criticas(self) -> tuple[Transicion, ...]:
        return tuple(t for t in self.transiciones if t.destinos.tipo == "no_critica")

    @property
    def oscilaciones(self) -> tuple[Transicion, ...]:
        return tuple(t for t in self.transiciones if t.destinos.oscila)

    @property
    def ciclos(self) -> tuple[Transicion, ...]:
        return tuple(t for t in self.transiciones if t.destinos.tipo == "ciclo")


def _analizar(ex, entradas, k, siguiente) -> Analisis:
    n = len(entradas)
    tabla = {(y, c): siguiente(y, c) for y in range(1 << k) for c in range(1 << n)}
    estables = tuple((y, c) for c in range(1 << n) for y in range(1 << k) if tabla[(y, c)] == y)
    sin = tuple(c for c in range(1 << n) if not any(cc == c for _y, cc in estables))
    trans = []
    for y, c in sorted(estables):
        for i, nombre in enumerate(entradas):
            c2 = c ^ (1 << (n - 1 - i))
            trans.append(Transicion(y, c, c2, nombre, destinos(siguiente, y, c2)))
    return Analisis(ex, tabla, estables, sin, tuple(trans))


def analizar(ex: Excitacion) -> Analisis:
    """Tabla de transición y, desde cada estado total estable, cada cambio de una entrada."""
    return _analizar(ex, ex.entradas, len(ex.variables), ex.siguiente)


def analizar_tabla(a: Asignacion) -> Analisis:
    """Lo mismo con una tabla de transición dada (:func:`excitacion_de_tabla` o una
    asignación). Una casilla sin especificar se toma como estable (sin excitación): solo
    tiene sentido si no se llega a ella."""
    def sig(v, c):
        s = a.transicion[(v, c)]
        return v if s is None else s
    return _analizar(None, a.tabla_flujo.entradas, a.bits, sig)


# -- 3. tablas de flujo -----------------------------------------------------------------------

@dataclass(frozen=True)
class TablaFlujo:
    """``siguiente[(estado, comb)]`` (``None`` = no especificado) y ``salida[(estado,
    comb)]`` (cadena con un símbolo 0/1/- por salida). La combinación es un entero con la
    primera entrada como bit de más peso."""

    entradas: tuple[str, ...]
    estados: tuple[str, ...]
    salidas: tuple[str, ...]
    siguiente: dict
    salida: dict

    @property
    def columnas(self) -> range:
        return range(1 << len(self.entradas))

    def estable(self, e: str, c: int) -> bool:
        return self.siguiente[(e, c)] == e

    def asentar(self, e: str, c: int) -> str | None:
        """El estado estable al que lleva la columna ``c`` desde ``e`` siguiendo la tabla
        (``None`` si llega a algo no especificado o da vueltas)."""
        vistos = set()
        while True:
            s = self.siguiente[(e, c)]
            if s is None or e in vistos:
                return None
            if s == e:
                return e
            vistos.add(e)
            e = s


def _bits_salida(s: str, n: int, c: str, e: str) -> str:
    s = s.replace(" ", "")
    if len(s) != n or any(ch not in "01-" for ch in s):
        raise _bad(_m("fund.e.bits_salida", c=_campo(c), e=e, n=n))
    return s


def tabla_flujo(entradas: Sequence[str], filas: Mapping[str, Sequence[str]], columnas: Sequence[str],
                salidas: Sequence[str] = (), moore: Mapping[str, str] | None = None) -> TablaFlujo:
    """Tabla de flujo escrita como en los libros: ``columnas`` son las combinaciones de las
    entradas en el orden de la tabla (p. ej. ``["00", "01", "11", "10"]``) y cada fila da sus
    casillas: ``"c"``, ``"c, 0"``, ``"-"`` o ``"-, -"`` (siguiente y, si hay salidas, sus
    bits). Con ``moore`` (``estado → bits``) las salidas son de cada fila (columna «Output»
    de los libros) y valen en todas sus casillas."""
    ent = tuple(_nombre(e) for e in entradas)
    if len(ent) > MAX_ENTRADAS:
        raise _bad(_m("fund.e.max_entradas", n=MAX_ENTRADAS))
    sal = tuple(_nombre(s) for s in salidas)
    n = len(ent)
    cols = [str(c).strip() for c in columnas]
    if (sorted(cols) != sorted(format(i, f"0{n}b") for i in range(1 << n))) if n else cols not in ([], [""]):
        raise _bad(_m("fund.e.columnas", n=1 << n, k=n))
    combs = [int(c, 2) if n else 0 for c in cols] or [0]
    estados = tuple(_nombre(e) for e in filas)
    if not estados:
        raise _bad(_m("fund.e.sin_estados"))
    if len(estados) > MAX_ESTADOS:
        raise _bad(_m("fund.e.max_estados", n=MAX_ESTADOS))
    if len(set(estados)) != len(estados) or len(set(ent)) != len(ent) or len(set(sal)) != len(sal):
        raise _bad(_m("fund.e.repetidos"))
    sig, out = {}, {}
    for e, casillas in zip(estados, filas.values(), strict=True):
        casillas = list(casillas)
        if len(casillas) != len(combs):
            raise _bad(_m("fund.e.fila", e=e, n=len(casillas), k=len(combs)))
        for c, cas in zip(combs, casillas, strict=True):
            partes = [p.strip() for p in str(cas).split(",")]
            if len(partes) not in (1, 2) or (len(partes) == 2 and not sal):
                raise _bad(_m("fund.e.casilla", c=_campo(cas), e=e))
            d = partes[0]
            if d in ("-", ""):
                sig[(e, c)] = None
            elif d in estados:
                sig[(e, c)] = d
            else:
                raise _bad(_m("fund.e.destino", e=e, d=_campo(d)))
            if sal and moore is not None:
                if len(partes) == 2 or e not in moore:
                    raise _bad(_m("fund.e.casilla", c=_campo(cas), e=e))
                out[(e, c)] = _bits_salida(str(moore[e]), len(sal), str(moore[e]), e)
            elif sal:
                o = partes[1] if len(partes) == 2 else "-" * len(sal)
                if o == "-":
                    o = "-" * len(sal)
                out[(e, c)] = _bits_salida(o, len(sal), str(cas), e)
            else:
                out[(e, c)] = ""
    return TablaFlujo(ent, estados, sal, sig, out)


def flujo_de_excitacion(ex: Excitacion, nombres: Mapping[int, str] | None = None) -> TablaFlujo:
    """La tabla de flujo de un circuito: un estado por código (con su nombre, o el código)."""
    k = len(ex.variables)
    nom = {y: (nombres or {}).get(y, "s" + ex.codigo_texto(y)) for y in range(1 << k)}
    sig = {(nom[y], c): nom[ex.siguiente(y, c)] for y in range(1 << k) for c in range(1 << len(ex.entradas))}
    out = {(nom[y], c): ex.salida(y, c) for y in range(1 << k) for c in range(1 << len(ex.entradas))}
    return TablaFlujo(ex.entradas, tuple(nom[y] for y in range(1 << k)),
                      tuple(n for n, _f in ex.salidas), sig, out)


def imposibles(t: TablaFlujo) -> tuple[tuple[str, int], ...]:
    """Casillas a las que no se puede llegar en modo fundamental: el estado no es estable en
    esa columna, la columna no está a un cambio de entrada de ninguna columna donde lo es y
    ninguna otra fila lleva a ese estado en esa columna. Se pueden poner como «-»."""
    out = []
    for e in t.estados:
        estables = [c for c in t.columnas if t.estable(e, c)]
        for c in t.columnas:
            if t.estable(e, c) or t.siguiente[(e, c)] is None:
                continue
            if any(_pop(c ^ c2) == 1 for c2 in estables):
                continue
            if any(o != e and t.siguiente[(o, c)] == e for o in t.estados):
                continue
            out.append((e, c))
    return tuple(out)


def sin_imposibles(t: TablaFlujo) -> TablaFlujo:
    """La tabla con las casillas de :func:`imposibles` como «-» (siguiente y salidas)."""
    malas = set(imposibles(t))
    sig = {k: (None if k in malas else v) for k, v in t.siguiente.items()}
    out = {k: ("-" * len(t.salidas) if k in malas else v) for k, v in t.salida.items()}
    return TablaFlujo(t.entradas, t.estados, t.salidas, sig, out)


def equivalencias(t: TablaFlujo) -> tuple[tuple[tuple[str, ...], ...], ...]:
    """Particiones sucesivas de las **clases de equivalencia** estrictas (como en Brown y
    Vranesic): misma salida, mismas casillas sin especificar, estables en las mismas columnas
    y siguientes en la misma clase. Devuelve P1, P2… hasta que no cambia (la última
    repetida no se incluye)."""
    orden = {e: i for i, e in enumerate(t.estados)}

    def firma0(e):
        return tuple((t.salida[(e, c)], t.siguiente[(e, c)] is None, t.estable(e, c)) for c in t.columnas)

    def partir(clave):
        grupos: dict = {}
        for e in t.estados:
            grupos.setdefault(clave(e), []).append(e)
        return tuple(sorted((tuple(g) for g in grupos.values()), key=lambda g: orden[g[0]]))

    p = partir(firma0)
    out = [p]
    while True:
        clase = {e: i for i, g in enumerate(p) for e in g}

        def firma(e, clase=clase):
            return (clase[e], tuple(None if (s := t.siguiente[(e, c)]) is None else clase[s] for c in t.columnas))

        q = partir(firma)
        if q == p:
            return tuple(out)
        out.append(q)
        p = q


# -- 4. reducción -----------------------------------------------------------------------------

def _salidas_compatibles(a: str, b: str) -> bool:
    return all(x == "-" or y == "-" or x == y for x, y in zip(a, b, strict=True))


@dataclass(frozen=True)
class Reduccion:
    """Pares compatibles, compatibles máximos, todas las cubiertas cerradas mínimas (como
    tuplas ordenadas de clases) y la tabla reducida con la primera."""

    pares: tuple[tuple[str, str], ...]
    incompatibles: tuple[tuple[str, str], ...]
    implicados: dict                         # par → pares que implica (los de la tabla)
    maximos: tuple[tuple[str, ...], ...]
    cubiertas: tuple[tuple[tuple[str, ...], ...], ...]
    tabla: TablaFlujo
    clases: tuple[tuple[str, ...], ...]      # las de ``tabla``, en su orden
    certificada: bool                        # la búsqueda terminó (si no, la mejor encontrada)


def _par(a, b):
    return (a, b) if a <= b else (b, a)


def compatibles(t: TablaFlujo) -> tuple[set, dict]:
    """Pares compatibles (tabla de implicación con indiferencias) y lo que implica cada uno."""
    es = t.estados
    impl, malos = {}, set()
    for a, b in itertools.combinations(es, 2):
        p = _par(a, b)
        if not all(_salidas_compatibles(t.salida[(a, c)], t.salida[(b, c)]) for c in t.columnas):
            malos.add(p)
            continue
        req = set()
        for c in t.columnas:
            sa, sb = t.siguiente[(a, c)], t.siguiente[(b, c)]
            if sa is not None and sb is not None and sa != sb and _par(sa, sb) != p:
                req.add(_par(sa, sb))
        impl[p] = req
    cambio = True
    while cambio:
        cambio = False
        for p, req in impl.items():
            if p not in malos and req & malos:
                malos.add(p)
                cambio = True
    buenos = {p for p in impl if p not in malos}
    return buenos, {p: tuple(sorted(r)) for p, r in impl.items() if p in buenos}


def _cliques(nodos: Sequence[str], adj: dict) -> list[frozenset]:
    """Compatibles máximos (Bron–Kerbosch con pivote)."""
    out = []

    def bk(r, p, x):
        if not p and not x:
            out.append(frozenset(r))
            return
        piv = max(p | x, key=lambda u: len(adj[u] & p))
        for v in sorted(p - adj[piv]):
            bk(r | {v}, p & adj[v], x & adj[v])
            p = p - {v}
            x = x | {v}

    bk(set(), set(nodos), set())
    return out


def _implicadas(t: TablaFlujo, clase: frozenset) -> list[frozenset]:
    out = []
    for c in t.columnas:
        n = frozenset(s for e in clase if (s := t.siguiente[(e, c)]) is not None)
        if len(n) >= 2 and not n <= clase:
            out.append(n)
    return out


def reducir(t: TablaFlujo, max_cubiertas: int = 500) -> Reduccion:
    """Cubierta cerrada mínima (búsqueda exacta sobre todos los compatibles)."""
    es = t.estados
    buenos, impl = compatibles(t)
    adj = {e: set() for e in es}
    for a, b in buenos:
        adj[a].add(b)
        adj[b].add(a)
    maximos = _cliques(es, adj)
    todos = set()
    for mx in maximos:
        ms = sorted(mx)
        for r in range(1, len(ms) + 1):
            for sub in itertools.combinations(ms, r):
                todos.add(frozenset(sub))
    orden_e = {e: i for i, e in enumerate(es)}

    def clave(cl):
        return (-len(cl), sorted(orden_e[e] for e in cl))

    comps = sorted(todos, key=clave)
    req_de = {cl: _implicadas(t, cl) for cl in comps}
    nodos = [0]
    certificada = True
    mejores: list[tuple[frozenset, ...]] = []

    def pendiente(elegidas):
        cub = set().union(*elegidas) if elegidas else set()
        for e in es:
            if e not in cub:
                return frozenset({e})
        for cl in elegidas:
            for n in req_de[cl]:
                if not any(n <= o for o in elegidas):
                    return n
        return None

    def buscar(elegidas, k, encontradas):
        nonlocal certificada
        nodos[0] += 1
        if nodos[0] > MAX_NODOS_CUBIERTA:
            certificada = False
            return
        req = pendiente(elegidas)
        if req is None:
            encontradas.add(frozenset(elegidas))
            return
        if len(elegidas) >= k:
            return
        for cl in comps:
            if req <= cl and cl not in elegidas:
                buscar([*elegidas, cl], k, encontradas)
                if len(encontradas) >= max_cubiertas or not certificada:
                    return

    for k in range(1, len(es) + 1):
        enc: set = set()
        buscar([], k, enc)
        if enc:
            # solo las de tamaño k sin clases que sobren (cerradas al quitar cualquiera, no)
            mejores = sorted({tuple(sorted(c, key=clave)) for c in enc if len(c) == k},
                             key=lambda cs: [clave(c) for c in cs])
            break
        if not certificada:
            break
    if not mejores:                          # tope agotado: la tabla sin reducir
        mejores = [tuple(frozenset({e}) for e in es)]
    clases = mejores[0]
    nombres = [",".join(sorted(c, key=orden_e.__getitem__)) for c in clases]
    sig, out = {}, {}
    for nom, cl in zip(nombres, clases, strict=True):
        for c in t.columnas:
            n = frozenset(s for e in cl if (s := t.siguiente[(e, c)]) is not None)
            if not n:
                sig[(nom, c)] = None
            else:
                dentro = [j for j, o in enumerate(clases) if n <= o]
                j = clases.index(cl) if cl in [clases[i] for i in dentro] else dentro[0]
                sig[(nom, c)] = nombres[j]
            bits = ["-"] * len(t.salidas)
            for e in cl:
                for i, ch in enumerate(t.salida[(e, c)]):
                    if ch != "-":
                        bits[i] = ch
            out[(nom, c)] = "".join(bits)
    red = TablaFlujo(t.entradas, tuple(nombres), t.salidas, sig, out)
    incomp = tuple(sorted(_par(a, b) for a, b in itertools.combinations(es, 2) if _par(a, b) not in buenos))
    return Reduccion(tuple(sorted(buenos)), incomp, impl,
                     tuple(sorted((tuple(sorted(m, key=orden_e.__getitem__)) for m in maximos),
                                  key=lambda m: (-len(m), [orden_e[e] for e in m]))),
                     tuple(tuple(tuple(sorted(c, key=orden_e.__getitem__)) for c in cs) for cs in mejores),
                     red, tuple(tuple(sorted(c, key=orden_e.__getitem__)) for c in clases), certificada)


# -- 5. asignación sin carreras ---------------------------------------------------------------

@dataclass(frozen=True)
class Asignacion:
    """Código de cada estado y la tabla de transición resultante (``(código, comb) →
    código`` o ``None``), con los códigos libres usados en ciclos."""

    tabla_flujo: TablaFlujo
    bits: int
    codigos: dict                     # estado → código
    transicion: dict                  # (código, comb) → código | None
    salidas: dict                     # (código, comb) → bits de salida (con «-»)
    ciclos: int                       # transiciones que pasan por un código intermedio
    busqueda_completa: bool           # se probaron todas las asignaciones con menos bits


def _requisitos(t: TablaFlujo) -> list[tuple[int, str, str]] | None:
    reqs = []
    for c in t.columnas:
        for e in t.estados:
            s = t.siguiente[(e, c)]
            if s is None or s == e:
                continue
            fin = t.asentar(e, c)
            if fin is None:
                return None
            reqs.append((c, e, fin))
    return reqs


def _rutas(t, cod, reqs, k):
    """Asigna ``nxt[(código, comb)]`` para que cada requisito llegue a su destino con pasos
    de un bit; devuelve el diccionario o ``None``."""
    de_codigo = {v: e for e, v in cod.items()}
    nxt: dict = {}
    for e, v in cod.items():
        for c in t.columnas:
            if t.estable(e, c):
                nxt[(v, c)] = v
    # los requisitos más cortos primero; cada columna por separado: las rutas de una no tocan
    # las de otra, y volver atrás en todas a la vez cuesta el producto en lugar de la suma
    por_columna: dict = {}
    for q in sorted(reqs, key=lambda r: (_pop(cod[r[1]] ^ cod[r[2]]), r[0], r[1])):
        por_columna.setdefault(q[0], []).append(q)

    def puede_fijar(w, c, fin):
        e = de_codigo.get(w)
        if e is None:
            return True
        s = t.siguiente[(e, c)]
        if s is None:
            return True
        return t.asentar(e, c) == fin

    def ruta(i, suyos):
        if i == len(suyos):
            return True
        c, e, fin = suyos[i]
        objetivo = cod[fin]

        def paso(w, vistos):
            if w == objetivo:
                return ruta(i + 1, suyos)
            if (w, c) in nxt:
                v = nxt[(w, c)]
                if v in vistos or v == w:
                    return False
                return paso(v, vistos | {v})
            if not puede_fijar(w, c, fin):
                return False
            # vecinos: primero los que acercan al destino
            vecinos = sorted((w ^ (1 << b) for b in range(k)),
                             key=lambda v: (_pop(v ^ objetivo), v in de_codigo and v != objetivo, v))
            for v in vecinos:
                if v in vistos or len(vistos) > (1 << k):
                    continue
                nxt[(w, c)] = v
                if paso(v, vistos | {v}):
                    return True
                del nxt[(w, c)]
            return False

        return paso(cod[e], {cod[e]})

    return nxt if all(ruta(0, suyos) for suyos in por_columna.values()) else None


def _tabla_asignada(t: TablaFlujo, cod: dict, nxt: dict, k: int) -> tuple[dict, dict, int]:
    de_codigo = {v: e for e, v in cod.items()}
    trans, sal = {}, {}
    ciclos = 0
    for v in range(1 << k):
        e = de_codigo.get(v)
        for c in t.columnas:
            trans[(v, c)] = nxt.get((v, c))
            sal[(v, c)] = t.salida[(e, c)] if e is not None else "-" * len(t.salidas)
            if e is not None and trans[(v, c)] is not None:
                s = t.siguiente[(e, c)]
                if s is not None and s != e and trans[(v, c)] != cod[t.asentar(e, c)]:
                    ciclos += 1
    return trans, sal, ciclos


def asignar(t: TablaFlujo, bits: int | None = None, tope: int = 200_000) -> Asignacion | None:
    """La asignación sin carreras con menos bits (y, entre ellas, la de menos ciclos; a
    igualdad, la primera en orden de códigos). ``None`` si no hay ninguna hasta
    :data:`MAX_BITS` (o con ``bits``) en este modelo, o si la tabla tiene una entrada que no
    acaba en un estado estable. Con cada número de bits prueba como mucho ``tope`` asignaciones: si
    no bastan, ``busqueda_completa`` es falso, y ``None`` no quiere decir que no haya."""
    reqs = _requisitos(t)
    if reqs is None:
        return None
    n = len(t.estados)
    k0 = max(1, (n - 1).bit_length())
    if bits is not None:
        if not 1 <= bits <= MAX_BITS:
            raise _bad(_m("fund.e.bits", n=bits, k=MAX_BITS))
        rango = [bits]
    else:
        rango = list(range(k0, MAX_BITS + 1))
    for k in rango:
        if (1 << k) < n:
            continue
        completa = True
        mejor = None
        codigos = range(1 << k)
        cuenta = 0
        # el primer estado en el código 0 (la traslación con XOR no cambia las distancias)
        for resto in itertools.permutations(codigos[1:], n - 1):
            cuenta += 1
            if cuenta > tope:
                completa = False
                break
            cod = dict(zip(t.estados, (0, *resto), strict=True))
            nxt = _rutas(t, cod, reqs, k)
            if nxt is None:
                continue
            trans, sal, ciclos = _tabla_asignada(t, cod, nxt, k)
            if mejor is None or ciclos < mejor[0]:
                mejor = (ciclos, cod, trans, sal)
                if ciclos == 0:
                    break
        if mejor is not None:
            return Asignacion(t, k, mejor[1], mejor[2], mejor[3], mejor[0], completa)
    return None


def asignacion_dada(t: TablaFlujo, codigos: Mapping[str, str]) -> Asignacion | None:
    """La tabla de transición con una asignación concreta (``estado → "01"``), con las rutas
    por códigos libres que hagan falta; ``None`` si con esa asignación no hay rutas sin
    carreras."""
    if set(codigos) != set(t.estados):
        raise _bad(_m("fund.e.asignacion", k="?"))
    ks = {len(str(v)) for v in codigos.values()}
    if len(ks) != 1:
        raise _bad(_m("fund.e.asignacion", k="?"))
    k = ks.pop()
    try:
        cod = {e: int(str(v), 2) for e, v in codigos.items()}
    except ValueError:
        raise _bad(_m("fund.e.asignacion", k=k)) from None
    if len(set(cod.values())) != len(cod) or not 1 <= k <= MAX_BITS:
        raise _bad(_m("fund.e.asignacion", k=k))
    reqs = _requisitos(t)
    if reqs is None:
        return None
    nxt = _rutas(t, cod, reqs, k)
    if nxt is None:
        return None
    trans, sal, ciclos = _tabla_asignada(t, cod, nxt, k)
    return Asignacion(t, k, cod, trans, sal, ciclos, True)


@dataclass(frozen=True)
class Fallo:
    """Una transición de la tabla de flujo que la asignación no lleva a su destino."""

    estado: str
    comb: int
    nueva: int
    esperado: str
    destinos: Destinos


def verificar_asignacion(a: Asignacion) -> tuple[Fallo, ...]:
    """Desde cada estado estable y cada columna especificada, los destinos con la tabla de
    transición (todas las órdenes de cambio, :func:`destinos`) tienen que ser exactamente el
    código del estado estable de la tabla de flujo. Independiente de la búsqueda."""
    t = a.tabla_flujo

    def sig(v, c):
        s = a.transicion[(v, c)]
        return v if s is None else s

    fallos = []
    for e in t.estados:
        for c in t.columnas:
            if not t.estable(e, c):
                continue
            for c2 in t.columnas:
                if c2 == c or t.siguiente[(e, c2)] is None:
                    continue
                fin = t.asentar(e, c2)
                d = destinos(sig, a.codigos[e], c2)
                if fin is None or d.estables != (a.codigos[fin],) or d.ciclos:
                    fallos.append(Fallo(e, c, c2, fin or "-", d))
    return tuple(fallos)


# -- 6. riesgos esenciales --------------------------------------------------------------------

@dataclass(frozen=True)
class RiesgoEsencial:
    estado: str          # estable en ``comb``
    comb: int
    entrada: str
    una: str             # destino con un cambio de la entrada
    tres: str            # destino con tres cambios seguidos


def riesgos_esenciales(t: TablaFlujo) -> tuple[RiesgoEsencial, ...]:
    """Prueba de Unger: hay riesgo esencial desde ``(estado, comb)`` y la entrada ``x`` si
    cambiar ``x`` una vez lleva a un estado distinto que cambiarla tres veces."""
    n = len(t.entradas)
    out = []
    for e in t.estados:
        for c in t.columnas:
            if not t.estable(e, c):
                continue
            for i, x in enumerate(t.entradas):
                c2 = c ^ (1 << (n - 1 - i))
                d1 = t.asentar(e, c2)
                if d1 is None:
                    continue
                d2 = t.asentar(d1, c)
                if d2 is None:
                    continue
                d3 = t.asentar(d2, c2)
                if d3 is not None and d3 != d1:
                    out.append(RiesgoEsencial(e, c, x, d1, d3))
    return tuple(out)


def unger_inconclusos(t: TablaFlujo) -> tuple[tuple[str, int, str], ...]:
    """Los ``(estado, comb, entrada)`` en que la prueba de Unger **no se puede decidir**: un
    cambio de la entrada lleva a un estado, pero el segundo o el tercer cambio caen en una
    casilla sin especificar. :func:`riesgos_esenciales` no los cuenta; la realización da un
    valor a esa casilla y puede tener ahí un riesgo esencial (ver
    :func:`verificar_con_retardos`)."""
    n = len(t.entradas)
    out = []
    for e in t.estados:
        for c in t.columnas:
            if not t.estable(e, c):
                continue
            for i, x in enumerate(t.entradas):
                c2 = c ^ (1 << (n - 1 - i))
                d1 = t.asentar(e, c2)
                if d1 is None:
                    continue
                d2 = t.asentar(d1, c)
                if d2 is None or t.asentar(d2, c2) is None:
                    out.append((e, c, x))
    return tuple(out)


# -- 7. ecuaciones ----------------------------------------------------------------------------

@dataclass(frozen=True)
class Funcion:
    nombre: str
    unos: tuple[int, ...]
    indiferentes: tuple[int, ...]
    expr: BoolExpr
    implicantes: tuple[Implicante, ...]


@dataclass(frozen=True)
class Ecuaciones:
    nombres: tuple[str, ...]                 # variables de las funciones (entradas, luego y)
    excitacion: tuple[Funcion, ...]          # Y1, Y2, …
    salidas: tuple[Funcion, ...]

    def a_excitacion(self, entradas: Sequence[str], variables_: Sequence[str]) -> Excitacion:
        return Excitacion(tuple(entradas), tuple(variables_), tuple(f.expr for f in self.excitacion),
                          tuple((f.nombre, f.expr) for f in self.salidas))


def _indice(comb: int, codigo: int, k: int) -> int:
    return (comb << k) | codigo


def _cubierta_sin_riesgos(n: int, unos: Sequence[int], indif: Sequence[int]) -> tuple[Implicante, ...]:
    """Cubierta de menos literales en la que cada par de unos adyacentes (que difieren en una
    variable) está dentro de un mismo implicante: sin riesgos estáticos de 1 para cambios de
    una variable. Búsqueda exacta sobre los primos."""
    us = set(unos)
    primos = [p for p in primos_de(n, unos, indif) if any(p.cubre(m) for m in us)]
    items = [frozenset({m}) for m in sorted(us)]
    items += [frozenset({m, m ^ (1 << b)}) for m in sorted(us) for b in range(n)
              if (m ^ (1 << b)) in us and m < (m ^ (1 << b))]
    cubre = {it: [p for p in primos if all(p.cubre(m) for m in it)] for it in items}
    mejor: list = [None, None]

    def coste(sel):
        return (sum(p.literales for p in sel) + len(sel), len(sel))

    def buscar(sel):
        if mejor[0] is not None and coste(sel) >= mejor[0]:
            return
        falta = next((it for it in items if not any(p in sel for p in cubre[it])), None)
        if falta is None:
            mejor[0], mejor[1] = coste(sel), tuple(sel)
            return
        for p in sorted(cubre[falta], key=lambda p: (p.literales, p.valor, p.guiones)):
            buscar([*sel, p])

    buscar([])
    return tuple(sorted(mejor[1] or (), key=lambda p: (p.valor, p.guiones)))


def _expr_de(imps: Sequence[Implicante], nombres: Sequence[str]) -> BoolExpr:
    if not imps:
        return Const(0)
    if any(p.guiones == (1 << len(nombres)) - 1 for p in imps):
        return Const(1)
    return or_(*[p.expr(nombres) for p in imps]) if len(imps) > 1 else imps[0].expr(nombres)


def _funcion(nombre, n, unos, indif, nombres, sin_riesgos) -> Funcion:
    unos, indif = tuple(sorted(set(unos))), tuple(sorted(set(indif)))
    if not unos:
        return Funcion(nombre, unos, indif, Const(0), ())
    if sin_riesgos:
        imps = _cubierta_sin_riesgos(n, unos, indif)
    else:
        r = quine_mccluskey(n, unos, indif, nombres=nombres)
        imps = r.soluciones[0].implicantes
    return Funcion(nombre, unos, indif, _expr_de(imps, nombres), tuple(imps))


def ecuaciones(a: Asignacion, variables_: Sequence[str] | None = None, sin_riesgos: bool = False
               ) -> Ecuaciones:
    """Excitación de cada variable y salidas, en función de las entradas y las variables
    (en ese orden). Lo no especificado y los códigos libres son indiferencias."""
    t = a.tabla_flujo
    k, ne = a.bits, len(t.entradas)
    var = tuple(variables_) if variables_ is not None else tuple(f"y{i + 1}" for i in range(k))
    if len(var) != k:
        raise _bad(_m("fund.e.asignacion", k=k))
    nombres = (*t.entradas, *var)
    n = ne + k
    exc = []
    for i in range(k):
        bit = 1 << (k - 1 - i)
        unos, indif = [], []
        for (v, c), s in a.transicion.items():
            idx = _indice(c, v, k)
            if s is None:
                indif.append(idx)
            elif s & bit:
                unos.append(idx)
        exc.append(_funcion(var[i].upper(), n, unos, indif, nombres, sin_riesgos))
    sal = []
    for j, nom in enumerate(t.salidas):
        unos, indif = [], []
        for (v, c), o in a.salidas.items():
            idx = _indice(c, v, k)
            if o[j] == "-":
                indif.append(idx)
            elif o[j] == "1":
                unos.append(idx)
        sal.append(_funcion(nom, n, unos, indif, nombres, sin_riesgos))
    return Ecuaciones(nombres, tuple(exc), tuple(sal))


@dataclass(frozen=True)
class LatchSR:
    variable: str
    s: Funcion
    r: Funcion
    conflictos: tuple[int, ...]      # índices donde S = R = 1 con las expresiones elegidas


def excitacion_sr(a: Asignacion, variables_: Sequence[str] | None = None) -> tuple[LatchSR, ...]:
    """Mapas de S y R de cada variable con la tabla de excitación del latch SR (y → Y:
    0→0: S = 0, R = -; 0→1: S = 1, R = 0; 1→0: S = 0, R = 1; 1→1: S = -, R = 0), simplificados
    con QM; ``conflictos`` lista las casillas donde las dos expresiones valen 1."""
    t = a.tabla_flujo
    k, ne = a.bits, len(t.entradas)
    var = tuple(variables_) if variables_ is not None else tuple(f"y{i + 1}" for i in range(k))
    nombres = (*t.entradas, *var)
    n = ne + k
    out = []
    for i in range(k):
        bit = 1 << (k - 1 - i)
        su, sd, ru, rd = [], [], [], []
        for (v, c), s in a.transicion.items():
            idx = _indice(c, v, k)
            if s is None:
                sd.append(idx)
                rd.append(idx)
                continue
            y, yy = bool(v & bit), bool(s & bit)
            if not y and not yy:
                rd.append(idx)
            elif not y and yy:
                su.append(idx)
            elif y and not yy:
                ru.append(idx)
            else:
                sd.append(idx)
        fs = _funcion("S" + var[i][1:] if len(var[i]) > 1 else "S", n, su, sd, nombres, False)
        fr = _funcion("R" + var[i][1:] if len(var[i]) > 1 else "R", n, ru, rd, nombres, False)
        conf = []
        for idx in range(1 << n):
            env = {nm: (idx >> (n - 1 - j)) & 1 for j, nm in enumerate(nombres)}
            if evaluate(fs.expr, env) and evaluate(fr.expr, env):
                conf.append(idx)
        out.append(LatchSR(var[i], fs, fr, tuple(conf)))
    return tuple(out)


def excitacion_de_tabla(entradas: Sequence[str], variables_: Sequence[str],
                        filas: Mapping[str, Sequence[str]], columnas: Sequence[str]) -> Asignacion:
    """Una **tabla de transición** dada con códigos (filas ``"00"``, ``"01"``…; casillas con
    el código siguiente o «-») como :class:`Asignacion` (cada código es su propio estado),
    para sacar sus ecuaciones o sus latches SR."""
    ent, var = _cabecera(entradas, variables_)
    k = len(var)
    estados = {}
    for f in filas:
        if len(str(f)) != k or any(ch not in "01" for ch in str(f)):
            raise _bad(_m("fund.e.asignacion", k=k))
        estados["s" + str(f)] = filas[f]
    tf = tabla_flujo(ent, {e: [("s" + c) if c.strip() not in ("-", "") else "-" for c in fila]
                           for e, fila in estados.items()}, columnas)
    cod = {e: int(e[1:], 2) for e in tf.estados}
    trans = {}
    for v in range(1 << k):
        e = "s" + format(v, f"0{k}b")
        for c in tf.columnas:
            s = tf.siguiente.get((e, c)) if e in tf.estados else None
            trans[(v, c)] = None if s is None else cod[s]
    sal = {(v, c): "" for v in range(1 << k) for c in tf.columnas}
    return Asignacion(tf, k, cod, trans, sal, 0, True)


# -- 9. verificación con retardos de puertas (§22.3-A) ----------------------------------------

@dataclass(frozen=True)
class FalloRetardos:
    """Una transición que, realizada con puertas de retardo arbitrario, puede no acabar en su
    destino (``finales``: los valores a los que puede llegar cada variable que falla)."""

    estado: str
    comb: int
    nueva: int
    esperado: str
    finales: dict                    # variable → valores finales posibles («0», «1»)
    tipos: dict                      # variable → veredicto de ``digital2.carreras``
    bits: dict                       # variable → bit del código del destino

    @property
    def solo_oscila(self) -> bool:
        """Todas las variables acaban bien si acaban: solo un ciclo con retardos adversos."""
        return all(f == (self.bits[y],) for y, f in self.finales.items())


def realizar(ec: Ecuaciones, k: int, ne: int):
    """Las ecuaciones como red de puertas: un NOT por variable complementada, una AND por
    término de dos o más literales y una OR (o un BUF) por variable; la salida de cada OR es
    la propia variable de estado (lazo sin retardo explícito: lo ponen las puertas). Devuelve
    ``(puertas, entradas)`` con ``puertas`` como tuplas ``(id, tipo, entradas, salida)``;
    ``None`` si alguna excitación es constante (no se realiza)."""
    nombres = ec.nombres
    puertas, negadas = [], set()
    for i, f in enumerate(ec.excitacion):
        y = nombres[ne + i]
        if not f.implicantes or any(p.guiones == (1 << len(nombres)) - 1 for p in f.implicantes):
            return None
        fuentes = []
        for j, imp in enumerate(f.implicantes):
            lits = []
            for v, neg in imp.literales_de(nombres):
                if neg:
                    negadas.add(v)
                    lits.append(f"n_{v}")
                else:
                    lits.append(v)
            if len(lits) == 1:
                fuentes.append(lits[0])
            else:
                red = f"t_{y}_{j}"
                puertas.append((f"g_{red}", "AND", tuple(lits), red))
                fuentes.append(red)
        puertas.append((f"g_{y}", "OR" if len(fuentes) > 1 else "BUF", tuple(fuentes), y))
    for v in sorted(negadas, key=nombres.index):
        puertas.append((f"g_n_{v}", "NOT", (v,), f"n_{v}"))
    return tuple(puertas), tuple(nombres[:ne])


def verificar_con_retardos(a: Asignacion, ec: Ecuaciones, modelo: str = "puertas",
                           solo_un_cambio: bool = True) -> tuple[FalloRetardos, ...] | None:
    """Cada transición de la tabla de flujo (desde cada estado estable, cada columna
    especificada; con ``solo_un_cambio``, las que cambian una sola entrada, el modo
    fundamental de los libros) en la red de :func:`realizar`, con ``digital2.carreras``: **todos** los
    órdenes de retardo de las puertas (y de los cables con ``"puertas_y_cables"``). Una
    transición falla si alguna variable de estado puede acabar en un valor distinto del
    código del destino. Si solo puede **oscilar** (un ciclo con retardos adversos, sin otro
    final), se anota en ``tipos`` como ``oscilación`` con ``finales`` correctos. ``None`` si no se puede realizar. Es otro
    modelo que el de :func:`destinos` (allí solo las variables tienen retardo): aquí aparecen
    también los riesgos de la lógica y los **riesgos esenciales**."""
    from academic_core.domain.digital.digital2 import valores as V
    from academic_core.domain.digital.digital2.carreras import carreras
    from academic_core.domain.digital.digital2.motor import Circuito, Puerta

    t = a.tabla_flujo
    k, ne = a.bits, len(t.entradas)
    real = realizar(ec, k, ne)
    if real is None:
        return None
    puertas, entradas = real
    variables_ = ec.nombres[ne:]

    def bits_de(comb, codigo):
        env = {x: str((comb >> (ne - 1 - i)) & 1) for i, x in enumerate(entradas)}
        env.update({y: str((codigo >> (k - 1 - i)) & 1) for i, y in enumerate(variables_)})
        return env

    def asentar(env):
        # valores de las redes internas con las variables fijas (lógica sin lazos aparte de y)
        v = dict(env)
        for _ in range(len(puertas) + 1):
            for _id, tipo, ins, sal in puertas:
                if sal not in variables_ and all(x in v for x in ins):
                    v[sal] = V.puerta(tipo, [v[x] for x in ins])
        return v

    fallos = []
    for e in t.estados:
        for c in t.columnas:
            if not t.estable(e, c):
                continue
            for c2 in t.columnas:
                if c2 == c or t.siguiente[(e, c2)] is None or (solo_un_cambio and _pop(c ^ c2) != 1):
                    continue
                fin = t.asentar(e, c2)
                if fin is None:
                    continue
                v0 = asentar(bits_de(c, a.codigos[e]))
                circ = Circuito()
                for r, x in v0.items():
                    circ.red(r, x)
                for pid, tipo, ins, sal in puertas:
                    circ.puerta(Puerta(pid, tipo, ins, sal))
                desde = {x: v0[x] for x in entradas}
                hasta = {x: bits_de(c2, 0)[x] for x in entradas}
                inf = carreras(circ, desde, hasta, modelo, redes=variables_)
                meta = bits_de(c2, a.codigos[fin])
                malas = {y: vd for y, vd in inf.veredictos.items()
                         if vd.finales != (meta[y],) or vd.tipo == "oscilación"}
                if malas:
                    fallos.append(FalloRetardos(e, c, c2, fin, {y: vd.finales for y, vd in malas.items()},
                                                {y: vd.tipo for y, vd in malas.items()},
                                                {y: meta[y] for y in malas}))
    return tuple(fallos)


def ecuaciones_dadas(a: Asignacion, ecs: Mapping[str, object]) -> Ecuaciones:
    """Ecuaciones **dadas** (las de un circuito del enunciado, suma de productos) para las
    variables de ``a`` en su orden: ``{y: "expresión"}``, con las entradas de la tabla y las
    variables como nombres. Sirve para :func:`verificar_con_retardos` sobre el circuito tal
    como está dibujado, sin que el motor elija la cubierta."""
    from academic_core.domain.digital.boolean.hazards import cubierta

    t = a.tabla_flujo
    var = tuple(_nombre(y) for y in ecs)
    if len(var) != a.bits or len(set(var)) != len(var):
        raise _bad(_m("fund.e.asignacion", k=a.bits))
    nombres = (*t.entradas, *var)
    if len(set(nombres)) != len(nombres):
        raise _bad(_m("fund.e.repetidos"))
    n = len(nombres)
    funcs = []
    for y in var:
        e = _expr(ecs[y], y)
        raras = sorted(set(variables(e)) - set(nombres))
        if raras:
            raise _bad(_m("fund.e.raras", y=y, lista=", ".join(raras)))
        unos = tuple(i for i in range(1 << n)
                     if evaluate(e, {x: (i >> (n - 1 - j)) & 1 for j, x in enumerate(nombres)}))
        imps = tuple(cubierta(e, nombres)[1]) if unos and len(unos) < (1 << n) else ()
        funcs.append(Funcion(y.upper(), unos, (), e, imps))
    return Ecuaciones(nombres, tuple(funcs), ())


__all__ = [
    "LATCHES",
    "MAX_BITS",
    "MAX_ENTRADAS",
    "MAX_ESTADOS",
    "MAX_VARIABLES",
    "Analisis",
    "Asignacion",
    "Destinos",
    "Ecuaciones",
    "Excitacion",
    "Fallo",
    "FalloRetardos",
    "Funcion",
    "LatchSR",
    "Prohibida",
    "Reduccion",
    "RiesgoEsencial",
    "TablaFlujo",
    "Transicion",
    "analizar",
    "analizar_tabla",
    "asignacion_dada",
    "asignar",
    "compatibles",
    "desde_latches",
    "destinos",
    "ecuaciones",
    "ecuaciones_dadas",
    "equivalencias",
    "excitacion",
    "excitacion_de_tabla",
    "excitacion_sr",
    "flujo_de_excitacion",
    "imposibles",
    "realizar",
    "reducir",
    "riesgos_esenciales",
    "sin_imposibles",
    "tabla_flujo",
    "unger_inconclusos",
    "verificar_asignacion",
    "verificar_con_retardos",
]
