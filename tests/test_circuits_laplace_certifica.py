# SPDX-License-Identifier: MIT
"""L8 (2026-11-11, vigesimosegunda tanda): certificados de `laplace_raices`.

Tres huecos que quedaban abiertos en la vigesimoprimera tanda:

1. no había cota demostrada del error de `BloqueRaices.evalua`;
2. `raiz_real` no comprobaba que su polinomio fuera irreducible (fallaba
   cerrado con un umbral heurístico, 10⁻⁴⁵, probado en dos casos);
3. grados por encima de 12 sin probar y tiempos sin medir.

Oráculos **independientes** del código probado:

* `mpmath` a 120 cifras: π, e^x, cos, sen; raíces por `polyroots` y la suma de
  residuos `N(r)/D′(r)·e^{rt}` (raíces simples); la EDO por `odefun` (polos
  múltiples);
* `sympy` (`Poly.is_irreducible`, `primitive_element`, `div`) para la
  irreducibilidad sobre ℚ y el grado de compuestos;
* familias cuya irreducibilidad es un teorema: Eisenstein, ciclotómicos Φ_n,
  Swinnerton-Dyer (irreducibles y reducibles módulo **todo** primo: el camino
  de los patrones módulo p no basta y hace falta la búsqueda por raíces);
  productos construidos (reducibles por construcción).

Lo que estas pruebas **no** demuestran: el teorema de Smith y el redondeo
correcto de `decimal` son hipótesis (dichas en `laplace_certifica`); la cota
se contrasta con mpmath en los casos nombrados aquí, no en todos.
"""

from __future__ import annotations

import decimal
import random
import time
from decimal import Decimal
from fractions import Fraction as F

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuits import laplace as L
from academic_core.domain.circuits.circuits import laplace_certifica as C
from academic_core.domain.circuits.circuits import laplace_raices as LR
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota

sp = pytest.importorskip("sympy")

DPS = 120


def _mp(x):
    return mp.mpf(str(x))


def _contiene(bola, ref) -> bool:
    with mp.workdps(DPS):
        return abs(_mp(bola.c) - ref) <= _mp(bola.r)


# --------------------------------------------------------------------------- #
# 1. Aritmética de bolas contra mpmath
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("prec", [40, 80])
def test_pi_exp_cos_sen_encierran_el_valor_de_mpmath(prec):
    A = C.Arit(prec)
    with mp.workdps(DPS):
        assert _contiene(A.pi(), +mp.pi)
        assert A.pi().r < Decimal(10) ** -(prec - 4)
        xs = ["0", "1e-30", "0.5", "-3.25", "7", "-700.125", "123456.789", "-1e6",
              "31415926.5358979"]
        for x in xs:
            for rad in ("0", "1e-35"):
                b = A.de(Decimal(x), Decimal(rad))
                e = A.exp(b)
                co, se = A.cos_sen(b)
                xm = _mp(x)
                # el valor en el centro y en los dos extremos de la bola
                for p in (xm, xm - _mp(rad), xm + _mp(rad)):
                    assert _contiene(e, mp.exp(p)), (x, rad)
                    assert _contiene(co, mp.cos(p)), (x, rad)
                    assert _contiene(se, mp.sin(p)), (x, rad)
                # y no son bolas de adorno: radio pequeño frente al valor
                if rad == "0" and abs(xm) < 1000:
                    assert e.r <= Decimal(10) ** -(prec - 5) * (abs(e.c) + 1)
                    assert co.r <= Decimal(10) ** -(prec - 8)


def test_operaciones_de_bolas_al_azar_encierran():
    rnd = random.Random(7)
    A = C.Arit(30)
    with mp.workdps(DPS):
        for _ in range(300):
            a = F(rnd.randint(-10 ** 40, 10 ** 40), rnd.randint(1, 10 ** 35))
            b = F(rnd.randint(-10 ** 40, 10 ** 40), rnd.randint(1, 10 ** 35))
            ba, bb = A.de(a), A.de(b)
            am, bm = mp.mpf(a.numerator) / a.denominator, mp.mpf(b.numerator) / b.denominator
            assert _contiene(A.suma(ba, bb), am + bm)
            assert _contiene(A.resta(ba, bb), am - bm)
            assert _contiene(A.mul(ba, bb), am * bm)
            assert _contiene(A.neg(ba), -am)
            assert _contiene(A.div_ent(ba, 7), am / 7)


def test_neg_no_redondea_a_28_cifras():
    # regresión: `-x` y `abs(x)` de Decimal redondean al contexto por defecto
    # (28 cifras); la primera versión los usaba y daba (√3)(−√3) = −3 ± 10⁻⁷⁰
    # con el centro a 10⁻²⁷ del valor: la búsqueda de factores no los veía
    A = C.Arit(80)
    x = A.de(Decimal("1.732050807568877293527446341505872366942805253810380628055806979451933"))
    p = A.mul(A.neg(x), x)
    with mp.workdps(DPS):
        ref = -_mp(x.c) ** 2
        assert _contiene(p, ref) and abs(_mp(p.c) - ref) < mp.mpf("1e-75")


# --------------------------------------------------------------------------- #
# 2. Discos de Smith exactos y parejas
# --------------------------------------------------------------------------- #
def _aprox(coefs, prec=90):
    return LR._raices_num(tuple(F(c) for c in coefs), prec, 50)


@pytest.mark.parametrize("coefs", [
    (1, 0, 1, 1), (1, 0, -3, 1), (1, 2, 3, 4, 5), (1,) + (0,) * 6 + (1, 1),
    (1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1),
])
def test_los_discos_exactos_contienen_las_raices_de_mpmath(coefs):
    zs = _aprox(coefs)
    radios = C.discos_exactos(coefs, zs)
    assert radios is not None
    pares = C.parejas(True, zs, radios)
    assert pares is not None
    with mp.workdps(DPS):
        ref = mp.polyroots([mp.mpf(c) for c in coefs], maxsteps=500, extraprec=400)
        for r in ref:
            dist = [abs(mp.mpc(_mp(z.re), _mp(z.im)) - r) for z in zs]
            k = dist.index(min(dist))
            assert dist[k] <= _mp(radios[k])
            # la pareja de una raíz real es ella misma; la de una compleja, su conjugada
            if abs(mp.im(r)) < mp.mpf("1e-100"):
                assert pares[k] == k
            else:
                assert pares[k] != k and (zs[pares[k]].im > 0) != (zs[k].im > 0)


def test_discos_que_se_tocan_o_aproximaciones_repetidas_no_certifican():
    zs = _aprox((1, 0, 1, 1))
    assert C.discos_exactos((1, 0, 1, 1), [zs[0], zs[0], zs[2]]) is None
    # aproximaciones malas: discos grandes que se solapan
    from academic_core.domain.circuits.circuits.laplace_numerico import _C
    malo = [_C(Decimal("0.1")), _C(Decimal("0.2")), _C(Decimal("0.3"))]
    assert C.discos_exactos((1, 0, 1, 1), malo) is None
    assert C.parejas(False, zs, [Decimal(0)] * 3) is None


# --------------------------------------------------------------------------- #
# 3. Cota de evalua contra mpmath (residuos a 120 cifras)
# --------------------------------------------------------------------------- #
def _bloque(num, den):
    terms, _ = L.fracciones_parciales(num, den)
    bl = [t.params[0] for t in terms if t.kind == "raices"]
    assert len(bl) == 1
    return bl[0]


def _residuos(num, den, t, dps=DPS):
    """Σ N(r)/D′(r)·e^{rt}, raíces simples de mpmath a `dps` cifras."""
    with mp.workdps(dps):
        d = [mp.mpf(F(c).numerator) / F(c).denominator for c in den]
        n = [mp.mpf(F(c).numerator) / F(c).denominator for c in num]
        dd = [c * (len(d) - 1 - i) for i, c in enumerate(d[:-1])]
        tot = mp.mpf(0)
        for r in mp.polyroots(d, maxsteps=3000, extraprec=4 * dps * 4):
            tot += mp.polyval(n, r) / mp.polyval(dd, r) * mp.exp(r * mp.mpf(t))
        return mp.re(tot)


CASOS_SIMPLES = [
    ((1,), (1, 0, 1, 1)),                                  # s³ + s + 1
    ((1, 0, 2), (1, 0, -3, 1)),                            # tres reales irracionales
    ((3, -1), (1, 2, 3, 4, 5)),
    ((1, 0, 2), (1,) + (0,) * 9 + (2, -1, 3)),             # grado 12
    ((1, 1), (1,) + (0,) * 14 + (1, 1)),                   # grado 16 (s¹⁶ + s + 1)
    ((1,), (1,) + (0,) * 18 + (3, 1)),                     # grado 20
]


@pytest.mark.parametrize("num,den", CASOS_SIMPLES)
@pytest.mark.parametrize("t", ["0", "0.3", "2.5", "17"])
def test_la_cota_cubre_el_error_real_y_es_estrecha(num, den, t):
    b = _bloque(num, den)
    # el oráculo es N/D entero: el bloque tiene que ser todo el denominador
    assert b.P == tuple(F(c) for c in den), b.P
    with decimal.localcontext() as ctx:
        ctx.prec = 50
        v, cota = b.evalua_con_cota(Decimal(t))
    assert cota is not None
    # el bloque es todo N/D salvo que haya otros factores: aquí solo hay uno
    ref = _residuos(num, den, t)
    with mp.workdps(DPS):
        err = abs(_mp(v) - ref)
        assert err <= _mp(cota), (t, err, cota)
        # estrecha: unas pocas unidades de la última cifra a 50 cifras
        assert _mp(cota) <= mp.mpf("1e-46") * max(1, abs(ref)), (t, cota)


def test_la_cota_con_polo_multiple_contra_la_edo():
    den = LR.p_mul(LR.p_mul((F(1), F(0), F(1), F(1)), (F(1), F(0), F(1), F(1))),
                   (F(1), F(0), F(1), F(1)))
    b = _bloque((F(1),), den)
    assert b.m == 3
    with mp.workdps(90):
        d = [mp.mpf(c.numerator) / c.denominator for c in den]
        n = len(d) - 1
        h = [mp.mpf(0)] * (n - 1) + [mp.mpf(1)]           # 1/D: x^{(n−1)}(0⁺) = 1
        f = mp.odefun(lambda _t, y: list(y[1:]) + [-sum(d[i] * y[n - i] for i in range(1, n + 1))],
                      0, h)
        for t in ("0.7", "3"):
            with decimal.localcontext() as ctx:
                ctx.prec = 50
                v, cota = b.evalua_con_cota(Decimal(t))
            ref = f(mp.mpf(t))[0]
            assert abs(_mp(v) - ref) <= _mp(cota) + mp.mpf("1e-80")
            assert _mp(cota) <= mp.mpf("1e-46") * max(1, abs(ref))


@pytest.mark.parametrize("signo", [1, -1])
def test_la_cota_con_raices_casi_dobles_cuenta_la_cancelacion(signo):
    den = (F(1), F(0), F(-3), F(2) + F(signo, 10 ** 80))
    b = _bloque((F(1),), den)
    for t in ("0.5", "3"):
        with decimal.localcontext() as ctx:
            ctx.prec = 50
            v, cota = b.evalua_con_cota(Decimal(t))
        # raíces a 10⁻⁴⁰: N(r)/D′(r) pierde ~80 cifras; a 120 el oráculo erraba
        # en 10⁻⁴¹ (comprobado: a 250 y a 400 cifras coinciden entre sí)
        ref = _residuos((1,), den, t, dps=400)
        with mp.workdps(400):
            assert abs(_mp(v) - ref) <= _mp(cota)
            assert _mp(cota) <= mp.mpf("1e-45") * max(1, abs(ref))


def test_un_valor_equivocado_se_refleja_en_la_cota():
    b = _bloque((1,), (1, 0, 1, 1))
    with decimal.localcontext() as ctx:
        ctx.prec = 50
        v = b.evalua(Decimal("1.5"))
        malo = v + Decimal("1e-20")
        assert b.cota_error(Decimal("1.5"), malo) >= Decimal("1e-20")


def test_raices_peores_dan_cota_mayor_pero_valida():
    # metamórfica: si las aproximaciones guardadas empeoran, Smith da discos más
    # grandes y la cota crece, pero sigue cubriendo el error (no se fía de nada)
    from academic_core.domain.circuits.circuits.laplace_numerico import _C
    num, den = (1,), (1, 0, 1, 1)
    b = _bloque(num, den)
    b.modos()
    with decimal.localcontext() as ctx:
        ctx.prec = 50
        v, buena = b.evalua_con_cota(Decimal("2"))
        b._zs = [_C(z.re + Decimal("1e-30"), z.im) for z in b._zs]
        peor = b.cota_error(Decimal("2"), v)
    ref = _residuos(num, den, "2")
    with mp.workdps(DPS):
        assert peor > buena and abs(_mp(v) - ref) <= _mp(peor)
        assert _mp(peor) > mp.mpf("1e-32")


def test_raices_que_no_se_separan_fallan_cerrado():
    from academic_core.domain.circuits.circuits.laplace_numerico import _C
    b = _bloque((1,), (1, 0, 1, 1))
    b.modos()
    b._zs = [_C(Decimal("0.1")), _C(Decimal("0.2")), _C(Decimal("0.3"))]
    b.cifras = LR._PREC_TOPE                      # que no pueda recalcularlas (tope)
    with pytest.raises(InvarianteRota, match="no se separan"):
        b.cota_error(Decimal(1), Decimal(0))


def test_con_constantes_no_hay_cota_demostrada_y_lo_dice():
    w = 100 * LR.PI
    terms, _ = L.fracciones_parciales((w,), (1, 0, w * w))
    b = terms[0].params[0]
    assert b.racional() is False
    assert b.cota_error(Decimal("0.01")) is None
    with pytest.raises(EntradaInvalida):
        _bloque((1,), (1, 0, 1, 1)).cota_error(Decimal(-1))


# --------------------------------------------------------------------------- #
# 4. Irreducibilidad sobre ℚ
# --------------------------------------------------------------------------- #
def _sp_poli(coefs):
    x = sp.Symbol("x")
    return sp.Poly([sp.Rational(F(c).numerator, F(c).denominator) for c in coefs], x)


def test_irreducibilidad_al_azar_contra_sympy():
    rnd = random.Random(2026)
    vistos = {True: 0, False: 0}
    for _ in range(400):
        n = rnd.randint(2, 9)
        coefs = [rnd.randint(1, 4)] + [rnd.randint(-6, 6) for _ in range(n)]
        if coefs[-1] == 0:
            coefs[-1] = 1
        if rnd.random() < 0.4:                                 # forzar productos
            k = rnd.randint(1, 3)
            otro = [1] + [rnd.randint(-3, 3) for _ in range(k)]
            coefs = [int(c) for c in LR.p_mul(tuple(map(F, coefs)), tuple(map(F, otro)))]
        p = _sp_poli(coefs)
        esperado = p.is_irreducible
        irred, factor = C.irreducible_q(coefs)
        assert irred == esperado, coefs
        vistos[irred] += 1
        if not irred:
            fp = _sp_poli(factor)
            assert 1 <= fp.degree() < p.degree()
            assert sp.div(p, fp)[1].is_zero, (coefs, factor)
    assert vistos[True] >= 80 and vistos[False] >= 80


@pytest.mark.parametrize("n", [3, 5, 7, 9, 12, 15, 16, 20, 21, 24, 30, 36, 40, 51, 60])
def test_ciclotomicos_irreducibles(n):
    x = sp.Symbol("x")
    phi = sp.Poly(sp.cyclotomic_poly(n, x), x)
    assert C.irreducible_q([int(c) for c in phi.all_coeffs()]) == (True, None)


def _swinnerton_dyer(primos):
    x = sp.Symbol("x")
    signos = __import__("itertools").product([1, -1], repeat=len(primos))
    expr = 1
    for s in signos:
        expr *= x - sum(si * sp.sqrt(p) for si, p in zip(s, primos))
    return [int(c) for c in sp.Poly(sp.expand(expr), x).all_coeffs()]


@pytest.mark.parametrize("primos", [(2, 3), (2, 3, 5)])
def test_swinnerton_dyer_irreducibles_aunque_factoricen_modulo_todo_primo(primos):
    f = _swinnerton_dyer(primos)
    # módulo cualquier primo bueno los factores son de grado ≤ 2: el patrón
    # módulo p no descarta nada y la prueba viene de la búsqueda por raíces
    for q in C._PRIMOS[:20]:
        g = C._grados_mod_p(list(reversed(f)), q)
        assert g is None or max(g) <= 2
    assert C.irreducible_q(f) == (True, None)
    assert C.irreducible_q(LR.p_mul(tuple(map(F, f)), (F(1), F(0), F(-7))))[0] is False


@pytest.mark.parametrize("coefs", [
    (1, 0, 0, 0, 4),                    # x⁴ + 4 = (x² + 2x + 2)(x² − 2x + 2), sin raíces racionales
    (1, 0, 0, 0, 0, 0, 0, 0, -1),       # x⁸ − 1
    (4, 0, -1),                         # (2x − 1)(2x + 1): principal ≠ 1
    (1, 0, -4, 0, 4),                   # (x² − 2)²: no libre de cuadrados
])
def test_reducibles_dan_un_factor_que_divide(coefs):
    irred, factor = C.irreducible_q(coefs)
    assert irred is False
    assert sp.div(_sp_poli(coefs), _sp_poli(factor))[1].is_zero


def test_eisenstein_irreducibles():
    rnd = random.Random(11)
    for _ in range(60):
        p = rnd.choice([2, 3, 5, 7])
        n = rnd.randint(2, 14)
        coefs = [rnd.choice([1, 2, 4, 8, 9])] + [p * rnd.randint(-4, 4) for _ in range(n - 1)] \
            + [p * rnd.choice([1, 2, 3, 4, 6])]
        if coefs[0] % p == 0 or coefs[-1] % (p * p) == 0:
            continue
        assert C.irreducible_q(coefs) == (True, None), coefs


def test_topes_fallan_cerrado():
    with pytest.raises(C.NoDemostrable, match="grado"):
        C.irreducible_q((1,) + (0,) * 40 + (2,))
    with pytest.raises(C.NoDemostrable, match="compuesto"):
        C.compuesto_irreducible([(1, 0, -2), (1, 0, -3), (1, 0, -5), (1, 0, -7),
                                 (1, 0, -11), (1, 0, -13)])


@pytest.mark.parametrize("polis", [
    [(1, 0, -2), (1, 0, -3)],
    [(1, 0, -2), (1, 0, -8)],
    [(1, 0, -2), (1, 0, 0, -2)],
    [(1, 0, -2), (1, 0, 0, 0, -2)],                 # √2 = (⁴√2)²: dependientes
    [(1, 0, 0, -2), (1, 0, 0, -16)],                # ∛16 = 2·∛4 = (∛2)²·2
    [(1, 0, -2), (1, 0, -3), (1, 0, -6)],
    [(1, 0, -2), (1, 0, -3), (1, 0, -5)],
    [(1, 0, 1, 1), (1, 0, -2)],
])
def test_compuesto_contra_el_elemento_primitivo_de_sympy(polis):
    x = sp.Symbol("x")
    gens = []
    for p in polis:
        raices = sp.Poly(list(p), x).real_roots()
        gens.append(max(raices))                     # cualquier raíz real vale para el grado
    mini, _coefs = sp.polys.numberfields.primitive_element(gens, x)
    total = 1
    for p in polis:
        total *= len(p) - 1
    esperado = sp.Poly(mini, x).degree() == total
    assert C.compuesto_irreducible(polis)[0] is esperado


# --------------------------------------------------------------------------- #
# 5. raiz_real y las constantes: lo demostrado en lugar del umbral
# --------------------------------------------------------------------------- #
def test_un_elemento_legitimo_muy_pequeno_ya_no_se_rehusa():
    # (√2 − 1)^200 ≈ 10⁻⁷⁷: con el umbral 10⁻⁴⁵ de la suma de módulos se tomaba
    # por «constantes dependientes» (falso positivo); ahora la igualdad es exacta
    r2 = LR.raiz_cuadrada(2)
    e = (r2 - 1) ** 200
    assert e != 0 and bool(e)
    with mp.workdps(DPS):
        # `valor` va a cifras absolutas: (√2 − 1)²⁰⁰ resta dos números de ~10⁷⁶ y
        # a 100 cifras daría 0 (limitación de `valor`, no de la igualdad exacta)
        assert abs(_mp(e.valor(300)) - (mp.sqrt(2) - 1) ** 200) < mp.mpf("1e-110")


def test_raiz_real_reducible_sin_raices_racionales_se_rehusa():
    with pytest.raises(EntradaInvalida, match="no es irreducible"):
        LR.raiz_real((1, 0, 0, 0, 4), Decimal("1"))          # x⁴ + 4, sin raíz real
    with pytest.raises(EntradaInvalida, match="no es irreducible"):
        LR.raiz_n(8, 3)                                       # x³ − 8
    with pytest.raises(EntradaInvalida, match="no es irreducible"):
        LR.raiz_real(LR.p_mul((F(1), F(0), F(-2)), (F(1), F(0), F(1), F(1))), Decimal("1.4"))


def test_raiz_real_con_coeficientes_no_racionales_no_entra():
    r2 = LR.raiz_cuadrada(2)
    with pytest.raises(EntradaInvalida, match="no racionales"):
        LR.raiz_real((1, 0, -r2), Decimal("1.2"))


def test_constantes_independientes_se_combinan_y_dependientes_no():
    r2, r3, c2 = LR.raiz_cuadrada(2), LR.raiz_cuadrada(3), LR.raiz_n(2, 3)
    assert (r2 + r3) * (r3 - r2) == 1
    assert (r2 * c2) ** 6 == 32
    r6 = LR.raiz_cuadrada(6)
    with pytest.raises(EntradaInvalida, match="no son independientes"):
        _ = r6 * (r2 * r3)                     # ℚ(√2, √3, √6) tiene grado 4, no 8
    c4 = LR.raiz_n(2, 4)
    with pytest.raises(EntradaInvalida, match="no son independientes"):
        _ = c4 + r2


@pytest.mark.perf
def test_tiempos_de_la_irreducibilidad_razonables():
    # medida, no cota de rendimiento: lo que tarda aquí (máquina de la prueba)
    t0 = time.perf_counter()
    C.irreducible_q(_swinnerton_dyer((2, 3, 5)))
    C.compuesto_irreducible([(1, 0, -2), (1, 0, -3), (1, 0, 0, -2)])
    assert time.perf_counter() - t0 < 60


# --------------------------------------------------------------------------- #
# 6. Añadidas tras las mutaciones (cuatro sobrevivían a las pruebas de arriba)
# --------------------------------------------------------------------------- #
def test_radio_de_smith_a_mano():
    # P = x² − 1, aproximaciones 1.1 y −1: |P(1.1)| = 0.21, |1.1 − (−1)| = 2.1,
    # radio = 2·0.21/2.1 = 0.2; en −1, P = 0 y el radio es 0
    from academic_core.domain.circuits.circuits.laplace_numerico import _C
    r = C.discos_exactos((1, 0, -1), [_C(Decimal("1.1")), _C(Decimal(-1))])
    assert F(r[0]) >= F(1, 5) and F(r[0]) - F(1, 5) < F(1, 10 ** 25)
    assert r[1] == 0


def test_pareja_ambigua_no_se_decide():
    # el conjugado del disco 0 corta a los discos 1 y 2: no se sabe cuál es su pareja
    from academic_core.domain.circuits.circuits.laplace_numerico import _C
    zs = [_C(Decimal(0), Decimal(1)), _C(Decimal(0), Decimal(-1)),
          _C(Decimal("0.3"), Decimal(-1))]
    assert C.parejas(True, zs, [Decimal("0.2"), Decimal("0.1"), Decimal("0.1")]) is None
    # con dos discos y radios pequeños, la pareja sí se decide
    assert C.parejas(True, zs[:2], [Decimal("0.1"), Decimal("0.1")]) == [1, 0]


def test_el_encierro_contiene_la_verdad_con_raices_movidas_en_la_parte_imaginaria():
    # aproximaciones de un par complejo movidas 10⁻²⁵ en la parte imaginaria:
    # el radio de Smith lo cubre y la bola tiene que contener el valor verdadero
    from academic_core.domain.circuits.circuits.laplace_numerico import _C
    num, den = (1,), (1, 0, 1, 1)
    b = _bloque(num, den)
    b.modos()
    zs = [_C(z.re, z.im + (Decimal("1e-25") if z.im != 0 else 0)) for z in b._zs]
    P = tuple(F(c) for c in den)
    radios = C.discos_exactos(P, zs)
    pares = C.parejas(True, zs, radios)
    for t in ("1", "40"):
        bola = C.encierra_bloque(b.cs, zs, radios, pares, Decimal(t), 90)
        assert _contiene(bola, _residuos(num, den, t)), t


def _sylvester(a, b):
    """Res(A, B) por definición: determinante de la matriz de Sylvester (sympy).
    (`sympy.resultant` no vale de oráculo del signo: con A = 2x − 2 y
    B = 2x³ + 3x² + 3 da −64 en los dos órdenes; Sylvester y lc(A)³·B(1) dan 64.)"""
    A, B = list(reversed(a)), list(reversed(b))          # de mayor a menor
    m, n = len(A) - 1, len(B) - 1
    filas = [[0] * i + A + [0] * (n - 1 - i) for i in range(n)] + \
            [[0] * i + B + [0] * (m - 1 - i) for i in range(m)]
    return F(int(sp.Matrix(filas).det()))


def test_resultante_contra_sylvester():
    rnd = random.Random(5)
    for _ in range(80):
        a = [F(rnd.randint(-5, 5)) for _ in range(rnd.randint(1, 6))] + [F(rnd.randint(1, 3))]
        b = [F(rnd.randint(-5, 5)) for _ in range(rnd.randint(1, 6))] + [F(rnd.randint(1, 3))]
        assert C._resultante(a, b) == _sylvester(a, b), (a, b)
    assert C._resultante([F(-2), F(2)], [F(3), F(0), F(3), F(2)]) == 64
