"""DL-22 (§22.7 y §22.11 #6): pruebas de Hamming(7,4)/SECDED(8,4) y CRC serie con LFSR vs GF(2)."""

from __future__ import annotations

from itertools import product

from academic_core.domain.digital.codigos_hw import (
    codificar_hamming74,
    codificar_secded84,
    crc_division_polinomica_gf2,
    crc_serie_lfsr,
    decodificar_hamming74,
    decodificar_secded84,
    generador_paridad_xor,
)


def test_dl22_hamming74_y_secded84_exhaustivo():
    """Verifica corrección de cualquier error simple y detección de cualquier error doble."""
    for d in product((0, 1), repeat=4):
        w7 = codificar_hamming74(d)
        assert decodificar_hamming74(w7).datos_recuperados == d
        # Inyectar 1 error en cada una de las 7 posiciones -> siempre corrige
        for pos in range(7):
            corrupta = list(w7)
            corrupta[pos] ^= 1
            res = decodificar_hamming74(corrupta)
            assert res.datos_recuperados == d
            assert res.bit_corregido == pos + 1

        # SECDED(8,4): corrige cualquier 1 error y detecta cualquier 2 errores
        w8 = codificar_secded84(d)
        for pos in range(8):
            c1 = list(w8)
            c1[pos] ^= 1
            r1 = decodificar_secded84(c1)
            assert r1.datos_recuperados == d and r1.doble_error_detectado is False
        for i in range(7):
            for j in range(i + 1, 7):
                c2 = list(w8)
                c2[i] ^= 1
                c2[j] ^= 1
                r2 = decodificar_secded84(c2)
                assert r2.doble_error_detectado is True


def test_dl22_crc_lfsr_coincide_con_division_polinomica_gf2():
    """Criterio §22.11 #6: CRC por LFSR coincide con la división polinómica en GF(2)."""
    # CRC-4 (x^4 + x + 1 = 0b10011) y CRC-8 (x^8 + x^2 + x + 1 = 0x107)
    msg = (1, 1, 0, 1, 0, 0, 1, 1, 1, 0, 1, 1, 0, 0)
    r4 = crc_serie_lfsr(msg, 0b10011, 4)
    assert r4.verificado_contra_division_gf2 is True
    assert r4.crc == crc_division_polinomica_gf2(msg, 0b10011, 4)
    assert len(r4.cronograma_lfsr) == len(msg)

    r8 = crc_serie_lfsr(msg, 0x107, 8)
    assert r8.verificado_contra_division_gf2 is True
    assert r8.crc == crc_division_polinomica_gf2(msg, 0x107, 8)

    assert generador_paridad_xor((1, 0, 1, 1), impar=False) == 1
    assert generador_paridad_xor((1, 0, 1, 1), impar=True) == 0
