# SPDX-License-Identifier: MIT
"""Tests de cuantica: osciladores, momento angular, niveles y sistemas de pocos estados. Origen: separados por dominio desde test_fisica_cierre_huecos.py el 2026-12-13."""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.physics import muestras
from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.constantes import valor as _cte
from academic_core.domain.circuits.physics.enunciado import proponer_borrador


def _calc(op, entrada=None):
    datos = dict(muestras.MUESTRAS[op]) if entrada is None else entrada
    return calcular({"operacion": op, "entrada": datos})


def test_oscilador_cuantico_niveles_e_incertidumbres():
    hbar_lit = 1.054571817e-34  # CODATA, literal independiente del catalogo
    masa, frec = 1e-25, 1e12
    omega = 2.0 * math.pi * frec
    r0 = _calc("oscilador_cuantico_armonico",
               {"masa_kg": masa, "frecuencia_Hz": frec, "n": 0})
    assert r0.ok
    assert r0.valores["energia_punto_cero_J"] == pytest.approx(
        0.5 * hbar_lit * omega, rel=1e-9)
    assert r0.valores["producto_incertidumbre_J_s"] == pytest.approx(
        0.5 * hbar_lit, rel=1e-9)
    r2 = _calc("oscilador_cuantico_armonico")
    assert r2.ok
    # E2/E0 = 2.5/0.5 = 5 (identidad de ratios, oraculo independiente)
    assert r2.valores["energia_nivel_J"] / r0.valores["energia_nivel_J"] == pytest.approx(5.0)
    # dx escala como sqrt(n+1/2): dx2/dx0 = sqrt(5)
    assert (r2.valores["incertidumbre_posicion_m"]
            / r0.valores["incertidumbre_posicion_m"]) == pytest.approx(math.sqrt(5.0))
    assert r2.valores["separacion_entre_niveles_J"] == pytest.approx(
        hbar_lit * omega, rel=1e-9)


def test_operadores_escalera_conmutador_y_x2():
    r = _calc("operadores_escalera_armonico")
    assert r.ok
    assert r.valores["coeficiente_bajar"] == pytest.approx(math.sqrt(2.0))
    assert r.valores["coeficiente_subir"] == pytest.approx(math.sqrt(3.0))
    assert r.valores["conmutador_a_ada"] == pytest.approx(1.0, rel=1e-12)
    hbar_lit = 1.054571817e-34
    omega = 2.0 * math.pi * 1e12
    assert r.valores["x2_esperado_m2"] == pytest.approx(
        hbar_lit / (2.0 * 1e-25 * omega) * 5.0, rel=1e-9)
    r0 = _calc("operadores_escalera_armonico",
               {"masa_kg": 1e-25, "frecuencia_Hz": 1e12, "n": 0})
    assert r0.valores["coeficiente_bajar"] == 0.0
    assert r0.valores["conmutador_a_ada"] == pytest.approx(1.0, rel=1e-12)


def test_momento_angular_l2_m1():
    r = _calc("operadores_momento_angular")
    assert r.ok
    hbar = 1.054571817e-34
    # l=2,m=1: L2 = 6 hbar^2, Lz = hbar, L+ = hbar*sqrt(6-2)=2 hbar, L- = sqrt(6) hbar
    assert r.valores["L2_valor_propio"] == pytest.approx(6 * hbar ** 2, rel=1e-9)
    assert r.valores["Lz_valor_propio"] == pytest.approx(hbar, rel=1e-9)
    assert r.valores["coeficiente_Lmas"] == pytest.approx(2.0 * hbar, rel=1e-9)
    assert r.valores["coeficiente_Lmenos"] == pytest.approx(math.sqrt(6.0) * hbar, rel=1e-9)
    # Extremos: m=l no sube; |m|>l invalido
    r_top = _calc("operadores_momento_angular", {"l": 3, "m": 3})
    assert r_top.valores["coeficiente_Lmas"] == pytest.approx(0.0, abs=1e-40)
    with pytest.raises(Exception):
        _calc("operadores_momento_angular", {"l": 1, "m": 2})


def test_rotor_rigido_niveles_y_degeneracion():
    r = _calc("rotor_rigido_energetico")
    assert r.ok
    hbar = 1.054571817e-34
    # l=1: E = hbar^2/I, degeneracion 3, espaciado al anterior = E misma
    assert r.valores["energia_J"] == pytest.approx(hbar ** 2 / 1e-46, rel=1e-9)
    assert r.valores["degeneracion"] == 3.0
    r0 = _calc("rotor_rigido_energetico", {"momento_inercia_kg_m2": 1e-46, "l": 0})
    assert r0.valores["energia_J"] == 0.0
    assert r0.valores["degeneracion"] == 1.0


def test_caja_3d_energia_y_degeneracion_cubica():
    r = _calc("particula_caja_3d")
    assert r.ok
    hbar = 1.054571817e-34
    m_e, lado = 9.1093837015e-31, 1e-9
    e_esp = (math.pi * hbar) ** 2 / (2 * m_e * lado ** 2) * (4 + 1 + 1)
    assert r.valores["energia_J"] == pytest.approx(e_esp, rel=1e-9)
    # En cubo, (2,1,1) permuta en 3 formas con la misma energia
    assert r.valores["degeneracion_enumerada"] == 3.0
    r111 = _calc("particula_caja_3d", {
        "masa_kg": m_e, "longitud_x_m": lado, "longitud_y_m": lado,
        "longitud_z_m": lado, "nx": 1, "ny": 1, "nz": 1})
    assert r111.valores["degeneracion_enumerada"] == 1.0
    assert r.valores["energia_J"] / r111.valores["energia_J"] == pytest.approx(2.0)


def test_esperanzas_hidrogenoides_1s():
    r = _calc("esperanzas_hidrogenoides")
    assert r.ok
    a0_esp = 5.29177210903e-11  # radio de Bohr literal CODATA
    # 1s: <r> = 3a0/2, <1/r> = 1/a0, <T> = 13.6 eV (virial: -E1)
    assert r.valores["radio_bohr_a0_m"] == pytest.approx(a0_esp, rel=1e-6)
    assert r.valores["r_medio_m"] == pytest.approx(1.5 * a0_esp, rel=1e-6)
    assert r.valores["uno_sobre_r_medio_1_m"] == pytest.approx(1.0 / a0_esp, rel=1e-6)
    assert r.valores["energia_nivel_eV"] == pytest.approx(-13.6057, rel=1e-4)
    assert r.valores["energia_cinetica_media_J"] == pytest.approx(
        -r.valores["energia_nivel_eV"] * _cte("e"), rel=1e-12)
    with pytest.raises(Exception):
        _calc("esperanzas_hidrogenoides", {"Z": 1, "n": 1, "l": 1})


def test_pozo_finito_ligados_residuos_y_limite_infinito():
    hbar = 1.054571817e-34
    m_e = 9.1093837015e-31
    e_lit = 1.602176634e-19
    a = 5e-10
    v0 = 2.0 * e_lit
    base = {"masa_kg": m_e, "semi_ancho_a_m": a, "profundidad_v0_J": v0}
    r = _calc("pozo_finito_1d_enlazados", {**base, "indice_estado_s": 0})
    assert r.ok
    # R ~ 3.62: umbrales pi/2 y pi por debajo de R -> 3 estados ligados
    assert r.valores["numero_estados_ligados"] == 3.0
    assert r.valores["es_par"] == 1.0
    xi, eta = r.valores["xi"], r.valores["eta"]
    assert xi * math.tan(xi) == pytest.approx(eta, rel=1e-6)  # ecuacion par, independiente
    assert r.valores["energia_J"] == pytest.approx(hbar**2 * xi**2 / (2 * m_e * a**2) - v0, rel=1e-9)
    assert r.valores["energia_J"] == pytest.approx(-hbar**2 * eta**2 / (2 * m_e * a**2), rel=1e-6)
    assert -v0 < r.valores["energia_J"] < 0.0
    r1 = _calc("pozo_finito_1d_enlazados", {**base, "indice_estado_s": 1})
    assert r1.valores["es_par"] == 0.0
    xi1, eta1 = r1.valores["xi"], r1.valores["eta"]
    assert -xi1 / math.tan(xi1) == pytest.approx(eta1, rel=1e-6)  # ecuacion impar
    assert r1.valores["energia_J"] > r.valores["energia_J"]
    with pytest.raises(Exception):
        _calc("pozo_finito_1d_enlazados", {**base, "indice_estado_s": 3})
    # Limite de pozo profundo (R=40): (E+V0) se acerca al pozo infinito desde abajo
    a2 = 1e-9
    v0_prof = 1600.0 * hbar**2 / (2 * m_e * a2**2)
    rp = _calc("pozo_finito_1d_enlazados", {"masa_kg": m_e, "semi_ancho_a_m": a2,
                    "profundidad_v0_J": v0_prof, "indice_estado_s": 0})
    e_inf = hbar**2 * math.pi**2 / (8 * m_e * a2**2)
    ratio = rp.valores["energia_desde_fondo_J"] / e_inf
    assert 0.90 < ratio < 1.0


def test_oscilador_3d_isotropo_niveles_y_degeneracion():
    r = _calc("oscilador_3d_isotropo")
    assert r.ok
    hbar = 1.054571817e-34
    m_e = 9.1093837015e-31
    omega = 1e14
    # nr=1, l=1 -> N=3: E = 4.5 hbar omega, degeneracion total 10, a l fijo 3
    assert r.valores["numero_total_N"] == 3.0
    assert r.valores["energia_J"] == pytest.approx(hbar * omega * 4.5, rel=1e-9)
    assert r.valores["degeneracion_total_enumerada"] == 10.0
    assert r.valores["degeneracion_l_fijo_enumerada"] == 3.0
    b_esp = math.sqrt(hbar / (m_e * omega))
    assert r.valores["longitud_oscilador_b_m"] == pytest.approx(b_esp, rel=1e-9)
    assert r.valores["r2_medio_m2"] == pytest.approx(b_esp**2 * 4.5, rel=1e-9)
    r0 = _calc("oscilador_3d_isotropo", {"masa_kg": m_e, "frecuencia_angular_rad_s": omega,
                 "nr": 0, "l": 0})
    assert r0.valores["energia_J"] == pytest.approx(hbar * omega * 1.5, rel=1e-9)
    assert r0.valores["degeneracion_total_enumerada"] == 1.0
    assert r0.valores["r2_medio_m2"] == pytest.approx(b_esp**2 * 1.5, rel=1e-9)


def test_acoplamiento_momento_angular_espectro_y_dimensiones():
    r = _calc("acoplamiento_momento_angular")  # muestra: 1/2 x 1/2 (singlete + triplete)
    assert r.ok
    assert r.valores["J_minimo"] == 0.0
    assert r.valores["J_maximo"] == 1.0
    assert r.valores["numero_valores_J"] == 2.0
    assert r.valores["dimension_total_producto"] == 4.0
    assert r.valores["dimension_suma_comprobada"] == 4.0  # 1 + 3
    assert r.valores["degeneracion_j_maximo"] == 3.0
    r11 = _calc("acoplamiento_momento_angular", {"j1": 1, "j2": 1})
    assert (r11.valores["J_minimo"], r11.valores["J_maximo"],
            r11.valores["numero_valores_J"]) == (0.0, 2.0, 3.0)
    assert r11.valores["dimension_suma_comprobada"] == 9.0  # 1 + 3 + 5
    r32 = _calc("acoplamiento_momento_angular", {"j1": 1.5, "j2": 1})
    assert r32.valores["J_minimo"] == 0.5
    assert r32.valores["J_maximo"] == 2.5
    assert r32.valores["numero_valores_J"] == 3.0
    assert r32.valores["dimension_total_producto"] == 12.0
    assert r32.valores["dimension_suma_comprobada"] == 12.0  # 2 + 4 + 6
    with pytest.raises(Exception):
        _calc("acoplamiento_momento_angular", {"j1": 0.3, "j2": 0.5})


def test_sistema_dos_estados_cuantico():
    hbar = 1.054571817e-34
    base = {"h11_J": -2e-19, "h22_J": 1e-19, "h12_J": 5e-20,
            "amplitud1_inicial": 0.6, "amplitud2_inicial": 0.8, "tiempo_s": 1e-15}
    r = _calc("sistema_dos_estados_cuantico", base)
    assert r.ok
    # Autovalores contra la formula cuadratica escrita en el test
    media = 0.5 * (base["h11_J"] + base["h22_J"])
    radio = math.sqrt(((base["h11_J"] - base["h22_J"]) / 2) ** 2 + base["h12_J"] ** 2)
    assert r.valores["energia_nivel_menos_J"] == pytest.approx(media - radio, rel=1e-12)
    assert r.valores["energia_nivel_mas_J"] == pytest.approx(media + radio, rel=1e-12)
    # Oraculo independiente: serie de Taylor de exp(-iHt/hbar) en complejo
    H = [[complex(base["h11_J"], 0), complex(base["h12_J"], 0)],
         [complex(base["h12_J"], 0), complex(base["h22_J"], 0)]]
    t = base["tiempo_s"]
    # exp(M) con M = -i H t/hbar por serie (phi ~ 1.6 rad en norma: 60 terminos)
    M = [[-1j * H[i][j] * t / hbar for j in range(2)] for i in range(2)]
    E = [[1.0 + 0j, 0j], [0j, 1.0 + 0j]]
    term = [[1.0 + 0j, 0j], [0j, 1.0 + 0j]]
    for k in range(1, 60):
        term = [[(term[i][0] * M[0][j] + term[i][1] * M[1][j]) / k
                 for j in range(2)] for i in range(2)]
        for i in range(2):
            for j in range(2):
                E[i][j] += term[i][j]
    c1_esp = E[0][0] * 0.6 + E[0][1] * 0.8
    c2_esp = E[1][0] * 0.6 + E[1][1] * 0.8
    assert r.valores["amplitud1_real_tiempo"] == pytest.approx(c1_esp.real, rel=1e-9, abs=1e-12)
    assert r.valores["amplitud1_imaginaria_tiempo"] == pytest.approx(c1_esp.imag, rel=1e-9, abs=1e-12)
    assert r.valores["amplitud2_real_tiempo"] == pytest.approx(c2_esp.real, rel=1e-9, abs=1e-12)
    assert r.valores["amplitud2_imaginaria_tiempo"] == pytest.approx(c2_esp.imag, rel=1e-9, abs=1e-12)
    assert r.valores["probabilidad1_tiempo"] + r.valores["probabilidad2_tiempo"] == pytest.approx(1.0)
    # Diagonal (sin acoplo): las probabilidades son las iniciales a todo t
    rd = _calc("sistema_dos_estados_cuantico",
               {**base, "h12_J": 0.0, "tiempo_s": 3e-14})
    assert rd.valores["probabilidad1_tiempo"] == pytest.approx(0.36, rel=1e-12)
    assert rd.valores["probabilidad2_tiempo"] == pytest.approx(0.64, rel=1e-12)
    # Oscilacion completa Rabi en el caso degenerado: P1 = cos^2(H12 t/hbar)
    h12d = -2e-20
    t_full = math.pi * hbar / (2 * abs(h12d))
    rr = _calc("sistema_dos_estados_cuantico",
               {"h11_J": 1e-19, "h22_J": 1e-19, "h12_J": h12d,
                "amplitud1_inicial": 1.0, "amplitud2_inicial": 0.0,
                "tiempo_s": t_full})
    assert rr.valores["probabilidad1_tiempo"] == pytest.approx(0.0, abs=1e-12)
    assert rr.valores["probabilidad2_tiempo"] == pytest.approx(1.0, rel=1e-12)
    with pytest.raises(Exception):
        _calc("sistema_dos_estados_cuantico",
              {**base, "amplitud1_inicial": 0.5, "amplitud2_inicial": 0.5})
    with pytest.raises(Exception):
        _calc("sistema_dos_estados_cuantico", {**base, "tiempo_s": -1e-15})


def test_sistema_tres_niveles_cuantico():
    hbar = 1.054571817e-34
    base = {"h11_J": -2e-19, "h22_J": 0.0, "h33_J": 1e-19,
            "h12_J": 5e-20, "h13_J": 2e-20, "h23_J": -3e-20,
            "amplitud1_inicial": 0.6, "amplitud2_inicial": 0.48,
            "amplitud3_inicial": 0.64, "tiempo_s": 2e-15}
    r = _calc("sistema_tres_niveles_cuantico", base)
    assert r.ok
    evals = [r.valores[f"energia_nivel{i}_J"] for i in (1, 2, 3)]
    assert evals[0] <= evals[1] <= evals[2]
    # Invariantes del Hamiltoniano desde los autovalores devueltos
    H = [[base["h11_J"], base["h12_J"], base["h13_J"]],
         [base["h12_J"], base["h22_J"], base["h23_J"]],
         [base["h13_J"], base["h23_J"], base["h33_J"]]]
    traza_esp = H[0][0] + H[1][1] + H[2][2]
    det_esp = (H[0][0] * (H[1][1] * H[2][2] - H[1][2] ** 2)
               - H[0][1] * (H[0][1] * H[2][2] - H[1][2] * H[0][2])
               + H[0][2] * (H[0][1] * H[1][2] - H[1][1] * H[0][2]))
    assert sum(evals) == pytest.approx(traza_esp, rel=1e-12, abs=1e-31)
    assert evals[0] * evals[1] * evals[2] == pytest.approx(det_esp, rel=1e-9, abs=1e-58)
    # Oraculo independiente: serie de Taylor de exp(-iHt/hbar) 3x3 en complejo
    t = base["tiempo_s"]
    M = [[-1j * H[i][j] * t / hbar for j in range(3)] for i in range(3)]
    E = [[1.0 + 0j if i == j else 0j for j in range(3)] for i in range(3)]
    term = [[1.0 + 0j if i == j else 0j for j in range(3)] for i in range(3)]
    for k in range(1, 80):
        term = [[sum(term[i][m] * M[m][j] for m in range(3)) / k
                 for j in range(3)] for i in range(3)]
        for i in range(3):
            for j in range(3):
                E[i][j] += term[i][j]
    amps0 = [0.6, 0.48, 0.64]
    for idx, nombre in enumerate(("1", "2", "3")):
        c_esp = sum(E[idx][j] * amps0[j] for j in range(3))
        assert r.valores[f"amplitud{nombre}_real_tiempo"] == pytest.approx(
            c_esp.real, rel=1e-9, abs=1e-12)
        assert r.valores[f"amplitud{nombre}_imaginaria_tiempo"] == pytest.approx(
            c_esp.imag, rel=1e-9, abs=1e-12)
    assert (r.valores["probabilidad1_tiempo"] + r.valores["probabilidad2_tiempo"]
            + r.valores["probabilidad3_tiempo"]) == pytest.approx(1.0, abs=1e-12)
    # Diagonal: autovalores = diagonales ordenados y probabilidades constantes
    rd = _calc("sistema_tres_niveles_cuantico",
               {**base, "h12_J": 0.0, "h13_J": 0.0, "h23_J": 0.0, "tiempo_s": 5e-15})
    assert [rd.valores[f"energia_nivel{i}_J"] for i in (1, 2, 3)] == pytest.approx(
        [-2e-19, 0.0, 1e-19], rel=1e-12, abs=1e-31)
    assert rd.valores["probabilidad1_tiempo"] == pytest.approx(0.36, rel=1e-12)
    assert rd.valores["probabilidad2_tiempo"] == pytest.approx(0.2304, rel=1e-12)
    assert rd.valores["probabilidad3_tiempo"] == pytest.approx(0.4096, rel=1e-12)
    with pytest.raises(Exception):
        _calc("sistema_tres_niveles_cuantico", {**base, "amplitud1_inicial": 0.5})
    with pytest.raises(Exception):
        _calc("sistema_tres_niveles_cuantico", {**base, "tiempo_s": -1e-15})


def test_sistema_n_niveles_cuantico():
    hbar = 1.054571817e-34
    # Reduccion N=2 contra la op. dedicada de dos estados
    base2 = {"h11_J": -2e-19, "h22_J": 1e-19, "h12_J": 5e-20,
             "amplitud1_inicial": 0.6, "amplitud2_inicial": 0.8, "tiempo_s": 1e-15}
    r2 = _calc("sistema_n_niveles_cuantico",
               {"hamiltoniano_J": [[-2e-19, 5e-20], [5e-20, 1e-19]],
                "amplitudes_iniciales": [0.6, 0.8], "tiempo_s": 1e-15})
    r2_ref = _calc("sistema_dos_estados_cuantico", base2)
    assert r2.ok and r2_ref.ok
    assert r2.valores["energia_nivel1_J"] == pytest.approx(
        r2_ref.valores["energia_nivel_menos_J"], rel=1e-12, abs=1e-31)
    assert r2.valores["energia_nivel2_J"] == pytest.approx(
        r2_ref.valores["energia_nivel_mas_J"], rel=1e-12, abs=1e-31)
    assert r2.valores["probabilidad1_tiempo"] == pytest.approx(
        r2_ref.valores["probabilidad1_tiempo"], rel=1e-9, abs=1e-12)
    # Reduccion N=3 contra la op. dedicada de tres niveles
    base3 = {"h11_J": -2e-19, "h22_J": 0.0, "h33_J": 1e-19,
             "h12_J": 5e-20, "h13_J": 2e-20, "h23_J": -3e-20,
             "amplitud1_inicial": 0.6, "amplitud2_inicial": 0.48,
             "amplitud3_inicial": 0.64, "tiempo_s": 2e-15}
    r3 = _calc("sistema_n_niveles_cuantico",
               {"hamiltoniano_J": [[-2e-19, 5e-20, 2e-20], [5e-20, 0.0, -3e-20], [2e-20, -3e-20, 1e-19]],
                "amplitudes_iniciales": [0.6, 0.48, 0.64], "tiempo_s": 2e-15})
    r3_ref = _calc("sistema_tres_niveles_cuantico", base3)
    assert r3.ok and r3_ref.ok
    for i in (1, 2, 3):
        assert r3.valores[f"energia_nivel{i}_J"] == pytest.approx(
            r3_ref.valores[f"energia_nivel{i}_J"], rel=1e-12, abs=1e-31)
        assert r3.valores[f"probabilidad{i}_tiempo"] == pytest.approx(
            r3_ref.valores[f"probabilidad{i}_tiempo"], rel=1e-9, abs=1e-12)
    # N=4: amplitudes contra la serie de Taylor de exp(-iHt/hbar) en el test
    H4 = [[-2e-19, 5e-20, 2e-20, 0.0], [5e-20, 0.0, -3e-20, 1e-20],
          [2e-20, -3e-20, 1e-19, 4e-20], [0.0, 1e-20, 4e-20, 5e-20]]
    amps0 = [0.5, 0.5, 0.5, 0.5]
    t4 = 2e-15
    r4 = _calc("sistema_n_niveles_cuantico",
               {"hamiltoniano_J": H4, "amplitudes_iniciales": amps0, "tiempo_s": t4})
    assert r4.ok
    M = [[-1j * H4[i][j] * t4 / hbar for j in range(4)] for i in range(4)]
    E = [[1.0 + 0j if i == j else 0j for j in range(4)] for i in range(4)]
    term = [[1.0 + 0j if i == j else 0j for j in range(4)] for i in range(4)]
    for k in range(1, 80):
        term = [[sum(term[i][mm] * M[mm][j] for mm in range(4)) / k
                 for j in range(4)] for i in range(4)]
        for i in range(4):
            for j in range(4):
                E[i][j] += term[i][j]
    for i in range(4):
        c_esp = sum(E[i][j] * amps0[j] for j in range(4))
        assert r4.valores[f"amplitud{i + 1}_real_tiempo"] == pytest.approx(
            c_esp.real, rel=1e-9, abs=1e-12)
        assert r4.valores[f"amplitud{i + 1}_imaginaria_tiempo"] == pytest.approx(
            c_esp.imag, rel=1e-9, abs=1e-12)
    evals4 = [r4.valores[f"energia_nivel{i}_J"] for i in (1, 2, 3, 4)]
    assert evals4 == sorted(evals4)
    assert sum(evals4) == pytest.approx(-2e-19 + 0.0 + 1e-19 + 5e-20, rel=1e-12, abs=1e-31)
    assert sum(r4.valores[f"probabilidad{i}_tiempo"] for i in (1, 2, 3, 4)) == pytest.approx(1.0, abs=1e-12)
    with pytest.raises(Exception):
        _calc("sistema_n_niveles_cuantico",
              {"hamiltoniano_J": [[0.0, 1e-19], [0.0, 0.0]],
               "amplitudes_iniciales": [0.6, 0.8], "tiempo_s": 1e-15})
    with pytest.raises(Exception):
        _calc("sistema_n_niveles_cuantico",
              {"hamiltoniano_J": [[0.0, 0.0]], "amplitudes_iniciales": [1.0],
               "tiempo_s": 1e-15})
    with pytest.raises(Exception):
        _calc("sistema_n_niveles_cuantico",
              {"hamiltoniano_J": H4, "amplitudes_iniciales": [0.5, 0.5, 0.5],
               "tiempo_s": 1e-15})


def test_degeneracion_hidrogenoide_con_y_sin_espin():
    from academic_core.domain.circuits.mathlab.verify import VERIFIED
    for n_cu, sin_espin, con_espin in [(1, 1, 2), (2, 4, 8), (3, 9, 18), (5, 25, 50)]:
        r = _calc("degeneracion_sistema_cuantico",
                  {"sistema": "hidrogenoide", "n_principal": n_cu})
        assert r.ok and r.sello.verdict == "solo_numerico"
        assert r.valores["degeneracion"] == float(sin_espin)
        assert r.valores["degeneracion_enumerada"] == float(sin_espin)
        r2 = _calc("degeneracion_sistema_cuantico",
                   {"sistema": "hidrogenoide_con_espin", "n_principal": n_cu})
        assert r2.ok and r2.sello.verdict == "solo_numerico"
        assert r2.valores["degeneracion"] == float(con_espin)
        assert r2.valores["degeneracion_enumerada"] == float(con_espin)


def test_degeneracion_oscilador_rotor_caja():
    for orden_n, esperada in [(0, 1), (1, 3), (2, 6), (4, 15), (5, 21)]:
        r = _calc("degeneracion_sistema_cuantico",
                  {"sistema": "oscilador_3d_isotropo", "orden_total_N": orden_n})
        assert r.ok
        assert r.valores["degeneracion"] == float(esperada)
        assert r.valores["degeneracion_enumerada"] == float(esperada)
    for l_cu, esperada in [(0, 1), (1, 3), (2, 5), (4, 9)]:
        r = _calc("degeneracion_sistema_cuantico",
                  {"sistema": "rotor_rigido", "l": l_cu})
        assert r.ok
        assert r.valores["degeneracion"] == float(esperada)
        assert r.valores["degeneracion_enumerada"] == float(esperada)
    for (nx_c, ny_c, nz_c), esperada in [((1, 1, 1), 1), ((2, 2, 1), 3),
                                        ((1, 2, 3), 6), ((3, 3, 3), 4)]:  # 27 = 3²+3²+3² = 5²+1²+1²
        r = _calc("degeneracion_sistema_cuantico",
                  {"sistema": "caja_3d_cubica", "nx": nx_c, "ny": ny_c, "nz": nz_c})
        assert r.ok
        assert r.valores["degeneracion"] == float(esperada)
        assert r.valores["degeneracion_enumerada"] == float(esperada)


def test_degeneracion_cruzada_con_la_op_del_rotor():
    # Oraculo cruzado entre operaciones: la op del rotor (con su momento de
    # inercia) y la unificada coinciden en la degeneracion del nivel l=3.
    r_rotor = _calc("rotor_rigido_energetico",
                    {"momento_inercia_kg_m2": 1e-47, "l": 3})
    r_deg = _calc("degeneracion_sistema_cuantico",
                  {"sistema": "rotor_rigido", "l": 3})
    assert r_rotor.ok and r_deg.ok
    assert r_deg.valores["degeneracion"] == r_rotor.valores["degeneracion"] == 7.0


def test_degeneracion_entradas_invalidas():
    with pytest.raises(Exception):
        _calc("degeneracion_sistema_cuantico", {"sistema": "anillo"})
    with pytest.raises(Exception):
        _calc("degeneracion_sistema_cuantico",
              {"sistema": "hidrogenoide", "n_principal": 0})
    with pytest.raises(Exception):
        _calc("degeneracion_sistema_cuantico",
              {"sistema": "hidrogenoide", "n_principal": 2.5})
    with pytest.raises(Exception):
        _calc("degeneracion_sistema_cuantico",
              {"sistema": "oscilador_3d_isotropo", "orden_total_N": -1})
    with pytest.raises(Exception):
        _calc("degeneracion_sistema_cuantico", {"sistema": "rotor_rigido", "l": -1})
    with pytest.raises(Exception):
        _calc("degeneracion_sistema_cuantico",
              {"sistema": "caja_3d_cubica", "nx": 0, "ny": 1, "nz": 1})
    with pytest.raises(Exception):
        _calc("degeneracion_sistema_cuantico", {"n_principal": 3})
