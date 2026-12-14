# SPDX-License-Identifier: MIT
"""Tanda D5: termodinámica, transferencia de calor y física estadística sin valores por defecto.

Ámbito: los 3 ficheros de ``MODULOS``: 18 operaciones.

1. Puerta estática (AST): ningún ``.get(clave, valor)`` en esos ficheros.
2. Todas sus operaciones tienen muestra completa; las variantes recorren las ramas que la muestra no toca.
3. Ablación: quitar cualquier clave (también las de los elementos de una lista, como
   ``capas[1].espesor``) hace fallar el cálculo, salvo los opcionales declarados en ``OPCIONALES``.
4. Selectores cerrados y booleanos obligatorios (``en_kelvin``, ``expansion_libre``).
5. Ramas que fijaban un valor (cuerpo humano en Wien, N1 = 1e10, madera de 30 cm, aire…) piden el dato.
6. Regresiones con valores esperados de fórmulas cerradas escritas aquí (no del motor).
"""

from __future__ import annotations

import ast
import math
from pathlib import Path

import pytest

from academic_core.domain.circuits.physics import calculadoras as C
from academic_core.domain.circuits.physics import muestras as M
from academic_core.errors import UnsupportedError, ValidationError

RAIZ = Path(__file__).resolve().parents[1] / "src/academic_core/domain/circuits/physics"
MODULOS = ("termodinamica", "transferencia_calor", "estadistica_termica")
R = 8.31446261815324
K_B = 1.380649e-23
EV = 1.602176634e-19

VARIANTES = {
    "equilibrio_termico_contacto": [
        {"cuerpos": [{"nombre": "agua", "C": 4186.0, "T": 293.15}, {"C": 900.0, "T": 373.15}]},
    ],
    "conduccion_termica_fourier": [
        {"S": 10.0, "delta_T": 20.0, "capas": [{"espesor": 0.1, "conductividad": 0.5},
                                               {"espesor": 0.05, "conductividad": 0.04}]},
    ],
    "radiacion_stefan_boltzmann": [{"T_H": 400.0, "T_C": 300.0, "en_kelvin": True, "emisividad": 0.8, "A": 1.5}],
    "ley_desplazamiento_wien": [{"lambda_max": 1.0e-5}],
    "gas_ideal_estado": [{"p": 1.0e5, "n": 1.0, "T": 300.0, "M_mol": 0.029}],
    "equiparticion_energia_gas": [{"tipo": "general", "grados_libertad": 7, "n": 2.0, "T": 300.0}],
    "proceso_termodinamico": [
        {"proceso": "isocoro", "n": 1.0, "p1": 1.0e5, "V1": 0.024, "grados_libertad": 3, "p2": 2.0e5},
        {"proceso": "isobaro", "n": 1.0, "p1": 1.0e5, "V1": 0.024, "grados_libertad": 5, "V2": 0.036},
        {"proceso": "adiabatico", "n": 1.0, "p1": 1.0e5, "V1": 0.024, "grados_libertad": 5, "V2": 0.048},
        {"proceso": "politropico", "n": 1.0, "p1": 1.0e5, "V1": 0.024, "grados_libertad": 5, "V2": 0.048,
         "indice_politropico": 1.3},
    ],
    "variacion_entropia_gas_ideal": [
        {"expansion_libre": True, "n": 1.0, "V1": 1.0, "V2": 2.0},
        {"expansion_libre": False, "n": 1.0, "T1": 300.0, "p1": 1.0e5, "T2": 400.0, "p2": 2.0e5, "Cv": 20.8},
    ],
    "entropia_boltzmann": [
        {"modo": "expansion_volumen", "N": 1.0e23, "V1": 1.0, "V2": 3.0},
        {"modo": "microestados", "Omega": 1.0e20},
        {"modo": "particion_dos_estados", "N": 100, "n1": 30},
    ],
    "distribucion_maxwell_boltzmann_velocidades": [
        {"en_kelvin": True, "T": 300.0, "M_mol": 0.028, "v_min": 0.0, "v_max": 500.0},
    ],
    "distribucion_maxwell_boltzmann_energias": [{"T": 300.0, "U0_J": 8.0e-21}],
    "niveles_poblacion_boltzmann": [
        {"en_kelvin": False, "T": 25.0, "delta_E_J": 4.0e-20, "g1": 1.0, "g2": 3.0, "N_total": 1.0e12},
    ],
}

#: claves que pueden faltar sin que el motor invente nada (motivo de cada una)
OPCIONALES = {
    ("equilibrio_termico_contacto", "cuerpos[0].nombre"): "etiqueta del cuerpo, no un dato (sin ella: cuerpo_1)",
    ("gas_ideal_estado", "M_mol"): "solo añade la densidad (antes se suponía aire seco)",
    ("distribucion_maxwell_boltzmann_velocidades", "v"): "solo añade f(v) en ese punto",
    ("niveles_poblacion_boltzmann", "N1"): "solo añade las poblaciones absolutas (antes N1 = 1e10)",
    ("niveles_poblacion_boltzmann", "N_total"): "ídem",
}


def _calc(op, entrada):
    return C.calcular({"operacion": op, "entrada": entrada})


def _ops():
    return [op for op, fn in C.OPERACIONES.items() if fn.__module__.rsplit(".", 1)[-1] in MODULOS]


def _sin(entrada, *claves, **extra):
    return {k: v for k, v in entrada.items() if k not in claves} | extra


# --- 1. puerta estática ------------------------------------------------------------------

def test_termo_no_tiene_get_con_valor_por_defecto():
    hallados = []
    for mod in MODULOS:
        for n in ast.walk(ast.parse((RAIZ / f"{mod}.py").read_text(encoding="utf-8"))):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "get" \
                    and len(n.args) >= 2:
                hallados.append(f"{mod}.py:{n.lineno}: {ast.unparse(n)[:80]}")
    assert hallados == []


# --- 2-3. muestras, variantes y ablación -------------------------------------------------------

def test_toda_operacion_tiene_muestra_y_las_variantes_calculan():
    ops = _ops()
    assert len(ops) == 19  # + balance_volumen_control_abierto (§9.193)
    for op in ops:
        _calc(op, M.MUESTRAS[op])
    for op, lista in VARIANTES.items():
        assert op in ops
        for e in lista:
            _calc(op, e)


def _supresiones(entrada):
    for k, v in entrada.items():
        yield k, {kk: vv for kk, vv in entrada.items() if kk != k}
        if isinstance(v, list):
            for i, el in enumerate(v):
                if isinstance(el, dict):
                    for sk in el:
                        nueva = [dict(x) for x in v]
                        del nueva[i][sk]
                        yield f"{k}[{i}].{sk}", entrada | {k: nueva}


def _entradas():
    for op in _ops():
        yield op, M.MUESTRAS[op]
        for e in VARIANTES.get(op, []):
            yield op, e


def test_ablacion_quitar_cualquier_dato_hace_fallar():
    sobreviven, total = [], 0
    for op, base in _entradas():
        for clave, entrada in _supresiones(base):
            total += 1
            try:
                _calc(op, entrada)
            except (ValidationError, UnsupportedError):
                continue
            if (op, clave) not in OPCIONALES:
                sobreviven.append((op, clave))
    assert sobreviven == []
    assert total >= 150, total


def test_los_opcionales_declarados_existen():
    claves = {(op, c) for op, e in _entradas() for c, _ in _supresiones(e)}
    for oc in OPCIONALES:
        assert oc in claves, oc


# --- 4. selectores cerrados y booleanos ----------------------------------------------------------

MODOS_DESCONOCIDOS = [
    ("equiparticion_energia_gas", VARIANTES["equiparticion_energia_gas"][0] | {"tipo": "xx"}),  # antes: f = 5
    ("proceso_termodinamico", M.MUESTRAS["proceso_termodinamico"] | {"proceso": "xx"}),
    ("entropia_boltzmann", {"modo": "xx"}),
    ("distribucion_maxwell_boltzmann_energias", {"T": 300.0, "U0": 0.05, "unidades_energia": "kcal"}),
]


@pytest.mark.parametrize(("op", "entrada"), MODOS_DESCONOCIDOS,
                         ids=[f"{e[0]}-{i}" for i, e in enumerate(MODOS_DESCONOCIDOS)])
def test_modo_desconocido_se_rechaza(op, entrada):
    with pytest.raises((ValidationError, UnsupportedError), match="no soportad|no reconocid"):
        _calc(op, entrada)


@pytest.mark.parametrize(("op", "clave"), [
    ("ciclo_carnot", "en_kelvin"), ("equilibrio_termico_contacto", "en_kelvin"),
    ("radiacion_stefan_boltzmann", "en_kelvin"), ("variacion_entropia_gas_ideal", "expansion_libre"),
    ("niveles_poblacion_boltzmann", "en_kelvin"),
])
def test_booleano_no_booleano_se_rechaza(op, clave):
    # antes: bool("no") era True y cualquier texto valía como sí
    with pytest.raises(ValidationError, match="true o false"):
        _calc(op, M.MUESTRAS[op] | {clave: "no"})


# --- 5. ramas que fijaban un valor ---------------------------------------------------------

SIN_DATO = [
    ("ley_desplazamiento_wien", {}, "«T» o «lambda_max»"),                         # antes: cuerpo humano
    ("conduccion_termica_fourier", {"S": 1.0, "delta_T": 1.0}, "«capas» o «espesor y conductividad»"),  # madera
    ("radiacion_stefan_boltzmann", _sin(M.MUESTRAS["radiacion_stefan_boltzmann"], "r", "l"), "«A» o «r y l"),
    ("distribucion_maxwell_boltzmann_energias", {"T": 300.0}, "«U0_eV» o «U0_J» o «U0 con unidades_energia»"),
    ("distribucion_maxwell_boltzmann_energias", {"T": 300.0, "U0": 0.05}, "«unidades_energia»"),  # antes: eV
    ("niveles_poblacion_boltzmann", _sin(M.MUESTRAS["niveles_poblacion_boltzmann"], "delta_E_eV"),
     "«delta_E_eV» o «delta_E_J»"),
    ("variacion_entropia_gas_ideal", _sin(M.MUESTRAS["variacion_entropia_gas_ideal"], "grados_libertad"),
     "«Cv» o «grados_libertad»"),
    ("entropia_boltzmann", _sin(M.MUESTRAS["entropia_boltzmann"], "n"), "«N» o «n»"),
    ("distribucion_maxwell_boltzmann_velocidades",
     _sin(VARIANTES["distribucion_maxwell_boltzmann_velocidades"][0], "v_max"), "v_min y v_max"),
]


@pytest.mark.parametrize(("op", "entrada", "mensaje"), SIN_DATO, ids=[f"{e[0]}-{i}" for i, e in enumerate(SIN_DATO)])
def test_sin_dato_se_pide_y_se_nombran_sus_formas(op, entrada, mensaje):
    with pytest.raises(ValidationError, match="MISSING_INPUT.*" + mensaje):
        _calc(op, entrada)


# --- 6. regresiones (valores esperados de fórmulas cerradas) -----------------------------------

def test_gas_ideal_sin_masa_molar_no_inventa_densidad():
    v = _calc("gas_ideal_estado", M.MUESTRAS["gas_ideal_estado"]).valores
    assert "densidad_kg_m3" not in v
    assert v["moles_n"] == pytest.approx(101325.0 * 0.024 / (R * 293.15), rel=1e-12)
    w = _calc("gas_ideal_estado", VARIANTES["gas_ideal_estado"][0]).valores
    assert w["densidad_kg_m3"] == pytest.approx(1.0e5 * 0.029 / (R * 300.0), rel=1e-12)


def test_poblaciones_sin_n1_no_se_inventan():
    v = _calc("niveles_poblacion_boltzmann", _sin(M.MUESTRAS["niveles_poblacion_boltzmann"], "N1")).valores
    assert "poblacion_inferior_N1" not in v
    assert v["razon_poblaciones_N2_N1"] == pytest.approx(math.exp(-0.5 * EV / (K_B * 350.0)), rel=1e-12)


def test_poblaciones_con_n_total_y_degeneraciones():
    v = _calc("niveles_poblacion_boltzmann", VARIANTES["niveles_poblacion_boltzmann"][0]).valores
    r = 3.0 * math.exp(-4.0e-20 / (K_B * 298.15))
    assert v["poblacion_inferior_N1"] == pytest.approx(1.0e12 / (1 + r), rel=1e-12)


def test_equiparticion_con_grados_de_libertad_dados():
    v = _calc("equiparticion_energia_gas", VARIANTES["equiparticion_energia_gas"][0]).valores
    assert any(x == pytest.approx(3.5 * R, rel=1e-12) for x in v.values() if isinstance(x, float))


def test_entropia_cp_por_mayer():
    # Cp no dada: Cp = Cv + R (relación de Mayer, no un default)
    e = VARIANTES["variacion_entropia_gas_ideal"][1]
    r = _calc("variacion_entropia_gas_ideal", e)
    assert r.sello.verdict == "verificado"  # los caminos (T,V), (T,p) y (p,V) solo coinciden con Cp = Cv + R
    v = r.valores
    ds_tp = (20.8 + R) * math.log(400 / 300) - R * math.log(2.0)
    assert any(x == pytest.approx(ds_tp, rel=1e-9) for x in v.values() if isinstance(x, float)), v


def test_equilibrio_con_nombres_repetidos_se_rechaza():
    with pytest.raises(ValidationError, match="repetido"):
        _calc("equilibrio_termico_contacto",
              {"cuerpos": [{"nombre": "a", "C": 1.0, "T": 300.0}, {"nombre": "a", "C": 1.0, "T": 310.0}]})


def test_equilibrio_lista_temperatura_media_ponderada():
    v = _calc("equilibrio_termico_contacto", VARIANTES["equilibrio_termico_contacto"][0]).valores
    t_eq = (4186.0 * 293.15 + 900.0 * 373.15) / (4186.0 + 900.0)
    assert any(x == pytest.approx(t_eq, rel=1e-12) for x in v.values() if isinstance(x, float))
