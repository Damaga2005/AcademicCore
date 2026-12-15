# SPDX-License-Identifier: MIT
"""ML-28: grupos finitos contrastados con oráculos independientes del motor.

Los oráculos son ``itertools.permutations`` (Sₙ), ``pow(a, k, n)`` y recuento
por ``gcd`` (ℤₙ*), tablas de Cayley escritas y comprobadas aquí, y hechos
conocidos (|S₄| = 24, paridad, normalidad de Aₙ, cyclicidad de ℤₙ*). Ningún test
usa una función del motor para producir el valor esperado.
"""
from __future__ import annotations

from itertools import permutations, product
from math import gcd

import pytest

import academic_core.domain.circuits.mathlab as ML
from academic_core.domain.circuits.mathlab import calculadoras_grupos  # noqa: F401  registro
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import grupos as G
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.errors import UnsupportedError, ValidationError


def _componer(p, q):
    """Composición independiente de la del motor: primero q, luego p."""
    return tuple(p[q[i]] for i in range(len(p)))


def _phi_bruta(n: int) -> int:
    return sum(1 for a in range(1, n + 1) if gcd(a, n) == 1)


def _ciclico_zn(n: int) -> bool:
    """Hecho conocido: ℤₙ* es cíclico iff n ∈ {1, 2, 4, pᵏ, 2pᵏ}."""
    if n in (1, 2, 4):
        return True
    if n < 2:
        return False
    m, dos = n, 0
    while m % 2 == 0:
        m //= 2
        dos += 1
    if dos > 1:
        return False
    # m debe ser potencia de un único primo impar: tras dividir por ese primo
    # no puede quedar ningún otro factor (p. ej. 15 = 3·5 no es pᵏ)
    if m <= 1:
        return False
    p = next(d for d in range(3, m + 1, 2) if m % d == 0)
    while m % p == 0:
        m //= p
    return m == 1


def test_orden_simetrico_contra_fuerza_bruta():
    for n in range(1, 6):
        esperado = len(list(permutations(range(n))))
        assert G.orden(G.simetrico(n)) == esperado
    assert G.orden(G.simetrico(4)) == 24
    assert G.neutro(G.simetrico(4)) == (0, 1, 2, 3)


def test_tabla_s3_exhaustiva_independiente():
    S = G.simetrico(3)
    elems = G.elementos(S)
    tabla = G.tabla(S)
    idx = {g: i for i, g in enumerate(elems)}
    assert len(tabla) == 6 and all(len(fila) == 6 for fila in tabla)
    # la tabla debe coincidir con la composición escrita en este test
    for i, a in enumerate(elems):
        for j, b in enumerate(elems):
            assert tabla[i][j] == _componer(a, b)
    # cierre, identidad, inversos y asociatividad, Sin usar _verificar del motor
    e = (0, 1, 2)
    for i, a in enumerate(elems):
        assert tabla[i][idx[e]] == a and tabla[idx[e]][i] == a
        assert any(tabla[i][j] == e and tabla[j][i] == e
                   for j in range(len(elems)))
        for j, b in enumerate(elems):
            assert tabla[i][j] in idx
            for k, c in enumerate(elems):
                assert tabla[idx[tabla[i][j]]][k] == tabla[i][idx[tabla[j][k]]]


def test_ordenes_zn_multiplicativo_contra_pow():
    for n in range(2, 26):
        U = G.ciclico_multiplicativo(n)
        unidades = [a for a in range(1, n) if gcd(a, n) == 1]
        assert sorted(G.elementos(U)) == unidades
        phi = _phi_bruta(n)
        assert G.orden(U) == phi
        for a in unidades:
            # oráculo: menor k tal que pow(a, k, n) == 1, sin conexión con el motor
            esperado = next(k for k in range(1, phi + 1) if pow(a, k, n) == 1)
            assert G.orden_elemento(U, a) == esperado
            assert phi % esperado == 0


def test_ciclicidad_zn_contra_teorema():
    for n in range(1, 26):
        U = G.ciclico_multiplicativo(n)
        assert G.es_ciclico(U) == _ciclico_zn(n)
    # casos nombrados del teorema
    assert not G.es_ciclico(G.ciclico_multiplicativo(8))    # ℤ₈* ≅ V₄
    assert G.es_ciclico(G.ciclico_multiplicativo(7))         # raíz primitiva 3
    assert G.generador(G.ciclico_aditivo(12)) is not None


def test_dihedral_orden_y_relaciones_independientes():
    for n in range(3, 9):
        D = G.dihedral(n)
        assert G.orden(D) == 2 * n
        rot = tuple((i + 1) % n for i in range(n))
        refl = tuple((-i) % n for i in range(n))
        e = tuple(range(n))
        assert all(sorted(p) == list(range(n)) for p in G.elementos(D))
        # cierre independiente de {r, s} por BFS propia
        vistos, cola = {e}, [e]
        while cola:
            x = cola.pop()
            for g in (rot, refl):
                y = _componer(x, g)
                if y not in vistos:
                    vistos.add(y)
                    cola.append(y)
        assert set(G.elementos(D)) == vistos
        r_n = e
        for _ in range(n):
            r_n = _componer(r_n, rot)
        assert r_n == e
        assert _componer(refl, refl) == e
        inv_rot = tuple(rot.index(i) for i in range(n))   # r⁻¹[i] = i − 1 (mod n)
        assert inv_rot == tuple((i - 1) % n for i in range(n))
        assert _componer(_componer(refl, rot), refl) == inv_rot  # s·r·s = r⁻¹


def test_signo_y_ciclos_contra_inversiones():
    n = 4
    for p in permutations(range(n)):
        inversiones = sum(1 for i in range(n) for j in range(i + 1, n)
                          if p[i] > p[j])
        esperado = -1 if inversiones % 2 else 1
        assert G.signo(p) == esperado
        ciclos = G.ciclos(p)
        movidos = {x for c in ciclos for x in c}
        for c in ciclos:
            for i, x in enumerate(c):
                assert p[x] == c[(i + 1) % len(c)]
        assert movidos == {i for i in range(n) if p[i] != i}


def test_alternado_orden_normalidad_y_cociente():
    S4, A4 = G.simetrico(4), G.alternado(4)
    assert G.orden(A4) == 12 and G.orden(G.alternado(5)) == 60
    assert G.es_normal(S4, A4)
    H = G.subgenerado(S4, [(1, 0, 2, 3)])          # transposición: no normal
    assert G.orden(H) == 2 and not G.es_normal(S4, H)
    Q = G.cociente(S4, A4)
    assert G.orden(Q) == 2 == G.orden(S4) // G.orden(A4)
    assert G.es_ciclico(Q)


def test_subgenerado_y_lagrange_en_s3():
    S = G.simetrico(3)
    t = G.subgenerado(S, [(1, 0, 2)])
    c = G.subgenerado(S, [(1, 2, 0)])
    todo = G.subgenerado(S, [(1, 0, 2), (1, 2, 0)])
    assert (G.orden(t), G.orden(c), G.orden(todo)) == (2, 3, 6)
    assert all(G.orden(S) % G.orden(H) == 0 for H in (t, c, todo))
    assert set(G.elementos(t)) == {(0, 1, 2), (1, 0, 2)}
    assert set(G.elementos(todo)) == set(G.elementos(S))


def test_cociente_ciclico_aditivo_estructura():
    Z = G.ciclico_aditivo(12)
    H = G.subgenerado(Z, [4])                     # {0, 4, 8}
    assert G.orden(H) == 3
    assert all(len(clase) == 3 for clase in G.elementos(G.cociente(Z, H)))
    Q = G.cociente(Z, H)
    assert G.orden(Q) == 4 and G.orden(Z) % G.orden(H) == 0
    # tabla del cociente, comprobada con las clases como dato (no con el motor)
    clases = G.elementos(Q)
    idx = {clase: i for i, clase in enumerate(clases)}
    for A, B in product(clases, repeat=2):
        esperado = idx[tuple(sorted({(a + b) % 12 for a in A for b in B}))]
        assert idx[Q.op(A, B)] == esperado


def test_generadores_recubren_el_grupo():
    grupos = [
        G.ciclico_aditivo(12),
        G.producto_ciclico([2, 3]),
        G.dihedral(5),
        G.simetrico(4),
    ]
    for gp in grupos:
        gens = G.generadores(gp)
        assert 1 <= len(gens) <= 3
        assert set(G.elementos(G.subgenerado(gp, gens))) == set(G.elementos(gp))


def test_neutro_e_inversos_con_operacion_independiente():
    Z = G.ciclico_aditivo(12)
    assert all((a + G.inverso(Z, a)) % 12 == 0 for a in G.elementos(Z))
    U = G.ciclico_multiplicativo(7)
    assert all((a * G.inverso(U, a)) % 7 == 1 for a in G.elementos(U))
    S = G.simetrico(4)
    e = (0, 1, 2, 3)
    assert all(_componer(a, G.inverso(S, a)) == e
               and _componer(G.inverso(S, a), a) == e for a in G.elementos(S))


@pytest.mark.parametrize("entrada", [
    {"tipo": "simetrico", "n": 3, "calculo": "tabla"},
    {"tipo": "ciclico_aditivo", "n": 12, "calculo": "generadores"},
    {"tipo": "ciclico_multiplicativo", "n": 7, "calculo": "orden", "elemento": 3},
    {"tipo": "dihedral", "n": 5, "calculo": "subgenerado",
     "generadores": [[0, 4, 3, 2, 1]]},
    {"tipo": "simetrico", "n": 4, "calculo": "cociente",
     "generadores": [[1, 2, 0, 3], [0, 2, 3, 1]], "elemento": [1, 0, 2, 3]},
])
def test_calculadora_forma_sello_y_reglas(entrada):
    r = ML.calcular(ML.Peticion("grupos", entrada))
    assert C.validar_forma(r) == []
    assert r.sello.verdict == V.VERIFIED
    assert isinstance(r.exacto, dict) and r.exacto["tipo"] == entrada["tipo"]
    etiquetas = [p.rule for p in r.traza]
    assert any(etiqueta.startswith("grupos.") for etiqueta in etiquetas)
    assert "grupos.cayley" in etiquetas
    assert "grupos.interno" in etiquetas
    assert any(name in r.sello.detail for name in ("cayley", "orden", "lagrange"))


def test_rechaza_generador_invalido():
    with pytest.raises(ValidationError, match="no es un elemento"):
        G.subgenerado(G.ciclico_aditivo(12), [99])
    with pytest.raises(ValidationError):
        G.subgenerado(G.simetrico(3), [[0, 1, 2, 3]])
    with pytest.raises(ValidationError, match="no pertenece"):
        ML.calcular(ML.Peticion("grupos", {
            "tipo": "ciclico_aditivo", "n": 12,
            "calculo": "subgenerado", "generadores": [99],
        }))


def test_rechaza_cociente_de_subgrupo_no_normal():
    S = G.simetrico(3)
    H = G.subgenerado(S, [(1, 0, 2)])
    with pytest.raises(ValidationError, match="normal"):
        G.cociente(S, H)
    with pytest.raises(ValidationError, match="normal"):
        ML.calcular(ML.Peticion("grupos", {
            "tipo": "simetrico", "n": 3, "calculo": "cociente",
            "generadores": [[1, 0, 2]],
        }))


def test_presupuesto_y_rechazos_explicitos():
    with pytest.raises(UnsupportedError):
        G.simetrico(8)                          # 8! = 40320 > 5040
    with pytest.raises(UnsupportedError):
        G.ciclico_aditivo(6000)
    with pytest.raises(UnsupportedError):
        G.producto_ciclico([100, 100])
    with pytest.raises(UnsupportedError):
        G.tabla(G.simetrico(5))                 # 120² celdas: tabla solo para grupos pequeños
    for rechazo in (G.infinito, G.presentacion, G.palabra, G.isomorfos):
        with pytest.raises(UnsupportedError):
            rechazo()


def test_falla_cerrada_con_operacion_no_asociativa():
    # una operación que no es grupo (resta módulo 3: el 0 no es neutro a la
    # izquierda) debe rechazarse con DISCREPANT, no devolverse como «grupo»
    with pytest.raises(ValidationError, match="DISCREPANT"):
        G._construir("mala", (0, 1, 2), lambda a, b: (a - b) % 3, 0)
    # tampoco se acepta una tabla con un producto fuera del conjunto
    with pytest.raises(ValidationError, match="DISCREPANT"):
        G._construir("mala", (0, 1), lambda a, b: 7, 0)


def test_tipo_y_calculo_desconocidos():
    with pytest.raises(ValidationError, match="tipo desconocido"):
        ML.calcular(ML.Peticion("grupos", {"tipo": "lie", "n": 3, "calculo": "orden"}))
    with pytest.raises(ValidationError, match="cálculo desconocido"):
        ML.calcular(ML.Peticion("grupos", {"tipo": "simetrico", "n": 3,
                                           "calculo": "raiz"}))
