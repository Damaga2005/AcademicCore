# SPDX-License-Identifier: MIT
"""DL-19 (§22.4): estructuras de test (scan chain, BIST LFSR/MISR), reducción de consumo
(clock gating), segmentación (pipelining con diagrama espacio-tiempo y burbujas) y cruce de
dominios de reloj (CDC).

Dominio puro sin ``float`` (aritmética entera y ``Decimal``).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from decimal import Decimal

from academic_core.errors import ValidationError

from academic_core.domain.digital.mensajes import m as _m, registrar

TEXTOS = {
    'dl.tst_cns.t01': 'INVALID_TEST: vector_entrada debe contener bits 0/1 no vacío',
    'dl.tst_cns.t02': 'INVALID_TEST: funcion_captura devolvió tamaño o bits inválidos',
    'dl.tst_cns.t03': 'INVALID_TEST: parámetros BIST inválidos',
    'dl.tst_cns.t04': 'INVALID_POWER: parámetros de clock gating inválidos',
    'dl.tst_cns.t05': 'INVALID_PIPE: se requiere al menos una etapa y una instrucción',
    'dl.tst_cns.t06': 'INVALID_PIPE: retardos de etapa deben ser > 0 y t_registro >= 0',
    'dl.tst_cns.t07': 'INVALID_CDC: periodos positivos e instante >= 0 requeridos',
}
registrar(TEXTOS)



@dataclass(frozen=True)
class ResultadoScanChain:
    n_registros: int
    ciclos_totales: int
    estado_cargado: tuple[int, ...]
    estado_capturado: tuple[int, ...]
    bits_extraidos: tuple[int, ...]


@dataclass(frozen=True)
class ResultadoBIST:
    bits: int
    ciclos: int
    vectores_generados: tuple[int, ...]
    firma_misr: int


@dataclass(frozen=True)
class AhorroConsumo:
    potencia_base: Decimal
    potencia_con_tecnica: Decimal
    ahorro_porcentaje: Decimal


@dataclass(frozen=True)
class AnalisisPipeline:
    t_sin_pipe: Decimal
    t_con_pipe: Decimal
    f_max_sin_pipe: Decimal
    f_max_con_pipe: Decimal
    aceleracion_asintotica: Decimal
    latencia_ciclos: int
    ciclos_totales: int
    diagrama_espacio_tiempo: tuple[tuple[int, int, int], ...]  # (ciclo, instr, etapa)


@dataclass(frozen=True)
class ResultadoCDC:
    periodo_origen: Decimal
    periodo_destino: Decimal
    instante_pulso_inicio: Decimal
    instante_pulso_fin: Decimal
    flancos_destino_que_muestrean: tuple[Decimal, ...]
    pulso_perdido: bool


def simular_scan_chain(
    vector_entrada: Sequence[int],
    funcion_captura: Callable[[tuple[int, ...]], tuple[int, ...]],
) -> ResultadoScanChain:
    """Simula una cadena de barrido: N ciclos shift-in, 1 ciclo capture, N ciclos shift-out."""
    vec = tuple(int(b) for b in vector_entrada)
    if not vec or any(b not in (0, 1) for b in vec):
        raise ValidationError(_m("dl.tst_cns.t01"))
    n = len(vec)
    # Shift-in (N ciclos): se desplaza bit a bit hasta cargar el estado
    reg = [0] * n
    for bit in reversed(vec):
        reg = [bit] + reg[:-1]
    cargado = tuple(reg)
    # Capture (1 ciclo)
    capturado = tuple(int(b) for b in funcion_captura(cargado))
    if len(capturado) != n or any(b not in (0, 1) for b in capturado):
        raise ValidationError(_m("dl.tst_cns.t02"))
    # Shift-out (N ciclos)
    reg_out = list(capturado)
    extraidos: list[int] = []
    for _ in range(n):
        extraidos.append(reg_out[-1])
        reg_out = [0] + reg_out[:-1]
    extraidos.reverse()
    return ResultadoScanChain(n, 2 * n + 1, cargado, capturado, tuple(extraidos))


def paso_lfsr(estado: int, taps: int, bits: int) -> int:
    """Un paso de un LFSR Fibonacci de ``bits`` bits (desplazamiento a la derecha)."""
    retro = 0
    v = estado & taps
    while v:
        retro ^= (v & 1)
        v >>= 1
    return (estado >> 1) | (retro << (bits - 1))


def ejecutar_bist(
    taps: int,
    semilla: int,
    bits: int,
    ciclos: int,
    circuito: Callable[[int], int],
) -> ResultadoBIST:
    """Ejecuta un esquema BIST: generador LFSR + compresor de firma MISR."""
    if bits < 2 or bits > 16 or semilla <= 0 or semilla >= (1 << bits) or ciclos < 1:
        raise ValidationError(_m("dl.tst_cns.t03"))
    mask = (1 << bits) - 1
    estado_lfsr = semilla
    firma = 0
    vectores: list[int] = []
    for _ in range(ciclos):
        vectores.append(estado_lfsr)
        resp = int(circuito(estado_lfsr)) & mask
        # MISR: desplaza la firma con el mismo polinomio y hace XOR con la respuesta
        firma = (paso_lfsr(firma, taps, bits) ^ resp) & mask
        estado_lfsr = paso_lfsr(estado_lfsr, taps, bits)
    return ResultadoBIST(bits, ciclos, tuple(vectores), firma)


def estimar_ahorro_clock_gating(
    potencia_reloj_base: Decimal | str,
    fraccion_inactivo: Decimal | str,
    sobrecarga_celda_cg: Decimal | str = Decimal("0.05"),
) -> AhorroConsumo:
    """Estima la reducción de potencia dinámica de reloj al aplicar clock gating."""
    p0 = Decimal(str(potencia_reloj_base))
    fi = Decimal(str(fraccion_inactivo))
    ov = Decimal(str(sobrecarga_celda_cg))
    if p0 <= 0 or not (Decimal("0") <= fi <= Decimal("1")) or ov < 0:
        raise ValidationError(_m("dl.tst_cns.t04"))
    p_cg = p0 * (Decimal("1") - fi + ov)
    ahorro = ((p0 - p_cg) / p0) * Decimal("100")
    return AhorroConsumo(p0, p_cg, ahorro)


def analizar_pipeline(
    retardos_etapas: Sequence[Decimal | str],
    t_registro: Decimal | str,
    n_instrucciones: int,
    *,
    burbujas: int = 0,
) -> AnalisisPipeline:
    """Analiza la segmentación de un camino combinacional en ``k`` etapas."""
    if not retardos_etapas or n_instrucciones < 1 or burbujas < 0:
        raise ValidationError(_m("dl.tst_cns.t05"))
    etapas = tuple(Decimal(str(d)) for d in retardos_etapas)
    t_reg = Decimal(str(t_registro))
    if any(d <= 0 for d in etapas) or t_reg < 0:
        raise ValidationError(_m("dl.tst_cns.t06"))

    k = len(etapas)
    t_sin = sum(etapas, Decimal("0"))
    t_con = max(etapas) + t_reg
    f_sin = Decimal("1") / t_sin
    f_con = Decimal("1") / t_con
    acel = t_sin / t_con
    ciclos_tot = k + n_instrucciones - 1 + burbujas

    # Diagrama espacio-tiempo: si hay burbujas se insertan tras la instrucción 1
    diag: list[tuple[int, int, int]] = []
    for instr in range(1, n_instrucciones + 1):
        desfase = burbujas if instr > 1 else 0
        for st in range(1, k + 1):
            ciclo = (instr - 1) + desfase + st
            diag.append((ciclo, instr, st))
    diag.sort()
    return AnalisisPipeline(t_sin, t_con, f_sin, f_con, acel, k, ciclos_tot, tuple(diag))


def simular_cruce_dominios(
    periodo_origen: Decimal | str,
    periodo_destino: Decimal | str,
    instante_inicio_pulso: Decimal | str,
) -> ResultadoCDC:
    """Comprueba si un pulso de 1 ciclo del dominio origen es muestreado por algún flanco del destino."""
    ta = Decimal(str(periodo_origen))
    tb = Decimal(str(periodo_destino))
    t0 = Decimal(str(instante_inicio_pulso))
    if ta <= 0 or tb <= 0 or t0 < 0:
        raise ValidationError(_m("dl.tst_cns.t07"))
    t1 = t0 + ta
    # Flancos ascendentes de destino: n * tb en (t0, t1)
    n = int(t0 // tb)
    flancos: list[Decimal] = []
    while Decimal(n) * tb <= t1:
        tf = Decimal(n) * tb
        if t0 < tf < t1:
            flancos.append(tf)
        n += 1
    return ResultadoCDC(ta, tb, t0, t1, tuple(flancos), len(flancos) == 0)
