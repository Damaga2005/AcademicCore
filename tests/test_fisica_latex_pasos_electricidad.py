# SPDX-License-Identifier: MIT
"""Fase 2, tanda Física-B1: electrostática, capacidad y corriente continua llevan LaTeX.

Por la entrada pública (``physics.calculadoras.calcular``) sobre un corpus fijo: las
muestras canónicas de las operaciones de ``electrostatica.py``, ``capacitat.py`` y
``corrent_continu.py`` más entradas que recorren las demás ramas (``EXTRA``).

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

FICHEROS = ("electrostatica.py", "capacitat.py", "corrent_continu.py")
N_REGLAS = 32  # + multipolos_cargas_puntuales (§9.190) + singularidades_campos_electrostaticos (§9.194) + resistencia.desde_referencia (§9.441)

OPERACIONES = tuple(op for op, fn in C.OPERACIONES.items()
                    if fn.__module__.rsplit(".", 1)[-1] in {f[:-3] for f in FICHEROS})

#: entradas que recorren las ramas que las muestras no tocan
EXTRA: list[tuple[str, dict]] = [
    ("resistencia_geometria_temperatura", {"R0_Ohm": 0.350, "alpha": 4.5e-3, "T": 2850.0, "T0": 20.0}),
    # cambio de base: las 9 combinaciones relevantes de origen y destino
    *[("canvi_base_cilindriques_esferiques",
       {"sistema_origen": o, "sistema_destino": d, "vector": [1.0, -2.0, 0.5], "posicion": p})
      for o, p in (("cartesiana", [1.0, 2.0, 2.0]), ("cilindrica", [2.0, 0.7, 1.5]), ("esferica", [3.0, 1.1, 0.4]))
      for d in ("cartesiana", "cilindrica", "esferica")],
    ("dipol_electric_eixos", {"Q": 2e-9, "a": 0.05, "punto": [0.0, 0.0, 0.02]}),
    ("dipol_electric_eixos", {"Q": 2e-9, "a": 0.05, "punto": [0.0, 0.0, -0.4]}),
    ("dipol_electric_eixos", {"Q": 2e-9, "a": 0.05, "punto": [0.3, 0.0, 0.0]}),
    ("dipol_electric_eixos", {"Q": 2e-9, "a": 0.05, "punto": [0.3, 0.2, 0.5]}),
    ("potencial_sistema_carregues_puntuals", {"cargas": [{"q": 3e-9, "pos": [0.0, 0.0, 0.0]},
                                                          {"q": -2e-9, "pos": [0.1, 0.0, 0.0]},
                                                          {"q": 1e-9, "pos": [0.0, 0.1, 0.05]}],
                                              "punto": [0.05, 0.05, 0.0]}),
    *[("potencial_distribucions_continues_canoniques", e) for e in (
        {"geometria": "disc", "distancia": 0.05, "radio": 0.1, "Q": 1e-08},
        {"geometria": "disc", "distancia": -0.05, "radio": 0.1, "Q": 1e-08},
        {"geometria": "disc", "distancia": 0.0, "radio": 0.1, "Q": 1e-08},
        {"geometria": "pla_infinit", "distancia": 0.2, "V0": 100.0, "sigma": 1e-08},
        {"geometria": "pla_infinit", "distancia": -0.2, "sigma": 1e-08, "V0": 0.0},
        {"geometria": "escorca_esferica", "distancia": 0.2, "radio": 0.1, "Q": 6e-06},
        {"geometria": "escorca_esferica", "distancia": 0.05, "radio": 0.1, "Q": 6e-06},
        {"geometria": "esfera_uniforme", "distancia": 0.2, "radio": 0.1, "Q": 6e-06},
        {"geometria": "esfera_uniforme", "distancia": 0.05, "radio": 0.1, "Q": 6e-06},
        {"geometria": "linia_infinita", "distancia": 0.5, "lambda": 1.5e-06, "R_ref": 2.5},
    )],
    *[("capacitat_geometries_fonamentals", e) for e in (
        {"tipo": "cilindric", "L": 2.0, "R1": 0.002, "R2": 0.005},
        {"tipo": "esferic", "R1": 0.10, "R2": 0.105},
        {"tipo": "esfera_aillada", "R": 0.1},
    )],
    ("energia_densitat_i_forca_condensador", {"area": 0.0196, "d0": 0.002, "v0": 12.0, "d_final": 0.0035,
                                              "regimen": "connectat"}),
    ("associacio_condensadors_circuits", {"conexion": "serie", "capacidades_uF": [6.0, 12.0, 4.0], "V_total": 12.0}),
    ("reconnexio_condensadors_dissipacio", {"C1_uF": 6.0, "C2_uF": 12.0, "Q1_uC": 48.0, "Q2_uC": 24.0,
                                            "polaridad_invertida": True}),
    ("condensador_amb_dielectric_polaritzacio", {"regimen": "bateria_connectada", "C0_pF": 88.5, "V0": 12.0,
                                                 "kappa": 3.0,
                                                 "area_m2": 0.01,
                                                 "d_m": 0.001}),
    ("indicador_capacitiu_combustible", {"kappa": 2.0, "C_medida_pF": 110.0, "C_mitad_pF": 75.0}),
    ("velocitat_deriva_densitat_corrent", {"I": 2.0, "radi": 1e-3, "n": 8.47e+28, "q": 1.602176634e-19, "L": 1.0}),
    ("resistencia_geometria_temperatura", {"geometria": "esferica_radial", "R1": 0.01, "R2": 0.04, "T": 50.0, "T0": 20.0, "alpha": 0.00393, "rho0": 1.7e-08, "I": 0.0}),
    ("resistencia_geometria_temperatura", {"geometria": "cilindrica_radial", "R1": 0.01, "R2": 0.04, "h": 0.5, "T": 20.0, "T0": 20.0, "alpha": 0.00393, "rho0": 1.7e-08, "I": 0.0}),
    ("associacio_resistencies_xarxes", {"mode": "serie", "resistencies": [4.0, 6.0, 10.0], "V": 12.0}),
    ("associacio_resistencies_xarxes", {"mode": "divisor_tensio", "Vin": 12.0, "R1": 1e4, "R2": 2e4, "RL": 5e4}),
    ("associacio_resistencies_xarxes", {"mode": "divisor_tensio", "Vin": 12.0, "R1": 1e4, "R2": 2e4}),
    ("associacio_resistencies_xarxes", {"mode": "escala_infinita", "R1": 10.0, "R2": 20.0}),
    ("transitori_circuit_rc_carrega_descarrega", {"mode": "descarrega", "R": 1000.0, "C": 1e-6, "V0": 24.0,
                                                  "t": 5e-4}),
    ("adaptacio_galvanometre_amperimetre_voltimetre", {"tipus": "voltimetre", "Rg": 50.0, "Ifs": 50e-6,
                                                       "escala_max": 10.0}),
    # I_max cerca de I_g: el «− I_g» del shunt pesa (con la muestra, 0,05 %, no se ve)
    ("adaptacio_galvanometre_amperimetre_voltimetre", {"tipus": "amperimetre", "Rg": 50.0, "Ifs": 50e-6,
                                                       "escala_max": 2e-4}),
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
    print(f"oráculo Física-B1: {comprobadas} líneas comprobadas"
          f" ({cancelacion} trozos sensibles al redondeo)")
    assert not falsos, "\n".join(falsos[:15])
    assert comprobadas >= 100, comprobadas
