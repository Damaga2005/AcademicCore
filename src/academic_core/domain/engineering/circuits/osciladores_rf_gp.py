# SPDX-License-Identifier: MIT
"""CI-9 (gate CI9-53): balance armónico y Floquet con las cargas del BJT de
Gummel–Poon y la resistencia de base que depende de la corriente.

El balance y Floquet de `osciladores_rf_real` (CI9-47 a 52) llevan Cπ, Cμ y
rbb **constantes** dentro de la red lineal. Aquí el transistor es una
multipuerta no lineal entre la base exterior `b`, el colector y el emisor:

* `ic = IS·(e^{vbe/VT} − 1)` con la corriente media fijada por la
  polarización (`⟨ic⟩ = I`, de ahí la continua de `vbe`); `ib = ic/β`;
* carga base-emisor `q_be = TF·ic + Q_je(vbe) + Cπ·vbe` y base-colector
  `q_bc = Q_jc(vbc) + Cμ·vbc`, con las capacidades de unión de Gummel–Poon
  tal como las carga ngspice (`CJ·(1 − v/VJ)^{−MJ}` hasta `FC·VJ` y la
  extensión lineal de la capacidad por encima);
* resistencia de base entre `b` y la base interna, `v_bb = R(ib)·i_rb`, con
  `i_rb = ib + dq_be/dt + dq_bc/dt` y la `R(ib)` de Gummel–Poon con `IRB`
  (`RBM + 3·(RB − RBM)·(tan z − z)/(z·tan² z)`), o `RB` constante. `qb = 1`
  (sin VAF, VAR, IKF ni IKR) e `ib` estática `ic/β` (la de ngspice).

`vbe` y `vbc` son las tensiones **internas** (las de las uniones). La red
exterior (`_circuito_hb` sin Cπ, Cμ ni rbb) da `Z(s)`: de las inyecciones
`ic` (c→e), `ib + i_qbe` (b→e) e `i_qbc` (b→c) a `vbe` y `vbc` exteriores; y
`vbe = vbe_ext − v_bb`, `vbc = vbc_ext − v_bb`. Las corrientes continuas que
entran a la red no dependen de la amplitud (`I`, `I/β`; las de carga son de
media nula), así que la continua de `vbc` interna es `−VCB − ⟨v_bb⟩`, con
`VCB = V_C − V_B` exterior del punto de trabajo (dato: hace falta con `CJC`).

Floquet: la perturbación de `(vbe, vbc)` da `δic = g·δvbe`,
`δq_be = C_be(t)·δvbe`, `δq_bc = C_bc(t)·δvbc` y
`δv_bb = R(t)·δi_rb + i_rb(t)·R'(ib)·(g/β)·δvbe`; en la base de Hill
`f(λ) = det(I − M(λ))` (Toeplitz de esos coeficientes y `Z(λ + jkω)`). El
espectro completo es el de `P(λ) = Π_k det A(λ + jkω)·f(λ)` (Aberth en coma
flotante, con la completitud comprobada por el cociente `P/Π(λ − zᵢ)`).

`XTF`/`ITF` (con `VTF` = ∞) escalan la carga de difusión: `q = TF·ic·(1 + a₁)` y
`C = TF·g·(1 + a₂)` con `a₁ = XTF·(ic/(ic + ITF))²` y `a₂ = a₁·(3 − 2·ic/(ic + ITF))`
(sin `ITF`, `a₁ = a₂ = XTF`), como en ngspice.

Lo que **no** está: la carga de difusión inversa (TR) y la corriente inversa
(`vbc` en inversa), Early y alta inyección en `qb`, `VTF`, la
fase en exceso (PTF), la fracción `XCJC` < 1, la capacidad de sustrato, el
ruido y la temperatura (TNOM = temperatura). El montaje es el de
`estabilidad_amplitud` (fuente de corriente o RE ∥ CE en el emisor).
"""

from __future__ import annotations

import cmath
from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.engineering.math.decimal_complex import DecimalComplex as DC
from academic_core.domain.engineering.math.trig import decimal_cos, decimal_pi, decimal_sin

from .contrato import EntradaInvalida, con_precision
from .filtros_mna_s import MnaS
from .osciladores import Oscilador
from .osciladores_rf import Transistor
from .osciladores_rf_real import (
    EstabilidadAmplitud,
    _circuito_hb,
    _cristal_dominio,
    _lu_flotante,
    _NucleoBalance,
    _positivo,
    _sol_flotante,
    estabilidad_amplitud,
    tension_termica,
)

__all__ = ["AmplitudGP", "ModeloGP", "balance_gummel_poon", "floquet_gummel_poon", "resistencia_base"]

_UNO = Decimal(1)
_CERO = Decimal(0)
_DOS = Decimal(2)


@dataclass(frozen=True)
class ModeloGP:
    """Parámetros del BJT (nombres de SPICE; texto o Decimal; `None` = no está).

    Los valores por defecto de `vje`, `mje`, `vjc`, `mjc` y `fc` son los de
    SPICE. `is_` hace falta con `cje` (la carga de unión ve la `vbe` absoluta)
    y `vcb` (V_C − V_B exterior en continua) con `cjc`. `rbm` por defecto es
    `rb`; `irb` solo con `rb`."""

    is_: object = None
    tf: object = None
    cje: object = None
    vje: object = "0.75"
    mje: object = "0.33"
    cjc: object = None
    vjc: object = "0.75"
    mjc: object = "0.33"
    fc: object = "0.5"
    rb: object = None
    rbm: object = None
    irb: object = None
    cpi: object = None
    cmu: object = None
    vcb: object = None
    xtf: object = None
    itf: object = None


@dataclass(frozen=True)
class _GP:
    """`ModeloGP` validado (Decimal; `None` = no está)."""

    is_: Decimal | None
    tf: Decimal | None
    cje: Decimal | None
    vje: Decimal
    mje: Decimal
    cjc: Decimal | None
    vjc: Decimal
    mjc: Decimal
    fc: Decimal
    rb: Decimal | None
    rbm: Decimal | None
    irb: Decimal | None
    cpi: Decimal | None
    cmu: Decimal | None
    vcb: Decimal | None
    xtf: Decimal | None = None
    itf: Decimal | None = None

    @property
    def con_be(self) -> bool:
        return any(v is not None for v in (self.tf, self.cje, self.cpi))

    @property
    def con_bc(self) -> bool:
        return self.cjc is not None or self.cmu is not None


def _opcional(valor, nombre: str) -> Decimal | None:
    return None if valor in (None, "") else _positivo(valor, nombre)


@dataclass(frozen=True)
class AmplitudGP:
    x: Decimal                      # V1/VT de la fundamental de vbe interna (fase 0)
    v_base: Decimal                 # V1 (V), interna
    f: Decimal                      # Hz
    armonicos: tuple                # (n, V_n interna complejo, |V_n|/V1)
    g_compleja: tuple               # (Re, Im) de Ic1/V1 (S)
    residuo: Decimal
    rectificacion: Decimal          # ⟨e^{vbe_ac/VT}⟩
    vbe_exterior: tuple             # V_n de vb − ve exteriores, n = 1..N (= interna + v_bb)
    vbe_continua: Decimal | None    # continua de vbe interna (con IS)
    vbc_continua: Decimal | None    # continua de vbc interna (con CJC)
    verificacion: tuple = ()
    supuestos: tuple = ()


def _valida(modelo: ModeloGP) -> _GP:
    if not isinstance(modelo, ModeloGP):
        raise EntradaInvalida("modelo: un ModeloGP")
    gp = _GP(
        is_=_opcional(modelo.is_, "IS"), tf=_opcional(modelo.tf, "TF"),
        cje=_opcional(modelo.cje, "CJE"), vje=_positivo(modelo.vje, "VJE"),
        mje=_positivo(modelo.mje, "MJE"), cjc=_opcional(modelo.cjc, "CJC"),
        vjc=_positivo(modelo.vjc, "VJC"), mjc=_positivo(modelo.mjc, "MJC"),
        fc=_positivo(modelo.fc, "FC"), rb=_opcional(modelo.rb, "RB"),
        rbm=_opcional(modelo.rbm, "RBM"), irb=_opcional(modelo.irb, "IRB"),
        cpi=_opcional(modelo.cpi, "Cπ"), cmu=_opcional(modelo.cmu, "Cμ"),
        vcb=None if modelo.vcb in (None, "") else Decimal(str(modelo.vcb)),
        xtf=_opcional(modelo.xtf, "XTF"), itf=_opcional(modelo.itf, "ITF"))
    if gp.xtf is not None and gp.tf is None:
        raise EntradaInvalida("XTF escala la carga de difusión: hace falta TF")
    if gp.itf is not None and gp.xtf is None:
        raise EntradaInvalida("ITF solo actúa con XTF (VTF no está soportado)")
    for m_, nombre in ((gp.mje, "MJE"), (gp.mjc, "MJC")):
        if m_ >= _UNO:
            raise EntradaInvalida(f"{nombre} < 1")
    if gp.fc >= _UNO:
        raise EntradaInvalida("FC < 1")
    if gp.cje is not None and gp.is_ is None:
        raise EntradaInvalida("con CJE hace falta IS (la carga de unión ve la vbe absoluta)")
    if gp.cjc is not None and gp.vcb is None:
        raise EntradaInvalida("con CJC hace falta vcb = V_C − V_B exterior en continua")
    if gp.rb is None and (gp.rbm is not None or gp.irb is not None):
        raise EntradaInvalida("RBM e IRB van con RB")
    if gp.rbm is not None and gp.rbm > gp.rb:
        raise EntradaInvalida("RBM ≤ RB")
    return gp


def _carga_union(v: Decimal, cj: Decimal | None, vj: Decimal, mj: Decimal,
                 fc: Decimal) -> tuple:
    """`(q, C)` de la unión de SPICE (la de ngspice: `bjtload.c`)."""
    if cj is None:
        return _CERO, _CERO
    fcv = fc * vj
    if v < fcv:
        arg = _UNO - v / vj
        sarg = (-mj * arg.ln()).exp()
        return vj * cj * (_UNO - arg * sarg) / (_UNO - mj), cj * sarg
    f1 = vj * (_UNO - ((_UNO - mj) * (_UNO - fc).ln()).exp()) / (_UNO - mj)
    f2 = ((_UNO + mj) * (_UNO - fc).ln()).exp()
    f3 = _UNO - fc * (_UNO + mj)
    czof2 = cj / f2
    q = cj * f1 + czof2 * (f3 * (v - fcv) + mj / (_DOS * vj) * (v * v - fcv * fcv))
    return q, czof2 * (f3 + mj * v / vj)


def _tan(z: Decimal) -> Decimal:
    return decimal_sin(z) / decimal_cos(z)


def resistencia_base(ib, rb, rbm=None, irb=None) -> Decimal:
    """`R(ib)` de Gummel–Poon con `qb = 1`: `RB` sin `IRB`; con `IRB`,
    `RBM + 3·(RB − RBM)·(tan z − z)/(z·tan² z)`,
    `z = (−1 + √(1 + 144·ib/(π²·IRB)))/((24/π²)·√(ib/IRB))` (con
    `ib/IRB ≥ 1e-9`, como ngspice)."""
    with con_precision():
        rb_ = _positivo(rb, "RB")
        rbm_ = rb_ if rbm in (None, "") else _positivo(rbm, "RBM")
        if irb in (None, ""):
            return rb_
        a = max(Decimal(str(ib)) / _positivo(irb, "IRB"), Decimal("1e-9"))
        pi2 = decimal_pi() ** 2
        z = (-_UNO + (_UNO + 144 * a / pi2).sqrt()) / (24 / pi2 * a.sqrt())
        t = _tan(z)
        return rbm_ + 3 * (rb_ - rbm_) * (t - z) / (z * t * t)


class _NucleoGP:
    """Balance armónico por puertas con el transistor de Gummel–Poon."""

    def __init__(self, osc, rd, ie, vt, bd, rbd, ro, cbd, ced, red_, crd, gp: _GP,
                 armonicos: int, puntos: int):
        self.osc, self.ie, self.vt, self.bd, self.gp = osc, ie, vt, bd, gp
        self.n, self.m = armonicos, puntos
        circuito, self.emisor = _circuito_hb(osc, rd, Transistor(ro=ro), rbd, cbd, ced,
                                             re_=red_, cristal=crd)
        self.red = MnaS(circuito)
        self.inv_b = _CERO if bd is None else _UNO / bd
        self.pi2 = _DOS * decimal_pi()
        self.con_bc = gp.con_bc
        # La continua de vbc interna es incógnita si depende de ⟨v_bb⟩ y la usa CJC.
        self.con_dc = gp.cjc is not None and gp.rb is not None
        self.cache: dict = {}
        self.tablas: dict = {}
        self.rbm = None if gp.rb is None else (gp.rb if gp.rbm is None else gp.rbm)

    # -- red exterior ---------------------------------------------------------
    def z(self, s_: DC) -> tuple:
        """`Z(s)`: 2×3, de (ic c→e, ib + i_qbe b→e, i_qbc b→c) a (vbe, vbc) exteriores."""
        clave = (s_.re, s_.im)
        if clave not in self.cache:
            e = self.emisor
            filas = ([], [])
            for desde, hacia in (("c", e), ("b", e), ("b", "c")):
                x = self.red.resuelve(s_, corrientes=((desde, hacia, _UNO),))
                filas[0].append(x["b"] - x[e])
                filas[1].append(x["b"] - x["c"])
            self.cache[clave] = (tuple(filas[0]), tuple(filas[1]))
        return self.cache[clave]

    def _xtf(self, cbe: Decimal) -> tuple:
        """`(argtf, arg2)` de la carga de difusión con XTF/ITF (`(0, 0)` sin XTF)."""
        gp = self.gp
        if gp.xtf is None:
            return _CERO, _CERO
        if gp.itf is None:
            return gp.xtf, gp.xtf
        temp = cbe / (cbe + gp.itf)
        a1 = gp.xtf * temp * temp
        return a1, a1 * (3 - _DOS * temp)

    # -- formas de onda ---------------------------------------------------------
    def _rejilla(self, m: int, hasta: int):
        clave = (m, hasta)
        if clave not in self.tablas:
            ang = [self.pi2 * k / m for k in range(m)]
            self.tablas[clave] = [[(decimal_cos(n * t), decimal_sin(n * t)) for t in ang]
                                  for n in range(hasta + 1)]
        return self.tablas[clave]

    def _sintetiza(self, arm: list, cs, m: int) -> list:
        """`Re Σ_{n≥1} X_n·e^{jnθ}` en la rejilla (`arm[n]`, `arm[0]` sin usar)."""
        out = [_CERO] * m
        for n in range(1, len(arm)):
            xn = arm[n]
            if xn is None or (xn.re == 0 and xn.im == 0):
                continue
            fila = cs[n]
            for k in range(m):
                out[k] += xn.re * fila[k][0] - xn.im * fila[k][1]
        return out

    def _analiza(self, x: list, cs, m: int, hasta: int) -> list:
        """`[⟨x⟩, X_1, …, X_hasta]` con `X_n = (2/m)·Σ x·e^{−jnθ}`."""
        out = [DC(sum(x, _CERO) / m, _CERO)]
        for n in range(1, hasta + 1):
            fila = cs[n]
            re_ = sum((x[k] * fila[k][0] for k in range(m)), _CERO)
            im_ = -sum((x[k] * fila[k][1] for k in range(m)), _CERO)
            out.append(DC(_DOS * re_ / m, _DOS * im_ / m))
        return out

    def desempaqueta(self, u: list) -> tuple:
        """`(x, ω, Vbe[0..N], Vbc[0..N] o None, continua de vbc o None)`."""
        n = self.n
        vt = self.vt
        vbe = [None, DC(u[0] * vt, _CERO)] + [DC(u[2 + 2 * k], u[3 + 2 * k])
                                             for k in range(n - 1)]
        i = 2 + 2 * (n - 1)
        vbc = None
        if self.con_bc:
            vbc = [None] + [DC(u[i + 2 * k], u[i + 1 + 2 * k]) for k in range(n)]
            i += 2 * n
        dc = u[i] if self.con_dc else None
        return u[0], u[1], vbe, vbc, dc

    def formas(self, u: list, m: int | None = None) -> dict:
        """Formas de onda en la rejilla y sus armónicos (todo lo del transistor)."""
        m = m or self.m
        gp, vt, ie = self.gp, self.vt, self.ie
        x, w, vbe, vbc, dc = self.desempaqueta(u)
        cs = self._rejilla(m, self.n)
        vbe_t = self._sintetiza(vbe, cs, m)
        ex = [(v / vt).exp() for v in vbe_t]
        media = sum(ex, _CERO) / m
        if gp.is_ is None:
            ic_t = [ie * e_ / media for e_ in ex]
            g_t = [i_ / vt for i_ in ic_t]
            vbe_dc = None
        else:
            ic_t = [(ie + gp.is_) * e_ / media - gp.is_ for e_ in ex]
            g_t = [(i_ + gp.is_) / vt for i_ in ic_t]
            vbe_dc = vt * ((ie + gp.is_) / (gp.is_ * media)).ln()
        ib_t = [i_ * self.inv_b for i_ in ic_t]
        out = dict(x=x, w=w, vbe=vbe, vbc=vbc, m=m, media=media, ic_t=ic_t, g_t=g_t,
                   ib_t=ib_t, vbe_dc=vbe_dc)
        # Cargas: q y C(t) = dq/dv.
        qbe_t, cbe_t = [_CERO] * m, [_CERO] * m
        if gp.con_be:
            for k in range(m):
                q, c = _CERO, _CERO
                if gp.tf is not None:
                    # ngspice: q = TF·cbe·(1 + argtf), C = TF·gbe·(1 + arg2), con
                    # argtf = XTF·(cbe/(cbe + ITF))² y arg2 = argtf·(3 − 2·cbe/(cbe + ITF)) (VTF = ∞).
                    a1, a2 = self._xtf(ic_t[k])
                    q += gp.tf * ic_t[k] * (_UNO + a1)
                    c += gp.tf * g_t[k] * (_UNO + a2)
                if gp.cje is not None:
                    qj, cj = _carga_union(vbe_dc + vbe_t[k], gp.cje, gp.vje, gp.mje, gp.fc)
                    q += qj
                    c += cj
                if gp.cpi is not None:
                    q += gp.cpi * vbe_t[k]
                    c += gp.cpi
                qbe_t[k], cbe_t[k] = q, c
        qbc_t, cbc_t = [_CERO] * m, [_CERO] * m
        vbc_dc = None
        if self.con_bc:
            vbc_t = self._sintetiza(vbc, cs, m)
            if gp.cjc is not None:
                vbc_dc = dc if self.con_dc else -gp.vcb
            for k in range(m):
                q, c = _CERO, _CERO
                if gp.cjc is not None:
                    qj, cj = _carga_union(vbc_dc + vbc_t[k], gp.cjc, gp.vjc, gp.mjc, gp.fc)
                    q += qj
                    c += cj
                if gp.cmu is not None:
                    q += gp.cmu * vbc_t[k]
                    c += gp.cmu
                qbc_t[k], cbc_t[k] = q, c
        out.update(qbe_t=qbe_t, cbe_t=cbe_t, qbc_t=qbc_t, cbc_t=cbc_t, vbc_dc=vbc_dc)
        n = self.n
        ic = self._analiza(ic_t, cs, m, n)
        ib = self._analiza(ib_t, cs, m, n)
        qbe = self._analiza(qbe_t, cs, m, n)
        qbc = self._analiza(qbc_t, cs, m, n)
        iqbe = [None] + [qbe[k] * DC(_CERO, Decimal(k) * w) for k in range(1, n + 1)]
        iqbc = [None] + [qbc[k] * DC(_CERO, Decimal(k) * w) for k in range(1, n + 1)]
        out.update(ic=ic, ib=ib, iqbe=iqbe, iqbc=iqbc)
        # Resistencia de base: v_bb = R(ib)·i_rb, i_rb = ib + dq_be/dt + dq_bc/dt.
        if gp.rb is not None:
            iq = [None] + [iqbe[k] + iqbc[k] for k in range(1, n + 1)]
            irb_t = [a + b for a, b in zip(ib_t, self._sintetiza(iq, cs, m))]
            r_t = [self.r(i_) for i_ in ib_t]
            vbb = self._analiza([r_ * i_ for r_, i_ in zip(r_t, irb_t)], cs, m, n)
            out.update(irb_t=irb_t, r_t=r_t, vbb=vbb)
        else:
            out.update(vbb=[DC(_CERO, _CERO)] * (n + 1))
        return out

    def r(self, ib: Decimal) -> Decimal:
        gp = self.gp
        if gp.irb is None:
            return gp.rb
        a = max(ib / gp.irb, Decimal("1e-9"))
        pi2 = decimal_pi() ** 2
        z = (-_UNO + (_UNO + 144 * a / pi2).sqrt()) / (24 / pi2 * a.sqrt())
        t = _tan(z)
        return self.rbm + 3 * (gp.rb - self.rbm) * (t - z) / (z * t * t)

    def dr(self, ib: Decimal) -> Decimal:
        """dR/dib (diferencia centrada; 0 en la zona recortada de ngspice)."""
        gp = self.gp
        if gp.irb is None or ib / gp.irb <= Decimal("1e-9"):
            return _CERO
        h = ib * Decimal("1e-15")
        return (self.r(ib + h) - self.r(ib - h)) / (_DOS * h)

    # -- residuo y Newton --------------------------------------------------------
    def residuo(self, u: list, m: int | None = None) -> list:
        f = self.formas(u, m)
        vt = self.vt
        w = f["w"]
        out = []
        for n in range(1, self.n + 1):
            z_ = self.z(DC(_CERO, Decimal(n) * w))
            iny = (f["ic"][n], f["ib"][n] + f["iqbe"][n], f["iqbc"][n])
            ext = [sum((z_[o][j] * iny[j] for j in range(3)), DC(_CERO, _CERO)) for o in (0, 1)]
            r_be = f["vbe"][n] - (ext[0] - f["vbb"][n])
            out += [r_be.re / vt, r_be.im / vt]
            if self.con_bc:
                r_bc = f["vbc"][n] - (ext[1] - f["vbb"][n])
                out += [r_bc.re / vt, r_bc.im / vt]
        if self.con_dc:
            out.append((f["vbc_dc"] + self.gp.vcb + f["vbb"][0].re) / vt)
        return out

    def resuelve(self, u0: list, pasos: int = 80) -> list:
        """Newton amortiguado (jacobiano por diferencias, como `_NucleoBalance`)."""
        vt = self.vt

        def escala(u_, k):
            return abs(u_[k]) if k < 2 else vt * u_[0]
        norma = lambda r_: max((abs(z) for z in r_), default=_CERO)  # noqa: E731
        u = list(u0)
        r_u = self.residuo(u)
        for _ in range(pasos):
            if norma(r_u) <= Decimal("1e-38"):
                return u
            cols = []
            for k in range(len(u)):
                paso = escala(u, k) * Decimal("1e-15")
                up = u[:]
                up[k] += paso
                cols.append([(rp - r0) / paso for rp, r0 in zip(self.residuo(up), r_u)])
            jac = [[cols[k][i] for k in range(len(u))] for i in range(len(u))]
            du = _NucleoBalance._lineal(jac, [-z for z in r_u])
            lam = _UNO
            for _k in range(40):
                cand = [ui + lam * di for ui, di in zip(u, du)]
                if cand[0] > 0:
                    r_c = self.residuo(cand)
                    if norma(r_c) < norma(r_u):
                        break
                lam /= 2
            else:
                raise EntradaInvalida("el balance de Gummel–Poon no mejora el residuo")
            u, r_u = cand, r_c
        if norma(r_u) <= Decimal("1e-38"):
            return u
        raise EntradaInvalida(f"el balance de Gummel–Poon no converge en {pasos} pasos")

    def residuo_relativo(self, u: list, m: int | None = None) -> Decimal:
        """máx |residuo| (en VT) / x: el de la fundamental de vbe como referencia."""
        return max(abs(z) for z in self.residuo(u, m)) / u[0]


# ---------------------------------------------------------------------------
# Equivalente lineal (semillas) y entradas comunes
# ---------------------------------------------------------------------------

def _equivalentes(gp: _GP, ie: Decimal, vt: Decimal, bd) -> tuple:
    """(Cπ, Cμ, rbb) de pequeña señal en el punto Q (solo para las semillas)."""
    cpi = _CERO
    if gp.tf is not None:
        if gp.xtf is None:
            a2 = _CERO
        elif gp.itf is None:
            a2 = gp.xtf
        else:
            temp = ie / (ie + gp.itf)
            a2 = gp.xtf * temp * temp * (3 - _DOS * temp)
        cpi += gp.tf * ie / vt * (_UNO + a2)
    if gp.cje is not None:
        vbe = vt * ((ie + gp.is_) / gp.is_).ln()
        cpi += _carga_union(vbe, gp.cje, gp.vje, gp.mje, gp.fc)[1]
    if gp.cpi is not None:
        cpi += gp.cpi
    cmu = _CERO
    if gp.cjc is not None:
        cmu += _carga_union(-gp.vcb, gp.cjc, gp.vjc, gp.mjc, gp.fc)[1]
    if gp.cmu is not None:
        cmu += gp.cmu
    rbb = None
    if gp.rb is not None:
        rbb = gp.rb if bd is None else resistencia_base(ie / bd, gp.rb, gp.rbm, gp.irb)
    return (cpi if cpi > 0 else None), (cmu if cmu > 0 else None), rbb


def _entradas(osc, r, i_polarizacion, modelo, beta, r_base, ro, cb, ce, r_emisor,
              temperatura, cristal):
    if not isinstance(osc, Oscilador) or osc.tipo not in ("colpitts", "hartley", "cristal"):
        raise EntradaInvalida("el balance de Gummel–Poon es para el Colpitts, el Hartley o el cristal")
    if (osc.tipo == "cristal") != (cristal is not None):
        raise EntradaInvalida("cristal = (C1, C2, Rs) va con un cristal del dominio, y solo con él")
    rd = _positivo(r, "R")
    ie = _positivo(i_polarizacion, "I")
    vt = tension_termica(temperatura)
    gp = _valida(modelo)
    bd = None if beta in (None, "") else _positivo(beta, "β")
    rbd = None if r_base in (None, "") else _positivo(r_base, "R base")
    rod = None if ro in (None, "") else _positivo(ro, "ro")
    cbd = None if cb in (None, "") else _positivo(cb, "CB")
    ced = None if ce in (None, "") else _positivo(ce, "CE")
    red_ = None if r_emisor in (None, "") else _positivo(r_emisor, "RE")
    if red_ is not None and ced is None:
        raise EntradaInvalida("RE va en paralelo con CE: falta CE")
    crd = _cristal_dominio(cristal)
    return dict(rd=rd, ie=ie, vt=vt, gp=gp, bd=bd, rbd=rbd, rod=rod, cbd=cbd, ced=ced,
                red_=red_, crd=crd)


def _semilla(osc, ent: dict, armonicos: int, puntos: int, nb: _NucleoGP) -> list:
    """`u` de partida: el balance de `osciladores_rf_real` con los equivalentes
    lineales (Cπ, Cμ, rbb del punto Q), y vbc de la red con esas corrientes."""
    from .osciladores_rf_real import _descriptiva_cristal, amplitud_estabilizada
    cpi, cmu, rbb = _equivalentes(ent["gp"], ent["ie"], ent["vt"], ent["bd"])
    tr = Transistor(ro=ent["rod"], cpi=cpi, cmu=cmu)
    nb0 = _NucleoBalance(osc, ent["rd"], ent["ie"], ent["vt"], ent["bd"], ent["rbd"], tr,
                         ent["cbd"], ent["ced"], ent["red_"], armonicos, puntos,
                         cristal=ent["crd"], rbb=rbb)
    if ent["crd"] is not None:
        x0, f0 = _descriptiva_cristal(osc, ent["rd"], tr, ent["rbd"], ent["bd"], ent["ie"],
                                      ent["crd"], rbb=rbb)
    else:
        a = amplitud_estabilizada(osc, ent["rd"], ent["ie"], beta=ent["bd"],
                                  r_base=ent["rbd"], ro=ent["rod"], cpi=cpi, cmu=cmu,
                                  r_bb=rbb)
        x0, f0 = a.x, a.f
    u0 = nb0.resuelve(x0, nb0.pi2 * f0, ent["ie"])
    u = list(u0)
    if nb.con_bc:
        # vbc ≈ vbc_ext de las corrientes de colector y de base sin cargas.
        v = nb0._v(u0[0], u0[2:])
        ic, _m = nb0.corrientes(v, ent["ie"])
        for n in range(1, armonicos + 1):
            z_ = nb.z(DC(_CERO, Decimal(n) * u0[1]))
            vn = z_[1][0] * ic[n] + z_[1][1] * ic[n] * DC(nb.inv_b, _CERO)
            u += [vn.re, vn.im]
    if nb.con_dc:
        u.append(-ent["gp"].vcb - ent["gp"].rb * ent["ie"] * nb.inv_b)
    return u


def _supuestos(gp: _GP, armonicos: int, puntos: int) -> tuple:
    partes = []
    if gp.tf is not None:
        partes.append(f"TF = {gp.tf} s (carga de difusión TF·ic)" if gp.xtf is None else
                      f"TF = {gp.tf} s, XTF = {gp.xtf}" + ("" if gp.itf is None else f", ITF = {gp.itf} A")
                      + " (carga de difusión TF·ic·(1 + argtf), VTF = ∞)")
    if gp.cje is not None:
        partes.append(f"CJE = {gp.cje} F, VJE = {gp.vje} V, MJE = {gp.mje}")
    if gp.cjc is not None:
        partes.append(f"CJC = {gp.cjc} F, VJC = {gp.vjc} V, MJC = {gp.mjc} (VCB = {gp.vcb} V)")
    if gp.cje is not None or gp.cjc is not None:
        partes.append(f"FC = {gp.fc}")
    if gp.rb is not None:
        partes.append(f"RB = {gp.rb} Ω" + ("" if gp.irb is None else
                                            f", RBM = {gp.rbm or gp.rb} Ω, IRB = {gp.irb} A"))
    if gp.cpi is not None or gp.cmu is not None:
        partes.append(f"Cπ = {gp.cpi}, Cμ = {gp.cmu} F constantes")
    return (
        "BJT de Gummel–Poon por puertas (vbe y vbc internas): " + "; ".join(partes or ["sin cargas ni rb"]),
        "qb = 1 (sin Early ni alta inyección); ib = ic/β estática; sin TR, PTF, XCJC < 1 "
        "ni sustrato; sin VTF; corriente media de colector fijada por la polarización",
        f"{armonicos} armónicos y {puntos} puntos de cuadratura",
    )


def balance_gummel_poon(osc: Oscilador, r, i_polarizacion, *, modelo: ModeloGP, beta=None,
                        r_base=None, ro=None, cb=None, ce=None, r_emisor=None,
                        temperatura="300.15", armonicos: int = 6, puntos: int = 128,
                        cristal: tuple | None = None,
                        verifica_truncacion: bool = True) -> "AmplitudGP":
    """Amplitud y frecuencia por balance armónico con el BJT de `modelo`.

    Comprobaciones (si alguna falla, la fila es falsa; quien decide con ellas
    falla cerrado): el residuo cierra; con el doble de puntos no crece
    (aliasing); con 4 armónicos más, x y f cambian < 1e-4."""
    if not (isinstance(armonicos, int) and 1 <= armonicos <= 20):
        raise EntradaInvalida("armónicos: entero de 1 a 20")
    if not (isinstance(puntos, int) and puntos >= 4 * armonicos + 8 and puntos % 2 == 0):
        raise EntradaInvalida("puntos: par y ≥ 4·armónicos + 8")
    with con_precision():
        ent = _entradas(osc, r, i_polarizacion, modelo, beta, r_base, ro, cb, ce, r_emisor,
                        temperatura, cristal)
        nb = _nucleo(osc, ent, armonicos, puntos)
        u = nb.resuelve(_semilla(osc, ent, armonicos, puntos, nb))
        return _amplitud(osc, r, i_polarizacion, modelo, beta, r_base, ro, cb, ce, r_emisor,
                         temperatura, cristal, armonicos, puntos, ent, nb, u,
                         verifica_truncacion)


def _nucleo(osc, ent: dict, armonicos: int, puntos: int) -> _NucleoGP:
    return _NucleoGP(osc, ent["rd"], ent["ie"], ent["vt"], ent["bd"], ent["rbd"], ent["rod"],
                     ent["cbd"], ent["ced"], ent["red_"], ent["crd"], ent["gp"], armonicos,
                     puntos)


def _amplitud(osc, r, i_pol, modelo, beta, r_base, ro, cb, ce, r_emisor, temperatura,
              cristal, armonicos, puntos, ent, nb, u, verifica_truncacion) -> "AmplitudGP":
    x, w = u[0], u[1]
    f = nb.formas(u)
    v1 = f["vbe"][1].re
    res = nb.residuo_relativo(u)
    res2 = nb.residuo_relativo(u, 2 * puntos)
    verificacion = [
        ("Gummel–Poon: el balance cierra (máx |residuo|/x)", res <= Decimal("1e-25"), f"{res}"),
        # Q_j(v) es C² en FC·VJ y R(ib) ∝ √ib: el espectro decae algebraicamente
        # y el aliasing no llega al suelo de 50 cifras; se pide que quede muy
        # por debajo de la tolerancia de truncación (1e-4).
        ("Gummel–Poon: con el doble de puntos de cuadratura el residuo es ≤ 1e-8 (aliasing)",
         res2 <= Decimal("1e-8"), f"{res2}"),
    ]
    if verifica_truncacion and armonicos > 1:
        mas = balance_gummel_poon(osc, r, i_pol, modelo=modelo, beta=beta, r_base=r_base, ro=ro,
                                  cb=cb, ce=ce, r_emisor=r_emisor, temperatura=temperatura,
                                  armonicos=armonicos + 4,
                                  puntos=max(puntos, 8 * (armonicos + 4)), cristal=cristal,
                                  verifica_truncacion=False)
        dx_t, df_t = abs(mas.x / x - _UNO), abs(mas.f * nb.pi2 / w - _UNO)
        verificacion.append((
            "Gummel–Poon: truncación: con 4 armónicos más, x y f cambian < 1e-4",
            dx_t < Decimal("1e-4") and df_t < Decimal("1e-4"),
            f"Δx/x = {dx_t:.3E}, Δf/f = {df_t:.3E} (N = {armonicos + 4})"))
    arm = tuple((n, f["vbe"][n], f["vbe"][n].modulus() / v1) for n in range(2, armonicos + 1))
    g = f["ic"][1] / f["vbe"][1]
    ext = tuple(f["vbe"][n] + f["vbb"][n] for n in range(1, armonicos + 1))
    return AmplitudGP(
        x=x, v_base=v1, f=w / nb.pi2, armonicos=arm, g_compleja=(g.re, g.im),
        residuo=res, rectificacion=f["media"], vbe_exterior=ext,
        vbe_continua=f["vbe_dc"], vbc_continua=f["vbc_dc"],
        verificacion=tuple(verificacion), supuestos=_supuestos(ent["gp"], armonicos, puntos))


# ---------------------------------------------------------------------------
# Floquet por puertas
# ---------------------------------------------------------------------------

class _FloquetGP:
    """`f(λ) = det(I − M(λ))` de la órbita del balance de Gummel–Poon."""

    def __init__(self, nb: _NucleoGP, u: list, k: int):
        self.nb, self.k = nb, k
        m = nb.m
        if m < 4 * k + 8:
            raise EntradaInvalida("Floquet: hacen falta ≥ 4·K + 8 puntos de cuadratura")
        f = nb.formas(u)
        self.w = f["w"]
        g_t, cbe_t, cbc_t = f["g_t"], f["cbe_t"], f["cbc_t"]
        gb_t = [g_ * nb.inv_b for g_ in g_t]
        series = {"g": g_t, "gb": gb_t, "cbe": cbe_t, "cbc": cbc_t}
        self.con_rb = nb.gp.rb is not None
        if self.con_rb:
            # δv_bb = R·δib + i_rb·R'·δib + R·δi_q. El balance multiplica R(t) por la
            # ib(t) completa y por la i_q(t) truncada a N armónicos: para que la
            # matriz de Hill sea el jacobiano del balance truncado, la parte de ib
            # va como la Toeplitz del producto (R + i_rb·R')·g/β y la de las
            # cargas como Tr·S·Tq.
            series["r"] = f["r_t"]
            series["rgb"] = [(r_ + i_ * nb.dr(ib)) * gb for r_, i_, ib, gb
                             in zip(f["r_t"], f["irb_t"], f["ib_t"], gb_t)]
        tabla = [(decimal_cos(nb.pi2 * j / m), decimal_sin(nb.pi2 * j / m)) for j in range(m)]
        self.c = {}
        for nombre, serie in series.items():
            coef = {}
            for n in range(2 * k + 1):
                re_ = sum((serie[j] * tabla[(n * j) % m][0] for j in range(m)), _CERO) / m
                im_ = -sum((serie[j] * tabla[(n * j) % m][1] for j in range(m)), _CERO) / m
                coef[n], coef[-n] = DC(re_, im_), DC(re_, -im_)
            self.c[nombre] = coef
        self.con_bc = nb.con_bc

    # -- matriz de Hill por puertas (Decimal) ------------------------------------------
    def _bloques(self, lam: DC) -> tuple:
        nb, k = self.nb, self.k
        ks = range(-k, k + 1)
        s = [DC(lam.re, lam.im + Decimal(j) * self.w) for j in ks]
        zs = [nb.z(sj) for sj in s]
        return s, zs

    def matriz(self, lam: DC) -> list:
        """`I − M(λ)` (lista de filas, DecimalComplex)."""
        s, zs = self._bloques(lam)
        return _hill(self.c, s, zs, self.k, self.con_bc, self.con_rb,
                     DC(_UNO, _CERO), DC(_CERO, _CERO))

    def f(self, lam: DC) -> DC:
        return MnaS._elimina(self.matriz(lam), None)[0]

    def raiz(self, lam0: DC, pasos: int = 60):
        """Newton amortiguado desde `lam0` (como `_Floquet.raiz`); `None` si no converge."""
        lam = lam0
        f0 = self.f(lam)
        for _ in range(pasos):
            d = max(lam.modulus(), self.w * Decimal("1e-6")) * Decimal("1e-20")
            fp = (self.f(lam + DC(d, _CERO)) - self.f(lam - DC(d, _CERO))) / DC(_DOS * d, _CERO)
            if fp.modulus() == 0:
                return None
            paso = -(f0 / fp)
            t = _UNO
            for _k in range(40):
                cand = lam + paso * DC(t, _CERO)
                fc = self.f(cand)
                if fc.modulus() < f0.modulus():
                    break
                t /= 2
            else:
                escala = max(lam.modulus(), self.w * Decimal("1e-6"))
                return lam if paso.modulus() <= Decimal("1e-22") * escala else None
            lam, f0 = cand, fc
            if paso.modulus() * t <= Decimal("1e-24") * max(lam.modulus(), self.w * Decimal("1e-6")):
                return lam
        return None

    # -- espectro completo (coma flotante) -----------------------------------------------
    def espectro(self, polos_semilla: list) -> "_EspectroGP":
        """Ceros de `P(λ) = Π_k det A(λ + jkω)·det(I − M(λ))` (Aberth, coma flotante).

        `polos_semilla`: los `d` polos del equivalente lineal (red con Cπ, Cμ
        y rbb constantes); `N = (2K + 1)·d` y las semillas son `p + jkω`. La
        completitud la decide el cociente `P/Π(λ − zᵢ)`, constante si están
        todos (si `N` no es el grado, no lo es)."""
        red = self.nb.red
        n = red.n
        g = [[float(z) for z in fila] for fila in red.g]
        cm = [[float(z) for z in fila] for fila in red.cap]
        e = self.nb.emisor
        iny = []
        for desde, hacia in (("c", e), ("b", e), ("b", "c")):
            v = [0.0] * n
            i, j = red._i(desde), red._i(hacia)
            if i is not None:
                v[i] -= 1.0
            if j is not None:
                v[j] += 1.0
            iny.append(v)
        sal = []
        for a, b in (("b", e), ("b", "c")):
            v = [0.0] * n
            i, j = red._i(a), red._i(b)
            if i is not None:
                v[i] += 1.0
            if j is not None:
                v[j] -= 1.0
            sal.append(v)
        cf = {nombre: {m_: complex(float(z.re), float(z.im)) for m_, z in coef.items()}
              for nombre, coef in self.c.items()}
        k_ = self.k
        w = float(self.w)
        ks = range(-k_, k_ + 1)
        grado = (2 * k_ + 1) * len(polos_semilla)

        def bloques(lam):
            s, zs, zps, log_a, traza_a = [], [], [], 0j, 0j
            for k in ks:
                s_ = lam + 1j * k * w
                fac = _lu_flotante([[g[i][j] + s_ * cm[i][j] for j in range(n)] for i in range(n)])
                xs = [_sol_flotante(fac, q) for q in iny]
                xps = [_sol_flotante(fac, [-sum(cm[i][j] * x[j] for j in range(n)) for i in range(n)])
                       for x in xs]
                zs.append(tuple(tuple(sum(o[i] * x[i] for i in range(n)) for x in xs) for o in sal))
                zps.append(tuple(tuple(sum(o[i] * x[i] for i in range(n)) for x in xps) for o in sal))
                s.append(s_)
                log_a += fac[2]
                # d/dλ log det A = tr(A⁻¹·C)
                traza_a += sum(_sol_flotante(fac, [cm[i][j] for i in range(n)])[j] for j in range(n))
            return s, zs, zps, log_a, traza_a

        def hill(lam):
            s, zs, zps, log_a, traza_a = bloques(lam)
            a = _hill(cf, s, zs, k_, self.con_bc, self.con_rb, 1 + 0j, 0j)
            ap = _hill(cf, s, zs, k_, self.con_bc, self.con_rb, 1 + 0j, 0j, zps=zps)
            return a, ap, log_a, traza_a

        def derivada_log(lam):
            a, ap, _la, traza_a = hill(lam)
            fac = _lu_flotante(a)
            d = len(a)
            traza = sum(_sol_flotante(fac, [ap[i][j] for i in range(d)])[j] for j in range(d))
            return traza_a + traza

        z = [p + 1j * k * w + (1 + 0.7j) * 1e-3 * w for k in ks for p in polos_semilla]
        hecho = [False] * grado
        iteraciones = 0
        for iteraciones in range(1, 401):
            for i in range(grado):
                if hecho[i]:
                    continue
                try:
                    paso = 1 / (derivada_log(z[i])
                                - sum(1 / (z[i] - z[j]) for j in range(grado) if j != i))
                except ZeroDivisionError:
                    paso = (0.37 + 0.11j) * 1e-6 * w
                z[i] -= paso
                hecho[i] = abs(paso) <= 1e-11 * max(abs(z[i]), w)
            if all(hecho):
                break
        convergio = all(hecho)
        cociente = None
        if convergio:
            logs = []
            for radio in (0.31 * w, (k_ + 1.7) * w):
                for ang in (0.3, 2.2, 4.1):
                    lam = radio * cmath.exp(1j * ang)
                    a, _ap, log_a, _t = hill(lam)
                    logs.append(log_a + _lu_flotante(a)[2] - sum(cmath.log(lam - zi) for zi in z))
            cociente = max(abs(cmath.exp(lg - logs[0]) - 1) for lg in logs[1:])
        return _EspectroGP(raices=tuple(z), grado=grado, convergio=convergio, cociente=cociente,
                           iteraciones=iteraciones, w=w)


def _hill(c: dict, s: list, zs: list, k: int, con_bc: bool, con_rb: bool, uno, cero,
          zps: list | None = None) -> list:
    """`I − M(λ)` de las puertas; con `zps` (las `Z'`), su derivada `−M'(λ)`.

    a = δvbe, b = δvbc (k = −K..K), S = diag(λ + jkω):
    corrientes `ia = Tgb + S·Tcbe` (b→e, por a), `S·Tcbc` (b→c, por b) y
    `Tg` (c→e, por a); `δv_bb = T_{(R + i_rb·R')·g/β}·a + Tr·S·(Tcbe·a + Tcbc·b)`;
    `M = [[Zbe·…, …], [Zbc·…, …]] − δv_bb` en las dos filas de puertas.
    `M'`: `Z → Z'` y, por la regla del producto, `S → I` con la `Z` sin
    derivar (S' = I)."""
    L = 2 * k + 1

    def t(nombre):
        coef = c[nombre]
        return [[coef[i - j] for j in range(L)] for i in range(L)]

    def mas(a, b):
        return [[a[i][j] + b[i][j] for j in range(L)] for i in range(L)]

    def menos(a, b):
        return [[a[i][j] - b[i][j] for j in range(L)] for i in range(L)]

    def diag(dv, a):
        return [[dv[i] * a[i][j] for j in range(L)] for i in range(L)]

    def prod(a, b):
        return [[sum((a[i][m] * b[m][j] for m in range(L)), cero) for j in range(L)]
                for i in range(L)]

    def zcol(tabla, o, j):
        return [tabla[i][o][j] for i in range(L)]
    tg, tgb, tcbe = t("g"), t("gb"), t("cbe")
    ia = mas(tgb, diag(s, tcbe))
    tcbc = t("cbc") if con_bc else None
    ib_ = diag(s, tcbc) if con_bc else None
    nulo = [[cero] * L for _ in range(L)]
    tr = t("r") if con_rb else None
    bloques = []
    for o in ((0, 1) if con_bc else (0,)):
        if zps is None:
            na = mas(diag(zcol(zs, o, 0), tg), diag(zcol(zs, o, 1), ia))
            va = mas(t("rgb"), prod(tr, diag(s, tcbe))) if con_rb else nulo
            fila = [menos(na, va)]
            if con_bc:
                nb_ = diag(zcol(zs, o, 2), ib_)
                vb = prod(tr, ib_) if con_rb else nulo
                fila.append(menos(nb_, vb))
        else:
            na = mas(mas(diag(zcol(zps, o, 0), tg), diag(zcol(zps, o, 1), ia)),
                     diag(zcol(zs, o, 1), tcbe))
            va = prod(tr, tcbe) if con_rb else nulo
            fila = [menos(na, va)]
            if con_bc:
                nb_ = mas(diag(zcol(zps, o, 2), ib_), diag(zcol(zs, o, 2), tcbc))
                vb = prod(tr, tcbc) if con_rb else nulo
                fila.append(menos(nb_, vb))
        bloques.append(fila)
    filas = []
    for o, fila in enumerate(bloques):
        for i in range(L):
            out = []
            for q, blq in enumerate(fila):
                for j in range(L):
                    ident = uno if (zps is None and q == o and i == j) else cero
                    out.append(ident - blq[i][j])
            filas.append(out)
    return filas


@dataclass(frozen=True)
class _EspectroGP:
    raices: tuple
    grado: int
    convergio: bool
    cociente: float | None
    iteraciones: int
    w: float

    def central(self) -> tuple:
        return tuple(z for z in self.raices if abs(z.imag) <= self.w / 2 * (1 + 1e-9))


def _polos_equivalente(osc, ent: dict, w: Decimal) -> list:
    """Polos (complex) de la red con los equivalentes lineales (gm = 0): las
    semillas del espectro y su grado `d`. A 50 cifras: con menos, el ruido de
    los coeficientes de `det` no se recorta y salen raíces espurias lejanas."""
    with con_precision():
        return _polos_equivalente_50(osc, ent, w)


def _polos_equivalente_50(osc, ent: dict, w: Decimal) -> list:
    cpi, cmu, rbb = _equivalentes(ent["gp"], ent["ie"], ent["vt"], ent["bd"])
    if not ent["gp"].con_be:
        cpi = None
    if not ent["gp"].con_bc:
        cmu = None
    lin, _e = _circuito_hb(osc, ent["rd"], Transistor(ro=ent["rod"], cpi=cpi, cmu=cmu),
                           ent["rbd"], ent["cbd"], ent["ced"], re_=ent["red_"],
                           cristal=ent["crd"], rbb=rbb)
    return [complex(float(p.re), float(p.im)) for p in MnaS(lin).polos(w)]


def floquet_gummel_poon(osc: Oscilador, r, i_polarizacion, ce, *, modelo: ModeloGP,
                        beta=None, r_base=None, ro=None, cb=None, r_emisor=None,
                        temperatura="300.15", armonicos: int = 6, puntos: int = 128,
                        cristal: tuple | None = None, barrido_ce=("1e-12", "1e-3"),
                        umbral: bool = True, cotas_rigurosas: bool = False) -> EstabilidadAmplitud:
    """Estabilidad de la amplitud (squegging) con el BJT de Gummel–Poon.

    1. Órbita: `balance_gummel_poon` (con su truncación).
    2. Espectro completo de la matriz de Hill truncada por puertas (Aberth en
       coma flotante; la completitud, por el cociente `P/Π(λ − zᵢ)`).
    3. En la banda central, quitado el modo de fase, los ceros con mayor
       parte real se confirman con el Newton en Decimal; el dominante decide.
    4. Con `umbral`: secante sobre `Re λ` del dominante en CE, desde el umbral
       del promediado del balance con los equivalentes lineales (solo semilla);
       el cambio de signo a ±1e-6 y la truncación (+4 armónicos) se comprueban.

    Con `cotas_rigurosas`: además, los ceros de la matriz de Hill **guardada** se encierran con
    `cotas_espectro_gp` (polinomio exacto en fracciones y discos de Gerschgorin–Weierstrass);
    no cubre la truncación ni la órbita. Coste: `n·L + g·L + 2` evaluaciones exactas.

    Falla cerrado (`estable = None`) si alguna fila es falsa."""
    if not (isinstance(armonicos, int) and 1 <= armonicos <= 20):
        raise EntradaInvalida("armónicos: entero de 1 a 20")
    if not (isinstance(puntos, int) and puntos >= 4 * armonicos + 8 and puntos % 2 == 0):
        raise EntradaInvalida("puntos: par y ≥ 4·armónicos + 8")
    if osc.tipo == "hartley" and cb not in (None, ""):
        raise EntradaInvalida("en el Hartley la base va a la toma por L2: no hay CB")
    with con_precision():
        ent = _entradas(osc, r, i_polarizacion, modelo, beta, r_base, ro, cb, ce, r_emisor,
                        temperatura, cristal)
        ced = ent["ced"]
        if ced is None:
            raise EntradaInvalida("CE hace falta")
        lo_ce, hi_ce = (_positivo(c, "CE del barrido") for c in barrido_ce)

        def orbita(c_e: Decimal, n_arm: int = armonicos, n_pts: int = puntos, u0=None):
            ent_ = dict(ent, ced=c_e)
            nb = _nucleo(osc, ent_, n_arm, n_pts)
            if u0 is None or len(u0) != _incognitas(nb):
                u0 = _semilla(osc, ent_, n_arm, n_pts, nb)
            u = nb.resuelve(u0)
            return nb, u

        nb, u = orbita(ced)
        amp = _amplitud(osc, r, i_polarizacion, modelo, beta, r_base, ro, cb, ce, r_emisor,
                        temperatura, cristal, armonicos, puntos, ent, nb, u, True)
        verificacion = list(amp.verificacion)
        fl = _FloquetGP(nb, u, armonicos)
        w = fl.w
        tol = Decimal("1e-9") * w
        polos = _polos_equivalente(osc, ent, w)
        esp = fl.espectro(polos)
        verificacion.append((
            "Floquet GP (espectro completo): Aberth converge en los N = (2K + 1)·d ceros",
            esp.convergio, f"N = {esp.grado} (d = {len(polos)}), {esp.iteraciones} iteraciones"))
        verificacion.append((
            "Floquet GP (espectro completo): P(λ)/Π(λ − zᵢ) es constante (están todos los ceros)",
            esp.cociente is not None and esp.cociente <= 1e-6,
            f"máx |q/q₀ − 1| = {esp.cociente if esp.cociente is None else f'{esp.cociente:.3E}'}"))
        central = esp.central()
        # El modo de fase es el cero central más cercano a 0; tiene que estar a
        # ≤ 1e-9·ω y ser el único ahí (si no, la linealización no es la del balance).
        fase = min(central, key=abs) if central else None
        cerca = [zc for zc in central if abs(zc) <= float(tol)]
        verificacion.append((
            "Floquet GP (espectro completo): un solo cero en |λ| ≤ 1e-9·ω (el modo de fase)",
            fase is not None and abs(fase) <= float(tol) and len(cerca) == 1,
            f"más cercano a 0: {fase if fase is None else f'{fase:.3e}'}; ω = {float(w):.6e}"))
        # Candidatos: un representante por par (Im ≥ 0), sin el modo de fase,
        # los de mayor parte real (hasta 4) y todos los de Re ≥ −1e-9·ω.
        cands = sorted((zc for zc in central if zc is not fase and zc.imag >= -1e-9 * abs(zc)),
                       key=lambda z_: -z_.real)
        elegidos = [zc for zc in cands if zc.real >= -float(tol)]
        for zc in cands[:4]:
            if zc not in elegidos:
                elegidos.append(zc)
        confirmados = []
        for zc in elegidos:
            z_ = fl.raiz(DC(Decimal(repr(zc.real)), Decimal(repr(zc.imag))))
            if z_ is not None and abs(complex(float(z_.re), float(z_.im)) - zc) <= 1e-6 * abs(zc):
                confirmados.append(z_)
        verificacion.append((
            "Floquet GP: el Newton en Decimal confirma los ceros de mayor parte real "
            "de la banda central (|Δλ| ≤ 1e-6·|λ|)",
            len(confirmados) == len(elegidos) and bool(confirmados),
            f"elegidos {[f'{zc:.6e}' for zc in elegidos]}"))
        dominante = max(confirmados, key=lambda z_: z_.re) if confirmados else None
        cot = None
        if cotas_rigurosas:
            from .cotas_espectro_gp import cotas_espectro_gp
            from .osciladores_rf_real import _filas_cotas
            cot, filas_cotas = _filas_cotas(fl, esp, confirmados, calcula=cotas_espectro_gp)
            verificacion += filas_cotas
        if dominante is not None:
            # Truncación: 4 armónicos más y el doble de puntos.
            nb2, u2 = orbita(ced, armonicos + 4, max(2 * puntos, 8 * (armonicos + 4)))
            z2 = _FloquetGP(nb2, u2, armonicos + 4).raiz(dominante)
            trunc = None if z2 is None else (z2 - dominante).modulus() / dominante.modulus()
            verificacion.append((
                "Floquet GP: con 4 armónicos más y el doble de puntos, |Δλ|/|λ| ≤ 1e-4 "
                "(el dominante)", trunc is not None and trunc <= Decimal("1e-4"),
                f"|Δλ|/|λ| = {trunc if trunc is None else f'{trunc:.3E}'}"))

        def re_lento(c_e: Decimal, lam0: DC, u0):
            nb_, u_ = orbita(c_e, u0=u0)
            z_ = _FloquetGP(nb_, u_, armonicos).raiz(lam0)
            return (None, None, u_) if z_ is None else (z_.re, z_, u_)

        ce_crit = None
        semilla_umbral = None
        if umbral and dominante is not None:
            cpi, cmu, rbb = _equivalentes(ent["gp"], ent["ie"], ent["vt"], ent["bd"])
            prom = estabilidad_amplitud(
                osc, ent["rd"], ent["ie"], ced, cb=ent["cbd"], r_base=ent["rbd"],
                beta=ent["bd"], ro=ent["rod"], cpi=cpi, cmu=cmu, r_emisor=ent["red_"],
                temperatura=temperatura, barrido_ce=barrido_ce, modelo="balance",
                armonicos=armonicos, puntos=puntos, cristal=cristal, r_bb=rbb,
                _portadora_simple=False, _solo_polos=False)
            semilla_umbral = prom.ce_critica
            if semilla_umbral is None:
                verificacion.append(("Floquet GP: hay semilla del umbral (promediado equivalente)",
                                     False, "el promediado no da umbral en el barrido"))
            else:
                c0, c1 = semilla_umbral, semilla_umbral * Decimal("1.001")
                f0_, z0, u0 = re_lento(c0, dominante, u)
                f1_, z1, u1 = re_lento(c1, z0 or dominante, u0)
                convergio = False
                for _ in range(30):
                    if f0_ is None or f1_ is None or f1_ == f0_:
                        break
                    c2 = c1 - f1_ * (c1 - c0) / (f1_ - f0_)
                    if not lo_ce <= c2 <= hi_ce:
                        break
                    c0, f0_, z0, u0 = c1, f1_, z1, u1
                    c1 = c2
                    f1_, z1, u1 = re_lento(c1, z0, u0)
                    if abs(c1 / c0 - _UNO) <= Decimal("1e-10"):
                        convergio = f1_ is not None
                        break
                if convergio:
                    ce_crit = c1
                    pendiente = (f1_ - f0_) / (c1 - c0)
                    s_bajo, _z, _u = re_lento(c1 * (_UNO - Decimal("1e-6")), z1, u1)
                    s_alto, _z, _u = re_lento(c1 * (_UNO + Decimal("1e-6")), z1, u1)
                    verificacion.append((
                        "Floquet GP: la parte real del modo cambia de signo en CE_crít (±1e-6)",
                        s_bajo is not None and s_alto is not None and (s_bajo < 0) != (s_alto < 0),
                        f"CE_crít = {c1} F; Re λ: {s_bajo} / {s_alto} 1/s"))
                    nb3, u3 = orbita(c1, armonicos + 4, max(2 * puntos, 8 * (armonicos + 4)))
                    z3 = _FloquetGP(nb3, u3, armonicos + 4).raiz(z1)
                    dce = None if z3 is None else abs(z3.re / pendiente) / c1
                    verificacion.append((
                        "Floquet GP: la truncación mueve el umbral ≤ 1e-3",
                        dce is not None and dce <= Decimal("1e-3"),
                        f"|ΔCE|/CE ≈ {dce if dce is None else f'{dce:.3E}'}"))
                else:
                    verificacion.append(("Floquet GP: la secante del umbral converge", False,
                                         f"desde {semilla_umbral} F"))
        validos = all(ok for _t, ok, _d in verificacion)
        estable = (dominante.re < 0) if (validos and dominante is not None) else None
        polos_f = tuple(sorted(confirmados + [z_.conjugate() for z_ in confirmados if z_.im != 0],
                               key=lambda z_: (z_.re, z_.im)))
        supuestos = amp.supuestos + (
            f"Floquet por puertas ({armonicos} armónicos): det(I − M(λ)) = 0 sobre la órbita del "
            "balance de Gummel–Poon; sin promediado de la envolvente",
            "decide el cero de mayor parte real de la banda central (sin el modo de fase), "
            "del espectro completo en coma flotante confirmado en Decimal",
            "la semilla del umbral es el promediado del balance con Cπ, Cμ y rbb equivalentes "
            "del punto Q (no decide)",
        )
        return EstabilidadAmplitud(
            tipo=osc.tipo, ce=ced, estable=estable, polos=polos_f, coeficientes=(),
            ce_critica=ce_crit, sigma_prima=_CERO, x=u[0],
            verificacion=tuple(verificacion), supuestos=supuestos, modelo="floquet-gp",
            ce_critica_promediado=semilla_umbral,
            espectro=tuple(sorted(central, key=lambda z_: (z_.real, z_.imag))), cotas=cot)


def _incognitas(nb: _NucleoGP) -> int:
    return 2 * nb.n + (2 * nb.n if nb.con_bc else 0) + (1 if nb.con_dc else 0)

