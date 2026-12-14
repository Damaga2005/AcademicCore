# SPDX-License-Identifier: MIT
"""Tanda D1: el motor de Física no inventa datos ni se traga errores.

1. ``contrato.req`` / ``num`` / ``angulo_rad``: un dato que falta da ``MISSING_INPUT``
   (con su nombre y alias), nunca un valor por defecto.
2. Ningún productor de Física hace ``return error(...)`` / ``return unsupported(...)``
   (devolvía la excepción como resultado y ``calcular`` reventaba con ``AttributeError``):
   puerta estática (AST) sobre todos los ficheros y casos dinámicos que ahora lanzan
   ``ValidationError``.
3. Mecánica (7 ficheros) sin defaults:
   - puerta estática: ningún ``.get(clave, valor)`` en esos ficheros;
   - ablación: quitar cualquier clave de cualquier entrada del corpus (muestras +
     ``EXTRA`` de Física-A) hace fallar el cálculo, salvo los opcionales declarados
     en ``OPCIONALES`` (que se deducen de la física, no se inventan);
   - un modo/tipo desconocido se rechaza (antes caía en un modo «por defecto»).
4. Regresión de los defectos corregidos: cruce del río con v_barca ≤ v_río, pozo
   polinómico fuera del equilibrio, bobina giratoria (área de la entrada y ángulo
   general), pasos de RL y bimetálico.

Los valores esperados de (4) salen de fórmulas cerradas escritas aquí, no del motor.
"""

from __future__ import annotations

import ast
import math
from pathlib import Path

import pytest

from academic_core.domain.circuits.physics import calculadoras as C
from academic_core.domain.circuits.physics import muestras as M
from academic_core.domain.circuits.physics.contrato import angulo_rad, num, req
from academic_core.errors import UnsupportedError, ValidationError
from tests.test_fisica_latex_pasos_mecanica import EXTRA as EXTRA_MECANICA

RAIZ = Path(__file__).resolve().parents[1] / "src/academic_core/domain/circuits/physics"
MECANICA = ("cinematica", "dinamica", "momento_cinetico", "energia", "oscilaciones",
            "cinematica_elemental", "clasica_motor")

#: claves que pueden faltar porque el motor las DEDUCE de la física (no pone un número)
OPCIONALES = {
    ("talud_cilindrico_despegue", "phi_c_grados"): "si falta, sale de sen φc = 2/3 + v0²/(3gr)",
    ("talud_cilindrico_despegue", "vc"): "si falta, sale del contacto: vc = √(r·g·sen φc)",
}


def _calc(op, entrada):
    return C.calcular({"operacion": op, "entrada": entrada})


# --- 1. contrato -----------------------------------------------------------------

def test_req_devuelve_la_primera_clave_presente_y_falla_si_no_hay_ninguna():
    assert req({"a": 1, "b": 2}, "a", "b") == 1
    assert req({"b": 2}, "a", "b") == 2
    assert req({"a": None, "b": 0}, "a", "b") == 0          # None cuenta como ausente; 0 no
    with pytest.raises(ValidationError, match=r"MISSING_INPUT: falta el dato «a» \(o b\)"):
        req({}, "a", "b")
    with pytest.raises(ValidationError, match="BAD_INPUT"):
        req([1, 2], "a")


def test_num_exige_numero_finito():
    assert num({"x": "2.5"}, "x") == 2.5
    for malo in ("dos", [1.0], float("inf"), float("nan")):
        with pytest.raises(ValidationError, match="BAD_INPUT"):
            num({"x": malo}, "x")
    with pytest.raises(ValidationError, match="MISSING_INPUT"):
        num({"y": 1.0}, "x")


def test_angulo_rad_en_radianes_o_grados():
    assert angulo_rad({"t": 0.5}, "t", "t_deg") == 0.5
    assert angulo_rad({"t_deg": 180.0}, "t", "t_deg") == pytest.approx(math.pi)
    with pytest.raises(ValidationError, match="«t» o «t_deg»"):
        angulo_rad({}, "t", "t_deg")


# --- 2. errores lanzados, no devueltos ------------------------------------------

def test_ningun_productor_devuelve_un_error_en_vez_de_lanzarlo():
    culpables = []
    fabricas = {"error", "unsupported", "falta"}   # en contrato.py construyen (y devuelven) el error
    for f in sorted(RAIZ.glob("*.py")):
        arbol = ast.parse(f.read_text(encoding="utf-8"))
        dentro_de_fabrica = {id(n) for fn in ast.walk(arbol) if isinstance(fn, ast.FunctionDef)
                             and f.name == "contrato.py" and fn.name in fabricas for n in ast.walk(fn)}
        for n in ast.walk(arbol):
            if id(n) in dentro_de_fabrica:
                continue
            if isinstance(n, ast.Return) and isinstance(n.value, ast.Call) \
                    and isinstance(n.value.func, ast.Name) and n.value.func.id in ("error", "unsupported"):
                culpables.append(f"{f.name}:{n.lineno}")
    assert culpables == []


#: caminos que antes hacían ``return error(...)`` (calcular reventaba con AttributeError)
ERRORES = [
    ("calculadora_moviment_circular_mcu_mcua", {"modo": "mcu", "radio_m": -1.0}, "radio de la trayectoria"),
    ("calculadora_cinematica_general_3d", M.MUESTRAS["calculadora_cinematica_general_3d"] | {"tiempo_s": -1.0},
     "no puede ser negativo"),
    ("calculadora_poynting_i_medis_general", {"tipo": "no_existe"}, "no soportado"),
    ("calculadora_magnetostatica_corrents_general", M.MUESTRAS["calculadora_magnetostatica_corrents_general"] | {"n_lados": 2},
     "n_lados >= 3"),
    ("calculadora_conductors_i_capacitat_general", {"radios_m": [0.05, 0.02]}, "estrictamente crecientes"),
]


@pytest.mark.parametrize(("op", "entrada", "mensaje"), ERRORES, ids=[e[0] for e in ERRORES])
def test_los_errores_de_entrada_se_lanzan(op, entrada, mensaje):
    with pytest.raises((ValidationError, UnsupportedError), match=mensaje):
        _calc(op, entrada)


# --- 3. mecánica sin defaults ------------------------------------------------------

def test_mecanica_no_tiene_get_con_valor_por_defecto():
    hallados = []
    for mod in MECANICA:
        for n in ast.walk(ast.parse((RAIZ / f"{mod}.py").read_text(encoding="utf-8"))):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "get" \
                    and len(n.args) >= 2:
                hallados.append(f"{mod}.py:{n.lineno}: {ast.unparse(n)[:80]}")
    assert hallados == []


def _corpus_mecanica():
    ops = [op for op, fn in C.OPERACIONES.items() if fn.__module__.rsplit(".", 1)[-1] in MECANICA]
    casos = [(op, M.MUESTRAS[op]) for op in ops]
    casos += [(op, e) for op, e in EXTRA_MECANICA if op in ops]
    return ops, casos


def test_toda_operacion_de_mecanica_tiene_muestra_completa():
    ops, _ = _corpus_mecanica()
    assert len(ops) == 37  # + periodo_oscilacion_cuadratura (§9.190) + hodografa_trayectoria y masa_variable_general (§9.191)
    for op in ops:
        _calc(op, M.MUESTRAS[op])   # no falta nada


def test_ablacion_quitar_cualquier_dato_hace_fallar():
    _, casos = _corpus_mecanica()
    sobreviven, supresiones = [], 0
    for op, entrada in casos:
        for k in entrada:
            supresiones += 1
            resto = {kk: v for kk, v in entrada.items() if kk != k}
            try:
                _calc(op, resto)
            except (ValidationError, UnsupportedError):
                continue
            if (op, k) not in OPCIONALES:
                sobreviven.append((op, k))
    assert sobreviven == []
    assert supresiones >= 300, supresiones


MODOS_DESCONOCIDOS = [
    ("calculadora_cinematica_mru_mrua_parabolico", {"modo": "xx", "x0": 0.0, "v0": 1.0, "a": 1.0, "t": 1.0}),
    ("calculadora_moviment_circular_mcu_mcua", {"modo": "xx", "radio_m": 1.0, "theta0_deg": 0.0, "omega0_rad_s": 1.0,
                                                "alpha_rad_s2": 1.0, "t": 1.0}),
    ("calculadora_sistemes_particules_colisions_general", {"modo": "xx", "particulas": []}),
    ("calculadora_termodinamica_processos_cicles_general", {"tipo": "xx", "moles_n": 1.0, "tipo_gas": "monoatomico"}),
    ("calculadora_termodinamica_processos_cicles_general", {"tipo": "ciclo_carnot", "moles_n": 1.0, "tipo_gas": "xx"}),
    ("calculadora_induccio_i_acoblament_general", {"tipo": "xx"}),
]


@pytest.mark.parametrize(("op", "entrada"), MODOS_DESCONOCIDOS, ids=[f"{e[0]}-{i}" for i, e in enumerate(MODOS_DESCONOCIDOS)])
def test_modo_desconocido_se_rechaza(op, entrada):
    with pytest.raises(ValidationError, match="no soportado"):
        _calc(op, entrada)


def test_pendulo_y_curva_sin_angulo_y_mcu_sin_velocidad_angular_fallan():
    with pytest.raises(ValidationError, match="«theta0_grados» o «theta0_rad»"):
        _calc("pendulo_vertical_huygens", {"m": 1.0, "R": 1.0, "g": 9.81, "modo": "suelta_con_angulo"})
    with pytest.raises(ValidationError, match="«theta_grados» o «theta_rad»"):
        _calc("curva_peraltada_rozamiento", {"R": 50.0, "mu_e": 0.4, "g": 9.81, "cilindro_vertical": False})
    with pytest.raises(ValidationError, match="«omega_rad_s» o «rpm»"):
        _calc("calculadora_moviment_circular_mcu_mcua", {"modo": "mcu", "radio_m": 1.0, "theta0_deg": 0.0, "t": 1.0})
    with pytest.raises(ValidationError, match="«k» o «omega0» o «v0 y a0»"):
        _calc("oscilador_armonico_simple", {"m": 1.0, "A": 0.1})
    with pytest.raises(ValidationError, match="«A» o «v0»"):
        _calc("oscilador_armonico_simple", {"m": 1.0, "k": 4.0})


# --- 4. defectos corregidos ----------------------------------------------------------

def test_rio_con_barca_mas_lenta_que_la_corriente():
    r = _calc("cruce_rio_relativo", {"ancho": 300.0, "v_rio": 3.0, "v_barca": 2.0, "en_kmh": False})
    assert r.valores["posible_enfrente"] is False
    assert r.valores["menor_tiempo"]["tiempo_segundos"] == pytest.approx(150.0)
    assert r.valores["menor_tiempo"]["desviacion_aguas_abajo_metros"] == pytest.approx(450.0)
    assert "no se puede llegar enfrente" in r.traza.steps[0].after


def _pozo(coefs, x, E=10.0):
    return _calc("calculadora_energia_pozo_potencial_general",
                 {"coeficientes_U": coefs, "masa_kg": 2.0, "x_eval_m": x, "energia_mecanica_E_J": E}).valores


def test_pozo_no_clasifica_estabilidad_fuera_del_equilibrio():
    # U = x⁴ − 2x²: U' = 4x³ − 4x = 0 en x = −1, 0, 1; U'' = 12x² − 4
    c = {"x4": 1.0, "x3": 0.0, "x2": -2.0, "x1": 0.0, "c": 0.0}
    v = _pozo(c, 0.5)
    assert v["es_punto_equilibrio"] is False and v["tipo_estabilidad"] == "no_es_equilibrio"
    assert v["frecuencia_angular_pequenas_osc_rad_s"] == 0.0
    eq = [(e["x_m"], e["tipo"]) for e in v["equilibrios"]]
    assert [round(x, 9) for x, _ in eq] == [-1.0, 0.0, 1.0]
    assert [t for _, t in eq] == ["estable", "inestable", "estable"]
    assert v["equilibrios"][0]["omega_rad_s"] == pytest.approx(math.sqrt(8.0 / 2.0))
    # en el mínimo sí clasifica y da ω = √(U''/m)
    v1 = _pozo(c, 1.0)
    assert v1["tipo_estabilidad"] == "estable"
    assert v1["frecuencia_angular_pequenas_osc_rad_s"] == pytest.approx(2.0)


def test_pozo_lineal_sin_equilibrio_y_constante():
    assert _pozo({"x4": 0.0, "x3": 0.0, "x2": 0.0, "x1": 3.0, "c": 0.0}, 1.0)["equilibrios"] == []
    v = _pozo({"x4": 0.0, "x3": 0.0, "x2": 0.0, "x1": 0.0, "c": 2.0}, 1.0)
    assert v["tipo_estabilidad"] == "indiferente" and isinstance(v["equilibrios"], str)


def _bobina(**e):
    base = {"mode": "bobina_giratoria", "N": 40.0, "R_circuit": 16.0, "B": 0.5}
    return _calc("generador_corrent_altern_i_bobina_giratoria", base | e).valores


def test_bobina_giratoria_usa_el_area_de_la_entrada_y_el_angulo_general():
    # ΔΦ = N·B·A·(1 − cos θ), Q = ΔΦ/R
    assert _bobina(angle_deg=180.0, area=0.01)["Delta_Phi_Wb"] == pytest.approx(40 * 0.5 * 0.01 * 2)
    assert _bobina(angle_deg=90.0, radi=0.05)["Delta_Phi_Wb"] == pytest.approx(40 * 0.5 * math.pi * 0.05**2)
    q = _bobina(angle_deg=60.0, area=0.002)["Q_total_C"]
    assert q == pytest.approx(40 * 0.5 * 0.002 * 0.5 / 16.0)
    with pytest.raises(ValidationError, match="«area» \\(o radi\\)"):
        _bobina(angle_deg=90.0)


def test_rl_emite_paso_y_cumple_la_solucion_cerrada():
    e = {"tipo": "transitorio_rl", "fem_V": 12.0, "resistencia_Ohm": 6.0, "autoinductancia_H": 0.03,
         "tiempo_s": 0.004, "I_inicial_A": 0.5}
    r = _calc("calculadora_induccio_i_acoblament_general", e)
    tau, I_inf = 0.03 / 6.0, 2.0
    I_t = I_inf + (0.5 - I_inf) * math.exp(-0.004 / tau)
    assert r.valores["corriente_instantanea_A"] == pytest.approx(I_t)
    assert r.valores["energia_magnetica_J"] == pytest.approx(0.5 * 0.03 * I_t**2)
    assert [p.rule for p in r.traza.steps] == ["induccio.rl.transitorio"] and r.traza.steps[0].latex


def test_bimetal_emite_paso_y_reparte_la_corriente_por_conductancias():
    e = {"tipo": "bimetal", "R1_m": 0.002, "R2_m": 0.004, "sigma1_S_m": 5.8e7, "sigma2_S_m": 3.5e7,
         "longitud_m": 2.0, "corriente_total_A": 100.0}
    r = _calc("calculadora_poynting_i_medis_general", e)
    G1 = 5.8e7 * math.pi * 0.002**2 / 2.0
    G2 = 3.5e7 * math.pi * (0.004**2 - 0.002**2) / 2.0
    assert r.valores["resistencia_equivalente_Ohm"] == pytest.approx(1.0 / (G1 + G2))
    assert r.valores["corriente_nucleo_I1_A"] == pytest.approx(100.0 * G1 / (G1 + G2))
    assert [p.rule for p in r.traza.steps] == ["poynting.bimetal.paralelo"] and r.traza.steps[0].latex
    with pytest.raises(ValidationError, match="0 < R1 < R2"):
        _calc("calculadora_poynting_i_medis_general", e | {"R1_m": 0.005})
