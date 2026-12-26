# SPDX-License-Identifier: MIT
"""Fase 2, tanda Física-B2: campo magnético, sus fuentes e inducción llevan LaTeX.

Por la entrada pública (``physics.calculadoras.calcular``) sobre un corpus fijo: las
muestras canónicas de las operaciones de ``camp_magnetic.py``,
``fonts_camp_magnetic.py`` y ``induccio_magnetica.py`` más entradas que recorren las demás ramas (``EXTRA``).

1. **Inventario cerrado**: las reglas de los ``traza.add`` de esos ficheros se leen
   del código; el corpus las emite **todas** y todas llevan ``latex``.
2. **KaTeX real** (node) acepta todos los LaTeX.
3. **Oráculo independiente** (``tests/fisica_latex_comun.py``): sympy evalúa cada
   fórmula con los números escritos y la compara con el resultado del motor.

Comprueba que la fórmula escrita, con los números escritos, da el número que
escribió el motor. No valida el motor contra soluciones oficiales (regla 11): gap
declarado en ``docs/specs/PASOS-LATEX-COBERTURA.md``.
"""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.physics import calculadoras as C
from academic_core.domain.circuits.physics import muestras as M
from tests.fisica_latex_comun import corpus, oraculo, reglas_de_fuente
from tests.test_mathlab_latex_expr import katex_errores

FICHEROS = ("camp_magnetic.py", "fonts_camp_magnetic.py", "induccio_magnetica.py")
N_REGLAS = 48

OPERACIONES = tuple(op for op, fn in C.OPERACIONES.items()
                    if fn.__module__.rsplit(".", 1)[-1] in {f[:-3] for f in FICHEROS})

#: entradas que recorren las ramas que las muestras no tocan
EXTRA: list[tuple[str, dict]] = [
    ("forca_lorentz_particula_i_fil", {"mode": "particula", "q": -1.6e-19, "v": 2e6, "B": 0.05, "theta_deg": 60.0}),
    ("forca_lorentz_particula_i_fil", {"mode": "fil", "I": 3.0, "L_vec": [0.2, 0.0, 0.1], "B_vec": [0.0, 0.05, 0.02]}),
    ("forca_lorentz_particula_i_fil", {"mode": "fil", "I": 3.0, "L": 0.003, "B": 0.02, "theta_deg": 30.0}),
    ("forca_lorentz_particula_i_fil", {"mode": "particula_con_masa", "q": -1.6e-19, "m_kg": 9.1e-31, "v_vec": [3e5, 1e5, 4e5], "B_vec": [0.0, 0.0, 0.02], "E_vec": [0.0, 300.0, 100.0]}),
    ("forca_lorentz_particula_i_fil", {"mode": "particula_con_masa", "q": -1.6e-19, "m_kg": 9.1e-31, "v_vec": [3e5, 1e5, 4e5], "B_vec": [0.0, 0.0, 0.02], "E_vec": [0.0, 0.0, 0.0]}),
    ("moviment_carrega_camp_magnetic", {"B": 0.4, "v": 8.05e6, "theta_deg": 60.0, "m": 1.67262192369e-27, "q": 1.602176634e-19}),
    ("experiment_thomson_relacio_qm", {"E": 3000.0, "B": 1.4e-4, "x1": 0.04, "x2": 0.30, "delta_y": 0.012}),
    ("moment_dipolar_magnetic_i_efecte_hall", {"mode": "efecte_hall", "VH": 2e-6, "I": 2.5, "B": 1.25, "gruix_t": 0.001, "amplada_w": 0.015, "q": 1.602176634e-19}),
    ("moment_dipolar_magnetic_i_efecte_hall", {"mode": "efecte_hall", "I": 2.5, "B": 1.25, "n": 5.85e28, "gruix_t": 0.001, "amplada_w": 0.015, "q": 1.602176634e-19}),
    ("biot_savart_carrega_i_element_corrent", {"mode": "carrega_mobil", "q": 4.5e-6, "v_vec": [3e3, 0.0, 1e3],
                                               "r_vec": [4.0, 3.0, 1.0]}),
    ("biot_savart_carrega_i_element_corrent", {"mode": "element_corrent", "I": 2.0, "dl_vec": [0.001, 0.0, 0.002],
                                               "r_vec": [3.0, 1.0, 0.5]}),
    ("espira_circular_i_bobina_helmholtz", {"R": 0.05, "I": 4.0, "N": 12.0, "z": 0.03, "helmholtz": False}),
    ("espira_circular_i_bobina_helmholtz", {"R": 0.05, "I": 4.0, "N": 12.0, "helmholtz": True, "z": 0.0}),
    ("camp_fil_rectilini_i_espira_poligonal", {"mode": "segment", "I": 5.0, "R": 0.05, "theta1_deg": -30.0,
                                               "theta2_deg": 60.0}),
    ("camp_fil_rectilini_i_espira_poligonal", {"mode": "fil_infinit", "I": 10.0, "R": 0.05}),
    ("camp_fil_rectilini_i_espira_poligonal", {"mode": "poligon_regular", "N": 6, "R": 0.05, "I": 1.0}),
    ("forca_entre_fils_paral_lels_i_balanca_corrent", {"mode": "balanca_corrent", "I": 15.0, "distancia": 0.0015,
                                                       "L": 0.5,
                                                       "g": 9.80665}),
    ("llei_ampere_geometries_simetriques", {"tipo": "fil_cilindric", "I": 10.0, "R": 0.02, "r": 0.05}),
    ("llei_ampere_geometries_simetriques", {"tipo": "toroide", "N": 1000.0, "I": 1.5, "a": 0.01, "b": 0.02,
                                            "r": 0.015}),
    ("llei_ampere_geometries_simetriques", {"tipo": "toroide", "N": 1000.0, "I": 1.5, "a": 0.01, "b": 0.02,
                                            "r": 0.03}),
    ("llei_ampere_geometries_simetriques", {"tipo": "lamina_plana", "js": 1000.0}),
    ("solenoide_camp_interior_i_extrems", {"N": 600.0, "L": 0.2, "R": 0.014, "I": 4.0, "z": 0.07}),
    # solenoide corto (R ~ L): con R << L el término 4R² apenas pesa y no se distingue
    ("solenoide_camp_interior_i_extrems", {"N": 200.0, "L": 0.05, "R": 0.04, "I": 2.0, "z": 0.01}),
    ("magnetisme_materia_susceptibilitat_curie", {"mode": "curie_paramagnetisme", "T": 300.0, "B_app": 1.0, "mu_atom": 9.2740100783e-24, "n_atom": 6.02e+28}),
    ("magnetisme_materia_susceptibilitat_curie", {"mode": "superconductor_meissner"}),
    ("llei_faraday_camp_induit_no_conservatiu", {"R_regio": 0.04, "dB_dt": 85.0, "r": 0.06, "N": 3.0}),
    ("generador_corrent_altern_i_bobina_giratoria", {"mode": "bobina_giratoria", "N": 40.0, "R_circuit": 16.0,
                                                     "angle_deg": 180.0, "B": 0.5, "radi": 0.03}),
    ("generador_corrent_altern_i_bobina_giratoria", {"mode": "bobina_giratoria", "N": 40.0, "R_circuit": 16.0,
                                                     "angle_deg": 90.0, "B": 0.5, "radi": 0.03}),
    # ángulo general: ΔΦ = NBA·(1 − cos θ) (con 90°/180° no se distingue del antiguo factor 1/2)
    ("generador_corrent_altern_i_bobina_giratoria", {"mode": "bobina_giratoria", "N": 40.0, "R_circuit": 16.0,
                                                     "angle_deg": 60.0, "B": 0.5, "area": 0.002}),
    ("autoinduccio_geometries_canoniques", {"tipo": "solenoide", "N": 100.0, "l": 0.1, "radi": 0.01, "Km": 200.0}),
    ("autoinduccio_geometries_canoniques", {"tipo": "toroide_rectangular", "N": 500.0, "a": 0.02, "b": 0.05,
                                            "H": 0.02}),
    ("autoinduccio_geometries_canoniques", {"tipo": "cable_coaxial", "r1": 0.001, "r2": 0.003}),
    ("energia_densitat_magnetica_inductor", {"B": 0.02, "E": 2.5e6, "volum": 0.001728}),
    ("transitori_circuit_rl_i_superconductivitat", {"mode": "transitori_rl", "tipus": "extincio", "L": 0.005,
                                                    "R": 15.0, "t": 0.0005, "I0": 2.0}),
    ("transitori_circuit_rl_i_superconductivitat", {"mode": "fluxo_superconductor", "n": 3}),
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
    assert len(formulas) >= 40
    assert katex_errores(formulas) == []


def test_oraculo_sustitucion_numerica(pasos):
    comprobadas, cancelacion, falsos = oraculo(pasos)
    print(f"oráculo Física-B2: {comprobadas} líneas comprobadas"
          f" ({cancelacion} trozos sensibles al redondeo)")
    assert not falsos, "\n".join(falsos[:15])
    assert comprobadas >= 100, comprobadas
