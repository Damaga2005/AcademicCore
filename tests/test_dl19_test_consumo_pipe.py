"""DL-19 (§22.4): pruebas de scan chain, BIST LFSR/MISR, clock gating, pipelining y CDC."""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.digital.test_consumo_pipe import (
    analizar_pipeline,
    ejecutar_bist,
    estimar_ahorro_clock_gating,
    simular_cruce_dominios,
    simular_scan_chain,
)


def test_dl19_scan_chain_y_bist_deteccion_fallo():
    # Scan chain de 4 biestables: captura invierte todos los bits
    sc = simular_scan_chain((1, 0, 1, 1), lambda st: tuple(1 - b for b in st))
    assert sc.ciclos_totales == 9
    assert sc.estado_cargado == (1, 0, 1, 1)
    assert sc.estado_capturado == (0, 1, 0, 0)
    assert sc.bits_extraidos == (0, 1, 0, 0)

    # BIST 4 bits (polinomio primitivo x^4 + x + 1 -> taps 0b0011): 15 vectores únicos
    bist_ok = ejecutar_bist(0b0011, 0b1001, 4, 15, lambda x: x ^ 0b0101)
    assert len(set(bist_ok.vectores_generados)) == 15
    # Circuito con fallo stuck-at-0 en bit 0 produce firma MISR distinta
    bist_fallo = ejecutar_bist(0b0011, 0b1001, 4, 15, lambda x: (x ^ 0b0101) & 0b1110)
    assert bist_fallo.firma_misr != bist_ok.firma_misr


def test_dl19_clock_gating_pipeline_y_cdc():
    ahorro = estimar_ahorro_clock_gating("100", "0.60", "0.05")
    assert ahorro.potencia_con_tecnica == Decimal("45.00")
    assert ahorro.ahorro_porcentaje == Decimal("55.00")

    # 4 etapas de 5 ns + t_reg=1 ns -> T_sin=20 ns, T_con=6 ns, 3 instrucciones con 1 burbuja -> 7 ciclos
    pipe = analizar_pipeline(("5", "5", "5", "5"), "1", 3, burbujas=1)
    assert pipe.t_sin_pipe == Decimal("20")
    assert pipe.t_con_pipe == Decimal("6")
    assert pipe.ciclos_totales == 7
    assert pipe.latencia_ciclos == 4

    # Pulso rápido (T_a=2 ns en t=1..3 ns) frente a reloj lento (T_b=10 ns): se pierde
    cdc_pierde = simular_cruce_dominios("2", "10", "1")
    assert cdc_pierde.pulso_perdido is True
    # Pulso ancho (T_a=12 ns en t=1..13 ns) frente a T_b=10 ns: capturado en t=10 ns
    cdc_cap = simular_cruce_dominios("12", "10", "1")
    assert cdc_cap.pulso_perdido is False
    assert cdc_cap.flancos_destino_que_muestrean == (Decimal("10"),)
