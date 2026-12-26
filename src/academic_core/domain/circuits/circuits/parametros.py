# SPDX-License-Identifier: MIT
"""CI-4 (§7.2 «Parámetros»): `.param` globales, por hoja y por instancia.

El circuito guarda sus `.param` globales en ``Circuit.parametros`` (nombre →
expresión en texto). El valor de una pieza puede ser una **expresión** sobre
ellos (``{Rf/Ri}``): se guarda en ``metadata["expr"]`` y el valor numérico de
la pieza es siempre el resultado de evaluarla. Así los motores, que exigen un
`Quantity` exacto, no cambian, y la expresión no se pierde.

Jerarquía (§7.7): la hoja de un bloque declara sus parámetros con su valor
por defecto (``SubSheet.circuito.parametros``) y cada instancia los puede
sustituir (``parameters["params"]`` del `X`, como `PARAMS:` de SPICE). Al
aplanar, cada instancia evalúa su hoja con su propio entorno.

Evaluación: el analizador sin `eval` de CI-5 (`spice_expr`), `Decimal` a 50
cifras. **Falla cerrado**: un parámetro que no se puede evaluar, una
expresión con un nombre sin definir o un ciclo se rechazan con su motivo;
nunca se deja un valor viejo junto a una expresión que ya no lo da.
"""

from __future__ import annotations

import re
from dataclasses import replace
from decimal import Decimal

from academic_core.domain.circuits.circuit import BLOCK, Circuit, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.spice_expr import (
    CONSTANTES,
    FUNCIONES,
    evalua,
    resuelve_parametros,
)
from academic_core.domain.circuits.units import Quantity, parse_unit

#: Clave de la expresión del valor en ``Component.metadata``.
EXPR = "expr"
#: Clave de los parámetros de instancia en ``Component.parameters`` de un `X`.
PARAMS_INSTANCIA = "params"
#: Clave de las expresiones de los parámetros de modelo (D, Q, M, J) en
#: ``Component.metadata``: ``{"Is": "is0*2", "Bf": "beta"}`` (claves del motor).
EXPR_MODELO = "expr_params"
#: Tipos cuyos parámetros de modelo admiten expresión (registro cerrado del motor).
TIPOS_MODELO = ("D", "Q", "M", "J")

#: Unidad base del valor de cada tipo con valor (lo que da `evalua`, en SI).
UNIDAD_BASE = {"R": "ohm", "C": "F", "L": "H", "V": "V", "I": "A",
               "E": "1", "G": "S", "H": "ohm", "F": "1", "T": "1"}

_NOMBRE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_ID = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def limpia(expr: str) -> str:
    """La expresión sin sus llaves o comillas de SPICE (`{a*b}` → `a*b`)."""
    t = str(expr or "").strip().replace("\u03bc", "\u00b5")
    if len(t) >= 2 and t[0] in "{'" and t[-1] in "}'":
        t = t[1:-1].strip()
    if not t:
        raise EntradaInvalida("expresión vacía")
    return t


def es_expresion(texto: str) -> bool:
    """¿El texto de un valor es una expresión (`{…}`) y no una magnitud?"""
    t = str(texto or "").strip()
    return len(t) >= 2 and t[0] == "{" and t[-1] == "}"


def valida_nombre(nombre: str) -> str:
    """Un nombre de parámetro válido o `EntradaInvalida` con el motivo."""
    n = str(nombre or "").strip()
    if not _NOMBRE.match(n):
        raise EntradaInvalida(
            f"nombre de parámetro inválido: {nombre!r} (letra o _ y luego letras, "
            "cifras o _)")
    if n.lower() in FUNCIONES or n.lower() in CONSTANTES:
        raise EntradaInvalida(f"{n!r} es una función o constante reservada")
    return n


def entorno(parametros: dict, base: dict | None = None) -> dict[str, Decimal]:
    """Valores (`Decimal`, minúsculas) de unos `.param`; falla cerrado.

    `base` son los valores de fuera (los globales para una hoja). Un nombre
    repetido sin distinguir mayúsculas, un ciclo o un nombre sin definir
    lanzan `EntradaInvalida` con todos los motivos.
    """
    pares = []
    vistos: dict[str, str] = {}
    for nombre, expr in (parametros or {}).items():
        n = valida_nombre(nombre)
        if n.lower() in vistos:
            raise EntradaInvalida(
                f"parámetro repetido: {vistos[n.lower()]!r} y {n!r} son el mismo nombre")
        vistos[n.lower()] = n
        pares.append((n, limpia(expr)))
    env, errores = resuelve_parametros(pares, base)
    if errores:
        raise EntradaInvalida("; ".join(f".param {n}: {m}" for n, m in errores))
    return env


def nombres_usados(expr: str) -> set[str]:
    """Los identificadores que usa una expresión (en minúsculas), sin funciones."""
    return {m.group(0).lower() for m in _ID.finditer(limpia(expr))
            if m.group(0).lower() not in FUNCIONES
            and m.group(0).lower() not in CONSTANTES} - _sufijos(limpia(expr))


def _sufijos(expr: str) -> set[str]:
    # `_ID` también casa con el sufijo de un número (`k` de `4k7`, `meg` de
    # `2meg`); esos no son nombres.
    return {m.group(1).lower() for m in re.finditer(r"\d([A-Za-zµ]+)", expr)}


def valor_de(tipo: str, expr: str, env: dict) -> Quantity:
    """El valor de una pieza de tipo `tipo` dado por `expr` en el entorno `env`."""
    t = (tipo or "").upper()
    if t not in UNIDAD_BASE:
        raise EntradaInvalida(f"el tipo {t!r} no tiene un valor que dar por expresión")
    v = evalua(limpia(expr), env)
    return Quantity(+v, parse_unit(UNIDAD_BASE[t]))


def valor_modelo(tipo: str, clave: str, expr: str, env: dict) -> Quantity:
    """El parámetro de modelo `clave` (del registro del motor) dado por `expr`.

    La unidad es la base de la dimensión que el motor exige para esa clave
    (`PARAM_REGISTRY`), y se aplica su restricción (`pos` > 0, `nonneg` ≥ 0):
    una expresión que da un `Is` negativo se rechaza aquí, no en el solver.
    """
    from academic_core.domain.circuits.mna.analysis import PARAM_REGISTRY, _unit1
    t = (tipo or "").upper()
    if t not in TIPOS_MODELO:
        raise EntradaInvalida(f"el tipo {t!r} no tiene parámetros de modelo")
    campos = PARAM_REGISTRY[t]
    if clave not in campos:
        raise EntradaInvalida(f"{clave!r} no es un parámetro del motor para {t} "
                              f"({', '.join(campos)})")
    dim, regla = campos[clave]
    v = +evalua(limpia(expr), env)
    if regla == "pos" and not v > 0:
        raise EntradaInvalida(f"{clave} = {v} tiene que ser > 0")
    if regla == "nonneg" and v < 0:
        raise EntradaInvalida(f"{clave} = {v} tiene que ser ≥ 0")
    return Quantity(v, _unit1(dim))


def reevalua_componentes(componentes, env: dict) -> list[Component]:
    """Las piezas con su valor (y sus parámetros de modelo) recalculados desde
    sus expresiones, si las tienen."""
    out = []
    for c in componentes:
        md = c.metadata or {}
        expr = md.get(EXPR)
        modelo = md.get(EXPR_MODELO) or {}
        if c.type.upper() == BLOCK or not (expr or modelo):
            out.append(c)
            continue
        cambios = {}
        if expr:
            try:
                cambios["value"] = valor_de(c.type, expr, env)
            except EntradaInvalida as exc:
                raise EntradaInvalida(f"{c.ref}: valor {{{limpia(expr)}}}: {exc}") from None
        if modelo:
            p = dict(c.parameters or {})
            for clave, e in modelo.items():
                try:
                    p[clave] = valor_modelo(c.type, clave, e, env)
                except EntradaInvalida as exc:
                    raise EntradaInvalida(
                        f"{c.ref}: {clave} = {{{limpia(e)}}}: {exc}") from None
            cambios["parameters"] = p
        out.append(replace(c, **cambios))
    return out


def _con(circuito: Circuit, componentes, parametros: dict) -> Circuit:
    out = Circuit(circuito.name)
    out.notes = circuito.notes
    out.parametros = dict(parametros)
    for c in componentes:
        out.add(c)
    return out


def reevalua(circuito: Circuit, base: dict | None = None) -> Circuit:
    """El circuito con cada valor por expresión recalculado; falla cerrado."""
    env = entorno(circuito.parametros, base)
    return _con(circuito, reevalua_componentes(circuito.components, env),
                circuito.parametros)


def usos(circuito: Circuit, nombre: str) -> list[str]:
    """Las piezas (y parámetros) que usan `nombre` en su expresión."""
    clave = str(nombre).lower()
    out = []
    for c in sorted(circuito.components, key=lambda c: c.ref.upper()):
        expr = (c.metadata or {}).get(EXPR)
        modelo = (c.metadata or {}).get(EXPR_MODELO) or {}
        if (expr and clave in nombres_usados(expr)) or any(
                clave in nombres_usados(e) for e in modelo.values()):
            out.append(c.ref.upper())
        inst = (c.parameters or {}).get(PARAMS_INSTANCIA) or {}
        if c.type.upper() == BLOCK and any(
                clave in nombres_usados(v) for v in inst.values()):
            out.append(c.ref.upper())
    for n, e in circuito.parametros.items():
        if n.lower() != clave and clave in nombres_usados(e):
            out.append(f".param {n}")
    return out


# -- operaciones del editor (puras: devuelven un circuito nuevo) -----------------------------
def fija_parametro(circuito: Circuit, nombre: str, expr: str) -> Circuit:
    """Crea o cambia un `.param` global y recalcula las piezas que dependen de él."""
    n = valida_nombre(nombre)
    nuevos = {k: v for k, v in circuito.parametros.items() if k.lower() != n.lower()}
    # se conserva el orden de definición; uno nuevo va al final
    orden = [k for k in circuito.parametros if k.lower() != n.lower()]
    viejo = next((k for k in circuito.parametros if k.lower() == n.lower()), None)
    if viejo is not None:
        orden.insert(list(circuito.parametros).index(viejo), n)
    else:
        orden.append(n)
    nuevos[n] = limpia(expr)
    return reevalua(_con(circuito, circuito.components,
                         {k: nuevos[k] for k in orden}))


def reemplaza_parametros(circuito: Circuit, parametros: dict) -> Circuit:
    """Todos los `.param` de una vez (el diálogo del editor); falla cerrado.

    Si una pieza usa un nombre que desaparece, o una expresión deja de poder
    evaluarse, se rechaza entero con el motivo y el circuito no cambia.
    """
    limpios = {valida_nombre(k): limpia(v) for k, v in (parametros or {}).items()}
    return reevalua(_con(circuito, circuito.components, limpios))


def desde_linea(texto: str) -> dict:
    """`Ri=4k7 Rf={2*Ri}` (como una línea `.param`) → `{"Ri": "4k7", ...}`."""
    from academic_core.domain.circuits.circuits.spice_expr import asignaciones
    t = str(texto or "").strip()
    if not t:
        return {}
    if not t.lower().startswith(".param"):
        t = ".param " + t
    pares = asignaciones(t)
    resto = t[len(".param"):]
    import re as _re
    sobra = _re.sub(r"([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(\{[^}]*\}|'[^']*'|[^\s{}']+)",
                    "", resto).strip()
    if sobra:
        raise EntradaInvalida(f"no se entiende {sobra!r}: escribe nombre=valor separados por espacios")
    out: dict = {}
    for n, e in pares:
        if any(n.lower() == k.lower() for k in out):
            raise EntradaInvalida(f"parámetro repetido: {n!r}")
        out[n] = limpia(e)
    return out


def a_linea(parametros: dict) -> str:
    """Inversa de `desde_linea`: expresiones con operadores entre llaves."""
    out = []
    for n, e in (parametros or {}).items():
        e = limpia(e)
        out.append(f"{n}={e}" if re.fullmatch(r"[^\s{}'*/+^()-]+", e) else f"{n}={{{e}}}")
    return " ".join(out)


def quita_parametro(circuito: Circuit, nombre: str) -> Circuit:
    """Borra un `.param`; se rechaza si alguna pieza o parámetro lo usa."""
    clave = str(nombre).lower()
    if not any(k.lower() == clave for k in circuito.parametros):
        raise EntradaInvalida(f"no existe el parámetro {nombre!r}")
    quien = usos(circuito, nombre)
    if quien:
        raise EntradaInvalida(
            f"no se puede borrar {nombre!r}: lo usa {', '.join(quien)}")
    return reevalua(_con(circuito, circuito.components,
                         {k: v for k, v in circuito.parametros.items()
                          if k.lower() != clave}))


def fija_expresion(circuito: Circuit, ref: str, expr: str) -> Circuit:
    """Da a la pieza `ref` un valor por expresión (`{Rf/Ri}`) y lo evalúa."""
    ref = str(ref).upper()
    c = next((x for x in circuito.components if x.ref.upper() == ref), None)
    if c is None:
        raise EntradaInvalida(f"no existe el componente {ref}")
    texto = limpia(expr)
    env = entorno(circuito.parametros)
    try:
        q = valor_de(c.type, texto, env)
    except EntradaInvalida as exc:
        raise EntradaInvalida(f"{ref}: {exc}") from None
    md = dict(c.metadata or {})
    md[EXPR] = texto
    nuevo = replace(c, value=q, metadata=md)
    return _con(circuito, [nuevo if x.ref.upper() == ref else x
                           for x in circuito.components], circuito.parametros)


def quita_expresion(circuito: Circuit, ref: str) -> Circuit:
    """La pieza se queda con su valor actual como número fijo."""
    ref = str(ref).upper()
    out = []
    for x in circuito.components:
        if x.ref.upper() == ref and EXPR in (x.metadata or {}):
            md = dict(x.metadata)
            del md[EXPR]
            x = replace(x, metadata=md)
        out.append(x)
    return _con(circuito, out, circuito.parametros)


def fija_expresion_modelo(circuito: Circuit, ref: str, clave: str, expr: str) -> Circuit:
    """Da al parámetro de modelo `clave` de un D/Q/M/J una expresión y lo evalúa.

    Se rechaza en una pieza que viene de un `.MODEL` importado: esa tarjeta
    es la que se reexporta tal cual (y la pueden compartir otras piezas), así
    que cambiar solo el parámetro del motor las desincronizaría. Ahí la
    expresión se escribe en la tarjeta del netlist (`IS={is0}`).
    """
    ref = str(ref).upper()
    c = next((x for x in circuito.components if x.ref.upper() == ref), None)
    if c is None:
        raise EntradaInvalida(f"no existe el componente {ref}")
    if (c.metadata or {}).get("spice_model_name"):
        raise EntradaInvalida(
            f"{ref}: sus parámetros vienen del .MODEL {c.metadata['spice_model_name']} "
            "importado; escribe la expresión en esa tarjeta (IS={…}) y vuelve a importar")
    texto = limpia(expr)
    try:
        q = valor_modelo(c.type, clave, texto, entorno(circuito.parametros))
    except EntradaInvalida as exc:
        raise EntradaInvalida(f"{ref}: {exc}") from None
    md = dict(c.metadata or {})
    md[EXPR_MODELO] = {**(md.get(EXPR_MODELO) or {}), clave: texto}
    p = dict(c.parameters or {})
    p[clave] = q
    nuevo = replace(c, parameters=p, metadata=md)
    return _con(circuito, [nuevo if x.ref.upper() == ref else x
                           for x in circuito.components], circuito.parametros)


def quita_expresion_modelo(circuito: Circuit, ref: str, clave: str) -> Circuit:
    """El parámetro de modelo se queda con su valor actual como número fijo."""
    ref = str(ref).upper()
    out = []
    for x in circuito.components:
        modelo = (x.metadata or {}).get(EXPR_MODELO) or {}
        if x.ref.upper() == ref and clave in modelo:
            md = dict(x.metadata)
            resto = {k: v for k, v in modelo.items() if k != clave}
            if resto:
                md[EXPR_MODELO] = resto
            else:
                del md[EXPR_MODELO]
            x = replace(x, metadata=md)
        out.append(x)
    return _con(circuito, out, circuito.parametros)


def fija_parametros_instancia(circuito: Circuit, ref: str, params: dict,
                              hoja=None) -> Circuit:
    """Los parámetros de instancia de un bloque `X` (`PARAMS:` de SPICE).

    Con `hoja` (la `SubSheet`) se comprueba que cada nombre esté declarado en
    ella y que la hoja se pueda evaluar con esos valores.
    """
    ref = str(ref).upper()
    c = next((x for x in circuito.components if x.ref.upper() == ref), None)
    if c is None or c.type.upper() != BLOCK:
        raise EntradaInvalida(f"{ref} no es un bloque")
    limpios = {valida_nombre(k): limpia(v) for k, v in (params or {}).items()}
    if hoja is not None:
        entorno_instancia(hoja, limpios, entorno(circuito.parametros), ref)
    p = dict(c.parameters)
    if limpios:
        p[PARAMS_INSTANCIA] = limpios
    else:
        p.pop(PARAMS_INSTANCIA, None)
    nuevo = replace(c, parameters=p)
    return _con(circuito, [nuevo if x.ref.upper() == ref else x
                           for x in circuito.components], circuito.parametros)


def entorno_instancia(hoja, inst: dict, env_padre: dict, ref: str = "") -> dict:
    """El entorno con el que se evalúa la hoja de una instancia.

    Los parámetros de instancia se evalúan en el entorno del padre; los de la
    hoja que la instancia no da, con su valor por defecto (que puede usar los
    globales). Un parámetro de instancia que la hoja no declara es un error.
    """
    declarados = {k.lower() for k in hoja.circuito.parametros}
    sobre: dict[str, Decimal] = {}
    for k, v in (inst or {}).items():
        if k.lower() not in declarados:
            raise EntradaInvalida(
                f"{ref}: la hoja {hoja.name!r} no declara el parámetro {k!r} "
                f"(declara: {', '.join(hoja.circuito.parametros) or 'ninguno'})")
        try:
            sobre[k.lower()] = evalua(limpia(v), env_padre)
        except EntradaInvalida as exc:
            raise EntradaInvalida(f"{ref}: parámetro {k}: {exc}") from None
    defectos = {k: v for k, v in hoja.circuito.parametros.items()
                if k.lower() not in sobre}
    try:
        return entorno(defectos, {**env_padre, **sobre})
    except EntradaInvalida as exc:
        raise EntradaInvalida(f"{ref} ({hoja.name}): {exc}") from None


__all__ = [
    "EXPR",
    "EXPR_MODELO",
    "PARAMS_INSTANCIA",
    "TIPOS_MODELO",
    "UNIDAD_BASE",
    "a_linea",
    "desde_linea",
    "entorno",
    "entorno_instancia",
    "es_expresion",
    "fija_expresion",
    "fija_expresion_modelo",
    "fija_parametro",
    "fija_parametros_instancia",
    "limpia",
    "nombres_usados",
    "quita_expresion",
    "quita_expresion_modelo",
    "quita_parametro",
    "reemplaza_parametros",
    "reevalua",
    "reevalua_componentes",
    "usos",
    "valida_nombre",
    "valor_de",
    "valor_modelo",
]
