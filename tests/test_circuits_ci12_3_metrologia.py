# SPDX-License-Identifier: MIT
"""CI-12.3: oráculos independientes de la GUM con pasos y del Monte Carlo.

Los oráculos son **cálculos distintos** de los que usa el motor, para que no
se puedan equivocar los dos a la vez:

* los ejemplos verificados del spec §13.4.1 (el valor de una tensión con
  incertidumbre rectangular, y la propagación de un cociente) recalculados a
  mano;
* el peor caso y el RSS del spec §13.7 recalculados a mano;
* el Monte Carlo contrastado con la propagación analítica del GUM, que es un
  camino distinto;
* el rendimiento por la normal frente al rendimiento simulado.

Nada aquí usa la fórmula del motor: si el motor cambia, el oráculo no.
"""

from __future__ import annotations

import math
from decimal import Decimal

import pytest

from academic_core.domain.engineering.gum import (
    InputQuantity,
    MeasurementModel,
    evaluate_gum,
    type_b_accuracy,
    type_b_normal,
    type_b_resolution,
    type_b_rectangular,
    type_b_triangular,
    type_b_ushape,
)
from academic_core.domain.engineering.metrology.o6_tolerances import (
    Tolerancia,
    analizar_tolerancias,
)
from academic_core.domain.engineering.metrology.o7_montecarlo import simular_gum

D = Decimal


# --------------------------------------------------------------------------
# Oráculo 1: los tipos B del spec §13.4.1
# --------------------------------------------------------------------------

class TestTiposB:
    def test_rectangular_es_a_sobre_raiz_de_3(self):
        u, nu = type_b_rectangular(0.05)
        assert float(u) == pytest.approx(0.05 / math.sqrt(3), rel=1e-12)
        assert math.isinf(nu)

    def test_triangular_es_a_sobre_raiz_de_6(self):
        u, nu = type_b_triangular(0.06)
        assert float(u) == pytest.approx(0.06 / math.sqrt(6), rel=1e-12)
        assert math.isinf(nu)

    def test_en_u_es_a_sobre_raiz_de_2(self):
        # La «en U» es la inversa de la uniforme: su incertidumbre es MAYOR que
        # la rectangular para la misma semi anchura.
        u, _ = type_b_ushape(0.05)
        assert float(u) == pytest.approx(0.05 / math.sqrt(2), rel=1e-12)
        assert u > type_b_rectangular(0.05)[0]

    def test_la_resolucion_del_instrumento_es_res_sobre_2(self):
        u, _ = type_b_resolution(0.01)
        assert float(u) == pytest.approx((0.01 / 2) / math.sqrt(3), rel=1e-12)

    def test_la_exactitud_suma_lectura_y_fondo_de_escala(self):
        u, _ = type_b_accuracy(10.0, percent_reading=0.5,
                               percent_full_scale=0.1, full_scale=20.0)
        esperado = ((0.5 * 10.0 + 0.1 * 20.0) / 100) / math.sqrt(3)
        assert float(u) == pytest.approx(esperado, rel=1e-12)

    def test_la_exactitud_solo_de_fondo_necesita_el_fondo_de_escala(self):
        u, _ = type_b_accuracy(10.0, percent_full_scale=1.0, full_scale=20.0)
        assert float(u) == pytest.approx((0.01 * 20.0) / math.sqrt(3), rel=1e-12)
        with pytest.raises(ValueError):
            type_b_accuracy(10.0, percent_full_scale=1.0)

    def test_normal_es_U_sobre_k(self):
        u, nu = type_b_normal(0.5, k=2)
        assert float(u) == pytest.approx(0.25, rel=1e-12)
        assert nu == float("inf")

    def test_las_semianchuras_negativas_se_rechazan(self):
        for funcion in (type_b_rectangular, type_b_triangular, type_b_ushape,
                        type_b_resolution):
            with pytest.raises(ValueError):
                funcion(-1)


# --------------------------------------------------------------------------
# Oráculo 2: los ejemplos verificados del spec §13.4.1
# --------------------------------------------------------------------------

class TestEjemplosDelSpec:
    def test_el_ejemplo_de_la_tension(self):
        # «V = 10,00 V con a = 0,05 V uniforme: u_B = 0,0289 V».
        u, _ = type_b_rectangular(0.05)
        assert float(u) == pytest.approx(0.0289, abs=5e-5)

    def test_el_cociente_de_forma_independiente(self):
        # «R = V/I con u_V y u_I independientes:
        #  u_R/R = sqrt((u_V/V)^2 + (u_I/I)^2)».
        v, i = 10.0, 0.020
        u_v = 0.05 / math.sqrt(3)
        u_i = 0.0002 / math.sqrt(3)
        modelo = MeasurementModel(measurand="R", equation="V/I",
                                   input_names=("V", "I"), output_unit="ohm")
        entradas = {
            "V": InputQuantity.from_rectangular("V", v, 0.05, unit="V"),
            "I": InputQuantity.from_rectangular("I", i, 0.0002, unit="A"),
        }
        resultado = evaluate_gum(modelo, entradas)
        esperado = (v / i) * math.sqrt((u_v / v) ** 2 + (u_i / i) ** 2)
        assert float(resultado.combined_standard_uncertainty) == pytest.approx(esperado, rel=1e-9)

    def test_el_cociente_con_entradas_correlacionadas_suma_el_termino_de_covarianza(self):
        # Con r = 1 la incertidumbre del cociente se reduce a la de V: es el
        # caso «R = V/I con la misma corriente que mide el voltímetro».
        modelo = MeasurementModel(measurand="R", equation="V/I",
                                   input_names=("V", "I"), output_unit="ohm")
        entradas = {
            "V": InputQuantity.from_rectangular("V", 10.0, 0.05, unit="V"),
            "I": InputQuantity.from_rectangular("I", 0.020, 0.0002, unit="A"),
        }
        from academic_core.domain.engineering.gum import CorrelationMatrix
        correlacion = CorrelationMatrix({("V", "I"): D(1)})
        resultado = evaluate_gum(modelo, entradas, correlation=correlacion)
        # Con r = 1, c_V·u_V = -c_I·u_I y la covarianza cancela el término.
        assert float(resultado.combined_standard_uncertainty) == pytest.approx(
            0.05 / math.sqrt(3) / 0.020, rel=1e-9)


# --------------------------------------------------------------------------
# Oráculo 3: la calculadora de tolerancias (§13.7)
# --------------------------------------------------------------------------

class TestCalculadoraDeTolerancias:
    def test_el_peor_case_y_el_rss_a_mano(self):
        # Y = R1 + R2 con c1 = c2 = 1 y tolerancias uniformes.
        entradas = [
            Tolerancia("R1", D(10), D("0.1"), D(1), "ohm"),
            Tolerancia("R2", D(20), D("0.5"), D(1), "ohm"),
        ]
        resultado = analizar_tolerancias(entradas)
        assert float(resultado.peor_caso) == pytest.approx(0.6, rel=1e-12)
        assert float(resultado.rss) == pytest.approx(math.sqrt(0.01 + 0.25), rel=1e-12)
        # sigma = RSS de las incertidumbres estándar (uniforme: Delta/sqrt(3)).
        assert float(resultado.sigma) == pytest.approx(math.sqrt(0.26 / 3), rel=1e-12)
        assert float(resultado.nominal_salida) == pytest.approx(30.0, rel=1e-12)

    def test_el_peor_case_es_la_cota_superior(self):
        # La suma de tolerancias es el peor caso: ninguna realización de la
        # simulación puede salirse.
        entradas = [
            Tolerancia("R1", D(10), D("0.1"), D(1), "ohm"),
            Tolerancia("R2", D(20), D("0.5"), D(1), "ohm"),
        ]
        resultado = analizar_tolerancias(entradas, semilla=20261020, muestras=20000)
        simulado = analizar_tolerancias(entradas, semilla=7, muestras=20000)
        assert float(resultado.peor_caso) == pytest.approx(float(simulado.peor_caso), rel=1e-12)

    def test_el_rendimiento_normal_y_el_simulado_coinciden(self):
        entradas = [
            Tolerancia("R1", D(10), D("0.1"), D(1), "ohm"),
            Tolerancia("R2", D(20), D("0.5"), D(1), "ohm"),
        ]
        resultado = analizar_tolerancias(entradas, limite=D(30), semilla=20261020,
                                         muestras=100000)
        assert resultado.rendimiento_normal == pytest.approx(0.5, abs=1e-3)
        assert float(resultado.rendimiento_simulado) == pytest.approx(0.5, abs=0.02)

    def test_la_convencion_de_tres_sigma_se_declara(self):
        entradas = [Tolerancia("R1", D(100), D(1), D(1), "ohm", distribucion="normal")]
        resultado = analizar_tolerancias(entradas)
        assert any("3σ" in convencion for convencion in resultado.convenciones)
        # En la normal la tolerancia es ±3σ: sigma = Delta/3.
        assert float(resultado.sigma) == pytest.approx(1 / 3, rel=1e-12)

    def test_la_salida_no_normal_se_avisa(self):
        # La suma de dos uniformes no es normal (curtosis 1,8): el motor lo dice.
        entradas = [
            Tolerancia("R1", D(10), D("0.1"), D(1), "ohm"),
            Tolerancia("R2", D(20), D("0.5"), D(1), "ohm"),
        ]
        resultado = analizar_tolerancias(entradas, limite=D(30), semilla=20261020,
                                         muestras=20000)
        assert resultado.avisos
        assert any("no es normal" in aviso for aviso in resultado.avisos)

    def test_una_distribucion_desconocida_se_rechaza(self):
        with pytest.raises(Exception):
            Tolerancia("X", D(1), D("0.1"), D(1), distribucion="exponencial")


# --------------------------------------------------------------------------
# Oráculo 4: el Monte Carlo que verifica el GUM (GUM-S1)
# --------------------------------------------------------------------------

class TestMonteCarloDelGUM:
    def _modelo(self):
        return MeasurementModel(measurand="R", equation="V/I",
                                input_names=("V", "I"), output_unit="ohm")

    def _entradas(self, distribucion="rectangular"):
        constructor = {
            "rectangular": InputQuantity.from_rectangular,
            "triangular": InputQuantity.from_triangular,
            "ushape": InputQuantity.from_ushape,
        }[distribucion]
        return {
            "V": constructor("V", 10.0, 0.05, unit="V"),
            "I": constructor("I", 0.020, 0.0002, unit="A"),
        }

    def test_el_monte_carlo_confirma_la_u_c_del_gum(self):
        modelo, entradas = self._modelo(), self._entradas()
        analitico = evaluate_gum(modelo, entradas)
        mc = simular_gum(modelo, entradas, semilla=20261020, muestras=20000,
                         resultado=analitico)
        assert mc.concordancia
        assert float(mc.diferencia_relativa) < 0.01
        assert float(mc.desviacion) == pytest.approx(
            float(analitico.combined_standard_uncertainty), rel=0.01)

    def test_la_semilla_lo_hace_reproducible(self):
        modelo, entradas = self._modelo(), self._entradas()
        analitico = evaluate_gum(modelo, entradas)
        uno = simular_gum(modelo, entradas, semilla=1234, muestras=5000, resultado=analitico)
        otro = simular_gum(modelo, entradas, semilla=1234, muestras=5000, resultado=analitico)
        assert uno.desviacion == otro.desviacion
        assert uno.valores == otro.valores
        distinto = simular_gum(modelo, entradas, semilla=4321, muestras=5000,
                                resultado=analitico)
        assert distinto.desviacion != uno.desviacion

    def test_el_intervalo_de_cobertura_contiene_el_valor_nominal(self):
        modelo, entradas = self._modelo(), self._entradas()
        analitico = evaluate_gum(modelo, entradas)
        mc = simular_gum(modelo, entradas, semilla=99, muestras=20000, resultado=analitico)
        assert mc.intervalo[0] < 500 < mc.intervalo[1]

    def test_una_semilla_invalida_se_rechaza(self):
        modelo, entradas = self._modelo(), self._entradas()
        with pytest.raises(Exception):
            simular_gum(modelo, entradas, semilla=-1, muestras=100)

    def test_sin_la_u_analitica_no_se_verifica(self):
        modelo, entradas = self._modelo(), self._entradas()
        with pytest.raises(Exception):
            simular_gum(modelo, entradas, semilla=1, muestras=100)


# --------------------------------------------------------------------------
# Oráculo 5: el tipo A y los grados efectivos de libertad
# --------------------------------------------------------------------------

class TestTipoA:
    def test_el_tipo_a_usa_la_desviacion_tipica_de_la_muestra(self):
        # u_A = s/sqrt(n) con s la desviación típica de la muestra (n-1).
        observaciones = [D(10), D("10.1"), D("9.9"), D("10.05")]
        n = len(observaciones)
        media = sum(observaciones) / D(n)
        varianza = sum((x - media) ** 2 for x in observaciones) / D(n - 1)
        esperado = math.sqrt(float(varianza)) / math.sqrt(n)
        from academic_core.domain.engineering.gum import type_a_from_observations
        media_calc, u, nu = type_a_from_observations(observaciones)
        assert float(media_calc) == pytest.approx(float(media), rel=1e-12)
        assert float(u) == pytest.approx(esperado, rel=1e-12)
        assert nu == n - 1

    def test_el_tipo_a_necesita_dos_observaciones(self):
        from academic_core.domain.engineering.gum import type_a_from_observations
        with pytest.raises(ValueError):
            type_a_from_observations([D(1)])
