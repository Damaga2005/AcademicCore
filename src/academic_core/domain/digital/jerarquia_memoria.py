# SPDX-License-Identifier: MIT
"""DL-21 (§22.5): jerarquía de memoria (caché, memoria virtual/TLB) y E/S con interrupciones.

Dominio puro sin ``float`` (aritmética entera y ``Decimal``).
"""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal

from academic_core.errors import ValidationError

from academic_core.domain.digital.mensajes import m as _m, registrar

TEXTOS = {
    'dl.jer_mem.t01': 'INVALID_CACHE: tamaños o asociatividad inválidos',
    'dl.jer_mem.t02': 'INVALID_CACHE: configuración de líneas/conjuntos incompatible',
    'dl.jer_mem.t03': 'INVALID_CACHE: número de conjuntos debe ser potencia de 2',
    'dl.jer_mem.t04': 'INVALID_VM: tam_pagina_bytes potencia de 2 y tam_tlb >= 1 requeridos',
    'dl.jer_mem.t05': 'INVALID_IO: ciclos_cambio_contexto debe ser >= 0',
}
registrar(TEXTOS)



@dataclass(frozen=True)
class ResultadoCache:
    accesos: int
    aciertos: int
    fallos: int
    tasa_aciertos: Decimal
    amat: Decimal
    traza: tuple[tuple[int, int, int, bool], ...]  # (dir, conjunto, etiqueta, acierto)


@dataclass(frozen=True)
class ResultadoMemoriaVirtual:
    accesos: int
    aciertos_tlb: int
    fallos_tlb: int
    fallos_pagina: int
    traducciones: tuple[tuple[int, int | None, bool, bool], ...]  # (vaddr, paddr, tlb_hit, page_fault)


@dataclass(frozen=True)
class EventoInterrupcion:
    ciclo_peticion: int
    irq: int
    prioridad: int
    enmascarada: bool
    ciclo_inicio_isr: int | None
    latencia: int | None


def simular_cache(
    direcciones: Sequence[int],
    tam_cache_bytes: int,
    tam_linea_bytes: int,
    asociatividad: int,
    *,
    t_hit: Decimal | str = Decimal("1"),
    t_miss: Decimal | str = Decimal("20"),
) -> ResultadoCache:
    """Simula caché directa (asoc=1), asociativa por conjuntos o totalmente asociativa (LRU)."""
    if tam_linea_bytes < 1 or tam_cache_bytes < tam_linea_bytes or asociatividad < 1:
        raise ValidationError(_m("dl.jer_mem.t01"))
    n_lineas = tam_cache_bytes // tam_linea_bytes
    if n_lineas % asociatividad != 0 or (tam_linea_bytes & (tam_linea_bytes - 1)) != 0:
        raise ValidationError(_m("dl.jer_mem.t02"))
    n_conjuntos = n_lineas // asociatividad
    if (n_conjuntos & (n_conjuntos - 1)) != 0:
        raise ValidationError(_m("dl.jer_mem.t03"))

    conjuntos: list[list[int]] = [[] for _ in range(n_conjuntos)]
    aciertos = 0
    traza: list[tuple[int, int, int, bool]] = []
    for addr in direcciones:
        bloque = addr // tam_linea_bytes
        idx = bloque % n_conjuntos
        tag = bloque // n_conjuntos
        conj = conjuntos[idx]
        if tag in conj:
            aciertos += 1
            conj.remove(tag)
            conj.append(tag)  # LRU: más reciente al final
            traza.append((addr, idx, tag, True))
        else:
            if len(conj) >= asociatividad:
                conj.pop(0)  # Expulsar el menos recientemente usado
            conj.append(tag)
            traza.append((addr, idx, tag, False))

    n_acc = len(direcciones)
    fallos = n_acc - aciertos
    tasa = Decimal(aciertos) / Decimal(n_acc) if n_acc else Decimal("0")
    amat = Decimal(str(t_hit)) + (Decimal("1") - tasa) * Decimal(str(t_miss))
    return ResultadoCache(n_acc, aciertos, fallos, tasa, amat, tuple(traza))


def simular_memoria_virtual(
    direcciones_virtuales: Sequence[int],
    tam_pagina_bytes: int,
    tabla_paginas: Mapping[int, int],
    *,
    tam_tlb: int = 4,
) -> ResultadoMemoriaVirtual:
    """Simula traducción de direcciones virtuales con TLB (FIFO) y tabla de páginas."""
    if tam_pagina_bytes < 1 or (tam_pagina_bytes & (tam_pagina_bytes - 1)) != 0 or tam_tlb < 1:
        raise ValidationError(_m("dl.jer_mem.t04"))
    tlb: deque[tuple[int, int]] = deque(maxlen=tam_tlb)
    hits_tlb = 0
    misses_tlb = 0
    page_faults = 0
    trad: list[tuple[int, int | None, bool, bool]] = []

    for vaddr in direcciones_virtuales:
        vpn = vaddr // tam_pagina_bytes
        offset = vaddr % tam_pagina_bytes
        ppn_tlb = next((p for v, p in tlb if v == vpn), None)
        if ppn_tlb is not None:
            hits_tlb += 1
            trad.append((vaddr, ppn_tlb * tam_pagina_bytes + offset, True, False))
            continue
        misses_tlb += 1
        if vpn not in tabla_paginas:
            page_faults += 1
            trad.append((vaddr, None, False, True))
        else:
            ppn = tabla_paginas[vpn]
            tlb.append((vpn, ppn))
            trad.append((vaddr, ppn * tam_pagina_bytes + offset, False, False))

    return ResultadoMemoriaVirtual(len(direcciones_virtuales), hits_tlb, misses_tlb, page_faults, tuple(trad))


def simular_interrupciones(
    peticiones: Sequence[tuple[int, int, int, int]],  # (ciclo, irq, prioridad_menor_es_mayor, duracion_isr)
    mascara_habilitadas: int,
    *,
    ciclos_cambio_contexto: int = 2,
) -> tuple[EventoInterrupcion, ...]:
    """Arbitra interrupciones por prioridad y máscara, calculando latencia e inicio de ISR.

    Una ISR no se corta. Al quedar libre la CPU entra, de las que esperan, la más prioritaria, aunque otra haya llegado antes;
    con la misma prioridad, la de menor número."""
    if ciclos_cambio_contexto < 0:
        raise ValidationError(_m("dl.jer_mem.t05"))
    ordenadas = sorted(peticiones, key=lambda p: (p[0], p[2], p[1]))
    inicio: dict[int, int] = {}
    esperan = [k for k, p in enumerate(ordenadas) if (mascara_habilitadas >> p[1]) & 1]
    cpu_libre_en = 0
    while esperan:
        ahora = max(cpu_libre_en, min(ordenadas[k][0] for k in esperan))
        k = min((k for k in esperan if ordenadas[k][0] <= ahora), key=lambda k: (ordenadas[k][2], ordenadas[k][1], ordenadas[k][0]))
        esperan.remove(k)
        inicio[k] = ahora + ciclos_cambio_contexto
        cpu_libre_en = inicio[k] + ordenadas[k][3]
    eventos = [EventoInterrupcion(ciclo, irq, prio, k not in inicio, inicio.get(k), inicio[k] - ciclo if k in inicio else None) for k, (ciclo, irq, prio, _dur) in enumerate(ordenadas)]
    return tuple(eventos)
