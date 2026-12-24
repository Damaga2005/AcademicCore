# SPDX-License-Identifier: MIT
"""Cierre de la oleada 2 (tanda final): equilibrio 3D, precesion, acoplados,
batidos, aleta/NTU cruzado, aberracion esferica, potenciales/gauge y Rankine.

Valores esperados recomputados desde las formulas declaradas; regresiones
de comportamiento, no validacion oficial.
"""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.physics import muestras
from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.enunciado import proponer_borrador


def _calc(op, entrada=None):
    datos = dict(muestras.MUESTRAS[op]) if entrada is None else entrada
    return calcular({"operacion": op, "entrada": datos})


def test_equilibrio_general_3d():
    r = _calc("equilibrio_general_3d")
    esperado = 500.0 / (2 * 0.5773502691896258)
    assert r.ok
    assert r.valores["magnitud_1_N"] == pytest.approx(esperado)
    assert r.valores["magnitud_2_N"] == pytest.approx(esperado)
    assert r.valores["magnitud_3_N"] == pytest.approx(0.0, abs=1e-9)


def test_precesion_libre_y_peon():
    r = _calc("precesion_y_rotacion_libre")
    assert r.ok
    assert r.valores["frecuencia_precesion_cuerpo_rad_s"] == pytest.approx(1.0)
    assert r.valores["omega1_en_t_rad_s"] == pytest.approx(math.cos(0.5))
    assert r.valores["omega2_en_t_rad_s"] == pytest.approx(math.sin(0.5))
    rp = _calc("precesion_y_rotacion_libre", {
        "modo": "peon", "masa_kg": 1.0, "distancia_cm_m": 0.1,
        "I3_kg_m2": 0.01, "omega_spin_rad_s": 50.0, "g_m_s2": 9.81})
    assert rp.valores["frecuencia_precesion_rad_s"] == pytest.approx(1.962)


def test_osciladores_acoplados_modos_normales():
    r = _calc("osciladores_acoplados_modos_normales")
    assert r.ok
    assert r.valores["frecuencia_modo1_Hz"] == pytest.approx(math.sqrt(100) / (2 * math.pi))
    assert r.valores["frecuencia_modo2_Hz"] == pytest.approx(math.sqrt(200) / (2 * math.pi))
    assert r.valores["relacion_modo1_x2_x1"] == pytest.approx(1.0)
    assert r.valores["relacion_modo2_x2_x1"] == pytest.approx(-1.0)


def test_batidos_ondas():
    r = _calc("batidos_ondas")
    assert r.ok
    assert r.valores["frecuencia_batido_Hz"] == pytest.approx(4.0)
    assert r.valores["frecuencia_media_Hz"] == pytest.approx(442.0)
    assert r.valores["valor_en_t"] == pytest.approx(0.0, abs=1e-9)


def test_aleta_y_ntu_cruzado():
    r = _calc("aleta_e_intercambiador_cruzado")
    assert r.ok
    m_par = math.sqrt(50.0 * 0.1 / (200.0 * 0.001))
    lc = 0.1 + 0.001 / 0.1
    assert r.valores["Q_aleta_W"] == pytest.approx(
        math.sqrt(50.0 * 0.1 * 200.0 * 0.001) * 50.0 * math.tanh(m_par * lc))
    rc = _calc("aleta_e_intercambiador_cruzado", {
        "modo": "ntu_cruzado", "m_caliente_kg_s": 1.0, "cp_caliente_J_kgK": 4180.0,
        "m_frio_kg_s": 1.5, "cp_frio_J_kgK": 4180.0, "UA_WK": 5000.0,
        "T_caliente_in_K": 350.0, "T_frio_in_K": 300.0})
    assert rc.ok
    cr = 4180.0 / 6270.0
    ntu = 5000.0 / 4180.0
    assert rc.valores["efectividad"] == pytest.approx(_mason(ntu, cr), rel=0.01)


def _mason(ntu, cr):
    """Flujo cruzado sin mezcla: solución exacta en serie (Mason, 1954), no la correlación del motor."""
    def cola(x, n):
        return 1.0 - math.exp(-x) * sum(x ** m / math.factorial(m) for m in range(n + 1))
    return sum(cola(ntu, n) * cola(cr * ntu, n) for n in range(80)) / (cr * ntu)


@pytest.mark.parametrize("ua, m_frio", [(1000.0, 1.0), (5000.0, 1.5), (12540.0, 2.0), (20900.0, 1.1), (3000.0, 6.0)])
def test_ntu_cruzado_contra_la_serie_exacta(ua, m_frio):
    # la correlación es aproximada: se admite un 5 % (con la fórmula de antes el error llegaba al 33 %)
    r = _calc("aleta_e_intercambiador_cruzado", {
        "modo": "ntu_cruzado", "m_caliente_kg_s": 1.0, "cp_caliente_J_kgK": 4180.0,
        "m_frio_kg_s": m_frio, "cp_frio_J_kgK": 4180.0, "UA_WK": ua,
        "T_caliente_in_K": 350.0, "T_frio_in_K": 300.0})
    assert r.valores["efectividad"] == pytest.approx(_mason(ua / 4180.0, 1.0 / m_frio), rel=0.05)
    assert r.valores["efectividad_exacta"] == pytest.approx(_mason(ua / 4180.0, 1.0 / m_frio), rel=1e-12)


def test_aberracion_esferica_plano_convexa():
    r = _calc("aberracion_esferica_lente")
    assert r.ok
    assert r.valores["aberracion_longitudinal_m"] > 0
    assert r.valores["focal_marginal_m"] < r.valores["focal_paraxial_m"]
    assert r.valores["diametro_circulo_confusion_en_foco_m"] > 0


def test_potenciales_gauge():
    r = _calc("potenciales_gauge")
    assert r.ok
    assert r.valores["E_pred_x_V_m"] == pytest.approx(-1.0)
    assert r.valores["B_pred_z_T"] == pytest.approx(2.0)
    assert r.valores["phi_en_punto_V"] == pytest.approx(6.0)
    assert r.valores["A_prima_x_T_m"] == pytest.approx(-1.9)


def test_ciclo_rankine_con_entalpias_suministradas():
    r = _calc("ciclos_termicos_avanzados", {
        "modo": "rankine", "h1_turbina_entrada_J_kg": 3400.0,
        "h2_turbina_salida_J_kg": 2600.0, "h3_bomba_entrada_J_kg": 400.0,
        "h4_bomba_salida_J_kg": 420.0, "gamma": 1.4})
    assert r.ok
    assert r.valores["trabajo_neto_J_kg"] == pytest.approx(780.0)
    assert r.valores["rendimiento"] == pytest.approx(780.0 / 2980.0)


@pytest.mark.parametrize("texto,esperado", [
    ("Un giroscopio en rotacion libre alrededor de su eje de simetria: "
     "precesion del eje y conservacion de la energia rotacional.",
     "precesion_y_rotacion_libre"),
    ("Dos osciladores acoplados por un muelle: frecuencias de los modos "
     "normales de oscilacion.", "osciladores_acoplados_modos_normales"),
    ("Calcu la aberracion esferica de una lente plano convexa para un rayo "
     "marginal a 2 cm del eje.", "aberracion_esferica_lente"),
])
def test_enunciado_recomienda_cierre_oleada2(texto, esperado):
    assert proponer_borrador(texto).operacion == esperado

def test_transmisibilidad_aislamiento_casos():
    # Esperados a mano desde la formula cerrada TR(r, zeta):
    # r=3, zeta=0.05 -> TR = sqrt(1.09/64.09) = 0.1304121675203419
    # (-17.6936 dB); resonancia r=1, zeta=0.1 -> sqrt(26) = 5.0990195135927845.
    from academic_core.domain.circuits.mathlab.verify import VERIFIED
    r = _calc("aislamiento_vibraciones_transmisibilidad",
              {"frecuencia_excitacion_Hz": 30.0, "frecuencia_natural_Hz": 10.0,
               "amortiguamiento_relativo": 0.05})
    assert r.ok and r.sello.verdict == VERIFIED
    assert r.valores["ratio_frecuencias"] == pytest.approx(3.0, rel=1e-12)
    assert r.valores["transmisibilidad"] == pytest.approx(0.1304121675203419, rel=1e-9)
    assert r.valores["ganancia_dB"] == pytest.approx(-17.693637736434432, rel=1e-9)
    assert r.valores["zona"] == "aislamiento"
    r_res = _calc("aislamiento_vibraciones_transmisibilidad",
                  {"frecuencia_excitacion_Hz": 10.0, "frecuencia_natural_Hz": 10.0,
                   "amortiguamiento_relativo": 0.1})
    assert r_res.ok
    assert r_res.valores["transmisibilidad"] == pytest.approx(5.0990195135927845, rel=1e-9)
    assert r_res.valores["zona"] == "amplificacion"
    r_baja = _calc("aislamiento_vibraciones_transmisibilidad",
                   {"frecuencia_excitacion_Hz": 1.0, "frecuencia_natural_Hz": 10.0,
                    "amortiguamiento_relativo": 0.05})
    assert r_baja.valores["transmisibilidad"] == pytest.approx(1.0100999847480054, rel=1e-9)


def test_transmisibilidad_errores():
    with pytest.raises(Exception):
        _calc("aislamiento_vibraciones_transmisibilidad",
              {"frecuencia_excitacion_Hz": 10.0, "frecuencia_natural_Hz": 10.0,
               "amortiguamiento_relativo": 0.0})
    with pytest.raises(Exception):
        _calc("aislamiento_vibraciones_transmisibilidad",
              {"frecuencia_excitacion_Hz": 0.0, "frecuencia_natural_Hz": 10.0,
               "amortiguamiento_relativo": 0.1})
    with pytest.raises(Exception):
        _calc("aislamiento_vibraciones_transmisibilidad",
              {"frecuencia_excitacion_Hz": 30.0, "frecuencia_natural_Hz": 10.0,
               "amortiguamiento_relativo": -0.1})
