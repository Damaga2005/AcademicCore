# SPDX-License-Identifier: MIT
"""Tanda D4: ondas mecánicas, acústica y óptica sin valores por defecto.

Ámbito: los 4 ficheros de ``MODULOS`` (vibraciones/ondas/óptica de bachillerato, óptica ondulatoria,
acústica y óptica geométrica/ABCD): 12 operaciones.

1. Puerta estática (AST): ningún ``.get(clave, valor)`` en esos ficheros.
2. Todas sus operaciones tienen muestra completa.
3. Ablación: quitar cualquier clave de la muestra o de una variante por rama (también las claves de
   los elementos de una lista, como ``elementos[1].f``) hace fallar el cálculo, salvo los opcionales
   declarados en ``OPCIONALES`` con su motivo (solo añaden un resultado o el motor no los usa).
4. Selectores cerrados: un modo/tipo/elemento desconocido se rechaza (antes caía en uno por defecto).
5. Ramas que fijaban un valor (60 dB, f = 100 Hz y v = 340 m/s, f = -15 cm…) ahora piden el dato.
6. Regresiones con valores esperados de fórmulas cerradas escritas aquí (no del motor).
"""

from __future__ import annotations

import ast
import math
from pathlib import Path

import pytest

from academic_core.domain.circuits.physics import calculadoras as C
from academic_core.domain.circuits.physics import muestras as M
from academic_core.domain.circuits.physics.contrato import VERIFIED
from academic_core.errors import UnsupportedError, ValidationError

RAIZ = Path(__file__).resolve().parents[1] / "src/academic_core/domain/circuits/physics"
MODULOS = ("vibracions_ones_optica", "optica_ondulatoria", "acustica_ones", "optica_geometrica_abcd")

VIB = "calculadora_vibracions_ones_harmonica_optica"
YOUNG = "calculadora_interferencia_young_films"
DIFR = "calculadora_difraccio_fraunhofer_i_xarxes"
POL = "calculadora_polaritzacio_malus_brewster"
ACU = "calculadora_acustica_i_decibels"
TUBS = "calculadora_ones_estacionaries_tubs"
DOPP = "calculadora_doppler_acustic"
SNELL = "calculadora_snell_reflexio_total"
LENTS = "calculadora_lents_primes_i_dioptres"
ABCD = "calculadora_optica_matricial_abcd"

#: una entrada completa por cada rama que la muestra no recorre
VARIANTES = {
    VIB: [
        {"modo": "mas", "amplitud_A_m": 0.15, "masa_m_kg": 0.5, "k_muelle_N_m": 50.0, "t": 0.3,
         "fase_inicial_rad": 0.0},
        {"modo": "mas", "A": 0.1, "t": 0.2, "fase_inicial_deg": 30.0, "frecuencia_hz": 2.0},
        {"modo": "mas", "A": 0.05, "t": 1.0, "fase_inicial_rad": 0.0, "longitud_pendulo_L_m": 1.0, "g": 9.8},
        {"modo": "onda_armonica", "amplitud_A_m": 0.05, "frecuencia_f_hz": 50.0, "velocidad_propagacion_v_m_s": 200.0,
         "x_eval_m": 1.0, "t_eval_s": 0.01, "fase_inicial_rad": 0.0, "sentido": "+x"},
        {"modo": "optica_geometrica", "submodo": "espejo", "s_objeto_m": -0.3, "focal_f_m": -0.1, "y_objeto_m": 0.02},
    ],
    YOUNG: [
        {"modo": "pelicula_delgada", "longitud_onda_m": 550e-9, "n_medio_exterior": 1.0, "n_pelicula": 1.38,
         "n_substrato": 1.52},
    ],
    DIFR: [
        {"tipo": "rendija_simple", "longitud_onda_m": 532e-9, "ancho_rendija_a_m": 1e-4, "distancia_pantalla_D_m": 2.0,
         "angulo_eval_deg": 0.2, "intensidad_central_W_m2": 1.0},
        {"tipo": "abertura_circular", "longitud_onda_m": 550e-9, "diametro_apertura_D_m": 0.05},
    ],
    POL: [
        {"tipo": "malus", "intensidad_incidente_W_m2": 100.0, "angulos_polarizadores_deg": [0.0, 45.0, 90.0],
         "haz_inicial_no_polarizado": True},
    ],
    ACU: [
        {"temperatura_K": 293.15, "coeficiente_adiabatico_gamma": 1.4, "masa_molar_kg_mol": 0.02897,
         "presion_estatica_Pa": 101325.0, "presion_acustica_rms_Pa": 0.2},
    ],
    TUBS: [{"sistema": "abierto_cerrado", "longitud_L_m": 0.5, "velocidad_propagacion_m_s": 340.0, "armonico_n": 2}],
    DOPP: [
        {"velocidad_sonido_m_s": 340.0, "frecuencia_fuente_hz": 1000.0, "velocidad_observador_m_s": 0.0,
         "velocidad_fuente_m_s": 20.0, "fuente_se_acerca": False},
    ],
    SNELL: [{"n1": 1.5, "n2": 1.0, "angulo_incidencia_deg": 20.0, "angulo_vertice_prisma_deg": 60.0}],
    LENTS: [
        {"tipo": "dioptrio", "n1": 1.0, "n2": 1.5, "radio_curvatura_R_m": 0.1, "posicion_objeto_s_m": -0.4},
        {"tipo": "lente_delgada", "indice_lente": 1.5, "indice_medio": 1.0, "radio_curvatura_R1_m": 0.2,
         "radio_curvatura_R2_m": -0.2, "posicion_objeto_s_m": -0.3},
    ],
    ABCD: [
        {"elementos": [{"tipo": "dioptrio", "n1": 1.0, "n2": 1.5, "R": 0.1}, {"tipo": "propagacion", "d": 0.02},
                       {"tipo": "dioptrio_plano", "n1": 1.5, "n2": 1.0}, {"tipo": "espejo", "R": 0.2}]},
    ],
}

#: claves que pueden faltar sin que el motor invente nada (motivo de cada una)
OPCIONALES = {
    (VIB, "y_objeto_m"): "solo añade la altura de la imagen (antes 4-5 cm inventados)",
    (YOUNG, "posicion_y_m"): "solo añade el desfase en ese punto (antes y = 0)",
    (DIFR, "numero_lineas_iluminadas"): "solo añade el poder de resolución (antes N = 1000)",
    (SNELL, "angulo_vertice_prisma_deg"): "solo añade la desviación mínima del prisma (antes salía 0)",
    (LENTS, "altura_objeto_y_m"): "el motor no la usa: no calcula la altura de la imagen (ni antes)",
    ("calculadora_polaritzacio_i_cascada_retardadors", "elementos_opticos"): "sin elementos no hay cascada (solo polarizacion incidente)",
}


def _calc(op, entrada):
    return C.calcular({"operacion": op, "entrada": entrada})


def _ops():
    return [op for op, fn in C.OPERACIONES.items() if fn.__module__.rsplit(".", 1)[-1] in MODULOS]


def _con(op, **cambios):
    return M.MUESTRAS[op] | cambios


def _sin(entrada, *claves, **extra):
    return {k: v for k, v in entrada.items() if k not in claves} | extra


# --- 1. puerta estática ------------------------------------------------------------------

def test_ondas_y_optica_no_tienen_get_con_valor_por_defecto():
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
    assert len(ops) == 13  # 12 + cascada de polarizadores movida a optica_ondulatoria (§9.175) + actividad_optica (§9.189)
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
                        if sk == "tipo":
                            continue  # sin tipo: lo cubre test_modo_desconocido (req «tipo»)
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
    assert total >= 110, total


def test_los_opcionales_declarados_existen():
    for op, clave in OPCIONALES:
        assert any(clave in e for o, e in _entradas() if o == op), (op, clave)


# --- 4. selectores cerrados -------------------------------------------------------------------

MODOS_DESCONOCIDOS = [
    (VIB, _con(VIB, modo="xx")),                                     # antes: cualquier modo era óptica
    (VIB, _con(VIB, submodo="prisma")),                              # antes: lente
    (VIB, VARIANTES[VIB][3] | {"sentido": "arriba"}),               # antes: -x
    (YOUNG, _con(YOUNG, modo="xx")),                                 # antes: película delgada
    (DIFR, _con(DIFR, tipo="xx")),                                   # antes: red de difracción
    (POL, _con(POL, modo="xx")),                                     # antes: Brewster
    (LENTS, _con(LENTS, tipo="xx")),                                 # antes: dioptrio
    (ABCD, {"elementos": [{"tipo": "prisma", "d": 0.1}]}),           # antes: matriz identidad
    (TUBS, _con(TUBS, sistema="xx")),
]


@pytest.mark.parametrize(("op", "entrada"), MODOS_DESCONOCIDOS,
                         ids=[f"{e[0]}-{i}" for i, e in enumerate(MODOS_DESCONOCIDOS)])
def test_modo_desconocido_se_rechaza(op, entrada):
    with pytest.raises(ValidationError, match="no soportad|no reconocid"):
        _calc(op, entrada)


# --- 5. ramas que fijaban un valor ---------------------------------------------------------

SIN_DATO = [
    # antes: omega = 2π rad/s (1 Hz)
    (VIB, _sin(VARIANTES[VIB][1], "frecuencia_hz"), "«constante_elastica_k_N_m \\(con masa_m_kg\\)»"),
    # antes: f = 100 Hz y v = 340 m/s
    (VIB, _sin(VARIANTES[VIB][3], "frecuencia_f_hz"), "dos de velocidad_propagacion_m_s"),
    # antes: espejo con f = -15 cm; lente con f' = 20 cm
    (VIB, _sin(VARIANTES[VIB][4], "focal_f_m"), "«radio_curvatura_R_m» o «focal_f_m»"),
    (VIB, _sin(M.MUESTRAS[VIB], "focal_imagen_f_prime_m"), "«potencia_dioptrias_D» o «focal_imagen_f_prime_m»"),
    # antes: I = 1e-6 W/m² (60 dB) si no llegaba nada
    (ACU, _sin(M.MUESTRAS[ACU], "potencia_acustica_W", "distancia_m"), "«potencia_fuente_W \\(con distancia_r_m\\)»"),
    # antes: lente con n = 1.5 y radios ±20 cm
    (LENTS, _sin(M.MUESTRAS[LENTS], "distancia_focal_f_m"), "«distancia_focal_f_m» o «indice_lente"),
    # antes: [propagación 10 cm, lente 5 cm, propagación 10 cm]
    (ABCD, {}, "«elementos»"),
]


@pytest.mark.parametrize(("op", "entrada", "mensaje"), SIN_DATO, ids=[f"{e[0]}-{i}" for i, e in enumerate(SIN_DATO)])
def test_sin_dato_se_pide_y_se_nombran_sus_formas(op, entrada, mensaje):
    with pytest.raises(ValidationError, match="MISSING_INPUT.*" + mensaje):
        _calc(op, entrada)


# --- 6. regresiones (valores esperados de fórmulas cerradas) -----------------------------------

def test_mas_sin_masa_no_inventa_energias():
    # antes: m = 1 kg por defecto y se devolvían energías de una masa inventada
    v = _calc(VIB, VARIANTES[VIB][1])
    assert v.sello.verdict == VERIFIED
    assert "energia_mecanica_total_J" not in v.valores and "masa_kg" not in v.valores
    w = 2 * math.pi * 2.0
    assert v.valores["elongacion_x_m"] == pytest.approx(0.1 * math.cos(w * 0.2 + math.radians(30.0)), rel=1e-12)


def test_mas_con_masa_y_muelle_conserva_la_energia():
    v = _calc(VIB, VARIANTES[VIB][0]).valores
    assert v["energia_mecanica_total_J"] == pytest.approx(0.5 * 50.0 * 0.15**2, rel=1e-12)
    assert v["energia_cinetica_J"] + v["energia_potencial_J"] == pytest.approx(0.5625, rel=1e-9)


def test_onda_con_omega_y_k():
    v = _calc(VIB, _sin(VARIANTES[VIB][3], "frecuencia_f_hz", "velocidad_propagacion_v_m_s",
                        omega_rad_s=100.0, k_rad_m=2.0)).valores
    assert v["velocidad_propagacion_m_s"] == pytest.approx(50.0, rel=1e-12)
    assert v["longitud_onda_m"] == pytest.approx(math.pi, rel=1e-12)


def test_young_sin_posicion_ni_intensidad_no_inventa_intensidades():
    # antes: y = 0 e I0 = 1 W/m² por defecto -> intensidad_y = 4 W/m² inventada
    v = _calc(YOUNG, _sin(M.MUESTRAS[YOUNG], "posicion_y_m"))
    assert set(v.valores) == {"interfranja_Delta_y_m"}
    assert v.valores["interfranja_Delta_y_m"] == pytest.approx(632.8e-9 * 1.2 / 0.25e-3, rel=1e-12)
    assert v.sello.verdict == "solo_numerico"


def test_young_con_intensidad():
    v = _calc(YOUNG, _con(YOUNG, intensidad_una_rendija_W_m2=2.0)).valores
    fase = 2 * math.pi * 0.25e-3 * 0.003 / (632.8e-9 * 1.2)
    assert v["intensidad_y_W_m2"] == pytest.approx(8.0 * math.cos(fase / 2) ** 2, rel=1e-12)
    assert v["intensidad_maxima_central_W_m2"] == 8.0


def test_snell_sin_prisma_no_devuelve_desviacion_cero():
    assert "desviacion_minima_prisma_deg" not in _calc(SNELL, M.MUESTRAS[SNELL]).valores
    v = _calc(SNELL, VARIANTES[SNELL][0]).valores
    assert v["desviacion_minima_prisma_deg"] == pytest.approx(math.degrees(2 * math.asin(0.75)) - 60.0, rel=1e-12)


def test_red_sin_numero_de_lineas_no_inventa_resolucion():
    v = _calc(DIFR, _sin(M.MUESTRAS[DIFR], "numero_lineas_iluminadas")).valores
    assert "poder_resolucion_R" not in v
    assert v["angulo_orden_m_deg"] == pytest.approx(math.degrees(math.asin(589e-9 * 600e3)), rel=1e-12)


def test_malus_haz_no_polarizado():
    v = _calc(POL, VARIANTES[POL][0]).valores
    assert v["intensidad_transmitida_final_W_m2"] == pytest.approx(100.0 / 2 * 0.5 * 0.5, rel=1e-12)


def test_doppler_observador_en_reposo_no_pide_su_sentido():
    v = _calc(DOPP, VARIANTES[DOPP][0]).valores
    assert v["frecuencia_percibida_hz"] == pytest.approx(1000.0 * 340.0 / 360.0, rel=1e-12)


def test_acustica_intensidad_nula_se_rechaza():
    # antes: 0 dB para I = 0 (log10(0) no existe)
    with pytest.raises(ValidationError, match="positiva"):
        _calc(ACU, _sin(VARIANTES[ACU][0], "presion_acustica_rms_Pa", intensidad_W_m2=0.0))


def test_lente_sin_potencia_es_limite_fisico():
    with pytest.raises(ValidationError, match="PHYSICAL_LIMIT"):
        _calc(LENTS, VARIANTES[LENTS][1] | {"radio_curvatura_R2_m": 0.2})


def test_abcd_con_interfaces_verifica_det_igual_a_n1_sobre_n2():
    # antes: se exigía det = 1 y una interfaz 1 -> 1.5 salía DISCREPANT aunque la matriz era correcta
    r = _calc(ABCD, {"elementos": [{"tipo": "dioptrio", "n1": 1.0, "n2": 1.5, "R": 0.1}]})
    assert r.valores["determinante"] == pytest.approx(1.0 / 1.5, rel=1e-12)
    assert r.sello.verdict == VERIFIED
    assert r.valores["C"] == pytest.approx(-(0.5) / (1.5 * 0.1), rel=1e-12)
