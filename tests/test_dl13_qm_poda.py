"""DL-13 (R2, §16.3): mínimo de Quine-McCluskey por ramificación y poda.

Cuando el método de Petrick tendría más de ``MAX_PETRICK_ESCRITO`` productos, el núcleo cíclico se
resuelve con ``_cobertura_minima`` (ramificación y poda exacta). Evidencia:

1. **Oráculo de fuerza bruta** (el de DL-2, independiente de QM: recorre coberturas con
   cualquier implicante): todas las funciones de 3 variables y 4 variables al azar, forzando
   que todo núcleo vaya por la poda (``MAX_PETRICK_ESCRITO = 0``): mismo mínimo y mismas soluciones.
2. **Diferencial frente a Petrick** (que enumera todas las coberturas irredundantes): de 4 a
   6 variables, los cinco criterios de coste, SOP y POS, NOT gratis o no: mismas soluciones.
3. **Programación lineal entera** (``scipy.optimize.milp``/HiGHS, sin nada de QM: los
   implicantes se sacan recorriendo los 3^n cubos): el mínimo de literales y términos de
   funciones de 8 variables al azar coincide con el certificado.
4. Topes que fallan cerrado (nodos), cancelación, progreso y lista de soluciones recortada.

No prueba la exactitud para toda función: solo para las enumeradas o generadas aquí.
"""
from __future__ import annotations

import itertools
import random
import sys
from pathlib import Path

import pytest

import academic_core.domain.digital.boolean.qm as Q
from academic_core.domain.digital.boolean.qm import QMCancelado, quine_mccluskey

sys.path.insert(0, str(Path(__file__).parent))
from test_dl2_karnaugh_qm import oraculo_minimos

CRITERIOS = tuple(Q.CRITERIOS)


def _patrones(res):
    return {frozenset(p.patron for p in s.implicantes) for s in res.soluciones}


def _al_azar(rnd: random.Random, n: int, p1=0.45, px=0.15):
    unos = [i for i in range(1 << n) if rnd.random() < p1]
    dc = [i for i in range(1 << n) if i not in unos and rnd.random() < px]
    return unos, dc


@pytest.fixture
def solo_poda(monkeypatch):
    """Todo núcleo cíclico por la ramificación y poda."""
    monkeypatch.setattr(Q, "MAX_PETRICK_ESCRITO", 0)


# -- 1. fuerza bruta ---------------------------------------------------------------------

def test_poda_todas_las_funciones_de_3_variables(solo_poda):
    for f in range(256):
        unos = [r for r in range(8) if (f >> r) & 1]
        res = quine_mccluskey(3, unos)
        best, sols = oraculo_minimos(3, unos)
        assert res.certificado and res.todas_las_soluciones
        assert (res.minima.coste.literales, res.minima.coste.terminos) == best, unos
        assert _patrones(res) == sols, unos


@pytest.mark.parametrize("semilla", range(40))
def test_poda_4_variables_con_indiferentes(solo_poda, semilla):
    rnd = random.Random(semilla)
    while True:      # se vuelve a sortear (determinista) si sale del alcance del oráculo
        unos, dc = _al_azar(rnd, 4)
        forma = rnd.choice(("sop", "pos"))
        try:
            best, sols = oraculo_minimos(4, unos, dc, forma)
            break
        except AssertionError:      # ≥ 5 términos: el oráculo no llega
            continue
    res = quine_mccluskey(4, unos, dc, forma=forma)
    assert (res.minima.coste.literales, res.minima.coste.terminos) == best
    assert _patrones(res) == sols


def test_la_poda_se_usa_de_verdad(solo_poda):
    """Sin esto, los dos tests anteriores podrían estar pasando por Petrick."""
    res = quine_mccluskey(3, [0, 1, 2, 5, 6, 7])
    assert any("ramificación y poda" in t for t in res.petrick)


# -- 2. frente a Petrick -----------------------------------------------------------------

@pytest.mark.parametrize("semilla", range(60))
def test_poda_igual_que_petrick(monkeypatch, semilla):
    rnd = random.Random(1000 + semilla)
    n = rnd.choice((4, 5, 5, 6))
    unos, dc = _al_azar(rnd, n, 0.5, 0.1)
    kw = {"forma": rnd.choice(("sop", "pos")), "criterio": CRITERIOS[semilla % len(CRITERIOS)],
          "not_gratis": rnd.random() < 0.5}
    monkeypatch.setattr(Q, "MAX_PETRICK_ESCRITO", 10**9)
    petrick = quine_mccluskey(n, unos, dc, **kw)
    monkeypatch.setattr(Q, "MAX_PETRICK_ESCRITO", 0)
    monkeypatch.setattr(Q, "MAX_SOLUCIONES", 10**6)
    poda = quine_mccluskey(n, unos, dc, **kw)
    assert petrick.certificado and poda.certificado and poda.todas_las_soluciones
    assert poda.minima.coste.clave(kw["criterio"]) == petrick.minima.coste.clave(kw["criterio"])
    assert _patrones(poda) == _patrones(petrick)


# -- 3. programación lineal entera (independiente de QM) ---------------------------------

def _minimo_ilp(n: int, unos, dc, terminos_primero: bool = False) -> tuple[int, int]:
    np = pytest.importorskip("numpy")
    opt = pytest.importorskip("scipy.optimize")
    from scipy.sparse import lil_matrix
    permitidos = set(unos) | set(dc)
    cubos = []
    for c in itertools.product((0, 1, None), repeat=n):
        fijos = [(n - 1 - k, v) for k, v in enumerate(c) if v is not None]
        libres = [n - 1 - k for k, v in enumerate(c) if v is None]
        base = sum(v << b for b, v in fijos)
        ms = {base | sum(1 << libres[i] for i in range(len(libres)) if (s >> i) & 1)
              for s in range(1 << len(libres))}
        if ms <= permitidos and ms & set(unos):
            cubos.append((ms, len(fijos)))
    cols = sorted(unos)
    a = lil_matrix((len(cols), len(cubos)))
    fila = {m: i for i, m in enumerate(cols)}
    for j, (ms, _l) in enumerate(cubos):
        for m in ms:
            if m in fila:
                a[fila[m], j] = 1
    peso = 10000                             # mayor que cualquier suma de la otra componente
    c = np.array([peso + lits if terminos_primero else lits * peso + 1 for _ms, lits in cubos],
                 dtype=float)
    r = opt.milp(c, constraints=opt.LinearConstraint(a.tocsr(), lb=1, ub=np.inf),
                 integrality=np.ones(len(cubos)), bounds=opt.Bounds(0, 1))
    assert r.success, r.message
    v = round(r.fun)
    return v // peso, v % peso


@pytest.mark.parametrize("semilla", range(8))
def test_ocho_variables_frente_a_programacion_lineal_entera(semilla):
    rnd = random.Random(2000 + semilla)
    unos, dc = _al_azar(rnd, 8, 0.4, 0.1)
    res = quine_mccluskey(8, unos, dc)
    if not res.certificado:
        pytest.fail("sin certificado: no se puede comparar el mínimo")
    assert (res.minima.coste.literales, res.minima.coste.terminos) == _minimo_ilp(8, unos, dc)


@pytest.mark.parametrize("semilla", [10, 11, 12, 13, 15, 17])
def test_diez_variables_frente_a_programacion_lineal_entera(semilla):
    """DL-13 corte 12: con la cota lagrangiana, funciones de 10 variables (núcleo cíclico de
    unas 300 columnas) quedan certificadas; el mínimo coincide con HiGHS. Son las mismas
    funciones al azar que R2 (40 % unos, 10 % X). Corte 17: con la dominancia de filas en cada
    nodo, también la 10 (la de R2), la 11, la 15 y la 17, todas en ~1-2 s."""
    rr = random.Random(semilla)
    unos = [i for i in range(1 << 10) if rr.random() < 0.4]
    dc = [i for i in range(1 << 10) if i not in unos and rr.random() < 0.1]
    res = quine_mccluskey(10, unos, dc)
    assert res.certificado
    assert (res.minima.coste.literales, res.minima.coste.terminos) == _minimo_ilp(10, unos, dc)


@pytest.mark.parametrize("semilla", range(6))
@pytest.mark.parametrize("forma", ["sop", "pos"])
def test_criterio_terminos_frente_a_programacion_lineal_entera(semilla, forma):
    """La cota lagrangiana con el peso «términos primero» (W + literales): mismo mínimo que
    HiGHS con ese peso. En POS se cubren los ceros (mismos indiferentes)."""
    rnd = random.Random(3000 + semilla)
    unos, dc = _al_azar(rnd, 8, 0.4, 0.1)
    res = quine_mccluskey(8, unos, dc, criterio="terminos", forma=forma)
    assert res.certificado
    obj = unos if forma == "sop" else [i for i in range(256) if i not in set(unos) | set(dc)]
    assert (res.minima.coste.terminos, res.minima.coste.literales) == _minimo_ilp(
        8, obj, dc, terminos_primero=True)


# -- 4. topes, cancelación, progreso -----------------------------------------------------

def test_tope_de_nodos_falla_cerrado(solo_poda, monkeypatch):
    monkeypatch.setattr(Q, "MAX_NODOS", 1)
    # sin el solver entero opcional (DL-13 corte 25), que certificaría con HiGHS
    monkeypatch.setattr(Q, "_cobertura_highs", lambda *a: None)
    res = quine_mccluskey(3, [0, 1, 2, 5, 6, 7])
    assert not res.certificado and "no certificada" in res.sello
    assert any("sin certificado" in t for t in res.petrick)
    unos = {0, 1, 2, 5, 6, 7}
    cubiertos = {m for p in res.minima.implicantes for m in p.minterminos()}
    assert cubiertos == unos                 # cobertura voraz, verificada


def test_cancelar_y_progreso():
    # 1026: ~900 nodos con la cota lagrangiana (avisos cada 128): da para cancelar al 2.º
    rnd = random.Random(1026)
    unos, dc = _al_azar(rnd, 8, 0.4, 0.1)
    vistos = []
    with pytest.raises(QMCancelado):
        quine_mccluskey(8, unos, dc, progreso=vistos.append, cancelar=lambda: len(vistos) >= 2)
    assert vistos and vistos == sorted(vistos)


def test_lista_recortada_sigue_certificada(solo_poda, monkeypatch):
    unos = [0, 1, 2, 5, 6, 7]                # dos soluciones mínimas
    completo = quine_mccluskey(3, unos)
    monkeypatch.setattr(Q, "MAX_SOLUCIONES", 1)
    res = quine_mccluskey(3, unos)
    assert res.certificado and not res.todas_las_soluciones
    assert "puede haber más" in res.sello
    assert len(res.soluciones) == 1 and _patrones(res) <= _patrones(completo)
    assert res.minima.coste == completo.minima.coste


# -- 5. dominancia de filas en cada nodo (DL-13 corte 17) --------------------------------

def _caso_empates_perdidos():
    """7 variables, criterio «términos», POS: con la dominancia «≤» aplicada antes de hallar
    el mínimo, la primera versión del corte 17 listaba 1 solución de 12 y decía que eran
    todas (se quitaban filas con empate y luego aparecía una clave mejor)."""
    unos = [3, 4, 5, 6, 8, 11, 12, 13, 14, 17, 21, 22, 26, 28, 31, 32, 34, 35, 36, 40, 43, 45,
            49, 50, 51, 55, 56, 62, 63, 68, 69, 73, 75, 76, 78, 80, 82, 83, 84, 85, 88, 89, 92,
            95, 96, 97, 98, 99, 100, 101, 102, 105, 106, 109, 110, 112, 115, 116, 118, 121,
            126, 127]
    return unos, [23, 46, 53, 94, 123]


def test_dominancia_no_pierde_empates(monkeypatch):
    unos, dc = _caso_empates_perdidos()
    con = quine_mccluskey(7, unos, dc, criterio="terminos", forma="pos")
    monkeypatch.setattr(Q, "DOMINANCIA_EN_NODOS", False)
    sin = quine_mccluskey(7, unos, dc, criterio="terminos", forma="pos")
    assert sin.certificado and sin.todas_las_soluciones and len(sin.soluciones) == 12
    assert con.certificado and con.todas_las_soluciones
    assert _patrones(con) == _patrones(sin)


@pytest.mark.parametrize("semilla", range(4))
def test_dominancia_igual_que_sin_ella(monkeypatch, semilla):
    """Diferencial con y sin la dominancia en los nodos (sin ella es la búsqueda del corte 12,
    contrastada arriba con fuerza bruta, Petrick y programación lineal entera): mismo mínimo,
    ninguna pérdida de certificado y, si las dos dicen tenerlas todas, las mismas soluciones."""
    rnd = random.Random(4000 + semilla)
    for _ in range(12):
        n = rnd.choice([5, 6, 7, 8])
        unos, dc = _al_azar(rnd, n, rnd.choice([0.3, 0.4, 0.5]), rnd.choice([0, 0.1]))
        criterio = rnd.choice(["literales", "terminos"])
        forma = rnd.choice(["sop", "pos"])
        con = quine_mccluskey(n, unos, dc, criterio=criterio, forma=forma)
        monkeypatch.setattr(Q, "DOMINANCIA_EN_NODOS", False)
        sin = quine_mccluskey(n, unos, dc, criterio=criterio, forma=forma)
        monkeypatch.setattr(Q, "DOMINANCIA_EN_NODOS", True)
        assert con.certificado or not sin.certificado
        if con.certificado and sin.certificado:
            assert con.minima.coste.clave(criterio) == sin.minima.coste.clave(criterio)
            if con.todas_las_soluciones and sin.todas_las_soluciones:
                assert _patrones(con) == _patrones(sin), (n, criterio, forma)
