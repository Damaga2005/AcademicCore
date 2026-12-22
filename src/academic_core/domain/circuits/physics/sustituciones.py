# SPDX-License-Identifier: MIT
"""Sustituciones intermedias tomadas del cálculo que ejecuta el motor.

Solo cuando se pide el desarrollo: se vuelve a ejecutar la operación observando cada asignación
del código de Física y se escribe «símbolo = expresión = expresión con sus valores = resultado».
No hay fórmulas escritas aparte que puedan desviarse del cálculo. De un bucle solo sale la
primera vuelta. El cálculo normal no se instrumenta ni pierde velocidad.
"""

from __future__ import annotations

import ast
import linecache
import math
import sys
import threading
from collections import Counter
from functools import lru_cache
from typing import Any, Callable

#: pasos intermedios como mucho por resultado
MAX_PASOS = 40
#: eventos de línea tras los que se deja de observar (bucles largos)
MAX_EVENTOS = 20_000
#: veces que se intenta una asignación cuyo resultado no es un número
MAX_INTENTOS = 3
#: a partir de estas líneas compensa pagar la preparación de ``sys.monitoring``
UMBRAL_LARGO = 2_000
#: identificador en ``sys.monitoring`` (0, 1, 2 y 5 tienen uso reservado)
_HERRAMIENTA = 4
_CERROJO = threading.Lock()

_CARPETA = __file__.replace("\\", "/").rsplit("/", 1)[0] + "/"
_SIN_OBSERVAR = ("contrato", "unidades", "constantes", "comprobaciones", "guia", "formulas",
                 "sustituciones", "latex", "bloques", "inventario", "muestras", "graficas")

_GRIEGAS = {
    "alpha": r"\alpha", "alfa": r"\alpha", "beta": r"\beta", "gamma": r"\gamma", "delta": r"\Delta",
    "epsilon": r"\varepsilon", "eps": r"\varepsilon", "theta": r"\theta", "th": r"\theta",
    "lambda": r"\lambda", "lam": r"\lambda", "mu": r"\mu", "nu": r"\nu", "pi": r"\pi", "rho": r"\rho",
    "sigma": r"\sigma", "tau": r"\tau", "phi": r"\phi", "omega": r"\omega", "w": r"\omega",
    "eta": r"\eta", "kappa": r"\kappa", "chi": r"\chi", "psi": r"\psi", "xi": r"\xi",
}
_FUNCIONES = {"sin": r"\sin", "cos": r"\cos", "tan": r"\tan", "asin": r"\arcsin", "acos": r"\arccos",
              "atan": r"\arctan", "sinh": r"\sinh", "cosh": r"\cosh", "tanh": r"\tanh",
              "log": r"\ln", "log10": r"\log_{10}", "log2": r"\log_{2}", "min": r"\min", "max": r"\max",
              "atan2": r"\operatorname{atan2}", "phase": r"\arg"}
#: llamadas que solo leen o convierten datos: no son un paso de cálculo
_LECTURAS = {"num", "req", "float", "int", "str", "bool", "vector", "num_en", "angulo_rad", "list",
             "tuple", "dict", "get", "lower", "normalizar"}


class _SinLatex(Exception):
    pass


class _Largo(BaseException):
    """El cálculo tiene bucles largos: se repite observando con ``sys.monitoring``."""


def _numero(x: Any) -> str:
    if isinstance(x, complex):
        return rf"\left({_numero(x.real)} {'+' if x.imag >= 0 else '-'} {_numero(abs(x.imag))}\,j\right)"
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        raise _SinLatex
    texto = f"{x:.6g}"
    if "e" in texto:
        base, exp = texto.split("e")
        texto = rf"{base}\times 10^{{{int(exp)}}}"
    return rf"\left({texto}\right)" if x < 0 else texto


def _simbolo(nombre: str) -> str:
    base, *resto = [p for p in nombre.split("_") if p] or [nombre]
    cifras = ""
    while base and base[-1].isdigit():
        base, cifras = base[:-1], base[-1] + cifras
    if cifras:
        resto = [cifras, *resto]
    if base.startswith("delta") and len(base) > 5:
        cabeza = r"\Delta " + _simbolo(base[5:])
    elif base in _GRIEGAS:
        cabeza = _GRIEGAS[base]
    elif len(base) <= 1:
        cabeza = base or "x"
    else:
        cabeza = rf"\mathrm{{{base}}}"
    return cabeza + (rf"_{{\mathrm{{{','.join(resto)}}}}}" if resto else "")


def _nombre_llamada(nodo: ast.Call) -> str:
    f = nodo.func
    return f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""


def _latex(nodo: ast.AST, valores: dict[str, Any] | None) -> tuple[str, int]:
    """(LaTeX, precedencia). Con ``valores`` se sustituye cada nombre por su número."""
    if isinstance(nodo, ast.Constant):
        return _numero(nodo.value), 9
    if isinstance(nodo, ast.Name):
        if valores is None:
            return _simbolo(nodo.id), 9
        if nodo.id not in valores:
            raise _SinLatex
        return _numero(valores[nodo.id]), 9
    if isinstance(nodo, ast.Attribute):
        if ast.unparse(nodo) in ("math.pi", "_np.pi", "np.pi"):
            return r"\pi", 9
        clave = ast.unparse(nodo)
        if valores is None:
            return _simbolo(nodo.attr if nodo.attr not in ("real", "imag") else f"{ast.unparse(nodo.value)}_{nodo.attr}"), 9
        if clave not in valores:
            raise _SinLatex
        return _numero(valores[clave]), 9
    if isinstance(nodo, ast.Subscript):
        clave = ast.unparse(nodo)
        if valores is None:
            indice = ast.unparse(nodo.slice).strip("'\"").replace("_", " ")
            return rf"{_latex(nodo.value, None)[0]}{{}}_{{[\mathrm{{{indice}}}]}}", 9
        if clave not in valores:
            raise _SinLatex
        return _numero(valores[clave]), 9
    if isinstance(nodo, ast.UnaryOp) and isinstance(nodo.op, (ast.USub, ast.UAdd)):
        dentro, p = _latex(nodo.operand, valores)
        signo = "-" if isinstance(nodo.op, ast.USub) else "+"
        return signo + (rf"\left({dentro}\right)" if p < 5 else dentro), 4
    if isinstance(nodo, ast.BinOp):
        a, pa = _latex(nodo.left, valores)
        b, pb = _latex(nodo.right, valores)
        par = lambda t, p, m: rf"\left({t}\right)" if p < m else t  # noqa: E731
        if isinstance(nodo.op, ast.Add):
            return f"{a} + {b}", 3
        if isinstance(nodo.op, ast.Sub):
            return f"{a} - {par(b, pb, 4)}", 3
        if isinstance(nodo.op, ast.Mult):
            punto = r" \cdot " if valores is not None else r"\, "
            return f"{par(a, pa, 5)}{punto}{par(b, pb, 5)}", 5
        if isinstance(nodo.op, ast.Div):
            return rf"\frac{{{a}}}{{{b}}}", 6
        if isinstance(nodo.op, ast.Pow):
            base = a if pa >= 9 and not a.endswith(r"}}") else rf"\left({a}\right)"
            return f"{{{base}}}^{{{b}}}", 7
        raise _SinLatex
    if isinstance(nodo, ast.Call):
        nombre = _nombre_llamada(nodo)
        if nombre in ("float", "int", "complex") and len(nodo.args) == 1:
            return _latex(nodo.args[0], valores)
        if nodo.keywords:
            raise _SinLatex
        args = [_latex(a, valores)[0] for a in nodo.args]
        if nombre == "sqrt" and len(args) == 1:
            return rf"\sqrt{{{args[0]}}}", 9
        if nombre == "hypot" and args:
            return r"\sqrt{" + " + ".join(rf"\left({a}\right)^2" for a in args) + "}", 9
        if nombre in ("abs", "fabs") and len(args) == 1:
            return rf"\left|{args[0]}\right|", 9
        if nombre == "exp" and len(args) == 1:
            return rf"e^{{{args[0]}}}", 7
        if nombre == "radians" and len(args) == 1:
            return rf"\left({args[0]}\right)\frac{{\pi}}{{180}}", 5
        if nombre == "degrees" and len(args) == 1:
            return rf"\left({args[0]}\right)\frac{{180}}{{\pi}}", 5
        if nombre == "factorial" and len(args) == 1:
            return rf"\left({args[0]}\right)!", 9
        if nombre in _FUNCIONES:
            return rf"{_FUNCIONES[nombre]}\left({', '.join(args)}\right)", 8
    raise _SinLatex


def _calcula(valor: ast.AST) -> bool:
    """¿La expresión opera (no es solo leer un dato o copiar un nombre)?"""
    for n in ast.walk(valor):
        if isinstance(n, ast.BinOp):
            return True
        if isinstance(n, ast.Call) and _nombre_llamada(n) not in _LECTURAS:
            return True
    return False


@lru_cache(maxsize=None)
def _asignaciones(fichero: str) -> dict[int, tuple[int, str, ast.AST, bool]]:
    """{línea inicial: (línea final, destino, expresión, parcial)} de cada asignación simple.

    Va indexado por línea porque se consulta en cada línea que ejecuta el cálculo.
    """
    arbol = ast.parse("".join(linecache.getlines(fichero)))
    bucles = [(b.lineno, b.end_lineno or b.lineno) for b in ast.walk(arbol)
              if isinstance(b, (ast.For, ast.While))]
    salida: dict[int, tuple[int, str, ast.AST, bool]] = {}
    for n in ast.walk(arbol):
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            destino, valor = n.targets[0].id, n.value
        elif isinstance(n, ast.AugAssign) and isinstance(n.target, ast.Name):
            destino = n.target.id
            valor = ast.BinOp(left=ast.Name(id=destino), op=n.op, right=n.value)
        else:
            continue
        if isinstance(valor, ast.IfExp) or not _calcula(valor):
            continue
        acumula = any(isinstance(x, ast.Name) and x.id == destino for x in ast.walk(valor))
        bucle = any(a < n.lineno <= b for a, b in bucles)
        salida.setdefault(n.lineno, (n.end_lineno or n.lineno, destino, valor, acumula or bucle))
    return salida


def _leidos(valor: ast.AST, marco: Any) -> dict[str, Any]:
    """Valores, antes de asignar, de los nombres y accesos que aparecen en la expresión."""
    ambito = {**marco.f_globals, **marco.f_locals}
    leidos = {}
    for n in ast.walk(valor):
        if isinstance(n, ast.Name) and n.id in ambito:
            leidos[n.id] = ambito[n.id]
        elif isinstance(n, (ast.Subscript, ast.Attribute)) and isinstance(n.value, ast.Name) \
                and n.value.id in ambito:
            base = ambito[n.value.id]
            try:
                if isinstance(n, ast.Attribute):
                    dato = getattr(base, n.attr)
                else:
                    indice = n.slice.value if isinstance(n.slice, ast.Constant) else ambito[n.slice.id]
                    dato = base[indice]
            except (AttributeError, KeyError, IndexError, TypeError):
                continue
            if isinstance(dato, (int, float, complex)):
                leidos[ast.unparse(n)] = dato
    return leidos


def _copiar(x: Any) -> Any:
    """Copia de los contenedores de una entrada (mucho más barata que ``deepcopy``)."""
    if isinstance(x, dict):
        return {k: _copiar(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_copiar(v) for v in x]
    return x


def pasos(operacion: Callable[..., Any], entrada: dict[str, Any], traza: Any) -> list[dict[str, str]]:
    """Ejecuta ``operacion(entrada, traza)`` y devuelve sus sustituciones intermedias."""
    if hasattr(sys, "monitoring"):
        try:
            # sobre copias: si hay que repetir, los originales siguen intactos
            return _observar(operacion, _copiar(entrada), type(traza)(), UMBRAL_LARGO)
        except _Largo:
            largo = _observar(operacion, entrada, traza, None)
            if largo is not None:
                return largo
    return _observar(operacion, entrada, traza, 0)


def _observar(operacion, entrada, traza, umbral: int | None) -> list[dict[str, str]] | None:
    """Una ejecución observada. ``umbral``: ``None`` usa ``sys.monitoring`` (``None`` si está ocupado);
    ``0`` usa ``sys.settrace`` hasta el final; otro valor, ``settrace`` y abandona al superarlo."""
    recogidos: list[dict[str, str]] = []
    vistas: set[tuple[str, int]] = set()
    pendientes: dict[int, tuple] = {}
    eventos = [0]
    intentos: Counter = Counter()

    def cierra(marco: Any) -> None:
        pendiente = pendientes.pop(id(marco), None)
        if pendiente is None or len(recogidos) >= MAX_PASOS:
            return
        (ini, _fin), destino, valor, antes, parcial = pendiente
        clave = (marco.f_code.co_filename, ini)
        intentos[clave] += 1
        if destino not in marco.f_locals:
            return
        resultado = marco.f_locals[destino]
        if isinstance(resultado, bool) or not isinstance(resultado, (int, float, complex)):
            return
        vistas.add((marco.f_code.co_filename, ini))
        texto = f"{resultado:.6g}"
        paso = {"nombre": destino, "expresion": ast.unparse(valor), "resultado": texto, "latex": "",
                "valor": resultado, "antes": antes, "ambito": marco.f_globals,
                "parcial": parcial}
        try:
            simbolica = _latex(valor, None)[0]
            numerica = _latex(valor, antes)[0]
            paso["latex"] = rf"{_simbolo(destino)} = {simbolica} = {numerica} = {_numero(resultado)}"
        except _SinLatex:
            pass
        recogidos.append(paso)

    def linea_nueva(marco: Any, linea: int) -> bool:
        """Cierra el paso abierto y abre otro si la línea es una asignación por recoger."""
        pendiente = pendientes.get(id(marco))
        if pendiente is not None:
            (ini, fin) = pendiente[0]
            if not ini <= linea <= fin:
                cierra(marco)
        if id(marco) in pendientes:
            return False
        fichero = marco.f_code.co_filename
        asignacion = _asignaciones(fichero).get(linea)
        clave = (fichero, linea)
        if asignacion is None or clave in vistas or intentos[clave] >= MAX_INTENTOS:
            return False
        fin, destino, valor, parcial = asignacion
        pendientes[id(marco)] = ((linea, fin), destino, valor, _leidos(valor, marco), parcial)
        return True

    def interesa(codigo: Any) -> bool:
        fichero = codigo.co_filename.replace("\\", "/")
        return (fichero.startswith(_CARPETA) and not codigo.co_name.startswith("<")
                and not fichero.rsplit("/", 1)[1].startswith(_SIN_OBSERVAR))

    if umbral is None:
        ok = _con_monitoring(operacion, entrada, traza, interesa, linea_nueva, cierra, pendientes, recogidos, eventos)
        return recogidos if ok else None
    _con_settrace(operacion, entrada, traza, interesa, linea_nueva, cierra, pendientes, recogidos, eventos, umbral)
    return recogidos


def _con_settrace(operacion, entrada, traza, interesa, linea_nueva, cierra, pendientes, recogidos, eventos,
                  umbral) -> None:
    """Observa todas las líneas: lo más barato en cálculos cortos, y lo único en Python 3.11."""

    def local(marco: Any, evento: str, _arg: Any):
        eventos[0] += 1
        if umbral and eventos[0] > umbral:
            raise _Largo
        if eventos[0] > MAX_EVENTOS or len(recogidos) >= MAX_PASOS:
            marco.f_trace_lines = False
            return None
        if evento == "return":
            cierra(marco)
        elif evento == "line":
            # atajo: sin paso abierto y sin asignación en la línea no hay nada que hacer
            linea = marco.f_lineno
            if id(marco) in pendientes or linea in _asignaciones(marco.f_code.co_filename):
                linea_nueva(marco, linea)
        return local

    def observa(marco: Any, _evento: str, _arg: Any):
        if eventos[0] > MAX_EVENTOS or not interesa(marco.f_code):
            return None
        return local

    anterior = sys.gettrace()
    sys.settrace(observa)
    try:
        operacion(entrada, traza)
    finally:
        sys.settrace(anterior)


def _con_monitoring(operacion, entrada, traza, interesa, linea_nueva, cierra, pendientes, recogidos, eventos) -> bool:
    """Python 3.12+: cada línea que ya no puede aportar un paso se apaga, así los bucles no cuestan.

    Devuelve ``False`` sin ejecutar nada si la herramienta está ocupada (otra traza en curso).
    """
    mon = sys.monitoring
    if not _CERROJO.acquire(blocking=False):
        return False
    try:
        try:
            mon.use_tool_id(_HERRAMIENTA, "academic_core.sustituciones")
        except ValueError:
            return False
        hilo = threading.get_ident()
        activados: list[Any] = []
        apagados: set[Any] = set()  # códigos con alguna línea apagada desde el último reinicio

        def al_entrar(codigo: Any, _offset: int):
            if not interesa(codigo):
                return mon.DISABLE
            if codigo not in activados:
                activados.append(codigo)
                mon.set_local_events(_HERRAMIENTA, codigo, mon.events.LINE | mon.events.PY_RETURN)
            return None

        def al_salir(_codigo: Any, _offset: int, _valor: Any):
            if threading.get_ident() == hilo:
                cierra(sys._getframe(1))
            return None

        def al_linea(codigo: Any, linea: int):
            if threading.get_ident() != hilo:
                return None
            eventos[0] += 1
            if eventos[0] > MAX_EVENTOS or len(recogidos) >= MAX_PASOS:
                return mon.DISABLE
            marco = sys._getframe(1)
            if linea_nueva(marco, linea):
                if codigo in apagados:
                    mon.restart_events()  # la línea que debe cerrar este paso puede estar apagada
                    apagados.clear()
                return None
            if id(marco) in pendientes:
                return None
            apagados.add(codigo)
            return mon.DISABLE

        try:
            mon.register_callback(_HERRAMIENTA, mon.events.PY_START, al_entrar)
            mon.register_callback(_HERRAMIENTA, mon.events.LINE, al_linea)
            mon.register_callback(_HERRAMIENTA, mon.events.PY_RETURN, al_salir)
            mon.restart_events()  # apagados de una traza anterior
            mon.set_events(_HERRAMIENTA, mon.events.PY_START)
            operacion(entrada, traza)
        finally:
            mon.set_events(_HERRAMIENTA, 0)
            for codigo in activados:
                mon.set_local_events(_HERRAMIENTA, codigo, 0)
            for evento in (mon.events.PY_START, mon.events.LINE, mon.events.PY_RETURN):
                mon.register_callback(_HERRAMIENTA, evento, None)
            mon.free_tool_id(_HERRAMIENTA)
        return True
    finally:
        _CERROJO.release()
