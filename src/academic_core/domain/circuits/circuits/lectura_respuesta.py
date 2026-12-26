# SPDX-License-Identifier: MIT
"""Leer una respuesta como se escribe a mano: magnitudes con prefijo, x(t) con sus constantes de
tiempo y H(s) con sus polos, ceros y ganancias.

El resolutor da fracciones exactas y fórmulas internas (``10 + (0 − 10)·e^(−(t−0)/(1/1000))``,
``cosh(√249000000000·t)``). Aquí no se resuelve nada: se toma lo ya resuelto y se escribe en la forma
de un libro, o se sacan de H(s) las cantidades que la describen. Los números de estas formas están
redondeados (4 cifras); el valor exacto sigue en la respuesta del motor.
"""

from __future__ import annotations

import math
from decimal import ROUND_HALF_UP, Decimal, localcontext
from fractions import Fraction

_PREFIJOS = {-15: "f", -12: "p", -9: "n", -6: "µ", -3: "m", 0: "", 3: "k", 6: "M", 9: "G", 12: "T"}


def _redondea(v: float, cifras: int) -> float:
    """A ``cifras`` significativas y el medio hacia fuera, como en clase: 10,125 → 10,13 (``format`` da 10,12)."""
    d = Decimal(repr(v))
    return float(d.quantize(Decimal(1).scaleb(d.adjusted() - cifras + 1), rounding=ROUND_HALF_UP)) if v else 0.0


def numero(x, cifras: int = 4) -> str:
    """``0.0075`` → ``0,0075``; muy grande o muy pequeño, ``1,2·10⁻⁹``. Coma decimal y «−»."""
    v = float(x)
    if v == 0:
        return "0"
    if not math.isfinite(v):
        return "∞" if v > 0 else "−∞" if v < 0 else "—"
    v = _redondea(v, cifras)
    e = math.floor(math.log10(abs(v)))
    if -4 <= e < 6:
        t = f"{float(f'{v:.{cifras}g}'):f}".rstrip("0").rstrip(".")
        if e >= cifras:
            t = f"{float(f'{v:.{cifras}g}'):.0f}"
        return t.replace(".", ",").replace("-", "−")
    m, exp = f"{v:.{cifras - 1}e}".split("e")
    if "." in m:
        m = m.rstrip("0").rstrip(".")
    pot = str(int(exp)).translate(str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹"))
    return f"{m}·10{pot}".replace(".", ",").replace("-", "−")


def magnitud(x, unidad: str, cifras: int = 4) -> str:
    """``magnitud(0.00125, "A")`` → ``1,25 mA``. Sin prefijo si no hay unidad o se sale de f…T."""
    v = float(x)
    if v == 0:
        return f"0 {unidad}".strip()
    if math.isfinite(v):
        v = _redondea(v, cifras)
    if not math.isfinite(v) or not unidad or unidad in ("°", "dB", "%"):
        return f"{numero(v, cifras)} {unidad}".strip()
    e = math.floor(math.log10(abs(float(f"{v:.{cifras}g}"))) / 3 + 1e-12) * 3
    if e not in _PREFIJOS:
        return f"{numero(v, cifras)} {unidad}".strip()
    return f"{numero(v / 10.0 ** e, cifras)} {_PREFIJOS[e]}{unidad}"


def _suma(partes: list) -> str:
    """``[("+", "a"), ("−", "b")]`` → ``a − b``."""
    out = ""
    for signo, t in partes:
        out += (("−" if signo == "−" else "") if not out else f" {signo} ") + t
    return out or "0"


def _con_signo(v: float, texto: str) -> tuple:
    return ("−" if v < 0 else "+", texto)


def _exp(ritmo: float) -> str:
    """``e^(−t/τ)`` con τ escrita; ``ritmo`` es la parte real del polo (s⁻¹)."""
    if ritmo < 0:
        return f"e^(−t/{magnitud(-1 / ritmo, 's')})"
    return f"e^({numero(ritmo)}·t)"


def _modos(t) -> list:
    """``[((Re c, Im c), (Re p, Im p), m)]`` de un sumando c·t^m·e^(pt), venga de fracciones exactas o de Aberth."""
    if hasattr(t, "modos_complejos"):
        return [((float(cr), float(ci)), (float(pr), float(pi)), m) for (cr, ci), (pr, pi), m in t.modos_complejos()]
    return [((float(c.re), float(c.im)), (float(p.re), float(p.im)), m) for c, p, m in zip(t.residuos, t.polos, t.potencias)]


def formula_temporal(tramo, unidad: str) -> str:
    """El x(t) de un ``TramoResuelto``, t medido desde el inicio del tramo; ``""`` si no se sabe."""
    if tramo.tau is not None and tramo.xinf is not None:
        fin, dif = float(tramo.xinf), float(tramo.x0) - float(tramo.xinf)
        partes = [_con_signo(fin, magnitud(abs(fin), unidad))] if fin else []
        if dif:
            partes.append(_con_signo(dif, f"{magnitud(abs(dif), unidad)}·{_exp(-1 / float(tramo.tau))}"))
        return _suma(partes) if partes else f"0 {unidad}"
    try:
        modos = []
        for t in tramo.terminos:
            resp = getattr(t, "resp", None)      # con diodos: la respuesta del tramo, con su propio origen de tiempo
            if resp is None:
                modos += _modos(t)
                continue
            if t.t_ini != resp.t0:
                return ""                        # empezó antes que el tramo: la fórmula sería de otro reloj
            for x in resp.terminos:
                modos += _modos(x)
            for w, re_, im in resp.senos:        # Re[P·e^(jωt)] con t absoluto → desde el inicio del tramo
                giro = float(w) * float(t.t_ini)
                p = complex(float(re_), float(im)) * complex(math.cos(giro), math.sin(giro))
                modos.append(((p.real, p.imag), (0.0, float(w)), 0))
    except Exception:  # noqa: BLE001 — sin modos sueltos queda la fórmula del motor
        return ""
    escala = max((math.hypot(*c) for c, _p, _m in modos), default=0.0)
    rapido = max((math.hypot(*p) for _c, p, _m in modos), default=0.0)
    partes = []
    for (cr, ci), (pr, pi), m in modos:
        if math.hypot(cr, ci) <= 1e-12 * escala:
            continue
        pr = 0.0 if abs(pr) <= 1e-12 * rapido else pr
        pi = 0.0 if abs(pi) <= 1e-12 * rapido else pi
        pot = f"·t^{m}" if m > 1 else "·t" if m else ""
        cola = pot + (f"·{_exp(pr)}" if pr else "")
        uni = unidad if not m else f"{unidad}/s" + (str(m).translate(str.maketrans("23456", "²³⁴⁵⁶")) if m > 1 else "")
        if not pi:
            partes.append(_con_signo(cr, magnitud(abs(cr), uni) + cola))
            continue
        # Re((cr + j·ci)·e^(jωt)) = A·cos(ωt + φ)
        fase = math.degrees(math.atan2(ci, cr))
        signo = 1.0
        if abs(fase) > 90:
            signo, fase = -1.0, fase - math.copysign(180, fase)
        giro = "" if abs(fase) < 5e-3 else f" {'−' if fase < 0 else '+'} {numero(abs(fase))}°"
        partes.append(_con_signo(signo, f"{magnitud(math.hypot(cr, ci), uni)}{cola}"
                                        f"·cos({magnitud(abs(pi), 'rad/s')}·t{giro})"))
    return _suma(partes) if partes else f"0 {unidad}"


# --------------------------------------------------------------------------- H(s)

def coeficientes(poli: dict) -> list | None:
    """Los coeficientes en s (de mayor a menor grado) de un polinomio del MNA simbólico; ``None`` si
    queda algún símbolo."""
    if any(v != "s" for m in poli for v, _e in m):
        return None
    grado = max((dict(m).get("s", 0) for m in poli), default=0)
    out = [Fraction(0)] * (grado + 1)
    for m, c in poli.items():
        out[grado - dict(m).get("s", 0)] = Fraction(c)
    return out


def _polinomio(c: list) -> str:
    n, partes = len(c) - 1, []
    for k, a in enumerate(c):
        if not a:
            continue
        g = n - k
        s = "" if g == 0 else "s" if g == 1 else "s" + str(g).translate(str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹"))
        cuerpo = s if s and abs(a) == 1 else numero(abs(a)) + ("·" + s if s else "")
        partes.append(_con_signo(float(a), cuerpo))
    return _suma(partes)


def _raices(c: list) -> list:
    """Raíces complejas de un polinomio con coeficientes exactos, de menor a mayor módulo."""
    from academic_core.domain.circuits.circuits.laplace_numerico import _aberth
    c = list(c)
    while c and c[0] == 0:
        c.pop(0)
    ceros = 0
    while len(c) > 1 and c[-1] == 0:             # raíces en s = 0, exactas
        c.pop()
        ceros += 1
    out = [0j] * ceros
    if len(c) == 2:
        out.append(complex(-float(c[1] / c[0])))
    elif len(c) == 3:
        a, b, d = (float(x / c[0]) for x in c)
        disc = c[1] ** 2 - 4 * c[0] * c[2]       # el signo se decide exacto
        if disc < 0:
            im = math.sqrt(float(-disc)) / abs(2 * float(c[0]))
            out += [complex(-b / 2, im), complex(-b / 2, -im)]
        else:
            r = math.sqrt(float(disc / c[0] ** 2))
            q = -(b + math.copysign(r, b)) / 2   # sin cancelación
            out += [complex(q), complex(d / q)] if q else [0j, 0j]
    elif len(c) > 3:
        with localcontext() as ctx:
            ctx.prec = 60
            zs = _aberth([Fraction(x) for x in c])
        if zs is None:
            return []
        gordo = max(float(abs(z.re) + abs(z.im)) for z in zs)
        out += [complex(float(z.re), 0.0 if abs(float(z.im)) < 1e-15 * gordo else float(z.im)) for z in zs]
    return sorted(out, key=lambda z: (abs(z), -z.imag))


def _db(x: float) -> str:
    return f"{numero(20 * math.log10(abs(x)))} dB" if x else "−∞ dB"


def lee_transferencia(num: dict, den: dict) -> dict | None:
    """Lo que dice H(s): ``{"texto", "tipo", "filas": [(nombre, valor)], "ceros", "polos", "estable"}``;
    ``None`` si H(s) lleva símbolos."""
    n, d = coeficientes(num), coeficientes(den)
    if n is None or d is None or not any(d):
        return None
    lider = d[0]
    n, d = [x / lider for x in n], [x / lider for x in d]
    while len(n) > 1 and n[0] == 0:
        n.pop(0)
    a, b = _polinomio(n), _polinomio(d)
    texto = a if b == "1" else f"({a}) / ({b})" if " " in a else f"{a} / ({b})" if " " in b else f"{a} / {b}"
    polos, ceros = _raices(d), _raices(n) if any(n) else []
    filas = []
    dc = None if d[-1] == 0 else n[-1] / d[-1]
    inf = n[0] / d[0] if len(n) == len(d) else Fraction(0) if len(n) < len(d) else None
    filas.append(("Ganancia en continua (f → 0)",
                  "sin límite: polo en s = 0" if dc is None else f"{numero(dc)} ({_db(float(dc))})"))
    filas.append(("Ganancia a frecuencia alta (f → ∞)",
                  "sin límite" if inf is None else f"{numero(inf)} ({_db(float(inf))})"))

    def raiz(z: complex) -> str:
        if z == 0:
            return "s = 0"
        f = magnitud(abs(z) / (2 * math.pi), "Hz")
        if z.imag:
            return (f"s = {numero(z.real)} ± j{numero(abs(z.imag))} rad/s · f₀ = {f} · "
                    f"Q = {numero(abs(z) / (2 * abs(z.real)))}" if z.real else
                    f"s = ± j{numero(abs(z.imag))} rad/s · f = {f}")
        return f"s = {numero(z.real)} rad/s · f = {f}"
    for nombre, zs in (("Cero", ceros), ("Polo", polos)):
        vistos = [z for z in zs if z.imag >= 0]
        for k, z in enumerate(vistos, 1):
            filas.append((f"{nombre} {k}" if len(vistos) > 1 else nombre, raiz(z)))
    estable = all(z.real < 0 for z in polos)
    if polos:
        filas.append(("Estabilidad", "estable: todos los polos tienen parte real negativa" if estable else
                      "no es estable: hay polos con parte real nula o positiva"))
    tipo = ""
    if dc is not None and inf is not None and polos and len(d) <= 3 and estable:
        if dc and not inf:
            tipo = "paso bajo"
        elif inf and not dc:
            tipo = "paso alto"
        elif not dc and not inf and any(n):
            tipo = "paso banda"
        elif len(d) == 3 and abs(dc) == abs(inf) and len(ceros) == 2 and all(abs(z.real) < 1e-9 * abs(z) for z in ceros):
            tipo = "elimina banda"
    return {"texto": texto, "tipo": tipo, "filas": filas, "ceros": ceros, "polos": polos, "estable": estable}


__all__ = ["coeficientes", "formula_temporal", "lee_transferencia", "magnitud", "numero"]
