"""DL-15 (§22.3-E y §22.3-F): pruebas de CMOS, VTC, potencia, pull-up y temporización."""

from __future__ import annotations

from decimal import Decimal

import pytest

from academic_core.domain.digital.boolean.parse import parse_expr
from academic_core.domain.digital.cmos import (
    FAMILIAS_LOGICAS,
    NOTA_DIDACTICA,
    compatibilidad_familias,
    curva_vtc_cmos,
    dimensionar_pullup,
    margenes_ruido,
    potencia_cmos,
    red_cmos_desde_expresion,
    retardo_y_fanout,
)
from academic_core.domain.digital.temporizacion_avanzada import (
    analizar_camino_sincrono,
    analizar_reset_asincrono,
    logica_maxima_para_periodo,
    sincronizador_dos_etapas,
)
from academic_core.errors import ValidationError


def test_dl15_familias_margenes_y_compatibilidad():
    ttl = FAMILIAS_LOGICAS["TTL_5V"]
    cmos = FAMILIAS_LOGICAS["CMOS_5V"]
    m_ttl = margenes_ruido(ttl)
    assert m_ttl.nm_h == Decimal("0.4")
    assert m_ttl.nm_l == Decimal("0.4")
    assert m_ttl.valido is True
    assert m_ttl.nota == NOTA_DIDACTICA

    m_cmos = margenes_ruido(cmos)
    assert m_cmos.nm_h == Decimal("1.45")
    assert m_cmos.nm_l == Decimal("1.45")

    # TTL -> CMOS 5V NO es compatible en tensión (V_OH=2.4 < V_IH=3.5)
    c_ttl_cmos = compatibilidad_familias(ttl, cmos)
    assert c_ttl_cmos.compatible_tension is False
    assert c_ttl_cmos.nm_h == Decimal("-1.1")

    # CMOS 5V -> TTL SÍ es compatible en tensión (V_OH=4.95 >= 2.0, V_OL=0.05 <= 0.8)
    c_cmos_ttl = compatibilidad_familias(cmos, ttl)
    assert c_cmos_ttl.compatible_tension is True
    assert c_cmos_ttl.fanout_max_dc == 2  # 4 mA / 1.6 mA = 2


def test_dl15_vtc_inversor_simetrico_y_asimetrico():
    # Inversor simétrico: kn=kp, vtn=|vtp|=1V, Vdd=5V -> V_M = 2.5V exacto
    vtc = curva_vtc_cmos("5.0", "1.0", "1.0", "1", "1", puntos=11)
    assert vtc.v_m == Decimal("2.5")
    assert vtc.puntos[0].vout == Decimal("5.0")
    assert vtc.puntos[-1].vout == Decimal("0")
    # Monotonía decreciente
    salidas = [p.vout for p in vtc.puntos]
    assert all(salidas[i] >= salidas[i + 1] for i in range(len(salidas) - 1))

    # Inversor asimétrico kp = 4*kn -> V_M > Vdd/2
    vtc_asym = curva_vtc_cmos("5.0", "1.0", "1.0", "1", "4", puntos=11)
    assert vtc_asym.v_m == Decimal("3.0")


def test_dl15_red_cmos_aoi_y_nand():
    # NAND2: (A*B)' -> 4 transistores, sin inversor de salida
    r_nand = red_cmos_desde_expresion(parse_expr("(A * B)'"))
    assert r_nand.requiere_inversor_salida is False
    assert r_nand.total_transistores == 4
    assert "SERIE" in r_nand.pull_down and "PARALELO" in r_nand.pull_up

    # AND2: A*B -> necesita inversor de salida (6 transistores)
    r_and = red_cmos_desde_expresion(parse_expr("A * B"))
    assert r_and.requiere_inversor_salida is True
    assert r_and.total_transistores == 6

    # AOI22: (A*B + C*D)' -> 8 transistores
    r_aoi = red_cmos_desde_expresion(parse_expr("(A*B + C*D)'"))
    assert r_aoi.requiere_inversor_salida is False
    assert r_aoi.total_transistores == 8


def test_dl15_retardo_potencia_y_pullup():
    cmos = FAMILIAS_LOGICAS["CMOS_5V"]
    r0 = retardo_y_fanout(cmos, 0)
    r4 = retardo_y_fanout(cmos, 4)
    assert r4.t_p > r0.t_p

    # P_din = 0.5 * 10e-12 * 5^2 * 100e6 = 12.5e-3 W = 12.5 mW
    p = potencia_cmos("0.5", "10e-12", "5", "100e6", i_fuga="1e-6")
    assert p.dinamica == Decimal("0.0125")
    assert p.estatica == Decimal("0.000005")
    assert p.total == Decimal("0.012505")

    # Colector abierto: Vcc=5V, Voh=2.4V, Vol=0.4V, Iol=16mA, Iih=0.4mA -> Rmin=287.5, Rmax_dc=6500
    pu = dimensionar_pullup("5", "2.4", "0.4", "0.016", "0.0004", c_bus="50e-12", t_subida_max="200e-9")
    assert pu.r_min == Decimal("287.5")
    assert pu.r_max_dc == Decimal("6500")
    assert pu.factible is True
    assert pu.r_min < pu.r_max < pu.r_max_dc


def test_dl15_temporizacion_setup_hold_inverso_reset_y_sincronizador():
    # T=10 ns, tcq=1..2 ns, tlog=2..6 ns, tsu=1 ns, th=0.5 ns, skew=0.5 ns
    # T_min = 2 + 6 + 1 + 0.5 = 9.5 ns -> setup slack = +0.5 ns
    # hold slack = (1 + 2) - (0.5 + 0.5) = +2.0 ns
    an = analizar_camino_sincrono("10", "1", "2", "2", "6", "1", "0.5", "0.5")
    assert an.t_min == Decimal("9.5")
    assert an.holgura_setup == Decimal("0.5")
    assert an.holgura_hold == Decimal("2.0")
    assert an.setup_ok and an.hold_ok and an.violaciones == ()

    # Violación de setup y hold
    bad = analizar_camino_sincrono("8", "0.2", "2", "0.1", "6", "1", "0.5", "0.5")
    assert not bad.setup_ok and not bad.hold_ok and len(bad.violaciones) == 2

    # Problema inverso: en T=10 ns con tcq=2, tsu=1, skew=0.5 caben 6.5 ns de lógica
    assert logica_maxima_para_periodo("10", "2", "1", "0.5") == Decimal("6.5")

    # Reset asíncrono
    rst = analizar_reset_asincrono("1.5", "1.0", "2.0", "0.5")
    assert rst.recovery_ok is True and rst.removal_ok is False

    # Sincronizador 2 etapas: T=10, tcq=1, tsu=1, tau=0.2 -> t_res=8, expo=40 >= 10
    sinc = sincronizador_dos_etapas("10", "1", "1", "0.2")
    assert sinc.t_resolucion == Decimal("8")
    assert sinc.exponente_mtbf == Decimal("40")
    assert sinc.seguro_didactico is True

    with pytest.raises(ValidationError):
        analizar_camino_sincrono("-5", "1", "2", "1", "2", "1", "1")
