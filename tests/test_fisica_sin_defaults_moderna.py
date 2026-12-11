# SPDX-License-Identifier: MIT
"""Tanda D7: física moderna (relatividad, nuclear, partículas, cuántica, estado sólido) y errores, sin defaults.

Ámbito: los 3 ficheros de ``MODULOS``: 8 operaciones.

1. Puerta estática (AST): ningún ``.get(clave, valor)`` en esos ficheros.
2. Todas sus operaciones tienen muestra completa; las variantes recorren las ramas que la muestra no toca.
3. Ablación: quitar cualquier clave hace fallar el cálculo, salvo los opcionales declarados.
4. Selectores cerrados (antes cualquier modo desconocido era radiactividad).
5. Ramas que fijaban un valor (0,8 c, helio-4, T½ = 60 s) piden el dato.
6. Regresiones: el modo de partículas comprueba de verdad la conservación (antes daba «permitida» siempre);
   la barrera con E ≥ V0 ya no da T = 1; los errores con a = 0 ya no salen exactos.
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
MODULOS = ("relativitat_nuclear_particules", "cuantica_estat_solid", "errores")
NUC = "calculadora_fisica_nuclear_i_particules"
REL = "calculadora_fisica_relativista_especial"
SCH = "calculadora_schrodinger_pou_i_tunel"
ERR = "propagacion_errores"
HBAR = 1.054571817e-34
QE = 1.602176634e-19
ME = 9.1093837015e-31

VARIANTES = {
    ERR: [
        {"operacion": "suma", "a": 1.0, "delta_a": 0.1, "b": 2.0, "delta_b": 0.2},
        {"operacion": "cociente", "a": 10.0, "delta_a": 0.1, "b": 4.0, "delta_b": 0.2},
        {"operacion": "potencia", "a": 3.0, "delta_a": 0.1, "n": 2.0},
    ],
    SCH: [
        {"masa_particula_kg": ME, "ancho_pozo_nm": 1.0, "nivel_n": 1},
        {"masa_particula_kg": ME, "ancho_pozo_nm": 1.0, "nivel_n": 1, "v0_barrera_ev": 1.0, "e_particula_ev": 3.0,
         "ancho_barrera_nm": 0.5},
    ],
    REL: [
        {"velocidad_m_s": 2.0e8, "masa_en_reposo_kg": ME},
        {"factor_gamma": 2.0, "masa_en_reposo_kg": ME},
        {"energia_cinetica_eV": 1.0e6, "masa_en_reposo_kg": ME},
    ],
    NUC: [
        {"modo": "bohr", "n1": 2, "n2": 3},
        {"modo": "bohr", "n1": 1, "n2": 2, "particula_m_kg": ME, "particula_V_acelerador": 100.0,
         "particula_q_C": QE},
        {"modo": "defecto_masa", "Z_protones": 2, "A_nucleones": 4, "masa_atomo_u": 4.002602},
        {"modo": "fusion", "masas_reactivos_u": [2.014102, 3.016049], "masas_productos_u": [4.002602, 1.008665]},
        {"modo": "particulas", "proceso": "desintegracion_beta_menos"},
        {"modo": "particulas", "reactivos": ["pion+"], "productos": ["mu+", "nu_mu"]},
        {"modo": "radiactividad", "t_tiempo_s": 1000.0, "periodo_semidesintegracion_s": 500.0, "N0": 1.0e20},
    ],
}

#: claves que pueden faltar sin que el motor invente nada (motivo de cada una)
OPCIONALES = {
    ("calculadora_radiacio_cos_negre_planck", "area_m2"): "solo añade la potencia total (antes 1 m²)",
    ("calculadora_radiacio_cos_negre_planck", "lambda_eval_m"): "solo añade la densidad espectral (antes 500 nm)",
    (REL, "tiempo_propio_s"): "solo añade el tiempo dilatado (antes 1 µs)",
    (REL, "longitud_propia_m"): "solo añade la longitud contraída (antes 100 m)",
    (NUC, "particula_m_kg"): "solo añade la longitud de onda de De Broglie",
    (NUC, "particula_V_acelerador"): "ídem",
}
#: la barrera es un bloque opcional, pero con sus tres datos: quitar uno solo debe fallar
TUNEL = ("v0_barrera_ev", "e_particula_ev", "ancho_barrera_nm")


def _calc(op, entrada):
    return C.calcular({"operacion": op, "entrada": entrada})


def _ops():
    return [op for op, fn in C.OPERACIONES.items() if fn.__module__.rsplit(".", 1)[-1] in MODULOS]


def _sin(entrada, *claves, **extra):
    return {k: v for k, v in entrada.items() if k not in claves} | extra


def test_moderna_no_tiene_get_con_valor_por_defecto():
    hallados = []
    for mod in MODULOS:
        for n in ast.walk(ast.parse((RAIZ / f"{mod}.py").read_text(encoding="utf-8"))):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "get" \
                    and len(n.args) >= 2:
                hallados.append(f"{mod}.py:{n.lineno}: {ast.unparse(n)[:80]}")
    assert hallados == []


def test_toda_operacion_tiene_muestra_y_las_variantes_calculan():
    ops = _ops()
    assert len(ops) == 10  # +regresion_experimental y calibracion_instrumento (oleada 4)
    for op in ops:
        _calc(op, M.MUESTRAS[op])
    for op, lista in VARIANTES.items():
        assert op in ops
        for e in lista:
            _calc(op, e)


def _entradas():
    for op in _ops():
        yield op, M.MUESTRAS[op]
        for e in VARIANTES.get(op, []):
            yield op, e


def test_ablacion_quitar_cualquier_dato_hace_fallar():
    sobreviven, total = [], 0
    for op, base in _entradas():
        for clave in base:
            total += 1
            try:
                _calc(op, {k: v for k, v in base.items() if k != clave})
            except (ValidationError, UnsupportedError):
                continue
            if (op, clave) not in OPCIONALES:
                sobreviven.append((op, clave))
    assert sobreviven == []
    assert total >= 75, total


def test_barrera_a_medias_falla_y_sin_barrera_no_la_inventa():
    base = M.MUESTRAS[SCH]
    for k in TUNEL:
        with pytest.raises(ValidationError, match="MISSING_INPUT"):
            _calc(SCH, _sin(base, k))
    v = _calc(SCH, _sin(base, *TUNEL)).valores
    assert "coeficiente_transmision_tunel" not in v  # antes: barrera de 5 eV, E = 2 eV, 0,5 nm


MODOS_DESCONOCIDOS = [
    (NUC, {"modo": "xx"}),                                          # antes: radiactividad
    (NUC, {"modo": "particulas", "proceso": "xx"}),                  # antes: «permitida» sin mirar
    (NUC, {"modo": "particulas", "reactivos": ["kaon"], "productos": ["pion+"]}),
    (ERR, M.MUESTRAS[ERR] | {"operacion": "xx"}),
]


@pytest.mark.parametrize(("op", "entrada"), MODOS_DESCONOCIDOS,
                         ids=[f"{e[0]}-{i}" for i, e in enumerate(MODOS_DESCONOCIDOS)])
def test_modo_desconocido_se_rechaza(op, entrada):
    with pytest.raises((ValidationError, UnsupportedError), match="no soportad|desconocida"):
        _calc(op, entrada)


SIN_DATO = [
    (REL, {"masa_en_reposo_kg": ME}, "«beta» o «velocidad_m_s»"),                           # antes: 0,8 c
    (NUC, {"modo": "defecto_masa", "Z": 2, "A": 4}, "«masa_nucleo_u» o «masa_atomo_u»"),    # antes: helio-4
    (NUC, {"modo": "radiactividad", "t": 1.0, "N0": 1.0}, "«periodo_semidesintegracion_s»"),  # antes: 60 s
    (NUC, {"modo": "particulas"}, "«proceso» o «reactivos y productos»"),                   # antes: beta menos
    (NUC, _sin(VARIANTES[NUC][1], "particula_q_C"), "«particula_q_C»"),                     # antes: carga del e
]


@pytest.mark.parametrize(("op", "entrada", "mensaje"), SIN_DATO, ids=[f"{e[0]}-{i}" for i, e in enumerate(SIN_DATO)])
def test_sin_dato_se_pide_y_se_nombran_sus_formas(op, entrada, mensaje):
    with pytest.raises(ValidationError, match="MISSING_INPUT.*" + mensaje):
        _calc(op, entrada)


# --- regresiones ----------------------------------------------------------------------------

@pytest.mark.parametrize(("reactivos", "productos", "permitida", "falla"), [
    (["neutron"], ["proton", "e-", "anti_nu_e"], True, None),
    (["neutron"], ["proton", "e-"], False, "conserva_leptonico"),      # falta el antineutrino
    (["proton"], ["neutron", "e+"], False, "conserva_leptonico"),
    (["neutron"], ["proton", "e+", "anti_nu_e"], False, "conserva_carga"),
    (["pion+"], ["mu+", "nu_mu"], True, None),
    (["proton"], ["pion+", "foton"], False, "conserva_barionico"),
])
def test_particulas_comprueba_la_conservacion(reactivos, productos, permitida, falla):
    # antes: cualquier proceso salía «permitido» y verificado sin comprobar nada
    r = _calc(NUC, {"modo": "particulas", "reactivos": reactivos, "productos": productos})
    assert r.valores["reaccion_permitida"] is permitida
    if falla:
        assert r.valores[falla] is False
    assert r.sello.verdict == VERIFIED  # las cargas de los hadrones por quarks cuadran con el catálogo


def test_barrera_por_encima_de_v0_no_transmite_todo():
    # antes: E >= V0 daba T = 1 y R = 0
    v = _calc(SCH, VARIANTES[SCH][1]).valores
    k2 = math.sqrt(2 * ME * (3.0 - 1.0) * QE) / HBAR
    t = 1.0 / (1.0 + (1.0 * QE) ** 2 * math.sin(k2 * 0.5e-9) ** 2 / (4 * 3.0 * QE * 2.0 * QE))
    assert v["coeficiente_transmision_tunel"] == pytest.approx(t, rel=1e-12)
    assert v["coeficiente_transmision_tunel"] < 1.0


def test_pozo_en_n1_no_inventa_foton():
    v = _calc(SCH, VARIANTES[SCH][0]).valores
    assert "lambda_fot_transicion_nm" not in v  # antes: λ = 0


def test_relatividad_sin_tiempo_ni_longitud_propios():
    v = _calc(REL, VARIANTES[REL][1]).valores
    assert "tiempo_dilatado_s" not in v and "longitud_contraida_m" not in v


def test_producto_con_a_nulo_no_sale_exacto():
    # antes: error relativo de a tomado como 0 -> incertidumbre solo de b, con c = 0 -> 0
    v = _calc(ERR, {"operacion": "producto", "a": 0.0, "delta_a": 0.1, "b": 5.0, "delta_b": 0.2}).valores
    assert v["incertidumbre_absoluta"] == pytest.approx(5.0 * 0.1, rel=1e-12)
    assert "error_relativo_porcentaje" not in v


def test_cociente_coincide_con_errores_relativos():
    r = _calc(ERR, VARIANTES[ERR][1])
    assert r.valores["incertidumbre_absoluta"] == pytest.approx((0.1 / 10 + 0.2 / 4) * 2.5, rel=1e-12)
    assert r.sello.verdict == VERIFIED


def test_suma_nula_sin_error_relativo():
    v = _calc(ERR, {"operacion": "resta", "a": 1.0, "delta_a": 0.1, "b": 1.0, "delta_b": 0.1}).valores
    assert "error_relativo_porcentaje" not in v  # antes: 0 %


def test_planck_sin_area_ni_lambda_no_inventa_potencia_ni_espectro():
    # antes: área de 1 m² y λ = 500 nm por defecto
    v = _calc("calculadora_radiacio_cos_negre_planck", {"temperatura_k": 5800.0, "emisividad": 1.0}).valores
    assert "potencia_total_w" not in v and "radianza_espectral_w_m3" not in v
    assert v["intensidad_total_w_m2"] == pytest.approx(5.670374419e-8 * 5800.0**4, rel=1e-6)


def test_puerta_global_ningun_fichero_de_fisica_tiene_get_con_valor():
    # Cierre de D1-D7: todo physics/ salvo el sobre de la petición en calculadoras.py (8 lecturas de
    # «operacion», «entrada», «valores»…, que no son datos físicos; ver FISICA-DATOS-OBLIGATORIOS.md §1)
    hallados = []
    for f in sorted(RAIZ.glob("*.py")):
        if f.name == "calculadoras.py":
            continue
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "get" \
                    and len(n.args) >= 2:
                hallados.append(f"{f.name}:{n.lineno}: {ast.unparse(n)[:80]}")
    assert hallados == []
