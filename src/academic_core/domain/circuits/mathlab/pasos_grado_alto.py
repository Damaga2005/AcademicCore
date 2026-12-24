# SPDX-License-Identifier: MIT
"""Los pasos de una ecuación de grado 3 o más: factor común, raíces racionales con Ruffini, cambio t = xᵐ, y Cardano (grado 3) o Ferrari (grado 4) si no queda otra.

Solo cuenta el camino: las soluciones las halla y las comprueba ``ecuacion_general``. ``pasos`` devuelve las que salen por aquí,
para poder compararlas en las pruebas.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast as E
from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto, raices
from academic_core.domain.circuits.mathlab.pasos_polinomio import _par, _poli, _q, _raiz
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError

MAYOR_GRADO, MAYOR_COEFICIENTE, MAS_CANDIDATAS, LARGO = 12, 10**6, 400, 24
F = Fraction
_ALTOS = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


def _recorta(c: list[Fraction]) -> list[Fraction]:
    while len(c) > 1 and not c[-1]:
        c = c[:-1]
    return c


def _en(c: list[Fraction], r: Fraction) -> Fraction:
    v = F(0)
    for k in reversed(c):
        v = v * r + k
    return v


def _enteros(c: list[Fraction]) -> tuple[list[Fraction], Fraction]:
    """El múltiplo de coeficientes enteros sin factor común, y por cuánto se ha multiplicado."""
    por = F(math.lcm(*[v.denominator for v in c]))
    por /= math.gcd(*[int(v * por) for v in c])
    return [v * por for v in c], por


def _candidatas(c: list[Fraction]) -> list[Fraction]:
    def divisores(n: int) -> list[int]:
        bajos = [d for d in range(1, math.isqrt(n) + 1) if n % d == 0]
        return sorted({*bajos, *(n // d for d in bajos)})
    return sorted({F(s * p, q) for p in divisores(abs(int(c[0]))) for q in divisores(abs(int(c[-1]))) for s in (1, -1)}, key=lambda r: (abs(r), -r))


def _factor(r: Fraction, x: str) -> str:
    abre, cierra = ("(", ")") if r.denominator == 1 else (r"\left(", r"\right)")
    return x if r == 0 else f"{abre}{x} {'-' if r > 0 else '+'} {_q(abs(r))}{cierra}"


def _producto(partes: list[tuple[str, int]]) -> str:
    return r" \cdot ".join(t if k == 1 else f"{t}^{{{k}}}" for t, k in partes)


def _raiz_n(v: Fraction, n: int) -> str:
    """ⁿ√v con v ≥ 0, sin raíz si es exacta."""
    arriba, abajo = (round(w ** (1 / n)) for w in (v.numerator, v.denominator))
    if arriba**n == v.numerator and abajo**n == v.denominator:
        return _q(F(arriba, abajo))
    return rf"\sqrt{'' if n == 2 else f'[{n}]'}{{{_q(v)}}}"


def _potencia(m: int, q: Fraction, x: str, trace: Trace) -> list[float]:
    """xᵐ = q."""
    valor = abs(float(q)) ** (1 / m)
    if q == 0:
        trace.regla("ecuacion.grado_alto.potencia", "Solo el 0 da 0", latex=f"{x} = 0")
        return [0.0]
    if m % 2:
        trace.regla("ecuacion.grado_alto.potencia", "Con exponente impar hay una sola solución real", latex=rf"{x}^{{{m}}} = {_q(q)} \;\Rightarrow\; {x} = {'-' if q < 0 else ''}{_raiz_n(abs(q), m)}")
        return [math.copysign(valor, q)]
    if q < 0:
        trace.regla("ecuacion.grado_alto.potencia", "Con exponente par no hay soluciones reales", latex=f"{x}^{{{m}}} = {_q(q)} < 0", why="una potencia par de un número real nunca es negativa")
        return []
    trace.regla("ecuacion.grado_alto.potencia", "Con exponente par hay dos soluciones, una de cada signo", latex=rf"{x}^{{{m}}} = {_q(q)} \;\Rightarrow\; {x} = \pm {_raiz_n(q, m)}")
    return [-valor, valor]


def _segundo(c: list[Fraction], x: str, trace: Trace, que: str = "El factor") -> tuple[list[str], list[float], list[Fraction | None]]:
    """Las soluciones de un factor de segundo grado: escritas, en decimales y, si son racionales, exactas."""
    c0, b, a = c
    d = b * b - 4 * a * c0
    cabeza = rf"{_poli(c, x)} = 0:\quad \Delta = {_par(b)}^{{2}} - 4 \cdot {_par(a)} \cdot {_par(c0)} = {_q(d)}"
    if d < 0:
        trace.regla("ecuacion.grado_alto.segundo", f"{que} de segundo grado no tiene soluciones reales", latex=cabeza + " < 0")
        return [], [], []
    f, r = _raiz(d)
    centro, lado = -b / (2 * a), abs(f / (2 * a))
    formula = rf"{x} = \frac{{{_q(-b)} \pm \sqrt{{{_q(d)}}}}}{{{_q(2 * a)}}}"
    if d == 0 or r == 1:
        exactas = [centro] if d == 0 else [centro - lado, centro + lado]
        textos = [_q(v) for v in exactas]
        valores = [float(v) for v in exactas]
        final = r",\quad ".join(f"{x} = {t}" for t in textos)
    else:
        punto = "" if lado == 1 else _q(lado) + " "
        textos = [f"{_q(centro) if centro else ''} {s} {punto}\\sqrt{{{r}}}".strip() for s in ("-", "+")]
        textos = [t.removeprefix("+ ") for t in textos]
        exactas = [None, None]
        valores = sorted(raices._x_cuadratica(a, b, c0, d, s) for s in (-1, 1))
        final = rf"{x} = {_q(centro) if centro else ''} \pm {punto}\sqrt{{{r}}}"
    trace.regla("ecuacion.grado_alto.segundo", f"{que} de segundo grado, con la fórmula general", latex=rf"{cabeza},\quad {formula} \;\Rightarrow\; {final}")
    return textos, valores, exactas


def _cambio(c: list[Fraction], m: int, x: str, trace: Trace) -> list[float]:
    """a·x²ᵐ + b·xᵐ + c = 0 con t = xᵐ."""
    corto = [c[0], c[m], c[2 * m]]
    trace.regla("ecuacion.grado_alto.cambio", f"Solo hay potencias de {x}{str(m).translate(_ALTOS)}: se cambia de incógnita", latex=rf"t = {x}^{{{m}}} \;\Rightarrow\; {_poli(corto, 't')} = 0",
                why="queda una de segundo grado, que ya se sabe resolver")
    textos, valores, exactas = _segundo(corto, "t", trace, "La")
    out: list[float] = []
    for t, v, q in zip(textos, valores, exactas, strict=True):
        if q is not None:
            out += _potencia(m, q, x, trace)
        elif m % 2 == 0 and v < 0:
            trace.regla("ecuacion.grado_alto.potencia", "Con exponente par no hay soluciones reales", latex=rf"{x}^{{{m}}} = {t} < 0", why="una potencia par de un número real nunca es negativa")
        else:
            doble = r"\pm " if m % 2 == 0 else ""
            raiz = rf"\sqrt{'' if m == 2 else f'[{m}]'}{{{t}}}"
            trace.regla("ecuacion.grado_alto.potencia", "Se deshace el cambio", latex=rf"{x}^{{{m}}} = {t} \;\Rightarrow\; {x} = {doble}{raiz}")
            u = math.copysign(abs(v) ** (1 / m), v)
            out += [-u, u] if m % 2 == 0 else [u]
    return out


def _cardano(c: list[Fraction], x: str, trace: Trace) -> list[float]:
    """La cúbica sin raíces racionales: x = y − b/(3a), y la fórmula o la forma con cosenos."""
    d0, c1, b, a = (v / c[3] for v in c)
    p, q = c1 - b * b / 3, 2 * b**3 / 27 - b * c1 / 3 + d0
    h = b / 3
    if h:
        trace.regla("ecuacion.grado_alto.reducida", "Se quita el término de segundo grado", latex=rf"{x} = y {'-' if h > 0 else '+'} {_q(abs(h))} \;\Rightarrow\; {_poli([q, p, F(0), F(1)], 'y')} = 0",
                    why="la fórmula de Cardano es para y³ + p·y + q = 0")
    y = "y" if h else x
    disc = q * q / 4 + p**3 / 27
    trace.regla("ecuacion.grado_alto.discriminante", "Cuántas soluciones reales tiene", latex=rf"p = {_q(p)},\; q = {_q(q)}:\quad D = \left(\frac{{q}}{{2}}\right)^{{2}} + \left(\frac{{p}}{{3}}\right)^{{3}} = {_q(disc)}",
                why="es positivo: una sola solución real" if disc > 0 else "es negativo: tres soluciones reales, que se escriben con cosenos")
    vuelta = "" if not h else rf",\quad {x} = y {'-' if h > 0 else '+'} {_q(abs(h))}"
    if disc > 0:
        s = math.sqrt(disc)
        # el sumando grande, sin restar números parecidos; el otro, por u·v = −p/3
        u = math.cbrt(float(-q / 2) + math.copysign(s, float(-q))) if q else math.cbrt(s)
        valores = [u - float(p) / (3 * u) - float(h)]
        medio = _q(-q / 2) if q else ""
        trace.regla("ecuacion.grado_alto.cardano", "La fórmula de Cardano", latex=rf"{y} = \sqrt[3]{{-\frac{{q}}{{2}} + \sqrt{{D}}}} + \sqrt[3]{{-\frac{{q}}{{2}} - \sqrt{{D}}}} = \sqrt[3]{{{medio} {'+ ' if medio else ''}\sqrt{{{_q(disc)}}}}} + \sqrt[3]{{{medio} - \sqrt{{{_q(disc)}}}}}{vuelta}")
    else:
        lado = 2 * math.sqrt(-float(p) / 3)
        angulo = math.acos(max(-1.0, min(1.0, 3 * float(q) / (float(p) * lado)))) / 3
        valores = [lado * math.cos(angulo - 2 * math.pi * k / 3) - float(h) for k in range(3)]
        trace.regla("ecuacion.grado_alto.cosenos", "Las tres, con cosenos", latex=rf"{y}_{{k}} = 2 \sqrt{{\frac{{-p}}{{3}}}} \cos\left(\frac{{1}}{{3}} \arccos\left(\frac{{3 q}}{{2 p}} \sqrt{{\frac{{3}}{{-p}}}}\right) - \frac{{2 \pi k}}{{3}}\right),\quad k = 0, 1, 2{vuelta}",
                    why="con la fórmula de Cardano harían falta números complejos aunque las tres sean reales")
    return valores


def _dec(v: float) -> str:
    return f"{v:.6g}".replace(".", "{,}") if abs(v) > 1e-12 else "0"


def _mas(v: str) -> str:
    """Con su signo, para ponerlo detrás de otro término."""
    return f"- {v[1:]}" if v.startswith("-") else f"+ {v}"


def _ferrari(c: list[Fraction], x: str, trace: Trace) -> list[float]:
    """La cuártica que no se parte con racionales: x = y − b/(4a), y un cuadrado perfecto a cada lado."""
    e, d, k, b = (v / c[4] for v in c[:4])
    h = b / 4
    p, q, r = k - 6 * h * h, d - 2 * k * h + 8 * h**3, e - d * h + k * h * h - 3 * h**4
    vuelta = "" if not h else rf"{x} = y {'-' if h > 0 else '+'} {_q(abs(h))}"
    y = "y" if h else x
    if h:
        trace.regla("ecuacion.grado_alto.reducida", "Se quita el término de tercer grado", latex=rf"{vuelta} \;\Rightarrow\; {_poli([r, q, p, F(0), F(1)], 'y')} = 0", why="el método de Ferrari es para y⁴ + p·y² + q·y + r = 0")
    if q == 0:
        out = _cambio([r, F(0), p, F(0), F(1)], 2, y, trace)
    else:
        resolvente, _por = _enteros([-q * q, 2 * p * p - 8 * r, 8 * p, F(8)])
        trace.regla("ecuacion.grado_alto.resolvente", "Ferrari: un cuadrado perfecto a cada lado", latex=rf"\left({y}^{{2}} + \frac{{p}}{{2}} + m\right)^{{2}} = 2 m {y}^{{2}} - q {y} + m^{{2}} + p m + \frac{{p^{{2}}}}{{4}} - r \;\Rightarrow\; {_poli(resolvente, 'm')} = 0",
                    why=f"el de la derecha lo es si su discriminante es 0, y eso da una de tercer grado en m, con p = {p}, q = {q} y r = {r}")
        exacta = next((v for v in _candidatas(resolvente) if v > 0 and _en(resolvente, v) == 0), None) if max(abs(resolvente[0]), abs(resolvente[-1])) <= MAYOR_COEFICIENTE else None
        m = float(exacta) if exacta is not None else _positiva([float(v) for v in resolvente])
        s = math.sqrt(2 * m)
        cual = "= " + _q(exacta) if exacta is not None else r"\approx " + _dec(m)
        trace.regla("ecuacion.grado_alto.resolvente_raiz", "Sirve cualquiera de sus soluciones positivas", latex=rf"m {cual} \;\Rightarrow\; {y}^{{2}} + \frac{{p}}{{2}} + m = \pm \sqrt{{2 m}} \left({y} - \frac{{q}}{{4 m}}\right)",
                    why="siempre hay una: en m = 0 la expresión es negativa y para m grande es positiva" + ("" if exacta is not None else ". Exacta sale por Cardano; aquí, con decimales"))
        out = []
        for signo in (1, -1):
            u, w = -signo * s, float(p) / 2 + m + signo * float(q) / (2 * s)
            delta = u * u - 4 * w
            cabeza = rf"{y}^{{2}} {_mas(_dec(u))} {y} {_mas(_dec(w))} = 0:\quad \Delta \approx {_dec(delta)}"
            if delta < 0:
                trace.regla("ecuacion.grado_alto.segundo", "Una de las dos ecuaciones no tiene soluciones reales", latex=cabeza + " < 0")
                continue
            grande = -(u + math.copysign(math.sqrt(delta), u)) / 2
            dos = sorted((grande, w / grande))
            out += dos
            trace.regla("ecuacion.grado_alto.segundo", "Una de las dos ecuaciones de segundo grado", latex=rf"{cabeza} \;\Rightarrow\; {y} \approx {_dec(dos[0])},\quad {y} \approx {_dec(dos[1])}")
    if h and out:
        out = [v - float(h) for v in out]
        trace.regla("ecuacion.grado_alto.vuelta", "Se deshace el cambio", latex=rf"{vuelta} \;\Rightarrow\; " + r",\quad ".join(rf"{x} \approx {_dec(v)}" for v in sorted(out)))
    return out


def _positiva(c: list[float]) -> float:
    """Una raíz positiva de un polinomio que en 0 es negativo y acaba siendo positivo, por bisección."""
    def f(v: float) -> float:
        return ((c[3] * v + c[2]) * v + c[1]) * v + c[0]
    a, b = 0.0, 1.0
    while f(b) <= 0:
        b *= 2
    while (medio := (a + b) / 2) not in (a, b):
        a, b = (medio, b) if f(medio) <= 0 else (a, medio)
    return b


def _polinomio(c: list[Fraction], x: str, trace: Trace) -> list[float] | None:
    """Las soluciones reales de c = 0 contando el camino; ``None`` si aquí no se sabe acabar."""
    partes: list[tuple[str, int]] = []
    valores: list[float] = []
    fuera = next(i for i, v in enumerate(c) if v)
    if fuera:
        c = c[fuera:]
        partes.append((x, fuera))
        valores.append(0.0)
        if len(c) == 1:
            return _potencia(fuera, F(0), x, trace)
        trace.regla("ecuacion.grado_alto.comun", "Se saca factor común", latex=rf"{_producto(partes)} \cdot \left({_poli(c, x)}\right) = 0", why=f"todos los términos llevan {x}: una solución es {x} = 0")
    if len(c) > 3:
        c, por = _enteros(c)
        if por != 1:
            trace.regla("ecuacion.grado_alto.enteros", f"Se multiplica todo por {por}" if por.denominator == 1 else f"Se divide todo entre {1 / por}" if por.numerator == 1 else f"Se multiplica todo por {por}",
                        latex=f"{_poli(c, x)} = 0", why="con coeficientes enteros se pueden buscar raíces racionales, y las soluciones son las mismas")
    buscado, vistas = False, set()
    while len(c) > 3:
        usados = [k for k, v in enumerate(c) if v]
        m = math.gcd(*usados)
        if len(usados) == 2:
            _despeja(c, usados[1], x, trace)
            return sorted({*valores, *_potencia(usados[1], -c[0] / c[-1], x, trace)})
        if m > 1 and len(c) == 2 * m + 1:
            return sorted({*valores, *_cambio(c, m, x, trace)})
        if max(abs(c[0]), abs(c[-1])) > MAYOR_COEFICIENTE or len(posibles := _candidatas(c)) > MAS_CANDIDATAS:
            return None
        r = next((r for r in posibles if _en(c, r) == 0), None)
        if not buscado:
            lista = [v for v in posibles if v > 0]
            trace.regla("ecuacion.grado_alto.candidatas", "Raíces racionales posibles", latex=r"\pm " + r",\ \pm ".join(_q(v) for v in lista[:LARGO]) + (r",\ \ldots" if len(lista) > LARGO else ""),
                        why=f"si hay una raíz p/q, p divide a {abs(int(c[0]))} y q divide a {abs(int(c[-1]))}")
            buscado = True
        if r is None:
            trace.regla("ecuacion.grado_alto.ninguna", "Ninguna de las posibles es raíz" if not partes else "Lo que queda no tiene raíces racionales", latex=f"{_poli(c, x)} = 0")
            if dos := _dos_de_segundo(c):
                trace.regla("ecuacion.grado_alto.dos_de_segundo", "Pero se parte en dos factores de segundo grado", latex=rf"\left({_poli(dos[0], x)}\right) \cdot \left({_poli(dos[1], x)}\right) = 0",
                            why="se busca (x² + u·x + q)·(x² + v·x + s) igualando los coeficientes, con q·s igual al término independiente")
                return sorted({*valores, *_segundo(dos[0], x, trace)[1], *_segundo(dos[1], x, trace)[1]})
            if len(c) > 5:
                return None
            return sorted({*valores, *(_cardano if len(c) == 4 else _ferrari)(c, x, trace)})
        baja = [c[-1]]
        for v in reversed(c[:-1]):
            baja.append(baja[-1] * r + v)
        fila = [r * v for v in baja[:-1]]
        tabla = r" \\ ".join((" & ".join(["", *(_q(v) for v in reversed(c))]), " & ".join([_q(r), "", *(_q(v) for v in fila)]), " & ".join(["", *(_q(v) for v in baja)])))
        c = baja[:-1][::-1]
        if partes and partes[-1][0] == _factor(r, x):
            partes[-1] = (partes[-1][0], partes[-1][1] + 1)
        else:
            partes.append((_factor(r, x), 1))
        otra = r in vistas
        vistas.add(r)
        valores.append(float(r))
        trace.regla("ecuacion.grado_alto.ruffini", f"{x} = {r} es raíz" + (" otra vez" if otra else "") + ": se divide por Ruffini", latex=rf"\begin{{matrix}} {tabla} \end{{matrix}}",
                    why="arriba, los coeficientes; en medio, la raíz por lo que va saliendo; abajo, la suma. El último es 0, y los demás son los del cociente")
        trace.regla("ecuacion.grado_alto.factores", "Queda en factores", latex=rf"{_producto(partes)} \cdot \left({_poli(c, x)}\right) = 0")
    if len(c) == 3:
        _t, dos, _e = _segundo(c, x, trace)
        valores += dos
    elif len(c) == 2:
        trace.regla("ecuacion.grado_alto.primero", "El factor de primer grado", latex=rf"{_poli(c, x)} = 0 \;\Rightarrow\; {x} = {_q(-c[0] / c[1])}")
        valores.append(float(-c[0] / c[1]))
    return sorted(set(valores))


def _dos_de_segundo(c: list[Fraction]) -> tuple[list[Fraction], list[Fraction]] | None:
    """x⁴ + a·x³ + b·x² + c·x + d en dos factores de segundo grado con coeficientes enteros, si los hay."""
    if len(c) != 5 or c[4] != 1:
        return None
    d0, c1, c2, c3 = (int(v) for v in c[:4])
    for n in range(1, math.isqrt(abs(d0)) + 1):
        if d0 % n:
            continue
        for q in (n, -n):
            s = d0 // q                                     # (x² + u·x + q)·(x² + v·x + s): u + v = c3, u·v = c2 − q − s
            d = c3 * c3 - 4 * (c2 - q - s)
            if d < 0 or math.isqrt(d) ** 2 != d:
                continue
            for u in {(c3 + math.isqrt(d)) // 2, (c3 - math.isqrt(d)) // 2}:
                v = c3 - u
                if u * v == c2 - q - s and u * s + v * q == c1:
                    return [F(q), F(u), F(1)], [F(s), F(v), F(1)]
    return None


def _despeja(c: list[Fraction], n: int, x: str, trace: Trace) -> None:
    trace.regla("ecuacion.grado_alto.despeja", "Se despeja la potencia", latex=rf"{_poli(c, x)} = 0 \;\Rightarrow\; {x}^{{{n}}} = {_q(-c[0] / c[-1])}")


def _factores(e: E.Expr) -> list[tuple[E.Expr, int]]:
    """Si la ecuación ya viene como un producto igualado a cero, sus factores."""
    if isinstance(e, E.Sub) and isinstance(e.right, E.Num) and e.right.value == 0:
        return _factores(e.left)
    if isinstance(e, E.Mul):
        return _factores(e.left) + _factores(e.right)
    if isinstance(e, E.Pow) and isinstance(e.exponent, E.Num) and e.exponent.value.denominator == 1 and e.exponent.value > 0:
        return [(b, k * int(e.exponent.value)) for b, k in _factores(e.base)]
    return [(e, 1)]


def pasos(expresion: E.Expr, var: str, trace: Trace) -> list[float] | None:
    """Añade los pasos a ``trace`` y devuelve las soluciones reales a las que llega, o ``None`` si aquí no acaba (o no es de grado 3 a 12)."""
    parte = Trace(trace.level)
    try:
        out = _pasos(expresion, var, parte)
    except (ArithmeticError, UnsupportedError, ValidationError):    # números que no caben: se queda sin este camino, no sin solución
        return None
    trace.extend(parte)
    return out


def _pasos(expresion: E.Expr, var: str, trace: Trace) -> list[float] | None:
    c = mvexpr_valor_exacto._coeficientes(expresion, var)
    if c is None or not 4 <= len(c := _recorta(c)) <= MAYOR_GRADO + 1:
        return None
    x = var if len(var) == 1 else rf"\mathrm{{{var}}}"
    trozos = [(_recorta(mvexpr_valor_exacto._coeficientes(e, var)), k) for e, k in _factores(expresion)]
    trozos = [(t, k) for t, k in trozos if len(t) > 1]
    if len(trozos) > 1 or trozos[0][1] > 1:
        trace.metodo("ecuacion.grado_alto", "Un producto igualado a cero", latex=_producto([(_poli(t, x) if t == [F(0), F(1)] else rf"\left({_poli(t, x)}\right)", k) for t, k in trozos]) + " = 0",
                     why="un producto es cero solo si lo es alguno de sus factores: se iguala a cero cada uno")
        out: set[float] = set()
        acaba = True
        for t, _k in trozos:
            suyas = _polinomio(t, x, trace)
            acaba = acaba and suyas is not None
            out |= set(suyas or ())
        return sorted(out) if acaba else None
    trace.metodo("ecuacion.grado_alto", f"Ecuación de grado {len(c) - 1}, igualada a cero", latex=f"{_poli(c, x)} = 0", why="se parte en factores de grado menor: un producto es cero solo si lo es alguno de ellos")
    return _polinomio(c, x, trace)


__all__ = ["pasos"]
