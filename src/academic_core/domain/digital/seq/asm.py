# SPDX-License-Identifier: MIT
"""DL-16 (§22.3-G y §22.4): cartas ASM, camino de datos, microprogramación y FSM concurrentes.

Incluye:
- Modelo de **carta ASM** (caja de estado con salidas Moore, decisiones y salidas condicionales
  Mealy), simulación directa y conversión exacta ``carta ASM → FSM`` con verificación ciclo a ciclo.
- Ejemplos de libro unidad de control + camino de datos: **multiplicador por sumas y
  desplazamientos** y **contador de unos**, verificados contra oráculos aritméticos exactos.
- **Control microprogramado** (memoria de control, secuenciador, ejecución paso a paso).
- **Máquinas de estados concurrentes** con protocolo petición/acuse y detección de interbloqueo.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from itertools import product

from academic_core.domain.digital.seq import fsm as F
from academic_core.errors import ValidationError

from academic_core.domain.digital.mensajes import m as _m, registrar

TEXTOS = {
    'dl.asm.t01': 'INVALID_ASM: estado desconocido: {p0}',
    'dl.asm.t02': 'INVALID_ASM: ninguna rama coincide en {p0} para {p1}',
    'dl.asm.t03': 'INVALID_ASM: entrada inválida en ciclo {p0}',
    'dl.asm.t04': 'INVALID_ASM: estado inicial {p0} no está en bloques',
    'dl.asm.t05': 'INVALID_ASM: estado siguiente desconocido: {p0}',
    'dl.asm.t06': 'INVALID_ASM: bits debe estar entre 1 y 16',
    'dl.asm.t07': 'INVALID_ASM: operandos fuera de [0, {p0}]',
    'dl.asm.t08': 'cargar M, Q, A=0, cnt=N',
    'dl.asm.t09': 'Q[0]=1 -> A=A+M; desplazar (A,Q)>>1; cnt--',
    'dl.asm.t10': 'Q[0]=0 -> desplazar (A,Q)>>1; cnt--',
    'dl.asm.t11': 'INVALID_ASM: palabra o bits fuera de rango',
    'dl.asm.t12': 'INVALID_ASM: discrepancia en contador de unos',
    'dl.asm.t13': 'INVALID_ASM: dirección inicial de microprograma inexistente: {p0}',
    'dl.asm.t14': 'INVALID_ASM: salto a dirección inexistente: {p0}',
}
registrar(TEXTOS)



@dataclass(frozen=True)
class RamaASM:
    """Rama de decisión dentro de un bloque ASM.

    ``condicion`` es un mapeo parcial ``{nombre_entrada: 0|1}``; una rama con ``condicion={}``
    actúa como rama por defecto.
    """

    condicion: tuple[tuple[str, int], ...]
    salidas_condicionales: tuple[str, ...]
    siguiente: str


@dataclass(frozen=True)
class BloqueASM:
    """Caja de estado ASM con salidas incondicionales (Moore) y ramas de decisión."""

    estado: str
    salidas_moore: tuple[str, ...]
    ramas: tuple[RamaASM, ...]


@dataclass(frozen=True)
class CartaASM:
    """Carta ASM completa y determinista."""

    entradas: tuple[str, ...]
    salidas: tuple[str, ...]
    inicial: str
    bloques: tuple[BloqueASM, ...]

    def bloque(self, estado: str) -> BloqueASM:
        for b in self.bloques:
            if b.estado == estado:
                return b
        raise ValidationError(_m("dl.asm.t01", p0=repr(estado)))


@dataclass(frozen=True)
class PasoASM:
    ciclo: int
    estado: str
    entradas: tuple[tuple[str, int], ...]
    salidas_activas: tuple[str, ...]
    siguiente: str


def _evaluar_bloque(bloque: BloqueASM, ent: Mapping[str, int]) -> tuple[tuple[str, ...], str]:
    for rama in bloque.ramas:
        if all(ent[k] == v for k, v in rama.condicion):
            activas = tuple(sorted(set(bloque.salidas_moore) | set(rama.salidas_condicionales)))
            return activas, rama.siguiente
    raise ValidationError(_m("dl.asm.t02", p0=str(bloque.estado), p1=str(dict(ent))))


def simular_asm(carta: CartaASM, secuencia: Sequence[Mapping[str, int]]) -> tuple[PasoASM, ...]:
    """Simula directamente una carta ASM ciclo a ciclo."""
    estado = carta.inicial
    traza: list[PasoASM] = []
    for idx, ent in enumerate(secuencia):
        if any(e not in ent or ent[e] not in (0, 1) for e in carta.entradas):
            raise ValidationError(_m("dl.asm.t03", p0=str(idx)))
        bl = carta.bloque(estado)
        activas, sig = _evaluar_bloque(bl, ent)
        traza.append(PasoASM(idx, estado, tuple((e, int(ent[e])) for e in carta.entradas), activas, sig))
        estado = sig
    return tuple(traza)


def asm_a_fsm(carta: CartaASM) -> F.FSM:
    """Convierte una carta ASM en una :class:`FSM` (Moore si no hay salidas condicionales)."""
    estados = tuple(b.estado for b in carta.bloques)
    if carta.inicial not in estados:
        raise ValidationError(_m("dl.asm.t04", p0=repr(carta.inicial)))
    n_ent = len(carta.entradas)
    es_mealy = any(r.salidas_condicionales for b in carta.bloques for r in b.ramas)
    siguiente: dict[tuple[str, int], str] = {}
    salida: dict = {}

    for b in carta.bloques:
        for bits in product((0, 1), repeat=n_ent):
            ent = dict(zip(carta.entradas, bits))
            cod = 0
            for bit in bits:
                cod = (cod << 1) | bit
            activas, sig = _evaluar_bloque(b, ent)
            if sig not in estados:
                raise ValidationError(_m("dl.asm.t05", p0=repr(sig)))
            siguiente[(b.estado, cod)] = sig
            sal_str = "".join("1" if s in activas else "0" for s in carta.salidas)
            if es_mealy:
                salida[(b.estado, cod)] = sal_str
            else:
                salida[b.estado] = sal_str

    return F.FSM(
        tipo="mealy" if es_mealy else "moore",
        entradas=carta.entradas,
        salidas=carta.salidas,
        estados=estados,
        inicial=carta.inicial,
        siguiente=siguiente,
        salida=salida,
    )


def verificar_asm_vs_fsm(carta: CartaASM, secuencia: Sequence[Mapping[str, int]]) -> bool:
    """Verifica que la simulación directa de la carta ASM y su FSM sintetizada coinciden."""
    traza_asm = simular_asm(carta, secuencia)
    maquina = asm_a_fsm(carta)
    cods = []
    for ent in secuencia:
        c = 0
        for e in carta.entradas:
            c = (c << 1) | int(ent[e])
        cods.append(c)
    traza_fsm, _ = F.simular(maquina, cods)
    for pa, pf in zip(traza_asm, traza_fsm):
        sal_a = "".join("1" if s in pa.salidas_activas else "0" for s in carta.salidas)
        if pa.estado != pf.estado or pa.siguiente != pf.siguiente or sal_a != pf.salida:
            return False
    return True


@dataclass(frozen=True)
class PasoMultiplicador:
    ciclo: int
    estado: str
    a_reg: int
    q_reg: int
    m_reg: int
    contador: int
    operacion: str


@dataclass(frozen=True)
class ResultadoMultiplicador:
    producto: int
    ciclos: int
    traza: tuple[PasoMultiplicador, ...]
    verificado: bool


def multiplicador_sumas_desplazamientos(multiplicando: int, multiplicador: int, *, bits: int = 4) -> ResultadoMultiplicador:
    """Multiplicador sin signo por sumas y desplazamientos (unidad de control ASM + datapath)."""
    if bits < 1 or bits > 16:
        raise ValidationError(_m("dl.asm.t06"))
    limite = (1 << bits) - 1
    if not (0 <= multiplicando <= limite and 0 <= multiplicador <= limite):
        raise ValidationError(_m("dl.asm.t07", p0=str(limite)))

    a_reg = 0
    q_reg = multiplicador
    m_reg = multiplicando
    cnt = bits
    estado = "INIT"
    traza: list[PasoMultiplicador] = []
    ciclo = 0

    while True:
        if estado == "INIT":
            traza.append(PasoMultiplicador(ciclo, estado, a_reg, q_reg, m_reg, cnt, _m("dl.asm.t08")))
            estado = "TEST"
        elif estado == "TEST":
            if cnt == 0:
                traza.append(PasoMultiplicador(ciclo, "DONE", a_reg, q_reg, m_reg, cnt, "fin"))
                break
            if q_reg & 1:
                a_reg += m_reg
                op = _m("dl.asm.t09")
            else:
                op = _m("dl.asm.t10")
            combinado = ((a_reg << bits) | q_reg) >> 1
            a_reg = combinado >> bits
            q_reg = combinado & limite
            cnt -= 1
            traza.append(PasoMultiplicador(ciclo, estado, a_reg, q_reg, m_reg, cnt, op))
        ciclo += 1

    producto = (a_reg << bits) | q_reg
    esperado = multiplicando * multiplicador
    return ResultadoMultiplicador(producto, ciclo, tuple(traza), producto == esperado)


def contador_de_unos_asm(palabra: int, *, bits: int = 8) -> tuple[int, tuple[tuple[int, str, int, int], ...]]:
    """Contador de unos (ASM + datapath): devuelve ``(cuenta, traza)`` verificado."""
    if bits < 1 or bits > 32 or not (0 <= palabra < (1 << bits)):
        raise ValidationError(_m("dl.asm.t11"))
    reg = palabra
    cuenta = 0
    traza: list[tuple[int, str, int, int]] = []
    ciclo = 0
    while reg != 0:
        if reg & 1:
            cuenta += 1
            traza.append((ciclo, "INC_SHIFT", reg, cuenta))
        else:
            traza.append((ciclo, "SHIFT", reg, cuenta))
        reg >>= 1
        ciclo += 1
    traza.append((ciclo, "DONE", 0, cuenta))
    if cuenta != palabra.bit_count():
        raise ValidationError(_m("dl.asm.t12"))
    return cuenta, tuple(traza)


@dataclass(frozen=True)
class Microinstruccion:
    """Una palabra de la memoria de control microprogramada."""

    direccion: int
    micro_ops: tuple[str, ...]
    condicion: str  # "" (incondicional) o nombre de bandera
    destino_si: int
    destino_no: int


@dataclass(frozen=True)
class PasoMicroprograma:
    ciclo: int
    car: int
    micro_ops: tuple[str, ...]
    siguiente_car: int


def ejecutar_microprograma(
    memoria: Sequence[Microinstruccion],
    evaluar_bandera: Callable[[str, int], bool],
    *,
    inicio: int = 0,
    max_ciclos: int = 32,
) -> tuple[PasoMicroprograma, ...]:
    """Ejecuta un secuenciador microprogramado paso a paso."""
    tabla = {m.direccion: m for m in memoria}
    if inicio not in tabla:
        raise ValidationError(_m("dl.asm.t13", p0=str(inicio)))
    car = inicio
    traza: list[PasoMicroprograma] = []
    for ciclo in range(max_ciclos):
        mi = tabla[car]
        toma_si = True if not mi.condicion else bool(evaluar_bandera(mi.condicion, ciclo))
        sig = mi.destino_si if toma_si else mi.destino_no
        traza.append(PasoMicroprograma(ciclo, car, mi.micro_ops, sig))
        if sig == car and "HALT" in mi.micro_ops:
            break
        if sig not in tabla:
            raise ValidationError(_m("dl.asm.t14", p0=str(sig)))
        car = sig
    return tuple(traza)


@dataclass(frozen=True)
class PasoConcurrente:
    ciclo: int
    estado_a: str
    estado_b: str
    req: int
    ack: int


@dataclass(frozen=True)
class ResultadoConcurrente:
    traza: tuple[PasoConcurrente, ...]
    interbloqueo: bool
    ciclo_interbloqueo: int | None


def simular_concurrentes(
    trans_a: Mapping[tuple[str, int], tuple[str, int]],
    trans_b: Mapping[tuple[str, int], tuple[str, int]],
    ini_a: str,
    ini_b: str,
    *,
    ciclos: int = 12,
) -> ResultadoConcurrente:
    """Simula dos FSM acopladas (A emite ``req`` y lee ``ack``; B emite ``ack`` y lee ``req``).

    Detecta interbloqueo cuando ambas máquinas permanecen bloqueadas en el mismo par de estados
    esperando mutuamente (``(ea, eb)`` sin cambio y ``req != ack`` o ambos en espera).
    """
    ea, eb = ini_a, ini_b
    req, ack = 0, 0
    traza: list[PasoConcurrente] = []
    bloqueo_ciclo: int | None = None
    for c in range(ciclos):
        sig_a, nuevo_req = trans_a[(ea, ack)]
        sig_b, nuevo_ack = trans_b[(eb, req)]
        traza.append(PasoConcurrente(c, ea, eb, nuevo_req, nuevo_ack))
        if sig_a == ea and sig_b == eb and nuevo_req == req and nuevo_ack == ack and c > 0:
            bloqueo_ciclo = c
            break
        ea, eb, req, ack = sig_a, sig_b, nuevo_req, nuevo_ack
    return ResultadoConcurrente(tuple(traza), bloqueo_ciclo is not None, bloqueo_ciclo)
