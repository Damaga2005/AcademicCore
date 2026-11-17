# SPDX-License-Identifier: MIT
"""CI-AN-36/37: ciclo límite de Wien y desfase RC con un macromodelo de op-amp más completo.

Amplía ``ciclo_limite_opamp`` con:

* **polos no dominantes** ``polos = (f2, f3, …)`` (o ``f2`` solo): una cascada de etapas de primer
  orden tras la de ganancia, ``dp₁/dt = ω₂·(x − p₁)``, ``dp_k/dt = ω_{k+1}·(p_{k−1} − p_k)``; la
  última es la salida interna ``v_a``;
* **impedancia de entrada** diferencial ``rin`` (entre v₊ y v₋) y de modo común ``rcm`` (de cada
  entrada a masa);
* **corrientes de polarización** ``ib_mas`` / ``ib_menos`` (salen del nudo hacia la entrada) y
  **tensión de offset** ``vos`` (se suma a ``v₊ − v₋``); en el desfase v₊ está a masa y ``ib_mas``
  no actúa;
* **impedancia de salida** ``ro`` en serie con ``v_a`` y **límite de corriente de salida**
  ``ilim`` (exige ``ro > 0``): la corriente ``(v_a − v_o)/ro`` se recorta a ``±ilim``;
* **recuperación de la saturación**: ``recuperacion="fijo"`` con ``t_rec`` (la etapa de ganancia
  sigue congelada t_rec tras soltar el raíl) o ``recuperacion="integrador"`` con ``v_sobre``: la
  etapa interna ``w`` sigue integrando por encima del raíl hasta ``±(V_sat + v_sobre)`` y la salida
  de la etapa es ``x = clip(w, ±V_sat)``; el retardo de recuperación es el tiempo que tarda ``w``
  en volver al raíl, así que **depende de lo profunda que fue la saturación** (se informa).

Etapa de ganancia (estado ``w``): ``dw/dt = ω_t·(v₊ − v₋ + V_os)`` (o ``ω_p·(A₀·(…) − w)`` con
``A₀``), recortada a ``±SR``, con los cambios de modo (lineal, en el tope, recuperando) y el codo
``|w| = V_sat`` localizados por bisección dentro del paso.

Las tensiones de nudo sin condensador son **algebraicas** y se resuelven en cada evaluación: en el
Wien, la tensión ``v_d`` de los diodos (Newton escalar con salvaguarda de bisección, monótono); en
el desfase, ``v_d`` (y ``v_o`` si ``ro > 0``) con Newton 2×2 amortiguado. Ciclo límite por disparo
y error estimado con ``h/2`` como en ``ciclo_limite_opamp``.

**Asimetrías**: ``vsat_mas``/``vsat_menos`` (raíles en módulo), ``sr_mas``/``sr_menos`` (subida y
bajada), ``t_rec_mas``/``t_rec_menos`` y ``v_sobre_mas``/``v_sobre_menos``: cada lado tiene su tope,
su codo y su retardo, y el resultado da la sobreexcitación y el retardo de cada lado.

**Ib dependiente del modo común**: ``Ib± = Ib±₀ + dib_±_dvcm·v_cm`` con ``v_cm = (v₊ + v₋)/2``
(lineal; en el desfase v₊ = 0 y equivale a una conductancia ``g/2`` de v₋ a masa).

**Ruido de fase** (``ruido_fase_*_real``): fuentes blancas ``e_n`` (V/√Hz, entrada diferencial),
``i_n+``, ``i_n−`` (A/√Hz); coeficiente de difusión de fase ``c`` por el vector de sensibilidad de
fase (PPV) del ciclo exacto, con el adjunto integrado hacia atrás; jitter, anchura lorentziana y
``L(Δf)``. Solo ciclos lisos (sin saturación, codo, slew ni límite de corriente): si no, falla
cerrado. Sin ruido 1/f, sin ruido de resistencias, sin ruido de amplitud.

**Deriva térmica** (``deriva_termica_*_real``): R y C con coeficiente lineal, ``V_T = kT/q``,
``I_s(T)`` del modelo de diodo SPICE, ``V_os`` con dV_os/dT e ``I_b`` que se duplica cada
``ib_dobla_cada`` K; ciclo a la temperatura dada y ``dA/dT``, ``df/dT`` por diferencias centrales
con ΔT y ΔT/2 (falla cerrado si no concuerdan). GBW, SR, Vsat, A0 y Ro no derivan.

Validez: ``t_rec`` < T/8 y la saturación no puede alcanzar la sección de Poincaré; si no, falla
cerrado. No modela: polos/ceros en la realimentación interna, CMRR (V_os de modo común), Ib no
lineal en v_cm.
"""

from __future__ import annotations

import math
from types import SimpleNamespace

import numpy as np

from .ciclo_limite_opamp import _biseca, _ciclo, _f, _fourier, _resultado, _rk4, _vuelta
from .contrato import EntradaInvalida

__all__ = ["ciclo_limite_desfase_real", "ciclo_limite_wien_real", "deriva_termica_desfase_real",
           "deriva_termica_wien_real", "parametros_a_temperatura", "ruido_fase_desfase_real",
           "ruido_fase_wien_real"]


def _par(sim, mas, menos, nombre):
    """(lado +, lado −) de una magnitud simétrica (``sim``) o asimétrica (``*_mas`` / ``*_menos``)."""
    p = sim if mas is None else mas
    m = sim if menos is None else menos
    if (p is None) != (m is None):
        raise EntradaInvalida(f"{nombre}: dé los dos lados ({nombre}_mas y {nombre}_menos) o {nombre}")
    return p, m


class _Macro:
    """Macromodelo. Las magnitudes con dos lados se guardan como ``(lado +, lado −)`` (módulos)."""

    def __init__(self, *, gbw, a0=None, sr=None, vsat=None, f2=None, polos=None, ro="0", rin=None, rcm=None,
                 t_rec="0", ib_mas="0", ib_menos="0", vos="0", ilim=None, recuperacion="fijo", v_sobre=None,
                 vsat_mas=None, vsat_menos=None, sr_mas=None, sr_menos=None, t_rec_mas=None,
                 t_rec_menos=None, v_sobre_mas=None, v_sobre_menos=None, dib_mas_dvcm="0",
                 dib_menos_dvcm="0"):
        self.wt = 2 * math.pi * _f(gbw, "GBW")
        self.a0 = None if a0 is None else _f(a0, "A0")
        sp, sn = _par(sr, sr_mas, sr_menos, "sr")
        self.srs = None if sp is None else (_f(sp, "SR+"), _f(sn, "SR−"))
        vp, vn = _par(vsat, vsat_mas, vsat_menos, "vsat")
        self.vsat = None if vp is None else (_f(vp, "Vsat+"), _f(vn, "Vsat−"))
        if f2 is not None and polos is not None:
            raise EntradaInvalida("dé f2 o polos, no los dos")
        lista = [f2] if f2 is not None else list(polos or [])
        self.polos = [2 * math.pi * _f(x, "polo") for x in lista]
        self.ro = _f(ro, "Ro")
        self.gin = 0.0 if rin is None else 1 / _f(rin, "Rin")
        self.gcm = 0.0 if rcm is None else 1 / _f(rcm, "Rcm")
        tp, tn = _par(t_rec, t_rec_mas, t_rec_menos, "t_rec")
        self.t_rec = (_f(tp, "t_rec+"), _f(tn, "t_rec−"))
        self.ibp, self.ibm, self.vos = _f(ib_mas, "Ib+"), _f(ib_menos, "Ib−"), _f(vos, "Vos")
        self.gibp, self.gibm = _f(dib_mas_dvcm, "dIb+/dVcm"), _f(dib_menos_dvcm, "dIb−/dVcm")
        self.ilim = None if ilim is None else _f(ilim, "Ilim")
        if self.wt <= 0 or (self.a0 is not None and self.a0 <= 1) \
                or (self.srs is not None and min(self.srs) <= 0) \
                or (self.vsat is not None and min(self.vsat) <= 0) or any(w <= 0 for w in self.polos) \
                or self.ro < 0 or self.gin < 0 or self.gcm < 0 or min(self.t_rec) < 0 \
                or (self.ilim is not None and self.ilim <= 0):
            raise EntradaInvalida("GBW, polos (f2), Rin, Rcm, SR, Vsat, Ilim > 0; A0 > 1; Ro, t_rec ≥ 0")
        if max(self.t_rec) > 0 and self.vsat is None:
            raise EntradaInvalida("t_rec sin Vsat no tiene efecto: dé Vsat")
        if self.ilim is not None and self.ro == 0:
            raise EntradaInvalida("Ilim exige Ro > 0 (la corriente de salida es (v_a − v_o)/Ro)")
        if recuperacion not in ("fijo", "integrador"):
            raise EntradaInvalida("recuperacion: 'fijo' o 'integrador'")
        self.integrador = recuperacion == "integrador"
        op, on = _par(v_sobre, v_sobre_mas, v_sobre_menos, "v_sobre")
        if self.integrador:
            if self.vsat is None or op is None or max(self.t_rec) > 0:
                raise EntradaInvalida("recuperacion='integrador' exige Vsat y v_sobre (y t_rec = 0)")
            self.v_sobre = (_f(op, "v_sobre+"), _f(on, "v_sobre−"))
            if min(self.v_sobre) <= 0:
                raise EntradaInvalida("v_sobre > 0")
            self.tope = (self.vsat[0] + self.v_sobre[0], self.vsat[1] + self.v_sobre[1])
        else:
            if op is not None:
                raise EntradaInvalida("v_sobre solo con recuperacion='integrador'")
            self.tope = self.vsat

    def libre(self, vdif, w):
        vdif = vdif + self.vos
        r = self.wt * vdif if self.a0 is None else self.wt / self.a0 * (self.a0 * vdif - w)
        if self.srs is not None:
            r = max(-self.srs[1], min(self.srs[0], r))
        return r

    def sin_recorte(self, vdif, w):
        """Ritmo de la etapa sin el recorte de slew (para comprobar que el slew no actúa)."""
        vdif = vdif + self.vos
        return self.wt * vdif if self.a0 is None else self.wt / self.a0 * (self.a0 * vdif - w)

    def x_de(self, w):
        """Salida de la etapa de ganancia: con recuperación de integrador, ``clip(w, −V_sat−, V_sat+)``."""
        return max(-self.vsat[1], min(self.vsat[0], w)) if self.integrador else w

    def i_out(self, va, vo):
        i = (va - vo) / self.ro
        return i if self.ilim is None else max(-self.ilim, min(self.ilim, i))

    def recortada(self, va, vo):
        return self.ilim is not None and abs((va - vo) / self.ro) >= self.ilim

    def w_max(self):
        return max([self.wt] + self.polos)

    def polos_d(self, x, p):
        """Derivadas de la cascada de polos (``p`` = estados) alimentada por ``x``."""
        d, ent = [], x
        for w, pk in zip(self.polos, p):
            d.append(w * (ent - pk))
            ent = pk
        return d


class _ModeloReal:
    """Modos: 0 lineal, ±1 en el tope, ±2 recuperando (``w`` congelada, reloj en ``y[-1]``).

    ``tope = (lado +, lado −)`` son los niveles en que se congela ``w`` (``V_sat``, o
    ``V_sat + v_sobre`` con recuperación de integrador); ``t_rec = (+, −)`` el retardo fijo de cada
    lado; ``codo`` (opcional, ``(+, −)``) los niveles ``V_sat`` en que la salida de la etapa deja de
    seguir a ``w``: su cruce se localiza por bisección (no cambia de modo, preserva el orden del RK4).
    """

    def __init__(self, f, ix, libre, tope, t_rec, codo=None):
        self.f, self.ix, self.libre_y, self.tope, self.t_rec, self.codo = f, ix, libre, tope, t_rec, codo

    def vo(self, y):
        return y[self.ix]

    def libre(self, y):
        return self.libre_y(y)

    def modo_de(self, y):
        if self.tope is None:
            return 0
        v = y[self.ix]
        s, nivel = (1, self.tope[0]) if v > 0 else (-1, self.tope[1])
        return s if s * v >= nivel * (1 - 1e-12) and s * self.libre_y(y) > 0 else 0

    def paso(self, y, h, modo):
        fm = lambda z: self.f(z, modo)
        yn = _rk4(fm, y, h)
        if self.tope is None:
            return yn, h, modo
        ix = self.ix
        if self.codo is not None and modo == 0:
            for s, c in ((1, self.codo[0]), (-1, self.codo[1])):
                a, b = s * y[ix] - c, s * yn[ix] - c
                if a * b < 0:
                    sg = 1 if b > 0 else -1
                    th = _biseca(lambda m: sg * (s * _rk4(fm, y, m)[ix] - c), h)
                    if th < h:
                        return _rk4(fm, y, th), th, modo
                    break
        if modo == 0:
            for s, nivel in ((1, self.tope[0]), (-1, self.tope[1])):
                if s * yn[ix] > nivel:
                    th = _biseca(lambda m: s * _rk4(fm, y, m)[ix] - nivel, h)
                    return _rk4(fm, y, th), th, s
        if abs(modo) == 1 and modo * self.libre_y(yn) < 0:
            th = _biseca(lambda m: -modo * self.libre_y(_rk4(fm, y, m)), h)
            ye = _rk4(fm, y, th)
            if self.t_rec[0 if modo > 0 else 1] > 0:
                ye[-1] = 0.0
                return ye, th, 2 * modo
            return ye, th, 0
        if abs(modo) == 2:
            tr = self.t_rec[0 if modo > 0 else 1]
            if yn[-1] >= tr:
                th = max(0.0, tr - y[-1])
                ye = _rk4(fm, y, th)
                ye[-1] = 0.0
                return ye, th, 0
        return yn, h, modo


def _lado_recuperacion(tw, ws, nivel):
    """Sobreexcitación máxima de ``ws`` (ya orientada al lado) sobre ``nivel`` y retardo desde el
    último instante en el máximo hasta que vuelve a ``nivel`` (None si no lo sobrepasa)."""
    pico = ws.max()
    if pico <= nivel:
        return 0.0, None
    j = int(np.where(ws >= pico - 1e-12 * max(1.0, abs(pico)))[0][-1])
    resto = ws[j:] <= nivel
    if not np.any(resto):
        return float(pico - nivel), None
    k = j + int(np.argmax(resto))
    return float(pico - nivel), float(tw[k] - tw[j])


def _extra(mod, y, h, idx, T0, op, fun_io, fun_w, fun_vo):
    """Magnitudes del ciclo convergido: continua de v_o, corriente de salida máxima y, con
    recuperación de integrador, la sobreexcitación máxima de ``w`` y el retardo de recuperación
    de cada lado (``_mas`` hacia el raíl positivo, ``_menos`` hacia el negativo)."""
    _yc, T, (ts, vs) = _vuelta(mod, y, h, idx, fun_vo, 4 * T0)
    ts, vs = np.asarray(ts), np.asarray(vs)
    out = {"componente_continua_vo": float(np.trapezoid(vs, ts) / T)}
    if op.ro > 0:
        _yc, _T, (_t, io) = _vuelta(mod, y, h, idx, fun_io, 4 * T0)
        out["Iout_max"] = float(np.max(np.abs(io)))
    if op.integrador:
        _yc, _T, (tw, ws) = _vuelta(mod, y, h, idx, fun_w, 4 * T0)
        tw, ws = np.asarray(tw), np.asarray(ws)
        sm, rm = _lado_recuperacion(tw, ws, op.vsat[0])
        sn, rn = _lado_recuperacion(tw, -ws, op.vsat[1])
        out.update(sobre_max_mas=sm, sobre_max_menos=sn, retardo_recuperacion_mas=rm,
                   retardo_recuperacion_menos=rn, sobre_max=max(sm, sn))
        rs = [x for x in (rm, rn) if x is not None]
        out["retardo_recuperacion"] = max(rs) if rs else None
    return out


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


def _wien(r, c, rg, rf1, rf2, *, is_="1e-14", n="1", vt="0.025852", **macro):
    """Construye el modelo del Wien (estado ``u1, v₊, w, p_1..p_n, reloj``)."""
    R, C, RG, RF1, RF2, _tol, i, _di = _comun(r, c, rg, rf1, rf2, is_, n, vt, "1")
    op = _Macro(**macro)
    if 1 + (RF1 + RF2) / RG <= 3:
        raise EntradaInvalida("no arranca: 1 + (Rf1+Rf2)/Rg ≤ 3")
    if 1 + RF1 / RG >= 3 and op.vsat is None and op.ilim is None:
        raise EntradaInvalida("no limita: 1 + Rf1/Rg ≥ 3 y sin Vsat ni Ilim")
    T0 = 2 * math.pi * R * C
    if max(op.t_rec) >= T0 / 8:
        raise EntradaInvalida("t_rec ≥ T/8: la recuperación alcanzaría la sección (fuera del modelo)")
    gm = 1 / RG + op.gcm + op.gin + op.gibm / 2     # Ib₋ = Ib₋₀ + g·(v₊ + v₋)/2: g/2 actúa en v₋
    if gm <= 0:
        raise EntradaInvalida("dIb−/dVcm demasiado negativa: la KCL en v₋ no tiene solución única")
    cache = [0.0]
    ruido = [0.0, 0.0, 0.0]                         # inyección (e_n, i_n+, i_n−) para el análisis de ruido
    npol = len(op.polos)

    def va_de(y):
        return y[2 + npol] if npol else op.x_de(y[2])

    def nudos(u1, vp, va):
        ibm = op.ibm + ruido[2]

        def vo_de(vd):
            ifb = i(vd)
            vm = (ifb + vp * (op.gin - op.gibm / 2) - ibm) / gm
            return vm + vd + ifb * RF1, vm, ifb
        dvo = lambda vd: _di(vd) * (1 / gm + RF1) + 1
        if op.ro == 0:
            F = lambda vd: va - vo_de(vd)[0]
            dF = lambda vd: -dvo(vd)
        else:
            go = 1 / op.ro

            def F(vd):
                vo, _vm, ifb = vo_de(vd)
                return op.i_out(va, vo) - ifb - (vo - u1 - vp) / R

            def dF(vd):
                vo = vo_de(vd)[0]
                g = 0.0 if op.recortada(va, vo) else go
                return -dvo(vd) * (g + 1 / R) - _di(vd)
        vd = _raiz_monotona(F, cache[0], 0.1, dF)
        cache[0] = vd
        vo, vm, _ifb = vo_de(vd)
        return vo, vm

    def f(y, modo):
        u1, vp, w = y[0], y[1], y[2]
        vo, vm = nudos(u1, vp, va_de(y))
        ir1 = (vo - u1 - vp) / R
        dw = 0.0 if modo else op.libre(vp - vm + ruido[0], w)
        ibp = op.ibp + ruido[1] + op.gibp * (vp + vm) / 2
        d = [ir1 / C, (ir1 - vp / R - (vp - vm) * op.gin - vp * op.gcm - ibp) / C, dw]
        d += op.polos_d(op.x_de(w), y[3:3 + npol])
        d.append(1.0 if abs(modo) == 2 else 0.0)
        return d

    def libre(y):
        vo, vm = nudos(y[0], y[1], va_de(y))
        return op.libre(y[1] - vm + ruido[0], y[2])

    def sin_recorte(y):
        vo, vm = nudos(y[0], y[1], va_de(y))
        return op.sin_recorte(y[1] - vm + ruido[0], y[2])

    mod = _ModeloReal(f, 2, libre, op.tope, op.t_rec, op.vsat if op.integrador else None)
    salida = lambda y: nudos(y[0], y[1], va_de(y))[0]
    return SimpleNamespace(
        mod=mod, op=op, T0=T0, idx=1, iw=2, salida=salida, ruido=ruido, sin_recorte=sin_recorte,
        libres=[0, 2] + list(range(3, 3 + npol)), y0=[0.0, 0.0, 1.0] + [1.0] * npol + [0.0],
        fio=lambda z: op.i_out(va_de(z), salida(z)), va_de=va_de,
        vmenos=lambda z: nudos(z[0], z[1], va_de(z))[1])


def _desfase(r, c, rg, rf1, rf2, *, topologia="alta_impedancia", is_="1e-14", n="1", vt="0.025852",
             **macro):
    """Construye el modelo del desfase (estado ``u1, u2, u3, w, p_1..p_n, reloj``; v₊ a masa)."""
    R, C, RG, RF1, RF2, _tol, i, _di = _comun(r, c, rg, rf1, rf2, is_, n, vt, "1")
    if topologia not in ("alta_impedancia", "rg_ultima_r"):
        raise EntradaInvalida("topologia: 'alta_impedancia' o 'rg_ultima_r'")
    op = _Macro(**macro)
    k = 1.0 if topologia == "alta_impedancia" else RG / R
    necesaria = 3 * (k + 1) * (k + 4) / k - 1
    if (RF1 + RF2) / RG <= necesaria:
        raise EntradaInvalida(f"no arranca: (Rf1+Rf2)/Rg ≤ {necesaria}")
    if RF1 / RG >= necesaria and op.vsat is None and op.ilim is None:
        raise EntradaInvalida(f"no limita: Rf1/Rg ≥ {necesaria} y sin Vsat ni Ilim")
    T0 = 2 * math.pi * R * C * math.sqrt(3 * (k + 1))
    if max(op.t_rec) >= T0 / 8:
        raise EntradaInvalida("t_rec ≥ T/8: la recuperación alcanzaría la sección (fuera del modelo)")
    # v₊ = 0: Rin y Rcm de v₋ a masa; Ib₋ = Ib₋₀ + g·v₋/2 equivale a una conductancia g/2 más
    gt = 1 / RG + op.gin + op.gcm + op.gibm / 2
    if gt <= 0:
        raise EntradaInvalida("dIb−/dVcm demasiado negativa: la KCL en v₋ no tiene solución única")
    npol = len(op.polos)
    cache = [0.0, 0.0]
    ruido = [0.0, 0.0, 0.0]                      # (e_n, i_n+, i_n−); i_n+ no actúa (v₊ a masa)

    def va_de(y):
        return y[3 + npol] if npol else op.x_de(y[3])     # última etapa de polos (y[4..3+n])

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
        vm = (v3 / RG - ifb - op.ibm - ruido[2]) / gt      # KCL en v₋ (Ib− sale hacia la entrada)
        r1 = vm - vo - ifb * RF1 - vd             # rama de realimentación
        if op.ro == 0:
            return r1, va - vo, vm, ifb
        _v3, i1, _i2, _i3 = escalera(vo, vm, u1, u2, u3)
        return r1, op.i_out(va, vo) + ifb - i1, vm, ifb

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
        u1, u2, u3, w = y[0], y[1], y[2], y[3]
        vo, vm = nudos(u1, u2, u3, va_de(y))
        _v3, i1, i2, i3 = escalera(vo, vm, u1, u2, u3)
        dw = 0.0 if modo else op.libre(-vm + ruido[0], w)
        d = [i1 / C, i2 / C, i3 / C, dw]
        d += op.polos_d(op.x_de(w), y[4:4 + npol])
        d.append(1.0 if abs(modo) == 2 else 0.0)
        return d

    def libre(y):
        vo, vm = nudos(y[0], y[1], y[2], va_de(y))
        return op.libre(-vm + ruido[0], y[3])

    def sin_recorte(y):
        vo, vm = nudos(y[0], y[1], y[2], va_de(y))
        return op.sin_recorte(-vm + ruido[0], y[3])

    mod = _ModeloReal(f, 3, libre, op.tope, op.t_rec, op.vsat if op.integrador else None)
    salida = lambda y: nudos(y[0], y[1], y[2], va_de(y))[0]
    return SimpleNamespace(
        mod=mod, op=op, T0=T0, idx=3, iw=3, salida=salida, ruido=ruido, sin_recorte=sin_recorte,
        libres=[0, 1, 2] + list(range(4, 4 + npol)), y0=[0.3, -0.2, 0.1, 0.0] + [0.0] * npol + [0.0],
        fio=lambda z: op.i_out(va_de(z), salida(z)), va_de=va_de, necesaria=necesaria,
        vmenos=lambda z: nudos(z[0], z[1], z[2], va_de(z))[1])


def _calc(m, h, medias=False):
    """Ciclo límite con paso ``h`` y sus magnitudes."""
    y, T, ts, vs, res, floq = _ciclo(m.mod, m.y0, m.idx, m.libres, m.T0, h, m.salida)
    arm = _fourier(ts, vs, T)
    out = {"T": T, "f": 1 / T, "A_fund": arm[0], "Vout_pico": max(abs(v) for v in vs),
           "THD": math.sqrt(sum(a * a for a in arm[1:])) / arm[0], "armonicos": arm,
           "residuo": res, "floquet_max": float(np.max(floq)), "estado_seccion": list(y),
           "_floquet": floq}
    out.update(_extra(m.mod, y, h, m.idx, m.T0, m.op, m.fio, lambda z: z[m.iw], m.salida))
    if medias:
        _yc, _T, (tp, vps) = _vuelta(m.mod, y, h, m.idx, lambda z: z[1], 4 * m.T0)
        out["media_vmas"] = float(np.trapezoid(vps, tp) / _T)
        _yc, _T, (tm, vms) = _vuelta(m.mod, y, h, m.idx, m.vmenos, 4 * m.T0)
        out["media_vmenos"] = float(np.trapezoid(vms, tm) / _T)
    return out


def _tol(tol):
    t = _f(tol, "tol")
    if t <= 0:
        raise EntradaInvalida("tol > 0")
    return t


def _limpia(out):
    out.pop("_floquet", None)
    return out


def ciclo_limite_wien_real(r, c, rg, rf1, rf2, *, tol="1e-5", **kw) -> dict:
    """Ciclo límite del Wien con el macromodelo.

    Palabras clave del macromodelo: ``gbw`` (obligatoria), ``a0``, ``sr`` (o ``sr_mas``/``sr_menos``:
    ritmo máximo de subida y de bajada), ``vsat`` (o ``vsat_mas``/``vsat_menos``: raíles asimétricos,
    en módulo), ``f2`` o ``polos``, ``ro``, ``rin``, ``rcm``, ``t_rec`` (o ``t_rec_mas``/``t_rec_menos``),
    ``ib_mas``, ``ib_menos``, ``dib_mas_dvcm``, ``dib_menos_dvcm`` (``Ib = Ib₀ + g·v_cm`` con
    ``v_cm = (v₊ + v₋)/2``), ``vos``, ``ilim``, ``recuperacion`` y ``v_sobre`` (o
    ``v_sobre_mas``/``v_sobre_menos``); del limitador: ``is_``, ``n``, ``vt``.
    """
    m = _wien(r, c, rg, rf1, rf2, **kw)
    out = _limpia(_resultado(lambda h: _calc(m, h, medias=True), m.T0, m.op.w_max(), _tol(tol)))
    out["convencion"] = ("ciclo límite exacto del modelo con macromodelo de op-amp (doble precisión); "
                         "A_fund, THD, Vout_pico y la continua son los de la salida v_o tras Ro")
    return out


def ciclo_limite_desfase_real(r, c, rg, rf1, rf2, *, tol="1e-5", **kw) -> dict:
    """Ciclo límite del desfase RC (inversor, v₊ a masa: ``ib_mas`` y ``dib_mas_dvcm`` no actúan) con
    el macromodelo; mismas palabras clave que ``ciclo_limite_wien_real`` más ``topologia``."""
    m = _desfase(r, c, rg, rf1, rf2, **kw)
    out = _limpia(_resultado(lambda h: _calc(m, h), m.T0, m.op.w_max(), _tol(tol)))
    out["ganancia_necesaria_ideal"] = m.necesaria
    out["convencion"] = ("ciclo límite exacto del modelo con macromodelo de op-amp (doble precisión); "
                         "A_fund, THD y Vout_pico son los de la salida v_o tras Ro")
    return out


# --------------------------------------------------------------------------- ruido de fase (PPV)

def _jac(fm, z, est, esc):
    """Jacobiano ``∂f/∂y`` en las componentes ``est`` (diferencias centrales)."""
    n = len(est)
    J = np.empty((n, n))
    for j, ij in enumerate(est):
        d = 1e-6 * max(esc[j], abs(z[ij]))
        zp, zm = list(z), list(z)
        zp[ij] += d
        zm[ij] -= d
        fp, fq = fm(zp), fm(zm)
        J[:, j] = [(fp[i] - fq[i]) / (2 * d) for i in est]
    return J


def _ppv(m, h, fuentes):
    """Vector de sensibilidad de fase (PPV, Demir–Mehrotra–Roychowdhury 2000) del ciclo con paso
    ``h`` y coeficiente de difusión de fase ``c`` para fuentes blancas independientes.

    ``fuentes``: lista de ``(índice de inyección, intensidad bilateral σ²)``; la inyección 0 es una
    tensión sumada a la entrada diferencial, la 1 y la 2 corrientes sumadas a Ib₊ e Ib₋.

    1. Ciclo por disparo; se vuelve a integrar una vuelta con ``N`` pasos iguales ``T/N`` y se exige
       que **no haya cambios de modo** (ni saturación, ni codo, ni slew, ni límite de corriente): el
       PPV clásico supone un campo liso; con modos haría falta la matriz de salto, no implementada.
    2. Adjunto ``v' = −Jᵀ v`` integrado hacia atrás (RK4, estable para los modos contractivos):
       la matriz de una vuelta es ``Φ(T)ᵀ``; su autovector de autovalor 1 es ``v₁(T) = v₁(0)``.
    3. Normalización ``v₁·f = 1``, que el adjunto conserva: se comprueba en toda la vuelta.
    4. ``c = (1/T)∫ Σ σ²_k (v₁·b_k)² dt`` con ``b_k = ∂f/∂η_k`` (diferencias centrales).
    """
    y, T, _ts, _vs, _res, floq = _ciclo(m.mod, m.y0, m.idx, m.libres, m.T0, h, m.salida)
    est = list(range(len(y) - 1))                       # sin el reloj de recuperación
    N = max(64, math.ceil(T / h))
    hh = T / N
    fm = lambda z: m.mod.f(z, 0)
    op = m.op
    Y, M = [list(y)], []
    for _k in range(N):
        yk = Y[-1]
        yn, dt, modo = m.mod.paso(yk, hh, 0)
        if modo != 0 or dt != hh or m.mod.modo_de(yn) != 0:
            raise EntradaInvalida("ruido de fase fuera del modelo: el ciclo cambia de modo "
                                  "(saturación o codo); el PPV con saltos no está implementado")
        M.append(_rk4(fm, yk, hh / 2))
        Y.append(yn)
    for z in Y + M:
        if op.srs is not None:
            r = m.sin_recorte(z)
            if not (-op.srs[1] < r < op.srs[0]):
                raise EntradaInvalida("ruido de fase fuera del modelo: el slew rate actúa en el ciclo")
        if op.ilim is not None and op.recortada(m.va_de(z), m.salida(z)):
            raise EntradaInvalida("ruido de fase fuera del modelo: el límite de corriente actúa")
        if op.integrador and not (-op.vsat[1] < z[m.iw] < op.vsat[0]):
            raise EntradaInvalida("ruido de fase fuera del modelo: la etapa pasa el codo")
    esc = [max(abs(z[i]) for z in Y) or 1.0 for i in est]
    cierre = max(abs(Y[-1][i] - Y[0][i]) / esc[j] for j, i in enumerate(est))
    JY = [_jac(fm, z, est, esc) for z in Y]
    JM = [_jac(fm, z, est, esc) for z in M]

    def atras(V):                                         # V(T) → lista V(t_k), k = N..0
        out = [V]
        for k in range(N - 1, -1, -1):
            A1, A2, A4 = JY[k + 1].T, JM[k].T, JY[k].T
            K1 = A1 @ V
            K2 = A2 @ (V + hh / 2 * K1)
            K3 = A2 @ (V + hh / 2 * K2)
            K4 = A4 @ (V + hh * K3)
            V = V + hh / 6 * (K1 + 2 * K2 + 2 * K3 + K4)
            out.append(V)
        return out[::-1]

    Psi = atras(np.eye(len(est)))[0]
    lam, vec = np.linalg.eig(Psi)
    j1 = int(np.argmin(np.abs(lam - 1)))
    otros = np.sort(np.abs(np.delete(lam, j1)))[::-1]
    v_T = np.real(vec[:, j1])
    V = atras(v_T)
    F = [np.array([fm(z)[i] for i in est]) for z in Y]
    V = [v / float(V[0] @ F[0]) for v in V]
    vf = max(abs(float(v @ fz) - 1) for v, fz in zip(V, F))
    dens = np.zeros(N + 1)
    contrib = []
    for k_in, s2 in fuentes:
        bk = []
        for z in Y:
            e = 1e-6 if k_in == 0 else 1e-9
            m.ruido[k_in] = e
            fp = fm(z)
            m.ruido[k_in] = -e
            fq = fm(z)
            m.ruido[k_in] = 0.0
            bk.append(np.array([(fp[i] - fq[i]) / (2 * e) for i in est]))
        g = np.array([float(v @ b) for v, b in zip(V, bk)])
        ck = s2 * float(np.trapezoid(g * g, dx=hh)) / T
        contrib.append(ck)
        dens += s2 * g * g
    return {"c": sum(contrib), "c_fuentes": contrib, "T": T, "lam1": float(np.real(lam[j1])),
            "lam_otros": otros, "floquet_seccion": np.sort(np.asarray(floq))[::-1], "vf": vf,
            "cierre": cierre, "ppv_tiempo": [k * hh for k in range(N + 1)],
            "ppv": [v.tolist() for v in V], "estado_seccion": list(y)}


def _ruido(m, en, in_mas, in_menos, desplazamientos, tol):
    en, ip, im = _f(en, "en"), _f(in_mas, "in+"), _f(in_menos, "in−")
    if min(en, ip, im) < 0 or max(en, ip, im) == 0:
        raise EntradaInvalida("densidades de ruido ≥ 0 y al menos una positiva")
    TOL = _tol(tol)
    # densidad unilateral x (V/√Hz o A/√Hz) ⇒ ruido blanco de intensidad bilateral x²/2
    fuentes = [(k, x * x / 2) for k, x in ((0, en), (1, ip), (2, im)) if x > 0]
    pasos = max(4000.0, 2 * m.op.w_max() * m.T0)
    a = _ppv(m, m.T0 / pasos, fuentes)
    b = _ppv(m, m.T0 / (2 * pasos), fuentes)
    dc = abs(b["c"] / a["c"] - 1)
    if dc > TOL:
        raise EntradaInvalida(f"sin verificar: con h/2 el coeficiente de difusión cambia {dc:.2e} "
                              f"(tolerancia {TOL:.0e})")
    ok_l1 = abs(b["lam1"] - 1) <= 1e-6
    nf = min(len(b["lam_otros"]), len(b["floquet_seccion"]))
    df = float(np.max(np.abs(b["lam_otros"][:nf] - b["floquet_seccion"][:nf]))) if nf else 0.0
    ok_fl = df <= 1e-4
    ok_vf = b["vf"] <= 1e-6
    ok_ci = b["cierre"] <= 1e-6
    if not (ok_l1 and ok_fl and ok_vf and ok_ci):
        raise EntradaInvalida(f"PPV sin verificar: λ₁ − 1 = {b['lam1'] - 1:.1e}, Floquet {df:.1e}, "
                              f"máx |v₁·f − 1| = {b['vf']:.1e}, cierre {b['cierre']:.1e}")
    c, T = b["c"], b["T"]
    f0 = 1 / T
    L = []
    for fm_ in desplazamientos:
        x = _f(fm_, "desplazamiento")
        if x <= 0:
            raise EntradaInvalida("desplazamientos > 0")
        L.append((x, 10 * math.log10(f0 * f0 * c / (math.pi ** 2 * f0 ** 4 * c * c + x * x))))
    nombres = [("e_n", "i_n+", "i_n−")[k] for k, _s in fuentes]
    return {
        "c": c, "c_por_fuente": dict(zip(nombres, b["c_fuentes"])), "f0": f0, "T": T,
        "jitter_rms_un_periodo": math.sqrt(c * T), "anchura_lorentziana_Hz": math.pi * f0 * f0 * c,
        "L_dBc_Hz": L, "error_estimado_c": dc, "ppv_tiempo": b["ppv_tiempo"], "ppv": b["ppv"],
        "estado_seccion": b["estado_seccion"],
        "verificacion": (
            ("h y h/2 coinciden en c", True, f"Δc/c = {dc:.1e} ≤ {TOL:.0e}"),
            ("autovalor trivial de la monodromía = 1", ok_l1, f"λ₁ − 1 = {b['lam1'] - 1:.1e}"),
            ("los demás multiplicadores = Floquet del disparo", ok_fl, f"máx dif {df:.1e}"),
            ("v₁·f = 1 en toda la vuelta (invariante del adjunto)", ok_vf, f"máx {b['vf']:.1e}"),
            ("la vuelta con paso fijo cierra", ok_ci, f"{b['cierre']:.1e}"),
        ),
        "convencion": ("ruido blanco gaussiano; densidades unilaterales (V/√Hz, A/√Hz) ⇒ intensidad "
                       "bilateral x²/2; c es el coeficiente de difusión de fase: var[α(t)] = c·t "
                       "(Demir et al., IEEE TCAS-I 47(5), 2000); L(Δf) = f0²c/(π²f0⁴c² + Δf²) es el "
                       "espectro lorentziano del primer armónico; sin ruido 1/f, sin ruido de "
                       "resistencias, sin ruido de amplitud; solo ciclos sin cambios de modo"),
    }


def ruido_fase_wien_real(r, c, rg, rf1, rf2, *, en="0", in_mas="0", in_menos="0",
                         desplazamientos=("100", "1e3", "1e4"), tol="1e-3", **kw) -> dict:
    """Ruido de fase del Wien con el macromodelo: ``en`` (V/√Hz) a la entrada diferencial, ``in_mas``
    e ``in_menos`` (A/√Hz) en cada entrada; todas blancas e independientes."""
    return _ruido(_wien(r, c, rg, rf1, rf2, **kw), en, in_mas, in_menos, desplazamientos, tol)


def ruido_fase_desfase_real(r, c, rg, rf1, rf2, *, en="0", in_menos="0",
                            desplazamientos=("100", "1e3", "1e4"), tol="1e-3", **kw) -> dict:
    """Ruido de fase del desfase RC (``in_mas`` no actúa: v₊ a masa)."""
    return _ruido(_desfase(r, c, rg, rf1, rf2, **kw), en, "0", in_menos, desplazamientos, tol)


# --------------------------------------------------------------------------- deriva térmica

_K_Q = 8.617333262e-5            # k/q (V/K), CODATA 2018 (exacto con k y e definidos en el SI 2019)


def parametros_a_temperatura(temperatura, *, t_nom="300", resistencias=(), condensadores=(),
                             tc_r="0", tc_c="0", is_="1e-14", n="1", xti="3", eg="1.11", vos="0",
                             dvos_dt="0", ib=(), ib_dobla_cada=None) -> dict:
    """Parámetros a la temperatura ``temperatura`` (K) desde sus valores a ``t_nom`` (K).

    * ``R(T) = R·(1 + tc_r·ΔT)``, ``C(T) = C·(1 + tc_c·ΔT)`` (coeficientes lineales, 1/K);
    * ``V_T(T) = k·T/q``;
    * ``I_s(T) = I_s·(T/T_nom)^(XTI/n)·exp((T/T_nom − 1)·E_g/(n·V_T(T)))`` (modelo de diodo SPICE);
    * ``V_os(T) = V_os + dV_os/dT·ΔT``;
    * ``I_b(T) = I_b·2^(ΔT/ib_dobla_cada)`` si se da ``ib_dobla_cada`` (K; negativo: se reduce a la
      mitad cada |ib_dobla_cada| K); sin él, Ib no varía.
    """
    T, T0 = _f(temperatura, "T"), _f(t_nom, "T_nom")
    if T <= 0 or T0 <= 0:
        raise EntradaInvalida("temperaturas absolutas (K) positivas")
    dT = T - T0
    TCR, TCC = _f(tc_r, "tc_r"), _f(tc_c, "tc_c")
    IS, N, XTI, EG = _f(is_, "Is"), _f(n, "n"), _f(xti, "XTI"), _f(eg, "Eg")
    if IS <= 0 or N <= 0 or EG < 0:
        raise EntradaInvalida("Is, n > 0; Eg ≥ 0")
    fr, fc = 1 + TCR * dT, 1 + TCC * dT
    if fr <= 0 or fc <= 0:
        raise EntradaInvalida("el coeficiente de temperatura hace R o C ≤ 0")
    vt = _K_Q * T
    out = {"R": [_f(x, "R") * fr for x in resistencias], "C": [_f(x, "C") * fc for x in condensadores],
           "vt": vt, "is_": IS * (T / T0) ** (XTI / N) * math.exp((T / T0 - 1) * EG / (N * vt)),
           "vos": _f(vos, "Vos") + _f(dvos_dt, "dVos/dT") * dT}
    if ib_dobla_cada is None:
        out["ib"] = [_f(x, "Ib") for x in ib]
    else:
        d = _f(ib_dobla_cada, "ib_dobla_cada")
        if d == 0:
            raise EntradaInvalida("ib_dobla_cada ≠ 0")
        out["ib"] = [_f(x, "Ib") * 2 ** (dT / d) for x in ib]
    return out


def _deriva(publica, r, c, rg, rf1, rf2, temperatura, t_nom, tc_r, tc_c, xti, eg, dvos_dt,
            ib_dobla_cada, paso_t, tol, kw):
    if "vt" in kw:
        raise EntradaInvalida("con deriva térmica V_T sale de la temperatura: no dé vt")
    is_, n = kw.pop("is_", "1e-14"), kw.pop("n", "1")
    vos = kw.pop("vos", "0")
    ib_mas, ib_menos = kw.pop("ib_mas", "0"), kw.pop("ib_menos", "0")
    DT = _f(paso_t, "paso_t")
    if DT <= 0:
        raise EntradaInvalida("paso_t > 0")
    TOLD = _tol(tol)

    def en(T):
        p = parametros_a_temperatura(T, t_nom=t_nom, resistencias=(r, rg, rf1, rf2), condensadores=(c,),
                                     tc_r=tc_r, tc_c=tc_c, is_=is_, n=n, xti=xti, eg=eg, vos=vos,
                                     dvos_dt=dvos_dt, ib=(ib_mas, ib_menos), ib_dobla_cada=ib_dobla_cada)
        R, RG, RF1, RF2 = (repr(x) for x in p["R"])
        res = publica(R, repr(p["C"][0]), RG, RF1, RF2, is_=repr(p["is_"]), n=n, vt=repr(p["vt"]),
                      vos=repr(p["vos"]), ib_mas=repr(p["ib"][0]), ib_menos=repr(p["ib"][1]), tol=tol, **kw)
        return p, res

    T = _f(temperatura, "T")
    p0, r0 = en(T)
    vals = {d: en(T + d)[1] for d in (DT, -DT, DT / 2, -DT / 2)}
    der = {}
    for q in ("A_fund", "f"):
        d1 = (vals[DT][q] - vals[-DT][q]) / (2 * DT)
        d2 = (vals[DT / 2][q] - vals[-DT / 2][q]) / DT
        rich = (4 * d2 - d1) / 3
        der[q] = (rich, abs(d2 - d1))
    # el error de truncado de la diferencia central y el ruido numérico del ciclo (≈ tol·valor/ΔT)
    # deben ser pequeños frente a la derivada; si no, esa derivada queda SIN VERIFICAR (None)
    out = {"temperatura": T, "parametros": p0, "ciclo": r0}
    verif = []
    for q, nombre in (("A_fund", "A"), ("f", "f")):
        dq, e = der[q]
        cota = e + 2 * TOLD * abs(r0[q]) / (DT / 2)
        ok = cota <= 0.05 * abs(dq)
        out[f"d{nombre}_dT"] = dq if ok else None
        out[f"d{nombre}_dT_relativa"] = dq / r0[q] if ok else None
        out[f"error_estimado_d{nombre}_dT"] = cota
        out[f"d{nombre}_dT_sin_verificar"] = None if ok else dq
        verif.append((f"d{nombre}/dT determinada (cota ≤ 5 %)", ok, f"{dq:.3e} ± {cota:.1e}"))
    out["verificacion"] = tuple(verif)
    out["convencion"] = (
        "derivadas por diferencia central con ΔT y ΔT/2 (Richardson); la cota suma la diferencia "
        "entre ambas y el ruido del ciclo (2·tol·valor/(ΔT/2)); si supera el 5 % de la derivada, "
        "esa derivada se da como None (valor bruto en *_sin_verificar); deriva de R, C, V_T, I_s, "
        "V_os e I_b; GBW, SR, Vsat, A0 y Ro no varían")
    return out


def deriva_termica_wien_real(r, c, rg, rf1, rf2, *, temperatura, t_nom="300", tc_r="0", tc_c="0",
                             xti="3", eg="1.11", dvos_dt="0", ib_dobla_cada=None, paso_t="1",
                             tol="1e-7", **kw) -> dict:
    """Ciclo del Wien a ``temperatura`` (K) y sensibilidades ``dA/dT``, ``df/dT``; ``r``…``rf2``,
    ``c``, ``is_``, ``vos``, ``ib_mas`` e ``ib_menos`` son los valores a ``t_nom``."""
    return _deriva(ciclo_limite_wien_real, r, c, rg, rf1, rf2, temperatura, t_nom, tc_r, tc_c, xti, eg,
                   dvos_dt, ib_dobla_cada, paso_t, tol, dict(kw))


def deriva_termica_desfase_real(r, c, rg, rf1, rf2, *, temperatura, t_nom="300", tc_r="0", tc_c="0",
                                xti="3", eg="1.11", dvos_dt="0", ib_dobla_cada=None, paso_t="1",
                                tol="1e-7", **kw) -> dict:
    """Como ``deriva_termica_wien_real`` para el desfase RC."""
    return _deriva(ciclo_limite_desfase_real, r, c, rg, rf1, rf2, temperatura, t_nom, tc_r, tc_c, xti,
                   eg, dvos_dt, ib_dobla_cada, paso_t, tol, dict(kw))
