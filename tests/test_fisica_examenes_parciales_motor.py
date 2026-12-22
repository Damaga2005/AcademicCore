# SPDX-License-Identifier: MIT
"""Regla 11: qué tests de examen NO cuentan como «resueltos por el motor».

Análisis estático (AST) de los tests de examen de Física. Tres formas de que el test haga
parte del trabajo:

- ``sin_motor``: no llama al motor; comprueba cuentas escritas en el propio test.
- ``entrada_deducida``: pasa al motor un valor que el test ha calculado antes.
- ``salida_operada``: combina por aritmética lo que devuelve el motor (una conversión de
  unidades, con un número fijo como otro operando, no cuenta). Incluye comprobaciones de
  invariantes (R + T = 1) que no resuelven nada: hay que mirar cada caso.

Límite: es sintáctico. No detecta un número deducido a mano y escrito como literal, así que
un test fuera de la lista no queda por ello demostrado conforme.
"""

from __future__ import annotations

import ast
from pathlib import Path

TESTS = Path(__file__).parent
MARCAS = ("exam", "eafo", "upc", "problem")


def _llamada_motor(n: ast.AST) -> bool:
    return isinstance(n, ast.Call) and getattr(n.func, "id", getattr(n.func, "attr", "")) in ("calcular", "_calc")


def _nombres(n: ast.AST) -> set[str]:
    return {x.id for x in ast.walk(n) if isinstance(x, ast.Name)}


def _es_numero(n: ast.AST) -> bool:
    return isinstance(n, ast.Constant) and isinstance(n.value, (int, float))


def clasificar(func: ast.FunctionDef) -> list[str]:
    llamadas = [n for n in ast.walk(func) if _llamada_motor(n)]
    if not llamadas:
        return ["sin_motor"]
    asignaciones = sorted((n for n in ast.walk(func) if isinstance(n, ast.Assign)), key=lambda n: n.lineno)
    calculados: set[str] = set()
    salidas: set[str] = set()
    for a in asignaciones:
        destinos = set().union(*(_nombres(t) for t in a.targets))
        if any(_llamada_motor(x) for x in ast.walk(a.value)) or _nombres(a.value) & salidas:
            salidas |= destinos
        elif any(isinstance(x, ast.BinOp) for x in ast.walk(a.value)) and not isinstance(a.value, ast.Dict):
            calculados |= destinos
    formas = []
    if any(_nombres(arg) & calculados for c in llamadas for arg in c.args):
        formas.append("entrada_deducida")
    if any(isinstance(b, ast.BinOp) and _nombres(b) & salidas and not _es_numero(b.left) and not _es_numero(b.right)
           for b in ast.walk(func)):
        formas.append("salida_operada")
    return formas


def inventario() -> dict[str, list[str]]:
    res = {}
    for f in sorted(TESTS.glob("test_physics_*.py")):
        if not any(m in f.name for m in MARCAS):
            continue
        for n in ast.parse(f.read_text(encoding="utf-8")).body:
            if isinstance(n, ast.FunctionDef) and n.name.startswith("test_") and "auditoria" not in n.name:
                formas = clasificar(n)
                if formas:
                    res[f"{f.stem.removeprefix('test_physics_')}::{n.name}"] = formas
    return res


PARCIALES: dict[str, list[str]] = {
    "examenes_finales_eafo::test_final_2022_01_19_p1_3_interferometria_costera_sigma_c": ["sin_motor"],
    "examenes_parciales_eafo::test_examen_2019_11_13_cuatro_polarizaciones": ["entrada_deducida"],
    "examenes_parciales_eafo::test_examen_2024_11_20_p2_pulso_gaussiano_3d": ["sin_motor"],
    "examenes_parciales_eafo::test_examen_2024_11_20_p3_onda_plana_transversal_polarizador": ["sin_motor"],
    "examenes_parciales_eafo::test_examen_2025_11_05_p1_pulso_liquido_fondo_absorbente": ["sin_motor"],
    "examenes_parciales_eafo::test_examen_2025_11_05_cuestiones_teoricas_conceptuales": ["sin_motor"],
    "examenes_reevaluaciones_eafo::test_reava_2020_p3_guia_rectangular_monomodo": ["entrada_deducida"],
    "examenes_reevaluaciones_eafo::test_reava_2024_p3_sustancia_viscosa_pulsos_sech_atenuacion": ["sin_motor"],
    "examens_upc_emg::test_parcial_2025_p1_segment_semicircular_sin_theta_4": ["salida_operada"],
    "examens_upc_emg::test_parcial_2025_p3_placa_conductora_intermitja": ["salida_operada"],
    "examens_upc_emg::test_final_2024_p2_condensador_dues_capes_dielectriques": ["salida_operada"],
    "examens_upc_emg::test_final_2024_p4_solenoide_espira_giratoria": ["salida_operada"],
    "incidencia_guies_examenes::test_examen_reava_junio_2020_monomodo_i_modos": ["entrada_deducida"],
    "medis_amb_perdues_examenes::test_problema_3_semiespacio_dielectrico_disipacion": ["entrada_deducida"],
    "medis_amb_perdues_examenes::test_problema_7_radar_pulsat_antartida": ["salida_operada"],
    "motores_resuelven_examenes::test_examen_esfera_rho_no_uniforme_con_motor_general": ["entrada_deducida"],
    "polaritzacio_examenes_upc::test_p1_3_7_eliptica_oblicua_axial_ratio": ["entrada_deducida"],
    "problemes_electromagnetisme_net::test_m_net_cap1_p13_anell_carregat_eix": ["entrada_deducida"],
    "problemes_electromagnetisme_net::test_m_net_cap1_p42_esfera_rho_lineal_energia": ["entrada_deducida"],
    "problemes_electromagnetisme_net::test_m_net_cap1_p48_condensador_placa_intermitja": ["salida_operada"],
    "problemes_electromagnetisme_net::test_m_net_cap6_p02_condensador_multicapa": ["salida_operada"],
}

def test_el_catalogo_de_parciales_es_exacto():
    """Falla si aparece un test nuevo que hace el trabajo, o si uno se arregla y no se retira."""
    assert inventario() == PARCIALES
