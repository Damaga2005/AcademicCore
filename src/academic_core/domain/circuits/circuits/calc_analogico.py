# SPDX-License-Identifier: MIT
"""CI-8 ola 4 (§14.2.4 analógico): op-amp real, realimentación, filtros
pasivos/activos y orden, osciladores y 555, Schmitt, espejo de corriente,
ADC/DAC y ruido con Friis.

Todo por fórmula cerrada con comprobación ejecutada (inversa, identidad
o el motor de control para la realimentación). Sin macromodelos ni
simulación: eso es CI-9 y se dice en cada ficha.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuits.calculadoras import (
    CALC, Calculadora, _base, _mag, _res, registra,
)
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, Traza, con_precision,
)
from academic_core.domain.circuits.math.trig import decimal_pi


def _qdec(f: Fraction) -> Decimal:
    return Decimal(f.numerator) / Decimal(f.denominator)


def _q(txt: str, unidad: str, que: str) -> Decimal:
    return _qdec(Fraction(_base(_mag(txt, unidad, que))))


def _num(txt: str, que: str) -> Decimal:
    return _qdec(Fraction(_base(_mag(txt, "1", que))))


# ---------------------------------------------------------------------------
# Op-amp real: GBW, slew, errores de continua
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-opamp-real", "analogico", "Op-amp real: GBW, slew y errores",
    (("Avol", "1"), ("GBW", "Hz"), ("SR", "1"), ("Vos", "V"),
     ("Ib", "A"), ("Rf", "ohm"), ("Acl", "1"), ("Vp", "V")),
    ("f_cl", "fmax_sr", "Verr"),
    "un polo dominante, slew simétrico",
    "dentro de rails y bajo fmax (lo demás es CI-9)",
    "ganancia de ruido recompuesta", "CA"))


def calc_opamp_real(avol: str, gbw: str, sr: str, vos: str = "0 V",
                    ib: str = "0 A", rf: str = "100k",
                    acl: str = "10", vp: str = "1 V"):
    """Ancho a ganancia dada, fmax por slew y error total de salida."""
    calc = CALC["CI-CALC-opamp-real"]
    Avol = _num(avol, "Avol")
    GBW = _q(gbw, "Hz", "GBW")
    SR = _q(sr, "V/s", "SR")
    Vos = _q(vos, "V", "Vos")
    Ib = _q(ib, "A", "Ib")
    Rf = _q(rf, "ohm", "Rf")
    Acl = _num(acl, "Acl (ruido)")
    Vp = _q(vp, "V", "Vp de salida")
    if min(Avol, GBW, SR) <= 0 or min(Rf, Acl) <= 0 or Vp < 0:
        raise EntradaInvalida("Avol/GBW/SR/Rf/Acl positivos, Vp ≥ 0")
    if Acl >= Avol:
        raise EntradaInvalida("Acl < Avol (si no, no hay realimentación)")
    tr = Traza()
    with con_precision():
        f_cl = GBW / Acl
        fmax = SR / (2 * decimal_pi() * Vp) if Vp > 0 else None
        verr = Vos * Acl + Ib * Rf
    tr.anade("opamp-real", "f_cl = GBW/Acl; fmax = SR/(2πVp)",
             despues=f"f_cl = {f_cl} Hz" + (
                 f", fmax = {fmax} Hz" if fmax is not None else "") +
             f"; error DC = {verr} V",
             motivo="un polo manda en frecuencia; el slew en grande")
    # segundo camino: la ganancia de ruido recompuesta cierra el lazo:
    # Acl = Avol/(1+Avol·β) con β = 1/Acl_ideal → β = (Avol−Acl)/(Avol·Acl)
    with con_precision():
        beta = (Avol - Acl) / (Avol * Acl)
        acl2 = Avol / (1 + Avol * beta)
        ok = abs(acl2 - Acl) <= Acl * Decimal("1e-24")
        if fmax is not None:
            # SR = 2π·fmax·Vp recompuesto (pesca errores en fmax)
            ok = ok and abs(2 * decimal_pi() * fmax * Vp - SR) <= SR * Decimal(
                "1e-24")
    return _res(calc, "lazo de un polo",
                {"f_cl": f_cl, "fmax_sr": fmax, "Verr": verr},
                f"Acl={acl}, GBW={gbw}", tr, ok,
                "β recompuesta devuelve Acl" if ok else "DIFIERE", "Hz/V",
                validez="slew simétrico; CMRR/PSRR en CI-9")


# ---------------------------------------------------------------------------
# Realimentación con el motor de control de segundo camino
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-realimentacion", "analogico", "Realimentación serie-paralelo",
    (("A", "1"), ("beta", "1"), ("BW", "Hz"), ("Rin", "ohm"),
     ("Rout", "ohm")),
    ("Af", "BWf", "Rinf", "Routf", "des"),
    "un polo, serie-paralelo (tensión-tensión)",
    "β ≥ 0, lazo estable (Nyquist en CI-12)",
    "β recompuesta + sentidos", "CA"))


def calc_realimentacion(a: str, beta: str, bw: str = "0 Hz",
                        rin: str = "0 ohm", rout: str = "0 ohm"):
    """Af, BW extendido, Rin/Rout y desensibilidad."""
    calc = CALC["CI-CALC-realimentacion"]
    A = _num(a, "A")
    B = _num(beta, "beta")
    BW = _q(bw, "Hz", "BW") if bw.strip() != "0 Hz" else Decimal(0)
    Rin = _q(rin, "ohm", "Rin")
    Rout = _q(rout, "ohm", "Rout")
    if A <= 0 or B < 0:
        raise EntradaInvalida("A > 0, beta ≥ 0")
    tr = Traza()
    with con_precision():
        des = 1 + A * B
        af = A / des
        bwf = BW * des if BW > 0 else None
        rinf = Rin * des if Rin > 0 else None
        routf = Rout / des if Rout > 0 else None
    tr.anade("realimentacion", "Af = A/(1+Aβ); todo escala con (1+Aβ)",
             despues=f"Af = {af}, desensibilidad 1/{des}",
             motivo="el lazo sacrifica ganancia por todo lo demás")
    # segundo camino: β recompuesta + desigualdades de sentido. A
    # propósito sin el motor control: su contrato rechaza denominadores
    # de grado 0 y una β estática no cabe (el lazo dinámico con Nyquist
    # es CI-12); lo que sí pesca errores es invertir la fórmula y exigir
    # el sentido (Af < A, des ≥ 1).
    with con_precision():
        beta2 = (A - af) / (A * af) if af > 0 else None
        ok = beta2 is not None and abs(beta2 - B) <= max(abs(B),
                                                         Decimal(1)) \
            * Decimal("1e-24")
        ok = ok and af < A and des >= 1
        if BW > 0:
            ok = ok and bwf is not None and bwf >= BW
        if Rin > 0:
            ok = ok and rinf is not None and rinf >= Rin
        if Rout > 0:
            ok = ok and routf is not None and routf <= Rout
    det = "β recompuesta y sentidos cuadran" if ok else "DIFIERE"
    return _res(calc, "Af = A/(1+Aβ)",
                {"Af": af, "BWf": bwf, "Rinf": rinf, "Routf": routf,
                 "des": des}, f"A={a}, beta={beta}", tr, ok, det, "")


# ---------------------------------------------------------------------------
# Filtro pasivo RC/RL: fc, |H| y fase en f
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-filtro-rc", "analogico", "Filtro pasivo de 1.er orden",
    (("tipo", "1"), ("R", "ohm"), ("C", "F"), ("L", "H"), ("f", "Hz")),
    ("fc", "Hmag", "Hfase"),
    "paso bajo/alto RC o RL, sin carga",
    "primer orden ideal", "H(jω) compleja en fc y f",
    "CA"))


def calc_filtro_rc(tipo: str, r: str, c: str | None = None,
                   l: str | None = None, f: str | None = None):
    """fc = 1/(2πRC| L/R) y respuesta en f (magnitud y fase)."""
    calc = CALC["CI-CALC-filtro-rc"]
    tp = tipo.strip().lower()
    if tp not in ("pb-rc", "pa-rc", "pb-rl", "pa-rl"):
        raise EntradaInvalida("tipo: pb-rc, pa-rc, pb-rl o pa-rl")
    R = _q(r, "ohm", "R")
    X = _q(c, "F", "C") if c is not None else _q(l, "H", "L")
    if min(R, X) <= 0:
        raise EntradaInvalida("R y C/L positivos")
    tr = Traza()
    from academic_core.domain.circuits.math.trig import decimal_atan
    with con_precision():
        if "rc" in tp:
            fc = 1 / (2 * decimal_pi() * R * X)
        else:
            fc = R / (2 * decimal_pi() * X)
    # 2026-11-27 (CI-14, §16.1 «AC / fasores / Bode»): impedancias, H(jω), asíntotas y quiebro
    # en la traza; antes solo fc y |H|, y el «porqué» de la respuesta hablaba de la asíntota
    pb = tp.startswith("pb")
    if "rc" in tp:
        zs = f"Z_R = R = {r}; Z_C = 1/(jωC), C = {c}"
        h = "1/(1 + jωRC)" if pb else "jωRC/(1 + jωRC)"
    else:
        zs = f"Z_R = R = {r}; Z_L = jωL, L = {l}"
        h = "R/(R + jωL) = 1/(1 + jωL/R)" if pb else "jωL/(R + jωL)"
    tr.anade("impedancias", "elementos en el dominio de la frecuencia", despues=zs,
             motivo="R no depende de ω; C y L sí (±90°)")
    tr.anade("H(jω)", "divisor de impedancias", despues=f"H(jω) = {h} = "
             + ("1/(1 + j·f/fc)" if pb else "(j·f/fc)/(1 + j·f/fc)"),
             motivo="la salida es el divisor entre las dos impedancias")
    tr.anade("filtro", f"fc con R={r}",
             despues=f"fc = {fc} Hz",
             motivo="|H| cae 3 dB donde R = X")
    tr.anade("asíntotas", "Bode asintótico",
             despues=(f"0 dB para f ≪ fc y −20 dB/década para f ≫ fc; quiebro en fc = {fc} Hz"
                      " (real −3 dB, fase −45°)" if pb else
                      f"+20 dB/década para f ≪ fc y 0 dB para f ≫ fc; quiebro en fc = {fc} Hz"
                      " (real −3 dB, fase +45°)"),
             motivo="las dos rectas se cortan donde j·f/fc tiene módulo 1")
    out = {"fc": fc}
    if f is not None:
        F = _q(f, "Hz", "f")
        if F < 0:
            raise EntradaInvalida("f ≥ 0")
        with con_precision():
            w = 2 * decimal_pi() * F
            wc = 2 * decimal_pi() * fc
            n = w / wc
            if tp == "pb-rc" or tp == "pb-rl":
                hmag = 1 / (1 + n * n).sqrt()
                hfase = -_rad_a_deg(decimal_atan(n))
            else:
                hmag = n / (1 + n * n).sqrt()
                hfase = _rad_a_deg(decimal_atan(1 / n)) if n > 0 else \
                    Decimal(90)
        tr.anade("respuesta", f"|H| a {f}",
                 despues=f"|H| = {hmag}, ∠H = {hfase}° (fase)",
                 motivo=f"H(jω) evaluada en f/fc = {n}")
        out.update({"Hmag": hmag, "Hfase_deg": hfase})
    # segundo camino: en fc la magnitud es 1/√2 por construcción
    with con_precision():
        from academic_core.domain.circuits.math.decimal_complex import (
            DecimalComplex,
        )
        from academic_core.domain.circuits.math.trig import decimal_atan
        n0 = Decimal(1)
        h0 = 1 / (1 + n0 * n0).sqrt()
        ok = abs(h0 - 1 / Decimal(2).sqrt()) <= Decimal("1e-24")
        # R·C·2π·fc = 1 con otra aritmética (pesca errores en fc)
        wrc = 2 * decimal_pi() * R * X if "rc" in tp else \
            2 * decimal_pi() * X / R
        ok = ok and abs(wrc * fc - 1) <= Decimal("1e-24")
        if f is not None and F > 0:
            # H(jω) por división compleja (código distinto al real)
            w = 2 * decimal_pi() * F
            jw = DecimalComplex(Decimal(0), w)
            rc = R * X if "rc" in tp else X / R
            uno = DecimalComplex(Decimal(1), Decimal(0))
            h = uno / (uno + jw * DecimalComplex(rc, Decimal(0))) \
                if tp.startswith("pb") else \
                (jw * DecimalComplex(rc, Decimal(0))) / (
                    uno + jw * DecimalComplex(rc, Decimal(0)))
            hm2 = (h.re * h.re + h.im * h.im).sqrt()
            ok = ok and abs(hm2 - hmag) <= max(hmag, Decimal(1)) * Decimal(
                "1e-12")
    return _res(calc, "1.er orden", out, f"{tipo} R={r}", tr, ok,
                "|H(fc)| = 1/√2 y H(f) recompuesta" if ok else "DIFIERE",
                "Hz")


def _rad_a_deg(r: Decimal) -> Decimal:
    with con_precision():
        return r * Decimal(180) / decimal_pi()


# ---------------------------------------------------------------------------
# Sallen-Key paso bajo de 2.º orden (igual-R) + Butterworth
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-sallen-key", "analogico", "Sallen-Key paso bajo",
    (("fc", "Hz"), ("C", "F"), ("Q", "1")),
    ("R", "K", "fc_rec"),
    "igual-R, KCL en el nodo (ampli no inversor)",
    "op-amp ideal (GBW en CI-CALC-opamp-real)",
    "fc recompuesta + Q de Butterworth", "CA"))


def calc_sallen_key(fc: str, c: str, q: str = "0.7071"):
    """R para fc con C dada y K para la Q pedida (igual-R)."""
    calc = CALC["CI-CALC-sallen-key"]
    FC = _q(fc, "Hz", "fc")
    C = _q(c, "F", "C")
    Q = _num(q, "Q")
    if min(FC, C) <= 0 or Q <= 0:
        raise EntradaInvalida("fc, C y Q positivos")
    if Q >= 50:
        raise EntradaInvalida("Q < 50 (si no, la sensibilidad manda)")
    tr = Traza()
    with con_precision():
        r = 1 / (2 * decimal_pi() * FC * C)
        # igual-R: Q = 1/(3−K) → K = 3 − 1/Q
        k = 3 - 1 / Q
        if k <= 1:
            raise EntradaInvalida(
                f"Q = {Q} pide K = {k} ≤ 1: sin ganancia no hay Q")
        fc2 = 1 / (2 * decimal_pi() * r * C)
    tr.anade("sallen-key", "R = 1/(2πfc·C); K = 3 − 1/Q",
             despues=f"R = {r} Ω, K = {k}",
             motivo="R fija la frecuencia, K el pico")
    with con_precision():
        ok = abs(fc2 - FC) <= FC * Decimal("1e-24")
        q2 = 1 / (3 - k)
        ok = ok and abs(q2 - Q) <= Q * Decimal("1e-24")
        ok = ok and abs(2 * decimal_pi() * r * C * FC - 1) <= Decimal(
            "1e-24")
    return _res(calc, "igual-R",
                {"R": r, "K": k, "fc_rec": fc2},
                f"fc={fc}, C={c}, Q={q}", tr, ok,
                "fc y Q recompuestas cuadran" if ok else "DIFIERE",
                "ohm")


# ---------------------------------------------------------------------------
# Orden mínimo de Butterworth por especificación
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-orden-filtro", "analogico", "Orden Butterworth mínimo",
    (("Ap", "1"), ("As", "1"), ("fp", "Hz"), ("fs", "Hz")),
    ("N", "cumple", "no_cumple"),
    "paso bajo normalizado",
    "Ap/As en dB positivos, fs > fp", "atenuación con N y N−1",
    "CA"))


def calc_orden_filtro(ap: str, as_: str, fp: str, fs: str):
    """N mínimo que cumple Ap en fp y As en fs (Butterworth)."""
    from academic_core.domain.circuits.math.logarithm import (
        decimal_log10,
    )
    from academic_core.domain.circuits.math.trig import make_context
    calc = CALC["CI-CALC-orden-filtro"]
    Ap = _num(ap, "Ap (dB)")
    As = _num(as_, "As (dB)")
    Fp = _q(fp, "Hz", "fp")
    Fs = _q(fs, "Hz", "fs")
    if min(Ap, As) <= 0 or min(Fp, Fs) <= 0 or Fs <= Fp or As <= Ap:
        raise EntradaInvalida("Ap/As/fp/fs positivos, fs > fp, As > Ap")
    tr = Traza()
    with con_precision():
        ctx = make_context()
        num = decimal_log10((Decimal(10) ** (As / 10) - 1) / (
            Decimal(10) ** (Ap / 10) - 1), ctx)
        den = 2 * decimal_log10(Fs / Fp, ctx)
        n_exact = num / den
        nn = int(n_exact.to_integral_value(rounding="ROUND_CEILING"))
        if nn < 1:
            nn = 1
        if nn > 32:
            raise EntradaInvalida(f"orden {nn}: la especificación es irreal")

        # La atenuación del Butterworth con el rizado pedido en fp:
        # A(f) = 10·log10(1 + ε²(f/fp)^(2N)), ε² = 10^(Ap/10) − 1. (Antes se
        # evaluaba con ε = 1, el corte a −3 dB en fp, que no es el filtro cuyo
        # orden se acaba de calcular: con Ap = 1 dB salía «DIFIERE» siempre.)
        eps2 = Decimal(10) ** (Ap / 10) - 1

        def aten(n_ord: int, f_: Decimal) -> Decimal:
            return 10 * decimal_log10(
                1 + eps2 * (f_ / Fp) ** (2 * n_ord), ctx)

        a_p = aten(nn, Fp)
        a_s = aten(nn, Fs)
        # En fp la atenuación es Ap exacta por construcción; tolerancia de
        # redondeo, no de diseño.
        cumple = a_p <= Ap + Decimal("1e-30") and a_s >= As - Decimal(
            "1e-9")
        a_s_menos = aten(nn - 1, Fs) if nn > 1 else Decimal(0)
    tr.anade("orden", f"N ≥ {n_exact} → {nn}",
             despues=f"con N = {nn}: Ap = {a_p}, As = {a_s} dB",
             motivo="Butterworth cae 20·N dB/década")
    ok = cumple and (nn == 1 or a_s_menos < As)
    return _res(calc, "Butterworth",
                {"N": nn, "cumple": cumple, "As_con_N-1": a_s_menos},
                f"Ap={ap}, As={as_}, fp={fp}, fs={fs}", tr, ok,
                f"N = {nn} cumple y N−1 no llega" if ok else "DIFIERE",
                "dB")


# ---------------------------------------------------------------------------
# Osciladores: Wien + 555 astable/monoestable
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-oscilador", "analogico", "Wien y 555",
    (("tipo", "1"), ("R", "ohm"), ("C", "F"), ("R1", "ohm"),
     ("R2", "ohm")),
    ("f", "D", "t"),
    "Wien con ganancia 3; 555 ideal",
    "arranque (ganancia real > 3) y rails en CI-9",
    "periodo recompuesto", "CA"))


def calc_oscilador(tipo: str, r: str | None = None, c: str | None = None,
                   r1: str | None = None, r2: str | None = None):
    """Wien (f, K = 3) o 555 astable (f, D) / monoestable (t)."""
    calc = CALC["CI-CALC-oscilador"]
    tp = tipo.strip().lower()
    tr = Traza()
    with con_precision():
        if tp == "wien":
            R = _q(r, "ohm", "R")
            C = _q(c, "F", "C")
            if min(R, C) <= 0:
                raise EntradaInvalida("R y C positivos")
            f = 1 / (2 * decimal_pi() * R * C)
            tr.anade("wien", "f = 1/(2πRC), K = 3",
                     despues=f"f = {f} Hz",
                     motivo="el puente se equilibra en fase a f0")
            out: dict = {"f": f, "K_arranque": Decimal(3)}
            per = 1 / f
        elif tp == "555-astable":
            R1 = _q(r1, "ohm", "R1")
            R2 = _q(r2, "ohm", "R2")
            C = _q(c, "F", "C")
            if min(R1, R2, C) <= 0:
                raise EntradaInvalida("R1, R2 y C positivos")
            f = Decimal("1.44") / ((R1 + 2 * R2) * C)
            d = (R1 + R2) / (R1 + 2 * R2)
            tr.anade("555", "f = 1.44/((R1+2R2)C)",
                     despues=f"f = {f} Hz, D = {d}",
                     motivo="el C oscila entre 1/3 y 2/3 de Vcc")
            out = {"f": f, "D": d}
            per = 1 / f
            # descomposición alta+baja (otra cuenta del mismo periodo)
            t_hi = Decimal("0.693") * (R1 + R2) * C
            t_lo = Decimal("0.693") * R2 * C
            ok555 = abs(t_hi + t_lo - per) <= per * Decimal("0.005")
        elif tp == "555-monoestable":
            R1 = _q(r1, "ohm", "R1")
            C = _q(c, "F", "C")
            if min(R1, C) <= 0:
                raise EntradaInvalida("R1 y C positivos")
            t_ = Decimal("1.1") * R1 * C
            tr.anade("555", "t = 1.1·R·C",
                     despues=f"t = {t_} s",
                     motivo="carga hasta 2/3 de Vcc")
            return _res(calc, "monoestable", {"t": t_},
                        f"R1={r1}, C={c}", tr, True,
                        "definición directa", "s")
        else:
            raise EntradaInvalida("tipo: wien, 555-astable o 555-monoestable")
        # segundo camino: del periodo sale la misma f (+ alta/baja en 555)
        ok = abs(1 / per - f) <= f * Decimal("1e-24")
        if tp == "555-astable":
            ok = ok and ok555
    return _res(calc, tp, out, f"{tipo}", tr, ok,
                "periodo recompuesto cuadra" if ok else "DIFIERE", "Hz")


# ---------------------------------------------------------------------------
# Schmitt (comparador con histéresis), inversor o no inversor
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-schmitt", "analogico", "Schmitt inversor o no inversor: umbrales e histéresis",
    (("R1", "ohm"), ("R2", "ohm"), ("Vsat", "V"), ("Vref", "V"), ("tipo", "inversor|no_inversor")),
    ("Vth", "Vtl", "H"),
    "inversor: R1 de V+ a Vref y R2 de la salida a V+ (la entrada en V−); "
    "no inversor: la entrada por R1 a V+, R2 de la salida a V+ y V− en Vref",
    "op-amp ideal sin retardo; salida ±Vsat",
    "ecuación del nodo V+ evaluada en cada umbral y a ambos lados (cambio de signo)",
    "CA"))


def calc_schmitt(r1: str, r2: str, vsat: str, vref: str = "0 V", tipo: str = "inversor"):
    """Umbrales Vth/Vtl e histéresis del Schmitt (§10.9).

    Inversor: ``V_TH = (R1·Vsat + R2·Vref)/(R1+R2)`` (con Vref = 0,
    ``±Vsat·R1/(R1+R2)``; el ejemplo del spec, 13 V, 10 kΩ y 47 kΩ, da
    ±2,28 V). No inversor: ``V_TH = Vref·(1 + R1/R2) ± Vsat·R1/R2``.
    (Hasta la ola 36 la ficha decía «no inversor» con la fórmula del
    inversor: la fórmula no cambia, se corrige el nombre y se añade el otro.)
    """
    calc = CALC["CI-CALC-schmitt"]
    R1 = _q(r1, "ohm", "R1")
    R2 = _q(r2, "ohm", "R2")
    Vsat = _q(vsat, "V", "Vsat")
    Vref = _q(vref, "V", "Vref")
    tp = tipo.strip().lower().replace("-", "_")
    if tp not in ("inversor", "no_inversor"):
        raise EntradaInvalida("tipo: inversor o no_inversor")
    if min(R1, R2) <= 0 or Vsat <= 0:
        raise EntradaInvalida("R1/R2/Vsat positivos")
    tr = Traza()
    with con_precision():
        if tp == "inversor":
            den = R1 + R2
            vth = (R1 * Vsat + R2 * Vref) / den
            vtl = (-R1 * Vsat + R2 * Vref) / den
        else:
            vth = Vref * (1 + R1 / R2) + Vsat * R1 / R2
            vtl = Vref * (1 + R1 / R2) - Vsat * R1 / R2
        h = vth - vtl
    tr.anade("schmitt", "conmuta cuando V+ cruza V−",
             despues=f"Vth = {vth} V, Vtl = {vtl} V, H = {h} V",
             motivo="la realimentación positiva mueve el umbral hacia el lado al que va la salida")

    def diferencia(vin, vo):
        """V+ − V− por la KCL del nodo V+ (escrita aparte de las fórmulas)."""
        if tp == "inversor":
            # R1 de V+ a Vref, R2 de V+ a la salida; la entrada en V−.
            v_mas = (Vref / R1 + vo / R2) / (1 / R1 + 1 / R2)
            return v_mas - vin
        v_mas = (vin / R1 + vo / R2) / (1 / R1 + 1 / R2)
        return v_mas - Vref
    with con_precision():
        eps = max(abs(h), Decimal(1)) * Decimal("1e-9")
        # Con la salida en el estado del que viene, el umbral anula V+ − V− y a
        # cada lado cambia el signo (en el sentido que hace conmutar).
        # Inversor: antes de cruzar Vth subiendo la salida está en +Vsat; no
        # inversor: en −Vsat (V+ estaba por debajo de Vref).
        sube = Vsat if tp == "inversor" else -Vsat
        baja = -sube
        ok = (abs(diferencia(vth, sube)) <= eps * Decimal("1e-20") + Decimal("1e-40")
              and abs(diferencia(vtl, baja)) <= eps * Decimal("1e-20") + Decimal("1e-40")
              and (diferencia(vth - eps, sube) > 0) != (diferencia(vth + eps, sube) > 0)
              and (diferencia(vtl - eps, baja) > 0) != (diferencia(vtl + eps, baja) > 0)
              and h > 0)
    return _res(calc, "divisor con memoria",
                {"Vth": vth, "Vtl": vtl, "H": h, "tipo": tp},
                f"R1={r1}, R2={r2}, Vsat={vsat}, {tp}", tr, ok,
                "la KCL del nodo V+ se anula en los dos umbrales y cambia de signo"
                if ok else "DIFIERE", "V")


# ---------------------------------------------------------------------------
# Espejo de corriente simple NPN
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-espejo", "analogico", "Espejo simple NPN",
    (("Iref", "A"), ("beta", "1"), ("VA", "V"), ("VCE", "V"), ("VBE", "V")),
    ("Iout", "error", "cambio_relativo", "Rout"),
    "transistores iguales, sin degeneración; con VBE (2026-12-10) el Early entra en la corriente: "
    "I_C ∝ (1 + V_CE/V_A), referencia en diodo con V_CE1 = V_BE",
    "activa en los dos (VCE > 0.2)", "Iout/Iref recompuesto",
    "CA"))


def calc_espejo(iref: str, beta: str = "100", va: str = "100 V",
                vce: str = "5 V", vbe: str | None = None):
    """Iout, error por base finita y Rout por Early.

    Sin ``vbe`` (comportamiento anterior) V_A solo da R_out. Con ``vbe`` (la V_CE del transistor de
    referencia, conectado en diodo) el efecto Early desplaza también la corriente:
    I_C2/I_C1 = ρ = (1 + V_CE/V_A)/(1 + V_BE/V_A) e I_ref = I_C1·(1 + (1 + ρ)/β), exacto con esas
    hipótesis. ``cambio_relativo`` = I_out/I_ref − 1, con signo."""
    calc = CALC["CI-CALC-espejo"]
    Iref = _q(iref, "A", "Iref")
    B = _num(beta, "beta")
    VA = _q(va, "V", "VA")
    VCE = _q(vce, "V", "VCE")
    if min(Iref, B, VA) <= 0 or VCE <= Decimal("0.2"):
        raise EntradaInvalida("Iref/beta/VA positivos, VCE > 0.2 (activa)")
    tr = Traza()
    VBE = _q(vbe, "V", "VBE") if vbe is not None else None
    if VBE is not None and VBE <= 0:
        raise EntradaInvalida("VBE > 0")
    with con_precision():
        rho = (1 + VCE / VA) / (1 + VBE / VA) if VBE is not None else Decimal(1)
        ic1 = Iref / (1 + (1 + rho) / B)
        iout = rho * ic1
        err = 1 - iout / Iref
        rout = VA / iout
    tr.anade("espejo", "las bases roban 2·IB a la referencia",
             despues=f"Iout = {iout} A (error {err}), Rout = {rout} Ω",
             motivo="sin degeneración el error es 2/β")
    if VBE is not None:
        tr.anade("early", "ρ = (1 + V_CE/V_A)/(1 + V_BE/V_A)", despues=f"ρ = {rho}",
                 motivo="la salida tiene más V_CE que la referencia en diodo: su corriente sube")
    with con_precision():
        # segundo camino: KCL en el nodo de referencia con las dos corrientes de base
        ok = abs(ic1 + ic1 / B + iout / B - Iref) <= Iref * Decimal("1e-24")
        if VBE is not None:
            ok = ok and abs(iout * (1 + VBE / VA) - ic1 * (1 + VCE / VA)) <= Iref * Decimal("1e-24")
    return _res(calc, "Iout = Iref/(1+2/β)" if VBE is None else "Iout = ρ·Iref/(1 + (1+ρ)/β)",
                {"Iout": iout, "error": err, "cambio_relativo": iout / Iref - 1, "Rout": rout},
                f"Iref={iref}, beta={beta}", tr, ok,
                "Iref recompuesta cuadra" if ok else "DIFIERE", "A/ohm")


# ---------------------------------------------------------------------------
# ADC/DAC: LSB, SQNR, ENOB y Nyquist
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-adc", "analogico", "ADC/DAC: LSB, SQNR, ENOB, Nyquist",
    (("N", "1"), ("Vfs", "V"), ("SINAD", "1"), ("fin", "Hz")),
    ("LSB", "SQNR", "ENOB", "fs_min"),
    "cuantizador ideal sin jitter ni INL",
    "fondo de cuantización dominante", "N recompuesto",
    "CA"))


def calc_adc(n: str | None = None, vfs: str = "5 V",
             sinad: str | None = None, fin: str | None = None,
             vin: str | None = None):
    """LSB, SQNR = 6.02N+1.76, ENOB, fs mínima de Nyquist y código digital opcional para Vin."""
    calc = CALC["CI-CALC-adc"]
    tr = Traza()
    out: dict = {}
    N = None
    if n is not None:
        N = Fraction(_base(_mag(n, "1", "N")))
        if N.denominator != 1 or not 1 <= N <= 64:
            raise EntradaInvalida("N entero ≥ 1 y ≤ 64")
        N = int(N)
        Vfs = _q(vfs, "V", "Vfs")
        if Vfs <= 0:
            raise EntradaInvalida("Vfs > 0")
        with con_precision():
            lsb = Vfs / (2 ** N)
            sqnr = Decimal("6.02") * N + Decimal("1.76")
        tr.anade("adc", f"LSB = Vfs/2^{N}; SQNR = 6.02N+1.76",
                 despues=f"LSB = {lsb} V, SQNR = {sqnr} dB",
                 motivo="el error ±½LSB manda el fondo")
        out.update({"LSB": lsb, "SQNR_dB": sqnr})
        if vin is not None:
            Vin = _q(vin, "V", "Vin")
            if Vin < 0 or Vin > Vfs:
                raise EntradaInvalida("Vin debe estar entre 0 y Vfs")
            max_code = (1 << N) - 1
            with con_precision():
                code = min(max_code, max(0, int((Vin / lsb).to_integral_value())))
            out["codigo"] = code
            out["codigo_hex"] = f"0x{code:X}"
            if N <= 32:
                out["codigo_bin"] = f"0b{code:0{N}b}"
            tr.anade("adc-codigo", f"código = round(Vin/LSB) acotado a [0, {max_code}]",
                     despues=f"código = {code} (0x{code:X})",
                     motivo="cuantificación uniforme unipolar")
    if sinad is not None:
        S = _num(sinad, "SINAD (dB)")
        if S <= 0:
            raise EntradaInvalida("SINAD > 0 dB")
        with con_precision():
            enob = (S - Decimal("1.76")) / Decimal("6.02")
        tr.anade("enob", "ENOB = (SINAD−1.76)/6.02",
                 despues=f"ENOB = {enob} bits",
                 motivo="bits que el ruido deja usar")
        out["ENOB"] = enob
    if fin is not None:
        Fin = _q(fin, "Hz", "fin")
        if Fin <= 0:
            raise EntradaInvalida("fin > 0")
        out["fs_min"] = 2 * Fin
        tr.anade("nyquist", "fs > 2·fin",
                 despues=f"fs mínima = {2 * Fin} Hz",
                 motivo="si no, el espectro se pliega")
    if not out:
        raise EntradaInvalida("N (para LSB/SQNR), SINAD o fin")
    # segundo camino: de SQNR sale el mismo N
    if N is not None:
        with con_precision():
            n2 = (out["SQNR_dB"] - Decimal("1.76")) / Decimal("6.02")
            ok = abs(n2 - N) <= Decimal("1e-9")
            det = f"N recompuesto = {n2}" if ok else "DIFIERE"
    else:
        ok, det = True, "definición directa"
    return _res(calc, "cuantización ideal", out,
                f"N={n}, Vfs={vfs}", tr, ok, det, "V/dB/Hz")


# ---------------------------------------------------------------------------
# Ruido: térmico, disparo y Friis en cascada
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-ruido", "analogico", "Ruido térmico y Friis",
    (("R", "ohm"), ("T", "K"), ("B", "Hz"), ("I", "A"),
     ("etapas", "1")),
    ("Vn", "In", "F", "NF"),
    "ancho equivalente de ruido, etapas desacopladas",
    "ruido blanco (sin 1/f: CI-9)", "Friis por pasos",
    "CA"))


def calc_ruido(r: str = "1k", t: str = "290 K", b: str = "1 MHz",
               i: str | None = None, etapas: str | None = None):
    """Tensión/corriente de ruido y figura de cascada (Friis)."""
    calc = CALC["CI-CALC-ruido"]
    R = _q(r, "ohm", "R")
    T = _q(t, "K", "T")
    B = _q(b, "Hz", "B")
    if min(R, T, B) <= 0:
        raise EntradaInvalida("R, T y B positivos")
    tr = Traza()
    out: dict = {}
    with con_precision():
        vn = (4 * Decimal("1.380649e-23") * T * R * B).sqrt()
        tr.anade("ruido", "Vn = √(4kTRB)",
                 despues=f"Vn = {vn} V en {B} Hz",
                 motivo="Johnson: la R grita con la temperatura")
        out["Vn"] = vn
    if i is not None:
        I = _q(i, "A", "I")
        if I < 0:
            raise EntradaInvalida("I ≥ 0")
        with con_precision():
            in_ = (2 * Decimal("1.602176634e-19") * I * B).sqrt()
        tr.anade("disparo", "In = √(2qIB)",
                 motivo="los electrones pasan de uno en uno")
        out["In"] = in_
    if etapas is not None:
        # "G1=10,F1=2;G2=10,F2=3" (F lineal, G lineal en potencia)
        f_tot, g_acum, pasos = Decimal(1), Decimal(1), []
        partes = [p.strip() for p in etapas.split(";") if p.strip()]
        if not partes:
            raise EntradaInvalida("etapas «G=..,F=..;...»")
        for p_ in partes:
            kv = dict(s.split("=") for s in p_.split(",") if "=" in s)
            try:
                g = _num(kv["G"].strip(), "G")
                ffl = _num(kv["F"].strip(), "F")
            except KeyError as exc:
                raise EntradaInvalida(
                    f"etapa {p_!r}: G y F lineales (falta {exc})") from None
            if g <= 0 or ffl < 1:
                raise EntradaInvalida("G > 0, F ≥ 1 (lineales)")
            f_tot = f_tot + (ffl - 1) / g_acum if pasos else ffl
            g_acum = g_acum * g
            pasos.append((g, ffl))
        with con_precision():
            from academic_core.domain.circuits.math.logarithm import (
                decimal_log10,
            )
            from academic_core.domain.circuits.math.trig import (
                make_context,
            )
            nf = 10 * decimal_log10(f_tot, make_context())
        tr.anade("friis", "F = F1+(F2−1)/G1+…",
                 despues=f"F = {f_tot} ({nf} dB)",
                 motivo="la primera etapa manda; el resto se divide")
        out.update({"F": f_tot, "NF_dB": nf})
        # segundo camino: Friis recompuesto en racionales exactos (otra
        # aritmética, otro código: pesca errores de cuenta, no de fórmula)
        with con_precision():
            gprev = Fraction(1, 1)
            alt = Fraction(0, 1)
            for g, ffl in pasos:
                gf = Fraction(g)
                ff = Fraction(ffl)
                alt = alt + (ff - 1) / gprev
                gprev = gprev * gf
            f_alt = Decimal(alt.numerator) / Decimal(alt.denominator) + 1
            ok = abs(f_alt - f_tot) <= max(f_tot, Decimal(1)) * Decimal(
                "1e-12")
            det = "Friis en racionales cuadra" if ok else "DIFIERE"
    else:
        # sin etapas: la identidad Vn² = 4kTRB es el segundo camino
        with con_precision():
            ok = abs(out["Vn"] * out["Vn"] - 4 * Decimal(
                "1.380649e-23") * T * R * B) <= (out["Vn"] * out["Vn"]) \
                * Decimal("1e-24") + Decimal("1e-40")
            det = "Vn² = 4kTRB cuadra" if ok else "DIFIERE"
    return _res(calc, "Johnson/Friis", out, f"R={r}, B={b}", tr, ok, det,
                "V/A/dB")


__all__ = ["calc_opamp_real", "calc_realimentacion", "calc_filtro_rc",
           "calc_sallen_key", "calc_orden_filtro", "calc_oscilador",
           "calc_schmitt", "calc_espejo", "calc_adc", "calc_ruido"]
