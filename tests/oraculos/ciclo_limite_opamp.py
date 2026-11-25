# SPDX-License-Identifier: MIT
"""CI-AN-36/37: ciclo límite de los osciladores de Wien y de desfase RC con un op-amp **real**.

A diferencia de ``wien_amplitud`` (balance de primer armónico con op-amp ideal), aquí se calcula
el **ciclo límite exacto** del modelo de comportamiento, sin aproximación armónica:

* op-amp de polo dominante: ``dv_o/dt = ω_t·(v₊ − v₋)`` (``ω_t = 2π·GBW``) o, con ganancia finita,
  ``dv_o/dt = ω_p·(A₀·(v₊ − v₋) − v_o)`` con ``ω_p = ω_t/A₀``;
* slew rate: ``|dv_o/dt| ≤ SR``;
* saturación: ``|v_o| ≤ V_sat`` (la derivada se anula mientras empuja hacia fuera; sin retardo de
  recuperación);
* realimentación ``Rf1`` + ``Rf2 ∥ (D ∥ D)`` con diodos de Shockley iguales.

Variables de estado: la tensión de los diodos ``v_d`` sustituye a ``v_o`` (la red de realimentación
es entonces **explícita**: ``i = v_d/Rf2 + 2I_s·sinh(v_d/nV_T)``) más las tensiones de los
condensadores. Ciclo límite por **disparo** sobre la sección de Poincaré (cruce ascendente por cero
de ``v₊`` en el Wien, de ``v_o`` en el desfase) con Newton y jacobiano por diferencias; integración
RK4 de paso fijo ``h ≤ 1/ω_t`` (estable) con al menos 4000 pasos por periodo.

Cálculo en **doble precisión** (no en Decimal): el error se estima repitiendo todo con ``h/2``; si
la amplitud o el periodo cambian más que ``tol`` (1e-5 relativo por defecto), o Newton no converge,
o el ciclo no es estable (multiplicadores de Floquet fuera del círculo unidad), falla cerrado
(``EntradaInvalida``).

No modela: impedancias de entrada/salida del op-amp, polos no dominantes, retardo de recuperación
de la saturación, la capacidad de los diodos ni la deriva con la temperatura.
"""

from __future__ import annotations

import math

import numpy as np

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

__all__ = ["ciclo_exacto_cuadratura", "ciclo_limite_desfase", "ciclo_limite_wien", "error_balance_cuadratura"]


def _f(x, que):
    try:
        v = float(str(x))
    except Exception as exc:  # noqa: BLE001
        raise EntradaInvalida(f"{que}: no es un número ({x!r})") from exc
    if not math.isfinite(v):
        raise EntradaInvalida(f"{que}: no es finito")
    return v


class _OpAmp:
    def __init__(self, gbw, a0, sr, vsat):
        self.wt = 2 * math.pi * _f(gbw, "GBW")
        if self.wt <= 0:
            raise EntradaInvalida("GBW positivo")
        self.a0 = None if a0 is None else _f(a0, "A0")
        self.sr = None if sr is None else _f(sr, "SR")
        self.vsat = None if vsat is None else _f(vsat, "Vsat")
        if (self.a0 is not None and self.a0 <= 1) or (self.sr is not None and self.sr <= 0) or \
                (self.vsat is not None and self.vsat <= 0):
            raise EntradaInvalida("A0 > 1, SR > 0 y Vsat > 0")

    def libre(self, vdif, vo):
        """Ritmo de salida sin el límite de saturación (con el de slew)."""
        r = self.wt * vdif if self.a0 is None else self.wt / self.a0 * (self.a0 * vdif - vo)
        if self.sr is not None:
            r = max(-self.sr, min(self.sr, r))
        return r

    def ritmo(self, vdif, vo, modo):
        """``modo`` = 0 lineal, ±1 saturado en ±Vsat (salida congelada)."""
        return 0.0 if modo else self.libre(vdif, vo)


class _Diodos:
    def __init__(self, rg, rf1, rf2, is_, n, vt):
        self.rg, self.rf1, self.rf2 = rg, rf1, rf2
        self.is_, self.nvt = is_, n * vt

    def i(self, vd):
        return vd / self.rf2 + 2 * self.is_ * math.sinh(vd / self.nvt)

    def di(self, vd):
        return 1 / self.rf2 + 2 * self.is_ * math.cosh(vd / self.nvt) / self.nvt


def _rk4(f, y, h):
    k1 = f(y)
    k2 = f([a + h / 2 * b for a, b in zip(y, k1)])
    k3 = f([a + h / 2 * b for a, b in zip(y, k2)])
    k4 = f([a + h * b for a, b in zip(y, k3)])
    return [a + h / 6 * (b + 2 * c + 2 * d + e) for a, b, c, d, e in zip(y, k1, k2, k3, k4)]


def _biseca(g, h):
    """Menor fracción ``θ ∈ (0, h]`` (60 bisecciones) con ``g(θ) ≥ 0``, sabiendo ``g(h) ≥ 0``."""
    lo, hi = 0.0, h
    for _ in range(60):
        m = (lo + hi) / 2
        if g(m) < 0:
            lo = m
        else:
            hi = m
    return hi


class _Modelo:
    """``f(y, modo)``, ``vo(y)``, ``libre(y)`` (ritmo del op-amp sin saturación) y ``vsat``."""

    def __init__(self, f, vo, libre, vsat):
        self.f, self.vo, self.libre, self.vsat = f, vo, libre, vsat

    def modo_de(self, y):
        if self.vsat is None:
            return 0
        v = self.vo(y)
        s = 1 if v > 0 else -1
        return s if abs(v) >= self.vsat * (1 - 1e-12) and s * self.libre(y) > 0 else 0

    def paso(self, y, h, modo):
        """Un paso RK4 que se detiene en la entrada o salida de la saturación (bisección)."""
        fm = lambda z: self.f(z, modo)
        yn = _rk4(fm, y, h)
        if self.vsat is not None:
            if modo == 0 and abs(self.vo(yn)) > self.vsat:
                s = 1 if self.vo(yn) > 0 else -1
                th = _biseca(lambda m: s * self.vo(_rk4(fm, y, m)) - self.vsat, h)
                return _rk4(fm, y, th), th, s
            if modo != 0 and modo * self.libre(yn) < 0:
                th = _biseca(lambda m: -modo * self.libre(_rk4(fm, y, m)), h)
                return _rk4(fm, y, th), th, 0
        return yn, h, modo


def _vuelta(mod, y0, h, idx, salida, tmax):
    """Integra desde ``y0`` (en la sección, ``y[idx] = 0`` subiendo) hasta el siguiente cruce
    ascendente. Devuelve (estado en el cruce, periodo, muestras (t, salida))."""
    y, t = list(y0), 0.0
    modo = mod.modo_de(y)
    ts, vs = [0.0], [salida(y)]
    armado = False
    while t < tmax:
        yn, dt, modo_n = mod.paso(y, h, modo)
        if not armado and yn[idx] < 0:
            armado = True
        if armado and y[idx] < 0 <= yn[idx]:
            fm = lambda z, m0=modo: mod.f(z, m0)
            th = _biseca(lambda m: _rk4(fm, y, m)[idx], dt)
            yc = _rk4(fm, y, th)
            ts.append(t + th)
            vs.append(salida(yc))
            return yc, t + th, (ts, vs)
        y, t, modo = yn, t + dt, modo_n
        ts.append(t)
        vs.append(salida(y))
    raise EntradaInvalida("no se encontró el cruce de la sección (¿no oscila?)")


def _fourier(ts, vs, T, kmax=9):
    ts, vs = np.asarray(ts), np.asarray(vs)
    out = []
    for k in range(1, kmax + 1, 2):
        w = 2 * np.pi * k / T
        a = np.trapezoid(vs * np.cos(w * ts), ts) * 2 / T
        b = np.trapezoid(vs * np.sin(w * ts), ts) * 2 / T
        out.append(math.hypot(a, b))
    return out


def _ciclo(mod, y0, idx, libres, T0, h, salida, tol_newton=1e-10):
    """Ciclo límite por disparo: ``libres`` son los índices del estado que se ajustan.

    Transitorio hasta que el estado en la sección cambia poco de una vuelta a otra (o 400 vueltas),
    después Newton amortiguado sobre ``P(z) − z``. Si la oscilación se extingue, falla cerrado.
    """
    y = list(y0)
    pico0 = None
    for k in range(400):
        yn, T, (_ts, vs) = _vuelta(mod, y, h, idx, salida, 4 * T0)
        pico = max(abs(v) for v in vs)
        pico0 = pico if pico0 is None else pico0
        cambio = max(abs(yn[i] - y[i]) for i in libres)
        y = yn
        if pico < 1e-6 * pico0:
            raise EntradaInvalida("no oscila: la oscilación se extingue con este op-amp "
                                  "(la ganancia de lazo no llega a la necesaria)")
        if k >= 5 and cambio <= 1e-6 * max(abs(y[i]) for i in libres):
            break
    escala = max(abs(y[i]) for i in libres)

    def residuo(z):
        zp, _T, _m = _vuelta(mod, z, h, idx, salida, 4 * T0)
        return zp, np.array([zp[i] - z[i] for i in libres])

    yp, r = residuo(y)
    J = np.eye(len(libres))
    for _it in range(40):
        if np.max(np.abs(r)) <= tol_newton * escala:
            break
        J = np.zeros((len(libres), len(libres)))
        for j, ij in enumerate(libres):
            d = 1e-7 * escala
            yd = list(y)
            yd[ij] += d
            ypd, _r = residuo(yd)
            J[:, j] = [(ypd[i] - yp[i]) / d for i in libres]
        paso = np.linalg.solve(J - np.eye(len(libres)), -r)
        lam = 1.0
        while True:                                   # amortiguamiento: no empeorar el residuo
            z = list(y)
            for j, ij in enumerate(libres):
                z[ij] += lam * paso[j]
            z[idx] = 0.0
            zp, rz = residuo(z)
            if np.max(np.abs(rz)) < np.max(np.abs(r)) or lam < 1e-3:
                break
            lam /= 2
        y, yp, r = z, zp, rz
    else:
        raise EntradaInvalida("el disparo (Newton) no convergió")
    if not np.any(J != np.eye(len(libres))):          # convergió sin Newton: jacobiano aparte
        for j, ij in enumerate(libres):
            d = 1e-7 * escala
            yd = list(y)
            yd[ij] += d
            ypd, _r = residuo(yd)
            J[:, j] = [(ypd[i] - yp[i]) / d for i in libres]
    _yp, T, (ts, vs) = _vuelta(mod, y, h, idx, salida, 4 * T0)
    if max(abs(v) for v in vs) < 1e-9:
        raise EntradaInvalida("no oscila: el ciclo encontrado es el reposo")
    floquet = np.abs(np.linalg.eigvals(J))
    return y, T, ts, vs, float(np.max(np.abs(r)) / escala), floquet


def _resultado(calc, T0, wt, tol):
    pasos = max(4000.0, 2 * wt * T0)
    a = calc(T0 / pasos)
    b = calc(T0 / (2 * pasos))
    dA = abs(b["A_fund"] / a["A_fund"] - 1)
    dT = abs(b["T"] / a["T"] - 1)
    if dA > tol or dT > tol:
        raise EntradaInvalida(f"sin verificar: con h/2 la amplitud cambia {dA:.2e} y el periodo "
                              f"{dT:.2e} (tolerancia {tol:.0e})")
    if b["floquet_max"] >= 1:
        raise EntradaInvalida(f"ciclo límite inestable (multiplicador de Floquet {b['floquet_max']})")
    b["error_estimado_A"], b["error_estimado_T"] = dA, dT
    b["verificacion"] = (
        ("disparo convergido (Newton)", b["residuo"] < 1e-8, f"residuo relativo {b['residuo']:.1e}"),
        ("h y h/2 coinciden", True, f"ΔA/A = {dA:.1e}, ΔT/T = {dT:.1e} ≤ {tol:.0e}"),
        ("ciclo estable (|μ| < 1)", True, f"máx |μ| = {b['floquet_max']:.6f}"),
    )
    return b


def ciclo_limite_wien(r, c, rg, rf1, rf2, *, gbw, a0=None, sr=None, vsat=None, is_="1e-14",
                      n="1", vt="0.025852", tol="1e-5") -> dict:
    """Ciclo límite del Wien (no inversor, diodos sobre Rf2) con op-amp real."""
    R, C, RG, RF1, RF2 = (_f(x, q) for x, q in ((r, "R"), (c, "C"), (rg, "Rg"), (rf1, "Rf1"), (rf2, "Rf2")))
    IS, N, VT, TOL = _f(is_, "Is"), _f(n, "n"), _f(vt, "VT"), _f(tol, "tol")
    if min(R, C, RG, RF2, IS, N, VT, TOL) <= 0 or RF1 < 0:
        raise EntradaInvalida("R, C, Rg, Rf2, Is, n, VT y tol positivos; Rf1 ≥ 0")
    op = _OpAmp(gbw, a0, sr, vsat)
    if 1 + (RF1 + RF2) / RG <= 3:
        raise EntradaInvalida("no arranca: 1 + (Rf1+Rf2)/Rg ≤ 3")
    if 1 + RF1 / RG >= 3 and op.vsat is None:
        raise EntradaInvalida("no limita: 1 + Rf1/Rg ≥ 3 y sin Vsat")
    D = _Diodos(RG, RF1, RF2, IS, N, VT)
    vo_de = lambda vd: D.i(vd) * (RG + RF1) + vd

    def f(y, modo):
        u1, vp, vd = y
        i = D.i(vd)
        vo = i * (RG + RF1) + vd
        ic = (vo - u1 - vp) / R
        ritmo = op.ritmo(vp - i * RG, vo, modo)
        return [ic / C, (ic - vp / R) / C, ritmo / (D.di(vd) * (RG + RF1) + 1)]

    mod = _Modelo(f, lambda y: vo_de(y[2]), lambda y: op.libre(y[1] - D.i(y[2]) * RG, vo_de(y[2])), op.vsat)

    T0 = 2 * math.pi * R * C

    def calc(h):
        y0 = [0.0, 0.0, 0.3]                          # arranque con los diodos conduciendo
        y, T, ts, vs, res, floq = _ciclo(mod, y0, 1, [0, 2], T0, h, lambda y: vo_de(y[2]))
        arm = _fourier(ts, vs, T)
        return {"T": T, "f": 1 / T, "A_fund": arm[0], "Vout_pico": max(abs(v) for v in vs),
                "THD": math.sqrt(sum(a * a for a in arm[1:])) / arm[0], "armonicos": arm,
                "residuo": res, "floquet_max": float(np.max(floq)) if len(floq) else 0.0,
                "estado_seccion": list(y)}

    out = _resultado(calc, T0, op.wt, TOL)
    out["f_lineal_ideal"] = 1 / T0
    out["convencion"] = ("ciclo límite exacto del modelo (sin balance armónico) en doble precisión; "
                         "A_fund y THD son los de v_o; op-amp de polo dominante con SR y Vsat")
    return out


def ciclo_limite_desfase(r, c, rg, rf1, rf2, *, gbw, a0=None, sr=None, vsat=None,
                         topologia="alta_impedancia", is_="1e-14", n="1", vt="0.025852",
                         tol="1e-5") -> dict:
    """Ciclo límite del desfase RC (tres C serie, R a masa) con inversor real.

    ``alta_impedancia``: la tercera R (= R) va a masa y ``Rg`` toma ``v₃`` a través de un seguidor
    ideal; ``rg_ultima_r``: la tercera R es ``Rg`` hacia ``v₋`` (que ya no es masa virtual exacta).
    """
    R, C, RG, RF1, RF2 = (_f(x, q) for x, q in ((r, "R"), (c, "C"), (rg, "Rg"), (rf1, "Rf1"), (rf2, "Rf2")))
    IS, N, VT, TOL = _f(is_, "Is"), _f(n, "n"), _f(vt, "VT"), _f(tol, "tol")
    if min(R, C, RG, RF2, IS, N, VT, TOL) <= 0 or RF1 < 0:
        raise EntradaInvalida("R, C, Rg, Rf2, Is, n, VT y tol positivos; Rf1 ≥ 0")
    if topologia not in ("alta_impedancia", "rg_ultima_r"):
        raise EntradaInvalida("topologia: 'alta_impedancia' o 'rg_ultima_r'")
    op = _OpAmp(gbw, a0, sr, vsat)
    k = 1.0 if topologia == "alta_impedancia" else RG / R
    necesaria = 3 * (k + 1) * (k + 4) / k - 1
    if (RF1 + RF2) / RG <= necesaria:
        raise EntradaInvalida(f"no arranca: (Rf1+Rf2)/Rg ≤ {necesaria}")
    if RF1 / RG >= necesaria and op.vsat is None:
        raise EntradaInvalida(f"no limita: Rf1/Rg ≥ {necesaria} y sin Vsat")
    D = _Diodos(RG, RF1, RF2, IS, N, VT)
    psi = lambda vd: D.i(vd) * (RG + RF1) + vd          # v₃ − v_o = Ψ = −U
    dpsi = lambda vd: D.di(vd) * (RG + RF1) + 1

    def f(y, modo):
        u1, u2, vd, vo = y
        i = D.i(vd)
        v3 = vo + psi(vd)
        u3 = -psi(vd) - u1 - u2
        v2 = v3 + u3
        v1 = v2 + u2
        i3 = v3 / R if topologia == "alta_impedancia" else i
        i2 = i3 + v2 / R
        i1 = i2 + v1 / R
        vm = v3 - i * RG
        return [i1 / C, i2 / C, -(i1 + i2 + i3) / (C * dpsi(vd)), op.ritmo(-vm, vo, modo)]

    # v₋ = v_o + i·Rf1 + v_d (rama de realimentación)
    mod = _Modelo(f, lambda y: y[3], lambda y: op.libre(-(y[3] + D.i(y[2]) * RF1 + y[2]), y[3]), op.vsat)

    T0 = 2 * math.pi * R * C * math.sqrt(3 * (k + 1))

    def calc(h):
        y0 = [0.0, 0.0, 0.0, 0.0]
        y0[2] = 0.3                                   # arranque con los diodos conduciendo
        y, T, ts, vs, res, floq = _ciclo(mod, y0, 3, [0, 1, 2], T0, h, lambda y: y[3])
        arm = _fourier(ts, vs, T)
        return {"T": T, "f": 1 / T, "A_fund": arm[0], "Vout_pico": max(abs(v) for v in vs),
                "THD": math.sqrt(sum(a * a for a in arm[1:])) / arm[0], "armonicos": arm,
                "residuo": res, "floquet_max": float(np.max(floq)) if len(floq) else 0.0,
                "estado_seccion": list(y)}

    out = _resultado(calc, T0, op.wt, TOL)
    out["f_lineal_ideal"] = 1 / T0
    out["ganancia_necesaria_ideal"] = necesaria
    out["convencion"] = ("ciclo límite exacto del modelo (sin balance armónico) en doble precisión; "
                         "A_fund y THD son los de v_o; op-amp de polo dominante con SR y Vsat")
    return out


# --- cuadratura con limitador: ciclo límite exacto y tamaño del error del balance armónico ---------

def _i_limitador(v, rd, is_, nvt):
    """Corriente de dos diodos en antiparalelo con ``Rd`` en serie (doble precisión)."""
    if v == 0:
        return 0.0
    if rd == 0:
        return 2 * is_ * math.sinh(v / nvt)
    s, a = (1.0 if v > 0 else -1.0), abs(v)
    lo, hi = 0.0, a / rd
    i = min(hi, 2 * is_ * math.expm1(a / nvt))
    for _ in range(200):
        f = i * rd + nvt * math.asinh(i / (2 * is_)) - a
        if f > 0:
            hi = i
        else:
            lo = i
        d = rd + nvt / math.sqrt(i * i + 4 * is_ * is_)
        nuevo = i - f / d
        if not (lo < nuevo < hi):
            nuevo = (lo + hi) / 2
        if abs(nuevo - i) <= 1e-15 * max(i, is_):
            return s * nuevo
        i = nuevo
    return s * i


def ciclo_exacto_cuadratura(r, c, rn, *, rd="0", is_="1e-14", n="1", vt="0.025852", tol="1e-7") -> dict:
    """Ciclo límite **exacto** del modelo de ``cuadratura_amplitud`` (mismas ecuaciones, sin balance
    armónico): ``τ·x₁' = x₂ + (R/Rn)·x₁``, ``τ·x₂' = −x₁ − R·i_L(x₂)``. Disparo sobre ``x₂ = 0``
    ascendente; error estimado con ``h/2`` (falla cerrado si supera ``tol``)."""
    R, C, RN, RD = _f(r, "R"), _f(c, "C"), _f(rn, "Rn"), _f(rd, "Rd")
    IS, NVT, TOL = _f(is_, "Is"), _f(n, "n") * _f(vt, "VT"), _f(tol, "tol")
    if min(R, C, RN, IS, NVT, TOL) <= 0 or RD < 0:
        raise EntradaInvalida("R, C, Rn, Is, n, VT y tol positivos; Rd ≥ 0")
    if R >= RN or (RD > 0 and RD >= RN) or 1 / (RD + NVT / (2 * IS)) >= 1 / RN:
        raise EntradaInvalida("fuera del dominio de oscilación (R < Rn, Rd < Rn y G(0) < 1/Rn)")
    tau, a1 = R * C, R / RN

    def f(y, _modo):
        x1, x2 = y
        return [(x2 + a1 * x1) / tau, (-x1 - R * _i_limitador(x2, RD, IS, NVT)) / tau]

    mod = _Modelo(f, lambda y: y[1], lambda y: 0.0, None)
    T0 = 2 * math.pi * tau / math.sqrt(1 - a1 * a1)

    def calc(h):
        # arranque en la amplitud a la que el limitador iguala 1/Rn con su pendiente media
        y, T, ts, vs, res, floq = _ciclo(mod, [-0.5, 0.0], 1, [0], T0, h, lambda y: y[1])
        arm = _fourier(ts, vs, T)
        return {"T": T, "f": 1 / T, "A_fund": arm[0], "Vout_pico": max(abs(v) for v in vs),
                "THD": math.sqrt(sum(a * a for a in arm[1:])) / arm[0], "armonicos": arm,
                "residuo": res, "floquet_max": float(np.max(floq)), "estado_seccion": list(y)}

    out = _resultado(calc, T0, 0.0, TOL)
    out["convencion"] = "ciclo límite exacto de x₂ (doble precisión); A_fund es el fundamental de x₂"
    return out


def error_balance_cuadratura(r, c, rn, *, rd="0", is_="1e-14", n="1", vt="0.025852", tol="1e-7") -> dict:
    """Tamaño **calculado** del error del balance de primer armónico de la cuadratura: compara
    ``amplitud_cuadratura_limitador`` con el ciclo límite exacto del mismo modelo. El error que se
    informa es una diferencia medida (con el error numérico del ciclo exacto, ``≤ tol``, al lado),
    no una cota analítica válida para otros parámetros."""
    from academic_core.domain.circuits.circuits.cuadratura_amplitud import amplitud_cuadratura_limitador

    hb = amplitud_cuadratura_limitador(r, c, rn, rd=rd, is_=is_, n=n, vt=vt)
    ex = ciclo_exacto_cuadratura(r, c, rn, rd=rd, is_=is_, n=n, vt=vt, tol=tol)
    eA = float(hb["A"]) / ex["A_fund"] - 1
    ef = float(hb["f0"]) / ex["f"] - 1
    return {
        "A_balance": float(hb["A"]), "A_exacta_fundamental": ex["A_fund"], "error_relativo_A": eA,
        "f_balance": float(hb["f0"]), "f_exacta": ex["f"], "error_relativo_f": ef,
        "THD_x2_exacta": ex["THD"], "error_numerico_A": ex["error_estimado_A"],
        "error_numerico_f": ex["error_estimado_T"],
        "verificacion": ex["verificacion"] + (
            ("el error del balance supera el numérico (es medible)",
             abs(eA) > 10 * ex["error_estimado_A"] and abs(ef) > 10 * ex["error_estimado_T"],
             f"|ΔA| = {abs(eA):.2e} frente a {ex['error_estimado_A']:.1e}; "
             f"|Δf| = {abs(ef):.2e} frente a {ex['error_estimado_T']:.1e}"),),
    }
