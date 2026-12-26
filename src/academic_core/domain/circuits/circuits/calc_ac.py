# SPDX-License-Identifier: MIT
"""CI-8 ola 2a (§14.2.1 AC): impedancia, fasores, potencia, resonancia,
trifásica, transformador ideal, código de colores, LC geométrica y
conversión Thevenin↔Norton.

Cada una calcula exacto (o Decimal-50 donde hay π) y ejecuta su segundo
camino de verdad: el MNA complejo de producción, muestreo temporal,
ida y vuelta polar↔rectangular por el módulo certificado `phasors`,
evaluación en puntos o doble derivación (línea/fase).
"""

from __future__ import annotations

import re
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.calculadoras import (
    CALC, Calculadora, _base, _mag, _res, registra,
)
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, Traza, con_precision,
)
from academic_core.domain.circuits.math.trig import (
    decimal_atan2, decimal_cos, decimal_pi, decimal_sin,
)
from academic_core.domain.circuits.units import Quantity


def _deg_a_rad(g: Decimal) -> Decimal:
    with con_precision():
        return g * decimal_pi() / Decimal(180)


def _rad_a_deg(r: Decimal) -> Decimal:
    with con_precision():
        return r * Decimal(180) / decimal_pi()


def _fase(texto: str) -> Decimal:
    """Fase en grados escrita como número (sin unidad: es un ángulo)."""
    return _qdec(Fraction(_base(_mag(texto, "1", "fase"))))


def _qdec(f: Fraction) -> Decimal:
    return Decimal(f.numerator) / Decimal(f.denominator)


# ---------------------------------------------------------------------------
# Z compleja a f dada, serie/paralelo, con el MNA complejo de segundo camino
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-impedancia", "ac", "Impedancia de R/L/C a f",
    (("elementos", "ohm"), ("conexion", "1"), ("f", "Hz")),
    ("Z_re", "Z_im", "Z_mod", "Z_fase", "Y_mod"),
    "régimen sinusoidal permanente, pico, e^+jωt",
    "R/L/C ideales sin tolerancia", "MNA complejo (fuente de prueba)",
    "AC"))


def _parse_elementos(elementos: str):
    """'R=1k;L=10m' → [('R', Fraction), ...]. Solo R, L, C."""
    und = {"R": "ohm", "L": "H", "C": "F"}
    out = []
    for parte in elementos.split(";"):
        parte = parte.strip()
        if not parte:
            continue
        if "=" not in parte:
            raise EntradaInvalida(
                f"elemento {parte!r}: TIPO=valor, p. ej. «R=1k;L=10m»")
        tipo, val = parte.split("=", 1)
        tipo = tipo.strip().upper()
        if tipo not in und:
            raise EntradaInvalida(
                f"elemento {tipo!r}: R, L o C (fuentes y resto, en CI-1)")
        out.append((tipo, Fraction(_base(_mag(val.strip(), und[tipo],
                                             f"el valor de {tipo}")))))
    if not out:
        raise EntradaInvalida("sin elementos no hay impedancia")
    return out


def calc_impedancia(elementos: str, conexion: str, f: str):
    """Z serie/paralelo a f, rectangular y polar, con admitancia."""
    from academic_core.domain.circuits.math.decimal_complex import (
        DecimalComplex,
    )
    calc = CALC["CI-CALC-impedancia"]
    els = _parse_elementos(elementos)
    con = conexion.strip().lower()
    if con not in ("serie", "paralelo"):
        raise EntradaInvalida("conexión: serie o paralelo")
    F = Fraction(_base(_mag(f, "Hz", "f")))
    if F <= 0:
        raise EntradaInvalida("f positiva")
    t = Traza()
    with con_precision():
        w = _qdec(F) * 2 * decimal_pi()
        zs = []
        for tipo, v in els:
            vd = _qdec(v)
            if tipo == "R":
                zs.append(DecimalComplex(vd, Decimal(0)))
            elif tipo == "L":
                zs.append(DecimalComplex(Decimal(0), w * vd))
            else:
                if vd == 0:
                    raise EntradaInvalida("C = 0 es un cortocircuito")
                zs.append(DecimalComplex(Decimal(0), -1 / (w * vd)))
        if con == "serie":
            z = sum(zs[1:], zs[0])
            formula = "Z = ΣZi"
        else:
            inv = sum((DecimalComplex(Decimal(1), Decimal(0)) / z
                       for z in zs), DecimalComplex(Decimal(0), Decimal(0)))
            z = DecimalComplex(Decimal(1), Decimal(0)) / inv
            formula = "1/Z = Σ1/Zi"
        mod = (z.re * z.re + z.im * z.im).sqrt()
        fase = _rad_a_deg(decimal_atan2(z.im, z.re))
        ymod = 1 / mod if mod != 0 else None
    t.anade("impedancia", f"{formula} a {f}",
            despues=f"Z = {z.re} + j·{z.im} Ω (|Z| = {mod})",
            motivo="R no gira, L adelanta 90°, C retrasa 90°")
    ok, det = _z_por_mna(els, con, F, mod, fase)
    return _res(calc, formula,
                {"Z_re": z.re, "Z_im": z.im, "Z_mod": mod,
                 "Z_fase_deg": fase, "Y_mod": ymod},
                f"{elementos} en {con} a {f}", t, ok, det, "ohm",
                conv=(("ac", "pico, e^+jωt"),))


def _z_por_mna(els, con: str, F: Fraction, mod: Decimal,
               fase: Decimal) -> tuple:
    """Monta la red, la mide con fuente de prueba y compara módulo y fase."""
    from academic_core.domain.circuits.ac.impedance import (
        PortDefinition, measure_port,
    )
    from academic_core.domain.circuits.ac.operating_point import (
        ACOperatingPoint,
    )
    from academic_core.domain.circuits.ac.problem import build_ac_problem
    from academic_core.domain.circuits.ac.solver import solve_ac
    from academic_core.domain.circuits.units import parse_unit
    und = {"R": "ohm", "L": "H", "C": "F"}
    try:
        c = Circuit("z-mna")
        if con == "serie":
            prev = "a"
            for i, (tipo, v) in enumerate(els):
                nxt = "0" if i == len(els) - 1 else f"m{i}"
                c.add(Component(f"{tipo}{i}", tipo,
                                Quantity(_qdec(v), parse_unit(und[tipo])),
                                {"1": prev, "2": nxt}))
                prev = nxt
        else:
            for i, (tipo, v) in enumerate(els):
                c.add(Component(f"{tipo}{i}", tipo,
                                Quantity(_qdec(v), parse_unit(und[tipo])),
                                {"1": "a", "2": "0"}))
        op = ACOperatingPoint.from_frequency(
            Quantity(_qdec(F), parse_unit("Hz")), "0")
        prob = build_ac_problem(c, op)
        sol = solve_ac(c, op.frequency)
        from academic_core.domain.circuits.ac.solution import ACStatus
        if sol.status != ACStatus.SOLVED:
            return False, f"AC no resuelve: {sol.status}"
        zm = measure_port(prob, sol, PortDefinition("a", "0"),
                          method="test")
        zv = zm.value
        re = Decimal(zv.re.numerator) / Decimal(zv.re.denominator) \
            if isinstance(zv.re, Fraction) else zv.re
        im = Decimal(zv.im.numerator) / Decimal(zv.im.denominator) \
            if isinstance(zv.im, Fraction) else zv.im
        with con_precision():
            mod_e = (re * re + im * im).sqrt()
            fase_e = _rad_a_deg(decimal_atan2(im, re))
        ok = abs(mod_e - mod) <= max(abs(mod), Decimal(1)) * Decimal("1e-9")
        ok = ok and abs(fase_e - fase) <= Decimal("1e-6")
    except Exception as exc:
        return False, f"MNA complejo no resuelve: {exc}"
    return ok, f"fuente de prueba: |Z| = {mod_e} (fórmula {mod})" \
        if ok else "DIFIERE del MNA"


# ---------------------------------------------------------------------------
# Fasores: suma/resta/producto/cociente con muestreo temporal de segundo camino
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-fasores", "ac", "Operaciones con fasores",
    (("op", "1"), ("A_mag", "V"), ("A_fase", "1"), ("B_mag", "V"),
     ("B_fase", "1")),
    ("mag", "fase", "rect_re", "rect_im"),
    "senoides de igual frecuencia, pico, e^+jωt",
    "misma frecuencia en los dos",
    "muestreo temporal (suma/resta) o polar certificado (×/÷)", "AC"))


def calc_fasores(op: str, a_mag: str, a_fase: str, b_mag: str,
                 b_fase: str):
    """Suma, resta, producto o cociente de dos fasores (fases en grados)."""
    from academic_core.domain.circuits.math.decimal_complex import (
        DecimalComplex,
    )
    calc = CALC["CI-CALC-fasores"]
    o = op.strip().lower()
    if o not in ("suma", "resta", "producto", "cociente"):
        raise EntradaInvalida("op: suma, resta, producto o cociente")
    ma = _qdec(Fraction(_base(_mag(a_mag, "V", "magnitud de A"))))
    mb = _qdec(Fraction(_base(_mag(b_mag, "V", "magnitud de B"))))
    if ma < 0 or mb < 0:
        raise EntradaInvalida("magnitudes positivas (el signo va en la fase)")
    fa, fb = _deg_a_rad(_fase(a_fase)), _deg_a_rad(_fase(b_fase))
    t = Traza()
    with con_precision():
        ar, ai = ma * decimal_cos(fa), ma * decimal_sin(fa)
        br, bi = mb * decimal_cos(fb), mb * decimal_sin(fb)
        if o == "suma":
            rr, ri, formula = ar + br, ai + bi, "suma en rectangular"
        elif o == "resta":
            rr, ri, formula = ar - br, ai - bi, "resta en rectangular"
        elif o == "producto":
            rr, ri = ar * br - ai * bi, ar * bi + ai * br
            formula = "|AB| = |A||B|, fases que se suman"
        else:
            if br == 0 and bi == 0:
                raise EntradaInvalida("cociente por fasor nulo")
            den = br * br + bi * bi
            rr, ri = (ar * br + ai * bi) / den, (ai * br - ar * bi) / den
            formula = "|A/B| = |A|/|B|, fases que se restan"
        mag = (rr * rr + ri * ri).sqrt()
        fase = _rad_a_deg(decimal_atan2(ri, rr))
    t.anade("fasor", formula, despues=f"{mag}∠{fase}°",
            motivo="rectangular para ±, polar para ×/÷")
    if o in ("suma", "resta"):
        ok, det = _fasor_por_muestreo(o, ma, fa, mb, fb, mag, fase)
    else:
        ok, det = _fasor_por_polar(ma, fa, mb, fb, o, mag, fase,
                                   DecimalComplex(rr, ri))
    return _res(calc, formula,
                {"mag": mag, "fase_deg": fase,
                 "rect_re": rr, "rect_im": ri},
                f"{a_mag}∠{a_fase}° {o} {b_mag}∠{b_fase}°", t, ok, det,
                "V", conv=(("ac", "pico, e^+jωt, misma f"),))


def _fasor_por_muestreo(o: str, ma, fa, mb, fb, mag,
                        fase) -> tuple:
    """Suma/resta las senoides en el tiempo y mide amplitud y fase por
    correlación (otra física, no otra cuenta)."""
    from academic_core.domain.circuits.math.trig import (
        decimal_pi, make_context,
    )
    try:
        with con_precision():
            ctx = make_context()
            dos_pi = 2 * decimal_pi()
            n = 512
            s = Decimal(1) if o == "suma" else Decimal(-1)
            xs = [ma * decimal_sin(dos_pi * Decimal(i) / Decimal(n) + fa,
                                   ctx)
                  + s * mb * decimal_sin(dos_pi * Decimal(i) / Decimal(n)
                                         + fb, ctx)
                  for i in range(n)]
            p = 2 * sum(x * decimal_sin(dos_pi * Decimal(i) / Decimal(n),
                                        ctx)
                        for i, x in enumerate(xs)) / n
            qq = 2 * sum(x * decimal_cos(dos_pi * Decimal(i) / Decimal(n),
                                         ctx)
                         for i, x in enumerate(xs)) / n
            m_num = (p * p + qq * qq).sqrt()
            f_num = _rad_a_deg(decimal_atan2(qq, p))
        ok = abs(m_num - mag) <= max(abs(mag), Decimal(1)) * Decimal("1e-6")
        ok = ok and abs(f_num - fase) <= Decimal("1e-3")
    except Exception as exc:
        return False, f"muestreo no corre: {exc}"
    return ok, f"512 muestras: {m_num}∠{f_num}°" if ok else "DIFIERE"


def _fasor_por_polar(ma, fa, mb, fb, o: str, mag, fase, z) -> tuple:
    """Módulo y fase por el módulo certificado `phasors` + identidades."""
    from academic_core.domain.circuits.ac import phasors
    try:
        with con_precision():
            m_num, f_num = phasors.to_polar(z)
            f_deg = _rad_a_deg(f_num)
            if o == "producto":
                ident = abs(m_num - ma * mb) <= ma * mb * Decimal("1e-12")
                det0 = "|AB| = |A||B|"
            else:
                ident = abs(m_num * mb - ma) <= ma * Decimal("1e-12") \
                    if mb != 0 else m_num == 0
                det0 = "|A/B|·|B| = |A|"
        ok = ident and abs(m_num - mag) <= max(abs(mag), Decimal(1)) \
            * Decimal("1e-12") and abs(f_deg - fase) <= Decimal("1e-9")
    except Exception as exc:
        return False, f"polar no corre: {exc}"
    return ok, f"{det0} por camino certificado" if ok else "DIFIERE"


# ---------------------------------------------------------------------------
# Potencia en AC con corrección del factor de potencia
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-potencia-ac", "ac", "Potencia P/Q/S y corrección de fp",
    (("Vrms", "V"), ("Irms", "A"), ("phi", "1"), ("f", "Hz"),
     ("fp_obj", "1")),
    ("P", "Q", "S", "fp", "C"),
    "senoides, phi = adelanto de V sobre I, pico→eficaz con √2",
    "carga lineal en régimen permanente",
    "potencia compleja + fp recalculado con C", "AC"))


def calc_potencia_ac(vrms: str, irms: str | None = None, phi: str | None = None, f: str | None = None,
                     fp_obj: str | None = None, p: str | None = None, fp: str | None = None):
    """P, Q, S, I, fp (adelanto/retardo) y C para corregir el fp. La carga se da por I o por P, y por φ o por su fp (en retardo)."""
    calc = CALC["CI-CALC-potencia-ac"]
    V = _qdec(Fraction(_base(_mag(vrms, "V", "Vrms"))))
    if (irms is None) == (p is None):
        raise EntradaInvalida("la carga se da por su corriente o por su potencia, una de las dos")
    if (phi is None) == (fp is None):
        raise EntradaInvalida("el desfase se da por φ o por el factor de potencia, uno de los dos")
    t = Traza()
    with con_precision():
        if fp is not None:
            c = _qdec(Fraction(_base(_mag(fp, "1", "factor de potencia"))))
            if not 0 < c <= 1:
                raise EntradaInvalida("el factor de potencia va entre 0 y 1")
            s = (1 - c * c).sqrt()
            ph = decimal_atan2(s, c)
        else:
            ph = _deg_a_rad(_fase(phi))
            c, s = decimal_cos(ph), decimal_sin(ph)
        if p is not None:
            activa = _qdec(Fraction(_base(_mag(p, "W", "P"))))
            if V <= 0 or activa <= 0 or c <= 0:
                raise EntradaInvalida("Vrms > 0, P > 0 y |φ| < 90°")
            I = activa / (V * c)
            t.anade("corriente", "I = P/(V·cosφ)", despues=f"I = {I} A", motivo="solo la parte en fase con V da potencia activa")
        else:
            I = _qdec(Fraction(_base(_mag(irms, "A", "Irms"))))
        if V <= 0 or I < 0:
            raise EntradaInvalida("Vrms > 0, Irms ≥ 0")
        P, Q, S = V * I * c, V * I * s, V * I
        cosfi = abs(c)
        car = "adelanto (capacitiva)" if s < 0 else \
            "retardo (inductiva)" if s > 0 else "resistiva pura"
    t.anade("potencia", "P = VI·cosφ, Q = VI·sinφ",
            despues=f"P = {P} W, Q = {Q} var, S = {S} VA, fp = {cosfi} "
                    f"en {car}",
            motivo="el signo de Q dice quién adelanta a quién")
    out = {"P": P, "Q": Q, "S": S, "fp": cosfi, "I": I}
    if fp_obj is not None:
        if f is None:
            raise EntradaInvalida("corregir el fp necesita f")
        F = Fraction(_base(_mag(f, "Hz", "f")))
        fo = _qdec(Fraction(_base(_mag(fp_obj, "1", "fp objetivo"))))
        if not 0 < fo <= 1:
            raise EntradaInvalida("fp objetivo entre 0 y 1")
        if s <= 0:
            raise EntradaInvalida(
                "ya es capacitiva o resistiva: el condensador no corrige")
        with con_precision():
            w = _qdec(F) * 2 * decimal_pi()
            # tan por sin/cos: el motor no trae tangente decimal
            t1, t2 = s / c, (1 - fo * fo).sqrt() / fo
            C = P * (t1 - t2) / (w * V * V)
            # comprobación funcional: con C, Q' lleva al objetivo
            q2 = Q - V * V * w * C
            fp2 = P / (P * P + q2 * q2).sqrt() if P != 0 else fo
        if C <= 0:
            raise EntradaInvalida("con ese objetivo no hace falta C")
        t.anade("correccion", "C = P(tanφ₁−tanφ₂)/(ωV²)",
                despues=f"C = {C} F; fp recalculado = {fp2}",
                motivo="el C aporta −V²ωC de reactiva")
        out["C"] = C
        ok_c = abs(fp2 - fo) <= Decimal("1e-9")
    else:
        ok_c = True
    ok, det = _potencia_por_compleja(V, I, ph, P, Q, S)
    return _res(calc, "S = P + jQ",
                out, f"{vrms}, {irms or p}, " + (f"φ = {phi}" if fp is None else f"fp = {fp}"), t,
                ok and ok_c, det if ok else det, "W/var/VA",
                conv=(("ac", "eficaz, phi = adelanto de V sobre I"),))


def _potencia_por_compleja(V, I, ph, P, Q, S) -> tuple:
    """S por vía compleja (VI*/2 en pico) + identidad P²+Q²=S²."""
    from academic_core.domain.circuits.ac import phasors
    from academic_core.domain.circuits.math.decimal_complex import (
        DecimalComplex,
    )
    try:
        with con_precision():
            sq2 = Decimal(2).sqrt()
            vv = DecimalComplex(V * sq2 * decimal_cos(ph),
                                V * sq2 * decimal_sin(ph))
            ii = DecimalComplex(I * sq2, Decimal(0))
            ss = vv * ii.conjugate() / DecimalComplex(Decimal(2),
                                                      Decimal(0))
            m_num, _f = phasors.to_polar(ss)
            ok = abs(ss.re - P) <= max(abs(P), Decimal(1)) * Decimal("1e-12")
            ok = ok and abs(ss.im - Q) <= max(abs(Q), Decimal(1)) \
                * Decimal("1e-12")
            ok = ok and abs(m_num - S) <= max(abs(S), Decimal(1)) \
                * Decimal("1e-12")
    except Exception as exc:
        return False, f"compleja no corre: {exc}"
    return ok, "S = VI*/2 coincide por vía compleja" if ok else "DIFIERE"


# ---------------------------------------------------------------------------
# Resonancia serie/paralelo con evaluación en puntos
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-resonancia", "ac", "Resonancia serie y paralelo",
    (("topo", "1"), ("R", "ohm"), ("L", "H"), ("C", "F")),
    ("f0", "Q", "BW", "f1", "f2", "sobretension"),
    "lineal sin tolerancia",
    "circuito serie o paralelo ideal",
    "|Z| evaluada en f0, f1 y f2 (R y R√2, o R/√2)", "AC"))


def calc_resonancia(topo: str, r: str | None = None, l: str = "", c: str = ""):
    """f0, Q, BW, f1/f2 y sobretensión en L (serie) o corriente (paralelo). Sin ``r``, solo f0."""
    calc = CALC["CI-CALC-resonancia"]
    tp = topo.strip().lower()
    if tp not in ("serie", "paralelo"):
        raise EntradaInvalida("topología: serie o paralelo")
    if not l or not c:
        raise EntradaInvalida("faltan L o C")
    R = _qdec(Fraction(_base(_mag(r, "ohm", "R")))) if r is not None else None
    L = _qdec(Fraction(_base(_mag(l, "H", "L"))))
    C = _qdec(Fraction(_base(_mag(c, "F", "C"))))
    if min(L, C) <= 0 or R is not None and R <= 0:
        raise EntradaInvalida("R, L y C positivos")
    t = Traza()
    with con_precision():
        w0 = 1 / (L * C).sqrt()
        f0 = w0 / (2 * decimal_pi())
        if R is None:
            xl, xc = 2 * decimal_pi() * f0 * L, 1 / (2 * decimal_pi() * f0 * C)
            t.anade("resonancia", "f0 = 1/(2π√LC)", despues=f"f0 = {f0} Hz", motivo="se anulan las reactancias; Q y el ancho de banda piden R")
            return _res(calc, "f0 = 1/(2π√LC)", {"f0": f0}, f"{topo} L={l}, C={c}", t, abs(xl - xc) <= xl * Decimal("1e-12"),
                        f"a f0, ωL = {xl} Ω y 1/(ωC) = {xc} Ω", "Hz", conv=(("ac", "pico, e^+jωt"),))
        q = (w0 * L / R) if tp == "serie" else (R / (w0 * L))
        bw = f0 / q
        # las exactas: |X| = R en serie (|B| = 1/R en paralelo); f1·f2 = f0² y f2 − f1 = BW con cualquier Q
        lado = (1 + 1 / (4 * q * q)).sqrt()
        f1, f2 = f0 * (lado - 1 / (2 * q)), f0 * (lado + 1 / (2 * q))
    t.anade("resonancia", "f0 = 1/(2π√LC)" + (
        "; Q = ω0L/R (serie)" if tp == "serie" else "; Q = R/(ω0L)"),
        despues=f"f0 = {f0} Hz, Q = {q}, BW = {bw} Hz",
        motivo="se anulan las reactancias" + (
            "; a f0 toda la fuente cae en R" if tp == "serie"
            else "; a f0 la corriente se queda en el tanque"))
    ok, det = _resonancia_por_puntos(tp, R, L, C, f0, f1, f2)
    return _res(calc, "f0 = 1/(2π√LC)",
                {"f0": f0, "Q": q, "BW": bw, "f1": f1, "f2": f2,
                 "sobretension": q},
                f"{topo} R={r}, L={l}, C={c}", t, ok, det, "Hz",
                conv=(("ac", "pico, e^+jωt"),),
                validez="f1 y f2 exactas a −3 dB, con cualquier Q")


def _resonancia_por_puntos(tp: str, R, L, C, f0, f1, f2) -> tuple:
    """En f0 |Z| = R; en f1 y f2 |Z| = R√2 (serie) o R/√2 (paralelo)."""
    try:
        with con_precision():
            pi = decimal_pi()
            tol = Decimal("1e-12")

            def x(f):                                # |Z| en serie, |Y| en paralelo
                w = 2 * pi * f
                return (R * R + (w * L - 1 / (w * C)) ** 2).sqrt() if tp == "serie" else ((1 / R) ** 2 + (w * C - 1 / (w * L)) ** 2).sqrt()
            centro = R if tp == "serie" else 1 / R
            z0, z1, z2 = x(f0), x(f1), x(f2)
            ok = abs(z0 - centro) <= centro * tol and all(abs(z - centro * Decimal(2).sqrt()) <= centro * tol for z in (z1, z2))
            det0 = (f"|Z(f0)| = {z0} = R; |Z(f1)| = |Z(f2)| = {z1} = R√2" if tp == "serie"
                    else f"|Z(f0)| = {1 / z0} = R; |Z(f1)| = |Z(f2)| = {1 / z1} = R/√2")
    except Exception as exc:
        return False, f"evaluación no corre: {exc}"
    return ok, det0 if ok else "DIFIERE en los puntos"


# ---------------------------------------------------------------------------
# Trifásica por doble derivación línea/fase
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-trifasica", "ac", "Trifásica estrella/triángulo",
    (("conexion", "1"), ("Vlinea", "V"), ("Ilinea", "A"), ("fp", "1")),
    ("Vfase", "Ifase", "P", "Q", "S"),
    "sistema equilibrado directo, senoides",
    "equilibrada (las tres fases iguales)",
    "potencia por línea y por fase", "AC"))


def calc_trifasica(conexion: str, vlinea: str, ilinea: str, fp: str):
    """Tensiones/corrientes de fase y P/Q/S por las dos vías."""
    calc = CALC["CI-CALC-trifasica"]
    cx = conexion.strip().lower()
    if cx not in ("estrella", "triangulo", "triángulo"):
        raise EntradaInvalida("conexión: estrella o triángulo")
    Vl = _qdec(Fraction(_base(_mag(vlinea, "V", "tensión de línea"))))
    Il = _qdec(Fraction(_base(_mag(ilinea, "A", "corriente de línea"))))
    fpv = _qdec(Fraction(_base(_mag(fp, "1", "fp"))))
    if Vl <= 0 or Il < 0 or not 0 < fpv <= 1:
        raise EntradaInvalida("Vl > 0, Il ≥ 0, 0 < fp ≤ 1")
    t = Traza()
    with con_precision():
        sq3 = Decimal(3).sqrt()
        if cx == "estrella":
            vf, iff = Vl / sq3, Il
            t.anade("trifasica", "estrella: Vf = Vl/√3, If = Il",
                    motivo="el neutro parte la línea en √3")
        else:
            vf, iff = Vl, Il / sq3
            t.anade("trifasica", "triángulo: Vf = Vl, If = Il/√3",
                    motivo="la fase cuelga entre líneas")
        # vía línea contra vía fase: dos derivaciones del mismo P
        p_lin = sq3 * Vl * Il * fpv
        p_fas = 3 * vf * iff * fpv
        ok = abs(p_lin - p_fas) <= max(abs(p_lin), Decimal(1)) * Decimal(
            "1e-12")
        s = sq3 * Vl * Il
        qq = (s * s - p_lin * p_lin).sqrt() if s >= p_lin else Decimal(0)
    return _res(calc, "P = √3·Vl·Il·fp = 3·Vf·If·fp",
                {"Vfase": vf, "Ifase": iff, "P": p_lin, "Q": qq, "S": s},
                f"{conexion} {vlinea}, {ilinea}, fp {fp}", t, ok,
                f"línea ({p_lin}) = fase ({p_fas})" if ok else "DIFIERE",
                "V/A/W", conv=(("ac", "equilibrado directo"),))


# ---------------------------------------------------------------------------
# Transformador ideal con medida en primario
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-trafo", "ac", "Transformador ideal y reflejo",
    (("n", "1"), ("V1", "V"), ("RL", "ohm")),
    ("V2", "Zvista", "I2", "I1", "P"),
    "ideal sin pérdidas ni dispersión, carga resistiva",
    "acoplo perfecto, régimen permanente",
    "puerto medido con fuente de prueba", "AC"))


def calc_transformador(n: str, v1: str, rl: str):
    """V2 = V1/n, Z vista = n²·RL y las dos corrientes, con medida en el primario."""
    calc = CALC["CI-CALC-trafo"]
    nn = Fraction(_base(_mag(n, "1", "relación n")))
    V1 = _qdec(Fraction(_base(_mag(v1, "V", "V1"))))
    RL = _qdec(Fraction(_base(_mag(rl, "ohm", "RL"))))
    if nn <= 0 or V1 <= 0 or RL <= 0:
        raise EntradaInvalida("n, V1 y RL positivos")
    t = Traza()
    nd = Decimal(nn.numerator) / Decimal(nn.denominator)
    v2 = V1 / nd
    zvista = nd * nd * RL
    t.anade("trafo", "V2 = V1/n; Zvista = n²·RL",
            despues=f"V2 = {v2} V, Zvista = {zvista} Ω",
            motivo="el flujo común fija voltios por espira")
    i2 = v2 / RL
    i1 = i2 / nd
    t.anade("corrientes", "I2 = V2/RL; I1 = I2/n",
            despues=f"I2 = {i2} A, I1 = {i1} A",
            motivo="sin pérdidas, V1·I1 = V2·I2")
    ok, det = _trafo_por_mna(nn, RL, zvista)
    return _res(calc, "V2 = V1/n; Zvista = n²·RL",
                {"V2": v2, "Zvista": zvista, "I2": i2, "I1": i1, "P": v2 * i2},
                f"n={n}, V1={v1}, RL={rl}", t, ok, det, "V/ohm",
                conv=(("ac", "ideal, pico, e^+jωt"),))


def _trafo_por_mna(nn: Fraction, RL: Decimal, zvista: Decimal) -> tuple:
    """Primario medido con fuente de prueba contra n²·RL."""
    from academic_core.domain.circuits.ac.impedance import (
        PortDefinition, measure_port,
    )
    from academic_core.domain.circuits.ac.operating_point import (
        ACOperatingPoint,
    )
    from academic_core.domain.circuits.ac.problem import build_ac_problem
    from academic_core.domain.circuits.ac.solution import ACStatus
    from academic_core.domain.circuits.ac.solver import solve_ac
    from academic_core.domain.circuits.units import parse_unit
    try:
        c = Circuit("trafo-mna")
        # el motor define n como N2/N1 (Zvista = R/n²); la ficha usa el
        # convenio de libro n = N1/N2, así que se pasa 1/n
        c.add(Component("T1", "T",
                        Quantity(Decimal(nn.denominator) / Decimal(
                            nn.numerator), parse_unit("1")),
                        {"1": "a", "2": "0", "3": "b", "4": "0"}))
        c.add(Component("R1", "R", Quantity(RL, parse_unit("ohm")),
                        {"1": "b", "2": "0"}))
        op = ACOperatingPoint.from_frequency(
            Quantity(Decimal(1000), parse_unit("Hz")), "0")
        prob = build_ac_problem(c, op)
        sol = solve_ac(c, op.frequency)
        if sol.status != ACStatus.SOLVED:
            return False, f"AC no resuelve: {sol.status}"
        zm = measure_port(prob, sol, PortDefinition("a", "0"),
                          method="test")
        zv = zm.value
        re = Decimal(zv.re.numerator) / Decimal(zv.re.denominator) \
            if isinstance(zv.re, Fraction) else zv.re
        ok = abs(re - zvista) <= max(abs(zvista), Decimal(1)) * Decimal(
            "1e-6")
    except Exception as exc:
        return False, f"MNA complejo no resuelve: {exc}"
    return ok, f"primario: {re} Ω (fórmula {zvista})" if ok else "DIFIERE"


# ---------------------------------------------------------------------------
# Código de colores ↔ valor (ida y vuelta)
# ---------------------------------------------------------------------------

_DIGITO = {"negro": 0, "marrón": 1, "marron": 1, "rojo": 2, "naranja": 3,
           "amarillo": 4, "verde": 5, "azul": 6, "violeta": 7, "gris": 8,
           "blanco": 9}
_MULT = {"negro": 1, "marrón": 10, "marron": 10, "rojo": 100,
         "naranja": 1000, "amarillo": 10000, "verde": 100000,
         "azul": 1000000, "violeta": 10000000, "gris": 100000000,
         "blanco": 1000000000, "dorado": Decimal("0.1"),
         "oro": Decimal("0.1"),
         "plateado": Decimal("0.01"), "plata": Decimal("0.01")}
_TOL = {"marrón": "1 %", "marron": "1 %", "rojo": "2 %", "verde": "0.5 %",
        "azul": "0.25 %", "violeta": "0.1 %", "gris": "0.05 %",
        "dorado": "5 %", "oro": "5 %", "plateado": "10 %", "plata": "10 %",
        "ninguno": "20 %", "ninguna": "20 %"}
_TEMPCO = {"negro": "250 ppm/K", "marrón": "100 ppm/K",
           "marron": "100 ppm/K", "rojo": "50 ppm/K",
           "naranja": "15 ppm/K", "amarillo": "25 ppm/K",
           "verde": "20 ppm/K", "azul": "10 ppm/K",
           "violeta": "5 ppm/K", "blanco": "1 ppm/K"}
_COLOR_DE_DIGITO = {v: k for k, v in _DIGITO.items()
                      if k != "marron"}
_COLOR_DE_DIGITO[1] = "marrón"

#: otras maneras de decirlos, además del femenino («roja», «amarilla»)
_OTRO_NOMBRE = {"cafe": "marrón", "café": "marrón", "morado": "violeta", "lila": "violeta"}


def color_de_banda(palabra: str) -> str | None:
    """El color de banda que nombra una palabra suelta («roja» → «rojo»), o ``None`` si no es ninguno."""
    p = palabra.strip().lower()
    for uno in (p, p[:-1] + "o" if p.endswith("a") else p):
        uno = _OTRO_NOMBRE.get(uno, uno)
        if uno in _MULT:
            return "marrón" if uno == "marron" else uno
    return None


registra(Calculadora(
    "CI-CALC-colores", "unidades", "Código de colores de resistencias",
    (("bandas", "1"), ("valor", "ohm"), ("cifras", "1")),
    ("valor", "bandas", "tolerancia"),
    "IEC 60062, 4/5/6 bandas",
    "resistencia de carbón/película con bandas",
    "ida y vuelta (bandas↔valor)", "CCE"))


def calc_colores(bandas: str | None = None, valor: str | None = None,
                 cifras: str = "4"):
    """4, 5 y 6 bandas ↔ valor con tolerancia y tempco."""
    calc = CALC["CI-CALC-colores"]
    nc = cifras.strip()
    if nc not in ("4", "5"):
        raise EntradaInvalida("cifras: 4 o 5 (la 6.ª banda es el tempco)")
    n = int(nc)
    t = Traza()
    if bandas is not None and valor is not None:
        raise EntradaInvalida("bandas o valor, no las dos")
    if bandas is not None:
        cols = [color_de_banda(c) or c for c in bandas.replace(";", " ").replace(",", " ").lower().split()]
        # n cifras: n−1 dígitos + multiplicador + tolerancia (+ tempco).
        # La tolerancia siempre va en cols[n−1]; el tempco, si lo hay, en
        # cols[n] (4 bandas: tol; 5 bandas: tol + tempco).
        if len(cols) == n:
            tempco = None
        elif len(cols) == n + 1:
            tempco = _TEMPCO.get(cols[n], None)
            if tempco is None:
                raise EntradaInvalida(
                    f"banda {cols[n]!r} no es tempco conocido")
        else:
            raise EntradaInvalida(
                f"con {n} bandas: {n - 1} de valor y la de tolerancia"
                f" (o {n + 1} con la de temperatura); hay {len(cols)}")
        digs = cols[:n - 2]
        try:
            mant = 0
            for d in digs:
                mant = mant * 10 + _DIGITO[d]
            mult = _MULT[cols[n - 2]]
        except KeyError as exc:
            raise EntradaInvalida(f"color {exc} no es de dígito/multiplicador")
        try:
            tol = _TOL[cols[n - 1]]
        except KeyError:
            raise EntradaInvalida(
                f"banda {cols[n - 1]!r} no es tolerancia conocida")
        nominal = Decimal(mant) * (Decimal(mult) if isinstance(
            mult, Decimal) else Decimal(mult))
        t.anade("colores", "dígitos × multiplicador",
                despues=f"{nominal} Ω ±{tol}" + (
                    f" {tempco}" if tempco else ""),
                motivo="IEC 60062: el orden es el valor")
        # vuelta: del nominal a bandas y de vuelta al nominal
        cols_vuelta = _a_bandas(nominal, n)
        ok = _de_bandas(cols_vuelta, n)[0] == nominal
        det = f"vuelta {cols_vuelta} cuadra" if ok else "la vuelta DIFIERE"
        return _res(calc, "bandas→valor",
                    {"valor_ohm": nominal, "tolerancia": tol,
                     "tempco": tempco}, bandas, t, ok, det, "ohm")
    if valor is None:
        raise EntradaInvalida("bandas («marrón,negro,rojo,oro») o valor "
                              "(«4k7»)")
    q = _base(_mag(valor, "ohm", "el valor"))
    if q <= 0:
        raise EntradaInvalida("valor positivo")
    nominal = Decimal(q)
    cols = _a_bandas(nominal, n)
    num, _tol, _tmp = _de_bandas(cols, n)
    # el código de colores nunca va solo: siempre con su valor (§17.7, CI-16 A11)
    t.anade("colores", "valor→bandas normalizadas",
            despues=f"{', '.join(cols)} = {num} Ω",
            motivo="mantisa de n−2 dígitos + multiplicador de década")
    err = abs(num - nominal) / nominal
    # segundo camino: exhaustivo confirma que estas bandas son las más
    # cercanas al valor pedido (mismo patrón que la serie E)
    mejor = _mejor_bandas(nominal, n)
    ok = mejor == num
    return _res(calc, "valor→bandas",
                {"bandas": cols, "valor_bandas_ohm": num,
                 "error_rel": err}, valor, t, ok,
                f"exhaustivo confirma {mejor} Ω" if ok
                else "la búsqueda DIFIERE", "ohm")


def _de_bandas(cols: list, n: int):
    mant = 0
    for d in cols[:n - 2]:
        mant = mant * 10 + _DIGITO[d]
    mult = _MULT[cols[n - 2]]
    nominal = Decimal(mant) * (Decimal(mult) if isinstance(mult, Decimal)
                               else Decimal(mult))
    return nominal, None, None


def _mejor_bandas(nominal: Decimal, n: int) -> Decimal:
    """Barrido exhaustivo del nominal representable más cercano."""
    with con_precision():
        exp0 = int(nominal.log10().to_integral_value(rounding="ROUND_FLOOR"))
        mejor, mejor_d = None, None
        for e in range(exp0 - 3, exp0 + 4):
            for mant in range(10 ** (n - 3), 10 ** (n - 2)):
                cand = Decimal(mant) * (Decimal(10) ** (e - (n - 3)))
                d = abs(cand - nominal)
                if mejor_d is None or d < mejor_d:
                    mejor, mejor_d = cand, d
        return mejor


def _a_bandas(nominal: Decimal, n: int) -> list:
    """Nominal a bandas con mantisa de n−2 dígitos (la más cercana)."""
    with con_precision():
        if nominal <= 0:
            raise EntradaInvalida("valor positivo")
        exp = int(nominal.log10().to_integral_value(rounding="ROUND_FLOOR"))
        mant = int((nominal / (Decimal(10) ** (exp - (n - 3)))).to_integral_value(
            rounding="ROUND_HALF_UP"))
        if mant >= 10 ** (n - 2):
            mant //= 10
            exp += 1
        mult_exp = exp - (n - 3)
        digs = [(mant // (10 ** k)) % 10 for k in range(n - 3, -1, -1)]
        cols = [_COLOR_DE_DIGITO[d] for d in digs]
        mult_inv = {1: "negro", 10: "marrón", 100: "rojo", 1000: "naranja",
                    10000: "amarillo", 100000: "verde", 1000000: "azul",
                    10000000: "violeta", 100000000: "gris",
                    1000000000: "blanco"}
        if mult_exp >= 0:
            if 10 ** mult_exp not in mult_inv:
                raise EntradaInvalida(
                    "valor fuera del código de colores (×10^%d)" % mult_exp)
            cols.append(mult_inv[10 ** mult_exp])
        elif mult_exp in (-1, -2):
            cols.append({-1: "dorado", -2: "plateado"}[mult_exp])
        else:
            raise EntradaInvalida(
                "valor fuera del código de colores (×10^%d)" % mult_exp)
        return cols


# ---------------------------------------------------------------------------
# LC geométrica: placas, solenoide y mutua (ida y vuelta)
# ---------------------------------------------------------------------------

EPS0 = Decimal("8.8541878128e-12")

registra(Calculadora(
    "CI-CALC-lc-geo", "dc", "C de placas, L de solenoide y M",
    (("tipo", "1"), ("A", "1"), ("d", "1"), ("N", "1"), ("l", "1"),
     ("k", "1"), ("L1", "1"), ("L2", "1"), ("er", "1"), ("ur", "1")),
    ("C", "L", "M"),
    "un número solo va en SI: m² y m",
    "geometría ideal, sin bordes ni saturación",
    "energía del campo", "CCE"))

_SOLO_NUMERO = re.compile(r"[-+]?[\d.,]+(?:[eE][-+]?\d+)?")


def calc_lc_geo(tipo: str, A: str | None = None, d: str | None = None,
                N: str | None = None, l: str | None = None,
                k: str | None = None, L1: str | None = None,
                L2: str | None = None, er: str = "1", ur: str = "1"):
    """C = ε₀ε_rA/d, L = μ₀μ_rN²A/ℓ, M = k√(L1·L2). Un número solo va en SI (m², m); también «2 cm2» o «0.1 mm»."""
    from academic_core.domain.circuits.circuits.semiconductores import _leer
    calc = CALC["CI-CALC-lc-geo"]
    tp = tipo.strip().lower()
    t = Traza()

    def num(txt, que):
        return _qdec(Fraction(_base(_mag(txt, "1", que))))

    def medida(txt, clase, que):
        if txt is None:
            raise EntradaInvalida(f"falta {que}")
        return _leer(f"{txt} m2" if clase == "area" and _SOLO_NUMERO.fullmatch(str(txt).strip()) else
                     f"{txt} m" if _SOLO_NUMERO.fullmatch(str(txt).strip()) else txt, clase, que)

    with con_precision():
        mu0 = 4 * decimal_pi() * Decimal("1e-7")
        if tp in ("placas", "condensador"):
            a, dd, eps = medida(A, "area", "el área"), medida(d, "longitud", "la distancia"), num(er, "ε_r")
            if a <= 0 or dd <= 0 or eps < 1:
                raise EntradaInvalida("A y d positivos, y ε_r ≥ 1")
            c = EPS0 * eps * a / dd
            t.anade("placas", "C = ε₀·ε_r·A/d", despues=f"C = {c} F",
                    motivo="campo uniforme entre placas (sin bordes)")
            # por la energía: ½·C·V² = ½·ε·E²·volumen, con V = 1 V
            energia = EPS0 * eps * (1 / dd) ** 2 / 2 * (a * dd)
            return _res(calc, "C = ε₀·ε_r·A/d", {"C": c}, f"A={A}, d={d}, er={er}", t,
                        abs(2 * energia - c) <= c * Decimal("1e-30"),
                        "la energía del campo entre las placas, ½·ε·E²·A·d, es ½·C·V²", "F",
                        validez="placas mucho más anchas que su separación: sin efectos de borde")
        if tp in ("solenoide", "bobina"):
            a, ll, mu = medida(A, "area", "el área"), medida(l, "longitud", "la longitud"), num(ur, "μ_r")
            nn = num(N, "espiras")
            if min(a, ll) <= 0 or nn <= 0 or mu <= 0:
                raise EntradaInvalida("A, ℓ, N y μ_r positivos")
            ind = mu0 * mu * nn * nn * a / ll
            t.anade("solenoide", "L = μ₀·μ_r·N²·A/ℓ", despues=f"L = {ind} H",
                    motivo="flujo N·B·A con B = μ₀μ_rNI/ℓ")
            campo = mu0 * mu * nn / ll                        # B con 1 A
            energia = campo * campo / (2 * mu0 * mu) * (a * ll)
            return _res(calc, "L = μ₀·μ_r·N²·A/ℓ", {"L": ind},
                        f"N={N}, A={A}, l={l}, ur={ur}", t,
                        abs(2 * energia - ind) <= ind * Decimal("1e-30"),
                        "la energía del campo dentro, B²/(2μ)·A·ℓ, es ½·L·I²", "H",
                        validez="solenoide mucho más largo que ancho; sin saturación ni dispersión")
        if tp in ("mutua", "acoplo"):
            kk = num(k, "k")
            l1 = _qdec(Fraction(_base(_mag(L1, "H", "L1"))))
            l2 = _qdec(Fraction(_base(_mag(L2, "H", "L2"))))
            if not 0 <= kk <= 1 or min(l1, l2) <= 0:
                raise EntradaInvalida("0 ≤ k ≤ 1, L1 y L2 positivas (SI)")
            m = kk * (l1 * l2).sqrt()
            t.anade("mutua", "M = k√(L1·L2)", despues=f"M = {m} H",
                    motivo="k mide el flujo compartido")
            return _res(calc, "M = k√(L1·L2)", {"M": m},
                        f"k={k}, L1={L1}, L2={L2}", t,
                        abs((m * m) - kk * kk * l1 * l2) <=
                        abs(m * m) * Decimal("1e-24") + Decimal("1e-40"),
                        "M² = k²·L1·L2 cuadra", "H")
    raise EntradaInvalida("tipo: placas, solenoide o mutua")


# ---------------------------------------------------------------------------
# Conversión Thevenin↔Norton con carga por las dos vías
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-th-norton", "dc", "Conversión Thevenin↔Norton",
    (("Vth", "V"), ("Rth", "ohm"), ("In", "A"), ("Rn", "ohm"),
     ("RL", "ohm")),
    ("Vth", "Rth", "In", "Rn", "V", "I"),
    "red lineal, carga resistiva",
    "equivalencia en bornes",
    "tensión en carga por las dos vías", "CCE"))


def calc_thevenin_norton(vth: str | None = None, rth: str | None = None,
                         in_: str | None = None, rn: str | None = None,
                         rl: str | None = None):
    """Dada una forma, la otra (In = Vth/Rth); con RL se comparan en carga."""
    calc = CALC["CI-CALC-th-norton"]
    t = Traza()
    if (vth is None) == (in_ is None):
        raise EntradaInvalida("Vth+Rth o In+Rn (una de las dos formas)")
    if vth is not None:
        Vth = Fraction(_base(_mag(vth, "V", "Vth")))
        Rth = Fraction(_base(_mag(rth or "0 ohm", "ohm", "Rth")))
        if Rth <= 0:
            raise EntradaInvalida("Rth > 0")
        In, Rn = Vth / Rth, Rth
        t.anade("conversion", "In = Vth/Rth, Rn = Rth",
                motivo="cortocircuitar el Thevenin da el Norton")
    else:
        In = Fraction(_base(_mag(in_, "A", "In")))
        Rn = Fraction(_base(_mag(rn or "0 ohm", "ohm", "Rn")))
        if Rn <= 0:
            raise EntradaInvalida("Rn > 0")
        Vth, Rth = In * Rn, Rn
        t.anade("conversion", "Vth = In·Rn, Rth = Rn",
                motivo="abrir el Norton da el Thevenin")
    out = {"Vth": Vth, "Rth": Rth, "In": In, "Rn": Rn}
    if rl is None:
        return _res(calc, "In = Vth/Rth",
                    out, f"Vth={vth}, Rth={rth}", t, True,
                    "conversión directa exacta", "V/ohm/A")
    RL = Fraction(_base(_mag(rl, "ohm", "RL")))
    if RL < 0:
        raise EntradaInvalida("RL ≥ 0")
    v_th = Vth * RL / (Rth + RL) if Rth + RL != 0 else Fraction(0)
    i_th = v_th / RL if RL != 0 else Vth / Rth
    v_nr = In * (Rn * RL / (Rn + RL)) if Rn + RL != 0 else Fraction(0)
    ok = abs(v_th - v_nr) <= max(abs(v_th), Fraction(1)) * Fraction(
        1, 10 ** 12)
    t.anade("carga", "misma RL en las dos formas",
            despues=f"Thevenin {float(v_th):.6g} V, Norton {float(v_nr):.6g} V",
            motivo="equivalentes en bornes: la carga no distingue")
    out.update({"V": v_th, "I": i_th})
    return _res(calc, "V = Vth·RL/(Rth + RL) = In·(Rn‖RL)", out,
                f"RL={rl}", t, ok,
                "las dos vías dan la misma tensión" if ok else "DIFIERE",
                "V/A")


# ---------------------------------------------------------------------------
# CI-PW-16: transformador real — Faraday, L_m del circuito magnético y L_lk
# ---------------------------------------------------------------------------

MU0 = 4 * decimal_pi() * Decimal("1e-7")

registra(Calculadora(
    "CI-CALC-trafo-nucleo", "ac", "Transformador: núcleo, L_m y L_lk",
    (("f", "Hz"), ("N", "1"), ("Ae", "m² (número)"), ("Bm", "T (número)"),
     ("V", "V eficaces"), ("forma", "seno|cuadrada"), ("AL", "H/vuelta²"),
     ("mur", "1"), ("le", "m"), ("lg", "m"), ("Loc", "H"), ("Lsc", "H")),
    ("Vrms", "N_min", "k_forma", "Lm", "Llk", "k_acoplo"),
    "V = k·f·N·Ae·Bm, k = π√2 ≈ 4,44 (seno) o 4 (cuadrada simétrica)",
    "núcleo lineal sin saturar; flujo uniforme en Ae; sin franjas en el "
    "entrehierro; modelo T con la dispersión repartida a partes iguales",
    "forma de onda y modelo T reconstruidos en sentido inverso", "PEE"))


def calc_transformador_nucleo(f: str, ae: str, bm: str, n: str | None = None,
                              v: str | None = None, forma: str = "seno",
                              al: str | None = None, mur: str | None = None,
                              le: str | None = None, lg: str = "0 m",
                              loc: str | None = None, lsc: str | None = None):
    """Ley de Faraday para el núcleo, inductancia magnetizante e inductancia
    de dispersión desde los ensayos en vacío (Loc) y en cortocircuito (Lsc).

    * Seno: Vrms = (2π/√2)·f·N·Ae·Bm = π√2·f·N·Ae·Bm (4,4429…; «4,44» es
      su redondeo). Cuadrada simétrica: B triangular de −Bm a +Bm en
      medio periodo, V = 4·f·N·Ae·Bm.
    * L_m = AL·N² o μ0·N²·Ae/(le/μr + lg) (Ampère con B continuo).
    * Modelo T con Llk1 = Llk2' = l: Loc = l + Lm, Lsc = l + l·Lm/(l + Lm).
      Con k = √(1 − Lsc/Loc) queda l = Loc·(1 − k), Lm = Loc·k."""
    calc = CALC["CI-CALC-trafo-nucleo"]
    F = _qdec(Fraction(_base(_mag(f, "Hz", "f"))))
    Ae = _qdec(Fraction(_base(_mag(ae, "1", "Ae (m²)"))))
    Bm = _qdec(Fraction(_base(_mag(bm, "1", "Bm (T)"))))
    if F <= 0 or Ae <= 0 or Bm <= 0:
        raise EntradaInvalida("f, Ae y Bm positivos")
    if forma not in ("seno", "cuadrada"):
        raise EntradaInvalida("forma: «seno» o «cuadrada»")
    t = Traza()
    out: dict = {}
    ok = True
    with con_precision():
        k = decimal_pi() * Decimal(2).sqrt() if forma == "seno" else Decimal(4)
        out["k_forma"] = k
        if forma == "seno":
            out["error_4_44"] = (Decimal("4.44") - k) / k
        N = None
        if n is not None:
            N = _qdec(Fraction(_base(_mag(n, "1", "N"))))
            if N <= 0:
                raise EntradaInvalida("N > 0")
            out["Vrms"] = k * F * N * Ae * Bm
            t.anade("trafo", "V = k·f·N·Ae·Bm",
                    despues=f"V = {out['Vrms']} V (k = {k})",
                    motivo="Faraday: v = N·Ae·dB/dt sobre la forma de B")
        if v is not None:
            V = _qdec(Fraction(_base(_mag(v, "V", "V"))))
            if V <= 0:
                raise EntradaInvalida("V > 0")
            exacto = V / (k * F * Ae * Bm)
            n_min = int(exacto.to_integral_value(rounding="ROUND_CEILING"))
            out.update(N_exacto=exacto, N_min=n_min,
                       Bm_con_N_min=V / (k * F * Ae * n_min))
            ok = ok and out["Bm_con_N_min"] <= Bm
            t.anade("trafo", "N = V/(k·f·Ae·Bm), redondeado hacia arriba",
                    despues=f"N = {exacto} → {n_min} espiras",
                    motivo="más espiras bajan Bm: el redondeo nunca satura")
        if al is not None or mur is not None:
            if N is None:
                raise EntradaInvalida("L_m necesita N")
            if al is not None:
                AL = _qdec(Fraction(_base(_mag(al, "H", "AL"))))
                if AL <= 0:
                    raise EntradaInvalida("AL > 0")
                lm = AL * N * N
                t.anade("trafo", "Lm = AL·N²", despues=f"Lm = {lm} H",
                        motivo="AL es la permeancia del núcleo")
            else:
                MUR = _qdec(Fraction(_base(_mag(mur, "1", "μr"))))
                LE = _qdec(Fraction(_base(_mag(le or "", "m", "le"))))
                LG = _qdec(Fraction(_base(_mag(lg, "m", "lg"))))
                if MUR <= 0 or LE <= 0 or LG < 0:
                    raise EntradaInvalida("μr y le positivos; lg ≥ 0")
                reluct = (LE / MUR + LG) / (MU0 * Ae)
                lm = N * N / reluct
                out["reluctancia"] = reluct
                t.anade("trafo", "Lm = N²/ℛ, ℛ = (le/μr + lg)/(μ0·Ae)",
                        despues=f"Lm = {lm} H",
                        motivo="el entrehierro domina en cuanto lg > le/μr")
            out["Lm_nucleo"] = lm
        if (loc is None) != (lsc is None):
            raise EntradaInvalida("L_lk necesita los dos ensayos: Loc y Lsc")
        if loc is not None:
            LOC = _qdec(Fraction(_base(_mag(loc, "H", "Loc"))))
            LSC = _qdec(Fraction(_base(_mag(lsc, "H", "Lsc"))))
            if LOC <= 0 or not (0 < LSC <= LOC):
                raise EntradaInvalida("0 < Lsc ≤ Loc")
            kk = (1 - LSC / LOC).sqrt()
            llk = LOC * (1 - kk)
            lm2 = LOC * kk
            out.update(k_acoplo=kk, Llk=llk, Lm=lm2)
            # segundo camino: el modelo T reproduce los dos ensayos
            loc2 = llk + lm2
            lsc2 = llk + llk * lm2 / (llk + lm2)
            ok = ok and abs(loc2 - LOC) <= LOC * Decimal("1e-30") \
                and abs(lsc2 - LSC) <= LOC * Decimal("1e-30")
            t.anade("trafo", "modelo T: l = Loc(1 − k), Lm = Loc·k",
                    despues=f"k = {kk}, Llk = {llk} H (cada lado), Lm = {lm2} H",
                    motivo="vacío: l + Lm; cortocircuito: l + l∥Lm")
    if not (set(out) - {"k_forma", "error_4_44"}):
        raise EntradaInvalida("N (para V), V (para N), AL/μr (para Lm) o Loc+Lsc (para Llk)")
    return _res(calc, "V = k·f·N·Ae·Bm; Lm; Llk", out,
                f"f={f}, Ae={ae}, Bm={bm}, forma={forma}", t, ok,
                "N redondeado y modelo T cuadran" if ok else "DIFIERE",
                "V/H", conv=(("magnético", "Bm de pico; V eficaz"),))


__all__ = ["calc_impedancia", "calc_fasores", "calc_potencia_ac",
           "calc_resonancia", "calc_trifasica", "calc_transformador",
           "calc_colores", "calc_lc_geo", "calc_thevenin_norton",
           "calc_transformador_nucleo"]
