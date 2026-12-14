# SPDX-License-Identifier: MIT
"""Lectura y expansion de distribuciones escalonadas, en el bloque escindido de ``distribuciones.py``.

Spec: MATH_LAB ML-12 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``distribuciones_lectura.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: leer.
"""

from __future__ import annotations

import math
import re
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.distribuciones_base import (
    _DISTRIBUCION,
    MAX_ORDEN,
    Distribucion,
    Impulso,
    Punto,
    Tramo,
    _desplazado,
    _error,
    _es_cero,
    _limpio,
    _no,
    _normalizar,
    _primas,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def _terminos(texto: str) -> list[tuple[int, str]]:
    """Split at top-level + and − (keeping the sign)."""
    salida, nivel, actual, signo = [], 0, "", 1
    previo = ""
    for ch in texto:
        if ch == "(":
            nivel += 1
        elif ch == ")":
            nivel -= 1
        if nivel == 0 and ch in "+-" and previo not in ("", "*", "/", "^", "(", "e", "E"):
            if actual.strip():
                salida.append((signo, actual))
            signo, actual = (1 if ch == "+" else -1), ""
        elif nivel == 0 and ch in "+-" and previo == "":
            signo = 1 if ch == "+" else -1
        else:
            actual += ch
        if not ch.isspace():
            previo = ch
    if actual.strip():
        salida.append((signo, actual))
    return salida


def _factores_producto(termino: str) -> list[str]:
    """Factores de un término separados por «*» de primer nivel (el «/» queda pegado)."""
    out, nivel, actual = [], 0, ""
    for ch in termino:
        if ch == "(":
            nivel += 1
        elif ch == ")":
            nivel -= 1
        if nivel == 0 and ch == "*":
            out.append(actual.strip())
            actual = ""
            continue
        actual += ch
    out.append(actual.strip())
    return out


def _expandir(texto: str, profundidad: int = 0) -> str:
    """Desarrolla productos por sumas entre paréntesis que contienen u o δ:
    3*(u(t-1) - u(t-2)) → 3*u(t-1) - 3*u(t-2) (2026-12-07). Lo demás no se toca."""
    if profundidad > 8:
        raise _no("expresión demasiado anidada")
    salida = []
    for signo, termino in _terminos(texto):
        opciones = [(signo, [])]                 # (signo, factores)
        for fac in _factores_producto(termino):
            neg = 1
            f = fac
            while f.startswith("-"):
                neg, f = -neg, f[1:].strip()
            if f.startswith("(") and f.endswith(")") and _argumento(f, 1)[1] == len(f) \
                    and _DISTRIBUCION.search(f):
                interior = _expandir(f[1:-1], profundidad + 1)
                partes = _terminos(interior)
                if len(partes) > 1 or (partes and partes[0][0] < 0):
                    opciones = [(sg * neg * sp, fs + [tp.strip()])
                                for sg, fs in opciones for sp, tp in partes]
                    continue
                f = interior
            opciones = [(sg * neg, fs + [f]) for sg, fs in opciones]
        for sg, fs in opciones:
            salida.append(("- " if sg < 0 else "+ ") + "*".join(fs))
    texto_out = " ".join(salida).strip()
    return texto_out[2:] if texto_out.startswith("+ ") else texto_out


def _argumento(texto: str, inicio: int) -> tuple[str, int]:
    nivel = 1
    i = inicio
    while i < len(texto) and nivel:
        if texto[i] == "(":
            nivel += 1
        elif texto[i] == ")":
            nivel -= 1
        i += 1
    if nivel:
        raise _error("PARSE_ERROR", "paréntesis sin cerrar")
    return texto[inicio:i - 1], i


def _polinomio(arg: str, var: str):
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    e = mx.parse(arg)
    if set(mx.variables(e)) - {var}:
        raise _no(f"el argumento «{arg}» solo puede depender de {var}")
    try:
        p = P.as_poly(e)
    except Exception:  # noqa: BLE001
        p = None
    if p is None or any(set(dict(m)) - {var} for m in p):
        raise _no(f"el argumento «{arg}» tiene que ser un polinomio en {var} con "
                  "coeficientes racionales")
    return e, p


def _lineal_exacto(arg: str, var: str) -> tuple[Fraction, mx.Expr] | None:
    """arg = a·t + c con a racional ≠ 0 y c constante exacta cualquiera (t − π)."""
    from academic_core.domain.circuits.mathlab import derive_mv as DM
    from academic_core.domain.circuits.mathlab import limites_termino_principal as LM

    try:
        e = mx.parse(arg)
        if set(mx.variables(e)) - {var}:
            return None
        a = LM._limpio(DM.differentiate(e, var))
        c = LM._limpio(mx.substitute(e, var, mx.num(Fraction(0))))
    except Exception:  # noqa: BLE001
        return None
    av = mx.exact_value(a)
    if av is None or av == 0 or mx.variables(c) or mx.valor_real(c, {}) is None:
        return None
    return Fraction(av), c


def _lineal(p, var: str) -> tuple[Fraction, Fraction] | None:
    a, c = Fraction(0), Fraction(0)
    for mono, coef in p.items():
        if mono == ():
            c = Fraction(coef)
        elif mono == ((var, 1),):
            a = Fraction(coef)
        else:
            return None
    return (a, c) if a != 0 else None


def _raices_reales(p, var: str, arg: str) -> list[tuple[Punto, int]]:
    """ALL real roots with multiplicity: exact when possible; otherwise isolated by
    Sturm's theorem (the count is exact) and given as approximate positions."""
    from academic_core.domain.circuits.mathlab import raices as RZ

    coefs = RZ._polinomio_de(mx.parse(arg), var)
    if coefs is None:
        raise _no(f"«{arg}» no es un polinomio con coeficientes racionales")
    salida = []
    for r in RZ.raices_polinomio(coefs).raices:
        punto = Punto(r.valor) if r.exacta else Punto(mx.Num(Fraction(r.x)), aproximado=True)
        salida.append((punto, r.multiplicidad))
    return sorted(salida, key=lambda rm: rm[0].x)


def _positivo(e: mx.Expr, var: str, arg: str) -> list[tuple[Punto | None, Punto | None]]:
    """The open intervals where the polynomial is > 0 — sign tested between roots."""
    general = _lineal_exacto(arg, var)
    if general is not None:
        a, c = general
        t0 = Punto(_limpio(mx.Div(mx.Neg(c), mx.num(a))))
        return [(t0, None)] if a > 0 else [(None, t0)]
    _, p = _polinomio(arg, var)
    raices = [r for r, _ in _raices_reales(p, var, arg)]
    if not mx.variables(e):
        v = mx.valor_real(e, {})
        return [(None, None)] if v is not None and v > 0 else []
    bordes: list[Punto | None] = [None] + raices + [None]
    salida = []
    for a, b in zip(bordes, bordes[1:]):
        if a is None and b is None:
            x = 0.0
        elif a is None:
            x = b.x - 1
        elif b is None:
            x = a.x + 1
        else:
            x = (a.x + b.x) / 2
        v = mx.valor_real(e, {var: x})
        if v is not None and v > 0:
            if salida and salida[-1][1] is not None and a is not None and salida[-1][1] == a:
                # a root of even multiplicity: the sign does not change, but u(0) there
                # is a single point, irrelevant for an ordinary function
                salida[-1] = (salida[-1][0], b)
            else:
                salida.append((a, b))
    return salida


def _interseca(A, B):
    salida = []
    for a0, a1 in A:
        for b0, b1 in B:
            lo = a0 if b0 is None else b0 if a0 is None else max(a0, b0, key=lambda p: p.x)
            hi = a1 if b1 is None else b1 if a1 is None else min(a1, b1, key=lambda p: p.x)
            if lo is None or hi is None or lo < hi:
                salida.append((lo, hi))
    return salida


def _escalon_en(arg: str, var: str, t0: Punto, u0: Fraction | None) -> Fraction:
    e = mx.parse(arg) if _lineal_exacto(arg, var) is not None else _polinomio(arg, var)[0]
    v = mx.valor_real(e, {var: t0.x})
    g_exacto = mx.exact_value(mx.substitute(e, var, t0.expr))
    if g_exacto == 0 or (g_exacto is None and v is not None and abs(v) < 1e-12):
        if u0 is None:
            raise _error("AMBIGUOUS", f"la delta en {var} = {t0} cae justo en el salto de "
                                      f"u({arg}): declara u(0) (0, 1/2 o 1)")
        return u0
    return Fraction(1) if v > 0 else Fraction(0)


def _derivadas(coef: mx.Expr, var: str, k: int) -> list[mx.Expr]:
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    salida = [coef]
    for _ in range(k):
        salida.append(_limpio(DM.differentiate(salida[-1], var)))
    return salida


def _cribar(coef: mx.Expr, var: str, t0: Punto, k: int, escala: mx.Expr,
            trace: Trace) -> list[Impulso]:
    """f(t)·δ⁽ᵏ⁾(t − t₀) = Σⱼ (−1)ʲ·C(k, j)·f⁽ʲ⁾(t₀)·δ⁽ᵏ⁻ʲ⁾(t − t₀) (Leibniz)."""
    if not mx.depends(coef, var):
        return [Impulso(t0, _limpio(mx.Mul(coef, escala)), k)]
    derivadas = _derivadas(coef, var, k)
    salida = []
    for j in range(k + 1):
        valor = mx.substitute(derivadas[j], var, t0.expr)
        if mx.evaluate(valor) is None:
            raise _error("UNDEFINED", f"el coeficiente de δ (o su derivada {j}ª) no existe "
                                      f"en {var} = {t0}")
        area = _limpio(mx.Mul(mx.num((-1) ** j * math.comb(k, j)), mx.Mul(valor, escala)))
        if not _es_cero(area):
            salida.append(Impulso(t0, area, k - j))
    ley = ("f(t)·δ(t − t₀) = f(t₀)·δ(t − t₀)" if k == 0 else
           "f·δ⁽ᵏ⁾(t − t₀) = Σ (−1)ʲ C(k,j) f⁽ʲ⁾(t₀) δ⁽ᵏ⁻ʲ⁾(t − t₀)")
    trace.regla("delta.criba", f"{mx.text(coef)}·δ{_primas(k)}({_desplazado(var, t0)}) → "
                               + " + ".join(f"({mx.text(i.area)})·δ{_primas(i.orden)}"
                                            for i in salida),
                why=f"propiedad de cribado: {ley}")
    return salida


def _delta_de_g(e: mx.Expr, var: str, arg: str, k: int, trace: Trace) -> list[Impulso]:
    """δ⁽ᵏ⁾(g(t)) for g with simple real roots.

    δ(g) = Σ δ(t − tᵢ)/|g′(tᵢ)|, and since d/dt δ⁽ʲ⁾(g) = g′·δ⁽ʲ⁺¹⁾(g),
    δ⁽ʲ⁺¹⁾(g) = (1/g′)·d/dt δ⁽ʲ⁾(g): each step differentiates the impulses and
    multiplies by 1/g′ (smooth at simple roots) with the Leibniz sifting rule.
    """
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    dg = _limpio(DM.differentiate(e, var))
    base: list[Impulso] = []
    for r, mult in _raices_reales(None, var, arg):
        if mult > 1:
            raise _error("UNDEFINED", f"δ({arg}): {r} es raíz múltiple de g y allí "
                                      "δ(g) no está definida (g′ = 0)")
        pendiente = _limpio(mx.substitute(dg, var, r.expr))
        valor = mx.valor_real(pendiente, {})
        # |g′(tᵢ)| exactly: the sign is known from the value, so no abs() is left
        modulo = pendiente if valor > 0 else _limpio(mx.Neg(pendiente))
        base.append(Impulso(r, _limpio(mx.Div(mx.num(1), modulo)), 0))
    trace.regla("delta.composicion",
                f"δ({arg}) = " + (" + ".join(f"δ({_desplazado(var, i.posicion)})·"
                                            f"{mx.text(i.area)}" for i in base) or "0"),
                why="δ(g(t)) = Σ δ(t − tᵢ)/|g′(tᵢ)| sobre las raíces reales simples de g")
    inversa = _limpio(mx.Div(mx.num(1), dg))
    for j in range(k):
        siguiente: list[Impulso] = []
        for imp in base:
            siguiente.extend(_cribar(inversa, var, imp.posicion, imp.orden + 1, imp.area, trace))
        base = siguiente
        trace.regla("delta.composicion_derivada",
                    f"δ{_primas(j + 1)}({arg}) = (1/g′)·d/dt δ{_primas(j)}({arg})",
                    why="d/dt δ⁽ʲ⁾(g(t)) = g′(t)·δ⁽ʲ⁺¹⁾(g(t)) (regla de la cadena)")
    return base


def leer(texto: str, var: str = "t", trace: Trace | None = None,
         u0: Fraction | None = None) -> Distribucion:
    """``u0`` is the declared value of the step at its jump, needed only when a
    delta sits exactly there (δ(t)·u(t))."""
    trace = trace if trace is not None else Trace()
    piezas: list[Tramo] = []
    impulsos: list[Impulso] = []
    for signo, termino in _terminos(_expandir(texto.replace("**", "^"))):
        encontrados = list(_DISTRIBUCION.finditer(termino))
        deltas = [m for m in encontrados if m.group(1).lower() in ("delta", "δ")]
        if len(deltas) > 1:
            raise _no(f"«{termino}» multiplica dos deltas: δ·δ no está definido")
        escalones, delta = [], None
        resto, cursor = "", 0
        for m in encontrados:
            if m.start() < cursor:
                raise _no(f"en «{termino}» hay una δ o una u dentro de otra")
            arg, fin = _argumento(termino, m.end())
            antes = termino[cursor:m.start()]
            nivel_previo = termino[:m.start()].count("(") - termino[:m.start()].count(")")
            izquierda = termino[:m.start()].rstrip()
            derecha = termino[fin:].lstrip()
            if (nivel_previo or (izquierda and not izquierda.endswith("*"))
                    or (derecha and not derecha.startswith(("*", "/")))):
                raise _no(f"en «{termino}» la δ o la u tiene que ser un factor que multiplica; "
                          "dentro de otra función o dividiendo no es una distribución")
            primas = len(m.group(2))
            nombre = m.group(1).lower()
            if nombre not in ("delta", "δ") and primas:
                raise _no("u′ es δ: escríbelo como delta")
            if nombre in ("delta", "δ"):
                delta = (arg, primas)
            else:
                escalones.append(arg)
            resto += antes + "1"
            cursor = fin
        resto += termino[cursor:]
        resto = re.sub(r"(?<![\w.^])1\s*\*\s*", "", resto).strip()
        resto = re.sub(r"\*\s*1(?![\w.^])", "", resto).strip() or "1"
        if resto.startswith(("*", "/")):
            resto = "1" + resto
        coef = mx.parse(resto)
        if signo < 0:
            coef = mx.Neg(coef)
        if delta is None:
            zonas = [(None, None)]
            for arg in escalones:
                e = (mx.parse(arg) if _lineal_exacto(arg, var) is not None
                     else _polinomio(arg, var)[0])
                zonas = _interseca(zonas, _positivo(e, var, arg))
            piezas.extend(Tramo(a, b, coef) for a, b in zonas)
            continue
        arg, k = delta
        if k > MAX_ORDEN:
            raise _no(f"δ de orden {k} > {MAX_ORDEN}")
        general = _lineal_exacto(arg, var)
        if general is not None:
            a, c = general
            lineal = (a, c)
            t0 = Punto(_limpio(mx.Div(mx.Neg(c), mx.num(a))))
        else:
            e, p = _polinomio(arg, var)
            lineal = _lineal(p, var)
            if lineal is not None:
                a, c = lineal
                t0 = Punto(-c / a)
        if lineal is not None:
            base = [Impulso(t0, mx.num(Fraction(1) / (a ** k * abs(a))), k)]
            if a != 1:
                trace.regla("delta.escala",
                            f"δ{_primas(k)}({arg}) = δ{_primas(k)}({_desplazado(var, t0)})"
                            f"·{Fraction(1) / (a ** k * abs(a))}",
                            why="δ⁽ᵏ⁾(a·t − b) = δ⁽ᵏ⁾(t − b/a)/(aᵏ·|a|): el área se reparte al "
                                "comprimir y cada derivada saca un factor a")
        else:
            base = _delta_de_g(e, var, arg, k, trace)
        for imp in base:
            factor = Fraction(1)
            for arg_u in escalones:
                factor *= _escalon_en(arg_u, var, imp.posicion, u0)
            if escalones:
                trace.regla("delta.escalon", f"los escalones valen {factor} en "
                                             f"{var} = {imp.posicion}",
                            why="la delta solo ve el valor de los demás factores en su punto")
            if factor == 0:
                continue
            impulsos.extend(_cribar(coef, var, imp.posicion, imp.orden,
                                    _limpio(mx.Mul(mx.num(factor), imp.area)), trace))
    return _normalizar(var, piezas, impulsos)
