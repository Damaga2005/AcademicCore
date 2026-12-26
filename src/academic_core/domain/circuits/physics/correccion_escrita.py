# SPDX-License-Identifier: MIT
"""Corrige la resolución que escribe el alumno, línea a línea y sobre su propio texto.

La referencia son los pasos que ejecuta el motor. Cada línea queda como correcta, mal (con la causa
si se puede reproducir), arrastre de un error anterior, cuenta propia (bien operada, pero de una
magnitud que el motor no calcula: es lo que permite seguir otro método) o no evaluada; nunca se adivina.
"""

from __future__ import annotations

import ast
import math
import re
from dataclasses import dataclass, replace
from typing import Any

from academic_core.domain.circuits.physics import correccion_causas as causas
from academic_core.domain.circuits.physics import correccion_formato as formato
from academic_core.domain.circuits.physics import correccion_hipotesis as hipotesis
from academic_core.domain.circuits.physics import correccion_prosa as prosa
from academic_core.domain.circuits.physics import correccion_lectura as lectura
from academic_core.domain.circuits.physics import correccion_resultados as resultados_
from academic_core.domain.circuits.physics import correccion_sustitucion as sustitucion
from academic_core.domain.circuits.physics import correccion_unidades as unidades
from academic_core.domain.circuits.physics import simbolos_nombres as simbolos
from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.contrato import error
from academic_core.domain.circuits.physics.corrector_procedimiento import _evaluar, _referencia
from academic_core.domain.circuits.physics.evaluacion_expresiones import evaluar

#: líneas como mucho en una resolución
MAX_LINEAS = 60
#: renglones como mucho de una plantilla
MAX_PLANTILLA = 30
#: diferencia relativa que se atribuye a redondeo
REDONDEO = 0.02

BIEN, MAL, ARRASTRE, SIN_EVALUAR, CUENTA = "✓", "✗", "~", "?", "≡"


@dataclass(frozen=True)
class LineaCorregida:
    original: str
    marca: str
    comentario: str
    tramo: tuple[int, int] | None = None  # trozo de ``original`` que se señala
    nombre: str = ""  # magnitud del motor que trata, si se reconoció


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


def _propios(interno: str) -> set[str]:
    return {lectura.normalizar_nombre(p) for p in simbolos.propios(interno)}


def _buscar_nombre(escrito: str, candidatos: list[str]) -> list[str]:
    """Candidatos que se escriben así; si ninguno, sin mayúsculas o por su primera palabra. Manda cómo se enseña el problema."""
    enseñados = [c for c in candidatos if escrito in _propios(c)]
    if enseñados:
        return enseñados
    for criterio in (lambda c: escrito in _nombres_de(c),
                     lambda c: escrito.lower() in {x.lower() for x in _nombres_de(c)},
                     lambda c: escrito == lectura.normalizar_nombre(c.split("_")[0])):
        hallados = [c for c in candidatos if criterio(c)]
        if hallados:
            return hallados
    return []


def _referencia_completa(operacion: str, entrada: dict[str, Any], resultado) -> list[dict[str, Any]]:
    """Los pasos del motor y, además, cada resultado que no salga de un paso con ese nombre."""
    pasos = _referencia(operacion, entrada)
    nombres = {p["nombre"].split("#")[0] for p in pasos}
    sueltas = resultados_.aplanar(resultado.valores, resultado.unidades)
    for nombre, valor, unidad in sueltas + resultados_.extremos(resultado.valores, resultado.unidades):
        if nombre not in nombres:
            pasos.append({"nombre": nombre, "valor": valor, "expresion": repr(valor), "antes": {}, "ambito": {},
                          "comprueba": False, "suelto": True, "unidad": unidad})
    return pasos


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


def _valor_escrito(expresion: str, variables: dict[str, str], valores: dict[str, float],
                   grados: bool = False) -> float | None:
    """El valor de lo que escribió el alumno; ``None`` si no se entiende."""
    partes = lectura.piezas(expresion)
    if grados and partes:
        partes = lectura.en_grados(partes)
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
        valor = _valor_escrito(expresion, variables, valores)
        if valor is None:  # puede que lleve unidades dentro de la cuenta
            conocidos = {**self.internos, **self.propios}
            limpia = formato.sin_unidades(expresion, lambda t: bool(
                _buscar_nombre(lectura.normalizar_nombre(t), list(conocidos))) and t not in ("K", "m", "s"))
            if limpia != expresion:
                return self.evaluar_texto(limpia, con_propios)
        return valor

    def la_cuenta(self, expresion: str, alumno: float) -> float | None:
        """Lo que da lo escrito, con la calculadora en radianes o en grados, según cuál explique su número."""
        en_radianes = self.evaluar_texto(expresion)
        partes = lectura.piezas(expresion)
        if en_radianes is None or not partes or _cuadra(en_radianes, alumno, REDONDEO):
            return en_radianes
        variables, valores = self.variables(partes, True)
        en_grados = _valor_escrito(expresion, variables, valores, grados=True)
        # «cos(30)»: con números así de grandes nadie piensa en radianes, aunque la cuenta tampoco salga
        de_grados = re.search(r"(?:sin|cos|tan)\s*\(?\s*(?:\d{2,}|[7-9])(?:\.\d+)?\s*\)", expresion)
        return en_grados if en_grados is not None and (de_grados or _cuadra(en_grados, alumno, REDONDEO)) else en_radianes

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


def _con_la_otra_razon(ctx: _Contexto, expresion: str, alumno: float) -> list[float]:
    """La misma cuenta con el seno donde había un coseno y al revés; solo si la suya está bien hecha."""
    suya = ctx.la_cuenta(expresion, alumno)
    cambiada = re.sub(r"\b(sin|cos)\b", lambda m: "cos" if m[1] == "sin" else "sin", expresion)
    partes = lectura.piezas(cambiada)
    if suya is None or cambiada == expresion or not partes or not _cuadra(suya, alumno, REDONDEO):
        return []
    variables, valores = ctx.variables(partes, True)
    return [v for g in (False, True) if (v := _valor_escrito(cambiada, variables, valores, grados=g)) is not None]


def _explicar(ctx: _Contexto, paso: dict[str, Any], leida: lectura.LineaLeida, alumno: float,
              tol: float) -> LineaCorregida:
    """Una línea cuyo número no coincide: por qué."""
    esperado = paso["valor"]
    correcto = f"Sale {_numero(esperado)}."
    formula = "" if "suelto" in paso else f" Fórmula: {causas.formula_legible(paso['expresion'])}."

    def cuadra(x: float) -> bool:
        return _cuadra(x, alumno, 2e-3)

    arrastrado = ctx.referencia_con(paso, con_propios=True)
    if arrastrado is not None and cuadra(arrastrado):
        return LineaCorregida(leida.original, ARRASTRE, "Bien operado, pero arrastra un valor anterior erróneo. "
                              f"Con los valores correctos: {_numero(esperado)}.")
    propio = correcta = None
    for expresion in leida.expresiones:
        propio = ctx.la_cuenta(expresion, alumno)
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
    if leida.expresiones and any(_cuadra(x, esperado, REDONDEO) for x in _con_la_otra_razon(ctx, leida.expresiones[-1], alumno)):
        return LineaCorregida(leida.original, MAL, f"Has cambiado el seno por el coseno, o al revés. {correcto}{formula}",
                              _senalar(leida.original, ()))
    otra = next((p["nombre"].split("#")[0] for p in ctx.referencia
                 if p["nombre"].split("#")[0] != paso["nombre"].split("#")[0] and p["valor"] not in (0.0, 1.0)
                 and _cuadra(alumno, p["valor"], 1e-4)), None)
    if otra:
        return LineaCorregida(leida.original, MAL, f"Ese número es el de {simbolos.texto(otra)}, no el de "
                              f"{simbolos.texto(paso['nombre'].split('#')[0])}. {correcto}{formula}",
                              _senalar(leida.original, ()))
    return LineaCorregida(leida.original, MAL, f"No coincide y no sé decir qué error da ese número. {correcto}"
                          f"{formula}", _senalar(leida.original, ()))


def _no_sale_de_ahi(ctx: _Contexto, leida: lectura.LineaLeida) -> str:
    """El número es bueno, pero la cuenta escrita justo antes da otro: se avisa."""
    if leida.valor is None or not leida.expresiones or leida.unidad.startswith(("°", "%")):
        return ""
    suyo = ctx.la_cuenta(leida.expresiones[-1], leida.valor)
    if suyo is None or leida.valor == 0.0 or _cuadra(suyo, leida.valor, 0.05):
        return ""
    razon = abs(suyo / leida.valor)
    if razon == 0.0 or any(_cuadra(razon * f / 10.0 ** round(math.log10(razon * f)), 1.0, 0.01) for f in (1.0, 3.6, 1 / 3.6)):
        return ""                                       # un prefijo o un cambio de unidades sin escribir
    return f"El número es correcto, pero lo que has escrito da {_numero(suyo)}: repasa la cuenta."


def _juzgar(ctx: _Contexto, paso: dict[str, Any], leida: lectura.LineaLeida, alumno: float, tol: float,
            pedidos: list[float]) -> LineaCorregida:
    """Compara un número, ya en la unidad del motor, con el del paso."""
    # el signo depende del convenio si el enunciado pide ese mismo número con el otro signo
    if _cuadra(alumno, -paso["valor"], tol) and any(_cuadra(alumno, v, tol) for v in pedidos):
        return LineaCorregida(leida.original, BIEN, "")
    if _cuadra(alumno, paso["valor"], tol):
        return LineaCorregida(leida.original, BIEN, _no_sale_de_ahi(ctx, leida))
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


def _con_nombre_llano(componente: str, candidatos: list[str]) -> str:
    """«x₂/x₁ en el modo 1 = 2» no empieza por algo que se pueda leer: se cambia por el nombre del motor."""
    izquierda, igual, resto = componente.partition("=")
    if not igual or not simbolos.hay_propios():
        return componente
    escrito = lectura.normalizar_nombre(formato.canonica(izquierda.strip()))
    crudo = lectura.normalizar_nombre(izquierda.strip())
    hallados = [c for c in candidatos if {escrito, crudo} & _propios(c)] or [
        c for c in candidatos if {escrito.lower(), crudo.lower()} & {p.lower() for p in _propios(c)}]
    for unidad in sorted({simbolos.unidad_propia(c) or "" for c in hallados} - {""}, key=len, reverse=True):
        if re.search(r"\d[⁻⁰¹²³⁴⁵⁶⁷⁸⁹)]*\s*" + re.escape(unidad) + r"\s*$", resto):   # tal como se enseña («1/m», «(J·s)²»): nada que convertir
            resto = " " + resto.rstrip()[:-len(unidad)].rstrip()
            if not re.fullmatch(r"[^\W\d]\w*'?", escrito):  # «Distancia de la imagen s′», en cm y en m: la de esa unidad
                hallados = [c for c in hallados if simbolos.unidad_propia(c) == unidad][-1:]
            break
    return f"{hallados[-1] if len(hallados) == 1 else izquierda}={resto}"


def _encaja(ctx: _Contexto, nombre: str, pasos: list[dict[str, Any]], leida: lectura.LineaLeida, alumno: float,
            resultado) -> bool:
    """¿Es ese número, en su unidad, el de esta magnitud?"""
    for p in pasos:
        convertido = unidades.convertir(alumno, leida.unidad, unidades.unidad_de(
            nombre, p["valor"], resultado.valores, resultado.unidades), nombre)
        if convertido is not None and _cuadra(convertido, p["valor"], REDONDEO):
            return True
    return False


def _desplegar(escritas: list[str], por_nombre: dict[str, Any]) -> list[tuple[str, str]]:
    """«v = (1, 2, 3)» se corrige componente a componente si el problema tiene v_x, v_y, v_z."""
    salida = []
    for escrita in escritas:
        m = re.fullmatch(r"\s*([^=]+?)\s*=\s*[(\[]([^()\[\]]+)[)\]]\s*([^\d()\[\]=]*)", escrita)
        partes = [p.strip() for p in re.split(r";|,\s+|,(?=[-+])", m[2])] if m else []
        if len(partes) > 1:
            sufijos = "xyz" if len(partes) == 3 else [str(i) for i in range(1, len(partes) + 1)]
            nombres = [f"{m[1]}_{x}" for x in sufijos]
            if all(_buscar_nombre(lectura.normalizar_nombre(n), list(por_nombre)) for n in nombres):
                salida += [(f"{n} = {p} {m[3]}".strip(),) * 2 for n, p in zip(nombres, partes)]
                continue
        salida.append((escrita, escrita))
    return salida


def _cuenta_propia(ctx: _Contexto, leida: lectura.LineaLeida, alumno: float) -> LineaCorregida | None:
    """Un paso de un método del alumno: se comprueba la operación y se recuerda el valor."""
    for expresion in reversed(leida.expresiones):
        partes = lectura.piezas(expresion)
        if not partes or not any(x in "+-*/^(" or x in ("sqrt", "ln", "log", "exp") for x in partes[1:]):
            continue
        suyo = ctx.la_cuenta(expresion, alumno)
        if suyo is None:
            continue
        if _cuadra(suyo, alumno, REDONDEO):
            ctx.propios[leida.nombre] = alumno
            return LineaCorregida(leida.original, CUENTA, f"La cuenta está bien. «{leida.nombre}» no es una "
                                  "magnitud que calcule el motor: no juzgo si es la que toca.")
        if not any(x[0].isalpha() and x not in ("sqrt", "ln", "log", "exp", "pi") for x in partes):
            return LineaCorregida(leida.original, MAL, f"Error de cálculo: eso da {_numero(suyo)}, no "
                                  f"{_numero(alumno)}.", _senalar(leida.original, ()))
    return None


def _desde_prosa(ctx: _Contexto, escritas: list[tuple[str, str]], conocidos: list[str]) -> list[tuple[str, str]]:
    """Las líneas que no son una igualdad legible se cambian por las igualdades que lleven dentro."""
    def es_magnitud(nombre: str) -> bool:
        return bool(_buscar_nombre(lectura.normalizar_nombre(nombre), conocidos))

    def legible(candidata: str) -> bool:
        leida = lectura.leer_linea(candidata)
        return leida is not None and (leida.valor is not None
                                      or ctx.evaluar_texto(leida.expresiones[-1]) is not None
                                      or bool(lectura.piezas(leida.expresiones[-1])))

    salida = []
    for escrita, componente in escritas:
        leida = lectura.leer_linea(componente)
        entera = leida is not None and (leida.valor is not None
                                        or ctx.evaluar_texto(leida.expresiones[-1]) is not None)
        # «primero calculo x = …»: tres palabras o más a la izquierda son una frase, no un nombre
        entera = entera and (es_magnitud(leida.nombre) or len(componente.split("=")[0].split()) < 3)
        dentro = [] if entera else prosa.igualdades(componente, es_magnitud, legible)
        salida += [(c, c) for c in dentro] if dentro else [(escrita, componente)]
    return salida


def corregir_texto(operacion: str, entrada: dict[str, Any], texto: str,
                   tolerancia_relativa: float = 1e-3) -> CorreccionEscrita:
    tol = float(tolerancia_relativa)
    if not 0.0 < tol < 1.0:
        raise error("BAD_INPUT", "la tolerancia relativa debe estar entre 0 y 1")
    escritas = formato.renglones(texto)
    if not escritas:
        raise error("BAD_INPUT", "no hay nada escrito que corregir")
    if len(escritas) > MAX_LINEAS:
        raise error("BAD_INPUT", f"como mucho {MAX_LINEAS} líneas")
    resultado = calcular({"operacion": operacion, "entrada": entrada})
    referencia = _referencia_completa(operacion, entrada, resultado)
    ctx = _Contexto(referencia, dict(resultado.entrada))
    por_nombre: dict[str, list[dict[str, Any]]] = {}
    for p in referencia:
        por_nombre.setdefault(p["nombre"].split("#")[0], []).append(p)
    pedidos = [float(v) for v in resultado.valores.values()
               if isinstance(v, (int, float)) and not isinstance(v, bool)]
    lineas: list[LineaCorregida] = []
    vistos: list[tuple[str, float]] = []
    lineas_de_hipotesis: dict[int, LineaCorregida] = {}
    conocidos = [*por_nombre, *ctx.internos]
    pendientes: list[tuple[str, str]] = []
    for escrita, componente in _desplegar(escritas, por_nombre):
        componente = _con_nombre_llano(componente, list(dict.fromkeys([*por_nombre, *ctx.internos])))
        juicio = hipotesis.juzgar(componente, operacion, dict(resultado.entrada))
        if juicio is not None:
            veredicto, comentario, trozo = juicio
            marca = SIN_EVALUAR if veredicto is None else BIEN if veredicto else MAL
            pendientes.append((escrita.strip(), "\0"))
            lineas_de_hipotesis[len(pendientes) - 1] = LineaCorregida(
                escrita.strip(), marca, comentario, _senalar(escrita.strip(), (trozo,)))
            if "=" not in componente:
                continue
        pendientes += _desde_prosa(ctx, [(escrita, componente)], conocidos)
    for indice, (escrita, componente) in enumerate(pendientes):
        if componente == "\0":
            lineas.append(lineas_de_hipotesis[indice])
            continue
        leida = lectura.leer_linea(componente)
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
        if escrita.strip() != leida.original and simbolos.hay_propios():
            leida = replace(leida, original=escrita.strip())
        candidatos = _buscar_nombre(leida.nombre, list(por_nombre))
        if candidatos and not any(leida.nombre in _propios(c) for c in candidatos) and any(leida.nombre in _propios(c) for c in ctx.internos):
            candidatos = []                             # «m» es el dato que se enseña así, no la «M» del resultado
        if not candidatos:
            es_dato = _buscar_nombre(leida.nombre, list(ctx.internos))
            propia = None if es_dato else _cuenta_propia(ctx, leida, alumno)
            lineas.append(propia or _dato(ctx, leida, alumno, tol))
            continue
        if simbolos.hay_propios():
            # la misma letra para dos cosas («h», la altura de la que cae y la que alcanza): la que cuadre
            candidatos = [c for c in candidatos if _encaja(ctx, c, por_nombre[c], leida, alumno, resultado)] or candidatos
            if not any(_encaja(ctx, c, por_nombre[c], leida, alumno, resultado) for c in candidatos):
                copiado = _dato(ctx, leida, alumno, tol)
                if copiado.marca == BIEN:
                    lineas.append(copiado)
                    continue
        # el motor puede calcular lo mismo en varios pasos: vale cualquiera, se explica el último
        pasos = [p for c in candidatos for p in por_nombre[c]]
        pasos = [p for p in pasos if p["valor"] != 0.0 or alumno == 0.0] or pasos  # un 0 opcional
        nombre = pasos[-1]["nombre"].split("#")[0]
        esperada = (pasos[-1]["unidad"] if "suelto" in pasos[-1] and pasos[-1]["unidad"] else
                    unidades.unidad_de(nombre, pasos[-1]["valor"], resultado.valores, resultado.unidades))
        escrito = alumno
        convertido = unidades.convertir(alumno, leida.unidad, esperada, nombre)
        alumno = escrito if convertido is None else convertido
        exactos = [p for p in pasos if _cuadra(alumno, p["valor"], REDONDEO)]
        paso = (exactos or pasos)[-1]
        vistos.append((nombre, paso["valor"]))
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
        lineas.append(replace(corregida, nombre=paso["nombre"].split("#")[0]))
    return _cerrar(lineas, referencia, resultado, vistos)


def _por_presentar(referencia: list[dict[str, Any]], resultado) -> list[tuple[str, str, float]]:
    """(nombre que se enseña, nombre del resultado, valor) de lo que pide el problema."""
    sueltas = resultados_.aplanar(resultado.valores, resultado.unidades)
    usados: set[str] = set()
    salida = []
    elegidas = (resultados_.pedidas(sueltas, resultado.entrada)
                or resultados_.extremos(resultado.valores, resultado.unidades)
                or sueltas)  # si todo es cero, se piden los ceros
    for clave, valor, _ in elegidas:
        iguales = [p["nombre"].split("#")[0] for p in referencia
                   if not p["comprueba"] and "suelto" not in p and _cuadra(p["valor"], valor, 1e-9)]
        libres = [n for n in iguales if n not in usados]
        nombre = clave if clave in libres or not libres or simbolos.propios(clave) else libres[0]
        usados.add(nombre)
        salida.append((nombre, clave, valor))
    return salida


def _cerrar(lineas: list[LineaCorregida], referencia: list[dict[str, Any]], resultado,
            vistos: list[tuple[str, float]]) -> CorreccionEscrita:
    faltan = [simbolos.texto(nombre) for nombre, clave, valor in _por_presentar(referencia, resultado)
              if not any(n in (nombre, clave) or _cuadra(abs(v), abs(valor), 1e-9) for n, v in vistos)]
    cuenta = {m: sum(li.marca == m for li in lineas) for m in (BIEN, MAL, ARRASTRE, SIN_EVALUAR, CUENTA)}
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
              f"{cuenta[SIN_EVALUAR]} sin evaluar."
              + (f" {cuenta[CUENTA]} cuentas tuyas bien operadas." if cuenta[CUENTA] else "")]
    if primer:
        partes.append(f"El primer error tuyo está en la línea {primer}.")
    if faltan:
        partes.append("Te falta: " + ", ".join(faltan) + ".")
    return CorreccionEscrita(tuple(lineas), veredicto, primer, tuple(faltan), " ".join(partes))


def plantilla_texto(operacion: str, entrada: dict[str, Any]) -> str:
    """Una línea «magnitud = » por cada cosa que pide el problema, para rellenarla."""
    resultado = calcular({"operacion": operacion, "entrada": entrada})
    referencia = _referencia_completa(operacion, entrada, resultado)
    nombres = [simbolos.texto(n) for n, _, _ in _por_presentar(referencia, resultado)]
    return "\n".join(f"{n} = " for n in nombres[:MAX_PLANTILLA])


def valor_de_plantilla(operacion: str, entrada: dict[str, Any], nombre: str) -> float | None:
    """El valor del motor para un nombre de la plantilla (para medir el corrector)."""
    resultado = calcular({"operacion": operacion, "entrada": entrada})
    referencia = _referencia_completa(operacion, entrada, resultado)
    return next((v for n, _, v in _por_presentar(referencia, resultado) if simbolos.texto(n) == nombre), None)
