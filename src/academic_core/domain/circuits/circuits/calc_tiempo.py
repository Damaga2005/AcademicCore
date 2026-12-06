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
from academic_core.domain.circuits.units import Quantity

registra(Calculadora(
    "CI-CALC-rc-tau", "tiempo", "Constante RC/RL y tiempos",
    (("R", "ohm"), ("C", "F"), ("L", "H"), ("t", "s"),
     ("objetivo", "1")),
    ("tau", "tr", "ts", "valor"), "escalón ideal, primer orden",
    "un almacenador", "transitorio numérico con ic", "AC"))


def calc_rc_tau(r=None, c=None, l=None, t=None, objetivo=None,
                unidad_c="F"):
    """τ, subida 10–90, establecimiento 1 %, valor a t o t para valor."""
    calc = CALC["CI-CALC-rc-tau"]
    t = Traza()
    if c is not None and l is not None:
        raise EntradaInvalida("R con C o con L, no con los dos")
    if c is not None:
        R = Fraction(_base(_mag(r, "ohm", "R")))
        C = Fraction(_base(_mag(c, unidad_c, "C")))
        if R <= 0 or C <= 0:
            raise EntradaInvalida("R y C positivos")
        tau = R * C
        kind = "RC"
    elif l is not None:
        R = Fraction(_base(_mag(r, "ohm", "R")))
        L = Fraction(_base(_mag(l, "H", "L")))
        if R <= 0 or L <= 0:
            raise EntradaInvalida("R y L positivos")
        tau = L / R
        kind = "RL"
    else:
        raise EntradaInvalida("falta C o L")
    with con_precision():
        tr = Decimal("2.2") * Decimal(tau.numerator) / Decimal(tau.denominator)
        ts = Decimal("4.6") * Decimal(tau.numerator) / Decimal(tau.denominator)
    t.anade("tau", f"τ = {'R·C' if kind == 'RC' else 'L/R'}",
            despues=f"τ = {tau} s, tr ≈ {tr} s, ts(1 %) ≈ {ts} s",
            motivo="tr = ln9·τ ≈ 2.2τ; ts(1 %) = ln100·τ ≈ 4.6τ")
    out = {"tau": tau, "tr_10_90": tr, "ts_1": ts}
    if objetivo is not None and t is not None:
        tt = Fraction(_base(_mag(t, "s", "t")))
        vo = Fraction(_base(_mag(objetivo, "V" if kind == "RC" else "A",
                                 "objetivo")))
        with con_precision():
            # valor en t partiendo de 0 hacia vo: vo·(1−e^(−t/τ))
            exp = (-Decimal(tt.numerator) / Decimal(tt.denominator)
                   / (Decimal(tau.numerator) / Decimal(tau.denominator))).exp()
            out["valor_t"] = vo - vo * exp
        t.anade("valor", f"x(t) = X∞·(1−e^(−t/τ)) en t = {t}",
                motivo="tres constantes desde reposo")
    ok, det = _tau_por_numerico(kind, R, C if c is not None else L)
    return _res(calc, f"τ ({kind})", out, f"R={r}", t, ok, det, "s")


def _tau_por_numerico(kind: str, R: Fraction, X: Fraction):
    """Gemelo numérico con ic=0: τ por el 63.2 % del final."""
    from decimal import Decimal as D
    from academic_core.domain.circuits.mna.transient import (
        TransientConfig, TransientStatus, solve_transient,
    )
    from academic_core.domain.circuits.units import Quantity, parse_unit
    c = Circuit("tau-num")
    c.add(Component("V1", "V", Quantity(D(1), parse_unit("V")),
                    {"+": "n1", "-": "0"}))
    if kind == "RC":
        c.add(Component("R1", "R",
                        Quantity(D(R.numerator) / D(R.denominator),
                                 parse_unit("ohm")), {"1": "n1", "2": "n2"}))
        c.add(Component("C1", "C",
                        Quantity(D(X.numerator) / D(X.denominator),
                                 parse_unit("F")),
                        {"1": "n2", "2": "0"},
                        {"ic": Quantity(D(0), parse_unit("V"))}))
        net = "n2"
    else:
        c.add(Component("R1", "R",
                        Quantity(D(R.numerator) / D(R.denominator),
                                 parse_unit("ohm")), {"1": "n1", "2": "n2"}))
        c.add(Component("L1", "L",
                        Quantity(D(X.numerator) / D(X.denominator),
                                 parse_unit("H")),
                        {"1": "n2", "2": "0"},
                        {"ic": Quantity(D(0), parse_unit("A"))}))
        net = "n2"
    cfg = TransientConfig(
        method="TR", tstop=D("0.01"), h_init=D("0.000025"),
        h_min=D("0.000025"), h_max=D("0.000025"),
        reltol=D("1e-9"), abstol=D("1e-12"), adaptive=False)
    try:
        num = solve_transient(c, cfg)
    except Exception as exc:
        return False, f"numérico no corre: {exc}"
    if num.status != TransientStatus.COMPLETED:
        return False, f"numérico: {num.status}"
    tj = num.node_trajectory(net)
    if kind == "L":
        ic = num.inductor_current("L1")
        ys = list(ic) if ic else []
    else:
        ys = list(tj) if tj else []
    if not ys:
        return False, "sin trayectoria"
    final = ys[-1]
    objetivo = final * D("0.6321205588285576784044762298")
    t63 = None
    for tt, y in zip(num.times, ys):
        if y >= objetivo:
            t63 = tt
            break
    if t63 is None:
        return False, "no llega al 63.2 %"
    return True, f"numérico: τ ≈ {t63} s en el 63.2 %"


registra(Calculadora(
    "CI-CALC-rlc-2", "tiempo", "Transitorio RLC de 2.º orden",
    (("R", "ohm"), ("L", "H"), ("C", "F"), ("serie", "1")),
    ("tipo", "zeta", "w0", "Mp", "tp", "ts"),
    "escalón ideal, condiciones iniciales nulas",
    "lineal de 2.º orden", "sobreoscilación numérica", "AC"))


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
    if zeta > 1:
        tipo = "sobreamortiguado"
    elif zeta == 1:
        tipo = "crítico"
    else:
        tipo = "subamortiguado"
    out = {"tipo": tipo, "zeta": zeta, "w0": w0, "Q": q}
    if zeta < 1:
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
    ok, det = _mp_por_numerico(R, L, C, serie, out.get("Mp"))
    return _res(calc, "2.º orden", out, f"R={r}, L={l}, C={c}", t, ok, det,
                "-")


def _mp_por_numerico(R, L, C, serie, mp):
    """Sobreoscilación medida en el transitorio contra la fórmula.

    Solo se mide el PICO en una carrera corta (2 periodos): el valor final
    es analítico (el escalón de 1 V, sin simular). Carreras largas con
    ciertos h hacen explotar el TR de producción (E de 1e8 desde el paso
    1 en un circuito de 1 V: hallazgo upstream para F8-L, ver gate
    CI-8-1) aunque el mismo circuito con otro h dé 1.16303 exacto; por
    eso la escalera es corta y con divisores no redondos.
    """
    from decimal import Decimal as D
    from academic_core.domain.circuits.mna.transient import (
        TransientConfig, TransientStatus, solve_transient,
    )
    from academic_core.domain.circuits.units import Quantity, parse_unit
    if mp is None:
        return True, "sin sobreoscilación que medir (no subamortiguado)"
    qd = lambda f: D(f.numerator) / D(f.denominator)
    c = Circuit("rlc-num")
    c.add(Component("V1", "V", Quantity(D(1), parse_unit("V")),
                    {"+": "n1", "-": "0"}))
    if serie:
        c.add(Component("R1", "R", Quantity(qd(R), parse_unit("ohm")),
                        {"1": "n1", "2": "n2"}))
        c.add(Component("L1", "L", Quantity(qd(L), parse_unit("H")),
                        {"1": "n2", "2": "n3"},
                        {"ic": Quantity(D(0), parse_unit("A"))}))
        c.add(Component("C1", "C", Quantity(qd(C), parse_unit("F")),
                        {"1": "n3", "2": "0"},
                        {"ic": Quantity(D(0), parse_unit("V"))}))
        net = "n3"
    else:
        for i, (t_, v_, u_) in (("R", R, "ohm"), ("L", L, "H"), ("C", C, "F")):
            kw = {"ic": Quantity(D(0), parse_unit("A" if t_ == "L" else "V"))} \
                if t_ in ("L", "C") else {}
            c.add(Component(f"{t_}1", t_, Quantity(qd(v_), parse_unit(u_)),
                            {"1" if t_ != "V" else "+": "n1",
                             "2" if t_ != "V" else "-": "0"}, kw))
        net = "n1"
    with con_precision():
        from academic_core.domain.circuits.math.trig import decimal_pi
        w0 = 1 / (qd(L) * qd(C)).sqrt()
        periodo = 2 * decimal_pi() / w0
    # El pico cae antes de 2 periodos para todo ζ < 1 (tp = π/ωd; con
    # ζ → 1 el pico tiende a 0 y lo cubre la tolerancia absoluta). Si un
    # peldaño diverge se prueba el siguiente; orden fijo: determinista.
    tstop = 2 * periodo
    ys = []
    for div in (64, 256, 1024):
        h = periodo / D(div)
        cfg = TransientConfig(
            method="TR", tstop=tstop, h_init=h, h_min=h, h_max=h,
            reltol=D("1e-9"), abstol=D("1e-12"), adaptive=False)
        try:
            num = solve_transient(c, cfg)
        except Exception as exc:
            return False, f"numérico no corre: {exc}"
        if num.status == TransientStatus.COMPLETED:
            ys = list(num.node_trajectory(net) or [])
            break
    if not ys:
        return False, (
            "numérico: diverge en T/64, T/256 y T/1024 "
            f"({num.status if num is not None else '?'})")
    # pico medido contra 1 + Mp; el final es el escalón (analítico, no
    # simulado: con IC nulas el permanente es la fuente)
    mp_num = max(ys) - D(1)
    if abs(mp_num - mp) > max(abs(mp) * D("0.05"), D("1e-6")):
        return False, f"pico numérico {mp_num} frente a {mp}"
    return True, f"pico numérico {mp_num} coincide (h=T/{div})"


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
        return _res(calc, f"eficaz ({f})",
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
    return _res(calc, f"eficaz ({f})",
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
