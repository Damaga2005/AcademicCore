# SPDX-License-Identifier: MIT
"""Desarrollo guiado de un resultado: datos → fórmula → cálculo → resultados → comprobación.

Ordena lo que ya hay (la entrada, el catálogo de fórmulas, la traza del motor, los valores y el
sello) y añade las sustituciones intermedias, que salen de volver a ejecutar el cálculo
(:mod:`.sustituciones`). Se construye solo cuando alguien lo pide.
"""

from __future__ import annotations

import ast
import math
import re
from dataclasses import replace
from typing import Any

from academic_core.domain.circuits.mathlab.trace import MAX_FIELD, METODO, REGLA, VERIFICACION, Trace
from academic_core.domain.circuits.physics import simbolos_nombres as simbolos
from academic_core.domain.circuits.physics.formulas import FORMULAS

#: elementos de una lista que se escriben antes de resumir el resto
MAX_ELEMENTOS = 8


#: marcas de «sin unidad» que no se escriben (un guion se leería como un signo menos)
SIN_UNIDAD = ("", "—", "-", "1", "adimensional", "varias")


#: a partir de aquí (en caracteres de LaTeX) una lista o un registro se escribe en varias líneas
LARGO_DE_FILA = 160


def corto(valor: Any) -> str:
    if isinstance(valor, bool):
        return "sí" if valor else "no"
    if isinstance(valor, float):
        if math.isinf(valor):
            return "∞" if valor > 0 else "-∞"
        return "0" if valor == 0 else f"{valor:.6g}"
    if isinstance(valor, complex):
        return f"{valor.real:.6g}{valor.imag:+.6g}j"
    if isinstance(valor, dict):
        partes = [f"{k}: {corto(v)}" for k, v in list(valor.items())[:MAX_ELEMENTOS]]
        if len(valor) > MAX_ELEMENTOS:
            partes.append(f"… ({len(valor)} en total)")
        return "{" + ", ".join(partes) + "}"
    if isinstance(valor, (list, tuple)):
        partes = [corto(v) for v in valor[:MAX_ELEMENTOS]]
        if len(valor) > MAX_ELEMENTOS:
            partes.append(f"… ({len(valor)} en total)")
        return "[" + ", ".join(partes) + "]"
    return str(valor)


def latex_de(formulas: tuple[str, ...]) -> str:
    if len(formulas) == 1:
        return formulas[0]
    return r"\begin{gathered}" + r"\\".join(formulas) + r"\end{gathered}"


def _intermedios(operacion: str, entrada: dict[str, Any]) -> list[dict[str, str]]:
    from academic_core.domain.circuits.physics import sustituciones
    from academic_core.domain.circuits.physics.calculadoras import OPERACIONES
    from academic_core.domain.circuits.physics.contrato import normalizar_entradas

    if operacion not in OPERACIONES:
        return []
    return sustituciones.pasos(OPERACIONES[operacion], normalizar_entradas(dict(entrada)), Trace())


def _cifras(texto: str) -> list[float]:
    texto = re.sub(r"\\times ?10\^\{(-?\d+)\}", r"e\1", texto)
    return [float(x) for x in re.findall(r"(?<![A-Za-z_\d.])-?\d+(?:\.\d+)?(?:e[+-]?\d+)?", texto)]


def _contenido(texto: str, ya: list[float]) -> bool:
    """¿Tiene cifras y todas están ya a la vista? Un texto sin cifras nunca se omite."""
    mias = _cifras(texto)
    return bool(mias) and all(any(math.isclose(a, b, rel_tol=6e-4, abs_tol=1e-12) for b in ya) for a in mias)


def _lineas_del_motor(traza: Trace) -> list[tuple[str, float]]:
    """(símbolo, resultado) de cada línea del motor que ya muestra la sustitución completa."""
    lineas = []
    for paso in traza.steps:
        for linea in (paso.latex or "").split(r"\\"):
            trozos = re.split(r"=|\\approx", linea)
            if len(trozos) < 3:
                continue
            final = re.sub(r"\\[,;!]|\\mathrm\{.*|\\end\{.*|\s", "", trozos[-1])
            final = re.sub(r"\\times10\^\{(-?\d+)\}", r"e\1", final)
            try:
                lineas.append((_plano(trozos[0]), float(final)))
            except ValueError:
                continue
    return lineas


def _plano(simbolo: str) -> str:
    """El símbolo sin adornos, para compararlo: ``v(t)`` y ``v`` son lo mismo."""
    s = re.sub(r"\\begin\{gathered\}|\\mathrm|\\[,;!]|\(t\)|[{}\s]", "", simbolo)
    return s


def _repetido(paso: dict[str, Any], lineas: list[tuple[str, float]]) -> bool:
    mio = _plano(paso["simbolo"])
    return bool(mio) and not paso["comprueba"] and any(
        mio == s and math.isclose(paso["valor"].real, v, rel_tol=6e-4, abs_tol=1e-12) for s, v in lineas)


def _texto_latex(cadena: str) -> str:
    """Una cadena del motor (``x(t) = 0.0*t + (0.1/6)*t^3``) como matemáticas si se puede leer."""
    from academic_core.domain.circuits.physics import sustituciones

    if re.search(r"[*^/=]", cadena):
        try:
            partes = [sustituciones._latex(ast.parse(p.strip().replace("^", "**"), mode="eval").body, None)[0]
                      for p in cadena.split("=")]
            return " = ".join(partes)
        except (SyntaxError, sustituciones._SinLatex):
            pass
    limpio = re.sub(r"([\\{}$&#%_^~])", " ", cadena)
    return rf"\text{{{limpio}}}"


def _valor_latex(valor: Any, unidad: str, elementos: int = MAX_ELEMENTOS) -> str:
    if valor is None:
        return r"\text{—}"
    if isinstance(valor, str):
        return _texto_latex(valor)
    if isinstance(valor, bool):
        return r"\text{sí}" if valor else r"\text{no}"
    if isinstance(valor, dict):
        partes = [rf"{_texto_latex(str(k))}{{:}}\,{_valor_latex(v, '', elementos)}"
                  for k, v in list(valor.items())[:elementos]]
        cuerpo = r"\{" + r",\ ".join(partes) + (r",\ \ldots" if len(valor) > elementos else "") + r"\}"
    elif isinstance(valor, (list, tuple)):
        partes = [_valor_latex(v, "", elementos) for v in valor[:elementos]]
        cuerpo = r"\left[" + r",\ ".join(partes) + (r",\ \ldots" if len(valor) > elementos else "") + r"\right]"
    elif isinstance(valor, (int, float, complex)):
        cuerpo = re.sub(r"(-?[\d.]+)e([+-]?\d+)", lambda m: rf"{m[1]}\times 10^{{{int(m[2])}}}", corto(valor))
        cuerpo = cuerpo.replace("∞", r"\infty ")
    else:
        return _texto_latex(str(valor))
    return cuerpo + (rf"\,{simbolos.unidad_latex(unidad)}" if unidad not in SIN_UNIDAD else "")


def _valor_fila(valor: Any, unidad: str, elementos: int) -> str:
    """Valor de una tabla: una lista o un registro largo va con un elemento por línea."""
    escrito = _valor_latex(valor, unidad, elementos)
    if len(escrito) <= LARGO_DE_FILA or not isinstance(valor, (dict, list, tuple)):
        return escrito
    if isinstance(valor, dict):
        lineas = [rf"{_texto_latex(str(k))}{{:}}\,{_valor_fila(v, '', elementos)}"
                  for k, v in list(valor.items())[:elementos]]
    else:
        lineas = [_valor_fila(v, "", elementos) for v in valor[:elementos]]
    if len(valor) > elementos:
        lineas.append(r"\ldots")
    cola = rf"\,{simbolos.unidad_latex(unidad)}" if unidad not in SIN_UNIDAD else ""
    return r"\begin{array}{l}" + r" \\ ".join(lineas) + r"\end{array}" + cola


def _tabla(filas: list[tuple[str, Any, str]]) -> tuple[str, str]:
    """(LaTeX alineado, texto) de una lista de (clave, valor, unidad)."""
    pares = []
    for clave, valor, unidad in filas:
        nombre, sufijo = simbolos.unidad_de_clave(clave)
        escrita = unidad or sufijo
        pares.append((clave, nombre if sufijo else clave, valor, "°C" if escrita == "degC" else escrita))
    largos = simbolos.sin_choques({n for _, n, _, _ in pares})
    plano = []
    for _, nombre, valor, unidad in pares:
        corto_ = nombre not in largos
        escrito = simbolos.bonito(corto(valor))
        cola = f" {simbolos.bonito(unidad)}" if unidad not in SIN_UNIDAD else ""
        plano.append(f"{simbolos.texto(nombre, abreviar=corto_)} = {escrito}{cola}")
    # las listas se acortan si la fórmula no cabe en un paso; si ni así, queda solo el texto
    for elementos in (MAX_ELEMENTOS, 3, 1):
        tex = r"\begin{aligned}" + r" \\ ".join(
            rf"{simbolos.latex(n, abreviar=n not in largos)} &= {_valor_fila(v, u, elementos)}"
            for c, n, v, u in pares if not (c.startswith("exp_") and isinstance(v, str))) + r"\end{aligned}"
        if len(tex) <= MAX_FIELD:
            return tex, "; ".join(plano)
    return "", "; ".join(plano)


def desarrollo(operacion: str, entrada: dict[str, Any], traza: Trace, valores: dict[str, Any],
               unidades: dict[str, str], sello: Any) -> Trace:
    """Traza nueva con los pasos de ``traza`` enmarcados; ``traza`` no se modifica."""
    guiada = Trace(level=traza.level)
    if entrada:
        tex, plano = _tabla([(k, v, "") for k, v in entrada.items()])
        guiada.add(REGLA, "fisica.guia.datos", "Datos del problema", after=plano, latex=tex)
    formulas = FORMULAS.get(operacion)
    if formulas:
        guiada.add(METODO, "fisica.guia.formula", "Fórmulas que se aplican", latex=latex_de(formulas),
                   why="Relaciones generales de este cálculo, antes de sustituir los datos.")
    # los pasos del motor, con exponentes y subíndices también en su texto
    # su «antes» y «después» se omiten si todas sus cifras ya están en la fórmula o en las tablas
    datos, salidas = _cifras(repr(entrada)), _cifras(repr(valores))
    for p in traza.steps:
        formula = _cifras(p.latex or "")
        guiada.steps.append(replace(
            p, before="" if p.latex and _contenido(p.before, formula + datos) else simbolos.bonito(p.before),
            after="" if p.latex and _contenido(p.after, formula + salidas) else simbolos.bonito(p.after)))
    intermedios = _intermedios(operacion, entrada)

    def escribe(paso: dict[str, Any]) -> None:
        vuelta = f" (vuelta {paso['vuelta']} del bucle)" if paso["vuelta"] else ""
        nombre = f"cálculo de {paso['corto']}{vuelta}"
        # si la expresión no se puede escribir como matemáticas, se da el valor: nunca código
        formula = paso["latex"]
        if not formula and paso["simbolo"] and math.isfinite(abs(paso["valor"])):
            formula = f"{paso['simbolo']} = {_valor_latex(paso['valor'], '')}"
        guiada.add(REGLA, "fisica.guia.sustitucion",
                   f"Comprobación: {nombre}" if paso["comprueba"] else nombre[0].upper() + nombre[1:],
                   after=f"{paso['corto']} = {paso['resultado']}", latex=formula)

    del_motor = _lineas_del_motor(traza)
    intermedios = [p for p in intermedios if not _repetido(p, del_motor)]
    # primero lo que lleva a los resultados; después, aparte, lo que solo sirve para comprobarlos
    for paso in sorted(intermedios, key=lambda p: p["comprueba"]):
        escribe(paso)
    if valores:
        tex, plano = _tabla([(k, v, unidades[k] if k in unidades else "") for k, v in valores.items()])
        guiada.add(REGLA, "fisica.guia.resultados", "Resultados", after=plano, latex=tex)
    if sello is not None:
        guiada.add(VERIFICACION, "fisica.guia.comprobacion", "Comprobación",
                   after=simbolos.bonito(f"{sello.method.replace('_', ' ')}: {sello.detail}" if sello.detail
                                         else sello.method.replace("_", " ")),
                   why="Resultado del segundo camino de verificación de la operación.")
    return guiada
