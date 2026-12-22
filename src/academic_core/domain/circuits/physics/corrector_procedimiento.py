# SPDX-License-Identifier: MIT
"""Corrección de un desarrollo paso a paso contra los pasos que ejecuta el motor.

Contrato de entrada: una lista de pasos ``{"nombre": "n_val", "valor": 0.99, "expresion": "p*V/(R*T)"}``
(``expresion`` es opcional). ``nombre`` es el de la plantilla de la operación. No interpreta texto
libre ni juzga razonamientos en prosa: solo magnitudes, expresiones aritméticas y sus valores.
"""

from __future__ import annotations

import ast
import math
from dataclasses import dataclass
from typing import Any

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.physics.evaluacion_expresiones import evaluar
from academic_core.domain.circuits.physics import sustituciones
from academic_core.domain.circuits.physics.calculadoras import OPERACIONES, calcular
from academic_core.domain.circuits.physics.contrato import error, normalizar_entradas

_FACTORES = (2.0, 0.5, math.pi, 1 / math.pi, 2 * math.pi, 1 / (2 * math.pi), 10.0, 0.1, 100.0, 0.01,
             1000.0, 0.001, 3.6, 1 / 3.6)
_FUNCIONES = {n: getattr(math, n) for n in
              ("sqrt", "sin", "cos", "tan", "asin", "acos", "atan", "atan2", "exp", "log", "log10",
               "radians", "degrees", "hypot")}
_FUNCIONES["abs"] = abs


@dataclass(frozen=True)
class PasoCorregido:
    nombre: str
    categoria: str  # correcto, redondeo, arrastre, signo, factor, orden_de_magnitud, aritmetico, valor, desconocido
    mensaje: str
    esperado: float | None = None
    alumno: float | None = None


@dataclass(frozen=True)
class CorreccionProcedimiento:
    veredicto: str  # correcto, parcial, incorrecto
    pasos: tuple[PasoCorregido, ...]
    primer_error: str
    omitidos: tuple[str, ...]

    def texto(self) -> str:
        lineas = [f"Veredicto: {self.veredicto}"]
        if self.primer_error:
            lineas.append(f"Primer error propio: «{self.primer_error}»")
        lineas += [f"- {p.nombre}: {p.categoria}. {p.mensaje}" for p in self.pasos]
        if self.omitidos:
            lineas.append("Pasos no escritos: " + ", ".join(self.omitidos))
        return "\n".join(lineas)


def _referencia(operacion: str, entrada: dict[str, Any]) -> list[dict[str, Any]]:
    if operacion not in OPERACIONES:
        raise error("BAD_INPUT", f"operación desconocida: {operacion!r}")
    res = calcular({"operacion": operacion, "entrada": entrada})  # valida los datos
    pasos = sustituciones.pasos(OPERACIONES[operacion], normalizar_entradas(dict(res.entrada)), Trace())
    # los de dentro de un bucle no son una magnitud del problema (solo la primera vuelta)
    utiles, veces = [], {}
    for p in pasos:
        if p["parcial"] or not isinstance(p["valor"], float) or not math.isfinite(p["valor"]):
            continue
        veces[p["nombre"]] = (veces[p["nombre"]] if p["nombre"] in veces else 0) + 1
        repetido = veces[p["nombre"]]
        utiles.append({**p, "nombre": p["nombre"] if repetido == 1 else f"{p['nombre']}#{repetido}"})
    return utiles


def plantilla(operacion: str, entrada: dict[str, Any]) -> list[dict[str, Any]]:
    """Pasos a rellenar (nombre y expresión de referencia ocultos salvo el nombre)."""
    return [{"nombre": p["nombre"], "valor": None} for p in _referencia(operacion, entrada)]


def _evaluar(expresion: str, nombres: dict[str, float]) -> float:
    """Aritmética segura: números, nombres conocidos, + − × ÷ ^ y funciones de ``math``."""
    def rec(n: ast.AST) -> float:
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            return float(n.value)
        if isinstance(n, ast.Name) and n.id == "pi":
            return math.pi
        if isinstance(n, ast.Name) and n.id in nombres:
            return float(nombres[n.id])
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            return -rec(n.operand) if isinstance(n.op, ast.USub) else rec(n.operand)
        if isinstance(n, ast.BinOp):
            a, b = rec(n.left), rec(n.right)
            if isinstance(n.op, ast.Add):
                return a + b
            if isinstance(n.op, ast.Sub):
                return a - b
            if isinstance(n.op, ast.Mult):
                return a * b
            if isinstance(n.op, ast.Div):
                return a / b
            if isinstance(n.op, ast.Pow):
                return math.pow(a, b)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUNCIONES and not n.keywords:
            return float(_FUNCIONES[n.func.id](*[rec(a) for a in n.args]))
        raise ValueError("expresión no admitida")

    if len(expresion) > 300:
        raise ValueError("expresión demasiado larga")
    return rec(ast.parse(expresion.replace("^", "**"), mode="eval").body)


def _cuadra(a: float, b: float, tol: float) -> bool:
    return math.isclose(a, b, rel_tol=tol, abs_tol=0.0) or (b == 0.0 and abs(a) <= tol)


def _con_valores_del_alumno(paso: dict[str, Any], propios: dict[str, float]) -> float | None:
    """El paso de referencia evaluado con lo que el alumno obtuvo antes (para detectar arrastre)."""
    ambito = {**paso["ambito"], **{k: v for k, v in paso["antes"].items() if k.isidentifier()}}
    usados = [k for k in propios if k in paso["antes"]]
    if not usados:
        return None
    ambito.update({k: propios[k] for k in usados})
    try:
        return float(evaluar(paso["expresion"], ambito))
    except (ArithmeticError, ValueError, TypeError, NameError, KeyError, IndexError, AttributeError):
        return None


def _clasificar(alumno: float, esperado: float, tol: float) -> tuple[str, str]:
    if _cuadra(alumno, esperado, tol):
        return "correcto", "Coincide."
    if _cuadra(alumno, esperado, 0.02):
        return "redondeo", "Se aparta menos del 2 %: redondeo intermedio o constante con menos cifras."
    if _cuadra(alumno, -esperado, max(tol, 1e-9)):
        return "signo", "Signo cambiado."
    if esperado and alumno:
        razon = abs(alumno / esperado)
        for f in _FACTORES:
            if math.isclose(razon, f, rel_tol=0.005):
                return "factor", f"Difiere en un factor {f:.4g}: revisa constantes, 2π o unidades."
        if abs(math.log10(razon)) >= 2:
            return "orden_de_magnitud", "Difiere en dos órdenes de magnitud o más: revisa prefijos y unidades."
    return "valor", "El valor no coincide: revisa la fórmula de este paso."


def corregir_procedimiento(operacion: str, entrada: dict[str, Any], respuesta: list[dict[str, Any]],
                           tolerancia_relativa: float = 1e-3) -> CorreccionProcedimiento:
    tol = float(tolerancia_relativa)
    if not 0.0 < tol < 1.0:
        raise error("BAD_INPUT", "la tolerancia relativa debe estar entre 0 y 1")
    if not isinstance(respuesta, list) or not all(isinstance(p, dict) for p in respuesta):
        raise error("BAD_INPUT", "la respuesta es una lista de pasos {nombre, valor, expresion}")
    referencia = _referencia(operacion, entrada)
    por_nombre = {p["nombre"]: p for p in referencia}
    conocidos: dict[str, float] = {}
    for p in referencia:
        for k, v in p["antes"].items():
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                conocidos.setdefault(k, float(v))
    propios: dict[str, float] = {}
    corregidos: list[PasoCorregido] = []
    primer = ""
    for dado in respuesta:
        nombre = str(dado["nombre"]) if "nombre" in dado else ""
        if nombre not in por_nombre:
            corregidos.append(PasoCorregido(nombre, "desconocido", "Ese paso no está en la referencia: no se evalúa."))
            continue
        try:
            alumno = float(dado["valor"])
        except (KeyError, TypeError, ValueError):
            corregidos.append(PasoCorregido(nombre, "desconocido", "Falta el valor numérico."))
            continue
        ref = por_nombre[nombre]
        categoria, mensaje = _clasificar(alumno, ref["valor"], tol)
        if categoria not in ("correcto", "redondeo"):
            arrastrado = _con_valores_del_alumno(ref, propios)
            if arrastrado is not None and _cuadra(alumno, arrastrado, tol):
                categoria, mensaje = "arrastre", "Bien operado con un valor anterior erróneo."
            elif "expresion" in dado and dado["expresion"]:
                try:
                    propia = _evaluar(str(dado["expresion"]), {**conocidos, **propios})
                except (SyntaxError, ValueError, ArithmeticError, TypeError, RecursionError):
                    mensaje += " La expresión escrita no se puede evaluar."
                else:
                    if not _cuadra(alumno, propia, max(tol, 0.02)):
                        categoria = "aritmetico"
                        mensaje = f"Su expresión da {propia:.6g}, no {alumno:.6g}: error de cálculo."
                    else:
                        mensaje += " La cuenta cuadra con su expresión: el error está en el planteamiento."
            if categoria != "arrastre" and not primer:
                primer = nombre
        propios[nombre] = alumno
        corregidos.append(PasoCorregido(nombre, categoria, mensaje, ref["valor"], alumno))
    evaluados = [p for p in corregidos if p.esperado is not None]
    omitidos = tuple(n for n in por_nombre if n not in propios)
    bien = [p for p in evaluados if p.categoria in ("correcto", "redondeo")]
    if evaluados and len(bien) == len(evaluados) and not omitidos:
        veredicto = "correcto"
    elif bien or any(p.categoria == "arrastre" for p in evaluados):
        veredicto = "parcial"
    else:
        veredicto = "incorrecto"
    return CorreccionProcedimiento(veredicto, tuple(corregidos), primer, omitidos)
