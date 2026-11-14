# SPDX-License-Identifier: MIT
"""CI-7 ola 40 (§8.9.3): anotaciones y especificaciones de las vistas que
faltaban (dominio ``circuits.anotaciones_vistas``).

Oráculos (no son el código probado):

* pico y extremos: fuerza bruta con ``Fraction`` sobre listas aleatorias.
* familia: cada curva se comprueba sobre una rejilla densa de su recta a trozos
  calculada **aquí** con ``Fraction``; el veredicto se deriva de esa rejilla.
* margen de módulo: (a) muestreo denso de cada segmento con ``Fraction``
  (el resultado está entre el mínimo muestreado y ese mínimo menos el paso);
  (b) ``L(s) = K/(s+1)³`` analítico, minimizado con ``scipy`` sobre la curva
  continua; (c) ``L = K/(1+jω)``: la circunferencia de centro K/2 dista 1 de −1;
  (d) una curva que pasa por −1.
* ROE: el ejemplo CI-RF-06 del spec (``Z_L = 15 − j10``, ``Z₀ = 50``:
  ``|Γ| = 0,5535``, ROE = 3,48); en una línea sin pérdidas ``|Γ|`` no cambia;
  la carta Y da el mismo ``|Γ|``.
"""

from __future__ import annotations

import cmath
import math
import random
from decimal import Decimal as D
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuits.anotaciones_vistas import (
    comprueba_familia,
    comprueba_roe,
    extremos,
    margen_modulo,
    pico_dominante,
    roe_de,
)
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida


def _d(v) -> D:
    return D(repr(float(v))) if isinstance(v, float) else D(v)


# ── pico y extremos ─────────────────────────────────────────────────────────


def test_pico_dominante_contra_fuerza_bruta():
    r = random.Random(40)
    for _ in range(300):
        n = r.randint(1, 30)
        xs = sorted(F(r.randint(0, 50), r.randint(1, 4)) for _ in range(n))
        ys = [F(r.randint(-20, 20), r.randint(1, 3)) for _ in range(n)]
        pts = [(D(x.numerator) / D(x.denominator), D(y.numerator) / D(y.denominator))
               for x, y in zip(xs, ys)]
        positivos = [(i, y) for i, (x, y) in enumerate(zip(xs, ys)) if x > 0]
        p = pico_dominante(pts)
        if not positivos:
            assert p is None
            continue
        ymax = max(y for _i, y in positivos)
        i0 = next(i for i, y in positivos if y == ymax)          # primera ocurrencia
        assert p.y == pts[i0][1] and p.x == pts[i0][0]


def test_pico_dominante_no_cuenta_la_continua_y_lo_dice():
    p = pico_dominante([(D(0), D(10)), (D(5), D(-3)), (D(10), D(-1))])
    assert (p.x, p.y) == (D(10), D(-1))
    assert any("continua" in a for a in p.avisos)
    assert pico_dominante([(D(0), D(1))]) is None
    assert pico_dominante([]) is None


def test_extremos_contra_fuerza_bruta():
    r = random.Random(41)
    for _ in range(300):
        n = r.randint(1, 25)
        ys = [r.randint(-9, 9) for _ in range(n)]
        pts = [(D(i), D(y)) for i, y in enumerate(ys)]
        e = extremos(pts)
        assert e.y_max == max(ys) and e.x_max == ys.index(max(ys))
        assert e.y_min == min(ys) and e.x_min == ys.index(min(ys))
    assert extremos([]) is None


def test_float_se_rechaza():
    with pytest.raises(EntradaInvalida):
        pico_dominante([(1.0, D(1))])
    with pytest.raises(EntradaInvalida):
        extremos([(D(1), 2.0)])
    with pytest.raises(EntradaInvalida):
        margen_modulo([[(D(0), D(0))]], 0.5)
    with pytest.raises(EntradaInvalida):
        comprueba_roe([(D(0), D(0))], 2.0)


# ── familia ─────────────────────────────────────────────────────────────────


def _rejilla(xs, ys, a, b, n=4000):
    """Valores de la recta a trozos en ``n + 1`` puntos de ``[a, b]`` más los
    vértices que caen dentro (Fraction)."""
    salida = []
    rejilla = sorted({a + (b - a) * F(k, n) for k in range(n + 1)}
                     | {x for x in xs if a <= x <= b})
    for x in rejilla:
        for i in range(1, len(xs)):
            if xs[i - 1] <= x <= xs[i]:
                if xs[i] == xs[i - 1]:
                    salida.append(ys[i - 1])
                else:
                    t = (x - xs[i - 1]) / (xs[i] - xs[i - 1])
                    salida.append(ys[i - 1] + t * (ys[i] - ys[i - 1]))
                break
        else:
            if len(xs) == 1 and x == xs[0]:
                salida.append(ys[0])
    return salida


def test_familia_contra_rejilla_densa():
    r = random.Random(42)
    for _ in range(60):
        familia, oraculo = [], []
        a, b = F(r.randint(0, 5)), F(r.randint(6, 12))
        nivel = F(r.randint(-3, 3))
        tipo = r.choice(("min", "max"))
        for c in range(r.randint(1, 4)):
            x0 = F(r.randint(0, 8))
            xs = [x0 + k for k in range(r.randint(2, 8))]
            ys = [F(r.randint(-6, 6)) for _ in xs]
            familia.append((f"c{c}", [(D(int(x)), D(int(y))) for x, y in zip(xs, ys)]))
            lo, hi = max(a, xs[0]), min(b, xs[-1])
            if lo > hi:
                oraculo.append(None)
                continue
            vals = _rejilla(xs, ys, lo, hi)
            peor = min(vals) - nivel if tipo == "min" else nivel - max(vals)
            oraculo.append(peor)
        res = comprueba_familia(familia, tipo, int(nivel), int(a), int(b))
        comprobadas = [m for m in oraculo if m is not None]
        if any(m < 0 for m in comprobadas):
            assert res.veredicto == "NO CUMPLE"
        elif not comprobadas or None in oraculo:
            assert res.veredicto == "SIN VERIFICAR"
        else:
            assert res.veredicto == "CUMPLE"
        if comprobadas:
            # el peor margen del dominio es el de la rejilla (que incluye los
            # vértices: con interpolación lineal el extremo está en uno)
            assert F(str(res.peor.margen)) == min(comprobadas)
        assert len(res.sin_comprobar) == oraculo.count(None)


def test_familia_falla_cerrado():
    c1 = ("a", [(D(0), D(1)), (D(2), D(3))])
    c2 = ("b", [(D(5), D(-1)), (D(6), D(-1))])
    res = comprueba_familia([c1, c2], "min", 0, 0, 1)
    assert res.veredicto == "SIN VERIFICAR" and res.sin_comprobar == ("b",)
    assert not res.cumple and "b" in res.avisos[0]
    # una violación manda aunque haya curvas sin comprobar
    res = comprueba_familia([c1, c2], "min", 2, 0, 1)
    assert res.veredicto == "NO CUMPLE" and res.peor_curva == "a"
    assert comprueba_familia([], "min", 0).veredicto == "SIN VERIFICAR"
    res = comprueba_familia([c2], "min", 0, 0, 1)
    assert res.veredicto == "SIN VERIFICAR" and res.peor is None
    assert comprueba_familia([c1], "min", 0).veredicto == "CUMPLE"


# ── Nyquist: margen de módulo ───────────────────────────────────────────────


def test_margen_contra_segmentos_muestreados():
    r = random.Random(43)
    for _ in range(80):
        n = r.randint(1, 6)
        pts = [(F(r.randint(-30, 10), 10), F(r.randint(-20, 20), 10)) for _ in range(n)]
        m = margen_modulo([[(D(x.numerator) / D(x.denominator),
                             D(y.numerator) / D(y.denominator)) for x, y in pts]])
        N = 2000
        mejor, paso = None, F(0)
        segs = list(zip(pts, pts[1:])) or [(pts[0], pts[0])]
        for (ax, ay), (bx, by) in segs:
            largo = math.hypot(bx - ax, by - ay)
            paso = max(paso, F(largo) / N)
            for k in range(N + 1):
                t = F(k, N)
                x, y = ax + t * (bx - ax), ay + t * (by - ay)
                d2 = (x + 1) ** 2 + y ** 2
                mejor = d2 if mejor is None or d2 < mejor else mejor
        d_muestreo = math.sqrt(mejor)
        d = float(m.distancia)
        assert d <= d_muestreo + 1e-12
        assert d >= d_muestreo - float(paso) - 1e-12
        # el punto devuelto está a esa distancia de −1
        assert math.isclose(math.hypot(float(m.x) + 1, float(m.y)), d, abs_tol=1e-12)


def _curva(L, w_lo=-3, w_hi=3, n=2001):
    salida = []
    for k in range(n):
        w = 10 ** (w_lo + (w_hi - w_lo) * k / (n - 1))
        z = L(1j * w)
        salida.append((D(repr(z.real)), D(repr(z.imag))))
    return salida


@pytest.mark.parametrize("K", [1.0, 2.0, 4.0, 6.0])
def test_margen_tercer_orden_contra_scipy(K):
    scipy_opt = pytest.importorskip("scipy.optimize")

    def L(s):
        return K / (s + 1) ** 3

    def dist(lw):
        return abs(1 + L(1j * 10 ** lw))
    # mínimo continuo: rejilla gruesa + refinamiento acotado
    lws = [-3 + 6 * k / 600 for k in range(601)]
    lw0 = min(lws, key=dist)
    res = scipy_opt.minimize_scalar(dist, bounds=(lw0 - 0.02, lw0 + 0.02), method="bounded",
                                    options={"xatol": 1e-12})
    d_real = res.fun
    puntos = _curva(L, n=6001)
    espejo = [(x, -y) for x, y in reversed(puntos)]
    m = margen_modulo([puntos, espejo])
    assert float(m.distancia) == pytest.approx(d_real, abs=2e-5)
    assert float(m.ms) == pytest.approx(1 / d_real, rel=1e-4)


def test_margen_primer_orden_dista_uno():
    for K in (0.5, 2.0, 10.0):
        m = margen_modulo([_curva(lambda s: K / (1 + s), -3, 5, 3001)], "1")
        assert float(m.distancia) == pytest.approx(1.0, abs=2e-4)
        assert float(m.distancia) >= 1.0          # la poligonal no corta el disco
        assert m.cumple is True


def test_margen_especificacion_y_curva_por_menos_uno():
    pasa = [(D(-2), D(0)), (D(0), D(0))]
    m = margen_modulo([pasa], "0.1")
    assert m.distancia == 0 and m.ms is None and m.cumple is False
    assert any("no es finito" in a for a in m.avisos)
    m = margen_modulo([[(D(-1), D("0.5")), (D(0), D("0.5"))]], "0.5")
    assert m.distancia == D("0.5") and m.cumple is True and m.margen == 0
    assert (m.x, m.y) == (D(-1), D("0.5"))
    m = margen_modulo([[(D(-1), D("0.5"))]], "0.6")
    assert m.cumple is False and m.margen == D("-0.1")
    assert margen_modulo([[], []]) is None
    with pytest.raises(EntradaInvalida):
        margen_modulo([pasa], "-1")
    assert margen_modulo([pasa]).cumple is None


# ── Smith: ROE ──────────────────────────────────────────────────────────────


def _g(z, z0=50):
    g = (z - z0) / (z + z0)
    return (D(repr(g.real)), D(repr(g.imag)))


def test_roe_ejemplo_ci_rf_06_del_spec():
    r = comprueba_roe([_g(complex(15, -10))], "4")
    assert float(r.gamma_max) == pytest.approx(0.5535, abs=5e-5)
    assert float(r.roe) == pytest.approx(3.48, abs=5e-3)
    assert r.cumple is True and float(r.gamma_lim) == pytest.approx(0.6)
    r = comprueba_roe([_g(complex(15, -10))], "3")
    assert r.cumple is False and r.margen < 0


def test_roe_trayectoria_sin_perdidas_y_carta_y():
    from academic_core.domain.circuits.circuits.smith import gamma_admisible, trayectoria_smith
    from academic_core.domain.circuits.math.decimal_complex import DecimalComplex
    from academic_core.domain.circuits.rf.smith import z_to_gamma_full
    zl, z0 = DecimalComplex(D(15), D(-10)), DecimalComplex(D(50), D(0))
    gz = z_to_gamma_full(zl, z0)
    gy = gamma_admisible(zl, z0)
    tray = trayectoria_smith(gz, D(120))
    rz = comprueba_roe((gz,) + tuple(tray))
    ry = comprueba_roe((gy,))
    assert abs(rz.gamma_max - ry.gamma_max) < D("1e-25")
    assert float(rz.gamma_max) == pytest.approx(abs((15 - 10j - 50) / (15 - 10j + 50)), rel=1e-12)


def test_roe_limites():
    r = comprueba_roe([(D(0), D(1))], "10")          # reactancia pura: |Γ| = 1
    assert r.roe is None and r.cumple is False
    assert any("no es finita" in a for a in r.avisos)
    assert comprueba_roe([(D(0), D(0))], "1").cumple is True     # adaptada, ROE = 1
    assert comprueba_roe([]) is None
    with pytest.raises(EntradaInvalida):
        comprueba_roe([(D(0), D(0))], "0.9")
    with pytest.raises(EntradaInvalida):
        roe_de(D(-1))
    # ida y vuelta: ROE → |Γ| = (S−1)/(S+1) → ROE
    from decimal import localcontext
    for s in ("1", "1.5", "2", "3.48", "10", "1000"):
        with localcontext() as ctx:
            ctx.prec = 50
            g = (D(s) - 1) / (D(s) + 1)
        assert abs(roe_de(g) - D(s)) < D("1e-40") * D(s)
    # el máximo es el de la trayectoria, no el de la carga
    r = comprueba_roe([(D("0.1"), D(0)), (D(0), D("0.5")), (D("0.2"), D(0))])
    assert r.indice == 1 and r.gamma_max == D("0.5")
    # contra cmath en 100 cargas aleatorias con R > 0
    rnd = random.Random(44)
    for _ in range(100):
        z = complex(rnd.uniform(0.1, 500), rnd.uniform(-500, 500))
        g = abs((z - 50) / (z + 50))
        r = comprueba_roe([_g(z)])
        assert float(r.roe) == pytest.approx((1 + g) / (1 - g), rel=1e-9)
        assert cmath.isfinite(complex(float(r.gamma_max)))
