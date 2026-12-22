# SPDX-License-Identifier: MIT
"""Busca qué error reproduce exactamente el número del alumno.

Se rehace el paso del motor con un solo cambio típico cada vez (otro logaritmo, dos datos
intercambiados, un factor que falta…). Una causa solo se afirma si, con ese cambio, sale su número.
No demuestra que el alumno hiciera eso: dice qué cambio lo explica; si varios lo explican, se dan
todos.
"""

from __future__ import annotations

import ast
import copy
import math
from dataclasses import dataclass
from typing import Any, Callable, Iterator

from academic_core.domain.circuits.physics import simbolos_nombres as simbolos
from academic_core.domain.circuits.physics.evaluacion_expresiones import evaluar

#: cambios que se prueban como mucho por paso
MAX_CAMBIOS = 600
#: parejas de cambios como mucho
MAX_PARES = 4000


@dataclass(frozen=True)
class Causa:
    que: str  # qué se hizo mal
    porque: str  # por qué es así
    senal: tuple[str, ...]  # qué trozos del texto del alumno conviene marcar


def formula_legible(expresion: str | ast.AST) -> str:
    """La expresión del motor como se escribiría a mano: ``1 − TC/TH``, ``n·R·TH·ln(x)``."""
    arbol = ast.parse(expresion, mode="eval").body if isinstance(expresion, str) else expresion

    def escribe(n: ast.AST, nivel: int = 0) -> str:
        if isinstance(n, ast.Name):
            return simbolos.texto(n.id)
        if isinstance(n, ast.Constant):
            return f"{n.value:g}" if isinstance(n.value, (int, float)) else str(n.value)
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return "−" + escribe(n.operand, 3)
        if isinstance(n, ast.BinOp):
            prec = {ast.Add: 1, ast.Sub: 1, ast.Mult: 2, ast.Div: 2, ast.Pow: 4}
            p = prec[type(n.op)] if type(n.op) in prec else 2
            signo = {ast.Add: " + ", ast.Sub: " − ", ast.Mult: "·", ast.Div: "/", ast.Pow: "^"}
            s = signo[type(n.op)] if type(n.op) in signo else " ? "
            derecha = p + 1 if isinstance(n.op, (ast.Sub, ast.Div)) else p
            t = escribe(n.left, p) + s + escribe(n.right, derecha)
            return f"({t})" if p < nivel else t
        if isinstance(n, ast.Call):
            nombre = ast.unparse(n.func).rsplit(".", 1)[-1]
            if nombre in ("radians", "degrees", "float") and len(n.args) == 1:
                return escribe(n.args[0], nivel)  # cambio de unidad o de tipo: no es parte de la fórmula
            if nombre in ("abs", "fabs") and len(n.args) == 1:
                return f"|{escribe(n.args[0])}|"
            if nombre in ("asin", "acos", "atan"):
                nombre = "arc" + nombre[1:]
            nombre = {"log": "ln", "log10": "log10", "sqrt": "√", "fabs": "abs"}[nombre] \
                if nombre in ("log", "log10", "sqrt", "fabs") else nombre
            return f"{nombre}({', '.join(escribe(a) for a in n.args)})"
        return ast.unparse(n)

    return escribe(arbol)


def _funcion(n: ast.AST) -> str:
    return ast.unparse(n.func).rsplit(".", 1)[-1] if isinstance(n, ast.Call) else ""


def _con_funcion(n: ast.Call, nombre: str) -> ast.Call:
    otro = copy.deepcopy(n)
    otro.func = ast.Attribute(value=ast.Name(id="math"), attr=nombre)
    return otro


_CAMBIOS_FUNCION = {
    "log": ("log10", "Has usado log10 (decimal) en lugar de ln (neperiano).",
            "ln es el logaritmo de base e; es el que sale al integrar 1/x.", ("log10", "log")),
    "log10": ("log", "Has usado ln (neperiano) en lugar de log10 (decimal).",
              "Esta relación está definida con el logaritmo de base 10.", ("ln",)),
    "sin": ("cos", "Has usado el coseno donde va el seno.",
            "Depende de respecto a qué dirección se mide el ángulo.", ("cos",)),
    "cos": ("sin", "Has usado el seno donde va el coseno.",
            "Depende de respecto a qué dirección se mide el ángulo.", ("sin",)),
}


def _en_un_nodo(n: ast.AST, datos: list[str]) -> Iterator[tuple[ast.AST, Causa]]:
    """Versiones equivocadas típicas de un nodo."""
    nombre = _funcion(n)
    if nombre in _CAMBIOS_FUNCION:
        otra, que, porque, senal = _CAMBIOS_FUNCION[nombre]
        yield _con_funcion(n, otra), Causa(que, porque, senal)
    if nombre == "radians" and len(n.args) == 1:
        yield n.args[0], Causa("Has metido el ángulo en grados sin pasarlo a radianes.",
                               "La función espera radianes (o la calculadora en modo grados).", ())
    if nombre == "sqrt" and len(n.args) == 1:
        yield n.args[0], Causa(f"Falta la raíz cuadrada de {formula_legible(n.args[0])}.",
                               "La magnitud va con raíz.", ())
    if isinstance(n, ast.Name) and n.id in datos:
        for otro in datos:
            if otro != n.id:
                yield ast.Name(id=otro), Causa(
                    f"Has puesto {simbolos.texto(otro)} donde va {simbolos.texto(n.id)}.",
                    "Los dos son datos distintos del enunciado.", (otro, simbolos.texto(otro)))
        if n.id.startswith("T"):
            yield (ast.BinOp(left=n, op=ast.Sub(), right=ast.Constant(value=273.15)),
                   Causa(f"Has usado {simbolos.texto(n.id)} en °C en lugar de en kelvin.",
                         "Estas relaciones piden temperatura absoluta.", ()))
    if not isinstance(n, ast.BinOp):
        return
    izq, der = formula_legible(n.left), formula_legible(n.right)
    if isinstance(n.op, ast.Div):
        yield (ast.BinOp(left=n.right, op=ast.Div(), right=n.left),
               Causa(f"El cociente está al revés: va {formula_legible(n)}.", "Numerador y denominador intercambiados.",
                     ()))
        yield n.left, Causa(f"Falta dividir entre {der}.", "Ese denominador forma parte de la fórmula.", ())
    if isinstance(n.op, ast.Mult):
        yield n.left, Causa(f"Falta el factor {der}.", "Ese factor forma parte de la fórmula.", ())
        yield n.right, Causa(f"Falta el factor {izq}.", "Ese factor forma parte de la fórmula.", ())
    if isinstance(n.op, (ast.Add, ast.Sub)):
        contrario = ast.Sub() if isinstance(n.op, ast.Add) else ast.Add()
        signo = "−" if isinstance(n.op, ast.Sub) else "+"
        yield (ast.BinOp(left=n.left, op=contrario, right=n.right),
               Causa(f"Signo cambiado entre {izq} y {der}: va «{signo}».", "Revisa el convenio de signos.", ()))
        yield n.left, Causa(f"Falta el término {der}.", "Ese término forma parte de la fórmula.", ())
        yield n.right, Causa(f"Falta el término {izq}.", "Ese término forma parte de la fórmula.", ())
    if isinstance(n.op, ast.Pow) and isinstance(n.right, ast.Constant) and isinstance(n.right.value, (int, float)):
        bueno = n.right.value
        for malo in (1, 2, 3, 0.5, -bueno):
            if malo != bueno:
                yield (ast.BinOp(left=n.left, op=ast.Pow(), right=ast.Constant(value=malo)),
                       Causa(f"Exponente equivocado en {izq}: va {bueno:g}, no {malo:g}.",
                             "Revisa cómo depende la magnitud de esa variable.", ()))


def _variantes(arbol: ast.AST, datos: list[str]) -> Iterator[tuple[ast.AST, Causa]]:
    for nuevo, causa in _en_un_nodo(arbol, datos):
        yield nuevo, causa
    for campo, valor in ast.iter_fields(arbol):
        hijos = valor if isinstance(valor, list) else [valor]
        for i, hijo in enumerate(hijos):
            if not isinstance(hijo, ast.expr) or campo == "func":
                continue
            for nuevo, causa in _variantes(hijo, datos):
                entero = copy.copy(arbol)
                if isinstance(valor, list):
                    lista = list(valor)
                    lista[i] = nuevo
                    setattr(entero, campo, lista)
                else:
                    setattr(entero, campo, nuevo)
                yield entero, causa


_FACTORES = ((2.0, "2"), (0.5, "1/2"), (math.pi, "π"), (1 / math.pi, "1/π"), (2 * math.pi, "2π"),
             (1 / (2 * math.pi), "1/(2π)"), (4 * math.pi, "4π"), (1 / (4 * math.pi), "1/(4π)"))


#: maneras típicas de meter mal un dato: (factor, clase)
_FACTORES_DATO = tuple((10.0 ** k, "unidades") for k in (3, -3, 2, -2, 4, -4, 6, -6, 9, -9, 12, -12, 1, -1)) + (
    (2.0, "doble"), (0.5, "mitad"), (60.0, "tiempo"), (1 / 60, "tiempo"), (3600.0, "tiempo"),
    (1 / 3600, "tiempo"), (math.pi / 180, "grados"), (180 / math.pi, "grados"), (2 * math.pi, "frecuencia"),
    (1 / (2 * math.pi), "frecuencia"))
_POTENCIAS_DATO = ((2.0, "al cuadrado"), (0.5, "con raíz"), (-1.0, "invertido"), (3.0, "al cubo"))


def _sustituido(arbol: ast.AST, nombre: str, nuevo: ast.AST) -> ast.AST:
    class Cambia(ast.NodeTransformer):
        def visit_Name(self, n):
            # el nombre de una variable de bucle no se toca
            return copy.deepcopy(nuevo) if n.id == nombre and not isinstance(n.ctx, ast.Store) else n

    return Cambia().visit(copy.deepcopy(arbol))


def _texto_factor(factor: float) -> str:
    for base, escrito in ((math.pi / 180, "π/180"), (180 / math.pi, "180/π"), (2 * math.pi, "2π"),
                          (1 / (2 * math.pi), "1/(2π)"), (1 / 60, "1/60"), (1 / 3600, "1/3600")):
        if math.isclose(factor, base):
            return escrito
    return f"{factor:g}".replace(".", ",")


_CONSEJO = {"unidades": "Revisa las unidades de ese dato (prefijo sin convertir).",
            "doble": "Revisa si es radio o diámetro, ida o ida y vuelta.",
            "mitad": "Revisa si es radio o diámetro, ida o ida y vuelta.",
            "tiempo": "Revisa las unidades de tiempo (s, min, h).",
            "grados": "Revisa si el ángulo va en grados o en radianes.",
            "frecuencia": "No confundas la frecuencia f con la pulsación ω = 2πf."}


def por_dato(expresion: str, ambito: dict[str, Any], cuadra: Callable[[float], bool],
             confirma: Callable[[ast.AST], bool] | None = None) -> list[Causa]:
    """Qué dato concreto, mal metido, da su número. Si valen varios, se nombran todos."""
    arbol = ast.parse(expresion, mode="eval").body
    nombres = sorted({n.id for n in ast.walk(arbol) if isinstance(n, ast.Name) and not simbolos.es_constante(n.id)
                      and isinstance(ambito.get(n.id), (int, float)) and not isinstance(ambito.get(n.id), bool)})
    cambios = [(f"multiplicado por {_texto_factor(f)}", clase,
                lambda x, f=f: ast.BinOp(left=x, op=ast.Mult(), right=ast.Constant(value=f)))
               for f, clase in _FACTORES_DATO]
    cambios += [(texto, "", lambda x, e=e: ast.BinOp(left=x, op=ast.Pow(), right=ast.Constant(value=e)))
                for e, texto in _POTENCIAS_DATO]
    if confirma is None:  # sin su fórmula, solo los despistes corrientes: el resto acierta por azar
        corrientes = {f"multiplicado por {_texto_factor(f)}" for f, clase in _FACTORES_DATO
                      if clase != "unidades" or f in (1e3, 1e-3, 1e2, 1e-2)} | {"al cuadrado", "con raíz"}
        cambios = [c for c in cambios if c[0] in corrientes]
    grados = _celsius_por_kelvin(arbol, nombres, ambito, cuadra, confirma)
    if grados:
        return [grados]
    for como, clase, cambio in cambios:
        validos = []
        for nombre in nombres:
            nuevo = _sustituido(arbol, nombre, cambio(ast.Name(id=nombre)))
            valor = _valor(nuevo, ambito)
            if valor is not None and cuadra(valor) and (confirma is None or confirma(nuevo)):
                validos.append(nombre)
        if validos:
            escritos = [simbolos.texto(n) for n in validos]
            consejo = _CONSEJO[clase] if clase else "Revisa cómo entra ese dato en la fórmula."
            if len(escritos) == 1:
                que = f"Tu número sale si {escritos[0]} entra {como}."
            else:
                que = (f"Tu número sale si uno de estos datos entra {como}: "
                       f"{', '.join(escritos[:-1])} o {escritos[-1]}.")
            return [Causa(que, consejo, tuple(validos) + tuple(escritos))]
    return []


def _celsius_por_kelvin(arbol, nombres, ambito, cuadra, confirma) -> Causa | None:
    """Las temperaturas metidas en °C (o sumando 273,15 dos veces): una sola o todas a la vez."""
    temperaturas = [n for n in nombres if n.startswith("T") and n[1:2] in ("", "_", "H", "C", "1", "2", "i", "f")]
    if not temperaturas:
        return None
    grupos = [temperaturas] + ([[n] for n in temperaturas] if len(temperaturas) > 1 else [])
    for desfase, como in ((-273.15, "en °C y hace falta en kelvin"), (-273.0, "en °C y hace falta en kelvin"),
                          (273.15, "con 273,15 sumado de más")):
        for grupo in grupos:
            nuevo = arbol
            for nombre in grupo:
                nuevo = _sustituido(nuevo, nombre, ast.BinOp(left=ast.Name(id=nombre), op=ast.Add(),
                                                             right=ast.Constant(value=desfase)))
            valor = _valor(nuevo, ambito)
            if valor is not None and cuadra(valor) and (confirma is None or confirma(nuevo)):
                escritos = [simbolos.texto(n) for n in grupo]
                return Causa(f"Tu número sale si {' y '.join(escritos)} {'entran' if len(grupo) > 1 else 'entra'} "
                             f"{como}.", "Las fórmulas de gases y máquinas térmicas piden temperatura absoluta.",
                             tuple(grupo) + tuple(escritos))
    return None


def _valor(nodo: ast.AST, ambito: dict[str, Any]) -> float | None:
    try:
        valor = float(evaluar(ast.unparse(ast.fix_missing_locations(nodo)), ambito))
    except (ArithmeticError, ValueError, TypeError, NameError, KeyError, IndexError, AttributeError, SyntaxError):
        return None
    return valor if math.isfinite(valor) else None


def dos_errores(expresion: str, ambito: dict[str, Any], datos: list[str], cuadra: Callable[[float], bool],
                confirma: Callable[[ast.AST], bool]) -> tuple[Causa, Causa] | None:
    """Dos cambios a la vez. Solo con la fórmula escrita delante (``confirma``): por el número solo,
    dos cambios coinciden por casualidad demasiadas veces."""
    arbol = ast.parse(expresion, mode="eval").body
    probados = 0
    for primero, causa in _variantes(arbol, datos):
        for segundo, otra in _variantes(primero, datos):
            probados += 1
            if probados > MAX_PARES:
                return None
            if otra.que == causa.que:
                continue
            valor = _valor(segundo, ambito)
            if valor is not None and cuadra(valor) and confirma(segundo):
                return causa, otra
    return None


def buscar(expresion: str, ambito: dict[str, Any], datos: list[str], esperado: float,
           cuadra: Callable[[float], bool], confirma: Callable[[ast.AST], bool] | None = None) -> list[Causa]:
    """Causas cuyo cambio reproduce el número del alumno (``cuadra``) y, si escribió la fórmula,
    también su fórmula (``confirma``)."""
    halladas: dict[str, Causa] = {}
    try:
        arbol = ast.parse(expresion, mode="eval").body
    except SyntaxError:
        return []  # hay pasos cuyo código no es una sola expresión
    for n, (nuevo, causa) in enumerate(_variantes(arbol, datos)):
        if n >= MAX_CAMBIOS:
            break
        if causa.que in halladas:
            continue
        valor = _valor(nuevo, ambito)
        if valor is not None and cuadra(valor) and (confirma is None or confirma(nuevo)):
            halladas[causa.que] = causa
    if not halladas:
        halladas = {c.que: c for c in por_dato(expresion, ambito, cuadra, confirma)}
    if not halladas and esperado:
        for factor, escrito in _FACTORES:
            if cuadra(esperado * factor):
                halladas[escrito] = Causa(f"Tu resultado es el correcto multiplicado por {escrito}.",
                                          "Revisa las constantes y factores numéricos de la fórmula.", ())
                break
    if not halladas and esperado:
        for k in range(-12, 13):
            if k and cuadra(esperado * 10.0 ** k):
                halladas["10"] = Causa(f"Tu resultado está multiplicado por 10^{k}.",
                                       "Suele ser un prefijo o una conversión de unidades (cm, mm, µ, k…).", ())
                break
    return list(halladas.values())
