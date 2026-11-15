# SPDX-License-Identifier: MIT
"""CI-14: deducciones del nivel «Demostración» (con oráculo y mutaciones) y preguntas frecuentes (§16.8)."""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.circuits.spice import parse_spice
from academic_core.domain.circuits.tutor import demostraciones as DE
from academic_core.domain.circuits.tutor import explicable as X
from academic_core.domain.circuits.tutor import faq as FQ
from academic_core.domain.circuits.tutor import niveles as NV


@pytest.mark.parametrize("d", DE.CATALOGO, ids=lambda d: d.id)
def test_cada_deduccion_pasa_su_oraculo_independiente(d):
    ok, det = d.comprueba()
    assert ok, det
    assert "evidencia numérica" in d.comprobacion_texto() and "✔" in d.comprobacion_texto()
    assert len(d.pasos) >= 3 and all(isinstance(p, str) and p for p in d.pasos)


def test_el_catalogo_es_cerrado_y_sin_ids_repetidos():
    assert len(DE.CATALOGO) == 10 and len({d.id for d in DE.CATALOGO}) == 10
    assert set(DE.POR_ID) == {d.id for d in DE.CATALOGO}


# Mutaciones: una fórmula final equivocada **debe** hacer fallar el oráculo de su deducción.
MUTANTES = {
    "gm-diodo": [lambda i, Is: i / (2 * DE.VT), lambda i, Is: i * DE.VT, lambda i, Is: (i + Is) / DE.VT * 1.01],
    "divisor": [lambda vs, r1, r2: vs * r1 / (r1 + r2), lambda vs, r1, r2: vs * r2 / r1,
                lambda vs, r1, r2: vs * r2 / (r1 + r2) + 1e-3],
    "carga-rc": [lambda vs, r, c, t: vs * math.exp(-t / (r * c)), lambda vs, r, c, t: vs * (1 - math.exp(-t / (2 * r * c))),
                 lambda vs, r, c, t: vs * (1 - math.exp(-t / (r * c))) * 1.001],
    "fc-rc": [lambda r, c: 1 / (2 * r * c), lambda r, c: 1 / (r * c) * 2 * math.pi, lambda r, c: 1 / (r + c)],
    "rth": [lambda voc, isc: isc / voc, lambda voc, isc: voc * isc, lambda voc, isc: voc / isc * 1.001],
    "av-noinversor": [lambda rf, rg: rf / rg, lambda rf, rg: -rf / rg, lambda rf, rg: 1 + rf / rg + 1e-3],
    "rpi": [lambda beta, gm: beta * gm, lambda beta, gm: gm / beta, lambda beta, gm: (beta + 1) / gm],
    "buck": [lambda vin, d: vin / d, lambda vin, d: vin * (1 - d), lambda vin, d: vin * d * 1.01],
    "lambda-cuarto": [lambda z0, zl: z0 * zl, lambda z0, zl: (z0 + zl) / 2, lambda z0, zl: math.sqrt(z0 * zl) * 1.001],
    "gamma": [lambda z0, zl: (zl + z0) / (zl - z0), lambda z0, zl: (z0 - zl) / (z0 + zl), lambda z0, zl: zl / z0],
}


def test_hay_mutantes_para_cada_deduccion():
    assert set(MUTANTES) == set(DE.POR_ID)


@pytest.mark.parametrize("id_,k", [(i, k) for i, ms in MUTANTES.items() for k in range(len(ms))])
def test_una_formula_equivocada_hace_fallar_el_oraculo(id_, k):
    ok, det = DE.POR_ID[id_].comprueba(MUTANTES[id_][k])
    assert not ok, f"mutante {id_}/{k} sobrevivió: {det}"


def test_un_oraculo_que_lanza_es_un_fallo_no_un_exito():
    d = DE.POR_ID["divisor"]
    ok, det = d.comprueba(lambda *a: 1 / 0)
    assert not ok and "falló" in det
    ok, _ = d.comprueba(lambda *a: "x")
    assert not ok


NET = "div\nV1 IN 0 10\nR1 IN OUT 1k\nR2 OUT 0 2k\nR3 OUT 0 3k\n.end\n"


def test_aplicables_por_indicios_de_la_traza():
    e = X.desde_informe_dc(resolver_dc(parse_spice(NET)[0]))
    assert [d.id for d in DE.aplicables(e)] == ["divisor"]
    p = X.PasoE(1, "CALC", "x", "gm", "", "gm = 40 mS", "", "g_m del BJT en pequeña señal")
    e2 = X.Explicable("resultado", "x", "BJT", "x", (p,), (), (), X.SelloE("verificado", "m"), "")
    ids = [d.id for d in DE.aplicables(e2)]
    assert "gm-diodo" in ids and "rpi" in ids


def test_sin_deduccion_en_el_catalogo_lo_dice_y_no_inventa():
    p = X.PasoE(1, "CALC", "x", "paso cualquiera", "", "a = 3", "", "porque sí")
    e = X.Explicable("resultado", "x", "Cosa", "x", (p,), (X.ResultadoE("a", "3", "", "3"),), (),
                     X.SelloE("verificado", "m"), "")
    r = NV.explica(e, "demostracion")
    assert "no trae la deducción" in r.texto and "no se inventa" in r.texto


def test_el_texto_del_catalogo_no_lleva_cifras_de_la_resolucion():
    """El bloque de catálogo va fuera del verificador: no debe poder colar cifras de los datos."""
    import re
    for d in DE.CATALOGO:
        for paso in d.pasos:
            assert not re.search(r"\d{2,}|\d+\.\d+", paso), (d.id, paso)


# -- FAQ (§16.8) ---------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def ex():
    return X.desde_informe_dc(resolver_dc(parse_spice(NET)[0]))


@pytest.mark.parametrize("q,tipo", [
    ("¿Por qué usas nodos?", "por_que_metodo"), ("por que usas el metodo de mallas", "por_que_metodo"),
    ("¿Por qué este método?", "por_que_metodo"), ("¿por qué se elige MNA?", "por_que_metodo"),
    ("¿por qué C1 es un cortocircuito aquí?", "por_que_equivalente"),
    ("por que el condensador es un circuito abierto", "por_que_equivalente"),
    ("¿Qué pasa si β cae a la mitad?", "que_pasa_si"), ("que pasa si R2 se duplica", "que_pasa_si"),
    ("¿Es válido despreciar r_o?", "es_valido_despreciar"), ("se puede despreciar el efecto Early", "es_valido_despreciar"),
    ("¿por qué se supone esa hipótesis?", "por_que_hipotesis"),
])
def test_clasifica_las_preguntas_tipo(q, tipo):
    c = FQ.clasifica(q)
    assert c is not None and c[0] == tipo, (q, c)


@pytest.mark.parametrize("q", ["", "   ", None, 3, "¿Cuál es la capital de Francia?", "x" * 600, "hola"])
def test_lo_que_no_encaja_no_se_responde_con_plantilla(q, ex):
    assert FQ.clasifica(q) is None and FQ.responde(ex, q) is None


def test_que_pasa_si_extrae_componente_y_factor():
    t, p = FQ.clasifica("¿Qué pasa si R2 se duplica?")
    assert t == "que_pasa_si" and dict(p) == {"componente": "r2", "factor": "2"}
    t, p = FQ.clasifica("¿qué pasa si β cae a la mitad?")
    assert dict(p)["factor"] == "0.5"


def test_respuesta_trazable_al_paso_y_a_la_hipotesis(ex):
    r = FQ.responde(ex, "¿por qué usas mallas?")
    assert r.tipo == "por_que_metodo" and r.paso == 2
    assert "no se usó MALLAS, sino SERIE_PARALELO" in r.texto and ex.pasos[r.paso - 1].fase == "CHOOSE_METHOD"
    h = FQ.responde(ex, "¿por qué se supone esa hipótesis?")
    assert h.hipotesis == "red lineal: sin estados que suponer" and h.paso == 3
    sinh = FQ.responde(X.Explicable(**{**ex.__dict__, "hipotesis": (), "pasos": tuple(
        type(p)(**{**p.__dict__, "hipotesis": ()}) for p in ex.pasos)}), "¿por qué se supone eso?")
    assert FQ.SIN_RESPUESTA in sinh.texto


def test_cortocircuito_busca_en_la_traza_y_si_no_esta_no_inventa():
    p = X.PasoE(1, "ASSUME", "AC", "C1 → cortocircuito en media banda", "", "X_C = 0.8 Ω", "",
                "X_C = 1/(ωC) es mucho menor que R")
    e = X.Explicable("resultado", "x", "AC", "AC", (p,), (), (), X.SelloE("verificado", "m"), "")
    r = FQ.responde(e, "¿por qué C1 es un cortocircuito?")
    assert r.paso == 1 and "cortocircuito en media banda" in r.texto and "mucho menor" in r.texto
    r2 = FQ.responde(e, "¿por qué C9 es un cortocircuito?")
    assert FQ.SIN_RESPUESTA in r2.texto and r2.paso is None


def test_despreciar_responde_segun_el_estado_de_la_hipotesis(ex):
    def con(h, est):
        return X.Explicable(**{**ex.__dict__, "hipotesis": ((h, est),)})
    assert FQ.responde(con("se desprecia r_o", "CONFIRMADA"), "¿es válido despreciar r_o?").texto.startswith("Sí")
    assert FQ.responde(con("se desprecia r_o", "REFUTADA"), "¿es válido despreciar r_o?").texto.startswith("No: la hipótesis se refutó")
    assert "solo se supuso" in FQ.responde(con("se desprecia r_o", "SUPUESTA"), "¿es válido despreciar r_o?").texto
    assert FQ.SIN_RESPUESTA in FQ.responde(ex, "¿es válido despreciar r_o?").texto
