# SPDX-License-Identifier: MIT
"""Pruebas de mejoras de Lógica Digital (Slice 3):
1. DG-10: análisis de lazos CMOS con transistores de paso y puertas de transmisión (`analizar_lazo_paso`).
2. Límites físicos y de temporización de memorias dinámicas DRAM (`analizar_limites_dram`).
3. Modelos de práctica de la placa DE2 (Prácticas 0, 1, 2 y 3) en `LogicBoardBridge` / `LogicBoard.qml`.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.digital import redes_cmos as R
from academic_core.domain.digital.memorias_pld import analizar_limites_dram
from academic_core.errors import ValidationError


def _datos_std() -> R.Datos:
    return R.Datos(
        rsn=Fraction(1000),
        rsp=Fraction(2000),
        cox=Fraction(1, 1000),
        wn=Fraction(2),
        wp=Fraction(4),
        ln=Fraction(1),
        lp=Fraction(1),
        vdd=Fraction(5),
        cargas={"N2": Fraction(1, 100)},
    )


def _inv(salida: str, entrada: str) -> R.Etapa:
    g = ("g", entrada)
    return R.Etapa(salida, g, g)


def test_dg10_pass_transistor_loop_oscillator_bistable_degraded_and_open():
    d = _datos_std()

    # 1. Oscilador en anillo con puerta de transmisión (3 inversores + TG cerrada)
    osc_c = R.Circuito(
        entradas=("EN", "nEN"),
        elementos=(
            _inv("N1", "N3"),
            _inv("N2", "N1"),
            R.Paso(salida="N2P", entrada="N2", puerta="EN", tipo="t", negada="nEN"),
            _inv("N3", "N2P"),
        ),
    )
    res_osc = R.analizar_lazo_paso(osc_c, d, {"EN": 1, "nEN": 0})
    assert res_osc.comportamiento == "oscila"
    assert res_osc.periodo is not None and res_osc.periodo > 0
    assert "N2P" in res_osc.pasos_en_lazo

    # Con TG abierta (EN=0, nEN=1): el lazo se abre y conserva carga (abierto)
    res_open = R.analizar_lazo_paso(osc_c, d, {"EN": 0, "nEN": 1})
    assert res_open.comportamiento == "abierto"

    # 2. Cerrojo biestable con 2 inversores + TG cerrada (mantiene 0 o 1)
    latch_c = R.Circuito(
        entradas=("EN", "nEN"),
        elementos=(
            _inv("Q", "QbP"),
            _inv("Qb", "Q"),
            R.Paso(salida="QbP", entrada="Qb", puerta="EN", tipo="t", negada="nEN"),
        ),
    )
    res_bi = R.analizar_lazo_paso(latch_c, d, {"EN": 1, "nEN": 0})
    assert res_bi.comportamiento == "biestable"
    assert len(res_bi.estados_estables) == 2

    # 3. Lazo con NMOS de paso (degradación V_DD - V_th al pasar un 1)
    deg_c = R.Circuito(
        entradas=("EN",),
        elementos=(
            _inv("Q", "QbP"),
            _inv("Qb", "Q"),
            R.Paso(salida="QbP", entrada="Qb", puerta="EN", tipo="n"),
        ),
    )
    res_deg = R.analizar_lazo_paso(deg_c, d, {"EN": 1})
    assert res_deg.comportamiento == "degradado"
    assert any("V_DD − V_th" in msg for msg in res_deg.caida_umbral)


def test_dram_limits_jedec_standard_and_fail_closed():
    # DRAM tipo DDR: 8192 filas, t_ret = 64 ms, t_RFC = 260 ns -> t_REFI = 7.8125 us
    r = analizar_limites_dram(
        8192, "64", "260",
        t_rcd_ns="15", t_cas_ns="15", t_rp_ns="15", t_ras_ns="35",
    )
    assert r.factible is True
    assert r.t_refi_us == Decimal("7.8125")
    assert Decimal("3.32") < r.sobrecarga_refresco_pct < Decimal("3.34")
    assert r.t_rc_ns == Decimal("50")
    assert r.latencia_acceso_aleatorio_ns == Decimal("30")
    assert r.latencia_acierto_pagina_ns == Decimal("15")
    assert r.latencia_fallo_pagina_ns == Decimal("45")

    # Caso inviable: t_RFC >= t_REFI -> falla cerrado (factible=False)
    bad = analizar_limites_dram(8192, "64", "8000")
    assert bad.factible is False
    assert bad.sobrecarga_refresco_pct >= Decimal("100")
    assert any("Inviable" in a for a in bad.avisos)

    # Entradas fuera de dominio
    with pytest.raises(ValidationError):
        analizar_limites_dram(0, "64", "260")
    with pytest.raises(ValidationError):
        analizar_limites_dram(1024, "-1", "260")


def test_de2_practice_0_and_1_in_qml_logic_board(qapp):
    pytest.importorskip("PySide6")
    from PySide6.QtCore import QObject, Signal
    from academic_core.ui.qml_logic_board import LogicBoardBridge

    class _FakeBoard(QObject):
        toggled = Signal()
        live = False

    class _FakeDrawing(QObject):
        changed = Signal()
        said = Signal(str)

        def __init__(self):
            super().__init__()
            self.board = _FakeBoard(self)

    draw = _FakeDrawing()
    board = LogicBoardBridge(draw)
    board.show(True)

    # Práctica 0: MUX 2:1 de 4 bits + BCD -> 7 segmentos
    board.setMode("p0")
    board.setPractice0(5, 9, 0)
    v0 = board.view
    assert v0["mode"] == "p0" and v0["p0"]["out"] == 5
    by_hex = {d["n"]: d["reads"] for d in v0["digits"]}
    assert by_hex[6] == "5" and by_hex[4] == "9" and by_hex[0] == "5"
    board.setPractice0(5, 9, 1)
    by_hex = {d["n"]: d["reads"] for d in board.view["digits"]}
    assert by_hex[0] == "9"

    # Práctica 1: Nucli_P1 (ajedrez alfil/torre)
    board.setMode("p1")
    board.setPractice1(2, 3, 5, 6, 0)  # alfil en diagonal -> MOK = 1
    assert board.view["p1"]["mok"] == 1
    board.setPractice1(2, 3, 4, 6, 0)  # alfil fuera de diagonal -> MOK = 0
    assert board.view["p1"]["mok"] == 0
    board.setPractice1(2, 3, 2, 7, 1)  # torre en columna -> MOK = 1
    assert board.view["p1"]["mok"] == 1
