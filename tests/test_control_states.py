# SPDX-License-Identifier: MIT
"""Control en variables de estado: el motor (``control/state_study``) y lo que se escribe (``application/control_states``).

Las comprobaciones no repiten el camino del motor: los polos salen de numpy, la respuesta se compara con Runge-Kutta y con la
fórmula de segundo orden, y el LQR con la ecuación de Riccati y con cambiar K un poco."""

from __future__ import annotations

import math
import random
from fractions import Fraction as F

import pytest

from academic_core.application import control_states as S
from academic_core.domain.circuits.control import state_study as T
from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.control.state_design import ackermann_gain, place_poles

np = pytest.importorskip("numpy")


def _np(m):
    return np.array([[float(x) for x in row] for row in m])


def _same(found, wanted, tol=1e-6):
    left = list(wanted)
    for z in found:
        near = min(left, key=lambda w: abs(w - z))
        assert abs(near - z) <= tol * max(1, abs(z)), (found, wanted)
        left.remove(near)


def _random(rng, n):
    a = [[rng.randint(-5, 5) for _ in range(n)] for _ in range(n)]
    return T.system(a, [[rng.randint(-3, 3)] for _ in range(n)], [[rng.randint(-3, 3) for _ in range(n)]], rng.choice([0, 0, 1]))


def _wanted(rng, n):
    out = []
    while len(out) < n - 1 and rng.random() < 0.6:
        re, im = -rng.randint(1, 6), rng.randint(1, 5)
        out += [(re, im), (re, -im)]
    return out + [(-rng.randint(1, 9), 0) for _ in range(n - len(out))]


@pytest.mark.parametrize("seed", range(60))
def test_random_systems(seed):
    rng = random.Random(seed)
    n = rng.randint(1, 5)
    s = _random(rng, n)
    a, b, c = _np(s.a), _np(s.b), _np(s.c)
    _same([complex(*map(float, p)) for p in T.poles_of(s.poly)], np.linalg.eigvals(a), 1e-3)
    at = 1.3 + 0.7j                                         # G(s) en un punto cualquiera
    g = (c @ np.linalg.solve(at * np.eye(n) - a, b))[0, 0] + float(s.d)
    for r in (s.transfer, s.minimal):
        assert np.polyval([float(x) for x in r.num], at) / np.polyval([float(x) for x in r.den], at) == pytest.approx(g)
    assert len(s.fixed) - 1 == n - s.ctrb_rank and len(s.unseen) - 1 == n - s.obsv_rank
    poles = _wanted(rng, n)
    if s.ctrb_rank == n:
        f = T.place(s, poles)
        _same(np.linalg.eigvals(a - b @ _np([f.k])), [complex(*p) for p in poles], 2e-2)     # numpy pierde cifras con polos repetidos
        if f.reference is not None:
            still = float(f.d) - (_np(f.c) @ np.linalg.solve(_np(f.a), _np(f.b)))[0, 0]
            assert still == pytest.approx(1)
        best = T.optimal(s, [1] * n, 2)
        p, k = _np(best.p), _np([best.k])
        assert np.abs(a.T @ p + p @ a - p @ b @ b.T @ p / 2 + np.eye(n)).max() < 1e-6 * max(1, np.abs(p).max() ** 2)
        assert np.allclose(k, b.T @ p / 2) and max(np.linalg.eigvals(a - b @ k).real) < 0 and min(np.linalg.eigvalsh(p)) > 0
    else:
        with pytest.raises(ControlError):
            T.place(s, poles)
    if s.obsv_rank == n:
        o = T.observe(s, poles)
        _same(np.linalg.eigvals(a - _np([(x,) for x in o.gain]) @ c), [complex(*p) for p in poles], 2e-2)


def test_the_poles_that_stay():
    s = T.system([[-1, 0, 0], [0, -3, 0], [0, 0, 2]], [[1], [0], [1]], [[1, 1, 0]])
    assert s.fixed == (1, 3) and s.unseen == (1, -2)
    assert s.minimal.den == (1, 1)


def test_the_response_is_the_solution():
    """Contra la fórmula de segundo orden y contra Runge-Kutta con un paso mucho más fino."""
    s = T.system([[0, 1], [-4, F(-4, 5)]], [[0], [4]], [[1, 0]])
    m = T.respond(s)
    wn, z = 2, 0.2
    wd = wn * math.sqrt(1 - z * z)
    for t, y in zip(map(float, m.times), map(float, m.output), strict=True):
        assert y == pytest.approx(1 - math.exp(-z * wn * t) * (math.cos(wd * t) + z / math.sqrt(1 - z * z) * math.sin(wd * t)), abs=1e-12)
    s = T.system([[-2, 1, 0], [0, -2, 1], [0, 0, -2]], [[0], [0], [1]], [[1, 0, 1]], 1)                  # un polo triple
    m, a, b = T.respond(s), _np(s.a), _np(s.b)[:, 0]
    x, h = np.zeros(3), float(m.times[1]) / 50
    for i in range(1, len(m.times)):
        for _ in range(50):
            k1 = a @ x + b
            k2 = a @ (x + h / 2 * k1) + b
            k3 = a @ (x + h / 2 * k2) + b
            x = x + h / 6 * (k1 + 2 * k2 + 2 * k3 + a @ (x + h * k3) + b)
        assert float(m.output[i]) == pytest.approx(x[0] + x[2] + 1, abs=1e-8)


def test_the_integral_holds_with_another_plant():
    """Lo que promete la acción integral: si la planta no es la del diseño, la salida sigue acabando en 1. Con N, no."""
    s = T.system([[0, 1], [-2, -3]], [[0], [1]], [[1, 0]])
    other = np.array([[0, 1], [-3, -2.5]])
    f = T.place_with_integral(s, [(-2, 1), (-2, -1), (-4, 0)])
    a = np.zeros((3, 3))
    a[:2, :2] = other - _np(s.b) @ _np([f.k])
    a[:2, 2] = _np(s.b)[:, 0] * float(f.integral)
    a[2, 0] = -1
    x = np.linalg.solve(a, [0, 0, -1])
    assert max(np.linalg.eigvals(a).real) < 0 and x[0] == pytest.approx(1)
    g = T.place(s, [(-2, 1), (-2, -1)])
    assert -np.linalg.solve(other - _np(s.b) @ _np([g.k]), _np(s.b)[:, 0])[0] * float(g.reference) != pytest.approx(1, abs=0.05)


def test_the_optimal_gain_is_the_cheapest():
    s = T.system([[0, 1], [2, -1]], [[0], [1]], [[1, 0]])
    k = np.array([float(x) for x in T.optimal(s, [3, 1], F(1, 2)).k])

    def cost(k):
        a = _np(s.a) - _np(s.b) @ k[None, :]
        x, h, total = np.array([1.0, -0.5]), 0.002, 0.0
        for _ in range(8000):
            total += (3 * x[0] ** 2 + x[1] ** 2 + 0.5 * (k @ x) ** 2) * h
            x = x + h * a @ (x + h / 2 * a @ x)
        return total
    best = cost(k)
    assert all(cost(k + d) > best for d in np.array([[0.3, 0], [-0.3, 0], [0, 0.3], [0, -0.3]]))


def test_observer_and_feedback_together():
    """El conjunto entero tiene los polos de los dos, y su controlador es C(s)."""
    s = T.system([[0, 1], [1, 0]], [[0], [1]], [[1, 0]])
    f = T.place(s, [(-2, 1), (-2, -1)])
    o = T.observe(s, [(-6, 0), (-7, 0)], f)
    a, b, c, k, ell = _np(s.a), _np(s.b), _np(s.c), _np([f.k]), _np([(x,) for x in o.gain])
    whole = np.block([[a, -b @ k], [ell @ c, a - b @ k - ell @ c]])
    _same(np.linalg.eigvals(whole), [-2 + 1j, -2 - 1j, -6, -7])
    loop = np.polyadd(np.polymul([float(x) for x in o.controller.num], [float(x) for x in s.transfer.num]), np.polymul([float(x) for x in o.controller.den], [float(x) for x in s.transfer.den]))
    _same(np.roots(loop), [-2 + 1j, -2 - 1j, -6, -7], 1e-5)


def test_from_a_transfer_function():
    s = T.from_transfer(T.Ratio((F(2), F(1), F(5)), (F(2), F(3), F(4))))
    assert s.minimal == T.Ratio((1, F(1, 2), F(5, 2)), (1, F(3, 2), 2)) and s.d == 1
    for bad in (T.Ratio((F(1), F(0), F(0)), (F(1), F(1))), T.Ratio((F(1),), (F(2),))):
        with pytest.raises(ControlError):
            T.from_transfer(bad)


def test_complex_poles_in_the_older_functions():
    a, b, wanted = [[0, 1], [-2, -3]], [[0], [1]], [(-2, 2), (-2, -2)]
    assert place_poles(a, b, wanted) == ackermann_gain(a, b, wanted) == (6, 1)
    for alone in ([(-2, 2), (-3, 0)], [(-2, 2), (-2, 2)]):
        with pytest.raises(ControlError, match="conjugate"):
            place_poles(a, b, alone)


# ---------------------------------------------------------------- lo que se escribe

@pytest.mark.parametrize(("text", "wanted"), [
    ("0 1; -2 -3", [[0, 1], [-2, -3]]), ("0,1;-2,-3", [[0, 1], [-2, -3]]), ("[[0, 1], [−2, −3]]", [[0, 1], [-2, -3]]), ("0,5 1; 1 2,5", [[F(1, 2), 1], [1, F(5, 2)]]), ("0, 0,5; 1, 2", [[0, F(1, 2)], [1, 2]]),
    ("0 1\n1/3 2e2", [[0, 1], [F(1, 3), 200]]), ("7", [[7]])])
def test_matrices(text, wanted):
    assert [list(r) for r in S.matrix(text, "A")] == wanted


@pytest.mark.parametrize(("text", "wanted"), [
    ("-3, -4", [(-3, 0), (-4, 0)]), ("−3 −4", [(-3, 0), (-4, 0)]), ("-3 y -4", [(-3, 0), (-4, 0)]), ("-2±2j", [(-2, 2), (-2, -2)]), ("-2 ± 2i", [(-2, 2), (-2, -2)]), ("-2+2j, -2-2j", [(-2, 2), (-2, -2)]),
    ("-1,5; -1±j", [(F(-3, 2), 0), (-1, 1), (-1, -1)]), ("±3j", [(0, 3), (0, -3)]), ("-2+j·2; -2-j·2", [(-2, 2), (-2, -2)])])
def test_poles(text, wanted):
    assert S.poles(text) == wanted


@pytest.mark.parametrize(("mode", "texts", "said"), [
    ("abcd", {"a": "1 2; 3"}, "las filas no tienen"), ("abcd", {"a": "1 2 3; 4 5 6"}, "cuadrada"), ("abcd", {"a": ""}, "Falta A"), ("abcd", {"a": "x y; 1 2"}, "«x» no es un número"), ("abcd", {"b": "1; 2; 3"}, "columna de 2"),
    ("abcd", {"b": "1 0; 0 1"}, "una entrada y una salida"), ("abcd", {"way": "place", "poles": "-3"}, "Hacen falta 2 polos"), ("abcd", {"way": "integral", "poles": "-3; -4"}, "3 polos (2 estados y la integral)"),
    ("abcd", {"way": "place", "poles": "-2+j; -3"}, "con su conjugado"), ("abcd", {"way": "place", "poles": "rápido"}, "no se entiende"), ("abcd", {"way": "lqr", "r": "0"}, "R tiene que ser mayor"), ("abcd", {"way": "lqr", "q": "-1 1"}, "ninguno negativo"),
    ("abcd", {"way": "lqr", "q": "1 1; 1 1"}, "diagonal"), ("abcd", {"see": "-3"}, "El observador necesita 2"), ("tf", {"g": "s^2/(s+1)"}, "más ceros que polos"), ("tf", {"g": "7"}, "ningún estado"), ("tf", {"g": "hola"}, "no se entiende"),
    ("abcd", {"a": "1/0 1; 1 1"}, "divide por cero"), ("abcd", {"a": "9 " * 300}, "demasiado larga"), ("abcd", {"a": "; ".join(["1 0 0 0 0 0 0"] * 7), "b": "1;1;1;1;1;1;1", "c": "1 1 1 1 1 1 1"}, "más de 6 estados")])
def test_what_is_wrong_says_why(mode, texts, said):
    assert said in S.study(mode, texts).error


@pytest.mark.parametrize("example", S.EXAMPLES, ids=lambda e: e[0])
def test_the_examples(example):
    _id, _title, mode, texts = example
    out = S.study(mode, texts)
    assert not out.error and out.plots["out"] and all(c["ok"] for c in out.checks)
    assert all("nan" not in line and "e-" not in line for p in out.facts + out.design + out.observer for line in p["lines"])


def _kpi(out, name):
    return next(k["value"] for k in out.kpi if k["name"] == name)


def test_what_is_told():
    out = S.study("abcd", {"way": "place"})
    assert (_kpi(out, "Realimentado"), _kpi(out, "Valor final"), _kpi(out, "Sobreimpulso"), _kpi(out, "Mayor entrada")) == ("estable", "1", "4,321 %", "8")       # e^(−π) = 4,32 %
    fixed = S.study("abcd", {"a": "-1 0; 0 3", "b": "1; 0", "c": "1 0", "way": "place", "poles": "-4; -5", "see": "-4; -5"})
    said = " ".join(fixed.notes)
    assert "no es estabilizable" in said and "no es detectable" in said and "no es controlable" in said and "no es observable" in said and not fixed.design
    zero = S.study("tf", {"g": "s/((s+1)(s+2))", "way": "place", "poles": "-3; -4"})
    assert "cero en el origen" in " ".join(zero.notes) and _kpi(zero, "Valor final") == "0"
    assert "integral no puede" in S.study("tf", {"g": "s/((s+1)(s+2))", "way": "integral", "poles": "-3; -4; -5"}).error
    slow = S.study("abcd", {"way": "place", "poles": "-8; -9", "see": "-2; -3"})
    assert "más lento" in " ".join(slow.notes)
    assert _kpi(S.study("abcd", {"a": "0 1; -4 0"}), "Sin realimentar") == "en el límite"


@pytest.mark.parametrize("scale", ["1e6", "1e-6"])
def test_fast_and_slow_plants(scale):
    """Los polos de megahercios y los de días se estudian igual."""
    k = F(scale)
    s = T.system([[0, k], [-2 * k, -3 * k]], [[0], [k]], [[1, 0]])
    f = T.place(s, [(-2 * k, 2 * k), (-2 * k, -2 * k)])
    assert f.k == (6, 1) and [float(re / T._decimal_fraction(k)) for re, _im in T.poles_of(s.poly)] == pytest.approx([-1, -2])
    assert float(T.respond(s, f).output[-1]) == pytest.approx(1, abs=2e-3)


# -- otras formas de escribirlo ----------------------------------------------------------------------
@pytest.mark.parametrize("seed", range(40))
def test_kalman_and_modal_against_numpy(seed):
    """Sistemas enteros al azar, con trozos sueltos para que falten modos: dimensiones por rango y polos por numpy."""
    from academic_core.domain.circuits.control.canonical import canonical_forms, rebuild
    from academic_core.domain.circuits.control.kalman import hidden_modes, kalman_decomposition
    from academic_core.domain.circuits.control.statespace import make_statespace
    rng = random.Random(seed)
    n = rng.randint(2, 5)
    a = [[rng.randint(-3, 3) if rng.random() < 0.5 else 0 for _ in range(n)] for _ in range(n)]
    b, c = [[rng.choice([0, 0, 1, 2])] for _ in range(n)], [[rng.choice([0, 0, 1, -1]) for _ in range(n)]]
    ss = make_statespace(a, b, c, [[0]])
    k = kalman_decomposition(ss)
    A, B, C = _np(a), _np(b), _np(c)
    ctrb = np.hstack([np.linalg.matrix_power(A, i) @ B for i in range(n)])
    obsv = np.vstack([C @ np.linalg.matrix_power(A, i) for i in range(n)])
    r, o = np.linalg.matrix_rank(ctrb), np.linalg.matrix_rank(obsv)
    both = np.linalg.matrix_rank(obsv @ ctrb) if r and o else 0                       # rango de la matriz de Hankel: el orden mínimo
    assert k.dimensions() == {"co": both, "cu": r - both, "uo": o - both, "uu": n - r - o + both}
    t, d = _np(k.transform), k.dimensions()
    assert np.allclose(t @ _np(k.a), A @ t) and np.allclose(t @ _np(k.b), B) and np.allclose(C @ t, _np(k.c))
    held, seen = range(r), [i for i in range(n) if i < d["co"] or r <= i < r + d["uo"]]
    lost, dark = range(r, n), [i for i in range(n) if i not in seen]
    m = _np(k.a)
    assert all(m[i, j] == 0 for i in lost for j in held) and all(m[i, j] == 0 for i in seen for j in dark)
    assert all(_np(k.b)[i, 0] == 0 for i in lost) and all(_np(k.c)[0, j] == 0 for j in dark)
    hidden = hidden_modes(ss)
    assert hidden.dimension == n - o and np.allclose([float(x) for x in hidden.polynomial], np.poly(m[np.ix_(dark, dark)]) if dark else [1])
    for f in canonical_forms(ss).values():
        if f is not None and f.transform:
            assert np.allclose(_np(rebuild(f)[0]), A) and np.allclose(_np(rebuild(f)[1]), B) and np.allclose(_np(rebuild(f)[2]), C)


def _titles(study):
    return [p["title"] for p in study.forms]


def test_the_forms_that_are_shown():
    assert _titles(S.study("tf", {"g": "1/(s+1)^3"}))[2] == "Forma de Jordan"
    fixed = S.study("abcd", {"a": "-1 0; 0 -3", "b": "1; 0", "c": "1 1"})
    assert fixed.forms[0]["title"].startswith("Las cuatro partes") and "z₁ se controla y se ve; z₂ se ve y no se controla" in fixed.forms[0]["text"] and "Forma canónica controlable" not in _titles(fixed)
    swing = S.study("abcd", {"a": "0 1; -4 -0.4"})
    assert "Forma diagonal" in _titles(swing) and "complejos" in swing.forms[2]["text"] and all(c["ok"] for c in swing.checks)
    assert "no es estable" in S.study("abcd", {"a": "1 1; 0 -2", "b": "1; 0", "c": "1 1"}).forms[-1]["text"]
    assert _titles(S.study("abcd", {"a": "-2", "b": "1", "c": "1"})) == ["La prueba de Lyapunov"]


def test_the_sampled_system():
    """Doble integrador, de libro: Φ = [1 T; 0 1], Γ = [T²/2; T]."""
    found = S.study("abcd", {"a": "0 1; 0 0", "ts": "0.2"}).forms[-1]
    assert r"1 & 0{,}2 \\ 0 & 1" in found["lines"][0] and r"0{,}02 \\ 0{,}2" in found["lines"][1]
    turn = S.study("abcd", {"a": "0 1; -9.869604401089358 0", "ts": "1"})
    assert any("medias vueltas" in n for n in turn.notes)
    assert not any("medias vueltas" in n for n in S.study("abcd", {"a": "0 1; -9.8696 0", "ts": "0.3"}).notes)
