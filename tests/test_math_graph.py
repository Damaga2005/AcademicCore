# SPDX-License-Identifier: MIT
"""UI-8: de unos puntos, una foto o un dibujo a la función que los describe."""

from __future__ import annotations

import math
import random

import pytest

from academic_core.application import math_graph as G
from academic_core.application import math_solver as M
from academic_core.application import plot_reading as R
from academic_core.application import point_table as T
from academic_core.domain.circuits.mathlab import ajuste_familias as A
from academic_core.errors import ValidationError

WIDE = [i / 4 for i in range(-8, 21)]
RIGHT = [i / 5 for i in range(1, 31)]
LAWS = [
    ("Lineal", "2*x-3", lambda x: 2 * x - 3, WIDE), ("Cuadrática", "x^2-2*x-3", lambda x: x * x - 2 * x - 3, WIDE), ("Cúbica", "x^3-4*x", lambda x: x**3 - 4 * x, WIDE), ("Constante", "3", lambda x: 3.0, WIDE),
    ("Exponencial", "5*exp(-0.8*x)", lambda x: 5 * math.exp(-0.8 * x), RIGHT), ("Exponencial", "-2*exp(0.5*x)", lambda x: -2 * math.exp(0.5 * x), RIGHT), ("Exponencial", "3*2^x", lambda x: 3 * 2**x, WIDE), ("Exponencial con nivel", "-5*exp(-2*x)+5", lambda x: 5 * (1 - math.exp(-2 * x)), RIGHT),
    ("Potencia", "2*x^(1.5)", lambda x: 2 * x**1.5, RIGHT), ("Potencia", "3*sqrt(x)", lambda x: 3 * math.sqrt(x), RIGHT), ("Logarítmica", "3*ln(x)+1", lambda x: 3 * math.log(x) + 1, RIGHT),
    ("Inversa", "6/x+1", lambda x: 6 / x + 1, RIGHT), ("Hipérbola", "6/(x+2)-1", lambda x: 6 / (x + 2) - 1, RIGHT), ("Senoidal", "2*sin(pi*x+pi/3)+1", lambda x: 2 * math.sin(math.pi * x + math.pi / 3) + 1, WIDE), ("Senoidal", "3*sin(2*x)", lambda x: 3 * math.sin(2 * x), WIDE),
    ("Senoidal amortiguada", "3*exp(-0.5*x)*sin(4*x)", lambda x: 3 * math.exp(-0.5 * x) * math.sin(4 * x), [i / 20 for i in range(121)]), ("Campana de Gauss", "4*exp(-(x-1.5)^2/0.72)", lambda x: 4 * math.exp(-((x - 1.5) ** 2) / 0.72), WIDE), ("Logística", "10/(1+exp(-1.7*(x-2)))", lambda x: 10 / (1 + math.exp(-1.7 * (x - 2))), WIDE),
]


@pytest.mark.parametrize("family, expr, law, xs", LAWS)
def test_the_family_and_its_numbers_come_back(family, expr, law, xs):
    first = A.ajusta([(x, round(law(x), 3)) for x in xs], 0.0003)[0]
    assert (first.familia, first.expr) == (family, expr)
    assert first.r2 > 0.99999


@pytest.mark.parametrize("family, _expr, law, xs", [q for q in LAWS if q[0] not in ("Constante",)])
def test_what_is_written_is_what_is_drawn(family, _expr, law, xs):
    """La expresión, leída por el motor, da los mismos valores que la función del ajuste."""
    from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales as V
    from academic_core.domain.circuits.mathlab import mvexpr_parser

    for a in A.ajusta([(x, round(law(x), 2)) for x in xs], 0.003):
        e = mvexpr_parser.parse(a.expr)
        for x in xs[1::5]:
            y = a.f(x)
            assert float(V.valor_real(e, {"x": x})) == pytest.approx(y, rel=1e-8, abs=1e-8), a.expr


def test_noise_does_not_buy_parameters():
    """El BIC se equivoca a veces con ruido: se pide que acierte casi siempre."""
    firsts = []
    for seed in range(20):
        rng = random.Random(seed)
        firsts.append(A.ajusta([(x, 2 * x - 3 + rng.gauss(0, 0.4)) for x in WIDE])[0])
    lines = [a for a in firsts if a.familia == "Lineal"]
    assert len(lines) >= 18 and all(a.p[0] == pytest.approx(2, abs=0.15) for a in lines)


def test_the_numbers_are_least_squares_and_the_score_is_theirs():
    P = [(0, 1.1), (1, 2.9), (2, 5.2), (3, 6.8), (4, 9.1)]
    a = next(q for q in A.ajusta(P) if q.familia == "Lineal")
    r = M.solve("regresion", {"x": [p[0] for p in P], "y": [p[1] for p in P]})
    texts = {row["label"]: row["text"] for row in r.rows}
    num, den = map(int, texts["b"].split("/"))
    assert a.p[0] == pytest.approx(num / den, rel=0.01)
    mean = sum(p[1] for p in P) / 5
    assert a.r2 == pytest.approx(1 - sum((a.f(x) - y) ** 2 for x, y in P) / sum((y - mean) ** 2 for _x, y in P))
    assert a.peor == pytest.approx(max(abs(a.f(x) - y) for x, y in P))


@pytest.mark.parametrize("P", [[], [(0, 1)], [(0, 1), (1, 2)], [(1, 1), (1, 2), (1, 3)], [(0, float("nan")), (1, 1), (2, 2)]])
def test_too_little_to_say_anything(P):
    assert A.ajusta(P) == [] and G.describe(G.Reading(tuple(P))).fit is None


def test_awkward_scales():
    f = A.ajusta([(i * 1e-3, round(325 * math.sin(100 * math.pi * i * 1e-3), 1)) for i in range(41)], 0.03)[0]
    assert f.expr == "325*sin(100*pi*x)"
    d = A.ajusta([(0.4 + 0.02 * i, 1e-12 * math.exp((0.4 + 0.02 * i) / 0.025)) for i in range(16)])[0]
    assert d.familia == "Exponencial" and d.p[1] == pytest.approx(40, rel=1e-6)
    assert A.ajusta([(2000 + i, 100 + 3.5 * i) for i in range(21)], 0.03)[0].expr == "3.5*x-6900"
    assert len(A.ajusta([(i / 1000, i % 7) for i in range(5000)])) > 0      # muchos puntos: una muestra


def test_as_many_numbers_as_points_proves_nothing():
    f = G.describe(G.Reading(((0, 1), (1, 2), (2, 5))))
    assert f.fits[-1].familia == "Cuadrática" and f.fits[0].k < 3
    assert "no se puede saber" in G.describe(G.Reading(((0, 1), (1, 2), (2, 5))), "Cuadrática").note


def test_features():
    a = A.ajusta([(x, x * x - 2 * x - 3) for x in WIDE])[0]
    k = A.rasgos(a, -2, 5)
    assert k.ceros == pytest.approx((-1, 3)) and k.corte == -3 and k.crece is None
    assert [(round(x, 6), round(y, 6), top) for x, y, top in k.extremos] == [(1, -4, False)]
    h = A.ajusta([(x, 6 / (x - 1) + 2) for x in (-3, -2, -1, 0, 0.5, 1.5, 2, 3, 4, 5)])[0]
    k = A.rasgos(h, -3, 5)
    assert k.asintotas == (("vertical", 1.0), ("horizontal", 2.0)) and k.ceros == pytest.approx((-2,))     # la asíntota no es un cero
    assert len(G.curve(h, -3, 5)) == 2
    cube = A.ajusta([(x, x**3) for x in WIDE])[0]
    assert A.rasgos(cube, -2, 5).extremos == () and A.rasgos(cube, -2, 5).crece is True


def test_units_follow():
    t = T.parse("t (ms), V (V)\n0, 5.00\n0.5, 3.03\n1, 1.84\n1.5, 1.12\n2, 0.68\n3, 0.25")
    f = G.describe(G.Reading(tuple(t.points(0, 1)), G.table_floor(t.steps[1]), "t", "V", "ms", "V"))
    assert f.fit.expr == "5*exp(-x)" and ("Constante de tiempo", "1 ms") in f.features
    assert G.at(f, 1) == "V ≈ 1,839 V" and "fuera de los datos" in G.at(f, 10)
    assert G.when(f, 2.5) == "t ≈ 0,6931 ms" and "fuera de los datos" in G.when(f, 0.01) and "No toma" in G.when(f, -1)
    w = G.describe(G.Reading(tuple((i, math.sin(2 * math.pi * i / 20)) for i in range(41)), x_unit="ms"))
    assert ("Frecuencia", "0,05 kHz") in w.features and ("Periodo", "20 ms") in w.features


@pytest.mark.parametrize("family, _expr, law, xs", [LAWS[i] for i in (1, 4, 8, 10, 12, 13, 15, 16)])
def test_the_engine_takes_every_job(family, _expr, law, xs):
    f = G.describe(G.Reading(tuple((x, round(law(x), 3)) for x in xs), 0.0003))
    for name, op, entry in f.work:
        if op in ("derivar", "primitiva", "integrar") and not (family == "Campana de Gauss" and op == "primitiva"):    # el motor no la da y lo dice
            assert M.solve(op, entry).seal["id"] != "bad", (name, entry)


def test_a_poor_fit_is_said():
    rng = random.Random(1)
    assert "Ninguna" in G.describe(G.Reading(tuple((i, rng.random()) for i in range(40)))).warn


@pytest.mark.parametrize("v, text", [(0, "0"), (-1.5, "−1,5"), (1234567, "1234567"), (1e-12, "1·10⁻¹²"), (2.5e9, "2,5·10⁹"), (0.6931, "0,6931"), (float("inf"), "no existe")])
def test_numbers_to_read(v, text):
    assert G.fmt(v) == text


# --- la tabla

@pytest.mark.parametrize("text, names, rows", [
    ("t (ms), V (V)\n0, 5.00\n0.5, 3.03", ["t (ms)", "V (V)"], [(0, 5), (0.5, 3.03)]), ("Tiempo [s];Canal 1 (V);B\n0,5;3,2;1\n1;;2", ["Tiempo (s)", "Canal 1 (V)", "B"], [(0.5, 3.2, 1), (1, None, 2)]),
    ("1 2\n3 4", ["x", "y"], [(1, 2), (3, 4)]), ("0.1,2\n0.2,3", ["x", "y"], [(0.1, 2), (0.2, 3)]), ("t V\n1\t2,50", ["t", "V"], [(1, 2.5)]), ("0,5, 3,2", ["x", "y"], [(0.5, 3.2)]), ("# nota\n1e3 −3\n1E4 -20", ["x", "y"], [(1000, -3), (10000, -20)]), ("", [], []), ("hola", [], []),
])
def test_tables(text, names, rows):
    t = T.parse(text)
    assert [c.title for c in t.columns] == names and t.rows == rows


def test_what_is_not_understood_is_counted():
    t = T.parse("x,y\n1,2\nnada\n3,4\n5")
    assert t.skipped == [3, 5] and len(t.rows) == 2
    with pytest.raises(ValidationError):
        T.parse("1,2\n" * (T.MAX_ROWS + 1))


# --- la foto

def _turned(deg, x, y, w=800, h=600):
    """Una hoja girada: x de −2 a 4 e y de −4 a 4, en fracciones de la imagen."""
    a, X, Y = math.radians(deg), 400 + (x - 1) * 90, 300 - y * 60
    dx, dy = X - w / 2, Y - h / 2
    return (w / 2 + dx * math.cos(a) - dy * math.sin(a)) / w, (h / 2 + dx * math.sin(a) + dy * math.cos(a)) / h


@pytest.mark.parametrize("deg", [0, 7, -12])
def test_calibration_undoes_the_turn(deg):
    at = lambda x, y: _turned(deg, x, y)  # noqa: E731
    axes = R.Axes((at(-2, 0), at(4, 0)), (at(0, -4), at(0, 4)), (-2, 4), (-4, 4))
    for p in ((1.3, 2.7), (-2, -4), (0, 0)):
        assert axes.read(*at(*p)) == pytest.approx(p, abs=1e-9)
        assert axes.place(*p) == pytest.approx(at(*p), abs=1e-9)


def test_logarithmic_axes():
    axes = R.Axes(((0.1, 0.9), (0.7, 0.9)), ((0.1, 0.9), (0.1, 0.1)), (10, 1e4), (0.001, 1000), True, True)
    assert axes.read(0.3, 0.5) == pytest.approx((100, 1)) and axes.place(100, 1) == pytest.approx((0.3, 0.5)) and axes.place(-1, 1) is None


@pytest.mark.parametrize("x, y, xv, yv, log", [(((0, 0), (1, 0)), ((0, 0), (0, 1)), (2, 2), (0, 1), False), (((0, 0), (1, 0)), ((0, 0), (1, 0.0001)), (0, 1), (0, 1), False), (((0, 0), (1, 0)), ((0, 0), (0, 1)), (0, 10), (1, 2), True), (((0, 0), (0, 0)), ((0, 0), (0, 1)), (0, 1), (0, 1), False)])
def test_calibrations_that_cannot_be(x, y, xv, yv, log):
    with pytest.raises(ValidationError):
        R.Axes(x, y, xv, yv, log)


def _sheet(law, w=400, h=300, ink=(30, 60, 140), grid=(215, 222, 230), axis=(50, 50, 50), gaps=()):
    px = [[(250, 250, 246)] * w for _ in range(h)]
    for i in range(w):
        for j in range(h):
            if i % 40 == 0 or j % 30 == 0:
                px[j][i] = grid
            if i == 200 or j == 150:
                px[j][i] = axis
    before = None
    for i in range(20, 380):
        j = law(i)
        if any(a <= i < b for a, b in gaps):
            before = j
            continue
        lo, hi = (min(before, j), max(before, j)) if before is not None else (j, j)
        for q in range(max(0, round(lo) - 1), min(h, round(hi) + 2)):
            px[q][i] = ink
        before = j
    return bytes(c for row in px for p in row for c in p), w, h


LINES = [lambda i: 150 - 100 * math.sin(i / 40), lambda i: 40 + 0.004 * (i - 200) ** 2, lambda i: 250 - 0.5 * i]


@pytest.mark.parametrize("law", LINES)
@pytest.mark.parametrize("kw", [{}, {"ink": (50, 50, 50)}, {"gaps": ((90, 94), (250, 254))}])
def test_following_a_curve(law, kw):
    rgb, w, h = _sheet(law, **kw)
    spots = R.follow(rgb, w, h, (120 / w, law(120) / h))
    assert spots[0][0] < 25 / w and spots[-1][0] > 375 / w
    assert max(abs(v * h - 0.5 - law(u * w - 0.5)) for u, v in spots) < 3


def test_where_there_is_no_line_it_says_so():
    rgb, w, h = _sheet(LINES[0])
    with pytest.raises(ValidationError):
        R.follow(rgb, w, h, (0.02, 0.98))
    with pytest.raises(ValidationError):
        R.follow(b"", 10, 10, (0.5, 0.5))


# --- el dibujo

def test_a_new_stroke_replaces_the_old_one():
    old = [(float(i), 0.0) for i in range(6)]
    new = [(1.5, 1.0), (2.5, 2.0), (2.2, 9.0), (3.5, 3.0)]   # la mano vuelve atrás un momento
    assert G.stroke(old, new) == [(0, 0), (1, 0), (1.5, 1), (2.5, 2), (3.5, 3), (4, 0), (5, 0)]
    assert G.stroke(old, new[::-1])[2:5] == [(1.5, 1), (2.2, 9), (3.5, 3)] and G.stroke(old, []) == old


def test_ticks_and_table():
    assert [t for _v, t in G.ticks(-5, 5)] == ["−4", "−2", "0", "2", "4"] and [t for _v, t in G.ticks(0, 0.03, 6)][1] == "0,005"
    text = G.as_table([(0.123456, -1.98765), (2.0, 1e-9)], 0.01, 0.001)
    assert text == "x, y\n0.123, -1.9876\n2, 0" and len(T.parse(text).rows) == 2
    for bad in ([1, 1, 0, 1], [0, 1, 2, 1], [0, float("inf"), 0, 1]):
        with pytest.raises(ValidationError):
            G.axes(bad)
