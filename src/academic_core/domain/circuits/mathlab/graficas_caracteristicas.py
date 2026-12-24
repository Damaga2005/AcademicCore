# SPDX-License-Identifier: MIT
"""Caracteristicas y forma sinusoidal, en el bloque escindido de ``graficas.py``.

Procedencia: escisión por tema de ``graficas.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``graficas_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB T-23, características exactas de gráficas (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: caracteristicas.
"""

from __future__ import annotations

import math
from dataclasses import fields, is_dataclass, replace

from academic_core.domain.circuits.mathlab import dominio as D
from academic_core.domain.circuits.mathlab import inequaciones_resolucion
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.graficas_asintotas import (
    _a_un_periodo,
    _asintotas,
    _discontinuidades,
    _huecos,
)
from academic_core.domain.circuits.mathlab.graficas_base import (
    MUESTRAS_POR_PERIODO,
    PERIODOS_MUESTREADOS,
    Caracteristicas,
)
from academic_core.domain.circuits.mathlab.graficas_ceros import (
    _argumento_de,
    _ceros_no_listados,
    _ceros_y_si_se_saben,
    ceros_exactos_en_la_rejilla,
)
from academic_core.domain.circuits.mathlab.graficas_extremos import _amplitud


def caracteristicas(expresion: mx.Expr, var: str = "x") -> Caracteristicas:
    """Describe the graph of ``expresion``, exactly where it can and not otherwise."""
    escalada = _con_pi_por_dentro(expresion, var)
    if escalada is None:
        return _caracteristicas(expresion, var)
    c = _caracteristicas(escalada, var)                      # f(u/π), que se repite cada múltiplo de π
    saltos = tuple(_entre_pi(p) for p in c.discontinuidades)
    entre = c.intervalo_de_ceros and tuple(v / math.pi for v in c.intervalo_de_ceros)
    antes, ahora = (f"[{t[0]:.6g}, {t[1]:.6g})" if t else "" for t in (c.intervalo_de_ceros, entre))
    return replace(c, expresion=expresion, en_pi=False, fase=(forma := _forma_sinusoidal(expresion, var)) and forma[1],
                   ceros=tuple(_entre_pi(p) for p in c.ceros), discontinuidades=saltos, asintotas=_asintotas(expresion, var, saltos),
                   huecos=tuple((_entre_pi(p), v) for p, v in c.huecos),
                   ceros_aproximados=tuple(v / math.pi for v in c.ceros_aproximados),
                   intervalo_de_ceros=entre, hipotesis=tuple(h.replace(antes, ahora) for h in c.hipotesis))


def _entre_pi(p: D.Punto) -> D.Punto:
    if p.expresion is None and (p.es_pi or not p.coeficiente):
        return D.punto(p.coeficiente)
    from academic_core.domain.circuits.mathlab import cuasipolinomios

    return D.Punto(expresion=cuasipolinomios.limpio(mx.Div(p.expr(), mx.PI)))


def _con_pi_por_dentro(e: mx.Expr, var: str) -> mx.Expr | None:
    """``f(u/π)`` si todos los senos y compañía llevan un múltiplo de πx: ``sen(πx)`` se repite cada 2, no cada múltiplo de π."""
    from academic_core.domain.circuits.mathlab import cuasipolinomios, dominio_expresion
    from academic_core.domain.circuits.mathlab.inequaciones_base import _coeficiente_pi

    dentro = {n.args[0] for n in mx._walk(e) if isinstance(n, mx.Call) and n.name in dominio_expresion.CIRCULARES and mx.depends(n, var)}
    if not dentro:
        return None
    x = mx.Sym(var)
    cambios = {}
    for a in dentro:
        partes = cuasipolinomios._lineal(a, var)
        q = _coeficiente_pi(partes[0]) if partes else None
        if not q:
            return None
        cambios[a] = mx.Mul(mx.Num(q), x) if mx.exact_value(partes[1]) == 0 else mx.Add(mx.Mul(mx.Num(q), x), partes[1])

    def cambia(n: mx.Expr) -> mx.Expr:
        if isinstance(n, mx.Call) and n.args[0] in cambios and n.name in dominio_expresion.CIRCULARES:
            return mx.Call(n.name, (cambios[n.args[0]],))
        if n == x:
            return mx.Div(x, mx.PI)
        nuevos = {}
        for campo in fields(n):
            v = getattr(n, campo.name)
            nuevos[campo.name] = tuple(map(cambia, v)) if isinstance(v, tuple) else cambia(v) if is_dataclass(v) else v
        return replace(n, **nuevos)

    return cambia(e)


def _caracteristicas(expresion: mx.Expr, var: str) -> Caracteristicas:
    periodo = D.periodo_minimo(expresion, var)
    sinusoidal = _forma_sinusoidal(expresion, var)
    ceros, ceros_conocidos = _ceros_y_si_se_saben(expresion, var)
    conjunto = inequaciones_resolucion.dominio(expresion, var)
    discontinuidades = _discontinuidades(expresion, var)
    huecos = _huecos(expresion, var)
    if periodo is not None:
        # The domain is stored over a window that is not one period of the
        # function, so its open ends came out as «1/4·pi, 7/4·pi» for tan(2x),
        # whose poles are pi/4 + k·pi/2: one point and its copy two periods away.
        # Every list is reduced to [0, T) and said to repeat with the period.
        ceros = _a_un_periodo(ceros, periodo)
        discontinuidades = _a_un_periodo(discontinuidades, periodo)
        vistos, unicos = set(), []
        for punto, valor in huecos:
            reducido = _a_un_periodo((punto,), periodo)
            if reducido and reducido[0].texto() not in vistos:
                vistos.add(reducido[0].texto())
                unicos.append((reducido[0], valor))
        huecos = tuple(unicos)
    amplitud, exacta = _amplitud(expresion, sinusoidal, periodo, var)
    hipotesis: list[str] = []

    if sinusoidal is None:
        hipotesis.append(
            "esta expresión no es de la forma A·sen(Bx + C) + D, así que la "
            "amplitud y la fase no son cuatro números que la describan: son "
            "propiedades de la forma, y aquí se describen los hechos que sí se "
            "pueden establecer (§5.4)")
    if amplitud is None:
        hipotesis.append(
            "no se declara amplitud: solo la tiene una función que se repite, está "
            "acotada y existe en todo el periodo. Un número aquí sería una altura "
            "muestreada que no significa nada (§5.4)")
    elif exacta:
        hipotesis.append(
            "la amplitud es exacta: en un senoide A·sen(Bx + C) + D el recorrido es "
            "2A, y A es el coeficiente de la llamada, no el máximo de una muestra")
    else:
        hipotesis.append(
            f"la amplitud se estima muestreando {PERIODOS_MUESTREADOS} periodos "
            f"con {MUESTRAS_POR_PERIODO} puntos cada uno. Es una cota inferior "
            "del máximo, no el máximo, y su error depende de la rejilla: el "
            "máximo cae entre dos muestras (5.4.989 para 5·sen(x + π/3), donde "
            "la respuesta exacta es 5 y se sabe, pero no es un senoide en la "
            "forma canónica que este módulo reconoce)")
    if huecos:
        hipotesis.append(
            f"hay {len(huecos)} hueco(s) removible(s): puntos donde la expresión no "
            "existe y su valor tiene límite. Se distinguen de los polos porque "
            "la forma simplificada SÍ está definida allí —es 1/tan(x) "
            "simplificando a cotg(x), que en π/2 vale 0— y porque el "
            "límite existe. Cuando la simplificación no cancela el punto —sen(x)/x "
            "en 0—, se miden los dos límites laterales a distancias decrecientes: "
            "es hueco solo si las dos sucesiones convergen al mismo número")
    intervalo, aproximados = _ceros_no_listados(expresion, var, ceros, periodo,
                                                discontinuidades)
    nuevos = ceros_exactos_en_la_rejilla(expresion, var, aproximados)
    if nuevos:
        ceros = tuple(sorted({p.texto(): p for p in (*ceros, *nuevos)}.values(),
                             key=lambda p: inequaciones_resolucion._coordenada_de(p)))
        aproximados = [r for r in aproximados
                       if all(abs(r - inequaciones_resolucion._coordenada_de(p)) > 1e-8 for p in nuevos)]
    completos = (ceros_conocidos or bool(nuevos)) and not aproximados
    if periodo is None and (nuevos or aproximados):
        hipotesis.append(
            f"la expresión no es periódica: los ceros se buscan en [{intervalo[0]:.6g}, "
            f"{intervalo[1]:.6g}) y fuera de ese intervalo puede haber más")
    if not completos:
        hipotesis.append(
            "la lista de ceros exactos NO está completa: "
            + (f"un barrido numérico de [{intervalo[0]:.6g}, {intervalo[1]:.6g}) "
               f"encuentra {len(aproximados)} cero(s) que no tienen forma exacta "
               "aquí, y se dan aproximados" if aproximados else
               "el motor no sabe escribir los ceros de esta expresión")
            + (" (y se repiten con el periodo)" if periodo is not None else ""))
    hipotesis.append(
        "las asíntotas verticales son las de los polos. Las horizontales y "
        "oblicuas salen del orden de crecimiento en el infinito, que se calcula "
        "por aritmética y no muestreando: un senoide da diez «límites» "
        "distintos en diez x grandes, así que muestrear sería inventar la "
        "recta. Lo que el motor de crecimiento no sabe clasificar, no lo dice")

    return Caracteristicas(
        expresion=expresion,
        periodo=periodo,
        amplitud=amplitud,
        frecuencia=1.0 / float(periodo) if periodo else None,
        fase=sinusoidal[1] if sinusoidal else None,
        ceros=ceros,
        dominio=conjunto,
        asintotas=_asintotas(expresion, var, discontinuidades),
        discontinuidades=discontinuidades,
        es_sinusoidal=sinusoidal is not None,
        huecos=huecos,
        hipotesis=tuple(hipotesis),
        ceros_completos=completos,
        ceros_aproximados=tuple(aproximados),
        intervalo_de_ceros=intervalo,
    )


# ---------------------------------------------------------------------------
# A*sin(Bx + C) + D: the four numbers that ARE the curve
# ---------------------------------------------------------------------------


def _nombre_de(atom: str) -> str:
    """The function name of a canonical atom: «sen(2*x)» → «sin»."""
    return atom.split("(", 1)[0] if "(" in atom else atom


def _es_constante(nodo: mx.Expr) -> bool:
    return not mx.variables(nodo)


def _escalar_por_delante(nodo: mx.Expr, nombre: str) -> bool:
    """Whether ``nodo`` is a plain constant times one ``nombre`` call.

    The walk stops AT the call and never enters its arguments, because the
    question is only about the scaffolding between the coefficient and the
    function. A blanket tree search gets it wrong in both directions: it rejects
    ``5·sen(x + π/3)`` over the bar inside the argument, and it accepts
    ``sen(x)/x`` because the division hides inside a single atom.
    """
    if isinstance(nodo, mx.Call):
        return nodo.name == nombre and len(nodo.args) == 1
    if isinstance(nodo, mx.Neg):
        return _escalar_por_delante(nodo.arg, nombre)
    if isinstance(nodo, (mx.Add, mx.Sub)):
        return (_escalar_por_delante(nodo.left, nombre)
                and _es_constante(nodo.right)) or \
               (_escalar_por_delante(nodo.right, nombre)
                and _es_constante(nodo.left))
    if isinstance(nodo, mx.Mul):
        izquierda = _escalar_por_delante(nodo.left, nombre)
        derecha = _escalar_por_delante(nodo.right, nombre)
        if izquierda and derecha:
            return False                    # sin(x)·cos(x): two of them
        return izquierda or derecha         # the other factor must be constant
    return False


def _es_lineal(argumento: mx.Expr, var: str) -> bool:
    """Whether the argument is ``B·x + C``, the only thing ``B`` and ``C`` allow.

    Asked of the poly and not of the text: ``sen(x²)`` and ``sen(2x)`` are both
    written with a parenthesis, and only the second of them is a frequency.
    """
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    if not mx.variables(argumento) <= {var}:
        return False
    try:
        q = P.as_poly(argumento)
    except Exception:
        return False
    return all(exponencia <= 1 for clave in q for _, exponencia in clave)


def _coeficiente_de(expresion: mx.Expr, nombre: str):
    """The constant factor in front of the call, or ``None`` when there is none."""
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    try:
        q = P.as_poly(expresion)
    except Exception:
        return None
    for clave, valor in q.items():
        for atom, exponencia in clave:
            if exponencia == 1 and P.is_atom(atom) \
                    and _nombre_de(P.atom_text(atom)) == nombre:
                return valor
    return None


def _forma_sinusoidal(expresion: mx.Expr,
                     var: str = "x") -> tuple[float, mx.Expr] | None:
    """``(amplitude, phase)`` when the expression is ONE sinusoid, else ``None``.

    The canonical form is ``A·sen(Bx + C) + D`` with ``A > 0``: one representation
    per curve instead of several. A negative coefficient is not a reason to
    refuse but a phase of π — ``-sen(x)`` is ``sen(x + π)`` — so it is folded in.

    ``sen(x) + cos(x)`` is one sinusoid, but only after a phase shift this module
    would have to search for. Guessing which shift is the search §5.5b warns
    against, so it is declined rather than half-solved.
    """
    nombres = sorted({nodo.name for nodo in mx._walk(expresion)
                      if isinstance(nodo, mx.Call) and len(nodo.args) == 1})
    trigonometricas = [n for n in nombres if n in ("sin", "cos")]
    if len(trigonometricas) != 1:
        # tan, sec, csc and cot are excluded on purpose: they are unbounded, so
        # calling one a sinusoid claims an amplitude that it does not have
        return None
    nombre = trigonometricas[0]
    if not _escalar_por_delante(expresion, nombre):
        return None
    coeficiente = _coeficiente_de(expresion, nombre)
    if not coeficiente:
        return None
    fase = _argumento_de(nombre, expresion, var)
    if not _es_lineal(fase, var):
        return None
    if coeficiente < 0:
        coeficiente = -coeficiente
        fase = mx.Add(fase, mx.PI)
    return (float(coeficiente), fase)
