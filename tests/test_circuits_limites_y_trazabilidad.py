# SPDX-License-Identifier: MIT
"""Tests de límites de operación / SOA (C-09) y calibración/trazabilidad metrológica (C-13)."""

from __future__ import annotations

from decimal import Decimal
import math

import pytest

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.limites_dispositivos import calc_limites_soa
from academic_core.domain.circuits.circuits.trazabilidad_metrologica import (
    calc_calibracion_patron,
    calc_trazabilidad_metrologica,
)


class TestLimitesSOA:
    def test_bjt_dentro_soa_con_derrateo_y_avalancha(self):
        # BJT: BV_CBO = 120 V, beta = 16, n = 4 -> BV_CEO = 120 / 2 = 60 V
        # T_j,max = 150 C, T_a = 50 C, R_th = 20 K/W -> P_term = 5 W (< p_max = 10 W)
        # Punto: Vce = 20 V, Ic = 0.2 A -> P = 4 W <= 5 W, T_j = 50 + 80 = 130 C
        r = calc_limites_soa(
            v_op="20 V",
            i_op="0.2 A",
            i_max="1 A",
            tipo="bjt",
            p_max="10 W",
            tj_max="150",
            t_amb="50",
            rth_ja="20",
            bv_cbo="120 V",
            beta="16",
            n_avalancha="4",
        )
        assert r.sello.ok
        v = r.valor
        assert v["dentro_soa"] is True
        assert v["violaciones"] == ()
        assert abs(v["bv_ceo"] - Decimal("60")) < Decimal("1e-20")
        assert v["p_op"] == Decimal("4")
        assert v["p_max_efectiva"] == Decimal("5")
        assert v["tj"] == Decimal("130")
        assert v["limite_activo"] == "potencia"
        assert abs(v["margen_p"] - Decimal("0.2")) < Decimal("1e-20")
        assert len(v["esquinas_soa"]) >= 4

    def test_bjt_fuera_soa_segunda_ruptura_y_potencia(self):
        # Segunda ruptura desde V_sb = 30 V, I_sb = 0.5 A, k_sb = 2
        # A V = 45 V -> I_sb_lim = 0.5 * (30/45)^2 = 0.5 * 4/9 = 2/9 ≈ 0.2222 A
        r = calc_limites_soa(
            v_op="45 V",
            i_op="0.3 A",
            i_max="2 A",
            tipo="bjt",
            v_max="60 V",
            p_max="20 W",
            v_sb="30 V",
            i_sb="0.5 A",
            k_sb="2",
        )
        assert r.sello.ok
        v = r.valor
        assert v["dentro_soa"] is False
        assert "segunda_ruptura" in v["violaciones"]
        assert "potencia" not in v["violaciones"]  # 45*0.3 = 13.5 W <= 20 W

    def test_mosfet_puerta_excedida(self):
        r = calc_limites_soa(
            v_op="12 V",
            i_op="2 A",
            i_max="10 A",
            tipo="mosfet",
            v_max="60 V",
            p_max="40 W",
            v_gs="22 V",
            v_gs_max="20 V",
        )
        assert r.sello.ok
        assert r.valor["dentro_soa"] is False
        assert r.valor["violaciones"] == ("puerta",)

    def test_diodo_limites_y_validaciones(self):
        r = calc_limites_soa(
            v_op="0.8 V",
            i_op="1.5 A",
            i_max="1 A",
            tipo="diodo",
            v_max="100 V",
            p_max="2 W",
        )
        assert r.sello.ok
        assert r.valor["dentro_soa"] is False
        assert r.valor["violaciones"] == ("corriente",)

    def test_entradas_invalidas_y_sin_float(self):
        with pytest.raises(EntradaInvalida):
            calc_limites_soa(v_op="10 V", i_op="1 A", i_max="2 A", tipo="igbt", v_max="50 V", p_max="20 W")
        with pytest.raises(EntradaInvalida):
            calc_limites_soa(v_op="10 V", i_op="1 A", i_max="2 A", tipo="bjt", p_max="20 W")
        with pytest.raises(EntradaInvalida):
            calc_limites_soa(v_op="10 V", i_op="1 A", i_max="2 A", tipo="bjt", v_max="50 V", tj_max="25", t_amb="30", rth_ja="10")


class TestCalibracionYTrazabilidad:
    def test_calibracion_patron_contra_oraculo_independiente(self):
        lecturas = ["10.01", "10.02", "10.00", "10.03", "10.01"]
        r = calc_calibracion_patron(
            lecturas=lecturas,
            valor_patron="10.00",
            u_expandida_patron="0.01",
            k_patron="2",
            resolucion="0.01",
            deriva="0.005",
            emp="0.05",
        )
        assert r.sello.ok
        v = r.valor
        # Oráculo independiente en math
        xs = [10.01, 10.02, 10.00, 10.03, 10.01]
        mean = sum(xs) / len(xs)
        s = math.sqrt(sum((x - mean) ** 2 for x in xs) / (len(xs) - 1))
        ua = s / math.sqrt(len(xs))
        upat = 0.01 / 2.0
        ures = 0.01 / math.sqrt(12.0)
        uder = 0.005 / math.sqrt(3.0)
        uc = math.sqrt(ua**2 + upat**2 + ures**2 + uder**2)

        assert math.isclose(float(v["media"]), mean, rel_tol=1e-12)
        assert math.isclose(float(v["error_sistematico"]), mean - 10.0, rel_tol=1e-12)
        assert math.isclose(float(v["correccion"]), 10.0 - mean, rel_tol=1e-12)
        assert math.isclose(float(v["u_c"]), uc, rel_tol=1e-12)
        assert v["k"] >= Decimal("1.95")
        assert v["conforme"] is True

    def test_trazabilidad_metrologica_cadena_completa_y_vigencia(self):
        cadena = [
            {
                "nivel": "patron_primario_SI",
                "certificado": "CEM-2026-001",
                "u_expandida": "0.002",
                "k": "2",
                "valido_hasta": "2027-06-30",
            },
            {
                "nivel": "patron_trabajo",
                "certificado": "LAB-2026-042",
                "u_expandida": "0.006",
                "k": "2",
                "valido_hasta": "2026-12-31",
            },
            {
                "nivel": "calibracion_multimetro",
                "certificado": "CAL-2026-109",
                "u_estandar": "0.004",
                "nu": "20",
                "valido_hasta": "2026-12-31",
            },
        ]
        r = calc_trazabilidad_metrologica(
            instrumento="Multímetro DMM-01",
            cadena=cadena,
            lecturas=["5.010", "5.012", "5.008", "5.010"],
            unidad="V",
            correccion_cal="-0.008",
            resolucion="0.001",
            tolerancia="0.05",
            fecha_medida="2026-12-17",
        )
        assert r.sello.ok
        v = r.valor
        assert v["cadena_integra"] is True
        assert v["vigente"] is True
        assert v["valor_corregido"] == Decimal("5.002")
        # Oráculo independiente para u_cadena = sqrt(0.001^2 + 0.003^2 + 0.004^2) = sqrt(26e-6)
        assert math.isclose(float(v["u_cadena"]), math.sqrt(0.001**2 + 0.003**2 + 0.004**2), rel_tol=1e-12)
        assert v["tur"] > Decimal("4")
        assert "CEM-2026-001" in v["informe"]
        assert "Multímetro DMM-01" in v["informe"]

    def test_trazabilidad_detecta_certificado_vencido_y_cadena_rota(self):
        cadena_vencida = [
            {
                "nivel": "patron_trabajo",
                "certificado": "LAB-2024-01",
                "u_estandar": "0.005",
                "valido_hasta": "2025-01-01",
            }
        ]
        r = calc_trazabilidad_metrologica(
            instrumento="DMM-02",
            cadena=cadena_vencida,
            lecturas=["1.00", "1.01"],
            fecha_medida="2026-12-17",
        )
        assert r.sello.ok
        assert r.valor["vigente"] is False
        assert len(r.valor["alertas_vigencia"]) == 1

        with pytest.raises(EntradaInvalida, match="certificado ausente"):
            calc_trazabilidad_metrologica(
                instrumento="DMM-02",
                cadena=[{"nivel": "patron", "certificado": "", "u_estandar": "0.01"}],
                lecturas=["1.00"],
            )
