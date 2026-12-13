# SPDX-License-Identifier: MIT
"""DL-14 parte D: contadores síncronos con **secuencia arbitraria** (§22.3-D).

- :func:`fsm_secuencia`: la FSM (Moore) que recorre los códigos dados en orden y vuelve al
  primero; cada estado se llama como su código. Opcionalmente con una entrada de
  **sentido** (adelante / atrás por la misma secuencia) y una de **habilitación** (con ella
  inactiva el contador se queda quieto).
- :func:`disenar_contador`: síntesis con D, T, JK o SR (Quine-McCluskey, la misma
  minimización que ``seq.sintesis``; asignación «estado = su código») y análisis de **todos**
  los códigos del circuito resultante: a dónde va cada código no usado con cada entrada, el
  camino hasta el primer código usado y si el contador **arranca solo** (*self-starting* /
  *self-correcting*).
- :func:`alternativas_minimas`: con varias cubiertas mínimas, el siguiente de un código no
  usado depende de cuál se elija; aquí se recorren **todas** las combinaciones de
  soluciones mínimas (dentro de un tope) y se dice a qué códigos puede ir cada uno y si el
  contador arranca solo siempre, a veces o nunca.
- :func:`analizar_contador`: el mismo análisis para un contador **dado** por sus ecuaciones.
- :func:`red_temporal` y :func:`temporizacion_contador`: el circuito AND-OR del diseño como
  red de ``seq.temporizacion`` (biestables y puertas con sus tcd/tpd) para el periodo
  mínimo, la frecuencia máxima y el hold.
- :func:`con_asincrona`: el efecto de una entrada **asíncrona** (borrado o carga) gobernada
  por una función del estado, como en los contadores módulo N que se borran al llegar a N:
  estados transitorios y secuencia efectiva.

Modelo y supuestos:

- Un único flanco de reloj por paso; biestables ideales (la característica de
  ``seq.biestables``). La temporización se calcula aparte (``seq.temporizacion``) sobre la
  realización AND-OR de las ecuaciones; la entrada asíncrona se trata como instantánea
  frente al periodo (el estado transitorio dura un retardo de borrado).
- Modos de los códigos no usados (``no_usados``):

  - ``"indiferente"``: indiferencias de la minimización; el siguiente de un no usado es
    **el que resulte** de la cubierta mínima elegida. Con ``preferir_autoarranque=True``,
    entre las cubiertas mínimas se elige una con la que arranque solo, si la hay (mismo
    coste).
  - ``"inicial"``: todos van al primer código.
  - ``"autoarranque"``: voraz. Primero prueba las cubiertas mínimas; si ninguna arranca,
    fija el siguiente de una fila no usada cada vez (la que deja menos filas sin entrar y,
    a igualdad, menos literales). Arranca solo, pero puede no ser el más barato.
  - ``"autoarranque_exacto"``: el diseño autoarrancable con **menos literales** (y, a
    igualdad, menos términos) entre todas las realizaciones suma de productos con esos
    biestables. Demostración en el comentario de :func:`_exacto`. Falla cerrado
    (``ValidationError``) si el espacio pasa de los topes.

- **Arranca solo** (``autoarranque``): ninguna fila no usada recibe una combinación
  prohibida (SR con S = R = 1) y, para **cualquier** sucesión de entradas que no sean de
  retención, se llega a un código usado (el grafo de los no usados con las aristas de esas
  entradas no tiene ciclos). Las combinaciones de **retención** (todas las de la secuencia
  se quedan quietas: habilitación inactiva) no cuentan: con ellas el contador tampoco avanza
  en los códigos usados. ``CodigoNoUsado`` da además el camino con cada entrada constante.
"""

from __future__ import annotations

import heapq
import itertools
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal

from academic_core.domain.digital.boolean.expr import And as _And
from academic_core.domain.digital.boolean.expr import (
    BoolExpr,
    Const,
    Not,
    Or,
    Var,
    variables,
    walk,
)
from academic_core.domain.digital.boolean.expr import evaluate as _evaluate
from academic_core.domain.digital.boolean.parse import parse_expr
from academic_core.domain.digital.boolean.qm import ResultadoQM, quine_mccluskey
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.seq import biestables as B
from academic_core.domain.digital.seq import circuito as C
from academic_core.domain.digital.seq import sintesis as S
from academic_core.domain.digital.seq import temporizacion as TMP
from academic_core.domain.digital.seq.fsm import FSM, desde_tabla
from academic_core.domain.entities import DomainError
from academic_core.errors import ValidationError

#: textos (DL-14 cortes 2 y 3)
TEXTOS = {
    "cnt.e.corta": "la secuencia tiene que tener al menos 2 códigos",
    "cnt.e.larga": "como mucho {n} códigos",
    "cnt.e.codigo": "«{x}» no es un código binario",
    "cnt.e.ancho": "todos los códigos tienen que tener {n} bits (entre 1 y {k})",
    "cnt.e.repetido": "el código {x} está repetido: un contador sin entradas no puede pasar dos veces por el mismo código",
    "cnt.e.no_usados": "no_usados {x} no es válido: {lista}",
    "cnt.e.bits_autoarranque": "el modo autoarranque admite como mucho {n} bits",
    "cnt.e.nombres": "hacen falta {n} nombres de bit distintos",
    "cnt.e.funciones": "hacen falta exactamente las funciones {lista}",
    "cnt.e.ecuacion": "la ecuación de {f}: {msg}",
    "cnt.e.raras": "la ecuación de {f} usa nombres que no son bits ni entradas del contador: {lista}",
    "cnt.e.entrada": "«{x}» no es un nombre de entrada válido o choca con otro nombre",
    "cnt.e.acciones_y_sentido": "o sentido/habilitación, o entradas y acciones, no las dos formas",
    "cnt.e.combinacion": "«{x}» no es una combinación de {n} entradas",
    "cnt.e.accion": "acción «{x}» desconocida: {lista} o un código de la secuencia",
    "cnt.e.fsm_incompleta": "con combinaciones de entrada sin acción no hay FSM completa",
    "cnt.e.tipos": "hace falta un tipo de biestable o uno por bit ({n})",
    "cnt.e.salida_fuera": "la salida {s} vale 1 en un código que no está en la secuencia",
    "cnt.p.un_codigo": "un código binario (todos los no usados van a él)",
    "cnt.e.orden": "el orden de las entradas tiene que tener exactamente {lista}",
    "cnt.e.nivel": "{que} tiene que ser 0 o 1",
    "cnt.e.exacto_filas": "el modo exacto admite como mucho {n} filas no usadas (código × entrada); hay {k}",
    "cnt.e.exacto_tope": "el modo exacto no ha encontrado un diseño que arranque solo en {n} combinaciones: sin certificar",
    "cnt.e.qm_sin_certificar": "la minimización de {f} no está certificada",
    "cnt.e.retardo": "falta el retardo (tcd, tpd) de la puerta {p}",
    "cnt.e.constante_asincrona": "la condición asíncrona vale 1 en el propio código de carga {x}: el contador se quedaría borrándose",
}
registrar(TEXTOS)

MAX_BITS = 8
#: el modo «autoarranque» sintetiza hasta (filas no usadas × usados) veces por paso
MAX_BITS_AUTOARRANQUE = 5
#: modo exacto: filas no usadas (código × combinación de entradas) como mucho
MAX_FILAS_EXACTO = 10
#: modo exacto: combinaciones de patrones que se prueban como mucho
MAX_COMBINACIONES_EXACTO = 200_000
#: alternativas mínimas: combinaciones de soluciones que se recorren como mucho
MAX_ALTERNATIVAS = 4096
MODOS = ("indiferente", "inicial", "autoarranque", "autoarranque_exacto")


def _bad(msg) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_COUNTER: {msg}"), msg)


def _codigos(secuencia, bits: int | None) -> tuple[str, ...]:
    if isinstance(secuencia, str):
        secuencia = secuencia.replace(",", " ").split()
    sec = list(secuencia)
    if len(sec) < 2:
        raise _bad(_m("cnt.e.corta"))
    if len(sec) > 1 << MAX_BITS:
        raise _bad(_m("cnt.e.larga", n=1 << MAX_BITS))
    out = []
    for x in sec:
        if isinstance(x, bool):
            raise _bad(_m("cnt.e.codigo", x=_campo(x, repr)))
        if isinstance(x, int):
            if x < 0:
                raise _bad(_m("cnt.e.codigo", x=_campo(x, repr)))
            n = bits if bits is not None else max(1, max(
                v.bit_length() for v in sec if isinstance(v, int) and not isinstance(v, bool)))
            if x >= 1 << n:
                raise _bad(_m("cnt.e.ancho", n=n, k=MAX_BITS))
            out.append(format(x, f"0{n}b"))
        else:
            s = str(x).replace(" ", "")
            if not s or set(s) - {"0", "1"}:
                raise _bad(_m("cnt.e.codigo", x=_campo(str(x))))
            out.append(s)
    n = len(out[0])
    if any(len(c) != n for c in out) or not 1 <= n <= MAX_BITS or (bits is not None and n != bits):
        raise _bad(_m("cnt.e.ancho", n=bits if bits is not None else n, k=MAX_BITS))
    vistos = set()
    for c in out:
        if c in vistos:
            raise _bad(_m("cnt.e.repetido", x=c))
        vistos.add(c)
    return tuple(out)


def _nombre_entrada(x) -> str:
    s = str(x).strip()
    if not S.VAR_RE.match(s):
        raise _bad(_m("cnt.e.entrada", x=_campo(s)))
    return s


def _nivel(v, que) -> int:
    if v not in (0, 1) or isinstance(v, bool):
        raise _bad(_m("cnt.e.nivel", que=que))
    return v


# -- especificación ------------------------------------------------------------------------

@dataclass(frozen=True)
class Especificacion:
    """Qué tiene que hacer el contador: códigos de la secuencia, entradas (en orden, la de
    más peso primero) y el siguiente de cada (código usado, combinación de entradas)."""

    codigos: tuple[str, ...]
    entradas: tuple[str, ...]
    siguiente: dict              # (código, comb) → código
    #: combinaciones en que todos los códigos de la secuencia se quedan quietos
    retencion: frozenset

    @property
    def bits(self) -> int:
        return len(self.codigos[0])

    @property
    def n_comb(self) -> int:
        return 1 << len(self.entradas)


ACCIONES = ("adelante", "atras", "quieto")


def especificacion(secuencia, bits: int | None = None, sentido: str | None = None,
                   habilitacion: str | None = None, adelante_con: int = 1, activa_con: int = 1,
                   orden_entradas: Sequence[str] | None = None,
                   entradas: Sequence[str] | None = None,
                   acciones: Mapping | None = None) -> Especificacion:
    """Dos formas de dar las entradas:

    - ``sentido``: nombre de la entrada que elige el sentido (con ``adelante_con`` recorre
      la secuencia en el orden dado; con el otro valor, al revés). ``habilitacion``: nombre
      de la entrada que, con el valor distinto de ``activa_con``, deja el contador quieto.
      Las entradas van en ``orden_entradas`` (por defecto sentido y luego habilitación).
    - ``entradas`` (nombres, la de más peso primero) y ``acciones``: combinación (entero o
      cadena de bits) → ``"adelante"``, ``"atras"``, ``"quieto"`` o un código de la
      secuencia (carga síncrona). Una combinación que falta es indiferente para todos los
      códigos (se trata como retención solo si se declara ``"quieto"``)."""
    cod = _codigos(secuencia, bits)
    pos = {c: i for i, c in enumerate(cod)}
    if acciones is not None or entradas is not None:
        if sentido is not None or habilitacion is not None or orden_entradas is not None:
            raise _bad(_m("cnt.e.acciones_y_sentido"))
        orden = tuple(_nombre_entrada(x) for x in (entradas or ()))
        if len(set(orden)) != len(orden):
            raise _bad(_m("cnt.e.entrada", x=_campo(", ".join(orden))))
        n_in = len(orden)
        acc = {}
        for kc, v in (acciones or {}).items():
            if isinstance(kc, str):
                kk = kc.replace(" ", "")
                if len(kk) != n_in or set(kk) - {"0", "1"}:
                    raise _bad(_m("cnt.e.combinacion", x=_campo(kc), n=n_in))
                kc = int(kk, 2) if kk else 0
            if isinstance(kc, bool) or not isinstance(kc, int) or not 0 <= kc < 1 << n_in:
                raise _bad(_m("cnt.e.combinacion", x=_campo(kc, repr), n=n_in))
            v = str(v).strip()
            if v not in ACCIONES and v not in pos:
                raise _bad(_m("cnt.e.accion", x=_campo(v), lista=", ".join(ACCIONES)))
            acc[kc] = v
        sig = {}
        for c in cod:
            for comb, v in acc.items():
                if v == "quieto":
                    sig[(c, comb)] = c
                elif v in ("adelante", "atras"):
                    sig[(c, comb)] = cod[(pos[c] + (1 if v == "adelante" else -1)) % len(cod)]
                else:
                    sig[(c, comb)] = v
        ret = frozenset(comb for comb, v in acc.items() if v == "quieto")
        return Especificacion(cod, orden, sig, ret)
    ad, ac = _nivel(adelante_con, "adelante_con"), _nivel(activa_con, "activa_con")
    nombres = [x for x in (sentido, habilitacion) if x is not None]
    nombres = [_nombre_entrada(x) for x in nombres]
    if len(set(nombres)) != len(nombres):
        raise _bad(_m("cnt.e.entrada", x=_campo(nombres[0])))
    if orden_entradas is not None:
        orden = tuple(_nombre_entrada(x) for x in orden_entradas)
        if sorted(orden) != sorted(nombres):
            raise _bad(_m("cnt.e.orden", lista=", ".join(nombres)))
    else:
        orden = tuple(nombres)
    n_in = len(orden)
    sig = {}
    for c in cod:
        for comb in range(1 << n_in):
            val = {x: (comb >> (n_in - 1 - j)) & 1 for j, x in enumerate(orden)}
            if habilitacion is not None and val[_nombre_entrada(habilitacion)] != ac:
                sig[(c, comb)] = c
                continue
            paso = 1
            if sentido is not None and val[_nombre_entrada(sentido)] != ad:
                paso = -1
            sig[(c, comb)] = cod[(pos[c] + paso) % len(cod)]
    ret = frozenset(comb for comb in range(1 << n_in) if all(sig[(c, comb)] == c for c in cod))
    return Especificacion(cod, orden, sig, ret)


def fsm_secuencia(secuencia, bits: int | None = None, **kw) -> FSM:
    """FSM de Moore sin salidas que recorre ``secuencia`` (códigos «001» o enteros con
    ``bits``) y vuelve al primero. Estados = códigos; inicial = el primero. ``kw``: las
    entradas de :func:`especificacion`."""
    e = especificacion(secuencia, bits, **kw)
    if len(e.siguiente) != len(e.codigos) * e.n_comb:
        raise _bad(_m("cnt.e.fsm_incompleta"))
    sig = {c: [e.siguiente[(c, comb)] for comb in range(e.n_comb)] for c in e.codigos}
    return desde_tabla("moore", list(e.entradas), [], list(e.codigos), e.codigos[0], sig,
                       {c: "" for c in e.codigos})


# -- síntesis --------------------------------------------------------------------------------

@dataclass(frozen=True)
class Sintesis:
    biestable: tuple[str, ...]          # tipo de cada bit (D, T, JK, SR)
    bits: tuple[str, ...]
    variables: tuple[str, ...]          # bits y luego entradas
    funciones: tuple[tuple[str, str, int], ...]   # (función, pin, índice del bit)
    ecuaciones: dict                    # función → BoolExpr
    minimos: dict                       # función → ResultadoQM
    unos: dict                          # función → frozenset de índices
    indiferentes: dict                  # función → frozenset de índices
    #: (código, comb) → código siguiente fijado en filas no usadas (vacío: indiferentes)
    fijos: dict = field(default_factory=dict)
    #: salidas de Moore (función de los bits): nombre → BoolExpr y su ResultadoQM
    salidas: dict = field(default_factory=dict)
    minimos_salida: dict = field(default_factory=dict)

    @property
    def coste(self) -> tuple[int, int]:
        """(literales, términos) en total, como los cuenta Quine-McCluskey."""
        return (sum(r.minima.coste.literales for r in self.minimos.values()),
                sum(r.minima.coste.terminos for r in self.minimos.values()))


def _bits(nombres_bits, n: int) -> tuple[str, ...]:
    nb = tuple(nombres_bits) if nombres_bits is not None else tuple(f"Q{n - 1 - i}" for i in range(n))
    if len(nb) != n or len(set(nb)) != n:
        raise _bad(_m("cnt.e.nombres", n=n))
    for v in nb:
        if not S.VAR_RE.match(v):
            raise _bad(_m("cnt.e.nombres", n=n))
    return nb


def _tipos(biestable, n: int) -> tuple[str, ...]:
    """Un tipo para todos los bits o uno por bit (el de más peso primero)."""
    if isinstance(biestable, str):
        return (B.tipo_valido(biestable),) * n
    ts = tuple(B.tipo_valido(t) for t in biestable)
    if len(ts) != n:
        raise _bad(_m("cnt.e.tipos", n=n))
    return ts


def _funciones(tipos: tuple[str, ...], nb: tuple[str, ...]) -> tuple[tuple[str, str, int], ...]:
    """(función, pin, índice del bit), con los nombres de ``seq.sintesis``."""
    out = []
    for k, b in enumerate(nb):
        for p in B.PINES[tipos[k]]:
            out.append((f"{p}{b[1:] if b.startswith('Q') else '_' + b}", p, k))
    return tuple(out)


def _filas(e: Especificacion, tabla: Mapping, tipos: tuple[str, ...], funcs) -> tuple[dict, dict]:
    """Unos e indiferencias de cada función para la tabla (código entero, comb) → siguiente
    entero o None (indiferente)."""
    k, n_in = e.bits, len(e.entradas)
    unos = {f: set() for f, _, _ in funcs}
    indif = {f: set() for f, _, _ in funcs}
    for code in range(1 << k):
        for comb in range(1 << n_in):
            idx = (code << n_in) | comb
            nxt = tabla.get((code, comb))
            if nxt is None:
                for f, _, _ in funcs:
                    indif[f].add(idx)
                continue
            for f, p, bi in funcs:
                q = (code >> (k - 1 - bi)) & 1
                qn = (nxt >> (k - 1 - bi)) & 1
                v = B.excitacion(tipos[bi], q, qn)[p]
                if v is None:
                    indif[f].add(idx)
                elif v:
                    unos[f].add(idx)
    return unos, indif


def _tabla_base(e: Especificacion, destino: str | None = None) -> dict:
    """Las filas de la secuencia; con ``destino`` (un código), además todas las no usadas
    van a él."""
    t = {(int(c, 2), comb): int(n, 2) for (c, comb), n in e.siguiente.items()}
    if destino is not None:
        usados = {int(c, 2) for c in e.codigos}
        for x in range(1 << e.bits):
            if x not in usados:
                for comb in range(e.n_comb):
                    t[(x, comb)] = int(destino, 2)
    return t


def _sintetizar(e: Especificacion, tabla: Mapping, tipos: tuple[str, ...], nb: tuple[str, ...],
                criterio: str, fijos: Mapping | None = None,
                salidas: Mapping | None = None) -> Sintesis:
    funcs = _funciones(tipos, nb)
    vs = tuple(nb) + tuple(e.entradas)
    if len(set(vs)) != len(vs):
        raise _bad(_m("cnt.e.entrada", x=_campo(", ".join(e.entradas))))
    if len(vs) > S.MAX_VARIABLES:
        raise _bad(_m("sint.e.demasiadas", n=len(vs), m=S.MAX_VARIABLES))
    unos, indif = _filas(e, tabla, tipos, funcs)
    ecs, mins = {}, {}
    for f, _, _ in funcs:
        r = quine_mccluskey(len(vs), sorted(unos[f]), sorted(indif[f] - unos[f]), nombres=vs,
                            criterio=criterio)
        if not r.certificado:
            raise _bad(_m("cnt.e.qm_sin_certificar", f=f))
        mins[f] = r
        ecs[f] = r.minima.expr
    sal, msal = _salidas(e, nb, salidas or {}, criterio)
    return Sintesis(tipos, nb, vs, funcs, ecs, mins, {f: frozenset(v) for f, v in unos.items()},
                    {f: frozenset(indif[f] - unos[f]) for f in unos},
                    {(format(c, f"0{e.bits}b"), comb): format(n, f"0{e.bits}b")
                     for (c, comb), n in (fijos or {}).items()}, sal, msal)


def _salidas(e: Especificacion, nb, salidas: Mapping, criterio: str) -> tuple[dict, dict]:
    """Salidas de Moore: nombre → códigos de la secuencia en que vale 1; los no usados son
    indiferentes."""
    usados = {int(c, 2) for c in e.codigos}
    dc = sorted(x for x in range(1 << e.bits) if x not in usados)
    ecs, mins = {}, {}
    for nombre, cods in salidas.items():
        n = _nombre_entrada(nombre)
        if n in nb or n in e.entradas:
            raise _bad(_m("cnt.e.entrada", x=_campo(n)))
        unos = []
        for c in ([cods] if isinstance(cods, str) else cods):
            c = str(c).replace(" ", "")
            if len(c) != e.bits or set(c) - {"0", "1"}:
                raise _bad(_m("cnt.e.codigo", x=_campo(c)))
            unos.append(int(c, 2))
        unos = sorted(set(unos))
        if set(unos) - usados:
            raise _bad(_m("cnt.e.salida_fuera", s=n))
        r = quine_mccluskey(e.bits, unos, dc, nombres=nb, criterio=criterio)
        if not r.certificado:
            raise _bad(_m("cnt.e.qm_sin_certificar", f=n))
        ecs[n], mins[n] = r.minima.expr, r
    return ecs, mins


# -- análisis ------------------------------------------------------------------------------

@dataclass(frozen=True)
class CodigoNoUsado:
    """Un código fuera de la secuencia con una entrada constante (``entrada`` = la
    combinación, o None sin entradas): su siguiente (``None`` si el biestable recibe una
    combinación prohibida), el camino desde él (él incluido) hasta el primer código usado o
    hasta repetir uno, y el código usado al que entra (``None`` si no entra nunca)."""

    codigo: str
    siguiente: str | None
    camino: tuple[str, ...]
    entra_en: str | None
    entrada: int | None = None


@dataclass(frozen=True)
class AnalisisContador:
    """Lo que hace un circuito contador en **todos** sus códigos y entradas."""

    secuencia: tuple[str, ...]
    entradas: tuple[str, ...]
    transiciones: dict           # (código, comb) → siguiente (None si prohibido)
    no_usados: tuple[CodigoNoUsado, ...]
    #: ciclos formados solo por códigos no usados con alguna entrada constante (no de
    #: retención): sin entradas, los ciclos; con entradas, (comb, ciclo)
    ciclos_ilegales: tuple
    #: (código, comb, esperado, obtenido) de la secuencia que no se cumplen; sin entradas,
    #: (código, esperado, obtenido)
    discrepancias: tuple
    retencion: frozenset = frozenset()

    @property
    def siguiente(self) -> dict:
        """Sin entradas: código → siguiente; con entradas: (código, comb) → siguiente."""
        if not self.entradas:
            return {c: n for (c, _), n in self.transiciones.items()}
        return dict(self.transiciones)

    @property
    def cumple(self) -> bool:
        """Recorre la secuencia dada con cada entrada."""
        return not self.discrepancias

    @property
    def autoarranque(self) -> bool:
        """Desde todo código no usado y con cualquier sucesión de entradas que no sean de
        retención se llega a la secuencia, sin combinaciones prohibidas por el camino."""
        return _arranca(self.transiciones, set(self.secuencia), len(self.secuencia[0]),
                        1 << len(self.entradas), self.retencion)

    def autoarranque_con(self, comb: int) -> bool:
        """Con la entrada ``comb`` constante, desde todo no usado se llega a la secuencia."""
        return all(u.entra_en is not None for u in self.no_usados
                   if u.entrada in (None, comb))


def _arranca(trans: Mapping, usados: set, k: int, nc: int, retencion) -> bool:
    nodos = [format(x, f"0{k}b") for x in range(1 << k)]
    libres = [x for x in nodos if x not in usados]
    if any(trans[(x, c)] is None for x in libres for c in range(nc)):
        return False
    activas = [c for c in range(nc) if c not in retencion] or list(range(nc))
    # sin ciclos en el grafo de los no usados (Kahn)
    suc = {x: {trans[(x, c)] for c in activas} - usados for x in libres}
    grado = {x: 0 for x in libres}
    for x in libres:
        for y in suc[x]:
            grado[y] += 1
    pila = [x for x in libres if grado[x] == 0]
    vistos = 0
    while pila:
        x = pila.pop()
        vistos += 1
        for y in suc[x]:
            grado[y] -= 1
            if grado[y] == 0:
                pila.append(y)
    return vistos == len(libres)


def _analisis_trans(e: Especificacion, trans: dict) -> AnalisisContador:
    k, nc = e.bits, e.n_comb
    usados = set(e.codigos)
    sin = not e.entradas
    mal = []
    for (c, comb), esp in e.siguiente.items():
        if trans[(c, comb)] != esp:
            mal.append((c, esp, trans[(c, comb)]) if sin else (c, comb, esp, trans[(c, comb)]))
    out, ciclos = [], []
    vistos: set = set()
    for x in range(1 << k):
        c = format(x, f"0{k}b")
        if c in usados:
            continue
        for comb in range(nc):
            camino, y = [c], trans[(c, comb)]
            while y is not None and y not in usados and y not in camino:
                camino.append(y)
                y = trans[(y, comb)]
            entra = y if y in usados else None
            if y is not None:
                camino.append(y)
            out.append(CodigoNoUsado(c, trans[(c, comb)], tuple(camino), entra,
                                     None if sin else comb))
            if entra is None and y is not None and comb not in e.retencion:
                i = camino.index(y)
                ciclo = camino[i:-1]
                j = min(range(len(ciclo)), key=lambda t: ciclo[t])
                ciclo = tuple(ciclo[j:] + ciclo[:j])
                clave = ciclo if sin else (comb, ciclo)
                if clave not in vistos:
                    vistos.add(clave)
                    ciclos.append(clave)
    return AnalisisContador(e.codigos, e.entradas, trans, tuple(out), tuple(sorted(ciclos)),
                            tuple(mal), e.retencion)


def _trans_de_circuito(e: Especificacion, circ: C.CircuitoSecuencial) -> dict:
    k = e.bits
    trans = {}
    for x in range(1 << k):
        for comb in range(e.n_comb):
            try:
                trans[(format(x, f"0{k}b"), comb)] = format(C.paso(circ, x, comb)[0], f"0{k}b")
            except DomainError:
                trans[(format(x, f"0{k}b"), comb)] = None
    return trans


def _circuito(e: Especificacion, s: Sintesis) -> C.CircuitoSecuencial:
    regs = []
    for bi, b in enumerate(s.bits):
        regs.append((b, s.biestable[bi], {p: s.ecuaciones[f] for f, p, kk in s.funciones if kk == bi},
                     int(e.codigos[0][bi])))
    return C.crear(e.entradas, regs, {})


def _trans_de_valores(e: Especificacion, s: Sintesis, valores: Mapping) -> dict:
    """Transiciones con las funciones dadas como conjuntos de índices donde valen 1."""
    k, n_in = e.bits, len(e.entradas)
    trans = {}
    for x in range(1 << k):
        for comb in range(1 << n_in):
            idx = (x << n_in) | comb
            nxt = ""
            for bi in range(k):
                q = (x >> (k - 1 - bi)) & 1
                pins = {p: int(idx in valores[f]) for f, p, kk in s.funciones if kk == bi}
                qn = B.caracteristica(s.biestable[bi], q, pins)
                if qn is None:
                    nxt = None
                    break
                nxt += str(qn)
            trans[(format(x, f"0{k}b"), comb)] = nxt
    return trans


@dataclass(frozen=True)
class DisenoContador:
    especificacion: Especificacion
    sintesis: Sintesis
    analisis: AnalisisContador
    modo: str

    @property
    def secuencia(self) -> tuple[str, ...]:
        return self.especificacion.codigos

    @property
    def ecuaciones(self) -> dict:
        return self.sintesis.ecuaciones

    @property
    def coste(self) -> tuple[int, int]:
        return self.sintesis.coste

    @property
    def siguiente(self) -> dict:
        return self.analisis.siguiente

    @property
    def no_usados(self) -> tuple[CodigoNoUsado, ...]:
        return self.analisis.no_usados

    @property
    def ciclos_ilegales(self) -> tuple:
        return self.analisis.ciclos_ilegales

    @property
    def autoarranque(self) -> bool:
        return self.analisis.autoarranque

    @property
    def cumple(self) -> bool:
        return self.analisis.cumple


def _diseno(e, s, modo) -> DisenoContador:
    return DisenoContador(e, s, _analisis_trans(e, _trans_de_circuito(e, _circuito(e, s))), modo)


# -- alternativas entre cubiertas mínimas ----------------------------------------------------

@dataclass(frozen=True)
class AlternativasMinimas:
    """Todas las combinaciones de soluciones mínimas (una por función; dos soluciones que
    dan la misma función cuentan una vez)."""

    combinaciones: int                   # combinaciones distintas (o las recorridas)
    completas: bool                      # se recorrieron todas
    #: (código no usado, comb) → siguientes posibles (None = combinación prohibida)
    siguientes: dict
    #: «siempre», «a_veces», «nunca» o «sin_decidir» (recorrido incompleto sin mezcla)
    autoarranque: str
    #: ecuaciones de una combinación con la que arranca solo (None si no se vio ninguna)
    ecuaciones_autoarranque: dict | None


def _soluciones_distintas(r: ResultadoQM, unos: frozenset) -> list:
    vistas, out = set(), []
    for sol in r.soluciones:
        v = frozenset(unos | set(sol.indiferentes_a_1))
        if v not in vistas:
            vistas.add(v)
            out.append((sol, v))
    return out


def alternativas_minimas(d: DisenoContador, tope: int = MAX_ALTERNATIVAS) -> AlternativasMinimas:
    s, e = d.sintesis, d.especificacion
    por_f = []
    completas = all(r.todas_las_soluciones for r in s.minimos.values())
    for f, _, _ in s.funciones:
        por_f.append(_soluciones_distintas(s.minimos[f], s.unos[f]))
    total = 1
    for x in por_f:
        total *= len(x)
    if total > tope:
        completas = False
    usados = set(e.codigos)
    sig: dict = {}
    hay_si = hay_no = False
    ejemplo = None
    vistas = 0
    for combo in itertools.islice(itertools.product(*por_f), tope):
        vistas += 1
        valores = {f: v for (f, _, _), (_, v) in zip(s.funciones, combo, strict=True)}
        trans = _trans_de_valores(e, s, valores)
        for (c, comb), n in trans.items():
            if c not in usados:
                sig.setdefault((c, comb), set()).add(n)
        if _arranca(trans, usados, e.bits, e.n_comb, e.retencion):
            hay_si = True
            if ejemplo is None:
                ejemplo = {f: sol.expr for (f, _, _), (sol, _) in zip(s.funciones, combo, strict=True)}
        else:
            hay_no = True
    if hay_si and hay_no:
        veredicto = "a_veces"
    elif not completas:
        veredicto = "sin_decidir"
    else:
        veredicto = "siempre" if hay_si else "nunca"
    orden = {k: tuple(sorted(v, key=lambda t: (t is None, t or ""))) for k, v in sig.items()}
    if not e.entradas:
        orden = {c: v for (c, _), v in orden.items()}
    return AlternativasMinimas(total if completas else vistas, completas, orden, veredicto, ejemplo)


def _con_ecuaciones(s: Sintesis, ecs: Mapping) -> Sintesis:
    """La misma síntesis con otra combinación de soluciones mínimas."""
    return Sintesis(s.biestable, s.bits, s.variables, s.funciones, dict(ecs), s.minimos, s.unos,
                    s.indiferentes, s.fijos, s.salidas, s.minimos_salida)


# -- autoarranque exacto ---------------------------------------------------------------------
#
# Afirmación: entre todas las realizaciones suma de productos (una por función de excitación)
# que recorren la secuencia y arrancan solas, ``_exacto`` da una de coste mínimo
# (literales, términos) en total.
#
# 1. Toda realización fija el siguiente de cada fila no usada (código × combinación): da una
#    especificación completa. Su coste es ≥ la suma, por funciones, del mínimo de
#    Quine-McCluskey para esa especificación (las indiferencias que dejan los biestables JK,
#    SR y T en las filas especificadas están incluidas). QM es exacto (se exige
#    ``certificado``).
# 2. Cada función de excitación del bit i depende solo del bit i del siguiente de cada fila
#    (y del estado actual): el patrón p_i ∈ {0,1}^filas. El coste total es
#    Σ_i coste_i(p_i), separable.
# 3. Se enumeran las combinaciones (p_1, …, p_k) en orden **no decreciente** de coste total
#    (cola de prioridad sobre las listas ordenadas de cada bit: el sucesor de una
#    combinación avanza un índice, y el coste no baja). La primera que arranca solo es
#    mínima. Si se llega al tope sin encontrarla, falla cerrado.
# 4. Con la especificación completa elegida, la síntesis da exactamente ese coste (mismas
#    llamadas a QM) y arranca solo (se vuelve a comprobar sobre el circuito).

def _exacto(e: Especificacion, tipos: tuple[str, ...], nb, criterio: str,
            salidas: Mapping | None = None) -> Sintesis:
    k, nc = e.bits, e.n_comb
    usados = {int(c, 2) for c in e.codigos}
    filas = [(x, comb) for x in range(1 << k) if x not in usados for comb in range(nc)]
    if len(filas) > MAX_FILAS_EXACTO:
        raise _bad(_m("cnt.e.exacto_filas", n=MAX_FILAS_EXACTO, k=len(filas)))
    base = _tabla_base(e)
    funcs = _funciones(tipos, nb)
    vs = tuple(nb) + tuple(e.entradas)
    n_in = len(e.entradas)
    listas = []   # por bit: [(coste, patrón)] ordenada
    for bi in range(k):
        fb = [(f, p, kk) for f, p, kk in funcs if kk == bi]
        u0, i0 = _filas(e, base, tipos, fb)     # filas usadas; las no usadas, indiferentes
        lst = []
        for pat in range(1 << len(filas)):
            unos = {f: set(u0[f]) for f, _, _ in fb}
            indif = {f: set(i0[f]) for f, _, _ in fb}
            for t, (x, comb) in enumerate(filas):
                idx = (x << n_in) | comb
                q = (x >> (k - 1 - bi)) & 1
                qn = (pat >> t) & 1
                for f, p, _ in fb:
                    indif[f].discard(idx)
                    v = B.excitacion(tipos[bi], q, qn)[p]
                    if v is None:
                        indif[f].add(idx)
                    elif v:
                        unos[f].add(idx)
            coste = [0, 0]
            for f, _, _ in fb:
                r = quine_mccluskey(len(vs), sorted(unos[f]), sorted(indif[f] - unos[f]),
                                    nombres=vs, criterio=criterio)
                if not r.certificado:
                    raise _bad(_m("cnt.e.qm_sin_certificar", f=f))
                c0 = r.minima.coste.clave(criterio)
                coste = [coste[0] + c0[0], coste[1] + c0[1]]
            lst.append((tuple(coste), pat))
        lst.sort()
        listas.append(lst)
    cod = [format(x, f"0{k}b") for x in range(1 << k)]

    def coste_de(ix):
        c = [0, 0]
        for bi, j in enumerate(ix):
            c[0] += listas[bi][j][0][0]
            c[1] += listas[bi][j][0][1]
        return tuple(c)

    ini = (0,) * k
    cola = [(coste_de(ini), ini)]
    vistos = {ini}
    probadas = 0
    while cola:
        _, ix = heapq.heappop(cola)
        probadas += 1
        if probadas > MAX_COMBINACIONES_EXACTO:
            break
        sig = {}
        for t, (x, comb) in enumerate(filas):
            v = 0
            for bi, j in enumerate(ix):
                v = (v << 1) | ((listas[bi][j][1] >> t) & 1)
            sig[(x, comb)] = v
        trans = {(cod[x], comb): cod[n] for (x, comb), n in base.items()}
        trans.update({(cod[x], comb): cod[n] for (x, comb), n in sig.items()})
        if _arranca(trans, set(e.codigos), k, nc, e.retencion):
            return _sintetizar(e, {**base, **sig}, tipos, nb, criterio, sig, salidas)
        for bi in range(k):
            if ix[bi] + 1 < len(listas[bi]):
                nx = ix[:bi] + (ix[bi] + 1,) + ix[bi + 1:]
                if nx not in vistos:
                    vistos.add(nx)
                    heapq.heappush(cola, (coste_de(nx), nx))
    raise _bad(_m("cnt.e.exacto_tope", n=MAX_COMBINACIONES_EXACTO))


# -- diseño ----------------------------------------------------------------------------------

def disenar_contador(secuencia, biestable="D", nombres_bits: Sequence[str] | None = None,
                     no_usados: str = "indiferente", bits: int | None = None,
                     criterio: str = "literales", preferir_autoarranque: bool = False,
                     salidas: Mapping | None = None, **entradas) -> DisenoContador:
    """Contador síncrono que recorre ``secuencia`` con biestables ``biestable``. Los bits
    se llaman ``nombres_bits`` (el de más peso primero; por defecto Q{n-1} … Q0) y las
    funciones de excitación como en ``seq.sintesis`` (``D_A``, ``J_A``, … o ``D2``, …).
    ``biestable``: un tipo o uno por bit (el de más peso primero). Modos de ``no_usados``:
    docstring del módulo; además, un **código** de n bits manda ahí todos los no usados.
    ``salidas``: salidas de Moore, nombre → códigos en que valen 1. ``entradas`` (sentido,
    habilitación o entradas y acciones): :func:`especificacion`."""
    e = especificacion(secuencia, bits, **entradas)
    destino = None
    if isinstance(no_usados, str) and len(no_usados) == e.bits and not set(no_usados) - {"0", "1"}:
        destino, no_usados = no_usados, "codigo"
    elif no_usados not in MODOS:
        raise _bad(_m("cnt.e.no_usados", x=_campo(no_usados, repr),
                      lista=", ".join((*MODOS, _m("cnt.p.un_codigo")))))
    tipo = _tipos(biestable, e.bits)
    nb = _bits(nombres_bits, e.bits)
    if no_usados == "autoarranque_exacto":
        return _diseno(e, _exacto(e, tipo, nb, criterio, salidas), no_usados)
    if no_usados in ("inicial", "codigo"):
        return _diseno(e, _sintetizar(e, _tabla_base(e, destino or e.codigos[0]), tipo, nb,
                                      criterio, salidas=salidas), no_usados)
    if no_usados == "autoarranque" and e.bits > MAX_BITS_AUTOARRANQUE:
        raise _bad(_m("cnt.e.bits_autoarranque", n=MAX_BITS_AUTOARRANQUE))
    base = _tabla_base(e)
    s = _sintetizar(e, base, tipo, nb, criterio, salidas=salidas)
    d = _diseno(e, s, no_usados)
    if d.autoarranque or not (preferir_autoarranque or no_usados == "autoarranque"):
        return d
    alt = alternativas_minimas(d)
    if alt.ecuaciones_autoarranque is not None:
        return _diseno(e, _con_ecuaciones(s, alt.ecuaciones_autoarranque), no_usados)
    if no_usados == "indiferente":
        return d
    # voraz: fija una fila no usada cada vez
    usados = {int(c, 2) for c in e.codigos}
    fijos: dict = {}
    a = d.analisis
    while not a.autoarranque:
        malas = sorted({(int(u.codigo, 2), u.entrada or 0) for u in a.no_usados
                        if (u.entra_en is None or u.siguiente is None)
                        and (int(u.codigo, 2), u.entrada or 0) not in fijos})
        if not malas:     # quedan ciclos entre filas que sí entran con entradas mezcladas
            malas = sorted({(int(u.codigo, 2), u.entrada or 0) for u in a.no_usados
                            if (int(u.codigo, 2), u.entrada or 0) not in fijos})
        mejor = None
        for fila in malas:
            for y in sorted(usados):
                f2 = {**fijos, fila: y}
                s2 = _sintetizar(e, {**base, **f2}, tipo, nb, criterio, f2, salidas)
                a2 = _diseno(e, s2, no_usados).analisis
                pend = sum(1 for u in a2.no_usados if u.entra_en is None or u.siguiente is None)
                clave = (not a2.autoarranque, pend, s2.coste, fila, y)
                if mejor is None or clave < mejor[0]:
                    mejor = (clave, fila, y, s2, a2)
        _, fila, y, s, a = mejor
        fijos[fila] = y
    return DisenoContador(e, s, a, no_usados)


def _literales(s: Sintesis) -> int:
    return sum(1 for ex in s.ecuaciones.values() for x in walk(ex) if isinstance(x, Var))


def funciones_excitacion(biestable, nombres_bits: Sequence[str]) -> tuple[str, ...]:
    """Nombres de las funciones de excitación (``D_A``, ``J2``, ``K2``, …) en orden."""
    nb = tuple(nombres_bits)
    return tuple(f for f, _, _ in _funciones(_tipos(biestable, len(nb)), nb))


def analizar_contador(secuencia, biestable, ecuaciones: Mapping[str, object],
                      nombres_bits: Sequence[str] | None = None, bits: int | None = None,
                      **entradas) -> AnalisisContador:
    """Análisis de un contador **dado** (el circuito de un enunciado): ``ecuaciones`` da la
    expresión de cada función de excitación (nombres de :func:`funciones_excitacion`) sobre
    los bits y las entradas. Dice si recorre ``secuencia`` y qué hace en cada código no
    usado. ``entradas``: como en :func:`especificacion`."""
    e = especificacion(secuencia, bits, **entradas)
    nb = _bits(nombres_bits, e.bits)
    tipo = _tipos(biestable, e.bits)
    funcs = _funciones(tipo, nb)
    esperadas = {f for f, _, _ in funcs}
    if set(ecuaciones) != esperadas:
        raise _bad(_m("cnt.e.funciones", lista=", ".join(f for f, _, _ in funcs)))
    permitidas = set(nb) | set(e.entradas)
    exprs = {}
    for f, _, _ in funcs:
        ex = ecuaciones[f]
        if not isinstance(ex, BoolExpr):
            try:
                ex = parse_expr(str(ex))
            except ValidationError as err:
                raise _bad(_m("cnt.e.ecuacion", f=f, msg=str(err))) from err
        raras = sorted(set(variables(ex)) - permitidas)
        if raras:
            raise _bad(_m("cnt.e.raras", f=f, lista=", ".join(raras)))
        exprs[f] = ex
    regs = []
    for bi, b in enumerate(nb):
        regs.append((b, tipo[bi], {p: exprs[f] for f, p, kk in funcs if kk == bi}))
    return _analisis_trans(e, _trans_de_circuito(e, C.crear(e.entradas, regs, {})))


# -- temporización ---------------------------------------------------------------------------

def _terminos(ex: BoolExpr) -> list:
    """Suma de productos → lista de términos, cada uno lista de (variable, negada)."""
    if isinstance(ex, Const):
        return []
    ts = ex.args if isinstance(ex, Or) else (ex,)
    out = []
    for t in ts:
        lits = t.args if isinstance(t, _And) else (t,)
        tt = []
        for x in lits:
            if isinstance(x, Var):
                tt.append((x.name, False))
            elif isinstance(x, Not) and isinstance(x.arg, Var):
                tt.append((x.arg.name, True))
            else:     # no es suma de productos: no debería pasar con QM
                raise _bad(_m("cnt.e.ecuacion", f="?", msg=str(ex)))
        out.append(tt)
    return out


def red_temporal(d: DisenoContador, biestable_t: Sequence, puertas: Mapping[str, Sequence],
                 negadas_del_biestable: bool = True) -> TMP.Red:
    """La realización AND-OR del diseño como red de ``seq.temporizacion``.

    ``biestable_t`` = (tcd, tpd, ts, th) de cada biestable. ``puertas``: (tcd, tpd) de
    ``"AND"``, ``"OR"`` y ``"NOT"``. Un término de un literal no lleva AND; una función de
    un término no lleva OR; un literal negado de un bit sale de Q' del biestable (con
    ``negadas_del_biestable``; si no, por un NOT), uno de una entrada, por un NOT. Las
    funciones constantes van a una entrada fija (``CTE``) sin camino desde los biestables."""
    tcd, tpd, ts, th = biestable_t
    s = d.sintesis
    comps = [TMP.registro(f"FF_{b}", tcd, tpd, ts, th) for b in s.bits]
    conex, nots = [], {}
    entradas = list(d.especificacion.entradas)
    usa_cte = False

    def pt(nombre):
        if nombre not in puertas:
            raise _bad(_m("cnt.e.retardo", p=nombre))
        return puertas[nombre]

    def fuente(var, neg):
        origen = f"FF_{var}" if var in s.bits else var
        if not neg or (var in s.bits and negadas_del_biestable):
            return origen
        if var not in nots:
            nots[var] = f"NOT_{var}"
            comps.append(TMP.combinacional(nots[var], *pt("NOT")))
            conex.append((origen, nots[var]))
        return nots[var]

    destino_de = {}
    for f, _, _ in s.funciones:
        ts_ = _terminos(s.ecuaciones[f])
        if not ts_:
            usa_cte = True
            destino_de[f] = ["CTE"]
            continue
        salidas = []
        for j, t in enumerate(ts_):
            if len(t) == 1:
                salidas.append(fuente(*t[0]))
            else:
                g = f"AND_{f}_{j}"
                comps.append(TMP.combinacional(g, *pt("AND")))
                conex.extend((fuente(v, n), g) for v, n in t)
                salidas.append(g)
        if len(salidas) == 1:
            destino_de[f] = salidas
        else:
            g = f"OR_{f}"
            comps.append(TMP.combinacional(g, *pt("OR")))
            conex.extend((o, g) for o in salidas)
            destino_de[f] = [g]
    for f, _, bi in s.funciones:
        for o in destino_de[f]:
            conex.append((o, f"FF_{s.bits[bi]}"))
    if usa_cte:
        entradas.append("CTE")
    return TMP.crear_red(comps, entradas, [], conex)


@dataclass(frozen=True)
class TemporizacionContador:
    periodo_minimo: Decimal | None       # None si falla el hold (ningún periodo vale)
    frecuencia_maxima: Decimal | None    # 1 / periodo mínimo (en las unidades inversas)
    hold_ok: bool
    critico: tuple[str, str] | None
    informe: TMP.Informe


def temporizacion_contador(d: DisenoContador, biestable_t: Sequence, puertas: Mapping[str, Sequence],
                           negadas_del_biestable: bool = True) -> TemporizacionContador:
    """Periodo mínimo y frecuencia máxima del reloj (setup entre biestables) y el hold, con
    ``seq.temporizacion`` sobre :func:`red_temporal`."""
    inf = TMP.analizar(red_temporal(d, biestable_t, puertas, negadas_del_biestable))
    t = inf.periodo_minimo
    crit = (inf.critico.origen, inf.critico.destino) if inf.critico else None
    return TemporizacionContador(t, (Decimal(1) / t) if t else None, inf.hold_ok, crit, inf)


# -- entrada asíncrona -----------------------------------------------------------------------

@dataclass(frozen=True)
class EfectoAsincrono:
    """Con la condición asíncrona: siguiente **efectivo** de cada código (tras el borrado o
    la carga), los estados **transitorios** que aparecen recorriendo la secuencia efectiva
    (se ven un instante tras el flanco) y esa secuencia desde el código de inicio."""

    efectivo: dict                 # código → código estable tras el flanco
    transitorios: tuple[str, ...]
    secuencia: tuple[str, ...]


def con_asincrona(siguiente: Mapping[str, str | None], condicion, carga: str,
                  nombres_bits: Sequence[str], inicio: str) -> EfectoAsincrono:
    """``siguiente``: código → código del contador síncrono (sin entradas; p. ej.
    ``disenar_contador(...).siguiente`` o el de un contador binario). ``condicion``:
    expresión sobre los bits que activa la entrada asíncrona (borrado o carga) y ``carga``
    el código que impone. La entrada se supone mucho más rápida que el periodo."""
    nb = tuple(nombres_bits)
    k = len(nb)
    ex = condicion if isinstance(condicion, BoolExpr) else parse_expr(str(condicion))
    raras = sorted(set(variables(ex)) - set(nb))
    if raras:
        raise _bad(_m("cnt.e.raras", f="CLR", lista=", ".join(raras)))
    carga = _codigos([carga, "0" * k if carga != "0" * k else "1" * k], k)[0]

    def activa(c):
        return bool(_evaluate(ex, {b: int(c[i]) for i, b in enumerate(nb)}))

    if activa(carga):
        raise _bad(_m("cnt.e.constante_asincrona", x=carga))
    efectivo, visto = {}, {}
    for c, n in siguiente.items():
        if n is not None and activa(n):
            visto[c] = n
            efectivo[c] = carga
        else:
            efectivo[c] = n
    sec = [inicio]
    trans = set()
    while True:
        if sec[-1] in visto:
            trans.add(visto[sec[-1]])
        n = efectivo[sec[-1]]
        if n is None or n in sec:
            break
        sec.append(n)
    return EfectoAsincrono(efectivo, tuple(sorted(trans)), tuple(sec))


__all__ = [
    "ACCIONES",
    "MAX_ALTERNATIVAS",
    "MAX_BITS",
    "MAX_BITS_AUTOARRANQUE",
    "MAX_COMBINACIONES_EXACTO",
    "MAX_FILAS_EXACTO",
    "MODOS",
    "AlternativasMinimas",
    "AnalisisContador",
    "CodigoNoUsado",
    "DisenoContador",
    "EfectoAsincrono",
    "Especificacion",
    "Sintesis",
    "TemporizacionContador",
    "alternativas_minimas",
    "analizar_contador",
    "con_asincrona",
    "disenar_contador",
    "especificacion",
    "fsm_secuencia",
    "funciones_excitacion",
    "red_temporal",
    "temporizacion_contador",
]
