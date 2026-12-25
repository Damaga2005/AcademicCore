# SPDX-License-Identifier: MIT
"""Mecanica de potencial, equilibrios, escape y oscilacion, en el bloque escindido de ``fisica.py`` (§17).

Spec: MATH_LAB ML-22, §4.19 física auxiliar (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``fisica.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: equilibrios, oscilacion, potencial_2d, retrato.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab.fisica_base import (
    _Q,
    _coinciden,
    _error,
    _f,
    _no,
    _poli_texto,
    _SinRetroceso,
)
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


def _potencial(d: dict):
    """Devuelve (U, Up, Upp, texto) como funciones float + descripción."""
    tipo = d.get("tipo", "poli")
    if tipo == "poli":
        c = [_f(v) for v in d.get("coef", [0, 0, 1])]
        U = lambda x: sum(ci * x ** i for i, ci in enumerate(c))
        Up = lambda x: sum(i * ci * x ** (i - 1) for i, ci in enumerate(c) if i)
        Upp = lambda x: sum(i * (i - 1) * ci * x ** (i - 2)
                            for i, ci in enumerate(c) if i > 1)
        return U, Up, Upp, f"U = {_poli_texto(c)}"
    if tipo == "cos":
        U0, a = _f(d.get("U0", 1)), _f(d.get("a", 1))
        sgn = _f(d.get("signo", -1))
        if sgn not in (1.0, -1.0):
            raise _error("BAD_INPUT", "signo +1 (1+cos) o −1 (1−cos)")
        if not a > 0:
            raise _error("BAD_INPUT", "periodo a > 0")
        k = 2 * math.pi / a
        U = lambda x: U0 / 2 * (1 + sgn * math.cos(k * x))
        Up = lambda x: -U0 / 2 * sgn * k * math.sin(k * x)
        Upp = lambda x: -U0 / 2 * sgn * k * k * math.cos(k * x)
        return U, Up, Upp, f"U = U₀/2·(1{'+' if sgn > 0 else '−'}cos(2πx/{a}))"
    if tipo == "fuerza":
        # F(x) polinómica dada: U(x) = −∫F con U(0) = 0 (referencia declarada)
        c = [_f(v) for v in d.get("coef", [0, 1])]
        U = lambda x: -sum(ci * x ** (i + 1) / (i + 1) for i, ci in enumerate(c))
        Up = lambda x: -sum(ci * x ** i for i, ci in enumerate(c))
        Upp = lambda x: -sum(i * ci * x ** (i - 1) for i, ci in enumerate(c) if i)
        return U, Up, Upp, "U = −∫F dx (U(0) = 0)"
    if tipo == "tabla":
        # U por puntos (figura como datos, §7): interpolación lineal honesta
        pts = sorted((_f(x), _f(u)) for x, u in d.get("puntos", []))
        if len(pts) < 2:
            raise _error("BAD_INPUT", "tabla con al menos dos puntos")
        xs = [p[0] for p in pts]

        def U(x):
            if not (xs[0] <= x <= xs[-1]):
                raise _error("BAD_INPUT", f"x = {x} fuera de la tabla")
            for (a, ua), (b, ub) in zip(pts, pts[1:]):
                if a <= x <= b:
                    return ua + (ub - ua) * (x - a) / (b - a) if b > a else ua
            return pts[-1][1]

        h = (xs[-1] - xs[0]) / 1000 or 1e-6

        def Up(x):
            return (U(min(x + h, xs[-1])) - U(max(x - h, xs[0]))) / (
                min(x + h, xs[-1]) - max(x - h, xs[0]))

        def Upp(x):
            return (Up(min(x + h, xs[-1])) - Up(max(x - h, xs[0]))) / (
                min(x + h, xs[-1]) - max(x - h, xs[0]))
        return U, Up, Upp, f"U tabular ({len(pts)} puntos, tramos rectos)"
    if tipo == "expr":
        # U como texto (p. ej. racional): U exacta por evaluador, derivadas
        # numéricas con aviso (no hay forma cerrada declarada)
        from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
        from academic_core.domain.circuits.mathlab import mvexpr_parser

        var = str(d.get("var", "x"))
        try:
            e = mvexpr_parser.parse(str(d.get("expr", "x^2")))
        except Exception as exc:  # noqa: BLE001
            raise _error("BAD_INPUT", f"no se lee U: {exc}") from None

        def U(x):
            v = mvexpr_evaluacion_especiales.valor_real(e, {var: float(x)})
            if v is None:
                raise _no(f"U no evaluable en x = {x}")
            return float(v.real if isinstance(v, complex) else v)

        h = 1e-7

        def Up(x):
            return (U(x + h) - U(x - h)) / (2 * h)

        def Upp(x):
            return (U(x + h) - 2 * U(x) + U(x - h)) / (h * h)
        return U, Up, Upp, f"U = {d.get('expr', 'x^2')} (derivadas numéricas)"
    raise _error("BAD_INPUT", "potencial poli, cos, fuerza, tabla o expr")


def _es_aprox(d: dict) -> bool:
    return d.get("tipo") in ("tabla", "expr")


def equilibrios(d: dict, x0=-10.0, x1=10.0, trace: Trace | None = None) -> dict:
    """Equilibrios U′ = 0 por barrido + bisección, con estabilidad por U″."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.eq", "U′ = 0 por barrido de signo + bisección; U″ decide",
                 why="el equilibrio es un cero de la fuerza y su estabilidad "
                     "el signo de U″: buscar el cero y mirar la curvatura "
                     "(§4.19, fila 1)")
    U, Up, Upp, txt = _potencial(d)
    x0, x1 = _f(x0), _f(x1)
    if not x1 > x0:
        raise _error("BAD_INPUT", "intervalo vacío")
    if d.get("tipo") == "tabla":
        pts = sorted(_f(x) for x, _ in d.get("puntos", []))
        x0, x1 = max(x0, pts[0]), min(x1, pts[-1])
        trace.aviso("sen.eq_tabla",
                    "U tabular: posiciones aproximadas (tramos rectos) y "
                    "equilibrios en codos no resueltos")
    if _es_aprox(d):
        trace.aviso("sen.eq_aprox", "derivadas numéricas: el cero es aproximado")
    trace.hipotesis("sen.eq_fuerza", "fuerza conservativa 1D (E conservada)", "cumple")
    n = 4000
    xs = [x0 + (x1 - x0) * i / n for i in range(n + 1)]
    cand = []
    for i in range(n):
        a, b = xs[i], xs[i + 1]
        fa, fb = Up(a), Up(b)
        if fa == 0:
            cand.append(a)
        if fa * fb < 0:
            for _ in range(60):
                m = (a + b) / 2
                if Up(a) * Up(m) <= 0:
                    b = m
                else:
                    a = m
            cand.append((a + b) / 2)
    pts = []
    for c in cand:
        if not any(abs(c - p) < 1e-9 * max(1.0, abs(c)) for p in pts):
            pts.append(c)
    eqs = []
    for p in pts:
        s = Upp(p)
        est = "estable" if s > 0 else "inestable"
        if abs(s) < 1e-9:                        # U″ = 0: decide el signo de U′ a cada lado, sin llegar al equilibrio de al lado
            h = min([1e-2 * max(1.0, abs(p)), *(abs(o - p) / 4 for o in pts if o != p)])
            izq, der = Up(p - h), Up(p + h)
            est = ("estable" if izq < 0 < der else "inestable" if izq > 0 > der
                   else "no es máximo ni mínimo" if izq * der > 0 else "indiferente")
            trace.aviso("sen.eq_plano", f"x = {p:.6g}: U″ = 0 no decide; U′ vale {izq:.3g} a la izquierda y {der:.3g} a la derecha: {est}")
        eqs.append({"x": p, "U": U(p), "U2": s, "estabilidad": est})
    # segundo camino: la fuerza −U′ se anula en cada equilibrio, medida con
    # diferencias centrales de U (no con U′, que es con lo que se buscó)
    if not _es_aprox(d) and d.get("tipo") != "tabla":
        for q in eqs:
            hh = 1e-5 * max(1.0, abs(q["x"]))
            Fd = -(U(q["x"] + hh) - U(q["x"] - hh)) / (2 * hh)
            escala = max(1.0, abs(U(q["x"] + hh)) / hh)
            if abs(Fd) > 1e-5 * escala:
                raise _error("DISCREPANT", f"x = {q['x']:.6g}: −U′ = {Fd:.3g} ≠ 0")
    trace.verificacion("sen.eq_fuerza_cero",
                       f"{len(eqs)} equilibrios con |U′| < 1e−9 en {txt}")
    return {"equilibrios": eqs, "descripcion": txt}


def _asintota_escape(U, direcciones, declarada):
    """U∞ finita y verificada en las direcciones sin retroceso.

    Devuelve ``(U∞, origen)`` o ``None`` cuando no puede afirmarse: la U sigue
    creciendo, no converge (oscila) o la declaración del llamador no se sostiene
    con los muestreos. Nunca se inventa un valor (§5.4, fail closed).
    """
    escalas = (1e6, 1e7, 1e8, 1e9)
    # fracciones inexactas: rompen la fase de un coseno, que de otro modo
    # parecería converger si solo se muestrearan enteros
    fracciones = (0.137, 0.618, 0.314, 0.927)
    tol = 1e-8

    def muestras(signo):
        vals = []
        for R in escalas:
            for fr in fracciones:
                try:
                    v = U(signo * (R + fr))
                except (ValidationError, UnsupportedError, OverflowError,
                        ZeroDivisionError, ValueError):
                    return None
                if isinstance(v, complex):
                    if abs(v.imag) > 1e-12 * max(1.0, abs(v.real)):
                        return None
                    v = v.real
                if v is None or not math.isfinite(v):
                    return None
                vals.append(float(v))
        return vals

    barrido = [muestras(dx) for dx in direcciones]
    if any(v is None for v in barrido):
        return None
    if declarada is not None:
        escala = max(1.0, abs(declarada))
        for vals in barrido:
            if max(abs(v - declarada) for v in vals) > tol * escala:
                return None
        return declarada, "declarada y verificada por muestreo"
    comun, escala_comun = None, 1.0
    for vals in barrido:
        lo, hi = min(vals), max(vals)
        escala = max(1.0, abs(lo), abs(hi))
        if hi - lo > tol * escala:
            return None
        if comun is None:
            comun, escala_comun = vals[-1], escala
        elif abs(vals[-1] - comun) > tol * max(escala, escala_comun):
            return None
        else:
            escala_comun = max(escala_comun, escala)
    return comun, "inferida por convergencia numérica verificada"


def _resultado_escape(d, U, E, m, q0, vmax, w, trace, direcciones):
    """Escape explícito cuando E > U∞: T no está definida, pero v∞ sí."""
    declarada = d.get("U_inf")
    U_declarada = None
    if declarada is not None:
        U_declarada = _f(declarada)
        if not math.isfinite(U_declarada):
            raise _no("sin retroceso: E escapa (no hay confinamiento); U∞ no finita")
    asintota = _asintota_escape(U, direcciones, U_declarada)
    if asintota is None:
        raise _no("sin retroceso: E escapa (no hay confinamiento)")
    Uinf, origen = asintota
    # E exactamente en U∞ (o dentro del ruido del muestreo) no da v∞: se dice.
    margen = 0.0 if U_declarada is not None else 1e-9 * max(1.0, abs(E), abs(Uinf))
    if not E - Uinf > margen:
        raise _no("sin retroceso: E escapa (no hay confinamiento)")
    vinf = math.sqrt(2 * (E - Uinf) / m)
    # guarda interno (§5.3): la energía que pidió el usuario debe cerrar
    _coinciden("energía de escape E = U∞ + ½mv∞²", E,
               Uinf + 0.5 * m * vinf * vinf, 1e-9)
    try:
        rad = Fraction(2) * (_Q(E) - _Q(Uinf)) / _Q(m)
        if rad > 0 and len(str(rad)) <= 80:
            rn, rd = math.isqrt(rad.numerator), math.isqrt(rad.denominator)
            vinf_exacto = (str(Fraction(rn, rd))
                           if rn * rn == rad.numerator and rd * rd == rad.denominator
                           else f"sqrt({rad})")
        else:
            vinf_exacto = None
    except (ValueError, ZeroDivisionError):
        vinf_exacto = None
    precision = (f"v∞ = {vinf:.12g} m/s (float, ~15 cifras); U∞ {origen}; "
                 "muestreo verificado a 1e−8 relativo")
    trace.aviso(
        "sen.osc_escape",
        "no hay órbita cerrada: E > U∞; el periodo no está definido (T = ∞) "
        "y este resultado es de escape, no de oscilación",
        after=f"U∞ = {Uinf:.6g}; v∞ = {vinf:.6g} m/s; "
              f"v∞² = 2(E−U∞)/m con m = {m:.6g}",
        why="sin retroceso la trayectoria es abierta: pedir T no tiene sentido; "
            "se declara el resultado de escape con v∞ y se comprueba "
            "E = U∞ + ½mv∞²",
    )
    return {
        "tipo": "escape",
        "confinado": False,
        "periodo": None,
        "motivo_periodo": "no hay órbita cerrada (E > U∞): T = ∞; no es una oscilación",
        "U_inf": Uinf,
        "v_inf": vinf,
        "v_inf2": 2 * (E - Uinf) / m,
        "v_inf_exacto": vinf_exacto,
        "precision": precision,
        "origen_U_inf": origen,
        "E": E,
        "m": m,
        "direcciones_sin_retroceso": direcciones,
        # cantidades locales junto al mínimo: siguen siendo válidas, pero no
        # describen la órbita abierta. Se conservan para la calculadora §8.2.
        "omega": w,
        "v_max": vmax,
        "T": math.inf,
        "T_armonico": 2 * math.pi / w if w else math.inf,
        "x_eq": q0["x"],
        "Umin": q0["U"],
    }


def oscilacion(d: dict, E, x_eq=None, trace: Trace | None = None) -> dict:
    """Desde un mínimo: v_max, ω armónica, rango de E y periodo exacto.

    T = 2∫dx/√(2(E−U)/m) con sustitución sen² en los retrocesos; la armónica
    T₀ = 2π/ω se compara.
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.osc",
                 "Taylor de grado 2 para ω; cuadratura con sen² para el "
                 "periodo exacto (la impropia en el retroceso se regulariza)",
                 why="la armónica aproxima y la cuadratura mide: compararlas "
                     "dice cuánto vale la aproximación (§4.19, fila 1)")
    U, Up, Upp, _txt = _potencial(d)
    m = _f(d.get("m", 1))
    if not m > 0:
        raise _error("BAD_INPUT", "m > 0")
    E = _f(E)
    eqs = equilibrios(d, trace=Trace())["equilibrios"]
    mins = [q for q in eqs if q["estabilidad"] == "estable"]
    if not mins:
        raise _no("sin mínimos estables en el intervalo: no hay oscilación")
    q0 = min(mins, key=lambda q: (abs(q["x"] - _f(x_eq if x_eq is not None else 0)),
                                  q["U"]))
    if x_eq is not None and abs(q0["x"] - _f(x_eq)) > 1e-6:
        trace.aviso("sen.osc_otro_minimo",
                    f"se usa el mínimo en x = {q0['x']:.6g}")
    Umin = q0["U"]
    if not E > Umin:
        raise _error("BAD_INPUT", f"E = {E} no supera el mínimo {Umin:.6g}")
    trace.hipotesis("sen.osc_energia", f"E = {E} > U_min = {Umin:.6g}", "cumple")
    w = math.sqrt(q0["U2"] / m) if q0["U2"] > 1e-9 else 0.0       # en x⁴ no hay aproximación armónica
    vmax = math.sqrt(2 * (E - Umin) / m)
    # retrocesos por bisección a cada lado del mínimo
    def retroceso(xi, dx):
        paso = dx / 100
        a, b = xi, xi + paso
        for _ in range(100000):
            if U(b) >= E:
                break
            b += paso
        else:
            raise _SinRetroceso(dx)
        for _ in range(80):
            m_ = (a + b) / 2
            if U(m_) <= E:
                a = m_
            else:
                b = m_
        return (a + b) / 2
    _retrocesos = {}
    for _dx in (-1.0, 1.0):
        try:
            _retrocesos[_dx] = retroceso(q0["x"], _dx)
        except _SinRetroceso:
            _retrocesos[_dx] = None
    if any(v is None for v in _retrocesos.values()):
        return _resultado_escape(
            d, U, E, m, q0, vmax, w, trace,
            [dx for dx in (-1.0, 1.0) if _retrocesos[dx] is None])
    x1, x2 = _retrocesos[-1.0], _retrocesos[1.0]
    # barrera interior a la altura de E (homoclínica): T infinito, se dice.
    # Se busca un máximo interior (U′ de + a −), no la subida en los retrocesos.
    _nbar, _prev, _hay_max = 2000, None, False
    for _k in range(5, _nbar - 4):
        _s = Up(x1 + (x2 - x1) * _k / _nbar)
        if _prev is not None and _prev > 0 and _s <= 0:
            _a, _b = (x1 + (x2 - x1) * (_k - 1) / _nbar,
                      x1 + (x2 - x1) * _k / _nbar)
            for _ in range(60):
                _m = (_a + _b) / 2
                if Up(_a) * Up(_m) <= 0:
                    _b = _m
                else:
                    _a = _m
            if U((_a + _b) / 2) >= E - 1e-9 * max(1.0, abs(E)):
                _hay_max = True
                break
        _prev = _s
    if _hay_max:
        raise _no("E a la altura de una barrera interior: el periodo es infinito "
                  "(homoclínica); vmax y alcance sí valen")
    # cuadratura con x = x1 + (x2−x1)·sen²θ (regular en ambos extremos)
    N = 4000
    L = x2 - x1
    T = 0.0
    for k in range(N):
        th = (k + 0.5) * (math.pi / 2) / N
        x = x1 + L * math.sin(th) ** 2
        den = E - U(x)
        if den <= 0:
            continue
        T += 2 * L * math.sin(th) * math.cos(th) / math.sqrt(2 * (E - U(x)) / m)
    T *= 2 * (math.pi / 2) / N
    T0 = 2 * math.pi / w if w else math.inf
    # segundo camino: RK4 de m·x″ = −U′ y medida del periodo
    Trk = _rk4_periodo(U, Up, m, x1, T)
    if abs(Trk - T) > 1e-3 * max(1.0, T):
        raise _error("DISCREPANT", f"cuadratura {T:.6g} frente a RK4 {Trk:.6g}")
    trace.verificacion("sen.osc_rk4",
                       f"T = {T:.6g} s = RK4; " + (f"armónica T₀ = {T0:.6g} s; " if w else "sin aproximación armónica (U″ = 0); ") +
                       f"v_max = {vmax:.6g} m/s")
    return {"omega": w, "v_max": vmax, "T": T, "T_armonico": T0,
            "x1": x1, "x2": x2, "Umin": Umin}


def _rk4_periodo(U, Up, m, x1, T_est) -> float:
    dt = T_est / 20000
    x, v, t, prev_v = x1, 0.0, 0.0, 0.0
    for _ in range(40000):
        a1 = -Up(x) / m
        k1x, k1v = v, a1
        a2 = -Up(x + k1x * dt / 2) / m
        k2x, k2v = v + k1v * dt / 2, a2
        a3 = -Up(x + k2x * dt / 2) / m
        k3x, k3v = v + k2v * dt / 2, a3
        a4 = -Up(x + k3x * dt) / m
        x += dt * (k1x + 2 * k2x + 2 * k3x + (v + k3v * dt)) / 6
        v += dt * (k1v + 2 * k2v + 2 * k3v + a4) / 6
        t += dt
        # medio periodo: v cambia de + a − en el retroceso derecho
        if prev_v > 0 and v <= 0 and t > T_est / 4:
            return 2 * t
        prev_v = v
    raise _error("DISCREPANT", "RK4 no llegó al otro retroceso")


def _limpia(e) -> str:
    """Una componente de la fuerza, con los productos por 1 y los 0 fuera."""
    from academic_core.domain.circuits.mathlab import limites_pliega_tasas
    from academic_core.domain.circuits.mathlab import mvexpr_presentacion
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as PM
    from academic_core.errors import AcademicCoreError

    try:
        p = PM.as_poly(e)
        if not PM.atoms_of(p):
            return mvexpr_presentacion.pretty(PM.to_expr(p))
    except AcademicCoreError:
        pass
    return mvexpr_presentacion.pretty(limites_pliega_tasas._limpio(e))


def potencial_2d(U_texto: str, A, B, trace: Trace | None = None) -> dict:
    """Campo conservativo 2D: F = −gradU, trabajo A→B por dos caminos y −ΔU.

    La conservatividad se comprueba en 3 puntos (mixtas iguales); el trabajo
    por el segmento y por la esquina, más −ΔU en los extremos.
    """
    from academic_core.domain.circuits.mathlab import derive_mv as DM
    from academic_core.domain.circuits.mathlab import expresiones_ast
    from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
    from academic_core.domain.circuits.mathlab import mvexpr_parser

    trace = trace if trace is not None else Trace()
    trace.metodo("sen.pot2d", "F = −gradU; W por dos caminos distintos y −ΔU",
                 why="si las mixtas coinciden, el trabajo no depende del "
                     "camino: tres cómputos que deben coincidir (§4.19)")
    try:
        U = mvexpr_parser.parse(str(U_texto))
    except Exception as exc:  # noqa: BLE001
        raise _error("BAD_INPUT", f"no se lee U: {exc}") from None
    Ax, Ay, Bx, By = (_f(v) for v in (A[0], A[1], B[0], B[1]))
    Fx = DM.differentiate(expresiones_ast.Neg(U), "x")
    Fy = DM.differentiate(expresiones_ast.Neg(U), "y")

    def num(e, x, y):
        v = mvexpr_evaluacion_especiales.valor_real(e, {"x": float(x), "y": float(y)})
        if v is None:
            raise _no("U o F no evaluable en el camino")
        return float(v.real if isinstance(v, complex) else v)

    for px, py in ((Ax, Ay), ((Ax + Bx) / 2, (Ay + By) / 2), (Bx, By)):
        mix = (num(DM.differentiate(Fx, "y"), px, py)
               - num(DM.differentiate(Fy, "x"), px, py))
        if abs(mix) > 1e-9 * (1 + abs(num(Fx, px, py)) + abs(num(Fy, px, py))):
            raise _no("mixtas distintas: no conservativo (se dice)")
    trace.hipotesis("sen.pot2d_cons", "∂Fx/∂y = ∂Fy/∂x en el camino", "cumple")

    def W_seg(P, Q, n=2000):
        s = 0.0
        for k in range(n):
            t0, t1 = k / n, (k + 1) / n
            tm = (t0 + t1) / 2
            x = P[0] + (Q[0] - P[0]) * tm
            y = P[1] + (Q[1] - P[1]) * tm
            s += num(Fx, x, y) * (Q[0] - P[0]) + num(Fy, x, y) * (Q[1] - P[1])
        return s / n

    W1 = W_seg((Ax, Ay), (Bx, By))
    W2 = W_seg((Ax, Ay), (Bx, Ay)) + W_seg((Bx, Ay), (Bx, By))
    W3 = -(num(U, Bx, By) - num(U, Ax, Ay))
    for w, nombre in ((W2, "esquina"), (W3, "−ΔU")):
        if abs(w - W1) > 1e-6 * max(1.0, abs(W1)):
            raise _error("DISCREPANT", f"el camino {nombre} difiere")
    trace.verificacion("sen.pot2d_caminos", f"W = {W1:.6g} J por los tres caminos")
    return {"Fx": _limpia(Fx), "Fy": _limpia(Fy), "W": W1}


def retrato(d: dict, energias: list, x0=-10.0, x1=10.0, n=240,
            trace: Trace | None = None) -> dict:
    """U(x) muestreada y, para cada energía, la curva de fase exacta v = ±√(2(E−U)/m)."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.retrato", "conservación de la energía: v = ±√(2(E − U(x))/m) "
                 "donde U(x) ≤ E",
                 why="en 1D conservativo la trayectoria en (x, v) es la curva de nivel "
                     "de la energía: no hace falta integrar en el tiempo")
    U, Up, _, _ = _potencial(d)
    m = _f(d.get("m", 1))
    x0, x1 = _f(x0), _f(x1)
    if not (x1 > x0 and m > 0):
        raise _error("BAD_INPUT", "x₁ > x₀ y m > 0")
    xs = [x0 + (x1 - x0) * i / n for i in range(n + 1)]
    series = [{"nombre": "U(x)", "xs": xs, "ys": [U(x) for x in xs]}]
    retrocesos = 0
    for E in energias:
        E = _f(E)
        # tramos permitidos (U ≤ E) con los retrocesos refinados por bisección
        tramos, actual = [], None
        for i, x in enumerate(xs):
            dentro = U(x) <= E
            if dentro and actual is None:
                actual = [x]
                if i > 0:
                    a, b = xs[i - 1], x
                    for _ in range(60):
                        c = (a + b) / 2
                        a, b = (c, b) if U(c) > E else (a, c)
                    actual = [b]
                    retrocesos += 1
            elif not dentro and actual is not None:
                a, b = xs[i - 1], x
                for _ in range(60):
                    c = (a + b) / 2
                    a, b = (c, b) if U(c) <= E else (a, c)
                actual.append(a)
                retrocesos += 1
                tramos.append(actual)
                actual = None
        if actual is not None:
            actual.append(xs[-1])
            tramos.append(actual)
        for k, (a, b) in enumerate(tramos):
            pts = [a + (b - a) * j / 120 for j in range(121)]
            v = [math.sqrt(max(0.0, 2 * (E - U(x)) / m)) for x in pts]
            series.append({"nombre": f"E = {E:g}" + (f" ({k + 1})" if len(tramos) > 1 else ""),
                           "xs": pts + pts[::-1], "ys": v + [-w for w in v[::-1]]})
            # comprobación: en los retrocesos interiores la velocidad se anula, U = E
            for xr in (a, b):
                if x0 < xr < x1 and abs(U(xr) - E) > 1e-9 * max(1.0, abs(E)):
                    raise _error("DISCREPANT", f"retroceso en x = {xr:.6g} con U ≠ E")
    trace.verificacion("sen.retrato_retrocesos",
                       f"{retrocesos} puntos de retroceso con U(x) = E (v = 0)")
    return {"series": series}
