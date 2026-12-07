# SPDX-License-Identifier: MIT
"""E0 integration with the AE transfers/maneuvers engine.

``explain_maneuver(kind, **statement)`` runs the REAL statement entry of
``orbital.problems`` (the same one the validation tests use) and records:

- **INPUT** — ``kind`` and every statement text exactly as received (vectors as
  ``"x; y; z"``). They are the replay inputs.
- **STEP** — each engine output listed for the kind, in a fixed order, with the
  formula it comes from (data, never executed).
- **RESULT** — the kind's primary quantity.
- **CHECK** — every second-path check the engine itself carries (``Check``:
  name, residual and tolerance). Nothing is recomputed here.
- **ERROR** — an invalid statement or a failed engine check (fail-closed
  ``INCONSISTENT``) is recorded with its status and the trace is still returned.

``replay_maneuver`` re-runs the entry from the recorded inputs.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.execution.model import (
    EventKind,
    ExecutionTrace,
    TraceRecorder,
    TraceValue,
)

OPERATION = "physics.maneuvers"
OPERATIONS = (OPERATION,)
_VECTOR_KEYS = {"lambert": frozenset({"r1", "r2"}), "propagate": frozenset({"r", "v"}),
                "look-angles": frozenset({"r", "v"}), "ground-track": frozenset({"r"})}  # datos vectoriales por tipo


def _spec():
    """Fixed table: kind -> (entry, title, ((name, accessor, unit, formula), ...)); first row is the result."""
    from academic_core.domain.circuits.orbital import problems as P
    return {
        "hohmann": (P.hohmann_alrededor, "Transferencia de Hohmann", (
            ("dv_total_m_s", lambda r: r.dv_total_m_s, "m/s", "Δv = |Vtx_A - V_A| + |V_B - Vtx_B|"),
            ("a_m", lambda r: r.a_m, "m", "a_tx = (r_A + r_B)/2"),
            ("dv1_m_s", lambda r: r.dv1_m_s, "m/s", "Δv_A = Vtx_A - V_A"),
            ("dv2_m_s", lambda r: r.dv2_m_s, "m/s", "Δv_B = V_B - Vtx_B"),
            ("transfer_time_s", lambda r: r.transfer_time_s, "s", "t = π·sqrt(a_tx³/μ)"))),
        "circular": (P.orbita_circular, "Órbita circular", (
            ("v_m_s", lambda r: r.v_m_s, "m/s", "v = sqrt(μ/r)"),
            ("r_m", lambda r: r.r_m, "m", "r = R + h  o  r = (μ·T²/4π²)^(1/3)"),
            ("period_s", lambda r: r.period_s, "s", "T = 2π·sqrt(r³/μ)"),
            ("v_escape_m_s", lambda r: r.v_escape_m_s, "m/s", "v_esc = sqrt(2μ/r)"))),
        "plane-change": (P.cambio_de_plano, "Cambio de plano", (
            ("dv_m_s", lambda r: r.dv_m_s, "m/s", "Δv = 2·v·sin(Δi/2)"),
            ("v_m_s", lambda r: r.v_m_s, "m/s", "v = sqrt(μ/r)"))),
        "hohmann-plane": (P.hohmann_con_cambio_de_plano, "Hohmann con cambio de plano en el apogeo", (
            ("dv_total_m_s", lambda r: r.dv_total_m_s, "m/s", "Δv = Δv_A + Δv_B"),
            ("dv1_m_s", lambda r: r.dv1_m_s, "m/s", "Δv_A = Vtx_A - V_A"),
            ("dv2_m_s", lambda r: r.dv2_m_s, "m/s", "Δv_B = sqrt(Vtx_B² + V_B² - 2·Vtx_B·V_B·cos Δi)"))),
        "one-tangent": (P.un_impulso_tangente, "Transferencia de un impulso tangente", (
            ("dv_total_m_s", lambda r: r.dv_total_m_s, "m/s", "Δv = Δv_A + Δv_B"),
            ("e", lambda r: r.e, "", "e = 1 - r_A/a_tx"),
            ("true_anomaly_deg", lambda r: r.true_anomaly_deg, "deg", "ν = acos[(a(1-e²)/r_B - 1)/e]"),
            ("flight_path_angle_deg", lambda r: r.flight_path_angle_deg, "deg", "tan φ = e·sin ν/(1 + e·cos ν)"),
            ("dv_a_m_s", lambda r: r.dv_a_m_s, "m/s", "Δv_A = Vtx_A - V_A"),
            ("dv_b_m_s", lambda r: r.dv_b_m_s, "m/s", "Δv_B = sqrt(Vtx_B² + V_B² - 2·Vtx_B·V_B·cos φ)"),
            ("time_of_flight_s", lambda r: r.time_of_flight_s, "s", "t = (E - e·sin E)·sqrt(a³/μ)"))),
        "bielliptic": (P.transferencia_bieliptica, "Transferencia bielíptica", (
            ("dv_total_m_s", lambda r: r.dv_total_m_s, "m/s", "Δv = Δv1 + Δv2 + Δv3"),
            ("dv1_m_s", lambda r: r.dv1_m_s, "m/s", "Δv1 en r1"),
            ("dv2_m_s", lambda r: r.dv2_m_s, "m/s", "Δv2 en r_b"),
            ("dv3_m_s", lambda r: r.dv3_m_s, "m/s", "Δv3 en r2"),
            ("transfer_time_s", lambda r: r.transfer_time_s, "s", "t = π·sqrt(a1³/μ) + π·sqrt(a2³/μ)"))),
        "hyperbolic-excess": (P.exceso_hiperbolico, "Exceso hiperbólico de velocidad", (
            ("v_inf_m_s", lambda r: r.v_inf_m_s, "m/s", "V∞ = sqrt(V² - 2μ/r)"),)),
        "soi": (P.esfera_de_influencia, "Esfera de influencia", (
            ("radius_km", lambda r: r.radius_km, "km", "r_SOI = d·(m/M)^(2/5)"),)),
        "ellipse-perigee": (P.elipse_desde_perigeo, "Elipse desde el perigeo", (
            ("ra_m", lambda r: r.ra_m, "m", "R_a = R_p/[2μ/(R_p·V_p²) - 1]"),
            ("e", lambda r: r.e, "", "e = R_p·V_p²/μ - 1"),
            ("a_m", lambda r: r.a_m, "m", "a = (R_p + R_a)/2"))),
        "burnout": (P.orbita_desde_apagado, "Órbita desde el apagado", (
            ("true_anomaly_deg", lambda r: r.true_anomaly_deg, "deg", "tan ν = (r v²/μ) sin ζ cos ζ / [(r v²/μ) sin² ζ - 1]"),
            ("c", lambda r: r.c, "", "C = 2μ/(r·v²)"),
            ("rp_over_r", lambda r: r.rp_over_r, "", "(R_p/r) = raíz menor de (1-C)x² + Cx - sin² ζ = 0"),
            ("ra_over_r", lambda r: r.ra_over_r, "", "(R_a/r) = raíz mayor"))),
        "kepler-time": (P.tiempo_entre_anomalias, "Tiempo entre anomalías", (
            ("dt_s", lambda r: r.dt_s, "s", "t - t0 = (M - M0)/n"),
            ("eccentric_0_rad", lambda r: r.eccentric_0_rad, "rad", "cos E = (e + cos ν)/(1 + e cos ν)"),
            ("eccentric_rad", lambda r: r.eccentric_rad, "rad", "cos E = (e + cos ν)/(1 + e cos ν)"),
            ("mean_motion_rad_s", lambda r: r.mean_motion_rad_s, "rad/s", "n = sqrt(μ/a³)"))),
        "hyperbola": (P.hiperbola_desde_estado, "Hipérbola desde el estado", (
            ("e", lambda r: r.e, "", "e = sqrt[(r v²/μ - 1)² cos² φ + sin² φ]"),
            ("a_m", lambda r: r.a_m, "m", "a = 1/(2/r - v²/μ)"),
            ("turning_angle_deg", lambda r: r.turning_angle_deg, "deg", "sin(δ/2) = 1/e"),
            ("impact_parameter_m", lambda r: r.impact_parameter_m, "m", "b = -a/tan(δ/2)"),
            ("periapsis_m", lambda r: r.periapsis_m, "m", "r_p = a(1 - e)"))),
        "hyperbolic-time": (P.tiempo_hiperbolico, "Tiempo de vuelo hiperbólico", (
            ("dt_s", lambda r: r.dt_s, "s", "t - t0 = sqrt((-a)³/μ)·[(e sinh F - F) - (e sinh F0 - F0)]"),
            ("f0", lambda r: r.f0, "", "cosh F0 = (e + cos ν0)/(1 + e cos ν0)"),
            ("f1", lambda r: r.f1, "", "cosh F = (e + cos ν)/(1 + e cos ν)"))),
        "lambert": (P.lambert, "Problema de Lambert (iteración en p)", (
            ("p_m", lambda r: r.p_m, "m", "t(p) = t pedido (bisección en p ∈ (p_i, p_ii))"),
            ("a_m", lambda r: r.a_m, "m", "a = m k p/[(2m - ℓ²)p² + 2kℓp - k²]"),
            ("delta_nu_rad", lambda r: r.delta_nu_rad, "rad", "cos Δν = r1·r2/(|r1||r2|)"),
            ("f", lambda r: r.f, "", "f = 1 - r2/p·(1 - cos Δν)"),
            ("g_s", lambda r: r.g_s, "s", "g = r1 r2 sin Δν/sqrt(μ p)"))),
        "state": (P.estado_desde_elementos, "Vector de estado desde elementos", (
            ("r_m", lambda r: r.r_m, "m", "r = p/(1 + e cos ν)"),
            ("x_m", lambda r: r.r_vec[0], "m", "r_IJK = R3(−Ω)·R1(−i)·R3(−ω)·r_PQW"),
            ("y_m", lambda r: r.r_vec[1], "m", "r_IJK = R3(−Ω)·R1(−i)·R3(−ω)·r_PQW"),
            ("z_m", lambda r: r.r_vec[2], "m", "r_IJK = R3(−Ω)·R1(−i)·R3(−ω)·r_PQW"),
            ("vx_m_s", lambda r: r.v_vec[0], "m/s", "v_PQW = sqrt(μ/p)·(−sin ν, e + cos ν, 0)"),
            ("vy_m_s", lambda r: r.v_vec[1], "m/s", "v_PQW = sqrt(μ/p)·(−sin ν, e + cos ν, 0)"),
            ("vz_m_s", lambda r: r.v_vec[2], "m/s", "v_PQW = sqrt(μ/p)·(−sin ν, e + cos ν, 0)"))),
        "propagate": (P.propagar_estado, "Propagación de (r, v) con variables universales", (
            ("r_m", lambda r: r.r_m, "m", "r = f·r0 + g·v0"),
            ("chi", lambda r: r.chi, "m^0.5", "√μ·Δt = (r0·v_r0/√μ)χ²C + (1 − αr0)χ³S + r0χ (Newton)"),
            ("f", lambda r: r.f, "", "f = 1 − χ²C/r0"),
            ("g_s", lambda r: r.g_s, "s", "g = Δt − χ³S/√μ"),
            ("x_m", lambda r: r.r_vec[0], "m", "r = f·r0 + g·v0"),
            ("y_m", lambda r: r.r_vec[1], "m", "r = f·r0 + g·v0"),
            ("z_m", lambda r: r.r_vec[2], "m", "r = f·r0 + g·v0"),
            ("v_m_s", lambda r: r.v_m_s, "m/s", "v = ḟ·r0 + ġ·v0"))),
        "sun-sync": (P.orbita_sol_sincrona, "Inclinación sol-síncrona", (
            ("inclination_deg", lambda r: r.inclination_deg, "deg",
             "cos i = −(2π/año)/[3/2·n·J2·(R/p)²]"),
            ("raan_rate_deg_day", lambda r: r.raan_rate_deg_day, "deg/day", "Ω̇ = −3/2·n·J2·(R/p)²·cos i"))),
        "molniya": (P.orbita_molniya, "Órbita Molniya", (
            ("e", lambda r: r.e, "", "e = 1 − rp/a"),
            ("a_m", lambda r: r.a_m, "m", "a = (μ·T²/4π²)^(1/3)"),
            ("ra_m", lambda r: r.ra_m, "m", "ra = 2a − rp"),
            ("inclination_deg", lambda r: r.inclination_deg, "deg", "sin² i = 4/5 (ω̇ = 0)"),
            ("raan_rate_deg_day", lambda r: r.raan_rate_deg_day, "deg/day", "Ω̇ = −3/2·n·J2·(R/p)²·cos i"))),
        "gravity-turn": (P.ascenso_giro_gravitatorio, "Ascenso por giro gravitatorio", (
            ("burnout_speed_m_s", lambda r: r.burnout_speed_m_s, "m/s", "dv/dt = T/m − D/m − g sin γ (RK4)"),
            ("gravity_loss_m_s", lambda r: r.gravity_loss_m_s, "m/s", "∫ g sin γ dt"),
            ("drag_loss_m_s", lambda r: r.drag_loss_m_s, "m/s", "∫ D/m dt, D = ½ρv²CdA"),
            ("ideal_dv_m_s", lambda r: r.ideal_dv_m_s, "m/s", "Δv = Isp·g0·ln(m0/mf)"),
            ("burnout_altitude_m", lambda r: r.burnout_altitude_m, "m", "dh/dt = v sin γ"),
            ("burnout_gamma_deg", lambda r: r.burnout_gamma_deg, "deg",
             "dγ/dt = −(g − v²/r) cos γ / v"))),
        "sun": (P.posicion_sol, "Posición aparente del Sol (Meeus cap. 25)", (
            ("declination_deg", lambda r: r.declination_deg, "deg", "sin δ = sin ε·sin λ"),
            ("right_ascension_deg", lambda r: r.right_ascension_deg, "deg", "tan α = cos ε·sin λ / cos λ"),
            ("apparent_longitude_deg", lambda r: r.apparent_longitude_deg, "deg",
             "λ = L0 + C − 0,00569 − 0,00478·sin Ω"),
            ("distance_au", lambda r: r.distance_au, "AU", "R = 1,000001018·(1 − e²)/(1 + e cos ν)"),
            ("obliquity_deg", lambda r: r.obliquity_deg, "deg", "ε = ε0 + 0,00256·cos Ω"))),
        "look-angles": (P.angulos_observacion, "Ángulos de observación desde una estación", (
            ("elevation_deg", lambda r: r.elevation_deg, "deg", "sin el = Z/ρ (marco SEZ)"),
            ("azimuth_deg", lambda r: r.azimuth_deg, "deg", "tan az = E/(−S)"),
            ("range_m", lambda r: r.range_m, "m", "ρ = |r_ECEF − r_estación|"),
            ("range_rate_m_s", lambda r: r.range_rate_m_s, "m/s", "ρ̇ = ρ·(v_ECEF − ω×r)/|ρ|"))),
        "ground-track": (P.traza_en_tierra, "Subpunto del satélite", (
            ("latitude_deg", lambda r: r.latitude_deg, "deg", "φ geodésica por iteración"),
            ("longitude_deg", lambda r: r.longitude_deg, "deg", "λ = atan2(y_ECEF, x_ECEF), r_ECEF = R3(GMST)·r_ECI"),
            ("geocentric_latitude_deg", lambda r: r.geocentric_latitude_deg, "deg", "φ' = atan2(z, √(x² + y²))"),
            ("height_m", lambda r: r.height_m, "m", "h = ρ/cos φ − N"))),
        "coverage": (P.cobertura, "Cobertura para una elevación mínima", (
            ("central_angle_deg", lambda r: r.central_angle_deg, "deg", "λ = 90° − ε − η"),
            ("nadir_angle_deg", lambda r: r.nadir_angle_deg, "deg", "sin η = R cos ε/(R + h)"),
            ("max_range_m", lambda r: r.max_range_m, "m", "D = R sin λ / sin η"),
            ("area_fraction", lambda r: r.area_fraction, "", "(1 − cos λ)/2"))),
        "eclipse": (P.fraccion_eclipse, "Fracción de órbita en eclipse (sombra cilíndrica)", (
            ("fraction", lambda r: r.fraction, "", "f = acos(√(h² + 2Rh)/((R + h) cos β))/π"),
            ("duration_s", lambda r: r.duration_s, "s", "t = f·T"),
            ("critical_beta_rad", lambda r: r.critical_beta_rad, "rad", "sin β* = R/(R + h)"))),
        "upper-atmosphere": (P.atmosfera_superior, "Atmósfera estándar 1976 por encima de 86 km", (
            ("temperature_k", lambda r: r.temperature_k, "K", "T(Z) por tramos (eqs. 25, 27, 29, 31)"),
            ("pressure_pa", lambda r: r.pressure_pa, "Pa", "P = Σnᵢ·k·T (eq. 33c)"),
            ("density_kg_m3", lambda r: r.density_kg_m3, "kg/m^3", "ρ = Σnᵢ·Mᵢ/N_A (eq. 42)"),
            ("mean_molar_mass", lambda r: r.mean_molar_mass, "kg/kmol", "M = Σnᵢ·Mᵢ/Σnᵢ (eq. 20)"))),
        "nutation": (P.nutacion, "Nutación IAU 1980 y oblicuidad", (
            ("nutation_longitude_arcsec", lambda r: r.nutation_longitude_arcsec, "arcsec",
             "Δψ = Σ(S₀ + S₁T)·sin(arg) (Meeus 22.A)"),
            ("nutation_obliquity_arcsec", lambda r: r.nutation_obliquity_arcsec, "arcsec",
             "Δε = Σ(C₀ + C₁T)·cos(arg)"),
            ("true_obliquity_deg", lambda r: r.true_obliquity_deg, "deg", "ε = ε₀ + Δε"))),
        "precession": (P.precesion, "Precesión IAU 1976 de coordenadas ecuatoriales", (
            ("right_ascension_deg", lambda r: r.right_ascension_deg, "deg", "α = atan2(A, B) + z"),
            ("declination_deg", lambda r: r.declination_deg, "deg", "δ = asin(C)"))),
        "refraction": (P.refraccion, "Refracción atmosférica (Bennett / Sæmundsson)", (
            ("refraction_arcmin", lambda r: r.refraction_arcmin, "arcmin",
             "R = cot(h₀ + 7,31/(h₀ + 4,4)) · (P/1010)(283/T)"),
            ("true_altitude_deg", lambda r: r.true_altitude_deg, "deg", "h = h₀ − R"),
            ("apparent_altitude_deg", lambda r: r.apparent_altitude_deg, "deg", "h₀"))),
    }


MANEUVER_KINDS = tuple(_spec())


def _invalid(message: str):
    from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
    return ControlError(ControlStatus.INVALID, message)


def _call_args(kind: str, statement: dict) -> dict:
    vectors = _VECTOR_KEYS.get(kind, frozenset())
    out = {}
    for k, v in statement.items():
        if k in vectors:
            out[k] = [part.strip() for part in v.split(";")]
        else:
            out[k] = v
    return out


def explain_maneuver(kind: str, **statement: str) -> ExecutionTrace:
    """Trace one statement entry; ``statement`` holds the texts (vectors as "x; y; z")."""
    spec = _spec()
    if not isinstance(kind, str) or kind not in spec:
        raise _invalid(f"maneuver kind must be one of {sorted(spec)}")
    for k, v in statement.items():
        if not isinstance(v, str):
            raise _invalid(f"{k}: each statement datum must be text (vectors as 'x; y; z')")
    entry, title, rows = spec[kind]
    rec = TraceRecorder(OPERATION)
    rec.input("kind", TraceValue.of_text(kind), "Tipo de problema")
    ids = [rec.input(k, TraceValue.of_text(v), f"Dato del enunciado {k}")
           for k, v in sorted(statement.items())]
    prev = ids[-1] if ids else rec.last
    try:
        res = entry(**_call_args(kind, statement))
        step_ids = []
        for attr, get, unit, formula in rows:
            value = get(res)
            if not isinstance(value, Decimal):
                continue
            step_ids.append(rec.event(EventKind.STEP, attr, refs=(prev,), formula=formula,
                                      values=((attr, TraceValue.of_number(value, unit)),)))
            prev = step_ids[-1]
        _main, main_get, main_unit, _ = rows[0]
        res_id = rec.event(EventKind.RESULT, title, refs=(prev,),
                           result=TraceValue.of_number(main_get(res), main_unit))
        for chk in res.checks:
            rec.check(chk.name, TraceValue.of_number(chk.residual), TraceValue.of_number(Decimal(0)),
                      bool(chk.passed), refs=(res_id,), tolerance=TraceValue.of_number(chk.tolerance),
                      detail="comprobación por segundo camino del motor (residuo <= tolerancia)")
    except (ValueError, ArithmeticError) as exc:
        rec.fail(exc, "La ejecución se detuvo", refs=tuple(r for r in (rec.last,) if r))
    return rec.finish()


def replay_maneuver(trace: ExecutionTrace) -> ExecutionTrace:
    """Re-run the entry from the recorded inputs."""
    texts = {name: (val.text or "") for name, val in trace.inputs}
    kind = texts.pop("kind", None)
    if kind not in _spec():
        raise _invalid("cannot replay this maneuver trace")
    return explain_maneuver(kind, **texts)
