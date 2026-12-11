# SPDX-License-Identifier: MIT
"""Síntesis de FSM (§8.3): asignación de estados, ecuaciones de excitación y circuito.

1. **Asignación**: binaria (en el orden de los estados), Gray, *one-hot* o un diccionario
   estado → código. Bits ``Q{k-1} … Q0`` (el de más peso a la izquierda) salvo que se den
   nombres.
2. **Tabla de transición codificada**: para cada código usado y cada combinación, código
   siguiente, salidas y entradas de cada biestable por su tabla de excitación
   (``biestables.excitacion``; indiferentes donde la tabla lo dice).
3. **Códigos no usados**: ``"indiferente"`` (todo indiferente; el comportamiento real se
   informa en :func:`recuperacion`) o ``"inicial"`` (van al código del estado inicial con
   salidas a 0, la «recuperación» de §8.3).
4. **Minimización** de cada función con Quine-McCluskey de DL-2 (mínimo certificado).
   Variables: bits de estado y entradas; las salidas Moore solo con los bits de estado.
5. :func:`verificar` **no** reutiliza la tabla: evalúa las ecuaciones minimizadas con la
   característica de cada biestable y compara siguiente y salidas con la FSM en todos los
   códigos usados y todas las combinaciones; además, :func:`a_circuito` + análisis +
   :func:`fsm.distinguir` comprueban la equivalencia FSM ↔ circuito desde el inicial.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from academic_core.domain.digital.boolean.expr import (
    VAR_RE,
    BoolExpr,
    Const,
    evaluate,
    to_text,
)
from academic_core.domain.digital.boolean.qm import quine_mccluskey
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.seq import biestables as B
from academic_core.domain.digital.seq import circuito as C
from academic_core.domain.digital.seq.fsm import FSM, bits_estado, distinguir
from academic_core.domain.entities import DomainError
from academic_core.errors import ValidationError

#: textos (DL-13 corte 20)
TEXTOS = {
    "sint.e.asignacion": "la asignación tiene que dar a cada estado un código de bits de la misma longitud",
    "sint.e.mismo_codigo": "dos estados con el mismo código",
    "sint.e.metodo": "asignación desconocida {x}: {lista}",
    "sint.e.no_usados": "tratamiento de códigos no usados desconocido {x}: {lista}",
    "sint.e.nombres_bit": "hacen falta {k} nombres de bit",
    "sint.e.variable": "«{v}» no vale como variable de una ecuación (una letra y subíndice opcional)",
    "sint.e.chocan": "los nombres de bits y de entradas chocan",
    "sint.e.demasiadas": "demasiadas variables para minimizar ({n} > {m})",
    "sint.p.asignacion": "asignación ({metodo}): {lista}",
    "sint.p.dada": "dada",
    "sint.p.biestables": "biestables {tipo}, {k} bits ({bits}); códigos no usados: {nu}",
}
registrar(TEXTOS)

METODOS = ("binario", "gray", "one-hot")
NO_USADOS = ("indiferente", "inicial")
MAX_VARIABLES = 10


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_FSM_SYNTHESIS: {msg}"), msg)


def codificar(estados: Sequence[str], metodo="binario") -> dict[str, str]:
    """Código (cadena de bits) de cada estado."""
    estados = list(estados)
    n = len(estados)
    if isinstance(metodo, Mapping):
        cod = {e: str(metodo.get(e, "")).replace(" ", "") for e in estados}
        largos = {len(v) for v in cod.values()}
        if len(largos) != 1 or 0 in largos or any(set(v) - {"0", "1"} for v in cod.values()):
            raise _bad(_m("sint.e.asignacion"))
        if len(set(cod.values())) != n:
            raise _bad(_m("sint.e.mismo_codigo"))
        return cod
    if metodo not in METODOS:
        raise _bad(_m("sint.e.metodo", x=_campo(metodo, repr), lista=", ".join(METODOS)))
    if metodo == "one-hot":
        return {e: format(1 << (n - 1 - i), f"0{n}b") for i, e in enumerate(estados)}
    k = max(1, bits_estado(n))
    if metodo == "binario":
        return {e: format(i, f"0{k}b") for i, e in enumerate(estados)}
    return {e: format(i ^ (i >> 1), f"0{k}b") for i, e in enumerate(estados)}


@dataclass
class FilaTransicion:
    codigo: str
    comb: int
    siguiente: str
    salida: str
    excitacion: dict          # función → 0/1/None


@dataclass
class SintesisFSM:
    fsm: FSM
    biestable: str
    codigos: dict             # estado → código
    bits: tuple[str, ...]     # nombres de los bits, el de más peso primero
    no_usados: str
    filas: list
    ecuaciones: dict          # función → BoolExpr (D2, J1, K1, …, salidas)
    minimos: dict = field(repr=False)   # función → ResultadoQM
    unos: dict = field(repr=False)
    indiferentes: dict = field(repr=False)
    variables: dict = field(repr=False)  # función → nombres de variables
    pasos: list = field(default_factory=list)


def _funciones_biestable(tipo: str, bits: Sequence[str]) -> list[tuple[str, str, int]]:
    """(nombre de función, pin, índice del bit)."""
    out = []
    for k, b in enumerate(bits):
        for p in B.PINES[tipo]:
            out.append((f"{p}{b[1:] if b.startswith('Q') else '_' + b}", p, k))
    return out


def sintetizar(m: FSM, codificacion="binario", biestable: str = "D",
               no_usados: str = "indiferente", nombres_bits: Sequence[str] | None = None,
               criterio: str = "literales") -> SintesisFSM:
    tipo = B.tipo_valido(biestable)
    if no_usados not in NO_USADOS:
        raise _bad(_m("sint.e.no_usados", x=_campo(no_usados, repr), lista=", ".join(NO_USADOS)))
    cod = codificar(m.estados, codificacion)
    k = len(next(iter(cod.values())))
    bits = tuple(nombres_bits) if nombres_bits is not None else tuple(f"Q{k - 1 - i}" for i in range(k))
    if len(bits) != k:
        raise _bad(_m("sint.e.nombres_bit", k=k))
    for v in list(bits) + list(m.entradas):
        if not VAR_RE.match(v):
            raise _bad(_m("sint.e.variable", v=v))
    if len(set(bits) | set(m.entradas)) != k + len(m.entradas):
        raise _bad(_m("sint.e.chocan"))
    n_in = len(m.entradas)
    nv = k + n_in
    if nv > MAX_VARIABLES:
        raise _bad(_m("sint.e.demasiadas", n=nv, m=MAX_VARIABLES))
    vars_todas = tuple(bits) + tuple(m.entradas)
    por_codigo = {int(v, 2): e for e, v in cod.items()}
    funcs = _funciones_biestable(tipo, bits)
    unos = {f: set() for f, _, _ in funcs}
    indif = {f: set() for f, _, _ in funcs}
    salidas_n = list(m.salidas)
    for s in salidas_n:
        unos[s], indif[s] = set(), set()
    filas = []
    ini = int(cod[m.inicial], 2)
    pasos = [_m("sint.p.asignacion",
                metodo=codificacion if isinstance(codificacion, str) else _m("sint.p.dada"),
                lista=", ".join(f"{e}={cod[e]}" for e in m.estados)),
             _m("sint.p.biestables", tipo=tipo, k=k, bits=", ".join(bits), nu=no_usados)]
    for code in range(1 << k):
        e = por_codigo.get(code)
        for comb in range(1 << n_in):
            idx = (code << n_in) | comb
            idx_moore = code
            if e is None:
                if no_usados == "indiferente":
                    for f, _, _ in funcs:
                        indif[f].add(idx)
                    for s in salidas_n:
                        (indif[s]).add(idx_moore if m.tipo == "moore" else idx)
                    continue
                nxt, out = ini, "0" * len(salidas_n)
            else:
                nxt, out = int(cod[m.siguiente[(e, comb)]], 2), m.sal(e, comb)
            exc = {}
            for f, p, bi in funcs:
                q = (code >> (k - 1 - bi)) & 1
                qn = (nxt >> (k - 1 - bi)) & 1
                v = B.excitacion(tipo, q, qn)[p]
                exc[f] = v
                if v is None:
                    indif[f].add(idx)
                elif v:
                    unos[f].add(idx)
            for j, s in enumerate(salidas_n):
                if out[j] == "1":
                    unos[s].add(idx_moore if m.tipo == "moore" else idx)
            filas.append(FilaTransicion(format(code, f"0{k}b"), comb, format(nxt, f"0{k}b"), out, exc))
    ecuaciones, minimos, variables = {}, {}, {}
    for f, _, _ in funcs:
        variables[f] = vars_todas
    for s in salidas_n:
        if m.tipo == "moore":
            variables[s] = tuple(bits)
            indif[s] -= unos[s]
        else:
            variables[s] = vars_todas
    for f in list(unos):
        vs = variables[f]
        r = quine_mccluskey(len(vs), sorted(unos[f]), sorted(indif[f] - unos[f]), nombres=vs,
                            criterio=criterio)
        minimos[f] = r
        ecuaciones[f] = r.minima.expr
        pasos.append(f"{f} = Σm({', '.join(map(str, sorted(unos[f])))})"
                     + (f" + d({', '.join(map(str, sorted(indif[f] - unos[f])))})" if indif[f] - unos[f] else "")
                     + f" → {ecuacion_texto(r.minima.expr)}")
    return SintesisFSM(m, tipo, cod, bits, no_usados, filas, ecuaciones, minimos,
                       {f: frozenset(v) for f, v in unos.items()},
                       {f: frozenset(v - unos[f]) for f, v in indif.items()}, variables, pasos)


def a_circuito(s: SintesisFSM) -> C.CircuitoSecuencial:
    """El circuito de las ecuaciones minimizadas (registros con el código inicial)."""
    ini = s.codigos[s.fsm.inicial]
    regs = []
    funcs = _funciones_biestable(s.biestable, s.bits)
    for bi, b in enumerate(s.bits):
        pines = {p: s.ecuaciones[f] for f, p, k in funcs if k == bi}
        regs.append((b, s.biestable, pines, int(ini[bi])))
    return C.crear(s.fsm.entradas, regs, {o: s.ecuaciones[o] for o in s.fsm.salidas})


@dataclass
class Verificacion:
    ok: bool
    discrepancias: list
    equivalente: bool
    contraejemplo: list | None


def verificar(s: SintesisFSM) -> Verificacion:
    """Evalúa las ecuaciones (no la tabla) con la característica de cada biestable."""
    m = s.fsm
    n_in = len(m.entradas)
    funcs = _funciones_biestable(s.biestable, s.bits)
    malas = []
    for e in m.estados:
        code = s.codigos[e]
        for comb in range(m.n_comb):
            env = {b: int(code[i]) for i, b in enumerate(s.bits)}
            env.update({x: (comb >> (n_in - 1 - j)) & 1 for j, x in enumerate(m.entradas)})
            nxt = ""
            for bi, b in enumerate(s.bits):
                pins = {p: evaluate(s.ecuaciones[f], env) for f, p, kk in funcs if kk == bi}
                qn = B.caracteristica(s.biestable, env[b], pins)
                nxt += "?" if qn is None else str(qn)
            out = "".join(str(evaluate(s.ecuaciones[o], env)) for o in m.salidas)
            esperado = s.codigos[m.siguiente[(e, comb)]]
            if nxt != esperado or out != m.sal(e, comb):
                malas.append((e, comb, nxt, out, esperado, m.sal(e, comb)))
    try:
        cx = distinguir(m, C.analizar(a_circuito(s), solo_alcanzables=True), m.inicial,
                        s.codigos[m.inicial])
    except DomainError:   # SR prohibido en un código alcanzable: no se da por equivalente
        cx = ["error"]
    return Verificacion(not malas and cx is None, malas, cx is None, cx)


@dataclass
class Recuperacion:
    codigo: str
    alcanza_usado: bool        # para toda secuencia acaba en un código usado
    destinos: dict             # comb → código siguiente
    sin_salida: bool           # hay un ciclo solo de códigos no usados


def recuperacion(s: SintesisFSM) -> list[Recuperacion]:
    """Qué hace el circuito sintetizado en cada código **no usado** (estados ilegales)."""
    c = a_circuito(s)
    k, nc = len(s.bits), s.fsm.n_comb
    usados = {int(v, 2) for v in s.codigos.values()}
    sig = {}
    for code in range(1 << k):
        for comb in range(nc):
            try:
                sig[(code, comb)] = C.paso(c, code, comb)[0]
            except DomainError:
                sig[(code, comb)] = None
    ilegales = [x for x in range(1 << k) if x not in usados]
    # códigos no usados desde los que alguna secuencia se queda para siempre fuera
    atrapa = set(ilegales)
    cambio = True
    while cambio:   # mayor punto fijo: x ∈ atrapa si algún sucesor está en atrapa
        cambio = False
        for x in list(atrapa):
            if not any(sig[(x, cb)] in atrapa or sig[(x, cb)] is None for cb in range(nc)):
                atrapa.discard(x)
                cambio = True
    out = []
    for x in ilegales:
        out.append(Recuperacion(format(x, f"0{k}b"), x not in atrapa,
                                {cb: (None if sig[(x, cb)] is None else format(sig[(x, cb)], f"0{k}b"))
                                 for cb in range(nc)}, x in atrapa))
    return out


def ecuacion_texto(e: BoolExpr) -> str:
    return "0" if e == Const(0) else to_text(e)
