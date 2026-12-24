"""DL-21 (§22.5): pruebas de CPU educativa (vs intérprete independiente), caché, MV e interrupciones."""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.digital.cpu_educativa import (
    desensamblar,
    ejecutar_cpu,
    ensamblar,
    interpretar_isa_referencia,
    visualizar_endianness,
)
from academic_core.domain.digital.jerarquia_memoria import (
    simular_cache,
    simular_interrupciones,
    simular_memoria_virtual,
)


def test_dl21_cpu_educativa_vs_interprete_independiente():
    """Programa con bucle y subrutina: suma 1+2+3+4+5=15 y verifica contra intérprete ISA."""
    codigo = """
        LDI R0, 0       ; acumulador
        LDI R1, 5       ; contador
        LDI R2, 1       ; decremento
    LOOP:
        CALL SUMAR
        SUB R1, R2
        JZ FIN
        JMP LOOP
    FIN:
        ST R0, 40
        HALT
    SUMAR:
        ADD R0, R1
        RET
    """
    prog = ensamblar(codigo)
    # Round-trip ensamblar -> desensamblar -> ensamblar
    assert ensamblar("\n".join(desensamblar(prog))) == prog

    res = ejecutar_cpu(prog)
    assert res.detenida is True
    assert res.regs_final[0] == 15
    assert dict(res.memoria_final)[40] == 15

    # Oráculo independiente (§22.11 criterio #7)
    regs_ref, mem_ref = interpretar_isa_referencia(prog)
    assert res.regs_final == regs_ref
    assert res.memoria_final == mem_ref

    be, le = visualizar_endianness(0x12345678, 4)
    assert be == (0x12, 0x34, 0x56, 0x78)
    assert le == (0x78, 0x56, 0x34, 0x12)


def test_dl21_cache_memoria_virtual_e_interrupciones():
    # Caché directa de 64 B con líneas de 16 B (4 conjuntos):
    # 0 (miss), 4 (hit misma línea), 64 (miss conf. conj 0), 0 (miss conflicto) -> 1 hit / 4
    c_dir = simular_cache((0, 4, 64, 0), 64, 16, 1, t_hit="1", t_miss="20")
    assert c_dir.aciertos == 1 and c_dir.fallos == 3
    assert c_dir.tasa_aciertos == Decimal("0.25")
    assert c_dir.amat == Decimal("16.00")

    # Caché 2-vías elimina el fallo por conflicto en 0 y 64 -> 2 hits / 4
    c_2w = simular_cache((0, 4, 64, 0), 64, 16, 2, t_hit="1", t_miss="20")
    assert c_2w.aciertos == 2 and c_2w.fallos == 2

    # Memoria virtual (páginas de 256 B): VPN 0->marco 3, VPN 1->marco 5, VPN 2->page fault
    mv = simular_memoria_virtual((0x0010, 0x0020, 0x0105, 0x0200), 256, {0: 3, 1: 5}, tam_tlb=2)
    assert mv.aciertos_tlb == 1 and mv.fallos_tlb == 3 and mv.fallos_pagina == 1
    assert mv.traducciones[0][1] == 0x0310

    # Interrupciones: IRQ 0 habilitada (prio 1), IRQ 1 enmascarada, IRQ 2 habilitada (prio 2)
    evs = simular_interrupciones([(0, 0, 1, 5), (0, 1, 0, 3), (2, 2, 2, 4)], mascara_habilitadas=0b101)
    assert evs[0].enmascarada is True  # IRQ 1 prio 0 estaba enmascarada
    assert evs[1].irq == 0 and evs[1].latencia == 2
    assert evs[2].irq == 2 and evs[2].ciclo_inicio_isr == 9  # espera a que termine IRQ 0 en ciclo 7 + 2


def test_interrupciones_gana_la_mas_prioritaria_de_las_que_esperan():
    """Mientras se atiende una llegan dos: primero la menos prioritaria. Al acabar entra la otra (antes entraba por orden de llegada)."""
    evs = simular_interrupciones([(0, 0, 5, 10), (1, 1, 3, 4), (2, 2, 1, 4)], mascara_habilitadas=0b111, ciclos_cambio_contexto=0)
    assert [(e.irq, e.ciclo_inicio_isr, e.latencia) for e in evs] == [(0, 0, 0), (1, 14, 13), (2, 10, 8)]
