# SPDX-License-Identifier: MIT
"""L8 (2026-11-11, vigesimoprimera tanda): `fracciones_parciales` ya no rehúsa.

Antes rehusaba (a) un factor de grado ≥ 3 sin raíces racionales ni cuadráticas
racionales, (b) la impropia más allá de δ salvo con `impulsos=True` y (c) no
había forma de darle una ω irracional (100π no es un `Fraction`). Ahora:

* (a) va como **suma exacta sobre las raíces** del factor (`laplace_raices`);
* (b) los impulsos son el comportamiento por defecto;
* (c) los coeficientes pueden llevar π (`PI`) e irracionales algebraicos reales
  (`raiz_cuadrada`, `raiz_n`, `raiz_real`), exactos.

Oráculos **independientes** del motor (ninguno usa raíces ni fracciones
parciales del motor):

* la **EDO** que cumple la antitransformada (el denominador es su polinomio
  característico; las condiciones iniciales salen de la división larga de N/D en
  1/s), integrada por la serie de Taylor de `mpmath.odefun` a 50 cifras;
* **formas cerradas escritas a mano** (sen, RC con senoide, Butterworth de orden
  2, polos reales irracionales, polo doble);
* el **inverso módulo P a mano** para 1/(s³ + s + 1): (3r² + 1)·(6r² − 9r + 4)
  ≡ 31 (mód r³ + r + 1);
* las raíces de `mpmath.polyroots` y los residuos N(r)/D′(r) para el bloque en s;
* la exponencial de la matriz de estado, escrita a mano, de una escalera RC.

No cubre (y no se afirma): otras trascendentes que π (e, ln 2: no tienen
símbolo); `transitorio_orden_n` y `respuesta_general`, que siguen llamando con
`raices=False` (el primero va al camino numérico, la segunda rehúsa).

Desde la vigesimosegunda tanda, la irreducibilidad del polinomio de
`raiz_real` (y la independencia de varias constantes combinadas), la cota
demostrada de `evalua` y los grados de 16 a 20 se prueban en
`test_circuits_laplace_certifica.py`.
"""

from __future__ import annotations

import decimal
import random
from decimal import Decimal
from fractions import Fraction as F

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import laplace as L
from academic_core.domain.circuits.circuits import laplace_circuito as LC
from academic_core.domain.circuits.circuits import laplace_raices as LR
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.units import parse_quantity as q

DPS = 50


def _suma(terms, t) -> Decimal:
    with decimal.localcontext() as ctx:
        ctx.prec = 60
        return sum((term.evalua(Decimal(str(t))) for term in terms), Decimal(0))


def _mpf(x):
    return mp.mpf(str(LR.valor_numerico(x, DPS + 10)))


def _oraculo_edo(num, den, t):
    """x(t) de N/D estrictamente propia por la EDO, sin raíces ni residuos."""
    with mp.workdps(DPS):
        d = [_mpf(c) for c in den]
        n = len(d) - 1
        b = [_mpf(c) for c in num]
        assert len(b) <= n, "el oráculo es para la parte estrictamente propia"
        b = [mp.mpf(0)] * (n - len(b)) + b          # b[i] ↔ s^(n−1−i)
        b = [x / d[0] for x in b]
        d = [x / d[0] for x in d]
        h = []                                       # N/D = Σ h_k / s^(k+1)
        for k in range(n):
            h.append(b[k] - sum(d[i] * h[k - i] for i in range(1, k + 1)))
        if mp.mpf(str(t)) == 0:
            return mp.nstr(h[0], DPS - 2)

        def f(_t, y):
            return list(y[1:]) + [-sum(d[i] * y[n - i] for i in range(1, n + 1))]

        return mp.nstr(mp.odefun(f, 0, h)(mp.mpf(str(t)))[0], DPS - 2)


def _cerca(valor: Decimal, ref, tol) -> bool:
    with mp.workdps(DPS):
        ref = mp.mpf(ref)
        return abs(mp.mpf(str(valor)) - ref) <= mp.mpf(tol) * max(1, abs(ref))


def _propia(num, den):
    """La parte estrictamente propia (resto de la división), con polinomios del motor."""
    return LR.p_divmod(tuple(num), tuple(den))[1]


CUB = (F(1), F(0), F(1), F(1))                      # s³ + s + 1, irreducible


# --------------------------------------------------------------------------- #
# (a) factor de grado ≥ 3 sin raíces racionales: suma exacta sobre raíces
# --------------------------------------------------------------------------- #
def test_cubica_irreducible_coeficiente_exacto_a_mano():
    terms, _ = L.fracciones_parciales((F(1),), CUB)
    assert [t.kind for t in terms] == ["raices"]
    b = terms[0].params[0]
    assert b.P == CUB and b.m == 1
    # 1/P′(r) = 1/(3r² + 1) ≡ (6r² − 9r + 4)/31 (mód r³ + r + 1), a mano
    assert b.cs == ((F(6, 31), F(-9, 31), F(4, 31)),)
    assert "r^3 + r + 1 = 0" in terms[0].formula


@pytest.mark.parametrize("t", ["0", "0.3", "1", "2.5", "7"])
def test_cubica_irreducible_contra_la_edo(t):
    terms, _ = L.fracciones_parciales((F(1),), CUB)
    assert _cerca(_suma(terms, t), _oraculo_edo((F(1),), CUB, t), "1e-40")


def test_cubica_con_polos_racionales_y_cuadratica_cada_uno_por_su_camino():
    den = L._mul(L._mul(CUB, (F(1), F(2))), (F(1), F(2), F(5)))
    num = (F(3), F(-1), F(0), F(2), F(7))
    terms, _ = L.fracciones_parciales(num, den)
    assert sorted(t.kind for t in terms) == ["exp", "raices", "sen_cos"]
    for t in ("0", "0.4", "2"):
        assert _cerca(_suma(terms, t), _oraculo_edo(num, den, t), "1e-40")


@pytest.mark.parametrize("m", [2, 3])
def test_cubica_repetida_contra_la_edo(m):
    den = (F(1),)
    for _ in range(m):
        den = L._mul(den, CUB)
    den = L._mul(den, (F(1), F(3)))
    num = (F(2), F(0), F(-1), F(5), F(1))
    terms, _ = L.fracciones_parciales(num, den)
    bloque = [t for t in terms if t.kind == "raices"][0].params[0]
    assert bloque.m == m and len(bloque.cs) == m
    for t in ("0", "0.5", "1.7", "4"):
        assert _cerca(_suma(terms, t), _oraculo_edo(num, den, t), "1e-38")


def test_tres_raices_reales_irracionales_casus_irreducibilis():
    den = (F(1), F(5), F(6), F(1))                  # escalera RC: tres polos reales
    terms, _ = L.fracciones_parciales((F(1),), den)
    modos = terms[0].modos_complejos()
    assert len(modos) == 3 and all(p[1] == 0 and c[1] == 0 for c, p, _m in modos)
    assert all(p[0] < 0 for _c, p, _m in modos)
    for t in ("0.2", "3"):
        assert _cerca(_suma(terms, t), _oraculo_edo((F(1),), den, t), "1e-40")


def test_modos_complejos_pliega_los_conjugados_y_suma_lo_que_evalua():
    terms, _ = L.fracciones_parciales((F(1), F(2)), CUB)
    modos = terms[0].modos_complejos()
    assert len(modos) == 2                           # una real y un par conjugado
    assert sorted(p[1] == 0 for _c, p, _m in modos) == [False, True]
    with mp.workdps(DPS):
        t = mp.mpf("1.3")
        tot = sum((mp.mpc(_mp(c[0]), _mp(c[1])) * t ** m
                   * mp.exp(mp.mpc(_mp(p[0]), _mp(p[1])) * t)).real for c, p, m in modos)
        assert _cerca(_suma(terms, "1.3"), tot, "1e-45")


def _mp(d):
    return mp.mpf(str(d))


def test_bloque_en_s_contra_raices_y_residuos_de_mpmath():
    num = (F(2), F(1), F(-3))
    terms, _ = L.fracciones_parciales(num, CUB)
    b = terms[0].params[0]
    s = F(7, 3)
    assert b.en_s(s) == L._eval(num, s) / L._eval(CUB, s)          # exacto
    with mp.workdps(DPS):
        raices = mp.polyroots([1, 0, 1, 1], maxsteps=200, extraprec=200)
        tot = sum(mp.polyval([2, 1, -3], r) / mp.polyval([3, 0, 1], r) / (mp.mpf(7) / 3 - r)
                  for r in raices)
        assert abs(tot.imag) < mp.mpf("1e-40")
        assert abs(tot.real - mp.mpf(b.en_s(s).numerator) / b.en_s(s).denominator) < mp.mpf("1e-40")


def test_bloque_en_un_polo_no_se_evalua():
    den = L._mul((F(1), F(0), F(-2)), (F(1), F(0), F(-2), F(0), F(0)))  # no se usa la raíz
    b = LR.bloque_raices((F(1),), (F(1), F(-6), F(11), F(-6)), (F(1), F(-6), F(11), F(-6)), 1)
    assert den is not None
    with pytest.raises(ZeroDivisionError):
        b.en_s(F(2))                                 # 2 es raíz de (s−1)(s−2)(s−3)


def test_propiedad_denominadores_al_azar_contra_la_edo():
    rnd = random.Random(20261111)
    vistos = 0
    for _ in range(40):
        g = rnd.randint(3, 6)
        den = (F(1),) + tuple(F(rnd.randint(-4, 4), rnd.randint(1, 3)) for _ in range(g))
        if den[-1] == 0:
            continue
        num = tuple(F(rnd.randint(-5, 5)) for _ in range(rnd.randint(1, g)))
        if all(c == 0 for c in num):
            continue
        terms, _ = L.fracciones_parciales(num, den)
        if not any(t.kind == "raices" for t in terms):
            continue
        vistos += 1
        for t in ("0", "0.6", "1.5"):
            assert _cerca(_suma(terms, t), _oraculo_edo(_propia(num, den), den, t),
                          "1e-36"), (num, den, t)
    assert vistos >= 20                              # la mayoría no factoriza: que se pruebe


def test_factor_que_no_es_irreducible_sobre_q_tambien_vale():
    # (s³ + s + 1)(s³ − s + 1) no tiene raíces racionales ni cuadráticas racionales:
    # se queda como un solo factor de grado 6, libre de cuadrados (no irreducible)
    den = L._mul(CUB, (F(1), F(0), F(-1), F(1)))
    _lin, _cu, otros = L.factoriza_total(den)
    assert [L._grado(p) for p, _m in otros] == [6]
    terms, _ = L.fracciones_parciales((F(1), F(1)), den)
    for t in ("0.5", "2"):
        assert _cerca(_suma(terms, t), _oraculo_edo((F(1), F(1)), den, t), "1e-38")


@pytest.mark.parametrize("den", [
    (F(1),) + (F(0),) * 6 + (F(1), F(1)),            # s⁸ + s + 1
    (F(1),) + (F(0),) * 9 + (F(2), F(-1), F(3)),     # s¹² + 2s² − s + 3
])
def test_grado_8_y_12(den):
    num = (F(1), F(0), F(2))
    terms, _ = L.fracciones_parciales(num, den)
    # s⁸ + s + 1 = (s² + s + 1)·(grado 6): la cuadrática sale por su camino
    assert "raices" in [t.kind for t in terms]
    assert _cerca(_suma(terms, "0.8"), _oraculo_edo(num, den, "0.8"), "1e-36")


@pytest.mark.parametrize("signo", [1, -1])
def test_raices_casi_dobles_sube_la_precision_y_acierta(signo):
    # (s − 1)²(s + 2) ± 10⁻⁸⁰: dos raíces a ~10⁻⁴⁰ una de otra, un par complejo
    # (+) o dos reales (−). Con las dos reales los coeficientes (~10⁴⁰, de signo
    # contrario) se cancelan al sumar: hacen falta las cifras de guarda
    den = (F(1), F(0), F(-3), F(2) + F(signo, 10 ** 80))
    terms, _ = L.fracciones_parciales((F(1),), den)
    assert terms[0].kind == "raices"
    for t in ("0", "0.5", "3"):
        assert _cerca(_suma(terms, t), _oraculo_edo((F(1),), den, t), "1e-40")
    bloque = terms[0].params[0]
    assert bloque.cifras > 70 and 35 <= bloque.guarda <= 45
    reales = sum(1 for _c, p, _m in bloque.modos() if p[1] == 0)
    assert reales == (1 if signo > 0 else 3)
    # los modos sueltos, a 50 cifras, perderían esas ~40: no se dan
    with pytest.raises(InvarianteRota, match="casi múltiples"):
        terms[0].modos_complejos()


def test_la_recomposicion_exacta_de_laplace_circuito_acepta_el_termino():
    num, den = (F(1), F(4)), L._mul(CUB, (F(1), F(1)))
    terms, _ = L.fracciones_parciales(num, den)
    for s in (F(3), F(1, 2), F(-7, 3)):
        assert sum((LC._termino_en_s(t, s) for t in terms), F(0)) == \
            L._eval(num, s) / L._eval(den, s)


# --------------------------------------------------------------------------- #
# Lo que se rehusaba y las opciones que conservan el rechazo
# --------------------------------------------------------------------------- #
def test_por_defecto_no_rehusa_y_con_las_opciones_si():
    L.fracciones_parciales((F(1),), CUB)
    with pytest.raises(EntradaInvalida, match="no factoriza exacto"):
        L.fracciones_parciales((F(1),), CUB, raices=False)
    terms, _ = L.fracciones_parciales((F(1), F(0), F(0)), (F(1), F(1)))
    assert {t.kind for t in terms} == {"delta_n", "delta", "exp"}
    with pytest.raises(EntradaInvalida, match="impropia"):
        L.fracciones_parciales((F(1), F(0), F(0)), (F(1), F(1)), impulsos=False)
    with pytest.raises(EntradaInvalida, match="no factoriza exacto"):
        L.factoriza_completa(CUB)                    # la forma antigua sigue rehusando


def test_impropia_con_cubica_impulsos_exactos_y_parte_regular():
    den = CUB
    num = (F(2), F(0), F(1), F(0), F(0), F(3))       # grado 5: cociente de grado 2
    terms, _ = L.fracciones_parciales(num, den)
    pesos = {(t.kind, t.params[1] if t.kind == "delta_n" else 0): t.params[0]
             for t in terms if t.kind in ("delta", "delta_n")}
    # 2s⁵ + s³ + 3 = (2s² − 1)(s³ + s + 1) + (−2s² + s + 4), a mano
    assert pesos == {("delta_n", 2): F(2), ("delta", 0): F(-1)}
    assert _cerca(_suma(terms, "1.1"),
                  _oraculo_edo((F(-2), F(1), F(4)), den, "1.1"), "1e-40")


def test_denominador_nulo_y_casos_triviales():
    with pytest.raises(EntradaInvalida, match="denominador nulo"):
        L.fracciones_parciales((F(1),), (F(0),))
    assert L.fracciones_parciales((F(0),), CUB)[0] == []
    terms, _ = L.fracciones_parciales((F(3), F(1)), (F(2),))      # (3s + 1)/2
    assert [(t.kind, t.params[0]) for t in terms] == [("delta_n", F(3, 2)), ("delta", F(1, 2))]


# --------------------------------------------------------------------------- #
# El circuito: `resolver_laplace` ya no da UNSUPPORTED
# --------------------------------------------------------------------------- #
def _escalera_rc() -> Circuit:
    c = Circuit("escalera RC de tres etapas")
    c.add(Component("V1", "V", q("1 V"), {"+": "e", "-": "0"}))
    ant = "e"
    for k in (1, 2, 3):
        c.add(Component(f"R{k}", "R", q("1 ohm"), {"1": ant, "2": f"n{k}"}))
        c.add(Component(f"C{k}", "C", q("1 F"), {"1": f"n{k}", "2": "0"}))
        ant = f"n{k}"
    return c


def test_escalera_rc_exacta_contra_la_exponencial_de_la_matriz_a_mano():
    r = LC.resolver_laplace(_escalera_rc(), "n3")
    assert r.estado == "SOLVED" and r.exacto and r.sello.veredicto == "verificado"
    assert any(t.kind == "raices" for t in r.terminos)
    with mp.workdps(DPS):
        # dv1 = e − 2v1 + v2; dv2 = v1 − 2v2 + v3; dv3 = v2 − v3 (R = C = 1), e = 1
        a = mp.matrix([[-2, 1, 0], [1, -2, 1], [0, 1, -1]])
        b = mp.matrix([1, 0, 0])
        for t in ("0.3", "2", "9"):
            # x(t) = (e^{At} − I)·A⁻¹·b con estado inicial 0
            x = (mp.expm(a * mp.mpf(t)) - mp.eye(3)) * mp.inverse(a) * b
            assert _cerca(r.evalua(Decimal(t)), x[2], "1e-40")


def test_con_numerico_true_sigue_el_camino_numerico_de_antes():
    r = LC.resolver_laplace(_escalera_rc(), "n3", numerico=True)
    assert r.estado == "SOLVED" and not r.exacto
    exacta = LC.resolver_laplace(_escalera_rc(), "n3")
    assert abs(r.evalua(Decimal("1.5")) - exacta.evalua(Decimal("1.5"))) < Decimal("1e-28")


def test_las_cotas_y_derivadas_de_cruces_aceptan_el_termino():
    from academic_core.domain.circuits.circuits import cruces
    terms, _ = L.fracciones_parciales((F(1), F(2)), CUB)
    resp = LR_resp(terms)
    assert len(cruces._modos_complejos(resp)) == 2
    ms = cruces.modos(resp)                          # (σ, |ω|, potencia, módulo)
    assert len(ms) == 2 and sorted(m[1] == 0 for m in ms) == [False, True]
    # la derivada, contra la de la EDO: x′ = y[1] del mismo oráculo
    with mp.workdps(DPS):
        d = [mp.mpf(1), mp.mpf(0), mp.mpf(1), mp.mpf(1)]
        h = [mp.mpf(0), mp.mpf(1), mp.mpf(2)]        # (s + 2)/(s³ + s + 1) en 1/s
        y = mp.odefun(lambda _t, v: [v[1], v[2], -v[1] - v[0]], 0, h)(mp.mpf("0.9"))
        assert d[0] == 1
        assert _cerca(cruces.deriva(resp, Decimal("0.9")), y[1], "1e-40")


class LR_resp:
    """Lo mínimo que `cruces._modos_complejos` mira de una respuesta."""

    def __init__(self, terminos):
        self.terminos, self.senos, self.t0 = tuple(terminos), (), Decimal(0)


# --------------------------------------------------------------------------- #
# (c) constantes exactas: π e irracionales algebraicos
# --------------------------------------------------------------------------- #
def test_aritmetica_exacta_de_las_constantes():
    r2, r3 = LR.raiz_cuadrada(2), LR.raiz_cuadrada(3)
    assert r2 * r2 == 2 and (r2 * r3) ** 2 == 6
    assert 1 / r2 == r2 / 2
    assert 1 / (r2 + r3) == r3 - r2
    assert (LR.PI + 1) * (LR.PI - 1) == LR.PI ** 2 - 1
    assert LR.PI / LR.PI == 1 and (r2 * LR.PI) / LR.PI == r2
    assert (LR.PI * r2) ** 2 == 2 * LR.PI ** 2
    c2 = LR.raiz_n(2, 3)
    assert c2 ** 3 == 2 and c2 * c2 != 2
    with mp.workdps(DPS):
        assert _cerca(r2.valor(50), mp.sqrt(2), "1e-48")
        assert _cerca((r2 + r3 * LR.PI).valor(50), mp.sqrt(2) + mp.sqrt(3) * mp.pi, "1e-47")
        assert _cerca(c2.valor(50), mp.cbrt(2), "1e-48")


def test_seno_de_100_pi_exacto():
    w = 100 * LR.PI
    terms, _ = L.fracciones_parciales((w,), (1, 0, w * w))
    assert [t.kind for t in terms] == ["raices"]
    with mp.workdps(DPS):
        for t in ("0", "0.001", "0.0137", "0.25"):
            assert _cerca(_suma(terms, t), mp.sin(100 * mp.pi * mp.mpf(t)), "1e-44")


def test_rc_con_senoide_de_100_pi_contra_la_forma_cerrada():
    w, a = 100 * LR.PI, F(1000)
    terms, _ = L.fracciones_parciales((w,), LR.p_mul((1, a), (1, 0, w * w)))
    with mp.workdps(DPS):
        wm = 100 * mp.pi
        for t in ("0.0004", "0.003", "0.02"):
            tm = mp.mpf(t)
            ref = (wm * mp.exp(-1000 * tm) - wm * mp.cos(wm * tm)
                   + 1000 * mp.sin(wm * tm)) / (10 ** 6 + wm ** 2)
            assert _cerca(_suma(terms, t), ref, "1e-44")


def test_butterworth_de_orden_2_con_raiz_de_2():
    r2 = LR.raiz_cuadrada(2)
    terms, _ = L.fracciones_parciales((1,), (1, r2, 1))
    with mp.workdps(DPS):
        for t in ("0.5", "3"):
            tm = mp.mpf(t)
            ref = mp.sqrt(2) * mp.exp(-tm / mp.sqrt(2)) * mp.sin(tm / mp.sqrt(2))
            assert _cerca(_suma(terms, t), ref, "1e-44")


def test_polos_reales_irracionales_varias_constantes_a_la_vez():
    r2, r3, c2 = LR.raiz_cuadrada(2), LR.raiz_cuadrada(3), LR.raiz_n(2, 3)
    casos = [((r2, r3), lambda: (mp.sqrt(2), mp.sqrt(3))),
             ((c2, F(1)), lambda: (mp.cbrt(2), mp.mpf(1))),
             ((LR.PI, r2), lambda: (+mp.pi, mp.sqrt(2)))]
    for (a, b), ref_de in casos:
        terms, _ = L.fracciones_parciales((1,), LR.p_mul((1, a), (1, b)))
        with mp.workdps(DPS):
            tm = mp.mpf("0.7")
            am, bm = ref_de()
            ref = (mp.exp(-am * tm) - mp.exp(-bm * tm)) / (bm - am)
            assert _cerca(_suma(terms, "0.7"), ref, "1e-43")


def test_polo_multiple_con_constantes():
    r2 = LR.raiz_cuadrada(2)
    terms, _ = L.fracciones_parciales((1,), LR.p_mul((1, r2), (1, r2)))
    assert terms[0].params[0].m == 2
    w = LR.PI
    terms2, _ = L.fracciones_parciales((1, 0), LR.p_mul((1, 0, w * w), (1, 0, w * w)))
    with mp.workdps(DPS):
        tm = mp.mpf("1.3")
        assert _cerca(_suma(terms, "1.3"), tm * mp.exp(-mp.sqrt(2) * tm), "1e-44")
        # s/(s² + ω²)² ↔ t·sen(ωt)/(2ω)
        assert _cerca(_suma(terms2, "1.3"), tm * mp.sin(mp.pi * tm) / (2 * mp.pi), "1e-44")


def test_impropia_con_constantes_da_impulsos_exactos():
    r2 = LR.raiz_cuadrada(2)
    terms, _ = L.fracciones_parciales((1, 0, 0), (1, r2))       # s²/(s + √2)
    pesos = {t.kind: t.params[0] for t in terms if t.kind in ("delta", "delta_n")}
    assert pesos["delta_n"] == 1 and pesos["delta"] == -r2
    with mp.workdps(DPS):
        assert _cerca(_suma(terms, "0.4"), 2 * mp.exp(-mp.sqrt(2) * mp.mpf("0.4")), "1e-44")


def test_cubica_con_coeficientes_irracionales_contra_la_edo():
    r2 = LR.raiz_cuadrada(2)
    den = (1, r2 + 1, LR.PI, 1)
    num = (r2, LR.PI / 3)
    terms, _ = L.fracciones_parciales(num, den)
    for t in ("0.4", "2.2"):
        assert _cerca(_suma(terms, t), _oraculo_edo(num, den, t), "1e-38")


# --------------------------------------------------------------------------- #
# Fallo cerrado
# --------------------------------------------------------------------------- #
def test_constantes_dependientes_fallan_cerrado():
    # desde la vigesimosegunda tanda se demuestra (laplace_certifica): x² − 8 es
    # irreducible sobre ℚ pero el compuesto ℚ(√2, √8) tiene grado 2, no 4
    r2, r8 = LR.raiz_cuadrada(2), LR.raiz_cuadrada(8)
    with pytest.raises(EntradaInvalida, match="no son independientes"):
        _ = (r8 - 2 * r2) == 0
    # x² − 4 no es irreducible: se rehúsa al crear, con el factor
    with pytest.raises(EntradaInvalida, match="no es irreducible.*x − 2"):
        LR.raiz_cuadrada(4)


def test_raiz_real_que_no_existe_o_mal_dada_se_rehusa():
    with pytest.raises(EntradaInvalida):
        LR.raiz_real((1, 0, 1), Decimal(1))          # x² + 1 no tiene raíz real
    with pytest.raises(EntradaInvalida, match="float"):
        LR.raiz_real((1, 0, -2), 1.4)
    with pytest.raises(EntradaInvalida):
        LR.raiz_real((1, -2), Decimal(2))            # grado 1: es racional
    with pytest.raises(EntradaInvalida):
        LR.raiz_n(-2, 2)
    a = LR.raiz_real((1, 0, -2), Decimal("-1.4"))    # la raíz negativa, si se pide
    assert a * a == 2 and a.valor(30) < 0


def test_float_y_opciones_incompatibles_con_constantes():
    r2 = LR.raiz_cuadrada(2)
    with pytest.raises(EntradaInvalida, match="float"):
        L.fracciones_parciales((1.5,), (1, r2))
    with pytest.raises(EntradaInvalida):
        _ = r2 + 1.5
    with pytest.raises(EntradaInvalida, match="raices=False"):
        L.fracciones_parciales((1,), (1, r2), raices=False)
    assert (r2 == "x") is False and (LR.PI == None) is False  # noqa: E711


def test_raiz_doble_del_polinomio_dado_se_rehusa():
    # (x² − 2)²: no es irreducible (ni libre de cuadrados); se rehúsa al crear
    with pytest.raises(EntradaInvalida, match="no es irreducible.*x\\^2 − 2"):
        LR.raiz_real((1, 0, -4, 0, 4), Decimal("1.4"))


def test_un_inverso_equivocado_no_pasa_la_identidad_de_la_traza(monkeypatch):
    bueno = LR.p_inv_mod

    def malo(a, m):
        return LR.p_suma(bueno(a, m), (F(1), F(0)))  # + r: ya no es el inverso

    monkeypatch.setattr(LR, "p_inv_mod", malo)
    with pytest.raises(InvarianteRota, match="no recompone"):
        LR.bloque_raices((F(1),), CUB, CUB, 1)


def test_bloque_mal_planteado_falla_cerrado():
    with pytest.raises(InvarianteRota, match="no divide"):
        LR.bloque_raices((F(1),), CUB, (F(1), F(0), F(2), F(1)), 1)
    cuad = L._mul(CUB, CUB)
    with pytest.raises(InvarianteRota, match="invertible"):
        LR.bloque_raices((F(1),), cuad, CUB, 1)      # la multiplicidad es 2, no 1
