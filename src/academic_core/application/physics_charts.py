# SPDX-License-Identifier: MIT
"""Las gráficas de un problema de Física que el motor no trae ya dibujadas: ciclos, transitorios, trayectorias, franjas…

Cada curva es la ley que ha usado el motor, y pasa por los valores que ha dado: esos puntos se marcan.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from academic_core.domain.circuits.mathlab.contrato import Serie
from academic_core.domain.circuits.physics.ecuacion_de_onda import con_un_punto

_N = 241


@dataclass(frozen=True)
class Chart:
    """Como ``Graph`` del motor, con puntos marcados."""
    series: tuple[Serie, ...]
    x_label: str
    y_label: str
    description: str
    marks: tuple[tuple[float, float, str], ...] = ()


def _run(a: float, b: float, n: int = _N) -> list[float]:
    return [a + (b - a) * i / (n - 1) for i in range(n)]


def _curve(name: str, fn, xs) -> Serie:
    xs = tuple(xs)
    return Serie(xs=xs, ys=tuple(fn(x) for x in xs), name=name)


_DRAW: dict = {}


def _draws(*ops: str):
    def keep(fn):
        _DRAW.update(dict.fromkeys(ops, fn))
        return fn
    return keep


def chart(op: str, entry: dict, values: dict) -> Chart | None:
    make = _DRAW.get(op)
    if make is None:
        return None
    try:
        out = make(entry, values)
    except (ZeroDivisionError, OverflowError, ValueError):
        return None
    if out is None or not all(math.isfinite(y) for s in out.series for y in (*s.xs, *s.ys)):
        return None
    return out if max(max(s.xs) for s in out.series) > min(min(s.xs) for s in out.series) else None


OPS = _DRAW


# -- mecánica --------------------------------------------------------------------------------------------------------------

@_draws("calculadora_cinematica_mru_mrua_parabolico")
def _motion(e: dict, v: dict) -> Chart | None:
    mode, t = e["modo"], e["t"]
    if mode == "tiro_parabolico":
        g, vx, vy, end = e["g"], v["v0x_m_s"], v["v0y_m_s"], v["tiempo_vuelo_total_s"]
        if not end or not vx:
            return None
        ts = _run(0, end)
        path = Serie(xs=tuple(e["x0"] + vx * s for s in ts), ys=tuple(e["y0"] + vy * s - g * s * s / 2 for s in ts), name="Trayectoria")
        marks = [(e["x0"] + vx * v["tiempo_altura_maxima_s"], v["altura_maxima_y_max_m"], "más alto")]
        if 0 <= t <= end:
            marks.append((v["x_actual_m"], v["y_actual_m"], "en t"))
        return Chart((path,), "x (m)", "y (m)", "Por dónde pasa el proyectil hasta que toca el suelo.", tuple(marks))
    if mode in ("caida_libre", "tiro_vertical"):
        end = v["tiempo_impacto_suelo_s"]
        if not end or end <= 0:
            return None
        ts = _run(0, end)
        return Chart((_curve("Altura", lambda s: e["y0"] + e["v0"] * s - e["g"] * s * s / 2, ts),), "t (s)", "y (m)", "La altura hasta que toca el suelo.", ((t, v["y_actual_m"], "en t"),) if 0 <= t <= end else ())
    if t <= 0:
        return None
    v0, a = (e["v"], 0.0) if mode == "mru" else (e["v0"], e["a"])
    return Chart((_curve("Posición", lambda s: e["x0"] + v0 * s + a * s * s / 2, _run(0, t)),), "t (s)", "x (m)", "La posición hasta el instante pedido.", ((t, v["x_final_m"], "final"),))


@_draws("calculadora_vibracions_ones_harmonica_optica")
def _harmonic(e: dict, v: dict) -> Chart | None:
    if e.get("modo") == "mas":
        w, A, ph, t = v["frecuencia_angular_omega_rad_s"], v["amplitud_m"], v["fase_inicial_rad"], e["t_s"]
        end = max(2 * v["periodo_s"], t if t < 20 * v["periodo_s"] else 0.0)
        return Chart((_curve("Elongación", lambda s: A * math.cos(w * s + ph), _run(0, end, 601)),), "t (s)", "x (m)", "La elongación con el tiempo.", ((t, v["elongacion_x_m"], "en t"),) if 0 <= t <= end else ())
    if e.get("modo") == "onda_armonica":
        lam, x0 = v["longitud_onda_m"], e["x_posicion_m"]
        k, w, y0 = v["numero_onda_k_rad_m"], v["frecuencia_angular_omega_rad_s"], v["elongacion_y_m"]
        way = 1.0 if e["sentido"] == "-x" else -1.0
        ph = math.radians(e["fase_inicial_deg"]) + w * e["t_tiempo_s"]
        A = v["amplitud_m"]
        wave = min((math.sin, math.cos), key=lambda f: abs(A * f(way * k * x0 + ph) - y0))   # la que usa el motor
        if abs(A * wave(way * k * x0 + ph) - y0) > 1e-6 * A:
            return None
        lo = lam * math.floor(x0 / lam)
        return Chart((_curve("Onda", lambda x: A * wave(way * k * x + ph), _run(lo, lo + 2 * lam, 401)),), "x (m)", "y (m)", "La forma de la onda en el instante pedido: dos longitudes de onda.", ((x0, y0, "en x"),))
    return None


@_draws("ecuacion_de_onda")
def _wave_from_a_point(e: dict, v: dict) -> Chart | None:
    e = con_un_punto(e)
    lam, x0, w = v["longitud_onda_m"], e["x0_m"], v["frecuencia_angular_omega_rad_s"]
    way = -1.0 if e["sentido"] == "+x" else 1.0
    lo = lam * math.floor(x0 / lam)
    fn = lambda x: v["amplitud_m"] * math.sin(w * e["t0_s"] + way * v["numero_onda_k_rad_m"] * x + v["fase_inicial_rad"])  # noqa: E731
    return Chart((_curve("Onda", fn, _run(lo, lo + 2 * lam, 401)),), "x (m)", "y (m)", "La forma de la onda en el instante del dato: dos longitudes de onda.", ((x0, e["elongacion_0_m"], "dato"),))


@_draws("oscilador_amortiguado")
def _damped(e: dict, v: dict) -> Chart | None:
    w0, g = v["frecuencia_propia_omega0"], e["b"] / (2 * e["m"])
    if g <= 0:
        return None
    d = w0 * w0 - g * g
    # se suelta en reposo desde x = 1: vale para los tres regímenes
    if d > 1e-9 * w0 * w0:
        w = math.sqrt(d)
        fn = lambda t: math.exp(-g * t) * (math.cos(w * t) + g / w * math.sin(w * t))  # noqa: E731
        end = min(5 / g, 12 * 2 * math.pi / w)
    elif d < -1e-9 * w0 * w0:
        r = math.sqrt(-d)
        p, q = -g + r, -g - r
        fn = lambda t: (q * math.exp(p * t) - p * math.exp(q * t)) / (q - p)  # noqa: E731
        end = -5 / p
    else:
        fn = lambda t: math.exp(-g * t) * (1 + g * t)  # noqa: E731
        end = 8 / g
    return Chart((_curve("x / x₀", fn, _run(0, end, 601)),), "t (s)", "x / x₀", "Qué hace si se aparta y se suelta en reposo.")


@_draws("oscilador_forzado_estacionario")
def _resonance(e: dict, v: dict) -> Chart | None:
    m, k, b, F = e["m"], e["k"], e["b"], e["F0"]
    w0 = v["frecuencia_propia_omega0"]
    if b <= 0 or not w0:
        return None
    xs = sorted({*_run(0, max(2 * w0, 1.2 * e["omega"])), *(w for w in _run(w0 - 4 * b / m, w0 + 4 * b / m) if w >= 0)})
    return Chart((_curve("Amplitud", lambda w: F / math.hypot(k - m * w * w, b * w), xs),), "ω (rad/s)", "A (m)", "La amplitud según la frecuencia con la que se empuja.", ((e["omega"], v["amplitud_posicion_A"], "aquí"),))


@_draws("batidos_ondas")
def _beats(e: dict, v: dict) -> Chart | None:
    T = v["periodo_batido_s"]
    if not T:
        return None
    ts = _run(0, 2.5 * T, 501)
    env = [abs(2 * e["A"] * math.cos(math.pi * (e["f1_Hz"] - e["f2_Hz"]) * t)) for t in ts]
    up = Serie(xs=tuple(ts), ys=tuple(env), name="Envolvente")
    down = Serie(xs=tuple(ts), ys=tuple(-y for y in env), name="")
    return Chart((up, down), "t (s)", "amplitud", "El contorno de la suma: el sonido late una vez cada periodo de batido. Dentro oscila a la frecuencia media, demasiado rápida para dibujarla.")


# -- calor -----------------------------------------------------------------------------------------------------------------

@_draws("ciclo_carnot")
def _carnot(e: dict, v: dict) -> Chart | None:
    hot, cold = v["T_H_Kelvin"], v["T_C_Kelvin"]
    ds = v["calor_absorbido_QH_J"] / hot
    if ds <= 0:
        return None
    return Chart((Serie(xs=(0.0, ds, ds, 0.0, 0.0), ys=(hot, hot, cold, cold, hot), name="Ciclo"),), "ΔS (J/K)", "T (K)", "Dos isotermas y dos adiabáticas: en temperatura y entropía es un rectángulo, y su área es el trabajo.")


def _through(states: list[tuple[float, float]], bends: list[float | None]) -> tuple[list[float], list[float]]:
    """Un ciclo p-V por sus vértices; ``None`` es un tramo recto y un número, el exponente de p·Vⁿ constante."""
    X, Y = [], []
    for (v0, p0), (v1, p1), n in zip(states, states[1:] + states[:1], bends, strict=True):
        if n is None:
            X += [v0, v1]
            Y += [p0, p1]
        else:
            vs = [v0 * (v1 / v0) ** (i / 60) for i in range(61)]
            X += vs
            Y += [p0 * (v0 / w) ** n for w in vs]
    return X, Y


@_draws("ciclo_otto")
def _otto(e: dict, v: dict) -> Chart:
    s = [(v["estados"][k]["V_cm3"], v["estados"][k]["P_kPa"]) for k in "abcd"]
    n = 1 + 2 / e["grados_libertad"]
    X, Y = _through(s, [n, None, n, None])
    return Chart((Serie(xs=tuple(X), ys=tuple(Y), name="Ciclo"),), "V (cm³)", "p (kPa)", "El área de dentro es el trabajo que da cada ciclo.", tuple((x, y, k) for (x, y), k in zip(s, "abcd", strict=True)))


@_draws("ciclos_termicos_avanzados")
def _cycles(e: dict, v: dict) -> Chart | None:
    T1 = e.get("T1_K")
    if e["modo"] == "diesel":
        T = (T1, v["T2_K"], v["T3_K"], v["T4_K"])
        vs = (1.0, 1 / e["relacion_compresion"], e["relacion_corte"] / e["relacion_compresion"], 1.0)
        s = [(w, t / T1 / w) for w, t in zip(vs, T, strict=True)]
        bends = [e["gamma"], None, e["gamma"], None]
    elif e["modo"] == "brayton":
        r = e["relacion_presiones"]
        s = [(t / T1 / p, p) for t, p in ((T1, 1.0), (v["T2_K"], r), (v["T3_K"], r), (v["T4_K"], 1.0))]
        bends = [e["gamma"], None, e["gamma"], None]
    else:
        return None
    X, Y = _through(s, bends)
    return Chart((Serie(xs=tuple(X), ys=tuple(Y), name="Ciclo"),), "V / V₁", "p / p₁", "Respecto al estado 1. El área de dentro es el trabajo.", tuple((x, y, str(i)) for i, (x, y) in enumerate(s, 1)))


@_draws("calculadora_termodinamica_processos_cicles_general")
def _polytropic(e: dict, v: dict) -> Chart | None:
    if e["tipo"] != "proceso_politropico":
        return None
    p1, a, b, n = e["presion_P1_Pa"], e["volumen_V1_m3"], e["volumen_V2_m3"], e["exponente_politropico_m"]
    return Chart((_curve("Proceso", lambda w: p1 * (a / w) ** n / 1000, _run(a, b)),), "V (m³)", "p (kPa)", "El área debajo de la curva es el trabajo.", ((a, p1 / 1000, "1"), (b, v["P2_Pa"] / 1000, "2")))


# -- circuitos -------------------------------------------------------------------------------------------------------------

@_draws("transitori_circuit_rc_carrega_descarrega")
def _rc(e: dict, v: dict) -> Chart | None:
    tau, t = v["tau_s"], e["t"]
    end = max(5 * tau, t if t < 12 * tau else 0.0)
    marks = ((t, v["V_C_V"], "en t"),) if 0 <= t <= end else ()
    xs = _run(0, end)
    if e["mode"] == "carrega":
        return Chart((_curve("Condensador", lambda s: -e["fem"] * math.expm1(-s / tau), xs), _curve("Resistencia", lambda s: e["fem"] * math.exp(-s / tau), xs)), "t (s)", "V (V)", "Las tensiones durante cinco constantes de tiempo.", marks)
    return Chart((_curve("Condensador", lambda s: e["V0"] * math.exp(-s / tau), _run(0, end)),), "t (s)", "V (V)", "La tensión durante cinco constantes de tiempo.", marks)


@_draws("transitori_circuit_rl_i_superconductivitat")
def _rl(e: dict, v: dict) -> Chart | None:
    if e.get("mode") != "transitori_rl":
        return None
    tau, t, top = v["tau_s"], e["t"], e["fem"] / e["R"]
    end = max(5 * tau, t if t < 12 * tau else 0.0)
    now = v["I_t_A"]
    fn = min((lambda s: -top * math.expm1(-s / tau), lambda s: top * math.exp(-s / tau)), key=lambda f: abs(f(t) - now))
    if abs(fn(t) - now) > 1e-6 * abs(top):
        return None
    return Chart((_curve("Corriente", fn, _run(0, end)),), "t (s)", "I (A)", "La corriente durante cinco constantes de tiempo.", ((t, now, "en t"),) if 0 <= t <= end else ())


# -- luz y materiales ------------------------------------------------------------------------------------------------------

@_draws("calculadora_interferencia_young_films")
def _fringes(e: dict, v: dict) -> Chart | None:
    if e["modo"] != "doble_rendija":
        return None
    step, y = v["interfranja_Delta_y_m"], e["posicion_y_m"]
    wide = max(3.0, min(8.0, math.ceil(abs(y) / step) + 0.5)) * step
    xs = _run(-wide, wide, 801)

    def light(s: float) -> float:
        return math.cos(math.pi * s / step) ** 2
    marks = ((y * 1000, light(y), "aquí"),) if abs(y) <= wide else ()
    return Chart((Serie(xs=tuple(s * 1000 for s in xs), ys=tuple(map(light, xs)), name="Luz"),), "y (mm)", "I / I máx", "La luz en la pantalla, con rendijas muy finas: sin contar la difracción de cada una.", marks)


@_draws("calculadora_difraccio_fraunhofer_i_xarxes")
def _slit(e: dict, v: dict) -> Chart | None:
    if e["tipo"] != "rendija_simple":
        return None
    a, lam, D, half = e["ancho_rendija_a_m"], e["longitud_onda_m"], e["distancia_pantalla_D_m"], v["ancho_lineal_central_m"] / 2

    def light(y: float) -> float:
        b = math.pi * a * y / math.hypot(y, D) / lam
        return (math.sin(b) / b) ** 2 if b else 1.0
    xs = _run(-4 * half, 4 * half, 801)
    return Chart((Serie(xs=tuple(y * 1000 for y in xs), ys=tuple(map(light, xs)), name="Luz"),), "y (mm)", "I / I máx", "La luz en la pantalla: el máximo central es el doble de ancho que los demás.", ((half * 1000, 0.0, "primer mínimo"),))


@_draws("histeresis_magnetica_puntos")
def _loop(e: dict, v: dict) -> Chart:
    pts = [tuple(map(float, p)) for p in e["puntos_H_B"]]
    pts.append(pts[0])
    return Chart((Serie(xs=tuple(p[0] for p in pts), ys=tuple(p[1] for p in pts), name="Lazo"),), "H (A/m)", "B (T)", "El área de dentro es la energía que se pierde por ciclo y por metro cúbico.")


__all__ = ["Chart", "OPS", "chart"]
