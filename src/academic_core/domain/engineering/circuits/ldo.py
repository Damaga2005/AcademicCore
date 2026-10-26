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
de márgenes). Lo que no está: PSRR en frecuencia, ruido y transitorio de
carga; el dropout y la disipación son de `calc_regulador_lineal`.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.engineering.circuits.contrato import EntradaInvalida, con_precision
from academic_core.domain.engineering.control.margins import margins
from academic_core.domain.engineering.control.tf import make_tf
from academic_core.domain.engineering.math.trig import decimal_atan, decimal_pi

__all__ = ["lazo_ldo", "compensacion_ldo"]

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
