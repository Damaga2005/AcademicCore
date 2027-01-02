"""DL-13 corte 25: QM con el solver entero opcional (HiGHS, de ``scipy`` si está instalado; no es dependencia declarada).

Qué se comprueba:

- las 8 funciones de 10 variables medidas desde el corte 12 (semillas 10-17) quedan
  certificadas, también la 14 (antes sin certificar) y la 16 (antes 17 s);
- donde la poda propia ya demostraba el mínimo, el resultado es el mismo que sin HiGHS
  (mismas soluciones, ``certificado_por == "propio"``);
- evidencia **independiente** de HiGHS para la 14: la ramificación y poda del motor, con la
  cobertura de HiGHS como cota y su tope normal, demuestra por sí misma que no hay nada
  más barato;
- falla cerrado: sin ``scipy``, con un óptimo dudoso (hueco, cota dual, estado) o con una
  cobertura que no cubre, no hay certificado de HiGHS.

Límite: con la 16 el certificado es de HiGHS (la poda propia lo confirma en el corte 17,
con 17 s, fuera de esta prueba); el oráculo ILP de ``test_dl13_qm_poda`` también es HiGHS,
así que para la 16 no es independiente.
"""

from __future__ import annotations

import random
import sys
import types

import pytest

from academic_core.domain.digital.boolean import qm as Q

pytest.importorskip("scipy.optimize")


def _f10(semilla: int):
    rr = random.Random(semilla)
    unos = [i for i in range(1 << 10) if rr.random() < 0.4]
    dc = [i for i in range(1 << 10) if i not in unos and rr.random() < 0.1]
    return unos, dc


#: (literales, términos) de cada semilla, de la tabla de §3.17 (programación lineal entera)
MINIMOS = {10: (1152, 140), 11: (1142, 140), 12: (1119, 139), 13: (1244, 151),
           14: (1199, 148), 15: (1229, 149), 16: (1163, 144), 17: (1163, 143)}


@pytest.mark.parametrize("semilla", sorted(MINIMOS))
def test_diez_variables_todas_certificadas(semilla):
    r = Q.quine_mccluskey(10, *_f10(semilla))
    assert r.certificado
    assert (r.minima.coste.literales, r.minima.coste.terminos) == MINIMOS[semilla]
    if semilla in (14, 16):
        assert r.certificado_por == "highs"
        assert not r.todas_las_soluciones and len(r.soluciones) == 1
        assert "HiGHS" in r.sello and "puede haber más" in r.sello
    else:
        assert r.certificado_por == "propio" and len(r.soluciones) == Q.MAX_SOLUCIONES


@pytest.fixture()
def sin_scipy(monkeypatch):
    for nombre in ("scipy", "scipy.optimize", "scipy.sparse"):
        monkeypatch.setitem(sys.modules, nombre, None)


def test_sin_scipy_es_como_antes(sin_scipy):
    r = Q.quine_mccluskey(10, *_f10(14))
    assert not r.certificado and r.certificado_por == "propio"
    assert "no certificada" in r.sello


@pytest.mark.parametrize("semilla", [10, 12])
def test_con_y_sin_highs_mismas_soluciones(monkeypatch, semilla):
    con = Q.quine_mccluskey(10, *_f10(semilla))
    monkeypatch.setattr(Q, "_cobertura_highs", lambda *a: None)
    sin = Q.quine_mccluskey(10, *_f10(semilla))
    assert con.certificado and sin.certificado
    assert con.minima.coste == sin.minima.coste
    assert con.todas_las_soluciones == sin.todas_las_soluciones
    if con.todas_las_soluciones:
        assert {s.implicantes for s in con.soluciones} == {s.implicantes for s in sin.soluciones}


def test_la_poda_propia_confirma_a_highs_en_la_14(monkeypatch):
    """Independiente de HiGHS: el motor, con la cobertura de HiGHS como cota y su tope de
    siempre, termina la búsqueda: ninguna cobertura cuesta menos."""
    capt = {}
    original = Q._cobertura_minima

    def espia(cols, base, cota, forma, criterio, not_gratis, et, *a, **k):
        capt.update(cols=cols, base=base, cota=cota, forma=forma, criterio=criterio,
                    not_gratis=not_gratis, et=et)
        return original(cols, base, cota, forma, criterio, not_gratis, et, *a, **k)

    monkeypatch.setattr(Q, "_cobertura_minima", espia)
    unos, dc = _f10(14)
    r = Q.quine_mccluskey(10, unos, dc)
    assert r.certificado_por == "highs"
    hallados, completo, _todas = original(capt["cols"], capt["base"], capt["cota"],
                                          capt["forma"], capt["criterio"],
                                          capt["not_gratis"], capt["et"])
    assert completo
    mejor = Q.coste_de(hallados[0]).clave("literales")
    assert mejor == r.minima.coste.clave("literales") == MINIMOS[14]


def _falso_milp(**cambios):
    import numpy as np
    from scipy import optimize

    real = optimize.milp

    def milp(*a, **k):
        r = real(*a, **k)
        d = {"status": r.status, "x": r.x, "fun": r.fun, "mip_gap": r.mip_gap,
             "mip_dual_bound": r.mip_dual_bound}
        d.update(cambios)
        if cambios.get("x") == "vacia":
            d["x"] = np.zeros_like(r.x)
            d["fun"] = 0.0
        return types.SimpleNamespace(**d)
    return milp


@pytest.mark.parametrize("cambio", [
    {"status": 1}, {"mip_gap": 0.01}, {"mip_dual_bound": 0.0}, {"x": "vacia"}, {"x": None},
])
def test_falla_cerrado_si_highs_no_demuestra(monkeypatch, cambio):
    from scipy import optimize
    monkeypatch.setattr(optimize, "milp", _falso_milp(**cambio))
    r = Q.quine_mccluskey(10, *_f10(14))
    assert not r.certificado and r.certificado_por == "propio"


def test_highs_solo_con_criterios_aditivos(monkeypatch):
    llamadas = []
    monkeypatch.setattr(Q, "_cobertura_highs", lambda *a: llamadas.append(a))
    rnd = random.Random(7)
    unos = [i for i in range(1 << 8) if rnd.random() < 0.45]
    Q.quine_mccluskey(8, unos, criterio="puertas")
    assert llamadas == []


@pytest.mark.perf
def test_r2_diez_variables_menos_de_10_s():
    from tests.test_dl13_rendimiento import _medir_qm
    medidas = _medir_qm(10, sorted(MINIMOS), 120)
    print(f"\nQM de 10 variables con HiGHS: {medidas}")
    assert len(medidas) == len(MINIMOS)
    assert all(c and t < 10.0 for _sd, t, c in medidas)


def test_con_tope_minimo_certifica_highs_sin_pasar_el_tope(monkeypatch):
    # la poda con HiGHS nunca usa más nodos que el tope normal del criterio
    monkeypatch.setattr(Q, "MAX_PETRICK_ESCRITO", 1)
    monkeypatch.setattr(Q, "MAX_NODOS", 1)
    res = Q.quine_mccluskey(3, [0, 1, 2, 5, 6, 7])
    assert res.certificado and res.certificado_por == "highs"
    assert any("HiGHS" in t for t in res.petrick)
    assert (res.minima.coste.literales, res.minima.coste.terminos) == (6, 3)
