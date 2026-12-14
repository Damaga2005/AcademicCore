# SPDX-License-Identifier: MIT
"""Tanda D3: ondas electromagnéticas sin valores por defecto.

Ámbito: los 5 ficheros de ``ONDAS`` (motor general de ondas, régimen pulsado, CW, guías e
incidencia, medios con pérdidas): 31 operaciones.

1. Puerta estática (AST): ningún ``.get(clave, valor)`` en esos ficheros.
2. Todas sus operaciones tienen muestra completa.
3. Ablación: quitar cualquier clave de cualquier muestra (también las claves de los sub-dicts,
   como ``campo_E.Ex`` o ``camp.As``) hace fallar el cálculo, salvo los opcionales declarados en
   ``OPCIONALES`` (con su motivo: se deducen de otro dato o solo añaden un resultado).
4. Selectores cerrados: un modo/tipo desconocido se rechaza (antes caía en uno por defecto).
5. Ramas que fijaban un valor (dirección +z, campo nulo, 1 mJ, 1 W/m², 1 mW…) ahora piden el
   dato y nombran las formas de darlo.
6. Regresiones con valores esperados de fórmulas cerradas escritas aquí (no del motor).
"""

from __future__ import annotations

import ast
import math
from pathlib import Path

import pytest

from academic_core.domain.circuits.physics import calculadoras as C
from academic_core.domain.circuits.physics import muestras as M
from academic_core.domain.circuits.physics.contrato import DISCREPANT
from academic_core.errors import UnsupportedError, ValidationError

RAIZ = Path(__file__).resolve().parents[1] / "src/academic_core/domain/circuits/physics"
ONDAS = ("ones_electromagnetiques_motor", "ones_electromagnetiques_pulsades", "ones_electromagnetiques_cw",
         "guies_dones_i_incidencia", "medis_amb_perdues", "optica_ondulatoria")

#: claves que pueden faltar sin que el motor invente nada (motivo de cada una)
OPCIONALES = {
    ("calculadora_ona_plana_general", "frecuencia"): "si falta, sale de |k_vec| (f = |k|·v/2π)",
    ("calculadora_ona_plana_general", "superficie_flujo"): "solo añade el flujo a través de la superficie",
    ("calculadora_polsos_electromagnetics", "f_rep_hz"): "solo añade la potencia media (sin ella no se devuelve)",
    ("calculadora_emissio_superficial_corrent", "posiciones_sensores_z_m"): "solo añade retardos de sensores",
    ("calculadora_polaritzacio_i_cascada_retardadors", "elementos_opticos"): "sin elementos no hay cascada",
    ("ona_plana_direccio_arbitraria_i_retards", "sensors_pos"): "solo añade retardos de sensores",
    ("ona_pulsada_parametres_i_fwhm", "diametre_mm"): "sin área no se devuelven fluencia ni campos (antes, 0)",
    ("calculadora_interferencia_young_films", "posicion_y_m"): "sin posicion en pantalla no se evalua ningun punto (alias posicion_y_pantalla_m)",
    ("calculadora_difraccio_fraunhofer_i_xarxes", "numero_lineas_iluminadas"): "solo anade el poder de resolucion; sin el se omite",
}


def _calc(op, entrada):
    return C.calcular({"operacion": op, "entrada": entrada})


def _ops():
    return [op for op, fn in C.OPERACIONES.items() if fn.__module__.rsplit(".", 1)[-1] in ONDAS]


def _con(op, **cambios):
    return M.MUESTRAS[op] | cambios


def _sin(op, *claves, **extra):
    return {k: v for k, v in M.MUESTRAS[op].items() if k not in claves} | extra


# --- 1. puerta estática ------------------------------------------------------------------

def test_ondas_no_tienen_get_con_valor_por_defecto():
    hallados = []
    for mod in ONDAS:
        for n in ast.walk(ast.parse((RAIZ / f"{mod}.py").read_text(encoding="utf-8"))):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "get" \
                    and len(n.args) >= 2:
                hallados.append(f"{mod}.py:{n.lineno}: {ast.unparse(n)[:80]}")
    assert hallados == []


# --- 2-3. muestras y ablación ---------------------------------------------------------------

def test_toda_operacion_de_ondas_tiene_muestra_completa():
    ops = _ops()
    assert len(ops) == 39  # + actividad_optica (§9.189) + profundidad_penetracion_em (§9.192) + condiciones_contorno_em_general (§9.193)
    for op in ops:
        _calc(op, M.MUESTRAS[op])


def _supresiones(entrada):
    for k, v in entrada.items():
        yield k, {kk: vv for kk, vv in entrada.items() if kk != k}
        if isinstance(v, dict):
            for sk in v:
                yield f"{k}.{sk}", entrada | {k: {a: b for a, b in v.items() if a != sk}}


def test_ablacion_ondas_quitar_cualquier_dato_hace_fallar():
    sobreviven, total = [], 0
    for op in _ops():
        for clave, entrada in _supresiones(M.MUESTRAS[op]):
            total += 1
            try:
                _calc(op, entrada)
            except (ValidationError, UnsupportedError):
                continue
            if (op, clave) not in OPCIONALES:
                sobreviven.append((op, clave))
    assert sobreviven == []
    assert total >= 185, total


def test_los_opcionales_declarados_existen_en_las_muestras():
    for op, clave in OPCIONALES:
        assert clave in M.MUESTRAS[op], (op, clave)


# --- 4. selectores cerrados -------------------------------------------------------------------

_ELEM = "calculadora_polaritzacio_i_cascada_retardadors"
MODOS_DESCONOCIDOS = [
    ("calculadora_polsos_electromagnetics", _con("calculadora_polsos_electromagnetics", envolvente="lorentziana")),
    ("calculadora_sensors_triangulacio_multicami", _con("calculadora_sensors_triangulacio_multicami", modo="xx")),
    ("calculadora_camps_curvilinis_i_vectors", _con("calculadora_camps_curvilinis_i_vectors", modo="xx")),
    ("calculadora_camps_curvilinis_i_vectors",
     {"modo": "transformacio_coordenades", "origen": "xx", "desti": "cartesia",
      "posicio": {"x": 1.0, "y": 1.0, "z": 0.0}, "camp": {"Ax": 1.0, "Ay": 0.0, "Az": 0.0}}),
    ("calculadora_ona_plana_general", _sin("calculadora_ona_plana_general", "k_vec", direccion_k="+w")),
    ("calculadora_ona_plana_general", _con("calculadora_ona_plana_general", despejar_componente_E="Ew")),
    (_ELEM, _con(_ELEM, elementos_opticos=[{"tipo": "espejo", "angulo_deg": 0.0}])),
    (_ELEM, _con(_ELEM, elementos_opticos=[{"tipo": "retardador", "eje_rapido_deg": 0.0, "retardo": "lambda/8"}])),
    ("ona_pulsada_parametres_i_fwhm", _con("ona_pulsada_parametres_i_fwhm", perfil="lorentz")),
    ("conversio_temporal_fasorial_i_poynting", _con("conversio_temporal_fasorial_i_poynting", modo="xx")),
    ("ona_plana_1d_harmonico_medi", _con("ona_plana_1d_harmonico_medi", direccion="+w")),
    ("calculadora_guia_ones_rectangular_i_slab", _con("calculadora_guia_ones_rectangular_i_slab", tipo_guia="xx")),
    ("calculadora_guia_ones_rectangular_i_slab",
     _con("calculadora_guia_ones_rectangular_i_slab", tipo_guia="slab_dielectrico", polarizacion_modo="XX",
          nf=1.5, ns=1.45, nc=1.0, d_m=5e-6)),
    ("calculadora_incidencia_oblicua_i_conductors",
     _con("calculadora_incidencia_oblicua_i_conductors", tipo_medio_2="xx")),
    ("calculadora_incidencia_oblicua_i_conductors", _con("calculadora_incidencia_oblicua_i_conductors", modo="xx")),
    ("calculadora_medis_amb_perdues_general", _con("calculadora_medis_amb_perdues_general", modo="xx")),
]


@pytest.mark.parametrize(("op", "entrada"), MODOS_DESCONOCIDOS,
                         ids=[f"{e[0]}-{i}" for i, e in enumerate(MODOS_DESCONOCIDOS)])
def test_modo_desconocido_se_rechaza(op, entrada):
    with pytest.raises(ValidationError, match="no soportad"):
        _calc(op, entrada)


@pytest.mark.parametrize("modo", ["TE", "TE1", "TM10", "TE00", "XX10"])
def test_modo_de_guia_mal_formado_o_inexistente_se_rechaza(modo):
    # antes: "TE" valía TE10 (m = 1 y n = 0 por defecto) y TM10/TE00 se calculaban sin existir
    with pytest.raises(ValidationError, match="modo_operacion"):
        _calc("calculadora_guia_ones_rectangular_i_slab",
              _con("calculadora_guia_ones_rectangular_i_slab", modo_operacion=modo))


# --- 5. ramas que fijaban un valor ---------------------------------------------------------

SIN_DATO = [
    # antes: dirección de propagación +z
    ("calculadora_ona_plana_general", _sin("calculadora_ona_plana_general", "k_vec"),
     "«k_vec» o «direccion_k» o «angulo_eje_y_rad»"),
    # antes: campo nulo (E = 0) si no llegaba nada
    ("calculadora_ona_plana_general", _sin("calculadora_ona_plana_general", "campo_E"),
     "«campo_E» o «campo_H» o «vector_polarizacion_P»"),
    # antes: Ex = 1, Ey = Ez = 0 en el análisis de polarización
    (_ELEM, _sin(_ELEM, "campo_E"), "«E_proyecciones_base» o «campo_E»"),
    # antes: desfase de 90° si el retardador no decía nada
    (_ELEM, _con(_ELEM, elementos_opticos=[{"tipo": "retardador", "eje_rapido_deg": 0.0}]),
     "«retardo» o «longitud_efectiva_m» o «desfase_deg»"),
    # antes: energía de pulso de 1 mJ, área de 1 m², FWHM de 1 ns
    ("calculadora_polsos_electromagnetics", _sin("calculadora_polsos_electromagnetics", "energia_pulso_J"),
     "«energia_pulso_J» o «potencia_pico_W»"),
    ("calculadora_polsos_electromagnetics", _sin("calculadora_polsos_electromagnetics", "area_m2"),
     "«area_m2» o «diametro_m» o «diametro_sensor_m»"),
    ("calculadora_polsos_electromagnetics", _sin("calculadora_polsos_electromagnetics", "T_fwhm_s"),
     "«T_fwhm_s» o «t0_s» o «z0_m»"),
    # antes: K0 = 1 A/m
    ("calculadora_emissio_superficial_corrent", _sin("calculadora_emissio_superficial_corrent", "K0_A_m"),
     "«K0_A_m» o «V_generador_V y resistencia_generador_Ohm»"),
    # antes: sin ninguna energía, todo salía 0 y verificado
    ("ona_pulsada_parametres_i_fwhm", _sin("ona_pulsada_parametres_i_fwhm", "potencia_mitjana_W"),
     "«energia_pols_J» o «potencia_pic_W»"),
    # antes: 1 W/m² incidente y 1 mW en la guía
    ("calculadora_incidencia_oblicua_i_conductors",
     _sin("calculadora_incidencia_oblicua_i_conductors", "potencia_incidente_W_m2"),
     "«E0i» o «potencia_incidente_W_m2» o «S_incidente»"),
    ("calculadora_guia_ones_rectangular_i_slab", _sin("calculadora_guia_ones_rectangular_i_slab", "potencia_W"),
     "«E0_pico_V_m» o «potencia_W» o «potencia_transmesa_W»"),
    # antes: c = 3·10⁸ m/s (convenio docente) sin decirlo
    ("ona_plana_1d_harmonico_medi", _sin("ona_plana_1d_harmonico_medi", "c"), "«c»"),
]


@pytest.mark.parametrize(("op", "entrada", "mensaje"), SIN_DATO, ids=[f"{e[0]}-{i}" for i, e in enumerate(SIN_DATO)])
def test_sin_dato_se_pide_y_se_nombran_sus_formas(op, entrada, mensaje):
    with pytest.raises(ValidationError, match="MISSING_INPUT.*" + mensaje):
        _calc(op, entrada)


# --- 6. regresiones (valores esperados de fórmulas cerradas) -----------------------------------

def test_pulso_rectangular_dado_por_t0_no_se_calcula_como_gaussiano():
    # antes, con t0_s la envolvente rectangular caía en las fórmulas gaussianas
    T0, U = 2e-9, 4e-3
    v = _calc("calculadora_polsos_electromagnetics",
              _sin("calculadora_polsos_electromagnetics", "T_fwhm_s", envolvente="rectangular",
                   t0_s=T0, energia_pulso_J=U)).valores
    assert math.isclose(v["T_fwhm_s"], T0, rel_tol=1e-12)
    assert math.isclose(v["potencia_pico_W"], U / T0, rel_tol=1e-12)


def test_inversion_termica_fija_la_energia_y_todo_lo_que_sale_de_ella():
    # antes, la fluencia y la potencia media salían de la energía por defecto (1 mJ), no de la invertida
    rho, vol, ce, dT, frac, area = 1000.0, 2e-6, 4184.0, 3.0, 0.5, 1e-4
    entrada = _sin("calculadora_polsos_electromagnetics", "energia_pulso_J",
                   delta_T_K=dT, volumen_m3=vol, densidad_kg_m3=rho, calor_especifico_J_kg_K=ce,
                   fraccion_absorbida=frac, area_m2=area)
    v = _calc("calculadora_polsos_electromagnetics", entrada).valores
    U = rho * vol * ce * dT / frac
    assert math.isclose(v["energia_pulso_J"], U, rel_tol=1e-12)
    assert math.isclose(v["fluencia_J_m2"], U / area, rel_tol=1e-12)
    assert math.isclose(v["potencia_media_W"], U * entrada["f_rep_hz"], rel_tol=1e-12)
    with pytest.raises(ValidationError, match="balance térmico"):
        _calc("calculadora_polsos_electromagnetics", entrada | {"energia_pulso_J": 1e-3})


def test_sin_frecuencia_de_repeticion_no_hay_potencia_media_inventada():
    v = _calc("calculadora_polsos_electromagnetics",
              _sin("calculadora_polsos_electromagnetics", "f_rep_hz")).valores
    assert "potencia_media_W" not in v  # antes: 0 W


def test_frecuencia_hz_ya_no_se_ignora_en_la_onda_plana():
    # antes, «frecuencia_hz» se ignoraba y se calculaba con 100 MHz por defecto
    f, n, c = 2.5e8, 1.0, 3.0e8
    entrada = _sin("calculadora_ona_plana_general", "frecuencia", "k_vec", frecuencia_hz=f, direccion_k="+z")
    v = _calc("calculadora_ona_plana_general", entrada).valores
    assert math.isclose(v["longitud_onda_m"], c / (n * f), rel_tol=1e-12)


def test_polarizacion_no_transversal_ya_no_se_da_por_verificada():
    # antes, con P y sin dirección se marcaba «verificado» sin comprobar k·E = 0 (con +z inventada)
    r = _calc("calculadora_ona_plana_general",
              _sin("calculadora_ona_plana_general", "campo_E", "superficie_flujo",
                   n=3.0, vector_polarizacion_P=[-2.0, 1.0, -3.0]))
    assert r.sello.verdict == DISCREPANT


def test_base_de_polarizacion_paralela_a_k_se_rechaza():
    with pytest.raises(ValidationError, match="paralelo"):
        _calc(_ELEM, _con(_ELEM, base_polarizacion={"e1": [0.0, 0.0, 1.0]}))


def test_pulso_sin_area_no_devuelve_campos_a_cero():
    v = _calc("ona_pulsada_parametres_i_fwhm", _sin("ona_pulsada_parametres_i_fwhm", "diametre_mm")).valores
    assert {"E_pic_V_m", "H_pic_A_m", "densitat_poynting_pic_W_m2", "fluencia_J_m2"}.isdisjoint(v)
    # con el diámetro, E = sqrt(P_pk/A · η0/n) (fórmula cerrada)
    e = M.MUESTRAS["ona_pulsada_parametres_i_fwhm"]
    v = _calc("ona_pulsada_parametres_i_fwhm", e).valores
    area = math.pi * (e["diametre_mm"] * 1e-3 / 2.0) ** 2
    assert math.isclose(v["E_pic_V_m"], math.sqrt(v["potencia_pic_W"] / area * 120.0 * math.pi / e["n"]),
                        rel_tol=1e-12)


def test_guia_dielectrica_sin_modos_guiados_ya_no_inventa_ne():
    # antes: ne = (nf + max(ns, nc))/2 aunque no hubiera ningún modo guiado
    e = _con("calculadora_guia_ones_rectangular_i_slab", tipo_guia="slab_dielectrico", polarizacion_modo="TE",
             nf=1.5, ns=1.45, nc=1.0, d_m=1e-9)
    with pytest.raises(ValidationError, match="modos guiados"):
        _calc("calculadora_guia_ones_rectangular_i_slab", e)
