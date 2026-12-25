# SPDX-License-Identifier: MIT
"""«Halla a, b y c para que f pase por un punto y tenga un máximo en otro»: cada condición es una ecuación en las letras.

Después se vuelve a la función con los números puestos: se rehace cada cuenta y se mira si el extremo es del tipo que se pide, porque
f′ = 0 no lo asegura. Si no lo es, se dice que esos valores no sirven.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from academic_core.domain.circuits.mathlab import derive_mv, mvexpr_evaluacion_especiales, mvexpr_parser, mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab.contrato import error
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.valores_de_una_letra import _escrito, _soluciones, por_potencias
from academic_core.errors import UnsupportedError

_p, _t = mvexpr_presentacion.pretty, mvexpr_presentacion.text
_valor = mvexpr_evaluacion_especiales.valor_real
_N = r"([^\s,;()]+(?:\([^()]*\))?[^\s,;()]*)"
_PAR = r"\(\s*([^,;()]+(?:\([^()]*\))?)\s*[,;]\s*([^,;()]+(?:\([^()]*\))?)\s*\)"
_TIPOS = {"max": "máximo", "min": "mínimo", "ext": "extremo", "inf": "inflexión"}


@dataclass(frozen=True)
class Condicion:
    orden: int            # 0: f, 1: f′, 2: f″
    x: A.Expr
    vale: A.Expr
    tipo: str = ""        # máximo, mínimo, extremo, inflexión: lo que hay que comprobar después
    dicho: str = ""


def _lee(t: str) -> A.Expr:
    return mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(t.strip()))


def lee(texto: str, x: str) -> list[Condicion]:
    """«pasa por (1, 2); máximo en x = 3; f'(0) = 1; tangente y = 2x + 1 en x = 0»."""
    out: list[Condicion] = []
    cero = _lee("0")
    for trozo in (q.strip() for q in str(texto).split(";")):
        if not trozo:
            continue
        llano = trozo.replace("′", "'").replace("″", "''").replace("−", "-")
        eq = rf"(?:{x}\s*=\s*)?"
        if m := re.fullmatch(rf"pasa por {_PAR}", llano):
            out.append(Condicion(0, _lee(m[1]), _lee(m[2]), dicho=trozo))
        elif m := re.fullmatch(r"[a-zA-Z]('{0,2})\(([^()]+)\)\s*=\s*(.+)", llano):
            out.append(Condicion(len(m[1]), _lee(m[2]), _lee(m[3]), dicho=trozo))
        elif m := re.fullmatch(rf"(m[aá]ximo|m[ií]nimo|extremo|inflexi[oó]n) en (?:{_PAR}|{eq}(.+))", llano):
            tipo = _TIPOS[m[1][:3].replace("á", "a").replace("í", "i")]
            en = _lee(m[2] or m[4])
            if m[3]:
                out.append(Condicion(0, en, _lee(m[3]), dicho=trozo))
            out.append(Condicion(2 if tipo == "inflexión" else 1, en, cero, tipo, trozo))
        elif m := re.fullmatch(rf"tangente horizontal en {eq}(.+)", llano):
            out.append(Condicion(1, _lee(m[1]), cero, dicho=trozo))
        elif m := re.fullmatch(rf"pendiente (\S+) en {eq}(.+)", llano):
            out.append(Condicion(1, _lee(m[2]), _lee(m[1]), dicho=trozo))
        elif m := re.fullmatch(rf"tangente (?:y\s*=\s*)?(.+?) en {eq}(.+)", llano):
            recta, en = _lee(m[1]), _lee(m[2])
            if mvexpr_walk.variables(recta) - {x}:
                raise error("BAD_INPUT", f"en la recta tangente «{m[1]}» solo puede ir {x}")
            out += [Condicion(0, en, mvexpr_walk.substitute(recta, x, en), dicho=trozo), Condicion(1, en, derive_mv.differentiate(recta, x), dicho=trozo)]
        else:
            raise error("BAD_INPUT", f"no se entiende la condición «{trozo}»: vale «pasa por (1, 2)», «máximo en x = 3», «inflexión en (0, 1)», «f'(1) = 2», «tangente y = 2x en x = 1»")
    if not out:
        raise error("BAD_INPUT", "faltan las condiciones, por ejemplo «pasa por (1, 2); máximo en x = 3»")
    return out


def _tipo_real(ds: list[A.Expr], x: str, a: float) -> str:
    """Qué hay de verdad en x = a, mirando el signo de la derivada a los dos lados."""
    def signos(e: A.Expr) -> tuple[int, int]:
        vs = []
        for h in (-1, 1):
            ys = [_valor(e, {x: a + h * d * max(1.0, abs(a))}) for d in (1e-3, 1e-4)]
            vs.append(0 if None in ys or ys[0] * ys[1] <= 0 else 1 if ys[1] > 0 else -1)
        return vs[0], vs[1]

    s = signos(ds[1])
    if s in ((1, -1), (-1, 1)):
        return "máximo" if s == (1, -1) else "mínimo"
    return "inflexión" if signos(ds[2]) in ((1, -1), (-1, 1)) else ""


def halla(f: A.Expr, x: str, condiciones: str, trace: Trace) -> tuple[list[tuple[dict[str, str], str]], list[str]]:
    """([(valores de las letras, la función)], lo que no ha servido y por qué)."""
    cs = lee(condiciones, x)
    letras = sorted(mvexpr_walk.variables(f) - {x})
    if not letras:
        raise error("BAD_INPUT", "la función no tiene ninguna letra que hallar")
    if len(letras) > 6:
        raise UnsupportedError("como mucho seis letras")
    ds = [f]
    for _ in range(2):
        ds.append(derive_mv.differentiate(ds[-1], x))
    trace.metodo("condiciones.ecuaciones", "Cada condición es una ecuación con las letras", why="pasar por un punto habla de f; un extremo o una tangente, de f′; una inflexión, de f″")
    ecs = []
    for c in cs:
        lado = mvexpr_walk.substitute(ds[c.orden], x, c.x)
        trace.regla("condiciones.una", f"{c.dicho}: f{'′' * c.orden}({_p(c.x)}) = {_p(c.vale)}", after=f"{_p(por_potencias(lado, x))} = {_p(c.vale)}")
        if mvexpr_walk.variables(lado) | mvexpr_walk.variables(c.vale):
            ecs.append(f"{_t(lado)} = {_t(c.vale)}")
        elif abs((_valor(lado, {}) or 0.0) - _valor(c.vale, {})) > 1e-9:
            return [], [f"«{c.dicho}» no se cumple con ningún valor de las letras"]
    if not ecs:
        raise error("BAD_INPUT", "las condiciones no dependen de las letras")
    ecs = list(dict.fromkeys(ecs))
    usadas = sorted(set().union(*(mvexpr_walk.variables(_lee(e.replace("=", "-(") + ")")) for e in ecs)))
    if len(usadas) > len(ecs):
        raise error("BAD_INPUT", f"hay {len(usadas)} letras ({', '.join(usadas)}) y {len(ecs)} {'condición' if len(ecs) == 1 else 'condiciones'}: falta algún dato")
    sale = _soluciones({"ecuaciones": "; ".join(ecs)} if len(ecs) > 1 or len(usadas) > 1 else {"ecuacion": ecs[0], "var": usadas[0]})
    if len(usadas) == 1 and len(ecs) == 1:
        sale = [s if " = " in s else f"{usadas[0]} = {s}" for s in sale]
    buenas, malas = [], []
    for s in sale:
        datos = dict(re.findall(r"([^\W\d_]) = ((?:[^,()]|\([^()]*\))+)", s))
        if not datos or any(mvexpr_walk.variables(_lee(v)) for v in datos.values()) or set(datos) != set(usadas):
            raise UnsupportedError("con esas condiciones quedan letras libres: falta algún dato")
        puesta = [d for d in ds]
        for k, v in datos.items():
            puesta = [mvexpr_walk.substitute(d, k, _lee(v)) for d in puesta]
        dicho = ", ".join(f"{k} = {_escrito(v)}" for k, v in datos.items())
        fallo = ""
        for c in cs:
            a = _valor(c.x, {})
            y = _valor(puesta[c.orden], {**{k: 1.37 for k in letras if k not in datos}, x: a})
            if y is None or abs(y - _valor(c.vale, {})) > 1e-7 * max(1.0, abs(y)):
                raise UnsupportedError("al poner los valores una condición no se cumple")
            if c.tipo and set(letras) == set(datos):
                hay = _tipo_real(puesta, x, a)
                if hay != c.tipo and not (c.tipo == "extremo" and hay in ("máximo", "mínimo")):
                    fallo = f"con {dicho}, en {x} = {_p(c.x)} hay {'un ' + hay if hay in ('máximo', 'mínimo') else 'una inflexión' if hay else 'otra cosa'}, no {'una' if c.tipo == 'inflexión' else 'un'} {c.tipo}"
        if fallo:
            malas.append(fallo)
            continue
        buenas.append(({k: _escrito(v) for k, v in datos.items()}, _p(por_potencias(puesta[0], x))))
    if buenas and set(usadas) != set(letras):
        malas.append(f"{', '.join(sorted(set(letras) - set(usadas)))} puede valer cualquier número")
    return buenas, malas


__all__ = ["halla", "lee"]
