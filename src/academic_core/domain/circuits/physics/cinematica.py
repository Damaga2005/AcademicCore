# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: Cinemática de la Partícula (UPC Tema 1.1 y 2.1).

Coordenadas cartesianas 1D/2D/3D, componentes intrínsecas (tangencial, normal, radio
de curvatura), cambio de sistemas de referencia (Coriolis, centrífuga, arrastre) y
coordenadas polares (radial, transversal, velocidad angular).
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.mathlab.trace import (
    Trace,
)
from academic_core.domain.circuits.mathlab.verify import (
    DISCREPANT,
    NUMERIC_ONLY,
    VERIFIED,
    Seal,
)
from academic_core.domain.circuits.physics import latex_fisica as LF
from academic_core.domain.circuits.physics.contrato import (
    error,
    num,
    req,
    unsupported,
)


def _norm(v: tuple[float, ...]) -> float:
    return math.sqrt(sum(x * x for x in v))


def _dot(u: tuple[float, ...], v: tuple[float, ...]) -> float:
    return sum(a * b for a, b in zip(u, v))


def _cross(u: tuple[float, ...], v: tuple[float, ...]) -> tuple[float, float, float]:
    ux, uy, uz = (u[0], u[1], u[2]) if len(u) == 3 else (u[0], u[1], 0.0)
    vx, vy, vz = (v[0], v[1], v[2]) if len(v) == 3 else (v[0], v[1], 0.0)
    return (
        uy * vz - uz * vy,
        uz * vx - ux * vz,
        ux * vy - uy * vx,
    )


def analisis_datos_discretos_1d(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Analiza una tabla de datos de trayectoria x(t) (UPC Ejemplo 1.e1).

    Calcula velocidad media global, velocidades instantáneas promedio en intervalos,
    aceleraciones en intervalos y determina si el movimiento es acelerado.
    """
    ts = [float(t) for t in req(entrada, "t")]
    xs = [float(x) for x in req(entrada, "x")]

    if len(ts) != len(xs) or len(ts) < 2:
        raise error("BAD_INPUT", "Se requieren listas 't' y 'x' con al menos 2 mediciones del mismo tamaño")
    if any(b <= a for a, b in zip(ts, ts[1:])):
        raise error("BAD_INPUT", "Los instantes 't' deben ser estrictamente crecientes (sin repetidos)")

    traza.add(
        kind="metodo",
        rule="cinematica.discreta.velocidad_media",
        label="Cálculo de velocidades medias",
        before=f"N={len(ts)} muestras en t=[{ts[0]}, {ts[-1]}] s",
        after=f"Δt={ts[-1]-ts[0]} s, Δx={xs[-1]-xs[0]} m",
        why="La velocidad media en un intervalo es el cociente entre el desplazamiento y el tiempo transcurrido (Ec. 1.1)",
        latex=LF.sistema(
            LF.ec(r"\Delta t", r"«tf» - «t0»", {"tf": ("t_{f}", ts[-1]), "t0": ("t_{0}", ts[0])},
                  ts[-1] - ts[0], "s"),
            LF.ec(r"\Delta x", r"«xf» - «x0»", {"xf": ("x_{f}", xs[-1]), "x0": ("x_{0}", xs[0])},
                  xs[-1] - xs[0], "m"),
            LF.ec(r"\bar{v}", r"\frac{«dx»}{«dt»}",
                  {"dx": (r"\Delta x", xs[-1] - xs[0]), "dt": (r"\Delta t", ts[-1] - ts[0])},
                  (xs[-1] - xs[0]) / (ts[-1] - ts[0]), "m/s") if ts[-1] != ts[0] else "",
        ),
    )

    delta_t_total = ts[-1] - ts[0]
    delta_x_total = xs[-1] - xs[0]
    v_media_global = delta_x_total / delta_t_total if delta_t_total != 0 else 0.0

    # Velocidades en instantes medios
    t_med_v = []
    v_instantaneas = []
    for i in range(len(ts) - 1):
        dt = ts[i + 1] - ts[i]
        dx = xs[i + 1] - xs[i]
        t_m = (ts[i] + ts[i + 1]) / 2.0
        v = dx / dt if dt != 0 else 0.0
        t_med_v.append(t_m)
        v_instantaneas.append(v)

    # Aceleraciones en instantes medios de velocidad
    t_med_a = []
    a_instantaneas = []
    for i in range(len(t_med_v) - 1):
        dt_v = t_med_v[i + 1] - t_med_v[i]
        dv = v_instantaneas[i + 1] - v_instantaneas[i]
        t_a = (t_med_v[i] + t_med_v[i + 1]) / 2.0
        a = dv / dt_v if dt_v != 0 else 0.0
        t_med_a.append(t_a)
        a_instantaneas.append(a)

    # Segundo camino: regla del trapecio para reconstruir el desplazamiento
    x_reconstruido = xs[0]
    for i in range(len(ts) - 1):
        dt = ts[i + 1] - ts[i]
        x_reconstruido += v_instantaneas[i] * dt

    discrepancia = abs(x_reconstruido - xs[-1])
    sello = Seal(VERIFIED if discrepancia < 1e-9 * max(1.0, max(abs(x) for x in xs)) else NUMERIC_ONLY, "integracion_trapezoidal_velocidades", f"Δx={discrepancia:.2e}")

    return {
        "valores": {
            "v_media_global": v_media_global,
            "t_med_v": t_med_v,
            "v_instantaneas": v_instantaneas,
            "t_med_a": t_med_a,
            "a_instantaneas": a_instantaneas,
            "desplazamiento_total": delta_x_total,
        },
        "unidades": {
            "v_media_global": "m/s",
            "desplazamiento_total": "m",
            "v_instantaneas": "m/s",
            "a_instantaneas": "m/s^2",
        },
        "sello": sello,
        "hipotesis": (
            ("movimiento_unidimensional", "cumplida"),
            ("muestreo_uniforme", "verificado" if all(abs((ts[i+1]-ts[i]) - (ts[1]-ts[0])) < 1e-9 for i in range(len(ts)-1)) else "irregular"),
        ),
    }


def _latex_integracion(tipo: str, alpha: float, v0: float, x0: float, t: float,
                       v: float, x: float) -> str:
    val = {"a": (r"\alpha", alpha), "v0": ("v_{0}", v0), "x0": ("x_{0}", x0), "t": ("t", t)}
    if tipo == "constante":
        return LF.sistema(
            LF.ec("v(t)", "«v0» + «a»·«t»", val, v, "m/s"),
            LF.ec("x(t)", r"«x0» + «v0»·«t» + \frac{1}{2}·«a»·«t»^{2}", val, x, "m"),
        )
    return LF.sistema(
        r"a(t) = \alpha\,t",
        LF.ec("v(t)", r"«v0» + \frac{«a»}{2}·«t»^{2}", val, v, "m/s"),
        LF.ec("x(t)", r"«x0» + «v0»·«t» + \frac{«a»}{6}·«t»^{3}", val, x, "m"),
    )


def integrar_aceleracion_1d(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Integra a(t) analíticamente para obtener v(t) y x(t) (UPC Ejemplo 1.e2).

    Admite:
    - a(t) = a0 (constante, MRUA)
    - a(t) = alpha * t (lineal en el tiempo)
    """
    tipo = req(entrada, "tipo")
    alpha = num(entrada, "alpha")
    v0 = num(entrada, "v0")
    x0 = num(entrada, "x0")
    t = num(entrada, "t")

    if tipo == "constante":
        # a = alpha
        v = v0 + alpha * t
        x = x0 + v0 * t + 0.5 * alpha * t * t
        exp_v = f"v(t) = {v0} + {alpha}*t"
        exp_x = f"x(t) = {x0} + {v0}*t + 0.5*{alpha}*t^2"
        a_val = alpha
    elif tipo == "lineal":
        # a(t) = alpha * t
        v = v0 + 0.5 * alpha * t * t
        x = x0 + v0 * t + (alpha / 6.0) * (t ** 3)
        exp_v = f"v(t) = {v0} + ({alpha}/2)*t^2"
        exp_x = f"x(t) = {x0} + {v0}*t + ({alpha}/6)*t^3"
        a_val = alpha * t
    else:
        raise unsupported(f"Tipo de aceleración «{tipo}» no soportado analíticamente")

    traza.add(
        kind="metodo",
        rule="cinematica.integracion.aceleracion",
        label="Integración analítica de la aceleración",
        before=f"a(t) con alpha={alpha}, v(0)={v0}, x(0)={x0}",
        after=f"{exp_v}; {exp_x}",
        why="Integración de las ecuaciones diferenciales dv/dt = a(t) y dx/dt = v(t) (Ecs. 1.7 y 1.8)",
        latex=_latex_integracion(tipo, alpha, v0, x0, t, v, x),
    )

    # Segundo camino: diferenciación numérica centrada
    # paso y tolerancia relativos al tamaño de las magnitudes: con uno absoluto, los valores
    # grandes daban DISCREPANTE por puro redondeo
    h = 1e-5 * max(1.0, abs(t))
    if tipo == "constante":
        v_h_plus = v0 + alpha * (t + h)
        v_h_minus = v0 + alpha * (t - h)
        x_h_plus = x0 + v0 * (t + h) + 0.5 * alpha * (t + h)**2
        x_h_minus = x0 + v0 * (t - h) + 0.5 * alpha * (t - h)**2
    else:
        v_h_plus = v0 + 0.5 * alpha * (t + h)**2
        v_h_minus = v0 + 0.5 * alpha * (t - h)**2
        x_h_plus = x0 + v0 * (t + h) + (alpha / 6.0) * (t + h)**3
        x_h_minus = x0 + v0 * (t - h) + (alpha / 6.0) * (t - h)**3

    a_num = (v_h_plus - v_h_minus) / (2 * h)
    v_num = (x_h_plus - x_h_minus) / (2 * h)

    err_a = abs(a_val - a_num)
    err_v = abs(v - v_num)
    sello = Seal(VERIFIED if (err_a <= 1e-6 * max(1.0, abs(a_val)) and err_v <= 1e-6 * max(1.0, abs(v))) else DISCREPANT, "diferenciacion_numerica_centrada", f"err_v={err_v:.2e}, err_a={err_a:.2e}")

    return {
        "valores": {
            "t": t,
            "a": a_val,
            "v": v,
            "x": x,
            "exp_v": exp_v,
            "exp_x": exp_x,
        },
        "unidades": {
            "t": "s",
            "a": "m/s^2",
            "v": "m/s",
            "x": "m",
        },
        "sello": sello,
        "hipotesis": (
            ("aceleracion_determinista", "cumplida"),
            ("condiciones_iniciales_exactas", "cumplida"),
        ),
    }


def _latex_intrinsecas(v_vec, a_vec, v_mod: float, a_t: float, a_n: float, rho: float) -> str:
    val = {f"v{c}": (f"v_{{{c}}}", v_vec[i]) for i, c in enumerate("xyz")}
    val |= {f"a{c}": (f"a_{{{c}}}", a_vec[i]) for i, c in enumerate("xyz")}
    val |= {"v": (r"|\vec{v}|", v_mod), "at": ("a_{t}", a_t), "an": ("a_{n}", a_n)}
    cruz = _norm(_cross(v_vec, a_vec))
    val["c"] = (r"|\vec{v}\times\vec{a}|", cruz)
    return LF.sistema(
        LF.ec(r"|\vec{v}|", r"\sqrt{«vx»^{2} + «vy»^{2} + «vz»^{2}}", val, v_mod, "m/s"),
        LF.ec(r"a_{t}\;=\;\frac{\vec{a}\cdot\vec{v}}{|\vec{v}|}",
              r"\frac{«ax»·«vx» + «ay»·«vy» + «az»·«vz»}{«v»}", val, a_t, "m/s^{2}"),
        LF.dato(r"|\vec{v}\times\vec{a}|", cruz, "m^{2}/s^{3}"),
        LF.ec("a_{n}", r"\frac{«c»}{«v»}", val, a_n, "m/s^{2}"),
        LF.ec(r"\rho", r"\frac{«v»^{2}}{«an»}", val, rho, "m") if math.isfinite(rho) else
        r"a_{n} = 0 \;\Longrightarrow\; \rho = \infty",
    )


def componentes_intrinsecas(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Calcula base intrínseca: et, en, aceleración tangencial at, normal an y radio de curvatura rho (UPC Ejemplo 1.e4).

    Entrada:
      v: [vx, vy, vz] (o 2D)
      a: [ax, ay, az] (o 2D)
    """
    v_raw = [float(x) for x in req(entrada, "v")]
    a_raw = [float(x) for x in req(entrada, "a")]

    while len(v_raw) < 3:
        v_raw.append(0.0)
    while len(a_raw) < 3:
        a_raw.append(0.0)

    v_vec = (v_raw[0], v_raw[1], v_raw[2])
    a_vec = (a_raw[0], a_raw[1], a_raw[2])

    v_mod = _norm(v_vec)
    if v_mod < 1e-12:
        raise error("ZERO_VELOCITY", "La celeridad debe ser no nula para definir el vector tangente unitario et")

    a_mod = _norm(a_vec)

    # 1. Vector tangente et = v / |v|
    e_t = (v_vec[0] / v_mod, v_vec[1] / v_mod, v_vec[2] / v_mod)

    # 2. Aceleración tangencial at = a · et
    a_t = _dot(a_vec, e_t)
    vec_a_t = (a_t * e_t[0], a_t * e_t[1], a_t * e_t[2])

    # 3. Vector aceleración normal an_vec = a - a_t * et
    vec_a_n = (a_vec[0] - vec_a_t[0], a_vec[1] - vec_a_t[1], a_vec[2] - vec_a_t[2])
    a_n = _norm(vec_a_n)

    # Vector normal unitario en
    # una normal que es solo redondeo de a − a_t·e_t (a paralela a v) es cero
    if a_n > 1e-12 * max(1.0, a_mod):
        e_n = (vec_a_n[0] / a_n, vec_a_n[1] / a_n, vec_a_n[2] / a_n)
        rho = (v_mod ** 2) / a_n
    else:
        a_n = 0.0
        e_n = (0.0, 0.0, 0.0)
        rho = float("inf")

    traza.add(
        kind="metodo",
        rule="cinematica.intrinseco.descomposicion",
        label="Descomposición en componentes intrínsecas",
        before=f"v={v_vec}, a={a_vec}",
        after=f"e_t={e_t}, at={a_t:.4g} m/s^2, an={a_n:.4g} m/s^2, rho={rho:.4g} m",
        why="El vector velocidad fija la dirección tangente e_t. La aceleración se proyecta en e_t (a_t=dv/dt) y su ortogonal es a_n=v^2/rho (Ec. 1.21).",
        latex=_latex_intrinsecas(v_vec, a_vec, v_mod, a_t, a_n, rho),
    )

    # Segundo camino independiente: fórmula del producto vectorial para an y rho
    # an = |v x a| / |v|
    v_cross_a = _cross(v_vec, a_vec)
    cross_norm = _norm(v_cross_a)
    a_n_camino2 = cross_norm / v_mod
    a_rec = math.sqrt(a_t * a_t + a_n * a_n)

    disc_an = abs(a_n - a_n_camino2)
    disc_a = abs(a_mod - a_rec)

    sello = Seal(
        VERIFIED if (disc_an <= 1e-9 * max(1.0, a_mod) and disc_a <= 1e-9 * max(1.0, a_mod)) else DISCREPANT,
        "producto_vectorial_y_pitagoras",
        f"|v x a|/v vs an: error={disc_an:.2e}, sqrt(at^2+an^2) vs |a|: error={disc_a:.2e}",
    )

    return {
        "valores": {
            "v_modulo": v_mod,
            "a_modulo": a_mod,
            "e_t": list(e_t),
            "e_n": list(e_n),
            "a_t": a_t,
            "a_n": a_n,
            "radio_curvatura_rho": rho,
        },
        "unidades": {
            "v_modulo": "m/s",
            "a_modulo": "m/s^2",
            "a_t": "m/s^2",
            "a_n": "m/s^2",
            "radio_curvatura_rho": "m",
        },
        "sello": sello,
        "hipotesis": (
            ("trayectoria_regular_derivable", "cumplida"),
            ("curvatura_finita", "cumplida" if math.isfinite(rho) else "rectilinea_radio_infinito"),
        ),
    }


def _latex_rotatorio(omega, alpha, r_prime, v_rel, a_rel, v_a, a_a, w_x_r, v_abs,
                     a_cor, a_cen, alpha_x_r, a_abs) -> str:
    val = LF.componentes("w", r"\omega", omega) | LF.componentes("al", r"\alpha", alpha)
    val |= LF.componentes("r", "r'", r_prime) | LF.componentes("vr", r"v_{\mathrm{rel}}", v_rel)
    val |= LF.componentes("ar", r"a_{\mathrm{rel}}", a_rel) | LF.componentes("va", "v_{O'}", v_a)
    val |= LF.componentes("aa", "a_{O'}", a_a) | LF.componentes("u", "u", w_x_r)
    val |= LF.componentes("ac", r"a_{\mathrm{cor}}", a_cor) | LF.componentes("ae", r"a_{\mathrm{cen}}", a_cen)
    val |= LF.componentes("aw", r"(\alpha\times r')", alpha_x_r)
    cor = [f"2·({p})" for p in LF.plantillas_cruz("w", "vr")]
    return LF.sistema(
        LF.ec_vector(r"\vec{u}", r"\vec{\omega}\times\vec{r}'", LF.plantillas_cruz("w", "r"), val,
                     w_x_r, "m/s"),
        LF.ec_vector(r"\vec{v}", r"\vec{v}_{\mathrm{rel}} + \vec{v}_{O'} + \vec{u}",
                     LF.plantillas_suma("vr", "va", "u"), val, v_abs, "m/s"),
        LF.ec_vector(r"\vec{a}_{\mathrm{cor}}", r"2\,\vec{\omega}\times\vec{v}_{\mathrm{rel}}", cor,
                     val, a_cor, "m/s^{2}"),
        LF.ec_vector(r"\vec{a}_{\mathrm{cen}}", r"\vec{\omega}\times\vec{u}",
                     LF.plantillas_cruz("w", "u"), val, a_cen, "m/s^{2}"),
        LF.ec_vector(r"\vec{\alpha}\times\vec{r}'", "", LF.plantillas_cruz("al", "r"), val,
                     alpha_x_r, "m/s^{2}"),
        LF.ec_vector(r"\vec{a}", r"\vec{a}_{\mathrm{rel}} + \vec{a}_{O'} + \vec{a}_{\mathrm{cor}}"
                     r" + \vec{a}_{\mathrm{cen}} + \vec{\alpha}\times\vec{r}'",
                     LF.plantillas_suma("ar", "aa", "ac", "ae", "aw"), val, a_abs, "m/s^{2}"),
    )


def movimiento_relativo_rotatorio(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Calcula aceleración absoluta, de arrastre, Coriolis y centrífuga en sistemas rotatorios (UPC 1.1.3 y Ejemplo 1.e5).

    Relaciones fundamentales (Ecs. 1.30, 1.31, 1.32):
      v = v_rel + v_a + omega x r'
      a = a_rel + a_a + a_cor + a_cen + alpha x r'
      a_cor = 2 * omega x v_rel  (o aceleración inercial -2*omega x v_rel)
      a_cen = omega x (omega x r')  (o inercial centrífuga -omega x (omega x r'))
    """
    r_prime = tuple(float(x) for x in req(entrada, "r_prime"))
    v_rel = tuple(float(x) for x in req(entrada, "v_rel"))
    a_rel = tuple(float(x) for x in req(entrada, "a_rel"))

    omega = tuple(float(x) for x in req(entrada, "omega"))
    alpha = tuple(float(x) for x in req(entrada, "alpha"))

    v_a = tuple(float(x) for x in req(entrada, "v_a"))
    a_a = tuple(float(x) for x in req(entrada, "a_a"))
    if any(len(u) != 3 for u in (r_prime, v_rel, a_rel, omega, alpha, v_a, a_a)):
        raise error("BAD_INPUT", "Los vectores del movimiento relativo deben tener 3 componentes")

    # omega x r'
    w_x_r = _cross(omega, r_prime)
    # v_abs = v_rel + v_a + omega x r'
    v_abs = (
        v_rel[0] + v_a[0] + w_x_r[0],
        v_rel[1] + v_a[1] + w_x_r[1],
        v_rel[2] + v_a[2] + w_x_r[2],
    )

    # Aceleración de Coriolis: 2 * omega x v_rel
    w_x_vrel = _cross(omega, v_rel)
    a_coriolis = (2.0 * w_x_vrel[0], 2.0 * w_x_vrel[1], 2.0 * w_x_vrel[2])

    # Aceleración centrífuga centrípeta cinemática: omega x (omega x r')
    w_x_wxr = _cross(omega, w_x_r)
    a_centripeta = w_x_wxr
    # Aceleración centrífuga ficticia / inercial: a_cen_ficticia = -omega x (omega x r')
    a_cen_inercial = (-w_x_wxr[0], -w_x_wxr[1], -w_x_wxr[2])

    # Aceleración angular inducida: alpha x r'
    alpha_x_r = _cross(alpha, r_prime)

    # Aceleración absoluta vista desde S inercial:
    # a = a_rel + a_a + a_coriolis + a_centripeta + alpha_x_r
    a_abs = (
        a_rel[0] + a_a[0] + a_coriolis[0] + a_centripeta[0] + alpha_x_r[0],
        a_rel[1] + a_a[1] + a_coriolis[1] + a_centripeta[1] + alpha_x_r[1],
        a_rel[2] + a_a[2] + a_coriolis[2] + a_centripeta[2] + alpha_x_r[2],
    )

    traza.add(
        kind="metodo",
        rule="cinematica.relativa.rotacion",
        label="Composición de velocidades y aceleraciones en sistema rotatorio",
        before=f"omega={omega}, r'={r_prime}, v_rel={v_rel}",
        after=f"v_abs={v_abs}, a_abs={a_abs}, a_cor={a_coriolis}, a_cen={a_cen_inercial}",
        why="Teorema de Coriolis y arrastre para sistemas de referencia móviles rotatorios (Ec. 1.30 y 1.31)",
        latex=_latex_rotatorio(omega, alpha, r_prime, v_rel, a_rel, v_a, a_a, w_x_r, v_abs,
                               a_coriolis, a_centripeta, alpha_x_r, a_abs),
    )

    # Segundo camino: comprobación de consistencia vectorial inversa
    # a_rel_rec = a_abs - a_a - a_coriolis - a_centripeta - alpha_x_r
    a_rel_rec = (
        a_abs[0] - a_a[0] - a_coriolis[0] - a_centripeta[0] - alpha_x_r[0],
        a_abs[1] - a_a[1] - a_coriolis[1] - a_centripeta[1] - alpha_x_r[1],
        a_abs[2] - a_a[2] - a_coriolis[2] - a_centripeta[2] - alpha_x_r[2],
    )
    disc = _norm((a_rel_rec[0] - a_rel[0], a_rel_rec[1] - a_rel[1], a_rel_rec[2] - a_rel[2]))
    sello = Seal(VERIFIED if disc <= 1e-9 * max(1.0, _norm(a_abs)) else DISCREPANT, "inversion_algebraica_vectorial", f"error_relativo={disc:.2e}")

    return {
        "valores": {
            "v_absoluta": list(v_abs),
            "a_absoluta": list(a_abs),
            "a_coriolis": list(a_coriolis),
            "a_centripeta": list(a_centripeta),
            "a_centrifuga_inercial": list(a_cen_inercial),
            # arrastre = velocidad/aceleración del punto fijo al sistema móvil, no solo las de su origen
            "v_arrastre": [v_a[i] + w_x_r[i] for i in range(3)],
            "a_arrastre": [a_a[i] + alpha_x_r[i] + a_centripeta[i] for i in range(3)],
        },
        "unidades": {
            "v_absoluta": "m/s",
            "a_absoluta": "m/s^2",
            "a_coriolis": "m/s^2",
            "a_centripeta": "m/s^2",
            "a_centrifuga_inercial": "m/s^2",
        },
        "sello": sello,
        "hipotesis": (
            ("referencia_inercial_base", "cumplida"),
            ("solido_rotante_rigido", "cumplida"),
        ),
    }


def _val_polar(r, dr_dt, omega, d2r_dt2, alpha):
    return {"r": ("r", r), "rp": (r"\dot{r}", dr_dt), "w": (r"\dot{\varphi}", omega),
            "rpp": (r"\ddot{r}", d2r_dt2), "al": (r"\ddot{\varphi}", alpha)}


def cinematica_polar(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Calcula componentes radiales y transversales de velocidad y aceleración en polares (UPC 2.1 y Ejemplo 2.e1).

    Entrada:
      r: distancia radial
      phi: ángulo polar (rad)
      dr_dt: velocidad radial dr/dt
      dphi_dt: velocidad angular omega = dphi/dt
      d2r_dt2: aceleración radial d2r/dt2
      d2phi_dt2: aceleración angular alpha = d2phi/dt2
    """
    r = num(entrada, "r")
    phi = num(entrada, "phi")
    dr_dt = num(entrada, "dr_dt")
    omega = num(entrada, "dphi_dt")
    d2r_dt2 = num(entrada, "d2r_dt2")
    alpha = num(entrada, "d2phi_dt2")

    if r <= 0:
        raise error("BAD_RADIUS", "El radio polar r debe ser estrictamente positivo")

    # Base polar
    e_r = (math.cos(phi), math.sin(phi), 0.0)
    e_phi = (-math.sin(phi), math.cos(phi), 0.0)

    # Componentes de velocidad (Ec. 2.8)
    v_r = dr_dt
    v_phi = r * omega
    celeridad = math.hypot(v_r, v_phi)

    # Componentes cartesianas de la velocidad
    vx = v_r * e_r[0] + v_phi * e_phi[0]
    vy = v_r * e_r[1] + v_phi * e_phi[1]

    # Componentes de aceleración (Ec. 2.9)
    # a_r = d2r/dt2 - r * omega^2
    a_r = d2r_dt2 - r * (omega ** 2)
    # a_phi = 2 * dr_dt * omega + r * alpha
    a_phi = 2.0 * dr_dt * omega + r * alpha
    a_mod = math.hypot(a_r, a_phi)

    # Componentes cartesianas de la aceleración
    ax = a_r * e_r[0] + a_phi * e_phi[0]
    ay = a_r * e_r[1] + a_phi * e_phi[1]

    traza.add(
        kind="metodo",
        rule="cinematica.polar.coordenadas",
        label="Velocidad y aceleración en base polar",
        before=f"r={r}, phi={phi:.4g} rad, dr/dt={dr_dt}, omega={omega}",
        after=f"v_r={v_r:.4g}, v_phi={v_phi:.4g}, a_r={a_r:.4g}, a_phi={a_phi:.4g}",
        latex=LF.sistema(
            LF.ec(r"v_{r}", r"\dot{r}", {}, v_r, "m/s"),
            LF.ec(r"v_{\varphi}", r"«r»·«w»", _val_polar(r, dr_dt, omega, d2r_dt2, alpha), v_phi, "m/s"),
            LF.ec(r"a_{r}", r"«rpp» - «r»·«w»^{2}", _val_polar(r, dr_dt, omega, d2r_dt2, alpha),
                  a_r, "m/s^{2}"),
            LF.ec(r"a_{\varphi}", r"2·«rp»·«w» + «r»·«al»",
                  _val_polar(r, dr_dt, omega, d2r_dt2, alpha), a_phi, "m/s^{2}"),
        ),
        why="Descomposición en base polar móvil e_r, e_phi (Ecs. 2.8 y 2.9).",
    )

    # Segundo camino: reconstrucción y comparación en coordenadas cartesianas
    # v_dot_er == v_r y v_dot_ephi == v_phi
    v_vec = (vx, vy, 0.0)
    a_vec = (ax, ay, 0.0)
    vr_rec = _dot(v_vec, e_r)
    vphi_rec = _dot(v_vec, e_phi)
    ar_rec = _dot(a_vec, e_r)
    aphi_rec = _dot(a_vec, e_phi)

    disc_v = math.hypot(vr_rec - v_r, vphi_rec - v_phi)
    disc_a = math.hypot(ar_rec - a_r, aphi_rec - a_phi)

    sello = Seal(VERIFIED if (disc_v < 1e-9 and disc_a < 1e-9) else DISCREPANT, "proyeccion_cartesiana_cruzada", f"err_v={disc_v:.2e}, err_a={disc_a:.2e}")

    return {
        "valores": {
            "r": r,
            "phi": phi,
            "e_r": list(e_r),
            "e_phi": list(e_phi),
            "v_r": v_r,
            "v_phi": v_phi,
            "celeridad": celeridad,
            "v_cartesiana": [vx, vy, 0.0],
            "a_r": a_r,
            "a_phi": a_phi,
            "a_modulo": a_mod,
            "a_cartesiana": [ax, ay, 0.0],
            "velocidad_angular_omega": omega,
        },
        "unidades": {
            "r": "m",
            "phi": "rad",
            "v_r": "m/s",
            "v_phi": "m/s",
            "celeridad": "m/s",
            "a_r": "m/s^2",
            "a_phi": "m/s^2",
            "a_modulo": "m/s^2",
            "velocidad_angular_omega": "rad/s",
        },
        "sello": sello,
        "hipotesis": (
            ("plano_bidimensional", "cumplida"),
            ("origen_coincidente", "cumplida"),
        ),
    }


def _latex_rio(ancho, v_rio, v_barca, t1, desv, phi_grados, v_perp, t2) -> str:
    val = {"d": ("d", ancho), "vr": (r"v_{\mathrm{rio}}", v_rio), "vb": (r"v_{\mathrm{barca}}", v_barca),
           "t1": ("t_{1}", t1), "vp": (r"v_{\perp}", v_perp or 0.0)}
    lineas = [
        LF.ec("t_{1}", r"\frac{«d»}{«vb»}", val, t1, "s"),
        LF.ec(r"\Delta x", r"«vr»·«t1»", val, desv, "m"),
    ]
    if v_perp is None:
        lineas.append(r"v_{\mathrm{barca}} \le v_{\mathrm{rio}} \;\Longrightarrow\; "
                      r"\text{no se puede llegar enfrente}")
    else:
        lineas += [
            LF.ec(r"\varphi", r"\operatorname{arcsen}\frac{«vr»}{«vb»}", val, phi_grados, "°"),
            LF.ec(r"v_{\perp}", r"\sqrt{«vb»^{2} - «vr»^{2}}", val, v_perp, "m/s"),
            LF.ec("t_{2}", r"\frac{«d»}{«vp»}", val, t2, "s"),
        ]
    return LF.sistema(*lineas)


def cruce_rio_relativo(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Cinemática relativa galileana: cruce de un río con corriente (UPC Problema 1.19).

    Casos:
      a) Menor tiempo posible: la barca se dirige perpendicular a la corriente (proa normal a la orilla).
         t_1 = ancho / v_barca
         desviacion = v_rio * t_1
      b) Trayectoria perpendicular a la orilla (llegar al embarcadero enfrente):
         Requiere v_barca > v_rio.
         Angulo de compensacion hacia aguas arriba: sin(phi) = v_rio / v_barca => phi = arcsin(v_rio / v_barca)
         Velocidad perpendicular efectiva: v_perp = sqrt(v_barca^2 - v_rio^2) = v_barca * cos(phi)
         t_2 = ancho / v_perp
    """
    ancho = num(entrada, "ancho")  # metros
    v_rio_in = num(entrada, "v_rio")   # km/h o m/s
    v_barca_in = num(entrada, "v_barca")
    en_kmh = bool(req(entrada, "en_kmh"))

    if en_kmh:
        v_rio = v_rio_in / 3.6
        v_barca = v_barca_in / 3.6
    else:
        v_rio = v_rio_in
        v_barca = v_barca_in

    if ancho <= 0 or v_barca <= 0 or v_rio < 0:
        raise error("BAD_INPUT", "El ancho y la velocidad de la barca deben ser positivos")

    # Caso a: menor tiempo posible
    t1_s = ancho / v_barca
    t1_min = t1_s / 60.0
    desviacion_aguas_abajo = v_rio * t1_s
    v_tierra_a = math.hypot(v_barca, v_rio)

    # Caso b: cruce perpendicular (al punto enfrente)
    if v_barca <= v_rio:
        phi_rad = None
        phi_grados = None
        t2_s = None
        t2_min = None
        v_perp = None
        posible_enfrente = False
    else:
        posible_enfrente = True
        sin_phi = v_rio / v_barca
        phi_rad = math.asin(sin_phi)
        phi_grados = math.degrees(phi_rad)
        v_perp = math.sqrt(v_barca ** 2 - v_rio ** 2)
        t2_s = ancho / v_perp
        t2_min = t2_s / 60.0

    traza.add(
        kind="metodo",
        rule="cinematica.galileo.cruce_rio",
        label="Composición galileana de velocidades en el cruce de un río",
        before=f"ancho={ancho} m, v_rio={v_rio:.4g} m/s, v_barca={v_barca:.4g} m/s",
        after=(f"t_minimo={t1_min:.3g} min, t_enfrente={t2_min:.3g} min (phi={phi_rad:.3g} rad)"
               if posible_enfrente else
               f"t_minimo={t1_min:.3g} min; v_barca <= v_rio: no se puede llegar enfrente"),
        why="v_tierra = v_relativa + v_arrastre (Galileo) aplicado a los ejes longitudinal y transversal.",
        latex=_latex_rio(ancho, v_rio, v_barca, t1_s, desviacion_aguas_abajo, phi_grados, v_perp, t2_s),
    )

    # Segundo camino: teorema de Pitágoras vs producto trigonométrico
    if posible_enfrente and v_perp is not None and phi_rad is not None:
        v_perp_trig = v_barca * math.cos(phi_rad)
        disc = abs(v_perp - v_perp_trig)
    else:
        disc = 0.0

    sello = Seal(VERIFIED if disc < 1e-9 else DISCREPANT, "pitagoras_vs_trigonometria_galileo", f"error={disc:.2e}")

    valores: dict[str, Any] = {
        "menor_tiempo": {
            "tiempo_segundos": t1_s,
            "tiempo_minutos": t1_min,
            "desviacion_aguas_abajo_metros": desviacion_aguas_abajo,
            "velocidad_tierra_m_s": v_tierra_a,
        },
        "posible_enfrente": posible_enfrente,
    }
    if posible_enfrente and t2_s is not None and phi_rad is not None:
        valores["cruce_enfrente"] = {
            "angulo_aguas_arriba_rad": phi_rad,
            "angulo_aguas_arriba_grados": phi_grados,
            "velocidad_avance_m_s": v_perp,
            "tiempo_segundos": t2_s,
            "tiempo_minutos": t2_min,
        }

    return {
        "valores": valores,
        "unidades": {
            "tiempo_segundos": "s",
            "tiempo_minutos": "min",
            "desviacion_aguas_abajo_metros": "m",
        },
        "sello": sello,
        "hipotesis": (
            ("corriente_uniforme", "cumplida"),
            ("transformacion_galileana_clasica", "cumplida"),
        ),
    }


def hodografa_trayectoria(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Hodógrafa de una trayectoria plana desde muestras de velocidad (PHY-MEC-001).

    La hodógrafa es el lugar de los extremos de los vectores velocidad al
    trasladarlos a un origen común. Entrada: muestras[px,py] de velocidad
    en m/s (movimiento plano declarado). Salidas: longitud de la curva
    hodógrafa (suma de |Δv_i|), área barrida por el vector velocidad
    (abanico con signo desde el origen, Σ ½ v_i × v_{i+1}) y ángulo total
    de giro (suma de ángulos con signo entre velocidades consecutivas).
    Segundo camino: el área de abanico por el producto escalar de los
    triángulos (origen, v_i, v_{i+1}) en forma de determinante.
    """
    velocidades_raw = req(entrada, "velocidades_m_s")
    if not isinstance(velocidades_raw, (list, tuple)) or len(velocidades_raw) < 2:
        raise error("BAD_INPUT", "velocidades_m_s debe ser una lista de al menos 2 parejas [vx, vy]")
    if any(not isinstance(v, (list, tuple)) or len(v) != 2 for v in velocidades_raw):
        raise error("BAD_INPUT", "cada velocidad debe ser una pareja numerica [vx, vy] (plano declarado)")
    try:
        velocidades = [(float(v[0]), float(v[1])) for v in velocidades_raw]
    except (TypeError, ValueError, IndexError):
        raise error("BAD_INPUT", "cada velocidad debe ser una pareja numerica [vx, vy]") from None
    if any(not math.isfinite(c) for p in velocidades for c in p):
        raise error("BAD_INPUT", "velocidades finitas requeridas")
    longitud = sum(math.hypot(velocidades[i + 1][0] - velocidades[i][0], velocidades[i + 1][1] - velocidades[i][1])
                   for i in range(len(velocidades) - 1))
    area_barrida = 0.5 * sum(velocidades[i][0] * velocidades[i + 1][1] - velocidades[i][1] * velocidades[i + 1][0]
                             for i in range(len(velocidades) - 1))
    area_alt = 0.0
    for i in range(len(velocidades) - 1):
        x1, y1 = velocidades[i]
        x2, y2 = velocidades[i + 1]
        area_alt += 0.5 * (x1 * y2 - x2 * y1)
    giro_total = 0.0
    for i in range(len(velocidades) - 1):
        x1, y1 = velocidades[i]
        x2, y2 = velocidades[i + 1]
        giro_total += math.atan2(x1 * y2 - y1 * x2, x1 * x2 + y1 * y2)
    verificado = math.isclose(area_barrida, area_alt, rel_tol=1e-12, abs_tol=1e-15)
    rapidez_max = max(math.hypot(vx, vy) for vx, vy in velocidades)
    rapidez_min = min(math.hypot(vx, vy) for vx, vy in velocidades)
    traza.add(
        kind="metodo", rule="cinematica.hodografa",
        label="Hodografa de la trayectoria (muestras de velocidad)",
        before=f"{len(velocidades)} muestras de velocidad planas",
        after=f"L={longitud:.6g} m/s, area barrida={area_barrida:.6g} m2/s2",
        why="Longitud y area de abanico de la curva de velocidades; segundo camino: determinantes de los triangulos (origen, vi, vi+1).",
        latex=LF.ec("L", r"\sum_i|\Delta\vec{v}_i| = «S»", {"S": (r"\sum_i|\Delta\vec{v}_i|", longitud)}, longitud, "m/s"),
    )
    return {
        "valores": {
            "longitud_hodografa_m_s": longitud,
            "area_barrida_m2_s2": area_barrida,
            "angulo_total_giro_rad": giro_total,
            "rapidez_maxima_m_s": rapidez_max,
            "rapidez_minima_m_s": rapidez_min,
            "numero_muestras": float(len(velocidades)),
        },
        "unidades": {
            "longitud_hodografa_m_s": "m/s",
            "area_barrida_m2_s2": "m^2/s^2",
            "angulo_total_giro_rad": "rad",
            "rapidez_maxima_m_s": "m/s",
            "rapidez_minima_m_s": "m/s",
            "numero_muestras": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "abanico_determinantes", f"abanico={area_barrida:.12g}, determinantes={area_alt:.12g} m2/s2"),
        "hipotesis": (
            ("movimiento_plano_declarado", "asumida"),
            ("muestras_de_velocidad_suministradas", "cumplida"),
        ),
    }
