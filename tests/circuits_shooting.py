# SPDX-License-Identifier: MIT
"""Shooting en el dominio del tiempo (gate CI9-54): oráculo independiente del balance armónico.

Motor genérico para un sistema autónomo `M(x)·ẋ = f(x)` analítico en `x`
(`ufuncs` de numpy: vale con argumento real y complejo):

* `Sistema.g(x) = M(x)⁻¹ f(x)` y su jacobiano **por paso complejo** (`h = 1e-30`,
  exacto a precisión de máquina; sin diferencias finitas).
* `orbita`: órbita periódica por Newton sobre `(x₀, T)` con condición de fase
  `⟨x₀ − x_ref, g(x_ref)⟩ = 0`; la matriz monodrómica `Φ(T)` sale de integrar
  las ecuaciones variacionales junto con el estado (DOP853, `rtol` 1e-13).
* `exponentes`: `ln μ / T` de los autovalores de `Φ` (el de la fase es `μ = 1`).

No comparte con el dominio ni la formulación (tiempo frente a armónicos), ni la
truncación, ni el código: solo los datos del circuito. Modelos: `colpitts_em`
(Ebers–Moll: IS, BF, BR) y `colpitts_gp` (Gummel–Poon con las ecuaciones de ngspice:
CJE, CJC, TF, RB/RBM/IRB con la `R(ib)` estática, base interna como sexto estado y la
masa `M(x)` de las cargas). Con `ngspice=False` usa las constantes CODATA 2019 del
dominio (ngspice 42 usa las de 1986: VT sale 2,9·10⁻⁵ menor; mueve el umbral 5·10⁻⁶).

Límites: es coma flotante (sin cotas); la órbita debe converger por Newton y no ser un
equilibrio (falla cerrado si no); `ln μ` es multivaluado en la parte imaginaria (solo la
real se usa para decidir); con un modo rápido `1/(rbb·Cπ)` hace falta `metodo="Radau"`
(DOP853 gasta 3·10⁵ evaluaciones por periodo) y cada órbita GP cuesta del orden de
1–4 min.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable

import numpy as np
from scipy.integrate import solve_ivp

H = 1e-30


@dataclass
class Sistema:
    """`M(x)·ẋ = f(x)`; `masa(x)` devuelve la matriz (n×n) o `None` si es la identidad."""
    f: Callable
    masa: Callable | None = None
    fm: Callable | None = None      # opcional: `x ↦ (f(x), M(x))` en una sola pasada

    def g(self, x):
        x = np.asarray(x)
        if self.fm is not None:
            fx, m = self.fm(x)
            return np.linalg.solve(np.asarray(m), np.asarray(fx))
        fx = np.asarray(self.f(x))
        if self.masa is None:
            return fx
        return np.linalg.solve(np.asarray(self.masa(x)), fx)

    def jac(self, x) -> np.ndarray:
        x = np.asarray(x, dtype=float)
        n = len(x)
        j = np.empty((n, n))
        for k in range(n):
            xc = x.astype(complex)
            xc[k] += 1j * H
            j[:, k] = np.imag(self.g(xc)) / H
        return j


def flujo(sis: Sistema, x0, t_fin: float, *, rtol=1e-13, atol=1e-16, monodromia=True,
          metodo="DOP853"):
    """`(x(t_fin), Φ(t_fin))` integrando estado y variacional.

    `metodo`: `DOP853` (explícito) o `Radau` (implícito, para circuitos con un modo
    rápido `1/(rbb·Cπ)`, donde el explícito gasta pasos de 10⁻¹¹ s). Con `Radau` el
    jacobiano del sistema ampliado es analítico: `[[J, 0], [∂(J·Φ)/∂x, I⊗J]]` se
    sustituye por el del estado (`J`) y el bloque `I⊗J` (la dependencia de `J` en `x`
    se omite del jacobiano de Newton, no de la ecuación: solo afecta a la convergencia).
    """
    n = len(x0)

    def rhs(_t, y):
        x = y[:n]
        if not monodromia:
            return np.real(sis.g(x))
        out = np.empty(n + n * n)
        out[:n] = np.real(sis.g(x))
        out[n:] = (sis.jac(x) @ y[n:].reshape(n, n)).ravel()
        return out

    jac_aum = None
    if metodo == "Radau" and monodromia:
        def jac_aum(_t, y):
            j = sis.jac(y[:n])
            a = np.zeros((n + n * n, n + n * n))
            a[:n, :n] = j
            a[n:, n:] = np.kron(j, np.eye(n))
            return a
    y0 = np.concatenate([np.asarray(x0, float), np.eye(n).ravel()]) if monodromia \
        else np.asarray(x0, float)
    kw = dict(jac=jac_aum) if jac_aum is not None else {}
    s = solve_ivp(rhs, (0.0, t_fin), y0, method=metodo, rtol=rtol, atol=atol, **kw)
    if not s.success:
        raise RuntimeError(s.message)
    y = s.y[:, -1]
    return (y[:n], y[n:].reshape(n, n)) if monodromia else (y[:n], None)


def asienta(sis: Sistema, x0, t_fin: float, *, rtol=1e-8, atol=1e-13):
    """Transitorio (sin variacional; LSODA, que pasa a rígido si hace falta) para llegar
    a la órbita desde `x0`."""
    s = solve_ivp(lambda _t, y: np.real(sis.g(y)), (0.0, t_fin), np.asarray(x0, float),
                  method="LSODA", rtol=rtol, atol=atol)
    if not s.success:
        raise RuntimeError(s.message)
    return s.y[:, -1]


def orbita(sis: Sistema, x0, periodo: float, *, escala, ref: int | None = None,
           pasos: int = 30, tol: float = 1e-10, metodo: str = "DOP853", rtol: float = 1e-13,
           atol: float = 1e-16, amortigua: bool = False) -> tuple:
    """`(x₀, T, Φ)` de la órbita periódica; `escala` normaliza cada componente.

    Newton sobre `(x₀, T)`: `x(T; x₀) − x₀ = 0` y `⟨x₀ − x_ref, g(x_ref)⟩ = 0`.
    Falla cerrado (`RuntimeError`) si no converge a `tol` (relativo a `escala`).

    `amortigua`: reduce a la mitad el paso de Newton (hasta 12 veces) mientras el nuevo punto
    no tenga el flujo finito o no reduzca el residuo escalado; sin él el paso completo puede
    caer en `exp` desbordado (Colpitts de gran amplitud, familia nº 5). Por defecto, el
    comportamiento de siempre.
    """
    n = len(x0)
    x = np.asarray(x0, float).copy()
    xref = x.copy()
    gref = np.real(sis.g(xref))
    escala = np.asarray(escala, float)
    t = float(periodo)
    for _ in range(pasos):
        xt, phi = flujo(sis, x, t, metodo=metodo, rtol=rtol, atol=atol)
        r = np.concatenate([xt - x, [np.dot(x - xref, gref)]])
        if np.max(np.abs(r[:n]) / escala) < tol:
            # Una órbita periódica (y no un equilibrio): la velocidad no es nula y es el
            # autovector de μ = 1 de la monodromía (Φ·g = g).
            g0 = np.real(sis.g(x))
            vel = np.linalg.norm(g0 / escala) * t
            if vel < 1e-6 or np.linalg.norm(phi @ g0 - g0) > 1e-5 * np.linalg.norm(g0):
                raise RuntimeError("shooting: converge a un equilibrio, no a una órbita periódica")
            return x, t, phi
        a = np.zeros((n + 1, n + 1))
        a[:n, :n] = phi - np.eye(n)
        a[:n, n] = np.real(sis.g(xt))
        a[n, :n] = gref
        d = np.linalg.solve(a, -r)
        if amortigua:
            r0 = np.max(np.abs(r[:n]) / escala)
            lam = 1.0
            for _ in range(12):
                try:
                    xt2, _p2 = flujo(sis, x + lam * d[:n], t + lam * d[n], metodo=metodo,
                                     rtol=rtol, atol=atol, monodromia=False)
                    r1 = np.max(np.abs(xt2 - (x + lam * d[:n])) / escala)
                    if np.isfinite(r1) and r1 < r0:
                        break
                except (RuntimeError, FloatingPointError, ValueError):
                    pass
                lam /= 2
            d = d * lam
        x += d[:n]
        t += d[n]
    raise RuntimeError("shooting: Newton no converge")


def exponentes(phi: np.ndarray, periodo: float) -> np.ndarray:
    """Exponentes de Floquet `ln μ / T`, ordenados por parte real descendente."""
    mu = np.linalg.eigvals(phi).astype(complex)
    # Un multiplicador exactamente 0 (modo rígido que decae del todo, p. ej. la base interna del
    # GP) tiene exponente −∞: se escribe explícito, sin `log(0)` ni la parte imaginaria NaN.
    s = np.full(mu.shape, -np.inf + 0j)
    no_cero = mu != 0
    s[no_cero] = np.log(mu[no_cero]) / periodo
    return s[np.argsort(-s.real)]


def modo_de_fase(s: np.ndarray) -> int:
    """Índice del exponente más cercano a 0 (el modo de fase; `μ = 1`)."""
    return int(np.argmin(np.abs(s)))


def mayor_sin_fase(s: np.ndarray) -> complex:
    """El exponente de mayor parte real que no es el de fase."""
    k = modo_de_fase(s)
    return max((z for i, z in enumerate(s) if i != k), key=lambda z: z.real)


# -- BJT con las ecuaciones de ngspice (Ebers–Moll con IS, BF, BR; qb = 1) -----------

KB_NG, Q_NG = 1.3806226e-23, 1.6021918e-19      # constantes de ngspice 42
KB_CODATA, Q_CODATA = 1.380649e-23, 1.602176634e-19


def vt_de(temperatura: float, ngspice: bool = True) -> float:
    k, q = (KB_NG, Q_NG) if ngspice else (KB_CODATA, Q_CODATA)
    return k * temperatura / q


def colpitts_em(*, l, c1, c2, rc, ce, i, beta, is_=1e-15, br=1.0, cb=100e-9, rb_ext=1000.0,
                vcc=15.0, temperatura=300.15, ngspice=True) -> Sistema:
    """Colpitts del squegging; estado `[v_c, v_b, i_L, v_m − v_b, v_e]`."""
    vt = vt_de(temperatura, ngspice)
    ie = i * (1 + 1 / beta)

    def f(x):
        vc, vb, il, vcb, ve = x
        ebe, ebc = np.exp((vb - ve) / vt), np.exp((vb - vc) / vt)
        icc = is_ * (ebe - ebc) - is_ / br * (ebc - 1)
        ibb = is_ / beta * (ebe - 1) + is_ / br * (ebc - 1)
        return np.array([
            ((vcc - vc) / rc - il - icc) / c1,
            (il - vb / rb_ext - ibb) / c2,
            (vc - vb - vcb) / l,
            il / cb,
            (icc + ibb - ie) / ce,
        ], dtype=x.dtype)
    return Sistema(f)


def punto_inicial_colpitts(*, i, beta, rc, rb_ext=1000.0, vcc=15.0, is_=1e-15,
                           temperatura=300.15, ngspice=True, amplitud=0.4) -> np.ndarray:
    """Punto de trabajo (continua) más una amplitud en `v_b` para arrancar el transitorio."""
    vt = vt_de(temperatura, ngspice)
    ve_vbe = vt * math.log(i / is_ + 1)
    vb = -rb_ext * i / beta
    return np.array([vcc - rc * i, vb + amplitud, 0.0, vcc - rc * i - vb, vb - ve_vbe])


# -- Pierce con cristal y BJT de Ebers–Moll (netlist de `circuits_umbral_lineal_ngspice.pierce`) ----

LS_X, CS_X, C0_X, RS_X = 25e-3, 1e-12, 5e-12, 160.0       # cristal del gate CI9-50
R1_P, RB_P, VCC_P = 2000.0, 1e6, 10.0


def pierce_em(*, c1, c2, i, ce, beta=1e5, is_=1e-15, br=1.0, temperatura=300.15,
              ngspice=True) -> Sistema:
    """Pierce: `C1` b–0, `C2` c–0, `C0` b–c, cristal `Ls–Rs–Cs` b→c, `R1` a VCC en c, `RB` b–0,
    `IE` = `i` sacando corriente del emisor (netlist de ngspice, sin la VAF). Estado
    `[v_c, v_b, i_L, v_Cs, v_e]`; `C0` acopla las derivadas de `v_c` y `v_b` (masa constante).
    Las ecuaciones salen del netlist, no del dominio."""
    vt = vt_de(temperatura, ngspice)

    def f(x):
        vc, vb, il, vcs, ve = x
        ebe, ebc = np.exp((vb - ve) / vt), np.exp((vb - vc) / vt)
        icc = is_ * (ebe - ebc) - is_ / br * (ebc - 1)
        ibb = is_ / beta * (ebe - 1) + is_ / br * (ebc - 1)
        return np.array([
            (VCC_P - vc) / R1_P + il - icc,
            -il - vb / RB_P - ibb,
            (vb - vc) - RS_X * il - vcs,
            il / CS_X,
            icc + ibb - i,
        ], dtype=x.dtype)

    m = np.zeros((5, 5))
    m[0, 0], m[0, 1] = c2 + C0_X, -C0_X
    m[1, 0], m[1, 1] = -C0_X, c1 + C0_X
    m[2, 2] = LS_X
    m[3, 3] = 1.0
    m[4, 4] = ce
    return Sistema(f, lambda _x: m)


def punto_inicial_pierce(*, c1=None, c2=None, i, beta=1e5, is_=1e-15, temperatura=300.15,
                         ngspice=True, amplitud=0.05) -> np.ndarray:
    """Continua del Pierce (iL = 0, `v_Cs = v_b − v_c`) más una amplitud en `v_b`."""
    vt = vt_de(temperatura, ngspice)
    ib = i / (1 + beta)
    vb = -RB_P * ib
    vc = VCC_P - R1_P * (i - ib)
    ve = vb - vt * math.log(i / is_ + 1)
    return np.array([vc, vb + amplitud, 0.0, vb - vc, ve])


# -- BJT de Gummel–Poon como ngspice (`bjtload.c`, qb = 1): forma descriptora ----------

def _cj(v, cj0, vj, mj, fc):
    """Capacidad de unión de SPICE (con la extensión lineal por encima de FC·VJ)."""
    if cj0 is None:
        return 0.0 * v
    if np.real(v) < fc * vj:
        return cj0 * (1 - v / vj) ** (-mj)
    return cj0 / (1 - fc) ** (1 + mj) * (1 - fc * (1 + mj) + mj * v / vj)


def _arg2(cbe, xtf, itf):
    """`arg2` de ngspice (`bjtload.c`, VTF = ∞): `C_dif = TF·gbe·(1 + arg2)`, con
    `argtf = XTF·(cbe/(cbe + ITF))²`, `arg2 = argtf·(3 − 2·cbe/(cbe + ITF))` (sin ITF: `XTF`)."""
    if not xtf:
        return 0.0
    if not itf:
        return xtf
    t = cbe / (cbe + itf)
    return xtf * t * t * (3 - 2 * t)


def _rb_ib(ib, rb, rbm, irb):
    """`R(ib)` de ngspice: `RBM + 3(RB − RBM)(tan z − z)/(z tan² z)` con sus constantes
    redondeadas (14,59025 y 2,4317) y `ib/IRB ≥ 1e-9`."""
    if irb is None:
        return rb + 0.0 * ib
    a = ib / irb
    if np.real(a) < 1e-9:
        a = 1e-9 + 0.0 * a
    z = (-1 + np.sqrt(1 + 14.59025 * a)) / (2.4317 * np.sqrt(a))
    tz = np.tan(z)
    return rbm + 3 * (rb - rbm) * (tz - z) / (z * tz * tz)


def colpitts_gp(*, l, c1, c2, rc, ce, i, beta, par: dict, cb=100e-9, rb_ext=1000.0, vcc=15.0,
                temperatura=300.15, ngspice=True) -> Sistema:
    """Colpitts con el BJT de Gummel–Poon nativo; estado
    `[v_c, v_b, i_L, v_m − v_b, v_e, v_bi]` (`v_bi`: base interna).

    `par`: `is_`, `tf`, `cje`, `vje`, `mje`, `cjc`, `vjc`, `mjc`, `fc`, `rb`, `rbm`, `irb`
    (floats; `None` = no está; `vje…` por defecto 0,75 / 0,33 / 0,75 / 0,33 / 0,5).
    `R` usa la corriente de base **estática** `IS(e^{vbe/VT} − 1)/β`, como ngspice.
    """
    vt = vt_de(temperatura, ngspice)
    ie = i * (1 + 1 / beta)
    p = dict(is_=1e-15, tf=None, cje=None, vje=0.75, mje=0.33, cjc=None, vjc=0.75, mjc=0.33,
             fc=0.5, rb=None, rbm=None, irb=None, xtf=None, itf=None)
    p.update(par)
    is_, tf = p["is_"], p["tf"] or 0.0
    rb = p["rb"]
    rbm = rb if p["rbm"] is None else p["rbm"]

    def piezas(x):
        vc, vb, il, vcb, ve, vbi = x
        vbe, vbc = vbi - ve, vbi - vc
        ebe, ebc = np.exp(vbe / vt), np.exp(vbc / vt)
        icc = is_ * (ebe - ebc) - is_ * (ebc - 1)          # BR = 1
        ibd = is_ / beta * (ebe - 1) + is_ * (ebc - 1)
        ib_est = is_ / beta * (ebe - 1)
        gm = is_ / vt * ebe
        cbe = tf * gm * (1 + _arg2(is_ * (ebe - 1), p["xtf"], p["itf"])) + _cj(vbe, p["cje"], p["vje"], p["mje"], p["fc"])
        cbc = _cj(vbc, p["cjc"], p["vjc"], p["mjc"], p["fc"])
        r = _rb_ib(ib_est, rb, rbm, p["irb"]) if rb is not None else 0.0 * vbe
        return vbe, vbc, icc, ibd, cbe, cbc, r

    def fm(x):
        vc, vb, il, vcb, ve, vbi = x
        _vbe, _vbc, icc, ibd, cbe, cbc, r = piezas(x)
        ibx = (vb - vbi) / r if rb is not None else 0.0 * vb
        fx = np.array([
            (vcc - vc) / rc - il - icc,
            il - vb / rb_ext - ibx,
            vc - vb - vcb,
            il / cb,
            icc + ibd - ie,
            ibx - ibd,
        ], dtype=x.dtype)
        z = 0.0 * x[0]
        m = np.array([[z] * 6 for _ in range(6)], dtype=x.dtype)
        # nudo c: C1·v̇c − cbc·(v̇bi − v̇c) = …
        m[0, 0], m[0, 5] = c1 + cbc, -cbc
        m[1, 1] = c2
        m[2, 2] = l
        m[3, 3] = 1.0
        # nudo e: CE·v̇e − cbe·(v̇bi − v̇e) = …
        m[4, 4], m[4, 5] = ce + cbe, -cbe
        # nudo bi: cbe·(v̇bi − v̇e) + cbc·(v̇bi − v̇c) = …
        m[5, 4], m[5, 0], m[5, 5] = -cbe, -cbc, cbe + cbc
        return fx, m
    return Sistema(lambda x: fm(x)[0], lambda x: fm(x)[1], fm)


def punto_inicial_colpitts_gp(*, i, beta, rc, par: dict, rb_ext=1000.0, vcc=15.0,
                              temperatura=300.15, ngspice=True, amplitud=0.4) -> np.ndarray:
    """Continua del GP (con `R(ib)` en la base) más una amplitud en `v_b`."""
    vt = vt_de(temperatura, ngspice)
    is_ = par.get("is_", 1e-15)
    vbe = vt * math.log(i / is_ + 1)
    ib = i / beta
    rb = par.get("rb")
    r = 0.0 if rb is None else float(_rb_ib(ib, rb, par.get("rbm") or rb, par.get("irb")))
    vb = -rb_ext * ib
    vbi = vb - r * ib
    return np.array([vcc - rc * i, vb + amplitud, 0.0, vcc - rc * i - vb, vbi - vbe, vbi])


def hartley_gp(*, ce, i, beta, par: dict, l1=10e-6, l2=5e-6, m=2e-6, c1=1e-9, r1=1000.0, vcc=30.0,
               temperatura=300.15, ngspice=True) -> Sistema:
    """Hartley con el BJT de Gummel–Poon nativo, escrito a partir del netlist de ngspice de
    `circuits_gp_ngspice`/`hart_ng` (R1 y L1 en paralelo de VCC al colector, L2 de la base a masa,
    K entre L1 y L2 con los puntos en VCC y en la base, C1 de la base al colector, IE = `i`
    sin factor de β), no del dominio. Estado `[v_c, v_b, i_1, i_2, v_e, v_bi]`: `i_1` entra en L1
    desde VCC, `i_2` va de la base a masa.  `L1·i̇1 + M·i̇2 = VCC − v_c`, `M·i̇1 + L2·i̇2 = v_b`."""
    vt = vt_de(temperatura, ngspice)
    p = dict(is_=1e-15, tf=None, cje=None, vje=0.75, mje=0.33, cjc=None, vjc=0.75, mjc=0.33,
             fc=0.5, rb=None, rbm=None, irb=None, xtf=None, itf=None)
    p.update(par)
    is_, tf = p["is_"], p["tf"] or 0.0
    rb = p["rb"]
    rbm = rb if p["rbm"] is None else p["rbm"]

    def fm(x):
        vc, vb, i1, i2, ve, vbi = x
        vbe, vbc = vbi - ve, vbi - vc
        ebe, ebc = np.exp(vbe / vt), np.exp(vbc / vt)
        icc = is_ * (ebe - ebc) - is_ * (ebc - 1)
        ibd = is_ / beta * (ebe - 1) + is_ * (ebc - 1)
        ib_est = is_ / beta * (ebe - 1)
        gm = is_ / vt * ebe
        cbe = tf * gm * (1 + _arg2(is_ * (ebe - 1), p["xtf"], p["itf"])) + _cj(vbe, p["cje"], p["vje"], p["mje"], p["fc"])
        cbc = _cj(vbc, p["cjc"], p["vjc"], p["mjc"], p["fc"])
        r = _rb_ib(ib_est, rb, rbm, p["irb"]) if rb is not None else 0.0 * vbe
        ibx = (vb - vbi) / r if rb is not None else 0.0 * vb
        fx = np.array([
            (vcc - vc) / r1 + i1 - icc,
            -i2 - ibx,
            vcc - vc,
            vb,
            icc + ibd - i,
            ibx - ibd,
        ], dtype=x.dtype)
        z = 0.0 * x[0]
        mm = np.array([[z] * 6 for _ in range(6)], dtype=x.dtype)
        mm[0, 0], mm[0, 1], mm[0, 5] = c1 + cbc, -c1, -cbc
        mm[1, 0], mm[1, 1] = -c1, c1
        mm[2, 2], mm[2, 3] = l1, m
        mm[3, 2], mm[3, 3] = m, l2
        mm[4, 4], mm[4, 5] = ce + cbe, -cbe
        mm[5, 4], mm[5, 0], mm[5, 5] = -cbe, -cbc, cbe + cbc
        return fx, mm
    return Sistema(lambda x: fm(x)[0], lambda x: fm(x)[1], fm)


def punto_inicial_hartley_gp(*, i, beta, par: dict, vcc=30.0, temperatura=300.15, ngspice=True,
                             amplitud=0.05) -> np.ndarray:
    """Continua del Hartley GP (L1 y L2 son cortos: v_c = VCC, v_b = 0) más una amplitud en v_b."""
    vt = vt_de(temperatura, ngspice)
    is_ = par.get("is_", 1e-15)
    vbe = vt * math.log(i / is_ + 1)
    ib = i / beta
    rb = par.get("rb")
    r = 0.0 if rb is None else float(_rb_ib(ib, rb, par.get("rbm") or rb, par.get("irb")))
    vbi = -r * ib
    return np.array([vcc, amplitud, i, -ib, vbi - vbe, vbi])


def pierce_gp(*, c1, c2, i, ce, beta, par: dict, temperatura=300.15, ngspice=True) -> Sistema:
    """Pierce con cristal y BJT de Gummel–Poon nativo (mismo netlist que `pierce_em`, IE = `i`):
    estado `[v_c, v_b, i_L, v_Cs, v_e, v_bi]`.  `RB` externa de 1 MΩ de la base a masa."""
    vt = vt_de(temperatura, ngspice)
    p = dict(is_=1e-15, tf=None, cje=None, vje=0.75, mje=0.33, cjc=None, vjc=0.75, mjc=0.33,
             fc=0.5, rb=None, rbm=None, irb=None, xtf=None, itf=None)
    p.update(par)
    is_, tf = p["is_"], p["tf"] or 0.0
    rb = p["rb"]
    rbm = rb if p["rbm"] is None else p["rbm"]

    def fm(x):
        vc, vb, il, vcs, ve, vbi = x
        vbe, vbc = vbi - ve, vbi - vc
        ebe, ebc = np.exp(vbe / vt), np.exp(vbc / vt)
        icc = is_ * (ebe - ebc) - is_ * (ebc - 1)
        ibd = is_ / beta * (ebe - 1) + is_ * (ebc - 1)
        ib_est = is_ / beta * (ebe - 1)
        gm = is_ / vt * ebe
        cbe = tf * gm * (1 + _arg2(is_ * (ebe - 1), p["xtf"], p["itf"])) + _cj(vbe, p["cje"], p["vje"], p["mje"], p["fc"])
        cbc = _cj(vbc, p["cjc"], p["vjc"], p["mjc"], p["fc"])
        r = _rb_ib(ib_est, rb, rbm, p["irb"]) if rb is not None else 0.0 * vbe
        ibx = (vb - vbi) / r if rb is not None else 0.0 * vb
        fx = np.array([
            (VCC_P - vc) / R1_P + il - icc,
            -il - vb / RB_P - ibx,
            (vb - vc) - RS_X * il - vcs,
            il / CS_X,
            icc + ibd - i,
            ibx - ibd,
        ], dtype=x.dtype)
        z = 0.0 * x[0]
        mm = np.array([[z] * 6 for _ in range(6)], dtype=x.dtype)
        mm[0, 0], mm[0, 1], mm[0, 5] = c2 + C0_X + cbc, -C0_X, -cbc
        mm[1, 0], mm[1, 1] = -C0_X, c1 + C0_X
        mm[2, 2] = LS_X
        mm[3, 3] = 1.0
        mm[4, 4], mm[4, 5] = ce + cbe, -cbe
        mm[5, 4], mm[5, 0], mm[5, 5] = -cbe, -cbc, cbe + cbc
        return fx, mm
    return Sistema(lambda x: fm(x)[0], lambda x: fm(x)[1], fm)


def punto_inicial_pierce_gp(*, i, beta, par: dict, temperatura=300.15, ngspice=True,
                            amplitud=0.05) -> np.ndarray:
    """Continua del Pierce GP (iL = 0, `v_Cs = v_b − v_c`) más una amplitud en `v_b`."""
    vt = vt_de(temperatura, ngspice)
    is_ = par.get("is_", 1e-15)
    ib = i / (1 + beta)
    vb = -RB_P * ib
    vc = VCC_P - R1_P * (i - ib)
    r = 0.0 if par.get("rb") is None else float(_rb_ib(ib, par["rb"], par.get("rbm") or par["rb"], par.get("irb")))
    vbi = vb - r * ib
    ve = vbi - vt * math.log(i / is_ + 1)
    return np.array([vc, vb + amplitud, 0.0, vb - vc, ve, vbi])
