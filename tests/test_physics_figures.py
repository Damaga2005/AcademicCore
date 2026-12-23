# SPDX-License-Identifier: MIT
"""Los dibujos y las gráficas de Física. Se comprueban con cuentas distintas de las que los hacen: áreas, cruces de rayos, sumas de fuerzas."""

from __future__ import annotations

import itertools
import math

import pytest

from academic_core.application import physics_charts as C
from academic_core.application import physics_sketches as K
from academic_core.application.physics_catalog import TITLES
from academic_core.application.physics_desk import casos, datos, solve

R = 8.31446261815324


def _go(op, case="", **what):
    return solve(op, {**datos(op, case), **what}, case)


def _cases(ops):
    return [(op, c) for op in ops for c in ([v for v, _t in casos(op)] or [""])]


def _arrow(sketch, text):
    return next(i for i in sketch.items if i.kind == "arrow" and i.text.startswith(text))


def _vector(item):
    (x0, y0), (x1, y1) = item.points
    return x1 - x0, y1 - y0


def _area(serie):
    xs, ys = serie.xs, serie.ys
    return abs(sum((ys[i] + ys[i + 1]) / 2 * (xs[i + 1] - xs[i]) for i in range(len(xs) - 1)))


def test_every_drawing_belongs_to_an_operation_and_can_be_made():
    assert set(K.OPS) <= set(TITLES) and set(C.OPS) <= set(TITLES)
    assert {op for op, c in _cases(K.OPS) if _go(op, c).sketch} == set(K.OPS)
    assert {op for op, c in _cases(C.OPS) if _go(op, c).graph} == set(C.OPS)
    for op, c in _cases(K.OPS):
        s = _go(op, c).sketch
        if s:
            assert s.about.endswith(".") and all(i.role in K.ROLES for i in s.items)


@pytest.mark.parametrize("op, case", _cases(C.OPS))
def test_the_marked_points_are_on_the_curve(op, case):
    g = _go(op, case).graph
    if g is None:
        return
    s = g.series[0]
    w, h = max(s.xs) - min(s.xs), (max(s.ys) - min(s.ys)) or 1.0
    for x, y, text in g.marks:
        near = min(_away((x / w, y / h), (a / w, b / h), (c / w, d / h)) for (a, b), (c, d) in itertools.pairwise(zip(s.xs, s.ys, strict=True)))
        assert near < 2e-3, text


def _away(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = dx * dx + dy * dy
    t = min(1.0, max(0.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n)) if n else 0.0
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def test_the_area_of_a_cycle_is_its_work():
    s = _go("ciclo_carnot")
    w = {r.key: r.value for r in s.rows}
    assert _area(s.graph.series[0]) == pytest.approx(w["trabajo_util_J"])
    s = _go("ciclo_otto")
    assert _area(s.graph.series[0]) * 1e-3 == pytest.approx({r.key: r.value for r in s.rows}["trabajo_util_neto_J"], rel=2e-3)
    s = _go("ciclos_termicos_avanzados", "diesel")
    assert _area(s.graph.series[0]) * 287 * 300 == pytest.approx({r.key: r.value for r in s.rows}["trabajo_neto_J_kg"], rel=2e-3)
    s = _go("ciclos_termicos_avanzados", "brayton")
    assert _area(s.graph.series[0]) * 1005 * (1 - 1 / 1.4) * 300 == pytest.approx({r.key: r.value for r in s.rows}["trabajo_neto_J_kg"], rel=2e-3)
    s = _go("histeresis_magnetica_puntos")
    assert _area(s.graph.series[0]) == pytest.approx(400)
    s = _go("calculadora_termodinamica_processos_cicles_general", "proceso_politropico")
    assert _area(s.graph.series[0]) * 1000 == pytest.approx(1849.155, rel=1e-4)


@pytest.mark.parametrize("b", [0.8, 2.0, 5.0])
def test_the_damped_oscillator_obeys_its_equation(b):
    """m·x″ + b·x′ + k·x = 0 por diferencias finitas, en los tres regímenes, y suelta en reposo desde 1."""
    s = _go("oscilador_amortiguado", b=b).graph.series[0]
    h = s.xs[1]
    x = s.ys
    assert x[0] == pytest.approx(1) and abs(x[1] - 1) < 30 * h * h
    for i in range(1, len(x) - 1, 25):
        assert abs(0.2 * (x[i + 1] - 2 * x[i] + x[i - 1]) / h**2 + b * (x[i + 1] - x[i - 1]) / (2 * h) + 5 * x[i]) < 0.06


def test_forces_add_up():
    s = _go("calculadora_dinamica_newton_general")
    f = [_vector(_arrow(s.sketch, n)) for n in ("mg", "N", "Fr")]
    scale = 5 * 9.80665 / math.hypot(*f[0])
    x, y = (scale * sum(v[k] for v in f) for k in (0, 1))
    a = _vector(_arrow(s.sketch, "a ="))
    assert math.hypot(x, y) == pytest.approx(5 * 2.78012, rel=1e-4)
    assert (x * a[0] + y * a[1]) / math.hypot(x, y) / math.hypot(*a) == pytest.approx(1)     # la suma va hacia donde acelera
    s = _go("calculadora_dinamica_newton_general", fuerza_externa_paralela_N=60.0)
    assert _vector(_arrow(s.sketch, "Fr"))[0] < 0 < _vector(_arrow(s.sketch, "a ="))[0]
    s = _go("calculadora_dinamica_newton_general", angulo_plano_deg=10.0)
    assert not any(i.text.startswith("a =") for i in s.sketch.items) and "en reposo" in s.sketch.about
    for op in ("equilibrio_general_2d", "escalera_apoyada_estatica"):
        s = _go(op, **({"M_persona": 70.0, "L_persona": 2.0} if op.startswith("esc") else {}))
        f = [_vector(i) for i in s.sketch.items if i.kind == "arrow" and " = " in i.text]
        assert all(abs(sum(v[k] for v in f)) < 1e-9 for k in (0, 1))


def test_the_beam_diagrams():
    b = _go("viga_biapoyada_cargas").sketch
    shear, moment = (next(i for i in b.items if i.kind == "line" and i.role == r) for r in ("friction", "speed"))
    assert [round((y + 3.6) * 175) for _x, y in shear.points] == [0, 125, 125, 25, 25, -175, -175, 0]
    assert [round((y + 6.6) * 175) for _x, y in moment.points] == [0, 125, 125, 175, 175, 0]


OPTICS = [("calculadora_lents_primes_i_dioptres", "lente_delgada", {"posicion_objeto_s_m": s, "distancia_focal_f_m": f}) for s in (-0.3, -0.1, -0.5) for f in (0.2, -0.2)]
OPTICS += [("calculadora_vibracions_ones_harmonica_optica", "espejo", {"s_objeto_m": s, "radio_curvatura_R_m": r}) for s in (-0.6, -0.1) for r in (-0.4, 0.4)]


@pytest.mark.parametrize("op, case, what", OPTICS)
def test_the_rays_obey_the_laws_and_meet_at_the_image(op, case, what):
    s = _go(op, case, **what).sketch
    mirror = case == "espejo"
    f = what["radio_curvatura_R_m"] / 2 if mirror else what["distancia_focal_f_m"]
    obj, image = (next(i for i in s.items if i.text == t) for t in ("Objeto", "Imagen"))
    rays = [i for i in s.items if i.role == "ray" and not i.dash]
    inc, out = rays[::2], rays[1::2]
    assert len(inc) >= 2 and all(i.points[0] == obj.points[1] for i in inc)
    for a, b in zip(inc, out, strict=True):
        (x0, y0), (_z, h) = a.points
        (_z, h2), (x1, y1) = b.points
        before, after = (h - y0) / -x0, (y1 - h2) / x1
        assert h == h2 and x1 * (-1 if mirror else 1) > 0
        assert after == pytest.approx((-before if mirror else before) - h / f, abs=1e-9)     # el paralelo al eje va al foco; el del centro sigue recto o rebota igual
        xi, yi = image.points[1]
        assert h + after * xi == pytest.approx(yi, abs=1e-9)
    assert image.dash == ("virtual" in s.about)


def test_an_object_at_the_focus_has_no_image():
    s = _go("calculadora_lents_primes_i_dioptres", "lente_delgada", posicion_objeto_s_m=-0.2).sketch
    assert not any(i.text == "Imagen" for i in s.items) and "infinito" in " ".join(s.notes)


def test_refraction_and_the_prism():
    s = _go("calculadora_snell_reflexio_total", "superficie").sketch
    a = [i for i in s.items if i.kind == "arrow"]
    sines = [abs(_vector(i)[0]) / math.hypot(*_vector(i)) for i in a]
    assert 1.5 * sines[0] == pytest.approx(sines[2]) and sines[1] == pytest.approx(sines[0])
    s = _go("calculadora_snell_reflexio_total", "superficie", angulo_incidencia_deg=60.0).sketch
    assert sum(i.kind == "arrow" for i in s.items) == 2 and "entero" in s.about
    # prisma de vidrio (n = 1,5) de 60° en aire: δ mín = 2·asen(1,5·sen 30°) − 60° = 37,18°; igual se llegue desde el aire o desde el vidrio
    for n1, n2 in ((1.0, 1.5), (1.5, 1.0)):
        r = {q.key: q.value for q in _go("calculadora_snell_reflexio_total", "prisma", n1=n1, n2=n2, angulo_incidencia_deg=30.0).rows}
        assert r["desviacion_minima_prisma_deg"] == pytest.approx(37.18, abs=5e-3)


def test_field_lines_join_opposite_charges_and_the_field_is_the_engines():
    s = _go("potencial_sistema_carregues_puntuals", cargas=[{"q": 5e-9, "pos": [0, 0, 0]}, {"q": -5e-9, "pos": [0.08, 0, 0]}], punto=[0.04, 0.03, 0]).sketch
    lines = [i for i in s.items if i.kind == "line"]
    assert any(math.hypot(i.points[-1][0] - 0.08, i.points[-1][1]) < 0.005 for i in lines)
    x, y = _vector(_arrow(s, "E ="))
    assert x > 0 and abs(y) < 1e-9 * x                       # en la mediatriz de un dipolo, paralelo a él
    # una línea de campo de un dipolo cumple Σ qᵢ·cos θᵢ constante
    run = K.field_line([(1.0, 0.0, 0.0), (-1.0, 1.0, 0.0)], 0.02, 0.02, 1, 1.0)

    def kept(p):
        return p[0] / math.hypot(*p) - (p[0] - 1) / math.hypot(p[0] - 1, p[1])
    assert max(abs(kept(p) - kept(run[0])) for p in run) < 2e-3
    assert _go("potencial_sistema_carregues_puntuals", cargas=[{"q": 1e-9, "pos": [0, 0, 0]}, {"q": 1e-9, "pos": [1, 0, 1]}], punto=[0, 1, 0]).sketch is None


def test_the_magnetic_force_points_to_the_centre():
    for q, B in itertools.product((1.6e-19, -1.6e-19), (0.4, -0.4)):
        s = _go("moviment_carrega_camp_magnetic", q=q, B=abs(B)).sketch
        v, f = _vector(_arrow(s, "v")), _vector(_arrow(s, "F"))
        p = _arrow(s, "F").points[0]
        assert f[0] * p[0] + f[1] * p[1] < 0
        # F = q·v×B con B entrando (−z): F ∝ q·(−v_y, v_x)
        assert (f[0] * -v[1] + f[1] * v[0]) * q > 0


def test_mohrs_circle_and_impacts():
    s = _go("tensor_tensiones_2d").sketch
    c = next(i for i in s.items if i.kind == "circle")
    for t in ("X", "Y", "plano", "σ₁", "σ₂", "τ máx"):
        p = next(i for i in s.items if i.kind == "dot" and i.text.startswith(t)).points[0]
        assert math.hypot(p[0] - c.points[0][0], p[1]) == pytest.approx(c.r)
    s = _go("colision_dos_cuerpos_1d", e=0.0).sketch
    after = [_vector(i)[0] for i in s.items if i.kind == "arrow"][-2:]
    assert after[0] == pytest.approx(after[1]) and "pegados" in s.about


def test_nothing_is_drawn_from_what_cannot_be():
    assert _go("curva_peraltada_rozamiento", cilindro_vertical=True).sketch is None
    assert K.sketch("gas_ideal_estado", {}, {}) is None and C.chart("gas_ideal_estado", {}, {}) is None
