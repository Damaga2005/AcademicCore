# SPDX-License-Identifier: MIT
"""CI-9.10 (ola 35): compensación del regulador LDO con Cout y su ESR (§10.13).

Modelo de pequeña señal del lazo (el de las notas de aplicación de LDO de
transistor de paso PMOS/PNP, salida de alta impedancia):

    T(s) = β · A_ea/(1 + s/ω_ea) · g_mp·R_o · (1 + s·ESR·C_o)/(1 + s·(R_o + ESR)·C_o)

con `R_o = r_o,paso ∥ R_L` y `β = R2/(R1 + R2)`. El polo de salida es bajo
(alta `R_o`) y el cero de la ESR es el que da el margen: con ESR demasiado
pequeña no hay cero antes del cruce y el margen cae; con ESR demasiado
grande el cero sube la ganancia en alta y el cruce se va donde los polos
parásitos (aquí, `f_p2`, el polo de la puerta del transistor de paso)
quitan la fase.

* ``compensacion_ldo``: margen de fase y cruce (motor certificado
  `control.margins`) y la **ventana de ESR** que da el margen pedido (barrido
  logarítmico y bisección en los dos bordes).

Segundo camino: el cruce por bisección de `|T(jω)| = 1` evaluando el
producto de factores y la fase como suma de arcotangentes (no usa el motor
de márgenes). Ola 40: `psrr_ldo` (PSRR en frecuencia) y
`transitorio_carga_ldo` (escalón de carga); el ruido del LDO no está; el
dropout y la disipación son de `calc_regulador_lineal`. Los valores por
defecto (ESR = 0,1 Ω) dan un lazo **inestable** (MF ≈ −3°): son el ejemplo
del borde de la ventana de ESR, y los cálculos de régimen lo dicen.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.engineering.circuits.contrato import EntradaInvalida, con_precision
from academic_core.domain.engineering.control.margins import margins
from academic_core.domain.engineering.control.tf import make_tf
from academic_core.domain.engineering.math.trig import decimal_atan, decimal_pi

__all__ = ["lazo_ldo", "compensacion_ldo", "circuito_ldo", "psrr_ldo",
           "transitorio_carga_ldo"]

_UNO = Decimal(1)
_CERO = Decimal(0)


def _datos(aea, fea, gmp, ro_paso, rl, cout, esr, r1, r2, fp2):
    v = [Decimal(str(x)) for x in (aea, fea, gmp, ro_paso, rl, cout, esr, r1, r2, fp2)]
    if min(v) <= 0 and not (v[6] == 0 and min(v[:6] + v[7:]) > 0):
        raise EntradaInvalida("todos los parámetros del LDO positivos (la ESR puede ser 0)")
    return v


def lazo_ldo(aea, fea, gmp, ro_paso, rl, cout, esr, r1, r2, fp2):
    """`T(s)` del lazo del LDO como función de transferencia del motor de control."""
    A, fa, g, rop, RL, C, E, R1, R2, f2 = _datos(aea, fea, gmp, ro_paso, rl, cout, esr, r1, r2, fp2)
    dos_pi = 2 * decimal_pi()
    ro = rop * RL / (rop + RL)
    beta = R2 / (R1 + R2)
    k = beta * A * g * ro
    wa, w2 = dos_pi * fa, dos_pi * f2
    # num = k·(1 + s·E·C); den = (1 + s/wa)(1 + s(ro+E)C)(1 + s/w2)
    a1, b1, c1 = _UNO / wa, (ro + E) * C, _UNO / w2
    den = (a1 * b1 * c1, a1 * b1 + a1 * c1 + b1 * c1, a1 + b1 + c1, _UNO)
    num = (k * E * C, k) if E > 0 else (k,)
    return make_tf(num, den), {"Ro": ro, "beta": beta, "K": k,
                               "f_salida": _UNO / (dos_pi * (ro + E) * C),
                               "f_esr": _UNO / (dos_pi * E * C) if E > 0 else None}


def _margen_directo(A, fa, g, rop, RL, C, E, R1, R2, f2) -> tuple:
    """`(ω_c, MF)` por bisección de |T| = 1 y fase como suma de arcotangentes."""
    dos_pi = 2 * decimal_pi()
    ro = rop * RL / (rop + RL)
    k = R2 / (R1 + R2) * A * g * ro
    wa, w2, wo = dos_pi * fa, dos_pi * f2, _UNO / ((ro + E) * C)
    wz = _UNO / (E * C) if E > 0 else None

    def modulo2(w):
        m = k * k / ((1 + (w / wa) ** 2) * (1 + (w / wo) ** 2) * (1 + (w / w2) ** 2))
        return m * (1 + (w / wz) ** 2) if wz is not None else m
    if k <= 1:
        return None, None
    lo, hi = Decimal("1e-6"), Decimal("1e15")
    if modulo2(hi) >= 1:
        return None, None
    for _ in range(400):
        mid = (lo * hi).sqrt()
        if modulo2(mid) > 1:
            lo = mid
        else:
            hi = mid
    w = (lo * hi).sqrt()
    fase = -(decimal_atan(w / wa) + decimal_atan(w / wo) + decimal_atan(w / w2))
    if wz is not None:
        fase += decimal_atan(w / wz)
    return w, 180 + fase * 180 / decimal_pi()


def compensacion_ldo(aea="1000", fea="10e3", gmp="0.1", ro_paso="10000", rl="100",
                     cout="1e-6", esr="0.1", r1="10000", r2="10000", fp2="1e6", *,
                     mf_objetivo="45") -> dict:
    """Margen de fase del LDO y la ventana de ESR que da `mf_objetivo` grados."""
    with con_precision():
        datos = _datos(aea, fea, gmp, ro_paso, rl, cout, esr, r1, r2, fp2)
        objetivo = Decimal(str(mf_objetivo))
        if not (0 < objetivo < 180):
            raise EntradaInvalida("el margen objetivo está entre 0 y 180 grados")
        tf, info = lazo_ldo(*datos)
        # Ventana del barrido del motor: tres décadas por debajo del polo más
        # bajo y tres por encima del parásito (el certificado por defecto acaba
        # antes del MHz).
        dos_pi = 2 * decimal_pi()
        w_lo = dos_pi * min(datos[1], info["f_salida"]) / 1000
        w_hi = dos_pi * datos[9] * 1000
        rep = margins(tf, omega_min=w_lo, omega_max=w_hi)
        if rep.pm_status != "COMPLETED":
            raise EntradaInvalida(f"el lazo no tiene cruce de ganancia: {rep.detail}")
        mf = Decimal(rep.phase_margin_deg)
        wgc = Decimal(rep.omega_gc)
        w2, mf2 = _margen_directo(*datos)

        def mf_con(e):
            d = list(datos)
            d[6] = e
            _w, m = _margen_directo(*d)
            return m if m is not None else Decimal(-1000)
        # Ventana de ESR: barrido logarítmico de 1 mΩ a 100 Ω y bisección.
        rejilla = [Decimal(10) ** (Decimal(k) / 8 - 3) for k in range(41)]
        buenos = [e for e in rejilla if mf_con(e) >= objetivo]
        ventana = None
        if buenos:
            i0 = rejilla.index(buenos[0])
            i1 = rejilla.index(buenos[-1])

            def borde(a, b, sube):
                for _ in range(120):
                    m = (a * b).sqrt()
                    if (mf_con(m) >= objetivo) == sube:
                        b = m
                    else:
                        a = m
                return (a * b).sqrt()
            esr_min = borde(rejilla[i0 - 1], rejilla[i0], True) if i0 > 0 else rejilla[0]
            esr_max = borde(rejilla[i1 + 1], rejilla[i1], True) if i1 < len(rejilla) - 1 else rejilla[-1]
            ventana = (esr_min, esr_max)
    return {
        "MF": mf, "f_cruce": wgc / dos_pi, "K": info["K"], "Ro": info["Ro"],
        "f_salida": info["f_salida"], "f_esr": info["f_esr"], "ventana_esr": ventana,
        "verificacion": (
            ("el margen del motor coincide con la suma de arcotangentes",
             w2 is not None and abs(mf - mf2) <= Decimal("1e-6"),
             f"motor {mf}°, directo {mf2}°"),
            ("el cruce del motor coincide con la bisección de |T| = 1",
             w2 is not None and abs(wgc / w2 - 1) <= Decimal("1e-6"),
             f"motor {wgc} rad/s, directo {w2} rad/s"),
            (f"el margen alcanza {objetivo}°", mf >= objetivo, f"MF = {mf}°"),
        ),
        "convencion": ("lazo de pequeña señal con el polo del amplificador de error, el de "
                       "salida (Ro + ESR)·Cout, el cero de la ESR y un polo parásito f_p2; "
                       "la ventana de ESR se busca entre 1 mΩ y 100 Ω"),
    }


# ---------------------------------------------------------------------------
# Ola 40: PSRR en frecuencia y transitorio de carga
# ---------------------------------------------------------------------------

def circuito_ldo(aea, fea, gmp, ro_paso, rl, cout, esr, r1, r2, fp2, *,
                 rizado: bool = False, escalon=None):
    """Pequeña señal del LDO para el MNA (y para F8-L con `escalon`).

    Nudos: `vin` (alimentación; fuente de 1 V de alterna con `rizado`, a
    masa si no), `o` (salida), `fb` (divisor), `g` (puerta). Paso PMOS:
    `gmp·(v_in − v_g)` de `vin` a `o` y `ro_paso` entre `vin` y `o`. El
    amplificador de error es `E` de ganancia `A_ea` sobre `v_fb`, un polo RC
    en `f_ea`, un búfer y el polo de puerta `f_p2`. `escalon = (ΔI, t0)`:
    escalón de corriente de carga que sale de `o` (para el transitorio).
    """
    from academic_core.domain.engineering.circuit import Circuit
    from . import _mnaut as m
    A, fa, g, rop, RL, C, E, R1, R2, f2 = _datos(aea, fea, gmp, ro_paso, rl, cout, esr,
                                                 r1, r2, fp2)
    dos_pi = 2 * decimal_pi()
    c = Circuit("ldo-ps")
    if rizado:
        m.add(c, "V", "vin", 1, {"+": "vin", "-": "0"})
    else:
        m.add(c, "V", "vin", 0, {"+": "vin", "-": "0"})
    m.add(c, "G", "gm", g, {"+": "o", "-": "vin"}, cp="vin", cn="g")
    m.add(c, "R", "ro", rop, {"1": "vin", "2": "o"})
    m.add(c, "R", "rl", RL, {"1": "o", "2": "0"})
    if E > 0:
        m.add(c, "R", "esr", E, {"1": "o", "2": "k"})
        m.add(c, "C", "co", C, {"1": "k", "2": "0"})
    else:
        m.add(c, "C", "co", C, {"1": "o", "2": "0"})
    m.add(c, "R", "r1", R1, {"1": "o", "2": "fb"})
    m.add(c, "R", "r2", R2, {"1": "fb", "2": "0"})
    m.add(c, "E", "ea", A, {"+": "x", "-": "0"}, cp="fb", cn="0")
    m.add(c, "R", "ra", Decimal(1000), {"1": "x", "2": "y"})
    m.add(c, "C", "ca", _UNO / (dos_pi * fa * 1000), {"1": "y", "2": "0"})
    m.add(c, "E", "bu", _UNO, {"+": "z", "-": "0"}, cp="y", cn="0")
    m.add(c, "R", "rg", Decimal(1000), {"1": "z", "2": "g"})
    m.add(c, "C", "cg", _UNO / (dos_pi * f2 * 1000), {"1": "g", "2": "0"})
    if escalon is not None:
        di, t0, t_sub = (Decimal(str(x)) for x in escalon)
        from academic_core.domain.engineering.units import Quantity, parse_unit
        A_ = parse_unit("A")
        # Rampa de 0 a ΔI en t_sub desde t0 (un escalón ideal en un punto de la
        # rejilla depende del redondeo de t frente a t0). El motor inyecta en
        # «+»: con «+» en masa la corriente sale de o.
        m.add(c, "I", "il", 0, {"+": "0", "-": "o"},
              wave={"type": "pulse", "v1": Quantity(_CERO, A_), "v2": Quantity(di, A_),
                    "td": t0, "tr": t_sub, "tf": t_sub, "width": Decimal(1),
                    "period": _CERO})
    return c


def _z_y_t(A, fa, g, rop, RL, C, E, R1, R2, f2, s):
    """`(Z_o(s), T(s))`: impedancia en `o` con el lazo abierto y ganancia de lazo.

    `Z_o = RL ∥ (ESR + 1/sC) ∥ (R1 + R2) ∥ ro`; `T = β·A/(1 + s/ωa)/(1 +
    s/ω2)·gmp·Z_o` (la carga del divisor incluida, a diferencia de
    `lazo_ldo`, que la desprecia).
    """
    from academic_core.domain.engineering.math.decimal_complex import DecimalComplex as DC
    dos_pi = 2 * decimal_pi()
    uno = DC(_UNO, _CERO)
    y = DC(_UNO / RL + _UNO / (R1 + R2) + _UNO / rop, _CERO)
    rama = DC(E, _CERO) + uno / (s * DC(C, _CERO))
    y = y + uno / rama
    zo = uno / y
    beta = R2 / (R1 + R2)
    a = DC(A, _CERO) / (uno + s / DC(dos_pi * fa, _CERO)) / (uno + s / DC(dos_pi * f2, _CERO))
    return zo, a * DC(beta * g, _CERO) * zo


def _estable(d) -> tuple:
    """`(estable, Re máx)`: polos del circuito de pequeña señal en lazo cerrado."""
    from .filtros_mna_s import MnaS
    polos = MnaS(circuito_ldo(*d)).polos(2 * decimal_pi() * d[1])
    re_max = max(p.re for p in polos)
    return re_max < 0, re_max


def psrr_ldo(aea="1000", fea="10e3", gmp="0.1", ro_paso="10000", rl="100",
             cout="1e-6", esr="0.1", r1="10000", r2="10000", fp2="1e6", *,
             frecuencias=("100", "1e3", "1e4", "1e5", "1e6")) -> dict:
    """PSRR(f) = −20·log|v_o/v_in| del modelo; fórmula frente al MNA de alterna."""
    from academic_core.domain.engineering.ac import solve_ac
    from academic_core.domain.engineering.math.decimal_complex import DecimalComplex as DC
    from . import _mnaut as m
    with con_precision():
        d = _datos(aea, fea, gmp, ro_paso, rl, cout, esr, r1, r2, fp2)
        A, fa, g, rop, RL, C, E, R1, R2, f2 = d
        estable, re_max = _estable(d)
        c = circuito_ldo(*d, rizado=True)
        filas, ok = [], True
        for f in frecuencias:
            F = Decimal(str(f))
            s = DC(_CERO, 2 * decimal_pi() * F)
            zo, t = _z_y_t(*d, s)
            # Rizado: inyecta (gmp + 1/ro)·v_in en o; el lazo lo divide por 1 + T.
            h = DC(g + _UNO / rop, _CERO) * zo / (DC(_UNO, _CERO) + t)
            v = solve_ac(c, m.q(F, "Hz")).voltage_of("o")
            h_mna = DC(v.re, v.im).modulus()
            psrr = -20 * h.modulus().log10()
            psrr_mna = -20 * h_mna.log10()
            ok = ok and abs(psrr - psrr_mna) <= Decimal("1e-20")
            filas.append((F, psrr, psrr_mna))
    return {
        "PSRR": tuple(filas),
        "verificacion": (
            ("el lazo cerrado es estable (el PSRR en régimen tiene sentido)", estable,
             f"Re máx de los polos = {re_max} rad/s"),
            ("el PSRR de la fórmula (gmp + 1/ro)·Zo/(1 + T) es el del MNA de alterna", ok,
             "; ".join(f"{f} Hz: {p:.6f} dB" for f, p, _q in filas)),
        ),
        "convencion": ("pequeña señal; el rizado entra por la fuente del PMOS (gmp·v_in) y "
                       "por ro; amplificador de error referido a masa (sin su propio PSRR)"),
    }


def _talbot(F, t: Decimal, M: int = 40) -> Decimal:
    """Inversa de Laplace por el método de Talbot fijo (Abate-Valkó, 2004)."""
    from academic_core.domain.engineering.math.decimal_complex import DecimalComplex as DC
    from academic_core.domain.engineering.math.trig import decimal_cos, decimal_sin
    r = Decimal(2) * M / (5 * t)
    acc = (F(DC(r, _CERO)) * DC((r * t).exp(), _CERO)).re / 2
    pi = decimal_pi()
    for k in range(1, M):
        th = Decimal(k) * pi / M
        cot = decimal_cos(th) / decimal_sin(th)
        s = DC(r * th * cot, r * th)
        sigma = th + (th * cot - 1) * cot
        mod = (s.re * t).exp()
        e = DC(mod * decimal_cos(s.im * t), mod * decimal_sin(s.im * t))
        acc += (e * F(s) * DC(_UNO, sigma)).re
    return r / M * acc


def transitorio_carga_ldo(aea="1000", fea="10e3", gmp="0.1", ro_paso="10000", rl="100",
                          cout="1e-6", esr="0.1", r1="10000", r2="10000", fp2="1e6", *,
                          di="0.01", t_fin=None, por_paso: int = 4000) -> dict:
    """Respuesta de la salida a un escalón de carga ΔI (pequeña señal).

    Camino 1: F8-L (trapezoidal a paso fijo, `h` y `h/2`, extrapolación de
    Richardson) del circuito de pequeña señal. Camino 2: inversa de Laplace
    (Talbot) de la rampa de carga por `Zo/(1 + T)` en los mismos instantes. Se informan la caída máxima, su instante y el valor
    final (que también da el teorema del valor final).
    """
    from academic_core.domain.engineering.math.decimal_complex import DecimalComplex as DC
    from academic_core.domain.engineering.mna.transient import (
        TransientConfig, TransientStatus, solve_transient,
    )
    with con_precision():
        d = _datos(aea, fea, gmp, ro_paso, rl, cout, esr, r1, r2, fp2)
        DI = Decimal(str(di))
        if DI == 0:
            raise EntradaInvalida("ΔI distinto de cero")
        estable, re_max = _estable(d)
        if not estable:
            raise EntradaInvalida(
                f"el LDO es inestable en lazo cerrado (Re máx = {re_max} rad/s): "
                "no hay transitorio de carga que dar")
        _tf, info = lazo_ldo(*d)
        tau = _UNO / (2 * decimal_pi() * min(d[1], info["f_salida"]))
        tf_ = Decimal(str(t_fin)) if t_fin is not None else 5 * tau
        h = tf_ / por_paso
        t0 = h * 10                       # inicio y fin de la rampa en puntos de
        t_sub = h * 4                     # las dos rejillas

        def corre(paso):
            c = circuito_ldo(*d, escalon=(DI, t0, t_sub))
            res = solve_transient(c, TransientConfig("TR", tf_ + t0, paso, paso, paso,
                                                     Decimal("1e-6"), Decimal("1e-15"), False))
            if res.status != TransientStatus.COMPLETED:
                raise EntradaInvalida(f"el transitorio no terminó: {res.status.value}")
            return res.times, res.node_trajectory("o")
        ts, vs = corre(h)
        ts2, vs2 = corre(h / 2)
        k_min = min(range(len(vs2)), key=lambda k: vs2[k] if DI > 0 else -vs2[k])

        def G(s):
            # Respuesta a la rampa unidad de corriente: −ΔI·Zcl(s)/s² (decae en
            # el semiplano izquierdo, como pide Talbot).
            zo, t = _z_y_t(*d, s)
            return DC(-DI, _CERO) / (s * s) * zo / (DC(_UNO, _CERO) + t)

        def respuesta(tt):
            # Rampa de 0 a ΔI en t_sub = [g(t) − g(t − t_sub)]/t_sub.
            g1 = _talbot(G, tt)
            g2 = _talbot(G, tt - t_sub) if tt > t_sub else _CERO
            return (g1 - g2) / t_sub
        # Richardson (TR: error h², h⁴…): (4·v_{h/2} − v_h)/3 en los puntos comunes.
        comunes = [k for k in (k_min // 2, len(ts) // 8, len(ts) // 4, len(ts) // 2,
                               len(ts) - 1) if ts[k] > t0]
        peor = peor_crudo = peor_grueso = _CERO
        for k in comunes:
            tt = ts[k] - t0
            vt = respuesta(tt)
            v_r = (4 * vs2[2 * k] - vs[k]) / 3
            peor = max(peor, abs(vt - v_r))
            peor_crudo = max(peor_crudo, abs(vt - vs2[2 * k]))
            peor_grueso = max(peor_grueso, abs(vt - vs[k]))
        orden = peor_grueso / peor_crudo if peor_crudo > 0 else None
        zo0, t00 = _z_y_t(*d, DC(Decimal("1e-30"), _CERO))
        final = (DC(-DI, _CERO) * zo0 / (DC(_UNO, _CERO) + t00)).re
        escala = abs(vs2[k_min])
        # El pico de la respuesta exacta (Talbot), por sección áurea alrededor
        # del mínimo de la rejilla fina: la muestra de F8-L lleva el error de
        # la trapezoidal (~1 % con estos pasos) y no se da como el pico.
        a_, b_ = ts2[max(k_min - 4, 0)] - t0, ts2[min(k_min + 4, len(ts2) - 1)] - t0
        a_ = max(a_, h / 1000)
        phi = (Decimal(5).sqrt() - 1) / 2
        signo = 1 if DI > 0 else -1
        for _ in range(80):
            x1, x2 = b_ - phi * (b_ - a_), a_ + phi * (b_ - a_)
            if signo * respuesta(x1) < signo * respuesta(x2):
                b_ = x2
            else:
                a_ = x1
        t_pico = (a_ + b_) / 2
        v_pico = respuesta(t_pico)
        f8l_pico = vs2[k_min]
        vs, ts = vs2, ts2
    return {
        "caida_max": v_pico, "t_caida": t_pico, "caida_max_f8l": f8l_pico,
        "valor_final": final,
        "v_final_transitorio": vs[-1],
        "verificacion": (
            ("F8-L converge a la inversa de Laplace (Talbot) con orden 2",
             orden is not None and Decimal(3) <= orden <= Decimal(5),
             f"error con h: {peor_grueso} V; con h/2: {peor_crudo} V; razón {orden}"),
            ("la extrapolación de Richardson queda a menos de 2·10⁻³ de la caída",
             peor <= Decimal("2e-3") * escala,
             f"máx |Richardson − Talbot| = {peor} V frente a la caída {escala} V; "
             f"{len(comunes)} instantes"),
            ("el valor final es el del teorema del valor final",
             abs(vs[-1] - final) <= Decimal("1e-4") * abs(final),
             f"F8-L {vs[-1]} V; −ΔI·Zo(0)/(1 + T(0)) = {final} V"),
        ),
        "convencion": ("pequeña señal; escalón de ΔI con subida lineal de 4h saliendo de la "
                       "salida; F8-L "
                       f"trapezoidal con {por_paso} y {2 * por_paso} pasos; Talbot fijo con "
                       "M = 40"),
    }
