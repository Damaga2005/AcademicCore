# SPDX-License-Identifier: MIT
"""CI-2, límite L7: el circuito transformado de Laplace pasa de 8 incógnitas a sin tope.

Por encima de `TOPE_GAUSS` (8) se resuelve solo la incógnita pedida por
eliminación de Bareiss sin fracciones (`laplace_circuito._resuelve_una`). Con
coeficientes grandes, las raíces racionales del denominador se buscan por
aislamiento exacto de Sturm (`laplace._raices_racionales_sturm`) en vez de
enumerar divisores, que con 40 cifras no acaba.

Oráculos independientes:

* **Gauss-Jordan** sobre funciones racionales (`_resuelve`, el camino de
  siempre): `V(s)` canónica tiene que ser **igual como dato**;
* el **MNA exacto en `s` real** (`circuito_en_s` + `resolver_dc`), otro motor,
  en puntos de `s` racionales;
* para las raíces: polinomios construidos a partir de raíces conocidas.

Desde el 2026-11-08 no hay tope de incógnitas ni de almacenadores.

No cubre: tiempos garantizados (las medidas del gate son de una máquina).
"""

from __future__ import annotations

import random
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import laplace as L
from academic_core.domain.circuits.circuits import laplace_circuito as LC
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.units import parse_quantity as q

F = Fraction


def comp(ref, tipo, valor, pines):
    return Component(ref, tipo, q(valor), pines)


def escalera(n, mixta=True):
    """V1 y n etapas R serie + (C o L) a masa: n + 2 incógnitas en s."""
    c = Circuit("escalera")
    c.add(comp("V1", "V", "5 V", {"+": "n0", "-": "0"}))
    for k in range(1, n + 1):
        c.add(comp(f"R{k}", "R", f"{k} kohm", {"1": f"n{k - 1}", "2": f"n{k}"}))
        if mixta and k % 2 == 0:
            c.add(comp(f"L{k}", "L", f"{k} mH", {"1": f"n{k}", "2": "0"}))
        else:
            c.add(comp(f"C{k}", "C", f"{k} uF", {"1": f"n{k}", "2": "0"}))
    return c


def denso(n):
    """n nudos unidos todos con todos; uno de cada tres elementos es C o L."""
    c = Circuit("denso")
    c.add(comp("V1", "V", "1 V", {"+": "n0", "-": "0"}))
    nudos = [f"n{i}" for i in range(n)] + ["0"]
    k = 0
    for i in range(len(nudos)):
        for j in range(i + 1, len(nudos)):
            if (nudos[i], nudos[j]) == ("n0", "0"):
                continue
            k += 1
            t = "CL"[(k // 3) % 2] if k % 3 == 0 else "R"
            unidad = {"R": "ohm", "C": "uF", "L": "mH"}[t]
            c.add(comp(f"{t}{k}", t, f"{k} {unidad}", {"1": nudos[i], "2": nudos[j]}))
    return c


def _sistema(c):
    nodos, _f, matriz, rhs, indice, _ref = LC._mna_en_s(c, {}, True)
    return nodos, matriz, rhs, indice


# --------------------------------------------------------------------------- #
# Bareiss frente a Gauss-Jordan: la misma V(s), como dato
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("c", [escalera(3), escalera(6), escalera(10), escalera(12, False),
                               denso(4), denso(6), denso(7)],
                         ids=["esc3", "esc6", "esc10", "escRC12", "denso4", "denso6", "denso7"])
def test_bareiss_igual_a_gauss_en_cada_nudo(c):
    nodos, matriz, rhs, indice = _sistema(c)
    todas = LC._resuelve(matriz, rhs)
    for nodo in nodos:
        assert LC._resuelve_una(matriz, rhs, indice[nodo]) == todas[indice[nodo]], nodo


def test_hasta_ocho_sigue_el_camino_de_gauss():
    nodos, matriz, rhs, indice = _sistema(escalera(6))
    assert len(rhs) == 8 == LC.TOPE_GAUSS
    r = LC.resolver_laplace(escalera(6), "n6")
    assert any("Gauss-Jordan" in (p.motivo or "") for p in r.traza.pasos)
    r = LC.resolver_laplace(escalera(7), "n7")
    assert any("Bareiss" in (p.motivo or "") for p in r.traza.pasos)


# --------------------------------------------------------------------------- #
# Contra el MNA exacto en s real (otro motor), hasta 24 incógnitas
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("n", [9, 16, 22])
def test_escalera_grande_contra_mna_en_s_real(n):
    c = escalera(n)
    v = LC.tension_en_s(c, f"n{n}")
    # n almacenadores + el escalón 1/s como mucho (con bobinas a masa el 1/s
    # se cancela con ceros en s = 0); lo que cuenta es el contraste de abajo
    assert 1 <= len(v.den) - 1 <= n + 1
    for s in (F(1, 7), F(3), F(250)):
        circ_s = LC.circuito_en_s(c, s, {}, True)
        esperado = F(resolver_dc(circ_s).solucion.tensiones[f"n{n}"])
        # circuito_en_s pasa s·L y 1/(s·C) por Decimal: igualdad a 1e-12 relativo,
        # la misma que usa el sello de resolver_laplace
        assert abs(v.evalua(s) - esperado) <= abs(esperado) * F(1, 10 ** 12), s


@pytest.mark.parametrize("n", [10, 14, 18, 22, 30])
def test_resolver_laplace_numerico_grande_contra_mpmath(n):
    """Antes: 12 incógnitas o más daban LIMIT_EXCEEDED; con grado 14, Aberth no convergía;
    con grado 22 no bajaba del ruido de 50 cifras y por encima de 24 se rehusaba.
    Desde el 2026-11-08 la precisión sube sola (22 y 30 incluidos)."""
    mp = pytest.importorskip("mpmath")
    mp.mp.dps = 40
    c = escalera(n)
    r = LC.resolver_laplace(c, f"n{n}", numerico=True)
    assert r.estado == "SOLVED", r.motivo
    assert r.sello is not None and r.sello.ok
    assert r.exacto is False
    v = LC.tension_en_s(c, f"n{n}")
    num = [mp.mpf(x.numerator) / x.denominator for x in v.num]
    den = [mp.mpf(x.numerator) / x.denominator for x in v.den]
    f = lambda s: mp.polyval(num, s) / mp.polyval(den, s)
    for t in ("0.0005", "0.003", "0.02"):
        esperado = mp.invertlaplace(f, mp.mpf(t), method="talbot")
        escala = max(abs(esperado), mp.mpf("1e-6"))
        assert abs(mp.mpf(str(r.evalua(Fraction(t)))) - esperado) / escala < mp.mpf("1e-12"), t


# --------------------------------------------------------------------------- #
# Topes
# --------------------------------------------------------------------------- #

def test_sin_tope_de_almacenadores_red_densa_contra_mna_en_s_real():
    """13 incógnitas y 25 almacenadores (antes LIMIT_EXCEEDED): V(s) por Bareiss
    contra el MNA exacto en s real (otro motor) en tres puntos."""
    c = denso(12)
    assert sum(1 for x in c.components if x.type in ("C", "L")) == 25
    assert not hasattr(LC, "TOPE_ALMACENADORES")
    v = LC.tension_en_s(c, "n11")
    for s in (F(1, 7), F(3), F(250)):
        circ_s = LC.circuito_en_s(c, s, {}, True)
        esperado = F(resolver_dc(circ_s).solucion.tensiones["n11"])
        assert abs(v.evalua(s) - esperado) <= abs(esperado) * F(1, 10 ** 12), s


def test_bareiss_detecta_un_sistema_singular():
    c = Circuit("lazo")
    for k, (a, b) in enumerate((("n0", "0"), ("n0", "0")), 1):
        c.add(comp(f"V{k}", "V", f"{k} V", {"+": a, "-": b}))
    for k in range(1, 9):
        c.add(comp(f"R{k}", "R", "1 kohm", {"1": f"n{k - 1}", "2": f"n{k}"}))
    c.add(comp("C1", "C", "1 uF", {"1": "n8", "2": "0"}))
    nodos, matriz, rhs, indice = _sistema(c)
    assert len(rhs) > LC.TOPE_GAUSS
    with pytest.raises(EntradaInvalida, match="singular"):
        LC._resuelve_una(matriz, rhs, indice["n8"])


# --------------------------------------------------------------------------- #
# Raíces racionales con coeficientes grandes (Sturm)
# --------------------------------------------------------------------------- #

def _poli(raices, extra=()):
    p = (F(1),)
    for r in raices:
        p = L.multiplica(p, (F(1), -r))
    for e in extra:
        p = L.multiplica(p, e)
    return p


@pytest.mark.parametrize("semilla", [1, 2, 3])
def test_sturm_encuentra_las_racionales_y_solo_ellas(semilla):
    rnd = random.Random(semilla)
    rs = [F(-rnd.randint(1, 10 ** 9), rnd.randint(1, 10 ** 6)) for _ in range(6)] + [F(0)]
    # raíz doble, cuadrática irreducible y dos raíces irracionales (±√2)
    p = _poli(rs + [rs[0]], extra=[(F(1), F(2), F(5)), (F(1), F(0), F(-2))])
    p = tuple(c * F(7 ** 30, 3) for c in p)
    assert L._raices_racionales(p) == sorted(set(rs))


def test_sturm_y_divisores_coinciden_donde_los_dos_valen():
    p = _poli([F(-1), F(-2, 3), F(5), F(1, 4)], extra=[(F(1), F(1), F(1))])
    assert L._raices_racionales_sturm(p) == L._raices_racionales(p) == [F(-1), F(-2, 3), F(1, 4), F(5)]


def test_factoriza_con_coeficientes_grandes_da_las_multiplicidades():
    rs = [F(-10 ** 7, 3), F(-10 ** 7, 3), F(-123456789, 1000)]
    p = tuple(c * F(10 ** 25) for c in _poli(rs, extra=[(F(1), F(2), F(10))]))
    lineales, cuad = L.factoriza(p)
    assert lineales == [(F(-10 ** 7, 3), 2), (F(-123456789, 1000), 1)]
    assert cuad is not None
