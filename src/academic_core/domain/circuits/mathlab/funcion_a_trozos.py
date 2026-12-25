# SPDX-License-Identifier: MIT
"""Funciones dadas por tramos: se leen las condiciones (x < 1, 1 ≤ x < 3, x = 2, resto), se mira en cada unión el límite por cada lado y el valor, y se dice si es continua y derivable. Con letras, primero se hallan para que lo sea."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, replace
from fractions import Fraction

from academic_core.domain.circuits.mathlab import calculo_extra, estudio_diferenciabilidad, limites_motor, limites_pliega_tasas, mvexpr_evaluacion_especiales, mvexpr_parser, mvexpr_presentacion, mvexpr_valor_exacto, mvexpr_walk
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import ValidationError

_ESTRICTO = {"<": True, "<=": False, ">": True, ">=": False}


@dataclass(frozen=True)
class Tramo:
    f: A.Expr
    desde: A.Expr | None                                    # None: desde −∞
    con_desde: bool
    hasta: A.Expr | None
    con_hasta: bool


@dataclass(frozen=True)
class Union:
    punto: A.Expr
    antes: str
    despues: str
    valor: str
    continua: bool
    clase: str
    derivable: bool | None = None
    derivadas: tuple[str, str] = ("", "")


def _malo(texto: str) -> ValidationError:
    return ValidationError("BAD_INPUT: " + texto)


def _v(e: A.Expr | None, sin: float) -> float:
    if e is None:
        return sin
    v = mvexpr_evaluacion_especiales.valor_real(e, {})
    if v is None:
        raise _malo(f"«{mvexpr_presentacion.pretty(e)}» tiene que ser un número")
    return v


def lee(trozos, var: str, parametros: list[str]) -> list[Tramo]:
    """«x+1 si x<1; x^2 si x>=1», o [["x+1", "x<1"], ["x^2", "x>=1"]], de izquierda a derecha y sin solaparse."""
    if isinstance(trozos, str):                             # «x+1 si x<1; x^2 si x>=1»
        trozos = [re.split(r"\s+(?:si|if)\s+", t.strip(), maxsplit=1) if re.search(r"\s(?:si|if)\s", t) else re.split(r"\s+(?=en otro caso|en el resto)", t.strip(), maxsplit=1) for t in trozos.split(";") if t.strip()]
    from academic_core.domain.circuits.mathlab import calculadoras_series

    out, resto = [], None
    if not isinstance(trozos, (list, tuple)) or len(trozos) < 2 or any(not isinstance(t, (list, tuple)) or len(t) != 2 for t in trozos):
        raise _malo("los «trozos» son al menos dos parejas [fórmula, condición]")
    for formula, condicion in trozos:
        f = mvexpr_parser.parse(str(formula), nombres={*parametros, var})
        f = calculadoras_series._e_como_exp(f)              # e^x: su pendiente en 0 es 1, no ln(e)
        sobran = mvexpr_walk.variables(f) - {var, *parametros}
        if sobran:
            raise _malo(f"no se sabe qué es «{', '.join(sorted(sobran))}» en {formula}")
        c = str(condicion).replace("≤", "<=").replace("≥", ">=").replace("≠", "!=").replace(" ", "").replace("=<", "<=").replace("=>", ">=")
        num = lambda t: mvexpr_parser.parse({"-oo": "0", "oo": "0"}.get(t, t))  # noqa: E731
        inf = lambda t: t in ("-oo", "oo", "-∞", "∞", "+∞")  # noqa: E731
        V = re.escape(var)
        if re.fullmatch(r"(?:resto|enotrocaso|enelresto|sino|otherwise)", c) or re.fullmatch(rf"{V}!=.+", c):
            if resto is not None:
                raise _malo("solo un trozo puede ser «en otro caso»")
            resto = f, (num(c.split("!=")[1]) if "!=" in c else None)
        elif m := re.fullmatch(rf"([^<>=]+)(<=?){V}(<=?)([^<>=]+)", c):
            out.append(Tramo(f, None if inf(m[1]) else num(m[1]), m[2] == "<=", None if inf(m[4]) else num(m[4]), m[3] == "<="))
        elif m := re.fullmatch(rf"([^<>=]+)(>=?){V}(>=?)([^<>=]+)", c):
            out.append(Tramo(f, num(m[4]), m[3] == ">=", num(m[1]), m[2] == ">="))
        elif m := re.fullmatch(rf"{V}=([^<>=]+)", c):
            out.append(Tramo(f, num(m[1]), True, num(m[1]), True))
        elif (m := re.fullmatch(rf"{V}([<>]=?)([^<>=]+)", c)) or (n := re.fullmatch(rf"([^<>=]+)([<>]=?){V}", c)):
            signo, donde = (m[1], m[2]) if m else (n[2].translate(str.maketrans("<>", "><")), n[1])
            cerrado = not _ESTRICTO[signo]
            out.append(Tramo(f, None, False, num(donde), cerrado) if signo[0] == "<" else Tramo(f, num(donde), cerrado, None, False))
        else:
            raise _malo(f"no se entiende la condición «{condicion}»: se admite x<1, 1<=x<3, x=2 o «resto»")
    out.sort(key=lambda t: (_v(t.desde, -math.inf), _v(t.hasta, math.inf)))
    if resto is not None:                                   # lo que falta
        f, menos = resto
        out = _rellena(out, f)
    for t in out:
        if _v(t.desde, -math.inf) > _v(t.hasta, math.inf):
            raise _malo("hay una condición que no se cumple nunca")
    for x, y in zip(out, out[1:], strict=False):
        a, b = _v(x.hasta, math.inf), _v(y.desde, -math.inf)
        if a > b:
            raise _malo("dos trozos se pisan")
    for i, (x, y) in enumerate(zip(out, out[1:], strict=False)):
        if x.hasta is not None and y.desde is not None and _v(x.hasta, 0) == _v(y.desde, 0) and x.con_hasta and y.con_desde:
            if not parametros and not _iguales(_en(x.f, var, x.hasta), _en(y.f, var, x.hasta)):      # x ≤ 1 y x ≥ 1 se escribe mucho; vale si dicen lo mismo
                raise _malo(f"dos trozos dan valores distintos en {var} = {mvexpr_presentacion.pretty(x.hasta)}")
            out[i + 1] = replace(y, con_desde=False)
    return out


def _rellena(tramos: list[Tramo], f: A.Expr) -> list[Tramo]:
    out: list[Tramo] = []
    desde, con = None, True
    for t in tramos:
        a, b = _v(desde, -math.inf), _v(t.desde, -math.inf)
        if a < b or a == b and con and not t.con_desde and desde is not None:
            out.append(Tramo(f, desde, con and desde is not None, t.desde, not t.con_desde))
        out.append(t)
        desde, con = t.hasta, not t.con_hasta
        if t.hasta is None:
            return out
    return [*out, Tramo(f, desde, con, None, False)]


def _lim(f: A.Expr, var: str, c: A.Expr, lado: str) -> tuple[str, A.Expr | None]:
    r = limites_motor.limite(f, var, mvexpr_presentacion.text(c), lado)
    return r.valor, r.expr


def _iguales(x: A.Expr, y: A.Expr) -> bool:
    return estudio_diferenciabilidad._mismo_valor(x, y)


def _en(f: A.Expr, var: str, c: A.Expr) -> A.Expr:
    return limites_pliega_tasas._limpio(mvexpr_walk.substitute(f, var, c))


def condiciones(tramos: list[Tramo], var: str, derivable: bool, trace: Trace) -> list[A.Expr]:
    """Lo que tiene que valer cero para que sea continua (y derivable) en cada unión."""
    out = []
    for x, y in _uniones(tramos):
        c = x.hasta
        partes = [t for t in (x, y) if t.desde is None or t.hasta is None or _v(t.desde, 0) != _v(t.hasta, 0)]
        lados = []
        for t in partes:
            e = None
            try:                                            # (e^x − 1)/x en 0 no se puede sustituir
                e = _en(t.f, var, c)
            except Exception:  # noqa: BLE001
                e = None
            lo = "+" if t is y else "-"
            if e is None or mvexpr_evaluacion_especiales.valor_real(e, dict.fromkeys(mvexpr_walk.variables(e), 0.7123)) is None:
                e = _lim(t.f, var, c, lo)[1]
            if e is None:
                raise _malo(f"en {var} = {mvexpr_presentacion.pretty(c)} un trozo no tiene límite finito: ningún valor de las letras lo arregla")
            lados.append(e)
        if len(partes) == 1:                                # un punto suelto: f(c) contra el límite
            suelto = x if y is partes[0] else y
            lados.append(_en(suelto.f, var, c))
        ec = limites_pliega_tasas._limpio(A.Sub(lados[0], lados[1]))
        trace.regla("trozos.condicion", f"Continua en {var} = {mvexpr_presentacion.pretty(c)}: {mvexpr_presentacion.pretty(lados[0])} = {mvexpr_presentacion.pretty(lados[1])}", why="los dos lados tienen que llegar a la misma altura")
        out.append(ec)
        if derivable and len(partes) == 2:
            d = [_en(calculo_extra._d(t.f, var), var, c) for t in partes]
            trace.regla("trozos.condicion", f"Derivable en {var} = {mvexpr_presentacion.pretty(c)}: {mvexpr_presentacion.pretty(d[0])} = {mvexpr_presentacion.pretty(d[1])}", why="y con la misma pendiente")
            out.append(limites_pliega_tasas._limpio(A.Sub(d[0], d[1])))
    return out


def _uniones(tramos: list[Tramo]) -> list[tuple[Tramo, Tramo]]:
    return [(x, y) for x, y in zip(tramos, tramos[1:], strict=False) if x.hasta is not None and y.desde is not None and _v(x.hasta, 0) == _v(y.desde, 0)]


def estudia(tramos: list[Tramo], var: str, trace: Trace) -> list[Union]:
    """Cada unión, y los puntos de dentro de un trozo donde ese trozo se rompe."""
    puntos: list[tuple[A.Expr, A.Expr | None, A.Expr | None, A.Expr | None]] = []
    vistos = set()
    for i, t in enumerate(tramos):
        for c in (t.desde, t.hasta):
            if c is None or round(_v(c, 0), 12) in vistos:
                continue
            vistos.add(round(_v(c, 0), 12))
            z = _v(c, 0)
            izq = next((s.f for s in tramos if _v(s.desde, -math.inf) < z <= _v(s.hasta, math.inf)), None)
            der = next((s.f for s in tramos if _v(s.desde, -math.inf) <= z < _v(s.hasta, math.inf)), None)
            en = next((s.f for s in tramos if (_v(s.desde, -math.inf) < z or s.con_desde and _v(s.desde, 0) == z) and (z < _v(s.hasta, math.inf) or s.con_hasta and _v(s.hasta, 0) == z)), None)
            puntos.append((c, izq, der, en))
        if _v(t.desde, -math.inf) == _v(t.hasta, math.inf):
            continue
        dentro = estudio_diferenciabilidad.estudio_global_1v(t.f, var)
        for p in (*dentro.discontinuidades, *dentro.no_derivable):
            z = mvexpr_evaluacion_especiales.valor_real(p.x, {}) if isinstance(p.x, A.Expr) else float(p.x)
            if z is not None and _v(t.desde, -math.inf) < z < _v(t.hasta, math.inf) and round(z, 12) not in vistos:
                vistos.add(round(z, 12))
                c = p.x if isinstance(p.x, A.Expr) else A.Num(Fraction(p.x))
                hay = [mvexpr_evaluacion_especiales.valor_real(t.f, {var: z + h}) is not None for h in (-1e-7 * max(1.0, abs(z)), 1e-7 * max(1.0, abs(z)), 0.0)]
                if hay[0] and hay[1]:
                    puntos.append((c, t.f, t.f, t.f))
                else:                                        # ln(x) en 0: por un lado no hay función
                    puntos.append((c, *(t.f if q else None for q in hay)))
    puntos = [p for p in puntos if p[3] is not None or p[1] is not None and p[2] is not None]      # el borde de fuera del dominio no cuenta
    puntos.sort(key=lambda p: _v(p[0], 0))
    return [_mira(*p, var, trace) for p in puntos]


def _mira(c: A.Expr, izq: A.Expr | None, der: A.Expr | None, en: A.Expr | None, var: str, trace: Trace) -> Union:
    pc = mvexpr_presentacion.pretty(c)
    lados = [("", None) if f is None else _lim(f, var, c, s) for f, s in ((izq, "-"), (der, "+"))]
    valor = None
    if en is not None:
        try:
            v = _en(en, var, c)
            valor = v if mvexpr_evaluacion_especiales.valor_real(v, {}) is not None else None
        except Exception:  # noqa: BLE001 - división por cero
            valor = None
    antes, despues = (("no está definida" if f is None else mvexpr_presentacion.pretty(e) if e is not None else t) for (t, e), f in zip(lados, (izq, der), strict=True))
    vt = "no está definida" if valor is None else mvexpr_presentacion.pretty(valor)
    hay = [(t, e) for (t, e), f in zip(lados, (izq, der), strict=True) if f is not None]
    if any("∞" in t for t, _e in hay):
        clase = "salto infinito"
    elif any(e is None for _t, e in hay):
        clase = "no existe un límite"
    elif len(hay) == 2 and not _iguales(hay[0][1], hay[1][1]):
        clase = "salto finito"
    elif valor is None or not _iguales(hay[0][1], valor):
        clase = "evitable"
    else:
        clase = ""
    trace.regla("trozos.union", f"En {var} = {pc}: por la izquierda {antes}, por la derecha {despues}, f({pc}) = {vt}", why="es continua si las tres cosas valen lo mismo")
    if clase or izq is None or der is None:
        return Union(c, antes, despues, vt, not clase, clase)
    # con la definición: el límite de la derivada puede no existir y la derivada sí (x²·sen(1/x) en 0)
    d = [_lim(limites_pliega_tasas._limpio(A.Div(A.Sub(f, valor), A.Sub(A.Sym(var), c))), var, c, s) for f, s in ((izq, "-"), (der, "+"))]
    dt = tuple(mvexpr_presentacion.pretty(e) if e is not None else t for t, e in d)
    if any(e is None and "∞" not in t for t, e in d):
        return Union(c, antes, despues, vt, True, "", None, dt)
    igual = d[0][1] is not None and d[1][1] is not None and _iguales(d[0][1], d[1][1])
    trace.regla("trozos.derivada", f"Derivadas por los lados en {pc}: {dt[0]} y {dt[1]}", why="es derivable si además las pendientes coinciden")
    return Union(c, antes, despues, vt, True, "", igual, dt)


def pon(tramos: list[Tramo], valores: dict[str, A.Expr]) -> list[Tramo]:
    out = []
    for t in tramos:
        f = t.f
        for k, v in valores.items():
            f = mvexpr_walk.substitute(f, k, v)
        out.append(replace(t, f=limites_pliega_tasas._limpio(f)))
    return out


def comprueba(u: Union, tramos: list[Tramo], var: str) -> bool:
    """Con decimales, a cada lado: si se afirma que es continua, los valores cercanos se parecen."""
    z = _v(u.punto, 0)

    def f(x: float) -> float | None:
        t = next((t for t in tramos if _v(t.desde, -math.inf) < x < _v(t.hasta, math.inf)), None)
        return None if t is None else mvexpr_evaluacion_especiales.valor_real(t.f, {var: x})
    saltos = []
    for h in (1e-4, 1e-6):
        a, b = f(z - h), f(z + h)
        if a is None or b is None:
            return True                                     # un extremo: no hay dos lados que comparar
        saltos.append(abs(a - b))
    pequeno = saltos[1] < 1e-2 * max(1.0, abs(f(z + 1e-6) or 0.0)) and saltos[1] <= saltos[0] + 1e-9
    return pequeno if u.continua or u.clase == "evitable" else not (saltos[1] < 1e-9) if u.clase == "salto finito" else True


def halla(ecuaciones: list[A.Expr], parametros: list[str], trace: Trace):
    """Los valores de las letras que anulan todo."""
    from academic_core.domain.circuits.mathlab import sistemas_ecuaciones

    vivas = [e for e in ecuaciones if mvexpr_valor_exacto.exact_value(e) != 0]
    if not vivas:
        return None
    if any(not mvexpr_walk.variables(e) for e in vivas):
        return sistemas_ecuaciones.Soluciones(tuple(parametros), (), "ningún valor de las letras lo cumple")
    textos = [mvexpr_presentacion.text(e) + " = 0" for e in vivas]
    usadas = [p for p in parametros if any(p in mvexpr_walk.variables(e) for e in vivas)]
    if len(textos) > 1:
        return sistemas_ecuaciones.resolver(textos, trace, usadas)
    s = sistemas_ecuaciones.resolver(textos * 2, Trace(), usadas)
    trace.regla("trozos.despeja", s.frase or " o ".join(s.lineas()), why="se despeja de la condición")
    return s


__all__ = ["Tramo", "Union", "comprueba", "condiciones", "estudia", "halla", "lee", "pon"]
