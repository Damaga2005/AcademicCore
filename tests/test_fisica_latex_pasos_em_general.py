# SPDX-License-Identifier: MIT
"""Fase 2, tanda Física-B3: electromagnetismo canónico, motor general y medios materiales llevan LaTeX.

Por la entrada pública (``physics.calculadoras.calcular``) sobre un corpus fijo: las
muestras canónicas de las operaciones de ``electromagnetisme_canonico.py``,
``electromagnetisme_motor.py`` y ``medis_dielectrics_magnetics.py`` más entradas que recorren las demás ramas (``EXTRA``).

1. **Inventario cerrado**: las reglas de los ``traza.add`` de esos ficheros se leen
   del código; el corpus las emite **todas** y todas llevan ``latex``.
2. **KaTeX real** (node) acepta todos los LaTeX.
3. **Oráculo independiente** (``tests/fisica_latex_comun.py``): sympy evalúa cada
   fórmula con los números escritos y la compara con el resultado del motor.

Comprueba que la fórmula escrita, con los números escritos, da el número que
escribió el motor. Los resultados que el motor obtiene por cuadratura (Simpson) se
escriben como dato («≈ valor»), sin fórmula cerrada, y no cuentan como comprobados.
No valida el motor contra soluciones oficiales (regla 11): gap
declarado en ``docs/specs/PASOS-LATEX-COBERTURA.md``.
"""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.physics import calculadoras as C
from academic_core.domain.circuits.physics import muestras as M
from tests.fisica_latex_comun import corpus, oraculo, reglas_de_fuente
from tests.test_mathlab_latex_expr import katex_errores

FICHEROS = ("electromagnetisme_canonico.py", "electromagnetisme_motor.py", "medis_dielectrics_magnetics.py")
N_REGLAS = 28

OPERACIONES = tuple(op for op, fn in C.OPERACIONES.items()
                    if fn.__module__.rsplit(".", 1)[-1] in {f[:-3] for f in FICHEROS})

#: entradas que recorren las ramas que las muestras no tocan
EXTRA: list[tuple[str, dict]] = [
    ("calculadora_electromagnetisme_canonico_pau", {"modo": "cargas_puntuales", "punto_eval": [0.1, 0.05, 0.0],
                                                    "cargas": [{"q_C": 2e-9, "pos": [0.0, 0.0, 0.0]},
                                                               {"q_C": -1e-9, "pos": [0.2, 0.0, 0.0]}],
                                                    "Ke": 8987551792.3}),
    ("calculadora_electromagnetisme_canonico_pau", {"modo": "lorentz", "q_C": 1.6e-19, "m_kg": 1.67e-27, "v_m_s": 2e5,
                                                    "B_T": 0.1}),
    ("calculadora_electromagnetisme_canonico_pau", {"modo": "hilos_corrientes", "I1_A": 10.0, "I2_A": 5.0,
                                                    "distancia_d_m": 0.05,
                                                    "mismo_sentido": True}),
    ("calculadora_electromagnetisme_canonico_pau", {"modo": "induccion", "submodo": "barra_movil", "B_T": 0.5, "L_m": 0.2,
                                                    "v_m_s": 5.0, "R_ohm": 2.0}),
    ("calculadora_electromagnetisme_canonico_pau", {"modo": "induccion", "submodo": "espira", "num_espiras_N": 100,
                                                    "B_T": 0.2, "area_espira_S_m2": 0.01, "frecuencia_hz": 50.0}),
    ("calculadora_electrostatica_continua_simetries", {"simetria": "cilindrica", "radio_exterior_m": 0.1, "n": 1.0,
                                                       "rho_0": 1e-6, "r_eval_m": 0.05, "longitud_L_m": 2.0,
                                                       "R1": 0.0}),
    ("calculadora_electrostatica_continua_simetries", {"simetria": "plana", "radio_exterior_m": 0.1, "n": 0.0,
                                                       "rho_0": 1e-6, "r_eval_m": 0.05,
                                                       "R1": 0.0,
                                                       "area_m2": 1.0,
                                                       "longitud_L_m": 1.0}),
    ("calculadora_electrostatica_continua_simetries", {"simetria": "esferica", "radio_exterior_m": 0.1, "n": 2.0,
                                                       "rho_0": 1e-5, "r_eval_m": 0.2, "delta_v_punts": [0.05, 0.1],
                                                       "R1": 0.0}),
    ("calculadora_electrostatica_continua_simetries", {"geometria": "superficial", "R": 0.05, "H": 0.2, "n": 1.0,
                                                       "a": 1e-6}),
    ("calculadora_electrostatica_continua_simetries", {"geometria": "superficial", "R": 0.05, "H": 0.2,
                                                       "sigma_0": 2e-6,
                                                       "n": 0.0}),
    ("calculadora_conductors_i_capacitat_general", {"radios_m": [0.02, 0.05, 0.06], "carga_Q1_C": 1e-8,
                                                    "carga_Q2_C": 3e-8, "accion_tierra": "tierra_exterior"}),
    ("calculadora_conductors_i_capacitat_general", {"radios_m": [0.02, 0.05, 0.06], "carga_Q1_C": 1e-8,
                                                    "carga_Q2_C": 3e-8, "accion_tierra": "aislados"}),
    ("calculadora_magnetostatica_corrents_general", {"tipo": "hilo_espira", "I1": 10.0, "dI_dt_A_s": 5.0, "a": 0.02,
                                                     "b": 0.05, "c": 0.1, "I2": 1.0}),
    ("calculadora_induccio_i_acoblament_general", {"tipo": "espira_giratoria_solenoide", "n_espiras_por_metro": 1000.0,
                                                   "I_solenoide_A": 2.0, "dI_dt_A_s": 3.0, "area_espira_m2": 0.01,
                                                   "N_vueltas_espira": 5, "alpha_deg": 30.0,
                                                   "L": 1.0,
                                                   "omega": 314.1592653589793,
                                                   "resistencia_espira_Ohm": 5.0}),
    ("calculadora_poynting_i_medis_general", {"tipo": "onda_plana", "B0": 1e-6, "eps_r": 2.0, "mu_r": 1.0, "omega": 62831853.071795866}),
    # RL y bimetálico: emiten paso desde la tanda D1 (antes no emitían ninguno)
    ("calculadora_induccio_i_acoblament_general", {"tipo": "transitorio_rl", "fem_V": 12.0, "resistencia_Ohm": 6.0,
                                                   "autoinductancia_H": 0.03, "tiempo_s": 0.004, "I_inicial_A": 0.5}),
    ("calculadora_poynting_i_medis_general", {"tipo": "bimetal", "R1_m": 0.002, "R2_m": 0.004, "sigma1_S_m": 5.8e7,
                                              "sigma2_S_m": 3.5e7, "longitud_m": 2.0, "corriente_total_A": 100.0}),
    ("calculadora_poynting_i_medis_general", {"tipo": "onda_plana", "B0": 1e-6, "E0": 250.0, "omega": 62831853.071795866, "eps_r": 1.0, "mu_r": 1.0}),
    ("calculadora_distribucio_lineal_general", {"mode": "varetes_u", "l": 0.1, "Q": 1e-7, "carga_prueba_q": 0.0}),
    ("calculadora_distribucio_lineal_general", {"mode": "anell_eix", "R": 0.05, "x": 0.02, "Q": 2e-9}),
    ("calculadora_distribucio_lineal_general", {"mode": "arc_uniform", "R": 0.05, "Q": 1e-9, "theta_1": -1.0, "theta_2": 1.0}),
    ("condensador_multicapa_dielectrics", {"A": 0.01, "capes": [{"d": 0.001, "eps_r": 2.0}, {"d": 0.002, "eps_r": 5.0},
                                                                {"d": 0.001, "eps_r": 3.0}], "V": 100.0}),
    ("condensador_amb_placa_conductora_intermitja", {"L": 0.1, "d": 0.001, "t": 0.0005, "V0": 100.0,
                                                     "mode": "connectat",
                                                     "x": 0.1}),
    ("conductor_bimetal_lic_coaxial_paral_lel", {"mode": "serie", "l": 2.0, "R1": 3e-4, "R2": 2e-4, "sigma": 6e7,
                                                 "I": 1.0}),
    ("cable_coaxial_energia_magnetica_densitat", {"a": 0.01, "b": 0.03, "I": 10.0, "L": 1.0, "tipus_interior": "buit"}),
]


@pytest.fixture(scope="module")
def pasos():
    return corpus([(op, M.MUESTRAS[op]) for op in OPERACIONES] + EXTRA)


@pytest.fixture(scope="module")
def reglas():
    r = reglas_de_fuente(FICHEROS)
    assert len(r) == N_REGLAS, sorted(r)
    return r


def test_el_corpus_recorre_todas_las_reglas(pasos, reglas):
    emitidas = {p.rule for _, _, p in pasos}
    assert reglas - emitidas == set(), f"reglas sin recorrer: {sorted(reglas - emitidas)}"


def test_todo_paso_lleva_latex(pasos, reglas):
    faltan = sorted({(op, p.rule) for op, _, p in pasos if p.rule in reglas and not p.latex})
    assert not faltan, faltan


def test_katex_acepta_los_latex(pasos):
    formulas = sorted({p.latex for _, _, p in pasos if p.latex})
    assert len(formulas) >= 30
    assert katex_errores(formulas) == []


def test_oraculo_sustitucion_numerica(pasos):
    comprobadas, cancelacion, falsos = oraculo(pasos)
    print(f"oráculo Física-B3: {comprobadas} líneas comprobadas"
          f" ({cancelacion} trozos sensibles al redondeo)")
    assert not falsos, "\n".join(falsos[:15])
    assert comprobadas >= 80, comprobadas
