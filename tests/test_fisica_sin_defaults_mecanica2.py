# SPDX-License-Identifier: MIT
"""Tanda D6: sólido rígido, sistemas de partículas, colisiones, gravitación y fluidos sin valores por defecto.

Ámbito: los 5 ficheros de ``MODULOS``: 24 operaciones.

1. Puerta estática (AST): ningún ``.get(clave, valor)`` en esos ficheros.
2. Todas sus operaciones tienen muestra completa; las variantes recorren las ramas que la muestra no toca.
3. Ablación: quitar cualquier clave (también las de los elementos de una lista, como
   ``particulas[1].r``) hace fallar el cálculo, salvo los opcionales declarados en ``OPCIONALES``.
4. Selectores cerrados (antes un tipo desconocido era «esfera maciza» o «cilindro macizo»).
5. Ramas que fijaban un valor (300 rpm, LEO a 600 km, k = 1/L…) piden el dato.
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
from academic_core.errors import UnsupportedError, ValidationError

RAIZ = Path(__file__).resolve().parents[1] / "src/academic_core/domain/circuits/physics"
MODULOS = ("solido_rigido", "colisiones", "sistema_particulas", "gravitacio_i_fluids", "camp_gravitatori")
G = 6.6743e-11
TIERRA = {"G": G, "M_central_kg": 5.9722e24, "R_cuerpo_m": 6.371e6}

VARIANTES = {
    "centro_de_masas_discreto": [{"particulas": [{"m": 1.0, "r": [0.0, 0.0]}, {"m": 3.0, "r": [4.0, 0.0]}]}],
    "centro_de_masas_continuo": [{"geometria": "placa_semicircular", "R": 2.0}],
    "masa_reducida_y_dos_cuerpos": [{"modo": "gravitatorio", "M1": 5.97e24, "m2": 7.35e22, "R": 3.84e8}],
    "momento_inercia_geometrias": [
        {"tipo": "barra_centro", "M": 1.0, "L": 2.0},
        {"tipo": "cilindro_hueco", "M": 1.0, "R1": 0.1, "R2": 0.2},
        {"tipo": "lamina_delgada", "M": 1.0, "a": 0.2, "b": 0.3},
        {"tipo": "cilindro_macizo_transversal", "M": 1.0, "R": 0.1, "L": 1.0},
    ],
    "rodadura_rueda": [{"M": 2.0, "R": 0.5, "mu": 0.3, "g": 9.81, "tipo_rueda": "cilindro_macizo"}],
    "rodadura_plano_inclinado": [{"g": 9.81, "M": 1.0, "R": 0.2, "theta": 0.35, "mu": 0.25, "tipo": "cilindro_macizo"}],
    "frenado_zapata_cilindro": [{"M": 200.0, "R": 1.0, "omega0": 10.0, "mu": 0.2, "F": 1000.0}],
    "cilindro_deslizamiento_a_rodadura": [
        {"g": 9.8, "v0": 10.0, "mu": 0.3, "R": 0.2, "M": 2.0, "tipo": "esfera_hueca", "t": 0.5},
    ],
    "calculadora_hidrostatica_arquimedes": [
        {"presion_superficie_pa": 101325.0, "gravedad_g_m_s2": 9.81, "densidad_fluido_kg_m3": 1000.0,
         "profundidad_h_m": 5.0, "area_embolo_1_m2": 0.01, "area_embolo_2_m2": 0.5, "fuerza_aplicada_f1_n": 100.0},
    ],
    "calculadora_hidrodinamica_bernoulli_poiseuille": [
        M.MUESTRAS["calculadora_hidrodinamica_bernoulli_poiseuille"] | {"h_torricelli_m": 2.0,
                                                                         "longitud_tuberia_m": 10.0},
    ],
    "calculadora_camp_gravitatori_newtonia": [
        TIERRA | {"modo": "geoestacionario", "periodo_sideral_s": 86164.09, "m_satelite_kg": 1000.0},
        TIERRA | {"modo": "satelite_orbita", "r_orbita_m": 7.0e6, "m_satelite_kg": 500.0, "altura_destino_km": 1000.0},
        {"G": G, "modo": "superposicion_masas", "masas": [{"m_kg": 1.0e10, "pos": [0.0, 0.0, 0.0]},
                                                          {"m": 2.0e10, "pos": [1.0, 0.0, 0.0]}],
         "punto_eval": [0.0, 1.0, 0.0]},
    ],
}

#: claves que pueden faltar sin que el motor invente nada (motivo de cada una)
OPCIONALES = {
    ("cilindro_deslizamiento_a_rodadura", "t"): "solo añade v y ω en ese instante",
    ("calculadora_hidrodinamica_bernoulli_poiseuille", "h_torricelli_m"): "solo añade la velocidad de Torricelli",
    ("calculadora_hidrodinamica_bernoulli_poiseuille", "longitud_tuberia_m"): "solo añade la caída de Poiseuille",
    ("calculadora_camp_gravitatori_newtonia", "altura_destino_km"): "solo añade la maniobra de cambio de órbita",
}


def _calc(op, entrada):
    return C.calcular({"operacion": op, "entrada": entrada})


def _ops():
    return [op for op, fn in C.OPERACIONES.items() if fn.__module__.rsplit(".", 1)[-1] in MODULOS]


def _sin(entrada, *claves, **extra):
    return {k: v for k, v in entrada.items() if k not in claves} | extra


# --- 1. puerta estática ------------------------------------------------------------------

def test_mecanica2_no_tiene_get_con_valor_por_defecto():
    hallados = []
    for mod in MODULOS:
        for n in ast.walk(arbol_ast((RAIZ / f"{mod}.py"))):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "get" \
                    and len(n.args) >= 2:
                hallados.append(f"{mod}.py:{n.lineno}: {ast.unparse(n)[:80]}")
    assert hallados == []


# --- 2-3. muestras, variantes y ablación -------------------------------------------------------

def test_toda_operacion_tiene_muestra_y_las_variantes_calculan():
    ops = _ops()
    assert len(ops) == 25  # + navier_stokes_canal_2d (§9.195)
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
    assert total >= 190, total


def test_los_opcionales_declarados_existen():
    claves = {(op, c) for op, e in _entradas() for c, _ in _supresiones(e)}
    for oc in OPCIONALES:
        assert oc in claves, oc


# --- 4. selectores cerrados -------------------------------------------------------------------

MODOS_DESCONOCIDOS = [
    ("momento_inercia_geometrias", {"tipo": "toroide", "M": 1.0, "R": 1.0}),
    ("rodadura_rueda", M.MUESTRAS["rodadura_rueda"] | {"tipo_rueda": "xx"}),                  # antes: cilindro
    ("rodadura_plano_inclinado", M.MUESTRAS["rodadura_plano_inclinado"] | {"tipo": "xx"}),    # antes: esfera
    ("cilindro_deslizamiento_a_rodadura", M.MUESTRAS["cilindro_deslizamiento_a_rodadura"] | {"tipo": "xx"}),
    ("energia_solido_rodante", M.MUESTRAS["energia_solido_rodante"] | {"tipo": "xx"}),        # antes: esfera
    ("calculadora_camp_gravitatori_newtonia", M.MUESTRAS["calculadora_camp_gravitatori_newtonia"] | {"modo": "xx"}),
    ("masa_reducida_y_dos_cuerpos", M.MUESTRAS["masa_reducida_y_dos_cuerpos"] | {"modo": "xx"}),
    ("centro_de_masas_continuo", {"geometria": "xx", "R": 1.0}),
]


@pytest.mark.parametrize(("op", "entrada"), MODOS_DESCONOCIDOS,
                         ids=[f"{e[0]}-{i}" for i, e in enumerate(MODOS_DESCONOCIDOS)])
def test_modo_desconocido_se_rechaza(op, entrada):
    with pytest.raises((ValidationError, UnsupportedError), match="no soportad|no implementad"):
        _calc(op, entrada)


# --- 5. ramas que fijaban un valor ---------------------------------------------------------

SIN_DATO = [
    ("frenado_zapata_cilindro", _sin(M.MUESTRAS["frenado_zapata_cilindro"], "rpm"), "«omega0» o «rpm»"),  # 300 rpm
    ("calculadora_camp_gravitatori_newtonia", _sin(M.MUESTRAS["calculadora_camp_gravitatori_newtonia"], "altura_km"),
     "«r_orbita_m» o «h_altura_m» o «altura_km»"),                                          # antes: LEO a 600 km
    ("centro_masas_barra_no_uniforme", _sin(M.MUESTRAS["centro_masas_barra_no_uniforme"], "k"), "«k»"),  # k = 1/L
    ("rodadura_plano_inclinado", _sin(M.MUESTRAS["rodadura_plano_inclinado"], "theta_grados"),
     "«theta» o «theta_grados»"),                                                          # antes: 0,35 rad
    ("calculadora_gravitacio_kepler_orbites", _sin(M.MUESTRAS["calculadora_gravitacio_kepler_orbites"], "r_eval_m"),
     "«r_eval_m»"),                                                                        # antes: r_periapsis
]


@pytest.mark.parametrize(("op", "entrada", "mensaje"), SIN_DATO, ids=[f"{e[0]}-{i}" for i, e in enumerate(SIN_DATO)])
def test_sin_dato_se_pide_y_se_nombran_sus_formas(op, entrada, mensaje):
    with pytest.raises(ValidationError, match="MISSING_INPUT.*" + mensaje):
        _calc(op, entrada)


# --- 6. regresiones (valores esperados de fórmulas cerradas) -----------------------------------

def test_momento_de_la_lamina_solo_pide_sus_dimensiones():
    # antes se leían R, L, a, b, R1 y R2 para cualquier geometría (1 m por defecto)
    v = _calc("momento_inercia_geometrias", VARIANTES["momento_inercia_geometrias"][2]).valores
    assert any(x == pytest.approx((0.2**2 + 0.3**2) / 12.0, rel=1e-12) for x in v.values() if isinstance(x, float))


def test_centro_de_masas_sin_velocidades():
    v = _calc("centro_de_masas_discreto", VARIANTES["centro_de_masas_discreto"][0]).valores
    assert v["r_CM"] == pytest.approx([3.0, 0.0, 0.0], rel=1e-12)
    assert "v_CM" not in v and "P_CM" not in v


def test_centro_de_masas_con_velocidad_a_medias_se_rechaza():
    with pytest.raises(ValidationError, match="todas las partículas o de ninguna"):
        _calc("centro_de_masas_discreto",
              {"particulas": [{"m": 1.0, "r": [0.0], "v": [1.0]}, {"m": 1.0, "r": [1.0]}]})


def test_hidrostatica_sin_prensa_ni_cuerpo():
    # antes: la prensa y el cuerpo usaban áreas, fuerza, volumen y densidad por defecto
    e = _sin(VARIANTES["calculadora_hidrostatica_arquimedes"][0], "area_embolo_1_m2", "area_embolo_2_m2",
             "fuerza_aplicada_f1_n")
    v = _calc("calculadora_hidrostatica_arquimedes", e).valores
    assert set(v) == {"profundidad_h_m", "presion_manometrica_kpa", "presion_absoluta_kpa"}
    assert v["presion_absoluta_kpa"] == pytest.approx((101325.0 + 1000.0 * 9.81 * 5.0) / 1e3, rel=1e-12)


def test_prensa_hidraulica():
    v = _calc("calculadora_hidrostatica_arquimedes", VARIANTES["calculadora_hidrostatica_arquimedes"][0]).valores
    assert v["fuerza_prensa_f2_n"] == pytest.approx(100.0 * 50.0, rel=1e-12)
    assert "empuje_arquimedes_n" not in v


def test_torricelli_negativo_se_rechaza():
    # antes: max(0, h) lo convertía en v = 0
    with pytest.raises(ValidationError, match="Torricelli"):
        _calc("calculadora_hidrodinamica_bernoulli_poiseuille",
              VARIANTES["calculadora_hidrodinamica_bernoulli_poiseuille"][0] | {"h_torricelli_m": -1.0})


def test_superposicion_con_el_punto_sobre_una_masa_es_limite_fisico():
    # antes: la masa se saltaba en silencio
    e = VARIANTES["calculadora_camp_gravitatori_newtonia"][2] | {"punto_eval": [1.0, 0.0, 0.0]}
    with pytest.raises(ValidationError, match="PHYSICAL_LIMIT"):
        _calc("calculadora_camp_gravitatori_newtonia", e)


def test_superposicion_no_pide_masa_central_ni_radio():
    r = _calc("calculadora_camp_gravitatori_newtonia", VARIANTES["calculadora_camp_gravitatori_newtonia"][2])
    g1 = G * 1.0e10 / 1.0
    g2 = G * 2.0e10 / 2.0  # distancia sqrt(2)
    gy = -g1 - g2 / math.sqrt(2)
    assert any(isinstance(x, list) and x[1] == pytest.approx(gy, rel=1e-9) for x in r.valores.values()), r.valores


def test_zapata_con_omega0():
    v = _calc("frenado_zapata_cilindro", VARIANTES["frenado_zapata_cilindro"][0]).valores
    # alpha = mu F R / (M R^2 / 2) = 0.2·1000·1 / 100 = 2 rad/s²;  t = omega0 / alpha = 5 s
    assert v["tiempo_frenado_segundos"] == pytest.approx(10.0 / 2.0, rel=1e-12)
    assert v["angulo_girado_rad"] == pytest.approx(10.0**2 / (2 * 2.0), rel=1e-12)
