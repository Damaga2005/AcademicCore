# SPDX-License-Identifier: MIT
"""Trayectorias ortogonales a una familia de curvas F(x, y, c) = 0, en cartesianas y en polares.

Se despeja la constante, c = φ(x, y); así cada curva es un nivel de φ y su pendiente es −φₓ/φᵧ. Las ortogonales cumplen y′ = φᵧ/φₓ
(en polares, dr/dθ = r²·φᵣ/φ_θ) y se integran: separando variables o, si no se puede, con los métodos de primer orden. La familia hallada
solo se da si sus curvas cortan de verdad en ángulo recto a las de partida en los puntos en que se mide.

Teoría: Jorge Jiménez Urroz, notas de Equacions Diferencials i Transformades (ETSETB-UPC), cap. 2.2. Spec: MATH_LAB §17.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from fractions import Fraction
from math import gcd, lcm

from academic_core.domain.circuits.mathlab import derive_mv as DM
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, mvexpr_parser, mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError, UnsupportedError, ValidationError

_PUNTOS = [(a, b) for a in (0.21, 0.37, 0.58, 0.91, 1.3, 2.2) for b in (0.43, 0.77, 1.6, 2.7)]


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


@dataclass(frozen=True)
class ResultadoTrayectorias:
    familia_original: str
    edo_original: str
    edo_ortogonal: str
    familia_ortogonal: str
    tipo_coordenadas: str
    puntos_comprobados: list[dict[str, float]]
    traza: Trace
    sello: V.Seal

    def resumen(self) -> str:
        return "\n".join((f"Familia ortogonal: {self.familia_ortogonal}", f"Familia de partida: {self.familia_original}",
                          f"Ecuación de la familia: {self.edo_original}", f"Ecuación de las ortogonales: {self.edo_ortogonal}"))


def _limpio(e: A.Expr) -> A.Expr:
    from academic_core.domain.circuits.mathlab import multiple_integrando

    return multiple_integrando._limpio(e)


def _vale(e: A.Expr, env: dict[str, float]) -> float | None:
    try:
        v = mvexpr_evaluacion_especiales.valor_real(e, env)
    except (AcademicCoreError, ArithmeticError, ValueError):
        return None
    return v if v is not None and abs(v) < 1e12 else None


def _texto(e: A.Expr) -> str:
    return mvexpr_presentacion.text(e)


def _despeja(f: A.Expr, c: str, x: str, y: str) -> A.Expr:
    """φ con c = φ(x, y) o c² = φ(x, y): F = a + b·c + d·c², con b o d nula."""
    en = lambda k: mvexpr_walk.substitute(f, c, A.Num(Fraction(k)))  # noqa: E731
    f0, f1, f2 = en(0), en(1), en(-1)
    b = A.Div(A.Sub(f1, f2), A.Num(Fraction(2)))
    d = A.Sub(A.Div(A.Add(f1, f2), A.Num(Fraction(2))), f0)
    nulas = {"b": True, "d": True}
    probados = 0
    for px, py in _PUNTOS:
        env = {x: px, y: py}
        a_, b_, d_, r = _vale(f0, env), _vale(b, env), _vale(d, env), _vale(f, env | {c: 2.7})
        if None in (a_, b_, d_, r):
            continue
        probados += 1
        escala = 1e-9 * (1 + abs(a_) + abs(b_) + abs(d_))
        if abs(a_ + b_ * 2.7 + d_ * 2.7**2 - r) > 30 * escala:
            raise _no(f"no se sabe despejar {c}: tiene que aparecer multiplicando, sumando o al cuadrado")
        nulas["b"] &= abs(b_) < escala
        nulas["d"] &= abs(d_) < escala
    if probados < 5:
        raise _no("la familia no se puede medir en bastantes puntos")
    if nulas["b"] and nulas["d"]:
        raise _error("BAD_INPUT", f"en la ecuación no influye la constante {c}")
    if not nulas["b"] and not nulas["d"]:
        raise _no(f"{c} aparece sola y al cuadrado: por un punto pasan dos curvas de la familia")
    return _limpio(A.Neg(A.Div(f0, d if nulas["b"] else b)))


def _factores(e: A.Expr, k: int = 1) -> list[tuple[A.Expr, int]]:
    if isinstance(e, A.Mul):
        return _factores(e.left, k) + _factores(e.right, k)
    if isinstance(e, A.Div):
        return _factores(e.left, k) + _factores(e.right, -k)
    if isinstance(e, A.Neg):
        return [(A.Num(Fraction(-1)), 1), *_factores(e.arg, k)]
    if isinstance(e, A.Pow) and isinstance(e.exponent, A.Num) and e.exponent.value.denominator == 1:
        return _factores(e.base, k * int(e.exponent.value))
    return [(e, k)]


def _reduce(e: A.Expr) -> A.Expr:
    """(u²/u)·v → u·v: los factores iguales, juntos."""
    juntos: dict[str, tuple[A.Expr, int]] = {}
    for f, k in _factores(e):
        antes = juntos.get(_texto(f), (f, 0))[1]
        juntos[_texto(f)] = (f, antes + k)
    return _producto([(f, k) for f, k in juntos.values() if k])


def _producto(fs: list[tuple[A.Expr, int]]) -> A.Expr:
    out: A.Expr = A.Num(Fraction(1))
    for e, k in fs:
        f = e if abs(k) == 1 else A.Pow(e, A.Num(Fraction(abs(k))))
        out = A.Mul(out, f) if k > 0 else A.Div(out, f)
    return _limpio(out)


def _separa(r: A.Expr, x: str, y: str) -> tuple[A.Expr, A.Expr] | None:
    """r(x, y) = g(x)·h(y)."""
    con_x, con_y = [], []
    for e, k in _factores(r):
        v = mvexpr_walk.variables(e)
        if x in v and y in v:
            return None
        (con_y if y in v else con_x).append((e, k))
    return _producto(con_x), _producto(con_y)


def _sumandos(e: A.Expr, k: Fraction = Fraction(1)) -> list[tuple[Fraction, A.Expr]]:
    if isinstance(e, A.Add):
        return _sumandos(e.left, k) + _sumandos(e.right, k)
    if isinstance(e, A.Sub):
        return _sumandos(e.left, k) + _sumandos(e.right, -k)
    if isinstance(e, A.Neg):
        return _sumandos(e.arg, -k)
    if isinstance(e, A.Mul) and isinstance(e.left, A.Num):
        return _sumandos(e.right, k * e.left.value)
    if isinstance(e, A.Mul) and isinstance(e.right, A.Num):
        return _sumandos(e.left, k * e.right.value)
    if isinstance(e, A.Div) and isinstance(e.right, A.Num) and e.right.value:
        return _sumandos(e.left, k / e.right.value)
    if isinstance(e, A.Num):
        return []                                           # un número suelto se va con la constante
    return [(k, e)]


def _enteros(e: A.Expr) -> A.Expr:
    """(−1/2·x² + 1/2·y²)/(x·y) → (y² − x²)/(2·x·y): arriba y abajo, sin fracciones y empezando por lo que suma."""
    if isinstance(e, (A.Add, A.Sub)):
        return e
    fs, numero = [], Fraction(1)
    for f, k in _factores(e):
        if isinstance(f, A.Num) and f.value:
            numero *= f.value**k
        else:
            fs.append((f, k))
    arriba, abajo = _producto([(f, k) for f, k in fs if k > 0]), _producto([(f, -k) for f, k in fs if k < 0])
    partes = []
    for t in (arriba, abajo):
        if isinstance(t, A.Num):
            partes.append((t.value, []))
            continue
        ks = _sumandos(t)
        if isinstance(t, (A.Add, A.Sub)) and len(ks) != len(_terminos(t)):
            return e                                        # con un número suelto se deja como está
        m, d = lcm(*(k.denominator for k, _ in ks)), 0
        d = gcd(*(int(k * m) for k, _ in ks))
        partes.append((Fraction(d, m), sorted(((k * Fraction(m, d), u) for k, u in ks), key=lambda par: par[0] < 0)))
    (ka, na), (kb, nb) = partes
    if not ka or not kb:
        return e
    if na and all(k < 0 for k, _ in na):
        ka, na = -ka, [(-k, u) for k, u in na]
    if nb and all(k < 0 for k, _ in nb):
        kb, nb = -kb, [(-k, u) for k, u in nb]
    k = numero * ka / kb
    if k < 0 and len(nb) > 1:
        k, nb = -k, sorted(((-q, u) for q, u in nb), key=lambda par: par[0] < 0)
    elif k < 0 and len(na) > 1:
        k, na = -k, sorted(((-q, u) for q, u in na), key=lambda par: par[0] < 0)

    def con(q: int, suma: A.Expr) -> A.Expr:
        return suma if q == 1 else A.Num(Fraction(q)) if suma == A.Num(Fraction(1)) else A.Mul(A.Num(Fraction(q)), suma)
    uno = A.Num(Fraction(1))
    r: A.Expr = con(abs(k.numerator), _suma(na) if na else uno)
    if nb or k.denominator != 1:
        r = A.Div(r, con(k.denominator, _suma(nb) if nb else uno))
    return A.Neg(r) if k < 0 else r


def _terminos(e: A.Expr) -> list[A.Expr]:
    return _terminos(e.left) + _terminos(e.right) if isinstance(e, (A.Add, A.Sub)) else [e]


def _log_de(e: A.Expr) -> A.Expr | None:
    if isinstance(e, A.Call) and e.name in ("ln", "log") and len(e.args) == 1:
        u = e.args[0]
        return u.args[0] if isinstance(u, A.Call) and u.name == "abs" else u
    return None


def _suma(ts: list[tuple[Fraction, A.Expr]]) -> A.Expr:
    out: A.Expr | None = None
    for k, e in ts:
        t = e if abs(k) == 1 else A.Mul(A.Num(abs(k)), e)
        out = (t if k > 0 else A.Neg(t)) if out is None else A.Add(out, t) if k > 0 else A.Sub(out, t)
    return out if out is not None else A.Num(Fraction(0))


def _escribe(G: A.Expr, H: A.Expr, K: str) -> tuple[A.Expr, str]:
    """(ψ, el texto de ψ = K) para G(y) = H(x) + K."""
    g, h = _sumandos(G), _sumandos(H)
    if len(g) == 1 and (u := _log_de(g[0][1])) is not None:     # a·ln|u| = H + K  →  u = K·e^(H/a)
        a = g[0][0]
        fuera: A.Expr = A.Num(Fraction(1))
        dentro = []
        for k, e in h:
            v = _log_de(e)
            if v is None:
                dentro.append((k / a, e))
            else:
                fuera = A.Mul(fuera, v if k / a == 1 else A.Pow(v, A.Num(k / a)))
        if dentro:
            fuera = A.Mul(fuera, A.Call("exp", (_limpio(_suma(dentro)),)))
        fuera = _limpio(fuera)
        n = _factores(fuera)
        fuera = _producto([(e, k) for e, k in n if not isinstance(e, A.Num)])       # el número suelto, a la constante
        unidad = isinstance(fuera, A.Num)
        entre = isinstance(fuera, A.Div) and isinstance(fuera.left, A.Num) and fuera.left.value == 1
        if entre:
            derecha = f"{K}/{_paren(fuera.right)}"
        else:
            derecha = K if unidad else f"{K}*{_paren(fuera)}"
        return A.Div(u, fuera), f"{_texto(u)} = {derecha}"
    todo = [(-k, e) for k, e in h] + g
    m = lcm(*(k.denominator for k, _ in todo))
    d = gcd(*(int(k * m) for k, _ in todo))
    f = Fraction(m, d) * (1 if todo[0][0] > 0 else -1)
    psi = _suma([(k * f, e) for k, e in todo])
    return psi, f"{_texto(psi)} = {K}"


def _paren(e: A.Expr) -> str:
    return f"({_texto(e)})" if isinstance(e, (A.Add, A.Sub, A.Mul, A.Div, A.Neg)) else _texto(e)


def _cruce(phi: A.Expr, psi: A.Expr, x: str, y: str, polares: bool) -> list[dict[str, float]] | None:
    """El producto de las pendientes en los puntos donde se puede medir, o None si en alguno no es −1."""
    px, py, qx, qy = (DM.differentiate(e, v) for e, v in ((phi, x), (phi, y), (psi, x), (psi, y)))
    out = []
    for a, b in _PUNTOS:
        env = {x: a, y: b}
        v = [_vale(e, env) for e in (px, py, qx, qy)]
        if None in v:
            continue
        fx, fy, gx, gy = v
        if polares:                                         # el gradiente lleva 1/r en el ángulo
            fx, gx = fx / b, gx / b
        tam = (fx * fx + fy * fy) ** 0.5 * (gx * gx + gy * gy) ** 0.5
        if tam < 1e-12:
            continue
        if abs(fx * gx + fy * gy) > 1e-8 * tam:
            return None
        if abs(fy * gy) > 1e-9 * tam:
            out.append({"x": a, "y": b, "prod": (fx * gx) / (fy * gy)})
        else:
            out.append({"x": a, "y": b, "prod": -1.0})      # una es vertical y la otra horizontal
    return out if len(out) >= 5 else None


def _conocidas(x: str, y: str, polares: bool, K: str) -> list[tuple[str, str]]:
    """Familias que la integración da de forma enredada: se prueban, y solo valen si cortan en ángulo recto."""
    if polares:
        return [(f"{y}/(1 {s} {f}({x}))", f"{y} = {K}*(1 {s} {f}({x}))") for f in ("cos", "sin") for s in "-+"]
    return [(f"{x}^2 + {y}^2", f"{x}^2 + {y}^2 = {K}"), (f"{x}^2 - {y}^2", f"{x}^2 - {y}^2 = {K}"), (f"{x}*{y}", f"{x}*{y} = {K}"), (f"({x}^2 + {y}^2)/{y}", f"{x}^2 + {y}^2 = 2*{K}*{y}"), (f"({x}^2 + {y}^2)/{x}", f"{x}^2 + {y}^2 = 2*{K}*{x}")]


def _por_primer_orden(r: A.Expr, phi: A.Expr, x: str, y: str, K: str, polares: bool, trace: Trace) -> tuple[str, list[dict[str, float]]] | None:
    """Con los métodos de las ecuaciones de primer orden; la solución se vuelve a medir."""
    from academic_core.domain.circuits.mathlab import edo_primer_orden

    try:
        sol = edo_primer_orden.primer_orden(f"{y}' = {_texto(r)}", x, y, None, trace).solucion
    except AcademicCoreError:
        return None
    m = re.fullmatch(r"(.+?) = (.+)", sol)
    if not m or "C" not in mvexpr_walk.variables(mvexpr_parser.parse(f"({m[1]}) - ({m[2]})")):
        return None
    try:
        psi = _limpio(_despeja(mvexpr_parser.parse(f"({m[1]}) - ({m[2]})"), "C", x, y))
    except AcademicCoreError:
        return None
    puntos = _cruce(phi, psi, x, y, polares)
    return None if puntos is None else (re.sub(r"\bC\b", K, sol), puntos)


def _escrita(e: A.Expr, x: str, y: str) -> str:
    """El texto más limpio de los que valen lo mismo."""
    mejor = _enteros(e)
    pares = [(_vale(e, {x: a, y: b}), _vale(mejor, {x: a, y: b})) for a, b in _PUNTOS]
    return _texto(mejor if all(u is not None and v is not None and abs(u - v) < 1e-9 * (1 + abs(u)) for u, v in pares) else e)


def trayectorias_ortogonales(ecuacion: str, constante: str = "", coord: str = "cartesianas", var_x: str = "x", var_y: str = "y",
                             trace: Trace | None = None) -> ResultadoTrayectorias:
    trace = trace if trace is not None else Trace()
    polares = coord.lower().strip() in ("polar", "polares")
    partes = ecuacion.strip().split("=")
    if len(partes) != 2:
        raise _error("BAD_INPUT", "la familia se escribe con un igual, como y = c*x^2")
    if polares and (var_x, var_y) == ("x", "y"):
        var_x, var_y = ("th" if re.search(r"\bth\b", ecuacion) else "θ"), "r"
    f = mvexpr_parser.parse(f"({partes[0]}) - ({partes[1]})")
    letras = sorted(mvexpr_walk.variables(f) - {var_x, var_y})
    c = constante if constante and constante in letras else letras[0] if len(letras) == 1 else ""
    if not c:
        raise _error("BAD_INPUT", "hace falta una sola constante que recorra la familia, como c en y = c*x^2" if not constante or not letras else f"no aparece la constante {constante}")
    if len(letras) > 1:
        raise _no(f"además de {c} hay más letras: {', '.join(v for v in letras if v != c)}")
    K = "K" if c != "K" else "C"
    trace.metodo("edo.trayectorias_ortogonales", "Se buscan las curvas que cortan a todas las de la familia en ángulo recto",
                 why="dos rectas son perpendiculares cuando el producto de sus pendientes es −1")
    phi = _despeja(f, c, var_x, var_y)
    trace.regla("trayectorias.constante", f"Se despeja la constante: {_texto(phi)}, que no cambia a lo largo de cada curva", why="así desaparece de la ecuación y vale para toda la familia a la vez")
    fx, fy = DM.differentiate(phi, var_x), DM.differentiate(phi, var_y)
    nula = lambda e: all(abs(v) < 1e-12 for a, b in _PUNTOS if (v := _vale(e, {var_x: a, var_y: b})) is not None)  # noqa: E731
    d = f"d{var_y}/d{var_x}" if polares else f"{var_y}'"
    if nula(fy) or nula(fx):                                # rectas verticales u horizontales (en polares, radios o circunferencias)
        otra, propia = (var_y, var_x) if nula(fy) else (var_x, var_y)
        trace.regla("trayectorias.rectas", f"En la familia {propia} no cambia; en las ortogonales no cambia {otra}")
        return ResultadoTrayectorias(ecuacion, f"{propia} constante", f"{otra} constante", f"{otra} = {K}", "polares" if polares else "cartesianas", [], trace,
                                     V.Seal(V.VERIFIED, "una familia va en la dirección de un eje y la otra, en la del otro", ""))
    suya = _reduce(_limpio(A.Neg(A.Div(fx, fy))))
    r = _reduce(_limpio(A.Div(A.Mul(A.Pow(A.Sym(var_y), A.Num(Fraction(2))), fy), fx) if polares else A.Div(fy, fx)))
    suya_t, r_t = _escrita(suya, var_x, var_y), _escrita(r, var_x, var_y)
    trace.regla("trayectorias.familia", f"La familia cumple {d} = {suya_t}")
    trace.regla("trayectorias.ortogonal", f"Las ortogonales cumplen {d} = {r_t}",
                why=f"en polares, la dirección perpendicular se tiene cambiando {d} por −{var_y}²/({d})" if polares else "la pendiente se cambia por su inversa con el signo contrario")
    hecho = None
    if (partes_r := _separa(r, var_x, var_y)) is not None:
        from academic_core.domain.circuits.mathlab import edo_base

        g, h = partes_r
        try:
            G, H = edo_base._prim(_limpio(A.Div(A.Num(Fraction(1)), h)), var_y), edo_base._prim(g, var_x)
            psi, texto = _escribe(G, H, K)
            if (puntos := _cruce(phi, psi, var_x, var_y, polares)) is not None:
                hecho = texto, puntos
                trace.regla("trayectorias.separar", f"Se separan las variables y se integra cada lado: {_texto(G)} = {_texto(H)} + {K}", after=texto)
        except AcademicCoreError:
            hecho = None
    if hecho is None or polares and "tan(" in hecho[0]:
        for psi_t, texto in _conocidas(var_x, var_y, polares, K):
            if (puntos := _cruce(phi, mvexpr_parser.parse(psi_t), var_x, var_y, polares)) is not None:
                hecho = texto, puntos
                trace.regla("trayectorias.integrada", f"Las curvas {texto} cumplen esa ecuación")
                break
    if hecho is None:
        hecho = _por_primer_orden(r, phi, var_x, var_y, K, polares, trace)
    if hecho is None:
        raise _no(f"las ortogonales cumplen {d} = {r_t}, y esa ecuación no se ha sabido integrar")
    texto, puntos = hecho
    return ResultadoTrayectorias(ecuacion, f"{d} = {suya_t}", f"{d} = {r_t}", texto, "polares" if polares else "cartesianas", puntos, trace,
                                 V.Seal(V.VERIFIED, f"midiendo el ángulo de corte en {len(puntos)} puntos", "las dos curvas que pasan por cada uno se cortan en ángulo recto"))


__all__ = ["ResultadoTrayectorias", "trayectorias_ortogonales"]
