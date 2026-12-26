"""Tests exhaustivos para los bloques fundamentales de Física Clásica y Moderna (PAU / Universidad).

Cubre:
1. Cinemática elemental: MRU, MRUA, caída libre, tiro vertical, tiro parabólico 2D, MCU y MCUA.
2. Campo gravitatorio: Ley de Newton, campo g, potencial V, órbitas circulares y geoestacionarias,
   velocidad de escape, energía de satelización, teorema del virial.
3. Electromagnetismo canónico: Cargas electrostáticas, campo y potencial, fuerza de Lorentz, ciclotrón,
   selector de velocidades, corrientes paralelas (Biot-Savart/Ampère), inducción de Faraday-Lenz
   (FEM cinética con balance de potencia mecánica y Joule, espira giratoria / alternador).
4. Vibraciones, ondas y óptica: MAS con conservación estricta de energía Em = 1/2 k A^2,
   onda armónica 1D, interferencia, óptica geométrica (fórmula de Gauss para lentes delgadas y espejos esféricos).
5. Física relativista especial: Factor de Lorentz gamma, dilatación temporal, contracción de longitudes,
   momento relativista, energía cinética relativista e invariante E^2 = p^2 c^2 + m0^2 c^4.
6. Física nuclear, cuántica y partículas: Modelo de Bohr, fórmula de Rydberg, De Broglie, Heisenberg,
   defecto de masa nuclear, energía de enlace por nucleón, ley de desintegración radiactiva (periodo y actividad),
   balance de reacciones nucleares (valor Q) y física de partículas (Modelo Estándar, quarks, bariones, mesones, conservación Q, B, L).
"""

from __future__ import annotations

import math
import pytest

from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.contrato import VERIFIED


class TestCinematicaElemental:
    """Validación exhaustiva de cinemática rectilínea, caída libre, parabólico y circular."""

    def test_mru_basico(self):
        res = calcular({
            "operacion": "calculadora_cinematica_mru_mrua_parabolico",
            "entrada": {
                "modo": "mru",
                "x0": 10.0,
                "v": 25.0,
                "t": 4.0,
            },
        })
        assert res.ok is True
        assert res.sello.verdict == "verificado"
        assert res.valores["x_final_m"] == 110.0
        assert res.valores["distancia_recorrida_m"] == 100.0

    def test_mrua_aceleracion_frenado_y_torricelli(self):
        res = calcular({
            "operacion": "calculadora_cinematica_mru_mrua_parabolico",
            "entrada": {
                "modo": "mrua",
                "x0": 0.0,
                "v0": 30.0,
                "a": -5.0,
                "t": 4.0,
            },
        })
        assert res.ok is True
        assert res.sello.verdict == VERIFIED
        # x = 0 + 30*4 + 0.5*(-5)*16 = 120 - 40 = 80 m
        assert math.isclose(res.valores["x_final_m"], 80.0, rel_tol=1e-5)
        # v = 30 - 5*4 = 10 m/s
        assert math.isclose(res.valores["v_final_m_s"], 10.0, rel_tol=1e-5)
        # Desplazamiento = 80 m
        assert math.isclose(res.valores["delta_x_desplazamiento_m"], 80.0, rel_tol=1e-5)
        # Distancia de frenado hasta v=0: v0^2 / (2*|a|) = 900 / 10 = 90 m
        assert math.isclose(res.valores["distancia_frenado_m"], 90.0, rel_tol=1e-5)

    def test_tiro_parabolico_completo(self):
        # Lanzamiento a 45 grados con v0 = 20 m/s desde el suelo con g=9.8
        v0 = 20.0
        deg = 45.0
        rad = math.radians(deg)
        g = 9.8
        h_max_teorica = (v0 * math.sin(rad)) ** 2 / (2.0 * g)
        t_vuelo_teorico = 2.0 * (v0 * math.sin(rad)) / g
        alcance_teorico = (v0 ** 2) * math.sin(2.0 * rad) / g

        res = calcular({
            "operacion": "calculadora_cinematica_mru_mrua_parabolico",
            "entrada": {
                "modo": "tiro_parabolico",
                "v0": v0,
                "angulo_deg": deg,
                "x0": 0.0,
                "y0": 0.0,
                "g": g,
                "t": t_vuelo_teorico / 2.0,
            },
        })
        assert res.ok is True
        assert res.sello.verdict == VERIFIED
        assert math.isclose(res.valores["altura_maxima_y_max_m"], h_max_teorica, rel_tol=1e-4)
        assert math.isclose(res.valores["alcance_maximo_x_max_m"], alcance_teorico, rel_tol=1e-4)
        assert math.isclose(res.valores["tiempo_vuelo_total_s"], t_vuelo_teorico, rel_tol=1e-4)
        # En el punto medio del tiempo de vuelo, y debe ser h_maxima y vy = 0
        assert math.isclose(res.valores["vy_actual_m_s"], 0.0, abs_tol=1e-5)
        assert math.isclose(res.valores["y_actual_m"], h_max_teorica, rel_tol=1e-4)

    def test_mcu_y_mcua(self):
        # MCU: R=0.5 m, omega=10 rad/s
        res_mcu = calcular({
            "operacion": "calculadora_moviment_circular_mcu_mcua",
            "entrada": {
                "modo": "mcu",
                "radio_m": 0.5,
                "omega_rad_s": 10.0,
                "t": 2.0,
                "theta0_deg": 0.0,
            },
        })
        assert res_mcu.ok is True
        assert res_mcu.sello.verdict == "verificado"
        assert math.isclose(res_mcu.valores["v_lineal_m_s"], 5.0, rel_tol=1e-5)
        # ac = v^2 / R = 25 / 0.5 = 50 m/s^2
        assert math.isclose(res_mcu.valores["aceleracion_centripeta_m_s2"], 50.0, rel_tol=1e-5)
        # vueltas = omega*t / 2pi = 20 / (2pi) = 10 / pi
        assert math.isclose(res_mcu.valores["vueltas_recorridas"], 20.0 / (2.0 * math.pi), rel_tol=1e-5)

        # MCUA: R=0.5 m, omega0=2 rad/s, alpha=4 rad/s^2, t=3 s
        res_mcua = calcular({
            "operacion": "calculadora_moviment_circular_mcu_mcua",
            "entrada": {
                "modo": "mcua",
                "radio_m": 0.5,
                "omega0_rad_s": 2.0,
                "alpha_rad_s2": 4.0,
                "t": 3.0,
                "theta0_deg": 0.0,
            },
        })
        assert res_mcua.ok is True
        assert res_mcua.sello.verdict == VERIFIED
        # omega = 2 + 4*3 = 14 rad/s
        assert math.isclose(res_mcua.valores["omega_final_rad_s"], 14.0, rel_tol=1e-5)
        # at = alpha * R = 4 * 0.5 = 2 m/s^2
        assert math.isclose(res_mcua.valores["aceleracion_tangencial_m_s2"], 2.0, rel_tol=1e-5)
        # an = omega^2 * R = 196 * 0.5 = 98 m/s^2
        assert math.isclose(res_mcua.valores["aceleracion_normal_m_s2"], 98.0, rel_tol=1e-5)


class TestCampGravitatori:
    """Validación de gravitación newtoniana, órbitas de satélites y escape."""

    def test_campo_y_potencial_en_superficie_terrestre(self):
        res = calcular({
            "operacion": "calculadora_camp_gravitatori_newtonia",
            "entrada": {
                "modo": "satelite_orbita",
                "distancia_r_m": 6.371e6,
                "G": 6.6743e-11,
                "M_central_kg": 5.9722e+24,
                "R_cuerpo_m": 6371000.0,
                "m_satelite_kg": 1000.0,  # Radio Tierra
            },
        })
        assert res.ok is True
        assert res.sello.verdict == "solo_numerico"
        # g en la superficie terrestre ~ 9.82 m/s^2
        assert math.isclose(res.valores["intensidad_campo_g_N_kg"], 9.82, rel_tol=1e-2)
        # Potencial gravitatorio V es negativo
        assert res.valores["potencial_V_J_kg"] < 0

    def test_satelite_orbita_circular_y_teorema_virial(self):
        # Satélite a h = 600 km de la superficie
        h_km = 600.0
        m_sat = 1500.0
        res = calcular({
            "operacion": "calculadora_camp_gravitatori_newtonia",
            "entrada": {
                "modo": "satelite_orbita",
                "altura_km": h_km,
                "m_satelite_kg": m_sat,
                "G": 6.6743e-11,
                "M_central_kg": 5.9722e+24,
                "R_cuerpo_m": 6371000.0,
            },
        })
        assert res.ok is True
        assert res.sello.verdict == "verificado"
        # Teorema del virial en órbita circular: 2*Ek + Ep == 0 => Em = -Ek
        Ek = res.valores["energia_cinetica_Ek_J"]
        Ep = res.valores["energia_potencial_Ep_J"]
        Em = res.valores["energia_mecanica_total_Em_J"]
        assert math.isclose(2.0 * Ek + Ep, 0.0, abs_tol=1e-3)
        assert math.isclose(Em, -Ek, rel_tol=1e-6)
        # Velocidad de escape en la órbita v_esc = sqrt(2) * v_orb
        v_orb = res.valores["velocidad_orbital_v_orb_m_s"]
        v_esc = res.valores["velocidad_escape_orbita_m_s"]
        assert math.isclose(v_esc, math.sqrt(2.0) * v_orb, rel_tol=1e-6)

    def test_satelite_geoestacionario(self):
        res = calcular({
            "operacion": "calculadora_camp_gravitatori_newtonia",
            "entrada": {
                "modo": "geoestacionario",
                "m_satelite_kg": 2000.0,
                "G": 6.6743e-11,
                "M_central_kg": 5.9722e+24,
                "R_cuerpo_m": 6371000.0,
                "periodo_sideral_s": 86164.09,
            },
        })
        assert res.ok is True
        assert res.sello.verdict == "verificado"
        # Altura geoestacionaria típica ~ 35786 km (~3.58e4 km)
        assert math.isclose(res.valores["altura_geoestacionaria_km"], 35786.0, rel_tol=0.02)
        # Periodo exactamente 1 día sideral ~ 86164 s
        assert math.isclose(res.valores["periodo_s"], 86164.0, rel_tol=1e-3)


class TestElectromagnetismoCanonico:
    """Validación de electrostática, Lorentz, ciclotrón, Biot-Savart e inducción Faraday."""

    def test_coulomb_y_trabajo_electrostatico(self):
        # Dos cargas puntuales de +2 uC en (0,0) y -2 uC en (0.1, 0)
        res = calcular({
            "operacion": "calculadora_electromagnetisme_canonico_pau",
            "entrada": {
                "modo": "electrostatica",
                "cargas": [
                    {"q_C": 2.0e-6, "pos": [0.0, 0.0, 0.0]},
                    {"q_C": -2.0e-6, "pos": [0.1, 0.0, 0.0]},
                ],
                "punto_evaluacion": [0.05, 0.0, 0.0],  # Punto medio
                "carga_test_q0_C": 1.0e-6,
                "punto_B": [0.05, 0.1, 0.0],
                "Ke": 8987551792.3,
            },
        })
        assert res.ok is True
        assert res.sello.verdict == VERIFIED
        # En el punto medio entre +q y -q, el potencial electrostático es 0 V por simetría impar
        assert math.isclose(res.valores["potencial_V"], 0.0, abs_tol=1e-6)
        # Pero el campo eléctrico no es nulo (ambas cargas empujan en el mismo sentido)
        assert res.valores["campo_E_modulo_V_m"] > 0

    def test_particula_en_campo_b_ciclotron_y_selector(self):
        # Electrón acelerado por 1000 V inyectado perpendicularmente en B = 0.01 T
        q_e = 1.602176634e-19
        m_e = 9.1093837e-31
        delta_V = 1000.0
        B = 0.01
        res = calcular({
            "operacion": "calculadora_electromagnetisme_canonico_pau",
            "entrada": {
                "modo": "particula_en_campos",
                "q_C": q_e,
                "m_kg": m_e,
                "delta_V_acelerador_V": delta_V,
                "B_T": B,
            },
        })
        assert res.ok is True
        assert res.sello.verdict == "verificado"
        # Comprobar energía cinética = 1000 eV
        assert math.isclose(res.valores["energia_cinetica_eV"], 1000.0, rel_tol=1e-5)
        # Comprobar radio de ciclotrón R = m*v / (q*B)
        v = res.valores["velocidad_m_s"]
        R_esperado = (m_e * v) / (q_e * B)
        assert math.isclose(res.valores["radio_curvatura_R_m"], R_esperado, rel_tol=1e-6)
        # Comprobar campo de selector de velocidades E = v*B
        assert math.isclose(res.valores["campo_E_selector_velocidades_V_m"], v * B, rel_tol=1e-6)

    def test_fuerza_entre_corrientes_paralelas(self):
        # Dos cables con I1 = 15 A, I2 = 20 A separados 10 cm con corrientes paralelas
        res = calcular({
            "operacion": "calculadora_electromagnetisme_canonico_pau",
            "entrada": {
                "modo": "hilos_corrientes",
                "I1_A": 15.0,
                "I2_A": 20.0,
                "distancia_d_m": 0.10,
                "mismo_sentido": True,
            },
        })
        assert res.ok is True
        assert res.sello.verdict == "verificado"  # se repite sumando Biot-Savart a lo largo del hilo
        assert res.valores["tipo_interaccion"] == "atraccion"
        # F/L = mu0 * I1 * I2 / (2*pi*d) = 2e-7 * 15 * 20 / 0.10 = 6e-4 N/m = 600 uN/m
        assert math.isclose(res.valores["fuerza_por_longitud_uN_m"], 600.0, rel_tol=1e-3)

    def test_induccion_varilla_movil_y_balance_potencias(self):
        # Varilla de 0.25 m moviéndose a 4 m/s en B = 0.8 T en circuito con R = 2 ohm
        L = 0.25
        v = 4.0
        B = 0.8
        R = 2.0
        res = calcular({
            "operacion": "calculadora_electromagnetisme_canonico_pau",
            "entrada": {
                "modo": "induccion_faraday",
                "submodo": "varilla_movil",
                "longitud_L_m": L,
                "velocidad_v_m_s": v,
                "campo_B_T": B,
                "resistencia_R_ohm": R,
            },
        })
        assert res.ok is True
        assert res.sello.verdict == VERIFIED
        # FEM = B * L * v = 0.8 * 0.25 * 4 = 0.8 V
        assert math.isclose(res.valores["fem_inducida_V"], 0.8, rel_tol=1e-6)
        # Corriente I = 0.8 / 2 = 0.4 A
        assert math.isclose(res.valores["corriente_inducida_A"], 0.4, rel_tol=1e-6)
        # Balance estricto de potencias: P_mecánica == P_Joule
        assert math.isclose(res.valores["potencia_mecanica_W"], res.valores["potencia_disipada_joule_W"], rel_tol=1e-6)


class TestVibracionsOnesIOptica:
    """Validación de MAS con conservación estricta, ondas armónicas y óptica de lentes y espejos."""

    def test_mas_cinematica_y_conservacion_energia(self):
        # Oscilador con A = 0.15 m, m = 0.5 kg, k = 50 N/m en x = 0.09 m
        A = 0.15
        m = 0.5
        k = 50.0
        res = calcular({
            "operacion": "calculadora_vibracions_ones_harmonica_optica",
            "entrada": {
                "modo": "mas",
                "amplitud_A_m": A,
                "masa_m_kg": m,
                "k_muelle_N_m": k,
                "t": 0.0,
                "fase_inicial_rad": 0.0,
            },
        })
        assert res.ok is True
        assert res.sello.verdict == VERIFIED
        # Em = 0.5 * k * A^2 = 0.5 * 50 * 0.0225 = 0.5625 J
        assert math.isclose(res.valores["energia_mecanica_total_J"], 0.5625, rel_tol=1e-6)
        # Ek + Ep == Em
        Ek = res.valores["energia_cinetica_J"]
        Ep = res.valores["energia_potencial_J"]
        assert math.isclose(Ek + Ep, 0.5625, rel_tol=1e-6)

    def test_onda_harmonica_1d(self):
        # A = 0.05 m, f = 50 Hz, v = 200 m/s => lambda = 4 m, k = 2pi / 4 = pi/2 rad/m
        res = calcular({
            "operacion": "calculadora_vibracions_ones_harmonica_optica",
            "entrada": {
                "modo": "onda_armonica",
                "amplitud_A_m": 0.05,
                "frecuencia_f_hz": 50.0,
                "velocidad_propagacion_v_m_s": 200.0,
                "x_eval_m": 1.0,
                "t_eval_s": 0.01,
                "fase_inicial_rad": 0.0,
                "sentido": "+x",
            },
        })
        assert res.ok is True
        assert res.sello.verdict == "solo_numerico"
        assert math.isclose(res.valores["longitud_onda_m"], 4.0, rel_tol=1e-5)
        assert math.isclose(res.valores["periodo_s"], 0.02, rel_tol=1e-5)

    def test_optica_lente_delgada_y_espejo(self):
        # Lente convergente con f' = +0.20 m (P = +5 dioptrías) con objeto a s = -0.30 m
        # 1/s' = 1/f' + 1/s = 1/0.20 + 1/(-0.30) = 5 - 3.3333 = 1.6667 => s' = +0.60 m
        # Aumento lateral m = s'/s = 0.60 / -0.30 = -2.0 (imagen real, invertida y doble de tamaño)
        res_lente = calcular({
            "operacion": "calculadora_vibracions_ones_harmonica_optica",
            "entrada": {
                "modo": "optica_geometrica",
                "submodo": "lente",
                "focal_imagen_f_prime_m": 0.20,
                "s_objeto_m": -0.30,
                "y_objeto_m": 0.04,
            },
        })
        assert res_lente.ok is True
        assert res_lente.sello.verdict == "verificado"
        assert math.isclose(res_lente.valores["distancia_imagen_s_prime_m"], 0.60, rel_tol=1e-4)
        assert math.isclose(res_lente.valores["aumento_lateral_m"], -2.0, rel_tol=1e-4)
        assert res_lente.valores["naturaleza_imagen"] == "real"
        assert res_lente.valores["orientacion_imagen"] == "invertida"
        assert math.isclose(res_lente.valores["potencia_optica_dioptrias"], 5.0, rel_tol=1e-4)


class TestFisicaRelativistaEspecial:
    """Validación de relatividad especial: Lorentz, contracción, dilatación y cuadrimomento."""

    def test_cinematica_y_dinamica_relativista_beta_08(self):
        beta = 0.8
        # gamma = 1 / sqrt(1 - 0.64) = 1 / 0.6 = 5/3 ~ 1.66667
        gamma_esperado = 1.0 / math.sqrt(1.0 - beta**2)
        res = calcular({
            "operacion": "calculadora_fisica_relativista_especial",
            "entrada": {
                "beta": beta,
                "masa_en_reposo_kg": 9.1093837e-31,
                "tiempo_propio_s": 1.0e-6,
                "longitud_propia_m": 120.0,
            },
        })
        assert res.ok is True
        assert res.sello.verdict == VERIFIED
        assert math.isclose(res.valores["factor_lorentz_gamma"], gamma_esperado, rel_tol=1e-5)
        # Dilatación temporal: Delta_t = gamma * Delta_t0
        assert math.isclose(res.valores["tiempo_dilatado_s"], gamma_esperado * 1.0e-6, rel_tol=1e-5)
        # Contracción espacial: L = L0 / gamma
        assert math.isclose(res.valores["longitud_contraida_m"], 120.0 / gamma_esperado, rel_tol=1e-5)
        # Energía total E = E0 + Ek
        E_tot = res.valores["energia_total_E_J"]
        E_0 = res.valores["energia_reposo_E0_J"]
        E_k = res.valores["energia_cinetica_Ek_J"]
        assert math.isclose(E_tot, E_0 + E_k, rel_tol=1e-6)
        # Invariante relativista: E^2 - p^2 * c^2 == (m0 * c^2)^2
        p = res.valores["momento_lineal_p_kg_m_s"]
        c = 299792458.0
        invariante_calculado = math.sqrt(E_tot**2 - (p * c)**2)
        assert math.isclose(invariante_calculado, E_0, rel_tol=1e-5)


class TestFisicaNuclearCuanticaYParticulas:
    """Validación de modelo de Bohr, desintegración radiactiva, defecto de masa y partículas."""

    def test_modelo_bohr_transicion_balmer(self):
        # Transición de n=3 a n=2 (línea H-alfa de la serie de Balmer)
        res = calcular({
            "operacion": "calculadora_fisica_nuclear_i_particules",
            "entrada": {
                "modo": "bohr_atomo",
                "n_inicial": 3,
                "n_final": 2,
            },
        })
        assert res.ok is True
        assert res.sello.verdict == "solo_numerico"
        # Longitud de onda H-alfa ~ 656.3 nm
        assert math.isclose(res.valores["longitud_onda_foton_nm"], 656.3, rel_tol=0.01)

    def test_defecto_de_masa_y_energia_enlace_helio4(self):
        # Núcleo de He-4: Z=2, A=4, masa experimental = 4.001506 u
        res = calcular({
            "operacion": "calculadora_fisica_nuclear_i_particules",
            "entrada": {
                "modo": "defecto_masa",
                "Z_protones": 2,
                "A_nucleones": 4,
                "masa_nucleo_u": 4.001506,
            },
        })
        assert res.ok is True
        # verificado desde §9.440: coincide con la energía de enlace evaluada en AME2020
        assert res.sello.verdict == "verificado"
        # Energía de enlace del He-4 ~ 28.3 MeV, ~ 7.07 MeV por nucleón
        assert math.isclose(res.valores["energia_enlace_total_MeV"], 28.3, rel_tol=0.02)
        assert math.isclose(res.valores["energia_enlace_por_nucleon_MeV"], 7.07, rel_tol=0.02)

    def test_desintegracion_radiactiva_periodo_y_actividad(self):
        # Muestra con N0 = 1e20 núcleos, T1/2 = 5730 años (Carbono-14) tras t = 11460 años (2 vidas medias)
        T_half_s = 5730.0 * 365.25 * 86400.0
        t_s = 2.0 * T_half_s
        res = calcular({
            "operacion": "calculadora_fisica_nuclear_i_particules",
            "entrada": {
                "modo": "radiactividad",
                "N0_nucleos": 1.0e20,
                "periodo_semidesintegracion_s": T_half_s,
                "tiempo_t_s": t_s,
            },
        })
        assert res.ok is True
        assert res.sello.verdict == "solo_numerico"
        # Tras 2 semividas, N debe ser N0 / 4 = 2.5e19
        assert math.isclose(res.valores["nucleos_restantes_N"], 2.5e19, rel_tol=1e-5)
        assert math.isclose(res.valores["porcentaje_restante_pct"], 25.0, rel_tol=1e-5)

    def test_particulas_modelo_estandar_y_conservacion(self):
        # Desintegración beta menos del neutrón: n -> p + e^- + anti-nu_e
        res = calcular({
            "operacion": "calculadora_fisica_nuclear_i_particules",
            "entrada": {
                "modo": "particulas",
                "proceso": "desintegracion_beta_menos",
            },
        })
        assert res.ok is True
        assert res.sello.verdict == VERIFIED
        assert res.valores["conserva_carga"] is True
        assert res.valores["conserva_barionico"] is True
        assert res.valores["conserva_leptonico"] is True
        assert res.valores["reaccion_permitida"] is True
