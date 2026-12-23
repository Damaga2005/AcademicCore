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


# -- sentidos y escalas, con las leyes escritas aparte ------------------------------------------------------------------------
def _cross(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def _dots(s, text):
    return next(i for i in s.items if i.kind == "dot" and i.text.startswith(text)).points[0]


def _coil(s):
    """Las corrientes que salen (+1) o entran (−1) del papel: un ⊙ lleva un punto en el centro."""
    marks = {i.points[0] for i in s.items if i.kind == "dot"}
    return [(*i.points[0], 1 if i.points[0] in marks else -1) for i in s.items if i.kind == "circle"]


@pytest.mark.parametrize("op", ["solenoide_camp_interior_i_extrems", "espira_circular_i_bobina_helmholtz"])
@pytest.mark.parametrize("current", [4.0, -4.0])
def test_the_field_of_a_coil_follows_the_right_hand(op, current):
    s = _go(op, I=current).sketch
    bx = sum(_cross((0, 0, way), (-x, -y, 0))[0] / math.hypot(x, y) ** 2 for x, y, way in _coil(s))       # Biot-Savart de hilos rectos, en el centro
    arrow = next(i for i in s.items if i.kind == "arrow" and i.role == "force")
    assert _vector(arrow)[0] * bx > 0


@pytest.mark.parametrize("current", [1.5, -1.5])
def test_the_field_around_a_wire_and_inside_a_loop(current):
    s = _go("camp_fil_rectilini_i_espira_poligonal", "fil_infinit", I=current).sketch
    (x, y, way), *_rings = _coil(s)
    b = _arrow(s, "B =")
    assert _vector(b)[1] * _cross((0, 0, way), (*b.points[0], 0))[1] > 0 and (x, y) == (0, 0) and way * current > 0
    s = _go("camp_fil_rectilini_i_espira_poligonal", "poligon_regular", I=current).sketch
    side, (_x, _y, out) = _arrow(s, "I ="), _coil(s)[0]
    assert _cross((*_vector(side), 0), (-side.points[0][0], -side.points[0][1], 0))[2] * out > 0


def test_the_spectrometer_turns_the_right_way():
    s = _go("espectrometre_masses_separacio_isotops").sketch                       # el motor solo admite cargas positivas
    way = 1 if any(i.text == "•" for i in s.items) else -1
    assert _cross((0, 1, 0), (0, 0, way))[0] > 0
    assert all(p[0] >= -1e-9 for i in s.items if i.kind == "line" and i.role in ("ray", "speed") for p in i.points)


def test_the_wien_selector_says_whether_it_deflects():
    d = datos("selector_velocitats_wien")
    for v, bends in ((d["E"] / d["B"], False), (0.5 * d["E"] / d["B"], True), (2 * d["E"] / d["B"], True)):
        rows = {r.key: r.text for r in _go("selector_velocitats_wien", v_particula=v).rows}
        assert rows["desviacio_detectada"] == ("sí" if bends else "no")


def test_the_sample_segment_has_a_field():
    d = datos("camp_fil_rectilini_i_espira_poligonal", "segment")
    assert d["theta1_deg"] < 0 < d["theta2_deg"] and "B = 4,24 µT" in " ".join(i.text for i in _go("camp_fil_rectilini_i_espira_poligonal", "segment").sketch.items)


def test_the_rod_is_braked_and_the_wire_is_pushed():
    s = _go("fem_moviment_vareta_rails_frenat").sketch
    assert any(i.text == "×" for i in s.items)
    up = _cross((*_vector(_arrow(s, "v =")), 0), (0, 0, -1))                       # v × B: hacia dónde va la corriente en la varilla
    force = _cross(up, (0, 0, -1))
    assert up[1] > 0 and force[0] * _vector(_arrow(s, "F ="))[0] > 0 and _vector(_arrow(s, "I ="))[0] < 0
    for angle, current in ((30.0, 5.0), (120.0, 5.0), (30.0, -5.0)):
        s = _go("forca_lorentz_particula_i_fil", "fil", theta_deg=angle, I=current).sketch
        i = [math.copysign(1, current) * c for c in _vector(_arrow(s, "I ="))]
        assert _cross((*i, 0), (1, 0, 0))[2] * _coil(s)[0][2] > 0


def test_floating_bodies_and_gates():
    for rho in (300.0, 800.0, 2700.0):
        s = _go("calculadora_hidrostatica_arquimedes", densidad_cuerpo_kg_m3=rho).sketch
        body = next(i for i in s.items if i.role == "body" and i.fill).points
        lo, hi = min(p[1] for p in body), max(p[1] for p in body)
        w, u = -_vector(_arrow(s, "Peso"))[1], _vector(_arrow(s, "Empuje"))[1]
        assert (-lo / (hi - lo) == pytest.approx(rho / 1000) and w == pytest.approx(u)) if rho < 1000 else (hi < 0 and w / u == pytest.approx(rho / 1000))
    s = _go("fuerza_hidrostatica_plana", angulo_inclinacion_grados=90.0).sketch
    f = _arrow(s, "F =")
    assert _vector(f)[1] == pytest.approx(0, abs=1e-9) and _vector(f)[0] > 0        # compuerta vertical: empuje horizontal
    assert f.points[1][1] / _dots(s, "")[1] == pytest.approx((2 + 9 / 12 / 2) / 2)  # y_cp = h + L²/(12·h)


def test_orbits_are_to_scale():
    s = _go("calculadora_camp_gravitatori_newtonia", "geoestacionario").sketch
    planet, orbit = [i.r for i in s.items if i.kind == "circle"][:2]
    assert orbit / planet == pytest.approx(42164 / 6371, rel=1e-3)
    s = _go("calculadora_gravitacio_kepler_orbites", r_periapsis_m=7e6, r_apoapsis_m=2.1e7, r_eval_m=7e6).sketch
    path = next(i for i in s.items if i.kind == "line" and i.role == "ray").points
    a = 5 * (7 + 21) / 2 / 21
    assert all(math.hypot(*p) + math.hypot(p[0] + a, p[1]) == pytest.approx(2 * a) for p in path)      # suma de distancias a los focos (e = 1/2)
    v = sorted((abs(_vector(i)[1]) for i in s.items if i.role == "speed"), reverse=True)
    assert v[0] / v[1] == pytest.approx(3)                   # r·v se conserva
    for r1, r2 in ((6.8e6, 4.2e7), (4.2e7, 6.8e6)):
        s = _go("calculadora_maniobres_hohmann", r_inicial_m=r1, r_final_m=r2).sketch
        path = next(i for i in s.items if i.kind == "line" and i.role == "ray").points
        k = 5 / 4.2e7
        assert path[0] == pytest.approx((k * r1, 0), abs=1e-9) and path[-1] == pytest.approx((-k * r2, 0), abs=1e-9)


def test_the_spherical_surface_obeys_snell_near_the_axis():
    for s0, n2, R in ((-0.5, 1.5, 0.1), (-0.5, 1.33, -0.2), (-0.15, 1.5, 0.1)):
        s = _go("calculadora_lents_primes_i_dioptres", "dioptrio_esferico", posicion_objeto_s_m=s0, n2=n2, radio_curvatura_R_m=R).sketch
        top, tip = _arrow(s, "Objeto").points[1], _arrow(s, "Imagen").points[1]
        assert n2 / tip[0] - 1 / s0 == pytest.approx((n2 - 1) / R)
        assert (tip[1] - 0) / tip[0] * n2 == pytest.approx(top[1] / top[0])        # por el vértice: n₁·i = n₂·r
        assert tip[1] / (tip[0] - R) == pytest.approx(top[1] / (top[0] - R))       # por el centro no se desvía


def test_grating_brewster_and_malus():
    s = _go("calculadora_difraccio_fraunhofer_i_xarxes", "red_difraccion").sketch
    x, y = _vector(_arrow(s, "m = 2"))
    assert y / math.hypot(x, y) == pytest.approx(2 * 589e-9 * 600e3)
    s = _go("calculadora_polaritzacio_malus_brewster", "brewster").sketch
    a, b = _vector(_arrow(s, "reflejado")), _vector(_arrow(s, "refractado"))
    assert a[0] * b[0] + a[1] * b[1] == pytest.approx(0, abs=1e-9)
    s = _go("calculadora_polaritzacio_malus_brewster", "ley_malus").sketch
    assert [i.text for i in s.items if "W/m²" in i.text] == ["100 W/m²", "50 W/m²", "37,5 W/m²", "28,1 W/m²"]


def test_numbers_are_written_as_people_write_them():
    from academic_core.application.physics_board import num
    assert [num(v) for v in (0, 999.6, 1000, 35792.2, -5647, 999600, 1.2e7, 0.00012)] == ["0", "1000", "1000", "35\u202f800", "−5650", "1·10⁶", "1,2·10⁷", "0,00012"]


# -- circuitos, calor y conductores ------------------------------------------------------------------------------------------

def test_kirchhoff_currents_are_drawn_as_they_flow():
    """Las corrientes dibujadas cierran el nudo, y cada rama cumple V = E − I·R con la flecha que lleva."""
    for what in ({}, {"E2": -7.0}, {"E1": -12.0, "E3": 9.0}):
        op = "lleis_kirchhoff_malles_nusos"
        e, s = {**datos(op, ""), **what}, _go(op, **what).sketch
        r = [sum(1 / e[f"R{i}"] for i in (1, 2, 3)), sum(e[f"E{i}"] / e[f"R{i}"] for i in (1, 2, 3))]
        v = r[1] / r[0]                                      # Millman, sin pasar por el motor
        for i, sign in enumerate("₁₂₃", 1):
            now = (e[f"E{i}"] - v) / e[f"R{i}"]
            if abs(now) > 1e-9:
                a = _arrow(s, f"I{sign}")
                assert math.copysign(1, _vector(a)[1]) == math.copysign(1, now) and a.text == f"I{sign} = {K.num(abs(now))} A"


def test_the_capacitor_pushes_the_current_back_when_it_empties():
    load, drain = (_vector(_arrow(_go("transitori_circuit_rc_carrega_descarrega", c).sketch, "I"))[0] for c in ("carrega", "descarrega"))
    assert load > 0 > drain


def test_the_temperature_falls_more_in_the_layer_that_insulates():
    layers = [{"espesor": 0.1, "conductividad": 1.0}, {"espesor": 0.05, "conductividad": 0.04}]
    e = {"S": 10.0, "delta_T": 20.0, "capas": layers}
    s = solve("conduccion_termica_fourier", e, "").sketch
    ys = [p[1] for p in next(i for i in s.items if i.role == "minus").points[1:-1]]
    falls = [a - b for a, b in itertools.pairwise(ys)]
    assert falls[1] / falls[0] == pytest.approx((0.05 / 0.04) / (0.1 / 1.0))
    assert _vector(next(i for i in s.items if i.role == "weight"))[0] > 0                     # el calor va hacia donde baja


@pytest.mark.parametrize("case", ["contracorriente", "paralelo"])
@pytest.mark.parametrize("cold", [1.5, 1.0, 0.4])
def test_the_exchanger_curves_end_at_the_outlet_temperatures(case, cold):
    op = "intercambiador_calor_ntu"
    e, r = {**datos(op, case), "m_frio_kg_s": cold}, _go(op, case, m_frio_kg_s=cold)
    curves = [i.points for i in r.sketch.items if i.kind == "line" and len(i.points) == 41]
    gap = e["T_caliente_in_K"] - e["T_frio_in_K"]
    hot, chill = ([e["T_frio_in_K"] + gap * (p[1] - 4.4) / 4.0 for p in c] for c in curves)
    q = e["m_caliente_kg_s"] * e["cp_caliente_J_kgK"] * (hot[0] - hot[-1])
    assert hot[0] == pytest.approx(e["T_caliente_in_K"]) and chill[-1 if case == "contracorriente" else 0] == pytest.approx(e["T_frio_in_K"])
    assert q == pytest.approx(cold * e["cp_frio_J_kgK"] * abs(chill[-1] - chill[0]))           # lo que pierde uno lo gana el otro
    d0, d1 = hot[0] - chill[0], hot[-1] - chill[-1]
    mean = d0 if d0 == pytest.approx(d1) else (d0 - d1) / math.log(d0 / d1)
    assert q == pytest.approx(e["UA_WK"] * mean, rel=1e-6)                                      # y es UA por la media logarítmica


@pytest.mark.parametrize("q", [1.6e-19, -1.6e-19])
def test_the_force_on_a_slanted_charge_and_the_field_of_a_sheet(q):
    r = _go("forca_lorentz_particula_i_fil", "particula", q=q, v_vec=[2e6, 1e6, 0.0], B_vec=[0.1, 0.0, 0.0])
    v, b = _vector(_arrow(r.sketch, "v")), _vector(_arrow(r.sketch, "B"))
    assert v[1] / v[0] == pytest.approx(0.5)
    into_paper = q * (v[0] * b[1] - v[1] * b[0]) < 0         # (v × B)·z, hacia quien mira
    assert (len([i for i in r.sketch.items if i.role == "force" and i.kind == "line"]) == 2) is into_paper
    sheet = _go("llei_ampere_geometries_simetriques", "lamina_plana", js=math.copysign(100.0, q)).sketch
    for i in sheet.items:
        if i.kind == "arrow":                                # con la corriente hacia quien mira, B gira en sentido antihorario
            assert _cross((*i.points[0], 0.0), (*_vector(i), 0.0))[2] * q > 0


def test_light_bounces_inside_the_fiber():
    path = max((i.points for i in _go("fibra_optica_parametros").sketch.items if i.role == "ray"), key=len)
    slopes = [abs((b[1] - a[1]) / (b[0] - a[0])) for a, b in itertools.pairwise(path)]
    assert slopes == pytest.approx([slopes[0]] * len(slopes)) and all(abs(abs(y) - 1.2) < 1e-9 for _x, y in path[1:-1]) and abs(path[-1][1]) <= 1.2 + 1e-9


def test_the_small_sphere_has_its_charge_more_crowded():
    op = "equilibri_conductors_esferics_connectats"
    for total in (8e-8, -8e-8):
        s = _go(op, Q_total=total).sketch
        big, small = (i for i in s.items if i.kind == "circle")
        signs = [i.points[0] for i in s.items if i.kind == "line" and i.role == ("plus" if total > 0 else "minus") and i.points[0][1] == i.points[1][1]]
        near = [sum(math.dist(p, c.points[0]) < c.r + 0.6 for p in signs) for c in (big, small)]
        assert near[1] / near[0] == pytest.approx(big.r / small.r, rel=0.1)                    # σ ∝ 1/R a igual potencial
