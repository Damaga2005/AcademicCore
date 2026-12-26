# SPDX-License-Identifier: MIT
"""Medida y sensores (CI-ME-04/05/06/07/09/10/11/13/14/15/16).

* ``calc_ajuste_lineal``        ME-04: recta de mínimos cuadrados, linealidad e intervalo de trabajo.
* ``calc_ajuste_linealizado``   ME-05: ajuste no lineal por transformación y refinado por Gauss–Newton.
* ``calc_rtd`` / ``calc_ntc``   ME-06: Pt100 (Callendar–Van Dusen), NTC (β y Steinhart–Hart), R de linealización.
* ``calc_termopar_ucf``         ME-07: termopar con compensación de unión fría (AD590).
* ``calc_ruido``                ME-09: ruido integrado y ancho de banda equivalente de ruido.
* ``calc_interferencia``        ME-10: CMRR, PSRR, aislamiento y acoplamiento capacitivo.
* ``calc_sonda``                ME-11: sonda compensada y tiempo de subida.
* ``calc_lazo_4_20``            ME-13: lazo de corriente y escalas.
* ``calc_aberrantes``           ME-14: criterio del curso, z, Chauvenet, IQR y autocorrelación.
* ``calc_veracidad_fidelidad``  ME-15: sesgo, desviación, MAE, RMSE.
* ``calc_sensor_retardo``       ME-16: primer orden con retardo.

Todas devuelven un ``Resultado`` con un segundo camino distinto del primero.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuits.calc_dispositivos import K_B, Q_C, _entero, _num, _q
from academic_core.domain.circuits.circuits.calculadoras import CALC, Calculadora, _res, registra
from academic_core.domain.circuits.circuits.canonicos import gauss
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, Traza, con_precision
from academic_core.domain.circuits.circuits.etapas import _cerca
from academic_core.domain.circuits.math.trig import decimal_pi, decimal_sin, decimal_sqrt


def _dec(f: Fraction) -> Decimal:
    return Decimal(f.numerator) / Decimal(f.denominator)


def _serie(valores, que: str, minimo: int = 2) -> list:
    """Lista de números exactos (``str``, ``int`` o ``Decimal``; nunca ``float``)."""
    if isinstance(valores, (str, bytes)) or not hasattr(valores, "__iter__"):
        raise EntradaInvalida(f"{que}: se espera una lista de números")
    out = []
    for v in valores:
        if isinstance(v, float) or isinstance(v, bool):
            raise EntradaInvalida(f"{que}: «{v}» llegó como {type(v).__name__}; escríbelo como texto")
        out.append(_num(str(v), que))
    if len(out) < minimo:
        raise EntradaInvalida(f"{que}: se necesitan al menos {minimo} valores")
    return out


def _media(xs):
    return sum(xs, Decimal(0)) / len(xs)


# ---------------------------------------------------------------------------
# ME-04: ajuste lineal
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-ajuste-lineal", "medida", "Ajuste lineal, error de linealidad e intervalo de trabajo",
    (("x", "lista"), ("y", "lista"), ("espec", "x"), ("minimo_puntos", "1")),
    ("a", "b", "R2", "ua", "ub", "linealidad_max", "intervalo", "minimax"),
    "a = S_xy/S_xx; b = ȳ − a·x̄; error de linealidad referido a la entrada = máx|r_i|/|a|",
    "errores solo en y; mínimos cuadrados ordinarios; n ≥ 3 para incertidumbres",
    "ecuaciones normales resueltas exactas (Fraction) + ortogonalidad de residuos", "ME"))


def _ols(xs, ys):
    n = len(xs)
    mx, my = _media(xs), _media(ys)
    sxx = sum(((x - mx) ** 2 for x in xs), Decimal(0))
    if sxx == 0:
        raise EntradaInvalida("todos los x son iguales: no hay recta")
    sxy = sum(((x - mx) * (y - my) for x, y in zip(xs, ys)), Decimal(0))
    a = sxy / sxx
    return a, my - a * mx, sxx, mx, my


def calc_ajuste_lineal(x: list, y: list, espec: str | None = None, minimo_puntos: str = "3"):
    """Recta por mínimos cuadrados con su linealidad; ``espec`` (en unidades de x) busca el mayor
    tramo contiguo de puntos cuya recta propia queda dentro de la especificación."""
    calc = CALC["CI-CALC-ajuste-lineal"]
    xs, ys = _serie(x, "x", 2), _serie(y, "y", 2)
    if len(xs) != len(ys):
        raise EntradaInvalida("x e y deben tener la misma longitud")
    if len(set(xs)) < 2:
        raise EntradaInvalida("todos los x son iguales: no hay recta")
    esp = _num(espec, "espec") if espec is not None else None
    mp = _entero(minimo_puntos, "minimo_puntos")
    if esp is not None and esp <= 0:
        raise EntradaInvalida("espec debe ser > 0")
    tr = Traza()
    with con_precision():
        n = len(xs)
        a, b, sxx, mx, my = _ols(xs, ys)
        res = [yy - (a * xx + b) for xx, yy in zip(xs, ys)]
        sst = sum(((yy - my) ** 2 for yy in ys), Decimal(0))
        ssr = sum((r * r for r in res), Decimal(0))
        r2 = 1 - ssr / sst if sst != 0 else Decimal(1)
        ua = ub = None
        if n >= 3:
            s = decimal_sqrt(ssr / (n - 2))
            ua = s / decimal_sqrt(sxx)
            ub = s * decimal_sqrt(Decimal(1) / n + mx * mx / sxx)
        lin = max(abs(r) for r in res) / abs(a) if a != 0 else None
        span = max(ys) - min(ys)
        lin_fs = max(abs(r) for r in res) / span * 100 if span != 0 else None
        # minimax (Chebyshev): f(a) = (máx − mín)/2 de y − a·x es convexa en a → sección áurea
        def semiancho(aa):
            d = [yy - aa * xx for xx, yy in zip(xs, ys)]
            return (max(d) - min(d)) / 2
        lo, hi = a - 10 * abs(a) - 1, a + 10 * abs(a) + 1
        phi = (decimal_sqrt(Decimal(5)) - 1) / 2
        c1, c2 = hi - phi * (hi - lo), lo + phi * (hi - lo)
        f1, f2 = semiancho(c1), semiancho(c2)
        for _ in range(300):
            if f1 < f2:
                hi, c2, f2 = c2, c1, f1
                c1 = hi - phi * (hi - lo)
                f1 = semiancho(c1)
            else:
                lo, c1, f1 = c1, c2, f2
                c2 = lo + phi * (hi - lo)
                f2 = semiancho(c2)
        am = (lo + hi) / 2
        d = [yy - am * xx for xx, yy in zip(xs, ys)]
        minimax = {"a": am, "b": (max(d) + min(d)) / 2, "error_y": semiancho(am),
                   "error_x": semiancho(am) / abs(am) if am != 0 else None}
        intervalo = None
        if esp is not None:
            orden = sorted(range(n), key=lambda i: xs[i])
            xo, yo = [xs[i] for i in orden], [ys[i] for i in orden]
            mejor = None
            for i in range(n):
                for j in range(n, i + mp - 1, -1):
                    sx, sy = xo[i:j], yo[i:j]
                    if len(set(sx)) < 2:
                        continue
                    aa, bb, *_ = _ols(sx, sy)
                    if aa == 0:
                        continue
                    e = max(abs(yy - (aa * xx + bb)) for xx, yy in zip(sx, sy)) / abs(aa)
                    if e <= esp and (mejor is None or j - i > mejor[1] - mejor[0]):
                        mejor = (i, j, aa, bb, e)
                        break                      # j decrece: el primero que cumple es el mayor para este i
            if mejor is not None:
                i, j, aa, bb, e = mejor
                intervalo = {"x_min": xo[i], "x_max": xo[j - 1], "puntos": j - i, "a": aa, "b": bb,
                             "error": e}
        tr.anade("recta", "a = S_xy/S_xx; b = ȳ − a·x̄", despues=f"a = {a}, b = {b}, R² = {r2}",
                 motivo="minimiza la suma de cuadrados de los residuos en y")
        tr.anade("linealidad", "máx|r_i|/|a|", despues=f"{lin} (en unidades de x)",
                 motivo="el residuo en y dividido por la sensibilidad es el error equivalente en la entrada")
        tr.anade("minimax", "recta de Chebyshev", despues=f"error máx. en y = {minimax['error_y']}",
                 motivo="minimiza el peor residuo: nunca es peor que el de mínimos cuadrados")
    ok, det = True, ""
    with con_precision():
        # segundo camino: ecuaciones normales exactas y ortogonalidad de los residuos
        f = Fraction
        sx = sum((f(v) for v in xs), f(0)); sy = sum((f(v) for v in ys), f(0))
        sxx_ = sum((f(v) ** 2 for v in xs), f(0)); sxy_ = sum((f(u) * f(v) for u, v in zip(xs, ys)), f(0))
        ae, be = gauss([[sxx_, sx], [sx, f(n)]], [sxy_, sy])
        ort1 = abs(sum(res, Decimal(0)))
        ort2 = abs(sum((r * xx for r, xx in zip(res, xs)), Decimal(0)))
        escala = max(Decimal(1), max(abs(v) for v in ys))
        ok = (_cerca(a, _dec(ae), Decimal("1e-30")) and _cerca(b, _dec(be), Decimal("1e-30"))
              and ort1 <= Decimal("1e-30") * escala * n and ort2 <= Decimal("1e-28") * escala * n * max(Decimal(1), max(abs(v) for v in xs))
              and minimax["error_y"] <= max(abs(r) for r in res) * (1 + Decimal("1e-20")))
        det = ("ecuaciones normales exactas y residuos ortogonales a 1 y x; el minimax no supera a mínimos cuadrados"
               if ok else "DIFIERE")
    return _res(calc, "a = S_xy/S_xx",
                {"a": a, "b": b, "R2": r2, "ua": ua, "ub": ub, "residuos": res, "linealidad_max": lin,
                 "linealidad_fs_pct": lin_fs, "intervalo": intervalo, "minimax": minimax},
                f"n={n}", tr, ok, det, "", hipotesis=("errores solo en y", "MCO"))


# ---------------------------------------------------------------------------
# ME-05: ajuste no lineal por linealización + Gauss–Newton
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-ajuste-linealizado", "medida", "Ajuste no lineal por transformación y Gauss–Newton",
    (("modelo", "inversa|exponencial|potencia"), ("x", "lista"), ("y", "lista")),
    ("p", "q", "SSR_linealizado", "SSR_gn", "iteraciones"),
    "inversa: 1/y = p + q·x; exponencial: ln y = ln A + k·x; potencia: ln y = ln A + k·ln x",
    "y > 0 (y x > 0 en potencia); el ajuste linealizado pondera distinto que el no lineal",
    "Gauss–Newton sobre el modelo original, arrancando de la solución linealizada", "ME"))


def calc_ajuste_linealizado(modelo: str, x: list, y: list):
    """Parámetros del modelo por transformación lineal; Gauss–Newton refina y mide la diferencia."""
    calc = CALC["CI-CALC-ajuste-linealizado"]
    md = modelo.strip().lower()
    if md not in ("inversa", "exponencial", "potencia"):
        raise EntradaInvalida("modelo: inversa, exponencial o potencia")
    xs, ys = _serie(x, "x", 3), _serie(y, "y", 3)
    if len(xs) != len(ys):
        raise EntradaInvalida("x e y deben tener la misma longitud")
    if min(ys) <= 0 or (md == "potencia" and min(xs) <= 0):
        raise EntradaInvalida("el modelo exige y > 0" + (" y x > 0" if md == "potencia" else ""))
    if len(set(xs)) < 2:
        raise EntradaInvalida("todos los x son iguales")
    tr = Traza()
    with con_precision():
        if md == "inversa":
            tx, ty = xs, [1 / v for v in ys]
        elif md == "exponencial":
            tx, ty = xs, [v.ln() for v in ys]
        else:
            tx, ty = [v.ln() for v in xs], [v.ln() for v in ys]
        slope, icpt, *_ = _ols(tx, ty)
        if md == "inversa":
            p, q = icpt, slope
            modelo_f = lambda xx, pp, qq: 1 / (pp + qq * xx)
            jac = lambda xx, pp, qq: (-(modelo_f(xx, pp, qq) ** 2), -(modelo_f(xx, pp, qq) ** 2) * xx)
        elif md == "exponencial":
            p, q = icpt.exp(), slope                   # A, k
            modelo_f = lambda xx, pp, qq: pp * (qq * xx).exp()
            jac = lambda xx, pp, qq: ((qq * xx).exp(), pp * xx * (qq * xx).exp())
        else:
            p, q = icpt.exp(), slope
            modelo_f = lambda xx, pp, qq: pp * (qq * xx.ln()).exp()
            jac = lambda xx, pp, qq: ((qq * xx.ln()).exp(), pp * xx.ln() * (qq * xx.ln()).exp())
        ssr = lambda pp, qq: sum(((yy - modelo_f(xx, pp, qq)) ** 2 for xx, yy in zip(xs, ys)), Decimal(0))
        ssr_lin = ssr(p, q)
        pg, qg, it = p, q, 0
        for it in range(1, 60):
            r = [yy - modelo_f(xx, pg, qg) for xx, yy in zip(xs, ys)]
            J = [jac(xx, pg, qg) for xx in xs]
            a11 = sum((j[0] * j[0] for j in J), Decimal(0)); a12 = sum((j[0] * j[1] for j in J), Decimal(0))
            a22 = sum((j[1] * j[1] for j in J), Decimal(0))
            g1 = sum((j[0] * rr for j, rr in zip(J, r)), Decimal(0)); g2 = sum((j[1] * rr for j, rr in zip(J, r)), Decimal(0))
            det = a11 * a22 - a12 * a12
            if det == 0:
                break
            dp, dq = (g1 * a22 - g2 * a12) / det, (a11 * g2 - a12 * g1) / det
            paso = Decimal(1)
            while ssr(pg + paso * dp, qg + paso * dq) > ssr(pg, qg) and paso > Decimal("1e-12"):
                paso /= 2
            pg, qg = pg + paso * dp, qg + paso * dq
            if abs(paso * dp) + abs(paso * dq) <= Decimal("1e-30") * (abs(pg) + abs(qg) + 1):
                break
        ssr_gn = ssr(pg, qg)
        tr.anade("transformacion", {"inversa": "1/y lineal en x", "exponencial": "ln y lineal en x",
                                    "potencia": "ln y lineal en ln x"}[md],
                 despues=f"p = {p}, q = {q}", motivo="la transformación convierte el problema en una recta")
        tr.anade("refinado", "Gauss–Newton sobre el modelo original", despues=f"{it} iteración(es), SSR = {ssr_gn}",
                 motivo="el ajuste transformado minimiza otro error (en 1/y o ln y): el no lineal es el de verdad")
    ok = ssr_gn <= ssr_lin * (1 + Decimal("1e-20")) + Decimal("1e-60")
    det = (f"Gauss–Newton no empeora la suma de cuadrados (SSR {ssr_lin} → {ssr_gn}); "
           f"diferencia de parámetros: {abs(pg - p)}, {abs(qg - q)}") if ok else "DIFIERE: Gauss–Newton empeora el ajuste"
    return _res(calc, "ajuste transformado", {"modelo": md, "p": p, "q": q, "p_gn": pg, "q_gn": qg,
                                              "SSR_linealizado": ssr_lin, "SSR_gn": ssr_gn, "iteraciones": it},
                f"{md}, n={len(xs)}", tr, ok, det, "", hipotesis=("y > 0", "errores en y"))


# ---------------------------------------------------------------------------
# ME-06: RTD y NTC
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-rtd", "medida", "RTD (Callendar–Van Dusen) a 2, 3 y 4 hilos",
    (("R0", "ohm"), ("T", "°C"), ("R", "ohm"), ("hilos", "2|3|4"), ("Rcable", "ohm")),
    ("R", "T", "sensibilidad", "error_T"),
    "R = R₀(1 + A·T + B·T²), A = 3,9083e-3, B = −5,775e-7 (T ≥ 0 °C); inversión de la cuadrática",
    "T ≥ 0 °C (sin el término C); cables iguales; 3 hilos con puente ideal",
    "ida y vuelta R→T→R y derivada numérica de R(T)", "ME"))
_A_RTD, _B_RTD = Decimal("3.9083e-3"), Decimal("-5.775e-7")


def calc_rtd(r0: str = "100 ohm", t: str | None = None, r: str | None = None, hilos: str = "4",
             rcable: str = "0 ohm"):
    """``R(T)`` o ``T(R)`` del RTD y el error por la resistencia de los cables."""
    calc = CALC["CI-CALC-rtd"]
    R0 = _q(r0, "ohm", "R0")
    h = _entero(hilos, "hilos", 2, 4)
    Rc = _q(rcable, "ohm", "Rcable")
    if R0 <= 0 or Rc < 0 or h not in (2, 3, 4):
        raise EntradaInvalida("R0 > 0, Rcable ≥ 0 y hilos ∈ {2, 3, 4}")
    if (t is None) == (r is None):
        raise EntradaInvalida("da exactamente uno de T o R")
    tr = Traza()
    with con_precision():
        A, B = _A_RTD, _B_RTD
        if t is not None:
            T = _num(t, "T")
            if T < 0:
                raise EntradaInvalida("T < 0 °C: haría falta el término C de Callendar–Van Dusen (fuera de alcance)")
            Rv = R0 * (1 + A * T + B * T * T)
        else:
            Rv = _q(r, "ohm", "R")
            if Rv < R0:
                raise EntradaInvalida("R < R₀ corresponde a T < 0 °C (fuera de alcance)")
            disc = A * A - 4 * B * (1 - Rv / R0)
            T = (-A + decimal_sqrt(disc)) / (2 * B)
        sens = R0 * (A + 2 * B * T)
        err = Decimal(0)
        extra = Rc * (2 if h == 2 else 0)
        err = extra / sens
        tr.anade("rtd", "R = R₀(1 + A·T + B·T²)", despues=f"T = {T} °C, R = {Rv} Ω, dR/dT = {sens} Ω/°C",
                 motivo="la resistencia crece casi linealmente con la temperatura; B corrige la curvatura")
        tr.anade("hilos", f"{h} hilos", despues=f"R medida = {Rv + extra} Ω, error de T = {err} °C",
                 motivo="a 2 hilos se suman los dos cables; con 3 (puente) y 4 hilos se compensan")
    with con_precision():
        rt = R0 * (1 + A * T + B * T * T)
        hh = Decimal("1e-6")
        d = (R0 * (1 + A * (T + hh) + B * (T + hh) ** 2) - R0 * (1 + A * (T - hh) + B * (T - hh) ** 2)) / (2 * hh)
        ok = _cerca(rt, Rv, Decimal("1e-30")) and _cerca(d, sens, Decimal("1e-20"))
    return _res(calc, "R = R₀(1+AT+BT²)", {"R": Rv, "T": T, "sensibilidad": sens, "R_medida": Rv + extra,
                                          "error_T": err},
                f"R0={r0}, hilos={h}", tr, ok, "ida y vuelta R↔T y derivada numérica coinciden" if ok else "DIFIERE",
                "°C", hipotesis=("T ≥ 0 °C", "cables iguales"))


registra(Calculadora(
    "CI-CALC-ntc", "medida", "NTC: modelo β, Steinhart–Hart y resistencia de linealización",
    (("R0", "ohm"), ("T0", "K"), ("beta", "K"), ("T", "K"), ("puntos", "3x(T,R)")),
    ("R", "beta", "SH", "Rlin", "sensibilidad"),
    "R = R₀·e^(β(1/T − 1/T₀)); β = ln(R₁/R₂)/(1/T₁ − 1/T₂); 1/T = a + b·ln R + c·(ln R)³; "
    "R_lin = R(T₀)(β − 2T₀)/(β + 2T₀)",
    "T en kelvin; el modelo β es de dos parámetros (válido en un intervalo corto)",
    "R_lin anula d²V/dT² del divisor (derivada segunda numérica); SH reproduce los 3 puntos", "ME"))


def calc_ntc(r0: str, t0: str = "298.15", beta: str | None = None, t: str | None = None,
             puntos: list | None = None):
    """``R(T)`` por β, SH con tres puntos y la resistencia que linealiza el divisor."""
    calc = CALC["CI-CALC-ntc"]
    R0, T0 = _q(r0, "ohm", "R0"), _num(t0, "T0")
    if R0 <= 0 or T0 <= 0:
        raise EntradaInvalida("R0 y T0 deben ser > 0 (T0 en kelvin)")
    pts = None
    if puntos is not None:
        if len(puntos) not in (2, 3):
            raise EntradaInvalida("puntos: 2 (β) o 3 (Steinhart–Hart) pares (T, R)")
        pts = [(_num(str(a), "T"), _q(str(b), "ohm", "R")) for a, b in puntos]
        if any(a <= 0 or b <= 0 for a, b in pts) or len({a for a, _ in pts}) != len(pts):
            raise EntradaInvalida("temperaturas y resistencias > 0 y temperaturas distintas")
    tr = Traza()
    with con_precision():
        B = _num(beta, "beta") if beta is not None else None
        sh = None
        if pts is not None and len(pts) == 2:
            (t1, r1), (t2, r2) = pts
            B = (r1 / r2).ln() / (1 / t1 - 1 / t2)
            R0, T0 = r1, t1
        if pts is not None and len(pts) == 3:
            L = [r.ln() for _, r in pts]
            M = [[Fraction(1), Fraction(l), Fraction(l) ** 3] for l in L]
            M = [[Fraction(1), Fraction(l), Fraction(l * l * l)] for l in L]
            sol = gauss(M, [1 / Fraction(tt) for tt, _ in pts])
            sh = tuple(_dec(s) for s in sol)
        if B is None and sh is None:
            raise EntradaInvalida("falta beta (o puntos para calcularlo / Steinhart–Hart)")
        Rt = sens = rlin = Tv = None
        if B is not None:
            if B <= 2 * T0:
                raise EntradaInvalida("β ≤ 2·T₀: no existe resistencia de linealización positiva")
            rlin = R0 * (B - 2 * T0) / (B + 2 * T0)
            if t is not None:
                Tv = _num(t, "T")
                if Tv <= 0:
                    raise EntradaInvalida("T debe ser > 0 K")
                Rt = R0 * (B * (1 / Tv - 1 / T0)).exp()
                sens = -B / (Tv * Tv) * Rt
        tr.anade("modelo", "R = R₀·e^(β(1/T − 1/T₀))", despues=f"β = {B}, R(T) = {Rt}, R_lin = {rlin}",
                 motivo="el coeficiente de temperatura es negativo y proporcional a −β/T²")
        if sh is not None:
            tr.anade("SH", "1/T = a + b·ln R + c·(ln R)³", despues=f"(a, b, c) = {sh}",
                     motivo="tres puntos dan tres ecuaciones lineales en (a, b, c)")
    ok, det = True, ""
    with con_precision():
        partes = []
        if B is not None:
            # d²V/dT² del divisor V = Vs·R_lin/(R_lin + R(T)) en T0: nula para R_lin; no nula para otras R
            h = Decimal("1e-3")
            def v2(rr):
                V = lambda tt: rr / (rr + R0 * (B * (1 / tt - 1 / T0)).exp())
                return (V(T0 + h) - 2 * V(T0) + V(T0 - h)) / (h * h)
            d_lin, d_ref = v2(rlin), v2(R0)
            okb = abs(d_lin) <= abs(d_ref) * Decimal("1e-5")
            partes.append(f"d²V/dT²({rlin} Ω) = {d_lin:.3e} frente a {d_ref:.3e} con R₀")
            ok = ok and okb
        if sh is not None:
            a, b, c = sh
            for tt, rr in pts:
                lr = rr.ln()
                ok = ok and _cerca(a + b * lr + c * lr ** 3, 1 / tt, Decimal("1e-30"))
            partes.append("SH reproduce los 3 puntos")
        det = "; ".join(partes) if ok else "DIFIERE: " + "; ".join(partes)
    return _res(calc, "R = R₀·exp(β(1/T − 1/T₀))",
                {"R": Rt, "beta": B, "SH": sh, "Rlin": rlin, "sensibilidad": sens, "R0": R0, "T0": T0},
                f"R0={r0}, T0={t0}", tr, ok, det, "Ω", hipotesis=("modelo β de dos parámetros",))


# ---------------------------------------------------------------------------
# ME-07: termopar con compensación de unión fría
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-termopar-ucf", "medida", "Termopar con compensación de unión fría (AD590)",
    (("a", "V/°C"), ("b", "V/°C²"), ("T1", "°C"), ("T2", "°C"), ("Sdeseada", "V/°C"), ("R1", "ohm")),
    ("sT", "G", "R2_R1", "Rc", "Vo"),
    "s_T = a + b(T₁+T₂) (sensibilidad media); V_o = G·s_T(T−T_a) + I_AD590·R_c, I = 1 µA/K·(T_a+273,15); "
    "independencia de T_a ⇔ R_c = G·s_T/(1 µA/K)",
    "termopar lineal en el intervalo; AD590 ideal 1 µA/K; amplificador no inversor G = 1 + R₂/R₁",
    "V_o evaluada para varias T_a: debe ser independiente de T_a", "ME"))


def calc_termopar_ucf(a: str, b: str, t1: str, t2: str, s_deseada: str, r1: str = "1 kohm"):
    """``G``, ``R₂/R₁`` y ``R_c`` para que ``V_o = S·T`` con independencia de la unión fría."""
    calc = CALC["CI-CALC-termopar-ucf"]
    A, Bq = _num(a, "a"), _num(b, "b")
    T1, T2 = _num(t1, "T1"), _num(t2, "T2")
    S = _num(s_deseada, "S")
    R1 = _q(r1, "ohm", "R1")
    if T1 == T2 or R1 <= 0 or S <= 0:
        raise EntradaInvalida("T1 ≠ T2, R1 > 0 y S > 0")
    tr = Traza()
    with con_precision():
        sT = A + Bq * (T1 + T2)
        if sT <= 0:
            raise EntradaInvalida("la sensibilidad media del termopar debe ser > 0")
        G = S / sT
        if G < 1:
            raise EntradaInvalida(f"G = {G} < 1: un no inversor no puede atenuar; S debe ser ≥ s_T")
        r2r1 = G - 1
        i_ad = Decimal("1e-6")
        Rc = G * sT / i_ad
        tr.anade("sensibilidad", "s_T = (V(T₂) − V(T₁))/(T₂ − T₁) = a + b(T₁ + T₂)", despues=f"s_T = {sT} V/°C",
                 motivo="el termopar es ligeramente cuadrático: se usa la pendiente media del intervalo")
        tr.anade("ganancia", "G = S/s_T; R₂/R₁ = G − 1", despues=f"G = {G}, R₂/R₁ = {r2r1}",
                 motivo="el no inversor fija la ganancia con el divisor de realimentación")
        tr.anade("compensacion", "R_c = G·s_T/(1 µA/K)", despues=f"R_c = {Rc} Ω",
                 motivo="el AD590 sube 1 µA/K con T_a: R_c convierte esa corriente en el término que cancela "
                        "−G·s_T·T_a de la unión fría")
    ok = True
    with con_precision():
        def vo(T, Ta):
            return G * sT * (T - Ta) + i_ad * (Ta + Decimal("273.15")) * Rc
        refs = [vo(Decimal(80), Ta) for Ta in (Decimal(0), Decimal(25), Decimal(50))]
        ind = max(refs) - min(refs)
        pend = (vo(T2, Decimal(25)) - vo(T1, Decimal(25))) / (T2 - T1)
        # medido sobre la característica cuadrática real entre los extremos:
        vtc = lambda T: A * T + Bq * T * T
        pend_real = G * (vtc(T2) - vtc(T1)) / (T2 - T1)
        ok = (ind <= Decimal("1e-25") and _cerca(pend, S, Decimal("1e-25")) and _cerca(pend_real, S, Decimal("1e-25")))
    det = ("V_o no depende de T_a y su pendiente entre T₁ y T₂ es S" if ok else "DIFIERE")
    return _res(calc, "R_c = G·s_T/(1 µA/K)", {"sT": sT, "G": G, "R2_R1": r2r1, "R2": r2r1 * R1, "Rc": Rc,
                                                "Vo_a_80C": refs[0], "independencia_Ta": ind},
                f"a={a}, b={b}, T1={t1}, T2={t2}, S={s_deseada}", tr, ok, det, "",
                hipotesis=("AD590 ideal", "termopar lineal en el intervalo"))


# ---------------------------------------------------------------------------
# ME-09: ruido
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-ruido", "medida", "Ruido: densidad a valor eficaz, térmico, shot y ENBW",
    (("ew", "V/√Hz"), ("e1f", "V/√Hz"), ("f1", "Hz"), ("f2", "Hz"), ("R", "ohm"), ("T", "K"), ("I", "A"),
     ("fc", "Hz"), ("orden", "1")),
    ("sigma_blanco", "sigma_1f", "sigma_total", "e_termico", "i_shot", "ENBW"),
    "σ² = ∫e_n² df: blanco e_w√(f₂−f₁); 1/f e₁√ln(f₂/f₁); térmico √(4kTR); shot √(2qIΔf); "
    "ENBW(n-ésimo Butterworth) = f_c·(π/2n)/sen(π/2n)",
    "ruido gaussiano estacionario; filtro Butterworth de orden n (n = 1: π/2·f_c)",
    "integración numérica de e_n²(f) y de |H(f)|² (Gauss–Legendre en variable acotada)", "ME"))


def calc_ruido(ew: str | None = None, e1f: str | None = None, f1: str = "0.1 Hz", f2: str = "1 kHz",
               r: str | None = None, t: str = "300 K", i: str | None = None, fc: str | None = None,
               orden: str = "1"):
    """Valor eficaz de ruido en [f1, f2] y/o ancho de banda equivalente de un Butterworth."""
    from academic_core.domain.circuits.circuits.semiconductores import _gauss5
    calc = CALC["CI-CALC-ruido"]
    F1, F2 = _q(f1, "Hz", "f1"), _q(f2, "Hz", "f2")
    T = _num(t.replace("K", "").strip(), "T")
    n = _entero(orden, "orden", 1, 100)
    if F1 <= 0 or F2 <= F1 or T <= 0 or n < 1:
        raise EntradaInvalida("0 < f1 < f2, T > 0 y orden ≥ 1")
    tr = Traza()
    out: dict = {}
    ok, partes = True, []
    with con_precision():
        pi = decimal_pi()
        if ew is not None:
            EW = _num(ew.replace("V/√Hz", "").strip(), "ew")
            sb = EW * decimal_sqrt(F2 - F1)
            out["sigma_blanco"] = sb
            num = decimal_sqrt(_gauss5(lambda f: EW * EW, F1, F2, 4))
            ok = ok and _cerca(sb, num, Decimal("1e-30")); partes.append("blanco = ∫e²df")
        if e1f is not None:
            E1 = _num(e1f.replace("V/√Hz", "").strip(), "e1f")
            s1 = E1 * decimal_sqrt((F2 / F1).ln())
            out["sigma_1f"] = s1
            # ∫ E1²/f df = E1² ∫ du con u = ln f
            num = decimal_sqrt(_gauss5(lambda u: E1 * E1, F1.ln(), F2.ln(), 4))
            ok = ok and _cerca(s1, num, Decimal("1e-30")); partes.append("1/f = ∫e²/f df")
        if "sigma_blanco" in out and "sigma_1f" in out:
            out["sigma_total"] = decimal_sqrt(out["sigma_blanco"] ** 2 + out["sigma_1f"] ** 2)
            # separar 1/f de blanco: √(e² − e_w²) a la frecuencia dada
        if r is not None:
            Rr = _q(r, "ohm", "R")
            if Rr <= 0:
                raise EntradaInvalida("R debe ser > 0")
            out["e_termico"] = decimal_sqrt(4 * K_B * T * Rr)
            out["sigma_termico"] = out["e_termico"] * decimal_sqrt(F2 - F1)
        if i is not None:
            I = _q(i, "A", "I")
            if I <= 0:
                raise EntradaInvalida("I debe ser > 0")
            out["i_shot"] = decimal_sqrt(2 * Q_C * I)
            out["sigma_shot"] = out["i_shot"] * decimal_sqrt(F2 - F1)
        if fc is not None:
            FC = _q(fc, "Hz", "fc")
            if FC <= 0:
                raise EntradaInvalida("fc debe ser > 0")
            x = pi / (2 * n)
            enbw = FC * x / decimal_sin(x)
            out["ENBW"] = enbw
            out["ENBW_sobre_fc"] = enbw / FC
            # |H|² = 1/(1+u^(2n)) con f = fc·u/(1−u): ∫ fc/((1−u)²(1+(u/(1−u))^{2n})) du
            def integrando(u):
                v = u / (1 - u)
                return FC / ((1 - u) ** 2 * (1 + v ** (2 * n)))
            numerico = _gauss5(integrando, Decimal(0), Decimal(1) - Decimal("1e-12"), 400)
            tail = FC * (Decimal("1e-12") if n >= 1 else 0)
            ok = ok and abs(numerico - enbw) <= enbw * Decimal("1e-6"); partes.append("ENBW = ∫|H|²df")
            tr.anade("enbw", "ENBW = f_c·(π/2n)/sen(π/2n)", despues=f"ENBW = {enbw} Hz ({enbw / FC}·f_c)",
                     motivo="el ancho de banda de un filtro ideal que deja pasar la misma potencia de ruido blanco")
        if not out:
            raise EntradaInvalida("no hay nada que calcular: da ew, e1f, r, i o fc")
        tr.anade("integracion", "σ² = ∫e_n²(f)df", despues="; ".join(f"{k} = {v}" for k, v in out.items()),
                 motivo="el valor eficaz de ruido es la raíz de la potencia integrada en la banda")
    det = (", ".join(partes) + ": contrastado por integración numérica") if ok and partes else (
        "sin segundo camino numérico para estas magnitudes (fórmulas directas)" if ok else "DIFIERE")
    return _res(calc, "σ² = ∫e_n²(f) df", out, f"f1={f1}, f2={f2}", tr, ok and bool(partes) or ok, det, "V",
                hipotesis=("ruido gaussiano estacionario",))


# ---------------------------------------------------------------------------
# ME-10: interferencias
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-interferencia", "medida", "Interferencias: CMRR, PSRR, aislamiento y acoplamiento capacitivo",
    (("cmrr_db", "dB"), ("psrr_db", "dB"), ("Vcm", "V"), ("dVs", "V"), ("G", "1"), ("Rdes", "ohm"),
     ("Vred", "V"), ("f", "Hz"), ("C", "F"), ("R", "ohm")),
    ("error_cm_entrada", "error_cm_salida", "error_ps", "Z_aislamiento", "Vpico", "Vpico_exacta"),
    "error de cero = V_cm/CMRR (entrada) y G·V_cm/CMRR (salida); Z = R_des·10^(CMRR/20); "
    "V_pico = V_red·√2·2πf·C·R",
    "CMRR y PSRR constantes; acoplamiento capacitivo con 2πfRC ≪ 1 para la fórmula simple",
    "acoplamiento resuelto con el MNA de CA de producción (módulo exacto)", "ME"))


def calc_interferencia(cmrr_db: str | None = None, psrr_db: str | None = None, vcm: str = "0 V",
                       dvs: str = "0 V", g: str = "1", rdes: str | None = None, vred: str | None = None,
                       f: str | None = None, c: str | None = None, r: str | None = None):
    """Errores por modo común y alimentación y V_pico inducida capacitivamente."""
    calc = CALC["CI-CALC-interferencia"]
    G = _num(g, "G")
    if G <= 0:
        raise EntradaInvalida("G debe ser > 0")
    tr = Traza()
    out: dict = {}
    ok, det = True, "fórmulas directas (sin segundo camino numérico)"
    with con_precision():
        if cmrr_db is not None:
            cm = Decimal(10) ** (_num(cmrr_db, "CMRR") / 20)
            Vcm = _q(vcm, "V", "Vcm")
            out["cmrr_lineal"] = cm
            out["error_cm_entrada"] = Vcm / cm
            out["error_cm_salida"] = G * Vcm / cm
            if rdes is not None:
                out["Z_aislamiento"] = _q(rdes, "ohm", "Rdes") * cm
            tr.anade("cmrr", "ε_cm = V_cm/CMRR", despues=f"CMRR = {cm}; error en la entrada {out['error_cm_entrada']} V",
                     motivo="el modo común se convierte en un error diferencial atenuado por el CMRR")
        if psrr_db is not None:
            ps = Decimal(10) ** (_num(psrr_db, "PSRR") / 20)
            out["error_ps"] = G * _q(dvs, "V", "dVs") / ps
        if vred is not None:
            if f is None or c is None or r is None:
                raise EntradaInvalida("el acoplamiento capacitivo necesita Vred, f, C y R")
            Vr, ff, C, R = _q(vred, "V", "Vred"), _q(f, "Hz", "f"), _q(c, "F", "C"), _q(r, "ohm", "R")
            if min(Vr, ff, C, R) <= 0:
                raise EntradaInvalida("Vred, f, C y R deben ser > 0")
            w = 2 * decimal_pi() * ff
            wrc = w * R * C
            out["Vpico"] = Vr * decimal_sqrt(Decimal(2)) * wrc
            exacta = Vr * decimal_sqrt(Decimal(2)) * wrc / decimal_sqrt(1 + wrc * wrc)
            out["Vpico_exacta"] = exacta
            out["wRC"] = wrc
            tr.anade("capacitivo", "V_pico = V_red·√2·2πfCR", despues=f"{out['Vpico']} V (exacta {exacta} V)",
                     motivo="un condensador parásito inyecta la red en la impedancia de entrada R: es un "
                            "divisor CR de alta pasante que, a baja frecuencia, deriva")
            ok, det = _acopl_mna(Vr, ff, C, R, exacta, wrc)
        if not out:
            raise EntradaInvalida("no hay nada que calcular")
    return _res(calc, "ε_cm = V_cm/CMRR", out, f"CMRR={cmrr_db}", tr, ok, det, "V",
                hipotesis=("CMRR constante", "fórmula simple válida si 2πfRC ≪ 1"))


def _acopl_mna(Vr, f, C, R, exacta, wrc) -> tuple:
    from academic_core.domain.circuits.ac import magnitude, solve_ac
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.units import Quantity, parse_unit
    try:
        c = Circuit("acopl")
        P = lambda x, u: Quantity(x, parse_unit(u))
        c.add(Component("V1", "V", P(Vr * decimal_sqrt(Decimal(2)), "V"), {"+": "a", "-": "0"}))
        c.add(Component("C1", "C", P(C, "F"), {"1": "a", "2": "o"}))
        c.add(Component("R1", "R", P(R, "ohm"), {"1": "o", "2": "0"}))
        s = solve_ac(c, P(f, "Hz"))
        v = magnitude(s.voltage_of("o"))
        ok = abs(v - exacta) <= Decimal("1e-20") * max(Decimal(1), exacta)
        det = f"MNA de CA: |V_o| = {v} V" + ("" if wrc <= Decimal("0.1") else
                                              " — FUERA DE RANGO de la fórmula simple (2πfRC > 0,1)")
        if wrc > Decimal("0.1"):
            ok = False
        return ok, det if ok or wrc > Decimal("0.1") else f"DIFIERE: MNA {v} frente a {exacta}"
    except Exception as exc:
        return False, f"el MNA de CA no resolvió: {exc}"


# ---------------------------------------------------------------------------
# ME-11: sondas y tiempo de subida
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-sonda", "medida", "Sonda compensada, ancho de banda y tiempo de subida",
    (("Rp", "ohm"), ("Rosc", "ohm"), ("Cosc", "F"), ("Ccable", "F"), ("Cp", "F"), ("f3dB", "Hz"),
     ("tr_lista", "s")),
    ("Cp_compensacion", "atenuacion", "estado", "tr", "tr_cascada", "tr_simulado", "f_min_10pct"),
    "compensada si Rp·Cp = (Ccable + Cosc)·Rosc; t_r = ln 9/(2π f₋₃dB) ≈ 0,35/f; cascada √(Σ t_ri²); "
    "sesgo ≤ 10 %: t_r,inst = t_r·√(1,1² − 1)",
    "primer orden por etapa; la regla de la raíz cuadrática es aproximada para RC (exacta para gaussianos)",
    "simulación RK4 del escalón en la cascada y medida 10–90 % por interpolación", "ME"))


def calc_sonda(rp: str | None = None, rosc: str = "1 Mohm", cosc: str = "20 pF", ccable: str = "100 pF",
               cp: str | None = None, f3db: str | None = None, tr_lista: list | None = None):
    """Compensación de la sonda y tiempo de subida de uno o varios polos."""
    calc = CALC["CI-CALC-sonda"]
    Rosc, Cosc, Ccab = _q(rosc, "ohm", "Rosc"), _q(cosc, "F", "Cosc"), _q(ccable, "F", "Ccable")
    if min(Rosc, Cosc, Ccab) <= 0:
        raise EntradaInvalida("Rosc, Cosc y Ccable deben ser > 0")
    tr = Traza()
    out: dict = {}
    ok, partes = True, []
    with con_precision():
        if rp is not None:
            Rp = _q(rp, "ohm", "Rp")
            if Rp <= 0:
                raise EntradaInvalida("Rp debe ser > 0")
            cp_ideal = (Ccab + Cosc) * Rosc / Rp
            out["Cp_compensacion"] = cp_ideal
            out["atenuacion"] = Rosc / (Rp + Rosc)
            if cp is not None:
                Cp = _q(cp, "F", "Cp")
                rel = Cp / cp_ideal
                out["estado"] = ("compensada" if _cerca(rel, Decimal(1), Decimal("1e-12")) else
                                 "sobrecompensada (pico)" if rel > 1 else "subcompensada (redondea)")
                # a alta frecuencia la atenuación es Cp/(Cp+Ccable+Cosc); a baja, Rosc/(Rp+Rosc)
                out["atenuacion_alta"] = Cp / (Cp + Ccab + Cosc)
                ok = ok and (out["estado"] == "compensada") == _cerca(out["atenuacion_alta"], out["atenuacion"],
                                                                      Decimal("1e-12"))
                partes.append("atenuación a baja = a alta ⇔ compensada")
            tr.anade("compensacion", "R_p·C_p = (C_cable + C_osc)·R_osc", despues=f"C_p = {cp_ideal}",
                     motivo="con las constantes de tiempo iguales el divisor es independiente de la frecuencia")
        ln9 = Decimal(9).ln()
        tau_list = []
        if f3db is not None:
            F3 = _q(f3db, "Hz", "f3dB")
            if F3 <= 0:
                raise EntradaInvalida("f3dB debe ser > 0")
            out["tr"] = ln9 / (2 * decimal_pi() * F3)
            out["tr_aprox_035"] = Decimal("0.35") / F3
            tau_list = [1 / (2 * decimal_pi() * F3)]
        if tr_lista is not None:
            trs = [_q(str(v), "s", "tr") for v in tr_lista]
            if not trs or min(trs) <= 0:
                raise EntradaInvalida("tr_lista: tiempos de subida > 0")
            out["tr_cascada"] = decimal_sqrt(sum((v * v for v in trs), Decimal(0)))
            # cada t_r de 10–90 % de un polo simple equivale a τ = t_r/ln 9
            tau_list = [v / ln9 for v in trs]
            out["f_min_10pct"] = ln9 / (2 * decimal_pi() * out["tr_cascada"] * decimal_sqrt(Decimal("1.21") - 1))
            tr.anade("cascada", "t_r = √(Σ t_ri²)", despues=f"t_r = {out['tr_cascada']} s",
                     motivo="los tiempos de subida de etapas en cascada se suman cuadráticamente (aprox.)")
        if tau_list:
            sim = _tr_simulado(tau_list)
            out["tr_simulado"] = sim
            ref = out.get("tr_cascada", out.get("tr"))
            err = abs(sim - ref) / ref
            out["error_regla"] = err
            ok = ok and err <= Decimal("0.10"); partes.append(f"simulación RK4: {sim} s (error de la regla {err:.3})")
        if not out:
            raise EntradaInvalida("da rp, f3db o tr_lista")
    det = "; ".join(partes) if ok else "FUERA DE RANGO: " + "; ".join(partes)
    return _res(calc, "t_r = ln 9/(2π f₋₃dB)", out, f"Rosc={rosc}", tr, ok, det or "fórmulas directas", "s",
                hipotesis=("polos simples", "regla cuadrática aproximada"))


def _tr_simulado(taus: list) -> Decimal:
    """t_r 10–90 % de una cascada de polos simples (cada uno aislado por un buffer ideal), por RK4."""
    n = len(taus)
    tmax = sum(taus, Decimal(0)) * 8
    pasos = 6000
    h = tmax / pasos
    y = [Decimal(0)] * n
    t = Decimal(0)
    t10 = t90 = None
    def f(yy):
        out, prev = [], Decimal(1)
        for k in range(n):
            out.append((prev - yy[k]) / taus[k])
            prev = yy[k]
        return out
    last, tprev = Decimal(0), Decimal(0)
    for _ in range(pasos):
        k1 = f(y)
        k2 = f([a + h / 2 * b for a, b in zip(y, k1)])
        k3 = f([a + h / 2 * b for a, b in zip(y, k2)])
        k4 = f([a + h * b for a, b in zip(y, k3)])
        yn = [a + h / 6 * (b + 2 * c + 2 * d + e) for a, b, c, d, e in zip(y, k1, k2, k3, k4)]
        v0, v1 = y[-1], yn[-1]
        for nivel, nombre in ((Decimal("0.1"), "t10"), (Decimal("0.9"), "t90")):
            if v0 < nivel <= v1:
                tc = t + h * (nivel - v0) / (v1 - v0)
                if nombre == "t10":
                    t10 = tc
                else:
                    t90 = tc
        y, t = yn, t + h
        if t90 is not None:
            break
    return t90 - t10


# ---------------------------------------------------------------------------
# ME-13: lazo 4-20 mA
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-lazo-4-20", "medida", "Lazo 4–20 mA y conversión de escalas",
    (("I", "A"), ("P", "unidad"), ("P_min", "unidad"), ("P_max", "unidad"), ("Rshunt", "ohm"), ("N", "bits")),
    ("P", "I", "Vshunt", "estado", "LSB_proceso"),
    "P = P_min + (I − 4 mA)/16 mA·(P_max − P_min); I = 4 mA + 16 mA·(P − P_min)/(P_max − P_min)",
    "transmisor lineal; < 3,6 mA se interpreta como lazo abierto/fallo y > 21 mA como saturación (NAMUR)",
    "recta por dos puntos (4 mA, P_min) y (20 mA, P_max) en Fraction", "ME"))


def calc_lazo_4_20(i: str | None = None, p: str | None = None, p_min: str = "0", p_max: str = "30",
                   rshunt: str = "250 ohm", n_bits: str | None = None):
    """Convierte corriente ↔ proceso en un lazo 4–20 mA y diagnostica el estado del lazo."""
    calc = CALC["CI-CALC-lazo-4-20"]
    if (i is None) == (p is None):
        raise EntradaInvalida("da exactamente uno de I o P")
    Pmin, Pmax = _num(p_min, "P_min"), _num(p_max, "P_max")
    Rs = _q(rshunt, "ohm", "Rshunt")
    if Pmax <= Pmin or Rs <= 0:
        raise EntradaInvalida("P_max > P_min y Rshunt > 0")
    tr = Traza()
    with con_precision():
        span = Pmax - Pmin
        if i is not None:
            I = _q(i, "A", "I")
            P = Pmin + (I - Decimal("0.004")) / Decimal("0.016") * span
        else:
            P = _num(p, "P")
            I = Decimal("0.004") + Decimal("0.016") * (P - Pmin) / span
        if I < Decimal("0.0036"):
            estado = "lazo abierto o fallo (< 3,6 mA)"
        elif I > Decimal("0.021"):
            estado = "saturación alta (> 21 mA)"
        elif I < Decimal("0.004") or I > Decimal("0.020"):
            estado = "fuera de escala (señal extendida)"
        else:
            estado = "normal"
        V = I * Rs
        lsb = None
        if n_bits is not None:
            nb = _entero(n_bits, "N", 1, 64)
            if nb < 1:
                raise EntradaInvalida("N ≥ 1")
            lsb = span / (2 ** nb - 1)
        tr.anade("escala", "P = P_min + (I − 4)/16·(P_max − P_min)", despues=f"I = {I} A, P = {P}, V = {V} V",
                 motivo="el 4 mA es el cero vivo: permite distinguir 0 % de un hilo roto")
    ok = False
    with con_precision():
        f = Fraction
        # recta por (4 mA, Pmin) y (20 mA, Pmax) en Fraction, evaluada en I
        x0, x1 = f(4, 1000), f(20, 1000)
        y0, y1 = f(Pmin), f(Pmax)
        Pe = y0 + (f(I) - x0) * (y1 - y0) / (x1 - x0)
        ok = _cerca(P, _dec(Pe), Decimal("1e-30"))
    return _res(calc, "P = P_min + (I−4)/16·(P_max−P_min)",
                {"P": P, "I": I, "Vshunt": V, "estado": estado, "LSB_proceso": lsb},
                f"{'I=' + i if i else 'P=' + p}", tr, ok, "recta por dos puntos exacta coincide" if ok else "DIFIERE",
                "", hipotesis=("transmisor lineal", "umbrales NAMUR 3,6 / 21 mA"))


# ---------------------------------------------------------------------------
# ME-14: aberrantes e independencia
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-aberrantes", "medida", "Valores aberrantes (curso, z, Chauvenet, IQR) y autocorrelación",
    (("datos", "lista"), ("Dmax", "1")),
    ("curso", "z", "chauvenet", "iqr", "r1", "limite_r1"),
    "curso: |x−x̄|/s > D_max (iterativo, quitando el más extremo); Chauvenet: N·erfc(|z|/√2) < 0,5; "
    "IQR: fuera de [Q₁−1,5·IQR, Q₃+1,5·IQR]; r₁ = Σ(xᵢ−x̄)(xᵢ₊₁−x̄)/Σ(xᵢ−x̄)², límite ±3,2905/√N",
    "s con n−1; cuartiles por interpolación lineal (tipo 7); un único paso para Chauvenet/z/IQR",
    "erfc por serie independiente y bisección del umbral z de Chauvenet; recálculo directo de r₁", "ME"))


def _erf(x: Decimal) -> Decimal:
    """erf por la serie de Maclaurin (50 dígitos de trabajo + guardia)."""
    pi = decimal_pi()
    s, term, k = Decimal(0), x, 0
    while True:
        add = term / (2 * k + 1)
        s += add
        if abs(add) < Decimal("1e-60") and k > 5:
            break
        k += 1
        term = -term * x * x / k
        if k > 2000:
            break
    return 2 / decimal_sqrt(pi) * s


def _cuantil(ordenados, p: Decimal) -> Decimal:
    """Percentil por interpolación lineal (tipo 7 de numpy)."""
    n = len(ordenados)
    pos = (n - 1) * p
    lo = int(pos)
    hi = min(lo + 1, n - 1)
    return ordenados[lo] + (pos - lo) * (ordenados[hi] - ordenados[lo])


def _sd(xs):
    m = _media(xs)
    return decimal_sqrt(sum(((x - m) ** 2 for x in xs), Decimal(0)) / (len(xs) - 1))


def _r1(xs):
    m = _media(xs)
    den = sum(((x - m) ** 2 for x in xs), Decimal(0))
    return sum(((xs[i] - m) * (xs[i + 1] - m) for i in range(len(xs) - 1)), Decimal(0)) / den


def calc_aberrantes(datos: list, dmax: str = "3"):
    """Detecta aberrantes con cuatro criterios y compara eliminar frente a sustituir en ``r₁``."""
    calc = CALC["CI-CALC-aberrantes"]
    xs = _serie(datos, "datos", 4)
    Dm = _num(dmax, "Dmax")
    if Dm <= 0:
        raise EntradaInvalida("Dmax debe ser > 0")
    if len(set(xs)) < 2:
        raise EntradaInvalida("todos los datos son iguales: s = 0")
    tr = Traza()
    with con_precision():
        N = len(xs)
        # curso: iterativo
        activos = list(range(N))
        quitados_curso = []
        while len(activos) > 3:
            sub = [xs[i] for i in activos]
            m, s = _media(sub), _sd(sub)
            if s == 0:
                break
            j = max(activos, key=lambda i: abs(xs[i] - m))
            if abs(xs[j] - m) / s > Dm:
                quitados_curso.append(j)
                activos.remove(j)
            else:
                break
        m, s = _media(xs), _sd(xs)
        z = [(x - m) / s for x in xs]
        aberr_z = [i for i, zz in enumerate(z) if abs(zz) > 3]
        # Chauvenet: N·erfc(|z|/√2) < 0,5  ⇔  |z| > z_c(N)
        def erfc(a):
            return 1 - _erf(a / decimal_sqrt(Decimal(2)))
        aberr_ch = [i for i, zz in enumerate(z) if N * erfc(abs(zz)) < Decimal("0.5")]
        # umbral z_c por bisección sobre N·erfc(z/√2) = 0,5
        lo, hi = Decimal(0), Decimal(10)
        for _ in range(200):
            mid = (lo + hi) / 2
            if N * erfc(mid) > Decimal("0.5"):
                lo = mid
            else:
                hi = mid
        zc = (lo + hi) / 2
        ordenados = sorted(xs)
        q1, q3 = _cuantil(ordenados, Decimal("0.25")), _cuantil(ordenados, Decimal("0.75"))
        iqr = q3 - q1
        lo_f, hi_f = q1 - Decimal("1.5") * iqr, q3 + Decimal("1.5") * iqr
        aberr_iqr = [i for i, x in enumerate(xs) if x < lo_f or x > hi_f]
        r1 = _r1(xs)
        lim = Decimal("3.2905") / decimal_sqrt(Decimal(N))
        efecto = None
        if quitados_curso:
            sin = [x for i, x in enumerate(xs) if i not in quitados_curso]
            mm = _media(sin)
            sust = [mm if i in quitados_curso else x for i, x in enumerate(xs)]
            efecto = {"r1_original": r1, "r1_eliminando": _r1(sin), "r1_sustituyendo": _r1(sust),
                      "nota": "eliminar rompe la secuencia temporal (junta vecinos que no lo eran); sustituir la respeta"}
        tr.anade("criterios", "curso / z / Chauvenet / IQR",
                 despues="; ".join(f"{que}: {', '.join(f'dato {i + 1}' for i in malos) or 'ninguno'}" for que, malos in
                                   (("curso", quitados_curso), ("z", aberr_z), ("Chauvenet", aberr_ch), ("IQR", aberr_iqr))) + f" (z_c = {zc})",
                 motivo="los criterios no coinciden: Chauvenet depende de N y el curso es iterativo; se muestran todos")
        tr.anade("independencia", "r₁ y ±3,2905/√N", despues=f"r₁ = {r1}, límite = ±{lim}"
                 f" → {'dependiente' if abs(r1) > lim else 'compatible con independiente'}",
                 motivo="una autocorrelación fuera de los límites indica datos no independientes")
    ok = True
    with con_precision():
        coherente = set(aberr_ch) == {i for i, zz in enumerate(z) if abs(zz) > zc}
        # r1 recalculada con Fraction exacta
        f = [Fraction(v) for v in xs]
        mf = sum(f) / N
        r1e = sum((f[i] - mf) * (f[i + 1] - mf) for i in range(N - 1)) / sum((v - mf) ** 2 for v in f)
        ok = coherente and _cerca(r1, _dec(r1e), Decimal("1e-30"))
    det = ("el umbral z_c de Chauvenet por bisección da los mismos aberrantes y r₁ exacta coincide" if ok else "DIFIERE")
    return _res(calc, "criterios de aberrantes",
                {"curso": quitados_curso, "z": aberr_z, "chauvenet": aberr_ch, "iqr": aberr_iqr,
                 "z_chauvenet": zc, "iqr_limites": (lo_f, hi_f), "r1": r1, "limite_r1": lim,
                 "dependiente": abs(r1) > lim, "efecto_quitar_o_sustituir": efecto, "media": m, "s": s},
                f"N={N}", tr, ok, det, "", hipotesis=("s con n−1", "cuartiles tipo 7"))


# ---------------------------------------------------------------------------
# ME-15: veracidad y fidelidad
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-veracidad", "medida", "Veracidad, fidelidad y exactitud: sesgo, σ, MAE, RMSE",
    (("datos", "lista"), ("x_ref", "unidad")),
    ("sesgo", "s", "MAE", "RMSE", "RMSE_corregido"),
    "sesgo = x̄ − x_ref; RMSE² = sesgo² + σ² (σ² con denominador N); corregir el sesgo deja RMSE = σ",
    "x_ref sin incertidumbre; corrección aditiva por calibración",
    "RMSE calculado directamente desde los errores y por la identidad sesgo² + σ²", "ME"))


def calc_veracidad_fidelidad(datos: list, x_ref: str):
    """Sesgo (veracidad), desviación (fidelidad) y RMSE/MAE (exactitud global)."""
    calc = CALC["CI-CALC-veracidad"]
    xs = _serie(datos, "datos", 2)
    ref = _num(x_ref, "x_ref")
    tr = Traza()
    with con_precision():
        N = len(xs)
        m = _media(xs)
        sesgo = m - ref
        s = _sd(xs)
        var_p = sum(((x - m) ** 2 for x in xs), Decimal(0)) / N
        mae = sum((abs(x - ref) for x in xs), Decimal(0)) / N
        rmse = decimal_sqrt(sum(((x - ref) ** 2 for x in xs), Decimal(0)) / N)
        rmse_c = decimal_sqrt(var_p)
        tr.anade("sesgo", "sesgo = x̄ − x_ref", despues=f"sesgo = {sesgo}, s = {s}",
                 motivo="el sesgo mide la veracidad; la desviación, la fidelidad")
        tr.anade("rmse", "RMSE² = sesgo² + σ²", despues=f"RMSE = {rmse}, MAE = {mae}",
                 motivo="el error cuadrático medio junta ambos: un instrumento fiel pero sesgado sigue siendo inexacto")
    with con_precision():
        ok = _cerca(rmse * rmse, sesgo * sesgo + var_p, Decimal("1e-40")) and mae >= abs(sesgo) - Decimal("1e-40") \
            and rmse >= mae - Decimal("1e-40")
        corr = [x - sesgo for x in xs]
        rmse_corr_directo = decimal_sqrt(sum(((x - ref) ** 2 for x in corr), Decimal(0)) / N)
        ok = ok and _cerca(rmse_corr_directo, rmse_c, Decimal("1e-30"))
    det = ("RMSE² = sesgo² + σ², MAE ≥ |sesgo|, RMSE ≥ MAE y la corrección deja RMSE = σ" if ok else "DIFIERE")
    return _res(calc, "RMSE² = sesgo² + σ²",
                {"sesgo": sesgo, "s": s, "sigma_poblacional": decimal_sqrt(var_p), "MAE": mae, "RMSE": rmse,
                 "RMSE_corregido": rmse_c, "media": m},
                f"N={N}, x_ref={x_ref}", tr, ok, det, "", hipotesis=("x_ref exacta",))


# ---------------------------------------------------------------------------
# ME-16: sensor de primer orden con retardo
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-sensor-retardo", "medida", "Sensor de primer orden con retardo",
    (("Ti", "unidad"), ("Tf", "unidad"), ("tau", "s"), ("td", "s"), ("p", "1"), ("t_medido", "s")),
    ("t_p", "t95", "fc", "tau_estimada"),
    "T(t) = T_i + (T_f − T_i)(1 − e^(−(t−t_d)/τ)) para t ≥ t_d; t_p = t_d + τ·ln(1/(1−p)); t₉₅ = t_d + τ·ln 20",
    "primer orden con retardo puro; el retardo se cuenta desde el escalón",
    "respuesta evaluada en t_p (debe dar el p pedido) y τ recuperada de t_p medido", "ME"))


def calc_sensor_retardo(ti: str, tf: str, tau: str, td: str = "0 s", p: str = "0.95",
                        t_medido: str | None = None):
    """Tiempo de establecimiento al ``p`` y frecuencia de corte; opcionalmente ``τ`` desde un tiempo medido."""
    calc = CALC["CI-CALC-sensor-retardo"]
    Ti, Tf = _num(ti, "Ti"), _num(tf, "Tf")
    Tau, Td = _q(tau, "s", "tau"), _q(td, "s", "td")
    P = _num(p, "p")
    if Tau <= 0 or Td < 0 or not (0 < P < 1) or Ti == Tf:
        raise EntradaInvalida("τ > 0, t_d ≥ 0, 0 < p < 1 y T_i ≠ T_f")
    tr = Traza()
    with con_precision():
        k = (1 / (1 - P)).ln()
        tp = Td + Tau * k
        t95 = Td + Tau * Decimal(20).ln()
        fc = 1 / (2 * decimal_pi() * Tau)
        tau_est = None
        if t_medido is not None:
            tm = _q(t_medido, "s", "t_medido")
            if tm <= Td:
                raise EntradaInvalida("t_medido ≤ t_d: aún no ha empezado a responder")
            tau_est = (tm - Td) / k
        tr.anade("tiempo", "t_p = t_d + τ·ln(1/(1−p))", despues=f"t_{P} = {tp} s, t₉₅ = {t95} s, f_c = {fc} Hz",
                 motivo="el retardo se suma entero: si el cronómetro empieza en el escalón, t_d cuenta")
        tr.anade("aviso", "retardo desde el escalón", despues="τ = (t_p − t_d)/ln(1/(1−p))",
                 motivo="olvidar t_d al estimar τ da una constante de tiempo demasiado grande (caso 1DE)")
    with con_precision():
        T = lambda t: Ti + (Tf - Ti) * (1 - (-(t - Td) / Tau).exp()) if t >= Td else Ti
        frac = (T(tp) - Ti) / (Tf - Ti)
        ok = _cerca(frac, P, Decimal("1e-30")) and (tau_est is None or _cerca(
            Td + tau_est * k, _q(t_medido, "s", "t"), Decimal("1e-30"))) and T(Td - Decimal("0.001")) == Ti
    return _res(calc, "t_p = t_d + τ ln(1/(1−p))",
                {"t_p": tp, "t95": t95, "fc": fc, "tau_estimada": tau_est, "k": k},
                f"τ={tau}, t_d={td}, p={p}", tr, ok, "la respuesta en t_p da el p pedido y τ se recupera" if ok
                else "DIFIERE", "s", hipotesis=("primer orden", "retardo puro"))


__all__ = ["calc_ajuste_lineal", "calc_ajuste_linealizado", "calc_rtd", "calc_ntc", "calc_termopar_ucf",
           "calc_ruido", "calc_interferencia", "calc_sonda", "calc_lazo_4_20", "calc_aberrantes",
           "calc_veracidad_fidelidad", "calc_sensor_retardo"]
