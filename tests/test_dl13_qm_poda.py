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

def _minimo_ilp(n: int, unos, dc) -> tuple[int, int]:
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
    peso = 1000                              # literales primero, términos de desempate
    c = np.array([lits * peso + 1 for _ms, lits in cubos], dtype=float)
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


# -- 4. topes, cancelación, progreso -----------------------------------------------------

def test_tope_de_nodos_falla_cerrado(solo_poda, monkeypatch):
    monkeypatch.setattr(Q, "MAX_NODOS", 1)
    res = quine_mccluskey(3, [0, 1, 2, 5, 6, 7])
    assert not res.certificado and "no certificada" in res.sello
    assert any("sin certificado" in t for t in res.petrick)
    unos = {0, 1, 2, 5, 6, 7}
    cubiertos = {m for p in res.minima.implicantes for m in p.minterminos()}
    assert cubiertos == unos                 # cobertura voraz, verificada


def test_cancelar_y_progreso():
    rnd = random.Random(1025)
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
