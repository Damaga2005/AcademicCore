"""DL-16 (§22.3-G y §22.4): pruebas de cartas ASM, datapath, microprogramación y FSM concurrentes."""

from __future__ import annotations

from academic_core.domain.digital.seq.asm import (
    BloqueASM,
    CartaASM,
    Microinstruccion,
    RamaASM,
    asm_a_fsm,
    contador_de_unos_asm,
    ejecutar_microprograma,
    multiplicador_sumas_desplazamientos,
    simular_concurrentes,
    verificar_asm_vs_fsm,
)


def test_dl16_carta_asm_conversion_y_equivalencia():
    """Carta ASM con salidas Moore y condicionales Mealy verificada frente a su FSM sintetizada."""
    carta = CartaASM(
        entradas=("X",),
        salidas=("Y_MOORE", "Y_MEALY"),
        inicial="S0",
        bloques=(
            BloqueASM(
                estado="S0",
                salidas_moore=(),
                ramas=(
                    RamaASM((("X", 1),), ("Y_MEALY",), "S1"),
                    RamaASM((), (), "S0"),
                ),
            ),
            BloqueASM(
                estado="S1",
                salidas_moore=("Y_MOORE",),
                ramas=(
                    RamaASM((("X", 0),), (), "S0"),
                    RamaASM((), ("Y_MEALY",), "S1"),
                ),
            ),
        ),
    )
    maquina = asm_a_fsm(carta)
    assert maquina.tipo == "mealy"
    sec = [{"X": b} for b in (0, 1, 1, 0, 1, 0)]
    assert verificar_asm_vs_fsm(carta, sec) is True


def test_dl16_multiplicador_y_contador_de_unos():
    """Oráculo aritmético exhaustivo para multiplicador de 4 bits (todos los pares 0..15)."""
    for a in range(16):
        for b in range(16):
            r = multiplicador_sumas_desplazamientos(a, b, bits=4)
            assert r.verificado is True
            assert r.producto == a * b

    for w in (0, 1, 0b10101010, 0b11111111, 0b00110101):
        cnt, traza = contador_de_unos_asm(w, bits=8)
        assert cnt == bin(w).count("1")
        assert traza[-1][1] == "DONE"


def test_dl16_microprograma_y_maquinas_concurrentes():
    mem = (
        Microinstruccion(0, ("LOAD",), "Z", 2, 1),
        Microinstruccion(1, ("DEC",), "", 0, 0),
        Microinstruccion(2, ("HALT",), "", 2, 2),
    )
    # Bandera Z se activa en ciclo 2
    traza = ejecutar_microprograma(mem, lambda flag, c: flag == "Z" and c >= 2, max_ciclos=10)
    assert [p.car for p in traza] == [0, 1, 0, 2]
    assert "HALT" in traza[-1].micro_ops

    # Handshake vivo (sin interbloqueo)
    vivo_a = {("IDLE", 0): ("WAIT", 1), ("WAIT", 0): ("WAIT", 1), ("WAIT", 1): ("IDLE", 0), ("IDLE", 1): ("IDLE", 0)}
    vivo_b = {("IDLE", 0): ("IDLE", 0), ("IDLE", 1): ("ACK", 1), ("ACK", 1): ("ACK", 1), ("ACK", 0): ("IDLE", 0)}
    res_vivo = simular_concurrentes(vivo_a, vivo_b, "IDLE", "IDLE", ciclos=8)
    assert res_vivo.interbloqueo is False

    # Interbloqueo mutuo (ambas esperan señal del otro)
    dead_a = {("WAIT", 0): ("WAIT", 0), ("WAIT", 1): ("DONE", 1)}
    dead_b = {("WAIT", 0): ("WAIT", 0), ("WAIT", 1): ("DONE", 1)}
    res_dead = simular_concurrentes(dead_a, dead_b, "WAIT", "WAIT", ciclos=6)
    assert res_dead.interbloqueo is True
    assert res_dead.ciclo_interbloqueo == 1
