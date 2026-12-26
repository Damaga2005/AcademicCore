# SPDX-License-Identifier: MIT
"""ML-28: motor de grupos finitos en el contrato de MathLab (HUECOS §3, fila 5).

Una sola operación, ``grupos``, con entrada::

    {"tipo": "simetrico", "n": 3, "calculo": "tabla"}
    {"tipo": "ciclico_aditivo", "n": 12, "calculo": "generadores"}
    {"tipo": "ciclico_multiplicativo", "n": 7, "calculo": "orden", "elemento": 3}
    {"tipo": "dihedral", "n": 5, "calculo": "subgenerado",
     "generadores": [[0, 4, 3, 2, 1]]}
    {"tipo": "simetrico", "n": 4, "calculo": "cociente",
     "generadores": [[1, 0, 2, 3], [0, 1, 3, 2]]}

La traza cuenta el método (enumeración + tabla de Cayley), la regla que se
aplica (Cayley, orden, Lagrange) y las comprobaciones internas del motor. El
sello es ``VERIFIED`` solo cuando el propio grupo y, si hay, el subgrupo o
cociente pasaron todas esas comprobaciones exactas.

Spec: MATH_LAB ML-28 (`docs/labs/MATH_LAB.md`).
Incluye: Operaciones registradas en el contrato: grupos.
"""
from __future__ import annotations

import math
import re

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import grupos as G
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import (
    _finalizar,
    con_discrepancia,
)
from academic_core.domain.circuits.mathlab.trace import Trace

_TIPOS = (
    "ciclico_aditivo", "ciclico_multiplicativo", "simetrico", "alternado",
    "dihedral", "producto_ciclico",
)
_CALCULOS = (
    "tabla", "elementos", "orden", "neutro", "inverso", "potencia",
    "orden_elemento", "generadores", "es_ciclico", "subgenerado",
    "cociente", "normal", "lagrange", "ciclos", "signo",
)


def _legible(valor: object) -> object:
    """Elementos a listas de enteros: ``exacto`` solo contiene texto/enteros/listas."""
    if isinstance(valor, tuple):
        return [_legible(v) for v in valor]
    if isinstance(valor, list):
        return [_legible(v) for v in valor]
    return valor


def _construir_grupo(tipo: str, e: dict) -> G.Grupo:
    """Construye el grupo pidiendo los datos que correspondan a cada tipo."""
    try:
        if tipo == "ciclico_aditivo":
            return G.ciclico_aditivo(e["n"])
        if tipo == "ciclico_multiplicativo":
            return G.ciclico_multiplicativo(e["n"])
        if tipo == "simetrico":
            return G.simetrico(e["n"])
        if tipo == "alternado":
            return G.alternado(e["n"])
        if tipo == "dihedral":
            return G.dihedral(e["n"])
        if tipo == "producto_ciclico":
            return G.producto_ciclico(e["modulos"])
    except KeyError as falta:
        raise C.error("BAD_INPUT", f"falta el dato {falta} para el tipo «{tipo}»") from None
    raise C.error("BAD_INPUT", f"tipo desconocido «{tipo}»; los tipos son: {', '.join(_TIPOS)}")


def _de_permutaciones(grupo: G.Grupo) -> int:
    """Cuántas cosas mueve, si el grupo es de permutaciones; si no, 0."""
    return len(grupo.neutro) if isinstance(grupo.neutro, tuple) and tuple(grupo.neutro) == tuple(range(len(grupo.neutro))) and len(grupo.neutro) > 1 else 0


def _lee_permutacion(crudo: object, n: int) -> object:
    """«(1 2 3)(4 5)» o la lista de imágenes, contando desde 1 o desde 0; por dentro siempre desde 0."""
    if isinstance(crudo, str):
        t = crudo.strip()
        if t in ("e", "id", "()"):
            return list(range(n))
        if not re.fullmatch(r"(?:\(\s*\d+(?:[\s,]+\d+)*\s*\)\s*)+", t):
            return crudo
        imagen = list(range(n))
        for c in reversed([[int(x) - 1 for x in re.findall(r"\d+", b)] for b in re.findall(r"\(([^()]*)\)", t)]):     # de derecha a izquierda, como las funciones
            if len(set(c)) != len(c) or not all(0 <= x < n for x in c):
                raise C.error("BAD_INPUT", f"en los ciclos van números distintos del 1 al {n}")
            paso = {a: b for a, b in zip(c, c[1:] + c[:1], strict=True)}
            imagen = [paso.get(x, x) for x in imagen]
        return imagen
    if isinstance(crudo, (list, tuple)) and sorted(map(str, crudo)) == sorted(str(k) for k in range(1, n + 1)):
        return [int(x) - 1 for x in crudo]
    return crudo


def _en_ciclos(p: tuple[int, ...]) -> str:
    """(1 2 3)(4 5): numerando desde 1; la que no mueve nada es e."""
    cs = [c for c in G.ciclos(p) if len(c) > 1]
    return "".join("(" + " ".join(str(i + 1) for i in c) + ")" for c in cs) or "e"


def _escrito(grupo: G.Grupo, exacto: dict[str, object]) -> dict[str, object]:
    """Las permutaciones, en ciclos y numerando desde 1, como se escriben en clase."""
    n = _de_permutaciones(grupo)
    if not n and not isinstance(grupo.neutro, tuple):
        return exacto
    if not n:                                               # un producto: los elementos son parejas
        k0 = len(grupo.neutro)

        def pareja(v: object) -> object:
            if isinstance(v, list) and len(v) == k0 and all(type(x) is int for x in v):
                return "(" + ", ".join(map(str, v)) + ")"
            return [pareja(x) for x in v] if isinstance(v, list) else v
        return {k: pareja(v) for k, v in exacto.items()}

    def cambia(v: object) -> object:
        if isinstance(v, list) and len(v) == n and all(type(x) is int for x in v) and sorted(v) == list(range(n)):
            return _en_ciclos(tuple(v))
        return [cambia(x) for x in v] if isinstance(v, list) else v
    return {k: v if k == "ciclos" else cambia(v) for k, v in exacto.items()}


def _elemento(grupo: G.Grupo, crudo: object, que: str = "elemento") -> object:
    """Normaliza un elemento de la petición y comprueba que pertenece al grupo."""
    if n := _de_permutaciones(grupo):
        crudo = _lee_permutacion(crudo, n)
    if isinstance(crudo, (str, bytes)):
        raise C.error("BAD_INPUT", f"{que} mal escrito: se esperaba un elemento del grupo")
    if isinstance(crudo, (list, tuple)):
        try:
            valor = tuple(int(x) for x in crudo)
        except (TypeError, ValueError):
            raise C.error("BAD_INPUT", f"{que} mal escrito: {crudo!r}") from None
    else:
        try:
            valor = int(crudo)  # type: ignore[call-overload]
        except (TypeError, ValueError):
            raise C.error("BAD_INPUT", f"{que} mal escrito: {crudo!r}") from None
    if not grupo.contiene(valor):
        raise C.error("BAD_INPUT", f"{que} {crudo!r} no pertenece a {grupo.nombre}")
    return valor


def _generadores(grupo: G.Grupo, e: dict) -> tuple[object, ...]:
    """La lista «generadores» de la petición (al menos uno; todos del grupo)."""
    crudos = e.get("generadores")
    if isinstance(crudos, (str, bytes)) or not isinstance(crudos, (list, tuple)) or not crudos:
        raise C.error("BAD_INPUT", "«generadores» tiene que ser una lista no vacía de elementos")
    return tuple(_elemento(grupo, g, "un generador") for g in crudos)


def _subgrupo(grupo: G.Grupo, e: dict) -> G.Grupo:
    return G.subgenerado(grupo, _generadores(grupo, e))


def _traza_base(traza: Trace, grupo: G.Grupo, calculo: str) -> None:
    """Método, regla de Cayley/orden y verificación, en los tres niveles de detalle."""
    n = G.orden(grupo)
    traza.metodo(
        "grupos.construccion",
        f"{grupo.nombre}: se enumeran los {n} elementos y se construye su tabla de Cayley",
        why=("un grupo finito está determinado por su conjunto y su operación; "
             "enumerarlos permite comprobar cierre, identidad, inversos y "
             "asociatividad directamente en la tabla, sin suponer nada"),
        before=calculo,
        alternatives=(
            ("dar una presentación con generadores y relaciones",
             "el problema de la palabra no está implementado: este motor solo "
             "trabaja con grupos finitos enumerables"),
        ),
    )
    traza.regla(
        "grupos.cayley",
        f"tabla de Cayley de {grupo.nombre}: {n}×{n} productos, neutro {grupo.neutro!r}",
        after=f"orden = {n}",
        latex=f"|{grupo.nombre}|={n}",
    )
    traza.verificacion(
        "grupos.interno",
        "cierre, identidad, inversos y asociatividad comprobados en la tabla",
        after=grupo.texto_verificacion(),
    )


@con_discrepancia
def _grupos(peticion: C.Peticion) -> C.Resultado:
    """Calculadora única de teoría de grupos finitos."""
    e = peticion.entrada
    if not isinstance(e, dict) or "tipo" not in e:
        raise C.error(
            "BAD_INPUT",
            "grupos espera {'tipo': ..., 'calculo': ..., ...}; tipos: "
            + ", ".join(_TIPOS),
        )
    tipo = str(e["tipo"])
    calculo = str(e.get("calculo") or "")
    if calculo not in _CALCULOS:
        raise C.error(
            "BAD_INPUT",
            f"cálculo desconocido «{calculo}»; los cálculos son: {', '.join(_CALCULOS)}",
        )
    grupo = _construir_grupo(tipo, e)
    traza = Trace()
    _traza_base(traza, grupo, calculo)
    exacto: dict[str, object] = {"tipo": tipo, "grupo": grupo.nombre,
                                 "orden": G.orden(grupo), "calculo": calculo}
    regla = "cayley"
    verificado = grupo.texto_verificacion()

    if calculo == "tabla":
        tabla = G.tabla(grupo)
        exacto["tabla"] = [[_legible(c) for c in fila] for fila in tabla]
        traza.regla("grupos.tabla", "tabla de Cayley completa",
                    after=f"{len(tabla)}×{len(tabla)} productos")
    elif calculo == "elementos":
        exacto["elementos"] = [_legible(g) for g in G.elementos(grupo)]
        traza.regla("grupos.elementos", "enumeración canónica de los elementos",
                    after=f"{G.orden(grupo)} elementos")
    elif calculo == "orden":
        traza.regla("grupos.orden", f"|{grupo.nombre}| = {G.orden(grupo)}",
                    after=str(G.orden(grupo)), latex=f"|{grupo.nombre}|={G.orden(grupo)}")
        regla = "orden"
    elif calculo == "neutro":
        exacto["neutro"] = _legible(G.neutro(grupo))
        traza.regla("grupos.neutro", f"el neutro es {G.neutro(grupo)!r}",
                    after=str(G.neutro(grupo)))
    elif calculo == "inverso":
        g = _elemento(grupo, e.get("elemento"))
        inv = G.inverso(grupo, g)
        exacto["elemento"] = _legible(g)
        exacto["inverso"] = _legible(inv)
        traza.regla("grupos.inverso", f"({g!r})⁻¹ = {inv!r}",
                    after="se comprueba a dos lados en la tabla")
    elif calculo == "potencia":
        g = _elemento(grupo, e.get("elemento"))
        k = e.get("exponente", 1)
        if isinstance(k, bool) or not isinstance(k, int) or k < 0:
            raise C.error("BAD_INPUT", "«exponente» tiene que ser un entero ≥ 0")
        p = G.potencia(grupo, g, k)
        exacto.update(elemento=_legible(g), exponente=k, potencia=_legible(p))
        traza.regla("grupos.potencia", f"({g!r})^{k} = {p!r}", after=str(_legible(p)))
    elif calculo == "orden_elemento":
        g = _elemento(grupo, e.get("elemento"))
        k = G.orden_elemento(grupo, g)
        exacto["elemento"] = _legible(g)
        exacto["orden_elemento"] = k
        traza.regla("grupos.orden_elemento", f"el orden de {g!r} es {k}",
                    after=f"{k} divide |{grupo.nombre}| = {G.orden(grupo)}",
                    why="el orden del elemento es el menor k con g^k = e y divide al orden del grupo")
        regla = "lagrange"
    elif calculo == "generadores":
        gens = G.generadores(grupo)
        exacto["generadores"] = [_legible(g) for g in gens]
        traza.regla("grupos.generadores", f"conjunto generador: {gens!r}",
                    after=f"el cierre de {len(gens)} elementos recubre los {G.orden(grupo)}")
        if todos := [g for g in G.elementos(grupo) if G.orden_elemento(grupo, g) == G.orden(grupo)]:      # cíclico: valen los que tienen el orden del grupo
            if len(todos) != sum(math.gcd(k, G.orden(grupo)) == 1 for k in range(1, G.orden(grupo) + 1)):
                raise C.error("DISCREPANT", "los generadores de un grupo cíclico de orden n tienen que ser φ(n)")
            exacto["generadores"] = [_legible(g) for g in todos]
        else:
            exacto = {("juntos_generan" if k == "generadores" else k): v for k, v in exacto.items()}
        sub = G.subgenerado(grupo, gens)
        if G.orden(sub) != G.orden(grupo):
            raise C.error("DISCREPANT", "el conjunto generador no recubre el grupo")
        traza.verificacion("grupos.generadores.cierre", "el cierre de los generadores es el grupo",
                           after=sub.texto_verificacion())
        verificado += "; " + sub.texto_verificacion()
        regla = "lagrange"
    elif calculo == "es_ciclico":
        gen = G.generador(grupo)
        exacto["es_ciclico"] = gen is not None
        exacto["generador"] = _legible(gen) if gen is not None else None
        traza.regla("grupos.ciclico", "se busca un elemento de orden |G|",
                    after="sí" if gen is not None else "no")
        regla = "orden"
    elif calculo == "subgenerado":
        sub = _subgrupo(grupo, e)
        exacto["orden_subgrupo"] = G.orden(sub)
        exacto["elementos"] = [_legible(g) for g in G.elementos(sub)]
        traza.regla("grupos.lagrange",
                    f"|H| = {G.orden(sub)} divide |G| = {G.orden(grupo)}",
                    after=f"cociente = {G.orden(grupo) // G.orden(sub)}")
        traza.verificacion("grupos.subgrupo", "subgrupo verificado: cierre, identidad, inversos, asociatividad y Lagrange",
                           after=sub.texto_verificacion())
        verificado += "; " + sub.texto_verificacion()
        regla = "lagrange"
    elif calculo in ("cociente", "normal", "lagrange"):
        sub = _subgrupo(grupo, e)
        normal = G.es_normal(grupo, sub)
        if calculo == "normal":
            exacto["normal"] = normal
            traza.regla("grupos.lagrange", "se comparan gH y Hg para todo g",
                        after="normal" if normal else "no normal")
            traza.verificacion("grupos.normalidad", "normalidad comprobada en todos los elementos",
                               after=f"{G.orden(grupo)} comparaciones; normal = {normal}")
            regla = "lagrange"
        elif calculo == "lagrange":
            exacto["orden_subgrupo"] = G.orden(sub)
            exacto["orden_grupo"] = G.orden(grupo)
            exacto["divide"] = G.orden(grupo) % G.orden(sub) == 0
            traza.regla("grupos.lagrange",
                        f"|H| = {G.orden(sub)} y |G| = {G.orden(grupo)}",
                        after=f"índice = {G.orden(grupo) // G.orden(sub)}")
            regla = "lagrange"
        else:
            if not normal:
                raise C.error(
                    "BAD_INPUT",
                    f"{sub.nombre} no es normal en {grupo.nombre}: no hay grupo cociente",
                )
            Q = G.cociente(grupo, sub)
            exacto["orden_cociente"] = G.orden(Q)
            exacto["clases"] = [[_legible(x) for x in clase] for clase in G.elementos(Q)]
            exacto["normal"] = True
            if "elemento" in e:
                g = _elemento(grupo, e["elemento"])
                clase = G.coset_izquierdo(grupo, sub, g)
                exacto["elemento"] = _legible(g)
                exacto["clase_de_elemento"] = [_legible(x) for x in clase]
            traza.regla("grupos.lagrange",
                        f"|G/H| = |G|/|H| = {G.orden(grupo)}/{G.orden(sub)} = {G.orden(Q)}",
                        after="el producto de clases está bien definido porque H es normal",
                        latex=f"|G/H|={G.orden(Q)}")
            traza.verificacion("grupos.cociente", "cociente verificado: clases, producto bien definido y Cayley",
                               after=Q.texto_verificacion())
            verificado += "; " + Q.texto_verificacion()
            regla = "lagrange"
    elif calculo in ("ciclos", "signo"):
        g = _elemento(grupo, e.get("elemento"))
        descomposicion = G.ciclos(g)
        s = G.signo(g)
        exacto["elemento"] = _legible(g)
        exacto["ciclos"] = _en_ciclos(g)
        exacto["signo"] = s
        traza.regla("grupos.ciclos", f"ciclos de {g!r}: {descomposicion!r}",
                    after=f"signo = {s:+d} (comprobado también por inversiones)")
        regla = "cayley"

    return _finalizar(
        peticion, traza, _escrito(grupo, exacto),
        sello=V.Seal(V.VERIFIED, "grupo finito verificado",
                     f"regla de {regla}; {verificado}"),
    )


C.registrar("grupos", _grupos)
