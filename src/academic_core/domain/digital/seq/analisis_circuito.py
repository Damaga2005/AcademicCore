# SPDX-License-Identifier: MIT
"""DL-14 Parte B (§22.3-B): análisis completo de circuitos secuenciales (circuito → diagrama).

Dado un :class:`CircuitoSecuencial` (o una red de puertas combinacionales + biestables D/T/JK/SR):
1. Extrae las **ecuaciones de excitación** de cada biestable y las **ecuaciones de estado
   siguiente** ``Q+`` aplicando la ecuación característica del biestable.
2. Construye la **tabla de transición** (estado actual, entrada → excitación, próximo estado,
   salidas) y la **tabla de estados**.
3. Extrae la :class:`FSM`, clasifica **Moore / Mealy**, identifica estados alcanzables e
   inalcanzables y genera el **cronograma** para una secuencia de entrada.
4. Verifica por dos caminos independientes que la simulación del circuito y la simulación de la
   FSM extraída coinciden ciclo a ciclo, y permite comprobar equivalencia frente a una FSM
   objetivo.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from itertools import product

from academic_core.domain.digital.boolean.expr import (
    And,
    BoolExpr,
    Not,
    Or,
    Var,
    Xor,
    evaluate,
    to_text,
)
from academic_core.domain.digital.seq import biestables as B
from academic_core.domain.digital.seq import circuito as C
from academic_core.domain.digital.seq import fsm as F
from academic_core.errors import ValidationError

from academic_core.domain.digital.mensajes import m as _m, registrar

TEXTOS = {
    'dl.ana_cir.t01': 'INVALID_SEQ_CIRCUIT: tipo de biestable no soportado: {p0}',
    'dl.ana_cir.t02': 'INVALID_SEQ_CIRCUIT: inconsistencia Q+ en estado {p0}, entrada {p1}',
    'dl.ana_cir.t03': '1. Ecuaciones de excitación extraídas ({p0} pines).',
    'dl.ana_cir.t04': '2. Ecuaciones de próximo estado Q+ derivadas ({p0} registros) y verificadas fila a fila.',
    'dl.ana_cir.t05': '3. Tabla de transición construida ({p0} filas).',
    'dl.ana_cir.t06': '4. FSM extraída de tipo {p0} ({p1} estados alcanzables, {p2} inalcanzables).',
    'dl.ana_cir.t07': 'INVALID_SEQ_CIRCUIT: estado inicial inválido: {p0}',
    'dl.ana_cir.t08': 'INVALID_SEQ_CIRCUIT: discrepancia circuito vs FSM en ciclo {p0}',
}
registrar(TEXTOS)



@dataclass(frozen=True)
class FilaTransicion:
    """Una fila de la tabla de transición / estados del circuito secuencial."""

    estado: str
    entrada: str
    excitacion: tuple[tuple[str, int], ...]
    siguiente: str
    salidas: tuple[tuple[str, int], ...]


@dataclass(frozen=True)
class PasoCronograma:
    """Un ciclo del cronograma secuencial."""

    ciclo: int
    estado: str
    entrada: str
    salidas: tuple[tuple[str, int], ...]
    siguiente: str


@dataclass(frozen=True)
class AnalisisSecuencial:
    """Resultado completo del análisis circuito → diagrama de estados (§22.3-B)."""

    ecuaciones_excitacion: tuple[tuple[str, str], ...]
    ecuaciones_proximo: tuple[tuple[str, BoolExpr], ...]
    ecuaciones_salida: tuple[tuple[str, BoolExpr], ...]
    tabla_transicion: tuple[FilaTransicion, ...]
    fsm: F.FSM
    tipo: str  # "moore" | "mealy"
    alcanzables: tuple[str, ...]
    inalcanzables: tuple[str, ...]
    pasos: tuple[str, ...]


def _ecuacion_proximo_estado(reg: C.Registro) -> BoolExpr:
    """Deriva la ecuación simbólica Q+ a partir del tipo de biestable y sus pines."""
    q = Var(reg.nombre)
    t = reg.tipo
    if t == "D":
        return reg.pines["D"]
    if t == "T":
        return Xor((reg.pines["T"], q))
    if t == "JK":
        j, k = reg.pines["J"], reg.pines["K"]
        return Or((And((j, Not(q))), And((Not(k), q))))
    if t == "SR":
        s, r = reg.pines["S"], reg.pines["R"]
        return Or((s, And((Not(r), q))))
    raise ValidationError(_m("dl.ana_cir.t01", p0=str(t)))


def _bits_str(valores: Sequence[int]) -> str:
    return "".join(str(b) for b in valores)


def analizar_circuito_secuencial(circ: C.CircuitoSecuencial) -> AnalisisSecuencial:
    """Ejecuta el análisis completo circuito → ecuaciones → tabla → FSM → clasificación."""
    maquina = C.analizar(circ)
    exc_eqs: list[tuple[str, str]] = []
    prox_eqs: list[tuple[str, BoolExpr]] = []
    for reg in circ.registros:
        for pin in B.PINES[reg.tipo]:
            exc_eqs.append((f"{reg.nombre}.{pin}", to_text(reg.pines[pin])))
        prox_eqs.append((f"{reg.nombre}+", _ecuacion_proximo_estado(reg)))
    sal_eqs = tuple((k, circ.salidas[k]) for k in sorted(circ.salidas))

    filas: list[FilaTransicion] = []
    n_reg = len(circ.registros)
    n_ent = len(circ.entradas)
    for bits_q in product((0, 1), repeat=n_reg):
        est = _bits_str(bits_q)
        for bits_x in product((0, 1), repeat=n_ent):
            ent = _bits_str(bits_x)
            env: dict[str, int] = {}
            for r, b in zip(circ.registros, bits_q):
                env[r.nombre] = b
            for e, b in zip(circ.entradas, bits_x):
                env[e] = b
            exc_vals: list[tuple[str, int]] = []
            sig_bits: list[int] = []
            for r, b_q in zip(circ.registros, bits_q):
                pin_vals = {p: int(evaluate(r.pines[p], env)) for p in B.PINES[r.tipo]}
                for p in B.PINES[r.tipo]:
                    exc_vals.append((f"{r.nombre}.{p}", pin_vals[p]))
                sig_bits.append(B.caracteristica(r.tipo, b_q, pin_vals))
            sal_vals = tuple((k, int(evaluate(circ.salidas[k], env))) for k in sorted(circ.salidas))
            filas.append(FilaTransicion(
                estado=est,
                entrada=ent,
                excitacion=tuple(exc_vals),
                siguiente=_bits_str(sig_bits),
                salidas=sal_vals,
            ))

    # Verificación cruzada independiente: la ecuación simbólica Q+ debe coincidir con la tabla
    for fila in filas:
        env_v: dict[str, int] = {}
        for r, ch in zip(circ.registros, fila.estado):
            env_v[r.nombre] = int(ch)
        for e, ch in zip(circ.entradas, fila.entrada):
            env_v[e] = int(ch)
        prox_simb = _bits_str([int(evaluate(eq, env_v)) for _nom, eq in prox_eqs])
        if prox_simb != fila.siguiente:
            raise ValidationError(
                _m("dl.ana_cir.t02", p0=str(fila.estado), p1=str(fila.entrada))
            )

    alc = tuple(sorted(F.alcanzables(maquina)))
    inalc = tuple(sorted(set(maquina.estados) - set(alc)))
    pasos = (
        _m("dl.ana_cir.t03", p0=str(len(exc_eqs))),
        _m("dl.ana_cir.t04", p0=str(len(prox_eqs))),
        _m("dl.ana_cir.t05", p0=str(len(filas))),
        _m("dl.ana_cir.t06", p0=str(maquina.tipo.upper()), p1=str(len(alc)), p2=str(len(inalc))),
    )
    return AnalisisSecuencial(
        ecuaciones_excitacion=tuple(exc_eqs),
        ecuaciones_proximo=tuple(prox_eqs),
        ecuaciones_salida=sal_eqs,
        tabla_transicion=tuple(filas),
        fsm=maquina,
        tipo=maquina.tipo,
        alcanzables=alc,
        inalcanzables=inalc,
        pasos=pasos,
    )


def cronograma_verificado(
    circ: C.CircuitoSecuencial,
    secuencia: Sequence[Mapping[str, int]],
    *,
    estado_inicial: str | None = None,
) -> tuple[PasoCronograma, ...]:
    """Simula ``circ`` y verifica ciclo a ciclo contra la FSM extraída (doble camino)."""
    analisis = analizar_circuito_secuencial(circ)
    maquina = analisis.fsm
    ini = estado_inicial if estado_inicial is not None else _bits_str([r.inicial for r in circ.registros])
    if ini not in maquina.estados:
        raise ValidationError(_m("dl.ana_cir.t07", p0=repr(ini)))

    # Camino 1: simulación directa del circuito
    estado_act = {r.nombre: int(ch) for r, ch in zip(circ.registros, ini)}
    pasos_circ: list[PasoCronograma] = []
    entradas_fsm: list[int] = []
    for idx, ent_map in enumerate(secuencia):
        bits_x = [int(ent_map[e]) for e in circ.entradas]
        ent_s = _bits_str(bits_x)
        ent_cod = 0
        for b in bits_x:
            ent_cod = (ent_cod << 1) | b
        entradas_fsm.append(ent_cod)
        est_s = _bits_str([estado_act[r.nombre] for r in circ.registros])
        env = {**estado_act, **{e: int(ent_map[e]) for e in circ.entradas}}
        sal = tuple((k, int(evaluate(circ.salidas[k], env))) for k in sorted(circ.salidas))
        sig_map: dict[str, int] = {}
        for r in circ.registros:
            pin_vals = {p: int(evaluate(r.pines[p], env)) for p in B.PINES[r.tipo]}
            sig_map[r.nombre] = B.caracteristica(r.tipo, estado_act[r.nombre], pin_vals)
        sig_s = _bits_str([sig_map[r.nombre] for r in circ.registros])
        pasos_circ.append(PasoCronograma(idx, est_s, ent_s, sal, sig_s))
        estado_act = sig_map

    # Camino 2 (oráculo independiente): simulación sobre la FSM extraída
    maquina_ini = replace(maquina, inicial=ini)
    traza_fsm, _final = F.simular(maquina_ini, entradas_fsm)
    n_sal = len(maquina.salidas)
    for pc, pf in zip(pasos_circ, traza_fsm):
        sal_circ = _bits_str([v for _k, v in pc.salidas])
        sal_fsm = format(int(pf.salida), f"0{n_sal}b") if n_sal else ""
        if pc.estado != pf.estado or pc.siguiente != pf.siguiente or sal_circ != sal_fsm:
            raise ValidationError(
                _m("dl.ana_cir.t08", p0=str(pc.ciclo))
            )
    return tuple(pasos_circ)


def verificar_equivalencia_con_fsm(circ: C.CircuitoSecuencial, referencia: F.FSM) -> tuple[bool, tuple[str, ...] | None]:
    """Comprueba si el circuito secuencial es equivalente a una FSM de referencia.

    Devuelve ``(True, None)`` si son equivalentes o ``(False, secuencia_distintiva)`` si difieren.
    """
    extraida = C.analizar(circ)
    if F.equivalentes(extraida, referencia):
        return True, None
    sec = F.distinguir(extraida, referencia)
    return False, tuple(sec) if sec is not None else None
