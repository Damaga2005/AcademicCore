# SPDX-License-Identifier: MIT
"""Las fórmulas del desarrollo (``physics/desarrollo*.py``).

Tres comprobaciones distintas: la fórmula coincide con el motor en todos los casos y con
otros datos; SymPy lee la línea escrita y le sale el resultado escrito; y, si el motor diera
otra cosa, la línea se calla. Que la fórmula y el motor coincidan no prueba que los dos
tengan razón: son leyes de libro, pero no problemas oficiales.
"""

from __future__ import annotations

import copy
import math
import random
import re

import pytest

from academic_core.application.physics_catalog import TITLES
from academic_core.domain.circuits.physics import desarrollo as D
from academic_core.domain.circuits.physics import latex_fisica as LF
from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.variantes import casos, datos

LEYES = D.leyes()
CASOS = [(op, c) for op in LEYES for c in ([v for v, _ in casos(op)] or [""])]
#: casos sin fórmula: se cuentan los estados uno a uno
SIN = {("degeneracion_sistema_cuantico", "caja_3d_cubica")}


def _motor(op, entrada):
    return calcular({"operacion": op, "entrada": entrada})


def test_todas_las_operaciones_existen():
    assert not set(LEYES) - set(TITLES)
    assert len(LEYES) >= 145


@pytest.mark.parametrize("op, caso", CASOS, ids=lambda x: str(x))
def test_la_formula_da_lo_mismo_que_el_motor(op, caso):
    entrada = datos(op, caso)
    fuera: list = []
    pasos = D.desarrollo(op, entrada, _motor(op, entrada).valores, fuera)
    assert not fuera
    assert bool(pasos) == ((op, caso) not in SIN)
    assert all(titulo and lineas for titulo, lineas in pasos)


def _mueve(x, azar):
    if isinstance(x, dict):
        return {k: _mueve(v, azar) for k, v in x.items()}
    if isinstance(x, list):
        return [_mueve(v, azar) for v in x]
    return x * azar.uniform(0.85, 1.2) if isinstance(x, float) and x else x


def test_tambien_con_otros_datos():
    """Con los números del ejemplo una fórmula mala puede acertar por casualidad (un 1, un 0…)."""
    azar, vistos, malos, sin_mover = random.Random(3), 0, [], set()
    for op, caso in CASOS:
        base, bien = datos(op, caso), 0
        for _ in range(4):
            entrada = _mueve(copy.deepcopy(base), azar)
            try:
                r = _motor(op, entrada)
            except Exception:  # noqa: BLE001 - datos que el motor rechaza (ángulos, sumas que no cuadran)
                continue
            if not r.ok:
                continue
            fuera: list = []
            D.desarrollo(op, entrada, r.valores, fuera)
            bien += 1
            vistos += 1
            malos += [(op, caso, *f) for f in fuera]
        if not bien:
            sin_mover.add((op, caso))
    assert not malos
    assert vistos > 800
    assert len(sin_mover) < 20, sorted(sin_mover)


def test_sympy_lee_cada_linea_y_le_sale_el_resultado():
    from tests.fisica_latex_comun import oraculo

    class Paso:
        def __init__(self, linea):
            self.latex, self.rule = linea, "desarrollo"

    pasos = []
    for op, caso in CASOS:
        entrada = datos(op, caso)
        leyes_escritas = {x for ley in LEYES[op] if all(entrada.get(k) == v for k, v in ley.si.items()) for _t, que, x in (ley.segun(entrada)[1] if ley.segun else ley.lineas) if not que}
        for _t, lineas in D.desarrollo(op, entrada, _motor(op, entrada).valores):
            lineas = [x for x in lineas if x not in leyes_escritas]
            pasos += [(op, None, Paso(x)) for x in lineas]
    comprobadas, _sensibles, fallos = oraculo(pasos)
    # «1 − 1 ≈ 0»: SymPy evalúa la resta con un resto de 1e-165
    assert not [f for f in fallos if not re.search(r"\(\[\(\d\.\d+e-1\d\d\+0j\)\] ≠ \[0j\]\)$", f)]
    assert comprobadas > 900


def test_si_el_motor_dice_otra_cosa_la_linea_se_calla():
    op = "calculadora_lents_primes_i_dioptres"
    entrada = datos(op, "lente_delgada")
    valores = dict(_motor(op, entrada).valores)
    lineas = [x for _t, ls in D.desarrollo(op, entrada, valores) for x in ls]
    assert any(x.startswith(r"s'\;=\;\frac{s\,f'}") for x in lineas)
    assert any(x.endswith(r"\;=\;0.6\,\mathrm{m}") for x in lineas)       # exacto: «=», no «≈»
    valores["posicion_imagen_s_prima_m"] = 0.61
    fuera: list = []
    lineas = [x for _t, ls in D.desarrollo(op, entrada, valores, fuera) for x in ls]
    assert not any(x.startswith(r"s'\;=\;\frac{s\,f'}") for x in lineas)
    assert "posicion" not in str(fuera) and fuera[0][0] == "i"


@pytest.mark.parametrize("tex, valor", [
    (r"\frac{1}{2}·«a»^{2}", 8.0), (r"-«a»^{2}", -16.0), (r"2·\left|«b» - «a»\right|", 14.0), (r"\sqrt[3]{2·«a»}", 2.0), (r"\sin^{2} «c» + \cos^{2}\left(«c»\right)", 1.0),
    (r"10·\log_{10}\left(\frac{«a»}{4·10^{-2}}\right)", 20.0), (r"«a»·\left(1 - «b»\right)·\exp\left(-0\right)", 16.0), (r"\left(«a» - 1\right)^{«b» + 5}", 9.0),
])
def test_evaluar_una_plantilla(tex, valor):
    assert D.evalua(tex, {"a": 4.0, "b": -3.0, "c": 0.7}) == pytest.approx(valor)


@pytest.mark.parametrize("tex", [r"«a»·", r"\int «a»", r"\left(«a»", "«a»)"])
def test_una_plantilla_mal_escrita_no_pasa(tex):
    with pytest.raises((ValueError, IndexError)):
        D.evalua(tex, {"a": 4.0})


def test_ninguna_formula_sobra():
    """Cada línea con cuenta se enseña en algún caso: si no, sería una fórmula sin probar."""
    #: comparten la tabla con otra operación que sí da ese resultado
    compartidas = {"rodadura_plano_inclinado", "calculadora_sistemes_particules_colisions_general"}
    muertas = []
    for op, leyes in LEYES.items():
        if op in compartidas:
            continue
        entradas = [datos(op, c) for c in ([v for v, _ in casos(op)] or [""])]
        resueltas = [(e, _motor(op, e).valores) for e in entradas]
        for ley in leyes:
            suyas = [(e, v) for e, v in resueltas if all(e.get(k) == x for k, x in ley.si.items())]
            if not suyas:
                if ley.si.get("rama") != "P":               # la rama P no viene de ejemplo: se prueba abajo
                    muertas.append((op, dict(ley.si)))
                continue
            simbolos, lineas = ley.segun(suyas[0][0]) if ley.segun else (ley.simbolos, ley.lineas)
            for _t, que, plantilla in lineas:
                if que and not any(_sale(op, ley, e, v, simbolos[que].split("|")[0], plantilla) for e, v in suyas):
                    muertas.append((op, que, plantilla))
    assert not muertas


def _sale(op, ley, entrada, valores, simbolo, plantilla) -> bool:
    simbolos = (ley.segun(entrada) if ley.segun else (ley.simbolos, ()))[0]
    forma = LF._sustituye(plantilla, {k: (s.split("|")[0], 0.0) for k, s in simbolos.items()}, numerica=False)
    return any(x.startswith(rf"{simbolo}\;=\;{forma}") for _t, ls in D._aplica(ley, entrada, valores, None) for x in ls)


def test_rama_p_de_una_molecula():
    op = "niveles_moleculares_rotovibracionales"
    entrada = datos(op, "") | {"rama": "P", "J_inicial": 2}
    fuera: list = []
    assert D.desarrollo(op, entrada, _motor(op, entrada).valores, fuera) and not fuera


def test_momento_en_el_umbral_de_produccion():
    # E² = (pc)² + (mc²)²: con protones, p c = √(E² − (m c²)²)
    c, m = 299792458.0, 1.67262192369e-27
    r = _motor("umbral_produccion_relativista", {"masa_proyectil_kg": m, "masa_blanco_kg": m, "masa_total_productos_kg": 4 * m})
    assert r.valores["momento_en_umbral_kg_m_s"] == pytest.approx(math.sqrt(48) * m * c, rel=1e-9)   # E = 7 m c²


def test_bola_de_billar_golpeada_arriba():
    # F + f = M a y F h − f R = (2/5) M R a: con h = R salen a = 10F/7M y f = 3F/7, hacia delante
    r = _motor("rodadura_billar", {"g": 9.81, "M": 0.2, "R": 0.03, "h": 0.03, "F": 1.4, "mu": 0.5})
    assert r.valores["fuerza_rozamiento_Fr"] == pytest.approx(0.6)
    assert r.valores["aceleracion_CM"] == pytest.approx(10.0)
    assert r.sello.verdict == "verificado"


def test_focales_de_un_sistema_no_simetrico():
    # propagación de 2 cm y lente de 10 cm: el rayo paralelo corta el eje a 10 cm de la salida,
    # y el foco anterior queda a 10 − 2 = 8 cm de la entrada
    r = _motor("calculadora_optica_matricial_abcd", {"elementos": [{"tipo": "propagacion", "d": 0.02}, {"tipo": "lente", "f": 0.1}]})
    assert r.valores["focal_posterior_m"] == pytest.approx(0.10)
    assert r.valores["focal_frontal_m"] == pytest.approx(0.08)


def test_una_aleta_que_se_calienta_tiene_la_misma_eficiencia():
    op = "aleta_e_intercambiador_cruzado"
    entrada = datos(op, "aleta")
    al_reves = entrada | {"T_base_K": entrada["T_fluido_K"], "T_fluido_K": entrada["T_base_K"]}
    assert _motor(op, al_reves).valores["eficiencia_aleta"] == pytest.approx(_motor(op, entrada).valores["eficiencia_aleta"])
