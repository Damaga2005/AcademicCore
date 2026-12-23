# SPDX-License-Identifier: MIT
"""Dibujos de cinemática, piezas eléctricas, partículas, cristales y luz polarizada: sentidos y proporciones, con cuentas hechas aquí."""

from __future__ import annotations

import math

import pytest

from academic_core.application import physics_sketches_particles as P
from academic_core.application.physics_desk import datos, solve


def _draw(op, case="", **what):
    return solve(op, {**datos(op, case), **what}, case).sketch


def _arrow(s, text):
    (x0, y0), (x1, y1) = next(i for i in s.items if i.kind == "arrow" and i.text.startswith(text)).points
    return x1 - x0, y1 - y0


def _cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1]


def _angle(a, b):
    return math.degrees(math.acos(_dot(a, b) / math.hypot(*a) / math.hypot(*b)))


def test_polar_components_add_up_to_the_vector():
    s = _draw("cinematica_polar", r=2.0, phi=3.7, dr_dt=1.0, dphi_dt=1.5, d2phi_dt2=-2.0)
    out = (math.cos(3.7), math.sin(3.7))
    for name in ("v", "a"):
        whole, radial, across = _arrow(s, f"{name} ="), _arrow(s, f"{name}ᵣ"), _arrow(s, f"{name}ᵩ")
        assert whole == pytest.approx((radial[0] + across[0], radial[1] + across[1]))
        assert _dot(radial, across) == pytest.approx(0, abs=1e-9)
        assert _cross(radial, out) == pytest.approx(0, abs=1e-9)
    v = _arrow(s, "v =")                                     # ṙ = 1 y rφ̇ = 3
    assert _dot(v, out) / math.hypot(*v) == pytest.approx(1 / math.sqrt(10))


def test_the_normal_part_points_to_the_centre():
    s = _draw("componentes_intrinsecas", v=[-2.0, -1.0, 0.0], a=[0.5, -3.0, 0.0])
    centre = next(i for i in s.items if i.kind == "dot" and "centro" in i.text).points[0]
    v, a, n = _arrow(s, "v ="), _arrow(s, "a ="), _arrow(s, "aₙ")
    assert _cross(n, centre) == pytest.approx(0, abs=1e-9) and _dot(n, centre) > 0
    assert _dot(v, n) == pytest.approx(0, abs=1e-9) and _dot(a, n) == pytest.approx(_dot(n, n))
    assert "recta" in " ".join(_draw("componentes_intrinsecas", v=[2.0, 1.0, 0.0], a=[-4.0, -2.0, 0.0]).notes)


@pytest.mark.parametrize("F", [[-1.0, 4.0, 0.0], [3.0, -2.0, 0.0]])
def test_the_lever_arm_gives_the_moment(F):
    r = [2.0, 1.0, 0.0]
    s = _draw("momento_fuerza_y_fuerzas_centrales", r=r, F=F, v=[0.0, 0.0, 0.0])
    M = _cross(r, F)
    arm = next(i for i in s.items if i.kind == "line" and i.role == "normal" and i.dash).points
    assert math.dist(*arm) / 5.0 * math.hypot(*r) * math.hypot(*F) == pytest.approx(abs(M))
    assert ("fuera" if M > 0 else "dentro") in s.about


def test_the_impulse_closes_the_triangle():
    s = _draw("impulso_y_momento_lineal", v_inicial=[3.0, -2.0, 0.0], v_final=[-1.0, 4.0, 0.0])
    p, j, q = _arrow(s, "p antes"), _arrow(s, "Impulso"), _arrow(s, "p después")
    assert (p[0] + j[0], p[1] + j[1]) == pytest.approx(q)


@pytest.mark.parametrize("w", [1.0, -1.0])
def test_coriolis_goes_to_the_side_the_platform_turns(w):
    s = _draw("movimiento_relativo_rotatorio", omega=[0.0, 0.0, w], v_rel=[2.0, 1.0, 0.0], r_prime=[-1.0, 3.0, 0.0])
    assert _cross(_arrow(s, "v relativa"), _arrow(s, "a de Coriolis")) * w > 0
    assert _cross(_arrow(s, "a centrípeta"), (-1.0, 3.0)) == pytest.approx(0, abs=1e-9)
    assert _dot(_arrow(s, "a centrípeta"), (-1.0, 3.0)) < 0


def test_what_leaves_the_paper_is_not_drawn():
    assert _draw("momento_cinetico_particula", v=[1.0, 0.0, 2.0]) is None
    assert _draw("leyes_newton", fuerzas=[[1.0, 0.0, 3.0]]) is None


@pytest.mark.parametrize("q", [1.6e-19, -1.6e-19])
def test_the_velocity_selector_bends_towards_the_stronger_force(q):
    fast, slow = (_draw("selector_velocitats_wien", q=q, v_particula=v) for v in (9e5, 4e5))
    for s, name in ((fast, "qvB"), (slow, "qE")):
        path = next(i for i in s.items if i.kind == "line" and i.role == "ray").points
        assert (path[-1][1] - path[0][1]) * _arrow(s, name)[1] > 0
        assert abs(_arrow(s, name)[1]) > abs(_arrow(s, "qE" if name == "qvB" else "qvB")[1])
    assert _arrow(fast, "qE")[1] * q < 0                      # la placa de arriba es la positiva


def test_the_cyclotron_spiral():
    s = _draw("ciclotro_energia_i_frequencia", Delta_V_gap=1e4)
    path = next(i for i in s.items if i.kind == "line" and i.role == "ray").points
    halves = [path[i:i + 19] for i in range(0, len(path), 19)]
    radii = [math.dist(h[0], h[-1]) / 2 for h in halves]
    assert all(_cross((h[9][0] - h[0][0], h[9][1] - h[0][1]), (h[-1][0] - h[9][0], h[-1][1] - h[9][1])) > 0 for h in halves)      # siempre en contra del reloj
    assert [r * r / radii[0] ** 2 for r in radii] == pytest.approx(range(1, len(radii) + 1))      # la energía crece por igual en cada cruce
    assert all(math.dist(a[-1], b[0]) < 0.6 for a, b in zip(halves, halves[1:], strict=False))


def test_thomson_beam_leaves_the_plates_along_the_tangent():
    s = _draw("experiment_thomson_relacio_qm")
    path = next(i for i in s.items if i.kind == "line" and i.role == "ray").points
    out = path[-2]
    assert (path[-1][1] - out[1]) / (path[-1][0] - out[0]) == pytest.approx(2 * out[1] / out[0], rel=1e-6)
    assert path[-1][1] > 0                                   # un electrón, hacia la placa positiva
    assert _draw("experiment_thomson_relacio_qm", q=1.6e-19, m=1.67e-27).items[-1].points[0][1] < 0


@pytest.mark.parametrize("th", [30.0, 140.0])
def test_the_loop_and_its_moment_follow_the_right_hand(th):
    s = _draw("moment_dipolar_magnetic_i_efecte_hall", "dipol_espira", theta_deg=th)
    out = next(i for i in s.items if i.kind == "dot").points[0]      # por aquí sale la corriente
    mu = _arrow(s, "μ")
    assert _dot(out, mu) == pytest.approx(0, abs=1e-9) and _cross(mu, out) > 0


@pytest.mark.parametrize("q, up", [(1.6e-19, "+"), (-1.6e-19, "−")])
def test_hall_carriers_gather_on_the_same_side(q, up):
    s = _draw("moment_dipolar_magnetic_i_efecte_hall", "efecte_hall", q=q)
    v = _arrow(s, "v")
    assert v[0] * q > 0                                      # la corriente va a la derecha
    force = (q * v[1] * -1, -q * v[0] * -1)                  # q v×B con B = −z
    assert force[1] > 0 and _arrow(s, "F")[1] > 0
    assert all(i.text == up for i in s.items if i.kind == "text" and i.points[0][1] > 2 and i.text in "+−")


@pytest.mark.parametrize("kind, count", [("sc", 1), ("bcc", 2), ("fcc", 4), ("diamante", 8)])
def test_atoms_in_the_cell(kind, count):
    share = sum(0.5 ** sum(c in (0, 1) for c in p) for p in P.CELLS[kind])
    assert share == count
    assert len([i for i in _draw("cristalografia_reticular", estructura=kind).items if i.kind == "circle"]) == len(P.CELLS[kind])


@pytest.mark.parametrize("hkl", [(1, 1, 1), (1, 0, 0), (1, -1, 0), (2, 2, 0), (2, 1, 0), (-1, 2, 3), (0, 0, -1), (3, -2, 1)])
def test_the_plane_is_one_of_the_family_and_cuts_the_cell(hkl):
    face = P.cut(*hkl)
    level = {round(sum(n * c for n, c in zip(hkl, p, strict=True)), 9) for p in face}
    assert len(face) >= 3 and len(level) == 1 and level.pop() == int(sum(n * c for n, c in zip(hkl, face[0], strict=True)) + (0.5 if sum(n * c for n, c in zip(hkl, face[0], strict=True)) > 0 else -0.5))
    assert all(-1e-9 <= c <= 1 + 1e-9 for p in face for c in p)


@pytest.mark.parametrize("lag, word", [(1.0, "izquierdas"), (-1.0, "derechas")])
def test_the_ellipse_turns_the_way_its_name_says(lag, word):
    """Con e^{+jωt} y la onda hacia quien mira: a derechas (IEEE) es en contra del reloj."""
    field = {"Ex": {"re": 1.0, "im": 0.0}, "Ey": {"re": 0.0, "im": 2.0 * lag}, "Ez": {"re": 0.0, "im": 0.0}}
    r = solve("calculadora_polaritzacio_i_cascada_retardadors", {**datos("calculadora_polaritzacio_i_cascada_retardadors", ""), "campo_E": field, "elementos_opticos": []}, "")
    curve = next(i for i in r.sketch.items if i.kind == "line" and i.role == "force").points
    turn = sum(_cross(p, q) for p, q in zip(curve, curve[1:], strict=False))
    assert (turn > 0) == (word == "derechas")
    assert word in " ".join(r.sketch.notes)
    assert word in next(str(x.text) for x in r.rows if x.key == "sentido_giro")
    assert max(abs(p[1]) for p in curve) / max(abs(p[0]) for p in curve) == pytest.approx(2, rel=1e-2)


def test_lenz_and_the_displacement_current():
    """Un B que crece hacia fuera induce un E como el reloj; un E que crece hacia fuera, un B en contra."""
    assert _arrow(_draw("llei_faraday_camp_induit_no_conservatiu"), "E =")[1] < 0
    assert _arrow(_draw("llei_faraday_camp_induit_no_conservatiu", dB_dt=-85.0), "E =")[1] > 0
    assert _arrow(_draw("corrent_desplacament_camp_induit_condensador"), "B =")[1] > 0


def test_the_field_drops_when_the_battery_is_off():
    count = {}
    for case in ("bateria_desconnectada", "bateria_connectada"):
        s = _draw("condensador_amb_dielectric_polaritzacio", case, kappa=7.0)
        downs = [i.points[0][0] for i in s.items if i.kind == "arrow" and i.role == "force"]
        count[case] = sum(x < 0 for x in downs), sum(x > 0 for x in downs)
    assert count == {"bateria_desconnectada": (7, 1), "bateria_connectada": (7, 7)}


def test_radii_to_scale():
    s = _draw("capacitat_geometries_fonamentals", "esferic")
    assert next(i.r for i in s.items if i.kind == "circle") / next(i.hole for i in s.items if i.kind == "ring") == pytest.approx(3 / 5)
    s = _draw("indicador_capacitiu_combustible", C_medida_pF=95.0)
    wet = next(i for i in s.items if i.kind == "line" and i.fill).points
    assert max(p[1] for p in wet) / 6 == pytest.approx(0.9)
