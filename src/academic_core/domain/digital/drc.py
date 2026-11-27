# SPDX-License-Identifier: MIT
"""DRC básico de diseños ``digital-design/1`` (DL-0, §6.4).

Trabaja sobre los **datos** del diseño (``elements`` y ``wires`` tal como los
guarda ``application/digital_design.py``), no sobre el objeto de aplicación,
para que el dominio no dependa de la capa de aplicación. Por eso puede revisar
también un JSON que el editor nunca habría dejado construir (cables duplicados,
referencias a elementos que no existen, pines fuera de rango).

Reglas de §6.4 y estado en DL-0:

========  ============================================  ==========  ==================
Id        Regla                                         Gravedad    Estado
========  ============================================  ==========  ==================
DRC-01    Pin de entrada sin conectar                   error       hecha
DRC-02    Salida de puerta sin uso                      aviso       **no aplicable**:
                                                                    digital-design/1 no
                                                                    tiene bloques de
                                                                    salida, toda puerta
                                                                    final es salida
DRC-02b   Entrada (INPUT) que no alimenta nada          aviso       hecha (sustituta)
DRC-03    Dos fuentes en el mismo pin (cortocircuito)   error       hecha
DRC-04    Bucle combinacional                           error       hecha (no hay
                                                                    elementos de memoria)
DRC-05    Entrada sin estímulo válido                   aviso       hecha
DRC-06    Fan-out mayor que N                           aviso       hecha (N = 8)
DRC-07    Nombre no válido / referencia inexistente     error       hecha
DRC-08    Bus con anchuras incompatibles                error       **no aplicable**:
                                                                    no hay buses (DL-3)
DRC-09    Puerta con entradas repetidas                 info        hecha (NAND(x,x) y NOR(x,x)
                                                                    son inversores: no se avisan)
DRC-10    Lógica redundante                             info        hecha: patrón ``x``/``x'``
                                                                    y, por tabla, puertas
                                                                    constantes o iguales a
                                                                    una entrada
DRC-11    Pin fuera del rango de la puerta / tipo       error       hecha (extra)
          desconocido
========  ============================================  ==========  ==================
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from academic_core.domain.circuits.digital.components import ARITY_RANGE, GateKind
from academic_core.errors import ValidationError

INPUT = "INPUT"
GATES = tuple(k.value for k in GateKind)
MODES = ("const", "toggle", "pattern")
DEFAULT_MAX_FANOUT = 8
#: Tope de entradas por puerta de digital-design/1 (``MAX_ARITY`` del editor; el
#: motor F8-Q admite más). Una prueba comprueba que ambos valores coinciden.
DESIGN_MAX_ARITY = 8
_ID = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,31}\Z")
_ORDER = {"error": 0, "aviso": 1, "info": 2}
#: Reglas que DL-0 sabe comprobar (las no aplicables están documentadas arriba).
RULES = ("DRC-01", "DRC-02b", "DRC-03", "DRC-04", "DRC-05", "DRC-06", "DRC-07",
         "DRC-09", "DRC-10", "DRC-11")
NOT_APPLICABLE = {"DRC-02": "digital-design/1 no tiene bloques de salida",
                  "DRC-08": "digital-design/1 no tiene buses"}


@dataclass(frozen=True, order=True)
class Hallazgo:
    """Un problema detectado, con arreglo sugerido."""

    gravedad: str     # "error" | "aviso" | "info"
    regla: str
    elemento: str
    mensaje: str
    arreglo: str

    def __post_init__(self):
        if self.gravedad not in _ORDER:
            raise ValidationError(f"INVALID_DRC: gravedad desconocida {self.gravedad!r}")


def _sort_key(h: Hallazgo):
    return (_ORDER[h.gravedad], h.regla, h.elemento, h.mensaje)


def check_design(elements: Mapping[str, Mapping], wires: Iterable,
                 *, max_fanout: int = DEFAULT_MAX_FANOUT) -> tuple[Hallazgo, ...]:
    """Revisa un diseño y devuelve los hallazgos ordenados (errores primero)."""
    if not isinstance(elements, Mapping):
        raise ValidationError("INVALID_DRC: elements debe ser un diccionario id → elemento")
    if isinstance(max_fanout, bool) or not isinstance(max_fanout, int) or max_fanout < 1:
        raise ValidationError("INVALID_DRC: max_fanout debe ser un entero ≥ 1")
    out: list[Hallazgo] = []
    add = out.append

    # DRC-07 / DRC-11: nombres y tipos
    gates: dict[str, tuple[str, int]] = {}
    for eid, e in elements.items():
        if not isinstance(eid, str) or not _ID.fullmatch(eid):
            add(Hallazgo("error", "DRC-07", str(eid), f"nombre no válido {eid!r}",
                         "usa letras, dígitos o _ (máx. 32) sin empezar por dígito"))
        kind = e.get("type") if isinstance(e, Mapping) else None
        if kind == INPUT:
            if e.get("mode") not in MODES:
                add(Hallazgo("aviso", "DRC-05", str(eid), "entrada sin estímulo válido",
                             "elige un modo: const, toggle o pattern"))
        elif kind in GATES:
            n = e.get("n")
            lo, hi = ARITY_RANGE[GateKind(kind)]
            hi = min(hi, DESIGN_MAX_ARITY)
            if isinstance(n, bool) or not isinstance(n, int) or not lo <= n <= hi:
                add(Hallazgo("error", "DRC-11", str(eid),
                             f"{kind} con {n!r} entradas (admite {lo} a {hi})",
                             "corrige el número de entradas"))
                continue
            gates[eid] = (kind, n)
        else:
            add(Hallazgo("error", "DRC-11", str(eid), f"tipo de elemento desconocido {kind!r}",
                         "bórralo o cámbialo por una entrada o una puerta"))

    # Cables: DRC-03 (dos fuentes en un pin), DRC-07 (referencias), DRC-11 (pin)
    src_of: dict[tuple[str, int], str] = {}
    fanout: dict[str, int] = {}
    for w in wires:
        try:
            s, d, p = w
        except (TypeError, ValueError):
            add(Hallazgo("error", "DRC-07", "?", f"cable mal formado {w!r}",
                         "un cable es (origen, puerta, pin)"))
            continue
        if s not in elements:
            add(Hallazgo("error", "DRC-07", str(d), f"el cable viene de {s!r}, que no existe",
                         "borra el cable o crea el elemento"))
            continue
        if d not in elements:
            add(Hallazgo("error", "DRC-07", str(s), f"el cable va a {d!r}, que no existe",
                         "borra el cable o crea el elemento"))
            continue
        if d not in gates:
            if elements[d].get("type") == INPUT:
                add(Hallazgo("error", "DRC-11", str(d), "un cable entra en una entrada (INPUT)",
                             "las entradas no tienen pines de entrada"))
            continue
        if isinstance(p, bool) or not isinstance(p, int) or not 0 <= p < gates[d][1]:
            add(Hallazgo("error", "DRC-11", str(d), f"el pin {p!r} no existe en {d}",
                         f"usa un pin de 0 a {gates[d][1] - 1}"))
            continue
        prev = src_of.get((d, p))
        if prev is not None:
            add(Hallazgo("error", "DRC-03", str(d),
                         f"el pin {p} de {d} recibe dos fuentes ({prev} y {s}): cortocircuito",
                         "deja una sola fuente en el pin"))
            continue
        src_of[(d, p)] = s
        fanout[s] = fanout.get(s, 0) + 1

    # DRC-01, DRC-09, DRC-10
    for gid, (kind, n) in sorted(gates.items()):
        ins = [src_of.get((gid, p)) for p in range(n)]
        for p, s in enumerate(ins):
            if s is None:
                add(Hallazgo("error", "DRC-01", gid, f"pin {p} sin conectar",
                             "conecta una entrada u otra puerta"))
        conn = [s for s in ins if s is not None]
        reps = sorted({s for s in conn if conn.count(s) > 1})
        if kind in ("NAND", "NOR") and len(conn) == n and len(set(conn)) == 1:
            reps = []  # NAND(x, x) / NOR(x, x): inversor por diseño (síntesis solo NAND/NOR)
        if reps:
            add(Hallazgo("info", "DRC-09", gid,
                         f"{kind} recibe varias veces {', '.join(reps)}",
                         "es simplificable (idempotencia o, en XOR, cancelación)"))
        if kind in ("AND", "NAND", "OR", "NOR"):
            for s in set(conn):
                if s in gates and gates[s] == ("NOT", 1):
                    x = src_of.get((s, 0))
                    if x is not None and x in conn:
                        val = {"AND": "0", "NAND": "1", "OR": "1", "NOR": "0"}[kind]
                        add(Hallazgo("info", "DRC-10", gid,
                                     f"{kind} recibe {x} y su negación ({s}): vale siempre {val}",
                                     "simplifica: x·x' = 0, x + x' = 1"))

    # DRC-02b y DRC-06
    for eid, e in sorted(elements.items(), key=lambda kv: str(kv[0])):
        if isinstance(e, Mapping) and e.get("type") == INPUT and fanout.get(eid, 0) == 0:
            add(Hallazgo("aviso", "DRC-02b", str(eid), "la entrada no alimenta ninguna puerta",
                         "conéctala o bórrala"))
        if fanout.get(eid, 0) > max_fanout:
            add(Hallazgo("aviso", "DRC-06", str(eid),
                         f"fan-out {fanout[eid]} mayor que {max_fanout}",
                         "reparte la carga con un buffer o duplica la puerta"))

    # DRC-04: bucle combinacional (Tarjan iterativo sobre puertas)
    succ: dict[str, list[str]] = {g: [] for g in gates}
    for (d, _p), s in src_of.items():
        if s in gates:
            succ[s].append(d)
    for comp in _sccs(succ):
        if len(comp) > 1 or comp[0] in succ[comp[0]]:
            add(Hallazgo("error", "DRC-04", comp[0],
                         "bucle combinacional entre " + ", ".join(comp),
                         "rompe la realimentación (no hay biestables hasta DL-8)"))

    # DRC-10 (semántico): con el diseño sin errores, cada puerta se traduce a expresión
    # y se mira su tabla: salida constante, o igual a una entrada (o a su negación).
    if not any(h.gravedad == "error" for h in out) and gates:
        out.extend(_redundancias(elements, src_of, gates,
                                 {h.elemento for h in out if h.regla in ("DRC-09", "DRC-10")}))

    return tuple(sorted(out, key=_sort_key))


def _redundancias(elements, src_of, gates, ya: set[str]) -> list[Hallazgo]:
    from academic_core.domain.digital.boolean.truth import MAX_VARIABLES, truth_table
    from academic_core.domain.digital.circuit_expr import exprs_sin_comprobar

    f = exprs_sin_comprobar(elements, [(s, d, p) for (d, p), s in src_of.items()])
    if len(f.orden) > MAX_VARIABLES:
        return []
    tt = truth_table(dict(f.exprs), f.orden)
    nombre = {v: i for i, v in f.variables}
    full = tt.full
    cols = {v: truth_table(_var(v), f.orden).ones[0] for v in f.orden}
    out = []
    for g in sorted(gates):
        if g in ya:
            continue
        m = tt.ones[tt.outputs.index(g)]
        if m in (0, full):
            out.append(Hallazgo("info", "DRC-10", g,
                                f"{gates[g][0]} vale siempre {1 if m else 0} para cualquier entrada",
                                "sustitúyela por la constante o revisa el cableado"))
            continue
        if gates[g] == ("NOT", 1) and src_of.get((g, 0)) in nombre:
            continue  # un inversor de una entrada es su negación por diseño
        if gates[g][0] in ("NAND", "NOR") and src_of.get((g, 0)) in nombre and \
                {src_of.get((g, p)) for p in range(gates[g][1])} == {src_of.get((g, 0))}:
            continue  # NAND(x, x) / NOR(x, x) de una entrada: inversor por diseño
        for v, c in cols.items():
            if m in (c, full ^ c) and not (len(f.orden) == 1 and gates[g][0] == "NOT"):
                neg = "" if m == c else " negada"
                out.append(Hallazgo("info", "DRC-10", g,
                                    f"{gates[g][0]} equivale a la entrada {nombre[v]}{neg}",
                                    "la puerta es redundante: simplifica la lógica"))
                break
    return out


def _var(name: str):
    from academic_core.domain.digital.boolean.expr import Var
    return Var(name)


def _sccs(succ: Mapping[str, list[str]]) -> list[list[str]]:
    """Componentes fuertemente conexas (Tarjan, sin recursión), en orden determinista."""
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    on: set[str] = set()
    stack: list[str] = []
    out: list[list[str]] = []
    counter = 0
    for root in sorted(succ):
        if root in index:
            continue
        work = [(root, iter(sorted(succ[root])))]
        index[root] = low[root] = counter
        counter += 1
        stack.append(root)
        on.add(root)
        while work:
            v, it = work[-1]
            advanced = False
            for w in it:
                if w not in index:
                    index[w] = low[w] = counter
                    counter += 1
                    stack.append(w)
                    on.add(w)
                    work.append((w, iter(sorted(succ[w]))))
                    advanced = True
                    break
                if w in on:
                    low[v] = min(low[v], index[w])
            if advanced:
                continue
            work.pop()
            if work:
                low[work[-1][0]] = min(low[work[-1][0]], low[v])
            if low[v] == index[v]:
                comp = []
                while True:
                    w = stack.pop()
                    on.discard(w)
                    comp.append(w)
                    if w == v:
                        break
                out.append(sorted(comp))
    return sorted(out)
