# SPDX-License-Identifier: MIT
"""Sustituciones intermedias tomadas del cálculo que ejecuta el motor.

Solo cuando se pide el desarrollo: se vuelve a ejecutar la operación observando cada asignación
del código de Física y se escribe «símbolo = expresión = expresión con sus valores = resultado».
No hay fórmulas escritas aparte que puedan desviarse del cálculo. De un bucle se desarrollan las
primeras ``VUELTAS`` vueltas, numeradas; las demás no se escriben. El cálculo normal no se instrumenta ni pierde velocidad.
"""

from __future__ import annotations

import ast
import linecache
import math
import sys
import threading
from collections import Counter
from contextvars import ContextVar
from functools import lru_cache
from typing import Any, Callable

from academic_core.domain.circuits.physics import simbolos_nombres as simbolos

#: pasos intermedios como mucho por resultado
MAX_PASOS = 40
#: vueltas de un bucle que se desarrollan
VUELTAS = 3
#: pasos de vueltas 2.ª y siguientes como mucho: no quitan sitio a los demás
MAX_REPETIDOS = 24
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
_SIN_OBSERVAR = ("contraste", "contrato", "unidades", "constantes", "comprobaciones", "guia", "formulas",
                 "sustituciones", "simbolos", "latex", "bloques", "inventario", "muestras", "graficas")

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


def _numero(x: Any, cifras: int = 6) -> str:
    if isinstance(x, complex):
        return rf"\left({_numero(x.real, cifras)} {'+' if x.imag >= 0 else '-'} {_numero(abs(x.imag), cifras)}\,j\right)"
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        raise _SinLatex
    texto = f"{x:.{cifras}g}"
    if "e" in texto:
        base, exp = texto.split("e")
        texto = rf"{base}\times 10^{{{int(exp)}}}"
    return rf"\left({texto}\right)" if x < 0 else texto


#: nombres de la operación en curso que no se abrevian porque chocarían (ver ``simbolos_nombres``)
_LARGOS: ContextVar[frozenset[str]] = ContextVar("nombres_sin_abreviar", default=frozenset())


def _simbolo(nombre: str, indice: str = "") -> str:
    return simbolos.latex(nombre, indice, abreviar=nombre not in _LARGOS.get())


def _indice_latex(nodo: ast.AST) -> str:
    if isinstance(nodo, ast.Constant) and nodo.value == -1:
        return r"\mathrm{fin}"
    if isinstance(nodo, ast.Constant) and isinstance(nodo.value, str):
        return simbolos.latex(nodo.value, abreviar=False)
    if isinstance(nodo, ast.Slice):
        raise _SinLatex
    return _latex(nodo, None)[0]


def _acceso(nodo: ast.Subscript) -> str:
    """``xs[i+1]`` → x_{i+1}; ``c['q']`` → q_{c}; ``m[r][col]`` → m_{r,col}."""
    indices: list[ast.AST] = []
    base: ast.AST = nodo
    while isinstance(base, ast.Subscript):
        indices.insert(0, base.slice)
        base = base.value
    if not isinstance(base, ast.Name):
        raise _SinLatex
    ultimo = indices[-1]
    if isinstance(ultimo, ast.Constant) and isinstance(ultimo.value, str):
        resto = ",".join([_indice_latex(i) for i in indices[:-1]] + [_simbolo(base.id)])
        return _simbolo(ultimo.value, resto)
    return _simbolo(base.id, ",".join(_indice_latex(i) for i in indices))


def _nombre_llamada(nodo: ast.Call) -> str:
    f = nodo.func
    return f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""


#: llamadas que leen un dato o una constante por su nombre: se escriben como ese nombre
_POR_CLAVE = {"num": 1, "req": 1, "_ent": 0, "_cte": 0, "opcional": 0}


def _clave_leida(nodo: ast.Call) -> str | None:
    i = _POR_CLAVE.get(_nombre_llamada(nodo))
    if i is None or len(nodo.args) <= i:
        return None
    arg = nodo.args[i]
    return arg.value if isinstance(arg, ast.Constant) and isinstance(arg.value, str) else None


def _iguales(a: ast.AST, b: ast.AST) -> bool:
    """¿La misma expresión? ``ast.dump`` es caro: solo se usa si los dos nodos son del mismo tipo."""
    if type(a) is not type(b):
        return False
    if isinstance(a, ast.Name):
        return a.id == b.id
    return ast.dump(a) == ast.dump(b)


@lru_cache(maxsize=4096)
def _algebraica(nodo: ast.AST, largos: frozenset[str]) -> str:
    """La fórmula sin números: depende solo del código y de qué nombres no se abrevian."""
    return _latex(nodo, None)[0]


def _latex(nodo: ast.AST, valores: dict[str, Any] | None, cifras: int = 6) -> tuple[str, int]:
    """(LaTeX, precedencia). Con ``valores`` se sustituye cada nombre por su número."""
    if isinstance(nodo, ast.Constant):
        return _numero(nodo.value, cifras), 9
    if isinstance(nodo, ast.Name):
        if valores is None:
            return _simbolo(nodo.id), 9
        if nodo.id not in valores:
            raise _SinLatex
        return _numero(valores[nodo.id], cifras), 9
    if isinstance(nodo, ast.Attribute):
        if ast.unparse(nodo) in ("math.pi", "_np.pi", "np.pi"):
            return r"\pi", 9
        clave = ast.unparse(nodo)
        if valores is None:
            if nodo.attr in ("real", "imag"):
                parte = "Re" if nodo.attr == "real" else "Im"
                return rf"\operatorname{{{parte}}}\left({_latex(nodo.value, None)[0]}\right)", 8
            return _simbolo(nodo.attr), 9
        if clave not in valores:
            raise _SinLatex
        return _numero(valores[clave], cifras), 9
    if isinstance(nodo, ast.Subscript):
        clave = ast.unparse(nodo)
        if valores is None:
            return _acceso(nodo), 9
        if clave not in valores:
            raise _SinLatex
        return _numero(valores[clave], cifras), 9
    if isinstance(nodo, ast.IfExp) and valores is None:
        si, no = _latex(nodo.body, None)[0], _latex(nodo.orelse, None)[0]
        return (rf"\begin{{cases}}{si} & \text{{si }} {_condicion(nodo.test)}\\ {no} & "
                rf"\text{{en otro caso}}\end{{cases}}"), 9
    if isinstance(nodo, ast.UnaryOp) and isinstance(nodo.op, (ast.USub, ast.UAdd)):
        dentro, p = _latex(nodo.operand, valores, cifras)
        signo = "-" if isinstance(nodo.op, ast.USub) else "+"
        return signo + (rf"\left({dentro}\right)" if p < 5 else dentro), 4
    if isinstance(nodo, ast.BinOp):
        a, pa = _latex(nodo.left, valores, cifras)
        b, pb = _latex(nodo.right, valores, cifras)
        par = lambda t, p, m: rf"\left({t}\right)" if p < m else t  # noqa: E731
        if isinstance(nodo.op, ast.Add):
            return f"{a} + {b}", 3
        if isinstance(nodo.op, ast.Sub):
            if valores is not None and a == b and cifras < 15:
                # se restan dos números que con 6 cifras parecen el mismo: se escriben con más
                return _latex(nodo, valores, 15)
            return f"{a} - {par(b, pb, 4)}", 3
        if isinstance(nodo.op, ast.Mult):
            if _iguales(nodo.left, nodo.right):  # t·t → t²
                return f"{{{a if pa >= 9 else chr(92) + 'left(' + a + chr(92) + 'right)'}}}^{{2}}", 7
            punto = r" \cdot " if valores is not None else r"\, "
            return f"{par(a, pa, 5)}{punto}{par(b, pb, 5)}", 5
        if isinstance(nodo.op, ast.Mod):
            return rf"\left({a} \bmod {b}\right)", 9
        if isinstance(nodo.op, ast.FloorDiv):
            return rf"\left\lfloor\frac{{{a}}}{{{b}}}\right\rfloor", 9
        if isinstance(nodo.op, ast.Div):
            return rf"\frac{{{a}}}{{{b}}}", 6
        if isinstance(nodo.op, ast.Pow):
            if isinstance(nodo.right, ast.Constant) and nodo.right.value == 0.5:
                return rf"\sqrt{{{a}}}", 9
            base = a if pa >= 9 and not a.endswith(r"}}") else rf"\left({a}\right)"
            return f"{{{base}}}^{{{b}}}", 7
        raise _SinLatex
    if isinstance(nodo, ast.Call):
        nombre = _nombre_llamada(nodo)
        if nombre == "len" and len(nodo.args) == 1 and isinstance(nodo.args[0], ast.Name):
            if valores is None:
                return rf"N_{{{_simbolo(nodo.args[0].id)}}}", 9
            raise _SinLatex
        if nombre in ("bisect_right", "bisect_left") and len(nodo.args) == 2 and valores is None:
            tabla, x = (_latex(a, None)[0] for a in nodo.args)
            return rf"\operatorname{{pos}}\left({x}\ \text{{en}}\ {tabla}\right)", 8
        if nombre in ("float", "int", "complex") and len(nodo.args) == 1:
            return _latex(nodo.args[0], valores, cifras)
        clave = _clave_leida(nodo)
        if clave is not None:
            if valores is None:
                return _simbolo(clave), 9
            texto = ast.unparse(nodo)
            if texto not in valores:
                raise _SinLatex
            return _numero(valores[texto], cifras), 9
        if nombre in ("sum", "max", "min") and len(nodo.args) == 1 \
                and isinstance(nodo.args[0], (ast.GeneratorExp, ast.ListComp)) and valores is None:
            gen = nodo.args[0]
            indices = ",".join(_simbolo(n.id) for c in gen.generators for n in ast.walk(c.target)
                               if isinstance(n, ast.Name))
            operador = {"sum": r"\sum", "max": r"\max", "min": r"\min"}[nombre]
            return rf"{operador}_{{{indices}}} \left({_latex(gen.elt, None, cifras)[0]}\right)", 4
        if nombre == "conjugate" and not nodo.args and isinstance(nodo.func, ast.Attribute):
            dentro, p = _latex(nodo.func.value, valores, cifras)
            return rf"\left({dentro}\right)^{{*}}", 7
        if nombre == "_norm" and len(nodo.args) == 1 and isinstance(nodo.args[0], ast.Tuple):
            partes = ", ".join(_latex(e, valores, cifras)[0] for e in nodo.args[0].elts)
            return rf"\left\|\left({partes}\right)\right\|", 9
        if nodo.keywords:
            raise _SinLatex
        args = [_latex(a, valores, cifras)[0] for a in nodo.args]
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
        if nombre.strip("_") in ("norm", "modulo") and len(args) == 1:
            return rf"\left\|{args[0]}\right\|", 9
        if nombre.strip("_") == "dot" and len(args) == 2:
            return rf"{args[0]} \cdot {args[1]}", 5
        if isinstance(nodo.func, ast.Name) and nombre not in ("sum", "len", "range", "zip", "complex") and args:
            # función auxiliar del motor: se escribe con su nombre y sus argumentos
            return rf"\operatorname{{{nombre.strip('_').replace('_', ' ')}}}\left({', '.join(args)}\right)", 8
    raise _SinLatex


_COMPARAR = {ast.Lt: "<", ast.LtE: r"\le", ast.Gt: ">", ast.GtE: r"\ge", ast.Eq: "=", ast.NotEq: r"\ne"}


def _condicion(nodo: ast.AST) -> str:
    if isinstance(nodo, ast.Compare) and len(nodo.ops) == 1 and type(nodo.ops[0]) in _COMPARAR:
        return (f"{_latex(nodo.left, None)[0]} {_COMPARAR[type(nodo.ops[0])]} "
                f"{_latex(nodo.comparators[0], None)[0]}")
    if isinstance(nodo, ast.BinOp) and isinstance(nodo.op, ast.Mod):
        return rf"{_latex(nodo, None)[0]} \ne 0"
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
def _arbol_fichero(fichero: str) -> ast.AST:
    """AST cacheado una sola vez por fichero fuente (compartido por _asignaciones y _de_comprobacion)."""
    return ast.parse("".join(linecache.getlines(fichero)))


@lru_cache(maxsize=None)
def _asignaciones(fichero: str) -> dict[int, tuple[int, str, ast.AST, bool, bool]]:
    """{línea inicial: (línea final, destino, expresión, parcial, en bucle)} de cada asignación simple.

    Va indexado por línea porque se consulta en cada línea que ejecuta el cálculo.
    """
    arbol = _arbol_fichero(fichero)
    salida: dict[int, tuple[int, str, ast.AST, bool, bool]] = {}
    pila: list[tuple[ast.AST, bool]] = [(arbol, False)]
    while pila:
        n, en_bucle = pila.pop()
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            destino, valor = n.targets[0].id, n.value
            if not isinstance(valor, ast.IfExp) and _calcula(valor):
                acumula = any(isinstance(x, ast.Name) and x.id == destino for x in ast.walk(valor))
                salida.setdefault(n.lineno, (n.end_lineno or n.lineno, destino, valor, acumula or en_bucle, en_bucle))
        elif isinstance(n, ast.AugAssign) and isinstance(n.target, ast.Name):
            destino = n.target.id
            valor = ast.BinOp(left=ast.Name(id=destino), op=n.op, right=n.value)
            if not isinstance(valor, ast.IfExp) and _calcula(valor):
                salida.setdefault(n.lineno, (n.end_lineno or n.lineno, destino, valor, True, en_bucle))
        hijo_bucle = en_bucle or isinstance(n, (ast.For, ast.While))
        hijos = list(ast.iter_child_nodes(n))
        for h in reversed(hijos):
            # En la cabecera del bucle (lineno == n.lineno) aún no está dentro del cuerpo
            pila.append((h, hijo_bucle and (not isinstance(n, (ast.For, ast.While)) or getattr(h, "lineno", 0) > n.lineno)))
    return salida


_OPERADORES = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b, ast.Mult: lambda a, b: a * b,
               ast.FloorDiv: lambda a, b: a // b, ast.Mod: lambda a, b: a % b}


def _indice(nodo: ast.AST, ambito: dict[str, Any]) -> Any:
    """Índice de un acceso (``xs[i + 1]``, ``m[-1]``), sin llamar a nada."""
    if isinstance(nodo, ast.Constant):
        return nodo.value
    if isinstance(nodo, ast.Name):
        return ambito[nodo.id]
    if isinstance(nodo, ast.UnaryOp) and isinstance(nodo.op, ast.USub):
        return -_indice(nodo.operand, ambito)
    if isinstance(nodo, ast.BinOp) and type(nodo.op) in _OPERADORES:
        a, b = _indice(nodo.left, ambito), _indice(nodo.right, ambito)
        if isinstance(a, int) and isinstance(b, int):
            return _OPERADORES[type(nodo.op)](a, b)
    raise KeyError("índice no evaluable")


def _dato(nodo: ast.AST, ambito: dict[str, Any]) -> Any:
    if isinstance(nodo, ast.Name):
        return ambito[nodo.id]
    if isinstance(nodo, ast.Attribute):
        return getattr(_dato(nodo.value, ambito), nodo.attr)
    if isinstance(nodo, ast.Subscript):
        base = _dato(nodo.value, ambito)
        if not isinstance(base, (list, tuple, dict)):
            raise KeyError("solo listas, tuplas y diccionarios")
        return base[_indice(nodo.slice, ambito)]
    raise KeyError("expresión no legible")


def _leidos(valor: ast.AST, marco: Any) -> dict[str, Any]:
    """Valores, antes de asignar, de los nombres y accesos que aparecen en la expresión."""
    ambito = {**marco.f_globals, **marco.f_locals}
    leidos = {}
    for n in ast.walk(valor):
        if isinstance(n, ast.Name) and n.id in ambito:
            leidos[n.id] = _copiar(ambito[n.id])  # el cálculo puede modificar la lista después
            continue
        try:
            if isinstance(n, (ast.Subscript, ast.Attribute)):
                dato = _dato(n, ambito)
            elif isinstance(n, ast.Call) and _clave_leida(n) is not None:
                clave = _clave_leida(n)
                if _nombre_llamada(n) == "_cte":
                    dato = ambito["_cte"](clave)
                else:
                    datos = next(v for v in (ambito.get("entrada"), ambito.get("e"))
                                 if isinstance(v, dict) and clave in v)
                    dato = datos[clave]
            else:
                continue
        except (AttributeError, KeyError, IndexError, TypeError, ValueError, StopIteration):
            continue
        if isinstance(dato, (int, float, complex)) and not isinstance(dato, bool):
            leidos[ast.unparse(n)] = dato
    return leidos


def _nombres(nodo: ast.AST) -> set[str]:
    return {n.id for n in ast.walk(nodo) if isinstance(n, ast.Name)}


@lru_cache(maxsize=None)
def _de_comprobacion(fichero: str) -> frozenset[int]:
    """Líneas cuya asignación solo sirve al sello, no a ningún resultado.

    Se sigue hacia atrás, en el propio código de la operación, de dónde salen ``valores`` y de
    dónde sale ``sello``. Lo que no se pueda seguir queda como cálculo.
    """
    lineas: set[int] = set()
    for f in ast.walk(_arbol_fichero(fichero)):
        if not isinstance(f, ast.FunctionDef):
            continue
        salidas = {}
        for n in ast.walk(f):
            if isinstance(n, ast.Return) and isinstance(n.value, ast.Dict):
                for k, v in zip(n.value.keys, n.value.values):
                    if isinstance(k, ast.Constant) and k.value in ("valores", "sello"):
                        salidas.setdefault(k.value, []).append(v)
        if len(salidas) != 2:
            continue
        # (destinos, nombres leídos, línea) de cada cosa que escribe una variable
        escrituras = []
        for n in ast.walk(f):
            if isinstance(n, (ast.Assign, ast.AugAssign, ast.AnnAssign)) and n.value is not None:
                destinos = n.targets if isinstance(n, ast.Assign) else [n.target]
                escrituras.append((set().union(*map(_nombres, destinos)), _nombres(n.value), n.lineno))
            elif isinstance(n, ast.For):
                escrituras.append((_nombres(n.target), _nombres(n.iter), 0))
            elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) \
                    and n.func.attr in ("append", "extend", "add", "update") and isinstance(n.func.value, ast.Name):
                escrituras.append(({n.func.value.id}, set().union(set(), *map(_nombres, n.args)), 0))

        def origen(nodos: list[ast.AST]) -> set[str]:
            usados = set().union(*map(_nombres, nodos))
            while True:
                nuevos = set().union(usados, *(leidos for d, leidos, _ in escrituras if d & usados))
                if nuevos == usados:
                    return usados
                usados = nuevos

        de_valores, de_sello = origen(salidas["valores"]), origen(salidas["sello"])
        lineas.update(linea for d, _, linea in escrituras if linea and d & de_sello and not d & de_valores)
    return frozenset(lineas)


def _copiar(x: Any) -> Any:
    """Copia de los contenedores de una entrada (mucho más barata que ``deepcopy``)."""
    if isinstance(x, dict):
        return {k: _copiar(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_copiar(v) for v in x]
    return x


def _escribir(recogidos: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """LaTeX de cada paso, ya sabiendo qué nombres de la operación chocarían al abreviarse."""
    nombres = set().union(set(), *(p["nombres"] for p in recogidos))
    marca = _LARGOS.set(frozenset(simbolos.sin_choques(nombres)))
    try:
        for paso in recogidos:
            valor, destino = paso.pop("arbol"), paso["nombre"]
            paso["corto"] = simbolos.texto(destino, abreviar=destino not in _LARGOS.get())
            try:
                paso["simbolo"] = _simbolo(destino)
                partes = [paso["simbolo"], _algebraica(valor, _LARGOS.get())]
                try:
                    numerica = _latex(valor, paso["antes"])[0]
                    if numerica != partes[-1]:
                        partes.append(numerica)
                except _SinLatex:
                    pass  # sin todos los números: queda la fórmula y el resultado
                final = _numero(paso["valor"])
                if final.startswith(r"\left(-"):
                    final = final[len(r"\left("):-len(r"\right)")]
                paso["latex"] = " = ".join([*partes, final])
            except _SinLatex:
                pass
    finally:
        _LARGOS.reset(marca)
    return recogidos


def pasos(operacion: Callable[..., Any], entrada: dict[str, Any], traza: Any) -> list[dict[str, str]]:
    """Ejecuta ``operacion(entrada, traza)`` y devuelve sus sustituciones intermedias."""
    if hasattr(sys, "monitoring"):
        try:
            # sobre copias: si hay que repetir, los originales siguen intactos
            return _escribir(_observar(operacion, _copiar(entrada), type(traza)(), UMBRAL_LARGO))
        except _Largo:
            largo = _observar(operacion, entrada, traza, None)
            if largo is not None:
                return _escribir(largo)
    return _escribir(_observar(operacion, entrada, traza, 0))


def _observar(operacion, entrada, traza, umbral: int | None) -> list[dict[str, str]] | None:
    """Una ejecución observada. ``umbral``: ``None`` usa ``sys.monitoring`` (``None`` si está ocupado);
    ``0`` usa ``sys.settrace`` hasta el final; otro valor, ``settrace`` y abandona al superarlo."""
    recogidos: list[dict[str, str]] = []
    vistas: set[tuple[str, int]] = set()
    pendientes: dict[int, tuple] = {}
    vueltas: Counter = Counter()
    repetidos = [0]
    eventos = [0]
    intentos: Counter = Counter()

    def cierra(marco: Any) -> None:
        pendiente = pendientes.pop(id(marco), None)
        if pendiente is None or len(recogidos) - repetidos[0] >= MAX_PASOS:
            return
        (ini, _fin), destino, valor, antes, parcial, en_bucle = pendiente
        clave = (marco.f_code.co_filename, ini)
        intentos[clave] += 1
        if destino not in marco.f_locals:
            return
        resultado = marco.f_locals[destino]
        if isinstance(resultado, bool) or not isinstance(resultado, (int, float, complex)):
            return
        vueltas[clave] += 1
        vuelta = vueltas[clave]
        intentos[clave] = 0  # los intentos fallidos se cuentan seguidos
        if vuelta > 1 and repetidos[0] >= MAX_REPETIDOS:
            vistas.add(clave)
            return
        repetidos[0] += vuelta > 1
        if not en_bucle or vuelta >= VUELTAS:
            vistas.add(clave)
        texto = f"{resultado:.6g}"
        paso = {"nombre": destino, "expresion": ast.unparse(valor), "resultado": texto, "latex": "",
                "valor": resultado, "antes": antes, "ambito": marco.f_globals,
                "parcial": parcial, "vuelta": vuelta if en_bucle else 0, "arbol": valor, "simbolo": "", "comprueba": ini in _de_comprobacion(marco.f_code.co_filename)}
        paso["nombres"] = {destino} | {n.id for n in ast.walk(valor) if isinstance(n, ast.Name)}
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
        fin, destino, valor, parcial, en_bucle = asignacion
        pendientes[id(marco)] = ((linea, fin), destino, valor, _leidos(valor, marco), parcial, en_bucle)
        return True

    def quedan_vueltas(fichero: str, linea: int) -> bool:
        """¿Línea de bucle a la que aún le quedan vueltas por escribir?"""
        asignacion = _asignaciones(fichero).get(linea)
        clave = (fichero, linea)
        return bool(asignacion and asignacion[4]) and clave not in vistas and intentos[clave] < MAX_INTENTOS

    linea_nueva.quedan_vueltas = quedan_vueltas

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
        if eventos[0] > MAX_EVENTOS or len(recogidos) >= MAX_PASOS + MAX_REPETIDOS:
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
            if eventos[0] > MAX_EVENTOS or len(recogidos) >= MAX_PASOS + MAX_REPETIDOS:
                return mon.DISABLE
            marco = sys._getframe(1)
            if linea_nueva(marco, linea):
                if codigo in apagados:
                    mon.restart_events()  # la línea que debe cerrar este paso puede estar apagada
                    apagados.clear()
                return None
            if id(marco) in pendientes:
                return None
            if linea_nueva.quedan_vueltas(codigo.co_filename, linea):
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
