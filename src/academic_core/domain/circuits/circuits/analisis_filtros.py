# SPDX-License-Identifier: MIT
"""Notch y tipo de respuesta de un filtro según sus componentes (CI-AC-39, CI-AC-41).

* ``calc_notch`` / ``reconoce_notch`` / ``calc_twin_t`` (AC-39): un rechazo de banda exige
  **ceros de transmisión sobre el eje imaginario** ``s = ±jω_n``. Se buscan de forma
  exacta como raíces comunes de la parte real y la imaginaria de ``N(jω)`` (MCD de dos
  polinomios en ``x = ω²``), sobre la ``H(s)`` racional exacta del circuito.
* ``calc_sallen_key`` / ``calc_sallen_key_relacion`` (AC-41): ``H(s)`` del Sallen-Key
  paso bajo con ``K = 1 + R4/R3``; ``ω₀``, ``Q``, polos, estabilidad y pico.

Segundo camino: el circuito real (con op-amp ideal) resuelto en frecuencia con
``solve_ac``, y la profundidad del valle por búsqueda numérica del mínimo de ``|H|``.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.calc_dispositivos import _num, _q
from academic_core.domain.circuits.circuits.calculadoras import (
    CALC, Calculadora, _res, registra,
)
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, Traza, con_precision,
)
from academic_core.domain.circuits.math.trig import (
    decimal_pi, decimal_sqrt,
)
from academic_core.domain.circuits.units import Quantity, parse_unit

Poli = tuple
_F = Fraction


def _dec(f: Fraction) -> Decimal:
    return Decimal(f.numerator) / Decimal(f.denominator)


def _limpia(p) -> list:
    p = [Fraction(c) for c in p]
    while len(p) > 1 and p[0] == 0:
        p.pop(0)
    return p


def _eval(p, x):
    acc = 0
    for c in p:
        acc = acc * x + c
    return acc


# ---------------------------------------------------------------------------
# Polinomios en x = ω²: N(jω) = E(ω²) + jω·O(ω²)
# ---------------------------------------------------------------------------

def _partes(num) -> tuple:
    """``(E, O)`` en ``x = ω²`` (mayor a menor grado) de ``N(jω)``."""
    n = _limpia(num)
    grado = len(n) - 1
    e, o = {}, {}
    for i, c in enumerate(n):
        k = grado - i                       # potencia de s
        signo = -1 if (k // 2) % 2 else 1
        if k % 2 == 0:
            e[k // 2] = e.get(k // 2, 0) + signo * c
        else:
            o[(k - 1) // 2] = o.get((k - 1) // 2, 0) + signo * c

    def pol(d):
        if not d:
            return [Fraction(0)]
        g = max(d)
        return _limpia([d.get(g - i, Fraction(0)) for i in range(g + 1)])
    return pol(e), pol(o)


def _resto(a: list, b: list) -> list:
    a = a[:]
    while len(a) >= len(b) and any(a):
        q = a[0] / b[0]
        for i in range(len(b)):
            a[i] -= q * b[i]
        a.pop(0)
        while len(a) > 1 and a[0] == 0:
            a.pop(0)
        if not a:
            return [Fraction(0)]
    return _limpia(a) if a else [Fraction(0)]


def _mcd(a: list, b: list) -> list:
    a, b = _limpia(a), _limpia(b)
    if a == [0]:
        return b
    while b != [0] and any(b):
        a, b = b, _resto(a, b)
    return [c / a[0] for c in a]


def _raices_positivas(g: list) -> list:
    """Raíces reales positivas de ``g`` (grado ≤ 2), como ``Decimal``."""
    g = _limpia(g)
    gr = len(g) - 1
    if gr == 0:
        return []
    if gr == 1:
        r = -g[1] / g[0]
        return [_dec(r)] if r > 0 else []
    if gr == 2:
        a, b, c = g
        disc = b * b - 4 * a * c
        if disc < 0:
            return []
        s = decimal_sqrt(_dec(disc))
        raices = [(-_dec(b) + s) / (2 * _dec(a)), (-_dec(b) - s) / (2 * _dec(a))]
        return sorted(r for r in raices if r > 0)
    raise EntradaInvalida(f"MCD de grado {gr}: más de dos frecuencias de rechazo candidatas; "
                          f"fuera del alcance exacto")


def ceros_sobre_el_eje(num) -> list:
    """Frecuencias ``ω_n > 0`` (rad/s) con ``N(jω_n) = 0`` exacto."""
    e, o = _partes(num)
    if e == [0] and o == [0]:
        raise EntradaInvalida("numerador nulo")
    if o == [0]:
        g = e
    elif e == [0]:
        g = o
    else:
        g = _mcd(e, o)
    return [decimal_sqrt(x) for x in _raices_positivas(g)]


# ---------------------------------------------------------------------------
# CI-AC-39
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-notch", "filtros", "Rechazo de banda (notch): ceros sobre el eje",
    (("num", "coef"), ("den", "coef")),
    ("es_notch", "wn", "fn", "wp", "Q", "H(jwn)", "Hdc", "Hinf"),
    "H(s) racional exacta; N(jω) = E(ω²) + jω·O(ω²)",
    "H propia; denominador sin ceros sobre el eje en ω_n",
    "evaluación exacta de N(jω_n) y barrido del mínimo de |H|", "AC"))


def _modulo(num, den, w: Decimal) -> Decimal:
    """``|H(jω)|`` con coeficientes en potencias descendentes.

    No calcula la fase: todos los usos de esta función (barrido del mínimo y
    contrastes con el MNA) solo comparan módulos, y el ``decimal_atan2`` de 50
    cifras era la mayor parte del tiempo del barrido del Twin-T.
    """
    def horner(p):
        re, im = Decimal(0), Decimal(0)
        for c in p:
            re, im = -im * w + _dec(c), re * w
        return re, im
    nr, ni = horner(num)
    dr, di = horner(den)
    d2 = dr * dr + di * di
    hr, hi = (nr * dr + ni * di) / d2, (ni * dr - nr * di) / d2
    return decimal_sqrt(hr * hr + hi * hi)


def _minimo_modulo(num, den, w_lo: Decimal, w_hi: Decimal) -> tuple:
    """Mínimo de ``|H(jω)|`` en ``[w_lo, w_hi]`` por barrido logarítmico + sección áurea."""
    n = 400
    razon = (w_hi / w_lo) ** (Decimal(1) / n)
    pts = [w_lo * razon ** k for k in range(n + 1)]
    mods = [_modulo(num, den, w) for w in pts]
    i = min(range(len(mods)), key=lambda k: mods[k])
    a, b = pts[max(i - 1, 0)], pts[min(i + 1, n)]
    phi = (decimal_sqrt(5) - 1) / 2
    for _ in range(120):
        c, d = b - phi * (b - a), a + phi * (b - a)
        if _modulo(num, den, c) < _modulo(num, den, d):
            b = d
        else:
            a = c
    w = (a + b) / 2
    return w, _modulo(num, den, w)


def calc_notch(num, den):
    """Clasifica ``H(s)``: ¿hay rechazo exacto?, dónde, con qué ``Q`` y qué ganancias."""
    calc = CALC["CI-CALC-notch"]
    N, Dn = _limpia(_frac_lista(num, "numerador")), _limpia(_frac_lista(den, "denominador"))
    if len(N) > len(Dn):
        raise EntradaInvalida("H(s) debe ser propia")
    if all(c == 0 for c in Dn):
        raise EntradaInvalida("denominador nulo")
    if all(c == 0 for c in N):
        raise EntradaInvalida("numerador nulo: H ≡ 0 no tiene frecuencia de rechazo, rechaza todo")
    tr = Traza()
    with con_precision():
        ceros = ceros_sobre_el_eje(N) if len(N) > 1 else []
        e, o = _partes(N)
        tr.anade("condicion", "rechazo exacto ⇔ N(jω_n) = 0 con ω_n > 0",
                 despues=("ceros en ±j·" + ", ±j·".join(str(w) for w in ceros)) if ceros
                 else "el numerador no se anula sobre el eje imaginario",
                 motivo="el rechazo total exige cancelación entre dos caminos de transmisión: "
                        "un cero de transmisión sobre el eje imaginario")
        wp = q = None
        if len(Dn) == 3:
            wp2 = Dn[2] / Dn[0]
            wp = decimal_sqrt(_dec(wp2)) if wp2 > 0 else None
            if wp is not None and Dn[1] != 0:
                q = decimal_sqrt(_dec(Dn[2] * Dn[0])) / _dec(Dn[1])
        hdc = Fraction(N[-1], 1) / Dn[-1] if Dn[-1] != 0 else None
        hinf = (N[0] / Dn[0]) if len(N) == len(Dn) else Fraction(0)
        valores = []
        for w in ceros:
            mod = _modulo(N, Dn, w)
            valores.append(mod)
        profundidad = None
        if not ceros and len(N) >= 3:
            # ceros complejos cerca del eje: el valle es finito. Frecuencia de referencia:
            # media geométrica de las raíces del denominador, (a₀/aₙ)^(1/n)
            cociente = abs(Dn[-1] / Dn[0])
            if cociente > 0:
                w_ref = _dec(cociente) ** (Decimal(1) / (len(Dn) - 1))
                wmin, mmin = _minimo_modulo(N, Dn, w_ref / 100, w_ref * 100)
                profundidad = (wmin, mmin)
    # segundo camino: evaluación exacta de la parte real e imaginaria en cada ω_n
    ok = True
    det = "N(jω_n) se anula en las dos partes" if ceros else "no hay ω_n que comprobar"
    with con_precision():
        for w in ceros:
            x = w * w
            re = sum(_dec(c) * x ** (len(e) - 1 - i) for i, c in enumerate(e))
            im = sum(_dec(c) * x ** (len(o) - 1 - i) for i, c in enumerate(o))
            den_mod = _modulo(Dn, [Fraction(1)], w)
            if abs(re) > Decimal("1e-30") * max(Decimal(1), abs(_dec(e[0]))) \
                    or abs(im) > Decimal("1e-30") * max(Decimal(1), abs(_dec(o[0]))) or den_mod == 0:
                ok, det = False, f"DIFIERE: N(jω_n) = {re} + j{im}"
    return _res(calc, "N(jω) = E(ω²) + jω·O(ω²) = 0",
                {"es_notch": bool(ceros), "wn": ceros[0] if ceros else None,
                 "fn": ceros[0] / (2 * decimal_pi()) if ceros else None,
                 "ceros_eje": ceros, "H_en_wn": valores[0] if valores else None,
                 "wp": wp, "Q": q, "Hdc": hdc, "Hinf": hinf,
                 "profundidad_finita": profundidad,
                 "profundidad_db": None if ceros else (None if profundidad is None else
                                                       20 * (profundidad[1].log10()))},
                f"N={N}, D={Dn}", tr, ok, det, "rad/s",
                hipotesis=("H racional exacta", "ω_n > 0"))


def _frac_lista(coefs, que):
    out = []
    for c in coefs:
        if isinstance(c, (bool, float)):
            raise EntradaInvalida(f"{que}: coeficiente {c!r} no admitido (usa texto, int o Fraction)")
        try:
            out.append(c if isinstance(c, Fraction) else Fraction(str(c).strip().replace(",", ".")))
        except (ValueError, ZeroDivisionError) as exc:
            raise EntradaInvalida(f"{que}: {c!r} no es un número racional") from exc
    if not out:
        raise EntradaInvalida(f"{que} vacío")
    return out


def h_de_circuito(circuito: Circuit, nodo: str) -> tuple:
    """``(num, den)`` exactos de ``V(nodo)/V_fuente`` (una sola fuente V, valor distinto de 0)."""
    from academic_core.domain.circuits.circuits.laplace_circuito import tension_en_s
    fuentes = [c for c in circuito.components if c.type.upper() == "V"]
    if len(fuentes) != 1:
        raise EntradaInvalida("se necesita exactamente una fuente de tensión de entrada")
    v = fuentes[0].value.to_base()
    if v == 0:
        raise EntradaInvalida("la fuente de entrada vale 0 V")
    r = tension_en_s(circuito, nodo, escalon=False)
    vf = Fraction(v)
    return tuple(c / vf for c in r.num), tuple(r.den)


def reconoce_notch(circuito: Circuit, nodo_salida: str):
    """Calcula ``H(s)`` del circuito y dice si puede rechazar una banda, y dónde."""
    num, den = h_de_circuito(circuito, nodo_salida)
    return calc_notch(num, den)


def _q_ohm(v: Decimal) -> Quantity:
    return Quantity(v, parse_unit("ohm"))


def circuito_twin_t(r: Decimal, c: Decimal, desajuste: Decimal = Decimal(0)) -> Circuit:
    """Twin-T pasivo: R–R con 2C a masa y C–C con R/2 (·(1+δ)) a masa; salida sin carga."""
    ci = Circuit("twin-t")
    ci.add(Component("V1", "V", Quantity(Decimal(1), parse_unit("V")), {"+": "in", "-": "0"},
                     parameters={"ac_mag": Quantity(Decimal(1), parse_unit("V")),
                                 "ac_phase": Decimal(0)}))
    cap = lambda v: Quantity(v, parse_unit("F"))
    ci.add(Component("R1", "R", _q_ohm(r), {"1": "in", "2": "n1"}))
    ci.add(Component("R2", "R", _q_ohm(r), {"1": "n1", "2": "out"}))
    ci.add(Component("C3", "C", cap(2 * c), {"1": "n1", "2": "0"}))
    ci.add(Component("C1", "C", cap(c), {"1": "in", "2": "n2"}))
    ci.add(Component("C2", "C", cap(c), {"1": "n2", "2": "out"}))
    ci.add(Component("R3", "R", _q_ohm(r / 2 * (1 + desajuste)), {"1": "n2", "2": "0"}))
    return ci


registra(Calculadora(
    "CI-CALC-twin-t", "filtros", "Twin-T pasivo",
    (("R", "ohm"), ("C", "F"), ("desajuste", "1")),
    ("H(s)", "wn", "fn", "Q", "profundidad"),
    "H = (R²C²s²+1)/(R²C²s²+4RCs+1); salida sin carga",
    "componentes ideales; R/2 y 2C exactos para el rechazo total",
    "MNA en frecuencia del circuito real (solve_ac)", "AC"))


def calc_twin_t(r: str, c: str, desajuste: str = "0"):
    """Twin-T: ``ω_n = 1/(RC)``, ``Q = 1/4`` y profundidad finita si se desajusta ``R/2``."""
    calc = CALC["CI-CALC-twin-t"]
    R_, C_ = _q(r, "ohm", "R"), _q(c, "F", "C")
    delta = _num(desajuste, "desajuste")
    if R_ <= 0 or C_ <= 0 or delta <= -1:
        raise EntradaInvalida("R > 0, C > 0 y desajuste > −1")
    circ = circuito_twin_t(R_, C_, delta)
    num, den = h_de_circuito(circ, "out")
    inf = calc_notch(num, den)
    tr = Traza()
    with con_precision():
        w0 = 1 / (R_ * C_)
        tr.anade("caminos", "paso-bajo (R–R, 2C) en paralelo con paso-alto (C–C, R/2)",
                 despues=f"ω_n = 1/(RC) = {w0} rad/s",
                 motivo="el notch nace de cancelar dos caminos de transmisión en paralelo")
        tr.anade("H", "H = (s²+ω₀²)/(s²+4ω₀s+ω₀²), Q = 1/4",
                 despues="rechazo total solo con R/2 y 2C exactos",
                 motivo="si los componentes se desajustan el cero deja el eje y el valle es finito")
    ok, det = _twin_t_vs_mna(circ, num, den)
    ex = inf.valor
    if delta == 0:
        ok = ok and ex["es_notch"] and abs(ex["wn"] - w0) <= Decimal("1e-30") * w0
        profundidad = None
    else:
        profundidad = ex["profundidad_db"]
    return _res(calc, "H = (R²C²s²+1)/(R²C²s²+4RCs+1)",
                {"num": num, "den": den, "wn": w0, "fn": w0 / (2 * decimal_pi()),
                 "Q": Decimal(1) / 4, "es_notch": ex["es_notch"],
                 "profundidad_db": profundidad, "analisis": ex},
                f"R={r}, C={c}, desajuste={desajuste}", tr, ok, det, "rad/s",
                hipotesis=("salida sin carga",))


def _twin_t_vs_mna(circ, num, den) -> tuple:
    from academic_core.domain.circuits.ac import magnitude, solve_ac
    try:
        peor = Decimal(0)
        w_ref = _frecuencias_de(circ)
        for w in w_ref:
            f = w / (2 * decimal_pi())
            s = solve_ac(circ, Quantity(f, parse_unit("Hz")))
            mod_mna = magnitude(s.voltage_of("out"))
            mod_h = _modulo(num, den, w)
            peor = max(peor, abs(mod_mna - mod_h) / max(Decimal("1e-3"), mod_h, mod_mna))
        ok = peor <= Decimal("1e-15")
        return ok, (f"solve_ac coincide con la H(s) exacta (desviación máxima {peor})" if ok
                    else f"DIFIERE: desviación {peor}")
    except Exception as exc:
        return False, f"el MNA no resolvió el circuito: {exc}"


def _frecuencias_de(circ) -> list:
    r = next(c for c in circ.components if c.ref == "R1").value.to_base()
    cc = next(c for c in circ.components if c.ref == "C1").value.to_base()
    w0 = 1 / (r * cc)
    return [w0 * Decimal(k) for k in ("0.1", "0.5", "0.9", "1", "1.1", "2", "10")]


# ---------------------------------------------------------------------------
# CI-AC-41
# ---------------------------------------------------------------------------

registra(Calculadora(
    "CI-CALC-sallen-key", "filtros", "Sallen-Key paso bajo: tipo de respuesta",
    (("R1", "ohm"), ("R2", "ohm"), ("C1", "F"), ("C2", "F"), ("R3", "ohm"), ("R4", "ohm")),
    ("H(s)", "K", "w0", "Q", "polos", "estable", "tipo", "pico"),
    "C1 de realimentación (nodo A a la salida), C2 a masa; K = 1 + R4/R3; op-amp ideal",
    "op-amp ideal en zona lineal; sin saturación",
    "MNA en frecuencia del circuito con op-amp ideal (solve_ac) y Routh", "AC"))


def _poles(a2: Decimal, a1: Decimal, a0: Decimal) -> tuple:
    disc = a1 * a1 - 4 * a2 * a0
    if disc >= 0:
        s = decimal_sqrt(disc)
        return ((-a1 + s) / (2 * a2), Decimal(0)), ((-a1 - s) / (2 * a2), Decimal(0))
    s = decimal_sqrt(-disc)
    return ((-a1 / (2 * a2), s / (2 * a2)), (-a1 / (2 * a2), -s / (2 * a2)))


def _tipo(a1: Decimal, q: Decimal | None) -> str:
    if a1 < 0:
        return "inestable (polos en el semiplano derecho: oscilación creciente)"
    if a1 == 0:
        return "oscilador marginal (polos sobre el eje imaginario)"
    if q < Decimal("0.5"):
        return "sobreamortiguada (dos polos reales)"
    if q == Decimal("0.5"):
        return "amortiguamiento crítico (polo real doble)"
    umbral = 1 / decimal_sqrt(2)
    if q < umbral:
        return "subamortiguada sin pico"
    if abs(q - umbral) <= Decimal("1e-30"):
        return "Butterworth (máximamente plana)"
    return "subamortiguada con pico de resonancia"


def _circuito_sk(r1, r2, c1, c2, r3, r4) -> Circuit:
    ci = Circuit("sallen-key")
    ci.add(Component("V1", "V", Quantity(Decimal(1), parse_unit("V")), {"+": "in", "-": "0"},
                     parameters={"ac_mag": Quantity(Decimal(1), parse_unit("V")),
                                 "ac_phase": Decimal(0)}))
    cap = lambda v: Quantity(v, parse_unit("F"))
    ci.add(Component("R1", "R", _q_ohm(r1), {"1": "in", "2": "a"}))
    ci.add(Component("R2", "R", _q_ohm(r2), {"1": "a", "2": "b"}))
    ci.add(Component("C1", "C", cap(c1), {"1": "a", "2": "out"}))
    ci.add(Component("C2", "C", cap(c2), {"1": "b", "2": "0"}))
    if r4 == 0:
        # K = 1: con R4 = 0 la salida va directa a la entrada inversora (un
        # seguidor); una resistencia de 0 Ω no se puede estampar en el MNA y
        # el contraste salía «DIFIERE» para un resultado correcto.
        ci.add(Component("O1", "O", None, {"o": "out", "+": "b", "-": "out"}))
        return ci
    ci.add(Component("O1", "O", None, {"o": "out", "+": "b", "-": "n"}))
    ci.add(Component("R3", "R", _q_ohm(r3), {"1": "n", "2": "0"}))
    ci.add(Component("R4", "R", _q_ohm(r4), {"1": "out", "2": "n"}))
    return ci


def calc_sallen_key(r1: str, r2: str, c1: str, c2: str, r3: str, r4: str):
    """``H(s) = K/(R1R2C1C2 s² + [C2(R1+R2)+R1C1(1−K)]s + 1)`` con su clasificación."""
    calc = CALC["CI-CALC-sallen-key"]
    R1, R2 = _q(r1, "ohm", "R1"), _q(r2, "ohm", "R2")
    C1, C2 = _q(c1, "F", "C1"), _q(c2, "F", "C2")
    R3, R4 = _q(r3, "ohm", "R3"), _q(r4, "ohm", "R4")
    if min(R1, R2, C1, C2, R3) <= 0 or R4 < 0:
        raise EntradaInvalida("R1, R2, C1, C2, R3 > 0 y R4 ≥ 0")
    tr = Traza()
    with con_precision():
        K = 1 + R4 / R3
        a2 = R1 * R2 * C1 * C2
        a1 = C2 * (R1 + R2) + R1 * C1 * (1 - K)
        a0 = Decimal(1)
        w0 = 1 / decimal_sqrt(a2)
        q = decimal_sqrt(a2) / a1 if a1 > 0 else None
        polos = _poles(a2, a1, a0)
        estable = a1 > 0                          # 2.º orden: todos los coeficientes > 0
        tipo = _tipo(a1, q)
        pico = None
        if estable and q > 1 / decimal_sqrt(2):
            wp = w0 * decimal_sqrt(1 - 1 / (2 * q * q))
            pico = {"w": wp, "ganancia": K * q / decimal_sqrt(1 - 1 / (4 * q * q)),
                    "sobre_asintota_db": 20 * (q).log10()}
        tr.anade("ganancia", "K = 1 + R4/R3", despues=f"K = {K}",
                 motivo="el no inversor fija la ganancia en continua y también la realimentación "
                        "positiva a través de C1")
        tr.anade("H", "H = K/(R1R2C1C2 s² + [C2(R1+R2)+R1C1(1−K)]s + 1)",
                 despues=f"ω₀ = {w0} rad/s, a₁ = {a1}" + (f", Q = {q}" if q else ""),
                 motivo="el coeficiente de s se reduce al crecer K: la realimentación positiva "
                        "resta amortiguamiento")
        tr.anade("estabilidad", "Routh de 2.º orden: a₂, a₁, a₀ > 0",
                 despues="estable" if estable else "NO estable", motivo=tipo)
    num = (Fraction(K), )                                  # K · 1
    den = (Fraction(a2), Fraction(a1), Fraction(1))
    ok, det = _sk_vs_mna(R1, R2, C1, C2, R3, R4, K, a2, a1)
    return _res(calc, "Q = √(R1R2C1C2)/[C2(R1+R2)+R1C1(1−K)]",
                {"K": K, "num": num, "den": den, "w0": w0, "f0": w0 / (2 * decimal_pi()),
                 "Q": q, "polos": polos, "estable": estable, "tipo": tipo, "pico": pico,
                 "a1": a1},
                f"R1={r1}, R2={r2}, C1={c1}, C2={c2}, R3={r3}, R4={r4}", tr, ok, det, "rad/s",
                hipotesis=("op-amp ideal", "zona lineal"))


def _sk_vs_mna(R1, R2, C1, C2, R3, R4, K, a2, a1) -> tuple:
    from academic_core.domain.circuits.ac import magnitude, solve_ac
    circ = _circuito_sk(R1, R2, C1, C2, R3, R4)
    w0 = 1 / decimal_sqrt(a2)
    try:
        peor = Decimal(0)
        # con a₁ = 0 el polo cae justo en ω₀: ahí ni H ni el MNA están definidos
        ks = ("0.05", "0.3", "0.7", "0.999", "1.001", "1.4", "3", "20") if a1 == 0 else \
            ("0.05", "0.3", "0.7", "1", "1.4", "3", "20")
        for k in ks:
            w = w0 * Decimal(k)
            f = w / (2 * decimal_pi())
            s = solve_ac(circ, Quantity(f, parse_unit("Hz")))
            mod_mna = magnitude(s.voltage_of("out"))
            mod_h = _modulo([Fraction(K)], [Fraction(a2), Fraction(a1), Fraction(1)], w)
            peor = max(peor, abs(mod_mna - mod_h) / max(Decimal("1e-3"), mod_h))
        ok = peor <= Decimal("1e-15")
        return ok, (f"solve_ac con op-amp ideal coincide (desviación máxima {peor})" if ok
                    else f"DIFIERE: desviación {peor}")
    except Exception as exc:
        return False, f"el MNA no resolvió el circuito: {exc}"


registra(Calculadora(
    "CI-CALC-sallen-key-relacion", "filtros", "Efecto de R4/R3 en un Sallen-Key con R1=R2 y C1=C2",
    (("R", "ohm"), ("C", "F"), ("relaciones", "lista")),
    ("filas", "umbral_oscilacion"),
    "R1 = R2 = R, C1 = C2 = C; K = 1 + R4/R3, Q = 1/(3 − K)",
    "op-amp ideal", "cada fila recalculada con calc_sallen_key (MNA con op-amp)", "AC"))


def calc_sallen_key_relacion(r: str, c: str, relaciones):
    """Tabla ``R4/R3 → K, Q, polos, tipo, estabilidad`` y el umbral ``R4/R3 = 2``."""
    calc = CALC["CI-CALC-sallen-key-relacion"]
    if not relaciones:
        raise EntradaInvalida("faltan relaciones R4/R3")
    filas, ok_todas = [], True
    tr = Traza()
    for rel in relaciones:
        rr = _num(str(rel), "R4/R3")
        if rr < 0:
            raise EntradaInvalida("R4/R3 ≥ 0")
        with con_precision():
            r4 = f"{rr * _q(r, 'ohm', 'R')} ohm"
        res = calc_sallen_key(r, r, c, c, r, r4)         # R3 = R, R4 = (R4/R3)·R
        ok_todas = ok_todas and res.sello.ok
        v = res.valor
        with con_precision():
            q_teor = None if rr >= 2 else 1 / (3 - v["K"])
        filas.append({"relacion": rr, "K": v["K"], "Q": v["Q"], "Q_teorico": q_teor,
                      "polos": v["polos"], "estable": v["estable"], "tipo": v["tipo"]})
    tr.anade("umbral", "Q = 1/(3 − K) con R1=R2 y C1=C2",
             despues="estable ⇔ K < 3 ⇔ R4/R3 < 2", motivo="con C1=C2 y R1=R2 el coeficiente de s "
             "vale (3 − K)·RC: se anula con R4/R3 = 2 y cambia de signo por encima")
    return _res(calc, "Q = 1/(3 − K)", {"filas": filas, "umbral_oscilacion": Decimal(2)},
                f"R={r}, C={c}, R4/R3 ∈ {list(relaciones)}", tr, ok_todas,
                "cada fila coincide con el MNA con op-amp ideal" if ok_todas else "DIFIERE",
                "rad/s", hipotesis=("R1=R2", "C1=C2"))


__all__ = ["calc_notch", "reconoce_notch", "calc_twin_t", "h_de_circuito", "ceros_sobre_el_eje",
           "circuito_twin_t", "calc_sallen_key", "calc_sallen_key_relacion"]
