# SPDX-License-Identifier: MIT
"""Figuras y cuerpos sencillos: con los datos justos salen todas sus medidas («rectángulo de perímetro 20 y base 4», «círculo de área 25π»).

Cada figura se describe con una o dos medidas básicas y las demás como fórmulas de esas. Los datos dan las ecuaciones; las soluciones que no
son positivas se quitan, y si quedan dos figuras distintas se dice en vez de elegir una.
"""

from __future__ import annotations

from dataclasses import dataclass

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion as pres
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.mvexpr_evaluacion_especiales import valor_real
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError


@dataclass(frozen=True)
class Figura:
    basicas: dict[str, str]                                   # letra → nombre
    medidas: dict[str, str]                                   # nombre → fórmula en esas letras
    cumple: tuple[str, ...] = ()                              # lo que tiene que ser > 0 además de las medidas
    simetrica: bool = False                                   # cambiar una básica por otra da la misma figura


FIGURAS: dict[str, Figura] = {
    "cuadrado": Figura({"a": "lado"}, {"perímetro": "4*a", "área": "a^2", "diagonal": "a*sqrt(2)"}),
    "rectángulo": Figura({"b": "base", "h": "altura"}, {"perímetro": "2*b + 2*h", "área": "b*h", "diagonal": "sqrt(b^2 + h^2)"}, simetrica=True),
    "triángulo equilátero": Figura({"a": "lado"}, {"perímetro": "3*a", "altura": "a*sqrt(3)/2", "área": "a^2*sqrt(3)/4"}),
    "triángulo isósceles": Figura({"b": "base", "a": "lado igual"}, {"perímetro": "b + 2*a", "altura": "sqrt(a^2 - b^2/4)", "área": "b*sqrt(a^2 - b^2/4)/2"}, ("2*a - b",)),
    "triángulo rectángulo": Figura({"b": "cateto", "c": "otro cateto"}, {"hipotenusa": "sqrt(b^2 + c^2)", "perímetro": "b + c + sqrt(b^2 + c^2)", "área": "b*c/2", "altura sobre la hipotenusa": "b*c/sqrt(b^2 + c^2)"}, simetrica=True),
    "rombo": Figura({"D": "diagonal", "d": "otra diagonal"}, {"lado": "sqrt(D^2 + d^2)/2", "perímetro": "2*sqrt(D^2 + d^2)", "área": "D*d/2"}, simetrica=True),
    "hexágono regular": Figura({"a": "lado"}, {"perímetro": "6*a", "apotema": "a*sqrt(3)/2", "área": "3*a^2*sqrt(3)/2"}),
    "círculo": Figura({"r": "radio"}, {"diámetro": "2*r", "longitud": "2*pi*r", "área": "pi*r^2"}),
    "cubo": Figura({"a": "arista"}, {"diagonal de una cara": "a*sqrt(2)", "diagonal": "a*sqrt(3)", "área": "6*a^2", "volumen": "a^3"}),
    "esfera": Figura({"r": "radio"}, {"diámetro": "2*r", "área": "4*pi*r^2", "volumen": "4*pi*r^3/3"}),
    "cilindro": Figura({"r": "radio", "h": "altura"}, {"diámetro": "2*r", "área lateral": "2*pi*r*h", "área": "2*pi*r^2 + 2*pi*r*h", "volumen": "pi*r^2*h"}),
    "cono": Figura({"r": "radio", "h": "altura"}, {"diámetro": "2*r", "generatriz": "sqrt(r^2 + h^2)", "área lateral": "pi*r*sqrt(r^2 + h^2)", "área": "pi*r^2 + pi*r*sqrt(r^2 + h^2)", "volumen": "pi*r^2*h/3"}),
    "pirámide de base cuadrada": Figura({"a": "lado de la base", "h": "altura"}, {"altura de una cara": "sqrt(h^2 + a^2/4)", "área lateral": "2*a*sqrt(h^2 + a^2/4)", "área": "a^2 + 2*a*sqrt(h^2 + a^2/4)", "volumen": "a^2*h/3"}),
    "prisma de base cuadrada": Figura({"a": "lado de la base", "h": "altura"}, {"diagonal": "sqrt(2*a^2 + h^2)", "área lateral": "4*a*h", "área": "2*a^2 + 4*a*h", "volumen": "a^2*h"}),
}


def _e(t: object) -> A.Expr:
    return mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(str(t)))


def _vale(e: A.Expr, en: dict[str, float]) -> float | None:
    return valor_real(e, en)


def _simple(e: A.Expr) -> A.Expr:
    r = C.calcular(C.Peticion("simplificar", pres.text(e)))
    v, w = _vale(e, {}), None if r.exacto_expr is None else _vale(r.exacto_expr, {})
    if v is None or w is None or abs(v - w) > 1e-9 * (1 + abs(v)):
        return _sin_fraccion_abajo(e)
    return _sin_fraccion_abajo(r.exacto_expr)


def _numero(e: A.Expr) -> A.Num | None:
    """`e` si es un número, también escrito como división (1/10)."""
    if isinstance(e, A.Num):
        return e
    if isinstance(e, A.Div) and isinstance(e.left, A.Num) and isinstance(e.right, A.Num) and e.right.value:
        return A.Num(e.left.value / e.right.value)
    return None


def _sin_fraccion_abajo(e: A.Expr) -> A.Expr:
    if isinstance(e, A.Call):
        return A.Call(e.name, tuple(_sin_fraccion_abajo(a) for a in e.args))
    if isinstance(e, A.Root):                                 # √(1/(1/10·π)) = √(10/π)
        return A.Root(e.degree, _sin_fraccion_abajo(e.radicand))
    if isinstance(e, (A.Mul, A.Add)):
        return type(e)(_sin_fraccion_abajo(e.left), _sin_fraccion_abajo(e.right))
    if isinstance(e, A.Div) and isinstance(e.left, A.Num) and isinstance(e.right, A.Mul) and (abajo := _numero(e.right.left)):      # 100/(4·π) = 25/π
        k = e.left.value / abajo.value
        resto = e.right.right if k.denominator == 1 else A.Mul(A.Num(k.denominator), e.right.right)
        return A.Div(A.Num(k.numerator), resto)
    return e


def _pon(e: A.Expr, valores: dict[str, A.Expr]) -> A.Expr:
    for k, v in valores.items():
        e = mvexpr_walk.substitute(e, k, v)
    return e


def _formulas(f: Figura) -> dict[str, A.Expr]:
    return {n: A.Sym(x) for x, n in f.basicas.items()} | {n: _e(t) for n, t in f.medidas.items()}


def _despeja(f: Figura, x: str, igualdades: list[tuple[A.Expr, A.Expr]], trace: Trace) -> list[A.Expr]:
    izq, der = igualdades[0]
    trace.regla("figura.ecuacion", f"{pres.pretty(izq)} = {pres.pretty(der)}")
    r = C.calcular(C.Peticion("resolver", {"ecuacion": f"{pres.text(izq)} = {pres.text(der)}", "var": x}))
    if r.sello.verdict != V.VERIFIED or not isinstance(r.exacto, (list, tuple)):
        raise UnsupportedError("la ecuación que sale no se ha podido resolver entera")
    out = []
    for s in map(str, r.exacto):
        if not s.startswith("sin solución"):
            e = _e(s.split(" = ")[-1].split(" ≈ ")[0])
            if (v := _vale(e, {})) is None:
                raise UnsupportedError("la ecuación que sale no tiene soluciones sueltas")
            if v > 0:
                out.append(_simple(e))
    trace.regla("figura.despeja", "Se despeja y se queda lo positivo", after=" o ".join(f"{x} = {pres.pretty(e)}" for e in out) or "ninguna solución positiva")
    return out


def _sin_raiz(izq: A.Expr, der: A.Expr) -> tuple[A.Expr, A.Expr]:
    """k·√E = d, con d > 0, es lo mismo que E = (d/k)²."""
    k: A.Expr = A.Num(1)
    r = izq
    if isinstance(r, A.Mul) and isinstance(r.left, A.Num):
        k, r = r.left, r.right
    elif isinstance(r, A.Div) and isinstance(r.right, A.Num):
        k, r = A.Div(A.Num(1), r.right), r.left
    return (r.radicand, _simple(A.Pow(A.Div(der, k), A.Num(2)))) if isinstance(r, A.Root) and r.degree == 2 else (izq, der)


def _sistema(f: Figura, igualdades: list[tuple[A.Expr, A.Expr]], trace: Trace) -> list[dict[str, A.Expr]]:
    x, y = f.basicas
    igualdades = [_sin_raiz(i, d) for i, d in igualdades]
    escritas = [f"{pres.text(i)} = {pres.text(d)}" for i, d in igualdades]
    trace.regla("figura.sistema", "Dos ecuaciones con dos incógnitas", after="; ".join(f"{pres.pretty(i)} = {pres.pretty(d)}" for i, d in igualdades))
    r = C.calcular(C.Peticion("resolver", {"ecuaciones": "; ".join(escritas), "vars": [x, y]}))
    if r.sello.verdict == V.VERIFIED and str(r.exacto).startswith("sin solución"):
        return []
    if r.sello.verdict != V.VERIFIED or not isinstance(r.exacto, (list, tuple)):
        raise UnsupportedError("el sistema que sale no se ha podido resolver entero")
    out = []
    for s in map(str, r.exacto):
        partes = dict(p.split(" = ") for p in s.replace(" y ", ", ").split(", ") if p.count(" = ") == 1)
        if set(partes) != {x, y}:
            if s.startswith("sin solución"):
                continue
            raise UnsupportedError("el sistema que sale no se ha podido leer")
        uno = {k: _e(v.split(" ≈ ")[0]) for k, v in partes.items()}
        n = {k: _vale(v, {}) for k, v in uno.items()}
        if any(v is None for v in n.values()):
            raise UnsupportedError("el sistema que sale no tiene soluciones sueltas")
        if all(v > 0 for v in n.values()):
            out.append(uno)
    return out


def mide(nombre: str, datos: dict[str, object], pide: str, trace: Trace) -> dict[str, str]:
    """Todas las medidas de la figura, con la que se pide delante."""
    f = FIGURAS.get(nombre)
    if f is None:
        raise C.error("BAD_INPUT", f"figura desconocida; se admite: {', '.join(FIGURAS)}")
    formulas = _formulas(f)
    if raros := [k for k in (*datos, *([pide] if pide else ())) if k not in formulas]:
        raise C.error("BAD_INPUT", f"un {nombre} no lleva «{raros[0]}»; se admite: {', '.join(formulas)}")
    if len(datos) != len(f.basicas):
        raise C.error("BAD_INPUT", f"para un {nombre} {'hace falta 1 dato' if len(f.basicas) == 1 else 'hacen falta 2 datos'}, y hay {len(datos)}")
    valores = {k: _e(v) for k, v in datos.items()}
    if any(mvexpr_walk.variables(v) or (_vale(v, {}) or 0) <= 0 for v in valores.values()):
        raise C.error("BAD_INPUT", "cada dato tiene que ser un número positivo")
    trace.metodo("figura.formulas", "Se escriben los datos con las fórmulas de la figura y se despeja lo que falta", why="; ".join(f"{k} = {pres.pretty(formulas[k])}" for k in datos))
    puestas = {x: valores[n] for x, n in f.basicas.items() if n in valores}
    resto = [(formulas[k], v) for k, v in valores.items() if k not in f.basicas.values()]
    if len(puestas) == len(f.basicas):
        soluciones = [puestas]
    elif len(f.basicas) - len(puestas) == 1:
        x = next(v for v in f.basicas if v not in puestas)
        soluciones = [puestas | {x: s} for s in _despeja(f, x, [(_pon(i, puestas), d) for i, d in resto], trace)]
    else:
        soluciones = _sistema(f, resto, trace)
    buenas = []
    for s in soluciones:
        n = {k: _vale(v, {}) for k, v in s.items()}
        medidas = {k: _vale(e, n) for k, e in formulas.items()}
        if any((_vale(_e(c), n) or 0) <= 0 for c in f.cumple) or any(v is None or v <= 0 for v in medidas.values()):
            continue
        if any(abs(medidas[k] - _vale(v, {})) > 1e-8 * (1 + abs(medidas[k])) for k, v in valores.items()):
            raise UnsupportedError("lo que sale no cumple los datos")
        if f.simetrica and not puestas and any(all(abs(m[k] - medidas[k]) < 1e-9 * (1 + medidas[k]) for k in f.medidas) for _s, m in buenas):
            continue                                          # la misma figura, girada
        buenas.append((s, medidas))
    if not buenas:
        raise UnsupportedError(f"no hay ningún {nombre} con esos datos")
    if len(buenas) > 1:
        raise UnsupportedError(f"hay más de un {nombre} con esos datos: hace falta otro distinto")
    s, medidas = buenas[0]
    out: dict[str, str] = {}
    for k in dict.fromkeys(([pide] if pide else []) + [k for k in formulas if k not in datos]):
        e = _simple(_pon(formulas[k], s))
        exacto = pres.pretty(e)
        out[k[0].upper() + k[1:]] = exacto if _entero(exacto) else f"{exacto} ≈ {_decimal(medidas[k])}"
        trace.regla("figura.medida", f"{k[0].upper() + k[1:]}: {pres.pretty(formulas[k])}", after=out[k[0].upper() + k[1:]])
    return out


def _entero(t: str) -> bool:
    return t.isdigit()


def _decimal(v: float) -> str:
    return f"{v:.6g}".replace(".", ",")


__all__ = ["FIGURAS", "mide"]
