# SPDX-License-Identifier: MIT
"""Operaciones que solo acertaban con los datos de su examen, contrastadas con otros.

Las leyes están escritas aparte. Que cumplan estas propiedades en estos casos no prueba las demás.
"""

from __future__ import annotations

import cmath
import math

import pytest

from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.variantes import datos
from academic_core.errors import ValidationError

ETA = 120 * math.pi


def _go(op, caso="", **cambios):
    r = calcular({"operacion": op, "entrada": {**datos(op, caso), **cambios}})
    return r.valores, r.sello.verdict


def _cruz(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


@pytest.mark.parametrize("grados", [20.0, 45.0, 60.0, 110.0])
def test_la_onda_reconstruida_es_transversal(grados):
    v, sello = _go("reconstruccio_ona_restriccions_geometriches", angulo_y_rad=math.radians(grados))
    k, e = v["u_k"], (v["Ex_V_m"], v["Ey_V_m"], 0.0)
    assert sello == "verificado" and math.degrees(math.acos(k[1])) == pytest.approx(grados)
    assert sum(a * b for a, b in zip(k, e, strict=True)) == pytest.approx(0, abs=1e-9)
    assert math.hypot(*e) ** 2 / (2 * ETA) == pytest.approx(1.0, rel=1e-6)
    h = _cruz(k, e)
    assert h[0] == h[1] == 0 and h[2] / ETA == pytest.approx(v["Hz_A_m"], rel=1e-6)


@pytest.mark.parametrize("normal", [[-1.0, 0.0, 0.0], [-3.0, 0.0, 0.0], [1.0, 1.0, 2.0], [0.0, 5.0, 0.0]])
def test_el_flujo_no_depende_del_largo_de_la_normal(normal):
    k = (-3.0, 7.0, 2.0)
    v, sello = _go("flux_potencia_superficie_finita_apertura", kx=k[0], ky=k[1], kz=k[2], normal_superficie=normal)
    coseno = abs(sum(a * b for a, b in zip(k, normal, strict=True))) / math.hypot(*k) / math.hypot(*normal)
    assert sello == "verificado" and v["E0_V_m"] ** 2 / (2 * ETA) * coseno * 0.5 == pytest.approx(0.0117, rel=1e-6)


def test_el_flujo_rechaza_lo_que_no_cruza():
    for normal in ([0.0, 0.0, 0.0], [0.0, 0.0, 1.0]):
        with pytest.raises(ValidationError, match="BAD_INPUT|PHYSICAL_LIMIT"):
            _go("flux_potencia_superficie_finita_apertura", normal_superficie=normal)


@pytest.mark.parametrize("factor", [1.0, 1.3, 4.0])
def test_el_campo_magnetico_lleva_toda_la_potencia(factor):
    potencia = 60 * math.pi * factor
    v, sello = _go("ona_plana_condicions_contorn_fase_i_polaritzacio", potencia_media=potencia)
    h2 = sum(v[f"H{e}_{p}"] ** 2 for e in "xyz" for p in ("re", "im"))
    assert sello == "verificado" and h2 * (ETA / 3) / 2 == pytest.approx(potencia, rel=1e-6)
    with pytest.raises(Exception, match="BAD_INPUT"):
        _go("ona_plana_condicions_contorn_fase_i_polaritzacio", potencia_media=1.0)


def _gira(k, e):
    """+1 si, mirando hacia donde va la onda, E(t) = Re(E·e^{jωt}) gira a favor de las agujas."""
    a, b = ([(c * cmath.exp(1j * t)).real for c in e] for t in (0.0, 0.3))
    s = sum(x * y for x, y in zip(_cruz(a, b), k, strict=True))                    # > 0: de a a b con la mano derecha en k
    return 0 if abs(s) < 1e-9 else 1 if s > 0 else -1


@pytest.mark.parametrize("k, e", [
    ((0, 0, 1), (1, 1j, 0)), ((0, 0, 1), (1, -1j, 0)), ((0, 0, -1), (1, 1j, 0)), ((1, 0, 0), (0, 1, 1j)), ((1, 0, 0), (0, 1, -1j)),
    ((0, 1, 0), (1j, 0, 2)), ((0, 0, 1), (1, -3j, 0)), ((0, 0, 1), (1, 1, 0)), ((0, 1, 0), (1, 0, -2)),
])
def test_el_giro_se_llama_igual_en_las_dos_operaciones(k, e):
    campo = {f"E{n}": {"re": complex(c).real, "im": complex(c).imag} for n, c in zip("xyz", e, strict=True)}
    k = [float(x) for x in k]
    v, _s = _go("calculadora_ona_plana_general", k_vec=k, campo_E=campo)
    w, _s = _go("calculadora_polaritzacio_i_cascada_retardadors", k_vec=k, campo_E=campo, elementos_opticos=[])
    giro = _gira(k, e)
    circular = giro and len({abs(c) for c in e if c}) == 1
    assert v["tipo_polarizacion"] == ("lineal" if not giro else ("circular" if circular else "eliptica") + ("_dextrogira" if giro > 0 else "_levogira"))
    assert w["sentido_giro"] == ("lineal" if not giro else ("circular" if circular else "eliptica") + ("_a_derechas" if giro > 0 else "_a_izquierdas"))


def test_la_inclinacion_de_una_polarizacion_lineal_tiene_signo():
    for ey, angulo in ((1.0, 45.0), (-1.0, -45.0), (-math.sqrt(3), -60.0)):
        v, _s = _go("calculadora_polaritzacio_i_cascada_retardadors", elementos_opticos=[], base_polarizacion={"e1": [1.0, 0.0, 0.0], "e2": [0.0, 1.0, 0.0]},
                    campo_E={"Ex": 1.0, "Ey": ey, "Ez": 0.0})
        assert v["inclinacion_eje_mayor_psi_deg"] == pytest.approx(angulo)


def test_masa_variable_con_tramos_de_distinta_pendiente():
    # v = u·ln(m₀/m_f) venga como venga el caudal
    v, sello = _go("masa_variable_general", masas_kg=[100.0, 95.0, 60.0])
    assert sello == "verificado" and v["velocidad_final_m_s"] == pytest.approx(200 * math.log(100 / 60), rel=1e-6)


def test_los_dos_niveles_sonoros_con_aire_caliente():
    v, sello = _go("calculadora_acustica_i_decibels", temperatura_K=600.0)
    # el nivel de presión se queda por debajo del de intensidad: 10·log₁₀(Z·I₀/p₀²)
    presion = 20 * math.log10(v["presion_acustica_rms_Pa"] / 2e-5)
    assert sello == "verificado" and presion - v["nivel_intensidad_dB"] == pytest.approx(10 * math.log10(v["impedancia_acustica_Pa_s_m"] / 400))


def test_el_selector_con_velocidades_altas():
    assert all(_go("selector_velocitats_wien", E=e)[1] == "verificado" for e in (1.7e5, 2.31e5, 3.77e6, 9.1e6))


def test_el_campo_del_poligono_baja_al_alejarse():
    op = "espira_poligonal_regular_biot_savart"
    centro, sello = _go(op)
    assert sello == "verificado" and centro["campo_B_eje_z_T"] == pytest.approx(centro["campo_B_centro_T"], rel=1e-12)
    v, sello = _go(op, n=400, distancia_eje_z_m=0.07)                               # casi una circunferencia: μ₀IR²/2(R²+z²)^{3/2}
    assert sello == "verificado" and v["campo_B_eje_z_T"] == pytest.approx(4e-7 * math.pi * 5 * 0.01 / 2 / (0.01 + 0.0049) ** 1.5, rel=1e-4)
    v, _s = _go(op, n=4, distancia_eje_z_m=5.0)                                      # lejos, un dipolo μ₀·I·A/(2π·z³), con A = 2R²
    assert v["campo_B_eje_z_T"] == pytest.approx(4e-7 * math.pi * 5 * 0.02 / (2 * math.pi * 125), rel=2e-3)
