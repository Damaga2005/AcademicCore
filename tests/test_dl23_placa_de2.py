"""DL-23 (§22.13 y §22.14): pruebas de placa DE2 virtual, cronograma Quartus y Prácticas 0–3."""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.digital.placa_de2 import (
    CalculadoraDE2,
    JuegoDE2,
    bcd_a_7seg_activo_bajo,
    cronograma_quartus,
    dcsr_ajedrez,
    divisor_frecuencia_de2,
    importar_pines_csv,
    nucli_p1_bloques,
    practica0_mux4_bcd,
    tabla_2d_6vars,
    verificar_nucli_p1_exhaustivo,
)


def test_dl23_placa_de2_pines_y_practica0():
    pines = importar_pines_csv("To,Location\nSW[0],PIN_N25\nHEX0[0],PIN_AF10\n")
    assert pines["SW[0]"] == "PIN_N25"
    # 50 MHz / 2^16 ≈ 762.939... Hz
    f_div = divisor_frecuencia_de2()
    assert Decimal("762.9") < f_div < Decimal("763.0")

    # Práctica 0: A=5 (SW[17..14]), B=9 (SW[13..10]), sel=0 -> HEX0 muestra 5; sel=1 -> muestra 9
    sw_a = (5 << 14) | (9 << 10) | 0
    st0 = practica0_mux4_bcd(sw_a)
    assert st0.hex_displays[6] == bcd_a_7seg_activo_bajo(5)
    assert st0.hex_displays[4] == bcd_a_7seg_activo_bajo(9)
    assert st0.hex_displays[0] == bcd_a_7seg_activo_bajo(5)
    st1 = practica0_mux4_bcd(sw_a | 1)
    assert st1.hex_displays[0] == bcd_a_7seg_activo_bajo(9)


def test_dl23_practica1_nucli_p1_8192_combinaciones_y_tabla_2d():
    """Criterios §22.14-F #1 y #2: 8 192 combinaciones exactas y alfil (2,3)->(4,6) da MOK=0."""
    ok, total, contra = verificar_nucli_p1_exhaustivo()
    assert ok is True and total == 8192 and contra is None
    assert nucli_p1_bloques(2, 3, 4, 6, 0) == 0  # alfil (2,3) -> (4,6) inválido
    assert nucli_p1_bloques(2, 3, 5, 6, 0) == 1  # alfil diagonal válida
    assert nucli_p1_bloques(2, 3, 2, 7, 1) == 1  # torre misma columna válida
    assert nucli_p1_bloques(2, 3, 2, 3, 1) == 0  # origen == destino -> 0

    t2d = tabla_2d_6vars(lambda dx, dy: dcsr_ajedrez(dx, dy, 0)[0])
    assert len(t2d) == 8 and len(t2d[0]) == 8
    assert t2d[0][0] == 0 and t2d[3][3] == 1 and t2d[3][2] == 0


def test_dl23_practica2_calc_y_practica3_jocde2_y_quartus():
    """Criterios §22.14-F #3 y #4: calc 5×3=15 y jocDE2 menor/acertado/mayor."""
    calc = CalculadoraDE2()
    for t in ("*", "5", "3"):
        st = calc.pulsar(t)
        assert st.ledg == 0b1111 and st.ledr == 0
    st_res = calc.pulsar("#")
    assert calc.resultado == 15
    assert st_res.ledr == 0b1111 and st_res.ledg == 0
    assert st_res.hex_displays[1] == bcd_a_7seg_activo_bajo(1)
    assert st_res.hex_displays[0] == bcd_a_7seg_activo_bajo(5)

    j1 = JuegoDE2(semilla=0x5A)
    j2 = JuegoDE2(semilla=0x5A)
    assert j1.secreto == j2.secreto  # determinista
    s = j1.secreto
    if s > 0:
        assert j1.probar(s - 1).ledg == JuegoDE2.LED_MENOR
    if s < 99:
        assert j1.probar(s + 1).ledg == JuegoDE2.LED_MAYOR
    assert j1.probar(s).ledg == JuegoDE2.LED_ACERTADO

    # Cronograma estilo Quartus: 800 ns, rejilla 20 ns, relojes 200/400/800 ns -> cubre las 8 combinaciones
    cron = cronograma_quartus(800, 20, {"A": 800, "B": 400, "C": 200})
    assert len(cron) == 40
    combos = {(v["A"], v["B"], v["C"]) for _t, v in cron}
    assert len(combos) == 8
