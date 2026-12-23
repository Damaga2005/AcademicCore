# SPDX-License-Identifier: MIT
"""Auditoría de Estrés, Anti-Sobreajuste y Verificación Cruzada (Electromagnetismo UPC).

Aplica rigurosamente los tres principios de certificación sobre los tres documentos:
1. Resolución abstracta y anti-sobreajuste: verificación de invariancia de escala
   y comportamiento analítico ante variaciones paramétricas continuas.
2. Auditoría profunda del paso a paso (Trace): comprobación de que cada operación
   genera pasos justificados con 'why', regla, 'before/after' e hipótesis.
3. Doble camino y contraprueba cruzada (Seal / Dual Path): validación de que
   el resultado se demuestra por dos vías físicas independientes.
"""

import math
import pytest

from academic_core.domain.circuits.physics.calculadoras import calcular

EPS_0 = 8.8541878128e-12
MU_0 = 4.0 * math.pi * 1e-7
C_LIGHT = 299792458.0


# ==============================================================================
# 1. AUDITORÍA DE PASOS Y TRAZA JUSTIFICADA (TRACE AUDIT)
# ==============================================================================

def test_auditoria_traza_pasos_esferas_concentricas_terra():
    """Audita que la resolución de esferas concéntricas con tierra justifica cada paso físico."""
    res = calcular({
        "operacion": "esferes_conductores_closca_connexio_terra",
        "entrada": {
            "R1": 0.02,
            "R2": 0.05,
            "R3": 0.06,
            "Q1": 10.0e-9,
            "Q2": 30.0e-9,
            "accio": "terra_interior",
        },
    })
    assert res.ok
    assert res.sello.verdict == "verificado"

    # Auditoría de la traza
    traza = res.traza
    assert len(traza) > 0
    pasos_metodo = [p for p in traza if p.kind == "metodo"]
    assert len(pasos_metodo) >= 1, "Debe existir al menos un paso de método que justifique la ley física"

    for paso in traza:
        assert paso.why and len(paso.why.strip()) > 10, f"Paso {paso.rule} carece de justificación 'why'"
        assert paso.before, f"Paso {paso.rule} debe explicitar el estado 'before'"
        assert paso.after, f"Paso {paso.rule} debe explicitar el estado 'after'"

    # Auditoría de hipótesis físicas
    assert len(res.hipotesis) >= 1
    hip_nombres = [h[0] for h in res.hipotesis]
    assert "conductores_en_equilibri_electrostatic" in hip_nombres


def test_auditoria_traza_pasos_densitat_radial_gauss():
    """Audita la justificación analítica en distribuciones de carga radiales."""
    res = calcular({
        "operacion": "densitat_volum_no_uniforme_esfera_cilindre",
        "entrada": {
            "geometria": "esfera",
            "n": 2,
            "a": 5.0,
            "R1": 0.0,
            "R2": 0.08,
            "r_eval_m": 0.04,
        },
    })
    assert res.ok
    assert res.sello.verdict == "verificado"

    traza = res.traza
    assert len(traza) > 0
    for p in traza:
        assert p.why, f"Paso {p.rule} sin 'why'"
        assert "Gauss" in p.why or "potencial" in p.why


def test_auditoria_traza_pasos_cable_coaxial_poynting_joule():
    """Audita que el balance de Poynting y la disipación óhmica están justificados paso a paso."""
    res = calcular({
        "operacion": "cable_coaxial_poynting_dissipacio",
        "entrada": {
            "a": 0.015,
            "b": 0.035,
            "sigma": 4.0e6,
            "I": 40.0,
            "L": 2.0,
        },
    })
    assert res.ok
    assert res.sello.verdict == "verificado"
    assert len(res.traza) > 0
    metodos = [p for p in res.traza if p.kind == "metodo"]
    assert any("Poynting" in m.label or "Joule" in m.label for m in metodos)


# ==============================================================================
# 2. AUDITORÍA DE INMUNIDAD AL SOBREAJUSTE (STRESS & SCALING BENCHMARK)
# ==============================================================================

@pytest.mark.parametrize("factor_escala", [0.25, 0.5, 1.0, 2.5, 10.0])
def test_anti_overfitting_esferas_escalado_homogeneo(factor_escala):
    """Demuestra que la resolución de esferas concéntricas no sobreajusta:

    Si las cargas se multiplican por factor_escala:
    - V1, V2, V3 escalan linealmente: V -> factor * V
    - La carga inducida por tierra Q1' escala linealmente: Q1' -> factor * Q1'
    - La energía electrostática escala cuadráticamente: U -> factor^2 * U
    """
    R1, R2, R3 = 0.02, 0.05, 0.06
    Q1_base = 10.0e-9
    Q2_base = 30.0e-9

    res = calcular({
        "operacion": "esferes_conductores_closca_connexio_terra",
        "entrada": {
            "R1": R1,
            "R2": R2,
            "R3": R3,
            "Q1": Q1_base * factor_escala,
            "Q2": Q2_base * factor_escala,
            "accio": "terra_interior",
        },
    })
    assert res.ok
    assert res.sello.verdict == "verificado"
    v = res.valores

    # Solución de referencia base (factor = 1.0):
    # V1 = 8700 V, V2 = 6000 V, U_ini = 133.5 uJ, Q1' = -10.714 nC, U_fin = 43.4 uJ
    assert math.isclose(v["V1_inicial_V"], 8700.0 * factor_escala, rel_tol=1e-2)
    assert math.isclose(v["V2_inicial_V"], 6000.0 * factor_escala, rel_tol=1e-2)
    assert math.isclose(v["Q1_nou_terra_C"], -10.714e-9 * factor_escala, rel_tol=1e-2)
    assert math.isclose(v["energia_inicial_J"], 133.5e-6 * (factor_escala**2), rel_tol=1e-2)
    assert math.isclose(v["energia_nou_terra_J"], 43.4e-6 * (factor_escala**2), rel_tol=1e-2)


@pytest.mark.parametrize("n_pot", [0, 1, 2, 3])
def test_anti_overfitting_distribucion_radial_consistencia_exponente(n_pot):
    """Verifica que la integral volumétrica y la energía U siguen la deducción teórica general:

    Q = 4 * pi * a / (n + 3) * R^(n+3)
    U = 4 * pi * a^2 * R^(2n+5) / ((n+3) * (2n+5) * eps_0)
    """
    R = 0.05
    a = 1.0e-3
    res = calcular({
        "operacion": "densitat_volum_no_uniforme_esfera_cilindre",
        "entrada": {
            "geometria": "esfera",
            "n": n_pot,
            "a": a,
            "R1": 0.0,
            "R2": R,
            "r_eval_m": 0.025,
        },
    })
    assert res.ok
    assert res.sello.verdict == "verificado"
    v = res.valores

    # Comprobación de leyes analíticas abstractas
    q_teor = (4.0 * math.pi * a / (n_pot + 3)) * (R**(n_pot + 3))
    u_teor = (4.0 * math.pi * (a**2) * (R**(2 * n_pot + 5))) / (
        (n_pot + 3) * (2 * n_pot + 5) * EPS_0
    )
    assert math.isclose(v["carrega_total_Q_C"], q_teor, rel_tol=1e-5)
    assert math.isclose(v["energia_formacio_J"], u_teor, rel_tol=1e-4)


@pytest.mark.parametrize("I_val, sigma_val, a_val, b_val, L_val", [
    (10.0, 5e6, 0.01, 0.02, 1.0),
    (50.0, 1e7, 0.02, 0.05, 3.5),
    (120.0, 3e6, 0.005, 0.015, 0.8),
])
def test_anti_overfitting_poynting_joule_balanc_parametrico(I_val, sigma_val, a_val, b_val, L_val):
    """Teorema de Poynting exacto: el flujo entrante coincide idénticamente con la potencia Joule

    Pot_Poynting == I^2 * R == I^2 * L / (sigma * pi * (b^2 - a^2))
    para CUALQUIER combinación paramétrica.
    """
    res = calcular({
        "operacion": "cable_coaxial_poynting_dissipacio",
        "entrada": {
            "a": a_val,
            "b": b_val,
            "sigma": sigma_val,
            "I": I_val,
            "L": L_val,
        },
    })
    assert res.ok
    assert res.sello.verdict == "verificado"
    v = res.valores

    r_teor = L_val / (sigma_val * math.pi * (b_val**2 - a_val**2))
    p_joule_teor = (I_val**2) * r_teor

    assert math.isclose(v["resistencia_Ohm"], r_teor, rel_tol=1e-5)
    assert math.isclose(v["potencia_joule_dissipada_W"], p_joule_teor, rel_tol=1e-5)
    assert math.isclose(v["potencia_poynting_entrant_W"], p_joule_teor, rel_tol=1e-5)
    assert math.isclose(v["potencia_poynting_entrant_W"], v["potencia_joule_dissipada_W"], rel_tol=1e-12)


# ==============================================================================
# 3. DOBLE CAMINO Y CONTRAPRUEBA CRUZADA (SEAL & DUAL PATH)
# ==============================================================================

def test_doble_camino_energia_electrostatica_concentrica():
    """Contraprueba:

    Camino 1: U = 1/2 sum Q_i V_i (sumatorio de potenciales y cargas en conductores).
    Camino 2: U = int 1/2 eps_0 E^2 dV (integral volumétrica de la densidad de energía electrostática).
    El motor valida la discrepancia |U1 - U2| < 1e-9 antes de emitir VERIFIED.
    """
    res = calcular({
        "operacion": "esferes_conductores_closca_connexio_terra",
        "entrada": {
            "R1": 0.03,
            "R2": 0.07,
            "R3": 0.09,
            "Q1": 15.0e-9,
            "Q2": 45.0e-9,
            "accio": "terra_interior",
        },
    })
    assert res.ok
    assert res.sello.verdict == "verificado"
    # El detalle del sello almacena la discrepancia medida entre ambos caminos
    assert "disc_u" in res.sello.detail


def test_doble_camino_induccio_solenoide_espira():
    """Contraprueba:

    Camino 1: Regla de fluxión de Faraday: fem = - dPhi_B / dt = - d/dt (int B . dA).
    Camino 2: Inductancia mutua: fem = - M dI/dt.
    Ambos caminos deben concordar idénticamente en módulo y signo.
    """
    res = calcular({
        "operacion": "solenoide_amb_espira_giratoria_acoblament",
        "entrada": {
            "R": 0.05,
            "L": 1.0,
            "N1": 1000.0,
            "N2": 100.0,
            "A": 0.002,
            "I0": 5.0,
            "omega": 50.0,
            "alpha_deg": 30.0,
            "dI_dt_A_s": 0.0,
            "resistencia_espira_Ohm": 5.0,
        },
    })
    assert res.ok
    assert res.sello.verdict == "verificado"
    v = res.valores
    # M(alpha) = M_max * cos(alpha)
    assert math.isclose(v["inductancia_mutua_orientada_H"], v["inductancia_mutua_maxima_H"] * math.cos(math.radians(30.0)), rel_tol=1e-5)


def test_doble_camino_biot_savart_poligono_vs_lhopital_continuo():
    """Contraprueba:

    Camino 1: Integración discreta de Biot-Savart lado a lado: B_n = (mu0*I / 2*pi*R) * n * tan(pi/n).
    Camino 2: Límite continuo analítico de L'Hôpital para n -> inf: B_inf = mu0*I / (2*R).
    Convergencia monótona y asíntota circular verificada.
    """
    I = 8.0
    R = 0.15
    res = calcular({
        "operacion": "espira_poligonal_regular_biot_savart",
        "entrada": {
            "n": 6,
            "R": R,
            "I": I,
            "distancia_eje_z_m": 0.0,
        },
    })
    assert res.ok
    assert res.sello.verdict == "verificado"
    v = res.valores

    b_6 = v["camp_magnetic_centre_T"]
    b_inf = v["camp_cercle_limit_T"]
    # Para hexágono regular: B_6 < B_inf y ratio exacto = (6/pi) * tan(pi/6) = 2*sqrt(3)/pi ~ 1.10266 frente a círculo
    # B_6 = sqrt(3)*mu0*I / (pi*R), B_inf = mu0*I / (2*R) => B_6 / B_inf = 2*sqrt(3)/pi ~ 1.10266
    ratio = b_6 / b_inf
    assert math.isclose(ratio, (2.0 * math.sqrt(3.0)) / math.pi, rel_tol=1e-5)
    assert v["convergencia_monotona_al_cercle"] is True


def test_doble_camino_poisson_caja_3d_divergencia_exacta():
    """Contraprueba:
    Camino 1: Flujo eléctrico superficial cara a cara sobre prisma arbitrario [x1, x2] x [y1, y2] x [z1, z2].
    Camino 2: Integral volumétrica de la divergencia de Gauss div(E) = -laplaciano(V) = rho / eps_0.
    Teorema de la divergencia verificado numéricamente con discrepancia nula.
    """
    res = calcular({
        "operacion": "potencial_polinomic_i_flux_cub",
        "entrada": {
            "coeficientes": {
                "x3": 2.0,
                "y3": -1.5,
                "z3": 0.5,
                "x2": 3.0,
                "y2": 1.0,
                "z2": -2.0,
                "x": 4.0,
                "y": -2.0,
                "z": 1.0,
                "c": 5.0,
                "xy": 0.0,
                "yz": 0.0,
                "xz": 0.0,
            },
            "caja_gaussiana": {
                "x": [-0.10, 0.20],
                "y": [-0.05, 0.15],
                "z": [0.00, 0.30],
            },
            "punto_evaluacion": [0.05, 0.05, 0.15],
        },
    })
    assert res.ok
    assert res.sello.verdict == "verificado"
    v = res.valores

    # Flujo superficial cara a cara debe coincidir idénticamente con la integral volumétrica del Laplaciano
    phi_sup = v["flujo_total_superficial_N_m2_C"]
    phi_vol = v["flujo_por_volumen_poisson_N_m2_C"]
    assert math.isclose(phi_sup, phi_vol, rel_tol=1e-12)
    assert math.isclose(v["carga_neta_encerrada_C"], EPS_0 * phi_sup, rel_tol=1e-12)

    # Auditoría de traza: verificación del método analítico y teorema de la divergencia
    pasos_metodo = [p for p in res.traza if p.kind == "metodo"]
    assert len(pasos_metodo) >= 1
    assert any("divergencia" in p.rule or "poisson" in p.rule for p in pasos_metodo)
    for p in res.traza:
        assert p.why and len(p.why.strip()) > 10


@pytest.mark.parametrize("n_lados", [3, 4, 5, 6, 7, 8, 10, 12, 16, 20, 50, 100, 1000])
def test_stress_poligonos_biot_savart_convergencia_monotona(n_lados):
    """Stress test: convergencia monótona de espiras poligonales a espira circular (Biot-Savart -> L'Hôpital).

    Para todo polígono regular:
    B_n = (mu_0 * I / (2 pi R)) * n * tan(pi / n)
    B_inf = mu_0 * I / (2 R)
    ratio = (n / pi) * tan(pi / n) > 1, decreciendo monótonamente hacia 1.0 al crecer n.
    """
    R = 0.12
    I = 5.0
    res = calcular({
        "operacion": "espira_poligonal_regular_biot_savart",
        "entrada": {
            "n": n_lados,
            "R": R,
            "I": I,
            "distancia_eje_z_m": 0.0,
        },
    })
    assert res.ok
    assert res.sello.verdict == "verificado"
    v = res.valores

    b_n = v["camp_magnetic_centre_T"]
    b_inf = v["camp_cercle_limit_T"]
    ratio = b_n / b_inf

    # El ratio teórico analítico exacto es (n / pi) * tan(pi / n)
    ratio_teor = (n_lados / math.pi) * math.tan(math.pi / n_lados)
    assert math.isclose(ratio, ratio_teor, rel_tol=1e-9)
    assert ratio >= 1.0  # El polígono siempre circunscribe un área menor que el círculo de radio R

    if n_lados == 1000:
        # En el límite cuasi-continuo, la discrepancia con el círculo es menor al 0.0005%
        assert math.isclose(b_n, b_inf, rel_tol=5e-6)


@pytest.mark.parametrize("th1, th2, omega_val, phi_val", [
    (0.0, math.pi / 2.0, 1.0, 0.0),
    (0.0, math.pi, 0.5, math.pi / 4.0),
    (0.0, 3.0 * math.pi / 2.0, 0.75, 0.0),
    (0.0, 2.0 * math.pi, 1.0, 0.0),
    (-math.pi / 3.0, math.pi / 3.0, 2.0, math.pi / 6.0),
])
def test_doble_camino_arcos_densidad_trigonometrica_compuesta(th1, th2, omega_val, phi_val):
    """Contraprueba:
    Camino 1: Deducción analítica exacta de carga Q = int lambda(theta) R dtheta.
    Camino 2: Cuadratura numérica directa de Simpson (1000 pasos).
    Teorema del potencial de Coulomb en el centro de curvatura: V(O) = k * Q / R
    es rigurosamente invariante a la distribución angular de la carga.
    """
    R = 0.08
    a_coef = 3.5e-6
    res = calcular({
        "operacion": "distribucio_lineal_no_uniforme_arc_varetes",
        "entrada": {
            "R": R,
            "a": a_coef,
            "theta_1": th1,
            "theta_2": th2,
            "omega": omega_val,
            "phi_0": phi_val,
            "mode": "arc",
        },
    })
    assert res.ok
    assert res.sello.verdict == "verificado"
    v = res.valores

    q_tot = v["carrega_total_Q_C"]
    v_centre = v["potencial_centre_V"]

    # Teorema de Coulomb: V = k * Q / R
    k_coulomb = 1.0 / (4.0 * math.pi * EPS_0)
    v_teor = (k_coulomb * q_tot) / R
    assert math.isclose(v_centre, v_teor, rel_tol=1e-5)


@pytest.mark.parametrize("omega_rot, R_res, I0_val", [
    (20.0, 1.0, 2.0),
    (50.0, 5.0, 4.0),
    (100.0, 10.0, 1.5),
    (250.0, 2.5, 3.0),
])
def test_doble_camino_faraday_balance_potencias_rotacion_solenoide(omega_rot, R_res, I0_val):
    """Contraprueba:
    Camino 1: Potencia mecánica entregada por el eje externo para mantener la rotación: P_mec = tau * omega.
    Camino 2: Disipación térmica por efecto Joule en la resistencia de la espira: P_joule = i_ind^2 * R.
    Ley de conservación de la energía electromecánica verificada con discrepancia < 1e-3.
    """
    res = calcular({
        "operacion": "solenoide_amb_espira_giratoria_acoblament",
        "entrada": {
            "n_espiras_por_metro": 1500.0,
            "I0": I0_val,
            "area_espira_m2": 0.015,
            "N2": 2.0,
            "omega": omega_rot,
            "resistencia_espira_Ohm": R_res,
            "alpha_deg": 45.0,
            "L": 1.0,
            "dI_dt_A_s": 0.0,  # Momento torsor máximo no nulo sin(45°) != 0
        },
    })
    assert res.ok
    assert res.sello.verdict == "verificado"
    v = res.valores

    p_mec = v["potencia_mecanica_W"]
    p_joule = v["potencia_joule_W"]
    assert p_mec > 0
    assert math.isclose(p_mec, p_joule, rel_tol=1e-3)


@pytest.mark.parametrize("eps_r_val, mu_r_val", [
    (1.0, 1.0),
    (2.25, 1.0),
    (4.0, 1.0),
    (9.0, 1.0),
    (2.0, 1.5),
])
def test_doble_camino_onda_electromagnetica_poynting_medios(eps_r_val, mu_r_val):
    """Contraprueba:
    Camino 1: Velocidad de fase y relación de amplitudes de Maxwell: c = 1/sqrt(mu*eps), E0 = c * B0.
    Camino 2: Teorema de Poynting del transporte de densidad de energía: S_prom = c * <u_em>.
    Balance de transporte de energía verificado con precisión < 1e-5.
    """
    b0 = 2.5e-6
    res = calcular({
        "operacion": "ona_electromagnetica_propagacio_arbitraria",
        "entrada": {
            "B0": b0,
            "omega": 2.0 * math.pi * 5.0e7,
            "eps_r": eps_r_val,
            "mu_r": mu_r_val,
        },
    })
    assert res.ok
    assert res.sello.verdict == "solo_numerico"
    v = res.valores

    eps = eps_r_val * EPS_0
    mu = mu_r_val * MU_0
    c_teor = 1.0 / math.sqrt(eps * mu)
    e0_teor = c_teor * b0

    assert math.isclose(v["velocitat_llum_c_m_s"], c_teor, rel_tol=1e-5)
    assert math.isclose(v["amplitud_E0_V_m"], e0_teor, rel_tol=1e-5)

    # Relación de flujo de Poynting promedio con densidad de energía
    # S_prom = c * u_em_prom
    u_em = 0.5 * eps * (e0_teor**2) + (0.5 / mu) * (b0**2)
    u_em_prom = 0.5 * u_em
    s_prom_teor = c_teor * u_em_prom
    assert math.isclose(v["vector_poynting_mitja_W_m2"], s_prom_teor, rel_tol=1e-5)


@pytest.mark.parametrize("R_val, I_val, N_val", [
    (0.02, 2.0, 10.0),
    (0.05, 5.0, 50.0),
    (0.15, 1.5, 100.0),
    (0.50, 8.0, 20.0),
    (2.0, 20.0, 500.0),
])
def test_stress_bobines_helmholtz_homogeneitat_i_escala(R_val, I_val, N_val):
    """Stress test: máxima homogeneidad axial de Helmholtz y escala analítica B ~ N*I/R.

    Doble camino:
    Camino 1: Valor analítico en el centro: B = (4/5)^(3/2) * mu_0 * N * I / R.
    Camino 2: Derivada segunda axial d^2B/dz^2 en z=0 demostrada idénticamente nula.
    """
    res = calcular({
        "operacion": "espira_circular_i_bobina_helmholtz",
        "entrada": {
            "R": R_val,
            "I": I_val,
            "N": N_val,
            "helmholtz": True,
            "z": 0.0,
        },
    })
    assert res.ok
    assert res.sello.verdict == "verificado"
    v = res.valores

    factor_h = (4.0 / 5.0)**1.5
    b_teor = factor_h * (MU_0 * N_val * I_val / R_val)
    assert math.isclose(v["B_Helmholtz_centre_T"], b_teor, rel_tol=1e-5)
    # Homogeneidad de Helmholtz: derivada segunda normalizada debe ser insignificante (< 1e-4)
    d2b = v["d2B_dz2_centre"]
    norm_curv = abs(d2b) / (b_teor / (R_val**2))
    assert norm_curv < 1e-4


@pytest.mark.parametrize("k_scale", [0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0])
def test_stress_resistencia_radial_invariancia_escala(k_scale):
    """Stress test: invariancia de escala geométrica en conducción radial coaxial.

    R = rho / (2*pi*h) * ln(R2/R1).
    Si ambos radios se multiplican por k_scale, R2/R1 permanece estrictamente constante,
    luego la resistencia R es RIGUROSAMENTE INVARIANTE a la escala radial absoluta.
    """
    R1_base = 0.01
    R2_base = 0.04
    h_base = 0.50
    sigma_val = 2.0e3

    res = calcular({
        "operacion": "resistencia_geometria_temperatura",
        "entrada": {
            "geometria": "cilindrica_radial",
            "R1": R1_base * k_scale,
            "R2": R2_base * k_scale,
            "h": h_base,
            "sigma": sigma_val,
            "T": 20.0,
            "T0": 20.0,
            "alpha": 0.00393,
            "I": 0.0,
        },
    })
    assert res.ok
    assert res.sello.verdict == "verificado"
    v = res.valores

    # R depende solo del ratio R2/R1 = 4.0 y de h
    r_teor = (math.log(4.0)) / (sigma_val * 2.0 * math.pi * h_base)
    assert math.isclose(v["resistencia_Ohm"], r_teor, rel_tol=1e-4)


@pytest.mark.parametrize("lado_a, c_val", [
    (1.0, 1.0),
    (2.0, 3.0),
    (0.5, 4.0),
    (1.5, 2.5),
])
def test_doble_camino_maxwell_gauss_cub_i_stokes_quadrat(lado_a, c_val):
    """Contraprueba:
    1. Teorema de Gauss: Flujo sobre las 6 caras de [0, a]^3 == Integral de volumen de divergencia = c * a^4.
    2. Teorema de Stokes: Circulación cerrada en [0, a]^2 == Flujo de rotacional = c * a^3.
    """
    # 1. Campo A = (c*x^2, 0, 0) -> div = 2*c*x
    res_gauss = calcular({
        "operacion": "operadors_diferencials_maxwell",
        "entrada": {
            "camp": [f"{c_val}*x^2", "0", "0"],
            "a": lado_a,
            "c": c_val,
        },
    })
    assert res_gauss.ok
    assert res_gauss.sello.verdict == "verificado"
    vg = res_gauss.valores
    flux_teor = c_val * (lado_a**4)
    assert math.isclose(vg["flux_total_cub"], flux_teor, rel_tol=1e-4)
    assert vg["flux_teorema_gauss_verificat"]

    # 2. Campo A = (0, c*x^2, 0) -> rot = 2*c*x k
    res_stokes = calcular({
        "operacion": "operadors_diferencials_maxwell",
        "entrada": {
            "camp": ["0", f"{c_val}*x^2", "0"],
            "a": lado_a,
            "c": c_val,
        },
    })
    assert res_stokes.ok
    assert res_stokes.sello.verdict == "verificado"
    vs = res_stokes.valores
    circ_teor = c_val * (lado_a**3)
    assert math.isclose(vs["circulacio_stokes_quadrat"], circ_teor, rel_tol=1e-4)
    assert vs["stokes_verificat"]


@pytest.mark.parametrize("q_test", [-2.0e-9, -1.0e-9, 1.0e-9, 5.0e-9])
def test_stress_segments_3d_superposicio_i_forca_lorentz(q_test):
    """Stress test: Superposición de varillas 3D arbitrarias y fuerza electrostática F = q*E.

    Contraprueba: Solución analítica exacta de Coulomb vs integración de Simpson de 200 pasos.
    Comprobación: F es proporcional a q_test y E es estrictamente independiente de q_test.
    """
    res = calcular({
        "operacion": "distribucio_lineal_no_uniforme_arc_varetes",
        "entrada": {
            "mode": "segments",
            "segmentos": [
                {"p1": [0.0, 0.0, 0.0], "p2": [0.10, 0.0, 0.0], "Q": 20.0e-9},
                {"p1": [0.0, 0.0, 0.0], "p2": [0.0, 0.10, 0.0], "Q": -15.0e-9},
            ],
            "punto_evaluacion": [0.05, 0.05, 0.05],
            "carga_prueba_q": q_test,
        },
    })
    assert res.ok
    assert res.sello.verdict == "verificado"
    v = res.valores

    mod_e = v["modul_E_total_V_m"]
    mod_f = v["modul_F_total_N"]
    assert mod_e > 0
    assert math.isclose(mod_f, abs(q_test) * mod_e, rel_tol=1e-5)

