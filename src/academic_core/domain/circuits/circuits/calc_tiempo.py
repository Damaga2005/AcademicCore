# SPDX-License-Identifier: MIT
"""CI-8 ola 1b (§14.2.1 tiempo + §14.2.2 dB): tau, RLC de 2.º orden, valores
eficaces y conversor dB. Segundos caminos numéricos o de ida y vuelta.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction
from math import gcd

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.calculadoras import (
    CALC, Calculadora, _base, _mag, _res, registra,
)
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, Traza, con_precision, declara,
)
from academic_core.domain.circuits.circuits.integracion_lineal import avanza

registra(Calculadora(
    "CI-CALC-rc-tau", "tiempo", "Constante RC/RL y tiempos",
    (("R", "ohm"), ("C", "F"), ("L", "H"), ("t", "s"),
     ("objetivo", "1"), ("inicial", "1"), ("hasta", "1")),
    ("tau", "tr", "ts", "valor", "t_hasta"), "escalón ideal, primer orden",
    "un almacenador", "la ecuación de la malla, integrada", "AC"))


def calc_rc_tau(r=None, c=None, l=None, t=None, objetivo=None,
                unidad_c="F", inicial=None, hasta=None):
    """τ, subida 10–90, establecimiento 1 %, valor a t y t para un valor.

    ``objetivo``: valor final (tensión en C o corriente en L); ``inicial``: el de partida (0 si no se da);
    ``hasta``: valor cuyo instante se busca."""
    calc = CALC["CI-CALC-rc-tau"]
    traza = Traza()
    if c is not None and l is not None:
        raise EntradaInvalida("R con C o con L, no con los dos")
    if c is None and l is None:
        raise EntradaInvalida("falta C o L")
    kind = "RC" if c is not None else "RL"
    R = Fraction(_base(_mag(r, "ohm", "R")))
    X = Fraction(_base(_mag(c, unidad_c, "C") if kind == "RC" else _mag(l, "H", "L")))
    if R <= 0 or X <= 0:
        raise EntradaInvalida("R y C positivos" if kind == "RC" else "R y L positivos")
    tau = R * X if kind == "RC" else X / R
    en_dec = lambda f: Decimal(f.numerator) / Decimal(f.denominator)
    with con_precision():
        tr = Decimal("2.2") * en_dec(tau)
        ts = Decimal("4.6") * en_dec(tau)
    traza.anade("tau", f"τ = {'R·C' if kind == 'RC' else 'L/R'}",
                despues=f"τ = {tau} s, tr ≈ {tr} s, ts(1 %) ≈ {ts} s",
                motivo="tr = ln9·τ ≈ 2.2τ; ts(1 %) = ln100·τ ≈ 4.6τ")
    out = {"tau": tau, "tr_10_90": tr, "ts_1": ts}
    unidad = "V" if kind == "RC" else "A"
    if objetivo is None and (inicial is not None or hasta is not None):
        raise EntradaInvalida("falta el valor final")
    puntos = []
    if objetivo is not None:
        lee = lambda x, que: en_dec(Fraction(_base(_mag(x, unidad, que))))
        with con_precision():
            fin, ini = lee(objetivo, "valor final"), lee(inicial, "valor inicial") if inicial is not None else Decimal(0)
            if t is not None:
                tt = en_dec(Fraction(_base(_mag(t, "s", "t"))))
                if tt < 0:
                    raise EntradaInvalida("t ≥ 0")
                out["valor_t"] = fin + (ini - fin) * (-tt / en_dec(tau)).exp()
                puntos.append((tt, ini, fin, out["valor_t"]))
                traza.anade("valor", "x(t) = X∞ + (X₀ − X∞)·e^(−t/τ)", despues=f"x({t}) = {out['valor_t']} {unidad}",
                            motivo="de X₀ a X∞; al cabo de τ queda el 36.8 % del camino")
            if hasta is not None:
                x = lee(hasta, "valor buscado")
                if ini == fin or not 0 < (x - fin) / (ini - fin) <= 1:
                    raise EntradaInvalida(f"no pasa por {x} {unidad}: va de {ini} a {fin} {unidad}, sin llegar del todo al final")
                out["t_hasta"] = en_dec(tau) * ((ini - fin) / (x - fin)).ln()
                puntos.append((out["t_hasta"], ini, fin, x))
                traza.anade("instante", "t = τ·ln((X₀ − X∞)/(x − X∞))", despues=f"t = {out['t_hasta']} s",
                            motivo="se despeja t de la exponencial")
    ok, det = _primer_orden_por_rk4(kind, en_dec(R), en_dec(X), tau=en_dec(tau), puntos=puntos)
    return _res(calc, "τ = R·C" if kind == "RC" else "τ = L/R", out, f"R={r}", traza, ok, det, "s")


def _primer_orden_por_rk4(kind: str, R: Decimal, X: Decimal, tau: Decimal, puntos: list):
    """Integra la malla (C·v' = (1 − v)/R o L·i' = 1 − R·i) y la compara en τ y en cada punto pedido."""
    with con_precision():
        polo, entra = (-1 / (R * X), 1 / (R * X)) if kind == "RC" else (-R / X, R / X)
        al = avanza([[polo]], [entra], [Decimal(0)], tau)[0]
        ok = abs(al - (1 - Decimal(-1).exp())) <= Decimal("1e-9")
        for t, ini, fin, x in puntos:
            v = avanza([[polo]], [entra * fin], [ini], t)[0]
            ok = ok and abs(v - x) <= Decimal("1e-9") * max(abs(ini), abs(fin))
    return ok, f"al integrar la ecuación de la malla, en τ se ha hecho el {100 * al:.4f} % del camino" if ok else "DIFIERE de integrar la malla"


registra(Calculadora(
    "CI-CALC-rlc-2", "tiempo", "Transitorio RLC de 2.º orden",
    (("R", "ohm"), ("L", "H"), ("C", "F"), ("serie", "1")),
    ("tipo", "zeta", "w0", "Mp", "tp", "ts"),
    "escalón ideal, condiciones iniciales nulas",
    "lineal de 2.º orden", "las ecuaciones del circuito, integradas", "AC"))


def calc_rlc_2orden(r, l, c, serie=True):
    """Tipo, ζ, ω0, ωd, Mp, tp, ts y Q (serie o paralelo)."""
    calc = CALC["CI-CALC-rlc-2"]
    R = Fraction(_base(_mag(r, "ohm", "R")))
    L = Fraction(_base(_mag(l, "H", "L")))
    C = Fraction(_base(_mag(c, "F", "C")))
    if min(R, L, C) <= 0:
        raise EntradaInvalida("R, L y C positivos")
    t = Traza()
    from decimal import Decimal as D
    from academic_core.domain.circuits.math.trig import decimal_pi
    with con_precision():
        w0 = 1 / ((D(L.numerator) / D(L.denominator))
                  * (D(C.numerator) / D(C.denominator))).sqrt()
        if serie:
            zeta = (D(R.numerator) / D(R.denominator) / 2) * (
                (D(C.numerator) / D(C.denominator)) / (
                    D(L.numerator) / D(L.denominator))).sqrt()
            q = 1 / (2 * zeta)
        else:
            zeta = (1 / (D(R.numerator) / D(R.denominator) * 2)) * (
                (D(L.numerator) / D(L.denominator)) / (
                    D(C.numerator) / D(C.denominator))).sqrt()
            q = 1 / (2 * zeta)
    # ζ² es un cociente exacto: con la raíz redondeada, el caso crítico podría no salir
    zeta2 = R * R * C / (4 * L) if serie else L / (4 * R * R * C)
    if zeta2 > 1:
        tipo = "sobreamortiguado"
    elif zeta2 == 1:
        tipo, zeta, q = "crítico", D(1), D("0.5")
    else:
        tipo = "subamortiguado"
    out = {"tipo": tipo, "zeta": zeta, "w0": w0, "Q": q}
    if zeta2 < 1:
        with con_precision():
            pi = decimal_pi()
            wd = w0 * (1 - zeta * zeta).sqrt()
            mp = (-(pi * zeta / (1 - zeta * zeta).sqrt())).exp()
            tp = pi / wd
            ts = D(4) / (zeta * w0)
        out.update({"wd": wd, "Mp": mp, "tp": tp, "ts_2": ts})
    t.anade("rlc", f"RLC {'serie' if serie else 'paralelo'}",
            despues=f"{tipo}: ζ = {zeta}, ω0 = {w0}, Q = {q}",
            motivo="ζ=(R/2)√(C/L) en serie, (1/2R)√(L/C) en paralelo")
    ok, det = _escalon_por_rk4(R, L, C, serie, w0, zeta, out.get("Mp"))
    return _res(calc, "ζ = (R/2)·√(C/L)" if serie else "ζ = √(L/C)/(2·R)", out, f"R={r}, L={l}, C={c}", t, ok, det,
                "-")


def _escalon_por_rk4(R, L, C, serie, w0, zeta, mp):
    """Integra las dos ecuaciones del circuito (v_C en serie, i_L en paralelo) y las compara con la respuesta de 2.º orden."""
    from academic_core.domain.circuits.math.trig import decimal_cos, decimal_pi, decimal_sin
    qd = lambda f: Decimal(f.numerator) / Decimal(f.denominator)
    with con_precision():
        r, l, c = qd(R), qd(L), qd(C)
        # serie: C·v' = i, L·i' = 1 − R·i − v; paralelo con 1 A: L·i' = v, C·v' = 1 − v/R − i
        a, b = ([[0, 1 / c], [-1 / l, -r / l]], [0, 1 / l]) if serie else ([[0, 1 / l], [-1 / c, -1 / (r * c)]], [0, 1 / c])
        alfa = zeta * w0

        def cerrada(t):
            if zeta < 1:
                wd = w0 * (1 - zeta * zeta).sqrt()
                return 1 - (-alfa * t).exp() * (decimal_cos(wd * t) + alfa / wd * decimal_sin(wd * t))
            if zeta == 1:
                return 1 - (-w0 * t).exp() * (1 + w0 * t)
            be = w0 * (zeta * zeta - 1).sqrt()
            s1, s2 = -alfa + be, -alfa - be
            s1 = w0 * w0 / s2                                    # sin restar dos números casi iguales
            return 1 + (s2 * (s1 * t).exp() - s1 * (s2 * t).exp()) / (s1 - s2)
        ts = [Decimal(k) / w0 for k in ("0.5", "2", "7")]
        if zeta < 1:
            ts.append(decimal_pi() / (w0 * (1 - zeta * zeta).sqrt()))
        medidas = [avanza(a, b, [0, 0], t)[0] for t in ts]
        ok = all(abs(x - cerrada(t)) <= Decimal("1e-8") for x, t in zip(medidas, ts, strict=True))
        if mp is not None:
            ok = ok and abs(medidas[-1] - 1 - mp) <= Decimal("1e-8")
    que = "v_C" if serie else "i_L"
    if not ok:
        return False, f"DIFIERE de integrar el circuito ({que})"
    return True, f"al integrar el circuito, el pico de {que} pasa un {100 * (medidas[-1] - 1):.4g} % del final" if mp is not None else f"al integrar el circuito, {que} sigue la misma curva y no pasa del final"


PWM_N_MAX = 200_000


registra(Calculadora(
    "CI-CALC-valor-eficaz", "tiempo", "Eficaz/medio/forma/cresta",
    (("forma", "1"), ("Vp", "V"), ("D", "1")),
    ("Vrms", "Vmed", "Ff", "Fc"), "periódica ideal",
    "forma ideal declarada", "integración numérica muestreada", "AC"))


def calc_valor_eficaz(forma: str, vp: str, duty: str | None = None):
    """Vrms, medio rectificado, factor de forma y de cresta."""
    from decimal import Decimal as D
    from academic_core.domain.circuits.math.trig import (
        decimal_pi, decimal_sin, make_context,
    )
    calc = CALC["CI-CALC-valor-eficaz"]
    Vp = Fraction(_base(_mag(vp, "V", "Vp")))
    if Vp <= 0:
        raise EntradaInvalida("Vp positiva")
    t = Traza()
    f = forma.strip().lower()
    with con_precision():
        ctx = make_context()
        vpd = D(Vp.numerator) / D(Vp.denominator)
        dos_pi = 2 * decimal_pi()
        n = 2000
        # PWM: la comprobación muestreada solo necesita cuántos unos hay, no la
        # lista. Con D = 0,000005 la malla pedía 200 000 puntos y construir y
        # sumar la lista costaba ~350 ms; el conteo es O(1) y exacto.
        pwm_unos = None
        if f in ("seno", "senoide"):
            vrms = vpd / D(2).sqrt()
            vmed = vpd * 2 / decimal_pi()
            ff, fc = "pi/(2√2)", "√2"
            # La comprobación muestreada acepta 1e-3 relativo. Con 400 puntos el
            # medio muestreado se desvía 2,1e-5 (49 veces menos) y el eficaz es
            # exacto por la suma de senos; 2000 puntos costaban ~100 ms sin
            # mejorar ninguna cifra publicada (que sale de las formas cerradas).
            n = 400
            vals = [abs(decimal_sin(dos_pi * D(i) / D(n), ctx))
                    for i in range(n)]
        elif f in ("cuadrada",):
            vrms = vpd
            vmed = vpd
            ff, fc = "1", "1"
            vals = [D(1)] * n
        elif f in ("triangular", "diente"):
            vrms = vpd / D(3).sqrt()
            vmed = vpd / 2
            ff, fc = "2/√3", "√3"
            vals = [abs((dos_pi * D(i) / D(n) / decimal_pi()) % 2 - 1)
                    for i in range(n)]
        elif f in ("pwm", "pulso"):
            if duty is None:
                raise EntradaInvalida("PWM necesita D (0–1)")
            Dd = Fraction(_base(_mag(duty, "1", "D")))
            if not 0 < Dd < 1:
                raise EntradaInvalida("D entre 0 y 1")
            dd = D(Dd.numerator) / D(Dd.denominator)
            vrms = vpd * dd.sqrt()
            vmed = vpd * dd
            ff, fc = "1/√D", "1/√D"
            # malla alineada con D (D·n entero): con n fijo el medio
            # muestreado es ⌈D·n⌉/n y cualquier D fuera de la malla daba
            # DIFIERE. Más de PWM_N_MAX puntos: no se muestrea, falla cerrado.
            k = Dd.denominator // gcd(n, Dd.denominator)
            if n * k > PWM_N_MAX:
                n_excede = n * k
                vals = []
            else:
                n *= k
                # Nº de muestras i/n < D (la malla está alineada con D).
                pwm_unos = -(-(n * Dd).numerator // (n * Dd).denominator)
                vals = None
        else:
            raise EntradaInvalida(
                "forma: seno, cuadrada, triangular, diente o pwm")
    t.anade("eficaz", f"onda {f}",
            despues=f"Vrms={vrms}, Vmed={vmed}, Ff={ff}, Fc={fc}",
            motivo="integrales cerradas de la forma ideal")
    # Ff = Vrms/Vmed y Fc = Vp/Vrms por definición, sobre los valores ya
    # calculados: el texto de la forma cerrada no es el dato.
    ff_num = vrms / vmed
    fc_num = vpd / vrms
    # segundo camino: valores muestreados en Decimal (sin float en el dominio).
    # Compara los cuatro números, no solo el eficaz. En PWM la malla se
    # alinea con D; si no cabe en PWM_N_MAX puntos, o una forma no coincide,
    # falla cerrado, nunca se da por bueno.
    unit = vrms / vpd
    if pwm_unos is None and not vals:
        return _res(calc, "V eficaz = √(media de v²)",
                    {"Vrms": vrms, "Vmed": vmed, "Ff": ff_num, "Fc": fc_num,
                     "Ff_forma": ff, "Fc_forma": fc},
                    f"{vp} {f}", t, False,
                    f"SIN VERIFICAR: D necesita {n_excede} puntos de muestreo "
                    f"(máximo {PWM_N_MAX})", "V")
    if pwm_unos is None:
        rms_num = (sum(v * v for v in vals) / n).sqrt()
        med_num = sum(vals) / n
    else:
        med_num = D(pwm_unos) / D(n)
        rms_num = med_num.sqrt()
    tol = D("1e-3")
    ok = (abs(rms_num - unit) <= abs(unit) * tol + D("1e-12")
          and abs(med_num - vmed / vpd) <= abs(vmed / vpd) * tol + D("1e-12")
          and abs(vmed / vpd) > 0 and rms_num > 0
          and abs(rms_num / med_num - ff_num) <= abs(ff_num) * tol
          and abs(1 / rms_num - fc_num) <= abs(fc_num) * tol)
    return _res(calc, "V eficaz = √(media de v²)",
                {"Vrms": vrms, "Vmed": vmed, "Ff": ff_num, "Fc": fc_num,
                 "Ff_forma": ff, "Fc_forma": fc},
                f"{vp} {f}", t, ok,
                f"muestreo a {n} puntos coincide en Vrms, Vmed, Ff y Fc"
                if ok else "DIFIERE",
                "V")


def _pi() -> Decimal:
    from academic_core.domain.circuits.math.trig import decimal_pi
    return decimal_pi()


registra(Calculadora(
    "CI-CALC-db", "unidades", "Conversor dB y suma de niveles",
    (("modo", "1"), ("valor", "1"), ("direccion", "1"), ("ref", "1")),
    ("resultado",), "dB amplitud (20) o potencia (10)",
    "referencia declarada (50 Ω para dBm)", "ida y vuelta", "AC"))


def calc_db(modo: str, valor: str, direccion: str = "a_db",
            ref: str | None = None):
    """Razón↔dB (amplitud/potencia), refs dBm/dBW/dBV/dBu/dBµV y suma de
    niveles con 'a+b'. Siempre ida y vuelta como segundo camino."""
    from decimal import Decimal as D
    from academic_core.domain.circuits.math.logarithm import (
        decimal_log10,
    )
    from academic_core.domain.circuits.math.trig import make_context
    calc = CALC["CI-CALC-db"]
    t = Traza()
    ctx = make_context()
    m = modo.strip().lower()
    did = direccion.strip().lower()
    if m.startswith("suma"):
        partes = [Fraction(_base(_mag(p.strip(), "W", "potencia")))
                  for p in valor.split("+")]
        if any(p < 0 for p in partes):
            raise EntradaInvalida(
                "la suma es de potencias: ninguna puede ser negativa")
        total = sum(partes)
        if total <= 0:
            raise EntradaInvalida(
                "la suma de potencias es 0: no tiene nivel en dBm")
        with con_precision():
            db = D(10) * decimal_log10(
                D(total.numerator) / D(total.denominator) / D("0.001"), ctx)
            # segundo camino: el nivel devuelto, deshecho a vatios, tiene que
            # dar la suma exacta de las potencias (no solo ser coherente
            # consigo mismo)
            vuelta = D("0.001") * ctx.power(D(10), db / D(10))
        esperado = D(total.numerator) / D(total.denominator)
        ok = abs(vuelta - esperado) <= esperado * D("1e-12")
        t.anade("db", "suma de potencias, no de dB",
                despues=f"{db} dBm",
                motivo="los dB no se suman: se suman los mW")
        return _res(calc, "dBm de la suma", {"dBm": db}, valor, t, ok,
                    "10^(dBm/10)·1 mW devuelve la suma"
                    if ok else "DIFIERE", "dBm",
                    conv=(("db", declara(db="10log10")["db"]),),
                    validez="dBm ref 1 mW")
    refs = {"dbm": ("1 mW", "W", 10), "dbw": ("1 W", "W", 10),
            "dbv": ("1 V", "V", 20), "dbu": ("0.775 V", "V", 20),
            "dbµv": ("1 uV", "V", 20), "dbuv": ("1 uV", "V", 20)}
    if m in refs:
        ref_v, ref_u, k = refs[m]
        conv = declara(db="20log10" if ref_u == "V" else "10log10")
        r = Fraction(_base(_mag(ref_v, ref_u, "referencia")))
        rd = D(r.numerator) / D(r.denominator)
        if did in ("a_db", "adb"):
            x = Fraction(_base(_mag(valor, ref_u, "valor")))
            if x <= 0:
                raise EntradaInvalida("valores positivos en dB")
            xd = D(x.numerator) / D(x.denominator)
            with con_precision():
                db = D(k) * decimal_log10(xd / rd, ctx)
                vuelta = rd * ctx.power(D(10), db / D(k))
            ok = abs(vuelta - xd) <= abs(xd) * D("1e-12") + D("1e-30")
            val, uni = xd, ref_u
        else:
            db = Fraction(_base(_mag(valor, "1", "dB")))
            dbd = D(db.numerator) / D(db.denominator)
            with con_precision():
                val = rd * ctx.power(D(10), dbd / D(k))
                db2 = D(k) * decimal_log10(val / rd, ctx)
            ok = abs(db2 - dbd) <= abs(dbd) * D("1e-12") + D("1e-30")
            uni = ref_u
        t.anade("db", f"{m} ida y vuelta", motivo="misma conversión al revés")
        return _res(calc, f"{m}", {"valor": val, "dB": db}, valor, t, ok,
                    "ida y vuelta coinciden" if ok else "DIFIERE", uni,
                    conv=(("db", conv["db"]),),
                    validez=f"{m} ref {ref_v}")
    if m.startswith("amp"):
        k = 20
    elif m.startswith("pot"):
        k = 10
    else:
        raise EntradaInvalida(
            "modo: amplitud, potencia, suma, dbm, dbw, dbv, dbu o dbµv")
    conv = declara(db="20log10" if k == 20 else "10log10")
    if did in ("a_db", "adb"):
        x = Fraction(_base(_mag(valor, "1", "razón")))
        if x <= 0:
            raise EntradaInvalida("razón positiva")
        xd = D(x.numerator) / D(x.denominator)
        with con_precision():
            db = D(k) * decimal_log10(xd, ctx)
            val = ctx.power(D(10), db / D(k))
        ok = abs(val - xd) <= abs(xd) * D("1e-12") + D("1e-30")
        val_out, db_out = val, db
    else:
        db = Fraction(_base(_mag(valor, "1", "dB")))
        dbd = D(db.numerator) / D(db.denominator)
        with con_precision():
            val = ctx.power(D(10), dbd / D(k))
            db2 = D(k) * decimal_log10(val, ctx)
        ok = abs(db2 - dbd) <= abs(dbd) * D("1e-12") + D("1e-30")
        val_out, db_out = val, db
    t.anade("db", f"{k}·log10 ida y vuelta",
            motivo="misma conversión al revés")
    return _res(calc, "dB", {"valor": val_out, "dB": db_out}, valor, t, ok,
                "ida y vuelta coinciden" if ok else "DIFIERE", "",
                conv=(("db", conv["db"]),))


__all__ = ["calc_rc_tau", "calc_rlc_2orden", "calc_valor_eficaz", "calc_db"]
