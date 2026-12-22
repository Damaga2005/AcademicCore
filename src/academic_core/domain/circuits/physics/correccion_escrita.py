# SPDX-License-Identifier: MIT
"""Corrige la resolución que escribe el alumno, línea a línea y sobre su propio texto.

La referencia son los pasos que ejecuta el motor. Cada línea queda como correcta, mal (con la causa
si se puede reproducir), arrastre de un error anterior o no evaluada; nunca se adivina.
"""

from __future__ import annotations

import ast
import math
from dataclasses import dataclass
from typing import Any

from academic_core.domain.circuits.physics import correccion_causas as causas
from academic_core.domain.circuits.physics import correccion_lectura as lectura
from academic_core.domain.circuits.physics import simbolos_nombres as simbolos
from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.contrato import error
from academic_core.domain.circuits.physics.corrector_procedimiento import _evaluar, _referencia
from academic_core.domain.circuits.physics.evaluacion_expresiones import evaluar

#: líneas como mucho en una resolución
MAX_LINEAS = 60
#: diferencia relativa que se atribuye a redondeo
REDONDEO = 0.02

BIEN, MAL, ARRASTRE, SIN_EVALUAR = "✓", "✗", "~", "?"


@dataclass(frozen=True)
class LineaCorregida:
    original: str
    marca: str
    comentario: str
    tramo: tuple[int, int] | None = None  # trozo de ``original`` que se señala


@dataclass(frozen=True)
class CorreccionEscrita:
    lineas: tuple[LineaCorregida, ...]
    veredicto: str  # correcto, parcial, incorrecto, sin evaluar
    primer_error: int | None  # número de línea, desde 1
    faltan: tuple[str, ...]
    resumen: str

    def texto(self) -> str:
        salida = [f"{n}. {li.marca} {li.original}" + (f"\n      {li.comentario}" if li.comentario else "")
                  for n, li in enumerate(self.lineas, 1)]
        return "\n".join([*salida, "", f"Veredicto: {self.veredicto}", self.resumen])


def _numero(x: float) -> str:
    return f"{x:.5g}".replace(".", ",")


def _cuadra(a: float, b: float, tol: float) -> bool:
    return math.isclose(a, b, rel_tol=tol, abs_tol=1e-12 if b == 0.0 else 0.0)


def _nombres_de(interno: str) -> set[str]:
    """Las formas de escribir un nombre del motor."""
    return {lectura.normalizar_nombre(interno), lectura.normalizar_nombre(simbolos.texto(interno)),
            lectura.normalizar_nombre(simbolos.texto(interno, abreviar=False))}


def _buscar_nombre(escrito: str, candidatos: list[str]) -> list[str]:
    """Candidatos que se escriben así; si ninguno, sin mayúsculas o por su primera palabra."""
    for criterio in (lambda c: escrito in _nombres_de(c),
                     lambda c: escrito.lower() in {x.lower() for x in _nombres_de(c)},
                     lambda c: escrito == lectura.normalizar_nombre(c.split("_")[0])):
        hallados = [c for c in candidatos if criterio(c)]
        if hallados:
            return hallados
    return []


def _senalar(original: str, trozos: tuple[str, ...]) -> tuple[int, int] | None:
    for trozo in trozos:
        i = original.find(trozo)
        if i >= 0:
            return i, i + len(trozo)
    i, j = original.find("="), original.rfind("=")
    if i < 0:
        return None
    fin = j if j > i else len(original)
    return i + 1, fin


def _valor_escrito(expresion: str, variables: dict[str, str], valores: dict[str, float]) -> float | None:
    """El valor de lo que escribió el alumno; ``None`` si no se entiende."""
    partes = lectura.piezas(expresion)
    if not partes:
        return None
    try:
        return float(_evaluar(lectura.a_python(partes, variables), valores))
    except (KeyError, SyntaxError, ValueError, ArithmeticError, TypeError, RecursionError):
        return None


class _Contexto:
    """Lo que se conoce en cada momento: datos, constantes y lo que el alumno ya obtuvo."""

    def __init__(self, referencia: list[dict[str, Any]], entrada: dict[str, Any]):
        self.referencia = referencia
        self.internos: dict[str, float] = {}
        for p in referencia:
            for k, v in p["antes"].items():
                if isinstance(v, (int, float)) and not isinstance(v, bool) and k.isidentifier():
                    self.internos.setdefault(k, float(v))
        for k, v in entrada.items():
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                self.internos.setdefault(k, float(v))
        self.propios: dict[str, float] = {}

    def variables(self, partes: list[str], con_propios: bool) -> tuple[dict[str, str], dict[str, float]]:
        """(nombre escrito → identificador, identificador → valor) para las piezas de una expresión."""
        conocidos = {**self.internos, **self.propios} if con_propios else self.internos
        variables, valores = {}, {}
        for i, pieza in enumerate(sorted({p for p in partes if p[0].isalpha()})):
            hallados = _buscar_nombre(lectura.normalizar_nombre(pieza), list(conocidos))
            if not hallados:
                continue
            variables[pieza] = f"v_{i}"
            valores[f"v_{i}"] = conocidos[hallados[0]]
        return variables, valores

    def evaluar_texto(self, expresion: str, con_propios: bool = True) -> float | None:
        """Lo escrito, con sus valores anteriores o (``con_propios=False``) con los correctos."""
        partes = lectura.piezas(expresion)
        if not partes:
            return None
        variables, valores = self.variables(partes, con_propios)
        return _valor_escrito(expresion, variables, valores)

    def confirmador(self, expresion: str, ambito: dict[str, Any]):
        """¿Una fórmula dada es la que escribió? Se comparan cambiando los datos que él nombra."""
        partes = lectura.piezas(expresion)
        if not partes:
            return None
        variables, valores = self.variables(partes, True)
        nombres = {}
        for pieza, identificador in variables.items():
            nombres[identificador] = _buscar_nombre(lectura.normalizar_nombre(pieza),
                                                    list({**self.internos, **self.propios}))[0]
        if not nombres or _valor_escrito(expresion, variables, valores) is None:
            return None  # solo números: no hay nada que variar

        def confirma(nodo) -> bool:
            for prueba in (1.17, 0.83, 1.41):
                suyos, otros = dict(valores), dict(ambito)
                for k, (identificador, interno) in enumerate(sorted(nombres.items())):
                    nuevo = valores[identificador] * (prueba + 0.07 * k)
                    suyos[identificador] = otros[interno] = nuevo
                escrito = _valor_escrito(expresion, variables, suyos)
                try:
                    del_motor = float(evaluar(ast.unparse(ast.fix_missing_locations(nodo)), otros))
                except (ArithmeticError, ValueError, TypeError, NameError, KeyError, IndexError, AttributeError):
                    return False
                if escrito is None or not _cuadra(del_motor, escrito, 1e-3):
                    return False
            return True

        return confirma

    def referencia_con(self, paso: dict[str, Any], con_propios: bool) -> float | None:
        ambito = {**paso["ambito"], **{k: v for k, v in paso["antes"].items() if k.isidentifier()}}
        if con_propios:
            usados = {k: v for k, v in self.propios.items() if k in paso["antes"]}
            if not usados:
                return None
            ambito.update(usados)
        try:
            return float(evaluar(paso["expresion"], ambito))
        except (ArithmeticError, ValueError, TypeError, NameError, KeyError, IndexError, AttributeError):
            return None


def _explicar(ctx: _Contexto, paso: dict[str, Any], leida: lectura.LineaLeida, alumno: float,
              tol: float) -> LineaCorregida:
    """Una línea cuyo número no coincide: por qué."""
    esperado = paso["valor"]
    correcto = f"Sale {_numero(esperado)}."
    formula = f" Fórmula: {causas.formula_legible(paso['expresion'])}."

    def cuadra(x: float) -> bool:
        return _cuadra(x, alumno, 2e-3)

    arrastrado = ctx.referencia_con(paso, con_propios=True)
    if arrastrado is not None and cuadra(arrastrado):
        return LineaCorregida(leida.original, ARRASTRE, "Bien operado, pero arrastra un valor anterior erróneo. "
                              f"Con los valores correctos: {_numero(esperado)}.")
    propio = correcta = None
    for expresion in leida.expresiones:
        propio = ctx.evaluar_texto(expresion)
        if propio is not None:
            correcta = ctx.evaluar_texto(expresion, con_propios=False)
            break
    # su fórmula, con los valores buenos, da el resultado (el signo depende del convenio)
    if (propio is not None and correcta is not None and _cuadra(alumno, propio, REDONDEO)
            and _cuadra(abs(correcta), abs(esperado), tol) and not _cuadra(propio, correcta, tol)):
        return LineaCorregida(leida.original, ARRASTRE, "Bien planteado, pero arrastra un valor anterior erróneo. "
                              f"Con los valores correctos: {_numero(correcta)}.")
    if propio is not None and leida.valor is not None and not _cuadra(alumno, propio, REDONDEO):
        bien = " Tu planteamiento es correcto." if _cuadra(propio, esperado, tol) else ""
        return LineaCorregida(leida.original, MAL, f"Error de cálculo: lo que has escrito da {_numero(propio)}, "
                              f"no {_numero(alumno)}.{bien} {correcto}", _senalar(leida.original, (
                                  leida.original.rsplit("=", 1)[-1].strip(),)))
    if _cuadra(alumno, -esperado, max(tol, 1e-9)):
        return LineaCorregida(leida.original, MAL, f"El signo está cambiado. {correcto}{formula}",
                              _senalar(leida.original, ()))
    # los datos del problema (también los que este paso no usa: se pueden haber puesto por error)
    resultados = {p["nombre"].split("#")[0] for p in ctx.referencia}
    datos = [k for k in ctx.internos if k not in resultados and not simbolos.es_constante(k)]
    ambito = {**paso["ambito"], **ctx.internos,
              **{k: v for k, v in paso["antes"].items() if k.isidentifier()}}
    confirma = None
    for expresion in leida.expresiones:
        confirma = ctx.confirmador(expresion, ambito)
        if confirma is not None:
            break
    halladas = causas.buscar(paso["expresion"], ambito, datos, esperado, cuadra, confirma)
    if halladas:
        inicio = "" if confirma is not None or halladas[0].que.startswith("Tu resultado") else "Tu número sale así: "
        if len(halladas) == 1:
            comentario = f"{inicio}{halladas[0].que} {halladas[0].porque} {correcto}"
        else:
            comentario = ("Tu número lo explican varios errores: "
                          + " O bien: ".join(c.que for c in halladas[:3]) + f" {correcto}{formula}")
        return LineaCorregida(leida.original, MAL, comentario, _senalar(leida.original, halladas[0].senal))
    if confirma is not None:
        pareja = causas.dos_errores(paso["expresion"], ambito, datos, cuadra, confirma)
        if pareja:
            return LineaCorregida(leida.original, MAL, f"Hay dos errores. 1) {pareja[0].que} 2) {pareja[1].que} "
                                  f"{correcto}{formula}", _senalar(leida.original, ()))
    return LineaCorregida(leida.original, MAL, f"No coincide y no sé decir qué error da ese número. {correcto}"
                          f"{formula}", _senalar(leida.original, ()))


def corregir_texto(operacion: str, entrada: dict[str, Any], texto: str,
                   tolerancia_relativa: float = 1e-3) -> CorreccionEscrita:
    tol = float(tolerancia_relativa)
    if not 0.0 < tol < 1.0:
        raise error("BAD_INPUT", "la tolerancia relativa debe estar entre 0 y 1")
    escritas = [li for li in str(texto).splitlines() if li.strip()]
    if not escritas:
        raise error("BAD_INPUT", "no hay nada escrito que corregir")
    if len(escritas) > MAX_LINEAS:
        raise error("BAD_INPUT", f"como mucho {MAX_LINEAS} líneas")
    resultado = calcular({"operacion": operacion, "entrada": entrada})
    referencia = _referencia(operacion, entrada)
    ctx = _Contexto(referencia, dict(resultado.entrada))
    por_nombre = {p["nombre"]: p for p in referencia}
    lineas: list[LineaCorregida] = []
    vistos: list[float] = []
    for escrita in escritas:
        leida = lectura.leer_linea(escrita)
        if leida is None:
            lineas.append(LineaCorregida(escrita.strip(), SIN_EVALUAR,
                                         "No la evalúo: escribe una igualdad «magnitud = … = número»."))
            continue
        alumno = leida.valor
        if alumno is None:
            alumno = ctx.evaluar_texto(leida.expresiones[-1])
        if alumno is None:
            lineas.append(LineaCorregida(leida.original, SIN_EVALUAR, "No entiendo lo escrito: no la evalúo."))
            continue
        candidatos = _buscar_nombre(leida.nombre, list(por_nombre))
        if not candidatos:
            datos = _buscar_nombre(leida.nombre, list(ctx.internos))
            if datos and _cuadra(alumno, ctx.internos[datos[0]], tol):
                lineas.append(LineaCorregida(leida.original, BIEN, ""))
            elif datos:
                lineas.append(LineaCorregida(leida.original, MAL, "No coincide con el dato del enunciado: "
                                             f"es {_numero(ctx.internos[datos[0]])}.", _senalar(leida.original, ())))
            else:
                lineas.append(LineaCorregida(leida.original, SIN_EVALUAR,
                                             "No sé a qué magnitud de este problema corresponde."))
            continue
        exactos = [c for c in candidatos if _cuadra(alumno, por_nombre[c]["valor"], REDONDEO)]
        paso = por_nombre[(exactos or candidatos)[0]]
        vistos.append(paso["valor"])
        nota = ""
        if len(candidatos) > 1:
            nota = f"La leo como {simbolos.texto(paso['nombre'].split('#')[0])}. "
        pedidos = [float(v) for v in resultado.valores.values()
                   if isinstance(v, (int, float)) and not isinstance(v, bool)]
        if _cuadra(alumno, -paso["valor"], tol) and any(_cuadra(alumno, v, tol) for v in pedidos):
            corregida = LineaCorregida(leida.original, BIEN, nota.strip())
        elif _cuadra(alumno, paso["valor"], tol):
            corregida = LineaCorregida(leida.original, BIEN, nota.strip())
        elif _cuadra(alumno, paso["valor"], REDONDEO):
            corregida = LineaCorregida(leida.original, BIEN, nota + "Bien, con algo de redondeo: exacto "
                                       f"{_numero(paso['valor'])}.")
        else:
            corregida = _explicar(ctx, paso, leida, alumno, tol)
            if nota:
                corregida = LineaCorregida(corregida.original, corregida.marca, nota + corregida.comentario,
                                           corregida.tramo)
        ctx.propios[paso["nombre"]] = alumno
        lineas.append(corregida)
    return _cerrar(lineas, referencia, resultado.valores, vistos)


def _cerrar(lineas: list[LineaCorregida], referencia: list[dict[str, Any]], valores: dict[str, Any],
            vistos: list[float]) -> CorreccionEscrita:
    pedidos = [abs(float(v)) for v in valores.values() if isinstance(v, (int, float)) and not isinstance(v, bool)]
    cubiertos = [abs(v) for v in vistos]
    faltan: list[str] = []
    for p in referencia:
        v = abs(p["valor"])
        if (p["comprueba"] or v == 0.0 or not any(_cuadra(v, x, 1e-9) for x in pedidos)
                or any(_cuadra(v, x, 1e-9) for x in cubiertos)):
            continue
        cubiertos.append(v)
        faltan.append(simbolos.texto(p["nombre"].split("#")[0]))
    cuenta = {m: sum(li.marca == m for li in lineas) for m in (BIEN, MAL, ARRASTRE, SIN_EVALUAR)}
    primer = next((n for n, li in enumerate(lineas, 1) if li.marca == MAL), None)
    if not cuenta[BIEN] + cuenta[MAL] + cuenta[ARRASTRE]:
        veredicto = "sin evaluar"
    elif cuenta[MAL] + cuenta[ARRASTRE] == 0 and not faltan and not cuenta[SIN_EVALUAR]:
        veredicto = "correcto"
    elif cuenta[BIEN] or cuenta[ARRASTRE]:
        veredicto = "parcial"
    else:
        veredicto = "incorrecto"
    partes = [f"{cuenta[BIEN]} bien, {cuenta[MAL]} mal, {cuenta[ARRASTRE]} arrastradas, "
              f"{cuenta[SIN_EVALUAR]} sin evaluar."]
    if primer:
        partes.append(f"El primer error tuyo está en la línea {primer}.")
    if faltan:
        partes.append("Te falta: " + ", ".join(faltan) + ".")
    return CorreccionEscrita(tuple(lineas), veredicto, primer, tuple(faltan), " ".join(partes))


def plantilla_texto(operacion: str, entrada: dict[str, Any]) -> str:
    """Una línea «magnitud = » por cada cosa que pide el problema, para rellenarla."""
    resultado = calcular({"operacion": operacion, "entrada": entrada})
    referencia = _referencia(operacion, entrada)
    return "\n".join(f"{nombre} = " for nombre in _cerrar([], referencia, resultado.valores, []).faltan)
