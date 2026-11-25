# SPDX-License-Identifier: MIT
"""CI-AN-36/37: ciclo límite de Wien y desfase RC con un macromodelo de op-amp más completo.

Amplía ``ciclo_limite_opamp`` con:

* **polos no dominantes** ``polos = (f2, f3, …)`` (o ``f2`` solo): una cascada de etapas de primer
  orden tras la de ganancia, ``dp₁/dt = ω₂·(x − p₁)``, ``dp_k/dt = ω_{k+1}·(p_{k−1} − p_k)``; la
  última es la salida interna ``v_a``;
* **impedancia de entrada** diferencial ``rin`` (entre v₊ y v₋) y de modo común ``rcm`` (de cada
  entrada a masa);
* **corrientes de polarización** ``ib_mas`` / ``ib_menos`` (salen del nodo hacia la entrada) y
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

Las tensiones de nodo sin condensador son **algebraicas** y se resuelven en cada evaluación: en el
Wien, la tensión ``v_d`` de los diodos (Newton escalar con salvaguarda de bisección, monótono); en
el desfase, ``v_d`` (y ``v_o`` si ``ro > 0``) con Newton 2×2 amortiguado. Ciclo límite por disparo
y error estimado con ``h/2`` como en ``ciclo_limite_opamp``.

**Asimetrías**: ``vsat_mas``/``vsat_menos`` (raíles en módulo), ``sr_mas``/``sr_menos`` (subida y
bajada), ``t_rec_mas``/``t_rec_menos`` y ``v_sobre_mas``/``v_sobre_menos``: cada lado tiene su tope,
su codo y su retardo, y el resultado da la sobreexcitación y el retardo de cada lado.

**Ib dependiente del modo común**: ``Ib± = Ib±₀ + dib_±_dvcm·v_cm + ΔIb±·tanh((v_cm − V_x)/V_w)``
con ``v_cm = (v₊ + v₋)/2`` (``ib_cruce_mas``/``ib_cruce_menos``, ``vcm_cruce``, ``vcm_ancho_cruce``: el
cruce de etapa de entrada de un op-amp rail-to-rail); la KCL en v₋ se resuelve con Newton
salvaguardado y se exige que sea creciente (solución única). **CMRR** (``cmrr_db``): la tensión
de offset efectiva es ``V_os + v_cm/CMRR``.

**Ruido** (``ruido_fase_*_real``): fuentes blancas ``e_n`` (V/√Hz, entrada diferencial), ``i_n+``,
``i_n−`` (A/√Hz), ruido térmico 4kT/R de cada resistencia del circuito (``ruido_resistencias``,
con exceso 1/f de esquina ``fc_resistencias``), ruido de disparo de los diodos (``disparo_diodos``:
2q·I de cada componente, dependiente del estado) y 1/f de e_n e i_n (``fc_en``, ``fc_in``).
Coeficiente de difusión de fase ``c`` por el vector de sensibilidad de fase (PPV) del ciclo exacto,
con el adjunto integrado hacia atrás y matrices de salto en la entrada y salida de la saturación y
en el fin de la recuperación temporizada (el reloj entra en el estado; mapa de reinicio); 1/f por
la sensibilidad media Γ̄ (ruido lento: α' ≈ Γ̄·η); **ruido de amplitud** por la covarianza periódica
de la desviación transversal ``y' = Jy + (I − f v₁ᵀ)bξ``.

**Ruido lento** (1/f): además del 1/f de e_n, i_n y del modelo de esquina común ``fc_resistencias``,
el 1/f de **Hooge** de cada resistencia (``kf_resistencias``, un número o ``{resistencia: KF}``):
fluctuación lenta de la resistencia ``S_{δR/R}(f) = KF/f``, que equivale a inyectar ``−x·i_R(t)``
con la corriente **instantánea** de esa resistencia a lo largo del ciclo (continua y alterna), así
que su efecto depende de la corriente de cada una. Para cada fuente lenta se dan Γ̄ (fase), la
**deformación casi estática** del ciclo (``sensibilidad_amplitud`` = ∂A_fund/∂η,
``sensibilidad_frecuencia`` = ∂f/∂η) y el ruido de amplitud 1/f ``L_AM_1f_dBc_Hz`` (solo hasta una
décima del ancho de banda del lazo de amplitud). La **liberación de la saturación depende del ruido
lento instantáneo**: la superficie ``libre(y, η) = 0`` se mueve con η y cada liberación añade un
salto forzado ``(f⁺ − D_R f⁻)·(∂libre/∂η)/(n·f⁻)`` a Γ̄ y a la deformación. Sin t_rec ese salto es
nulo (en la superficie ``libre = 0`` la etapa sale con ritmo 0: f⁺ = f⁻); con t_rec desplaza el
arranque del reloj. Con ruido **blanco** el salto no entra en c: un comparador instantáneo con ruido
blanco y el integrador con tope dan, en Monte Carlo, la misma c (dentro del error estadístico del
4,5 %, con 1500, 3000 y 6000 pasos por periodo) porque una liberación espuria vuelve a saturar
enseguida; en ese caso lo que decide es el estado.

**Deriva térmica** (``deriva_termica_*_real``): R y C con coeficiente lineal, ``V_T = kT/q``,
``I_s(T)`` del modelo de diodo SPICE, ``V_os`` con dV_os/dT, ``I_b`` que se duplica cada
``ib_dobla_cada`` K y GBW, A0, SR, Vsat y Ro con coeficientes lineales ``tc_*``; ciclo a la
temperatura dada y ``dA/dT``, ``df/dT`` por diferencias centrales con ΔT y ΔT/2 (sin verificar →
None). Los polos no dominantes derivan con ``tc_polos``.

Validez: ``t_rec`` < T/8 y la saturación no puede alcanzar la sección de Poincaré; si no, falla
cerrado. No modela: polos/ceros en la realimentación interna.
"""

from __future__ import annotations

import math
from types import SimpleNamespace

import numpy as np

from oraculos.ciclo_limite_opamp import _biseca, _ciclo, _f, _fourier, _resultado, _rk4, _vuelta
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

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
                 dib_menos_dvcm="0", cmrr_db=None, ib_cruce_mas="0", ib_cruce_menos="0",
                 vcm_cruce="0", vcm_ancho_cruce=None):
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
        # CMRR: V_os efectiva = V_os + v_cm/CMRR (CMRR lineal = 10^(dB/20); con signo + por convenio)
        self.icmrr = 0.0 if cmrr_db is None else 10 ** (-_f(cmrr_db, "CMRR (dB)") / 20)
        # cruce de la etapa de entrada (rail-to-rail): Ib± += ΔIb±·tanh((v_cm − V_x)/V_w)
        self.dcp, self.dcm = _f(ib_cruce_mas, "ΔIb+ de cruce"), _f(ib_cruce_menos, "ΔIb− de cruce")
        self.vx = _f(vcm_cruce, "V_cm de cruce")
        if (self.dcp or self.dcm) and vcm_ancho_cruce is None:
            raise EntradaInvalida("el cruce de Ib exige vcm_ancho_cruce")
        self.vw = None if vcm_ancho_cruce is None else _f(vcm_ancho_cruce, "anchura del cruce")
        if self.vw is not None and self.vw <= 0:
            raise EntradaInvalida("vcm_ancho_cruce > 0")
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

    def cruce(self, vcm, delta):
        """Término no lineal de Ib y su derivada respecto de v_cm."""
        if not delta:
            return 0.0, 0.0
        t = math.tanh((vcm - self.vx) / self.vw)
        return delta * t, delta * (1 - t * t) / self.vw

    def libre(self, vdif, w, vcm=0.0):
        vdif = vdif + self.vos + self.icmrr * vcm
        r = self.wt * vdif if self.a0 is None else self.wt / self.a0 * (self.a0 * vdif - w)
        if self.srs is not None:
            r = max(-self.srs[1], min(self.srs[0], r))
        return r

    def sin_recorte(self, vdif, w, vcm=0.0):
        """Ritmo de la etapa sin el recorte de slew (para comprobar que el slew no actúa)."""
        vdif = vdif + self.vos + self.icmrr * vcm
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


def _kcl_cruce(lin, g, cruce, vcm_de, delta):
    """Raíz de ``h(v) = g·(v − lin) + ΔIb·tanh((v_cm(v) − V_x)/V_w)`` (creciente: se exige
    ``g > |ΔIb|/(2·V_w)``). Sin cruce, ``lin``. Devuelve (v, ∂h/∂v)."""
    if not delta:
        return lin, g
    cota = abs(delta) / (g - abs(delta) / (2 * cruce.__self__.vw))
    lo, hi, v = lin - cota, lin + cota, lin
    for _ in range(100):
        t, dt = cruce(vcm_de(v), delta)
        hv, dh = g * (v - lin) + t, g + dt / 2
        if hv > 0:
            hi = v
        else:
            lo = v
        nuevo = v - hv / dh
        if not (lo <= nuevo <= hi):
            nuevo = (lo + hi) / 2
        if abs(nuevo - v) <= 1e-15 * max(1.0, abs(v)):
            v = nuevo
            break
        v = nuevo
    else:
        raise EntradaInvalida("la KCL en v₋ con el cruce de Ib no converge")
    return v, g + cruce(vcm_de(v), delta)[1] / 2


def _exige_monotona(g, op):
    if g <= 0 or (op.dcm and g <= abs(op.dcm) / (2 * op.vw)):
        raise EntradaInvalida("dIb−/dVcm (o el cruce de Ib−) demasiado negativa: la KCL en v₋ no tiene "
                              "solución única")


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
    _exige_monotona(gm, op)
    cache = [0.0]
    # inyecciones para el análisis de ruido: e_n (V, entrada diferencial), i_n± (A, salen de v±),
    # corrientes en paralelo con R1 (serie), R2 (paralelo), Rg, Rf1 y Rf2
    ruido = dict.fromkeys(("en", "in+", "in-", "R1", "R2", "Rg", "Rf1", "Rf2"), 0.0)
    npol = len(op.polos)

    def va_de(y):
        return y[2 + npol] if npol else op.x_de(y[2])

    def vo_de(vd, vp):
        ifb = i(vd) + ruido["Rf2"]
        lin = (ifb + vp * (op.gin - op.gibm / 2) - op.ibm - ruido["in-"] - ruido["Rg"]) / gm
        vm, gef = _kcl_cruce(lin, gm, op.cruce, lambda v: (vp + v) / 2, op.dcm)
        return vm + vd + (ifb - ruido["Rf1"]) * RF1, vm, ifb, _di(vd) * (1 / gef + RF1) + 1

    def ir1_de(vo, u1, vp):
        return (vo - u1 - vp) / R + ruido["R1"]

    def nudos(u1, vp, va):
        if op.ro == 0:
            F = lambda vd: va - vo_de(vd, vp)[0]
            dF = lambda vd: -vo_de(vd, vp)[3]
        else:
            go = 1 / op.ro

            def F(vd):
                vo, _vm, ifb, _d = vo_de(vd, vp)
                return op.i_out(va, vo) - ifb - ir1_de(vo, u1, vp)

            def dF(vd):
                vo, _vm, _ifb, dvo = vo_de(vd, vp)
                g = 0.0 if op.recortada(va, vo) else go
                return -dvo * (g + 1 / R) - _di(vd)
        vd = _raiz_monotona(F, cache[0], 0.1, dF)
        cache[0] = vd
        vo, vm, _ifb, _d = vo_de(vd, vp)
        return vo, vm

    def f(y, modo):
        u1, vp, w = y[0], y[1], y[2]
        vo, vm = nudos(u1, vp, va_de(y))
        ir1 = ir1_de(vo, u1, vp)
        vcm = (vp + vm) / 2
        dw = 0.0 if modo else op.libre(vp - vm + ruido["en"], w, vcm)
        ibp = op.ibp + ruido["in+"] + op.gibp * vcm + op.cruce(vcm, op.dcp)[0]
        d = [ir1 / C, (ir1 - vp / R - ruido["R2"] - (vp - vm) * op.gin - vp * op.gcm - ibp) / C, dw]
        d += op.polos_d(op.x_de(w), y[3:3 + npol])
        d.append(1.0 if abs(modo) == 2 else 0.0)
        return d

    def libre(y):
        vo, vm = nudos(y[0], y[1], va_de(y))
        return op.libre(y[1] - vm + ruido["en"], y[2], (y[1] + vm) / 2)

    def sin_recorte(y):
        vo, vm = nudos(y[0], y[1], va_de(y))
        return op.sin_recorte(y[1] - vm + ruido["en"], y[2], (y[1] + vm) / 2)

    def corrientes(y):
        """Corriente de cada resistencia en el sentido de su inyección de ruido (sin ruido): una
        fluctuación relativa x de la resistencia equivale a inyectar −x·i (primer orden)."""
        vo, vm = nudos(y[0], y[1], va_de(y))
        vd = cache[0]
        return {"R1": (vo - y[0] - y[1]) / R, "R2": y[1] / R, "Rg": vm / RG, "Rf1": i(vd),
                "Rf2": vd / RF2}

    mod = _ModeloReal(f, 2, libre, op.tope, op.t_rec, op.vsat if op.integrador else None)
    salida = lambda y: nudos(y[0], y[1], va_de(y))[0]
    return SimpleNamespace(
        mod=mod, op=op, T0=T0, idx=1, iw=2, salida=salida, ruido=ruido, sin_recorte=sin_recorte,
        libres=[0, 2] + list(range(3, 3 + npol)), y0=[0.0, 0.0, 1.0] + [1.0] * npol + [0.0],
        fio=lambda z: op.i_out(va_de(z), salida(z)), va_de=va_de, nombres=["u1", "vmas", "w"],
        resistencias=[("R1", R), ("R2", R), ("Rg", RG), ("Rf1", RF1), ("Rf2", RF2)],
        vd_de=lambda z: (salida(z), cache[0])[1], is_=_f(is_, "Is"), nvt=_f(n, "n") * _f(vt, "VT"),
        vmenos=lambda z: nudos(z[0], z[1], va_de(z))[1], corrientes=corrientes)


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
    _exige_monotona(gt, op)
    alta = topologia == "alta_impedancia"
    npol = len(op.polos)
    cache = [0.0, 0.0]
    # i_n+ no actúa (v₊ a masa); Rs1..Rs3 son las R en paralelo de la escalera (Rs3 no existe con
    # rg_ultima_r: la tercera R es Rg)
    ruido = dict.fromkeys(("en", "in+", "in-", "Rs1", "Rs2", "Rs3", "Rg", "Rf1", "Rf2"), 0.0)

    def va_de(y):
        return y[3 + npol] if npol else op.x_de(y[3])     # última etapa de polos (y[4..3+n])

    def escalera(vo, vm, u1, u2, u3):
        v3 = vo - (u1 + u2 + u3)
        v2 = v3 + u3
        v1 = v2 + u2
        i3 = v3 / R + ruido["Rs3"] if alta else (v3 - vm) / RG + ruido["Rg"]
        i2 = i3 + v2 / R + ruido["Rs2"]
        i1 = i2 + v1 / R + ruido["Rs1"]
        return v3, i1, i2, i3

    def resid(vd, vo, u1, u2, u3, va):
        ifb = i(vd) + ruido["Rf2"]
        v3 = vo - (u1 + u2 + u3)
        # KCL en v₋: entra (v3 − v₋)/Rg (+ su ruido), salen ifb, Ib− y las conductancias
        lin = (v3 / RG + ruido["Rg"] - ifb - op.ibm - ruido["in-"]) / gt
        vm, gef = _kcl_cruce(lin, gt, op.cruce, lambda v: v / 2, op.dcm)
        r1 = vm - vo - (ifb - ruido["Rf1"]) * RF1 - vd          # rama de realimentación
        if op.ro == 0:
            return r1, va - vo, vm, gef
        _v3, i1, _i2, _i3 = escalera(vo, vm, u1, u2, u3)
        return r1, op.i_out(va, vo) + ifb - i1, vm, gef

    def nudos(u1, u2, u3, va):
        if op.ro == 0:
            vo = va
            F = lambda vd: resid(vd, vo, u1, u2, u3, va)[0]
            if op.dcm:
                dF = lambda vd: -_di(vd) * (1 / resid(vd, vo, u1, u2, u3, va)[3] + RF1) - 1
            else:
                dF = lambda vd: -_di(vd) * (1 / gt + RF1) - 1
            vd = _raiz_monotona(F, cache[0], 0.1, dF)
            cache[0] = vd
        else:
            vd, vo = cache
            for _ in range(60):                   # Newton 2×2 amortiguado
                r1, r2, _vm, _g = resid(vd, vo, u1, u2, u3, va)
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
                raise EntradaInvalida("el nodo de salida no converge (Ro)")
            cache[0], cache[1] = vd, vo
        _r1, _r2, vm, _g = resid(vd, vo, u1, u2, u3, va)
        return vo, vm

    def f(y, modo):
        u1, u2, u3, w = y[0], y[1], y[2], y[3]
        vo, vm = nudos(u1, u2, u3, va_de(y))
        _v3, i1, i2, i3 = escalera(vo, vm, u1, u2, u3)
        dw = 0.0 if modo else op.libre(-vm + ruido["en"], w, vm / 2)
        d = [i1 / C, i2 / C, i3 / C, dw]
        d += op.polos_d(op.x_de(w), y[4:4 + npol])
        d.append(1.0 if abs(modo) == 2 else 0.0)
        return d

    def libre(y):
        vo, vm = nudos(y[0], y[1], y[2], va_de(y))
        return op.libre(-vm + ruido["en"], y[3], vm / 2)

    def sin_recorte(y):
        vo, vm = nudos(y[0], y[1], y[2], va_de(y))
        return op.sin_recorte(-vm + ruido["en"], y[3], vm / 2)

    def corrientes(y):
        """Corriente de cada resistencia en el sentido de su inyección de ruido (sin ruido)."""
        vo, vm = nudos(y[0], y[1], y[2], va_de(y))
        vd = cache[0]
        v3, _i1, _i2, _i3 = escalera(vo, vm, y[0], y[1], y[2])
        v2 = v3 + y[2]
        v1 = v2 + y[1]
        out = {"Rs1": v1 / R, "Rs2": v2 / R, "Rg": (v3 - vm) / RG, "Rf1": i(vd), "Rf2": vd / RF2}
        if alta:
            out["Rs3"] = v3 / R
        return out

    mod = _ModeloReal(f, 3, libre, op.tope, op.t_rec, op.vsat if op.integrador else None)
    salida = lambda y: nudos(y[0], y[1], y[2], va_de(y))[0]
    res = [("Rs1", R), ("Rs2", R)] + ([("Rs3", R)] if alta else []) + [("Rg", RG), ("Rf1", RF1), ("Rf2", RF2)]
    return SimpleNamespace(
        mod=mod, op=op, T0=T0, idx=3, iw=3, salida=salida, ruido=ruido, sin_recorte=sin_recorte,
        libres=[0, 1, 2] + list(range(4, 4 + npol)), y0=[0.3, -0.2, 0.1, 0.0] + [0.0] * npol + [0.0],
        fio=lambda z: op.i_out(va_de(z), salida(z)), va_de=va_de, necesaria=necesaria,
        nombres=["u1", "u2", "u3", "w"], resistencias=res,
        vd_de=lambda z: (salida(z), cache[0])[1], is_=_f(is_, "Is"), nvt=_f(n, "n") * _f(vt, "VT"),
        vmenos=lambda z: nudos(z[0], z[1], z[2], va_de(z))[1], corrientes=corrientes)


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


def _grad(fun, z, est, esc):
    g = np.empty(len(est))
    for j, ij in enumerate(est):
        d = 1e-6 * max(esc[j], abs(z[ij]))
        zp, zm = list(z), list(z)
        zp[ij] += d
        zm[ij] -= d
        g[j] = (fun(zp) - fun(zm)) / (2 * d)
    return g


def _ppv(m, h, fuentes, lentas=None):
    """Vector de sensibilidad de fase (PPV, Demir–Mehrotra–Roychowdhury 2000), difusión de fase,
    sensibilidad media (para 1/f) y covarianza de la desviación transversal (ruido de amplitud).

    ``fuentes``: ``{nombre: (clave de inyección, intensidad bilateral σ²)}``; σ² puede ser una
    función ``(estado, modo)`` (ruido de disparo de los diodos). ``lentas``: ``{nombre: (clave,
    peso)}`` fuentes lentas (1/f) cuya inyección es ``peso(estado)·η`` (peso None ⇒ 1; fluctuación
    de una resistencia: ``−i_R``); para ellas se calculan Γ̄ y la deformación casi estática.

    1. Ciclo por disparo y una vuelta exacta (pasos ≤ h hasta T), registrando los cambios de modo
       (entrada y salida de la saturación, fin de la recuperación temporizada). Con t_rec > 0 el
       reloj τ forma parte del estado y los saltos que lo reinician usan el mapa de reinicio.
    2. Adjunto ``v' = −Jᵀ v`` hacia atrás (RK4) con, en cada cambio de modo, la **matriz de salto**
       ``S = D_R + (f⁺ − D_R·f⁻)·nᵀ/(n·f⁻)`` (n, normal de la superficie del evento; D_R, jacobiano
       del reinicio τ := 0, o I): ``v⁻ = Sᵀ v⁺``. Los
       recortes continuos (slew, Ilim, codo) no saltan (S = I). La matriz de una vuelta es Φᵀ; su
       autovector de autovalor 1 es v₁; normalización ``v₁·f = 1`` (se comprueba en toda la vuelta).
    3. ``c = (1/T)∫ Σ σ²_k (v₁·b_k)² dt``, ``Γ̄_k = (1/T)∫ v₁·b_k dt``, ``b_k = ∂f/∂η_k``.
    4. Desviación transversal ``y' = J y + P b ξ`` con ``P = I − f v₁ᵀ`` (Demir): su covarianza
       periódica ``K = P(ΦKΦᵀ + W)Pᵀ`` por duplicación, y K(t) a lo largo de la vuelta.
    5. Fuentes lentas (η constante a escala del periodo): la superficie de liberación
       ``libre(y, η) = 0`` depende de η, así que en cada liberación hay un salto forzado
       ``(f⁺ − D_R f⁻)·(∂libre/∂η)/(n·f⁻)``. Γ̄ = (1/T)[∫v₁·b + Σ v₁⁺·salto]. Deformación: solución
       periódica de ``y' = Jy + b`` con esos saltos, ``y(T) = Φy₀ + w``, ``y₀ = (I − P₀ΦP₀)⁻¹P₀w``;
       ``δT = −v₁(0)·w`` y la deformación en tiempo normalizado ``d(t) = y(t) + f·(t/T)·δT``; de
       ella ``∂A_fund/∂η`` (con el término directo ``∂v_o/∂η``). Se comprueba que v₁(0)·w/T
       (integración hacia delante) coincide con Γ̄ (adjunto hacia atrás).
    """
    op = m.op
    y, T, _ts, _vs, _res, floq = _ciclo(m.mod, m.y0, m.idx, m.libres, m.T0, h, m.salida)
    # con recuperación temporizada el reloj τ entra en el estado (se reinicia en los saltos)
    con_reloj = max(op.t_rec) > 0
    est = list(range(len(y))) if con_reloj else list(range(len(y) - 1))
    n = len(est)
    ixw = m.mod.ix
    pasos = []                                          # (y_k, modo, dt, y_{k+1})
    t, yk, modo = 0.0, list(y), m.mod.modo_de(y)
    tope = 20 * (T / h + 100)
    while T - t > 1e-13 * T:
        if len(pasos) > tope:
            raise EntradaInvalida("PPV: la vuelta no termina (demasiados eventos)")
        yn, dt, mn = m.mod.paso(yk, min(h, T - t), modo)
        pasos.append((yk, modo, dt, yn, mn))
        t, yk, modo = t + dt, yn, mn
    N = len(pasos)
    fm = lambda z, md: m.mod.f(z, md)
    vec = lambda z, md: np.array([fm(z, md)[i] for i in est])
    esc = [max(max(abs(p[0][i]) for p in pasos), 1e-12) for i in est]
    cierre = max(abs(pasos[-1][3][i] - y[i]) / esc[j] for j, i in enumerate(est))
    JA, JM, JB, MID = [], [], [], []
    for yk, md, dt, yn, _mn in pasos:
        f_md = lambda z, md=md: fm(z, md)
        mid = _rk4(f_md, yk, dt / 2)
        MID.append(mid)
        JA.append(_jac(f_md, yk, est, esc))
        JM.append(_jac(f_md, mid, est, esc))
        JB.append(_jac(f_md, yn, est, esc))
    # matrices de salto en los cambios de modo (frontera entre el paso k y el k+1)
    salto, libera = {}, {}
    for k in range(N - 1):
        a_, b_ = pasos[k][1], pasos[k + 1][1]
        if a_ == b_:
            continue
        z = pasos[k][3]                                 # f no depende de τ: vale el estado tras el reinicio
        fmen, fmas = vec(z, a_), vec(z, b_)
        DR = np.eye(n)                                  # jacobiano del mapa de reinicio (τ := 0)
        if con_reloj and (abs(a_) == 2 or abs(b_) == 2):
            DR[n - 1, n - 1] = 0.0
        nrm = np.zeros(n)
        if a_ == 0:                                     # entrada: superficie s·y[ix] = tope
            nrm[ixw] = 1.0
        elif abs(a_) == 1:                              # liberación: superficie libre(y) = 0
            nrm = _grad(m.mod.libre, z, est, esc)
        else:                                           # fin de la recuperación: τ = t_rec
            nrm[n - 1] = 1.0
        den = float(nrm @ fmen)
        if den == 0:
            raise EntradaInvalida("PPV: evento tangente al flujo (salto no definido)")
        # S = DR + (f⁺ − DR·f⁻)·nᵀ/(n·f⁻)  (salto con reinicio; sin reinicio DR = I)
        salto[k] = DR + np.outer(fmas - DR @ fmen, nrm) / den
        if abs(a_) == 1:                                # la liberación depende de η (fuentes lentas)
            libera[k] = (fmas - DR @ fmen) / den

    def atras(V):
        """V(T) → (V al inicio de cada paso, V al final de cada paso)."""
        ini, fin = [None] * N, [None] * N
        for k in range(N - 1, -1, -1):
            if k in salto:
                V = salto[k].T @ V
            fin[k] = V
            dt = pasos[k][2]
            A1, A2, A4 = JB[k].T, JM[k].T, JA[k].T
            K1 = A1 @ V
            K2 = A2 @ (V + dt / 2 * K1)
            K3 = A2 @ (V + dt / 2 * K2)
            K4 = A4 @ (V + dt * K3)
            V = V + dt / 6 * (K1 + 2 * K2 + 2 * K3 + K4)
            ini[k] = V
        return ini, fin

    Psi = atras(np.eye(n))[0][0]
    lam, vecs = np.linalg.eig(Psi)
    j1 = int(np.argmin(np.abs(lam - 1)))
    otros = np.sort(np.abs(np.delete(lam, j1)))[::-1]
    VI, VF = atras(np.real(vecs[:, j1]))
    F_ini = [vec(p[0], p[1]) for p in pasos]
    F_fin = [vec(p[3], p[1]) for p in pasos]
    esc_v = float(VI[0] @ F_ini[0])
    VI = [v / esc_v for v in VI]
    VF = [v / esc_v for v in VF]
    vf = max(max(abs(float(v @ fz) - 1) for v, fz in zip(VI, F_ini)),
             max(abs(float(v @ fz) - 1) for v, fz in zip(VF, F_fin)))
    dts = np.array([p[2] for p in pasos])
    cache_b = {}

    def deriva_ruido(clave, fun):
        e = 1e-6 if clave == "en" else 1e-9
        m.ruido[clave] = e
        a1 = fun()
        m.ruido[clave] = -e
        a2 = fun()
        m.ruido[clave] = 0.0
        return (np.asarray(a1, float) - np.asarray(a2, float)) / (2 * e)

    def b_de(clave):
        """b = ∂f/∂η de la inyección ``clave`` al inicio y al final de cada paso."""
        if clave not in cache_b:
            bi, bf = [], []
            for yk, md, _dt, yn, _mn in pasos:
                for z, dest in ((yk, bi), (yn, bf)):
                    d = deriva_ruido(clave, lambda z=z, md=md: fm(z, md))
                    dest.append(np.array([d[i] for i in est]))
            cache_b[clave] = (bi, bf)
        return cache_b[clave]

    contrib, isf, B_ini, B_fin = {}, {}, {}, {}
    S_ini, S_fin = {}, {}
    for nombre, (clave, s2) in fuentes.items():
        # s2: intensidad bilateral constante o función del estado (ruido de disparo)
        si = np.array([s2(p[0], p[1]) if callable(s2) else s2 for p in pasos])
        sf = np.array([s2(p[3], p[1]) if callable(s2) else s2 for p in pasos])
        bi, bf = b_de(clave)
        gi = np.array([float(v @ b) for v, b in zip(VI, bi)])
        gf = np.array([float(v @ b) for v, b in zip(VF, bf)])
        contrib[nombre] = float(np.sum(dts * (si * gi * gi + sf * gf * gf) / 2)) / T
        B_ini[nombre], B_fin[nombre] = bi, bf
        S_ini[nombre], S_fin[nombre] = si, sf
    # ---- desviación transversal (ruido de amplitud)
    I_n = np.eye(n)
    P_ini = [I_n - np.outer(fz, v) for fz, v in zip(F_ini, VI)]
    P_fin = [I_n - np.outer(fz, v) for fz, v in zip(F_fin, VF)]
    def Q(Pm, bs):
        q = np.zeros((n, n))
        for s2, b in bs:
            pb = Pm @ b
            q += s2 * np.outer(pb, pb)
        return q
    Q_ini = [Q(P_ini[k], [(S_ini[c_][k], B_ini[c_][k]) for c_ in B_ini]) for k in range(N)]
    Q_fin = [Q(P_fin[k], [(S_fin[c_][k], B_fin[c_][k]) for c_ in B_fin]) for k in range(N)]

    def adelante(K0, guarda=False):
        K, lista = K0, []
        for k in range(N):
            dt = pasos[k][2]
            A1, A2, A4 = JA[k], JM[k], JB[k]
            q1, q4 = Q_ini[k], Q_fin[k]
            q2 = (q1 + q4) / 2
            g = lambda A, X, q: A @ X + X @ A.T + q
            if guarda:
                lista.append(P_ini[k] @ K @ P_ini[k].T)
            K1 = g(A1, K, q1)
            K2 = g(A2, K + dt / 2 * K1, q2)
            K3 = g(A2, K + dt / 2 * K2, q2)
            K4 = g(A4, K + dt * K3, q4)
            K = K + dt / 6 * (K1 + 2 * K2 + 2 * K3 + K4)
            if k in salto:
                K = salto[k] @ K @ salto[k].T
        return K, lista

    W = adelante(np.zeros((n, n)))[0]
    Phi = Psi.T
    P0 = P_ini[0]
    G = P0 @ Phi @ P0
    Kp = P0 @ W @ P0.T
    for _it in range(80):                       # duplicación: K = Σ Gʲ W Gʲᵀ
        if np.max(np.abs(G)) < 1e-18:
            break
        Kp = Kp + G @ Kp @ G.T
        G = G @ G
    else:
        raise EntradaInvalida("ruido de amplitud: la covarianza periódica no converge")
    Kfin, Ks = adelante(Kp, guarda=True)
    dK = float(np.max(np.abs(P0 @ Kfin @ P0.T - Kp)) / max(np.max(np.abs(Kp)), 1e-300))
    gs = [_grad(m.salida, p[0], est, esc) for p in pasos]
    var_vo = np.array([float(g @ K @ g) for g, K in zip(gs, Ks)])
    vo_t = np.array([m.salida(p[0]) for p in pasos])
    tiempos = np.concatenate([[0.0], np.cumsum(dts)[:-1]])
    # ---- fuentes lentas: Γ̄ con el término de liberación y deformación casi estática
    # Fourier por pasos con sus dos extremos (la deformación salta en los eventos: un solo valor
    # por nodo daría un error O(h) en ∂A/∂η)
    w0 = 2 * math.pi / T
    t_fin = tiempos + dts
    ci, si_, cf, sf_ = np.cos(w0 * tiempos), np.sin(w0 * tiempos), np.cos(w0 * t_fin), np.sin(w0 * t_fin)

    def fourier(ui, uf):
        return (2 / T * float(np.sum(dts * (ui * ci + uf * cf) / 2)),
                2 / T * float(np.sum(dts * (ui * si_ + uf * sf_) / 2)))

    vo_f = np.array([m.salida(p[3]) for p in pasos])
    gs_f = [_grad(m.salida, p[3], est, esc) for p in pasos]
    a_f, b_f = fourier(vo_t, vo_f)
    A_f = math.hypot(a_f, b_f)
    lento = {}
    for nombre, (clave, peso) in (lentas or {}).items():
        bi, bf = b_de(clave)
        pi_ = np.array([1.0 if peso is None else peso(p[0]) for p in pasos])
        pf_ = np.array([1.0 if peso is None else peso(p[3]) for p in pasos])
        bi = [x * b for x, b in zip(pi_, bi)]
        bf = [x * b for x, b in zip(pf_, bf)]
        gi = np.array([float(v @ b) for v, b in zip(VI, bi)])
        gf = np.array([float(v @ b) for v, b in zip(VF, bf)])
        jumps = {}
        for k, u in libera.items():
            z = pasos[k][3]
            dg = float(deriva_ruido(clave, lambda z=z: m.mod.libre(z)))
            jumps[k] = u * (dg * (1.0 if peso is None else peso(z)))
        g_adj = (float(np.sum(dts * (gi + gf) / 2)) + sum(float(VI[k + 1] @ j) for k, j in jumps.items())) / T

        def forz(y0_, guarda=False):
            yv, lista = np.array(y0_, float), []
            for k in range(N):
                dt = pasos[k][2]
                bm = (bi[k] + bf[k]) / 2
                y_ini = yv
                K1 = JA[k] @ yv + bi[k]
                K2 = JM[k] @ (yv + dt / 2 * K1) + bm
                K3 = JM[k] @ (yv + dt / 2 * K2) + bm
                K4 = JB[k] @ (yv + dt * K3) + bf[k]
                yv = yv + dt / 6 * (K1 + 2 * K2 + 2 * K3 + K4)
                if guarda:
                    lista.append((y_ini, yv))             # extremos del paso (antes del salto)
                if k in salto:
                    yv = salto[k] @ yv
                if k in jumps:
                    yv = yv + jumps[k]
            return yv, lista

        wv = forz(np.zeros(n))[0]
        g_fwd = float(VI[0] @ wv) / T
        y0v = np.linalg.solve(np.eye(n) - P0 @ Phi @ P0, P0 @ wv)
        _yT, ys = forz(y0v, guarda=True)
        dT = -g_fwd * T
        # δv_o = ∇v_o·d + peso·∂v_o/∂η, con d = y + f·(t/T)·δT (tiempo normalizado)
        dvi = np.array([float(gs[k] @ (ys[k][0] + F_ini[k] * (tiempos[k] / T) * dT))
                        + pi_[k] * float(deriva_ruido(clave, lambda z=pasos[k][0]: m.salida(z)))
                        for k in range(N)])
        dvf = np.array([float(gs_f[k] @ (ys[k][1] + F_fin[k] * (t_fin[k] / T) * dT))
                        + pf_[k] * float(deriva_ruido(clave, lambda z=pasos[k][3]: m.salida(z)))
                        for k in range(N)])
        da_, db_ = fourier(dvi, dvf)
        # escala natural (media cuadrática de v₁·b): Γ̄ y ∂A/∂η pueden ser ≈ 0 por simetría
        rms = math.sqrt(float(np.sum(dts * (gi * gi + gf * gf) / 2)) / T)
        lento[nombre] = {"isf": g_adj, "isf_adelante": g_fwd, "dA": (a_f * da_ + b_f * db_) / A_f,
                         "liberaciones": len(jumps), "rms": rms}
        isf[nombre] = g_adj
    pico = {"vo": float(math.sqrt(max(var_vo[int(np.argmax(vo_t))], 0.0)))}
    for j, nombre in enumerate(m.nombres):
        xs = np.array([p[0][est[j]] for p in pasos])
        pico[nombre] = float(math.sqrt(max(Ks[int(np.argmax(xs))][j, j], 0.0)))
    return {"c": sum(contrib.values()), "c_fuentes": contrib, "isf": isf, "T": T,
            "lam1": float(np.real(lam[j1])), "lam_otros": otros,
            "floquet_seccion": np.sort(np.asarray(floq))[::-1], "vf": vf, "cierre": cierre,
            "eventos": len(salto), "sigma_vo_rms": float(math.sqrt(np.sum(dts * var_vo) / T)),
            "sigma_vo_max": float(math.sqrt(max(var_vo.max(), 0.0))), "sigma_pico": pico,
            "dK": dK, "ppv_tiempo": tiempos.tolist(), "ppv": [v.tolist() for v in VI],
            "estado_seccion": list(y), "lento": lento, "A_fund": A_f}


_KB = 1.380649e-23                # J/K (SI 2019, exacta)


_Q_E = 1.602176634e-19            # C (SI 2019, exacta)


def _kf(kf, nombres):
    """``kf_resistencias``: un número (todas) o ``{resistencia: KF}``; S_{δR/R}(f) = KF/f."""
    if isinstance(kf, dict):
        malas = set(kf) - set(nombres)
        if malas:
            raise EntradaInvalida(f"kf_resistencias: resistencias desconocidas {sorted(malas)} "
                                  f"(hay {list(nombres)})")
        out = {k: _f(v, f"KF de {k}") for k, v in kf.items()}
    else:
        x = _f(kf, "kf_resistencias")
        out = dict.fromkeys(nombres, x)
    if any(v < 0 for v in out.values()):
        raise EntradaInvalida("kf_resistencias ≥ 0")
    return {k: v for k, v in out.items() if v > 0}


def _ruido(m, en, in_mas, in_menos, desplazamientos, tol, resistencias=False, temperatura_ruido="300",
           fc_en="0", fc_in="0", fc_resistencias="0", disparo_diodos=False, kf_resistencias="0"):
    en, ip, im = _f(en, "en"), _f(in_mas, "in+"), _f(in_menos, "in−")
    TK, fce, fci = _f(temperatura_ruido, "temperatura de ruido"), _f(fc_en, "fc_en"), _f(fc_in, "fc_in")
    fcr = _f(fc_resistencias, "fc_resistencias")
    if min(en, ip, im) < 0 or TK <= 0 or fce < 0 or fci < 0 or fcr < 0:
        raise EntradaInvalida("densidades de ruido ≥ 0, esquinas 1/f ≥ 0 y temperatura > 0")
    if fcr > 0 and not resistencias:
        raise EntradaInvalida("fc_resistencias exige ruido_resistencias=True")
    TOL = _tol(tol)
    # densidad unilateral x (V/√Hz o A/√Hz) ⇒ ruido blanco de intensidad bilateral x²/2
    fuentes = {k: (k, x * x / 2) for k, x in (("en", en), ("in+", ip), ("in-", im)) if x > 0}
    s1f = {"en": en * en * fce, "in+": ip * ip * fci, "in-": im * im * fci}   # S(f) = x²·fc/f
    reales = [(k, Rv) for k, Rv in m.resistencias if Rv > 0]     # Rf1 = 0: no hay resistencia
    if resistencias:                              # 4kT/R unilateral ⇒ 2kT/R bilateral
        for k, Rv in reales:
            fuentes[k] = (k, 2 * _KB * TK / Rv)
            s1f[k] = 4 * _KB * TK / Rv * fcr      # exceso 1/f con esquina común fc_resistencias
    # 1/f de Hooge: fluctuación lenta de la resistencia, S_{δR/R} = KF/f; inyección −x·i_R(t), con
    # la corriente instantánea de cada resistencia (continua + alterna) a lo largo del ciclo
    kfs = _kf(kf_resistencias, [k for k, _ in reales])
    lentas = {k: (fuentes[k][0], None) for k in fuentes}
    for k, kf in kfs.items():
        lentas["hooge_" + k] = (k, lambda z, k=k: -m.corrientes(z)[k])
        s1f["hooge_" + k] = kf
    if disparo_diodos:
        # dos diodos en antiparalelo con tensión v_d: componentes I_s·e^{±u} e I_s (inversa) de
        # cada uno ⇒ unilateral 2q·I_s·(e^u + e^{−u} + 2), u = v_d/(nV_T); bilateral la mitad.
        # Se inyecta como una corriente en paralelo con el limitador (la misma que Rf2).
        def s2_diodos(z, _md):
            u = max(-700.0, min(700.0, m.vd_de(z) / m.nvt))
            return _Q_E * m.is_ * (2 * math.cosh(u) + 2)
        fuentes["diodos"] = ("Rf2", s2_diodos)
    if disparo_diodos:
        lentas["diodos"] = ("Rf2", None)
    if not fuentes and not kfs:
        raise EntradaInvalida("al menos una fuente de ruido (densidad positiva, ruido de resistencias "
                              "o kf_resistencias)")
    pasos = max(4000.0, 2 * m.op.w_max() * m.T0)
    a = _ppv(m, m.T0 / pasos, fuentes, lentas)
    b = _ppv(m, m.T0 / (2 * pasos), fuentes, lentas)
    dc = abs(b["c"] / a["c"] - 1) if a["c"] > 0 else 0.0
    da = abs(b["sigma_vo_rms"] / a["sigma_vo_rms"] - 1) if a["sigma_vo_rms"] > 0 else 0.0
    if dc > TOL or da > TOL:
        raise EntradaInvalida(f"sin verificar: con h/2 el coeficiente de difusión cambia {dc:.2e} y el "
                              f"ruido de amplitud {da:.2e} (tolerancia {TOL:.0e})")
    # fuentes lentas: Γ̄ y ∂A/∂η con h y h/2, y Γ̄ por dos caminos (adjunto y hacia delante)
    # escala de cada fuente: max(|valor|, media cuadrática de v₁·b) (y A·esa media para ∂A/∂η)
    eg = {k: max(abs(v["isf"]), v["rms"], 1e-300) for k, v in b["lento"].items()}
    ea = {k: max(abs(v["dA"]), b["A_fund"] * v["rms"], 1e-300) for k, v in b["lento"].items()}
    dg = max([abs(b["lento"][k]["isf"] - a["lento"][k]["isf"]) / eg[k] for k in b["lento"]] + [0.0])
    dda = max([abs(b["lento"][k]["dA"] - a["lento"][k]["dA"]) / ea[k] for k in b["lento"]] + [0.0])
    dfw = max([abs(v["isf"] - v["isf_adelante"]) / eg[k] for k, v in b["lento"].items()] + [0.0])
    if dg > TOL or dda > TOL:
        raise EntradaInvalida(f"sin verificar: con h/2 la sensibilidad lenta cambia {dg:.2e} (fase) y "
                              f"{dda:.2e} (amplitud) (tolerancia {TOL:.0e})")
    ok_l1 = abs(b["lam1"] - 1) <= 1e-6
    nf = min(len(b["lam_otros"]), len(b["floquet_seccion"]))
    df = float(np.max(np.abs(b["lam_otros"][:nf] - b["floquet_seccion"][:nf]))) if nf else 0.0
    ok_fl = df <= 1e-4
    ok_vf = b["vf"] <= 1e-6
    ok_ci = b["cierre"] <= 1e-6
    ok_k = b["dK"] <= 1e-6
    ok_fw = dfw <= 1e-6
    if not (ok_l1 and ok_fl and ok_vf and ok_ci and ok_k and ok_fw):
        raise EntradaInvalida(f"PPV sin verificar: λ₁ − 1 = {b['lam1'] - 1:.1e}, Floquet {df:.1e}, "
                              f"máx |v₁·f − 1| = {b['vf']:.1e}, cierre {b['cierre']:.1e}, "
                              f"periodicidad de K {b['dK']:.1e}, Γ̄ adjunto/adelante {dfw:.1e}")
    c, T = b["c"], b["T"]
    f0 = 1 / T
    A = b["A_fund"]
    # ancho de banda del lazo de amplitud: el multiplicador no trivial mayor, |λ₂| = e^{−σT}
    lam2 = float(b["lam_otros"][0]) if len(b["lam_otros"]) else 0.0
    B_am = -math.log(lam2) / (2 * math.pi * T) if 0 < lam2 < 1 else math.inf
    lim_am = B_am / 10
    sA = {k: v["dA"] for k, v in b["lento"].items()}
    L, L1f, Lt, Lam = [], [], [], []
    for fm_ in desplazamientos:
        x = _f(fm_, "desplazamiento")
        if x <= 0:
            raise EntradaInvalida("desplazamientos > 0")
        lw = f0 * f0 * c / (math.pi ** 2 * f0 ** 4 * c * c + x * x)
        # 1/f lenta: α' ≈ Γ̄·η  ⇒  S_φ = f0²·Γ̄²·S_η(f)/f²  y  L = S_φ/2
        l1 = sum(f0 * f0 * b["isf"][k] ** 2 * (s1f[k] / x) / (2 * x * x) for k in b["isf"] if k in s1f)
        # AM casi estática: δA/A = Σ (∂A/∂η_k/A)·η_k  ⇒  S_a = Σ (∂A/∂η/A)²·S_η, M = S_a/2; solo
        # para Δf ≤ B_am/10 (si no, None: la respuesta de amplitud ya no es la estática)
        am = sum((sA[k] / A) ** 2 * (s1f[k] / x) / 2 for k in sA if k in s1f)
        L.append((x, 10 * math.log10(lw) if lw > 0 else None))
        L1f.append((x, 10 * math.log10(l1) if l1 > 0 else None))
        Lt.append((x, 10 * math.log10(lw + l1) if lw + l1 > 0 else None))
        Lam.append((x, 10 * math.log10(am) if am > 0 and x <= lim_am else None))
    return {
        "c": c, "c_por_fuente": b["c_fuentes"], "f0": f0, "T": T,
        "jitter_rms_un_periodo": math.sqrt(c * T), "anchura_lorentziana_Hz": math.pi * f0 * f0 * c,
        "L_dBc_Hz": L, "L_1f_dBc_Hz": L1f, "L_total_dBc_Hz": Lt, "isf_media": b["isf"],
        "sensibilidad_frecuencia": {k: f0 * v for k, v in b["isf"].items()},
        "sensibilidad_amplitud": sA, "A_fund": A, "L_AM_1f_dBc_Hz": Lam,
        "ancho_banda_amplitud_Hz": B_am, "error_estimado_lento": (dg, dda),
        "sigma_vo_rms": b["sigma_vo_rms"], "sigma_vo_max": b["sigma_vo_max"],
        "sigma_pico": b["sigma_pico"], "eventos_por_vuelta": b["eventos"],
        "error_estimado_c": dc, "error_estimado_sigma": da, "ppv_tiempo": b["ppv_tiempo"], "ppv": b["ppv"],
        "estado_seccion": b["estado_seccion"],
        "verificacion": (
            ("h y h/2 coinciden en c y en el ruido de amplitud", True,
             f"Δc/c = {dc:.1e}, Δσ/σ = {da:.1e} ≤ {TOL:.0e}"),
            ("autovalor trivial de la monodromía = 1", ok_l1, f"λ₁ − 1 = {b['lam1'] - 1:.1e}"),
            ("los demás multiplicadores = Floquet del disparo", ok_fl, f"máx dif {df:.1e}"),
            ("v₁·f = 1 en toda la vuelta (invariante del adjunto, también en los saltos)", ok_vf,
             f"máx {b['vf']:.1e}"),
            ("la vuelta cierra", ok_ci, f"{b['cierre']:.1e}"),
            ("la covarianza transversal es periódica", ok_k, f"{b['dK']:.1e}"),
            ("Γ̄ por el adjunto = Γ̄ por la integración hacia delante (con saltos de liberación)", ok_fw,
             f"{dfw:.1e}"),
            ("h y h/2 coinciden en Γ̄ y ∂A/∂η de las fuentes lentas", True,
             f"{dg:.1e} y {dda:.1e} ≤ {TOL:.0e}"),
        ),
        "convencion": ("ruido gaussiano a primer orden; densidades unilaterales (V/√Hz, A/√Hz) ⇒ "
                       "intensidad bilateral x²/2; resistencias: 4kT/R a temperatura_ruido; c es el "
                       "coeficiente de difusión de fase: var[α(t)] = c·t (Demir et al., IEEE TCAS-I 47(5), "
                       "2000); L(Δf) = f0²c/(π²f0⁴c² + Δf²) (blanco); 1/f: S(f) = x²·fc/f con la "
                       "aproximación de ruido lento α' ≈ Γ̄·η, válida para Δf ≪ f0 y fase pequeña; "
                       "σ_vo: desviación transversal (amplitud) de v_o; saturación y recuperación "
                       "temporizada con matrices de salto (con reinicio del reloj); 1/f de resistencias "
                       "con esquina común fc_resistencias (4kT/R·fc/f) o de Hooge kf_resistencias "
                       "(S_δR/R = KF/f, inyección −x·i_R(t) con la corriente instantánea); disparo de "
                       "los diodos 2q·I de cada componente, dependiente del estado; fuentes lentas: "
                       "Γ̄ y ∂A/∂η con el salto de la liberación (la superficie depende de η); "
                       "L_AM_1f = Σ(∂A/∂η/A)²·S_η/2 para Δf ≤ ancho_banda_amplitud/10 (None fuera)"),
    }


def ruido_fase_wien_real(r, c, rg, rf1, rf2, *, en="0", in_mas="0", in_menos="0", ruido_resistencias=False,
                         temperatura_ruido="300", fc_en="0", fc_in="0",
                         fc_resistencias="0", disparo_diodos=False, kf_resistencias="0",
                         desplazamientos=("100", "1e3", "1e4"), tol="1e-3", **kw) -> dict:
    """Ruido de fase y de amplitud del Wien con el macromodelo: ``en`` (V/√Hz) a la entrada
    diferencial, ``in_mas``/``in_menos`` (A/√Hz) en cada entrada, ruido térmico de las cinco
    resistencias (``ruido_resistencias``, con 1/f de esquina ``fc_resistencias``), 1/f de Hooge de
    cada resistencia (``kf_resistencias``: número o ``{"R1": …, "Rg": …}``), ruido de disparo de los
    diodos (``disparo_diodos``) y 1/f de e_n e i_n con esquinas ``fc_en``/``fc_in``."""
    return _ruido(_wien(r, c, rg, rf1, rf2, **kw), en, in_mas, in_menos, desplazamientos, tol,
                  ruido_resistencias, temperatura_ruido, fc_en, fc_in, fc_resistencias, disparo_diodos,
                  kf_resistencias)


def ruido_fase_desfase_real(r, c, rg, rf1, rf2, *, en="0", in_menos="0", ruido_resistencias=False,
                            temperatura_ruido="300", fc_en="0", fc_in="0",
                            fc_resistencias="0", disparo_diodos=False, kf_resistencias="0",
                            desplazamientos=("100", "1e3", "1e4"), tol="1e-3", **kw) -> dict:
    """Ruido de fase y de amplitud del desfase RC (``in_mas`` no actúa: v₊ a masa)."""
    return _ruido(_desfase(r, c, rg, rf1, rf2, **kw), en, "0", in_menos, desplazamientos, tol,
                  ruido_resistencias, temperatura_ruido, fc_en, fc_in, fc_resistencias, disparo_diodos,
                  kf_resistencias)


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


_TC_OPAMP = {"gbw": ("tc_gbw",), "a0": ("tc_a0",), "sr": ("tc_sr",), "sr_mas": ("tc_sr",),
             "sr_menos": ("tc_sr",), "vsat": ("tc_vsat",), "vsat_mas": ("tc_vsat",),
             "vsat_menos": ("tc_vsat",), "ro": ("tc_ro",), "f2": ("tc_polos",)}


def _op_a_temperatura(kw, tcs, dT):
    """Copia de las palabras clave del op-amp con ``X(T) = X·(1 + tc·ΔT)`` (GBW, A0, SR, Vsat, Ro)."""
    out = dict(kw)
    for clave, (tc,) in _TC_OPAMP.items():
        if out.get(clave) is not None and tcs[tc]:
            fac = 1 + tcs[tc] * dT
            if fac <= 0:
                raise EntradaInvalida(f"{tc} hace {clave} ≤ 0 a esta temperatura")
            out[clave] = repr(_f(out[clave], clave) * fac)
    if out.get("polos") is not None and tcs["tc_polos"]:
        fac = 1 + tcs["tc_polos"] * dT
        if fac <= 0:
            raise EntradaInvalida("tc_polos hace los polos ≤ 0 a esta temperatura")
        out["polos"] = tuple(repr(_f(x, "polo") * fac) for x in out["polos"])
    return out


def _deriva(publica, r, c, rg, rf1, rf2, temperatura, t_nom, tc_r, tc_c, xti, eg, dvos_dt,
            ib_dobla_cada, paso_t, tol, kw, tcs):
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
        kwt = _op_a_temperatura(kw, tcs, _f(T, "T") - _f(t_nom, "T_nom"))
        p["opamp"] = {k: kwt[k] for k in list(_TC_OPAMP) + ["polos"] if kwt.get(k) is not None}
        res = publica(R, repr(p["C"][0]), RG, RF1, RF2, is_=repr(p["is_"]), n=n, vt=repr(p["vt"]),
                      vos=repr(p["vos"]), ib_mas=repr(p["ib"][0]), ib_menos=repr(p["ib"][1]), tol=tol, **kwt)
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
        "V_os, I_b y, con tc_*, GBW, A0, SR, Vsat, Ro y los polos no dominantes (lineales)")
    return out


def deriva_termica_wien_real(r, c, rg, rf1, rf2, *, temperatura, t_nom="300", tc_r="0", tc_c="0",
                             xti="3", eg="1.11", dvos_dt="0", ib_dobla_cada=None, paso_t="1",
                             tc_gbw="0", tc_a0="0", tc_sr="0", tc_vsat="0", tc_ro="0", tc_polos="0",
                             tol="1e-7", **kw) -> dict:
    """Ciclo del Wien a ``temperatura`` (K) y sensibilidades ``dA/dT``, ``df/dT``; ``r``…``rf2``,
    ``c``, ``is_``, ``vos``, ``ib_mas``, ``ib_menos`` y los del op-amp son los valores a ``t_nom``;
    ``tc_gbw``, ``tc_a0``, ``tc_sr``, ``tc_vsat``, ``tc_ro`` y ``tc_polos`` (f2 y cada polo) son
    coeficientes lineales (1/K)."""
    return _deriva(ciclo_limite_wien_real, r, c, rg, rf1, rf2, temperatura, t_nom, tc_r, tc_c, xti, eg,
                   dvos_dt, ib_dobla_cada, paso_t, tol, dict(kw),
                   {k: _f(v, k) for k, v in (('tc_gbw', tc_gbw), ('tc_a0', tc_a0), ('tc_sr', tc_sr),
                                             ('tc_vsat', tc_vsat), ('tc_ro', tc_ro),
                                             ('tc_polos', tc_polos))})


def deriva_termica_desfase_real(r, c, rg, rf1, rf2, *, temperatura, t_nom="300", tc_r="0", tc_c="0",
                                xti="3", eg="1.11", dvos_dt="0", ib_dobla_cada=None, paso_t="1",
                                tc_gbw="0", tc_a0="0", tc_sr="0", tc_vsat="0", tc_ro="0",
                                tc_polos="0", tol="1e-7", **kw) -> dict:
    """Como ``deriva_termica_wien_real`` para el desfase RC."""
    return _deriva(ciclo_limite_desfase_real, r, c, rg, rf1, rf2, temperatura, t_nom, tc_r, tc_c, xti,
                   eg, dvos_dt, ib_dobla_cada, paso_t, tol, dict(kw),
                   {k: _f(v, k) for k, v in (('tc_gbw', tc_gbw), ('tc_a0', tc_a0), ('tc_sr', tc_sr),
                                             ('tc_vsat', tc_vsat), ('tc_ro', tc_ro),
                                             ('tc_polos', tc_polos))})
