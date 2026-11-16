# SPDX-License-Identifier: MIT
"""CI-AN-36/37: ciclo límite de Wien y desfase RC con un macromodelo de op-amp más completo.

Amplía ``ciclo_limite_opamp`` con:

* **polo secundario** ``f2``: la salida interna sigue a la etapa de ganancia con
  ``dv_a/dt = ω₂·(x − v_a)``;
* **impedancia de entrada** diferencial ``rin`` (entre v₊ y v₋) y de modo común ``rcm`` (de cada
  entrada a masa);
* **impedancia de salida** ``ro`` en serie con la salida interna ``v_a``;
* **retardo de recuperación** ``t_rec``: tras dejar de empujar contra el raíl, la etapa de ganancia
  sigue congelada ``t_rec`` segundos antes de volver a la zona lineal.

Etapa de ganancia (estado ``x``): ``dx/dt = ω_t·(v₊ − v₋)`` (o ``ω_p·(A₀·(v₊ − v₋) − x)`` con
``A₀``), recortada a ``±SR``; la saturación limita ``x`` a ``±V_sat`` (modos híbridos: lineal,
saturado y recuperación, con los cambios localizados por bisección dentro del paso). Sin polo
secundario, ``v_a = x``.

Las tensiones de nudo no ligadas a condensadores son **algebraicas** y se resuelven en cada
evaluación: en el Wien, la tensión ``v_d`` de los diodos (Newton escalar con salvaguarda de
bisección, monótono); en el desfase, ``v_d`` (y ``v_o`` si ``ro > 0``) con Newton 2×2
amortiguado. Ciclo límite por disparo y error estimado con ``h/2`` como en ``ciclo_limite_opamp``.

Validez: ``t_rec`` ha de ser menor que T/8 (la recuperación no puede alcanzar la sección de
Poincaré); si no, falla cerrado. No modela: corriente de polarización ni offset, limitación de
corriente de salida, ruido, polos más allá del segundo, dependencia de la recuperación con la
profundidad de la saturación (el retardo es fijo).
"""

from __future__ import annotations

import math

import numpy as np

from .ciclo_limite_opamp import _biseca, _ciclo, _f, _fourier, _resultado, _rk4
from .contrato import EntradaInvalida

__all__ = ["ciclo_limite_desfase_real", "ciclo_limite_wien_real"]


class _Macro:
    def __init__(self, gbw, a0, sr, vsat, f2, ro, rin, rcm, t_rec):
        self.wt = 2 * math.pi * _f(gbw, "GBW")
        self.a0 = None if a0 is None else _f(a0, "A0")
        self.sr = None if sr is None else _f(sr, "SR")
        self.vsat = None if vsat is None else _f(vsat, "Vsat")
        self.w2 = None if f2 is None else 2 * math.pi * _f(f2, "f2")
        self.ro = _f(ro, "Ro")
        self.gin = 0.0 if rin is None else 1 / _f(rin, "Rin")
        self.gcm = 0.0 if rcm is None else 1 / _f(rcm, "Rcm")
        self.t_rec = _f(t_rec, "t_rec")
        if self.wt <= 0 or (self.a0 is not None and self.a0 <= 1) or (self.sr is not None and self.sr <= 0) \
                or (self.vsat is not None and self.vsat <= 0) or (self.w2 is not None and self.w2 <= 0) \
                or self.ro < 0 or self.gin < 0 or self.gcm < 0 or self.t_rec < 0:
            raise EntradaInvalida("GBW, f2, Rin, Rcm, SR, Vsat > 0; A0 > 1; Ro, t_rec ≥ 0")
        if self.t_rec > 0 and self.vsat is None:
            raise EntradaInvalida("t_rec sin Vsat no tiene efecto: dé Vsat")

    def libre(self, vdif, x):
        r = self.wt * vdif if self.a0 is None else self.wt / self.a0 * (self.a0 * vdif - x)
        if self.sr is not None:
            r = max(-self.sr, min(self.sr, r))
        return r


class _ModeloReal:
    """Modos: 0 lineal, ±1 saturado, ±2 recuperando (``x`` congelada, reloj en ``y[-1]``)."""

    def __init__(self, f, ix, libre, vsat, t_rec):
        self.f, self.ix, self.libre_y, self.vsat, self.t_rec = f, ix, libre, vsat, t_rec

    def vo(self, y):
        return y[self.ix]

    def libre(self, y):
        return self.libre_y(y)

    def modo_de(self, y):
        if self.vsat is None:
            return 0
        v = y[self.ix]
        s = 1 if v > 0 else -1
        return s if abs(v) >= self.vsat * (1 - 1e-12) and s * self.libre_y(y) > 0 else 0

    def paso(self, y, h, modo):
        fm = lambda z: self.f(z, modo)
        yn = _rk4(fm, y, h)
        if self.vsat is None:
            return yn, h, modo
        if modo == 0 and abs(yn[self.ix]) > self.vsat:
            s = 1 if yn[self.ix] > 0 else -1
            th = _biseca(lambda m: s * _rk4(fm, y, m)[self.ix] - self.vsat, h)
            return _rk4(fm, y, th), th, s
        if abs(modo) == 1 and modo * self.libre_y(yn) < 0:
            th = _biseca(lambda m: -modo * self.libre_y(_rk4(fm, y, m)), h)
            ye = _rk4(fm, y, th)
            if self.t_rec > 0:
                ye[-1] = 0.0
                return ye, th, 2 * modo
            return ye, th, 0
        if abs(modo) == 2 and yn[-1] >= self.t_rec:
            th = max(0.0, self.t_rec - y[-1])
            ye = _rk4(fm, y, th)
            ye[-1] = 0.0
            return ye, th, 0
        return yn, h, modo


def _comun(r, c, rg, rf1, rf2, is_, n, vt, tol):
    R, C, RG, RF1, RF2 = (_f(x, q) for x, q in ((r, "R"), (c, "C"), (rg, "Rg"), (rf1, "Rf1"), (rf2, "Rf2")))
    IS, NVT, TOL = _f(is_, "Is"), _f(n, "n") * _f(vt, "VT"), _f(tol, "tol")
    if min(R, C, RG, RF2, IS, NVT, TOL) <= 0 or RF1 < 0:
        raise EntradaInvalida("R, C, Rg, Rf2, Is, n, VT y tol positivos; Rf1 ≥ 0")
    i = lambda d: d / RF2 + 2 * IS * math.sinh(d / NVT)
    di = lambda d: 1 / RF2 + 2 * IS * math.cosh(d / NVT) / NVT
    return R, C, RG, RF1, RF2, TOL, i, di


def _raiz_monotona(F, x0, escala, dF=None):
    """Raíz de F decreciente. Con ``dF``: Newton desde ``x0`` (arranque en caliente) con el paso
    limitado a ``escala`` y salvaguarda de bisección en cuanto hay corchete. Sin ``dF`` (o si Newton
    no converge): corchete por expansión y bisección con Newton numérico."""
    if dF is not None:
        x, lo, hi = x0, -math.inf, math.inf
        for _ in range(60):
            fx = F(x)
            if fx > 0:
                lo = x
            elif fx < 0:
                hi = x
            else:
                return x
            d = dF(x)
            paso = -fx / d if d < 0 else escala * (1 if fx > 0 else -1)
            paso = max(-escala, min(escala, paso))
            nuevo = x + paso
            if not (lo < nuevo < hi) and math.isfinite(lo) and math.isfinite(hi):
                nuevo = (lo + hi) / 2
            elif not (lo < nuevo < hi):            # corchete incompleto: medio paso hacia el lado conocido
                nuevo = (x + (lo if math.isfinite(lo) else hi)) / 2
            if abs(nuevo - x) <= 1e-13 * max(1e-3, abs(x)):   # convergencia cuadrática: el
                return nuevo                                  # error tras este paso es ~1e-26
            x = nuevo
    f0 = F(x0)
    if f0 == 0:
        return x0
    paso = escala
    lo = hi = x0
    if f0 > 0:
        while F(hi) > 0:
            lo, hi = hi, hi + paso
            paso *= 2
    else:
        while F(lo) < 0:
            hi, lo = lo, lo - paso
            paso *= 2
    x = (lo + hi) / 2
    for _ in range(200):
        if F(x) > 0:
            lo = x
        else:
            hi = x
        x = (lo + hi) / 2
        if hi - lo <= 1e-15 * max(1.0, abs(x)):
            break
    return x


def ciclo_limite_wien_real(r, c, rg, rf1, rf2, *, gbw, a0=None, sr=None, vsat=None, f2=None, ro="0",
                           rin=None, rcm=None, t_rec="0", is_="1e-14", n="1", vt="0.025852",
                           tol="1e-5") -> dict:
    """Ciclo límite del Wien con el macromodelo (polo secundario, Rin, Rcm, Ro, recuperación)."""
    R, C, RG, RF1, RF2, TOL, i, _di = _comun(r, c, rg, rf1, rf2, is_, n, vt, tol)
    op = _Macro(gbw, a0, sr, vsat, f2, ro, rin, rcm, t_rec)
    if 1 + (RF1 + RF2) / RG <= 3:
        raise EntradaInvalida("no arranca: 1 + (Rf1+Rf2)/Rg ≤ 3")
    if 1 + RF1 / RG >= 3 and op.vsat is None:
        raise EntradaInvalida("no limita: 1 + Rf1/Rg ≥ 3 y sin Vsat")
    T0 = 2 * math.pi * R * C
    if op.t_rec >= T0 / 8:
        raise EntradaInvalida("t_rec ≥ T/8: la recuperación alcanzaría la sección (fuera del modelo)")
    gm = 1 / RG + op.gcm + op.gin
    cache = [0.0]
    con2 = op.w2 is not None
    # estado: u1, vp, x, [va], reloj

    def nudos(u1, vp, va):
        def vo_de(vd):
            ifb = i(vd)
            vm = (ifb + vp * op.gin) / gm
            return vm + vd + ifb * RF1, vm, ifb
        dvo = lambda vd: _di(vd) * (1 / gm + RF1) + 1
        if op.ro == 0:
            F = lambda vd: va - vo_de(vd)[0]
            dF = lambda vd: -dvo(vd)
        else:
            go = 1 / op.ro

            def F(vd):
                vo, _vm, ifb = vo_de(vd)
                return (va - vo) * go - ifb - (vo - u1 - vp) / R
            dF = lambda vd: -dvo(vd) * (go + 1 / R) - _di(vd)
        vd = _raiz_monotona(F, cache[0], 0.1, dF)
        cache[0] = vd
        vo, vm, _ifb = vo_de(vd)
        return vo, vm

    def f(y, modo):
        u1, vp, x = y[0], y[1], y[2]
        va = y[3] if con2 else x
        vo, vm = nudos(u1, vp, va)
        ir1 = (vo - u1 - vp) / R
        dx = 0.0 if modo else op.libre(vp - vm, x)
        d = [ir1 / C, (ir1 - vp / R - (vp - vm) * op.gin - vp * op.gcm) / C, dx]
        if con2:
            d.append(op.w2 * (x - va))
        d.append(1.0 if abs(modo) == 2 else 0.0)
        return d

    def libre(y):
        va = y[3] if con2 else y[2]
        vo, vm = nudos(y[0], y[1], va)
        return op.libre(y[1] - vm, y[2])

    mod = _ModeloReal(f, 2, libre, op.vsat, op.t_rec)
    salida = lambda y: nudos(y[0], y[1], y[3] if con2 else y[2])[0]
    libres = [0, 2, 3] if con2 else [0, 2]

    def calc(h):
        y0 = [0.0, 0.0, 1.0] + ([1.0] if con2 else []) + [0.0]
        y, T, ts, vs, res, floq = _ciclo(mod, y0, 1, libres, T0, h, salida)
        arm = _fourier(ts, vs, T)
        return {"T": T, "f": 1 / T, "A_fund": arm[0], "Vout_pico": max(abs(v) for v in vs),
                "THD": math.sqrt(sum(a * a for a in arm[1:])) / arm[0], "armonicos": arm,
                "residuo": res, "floquet_max": float(np.max(floq)), "estado_seccion": list(y)}

    wmax = max(op.wt, op.w2 or 0.0, (op.wt if op.ro == 0 else op.wt))
    out = _resultado(calc, T0, wmax, TOL)
    out["convencion"] = ("ciclo límite exacto del modelo con macromodelo de op-amp (doble precisión); "
                         "A_fund, THD y Vout_pico son los de la salida v_o tras Ro")
    return out


def ciclo_limite_desfase_real(r, c, rg, rf1, rf2, *, gbw, a0=None, sr=None, vsat=None, f2=None, ro="0",
                              rin=None, rcm=None, t_rec="0", topologia="alta_impedancia", is_="1e-14",
                              n="1", vt="0.025852", tol="1e-5") -> dict:
    """Ciclo límite del desfase RC (inversor, v₊ a masa) con el macromodelo."""
    R, C, RG, RF1, RF2, TOL, i, _di = _comun(r, c, rg, rf1, rf2, is_, n, vt, tol)
    if topologia not in ("alta_impedancia", "rg_ultima_r"):
        raise EntradaInvalida("topologia: 'alta_impedancia' o 'rg_ultima_r'")
    op = _Macro(gbw, a0, sr, vsat, f2, ro, rin, rcm, t_rec)
    k = 1.0 if topologia == "alta_impedancia" else RG / R
    necesaria = 3 * (k + 1) * (k + 4) / k - 1
    if (RF1 + RF2) / RG <= necesaria:
        raise EntradaInvalida(f"no arranca: (Rf1+Rf2)/Rg ≤ {necesaria}")
    if RF1 / RG >= necesaria and op.vsat is None:
        raise EntradaInvalida(f"no limita: Rf1/Rg ≥ {necesaria} y sin Vsat")
    T0 = 2 * math.pi * R * C * math.sqrt(3 * (k + 1))
    if op.t_rec >= T0 / 8:
        raise EntradaInvalida("t_rec ≥ T/8: la recuperación alcanzaría la sección (fuera del modelo)")
    gt = 1 / RG + op.gin + op.gcm                # v₊ = 0: Rin y Rcm de v₋ a masa
    con2 = op.w2 is not None
    cache = [0.0, 0.0]
    # estado: u1, u2, u3, x, [va], reloj

    def escalera(vo, vm, u1, u2, u3):
        v3 = vo - (u1 + u2 + u3)
        v2 = v3 + u3
        v1 = v2 + u2
        i3 = v3 / R if topologia == "alta_impedancia" else (v3 - vm) / RG
        i2 = i3 + v2 / R
        i1 = i2 + v1 / R
        return v3, i1, i2, i3

    def resid(vd, vo, u1, u2, u3, va):
        ifb = i(vd)
        v3 = vo - (u1 + u2 + u3)
        vm = (v3 / RG - ifb) / gt                 # KCL en v₋
        r1 = vm - vo - ifb * RF1 - vd             # rama de realimentación
        if op.ro == 0:
            return r1, va - vo, vm, ifb
        _v3, i1, _i2, _i3 = escalera(vo, vm, u1, u2, u3)
        return r1, (va - vo) / op.ro + ifb - i1, vm, ifb

    def nudos(u1, u2, u3, va):
        if op.ro == 0:
            vo = va
            F = lambda vd: resid(vd, vo, u1, u2, u3, va)[0]
            dF = lambda vd: -_di(vd) * (1 / gt + RF1) - 1
            vd = _raiz_monotona(F, cache[0], 0.1, dF)
            cache[0] = vd
        else:
            vd, vo = cache
            for _ in range(60):                   # Newton 2×2 amortiguado
                r1, r2, _vm, _ifb = resid(vd, vo, u1, u2, u3, va)
                n0 = abs(r1) + abs(r2) * op.ro
                if n0 <= 1e-14 * max(1.0, abs(vo)):
                    break
                e = 1e-8
                a11, a21 = [(p - q) / e for p, q in zip(resid(vd + e, vo, u1, u2, u3, va)[:2], (r1, r2))]
                a12, a22 = [(p - q) / e for p, q in zip(resid(vd, vo + e, u1, u2, u3, va)[:2], (r1, r2))]
                det = a11 * a22 - a12 * a21
                dvd = (-r1 * a22 + r2 * a12) / det
                dvo = (-r2 * a11 + r1 * a21) / det
                lam = 1.0
                while lam > 1e-4:
                    q1, q2, _a, _b = resid(vd + lam * dvd, vo + lam * dvo, u1, u2, u3, va)
                    if abs(q1) + abs(q2) * op.ro < n0:
                        break
                    lam /= 2
                vd, vo = vd + lam * dvd, vo + lam * dvo
            else:
                raise EntradaInvalida("el nudo de salida no converge (Ro)")
            cache[0], cache[1] = vd, vo
        _r1, _r2, vm, _ifb = resid(vd, vo, u1, u2, u3, va)
        return vo, vm

    def f(y, modo):
        u1, u2, u3, x = y[0], y[1], y[2], y[3]
        va = y[4] if con2 else x
        vo, vm = nudos(u1, u2, u3, va)
        _v3, i1, i2, i3 = escalera(vo, vm, u1, u2, u3)
        dx = 0.0 if modo else op.libre(-vm, x)
        d = [i1 / C, i2 / C, i3 / C, dx]
        if con2:
            d.append(op.w2 * (x - va))
        d.append(1.0 if abs(modo) == 2 else 0.0)
        return d

    def libre(y):
        vo, vm = nudos(y[0], y[1], y[2], y[4] if con2 else y[3])
        return op.libre(-vm, y[3])

    mod = _ModeloReal(f, 3, libre, op.vsat, op.t_rec)
    salida = lambda y: nudos(y[0], y[1], y[2], y[4] if con2 else y[3])[0]
    libres = [0, 1, 2, 4] if con2 else [0, 1, 2]

    def calc(h):
        y0 = [0.3, -0.2, 0.1, 0.0] + ([0.0] if con2 else []) + [0.0]
        y, T, ts, vs, res, floq = _ciclo(mod, y0, 3, libres, T0, h, salida)
        arm = _fourier(ts, vs, T)
        return {"T": T, "f": 1 / T, "A_fund": arm[0], "Vout_pico": max(abs(v) for v in vs),
                "THD": math.sqrt(sum(a * a for a in arm[1:])) / arm[0], "armonicos": arm,
                "residuo": res, "floquet_max": float(np.max(floq)), "estado_seccion": list(y)}

    out = _resultado(calc, T0, max(op.wt, op.w2 or 0.0), TOL)
    out["ganancia_necesaria_ideal"] = necesaria
    out["convencion"] = ("ciclo límite exacto del modelo con macromodelo de op-amp (doble precisión); "
                         "A_fund, THD y Vout_pico son los de la salida v_o tras Ro")
    return out
