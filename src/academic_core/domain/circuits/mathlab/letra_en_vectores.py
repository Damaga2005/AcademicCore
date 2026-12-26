# SPDX-License-Identifier: MIT
"""Qué tiene que valer una letra para que unos vectores, rectas o planos sean perpendiculares, paralelos, dependientes…

La condición se escribe como una o varias igualdades a 0 (producto escalar, menores), se resuelven y cada valor se prueba con números.
"""

from __future__ import annotations

import re
from itertools import combinations

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import geometria_analitica as G
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion as pres
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.mvexpr_evaluacion_especiales import valor_real
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError

_QUE = ("perpendiculares", "paralelos", "dependientes", "independientes", "modulo")


def _poli(valor: object) -> P.Polynomial:
    p = P.as_poly(mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(str(valor))))
    if any(P.is_atom(n) for m in p for n, _e in m):
        raise UnsupportedError("en las coordenadas solo valen números y la letra, con sumas y potencias")
    return p


def _suma(ps) -> P.Polynomial:
    out: P.Polynomial = {}
    for p in ps:
        out = P.add(out, p)
    return {m: c for m, c in out.items() if c}


def _det(m: list[list[P.Polynomial]]) -> P.Polynomial:
    if len(m) == 1:
        return m[0][0]
    return _suma(P.scale(P.mul(m[0][j], _det([f[:j] + f[j + 1:] for f in m[1:]])), (-1) ** j) for j in range(len(m)))


def _escalar(u: list[P.Polynomial], v: list[P.Polynomial]) -> P.Polynomial:
    return _suma(P.mul(a, b) for a, b in zip(u, v, strict=True))


def _pinta(p: P.Polynomial) -> str:
    return pres.pretty(P.ordenado(p)) if p else "0"


def normal(ecuacion: str, ejes: tuple[str, ...]) -> tuple[list[P.Polynomial], P.Polynomial]:
    """(coeficientes de x, y, z, término independiente) de una recta o un plano que puede llevar letras."""
    lados = ecuacion.split("=")
    if len(lados) != 2:
        raise C.error("BAD_INPUT", f"«{ecuacion}» no es una ecuación")
    p = P.add(_poli(lados[0]), _poli(lados[1]), -1)
    coefs: dict[str, P.Polynomial] = {x: {} for x in ("", *ejes)}
    for mono, c in p.items():
        suyas = [(n, k) for n, k in mono if n in ejes]
        if len(suyas) > 1 or suyas and suyas[0][1] != 1:
            raise G._mal(f"«{ecuacion}» no es una recta ni un plano: x, y, z tienen que ir sin elevar")
        coefs[suyas[0][0] if suyas else ""][tuple(q for q in mono if q[0] not in ejes)] = c
    return [coefs[x] for x in ejes], coefs[""]


def _condiciones(que: str, vs: list[list[P.Polynomial]], modulo: P.Polynomial | None) -> tuple[list[P.Polynomial], str]:
    """(lo que tiene que valer 0, por qué)."""
    if que == "perpendiculares":
        return [_escalar(u, v) for u, v in combinations(vs, 2)], "dos vectores son perpendiculares si su producto escalar es 0"
    if que == "modulo":
        return [P.add(_escalar(vs[0], vs[0]), P.mul(modulo, modulo), -1)], "el módulo al cuadrado es la suma de los cuadrados"
    k, n = len(vs), len(vs[0])
    if k > n:
        return [], f"{k} vectores de {n} coordenadas son siempre dependientes"
    menores = [_det([[f[j] for j in cols] for f in vs]) for cols in combinations(range(n), k)]
    return menores, "son dependientes si su determinante es 0" if k == n else "son proporcionales si valen 0 todos los determinantes de orden 2" if k == 2 else f"son dependientes si valen 0 todos los determinantes de orden {k}"


def _raices(p: P.Polynomial, letra: str) -> list[A.Expr]:
    r = C.calcular(C.Peticion("resolver", {"ecuacion": f"{pres.text(P.to_expr(p))} = 0", "var": letra}))
    if r.sello.verdict != V.VERIFIED or not isinstance(r.exacto, (list, tuple)):
        raise UnsupportedError("la ecuación de la letra no se ha podido resolver entera")
    out = []
    for s in map(str, r.exacto):
        if s.startswith("sin solución"):
            continue
        out.append(mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(s.split(" = ")[-1].split(" ≈ ")[0])))
    return out


def valores(que: str, vectores: list, letra: str, trace: Trace, modulo: object = None) -> tuple[list[A.Expr] | None, str]:
    """(los valores de la letra, o None si vale cualquiera; la condición escrita)."""
    if que not in _QUE:
        raise C.error("BAD_INPUT", f"se admite: {', '.join(_QUE)}")
    vs = [[_poli(c) for c in v] if not v or not isinstance(v[0], dict) else list(v) for v in vectores]
    if not vs or len(vs) < (1 if que == "modulo" else 2) or len({len(v) for v in vs}) != 1:
        raise C.error("BAD_INPUT", "hacen falta vectores con el mismo número de coordenadas")
    letras = {n for v in vs for p in v for m in p for n, _e in m}
    if letras != {letra}:
        raise C.error("BAD_INPUT", f"tiene que haber una sola letra, {letra}" if letras else "no hay ninguna letra que hallar")
    if que in ("paralelos", "perpendiculares") and any(not any(v) for v in vs):
        raise C.error("BAD_INPUT", "uno de los vectores es 0")
    ceros, porque = _condiciones("dependientes" if que in ("paralelos", "independientes") else que, vs, _poli(modulo) if modulo is not None else None)
    ceros = [p for p in ceros if p]
    trace.metodo("letra.condicion", "Se escribe la condición con la letra dentro y se resuelve", why=porque)
    if not ceros:
        return None, porque
    for p in ceros:
        trace.regla("letra.ecuacion", f"{_pinta(p)} = 0")
    if any(set(p) == {()} for p in ceros):
        return [], f"{_pinta(next(p for p in ceros if set(p) == {()}))} = 0"
    primero, *otros = sorted(ceros, key=lambda p: (max(sum(e for _n, e in m) for m in p), len(p)))
    salen = [r for r in _raices(primero, letra) if all(abs(_num(p, letra, r)) < 1e-9 * (1 + sum(abs(float(c)) for c in p.values())) for p in otros)]
    if que in ("paralelos", "perpendiculares"):               # el vector 0 no tiene dirección
        salen = [r for r in salen if all(any(abs(_num(p, letra, r)) > 1e-12 for p in v) for v in vs)]
    for r in salen:
        _prueba(que, vs, letra, r, None if modulo is None else valor_real(P.to_expr(_poli(modulo)), {}))
    return salen, " y ".join(f"{_pinta(p)} = 0" for p in ceros)


def _num(p: P.Polynomial, letra: str, r: A.Expr) -> float:
    v = valor_real(P.to_expr(p), {letra: valor_real(r, {})}) if p else 0.0
    if v is None:
        raise UnsupportedError("no se ha podido comprobar el valor")
    return v


def _prueba(que: str, vs, letra: str, r: A.Expr, modulo: float | None) -> None:
    """Con el valor puesto: el ángulo, el módulo o el rango, medidos con decimales."""
    n = [[_num(p, letra, r) for p in v] for v in vs]
    largo = [sum(c * c for c in v) ** 0.5 for v in n]
    if que == "modulo":
        bien = abs(largo[0] - (modulo or 0)) < 1e-8 * (1 + largo[0])
    elif que == "perpendiculares":
        bien = all(abs(sum(a * b for a, b in zip(n[i], n[j], strict=True))) < 1e-8 * (1 + largo[i] * largo[j]) for i, j in combinations(range(len(n)), 2))
    else:                                                     # Gram y Schmidt: alguno se queda en nada
        base: list[list[float]] = []
        bien = False
        for v in n:
            w = v[:]
            for u in base:
                k = sum(a * b for a, b in zip(w, u, strict=True))
                w = [a - k * b for a, b in zip(w, u, strict=True)]
            m = sum(c * c for c in w) ** 0.5
            if m < 1e-7 * (1 + max(largo)):
                bien = True
                break
            base.append([c / m for c in w])
    if not bien:
        raise UnsupportedError("uno de los valores no cumple la condición al medirla")


def frase(que: str, vectores: list, letra: str, trace: Trace, modulo: object = None, nombre: str = "") -> dict[str, str]:
    salen, _cond = valores(que, vectores, letra, trace, modulo)
    etiqueta = nombre or {"modulo": f"Módulo {pres.pretty(P.ordenado(_poli(modulo)))} con" if modulo is not None else ""}.get(que) or f"{que.capitalize()} con"
    if que == "independientes":
        dice = "ningún valor" if salen is None else f"cualquier {letra}" + (f" que no sea {' ni '.join(pres.pretty(r) for r in salen)}" if salen else "")
    else:
        dice = f"cualquier valor de {letra}" if salen is None else " o ".join(f"{letra} = {pres.pretty(r)}" for r in salen) or f"ningún valor de {letra}"
    return {etiqueta: dice}


def alineados(puntos: list, letra: str, trace: Trace) -> dict[str, str]:
    """Tres puntos (o más) están en la misma recta si los vectores que salen del primero son proporcionales."""
    ps = [[_poli(c) for c in p] for p in puntos]
    if len(ps) < 3 or len({len(p) for p in ps}) != 1:
        raise C.error("BAD_INPUT", "hacen falta al menos tres puntos con las mismas coordenadas")
    vs = [[P.add(a, b, -1) for a, b in zip(p, ps[0], strict=True)] for p in ps[1:]]
    vs = [[{m: c for m, c in q.items() if c} for q in v] for v in vs]
    trace.regla("letra.lados", "Vectores desde el primer punto: " + " y ".join("(" + ", ".join(_pinta(q) for q in v) + ")" for v in vs))
    if len(vs) > 2:
        raise C.error("BAD_INPUT", "con una letra, de tres en tres")
    return frase("paralelos" if all(any(v) for v in vs) else "dependientes", vs, letra, trace, nombre="Alineados con")


def objetos(que: str, ecuaciones: list[str], letra: str, trace: Trace) -> tuple[dict[str, str], tuple[str, ...]]:
    """Dos rectas del plano o dos planos del espacio, por su ecuación."""
    if len(ecuaciones) != 2 or que not in ("perpendiculares", "paralelos", "coincidentes", "secantes"):
        raise C.error("BAD_INPUT", "hacen falta dos ecuaciones, y que sean perpendiculares, paralelas, coincidentes o que se corten")
    ejes = ("x", "y", "z") if any(re.search(r"(?<![a-z])z(?![a-z])|\dz", e) for e in ecuaciones) else ("x", "y")
    if letra in ejes:
        raise C.error("BAD_INPUT", "la letra que se busca no puede ser x, y, z")
    ns = [normal(e, ejes) for e in ecuaciones]
    son = "planos" if len(ejes) == 3 else "rectas"
    fin = "os" if len(ejes) == 3 else "as"
    trace.regla("letra.normales", "Vectores perpendiculares: " + " y ".join("(" + ", ".join(_pinta(p) for p in n) + ")" for n, _c in ns), why=f"son los coeficientes de {', '.join(ejes)}")
    vs = [n for n, _c in ns]
    if que == "coincidentes":
        return frase("paralelos", [[*n, c] for n, c in ns], letra, trace, nombre="Coincidentes con"), ()
    if que == "secantes":
        return frase("independientes", vs, letra, trace, nombre="Se cortan con"), ()
    filas = frase(que, vs, letra, trace, nombre=f"{que[:-2].capitalize()}{'es' if que.startswith('perp') else fin} con")
    avisos = ()
    if que == "paralelos":
        salen, _c = valores("paralelos", vs, letra, Trace())
        mismos = [r for r in salen or [] if all(abs(_num(m, letra, r)) < 1e-9 for m in _condiciones("dependientes", [[*n, c] for n, c in ns], None)[0] if m)]
        if mismos:
            avisos = (f"con {' o '.join(f'{letra} = {pres.pretty(r)}' for r in mismos)} {'los dos' if son == 'planos' else 'las dos'} son {'el mismo plano' if son == 'planos' else 'la misma recta'}",)
    return filas, avisos


__all__ = ["alineados", "frase", "objetos", "valores"]
