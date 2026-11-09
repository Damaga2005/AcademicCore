# SPDX-License-Identifier: MIT
"""L9 (2026-11-09): Laplace numérico con **polos múltiples no racionales** e
**impropias**.

Antes `antitransformada_numerica` rehusaba `mcd(D, D′) ≠ 1` (Aberth converge
lineal en una raíz múltiple) y `gr N ≥ gr D`. Ahora: Yun exacto separa
`D = c·Π P_k^k`, Aberth va sobre cada `P_k` (raíces simples) y los coeficientes
de `1/(s − p)^j` salen de la serie de Taylor de `N/Q` en `p`; el cociente de una
impropia da impulsos `δ^{(k)}` exactos.

Oráculos **independientes** del código probado:

* formas cerradas escritas a mano (tablas de Laplace), evaluadas en mpmath:
  1/(s² − 2)², 1/(s² + 2)², 1/(s² + 1)³ y 3/(s² + s + 1);
* para (s + 1)/(s³ + s + 1)² (sin forma cerrada): raíces por `mpmath.polyroots`
  y residuos por `mpmath.diff` de (s − p)²·F(s), es decir, otra búsqueda de
  raíces y otra forma de sacar los coeficientes; y, más grueso,
  `mpmath.invertlaplace` (Talbot);
* la derivada que usa `cruces.deriva` contra `mpmath.diff` de la forma cerrada.

No cubre: la conexión con `resolver_laplace(numerico=True)` en un circuito que
dé polos múltiples irracionales (no se ha montado ninguno); el valor de los
impulsos en t = 0 (son distribuciones).
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction as F
from types import SimpleNamespace

import pytest

from academic_core.domain.circuits.circuits import laplace_circuito as LC
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.cruces import deriva
from academic_core.domain.circuits.circuits.laplace_numerico import antitransformada_numerica

mp = pytest.importorskip("mpmath")

TS = ("0.1", "0.5", "1", "2.5", "4")


@pytest.fixture(autouse=True)
def _cifras():
    with mp.workdps(50):
        yield


def _mul(a, b):
    out = [F(0)] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            out[i + j] += x * y
    return tuple(out)


def _cerca(resp, f, tol="1e-28", ts=TS):
    for t in ts:
        got = mp.mpf(str(resp.evalua(Decimal(t))))
        ref = f(mp.mpf(t))
        assert abs(got - ref) < mp.mpf(tol) * max(1, abs(ref)), (t, got, ref)


def test_doble_real_irracional_contra_la_tabla():
    """1/(s² − 2)² = (a·t·cosh(at) − sinh(at))/(2a³), a = √2."""
    d = _mul((F(1), F(0), F(-2)), (F(1), F(0), F(-2)))
    r = antitransformada_numerica((F(1),), d)
    a = mp.sqrt(2)
    _cerca(r, lambda t: (a * t * mp.cosh(a * t) - mp.sinh(a * t)) / (2 * a ** 3))
    assert sorted(r.potencias) == [0, 0, 1, 1] and not r.exacto
    assert any("Yun" in c for c in r.comprobaciones)


def test_doble_complejo_irracional_contra_la_tabla():
    """1/(s² + 2)² = (sin(at) − a·t·cos(at))/(2a³), a = √2."""
    d = _mul((F(1), F(0), F(2)), (F(1), F(0), F(2)))
    r = antitransformada_numerica((F(1),), d)
    a = mp.sqrt(2)
    _cerca(r, lambda t: (mp.sin(a * t) - a * t * mp.cos(a * t)) / (2 * a ** 3))
    assert sorted(r.potencias) == [0, 1]          # un par: solo el de Im > 0


def test_triple_complejo_contra_la_tabla():
    """1/(s² + 1)³ = ((3 − t²)·sin t − 3t·cos t)/8."""
    q = (F(1), F(0), F(1))
    r = antitransformada_numerica((F(1),), _mul(_mul(q, q), q))
    _cerca(r, lambda t: ((3 - t * t) * mp.sin(t) - 3 * t * mp.cos(t)) / 8)
    assert sorted(r.potencias) == [0, 1, 2]


def _oraculo_cubica_doble(t):
    """(s + 1)/(s³ + s + 1)²: raíces por polyroots, residuos por mp.diff."""
    raices = mp.polyroots([1, 0, 1, 1], maxsteps=200, extraprec=200)
    total = mp.mpc(0)
    for p in raices:
        otras = [q for q in raices if q != p]

        def g(s, p=p, otras=otras):          # (s − p)²·F(s)
            return (s + 1) / ((s - otras[0]) ** 2 * (s - otras[1]) ** 2)
        c2 = g(p)
        c1 = mp.diff(g, p)
        total += (c1 + c2 * t) * mp.exp(p * t)
    return total.real


def test_cubica_irreducible_doble_contra_mpmath():
    c = (F(1), F(0), F(1), F(1))
    r = antitransformada_numerica((F(1), F(1)), _mul(c, c))
    _cerca(r, _oraculo_cubica_doble, tol="1e-25")
    # Talbot de mpmath, otro método entero (más grueso)
    for t in ("0.5", "2"):
        ref = mp.invertlaplace(lambda s: (s + 1) / (s ** 3 + s + 1) ** 2, mp.mpf(t),
                               method="talbot")
        assert abs(mp.mpf(str(r.evalua(Decimal(t)))) - ref) < mp.mpf("1e-15")


def test_simple_por_doble_mezclados():
    """(s³ + s + 1)²·(s + 3): una raíz simple racional y tres dobles irracionales;
    contra la suma de 1/(s+3)-parte (a mano) y la fracción de la cúbica por mpmath."""
    c = (F(1), F(0), F(1), F(1))
    d = _mul(_mul(c, c), (F(1), F(3)))
    r = antitransformada_numerica((F(1),), d)
    raices = mp.polyroots([1, 0, 1, 1], maxsteps=200, extraprec=200)

    def ref(t):
        total = mp.exp(-3 * t) / ((-27 - 3 + 1) ** 2)        # residuo simple en −3
        for p in raices:
            otras = [q for q in raices if q != p]

            def g(s, otras=otras):
                return 1 / ((s - otras[0]) ** 2 * (s - otras[1]) ** 2 * (s + 3))
            total += (mp.diff(g, p) + g(p) * t) * mp.exp(p * t)
        return mp.re(total)
    _cerca(r, ref, tol="1e-25")


def test_impropia_da_impulsos_exactos_y_la_parte_regular():
    """(s³ + 2)/(s² + s + 1) = s − 1 + 3/(s² + s + 1): δ′ − δ y
    3/(s² + s + 1) → 2√3·e^{−t/2}·sin(√3·t/2)."""
    r = antitransformada_numerica((F(1), F(0), F(0), F(2)), (F(1), F(1), F(1)))
    assert dict(r.impulsos) == {1: F(1), 0: F(-1)}
    assert all(isinstance(k, F) for _o, k in r.impulsos)
    _cerca(r, lambda t: 2 * mp.sqrt(3) * mp.exp(-t / 2) * mp.sin(mp.sqrt(3) * t / 2))
    assert "δ'(t)" in r.texto() and "-1·δ(t)" in r.texto()


def test_impropia_y_multiple_a_la_vez():
    """(s⁴)/(s² + 2)²: cociente 1 (δ) y resto −4s² − 4 sobre (s² + 2)²."""
    d = _mul((F(1), F(0), F(2)), (F(1), F(0), F(2)))
    r = antitransformada_numerica((F(1), F(0), F(0), F(0), F(0)), d)
    assert r.impulsos == ((0, F(1)),)
    a = mp.sqrt(2)
    # −4(s² + 2)/(s² + 2)² + 4/(s² + 2)²  =  −4/(s² + 2) + 4/(s² + 2)²
    _cerca(r, lambda t: -4 * mp.sin(a * t) / a
           + 4 * (mp.sin(a * t) - a * t * mp.cos(a * t)) / (2 * a ** 3))


def test_numerador_multiplo_del_denominador_solo_impulsos():
    d = _mul((F(1), F(0), F(-2)), (F(1), F(0), F(-2)))
    r = antitransformada_numerica(_mul(d, (F(2), F(5))), d)
    assert r.impulsos == ((1, F(2)), (0, F(5))) and r.polos == ()
    assert r.evalua(Decimal(1)) == 0


def test_la_derivada_de_cruces_usa_la_potencia():
    d = _mul((F(1), F(0), F(2)), (F(1), F(0), F(2)))
    r = antitransformada_numerica((F(1),), d)
    resp = SimpleNamespace(terminos=(LC._TerminoNumerico(r),), t0=Decimal(0), senos=())
    a = mp.sqrt(2)
    f = lambda t: (mp.sin(a * t) - a * t * mp.cos(a * t)) / (2 * a ** 3)
    for t in ("0.3", "1.7", "3"):
        got = mp.mpf(str(deriva(resp, Decimal(t))))
        assert abs(got - mp.diff(f, mp.mpf(t))) < mp.mpf("1e-28"), t


def test_entradas_que_siguen_rehusandose():
    with pytest.raises(EntradaInvalida, match="nulo"):
        antitransformada_numerica((F(1),), (F(0),))
    with pytest.raises(EntradaInvalida, match="constante"):
        antitransformada_numerica((F(1),), (F(3),))


def test_un_coeficiente_corrupto_lo_atrapa_la_recombinacion():
    from decimal import localcontext

    from academic_core.domain.circuits.circuits import laplace_numerico as LN
    from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
    d = _mul((F(1), F(0), F(2)), (F(1), F(0), F(2)))
    with localcontext() as ctx:
        ctx.prec = 60
        a = Decimal(2).sqrt()
        j = LN._C(Decimal(0), a)
        # 1/(s² + 2)² = Σ_{±} [c2/(s ∓ ja)² + c1/(s ∓ ja)], c2 = −1/(4a²)·…: a mano
        c2 = LN._C(Decimal(-1) / (4 * a * a))                  # 1/(2ja)² = −1/(4a²)
        c1 = LN._C(Decimal(0), Decimal(-1) / (4 * a ** 3))     # −2/(2ja)³ = −j/(4a³)
        conj = lambda z: LN._C(z.re, -z.im)
        buenos = [(j, 2, c2), (j, 1, c1), (conj(j), 2, conj(c2)), (conj(j), 1, conj(c1))]
        LN._verifica_multiple((F(1),), d, buenos)
        malos = list(buenos)
        malos[1] = (j, 1, LN._C(c1.re, c1.im * Decimal("1.0001")))
        with pytest.raises(InvarianteRota):
            LN._verifica_multiple((F(1),), d, malos)


def _resp(r):
    return SimpleNamespace(terminos=(LC._TerminoNumerico(r),), t0=Decimal(0), senos=())


def test_los_modos_de_cruces_llevan_la_potencia():
    """`_modos_complejos` reconstruye x(t) = Σ Re(c·τ^m·e^{pτ}) y `modos` acota |x(t)|
    con c·τ^m·e^{στ}: con 1/(s² + 2)² (crece como t) la cota sin la potencia falla."""
    from academic_core.domain.circuits.circuits import cruces as CR
    d = _mul((F(1), F(0), F(2)), (F(1), F(0), F(2)))
    r = antitransformada_numerica((F(1),), d)
    resp = _resp(r)
    mc = CR._modos_complejos(resp)
    ms = CR.modos(resp)
    for t in ("0.7", "5", "40"):
        tt = mp.mpf(t)
        x = sum((mp.mpc(float(cr), float(ci)) * tt ** m
                 * mp.exp(mp.mpc(float(pr), float(pi)) * tt)).real
                for (cr, ci), (pr, pi), m, _rel in mc)
        ref = mp.mpf(str(r.evalua(Decimal(t))))
        assert abs(x - ref) < mp.mpf("1e-12") * max(1, abs(ref)), t
        cota = sum(abs(float(c)) * float(tt) ** m * mp.exp(float(s) * tt)
                   for s, _w, m, c in ms)
        assert abs(ref) <= cota * (1 + mp.mpf("1e-12")), t
