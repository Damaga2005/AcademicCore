"""Tests unitarios para la Fase PH-3 del Laboratorio de Física: Electrostática, Campo y Capacidad.

Verifica:
- Transformación y cambios de base vectorial ortonormal (Cilíndricas, Esféricas, Cartesianas).
- Dipolo eléctrico en los ejes cartesiano y espacio lejano (Arantxa Alonso & Oriol Batiste).
- Potencial de sistemas discretos de cargas y superposición (Tipler Cap. 23.2).
- Energía de ensamblado electrostático (Tipler Exemple 23.16).
- Distribuciones continuas canónicas: anillo, disco, plano infinito, corteza, esfera sólida y línea (Tipler Cap. 23.4).
- Equilibrio de conductores esféricos conectados y efecto de puntas (Tipler Exemple 23.15).
- Ruptura dieléctrica en esfera y generador Van der Graaff (Tipler Exemple 23.14).
- Geometrías de condensadores: placas paralelas, cilíndrico, esférico, conductor aislado (Tipler Cap. 24.1).
- Energía electrostática, densidad u_e y fuerza atractiva entre placas (Tipler Exemple 24.3).
- Asociaciones de condensadores serie y paralelo (Tipler Exemples 24.4 y 24.6).
- Reconexión de condensadores y disipación irreversible (Tipler Exemple 24.8).
- Dieléctricos, polarización y cargas ligadas sigma_b (Tipler Cap. 24.4 - 24.5).
- Indicador capacitivo de combustible para aviación (Tipler Exemple 24.13).
"""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.calculadoras import calcular


def test_canvi_base_cilindriques_esferiques():
    """Prueba el cambio de base entre coordenadas cartesianas, cilíndricas y esféricas."""
    res = calcular({
        "operacion": "canvi_base_cilindriques_esferiques",
        "entrada": {
            "sistema_origen": "cartesiana",
            "sistema_destino": "esferica",
            "vector": [1.0, 2.0, 3.0],
            "posicion": [1.0, 1.0, 1.0],
        },
    })
    assert res.ok
    v = res.valores
    norma_esperada = math.sqrt(1.0**2 + 2.0**2 + 3.0**2)
    assert math.isclose(v["norma_vector"], norma_esperada, rel_tol=1e-7)


def test_dipol_electric_eixos():
    """Prueba el campo eléctrico y potencial del dipolo en los ejes cartesiano y límite lejano."""
    # En el eje Z lejano (|z| >> a):
    res_z = calcular({
        "operacion": "dipol_electric_eixos",
        "entrada": {
            "Q": 1.0e-9,
            "a": 0.05,
            "punto": [0.0, 0.0, 0.50],
        },
    })
    assert res_z.ok
    vz = res_z.valores
    # Momento dipolar p = 2 * a * Q = 2 * 0.05 * 1e-9 = 1e-10 C·m
    assert math.isclose(vz["momento_dipolar_p_C_m"], 1.0e-10, rel_tol=1e-7)
    # E_z exacto vs aproximado
    ez_mod = vz["campo_electrico_modulo_N_C"]
    assert ez_mod > 0.0
    assert math.isclose(vz["potencial_exacto_V"], vz["potencial_aprox_lejano_V"], rel_tol=0.05)

    # En el eje perpendicular X (z=0):
    res_x = calcular({
        "operacion": "dipol_electric_eixos",
        "entrada": {
            "Q": 1.0e-9,
            "a": 0.05,
            "punto": [0.50, 0.0, 0.0],
        },
    })
    assert res_x.ok
    vx = res_x.valores
    # Campo en eje X apunta en dirección -z
    assert vx["campo_electrico_vector_N_C"][2] < 0.0


def test_potencial_sistema_carregues_puntuals():
    """Prueba el potencial y campo de dos cargas puntuales (Tipler Exemple 23.4)."""
    res = calcular({
        "operacion": "potencial_sistema_carregues_puntuals",
        "entrada": {
            "cargas": [
                {"q": 5.0e-9, "pos": [0.0, 0.0, 0.0]},
                {"q": 5.0e-9, "pos": [0.08, 0.0, 0.0]},
            ],
            "punto": [0.04, 0.0, 0.0],
        },
    })
    assert res.ok
    v = res.valores
    # V en punto medio = 2 * k * q / 0.04 = 2 * 8.98755e9 * 5e-9 / 0.04 ~ 2247 V ~ 2.2 kV
    assert math.isclose(v["potencial_V"], 2247.0, rel_tol=0.02)
    # Campo eléctrico en el punto medio debe ser cero por simetría
    assert math.isclose(v["campo_electrico_modulo_N_C"], 0.0, abs_tol=1e-6)


def test_energia_electrostica_sistema_puntual():
    """Prueba la energía de ensamble de 4 cargas en un cuadrado de lado 4 m (Tipler Exemple 23.16)."""
    # U = (4 + sqrt(2)) * k * q^2 / a con q=2 uC, a=4 m
    res = calcular({
        "operacion": "energia_electrostica_sistema_puntual",
        "entrada": {
            "cargas": [
                {"q": 2.0e-6, "pos": [0.0, 0.0, 0.0]},
                {"q": 2.0e-6, "pos": [4.0, 0.0, 0.0]},
                {"q": 2.0e-6, "pos": [4.0, 4.0, 0.0]},
                {"q": 2.0e-6, "pos": [0.0, 4.0, 0.0]},
            ],
        },
    })
    assert res.ok
    v = res.valores
    u_teorica = (4.0 + math.sqrt(2.0)) * (8.9875517923e9 * (2.0e-6 ** 2) / 4.0)
    assert math.isclose(v["energia_electrostatica_U_J"], u_teorica, rel_tol=1e-5)


def test_potencial_distribucions_continues_canoniques():
    """Prueba las distribuciones canónicas continuas (Tipler Cap. 23.4)."""
    # Anillo en su eje (Exemple 23.8: a=4 cm, Q=8 nC, z=3 cm => V = 1438 V)
    res_anillo = calcular({
        "operacion": "potencial_distribucions_continues_canoniques",
        "entrada": {
            "geometria": "anell",
            "radio": 0.04,
            "Q": 8.0e-9,
            "distancia": 0.03,
        },
    })
    assert res_anillo.ok
    assert math.isclose(res_anillo.valores["potencial_V"], 1438.0, rel_tol=0.02)

    # Corteza esférica (Exemple 23.13: R=10 cm, Q=6 uC, en r <= R => V = kQ/R = 539 kV)
    res_escorca = calcular({
        "operacion": "potencial_distribucions_continues_canoniques",
        "entrada": {
            "geometria": "escorca_esferica",
            "radio": 0.10,
            "Q": 6.0e-6,
            "distancia": 0.05,
        },
    })
    assert res_escorca.ok
    assert math.isclose(res_escorca.valores["potencial_V"], 5.39e5, rel_tol=0.02)


def test_equilibri_conductors_esferics_connectats():
    """Prueba la redistribución de carga entre esferas conectadas (Tipler Exemple 23.15)."""
    res = calcular({
        "operacion": "equilibri_conductors_esferics_connectats",
        "entrada": {
            "R1": 0.06,
            "R2": 0.02,
            "Q_total": 8.0e-8,
        },
    })
    assert res.ok
    v = res.valores
    # Q1 = 60 nC, Q2 = 20 nC, V = 9.0 kV
    assert math.isclose(v["carga_esfera_1_C"], 60.0e-9, rel_tol=1e-4)
    assert math.isclose(v["carga_esfera_2_C"], 20.0e-9, rel_tol=1e-4)
    assert math.isclose(v["potencial_comun_V"], 8987.55, rel_tol=0.02)
    # Efecto de las puntas: E2 / E1 = R1 / R2 = 3.0
    assert math.isclose(v["razon_campos_E2_sobre_E1"], 3.0, rel_tol=1e-4)


def test_ruptura_dielectrica_van_der_graaff():
    """Prueba el límite de rigidez dieléctrica en esfera (Tipler Exemple 23.14)."""
    res = calcular({
        "operacion": "ruptura_dielectrica_van_der_graaff",
        "entrada": {
            "R": 0.30,
            "E_max": 3.0e6,
        },
    })
    assert res.ok
    v = res.valores
    # Q_max = 30 uC, V_max = 900 kV
    assert math.isclose(v["carga_maxima_uC"], 30.0, rel_tol=0.02)
    assert math.isclose(v["potencial_maximo_kV"], 900.0, rel_tol=1e-4)


def test_capacitat_geometries_fonamentals():
    """Prueba las capacidades canónicas (Tipler Exemples 24.1 y 24.2)."""
    # Placas paralelas: A = 0.01 m2, d = 1 mm => C = 88.5 pF
    res_pp = calcular({
        "operacion": "capacitat_geometries_fonamentals",
        "entrada": {
            "tipo": "plaques_paraleles",
            "area": 0.01,
            "d": 0.001,
        },
    })
    assert res_pp.ok
    assert math.isclose(res_pp.valores["capacidad_pF"], 88.54, rel_tol=0.01)

    # Esfera aislada: R = 0.10 m => C = R / k = 0.10 / 8.98755e9 ~ 11.1 pF
    res_esf = calcular({
        "operacion": "capacitat_geometries_fonamentals",
        "entrada": {
            "tipo": "esfera_aillada",
            "R": 0.10,
        },
    })
    assert res_esf.ok
    assert math.isclose(res_esf.valores["capacidad_pF"], 11.12, rel_tol=0.01)


def test_energia_densitat_i_forca_condensador():
    """Prueba la energía y fuerza entre placas (Tipler Exemple 24.3)."""
    res = calcular({
        "operacion": "energia_densitat_i_forca_condensador",
        "entrada": {
            "area": 0.0196,
            "d0": 0.002,
            "v0": 12.0,
            "d_final": 0.0035,
            "regimen": "desconnectat",
        },
    })
    assert res.ok
    v = res.valores
    # Q = 1.04 nC, U0 = 6.24 nJ, F = 3.12 uN, Delta_U = 4.68 nJ
    assert math.isclose(v["carga_nC"], 1.04, rel_tol=0.02)
    assert math.isclose(v["energia_inicial_nJ"], 6.24, rel_tol=0.02)
    assert math.isclose(v["fuerza_atraccion_uN"], 3.12, rel_tol=0.02)
    assert math.isclose(v["variacion_energia_nJ"], 4.68, rel_tol=0.02)


def test_associacio_condensadors_circuits():
    """Prueba asociaciones serie y paralelo (Tipler Exemples 24.4 y 24.6)."""
    # Paralelo: 6 uF y 12 uF a 12 V => C_eq = 18 uF, Q_tot = 216 uC
    res_par = calcular({
        "operacion": "associacio_condensadors_circuits",
        "entrada": {
            "conexion": "paral-lel",
            "capacidades_uF": [6.0, 12.0],
            "V_total": 12.0,
        },
    })
    assert res_par.ok
    assert math.isclose(res_par.valores["capacidad_equivalente_uF"], 18.0, rel_tol=1e-4)
    assert math.isclose(res_par.valores["carga_total_uC"], 216.0, rel_tol=1e-4)

    # Serie: 6 uF y 12 uF a 12 V => C_eq = 4 uF, Q_tot = 48 uC
    res_ser = calcular({
        "operacion": "associacio_condensadors_circuits",
        "entrada": {
            "conexion": "serie",
            "capacidades_uF": [6.0, 12.0],
            "V_total": 12.0,
        },
    })
    assert res_ser.ok
    assert math.isclose(res_ser.valores["capacidad_equivalente_uF"], 4.0, rel_tol=1e-4)
    assert math.isclose(res_ser.valores["carga_total_uC"], 48.0, rel_tol=1e-4)


def test_reconnexio_condensadors_dissipacio():
    """Prueba la reconexión de condensadores con disipación (Tipler Exemple 24.8)."""
    res = calcular({
        "operacion": "reconnexio_condensadors_dissipacio",
        "entrada": {
            "C1_uF": 6.0,
            "C2_uF": 12.0,
            "Q1_uC": 48.0,
            "Q2_uC": 48.0,
            "polaridad_invertida": False,
        },
    })
    assert res.ok
    v = res.valores
    # V_final = 5.33 V, Q1' = 32 uC, Q2' = 64 uC, U_dis = 32 uJ
    assert math.isclose(v["voltaje_comun_final_V"], 5.333, rel_tol=0.01)
    assert math.isclose(v["carga_final_C1_uC"], 32.0, rel_tol=0.01)
    assert math.isclose(v["carga_final_C2_uC"], 64.0, rel_tol=0.01)
    assert math.isclose(v["energia_disipada_uJ"], 32.0, rel_tol=0.01)


def test_condensador_amb_dielectric_polaritzacio():
    """Prueba la inserción de dieléctrico y cargas ligadas (Tipler Exemple 24.10)."""
    res = calcular({
        "operacion": "condensador_amb_dielectric_polaritzacio",
        "entrada": {
            "regimen": "bateria_desconnectada",
            "C0_pF": 88.5,
            "V0": 12.0,
            "area_m2": 0.01,
            "d_m": 0.001,
            "kappa": 2.0,
        },
    })
    assert res.ok
    v = res.valores
    # C_final = 2 * C0 = 177 pF, V_final = 12 / 2 = 6 V, sigma_b = (1 - 1/2) sigma_f
    assert math.isclose(v["capacidad_final_pF"], 177.0, rel_tol=1e-4)
    assert math.isclose(v["voltaje_final_V"], 6.0, rel_tol=1e-4)
    assert math.isclose(v["densidad_carga_ligada_C_m2"], 0.5 * v["densidad_carga_libre_C_m2"], rel_tol=1e-4)


def test_indicador_capacitiu_combustible():
    """Prueba el indicador capacitivo de combustible de avión (Tipler Exemple 24.13)."""
    res = calcular({
        "operacion": "indicador_capacitiu_combustible",
        "entrada": {
            "kappa": 2.0,
            "C_medida_pF": 60.0,
            "C_mitad_pF": 75.0,
        },
    })
    assert res.ok
    v = res.valores
    # C0 = 75 / 1.5 = 50 pF => h/H = (60/50 - 1) / (2 - 1) = 0.20 (20% de combustible)
    assert math.isclose(v["capacidad_vacio_C0_pF"], 50.0, rel_tol=1e-4)
    assert math.isclose(v["porcentaje_combustible"], 20.0, rel_tol=1e-4)


def test_multipolos_carga_en_eje():
    import pytest
    # q = 1e-6 C en (0,0,0.1), campo en (0,0,1): terminos geometricos
    # k*q*d^l/r^(l+1) con k_e de catalogo; exacta k*q/(r-d).
    from academic_core.domain.circuits.mathlab.verify import VERIFIED
    from academic_core.domain.circuits.physics.calculadoras import calcular
    from academic_core.domain.circuits.physics.constantes import valor as _cte
    r = calcular({"operacion": "multipolos_cargas_puntuales", "entrada": {
        "cargas_C": [1e-6], "posiciones_m": [[0.0, 0.0, 0.1]], "punto_campo_m": [0.0, 0.0, 1.0]}})
    assert r.ok and r.sello.verdict == VERIFIED
    ke = _cte("ke_coulomb")
    assert r.valores["potencial_exacto_V"] == pytest.approx(ke * 1e-6 / 0.9, rel=1e-12)
    assert r.valores["potencial_monopolo_V"] == pytest.approx(ke * 1e-6, rel=1e-12)
    assert r.valores["potencial_dipolo_V"] == pytest.approx(ke * 1e-6 * 0.1, rel=1e-12)
    assert r.valores["error_relativo_escala"] == pytest.approx(1e-4, abs=2e-5)


def test_multipolos_dipolo_axial():
    import pytest
    # Par +-q en (0,0,+-0.1): monopolo nulo y termino dipolo ke*p/r^2 con
    # p = q*0.2; la exacta a mano es la suma directa de los dos terminos.
    from academic_core.domain.circuits.physics.calculadoras import calcular
    from academic_core.domain.circuits.physics.constantes import valor as _cte
    r = calcular({"operacion": "multipolos_cargas_puntuales", "entrada": {
        "cargas_C": [1e-6, -1e-6], "posiciones_m": [[0.0, 0.0, 0.1], [0.0, 0.0, -0.1]],
        "punto_campo_m": [0.0, 0.0, 1.0]}})
    assert r.ok
    ke = _cte("ke_coulomb")
    assert r.valores["potencial_monopolo_V"] == pytest.approx(0.0, abs=1e-6)
    assert r.valores["potencial_dipolo_V"] == pytest.approx(ke * 1e-6 * 0.2, rel=1e-9)
    assert r.valores["potencial_exacto_V"] == pytest.approx(ke * 1e-6 * (1 / 0.9 - 1 / 1.1), rel=1e-12)


def test_multipolos_errores():
    import pytest
    from academic_core.domain.circuits.physics.calculadoras import calcular
    def _c(entrada):
        return calcular({"operacion": "multipolos_cargas_puntuales", "entrada": entrada})
    with pytest.raises(Exception):
        _c({"cargas_C": [1e-6], "posiciones_m": [[0.0, 0.0, 0.1]], "punto_campo_m": [0.0, 0.0, 0.05]})
    with pytest.raises(Exception):
        _c({"cargas_C": [1e-6, 1e-6], "posiciones_m": [[0.0, 0.0, 0.1]], "punto_campo_m": [0.0, 0.0, 1.0]})
    with pytest.raises(Exception):
        _c({"cargas_C": [1e-6], "posiciones_m": [[0.0, 0.0, 0.0]], "punto_campo_m": [0.0, 0.0, 0.0]})


def test_singularidad_punto_y_esfera():
    # Oraculos a mano con k_e de catalogo: q=1e-6 a r=0.1 (V=kq/r,
    # E=kq/r^2, escalas por decada x10 y x100) y esfera Q=1e-6, a=0.1
    # (interior E=0 y V constante; exterior puntual; salto sigma/eps0).
    import math as _math
    import pytest
    from academic_core.domain.circuits.mathlab.verify import VERIFIED
    from academic_core.domain.circuits.physics.calculadoras import calcular
    from academic_core.domain.circuits.physics.constantes import valor as _cte
    def _c(entrada):
        return calcular({"operacion": "singularidades_campos_electrostaticos", "entrada": entrada})
    ke = _cte("ke_coulomb")
    r = _c({"tipo": "punto", "carga_C": 1e-6, "radio_m": 0.1})
    assert r.ok and r.sello.verdict == VERIFIED
    assert r.valores["potencial_V"] == pytest.approx(ke * 1e-6 / 0.1, rel=1e-12)
    assert r.valores["campo_electrico_V_m"] == pytest.approx(ke * 1e-6 / 0.01, rel=1e-12)
    assert r.valores["campo_a_radio_menos_1_decada_V_m"] == pytest.approx(100 * ke * 1e-6 / 0.01, rel=1e-12)
    assert r.valores["factor_escala_campo_decada"] == 100.0
    r_int = _c({"tipo": "esfera", "carga_total_C": 1e-6, "radio_esfera_m": 0.1, "radio_campo_m": 0.05})
    assert r_int.ok and r_int.sello.verdict == "solo_numerico"
    assert r_int.valores["campo_electrico_V_m"] == 0.0
    assert r_int.valores["potencial_V"] == pytest.approx(ke * 1e-6 / 0.1, rel=1e-12)
    r_ext = _c({"tipo": "esfera", "carga_total_C": 1e-6, "radio_esfera_m": 0.1, "radio_campo_m": 0.2})
    assert r_ext.valores["campo_electrico_V_m"] == pytest.approx(ke * 1e-6 / 0.04, rel=1e-12)
    assert r_ext.valores["salto_campo_V_m"] == pytest.approx(ke * 1e-6 / 0.01, rel=1e-12)
    assert r_ext.valores["densidad_superficial_C_m2"] == pytest.approx(1e-6 / (4 * _math.pi * 0.01), rel=1e-12)
    r_sup = _c({"tipo": "esfera", "carga_total_C": 1e-6, "radio_esfera_m": 0.1, "radio_campo_m": 0.1})
    assert r_sup.valores["regimen"] == "en_superficie_limite_exterior"
    assert r_sup.valores["campo_electrico_V_m"] == pytest.approx(ke * 1e-6 / 0.01, rel=1e-12)


def test_singularidades_errores():
    import pytest
    from academic_core.domain.circuits.physics.calculadoras import calcular
    def _c(entrada):
        return calcular({"operacion": "singularidades_campos_electrostaticos", "entrada": entrada})
    with pytest.raises(Exception):
        _c({"tipo": "anillo", "carga_C": 1e-6, "radio_m": 0.1})
    with pytest.raises(Exception):
        _c({"tipo": "punto", "carga_C": 1e-6, "radio_m": 0.0})
    with pytest.raises(Exception):
        _c({"tipo": "esfera", "carga_total_C": 1e-6, "radio_esfera_m": -0.1, "radio_campo_m": 0.2})
