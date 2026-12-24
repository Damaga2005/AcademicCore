# SPDX-License-Identifier: MIT
"""Sistemas de ecuaciones escritos con sus letras: «x² + y² = 25; x + y = 7».

Los lineales van por Gauss (``lineal_sobre_cuerpo``) y salen con el nombre de cada incógnita. Los de dos ecuaciones y dos incógnitas que
no son lineales se resuelven como en clase: sustitución si se puede despejar una letra, reducción si las dos llevan la misma potencia, y si
no, eliminando una incógnita con la resultante. Cada pareja se comprueba en las dos ecuaciones.
"""

from __future__ import annotations

import itertools
import re
from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.domain.circuits.mathlab import dominio, ecuacion_general, edo_pasos, expresiones_ast as A
from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, mvexpr_parser, mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab import raices as RZ
from academic_core.errors import UnsupportedError, ValidationError

ORDEN = "xyzwtuvabcdefghijklmnopqrs"
GRADO_RESULTANTE = 24
ENORME = 40
LARGA = 14                                                  # a partir de aquí ayuda ver también el decimal


@dataclass(frozen=True)
class Soluciones:
    incognitas: tuple[str, ...]
    #: cada solución, un valor por incógnita
    parejas: tuple[tuple[A.Expr, ...], ...]
    #: lo que se escribe cuando no es una lista: «sin solución», «x = 3 − y, y libre»
    frase: str = ""
    completo: bool = True
    comprobado: bool = True
    exacto: bool = True
    avisos: tuple[str, ...] = field(default=())

    def lineas(self) -> list[str]:
        if self.frase:
            return [self.frase]
        return [", ".join(f"{v} ≈ {_valor(e, {}):.10g}" if _enorme(e) else f"{v} = {_escrito(e)}" for v, e in zip(self.incognitas, p, strict=True)) for p in self.parejas] or ["sin solución real"]


def _escrito(e: A.Expr) -> str:
    texto = mvexpr_presentacion.pretty(e)
    if len(texto) > LARGA and not mvexpr_walk.variables(e) and (v := _valor(e, {})) is not None:
        return f"{texto} ≈ {v:.8g}"
    return texto


def _enorme(e: A.Expr) -> bool:
    """Las fórmulas de Cardano y Ferrari ocupan varias líneas y no dicen nada: mejor el decimal."""
    return not mvexpr_walk.variables(e) and len(mvexpr_presentacion.pretty(e)) > ENORME


def _orden(nombres) -> list[str]:
    return sorted(nombres, key=lambda v: (ORDEN.find(v) if v in ORDEN else 99, v))


def lee(ecuaciones) -> list[A.Expr]:
    """Cada ecuación como izquierda − derecha."""
    partes = re.split(r"[;\n]", ecuaciones) if isinstance(ecuaciones, str) else list(ecuaciones)
    salida = []
    for texto in (str(p).strip() for p in partes):
        if not texto:
            continue
        if texto.count("=") != 1 or re.search(r"[<>]", texto):
            raise ValidationError(f"BAD_INPUT: «{texto}» no es una ecuación: tiene que llevar un solo signo «=»")
        izquierda, derecha = texto.split("=")
        salida.append(A.Sub(mvexpr_parser.parse(izquierda), mvexpr_parser.parse(derecha)))
    if len(salida) < 2:
        raise ValidationError("BAD_INPUT: un sistema lleva al menos dos ecuaciones")
    return salida


def resolver(ecuaciones, trace, incognitas=None) -> Soluciones:
    fs = lee(ecuaciones)
    nombres = _orden({v for f in fs for v in mvexpr_walk.variables(f)})
    if incognitas:
        nombres = [str(v) for v in incognitas]
    if not nombres:
        raise ValidationError("BAD_INPUT: en el sistema no hay ninguna incógnita")
    polis = [P.as_poly(f) for f in fs]
    if all(len(m) <= 1 and (not m or m[0][1] == 1 and m[0][0] in nombres) for p in polis for m in p):
        return _lineal(polis, nombres, trace)
    if len(fs) < len(nombres):
        raise UnsupportedError(f"UNSUPPORTED: hay {len(nombres)} incógnitas ({', '.join(nombres)}) y solo {len(fs)} ecuaciones: hacen falta tantas como incógnitas")
    if len(nombres) == 1:
        ceros = _ceros(_limpio(fs[0]), nombres[0])
        _dice_ceros(trace, nombres[0], ceros)
        return _reune(fs, nombres, [{nombres[0]: r} for r in ceros.raices], ceros.completo, list(ceros.avisos), trace)
    if len(nombres) > 2:
        return _una_menos(fs, polis, nombres, trace)
    if len(fs) == 2:
        return _dos_por_dos(fs, polis, nombres, trace, fs)
    return _de_mas(fs, polis, nombres, trace)


def _una_menos(fs, polis, nombres, trace) -> Soluciones:
    """Con tres o más incógnitas: se despeja una que lleve un número delante y queda un sistema con una menos."""
    for i, p in enumerate(polis):
        for v in reversed(nombres):
            q = _en_potencias(p, v)
            if not q or max(q) != 1 or set(q[1]) != {()}:
                continue
            despejada = _limpio(A.Div(A.Neg(P.to_expr(q.get(0, {}))), P.to_expr(q[1])))
            edo_pasos.paso(trace, "sistema.despeje", f"Se despeja {v} de la ecuación {i + 1} y se lleva a las demás", "<v> = <e>", v=v, e=despejada)
            resto = [_limpio(mvexpr_walk.substitute(f, v, despejada)) for j, f in enumerate(fs) if j != i]
            menos = resolver([f"{mvexpr_presentacion.text(f)} = 0" for f in resto if not _es_cero(f)], trace, [n for n in nombres if n != v]) if len(resto) > 1 else None
            if menos is None:
                break
            if menos.frase:
                if menos.frase.startswith("sin solución"):
                    return Soluciones(tuple(nombres), (), "sin solución")
                raise UnsupportedError("UNSUPPORTED: hay infinitas soluciones y no se pueden escribir en una lista")
            candidatas = [dict(zip(menos.incognitas, p, strict=True)) for p in menos.parejas]
            candidatas = [c | {v: _pon(despejada, c)} for c in candidatas]
            return _reune(fs, nombres, candidatas, menos.completo, list(menos.avisos), trace)
    raise UnsupportedError("UNSUPPORTED: con tres incógnitas o más hace falta poder despejar alguna que lleve solo un número delante")


def _de_mas(fs, polis, nombres, trace) -> Soluciones:
    """Más ecuaciones que incógnitas: se resuelven dos y las demás deciden cuáles valen."""
    ultimo: UnsupportedError | None = None
    for i, j in itertools.combinations(range(len(fs)), 2):
        copia = type(trace)()
        try:
            r = _dos_por_dos([fs[i], fs[j]], [polis[i], polis[j]], nombres, copia, fs)
        except (UnsupportedError, ValidationError) as exc:
            ultimo = exc if isinstance(exc, UnsupportedError) else ultimo
            continue
        if r.frase and not r.frase.startswith("sin solución"):
            continue
        trace.metodo("sistema.de_mas", f"Se resuelven las ecuaciones {i + 1} y {j + 1}, y se mira cuáles de sus soluciones cumplen las demás", why="hay más ecuaciones que incógnitas")
        trace.steps.extend(copia.steps)
        return r
    raise ultimo or UnsupportedError("UNSUPPORTED: hay infinitas soluciones y no se pueden escribir en una lista")


# -- lineales
def _lineal(polis, nombres, trace) -> Soluciones:
    K = L.cuerpo(None)
    M = [[K.de(p.get(((v, 1),), Fraction(0))) for v in nombres] for p in polis]
    b = [K.de(-p.get((), Fraction(0))) for p in polis]
    matriz = r"\\ ".join(" & ".join(edo_pasos.numero(c) for c in [*f, t]) for f, t in zip(M, b, strict=True))
    trace.metodo("sistema.gauss", "Gauss y Jordan sobre la matriz ampliada", after=", ".join(nombres), latex=r"\begin{pmatrix}" + matriz + r"\end{pmatrix}",
                 why=f"una fila por ecuación y una columna por incógnita ({', '.join(nombres)}); la última columna son los términos independientes")
    s = L.resolver_sistema(M, b, K, trace)
    if s.particular is None:
        return Soluciones(tuple(nombres), (), f"sin solución (incompatible: el rango de A es {s.rango_a} y el de la ampliada, {s.rango_ampliada})")
    if not s.nucleo:
        return Soluciones(tuple(nombres), (tuple(A.Num(Fraction(v)) for v in s.particular),))
    # cada incógnita libre se queda con su propia letra
    libres = [next(i for i, v in enumerate(u) if v == 1 and all(w is u or w[i] == 0 for w in s.nucleo) and s.particular[i] == 0) for u in s.nucleo]
    lineas = []
    for i, v in enumerate(nombres):
        if i in libres:
            continue
        p = {(): Fraction(s.particular[i])} | {((nombres[j], 1),): Fraction(u[i]) for j, u in zip(libres, s.nucleo, strict=True)}
        lineas.append(f"{v} = {_escrito(P.to_expr({m: c for m, c in p.items() if c}))}")
    sueltas = " y ".join(nombres[j] for j in libres)
    return Soluciones(tuple(nombres), (), "; ".join(lineas), avisos=(f"Hay infinitas soluciones (compatible indeterminado): {sueltas} puede valer cualquier número",))


# -- dos ecuaciones que no son lineales
def _limpio(e: A.Expr) -> A.Expr:
    e = ecuacion_general._limpio(e)
    p = P.as_poly(e)
    return P.ordenado(p) if p and mvexpr_walk.variables(e) and all(not P.is_atom(n) for m in p for n, _k in m) else e


def _pon(e: A.Expr, valores: dict[str, A.Expr]) -> A.Expr:
    for v, x in valores.items():
        e = mvexpr_walk.substitute(e, v, x)
    return _limpio(e)


def _en_potencias(p, v: str) -> dict[int, dict] | None:
    """El polinomio ordenado por potencias de ``v``; ``None`` si ``v`` está dentro de una función."""
    salida: dict[int, dict] = {}
    for m, c in p.items():
        if any(P.is_atom(n) and v in mvexpr_walk.variables(mvexpr_parser.parse(P.atom_text(n))) for n, _k in m):
            return None
        k = P.mono_exp(m, v)
        salida.setdefault(k, {})[tuple(q for q in m if q[0] != v)] = c
    return {k: q for k, q in salida.items() if any(q.values())}


def _dos_por_dos(fs, polis, nombres, trace, todas) -> Soluciones:
    x, y = nombres
    if set(nombres) - {v for f in fs for v in mvexpr_walk.variables(f)}:
        raise ValidationError("BAD_INPUT: cada incógnita tiene que aparecer en alguna ecuación")
    despejes = []
    for i, p in enumerate(polis):
        for v in (y, x):
            q = _en_potencias(p, v)
            if q is not None and q and max(q) == 1:
                constante = set(q[1]) == {()}
                despejes.append((not constante, len(q.get(0, {})), abs(next(iter(q[1].values()))) != 1, v == x, i, v, q))
    if despejes:
        _c, _n, _u, _x, i, v, q = min(despejes, key=lambda d: d[:5])
        return _sustitucion(fs, nombres, i, v, q, trace, todas)
    return _eliminacion(fs, polis, nombres, trace, todas)


def _sustitucion(fs, nombres, i, v, q, trace, todas) -> Soluciones:
    otra = next(n for n in nombres if n != v)
    coef, resto = P.to_expr(q[1]), P.to_expr(q.get(0, {}))
    despejada = _limpio(A.Div(A.Neg(resto), coef))
    trace.metodo("sistema.sustitucion", "método de sustitución", why="de una ecuación se despeja una incógnita y se lleva a la otra, que se queda con una sola")
    edo_pasos.paso(trace, "sistema.despeje", f"Se despeja {v} de la {'primera' if i == 0 else 'segunda'} ecuación", "<v> = <e>", v=v, e=despejada)
    suya = _en_potencias(P.as_poly(fs[1 - i]), v)
    if suya and max(suya) and set(q[1]) != {()}:              # y = 12/x en x² + y² = 25: se quita ya el denominador
        grado, h = max(suya), {}
        for k, c in suya.items():
            for _ in range(k):
                c = P.mul(c, P.scale(q.get(0, {}), -1))
            for _ in range(grado - k):
                c = P.mul(c, q[1])
            h = P.add(h, c)
        h = _limpio(P.to_expr(h))
        frase = f"Al sustituir en la otra y quitar denominadores queda una ecuación en {otra}"
    else:
        h, frase = _limpio(mvexpr_walk.substitute(fs[1 - i], v, despejada)), f"Al sustituir en la otra queda una ecuación en {otra}"
    edo_pasos.paso(trace, "sistema.una_incognita", frase, "<h> = 0", h=h)
    candidatas, avisos, completo = [], [], True
    if ecuacion_general._es_cero_exacto(h):
        return Soluciones(tuple(nombres), (), f"{v} = {_escrito(despejada)}", avisos=(f"Hay infinitas soluciones: las dos ecuaciones dicen lo mismo y {otra} puede valer cualquier número donde la expresión exista",))
    ceros = _ceros(h, otra)
    completo &= ceros.completo
    avisos += ceros.avisos
    _dice_ceros(trace, otra, ceros)
    candidatas = [{otra: r, v: _limpio(mvexpr_walk.substitute(despejada, otra, r.valor))} for r in ceros.raices]
    if set(q[1]) != {()}:                                    # donde el divisor es cero no se podía despejar
        nulos = _ceros(coef, otra)
        completo &= nulos.completo
        for r in nulos.raices:
            if not _es_cero(_pon(resto, {otra: r.valor})):
                continue
            g = _pon(fs[1 - i], {otra: r.valor})
            if _es_cero(g):
                raise UnsupportedError(f"UNSUPPORTED: con {otra} = {r.texto()} vale cualquier {v}: hay infinitas soluciones y no se pueden escribir en una lista")
            suyos = _ceros(g, v)
            completo &= suyos.completo
            edo_pasos.paso(trace, "sistema.divisor_cero", f"Aparte, {otra} = {r.texto()}: ahí no se podía despejar, y se mira en la otra ecuación", "<h> = 0", h=g)
            candidatas += [{otra: r, v: s.valor} for s in suyos.raices]
    return _reune(todas, nombres, candidatas, completo, avisos, trace)


def _eliminacion(fs, polis, nombres, trace, todas) -> Soluciones:
    potencias = {v: [_en_potencias(p, v) for p in polis] for v in nombres}
    if any(q is None for par in potencias.values() for q in par):
        raise UnsupportedError("UNSUPPORTED: no se puede despejar ninguna incógnita de este sistema, y no es de polinomios")
    # reducción: las dos llevan la misma potencia de una incógnita, con un número delante
    for v in reversed(nombres):
        una, dos = potencias[v]
        ks = (set(una) | set(dos)) - {0}
        if len(ks) == 1 and ks <= set(una) and ks <= set(dos) and all(set(q[next(iter(ks))]) == {()} for q in (una, dos)):
            k = next(iter(ks))
            otra = next(n for n in nombres if n != v)
            a, b = una[k][()], dos[k][()]
            h = P.add(P.scale(una.get(0, {}), b), P.scale(dos.get(0, {}), a), -1)
            trace.metodo("sistema.reduccion", "método de reducción", why=f"las dos ecuaciones llevan {v} elevada a {k}: se multiplican y se restan para que desaparezca")
            return _tras_eliminar(fs, nombres, v, otra, P.to_expr(h), trace, todas)
    v = nombres[1]
    otra = nombres[0]
    trace.metodo("sistema.resultante", "se elimina una incógnita con la resultante", why=f"la resultante de las dos ecuaciones respecto a {v} solo se anula en los valores de {otra} donde las dos tienen una raíz {v} común")
    r = resultante(*potencias[v], otra)
    return _tras_eliminar(fs, nombres, v, otra, RZ._expr_polinomio(r, otra) if r else A.Num(Fraction(0)), trace, todas)


def _tras_eliminar(fs, nombres, v, otra, h, trace, todas) -> Soluciones:
    h = _limpio(h)
    if _es_cero(h):
        raise UnsupportedError("UNSUPPORTED: las dos ecuaciones comparten una curva entera: hay infinitas soluciones y no se pueden escribir en una lista")
    edo_pasos.paso(trace, "sistema.una_incognita", f"Queda una ecuación en {otra}", "<h> = 0", h=h)
    ceros = _ceros(h, otra)
    _dice_ceros(trace, otra, ceros)
    candidatas, completo, avisos = [], ceros.completo, list(ceros.avisos)
    for r in ceros.raices:
        gs = [_pon(f, {otra: r.valor}) for f in fs]
        g = next((g for g in gs if v in mvexpr_walk.variables(g)), None)
        if g is None:
            if all(_es_cero(q) for q in gs):
                raise UnsupportedError(f"UNSUPPORTED: con {otra} = {r.texto()} vale cualquier {v}: hay infinitas soluciones y no se pueden escribir en una lista")
            continue
        suyos = _ceros(g, v)
        completo &= suyos.completo
        candidatas += [{otra: r, v: s.valor} for s in suyos.raices]
    return _reune(todas, nombres, candidatas, completo, avisos, trace)


def resultante(una: dict[int, dict], dos: dict[int, dict], otra: str) -> list[Fraction]:
    """Los coeficientes de la resultante, interpolando el determinante de Sylvester."""
    m, n = max(una), max(dos)
    grado = lambda q: max((P.degree_in(c, otra) for c in q.values()), default=0)  # noqa: E731
    cota = n * grado(una) + m * grado(dos)
    if cota > GRADO_RESULTANTE:
        raise UnsupportedError(f"UNSUPPORTED: al eliminar una incógnita sale una ecuación de grado {cota}, demasiado alto")

    def en(q, k, t):
        return sum((c * t ** P.mono_exp(mono, otra) for mono, c in q.get(k, {}).items()), Fraction(0))

    puntos = [Fraction(j - cota // 2) for j in range(cota + 1)]
    valores = []
    for t in puntos:
        a, b = [en(una, k, t) for k in range(m, -1, -1)], [en(dos, k, t) for k in range(n, -1, -1)]
        filas = [[Fraction(0)] * i + a + [Fraction(0)] * (n - 1 - i) for i in range(n)] + [[Fraction(0)] * i + b + [Fraction(0)] * (m - 1 - i) for i in range(m)]
        valores.append(_determinante(filas))
    # Newton: diferencias divididas
    dd = list(valores)
    for k in range(1, len(dd)):
        for j in range(len(dd) - 1, k - 1, -1):
            dd[j] = (dd[j] - dd[j - 1]) / (puntos[j] - puntos[j - k])
    salida = [Fraction(0)]
    for c, t in zip(reversed(dd), reversed(puntos), strict=True):
        salida = [(salida[k - 1] if k else Fraction(0)) - (t * salida[k] if k < len(salida) else 0) for k in range(len(salida) + 1)]
        salida[0] += c
    while salida and salida[-1] == 0:
        salida.pop()
    return salida


def _determinante(M: list[list[Fraction]]) -> Fraction:
    M, det = [list(f) for f in M], Fraction(1)
    for i in range(len(M)):
        j = next((j for j in range(i, len(M)) if M[j][i]), None)
        if j is None:
            return Fraction(0)
        if j != i:
            M[i], M[j], det = M[j], M[i], -det
        det *= M[i][i]
        for k in range(i + 1, len(M)):
            c = M[k][i] / M[i][i]
            if c:
                M[k] = [a - c * b for a, b in zip(M[k], M[i], strict=True)]
    return det


def _ceros(h: A.Expr, var: str) -> RZ.Ceros:
    """Los ceros, también cuando ``h`` es un número."""
    if var not in mvexpr_walk.variables(h):
        if _es_cero(h):
            raise UnsupportedError(f"UNSUPPORTED: queda 0 = 0: vale cualquier {var}, y no se pueden escribir todas las soluciones en una lista")
        return RZ.Ceros((), True)
    cociente = P.as_ratio(h, var)
    if cociente is not None and not P.is_zero(cociente.numerator) and P.all_vars(cociente.numerator) <= {var}:
        ceros = RZ.ceros(P.to_expr(cociente.numerator), var)
        return RZ.Ceros(tuple(r for r in ceros.raices if _valor(h, {var: r.x}) is not None), ceros.completo, ceros.avisos)
    if (T := dominio.periodo_minimo(h, var)) is not None:
        raise UnsupportedError(f"UNSUPPORTED: queda {_escrito(h)} = 0, que se repite cada {_escrito(A.Mul(A.Num(T), A.Const('pi')))}: hay infinitas soluciones. Resuelve esa ecuación aparte y sustituye")
    ceros = RZ.ceros(h, var)
    if ceros.completo and all(r.exacta for r in ceros.raices):
        return ceros
    try:                                                     # con raíces, exponenciales o potencias de un cociente, el resolvedor de ecuaciones sabe más
        r = ecuacion_general.resolver(h, var)
    except (UnsupportedError, ValidationError):
        return ceros
    if not r.completo or any(s.exacta is None for s in r.soluciones):
        return ceros
    return RZ.Ceros(tuple(RZ.Raiz(s.exacta, s.valor) for s in r.soluciones), True)


def _dice_ceros(trace, var: str, ceros: RZ.Ceros) -> None:
    trace.regla("sistema.raices", f"Soluciones de esa ecuación: {', '.join(f'{var} {_corto(r)}' for r in ceros.raices[:12]) or 'ninguna real'}", why="cada una da un valor de la otra incógnita")


def _corto(r: RZ.Raiz) -> str:
    return f"= {mvexpr_presentacion.pretty(r.valor)}" if r.exacta and not _enorme(r.valor) else f"≈ {r.x:.10g}"


def _valor(e: A.Expr, donde: dict[str, float]) -> float | None:
    try:
        return mvexpr_evaluacion_especiales.valor_real(e, donde)
    except (ValueError, ZeroDivisionError, OverflowError):
        return None


def _es_cero(e: A.Expr) -> bool:
    if mvexpr_walk.variables(e):
        return P.is_zero(P.as_poly(e)) or ecuacion_general._es_cero_exacto(e)
    v = _valor(e, {})
    return v is not None and abs(v) < 1e-9 and (ecuacion_general._es_cero_exacto(e) or abs(v) < 1e-12)


def _reune(fs, nombres, candidatas, completo, avisos, trace) -> Soluciones:
    """Las candidatas que cumplen las dos ecuaciones, sin repetir y en orden."""
    buenas: list[tuple[tuple[float, ...], tuple[A.Expr, ...], bool]] = []
    exacto = True
    for c in candidatas:
        valores = {n: e.valor if isinstance(e, RZ.Raiz) else e for n, e in c.items()}
        nums = {n: _valor(e, {}) for n, e in valores.items()}
        if any(v is None for v in nums.values()):
            continue
        escala = max(1.0, *(abs(v) for v in nums.values())) ** max(1, *(P.total_degree(P.as_poly(f)) for f in fs))
        residuos = [_valor(f, nums) for f in fs]
        if any(r is None or abs(r) > 1e-7 * escala for r in residuos):
            continue
        if any(all(abs(a - b) < 1e-9 * max(1.0, abs(a)) for a, b in zip(nums.values(), (dict(zip(nombres, q[0], strict=True))[n] for n in nums), strict=True)) for q in buenas):
            continue
        a_mano = not any(isinstance(e, RZ.Raiz) and not e.exacta for e in c.values()) and not any(_decimal(e) for e in valores.values())
        exacto &= a_mano
        buenas.append((tuple(nums[n] for n in nombres), tuple(valores[n] if a_mano else A.Num(Fraction(f"{nums[n]:.10g}")) for n in nombres), a_mano))
    buenas.sort(key=lambda b: b[0])
    parejas = tuple(b[1] for b in buenas)
    if exacto and any(_enorme(e) for p in parejas for e in p):
        avisos = [*avisos, "Los valores con ≈ tienen forma exacta, pero ocupa varias líneas: van con decimales"]
    if not exacto:
        avisos = [*avisos, "Hay valores sin forma exacta: van con decimales"]
    return Soluciones(tuple(nombres), parejas, completo=completo, exacto=exacto, avisos=tuple(dict.fromkeys(avisos)))


def _decimal(e: A.Expr) -> bool:
    return any(isinstance(n, A.RealRoot) for n in mvexpr_walk._walk(e)) or any(isinstance(n, A.Num) and isinstance(n.value, Fraction) and n.value.denominator > 10 ** 8 for n in mvexpr_walk._walk(e))


__all__ = ["Soluciones", "lee", "resolver", "resultante"]
