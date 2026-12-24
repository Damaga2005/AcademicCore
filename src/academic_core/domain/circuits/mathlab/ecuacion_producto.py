# SPDX-License-Identifier: MIT
"""Ecuaciones que son un producto o un cociente de un seno, coseno o tangente con otra cosa: ``sen(x)/x = 0``, ``√x·sen(x) = 0``, ``ln(x)·cos(x) = 0``.

Las soluciones son las familias del factor trigonométrico, menos los valores de k donde la ecuación no existe,
y las sueltas de los demás factores. Lo que se quita se sabe porque los otros factores solo cambian de «existe»
a «no existe» en unos pocos puntos: los ceros exactos de lo que divide y de lo que va dentro de raíces y logaritmos.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast as E
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab.ecuaciones_base import Familia
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError

REGLA = "ecuacion.producto."
TRIG = ("sin", "cos", "tan", "cot", "sec", "csc")
CONOCIDAS = ("ln", "log", "exp", "abs", "sinh", "cosh", "tanh")
MIRADAS = 200                                               # valores de k que se miran uno a uno


@dataclass(frozen=True)
class Parte:
    """Una familia con los k que valen: todos menos ``salvo``, y solo hasta ``abajo`` o desde ``arriba`` si están puestos."""

    familia: Familia
    salvo: tuple[int, ...] = ()
    abajo: int | None = None                                # k ≤ abajo
    arriba: int | None = None                               # k ≥ arriba
    ks: bool = True                                         # hay infinitos k

    def vale(self, k: int) -> bool:
        if k in self.salvo:
            return False
        if self.abajo is None and self.arriba is None:
            return True
        return (self.abajo is not None and k <= self.abajo) or (self.arriba is not None and k >= self.arriba)

    def condicion(self) -> str:
        lados = [f"k ≤ {self.abajo}"] * (self.abajo is not None) + [f"k ≥ {self.arriba}"] * (self.arriba is not None)
        return ",  ".join([" o ".join(lados)] * bool(lados) + ["k ≠ " + ", ".join(map(str, self.salvo))] * bool(self.salvo)).replace("-", "−")

    def texto(self, var: str) -> str:
        fin = self.condicion()
        return self.familia.texto(var) + (f",  {fin}" if fin else "")


@dataclass(frozen=True)
class Respuesta:
    partes: tuple[Parte, ...]
    sueltas: tuple[E.Expr, ...]
    mirado: int = 0                                         # hasta dónde se han buscado los ceros a ciegas, a cada lado

    def filas(self, var: str) -> list[str]:
        return [f"{var} = {mvexpr_presentacion.pretty(s)}" for s in self.sueltas] + [p.texto(var) for p in self.partes] or ["sin solución"]


class _Fuera(Exception):
    pass


def _valor(e: E.Expr, var: str = "", x: float = 0.0) -> float | None:
    return mvexpr_evaluacion_especiales.valor_real(e, {var: x} if var else {})


def _nodos(e: E.Expr):
    from academic_core.domain.circuits.mathlab.calculadoras_ecuaciones import _nodos_de

    return _nodos_de(e)


def _tiene_trig(e: E.Expr, var: str) -> bool:
    return any(isinstance(n, E.Call) and n.name in TRIG and var in mvexpr_walk.variables(n) for n in _nodos(e))


def _reparte(e: E.Expr, var: str, arriba: list, abajo: list) -> None:
    if isinstance(e, E.Neg):
        _reparte(e.arg, var, arriba, abajo)
    elif isinstance(e, E.Sub) and _valor(e.right) == 0 and not mvexpr_walk.variables(e.right):
        _reparte(e.left, var, arriba, abajo)
    elif isinstance(e, E.Mul):
        _reparte(e.left, var, arriba, abajo)
        _reparte(e.right, var, arriba, abajo)
    elif isinstance(e, E.Div):
        _reparte(e.left, var, arriba, abajo)
        _reparte(e.right, var, abajo, arriba)
    elif var in mvexpr_walk.variables(e):
        arriba.append(e)
    elif not _valor(e):                                     # una constante que es 0, o que no se sabe
        raise _Fuera


def _limpio(e: E.Expr) -> E.Expr:
    from academic_core.domain.circuits.mathlab import ecuacion_general as EG

    return EG._limpio(e)


def _ceros(g: E.Expr, var: str) -> list[E.Expr]:
    """Todos los ceros reales de algo sin senos, exactos; si no se saben todos, fuera."""
    from academic_core.domain.circuits.mathlab import ecuacion_general as EG

    if var not in mvexpr_walk.variables(g):
        if not _valor(g):
            raise _Fuera
        return []
    r = EG.resolver(g, var, Trace())
    if r.completo and all(s.exacta is not None for s in r.soluciones):
        return [s.exacta for s in r.soluciones]
    if any(isinstance(n, E.Call) for n in _nodos(g)):
        raise _Fuera
    y = [_valor(g, var, x) for x in (0.0, 1.0, 2.0, -3.0, 0.5)]           # x − π: una recta con coeficientes que no son fracciones
    if None in y or abs(y[1] - y[0]) < 1e-9 or any(abs(v - y[0] - (y[1] - y[0]) * x) > 1e-9 for v, x in zip(y, (0.0, 1.0, 2.0, -3.0, 0.5), strict=True)):
        raise _Fuera
    en = [mvexpr_walk.substitute(g, var, E.Num(Fraction(k))) for k in (0, 1)]
    raiz = _limpio(E.Div(E.Neg(en[0]), E.Sub(en[1], en[0])))
    if not EG._es_cero_exacto(mvexpr_walk.substitute(g, var, raiz)):
        raise _Fuera
    return [raiz]


def _limites(e: E.Expr, var: str) -> tuple[list[E.Expr], list[E.Expr], list[E.Expr]]:
    """Lo que no puede ser 0, lo que tiene que ser positivo y lo que no puede ser negativo para que ``e`` exista."""
    no_cero: list[E.Expr] = []
    positivo: list[E.Expr] = []
    no_negativo: list[E.Expr] = []
    for n in _nodos(e):
        if var not in mvexpr_walk.variables(n):
            continue
        if isinstance(n, E.Call):
            if n.name not in CONOCIDAS or len(n.args) != 1:
                raise _Fuera
            if n.name in ("ln", "log"):
                positivo.append(n.args[0])
        elif isinstance(n, E.Div):
            no_cero.append(n.right)
        elif isinstance(n, E.Root):
            if n.degree % 2 == 0:
                no_negativo.append(n.radicand)
        elif isinstance(n, E.Pow) and var in mvexpr_walk.variables(n.base):
            if not isinstance(n.exponent, (E.Num, E.Neg)) or (v := _valor(n.exponent)) is None or v != int(v):
                raise _Fuera                                # x^x, x^0,3: escrito así no se decide en el borde
            if v <= 0:
                no_cero.append(n.base)
        elif not isinstance(n, (E.Add, E.Sub, E.Mul, E.Neg, E.Sym, E.Pow)):
            raise _Fuera
    return tuple([g for g in lista if var in mvexpr_walk.variables(g)] for lista in (no_cero, positivo, no_negativo))


def _iguales(a: E.Expr, b: E.Expr) -> bool:
    """¿Son el mismo número? Si están casi juntos y no se demuestra, no se responde."""
    from academic_core.domain.circuits.mathlab import ecuacion_general as EG

    u, v = _valor(a), _valor(b)
    if u is None or v is None:
        raise _Fuera
    if abs(u - v) > 1e-7 * max(1.0, abs(u)):
        return False
    if not EG._es_cero_exacto(E.Sub(a, b)):
        raise _Fuera
    return True


def _familias(factor: E.Expr, var: str) -> list[Familia]:
    from academic_core.domain.circuits.mathlab import calculadoras_ecuaciones as CE
    from academic_core.domain.circuits.mathlab import ecuaciones_casos, ecuaciones_verificacion

    for n in _nodos(factor):                                # sen(√x), √(sen x)…: ahí la familia no es toda la historia
        if var in mvexpr_walk.variables(n) and (isinstance(n, E.Call) and n.name not in TRIG or isinstance(n, E.Root) or isinstance(n, E.Div) and var in mvexpr_walk.variables(n.right)):
            raise _Fuera
    r = ecuaciones_casos.resolver(f"{mvexpr_presentacion.text(factor)} = 0", var)
    if r is not None and r.sin_soluciones_reales:
        return []
    if r is None or not r.familias or r.aproximadas or CE._falta_alguna(factor, var, r) is not None:
        raise _Fuera
    familias = list(CE._juntas(r.familias))
    if any(f.es_punto_unico or not f.en_x or not ecuaciones_verificacion.verifica_miembro(f, factor, var) for f in familias):
        raise _Fuera
    return familias


def _prohibidas(trig: list[E.Expr], abajo: list[E.Expr], var: str) -> list[Familia]:
    """Lo que se repite y no vale: los ceros de un seno que divide y donde no existen la tangente y compañía."""
    out: list[Familia] = []
    donde: list[E.Expr] = list(abajo)
    for g in [*trig, *abajo]:
        for n in _nodos(g):
            if isinstance(n, E.Call) and var in mvexpr_walk.variables(n) and n.name in ("tan", "sec", "cot", "csc"):
                donde.append(E.Call("cos" if n.name in ("tan", "sec") else "sin", n.args))
    for g in dict.fromkeys(donde):
        out += _familias(g, var)
    return out


def _es_miembro(p: E.Expr, h: Familia, var: str) -> bool:
    return _iguales(p, h.miembro(round((_valor(p) - _valor(h.base)) / _valor(h.paso)), var))


def _sin_las_prohibidas(h: Familia, prohibidas: list[Familia], var: str) -> list[Familia]:
    """``h`` sin lo que comparte con las otras. Los k que se quitan se repiten cada pocas vueltas, y lo que queda son familias de paso mayor."""
    from academic_core.domain.circuits.mathlab import calculadoras_ecuaciones as CE
    from academic_core.domain.circuits.mathlab import ecuacion_general as EG

    vueltas, quitan = 1, []
    for q in prohibidas:
        r = _valor(q.paso) / _valor(h.paso)
        razon = Fraction(r).limit_denominator(60)
        if abs(r - razon) > 1e-9 or not razon or not EG._es_cero_exacto(E.Sub(q.paso, E.Mul(E.Num(razon), h.paso))):
            raise _Fuera                                    # sen(πx) con sen(x): no se repiten a la vez
        n = abs(razon.numerator)
        malos = [k for k in range(n) if _es_miembro(h.miembro(k, var), q, var)]
        if malos:
            quitan.append((n, malos))
            vueltas = math.lcm(vueltas, n)
    if not quitan:
        return [h]
    if vueltas > 60:
        raise _Fuera
    quedan = [k for k in range(vueltas) if not any(k % n in malos for n, malos in quitan)]
    paso = _limpio(E.Mul(E.Num(Fraction(vueltas)), h.paso))
    return list(CE._juntas([replace(h, base=_limpio(h.miembro(k, var)), paso=paso) for k in quedan]))


def _sin_repetir(familias: list[Familia], var: str) -> list[Familia]:
    """Dos factores pueden dar lo mismo: se quitan las que están enteras dentro de otra y, si solo comparten una parte, se da una vez."""
    quedan = list(familias)
    for h in familias:
        otras = [q for q in quedan if q is not h]
        if any(not _sin_las_prohibidas(h, [q], var) for q in otras):
            quedan = otras
    out: list[Familia] = []
    for h in quedan:
        out += _sin_las_prohibidas(h, out, var)
    return out


def _existe(resto: list[E.Expr], abajo: list[E.Expr], var: str, x: float) -> bool:
    return all(_valor(g, var, x) is not None for g in resto) and all(_valor(g, var, x) not in (None, 0.0) for g in abajo)


def _existe_en(limites: tuple, var: str, p: E.Expr) -> bool:
    """Lo mismo en un punto exacto, donde una división entre cero no se puede dejar al redondeo."""
    from academic_core.domain.circuits.mathlab import ecuacion_general as EG

    def signo(g: E.Expr) -> int:
        en = mvexpr_walk.substitute(g, var, p)
        v = _valor(en)
        if v is not None and abs(v) > 1e-9:
            return 1 if v > 0 else -1
        if v is None or not EG._es_cero_exacto(en):
            raise _Fuera
        return 0
    no_cero, positivo, no_negativo = limites
    # en este orden: si algo no existe por dentro, lo de fuera no se llega a mirar
    return all(signo(g) > 0 for g in positivo) and all(signo(g) >= 0 for g in no_negativo) and all(signo(g) for g in no_cero)


def _donde(familia: Familia, criticos: list[E.Expr], resto: list, abajo: list, limites: tuple, var: str) -> tuple[Parte | None, list[E.Expr]]:
    """Los k que valen: se miran uno a uno entre los puntos críticos, y fuera de ellos ya no cambia nada."""
    base, paso = _valor(familia.base), _valor(familia.paso)
    if base is None or not paso:
        raise _Fuera
    if not criticos:
        return (Parte(familia) if _existe(resto, abajo, var, base + 0.1234 * paso) else None), []
    ks = sorted((_valor(c) - base) / paso for c in criticos)
    a, b = int(ks[0] // 1) - 1, int(-(-ks[-1] // 1)) + 1
    if b - a > MIRADAS:
        raise _Fuera
    bien = {}
    for k in range(a, b + 1):
        p = familia.miembro(k, var)
        cerca = any(_iguales(p, c) for c in criticos)
        bien[k] = _existe_en(limites, var, p) if cerca else _existe(resto, abajo, var, _valor(p))
    if bien[a] and bien[b]:
        no = [k for k in bien if not bien[k]]
        if len(no) > 3 and no == list(range(no[0], no[-1] + 1)):
            return Parte(familia, (), no[0] - 1, no[-1] + 1), []
        return Parte(familia, tuple(no)), []
    if not bien[a] and not bien[b]:
        return None, [_limpio(familia.miembro(k, var)) for k in bien if bien[k]]
    orden = list(bien) if bien[b] else list(bien)[::-1]     # del lado donde no existe hacia el que sí
    ultimo = next(i for i in range(len(orden) - 1, -1, -1) if not bien[orden[i]])
    sueltas = [_limpio(familia.miembro(k, var)) for k in orden[:ultimo] if bien[k]]
    k = orden[ultimo + 1]
    return Parte(familia, (), None if bien[b] else k, k if bien[b] else None), sueltas


def resolver(f: E.Expr, var: str, trace: Trace) -> Respuesta | None:
    """``None`` si no es de esta forma o si algo no se puede asegurar."""
    from academic_core.domain.circuits.mathlab import ecuacion_general as EG

    if mvexpr_walk.variables(f) != {var}:
        return None
    arriba: list[E.Expr] = []
    abajo: list[E.Expr] = []
    try:
        _reparte(f, var, arriba, abajo)
        trig = [g for g in arriba if _tiene_trig(g, var)]
        resto = [g for g in arriba if g not in trig]
        debajo = [g for g in abajo if _tiene_trig(g, var)]
        abajo = [g for g in abajo if g not in debajo]
        if not trig:
            return None
        prohibidas = _prohibidas(trig, debajo, var)
        criticos: list[E.Expr] = []
        juntos = [_limites(g, var) for g in [*resto, *abajo]]
        limites = tuple([g for tres in juntos for g in tres[i]] + (abajo if i == 0 else []) for i in range(3))
        for c in [c for lista in limites for g in dict.fromkeys(lista) for c in _ceros(g, var)]:
            if not any(_iguales(c, d) for d in criticos):
                criticos.append(c)
        pasos: list[tuple[E.Expr, str]] = []
        partes: list[Parte] = []
        sueltas: list[E.Expr] = []
        dadas: list[Familia] = []
        for g in dict.fromkeys(trig):
            familias = _familias(g, var)
            pasos.append((g, r",\quad ".join(_tex_familia(h, var) for h in familias)))
            dadas += [q for h in familias for q in _sin_las_prohibidas(h, prohibidas, var)]
        for h in _sin_repetir(dadas, var):
            parte, solas = _donde(h, criticos, resto, abajo, limites, var)
            partes += [parte] * (parte is not None)
            sueltas += solas
        for g in dict.fromkeys(resto):
            ceros = _ceros(g, var)
            pasos.append((g, r",\quad ".join(f"{var} = {mvexpr_presentacion.latex(c)}" for c in ceros)))
            for c in ceros:
                if _existe_en(limites, var, c) and not any(_es_miembro(c, q, var) for q in prohibidas):
                    sueltas.append(c)
        solas: list[E.Expr] = []
        for c in sueltas:
            v = _valor(c)
            dentro = any((q := (v - _valor(p.familia.base)) / _valor(p.familia.paso)) is not None and abs(q - round(q)) < 1e-7
                         and p.vale(round(q)) and _iguales(c, p.familia.miembro(round(q), var)) for p in partes)
            if not dentro and not any(_iguales(c, d) for d in solas):
                solas.append(c)
        solas.sort(key=_valor)
        if not all(EG._es_cero_exacto(mvexpr_walk.substitute(f, var, c)) for c in solas):
            return None
    except (_Fuera, AcademicCoreError, ZeroDivisionError, OverflowError):  # un factor que no se sabe resolver
        return None
    r = Respuesta(tuple(partes), tuple(solas))
    huecos = [_valor(c) for c in criticos if not _existe_en(limites, var, c)]
    lados = [abs(_valor(c)) for c in [*criticos, *solas]] + [3 * abs(_valor(p.familia.paso)) + abs(_valor(p.familia.base)) for p in partes]
    lado = math.ceil(max([10.0, *lados]) * 1.2 + 3 * max([1.0, *(abs(_valor(p.familia.paso)) for p in partes)]))
    if lado > MIRADAS or not _contrasta(f, var, r, lado + 0.0123, huecos + [x for h in prohibidas for x in _puntos(h, lado + 1)]):
        return None
    r = replace(r, mirado=lado)
    _cuenta(var, pasos, abajo + debajo, criticos, limites, prohibidas, r, trace)
    return r


def _puntos(h: Familia, lado: float, vale=lambda k: True) -> list[float]:
    base, paso = _valor(h.base), abs(_valor(h.paso))
    n = int((lado + abs(base)) / paso) + 2
    return [_valor(h.miembro(k, "")) for k in range(-n, n + 1) if vale(k)]


def _contrasta(f: E.Expr, var: str, r: Respuesta, lado: float, huecos: list[float]) -> bool:
    """Los ceros buscados a ciegas y los dados tienen que ser los mismos, hasta más allá del último punto donde algo cambia."""
    from academic_core.domain.circuits.mathlab import precondiciones_barrow as K

    dados = [_valor(c) for c in r.sueltas]
    for p in r.partes:
        dados += _puntos(p.familia, lado, p.vale)
    for x in dados:
        cerca = [abs(v) for d in (-1e-3, 1e-3) if (v := _valor(f, var, x + d)) is not None]
        if abs(x) < lado and (v := _valor(f, var, x)) is not None and abs(v) > 1e-6 * max([1e-3, *cerca]):
            return False                                    # e^22·sen(7π) no da 0 justo, pero es mil millones de veces menor que al lado
    vistos = [x for x in K.ceros_numericos(f, var, -lado, lado) if not any(abs(x - h) < 1e-4 for h in huecos)]    # sen(x)·ln(x) tiende a 0 donde ya no existe
    return not K.no_cubiertos(vistos, [(x, 0.0) for x in dados], 1e-4, f, var)


# -- los pasos

def _tex_familia(h: Familia, var: str) -> str:
    base, paso = mvexpr_presentacion.latex(_limpio(h.base)), mvexpr_presentacion.latex(_limpio(h.paso))
    return f"{var} = " + ("" if _valor(h.base) == 0 else base + " + ") + ("k" if paso == "1" else f"{paso} k")


def _cuenta(var: str, pasos: list, abajo: list, criticos: list, limites: tuple, prohibidas: list, r: Respuesta, trace: Trace) -> None:
    tex = mvexpr_presentacion.latex
    if len(pasos) > 1 or abajo:
        trace.regla(REGLA + "factores", "Un cociente es cero cuando lo es su numerador" if len(pasos) == 1 else "Un producto es cero cuando lo es alguno de sus factores",
                    latex=r" \quad\text{o}\quad ".join(f"{tex(g)} = 0" for g, _s in pasos))
    for g, sol in pasos:
        trace.regla(REGLA + "factor", "Se resuelve " + ("cada uno" if len(pasos) > 1 else "esa ecuación"), latex=f"{tex(g)} = 0" + (rf" \;\Rightarrow\; {sol}" if sol else ""),
                    **({} if sol else {"why": "No se anula nunca"}))
    if prohibidas:
        trace.regla(REGLA + "agujeros", "Se quitan los valores donde la ecuación no existe", why="Ahí se dividiría entre cero o no existiría la tangente",
                    latex=r",\quad ".join(_tex_familia(h, var).replace(" = ", r" \neq ", 1) for h in prohibidas) + r" \;\Rightarrow\; \text{quedan }" + r",\quad ".join(_tex_familia(p.familia, var) for p in r.partes) if r.partes else "")
    if criticos:
        malos = [c for c in criticos if not _existe_en(limites, var, c)]
        quita = [p for p in r.partes if p.condicion()]
        solo = not limites[1] and not limites[2] and all(p.salvo for p in quita)
        if quita and solo:
            trace.regla(REGLA + "existe", "Se quitan los valores donde la ecuación no existe", why="Ahí se dividiría entre cero",
                        latex=r",\quad ".join(rf"{var} \neq {tex(c)}" for c in malos) + r" \;\Rightarrow\; " + r",\quad ".join(rf"k \neq {k}" for p in quita for k in p.salvo))
        elif quita:
            trace.regla(REGLA + "existe", "Solo valen los valores donde la ecuación existe: " + "; ".join(p.condicion() for p in quita), why="Lo que va dentro de una raíz no puede ser negativo, lo de un logaritmo tiene que ser positivo y no se divide entre cero")


__all__ = ["Parte", "Respuesta", "resolver"]
