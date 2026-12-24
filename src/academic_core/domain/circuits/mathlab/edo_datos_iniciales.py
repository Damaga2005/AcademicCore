# SPDX-License-Identifier: MIT
"""Los valores iniciales de una ecuación diferencial: leerlos como se escriben a mano (``y(1) = 3, y'(1) = 0``) y, dados en un punto
cualquiera, fijar con ellos las constantes de la solución general.

Laplace solo sirve con los datos en t = 0 y un segundo miembro con transformada en la tabla. Con ``y'' + y = 1/cos t`` o con ``y(1) = 3``
se parte de la solución general y se resuelve el sistema lineal de las constantes.
"""

from __future__ import annotations

import re

from academic_core.domain.circuits.mathlab import cuasipolinomios as Q
from academic_core.domain.circuits.mathlab import edo_lineal_constante
from academic_core.domain.circuits.mathlab import edo_primer_orden
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab.edo_base import Ecuacion, _bonito, _d, _error, _no
from academic_core.domain.circuits.mathlab.edo_pasos import paso
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError

_ABC = "A-Za-zÀ-ÖØ-öø-ÿΑ-ω"
_DATO = re.compile(rf"(?<![{_ABC}\d*·/^+(-])([{_ABC}])\s*('*)\s*\(((?:[^()=]|\([^()]*\))+)\)\s*=")
#: lo que une la ecuación con sus datos: «, », « con », « y ». La y de y' = 2*y no: delante lleva un signo
_ENLACE = re.compile(r"(?:(?<![-+*/·^=(\s])\s+(?:y|e)|(?<=[,;])\s*(?:y|e)|\b(?:con|siendo|donde|si|sabiendo que|para))?[\s,;]*$", re.IGNORECASE)
_ORDEN = re.compile(r"^\s*(?:(?:resu[eé]lv[ea]|resolver|halla|hallar|calcula|calcular|la|ecuaci[oó]n|diferencial|edo|soluci[oó]n|de|:)\s+|:\s*)+", re.IGNORECASE)


def _comillas(texto: str) -> str:
    return texto.replace("″", "''").replace("′", "'").replace("’", "'").replace("´", "'")


def _es_numero(punto: str) -> bool:
    """Si es un sitio, y no la variable de y(t)."""
    try:
        return not mx.variables(mx.parse(punto))
    except (AcademicCoreError, ValueError, RecursionError):
        return False


def _sin_enlace(texto: str) -> str:
    """El trozo sin la palabra ni las comas que lo unen al siguiente."""
    corto = re.sub(r"\s+$", "", texto)
    m = _ENLACE.search(corto)
    return corto[:m.start()].rstrip(" ,;") if m else corto


def separa(texto: str) -> tuple[str, list[str]]:
    """``y' = 2y, y(1) = 3`` → (``y' = 2y``, [``y(1) = 3``]). Sin datos a la vista, el texto tal cual y ninguno."""
    limpio = _comillas(texto)
    vistos = [m for m in _DATO.finditer(limpio) if _es_numero(m[3])]
    if not vistos or "=" not in limpio[:vistos[0].start()]:
        return texto, []
    ecuacion = _sin_enlace(limpio[:vistos[0].start()])
    datos = []
    for m, sigue in zip(vistos, [*(v.start() for v in vistos[1:]), len(limpio)], strict=True):
        valor = _sin_enlace(limpio[m.end():sigue]).strip().rstrip(".")
        datos.append(f"{m[1]}{m[2]}({m[3].strip()}) = {valor}")
    return _ORDEN.sub("", ecuacion).strip(), datos


def lee(iniciales: object, t0: object = None) -> tuple[str, list[str]]:
    """(el punto, [y, y′, y″…] en él). Vale una lista de números o de igualdades ``y'(1) = 0``, en cualquier orden."""
    dados = iniciales if isinstance(iniciales, (list, tuple)) else re.split(r"[;,]", str(iniciales))
    dados = [_comillas(str(v)).strip() for v in dados if str(v).strip()]
    if any("=" in v for v in dados) and (sueltos := separa("0 = 0, " + ", ".join(dados))[1]) and len(sueltos) > len(dados):
        dados = sueltos                                     # «y(1) = 3; y'(1) = 0» escrito todo en uno
    escritos = [_DATO.match(v) for v in dados]
    if not any(escritos):
        if mal := next((v for v in dados if "=" in v), None):
            raise _error("BAD_INPUT", f"no se entiende el valor inicial «{mal}»: se escribe 3, o y(1) = 3")
        return str(t0 if t0 not in (None, "") else "0"), dados
    if not all(escritos):
        raise _error("BAD_INPUT", "unos valores iniciales dicen su punto y otros no: escribe todos como y(1) = 3, y'(1) = 0")
    puntos: dict[str, str] = {}
    por_orden: dict[int, str] = {}
    for m, v in zip(escritos, dados, strict=True):
        punto = mx.text(Q.limpio(mx.parse(m[3])))
        puntos.setdefault(punto, m[3].strip())
        if len(m[2]) in por_orden and len(puntos) == 1:
            raise _error("BAD_INPUT", f"hay dos valores para {m[1]}{m[2]}({m[3].strip()})")
        por_orden[len(m[2])] = v[m.end():].strip()
    if len(puntos) > 1:
        raise _error("BAD_INPUT", f"los datos están en puntos distintos ({' y '.join(puntos.values())}): eso es un problema de contorno, que se resuelve en «Problema de contorno»")
    letra = escritos[0][1]
    punto, = puntos.values()
    if falta := [k for k in range(max(por_orden) + 1) if k not in por_orden]:
        raise _error("BAD_INPUT", f"falta el valor de {letra}{chr(39) * falta[0]}({punto})")
    return punto, [por_orden[k] for k in range(len(por_orden))]


def _general(ec: Ecuacion, trace: Trace) -> tuple[list[A.Expr], A.Expr]:
    """Las soluciones de la homogénea y una particular."""
    if edo_primer_orden.es_euler_cauchy(ec):
        base, yp = edo_primer_orden.base_euler_cauchy(ec, trace)
        return base, A.Num(0) if yp is None else yp
    g = edo_lineal_constante.general(ec, trace)
    if g.aproximada or g.definiciones or len(g.homogenea) != ec.orden:
        raise _no("las raíces de la ecuación característica no tienen una forma exacta sencilla: con los valores iniciales en 0 sí se resuelve")
    return [Q.a_expr([m], ec.t) for m in g.homogenea], Q.a_expr(g.particular, ec.t) if isinstance(g.particular, list) else g.particular


def pvi(ec: Ecuacion, valores: list, t0: str, trace: Trace) -> str:
    """La solución que pasa por esos valores, desde la general: vale para cualquier punto y cualquier segundo miembro que se sepa integrar."""
    t, n = ec.t, ec.orden
    if len(valores) != n:
        raise _error("BAD_INPUT", f"hacen falta {n} valores iniciales, uno por cada orden de la ecuación, y hay {len(valores)}")
    x0 = mx.parse(str(t0))
    dados = [mx.parse(str(v)) for v in valores]
    euler = not ec.constantes()
    if euler and not (mvexpr_evaluacion_especiales.valor_real(x0, {}) or 0) > 0:
        raise _no(f"en una ecuación de Euler y Cauchy los valores iniciales tienen que estar en {t} > 0: en {t} = 0 se anula lo que multiplica a la segunda derivada")
    modos, yp = _general(ec, trace)
    if not Q.es_cero(ec.f) and mvexpr_evaluacion_especiales.valor_real(mx.substitute(ec.f, t, x0), {}) is None:
        raise _no(f"el segundo miembro no existe en {t} = {mx.text(x0)}: ahí no se pueden dar valores iniciales")

    def en(e: A.Expr) -> A.Expr:
        return _bonito(mx.substitute(e, t, x0))

    filas, derecha = [], []
    actuales, particular = modos, yp
    for v in dados:
        filas.append([en(m) for m in actuales])
        derecha.append(_bonito(A.Sub(v, en(particular))))
        actuales, particular = [_d(m, t) for m in actuales], _d(particular, t)
    det = _bonito(edo_lineal_constante._det(filas))
    constantes = []
    for i in range(n):
        cambiada = [[derecha[k] if j == i else c for j, c in enumerate(f)] for k, f in enumerate(filas)]
        constantes.append(_bonito(A.Div(edo_lineal_constante._det(cambiada), det)))
    paso(trace, "edo.iniciales", "Los valores iniciales fijan las constantes", r",\quad ".join(f"C_{{{i + 1}}} = <c{i}>" for i in range(n)),
         ", ".join(f"C{i + 1} = <c{i}>" for i in range(n)), **{f"c{i}": c for i, c in enumerate(constantes)},
         why=f"la solución y sus derivadas, en {t} = {mx.text(x0)}, son un sistema lineal en las constantes")
    suma = yp
    for c, m in zip(reversed(constantes), reversed(modos), strict=True):
        if not Q.es_cero(c):
            suma = A.Add(A.Mul(c, m), suma)
    y = _bonito(suma)
    _comprueba(ec, y, x0, dados, trace)
    texto = f"y = {mx.text(y)}"
    tramo = None if Q.es_cero(ec.f) else edo_primer_orden._intervalo_maximo(A.Add(y, ec.f), t, x0) or edo_primer_orden._intervalo_maximo(ec.f, t, x0)
    if euler and not tramo:
        texto += f" ({t} > 0)"
    if tramo:
        texto += f", {t} ∈ {tramo}"
        trace.regla("edo.intervalo", f"Vale en {t} ∈ {tramo}", why="es el tramo que contiene el punto inicial y donde existe el segundo miembro")
    return texto


def _comprueba(ec: Ecuacion, y: A.Expr, x0: A.Expr, dados: list, trace: Trace) -> None:
    """La solución, derivada y puesta en la ecuación y en los datos."""
    edo_lineal_constante._verifica_simbolica(ec, y, trace)
    d = y
    for k, v in enumerate(dados):
        a, b = (mvexpr_evaluacion_especiales.valor_real(e, {}) for e in (mx.substitute(d, ec.t, x0), v))
        if a is None or b is None or abs(a - b) > 1e-9 * max(1.0, abs(b)):
            raise _error("DISCREPANT", f"la solución no cumple el valor inicial de orden {k}")
        d = _d(d, ec.t)
    trace.verificacion("edo.iniciales_ok", "Se comprueba: cumple los valores iniciales")


__all__ = ["separa", "lee", "pvi"]
