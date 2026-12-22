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
from academic_core.domain.circuits.physics import correccion_sustitucion as sustitucion
from academic_core.domain.circuits.physics import correccion_unidades as unidades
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

    def datos(self) -> dict[str, float]:
        """Lo que da el enunciado: ni resultados del motor ni constantes del código."""
        resultados = {p["nombre"].split("#")[0] for p in self.referencia}
        return {k: v for k, v in self.internos.items() if k not in resultados and not simbolos.es_constante(k)}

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
                except (ArithmeticError, ValueError, TypeError, NameError, KeyError, IndexError, AttributeError, SyntaxError):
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
        except (ArithmeticError, ValueError, TypeError, NameError, KeyError, IndexError, AttributeError, SyntaxError):
            return None


def _sustitucion(ctx: _Contexto, leida: lectura.LineaLeida, alumno: float,
                 esperado: float) -> LineaCorregida | None:
    """La última expresión escrita con números: ¿cuál de ellos está mal?"""
    for expresion in reversed(leida.expresiones):
        suyo = ctx.evaluar_texto(expresion)
        if suyo is None or not _cuadra(suyo, alumno, REDONDEO):
            continue

        def evalua(partes: list[str]) -> float | None:
            variables, valores = ctx.variables(partes, False)
            try:
                return float(_evaluar(lectura.a_python(partes, variables), valores))
            except (KeyError, SyntaxError, ValueError, ArithmeticError, TypeError, RecursionError):
                return None

        hallado = sustitucion.numero_mal_puesto(expresion, ctx.datos(), evalua,
                                                lambda x: _cuadra(x, esperado, REDONDEO))
        if hallado:
            return LineaCorregida(leida.original, MAL, f"{hallado[0]} Sale {_numero(esperado)}.",
                                  _senalar(leida.original, (hallado[1],)))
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
    mal_puesto = _sustitucion(ctx, leida, alumno, esperado)
    if mal_puesto:
        return mal_puesto
    if propio is not None and leida.valor is not None and not _cuadra(alumno, propio, REDONDEO):
        bien = " Tu planteamiento es correcto." if _cuadra(propio, esperado, tol) else ""
        return LineaCorregida(leida.original, MAL, f"Error de cálculo: lo que has escrito da {_numero(propio)}, "
                              f"no {_numero(alumno)}.{bien} {correcto}", _senalar(leida.original, (
                                  leida.original.rsplit("=", 1)[-1].strip(),)))
    if _cuadra(alumno, -esperado, max(tol, 1e-9)):
        return LineaCorregida(leida.original, MAL, f"El signo está cambiado. {correcto}{formula}",
                              _senalar(leida.original, ()))
    # los datos del problema (también los que este paso no usa: se pueden haber puesto por error)
    datos = list(ctx.datos())
    ambito = {**paso["ambito"], **ctx.internos,
              **{k: v for k, v in paso["antes"].items() if k.isidentifier()}}
    confirma = None
    for expresion in leida.expresiones:
        confirma = ctx.confirmador(expresion, ambito)
        if confirma is not None:
            break
    halladas = causas.buscar(paso["expresion"], ambito, datos, esperado, cuadra, confirma)
    if halladas:
        inicio = "" if confirma is not None or halladas[0].que.startswith("Tu ") else "Tu número sale así: "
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
    otra = next((p["nombre"].split("#")[0] for p in ctx.referencia
                 if p["nombre"].split("#")[0] != paso["nombre"].split("#")[0] and p["valor"] not in (0.0, 1.0)
                 and _cuadra(alumno, p["valor"], 1e-4)), None)
    if otra:
        return LineaCorregida(leida.original, MAL, f"Ese número es el de {simbolos.texto(otra)}, no el de "
                              f"{simbolos.texto(paso['nombre'].split('#')[0])}. {correcto}{formula}",
                              _senalar(leida.original, ()))
    return LineaCorregida(leida.original, MAL, f"No coincide y no sé decir qué error da ese número. {correcto}"
                          f"{formula}", _senalar(leida.original, ()))


def _juzgar(ctx: _Contexto, paso: dict[str, Any], leida: lectura.LineaLeida, alumno: float, tol: float,
            pedidos: list[float]) -> LineaCorregida:
    """Compara un número, ya en la unidad del motor, con el del paso."""
    # el signo depende del convenio si el enunciado pide ese mismo número con el otro signo
    if _cuadra(alumno, -paso["valor"], tol) and any(_cuadra(alumno, v, tol) for v in pedidos):
        return LineaCorregida(leida.original, BIEN, "")
    if _cuadra(alumno, paso["valor"], tol):
        return LineaCorregida(leida.original, BIEN, "")
    if _cuadra(alumno, paso["valor"], REDONDEO):
        return LineaCorregida(leida.original, BIEN, f"Bien, con algo de redondeo: exacto {_numero(paso['valor'])}.")
    return _explicar(ctx, paso, leida, alumno, tol)


def _dato(ctx: _Contexto, leida: lectura.LineaLeida, alumno: float, tol: float) -> LineaCorregida:
    """Una línea que no es ningún resultado: un dato copiado, o un nombre que no se reconoce."""
    datos = _buscar_nombre(leida.nombre, list(ctx.internos))
    if datos:
        bueno = ctx.internos[datos[0]]
        esperada = unidades.unidad_de(datos[0], bueno, {}, {})
        convertido = unidades.convertir(alumno, leida.unidad, esperada, datos[0])
        if _cuadra(alumno if convertido is None else convertido, bueno, tol):
            return LineaCorregida(leida.original, BIEN, "")
        return LineaCorregida(leida.original, MAL, f"No coincide con el dato del enunciado: es {_numero(bueno)}"
                              f"{' ' + esperada if esperada else ''}.", _senalar(leida.original, ()))
    parecido = next((p["nombre"].split("#")[0] for p in ctx.referencia
                     if p["valor"] not in (0.0, 1.0) and _cuadra(alumno, p["valor"], 1e-4)), None)
    pista = f" El número coincide con {simbolos.texto(parecido)}: ¿es eso?" if parecido else ""
    return LineaCorregida(leida.original, SIN_EVALUAR,
                          "No sé a qué magnitud de este problema corresponde." + pista)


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
    por_nombre: dict[str, list[dict[str, Any]]] = {}
    for p in referencia:
        por_nombre.setdefault(p["nombre"].split("#")[0], []).append(p)
    pedidos = [float(v) for v in resultado.valores.values()
               if isinstance(v, (int, float)) and not isinstance(v, bool)]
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
            lineas.append(_dato(ctx, leida, alumno, tol))
            continue
        # el motor puede calcular lo mismo en varios pasos: vale cualquiera, se explica el último
        pasos = [p for c in candidatos for p in por_nombre[c]]
        pasos = [p for p in pasos if p["valor"] != 0.0 or alumno == 0.0] or pasos  # un 0 opcional
        nombre = pasos[-1]["nombre"].split("#")[0]
        esperada = unidades.unidad_de(nombre, pasos[-1]["valor"], resultado.valores, resultado.unidades)
        escrito = alumno
        convertido = unidades.convertir(alumno, leida.unidad, esperada, nombre)
        alumno = escrito if convertido is None else convertido
        exactos = [p for p in pasos if _cuadra(alumno, p["valor"], REDONDEO)]
        paso = (exactos or pasos)[-1]
        vistos.append(paso["valor"])
        nota = ""
        if len(candidatos) > 1:
            nota = f"La leo como {simbolos.texto(nombre)}. "
        corregida = _juzgar(ctx, paso, leida, alumno, tol, pedidos)
        va_en = f"va en {esperada}" if esperada else ""
        if convertido is None:
            if corregida.marca == BIEN:
                corregida = LineaCorregida(leida.original, MAL, f"El número es correcto, pero la unidad no: "
                                           f"{va_en}, no en {leida.unidad}.", _senalar(leida.original, (leida.unidad,)))
            else:
                corregida = LineaCorregida(corregida.original, corregida.marca, corregida.comentario +
                                           f" Además, {leida.unidad} no es la unidad: {va_en}.", corregida.tramo)
        elif corregida.marca == MAL and not _cuadra(alumno, escrito, 1e-9) and _cuadra(escrito, paso["valor"], tol):
            corregida = LineaCorregida(leida.original, MAL, f"El número es el correcto en {esperada}, pero has "
                                       f"escrito {leida.unidad}.", _senalar(leida.original, (leida.unidad,)))
        if nota:
            corregida = LineaCorregida(corregida.original, corregida.marca, (nota + corregida.comentario).strip(),
                                       corregida.tramo)
        ctx.propios[paso["nombre"].split("#")[0]] = alumno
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
