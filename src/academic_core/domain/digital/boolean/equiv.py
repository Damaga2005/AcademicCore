# SPDX-License-Identifier: MIT
"""Equivalencia de funciones y circuitos (DL-4, §11.1–§11.4): tabla, BDD y SAT.

:func:`equivalencia` compara dos expresiones (o dos juegos de salidas con los mismos
nombres) por uno de tres métodos independientes:

- ``tabla``: máscaras de bits de la tabla de verdad (hasta 20 variables);
- ``bdd``: ROBDD del *miter* ``⋁ (aᵢ ⊕ bᵢ)``; equivalentes si es el nodo 0;
- ``sat``: CNF de Tseitin del *miter* y CDCL; equivalentes si es insatisfacible;
- ``auto``: tabla hasta 16 variables; si no, BDD y, si el BDD crece demasiado, SAT.

Los tres dan el **mismo contraejemplo**: la combinación de **menor índice de fila** en
la que difieren (contraejemplo mínimo, §11.2), que además se comprueba evaluando las
dos funciones (si no difieren ahí, error interno: nunca un falso «difiere»).
Los indiferentes (``indiferentes``: índices de fila) se excluyen del *miter*.

Si un método no concluye (BDD demasiado grande o tope de conflictos SAT) el resultado
es ``equivalentes=None`` y el sello lo dice: **nunca** se convierte en «equivalente».

Circuitos: :func:`equivalencia_de_circuitos` traduce dos diseños ``digital-design/1``
(sin errores de DRC), empareja entradas por id y salidas por id (o por orden, y se dice)
y añade los valores de cada red en el contraejemplo y la primera red común que difiere.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field

from academic_core.domain.digital.boolean.bdd import BDD, BDDDemasiadoGrande
from academic_core.domain.digital.boolean.expr import (
    BoolExpr,
    Not,
    Var,
    Xor,
    _natural,
    and_,
    evaluate,
    or_,
    variables,
)
from academic_core.domain.digital.boolean.sat import menor_modelo, tseitin
from academic_core.domain.digital.boolean.truth import MAX_VARIABLES, truth_table
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import error as _err
from academic_core.domain.digital.mensajes import junto as _junto
from academic_core.domain.digital.mensajes import lineas as _lineas
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.bool.equiv.difiere_combinacion": "✘ Difiere en la combinación {bits} ({asign})",
    "dd.bool.equiv.salida_primera_vale_segunda": "Salida {s}: la primera vale {a} y la segunda {b} en la fila {fila}",
    "dd.bool.equiv.primera_red_comun_difiere": "Primera red común que difiere: {primera_red_distinta}",
    "dd.bool.equiv.equivalencia": "Equivalencia por {v}",
    "dd.bool.equiv.difiere_combinacion_2": "difiere en la combinación {bits}",
    "dd.bool.equiv.hace_falta_menos_salida": "hace falta al menos una salida",
    "dd.bool.equiv.esperaba_expresion_diccionario_salidas": "se esperaba una expresión o un diccionario de salidas",
    "dd.bool.equiv.variable_no_esta_lista": "la variable {v} no está en la lista de variables",
    "dd.bool.equiv.metodo_desconocido": "método desconocido {metodo}: {v}",
    "dd.bool.equiv.dos_partes_deben_tener": "las dos partes deben tener las mismas salidas: {v} frente a {v2}",
    "dd.bool.equiv.indice_indiferente_fuera_rango": "índice de indiferente fuera de rango",
    "dd.bool.equiv.ignoran_filas_indiferentes": "Se ignoran las filas indiferentes: {v}",
    "dd.bool.equiv.tabla_llega_variables_usa": "la tabla llega a {max_variables} variables; usa BDD o SAT",
    "dd.bool.equiv.contraejemplo_no_distingue_funciones": "el contraejemplo no distingue las funciones",
    "dd.bool.equiv.bdd_miter_nodos_creados": "BDD del miter: {v} nodos ({v2} creados)",
    "dd.bool.equiv.dos_circuitos_deben_tener": "los dos circuitos deben tener las mismas entradas (por id): {v} frente "
                                               "a {v2}",
    "dd.bool.equiv.distinto_numero_salidas_frente": "distinto número de salidas: {n} frente a {n2}",
    "dd.bool.equiv.salidas_tienen_ids_distintos": "Las salidas tienen ids distintos: se emparejan por orden (",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.bool.equiv.w.tabla": "tabla",
    "dd.bool.equiv.a.no_concluyente": "⚠ No concluyente ({detalle})",
    "dd.bool.equiv.a.sin_comprobar": "sin comprobar",
    "dd.bool.equiv.a.no_concluyente_2": "no concluyente: {detalle}",
    "dd.bool.equiv.a.bdd_supero_tope_nodos": "El BDD superó el tope de nodos; se usa SAT.",
    "dd.bool.equiv.a.sat_tseitin_cdcl_variables": "SAT (Tseitin + CDCL): {nvars} variables, {n} cláusulas, "
                                                  "{conflictos} conflictos",
    "dd.bool.equiv.a.tope_conflictos_alcanzado": "; tope de conflictos alcanzado",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.bool.equiv.b.verificado": "✔ Verificado ({detalle})",
    "dd.bool.equiv.b.equivalente": "✔ Equivalente ({v})",
    "dd.bool.equiv.b.metodo": "Método: {v} — {detalle}",
    "dd.bool.equiv.b.tabla": "tabla {filas}/{filas2}",
}
registrar(TEXTOS)

METODOS = ("auto", "tabla", "bdd", "sat")
AUTO_TABLA_HASTA = 16
#: nombre de cada método para mostrarlo («tabla», con plantilla: se traduce)
NOMBRE_METODO = {"tabla": _m("dd.bool.equiv.w.tabla"), "bdd": "BDD", "sat": "SAT"}


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_EXPR: {msg}"), msg)


@dataclass(frozen=True)
class Equivalencia:
    equivalentes: bool | None
    metodo: str
    variables: tuple[str, ...]
    detalle: str
    contraejemplo: dict[str, int] | None = None
    salidas_que_difieren: tuple[str, ...] = ()
    valores: dict[str, tuple[int, int]] = field(default_factory=dict)  # salida → (a, b)
    redes_a: dict[str, int] = field(default_factory=dict)
    redes_b: dict[str, int] = field(default_factory=dict)
    primera_red_distinta: str | None = None
    avisos: tuple[str, ...] = ()

    @property
    def fila(self) -> int | None:
        if self.contraejemplo is None:
            return None
        n = len(self.variables)
        return sum(self.contraejemplo[v] << (n - 1 - k) for k, v in enumerate(self.variables))

    @property
    def bits(self) -> str:
        return "".join(str(self.contraejemplo[v]) for v in self.variables) if self.contraejemplo \
            else ""

    @property
    def sello(self) -> str:
        if self.equivalentes is None:
            return _m("dd.bool.equiv.a.no_concluyente", detalle=_v(self.detalle))
        if self.equivalentes:
            if self.metodo == "tabla":
                return _m("dd.bool.equiv.b.verificado", detalle=_v(self.detalle))
            return _m("dd.bool.equiv.b.equivalente", v=_v(NOMBRE_METODO[self.metodo]))
        asign = ", ".join(f"{v}={self.contraejemplo[v]}" for v in self.variables)
        return _m("dd.bool.equiv.difiere_combinacion", bits=_v(self.bits), asign=_v(asign))

    def explicacion(self) -> str:
        out = [self.sello, _m("dd.bool.equiv.b.metodo", v=_v(NOMBRE_METODO.get(self.metodo, self.metodo)),
                              detalle=_v(self.detalle))]
        if self.equivalentes is False:
            for s in self.salidas_que_difieren:
                a, b = self.valores[s]
                out.append(_m("dd.bool.equiv.salida_primera_vale_segunda", s=_v(s), a=_v(a), b=_v(b),
                              fila=_v(self.fila)))
            if self.primera_red_distinta:
                out.append(_m("dd.bool.equiv.primera_red_comun_difiere",
                              primera_red_distinta=_v(self.primera_red_distinta)))
        out += list(self.avisos)
        return _lineas(out)

    def resultado_contrato(self, operacion: str = "digital.equivalence"):
        """El resultado con el contrato de MATH_LAB §5.9. ✔ si equivalentes, ✘ si difieren;
        si no concluye, el sello por defecto del contrato («sin comprobar»), nunca ✔."""
        from academic_core.domain.circuits.mathlab import verify as V
        from academic_core.domain.circuits.mathlab.contract import Resultado
        from academic_core.domain.circuits.mathlab.trace import VERIFICACION, Trace
        tr = Trace()
        tr.add(VERIFICACION, operacion, _m("dd.bool.equiv.equivalencia", v=_v(NOMBRE_METODO.get(self.metodo))),
               before="", after=self.sello, why=self.detalle)
        if self.equivalentes is True:
            sello = V.Seal(V.VERIFIED, f"{NOMBRE_METODO[self.metodo]}: {self.detalle}")
        elif self.equivalentes is False:
            sello = V.Seal(V.DISCREPANT, NOMBRE_METODO[self.metodo],
                           _m("dd.bool.equiv.difiere_combinacion_2", bits=_v(self.bits)))
        else:
            sello = V.Seal(V.NUMERIC_ONLY, _m("dd.bool.equiv.a.sin_comprobar"),
                           _m("dd.bool.equiv.a.no_concluyente_2", detalle=_v(self.detalle)))
        return Resultado(operacion, exacto=self.equivalentes, traza=tr, sello=sello,
                         avisos=self.avisos)


def _como_dict(x) -> dict[str, BoolExpr]:
    if isinstance(x, BoolExpr):
        return {"F": x}
    if isinstance(x, Mapping):
        if not x:
            raise _bad(_m("dd.bool.equiv.hace_falta_menos_salida"))
        return dict(x)
    raise _bad(_m("dd.bool.equiv.esperaba_expresion_diccionario_salidas"))


def _orden(nombres, a: Mapping, b: Mapping) -> tuple[str, ...]:
    vs: set[str] = set()
    for e in list(a.values()) + list(b.values()):
        vs |= set(variables(e))
    if nombres is not None:
        nombres = tuple(nombres)
        falta = sorted(vs - set(nombres))
        if falta:
            raise _bad(_m("dd.bool.equiv.variable_no_esta_lista", v=_v(falta[0])))
        return nombres
    return tuple(sorted(vs, key=lambda s: (_natural(s), s)))


def _minterm(i: int, names: Sequence[str]) -> BoolExpr:
    n = len(names)
    return and_(*(Var(v) if (i >> (n - 1 - k)) & 1 else Not(Var(v)) for k, v in enumerate(names)))


def equivalencia(a, b, metodo: str = "auto", *, nombres: Sequence[str] | None = None,
                 indiferentes: Iterable[int] = (), max_nodos_bdd: int | None = None,
                 max_conflictos: int | None = None) -> Equivalencia:
    """¿Son ``a`` y ``b`` la misma función (en las filas especificadas)?"""
    if metodo not in METODOS:
        raise _bad(_m("dd.bool.equiv.metodo_desconocido", metodo=_campo(metodo, repr), v=_v(', '.join(METODOS))))
    A, B = _como_dict(a), _como_dict(b)
    if set(A) != set(B):
        raise _bad(_m("dd.bool.equiv.dos_partes_deben_tener", v=_v(sorted(A)), v2=_v(sorted(B))))
    salidas = sorted(A, key=lambda s: (_natural(s), s))
    names = _orden(nombres, A, B)
    dc = tuple(sorted(set(indiferentes)))
    if dc and (not names or any(not 0 <= i < 1 << len(names) for i in dc)):
        raise _bad(_m("dd.bool.equiv.indice_indiferente_fuera_rango"))
    if not names:     # sin variables: constantes
        names = ()
    n = len(names)
    avisos: list[str] = []
    if dc:
        avisos.append(_m("dd.bool.equiv.ignoran_filas_indiferentes", v=_v(', '.join(map(str, dc)))))
    elegido = metodo
    if metodo == "auto":
        elegido = "tabla" if n <= AUTO_TABLA_HASTA else "bdd"
    if elegido == "tabla" and n > MAX_VARIABLES:
        raise _bad(_m("dd.bool.equiv.tabla_llega_variables_usa", max_variables=_v(MAX_VARIABLES)))
    cuidado = Not(or_(*(_minterm(i, names) for i in dc))) if dc else None

    res = None
    if elegido == "tabla":
        res = _por_tabla(A, B, salidas, names, dc)
    if elegido == "bdd":
        try:
            res = _por_bdd(A, B, salidas, names, cuidado, max_nodos_bdd)
        except BDDDemasiadoGrande as exc:
            if metodo != "auto":
                return Equivalencia(None, "bdd", names, exc.message.split(": ", 1)[-1],
                                    avisos=tuple(avisos))
            avisos.append(_m("dd.bool.equiv.a.bdd_supero_tope_nodos"))
            elegido = "sat"
    if elegido == "sat":
        res = _por_sat(A, B, salidas, names, cuidado, max_conflictos)
    eq, detalle, cx = res
    if eq is None:
        return Equivalencia(None, elegido, names, detalle, avisos=tuple(avisos))
    if eq:
        return Equivalencia(True, elegido, names, detalle, avisos=tuple(avisos))
    # comprobación independiente del contraejemplo con evaluate
    from academic_core.domain.digital.boolean.canonical import StepVerificationError
    valores = {s: (evaluate(A[s], cx), evaluate(B[s], cx)) for s in salidas}
    difieren = tuple(s for s in salidas if valores[s][0] != valores[s][1])
    if not difieren:  # pragma: no cover - un método dio un contraejemplo falso
        raise _err(StepVerificationError, "INTERNAL", _m("dd.bool.equiv.contraejemplo_no_distingue_funciones"))
    return Equivalencia(False, elegido, names, detalle, cx, difieren,
                        {s: valores[s] for s in difieren}, avisos=tuple(avisos))


def _por_tabla(A, B, salidas, names, dc):
    if not names:
        cx = {}
        eq = all(evaluate(A[s], cx) == evaluate(B[s], cx) for s in salidas)
        return eq, "tabla 1/1", None if eq else cx
    ta = truth_table({s: A[s] for s in salidas}, names)
    tb = truth_table({s: B[s] for s in salidas}, names)
    care = ta.full
    for i in dc:
        care &= ~(1 << i)
    diff = 0
    for k in range(len(salidas)):
        diff |= (ta.ones[k] ^ tb.ones[k]) & care
    filas = ta.size - len(dc)
    if not diff:
        return True, _m("dd.bool.equiv.b.tabla", filas=_v(filas), filas2=_v(filas)), None
    fila = (diff & -diff).bit_length() - 1
    return False, _m("dd.bool.equiv.b.tabla", filas=_v(filas), filas2=_v(filas)), dict(zip(names, ta.bits(fila)))


def _miter(A, B, salidas, cuidado):
    m = or_(*(Xor(A[s], B[s]) for s in salidas))
    return and_(m, cuidado) if cuidado is not None else m


def _por_bdd(A, B, salidas, names, cuidado, max_nodos):
    from academic_core.domain.digital.boolean.bdd import MAX_NODOS
    bdd = BDD(names, max_nodos or MAX_NODOS)
    f = bdd.desde_expr(_miter(A, B, salidas, cuidado))
    detalle = _m("dd.bool.equiv.bdd_miter_nodos_creados", v=_v(bdd.tamano(f)), v2=_v(len(bdd.nodos) - 2))
    if f == 0:
        return True, detalle, None
    return False, detalle, bdd.menor_solucion(f)


def _por_sat(A, B, salidas, names, cuidado, max_conflictos):
    from academic_core.domain.digital.boolean.sat import MAX_CONFLICTOS
    cnf, lits = tseitin({"m": _miter(A, B, salidas, cuidado)})
    r, cx, conflictos = menor_modelo(cnf, lits["m"], names, max_conflictos or MAX_CONFLICTOS)
    detalle = _m("dd.bool.equiv.a.sat_tseitin_cdcl_variables", nvars=_v(cnf.nvars), n=_v(len(cnf.clausulas)),
                 conflictos=_v(conflictos))
    if r is None:
        return None, _junto(detalle, _m("dd.bool.equiv.a.tope_conflictos_alcanzado")), None
    if r is False:
        return True, detalle, None
    return False, detalle, cx


# -- circuitos ---------------------------------------------------------------------------

def _valores_de_redes(f, asign_ids: Mapping[str, int]) -> dict[str, int]:
    env = {var: asign_ids[i] for i, var in f.variables}
    return {g: evaluate(e, env) for g, e in f.exprs.items()}


def equivalencia_de_circuitos(dis_a, dis_b, metodo: str = "auto") -> Equivalencia:
    """Equivalencia de dos diseños ``(elements, wires)`` por miter.

    Entradas emparejadas por id (deben coincidir). Salidas por id si coinciden los
    conjuntos; si no, por orden natural de ids (se avisa). En el contraejemplo se dan
    los valores de todas las redes de los dos circuitos y la primera red común (mismo
    id, de menor profundidad) que difiere."""
    from academic_core.domain.digital.boolean.multinivel import _sustituir
    from academic_core.domain.digital.circuit_expr import design_to_exprs
    fa = design_to_exprs(*dis_a, todas=True)
    fb = design_to_exprs(*dis_b, todas=True)
    sal_a = design_to_exprs(*dis_a).salidas
    sal_b = design_to_exprs(*dis_b).salidas
    ids_a = {i for i, _ in fa.variables}
    ids_b = {i for i, _ in fb.variables}
    if ids_a != ids_b:
        raise _bad(_m("dd.bool.equiv.dos_circuitos_deben_tener", v=_v(sorted(ids_a)), v2=_v(sorted(ids_b))))
    ids = sorted(ids_a, key=lambda s: (_natural(s), s))
    comun = {i: f"v{k + 1}" for k, i in enumerate(ids)}     # nombres neutros para comparar
    avisos: list[str] = []
    if set(sal_a) == set(sal_b):
        pares = [(x, x) for x in sal_a]
    else:
        if len(sal_a) != len(sal_b):
            raise _bad(_m("dd.bool.equiv.distinto_numero_salidas_frente", n=_v(len(sal_a)), n2=_v(len(sal_b))))
        pares = list(zip(sal_a, sal_b))
        avisos.append(_junto(_m("dd.bool.equiv.salidas_tienen_ids_distintos"), ", ".join(f"{x}↔{y}" for x, y in pares),
                             ")"))

    def neutro(f, e):
        return _sustituir(e, {var: Var(comun[i]) for i, var in f.variables})

    A = {x: neutro(fa, fa.exprs[x]) for x, _ in pares}
    B = {x: neutro(fb, fb.exprs[y]) for x, y in pares}
    r = equivalencia(A, B, metodo, nombres=[comun[i] for i in ids])
    if r.equivalentes is not False:
        return Equivalencia(r.equivalentes, r.metodo, tuple(ids), r.detalle,
                            avisos=tuple(avisos) + r.avisos)
    cx_ids = {i: r.contraejemplo[comun[i]] for i in ids}
    va, vb = _valores_de_redes(fa, cx_ids), _valores_de_redes(fb, cx_ids)
    comunes = sorted((g for g in fa.exprs if g in fb.exprs),
                     key=lambda g: (fa.exprs[g].depth, _natural(g), g))
    primera = next((g for g in comunes if va[g] != vb[g]), None)
    return Equivalencia(False, r.metodo, tuple(ids), r.detalle, cx_ids, r.salidas_que_difieren,
                        r.valores, va, vb, primera, tuple(avisos) + r.avisos)
