# SPDX-License-Identifier: MIT
"""Tanda D2: electromagnetismo sin valores por defecto.

Ámbito: los 10 ficheros de ``EM`` (electrostática, capacidad, corriente continua, campo
magnético y sus fuentes, inducción, motor EM general, canónico PAU, medios y Maxwell) y las
operaciones de ``examens_upc_electromagnetisme`` que solo delegan en ellos.

1. Puertas estáticas (AST): ningún ``.get(clave, valor)`` en esos ficheros, y ningún fichero
   de Física tapa con una variable local los ayudantes de ``contrato`` (``req = ...`` hacía
   ``UnboundLocalError`` en toda la función).
2. Todas sus operaciones tienen muestra completa.
3. Ablación: quitar cualquier clave de cualquier entrada del corpus (muestras + ``EXTRA`` de
   los oráculos de Física-B1/B2/B3) hace fallar el cálculo, salvo los opcionales declarados en
   ``OPCIONALES`` (con su motivo: se deducen de la física o solo añaden un resultado).
4. Selectores cerrados: un modo/tipo desconocido se rechaza (antes caía en un modo por defecto).
5. Ramas que fijaban un valor (área, frecuencia, amplitud, intensidad, ángulo…) ahora piden
   el dato y nombran las formas de darlo.
6. Regresiones con valores esperados de fórmulas cerradas escritas aquí (no del motor).
"""

from __future__ import annotations

import ast
from conftest import arbol_ast
import math
from pathlib import Path

import pytest

from academic_core.domain.circuits.physics import calculadoras as C
from academic_core.domain.circuits.physics import muestras as M
from academic_core.domain.circuits.physics.contrato import num_en
from academic_core.errors import UnsupportedError, ValidationError
from tests.test_fisica_latex_pasos_electricidad import EXTRA as EXTRA_B1
from tests.test_fisica_latex_pasos_em_general import EXTRA as EXTRA_B3
from tests.test_fisica_latex_pasos_magnetismo import EXTRA as EXTRA_B2

RAIZ = Path(__file__).resolve().parents[1] / "src/academic_core/domain/circuits/physics"
EM = ("electrostatica", "capacitat", "corrent_continu", "camp_magnetic", "fonts_camp_magnetic",
      "induccio_magnetica", "electromagnetisme_canonico", "electromagnetisme_motor",
      "medis_dielectrics_magnetics", "maxwell_ones")
DELEGAN = ("examens_upc_electromagnetisme",)
AYUDANTES = {"req", "num", "num_en", "falta", "angulo_rad", "error", "unsupported"}

#: claves que pueden faltar sin que el motor invente nada (motivo de cada una)
OPCIONALES = {
    ("associacio_resistencies_xarxes", "RL"): "divisor de tensión: sin carga RL se calcula en vacío",
    ("calculadora_electrostatica_continua_simetries", "delta_v_punts"): "solo añade ΔV entre dos puntos",
    ("calculadora_poynting_i_medis_general", "E0"): "si falta, E0 = c_medio·B0 (relación de la onda plana)",
    ("ona_electromagnetica_propagacio_arbitraria", "E0"): "delega en el anterior: E0 = c_medio·B0",
    ("experiment_thomson_relacio_qm", "delta_y"): "sin Δy medido se predice Δy con la q y m dadas (otro cálculo)",
    ("condensador_amb_dielectric_polaritzacio", "d_m"): "la fijan C₀ y el área; si viene y no cuadra, se avisa",
    ("calculadora_induccio_i_acoblament_general", "L"): "con espiras por metro la longitud del solenoide no cuenta",
}
#: claves alternativas: si la entrada trae las dos, quitar una no debe fallar
ALTERNATIVAS = {
    ("condensador_multicapa_dielectrics", "Q"), ("condensador_multicapa_dielectrics", "V"),
}


def _calc(op, entrada):
    return C.calcular({"operacion": op, "entrada": entrada})


def _modulo(op):
    return C.OPERACIONES[op].__module__.rsplit(".", 1)[-1]


# --- 1. puertas estáticas ----------------------------------------------------------------

def test_em_no_tiene_get_con_valor_por_defecto():
    hallados = []
    for mod in EM:
        for n in ast.walk(arbol_ast((RAIZ / f"{mod}.py"))):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "get" \
                    and len(n.args) >= 2:
                hallados.append(f"{mod}.py:{n.lineno}: {ast.unparse(n)[:80]}")
    assert hallados == []


def test_ningun_fichero_tapa_los_ayudantes_de_contrato():
    tapados = []
    for f in sorted(RAIZ.glob("*.py")):
        arbol = arbol_ast(f)
        importados = {a.asname or a.name for n in ast.walk(arbol) if isinstance(n, ast.ImportFrom)
                      and (n.module or "").endswith("physics.contrato") for a in n.names}
        for n in ast.walk(arbol):
            nombre = (n.id if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)
                      else n.arg if isinstance(n, ast.arg) else None)
            if nombre in AYUDANTES & importados:
                tapados.append(f"{f.name}:{n.lineno}: {nombre}")
    assert tapados == []


# --- 2-3. muestras y ablación ---------------------------------------------------------------

def _corpus():
    ops = [op for op in C.OPERACIONES if _modulo(op) in EM + DELEGAN]
    casos = [(op, M.MUESTRAS[op]) for op in ops]
    casos += [(op, e) for op, e in EXTRA_B1 + EXTRA_B2 + EXTRA_B3 if op in ops]
    return ops, casos


def test_toda_operacion_em_tiene_muestra_completa():
    ops, _ = _corpus()
    assert len(ops) == 72  # 72 antes de mover ops a cw/guies/optica (§9.175); + multipolos_cargas_puntuales (§9.190) + singularidades_campos_electrostaticos (§9.194)
    for op in ops:
        _calc(op, M.MUESTRAS[op])


def test_ablacion_em_quitar_cualquier_dato_hace_fallar():
    _, casos = _corpus()
    sobreviven, supresiones = [], 0
    for op, entrada in casos:
        for k in entrada:
            supresiones += 1
            try:
                _calc(op, {kk: v for kk, v in entrada.items() if kk != k})
            except (ValidationError, UnsupportedError):
                continue
            if (op, k) not in OPCIONALES and (op, k) not in ALTERNATIVAS:
                sobreviven.append((op, k))
    assert sobreviven == []
    assert supresiones >= 780, supresiones


# --- 4. selectores cerrados -------------------------------------------------------------------

def _con(op, **cambios):
    return M.MUESTRAS[op] | cambios


MODOS_DESCONOCIDOS = [
    ("calculadora_electromagnetisme_canonico_pau", {"modo": "xx", "submodo": "barra_movil"}),
    ("calculadora_electromagnetisme_canonico_pau", {"modo": "induccion_faraday", "submodo": "xx"}),
    ("calculadora_electrostatica_continua_simetries", _con("calculadora_electrostatica_continua_simetries",
                                                           geometria="toroidal")),
    ("calculadora_conductors_i_capacitat_general", _con("calculadora_conductors_i_capacitat_general",
                                                        accion_tierra="xx")),
    ("calculadora_magnetostatica_corrents_general", {"tipo": "xx"}),
    ("calculadora_distribucio_lineal_general", _con("calculadora_distribucio_lineal_general", tipo="xx")),
    ("calculadora_distribucio_lineal_general", _con("calculadora_distribucio_lineal_general", tipo="arc_xx")),
    ("transitori_circuit_rl_i_superconductivitat", _con("transitori_circuit_rl_i_superconductivitat", tipus="xx")),
    ("condensador_amb_placa_conductora_intermitja", _con("condensador_amb_placa_conductora_intermitja", mode="xx")),
    ("conductor_bimetal_lic_coaxial_paral_lel", _con("conductor_bimetal_lic_coaxial_paral_lel", mode="xx")),
    ("pressio_radiacio_i_propulsio_fotonica", _con("pressio_radiacio_i_propulsio_fotonica", superficie="xx")),
]


@pytest.mark.parametrize(("op", "entrada"), MODOS_DESCONOCIDOS,
                         ids=[f"{e[0]}-{i}" for i, e in enumerate(MODOS_DESCONOCIDOS)])
def test_modo_desconocido_se_rechaza(op, entrada):
    with pytest.raises(ValidationError, match="no soportad"):
        _calc(op, entrada)


# --- 5. ramas que fijaban un valor ---------------------------------------------------------

def _sin(op, *claves, **extra):
    return {k: v for k, v in M.MUESTRAS[op].items() if k not in claves} | extra


SIN_DATO = [
    # antes: radio de 0,815 mm / sección de 2,08 mm² / radio de 2 cm / área de 5 cm²
    ("velocitat_deriva_densitat_corrent", _sin("velocitat_deriva_densitat_corrent", "area", "radi"),
     "«area» o «radi»"),
    ("autoinduccio_geometries_canoniques", {"tipo": "solenoide", "N": 100.0, "l": 0.1, "Km": 1.0},
     "«area» o «radi»"),
    ("moment_dipolar_magnetic_i_efecte_hall", {"mode": "dipol_espira", "N": 1.0, "I": 1.0}, "«area» o «radi» o «costat»"),
    # antes: E0 = 18 V/m y f = 100 MHz
    ("ona_electromagnetica_plana_relacions", {"polaritzacio": "lineal", "frequencia_Hz": 1e8}, "«E0» o «E_rms»"),
    ("ona_electromagnetica_plana_relacions", {"polaritzacio": "lineal", "E0": 10.0}, "«frequencia_Hz» o «longitud_ona_m»"),
    # antes: Q = 1 nC en el condensador multicapa
    ("condensador_multicapa_dielectrics", _sin("condensador_multicapa_dielectrics", "Q", "V"), "«Q» o «V»"),
    # antes: ángulo inicial 0 en la espira giratoria del solenoide
    ("solenoide_amb_espira_giratoria_acoblament", _sin("solenoide_amb_espira_giratoria_acoblament", "alpha_deg"),
     "«alpha_deg» o «tiempo_s»"),
    # antes: ρ0 = 1 µC/m³ en la distribución radial
    ("calculadora_electrostatica_continua_simetries",
     {"geometria": "esferica", "R2": 0.1, "R1": 0.0, "n": 2.0, "r_eval_m": 0.05}, "«rho_0» o «a» o «carga_total_Q»"),
    # antes: a = 1 µC/m en el arco (aunque llegase Q, se pedía «a» igualmente)
    ("calculadora_distribucio_lineal_general", _sin("calculadora_distribucio_lineal_general", "a"),
     "«a» o «lambda_0» o «lambda_val» o «Q»"),
    # antes: ω = 2π·50 Hz en el alternador PAU
    ("calculadora_electromagnetisme_canonico_pau",
     {"modo": "induccion_faraday", "submodo": "alternador", "num_espiras_N": 10, "B_T": 0.1,
      "area_espira_S_m2": 0.01}, "«omega_rad_s» o «frecuencia_hz»"),
    # antes: suponía un electrón al predecir la desviación de Thomson
    ("experiment_thomson_relacio_qm", _sin("experiment_thomson_relacio_qm", "q"), "«q»"),
    # antes: 13 coeficientes a 0 si faltaban
    ("calculadora_potencial_camp_3d_poisson",
     {"coeficientes": {"x2": 1.0}, "punto_evaluacion": [0.0, 0.0, 0.0], "a": 0.1}, "«x3» o «alpha»"),
]


@pytest.mark.parametrize(("op", "entrada", "mensaje"), SIN_DATO, ids=[f"{e[0]}-{i}" for i, e in enumerate(SIN_DATO)])
def test_sin_dato_se_pide_y_se_nombran_sus_formas(op, entrada, mensaje):
    with pytest.raises(ValidationError, match="MISSING_INPUT.*" + mensaje):
        _calc(op, entrada)


def test_num_en_busca_en_varios_dicts():
    assert num_en(({}, "x"), ({"y": 2}, "y")) == 2.0
    assert num_en(({"x": 1}, "x"), ({"y": 2}, "y")) == 1.0
    with pytest.raises(ValidationError, match="«x» o «y»"):
        num_en(({"x": None}, "x"), ({}, "y"))


# --- 6. regresiones (fórmulas cerradas) -----------------------------------------------------

def test_descarga_rc_deduce_q0_de_c_por_v0():
    R, Cap, V0, t = 100.0, 2e-6, 12.0, 4.6e-4
    v = _calc("transitori_circuit_rc_carrega_descarrega",
              {"mode": "descarrega", "R": R, "C": Cap, "V0": V0, "t": t}).valores
    assert v["Q_t_C"] == pytest.approx(Cap * V0 * math.exp(-t / (R * Cap)), rel=1e-12)


def test_conductividad_no_positiva_se_rechaza_en_vez_de_usar_la_del_cobre():
    e = M.MUESTRAS["resistencia_geometria_temperatura"] | {"sigma": 0.0}
    with pytest.raises(ValidationError, match="conductividad"):
        _calc("resistencia_geometria_temperatura", e)


def test_asociacion_de_resistencias_en_serie_y_paralelo():
    # «req» como variable local tapaba el ayudante y la función entera reventaba
    serie = _calc("associacio_resistencies_xarxes", {"mode": "serie", "resistencies": [2.0, 3.0, 5.0], "V": 20.0})
    assert serie.valores["Req_Ohm"] == pytest.approx(10.0)
    par = _calc("associacio_resistencies_xarxes", {"mode": "paral_lel", "resistencies": [2.0, 2.0], "V": 4.0})
    assert par.valores["Req_Ohm"] == pytest.approx(1.0)


def test_arco_uniforme_con_carga_total_no_pide_amplitud():
    # λ = Q/(R·Δθ); en el centro |E| = 2kλ·sen(Δθ/2)/R, con el arco simétrico respecto al eje x
    R, Q, dth = 0.05, 1e-9, 2.0
    v = _calc("calculadora_distribucio_lineal_general",
              {"mode": "arc_uniform", "R": R, "Q": Q, "theta_1": -dth / 2, "theta_2": dth / 2}).valores
    k = 8.9875517923e9
    lam = Q / (R * dth)
    assert v["carrega_total_Q_C"] == pytest.approx(Q, rel=1e-9)
    assert abs(v["Ex_centre_V_m"]) == pytest.approx(2 * k * lam * math.sin(dth / 2) / R, rel=1e-3)
    assert abs(v["Ey_centre_V_m"]) < 1e-6 * abs(v["Ex_centre_V_m"])


def test_thomson_predice_con_la_carga_y_masa_dadas():
    # Δy = (q/m)(E/v0²)·x1·(x1/2 + x2), v0 = E/B; con un protón la desviación es me/mp veces la del electrón
    e = M.MUESTRAS["experiment_thomson_relacio_qm"] | {"q": 1.602176634e-19, "m": 1.67262192369e-27}
    v = _calc("experiment_thomson_relacio_qm", e).valores
    E, B, x1, x2 = 3000.0, 1.4e-4, 0.04, 0.30
    v0 = E / B
    dy = (1.602176634e-19 / 1.67262192369e-27) * (E / v0**2) * x1 * (x1 / 2 + x2)
    assert v["delta_y_total_m"] == pytest.approx(dy, rel=1e-12)


def test_ningun_literal_de_entrada_repite_claves():
    # al hacer explícitos los defaults se llegó a escribir dos veces la misma clave en un dict;
    # con el mismo valor no cambia nada, pero con otro valor ganaría el último sin avisar
    raiz = Path(__file__).resolve().parent
    repetidas = []
    for f in [*sorted(raiz.glob("test_*.py")), RAIZ / "muestras.py"]:
        # sin la caché de árboles: son los ~1500 ficheros de prueba del repositorio y retenerlos en memoria
        # triplica el tiempo (el recolector los recorre una y otra vez) y frena las pruebas siguientes
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Dict):
                claves = [k.value for k in n.keys if isinstance(k, ast.Constant)]
                repetidas += [f"{f.name}:{n.lineno}: {k}" for k in set(claves) if claves.count(k) > 1]
    assert repetidas == []
