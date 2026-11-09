# SPDX-License-Identifier: MIT
"""CI-2 ola 6 (§5, síntesis): del Bode asintótico a H(s) compatible.

Lectura de pendientes (±20 dB/déc por polo/cero), esquinas donde cambia la
pendiente, ganancia con un punto de lectura y comprobación independiente
por fase (la magnitud sola no fija la fase: ceros de fase no mínima o
polos complejos comparten módulo). H(s) no es única y se dice: se dan las
equivalentes y qué significa «compatible». El sketch de circuito propone
etapas RC desacopladas con la hipótesis escrita (efecto de carga, F13-14).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuits.bode import (
    Esquina, FormaBode, fase_asintotica, magnitud_asintotica, magnitud_real,
)
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.pasos import Traza


@dataclass
class Lectura:
    """Un tramo plano del Bode de magnitud: (w_ini, pendiente_dB_dec)."""

    w_ini: Fraction
    pendiente: int  # múltiplo de 20 (±20, ±40, ...)


@dataclass
class HsCompatible:
    forma: FormaBode
    nota: str = ""  # ambigüedad declarada (fase no mínima, complejo...)


def sintesis_inversa(esquinas: list[tuple[Fraction, int]],
                    w_ref: Fraction, mag_ref_db,
                    fase_ref: Decimal | None = None,
                    traza: Traza | None = None) -> HsCompatible:
    """De [(ω, Δpendiente)] + un punto de lectura a H(s).

    Cada Δpendiente = ±20·n dB/déc es un polo/cero de orden n (el signo lo
    decide la fase si se da; sin fase se supone fase mínima). K sale del
    punto de lectura sobre la asintótica. Después se comprueba que la fase
    de H coincide (si no, se propone polo complejo o cero SPD).
    """
    if not esquinas:
        raise EntradaInvalida("sin esquinas no hay H(s) que leer")
    ceros, polos = [], []
    for w, delta in esquinas:
        if w <= 0:
            raise EntradaInvalida("esquinas con ω > 0")
        if delta % 20 != 0 or delta == 0:
            raise EntradaInvalida(
                f"Δpendiente {delta}: múltiplo de ±20 dB/déc")
        n = abs(delta) // 20
        (ceros if delta > 0 else polos).append((w, n))
        if traza is not None:
            traza.anade("FORMULATE", "SINTESIS",
                        f"esquina en {w}: {'cero' if delta > 0 else 'polo'} "
                        f"de orden {n}",
                        motivo="cada cambio de ±20 dB/déc es un polo o cero")
    # K por el punto de lectura: se prueba K y se ajusta al nivel
    k_cand = Fraction(1)
    h0 = FormaBode(k_cand,
                   tuple(Esquina(w, n, True) for w, n in ceros)
                   + tuple(Esquina(w, n, False) for w, n in polos))
    nivel = magnitud_asintotica(h0, w_ref)
    diff_db = Decimal(str(mag_ref_db)) - nivel
    k_cand = _por_db(diff_db)
    h = FormaBode(k_cand,
                  tuple(Esquina(w, n, True) for w, n in ceros)
                  + tuple(Esquina(w, n, False) for w, n in polos))
    nota = ("fase mínima supuesta (sin dato de fase); un cero SPD o un "
            "polo complejo darían el mismo módulo")
    if fase_ref is not None:
        f_h = fase_asintotica(h, w_ref)
        if abs(f_h - fase_ref) > Decimal(15):
            nota = (f"la fase de H ({f_h:.1f}°) no coincide con la del "
                    f"diagrama ({fase_ref}°): probar polo complejo o cero "
                    f"de fase no mínima")
            if traza is not None:
                traza.anade("CHECK_ASSUMPTION", "SINTESIS",
                            "fase incompatible con fase mínima",
                            despues=nota)
    if traza is not None:
        traza.anade("SOLVE", "SINTESIS", "H(s) compatible",
                    despues=_a_cadena(h),
                    motivo=f"K ajustada en {w_ref} con {mag_ref_db} dB; "
                           f"{nota}")
    return HsCompatible(h, nota)


def _por_db(db: Decimal) -> Fraction:
    """10^(db/20): exacto en múltiplos de 20 dB; si no, racional 1e-12."""
    from decimal import localcontext
    pot = db / 20
    if pot == int(pot):
        return Fraction(10) ** int(pot)
    with localcontext() as ctx:
        ctx.prec = 28
        v = Decimal(10) ** pot
    redondeo = (v * 10 ** 12).to_integral_value() / 10 ** 12
    return Fraction(redondeo)


def _a_cadena(h: FormaBode) -> str:
    partes = [f"{h.k}"]
    if h.integradores:
        partes.append(f"s^({h.integradores})")
    for e in h.esquinas:
        op = "·(1+s/" + str(e.w) + ")" if e.cero else "/(1+s/" + str(e.w) + ")"
        partes.append(op if e.orden == 1 else f"({op})^{e.orden}")
    return "".join(partes)


def sketch_rc(h: HsCompatible, traza: Traza | None = None) -> list[str]:
    """Etapas RC desacopladas por polo/cero real (hipótesis escrita).

    Cada polo real → paso-bajo RC; cada cero real → paso-alto CR; la
    ganancia, a un buffer. Sin valores hasta CI-8 (series E): esto es el
    «diseña un circuito (sin valores)» de los parciales.
    """
    etapas = []
    for e in h.forma.esquinas:
        if e.q is not None:
            # 2026-11-09 (L14): antes «biquad activo (CI-9)» sin más; `materializa`
            # da el circuito con valores
            etapas.append(f"{'ceros' if e.cero else 'polos'} complejos en {e.w} "
                          f"(Q = {e.q}, orden {e.orden}): "
                          f"{'no inversor con R+L y C' if e.cero else 'Sallen-Key'} "
                          f"x{e.orden // 2} (valores: `materializa`)")
            continue
        if e.orden > 1:
            etapas.append(f"{'cero' if e.cero else 'polo'} de orden {e.orden} en {e.w}: "
                          f"{e.orden} etapas de primer orden en cascada "
                          f"({'CR serie' if e.cero else 'RC a masa'} + buffer cada una)")
            continue
        etapas.append(
            f"{'cero' if e.cero else 'polo'} en {e.w}: "
            f"{'CR serie' if e.cero else 'RC a masa'} + buffer")
    etapas.append("hipótesis: etapas desacopladas (sin efecto de carga; "
                  "con carga, recalcular por MNA)")
    if traza is not None:
        traza.anade("SOLVE", "SINTESIS", "sketch de etapas",
                    despues="; ".join(etapas),
                    motivo="un polo/cero real es un RC de primer orden")
    return etapas


@dataclass
class Materializado:
    """El circuito de una `FormaBode`: etapas en cascada con op-amps ideales (O).

    `entrada` lleva una V de 1 V (`V1`) a masa y `salida` es el nudo de la última
    etapa: `V(salida)/V(entrada) = H(s)`. `exacto` es False si algún valor no es
    decimal finito y va redondeado a 50 cifras."""

    circuito: object
    entrada: str
    salida: str
    etapas: list = field(default_factory=list)
    exacto: bool = True


def materializa(h, r0: Fraction = Fraction(10000),
                traza: Traza | None = None) -> Materializado:
    """(2026-11-09, L14) De H(s) en forma Bode a un circuito con valores.

    Antes `sketch_rc` dejaba una esquina de orden ≥ 2 o con Q como «biquad activo
    (CI-9)» y sin valores. Cada factor es una etapa con salida de op-amp ideal, así
    que no hay efecto de carga entre etapas (la hipótesis de `sketch_rc` se cumple
    por construcción). Con R0 = `r0`:

    * polo real ω (orden n: n etapas): R0 en serie, C = 1/(ω·R0) a masa, seguidor;
    * cero real ω: no inversor, R0 de la salida a «−» y C = 1/(ω·R0) de «−» a masa:
      1 + s·R0·C;
    * par de polos (ω, Q): Sallen-Key de ganancia 1, R1 = R2 = R0,
      C1 = 2Q/(ω·R0) (a la salida) y C2 = 1/(2Q·ω·R0) (a masa):
      1/(1 + s/(Q·ω) + s²/ω²);
    * par de ceros (ω, Q): no inversor con R0/Q + L = R0/ω de la salida a «−» y
      C = 1/(ω·R0) de «−» a masa: 1 + s·R·C + s²·L·C;
    * integrador o derivador puro: inversor con R0 y C = 1/R0 (−1/s o −s); su
      signo pasa a K;
    * K: 1 (nada), > 1 no inversor (R0·(K − 1) arriba, R0 abajo), 0 < K < 1
      divisor R0·(1 − K), R0·K y seguidor, < 0 inversor (R0 y R0·|K|).

    Los valores son los ideales; redondearlos a una serie E es CI-8.
    """
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.circuits.contrato import con_precision
    from academic_core.domain.circuits.units import Quantity, parse_unit
    forma = h.forma if isinstance(h, HsCompatible) else h
    r0 = Fraction(r0)
    if r0 <= 0:
        raise EntradaInvalida("R0 > 0")
    c = Circuit("sintesis")
    out = Materializado(c, "in", "in")
    unidades = {"R": parse_unit("ohm"), "C": parse_unit("F"), "L": parse_unit("H")}
    cuenta = {"R": 0, "C": 0, "L": 0, "O": 0, "n": 0}

    def val(x: Fraction) -> Decimal:
        with con_precision():
            d = Decimal(x.numerator) / Decimal(x.denominator)
        if Fraction(d) != x:
            out.exacto = False
        return d

    def pon(tipo: str, x: Fraction, a: str, b: str):
        cuenta[tipo] += 1
        c.add(Component(f"{tipo}{cuenta[tipo]}", tipo, Quantity(val(x), unidades[tipo]),
                        {"1": a, "2": b}))

    def op(mas: str, menos: str, sal: str):
        cuenta["O"] += 1
        c.add(Component(f"O{cuenta['O']}", "O", None, {"+": mas, "-": menos, "o": sal}))

    def nudo() -> str:
        cuenta["n"] += 1
        return f"n{cuenta['n']}"

    c.add(Component("V1", "V", Quantity(Decimal(1), parse_unit("V")), {"+": "in", "-": "0"}))
    x = "in"
    signo = 1
    integ = forma.integradores
    for _ in range(abs(integ)):
        m, y = nudo(), nudo()
        if integ < 0:      # −1/(s·R0·C), R0·C = 1
            pon("R", r0, x, m)
            pon("C", 1 / r0, m, y)
        else:              # −s·R0·C
            pon("C", 1 / r0, x, m)
            pon("R", r0, m, y)
        op("0", m, y)
        signo = -signo
        out.etapas.append(f"{'integrador' if integ < 0 else 'derivador'} inversor "
                          f"(R0 = {r0} Ω, C = {1 / r0} F)")
        x = y
    for e in forma.esquinas:
        if e.q is not None:
            pares = e.orden // 2
            if 2 * pares != e.orden:
                raise EntradaInvalida("un par con Q tiene orden par")
            for _ in range(pares):
                if e.cero:
                    m, y, z = nudo(), nudo(), nudo()
                    pon("R", r0 / e.q, y, z)
                    pon("L", r0 / e.w, z, m)
                    pon("C", 1 / (e.w * r0), m, "0")
                    op(x, m, y)
                    out.etapas.append(f"par de ceros ω = {e.w}, Q = {e.q}: no inversor "
                                      f"(R = {r0 / e.q} Ω, L = {r0 / e.w} H, "
                                      f"C = {1 / (e.w * r0)} F)")
                else:
                    m, p, y = nudo(), nudo(), nudo()
                    pon("R", r0, x, m)
                    pon("R", r0, m, p)
                    pon("C", 2 * e.q / (e.w * r0), m, y)
                    pon("C", 1 / (2 * e.q * e.w * r0), p, "0")
                    op(p, y, y)
                    out.etapas.append(f"par de polos ω = {e.w}, Q = {e.q}: Sallen-Key "
                                      f"de ganancia 1 (R = {r0} Ω, C1 = "
                                      f"{2 * e.q / (e.w * r0)} F, C2 = "
                                      f"{1 / (2 * e.q * e.w * r0)} F)")
                x = y
            continue
        for _ in range(e.orden):
            if e.cero:
                m, y = nudo(), nudo()
                pon("R", r0, y, m)
                pon("C", 1 / (e.w * r0), m, "0")
                op(x, m, y)
                out.etapas.append(f"cero en {e.w}: no inversor 1 + s·R·C "
                                  f"(R = {r0} Ω, C = {1 / (e.w * r0)} F)")
            else:
                m, y = nudo(), nudo()
                pon("R", r0, x, m)
                pon("C", 1 / (e.w * r0), m, "0")
                op(m, y, y)
                out.etapas.append(f"polo en {e.w}: RC a masa + seguidor "
                                  f"(R = {r0} Ω, C = {1 / (e.w * r0)} F)")
            x = y
    k = forma.k * signo
    if k != 1:
        if k > 1:
            m, y = nudo(), nudo()
            pon("R", r0 * (k - 1), y, m)
            pon("R", r0, m, "0")
            op(x, m, y)
            out.etapas.append(f"K = {k}: no inversor ({r0 * (k - 1)} Ω / {r0} Ω)")
        elif k > 0:
            m, y = nudo(), nudo()
            pon("R", r0 * (1 - k), x, m)
            pon("R", r0 * k, m, "0")
            op(m, y, y)
            out.etapas.append(f"K = {k}: divisor ({r0 * (1 - k)} Ω, {r0 * k} Ω) + seguidor")
        else:
            m, y = nudo(), nudo()
            pon("R", r0, x, m)
            pon("R", r0 * -k, m, y)
            op("0", m, y)
            out.etapas.append(f"K = {k}: inversor ({r0} Ω, {r0 * -k} Ω)")
        x = y
    out.salida = x
    if traza is not None:
        traza.anade("SOLVE", "SINTESIS", "circuito materializado",
                    despues="; ".join(out.etapas) or "H = 1: un cable",
                    motivo="una etapa con salida de op-amp ideal por factor: sin carga "
                           "entre etapas" + ("" if out.exacto else
                                             "; valores redondeados a 50 cifras"))
    return out


def _serie_tres_cifras(n: int, excepciones: dict) -> tuple:
    """Mantisas de E48/E96/E192 en [10, 100): 10^(i/n) redondeado a 3 cifras, con
    comparaciones enteras exactas (sin coma flotante ni precisión finita): r es el
    mayor entero con (2r − 1)^n ≤ 200^n·10^i, es decir r − 1/2 ≤ 100·10^(i/n) (no
    hay empates: 10^(i/n) es irracional para 0 < i < n). ``excepciones``: i → r de
    la tabla oficial donde no coincide con el redondeo."""
    out = []
    for i in range(n):
        r = 100 if i == 0 else 99
        while (2 * (r + 1) - 1) ** n <= 200 ** n * 10 ** i:
            r += 1
        out.append(Fraction(excepciones.get(i, r), 10))
    return tuple(out)


#: IEC 60063, mantisas en [10, 100). E6 ⊂ E12 ⊂ E24 (tabla: no salen de la
#: fórmula). Desde el 2026-11-09 (novena tanda), E48 ⊂ E96 ⊂ E192 por la fórmula
#: de 3 cifras con la única excepción documentada, i = 185 de E192 (9,20 y no 9,19);
#: contrastadas contra las listas de una fuente secundaria (no la norma misma; ver
#: `tests/test_circuits_sintesis_series_e.py`).
SERIES_E = {
    "E6": (10, 15, 22, 33, 47, 68),
    "E12": (10, 12, 15, 18, 22, 27, 33, 39, 47, 56, 68, 82),
    "E24": (10, 11, 12, 13, 15, 16, 18, 20, 22, 24, 27, 30, 33, 36, 39, 43,
            47, 51, 56, 62, 68, 75, 82, 91),
    "E48": _serie_tres_cifras(48, {}),
    "E96": _serie_tres_cifras(96, {}),
    "E192": _serie_tres_cifras(192, {185: 920}),
}


@dataclass
class Normalizado:
    """El circuito con cada R, C y L en la serie E y lo que eso cambia de H(s)."""

    circuito: object
    entrada: str
    salida: str
    serie: str
    cambios: list = field(default_factory=list)   # (ref, ideal, normalizado, error_rel)
    h: object = None                              # H(s) exacta del circuito normalizado
    desvio_db: Decimal = Decimal(0)               # máx |20·log10|H_n/H_ideal|| en la rejilla
    desvio_fase: Decimal = Decimal(0)             # máx |arg(H_n/H_ideal)| en grados


def valor_e(x: Fraction, serie: str = "E24") -> Fraction:
    """El valor de la serie más cercano **en cociente** (la serie es geométrica):
    minimiza max(c/x, x/c); en empate, el menor."""
    if serie.upper() not in SERIES_E:
        raise EntradaInvalida(f"serie {serie!r}: E6, E12, E24, E48, E96 o E192")
    x = Fraction(x)
    if x <= 0:
        raise EntradaInvalida("la serie E es para valores positivos")
    tabla = SERIES_E[serie.upper()]
    # década: 10^k ≤ x/10 < 10^(k+1) por comparación exacta, sin logaritmos
    k = 0
    while Fraction(10) ** (k + 2) <= x:
        k += 1
    while Fraction(10) ** (k + 1) > x:
        k -= 1
    cands = [Fraction(m) * Fraction(10) ** (k + d) for d in (-1, 0, 1) for m in tabla]
    return min(cands, key=lambda c: (max(c / x, x / c), c))


def normaliza(m: Materializado, serie: str = "E24", forma=None,
              traza: Traza | None = None) -> Normalizado:
    """(2026-11-09, CI-8 para la síntesis) Cada R, C y L de `materializa` a su valor
    de la serie E (`valor_e`); la H(s) del circuito resultante sale exacta del MNA en s
    (`laplace_circuito.tension_en_s`) y, si se da `forma`, el desvío frente a la H
    ideal en una rejilla de 241 frecuencias (de ω_min/100 a 100·ω_max, 40 por
    década). Los op-amps siguen ideales; las tolerancias de fabricación no entran."""
    import dataclasses
    from academic_core.domain.circuits.circuit import Circuit
    from academic_core.domain.circuits.circuits import laplace_circuito as LC
    from academic_core.domain.circuits.circuits.contrato import con_precision
    from academic_core.domain.circuits.units import Quantity
    serie = serie.upper()
    c = Circuit(f"{m.circuito.name} [{serie}]")
    out = Normalizado(c, m.entrada, m.salida, serie)
    for comp in m.circuito.components:
        if comp.type.upper() in ("R", "C", "L"):
            ideal = Fraction(Decimal(comp.value.to_base()))
            nuevo = valor_e(ideal, serie)
            if nuevo != ideal:
                with con_precision():
                    d = Decimal(nuevo.numerator) / Decimal(nuevo.denominator)
                    # el valor de una Quantity va en su unidad (kΩ, nF…), no en base
                    d = d / comp.value.unit.factor
                comp = dataclasses.replace(comp, value=Quantity(d, comp.value.unit))
                out.cambios.append((comp.ref, ideal, nuevo, abs(nuevo - ideal) / ideal))
        c.add(comp)
    c.nets.update(m.circuito.nets)
    out.h = LC.tension_en_s(c, m.salida, escalon=False)
    if forma is not None:
        out.desvio_db, out.desvio_fase = _desvio(out.h, forma)
    if traza is not None:
        traza.anade("SOLVE", "SINTESIS", f"valores en {serie}",
                    despues=f"{len(out.cambios)} cambiados; desvío {out.desvio_db:.4g} dB, "
                            f"{out.desvio_fase:.4g}°",
                    motivo="la serie E más cercana en cociente; H(s) recalculada exacta")
    return out


def _desvio(h_n, forma) -> tuple:
    """Máximo desvío de módulo (dB) y fase (°) de H_n frente a la forma ideal."""
    from academic_core.domain.circuits.circuits.bode import _h_compleja
    from academic_core.domain.circuits.circuits.contrato import con_precision
    from academic_core.domain.circuits.math.decimal_complex import DecimalComplex
    from academic_core.domain.circuits.math.trig import decimal_pi, make_context
    ws = [e.w for e in forma.esquinas] or [Fraction(1)]
    lo, hi = min(ws) / 100, max(ws) * 100
    peor_db, peor_f = Decimal(0), Decimal(0)
    with con_precision():
        ctx = make_context()
        lo_d = Decimal(lo.numerator) / Decimal(lo.denominator)
        dec = (Decimal(hi.numerator) / Decimal(hi.denominator) / lo_d).log10()
        n = int(dec * 40) + 1
        for i in range(n + 1):
            w = lo_d * Decimal(10) ** (dec * i / n)
            jw = DecimalComplex(Decimal(0), w)

            def ev(p):
                acc = DecimalComplex(Decimal(0), Decimal(0))
                for coef in p:
                    acc = acc * jw + DecimalComplex(Decimal(coef.numerator) / Decimal(coef.denominator), Decimal(0))
                return acc
            r = ev(h_n.num) / ev(h_n.den) / _h_compleja(forma, w)
            mod = r.modulus()
            mod = mod if isinstance(mod, Decimal) else Decimal(mod.numerator) / Decimal(mod.denominator)
            db = abs(20 * mod.log10())
            fa = r.phase()
            fa = fa if isinstance(fa, Decimal) else Decimal(fa.numerator) / Decimal(fa.denominator)
            fa = abs(fa) * 180 / decimal_pi(ctx)
            peor_db, peor_f = max(peor_db, db), max(peor_f, fa)
    return +peor_db, +peor_f


__all__ = ["Lectura", "HsCompatible", "Materializado", "Normalizado", "SERIES_E",
           "sintesis_inversa", "sketch_rc", "materializa", "normaliza", "valor_e"]
