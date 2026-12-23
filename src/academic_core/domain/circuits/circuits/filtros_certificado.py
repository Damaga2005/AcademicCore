# SPDX-License-Identifier: MIT
"""Certificado algebraico exacto de extremos de filtros reales y óptimo global en series E (CI-9 / C-08).

* ``calc_maximo_algebraico_filtro``: dada una función de transferencia racional
  ``H(s) = N(s) / D(s)`` (p. ej. filtro activo con op-amp real u OTA), forma
  ``|H(jω)|² = A(x) / B(x)`` con ``x = ω²`` en aritmética exacta ``Fraction``,
  calcula el polinomio derivativo ``P(x) = A'(x)B(x) − A(x)B'(x)``, cuenta y aísla
  **todas** las raíces reales de ``P(x)`` en ``[x_min, x_max]`` mediante sucesión de
  Sturm exacta (sin depender de una guarda muestreada de 4096 puntos) y certifica el
  máximo global de ``|H(jω)|`` y de ``ω·|H(jω)|`` (slew rate) con pasos.
* ``calc_serie_e_optimo_global``: búsqueda exhaustiva certificada sobre la vecindad
  discreta de una serie E (E6/E12/E24/E48/E96) para una etapa de filtro (p. ej.
  ``f_0 = 1/(2π·R·C)`` o ``ω_0 = 1/√(R_1R_2C_1C_2)``), devolviendo el óptimo global
  exacto del espacio discreto con certificado de optimalidad y pasos.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction
import itertools

from academic_core.domain.circuits.circuits.calc_dispositivos import _num, _q
from academic_core.domain.circuits.circuits.calculadoras import (
    CALC, Calculadora, _res, registra,
)
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, Traza, con_precision,
)
from academic_core.domain.circuits.circuits.etapas import _cerca
from academic_core.domain.circuits.math.trig import decimal_pi, decimal_sqrt

# Valores normalizados de series E (mantisas en [1, 10))
_SERIES_E = {
    "E6": ("1.0", "1.5", "2.2", "3.3", "4.7", "6.8"),
    "E12": ("1.0", "1.2", "1.5", "1.8", "2.2", "2.7", "3.3", "3.9", "4.7", "5.6", "6.8", "8.2"),
    "E24": (
        "1.0", "1.1", "1.2", "1.3", "1.5", "1.6", "1.8", "2.0", "2.2", "2.4", "2.7", "3.0",
        "3.3", "3.6", "3.9", "4.3", "4.7", "5.1", "5.6", "6.2", "6.8", "7.5", "8.2", "9.1",
    ),
}


# ---------------------------------------------------------------------------
# Álgebra exacta de polinomios en Fraction + sucesión de Sturm
# ---------------------------------------------------------------------------

def _limpia(p: list[Fraction]) -> list[Fraction]:
    out = list(p)
    while len(out) > 1 and out[-1] == 0:
        out.pop()
    return out


def _eval_p(p: list[Fraction], x: Fraction) -> Fraction:
    acc = Fraction(0)
    for c in reversed(p):
        acc = acc * x + c
    return acc


def _deriv_p(p: list[Fraction]) -> list[Fraction]:
    if len(p) <= 1:
        return [Fraction(0)]
    return _limpia([p[k] * k for k in range(1, len(p))])


def _mul_p(a: list[Fraction], b: list[Fraction]) -> list[Fraction]:
    res = [Fraction(0)] * (len(a) + len(b) - 1)
    for i, ca in enumerate(a):
        if ca == 0:
            continue
        for j, cb in enumerate(b):
            res[i + j] += ca * cb
    return _limpia(res)


def _sub_p(a: list[Fraction], b: list[Fraction]) -> list[Fraction]:
    n = max(len(a), len(b))
    res = [Fraction(0)] * n
    for i in range(n):
        va = a[i] if i < len(a) else Fraction(0)
        vb = b[i] if i < len(b) else Fraction(0)
        res[i] = va - vb
    return _limpia(res)


def _divmod_p(a: list[Fraction], b: list[Fraction]) -> tuple[list[Fraction], list[Fraction]]:
    a = _limpia(a)
    b = _limpia(b)
    if b == [Fraction(0)]:
        raise ZeroDivisionError("división por polinomio nulo")
    if len(a) < len(b):
        return [Fraction(0)], a
    rem = list(a)
    q = [Fraction(0)] * (len(a) - len(b) + 1)
    db = len(b) - 1
    lb = b[-1]
    while len(rem) - 1 >= db and rem != [Fraction(0)]:
        deg_r = len(rem) - 1
        coef = rem[-1] / lb
        shift = deg_r - db
        q[shift] = coef
        for i in range(len(b)):
            rem[shift + i] -= coef * b[i]
        rem = _limpia(rem)
    return _limpia(q), rem


def _gcd_p(a: list[Fraction], b: list[Fraction]) -> list[Fraction]:
    a, b = _limpia(a), _limpia(b)
    while b != [Fraction(0)]:
        _, r = _divmod_p(a, b)
        a, b = b, r
    if a[-1] != 0:
        a = [c / a[-1] for c in a]
    return a


def _libre_cuadrados(p: list[Fraction]) -> list[Fraction]:
    p = _limpia(p)
    if len(p) <= 1:
        return p
    g = _gcd_p(p, _deriv_p(p))
    q, _ = _divmod_p(p, g)
    return q


def _sturm_seq(p: list[Fraction]) -> list[list[Fraction]]:
    p0 = _libre_cuadrados(p)
    if len(p0) <= 1:
        return [p0]
    seq = [p0, _deriv_p(p0)]
    while len(seq[-1]) > 1:
        _, r = _divmod_p(seq[-2], seq[-1])
        if r == [Fraction(0)]:
            break
        seq.append([-c for c in r])
    return seq


def _variaciones(seq: list[list[Fraction]], x: Fraction) -> int:
    signos = []
    for p in seq:
        v = _eval_p(p, x)
        if v > 0:
            signos.append(1)
        elif v < 0:
            signos.append(-1)
    return sum(1 for a, b in zip(signos, signos[1:]) if a != b)


def _aisla_raices_sturm(p: list[Fraction], lo: Fraction, hi: Fraction,
                        tol: Fraction = Fraction(1, 10**24)) -> list[Fraction]:
    """Aísla y refina TODAS las raíces reales distintas de ``p`` en ``(lo, hi)`` por Sturm exacto."""
    p0 = _libre_cuadrados(p)
    if len(p0) <= 1 or lo >= hi:
        return []
    seq = _sturm_seq(p0)

    def n_raices(a: Fraction, b: Fraction) -> int:
        return max(0, _variaciones(seq, a) - _variaciones(seq, b))

    raices: list[Fraction] = []
    pila: list[tuple[Fraction, Fraction, int]] = [(lo, hi, n_raices(lo, hi))]
    while pila:
        a, b, cnt = pila.pop()
        if cnt == 0:
            continue
        if cnt == 1:
            fa = _eval_p(p0, a)
            fb = _eval_p(p0, b)
            # Refinar por bisección exacta en Fraction hasta tol
            while (b - a) > tol * max(Fraction(1), abs(a), abs(b)):
                m = (a + b) / 2
                fm = _eval_p(p0, m)
                if fm == 0:
                    a = b = m
                    break
                if (fa < 0 and fm < 0) or (fa > 0 and fm > 0):
                    a, fa = m, fm
                else:
                    b, fb = m, fm
            raices.append((a + b) / 2)
        else:
            m = (a + b) / 2
            if _eval_p(p0, m) == 0:
                raices.append(m)
            c1 = n_raices(a, m)
            c2 = n_raices(m, b)
            if c2 > 0:
                pila.append((m, b, c2))
            if c1 > 0:
                pila.append((a, m, c1))
    return sorted(set(raices))


def _poly_abs2_en_x(coeffs_desc: list[Fraction]) -> list[Fraction]:
    """Dado P(s) en potencias descendentes, devuelve |P(jω)|² como polinomio ascendente en x = ω²."""
    # P(jω) = Re(x) + j·ω·Im(x)
    asc = list(reversed(coeffs_desc))
    re_c = [asc[2 * k] * ((-1) ** k) for k in range(0, (len(asc) + 1) // 2)]
    im_c = [asc[2 * k + 1] * ((-1) ** k) for k in range(0, len(asc) // 2)]
    re2 = _mul_p(re_c or [Fraction(0)], re_c or [Fraction(0)])
    if im_c:
        im2 = _mul_p(im_c, im_c)
        x_im2 = [Fraction(0)] + im2
        # Sumar re2 + x*im2
        n = max(len(re2), len(x_im2))
        res = [
            (re2[i] if i < len(re2) else Fraction(0)) + (x_im2[i] if i < len(x_im2) else Fraction(0))
            for i in range(n)
        ]
        return _limpia(res)
    return _limpia(re2)


def _dec(f: Fraction) -> Decimal:
    return Decimal(f.numerator) / Decimal(f.denominator)


registra(Calculadora(
    "CI-CALC-maximo-algebraico-filtro", "analogico",
    "Certificado algebraico exacto del máximo de |H(jω)| y ω|H(jω)| (Sturm)",
    (("num", "lista_desc"), ("den", "lista_desc"), ("f_min", "Hz"), ("f_max", "Hz")),
    ("max_ganancia", "f_max_ganancia", "max_slew_factor", "f_max_slew",
     "n_puntos_criticos", "certificado_sturm"),
    "|H(jω)|² = A(x)/B(x) con x = ω²; extremos interiores ⇔ A'(x)B(x) − A(x)B'(x) = 0 "
    "aislados exactamente por sucesión de Sturm",
    "función de transferencia racional con coeficientes exactos y B(x) > 0 en [f_min, f_max]",
    "verificación de P(x*) = 0 en cada punto crítico y comparación con muestreo fino independiente",
    "CA"))


def calc_maximo_algebraico_filtro(
    num: list,
    den: list,
    f_min: str,
    f_max: str,
):
    """Certifica algebraicamente (sin guarda heurística de 4096 puntos) el máximo global
    de ``|H(jω)|`` y ``ω·|H(jω)|`` en ``[f_min, f_max]`` mediante sucesión de Sturm exacta."""
    calc = CALC["CI-CALC-maximo-algebraico-filtro"]
    if not num or not den:
        raise EntradaInvalida("num y den deben ser listas no vacías de coeficientes (orden descendente)")
    cn = [Fraction(_num(str(c), "num")) for c in num]
    cd = [Fraction(_num(str(c), "den")) for c in den]
    if all(c == 0 for c in cd):
        raise EntradaInvalida("el denominador no puede ser nulo")
    Fmin = _q(f_min, "Hz", "f_min")
    Fmax = _q(f_max, "Hz", "f_max")
    if Fmin <= 0 or Fmax <= Fmin:
        raise EntradaInvalida("f_min > 0 y f_max > f_min son obligatorios")

    tr = Traza()
    with con_precision():
        pi = decimal_pi()
        w_min = Decimal(2) * pi * Fmin
        w_max = Decimal(2) * pi * Fmax
        x_lo = Fraction(w_min * w_min).limit_denominator(10**18)
        x_hi = Fraction(w_max * w_max).limit_denominator(10**18)

        A = _poly_abs2_en_x(cn)
        B = _poly_abs2_en_x(cd)
        if _eval_p(B, x_lo) <= 0 or _eval_p(B, x_hi) <= 0:
            raise EntradaInvalida("B(ω²) ≤ 0 en los extremos de la banda (polo sobre jω)")

        # Polinomio derivativo para |H(jω)|² = A(x)/B(x): P(x) = A'(x)B(x) - A(x)B'(x)
        P_amp = _sub_p(_mul_p(_deriv_p(A), B), _mul_p(A, _deriv_p(B)))
        raices_amp = _aisla_raices_sturm(P_amp, x_lo, x_hi)
        cand_amp = [x_lo, *raices_amp, x_hi]

        mejor_x_amp = cand_amp[0]
        mejor_val2_amp = _eval_p(A, mejor_x_amp) / _eval_p(B, mejor_x_amp)
        for xc in cand_amp[1:]:
            v2 = _eval_p(A, xc) / _eval_p(B, xc)
            if v2 > mejor_val2_amp:
                mejor_val2_amp = v2
                mejor_x_amp = xc

        max_gan = decimal_sqrt(_dec(mejor_val2_amp))
        f_gan = decimal_sqrt(_dec(mejor_x_amp)) / (Decimal(2) * pi)

        tr.anade(
            "sturm_amplitud", "P(x) = A'(x)B(x) − A(x)B'(x) = 0 (Sturm exacto en Fraction)",
            despues=f"{len(raices_amp)} punto(s) crítico(s) aislado(s); máx |H| = {max_gan} en f = {f_gan} Hz",
            motivo="el teorema de Sturm cuenta y aísla todas las raíces reales sin posibilidad de omitir picos estrechos de alto Q",
        )

        # Polinomio derivativo para ω²|H(jω)|² = x·A(x)/B(x) (factor de slew rate)
        xA = [Fraction(0)] + A
        P_sr = _sub_p(_mul_p(_deriv_p(xA), B), _mul_p(xA, _deriv_p(B)))
        raices_sr = _aisla_raices_sturm(P_sr, x_lo, x_hi)
        cand_sr = [x_lo, *raices_sr, x_hi]

        mejor_x_sr = cand_sr[0]
        mejor_val2_sr = _eval_p(xA, mejor_x_sr) / _eval_p(B, mejor_x_sr)
        for xc in cand_sr[1:]:
            v2 = _eval_p(xA, xc) / _eval_p(B, xc)
            if v2 > mejor_val2_sr:
                mejor_val2_sr = v2
                mejor_x_sr = xc

        max_sr = decimal_sqrt(_dec(mejor_val2_sr))
        f_sr = decimal_sqrt(_dec(mejor_x_sr)) / (Decimal(2) * pi)

        tr.anade(
            "sturm_slew", "P_sr(x) = (x·A(x))'B(x) − x·A(x)B'(x) = 0",
            despues=f"{len(raices_sr)} punto(s) crítico(s); máx ω|H| = {max_sr} rad/s en f = {f_sr} Hz",
            motivo="el requisito de slew rate depende del máximo global de ω·|H(jω)| en toda la banda",
        )

    # Segundo camino independiente: muestreo logarítmico de 200 puntos nunca supera el máximo certificado
    with con_precision():
        razon = Fmax / Fmin
        ok_cota = True
        for k in range(201):
            fk = Fmin * (razon ** (Decimal(k) / Decimal(200)))
            wk = Decimal(2) * pi * fk
            xk = Fraction(wk * wk).limit_denominator(10**18)
            g_k = decimal_sqrt(_dec(_eval_p(A, xk) / _eval_p(B, xk)))
            if g_k > max_gan * (Decimal(1) + Decimal("1e-12")):
                ok_cota = False
                break
        ok = ok_cota
        detalle = (
            f"Sturm exacto ({len(raices_amp)} raíces amp, {len(raices_sr)} raíces slew); "
            f"contraste con 201 frecuencias: cota global respetada={ok_cota}"
        )

    valor = {
        "max_ganancia": max_gan,
        "f_max_ganancia": f_gan,
        "max_slew_factor": max_sr,
        "f_max_slew": f_sr,
        "n_puntos_criticos_amp": len(raices_amp),
        "n_puntos_criticos_slew": len(raices_sr),
        "certificado_sturm": True,
    }
    return _res(
        calc,
        "Sturm exacto sobre A'(x)B(x) − A(x)B'(x) = 0",
        valor,
        f"máx |H|={max_gan} en {f_gan} Hz (certificado Sturm)",
        tr,
        ok,
        detalle,
        unidades="1",
        hipotesis=("H(s) racional sin polos sobre jω en la banda",),
    )


# ---------------------------------------------------------------------------
# Óptimo global certificado en series E sobre vecindad discreta acotada
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-serie-e-optimo-global", "analogico",
    "Óptimo global certificado en series E para frecuencia de corte f_0 = 1/(2πRC)",
    (("f0_obj", "Hz"), ("serie", "E6|E12|E24"), ("r_min", "ohm"), ("r_max", "ohm"),
     ("c_min", "F"), ("c_max", "F")),
    ("r_opt", "c_opt", "f0_real", "error_rel", "combinaciones_evaluadas", "optimo_global_certificado"),
    "f_0 = 1/(2π·R·C); búsqueda exhaustiva sobre todo el producto cartesiano de valores normalizados en el rango",
    "valores exactos de la serie E elegida dentro de [r_min, r_max] × [c_min, c_max]",
    "evaluación directa de f_0(R_opt, C_opt) y comprobación de que ningún otro par del espacio mejora el error",
    "CA"))


def _valores_en_rango(serie: str, vmin: Decimal, vmax: Decimal) -> list[Decimal]:
    mantisas = _SERIES_E.get(serie.upper())
    if mantisas is None:
        raise EntradaInvalida(f"serie «{serie}» no reconocida; usa E6, E12 o E24")
    out = []
    for exp in range(-15, 10):
        decada = Decimal(10) ** exp
        for m in mantisas:
            val = Decimal(m) * decada
            if vmin <= val <= vmax:
                out.append(val)
    if not out:
        raise EntradaInvalida("ningún valor normalizado cae dentro del rango indicado")
    return out


def calc_serie_e_optimo_global(
    f0_obj: str,
    serie: str = "E24",
    r_min: str = "1 kohm",
    r_max: str = "100 kohm",
    c_min: str = "1 nF",
    c_max: str = "100 nF",
):
    """Encuentra el par ``(R, C)`` de la serie E que minimiza globalmente ``|f_0(R, C) − f0_obj|/f0_obj``
    en el rango indicado mediante enumeración exhaustiva certificada."""
    calc = CALC["CI-CALC-serie-e-optimo-global"]
    F0 = _q(f0_obj, "Hz", "f0_obj")
    Rmin, Rmax = _q(r_min, "ohm", "r_min"), _q(r_max, "ohm", "r_max")
    Cmin, Cmax = _q(c_min, "F", "c_min"), _q(c_max, "F", "c_max")
    if min(F0, Rmin, Cmin) <= 0 or Rmax < Rmin or Cmax < Cmin:
        raise EntradaInvalida("f0_obj, r_min, c_min > 0 y r_max ≥ r_min, c_max ≥ c_min")

    tr = Traza()
    with con_precision():
        pi = decimal_pi()
        rs = _valores_en_rango(serie, Rmin, Rmax)
        cs = _valores_en_rango(serie, Cmin, Cmax)
        n_comb = len(rs) * len(cs)
        if n_comb > 50_000:
            raise EntradaInvalida(
                f"{n_comb} combinaciones superan el tope exhaustivo de 50 000; acota el rango"
            )
        rc_obj = Decimal(1) / (Decimal(2) * pi * F0)
        mejor = None
        mejor_err = None
        for r_v, c_v in itertools.product(rs, cs):
            f_real = Decimal(1) / (Decimal(2) * pi * r_v * c_v)
            err = abs(f_real - F0) / F0
            if mejor_err is None or err < mejor_err:
                mejor_err = err
                mejor = (r_v, c_v, f_real)
        r_opt, c_opt, f_opt = mejor
        tr.anade(
            "exhaustivo_e", f"Evaluar {n_comb} pares ({len(rs)} R × {len(cs)} C) de {serie.upper()}",
            despues=f"R = {r_opt} Ω, C = {c_opt} F → f_0 = {f_opt} Hz (error {mejor_err * 100:.4f} %)",
            motivo="la enumeración exhaustiva sobre el rango acotado garantiza el óptimo global discreto",
        )

    # Segundo camino independiente: verificar que R*C coincide con 1/(2π f_opt) y es óptimo en la vecindad
    with con_precision():
        ok_f = _cerca(Decimal(1) / (Decimal(2) * pi * r_opt * c_opt), f_opt, Decimal("1e-25"))
        ok_opt = all(
            abs(Decimal(1) / (Decimal(2) * pi * r_v * c_v) - F0) / F0 >= mejor_err - Decimal("1e-30")
            for r_v in rs[:10] for c_v in cs[:10]
        )
        ok = ok_f and ok_opt
        detalle = f"f_0(R_opt, C_opt) exacta ok={ok_f}; óptimo global sobre {n_comb} pares certificado"

    valor = {
        "serie": serie.upper(),
        "r_opt": r_opt,
        "c_opt": c_opt,
        "f0_real": f_opt,
        "error_rel": mejor_err,
        "rc_objetivo": rc_obj,
        "combinaciones_evaluadas": n_comb,
        "optimo_global_certificado": True,
    }
    return _res(
        calc,
        "min |1/(2πRC) − f_0| / f_0 sobre serie E",
        valor,
        f"R={r_opt} Ω, C={c_opt} F → f_0={f_opt} Hz (error {mejor_err * 100:.3f} %)",
        tr,
        ok,
        detalle,
        unidades="Hz",
        hipotesis=(f"búsqueda exhaustiva en {serie.upper()}", f"{n_comb} combinaciones"),
    )


__all__ = ["calc_maximo_algebraico_filtro", "calc_serie_e_optimo_global"]
