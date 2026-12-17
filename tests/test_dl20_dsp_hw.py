"""DL-20 (§22.6): pruebas de Qm.n, FIR directo/transpuesto, CORDIC, ADC SAR/flash, UART/SPI/I2C y LMS."""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.digital.dsp_hw import (
    codificador_prioridad_flash,
    codificar_trama_uart,
    construir_trama_i2c,
    cordic_rotacion,
    cordic_vectorial,
    cuantizar_qmn,
    decodificar_trama_uart,
    fir_hardware,
    paso_lms_hw,
    registro_sar,
    simular_trama_spi,
    sqnr_teorico_db,
)


def test_dl20_qmn_sqnr_y_fir_directo_vs_transpuesto():
    assert sqnr_teorico_db(8) == Decimal("49.92")
    q = cuantizar_qmn("0.75", 1, 7)
    assert q.valor == Decimal("0.75") and q.desbordamiento is False
    q_sat = cuantizar_qmn("1.5", 1, 7, saturar=True)
    assert q_sat.desbordamiento is True and q_sat.entero == 127

    ent = ("0.5", "0.25", "0.0", "-0.25")
    coefs = ("0.5", "0.25", "0.25")
    y_dir, ref = fir_hardware(ent, coefs, 2, 10, estructura="directa")
    y_tr, ref2 = fir_hardware(ent, coefs, 2, 10, estructura="transpuesta")
    assert y_dir == y_tr == ref == ref2


def test_dl20_cordic_rotacion_y_vectorial():
    # Rotar (1, 0) un ángulo pi/4 ≈ 0.7853981634 -> (cos, sin) ≈ (0.7071, 0.7071)
    r = cordic_rotacion("1", "0", "0.7853981633974483", iteraciones=14)
    assert abs(r.x_final - Decimal("0.70710678")) < Decimal("0.0005")
    assert abs(r.y_final - Decimal("0.70710678")) < Decimal("0.0005")

    # Vectorial de (3, 4) -> módulo ≈ 5, ángulo ≈ atan(4/3) ≈ 0.927295
    v = cordic_vectorial("3", "4", iteraciones=14)
    assert abs(v.x_final - Decimal("5")) < Decimal("0.002")
    assert abs(v.z_final - Decimal("0.927295")) < Decimal("0.001")


def test_dl20_adc_flash_sar_protocolos_y_lms():
    assert codificador_prioridad_flash((1, 1, 1, 0, 0, 0, 0)) == 3
    sar = registro_sar("2.6", "5.0", 4)
    # 2.6 / 5.0 * 16 = 8.32 -> código 8 (1000b) -> V_dac = 2.5 V
    assert sar.codigo_binario == 8
    assert sar.v_dac_final == Decimal("2.5")

    trama = codificar_trama_uart(0xA5, paridad="par", bits_stop=1)
    dec = decodificar_trama_uart(trama.bits, paridad="par", bits_stop=1)
    assert dec.dato == 0xA5 and not dec.error_paridad and not dec.error_trama

    # Introducir error de 1 bit en el dato -> error_paridad=True
    corrupta = list(trama.bits)
    corrupta[2] ^= 1
    assert decodificar_trama_uart(corrupta, paridad="par", bits_stop=1).error_paridad is True

    assert simular_trama_spi(0x3C, 0x91) == (0x91, 0x3C)
    i2c = construir_trama_i2c(0x50, False, 0xAB)
    assert i2c[0] == "START" and i2c[-1] == "STOP" and "ADDR=0x50" in i2c

    y, err, w_new = paso_lms_hw(("0.0", "0.0"), ("0.5", "0.5"), "0.5", "0.5", 2, 10)
    assert y == Decimal("0") and err == Decimal("0.5") and w_new[0] > Decimal("0")
